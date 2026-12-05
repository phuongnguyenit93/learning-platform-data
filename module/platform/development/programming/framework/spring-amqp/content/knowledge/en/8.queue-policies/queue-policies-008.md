# Prioritizing Mutable Configuration and Limits of Fixed Attributes

In RabbitMQ, **not every queue attribute can be changed after creation**. For example, message count limits and message TTL are typically managed via **policies** so they can be tuned while the system is running. Conversely, `durable`, `exclusive`, and `x-queue-type` are tied to how the queue is declared; you cannot turn an existing queue into another type merely by editing a value in a Spring AMQP application.

This lesson belongs to the **Queue Policies** chapter of the **SPRING_AMQP** module. We will distinguish immutable from mutable configurations, understand precedence across **client `x-arguments`**, **regular policies**, and **operator policies**, and apply them when integrating RabbitMQ with `QueueBuilder`, `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings. Knowing this boundary is especially critical when implementing TTL, backlog caps, retries, dead-lettering, transactions, and observability for reliable asynchronous systems.

After this lesson, you will be able to:

- Choose the right configuration location: Java declaration, regular policy, or operator policy.
- Distinguish **priority among policies** from **precedence among configuration sources**.
- Know which attributes are locked in at queue creation time and when a migration is required.
- Declare a Spring AMQP queue with fixed attributes while delegating TTL/DLX and backlog limits to policies.
- Create, modify, and verify policies without editing application code where supported.
- Predict the impact of policy changes on waiting messages, overflow, dead-lettering, publisher confirms, and listeners.

> **Scope:** Command examples target RabbitMQ supporting policies/operator policies and Spring Boot with `spring-boot-starter-amqp`. Supported policy keys and behavior across queue types can vary between RabbitMQ versions; always consult documentation for your **running broker version**. CLI examples are intended only for test environments with appropriate admin rights.

## 1. Three Configuration Layers and One Key Boundary

RabbitMQ receives two categories of information when declaring a queue:

1. **Mandatory/structural declaration properties**: name, `durable`, `exclusive`, `autoDelete`, and equivalent flags.
2. **Optional arguments** (often called `x-arguments`): `x-queue-type`, `x-message-ttl`, `x-max-length`, `x-dead-letter-exchange`, `x-max-priority`, etc. Each argument has a different mutability profile.

Optional arguments can come from:

- **Client-provided arguments**: sent directly by the Spring AMQP app in `queue.declare`, e.g., `QueueBuilder...withArgument("x-message-ttl", 60000)`.
- **Regular policy**: rules defined by administrators by object name pattern and virtual host; RabbitMQ applies supported policy keys.
- **Operator policy**: protective limits enforced by broker operators on a narrower set of supported parameters, such as TTL or queue length caps.

```mermaid
flowchart TB
    APP[Spring AMQP<br/>QueueBuilder] -->|queue.declare: durable, x-queue-type...| Q[(Queue on RabbitMQ)]
    RP[Regular policy<br/>pattern, priority, definition] -->|Supported dynamic parameters| Q
    OP[Operator policy<br/>resource guardrails] -->|Permitted limits| Q
    Q --> E[Effective configuration<br/>per key and queue type]
    E --> C[Consumer: @RabbitListener]
```

**Selection rule:** If a parameter can be changed via policy and operations needs to tune it post-deployment, **prefer policies**. Lock into Java declarations only identity/structural attributes or settings that do not support policies.

### 1.1. Matrix: What Can Be Changed?

| Attribute | Example | Recommended config place | Can it be changed via policy on an existing queue? |
| --- | --- | --- | --- |
| Queue name | `jobs.email.q` | At queue creation; producer/consumer contract | **No**. Renaming means creating another queue. |
| `durable` | `true` | `QueueBuilder.durable(...)` | **No**. |
| `exclusive` / `autoDelete` | `false` | Queue declaration | **No** via policy. |
| Queue type | `x-queue-type=classic/quorum` | At declaration, or broker/vhost default queue type per supported features | **No**; queue type cannot change in place. |
| Max priority levels of a classic queue | `x-max-priority=5` | Client argument at creation | **No**. |
| Single active consumer | `x-single-active-consumer=true` | Client argument at creation | Do not use regular policy to toggle on already-declared queues. |
| Queue message TTL | `message-ttl=60000` | **Regular policy** | **Yes**, per queue type support; test backlog impact. |
| Queue expiration when unused | `expires=1800000` | **Regular policy** | **Yes**, on supported queue types. |
| Message count or byte limits | `max-length=10000`, `max-length-bytes` | **Regular policy**, optionally operator policy | **Yes**, though changes may trigger drops/rejections. |
| Dead-letter exchange/routing key | `dead-letter-exchange`, `dead-letter-routing-key` | **Regular policy** | **Yes**, per broker support. |
| Overflow strategy | `overflow=reject-publish` | **Regular policy** | **Yes**, depending on queue type and version limits. |
| Quorum delivery limit | `delivery-limit` | Policy suitable for quorum queues | Depends on broker version/features; not applicable to all queue types. |

This table describes **configurability**, not a guarantee that changing a policy leaves data unaffected. For instance, lowering TTL can expire backlogged messages; lowering `max-length` can trigger immediate overflow.

## 2. Why Separate Fixed Attributes from Policies?

Suppose a notification app uses `notifications.email.q`. Initially operations allows messages to wait up to 24 hours. After running in production, the team decides to lower that to 2 hours.

**Hardcoding into the Java declaration:**

```java
@Bean
Queue emailQueue() {
    return QueueBuilder.durable("notifications.email.q")
            .withArgument("x-queue-type", "classic")
            .ttl(86_400_000)
            .build();
}
```

The application sends optional argument `x-message-ttl=86400000` at declaration. When the team edits `ttl(...)` to `7_200_000` and restarts, the broker can respond **`PRECONDITION_FAILED - inequivalent arg`** because the queue already exists with the old argument. Depending on version and declaration equivalence checks, changing client `x-arguments` is not a safe way to tune a live production queue directly.

**Separating mutable policies:**

```java
@Bean
Queue emailQueue() {
    return QueueBuilder.durable("notifications.email.q")
            .withArgument("x-queue-type", "classic")
            .build();
}
```

The application locks in only identity, durability, and queue type. The broker applies TTL via a regular policy, e.g., `{"message-ttl":86400000}`, and operators later update the policy to `{"message-ttl":7200000}` without touching Java code. This reduces friction between application lifecycle and queue administration.

**For clarity, these two `@Bean` snippets are mutually exclusive alternatives** and must not sit side by side in the same Spring context.

### 2.1. Appropriate Ownership Conventions

| Decision type | Responsible owner | Examples |
| --- | --- | --- |
| Application contract | Development team, with architecture review | Queue name, exchange, routing key, queue type. |
| Dynamic business behavior | Development collaborating with operations | TTL, DLX, queue limits, overflow. |
| Vhost-wide resource ceilings | RabbitMQ operations team | Operator policies on `max-length`, `message-ttl` where applicable. |
| Permissions and system security | Platform/security team | Vhosts, configure/write/read permissions, broker hardening. |

Spring AMQP **does not automatically gain authority over broker policies** just because it defines a `Queue` bean. Creating and updating policies is a RabbitMQ administrative operation, typically via CLI, Management UI, or API with corresponding permissions.

## 3. Regular Policies: Patterns, Definitions, and Priorities

A regular policy is a **per-virtual-host** configuration with these components:

| Attribute | Meaning |
| --- | --- |
| `name` | Policy name chosen by operations. |
| `pattern` | Regular expression matching queue/exchange **names**, not routing keys. |
| `definition` | JSON map of **policy keys** and values. |
| `priority` | Number determining which policy wins when multiple regular policies match a resource. |
| `apply-to` | Resource filter: queues, exchanges, or specific queue types. |
| Vhost | Scope of existence; a policy in vhost A does not apply to an identically named queue in vhost B. |

### 3.1. Creating a TTL Policy with RabbitMQ CLI

Practice environment example using Bash syntax:

```bash
rabbitmqctl set_policy jobs-lifecycle \
  '^jobs\.' \
  '{"message-ttl":600000,"max-length":10000}' \
  --priority 10 \
  --apply-to queues
```

For queues like `jobs.image.q` or `jobs.email.q` in the **default vhost** `/`, pattern `^jobs\.` matches the name prefix; the policy sets a 10-minute message TTL and a 10,000-message backlog limit. Run this on the broker/host with `rabbitmqctl` and admin rights. On Windows, JSON quoting/escaping rules differ from Bash; use the Management UI or `rabbitmqadmin` instead of pasting Bash syntax straight into PowerShell.

**Get the key names right:** Client declarations use `x-message-ttl` and `x-max-length`, whereas **policy definitions** use `message-ttl` and `max-length` (no `x-`). A policy with misspelled keys may be rejected or silently fail to behave as expected.

Example DLX policy (only use when `jobs.dlx` already exists with proper permissions):

```bash
rabbitmqctl set_policy jobs-deadletter \
  '^jobs\.deadletter-demo\.' \
  '{"dead-letter-exchange":"jobs.dlx","dead-letter-routing-key":"job.failed"}' \
  --priority 20 \
  --apply-to queues
```

Resources that do not exist yet when a policy is created still receive the policy once declared later. An active consumer is not required for a policy to attach.

### 3.2. Policy Priority Is Not Message Priority

Suppose `jobs.email.q` matches:

| Policy | Pattern | Priority | Definition |
| --- | --- | --- | --- |
| `jobs-default` | `^jobs\.` | 5 | `{"message-ttl":3600000,"max-length":50000}` |
| `jobs-email` | `^jobs\.email\.q$` | 15 | `{"message-ttl":600000}` |

**Only the highest-priority regular policy (15) is selected.** RabbitMQ **does not merge** `max-length` from the priority-5 policy into the priority-15 policy. If the email queue needs both a 10-minute TTL and a 50,000 max-length, put **both** keys in the winning policy's definition.

When two regular policies match with **equal priority**, the winner can be non-deterministic. Do not rely on creation order or longer patterns; assign unique priorities for overlapping groups or design non-overlapping patterns.

**Do not confuse:** policy `priority` only selects the **winning configuration**; it does not give messages higher priority in a classic priority queue. Message priority levels are configured via `x-max-priority` at queue creation, a separate concept.

### 3.3. Updating Policies While the System Runs

You can replace an existing policy's definition by running `set_policy` with the **same name** and full new JSON:

```bash
rabbitmqctl set_policy jobs-lifecycle \
  '^jobs\.' \
  '{"message-ttl":120000,"max-length":5000}' \
  --priority 10 \
  --apply-to queues
```

This lowers TTL from 10 minutes to 2 minutes and max-length from 10,000 to 5,000. The broker applies the updated policy to matching queues—usually fast, though it can take time with many objects or very busy queues.

**Real risks:** lowering TTL can expire waiting messages; lowering max-length can trigger overflow. Inspect current backlogs, review business SLAs, and test in a staging environment before changing production policies.

```mermaid
flowchart TD
    A[Existing queue resource] --> B{Which regular policies match?}
    B -->|None| C[Only client args and defaults apply]
    B -->|Multiple| D[Select highest-priority policy]
    B -->|One| E[Apply that policy's definition]
    D --> E
    E --> F[Evaluate client x-arguments and operator policy per key]
    C --> F
    F --> G[Effective queue behavior]
```

## 4. Precedence: Which Source Decides the Final Value?

This is the most common source of confusion. There are **two distinct comparisons**:

1. **Between regular policies**: which pattern matches, and which policy has the higher `priority`? Only **one** regular policy is selected for a given queue/exchange.
2. **Between configuration sources for the same key**: client `x-arguments`, the selected regular policy, and an operator policy (if any). Rules depend on key and queue type.

### 4.1. Client Arguments vs. Regular Policies

For **many optional arguments**, the value supplied by the client in `queue.declare` takes higher precedence than a regular policy. Suppose a queue was declared with:

```java
@Bean
Queue reportsQueue() {
    return QueueBuilder.durable("jobs.reports.q")
            .withArgument("x-queue-type", "classic")
            .withArgument("x-message-ttl", 300_000)
            .build();
}
```

If a regular policy for `jobs.*` later sets `message-ttl=60000`, do not assume this queue switches to a 60-second TTL. **The client TTL argument can still govern the effective value** (unless constrained by an operator policy). Therefore, to manage TTL via policies, **avoid declaring `x-message-ttl` in the application**.

However, do not overgeneralize that "client arguments always beat every policy key." There are **feature-specific exceptions**; for example:

- RabbitMQ's **queue length** documentation notes cases where both `x-max-length` and `max-length` are set and the lower limit takes effect.
- For certain **streams** or quorum queue `overflow` settings, precedence rules can differ from defaults.
- Keys that do not support policies, like `x-queue-type` and `x-max-priority`, are outside this comparison.

Whenever two sources specify the same key, check the **feature-specific documentation for your exact broker version** and inspect the effective configuration; the cleanest practice remains **giving one primary source ownership of each key**.

### 4.2. Operator Policies Enforce Guardrails

An **operator policy** lets operations impose limits preventing applications from consuming excessive resources. Not every policy key is permitted in an operator policy.

Example operator policy capping `max-length` on `jobs.*` queues at 5,000 messages:

```bash
rabbitmqctl set_operator_policy jobs-safety \
  '^jobs\.' \
  '{"max-length":5000}' \
  --priority 10 \
  --apply-to queues
```

If a regular policy sets `max-length=20000` and the operator policy sets `max-length=5000`, the effective limit is **5,000**. If the application or regular policy requests **1,000** (stricter), the operator policy generally allows that lower value. For many numeric keys, the rule chooses the **more conservative value**, such as the smaller value for TTL, `max-length`, and `max-length-bytes`. For non-numeric keys like `overflow`, the operator policy value can apply directly.

**An operator policy is not a tool to change immutable attributes.** It will not convert a classic queue into a quorum queue, nor add/remove priority levels locked at declaration time.

### 4.3. Scenario Interpretation Table

| Client `x-arguments` | Regular policy | Operator policy | Expected result |
| --- | --- | --- | --- |
| No `x-message-ttl` | `message-ttl=60000` | None | Queue applies 60s TTL if policy matches and queue supports it. |
| `x-message-ttl=300000` | `message-ttl=60000` | None | Under normal TTL precedence, client argument governs; changing regular policy does not produce the intended effect. |
| No `x-max-length` | `max-length=20000` | `max-length=5000` | Operator policy protects queue with a 5,000 cap. |
| No `x-max-length` | `max-length=1000` | `max-length=5000` | 1,000 limit is kept because it is stricter. |
| `x-max-length=1000` | `max-length=20000` | None | Per RabbitMQ queue length docs, the lower limit is chosen. |
| `x-queue-type=classic` | Attempts to set type via policy | Not applicable | Queue type must be set at creation; policy cannot switch queue types. |
| `x-max-priority=5` | Attempts to change priority levels via policy | Not applicable | Classic queue priority levels cannot be altered by policy. |

These figures illustrate **effective value examples**. In live systems, always inspect both **queue arguments** and **effective policy/operator policy**, because keys and queue types can have version-specific exceptions.

### 4.4. Which Keys Are Supported by Operator Policies?

In modern RabbitMQ releases, common operator policy keys on classic/quorum queues include:

| Key | Purpose | Notes |
| --- | --- | --- |
| `message-ttl` | Caps message residence time in the queue. | Consider impact on existing backlog. |
| `expires` | Caps queue inactivity lifetime. | Suitable for temporary queues on supported queue types. |
| `max-length` | Caps waiting message count per queue-type semantics. | Can cause overflow/drops/rejections. |
| `max-length-bytes` | Caps total message body bytes. | Not total broker memory usage. |
| `overflow` | Selects behavior at the length limit. | Valid values/support vary by queue type. |
| `delivery-limit` | Caps failed redeliveries on quorum queues. | Not generally applicable to classic queues. |

Do not put `dead-letter-exchange`, `x-queue-type`, or `x-max-priority` into an operator policy expecting RabbitMQ to accept them. **Regular policies** cover a broader set of keys; operator policies are intentionally restricted to avoid unexpectedly altering application semantics.

## 5. Fixed Attributes: What Cannot Change After Declaration?

Attributes fixed at queue creation are tied to the structural nature of the resource:

| Attribute | Why must it be decided upfront? | If you need to change it |
| --- | --- | --- |
| Queue name | It is the identifier referenced by consumers, publishers, and bindings. | Create a new queue and migrate routing/consumers. |
| `durable` | Defines persistence and lifecycle of the queue definition. | Create a new queue with the desired durability. |
| `exclusive` | Ties queue access to the declaring connection. | Create a new queue; cannot be changed by policy. |
| `autoDelete` | Defines auto-deletion tied to consumer lifecycle. | Create a new queue; watch existing data carefully. |
| `x-queue-type` | Determines queue architecture, storage, and internal engine. | Migrate from classic to quorum/stream via a migration plan. |
| `x-max-priority` | Structural priority buckets of a classic priority queue. | Create a new queue with the new bucket count. |
| `x-single-active-consumer` | Active-consumer selection mode on the queue. | Treat as a creation-time setting; migrate cleanly if needed. |

RabbitMQ compares attributes when multiple clients declare the same queue. If an inequivalent difference exists, the broker closes the channel with `PRECONDITION_FAILED` (AMQP code `406`).

Example:

```java
// First time:
QueueBuilder.durable("jobs.image.q")
        .withArgument("x-queue-type", "classic")
        .build();

// Later, same name, wanting to change queue type:
QueueBuilder.durable("jobs.image.q")
        .withArgument("x-queue-type", "quorum")
        .build();
```

These two declarations **are not an in-place queue upgrade**. For an existing queue, changing queue type requires a real migration plan. Some brokers have a default queue type or settings relaxing equivalence checks in narrow cases; **never rely on such exceptions for production migrations**.

### 5.1. A Quorum Queue Is Not Just a Classic Queue + `x-queue-type`

Quorum queues use Raft replication/quorum and differ in confirmations, overflow, redelivery, dead-lettering, and resource footprint. Do not assume that:

- Every argument supported on classic queues works identically on quorum queues;
- A queue holding messages automatically migrates data on a type change;
- A policy designed for classic queues has the exact same semantics on quorum queues.

When switching queue types, test publishing/consuming with `RabbitTemplate`, `@RabbitListener`, ACK/NACK, DLQ, retries, and connection drops against the target broker.

## 6. Designing Spring AMQP Topology So Policies Operate Independently

Suppose an image-processing system submits `image.resize` jobs. The application owns queue type, exchange names, routing keys, and bindings; operations owns TTL, backlog limits, and DLX via policies.

```mermaid
flowchart LR
    P[Spring producer] -->|image.resize| EX[Direct exchange<br/>jobs.commands.x]
    EX -->|image.resize| Q[(jobs.image.q<br/>quorum queue)]
    Q --> L[@RabbitListener worker]
    Q -->|dead-lettering via policy| DX[jobs.dlx]
    DX -->|image.failed| DQ[(jobs.image.dead.q)]
```

### 6.1. Java Configuration Locks In Topology Only

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JobTopologyConfig {
    @Bean
    DirectExchange jobCommandsExchange() {
        return ExchangeBuilder.directExchange("jobs.commands.x")
                .durable(true)
                .build();
    }

    @Bean
    Queue jobImageQueue() {
        return QueueBuilder.durable("jobs.image.q")
                .withArgument("x-queue-type", "quorum")
                // Do not hardcode x-message-ttl, x-max-length,
                // or x-dead-letter-exchange if managed by policy.
                .build();
    }

    @Bean
    Binding jobImageBinding(
            @Qualifier("jobImageQueue") Queue queue,
            @Qualifier("jobCommandsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("image.resize");
    }

    @Bean
    DirectExchange jobDeadLetterExchange() {
        return ExchangeBuilder.directExchange("jobs.dlx")
                .durable(true)
                .build();
    }

    @Bean
    Queue jobDeadLetterQueue() {
        return QueueBuilder.durable("jobs.image.dead.q")
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    Binding jobDeadLetterBinding(
            @Qualifier("jobDeadLetterQueue") Queue queue,
            @Qualifier("jobDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("image.failed");
    }
}
```

**Boundary of responsibility:** The `Queue` bean declares the core queue structure; a regular policy configures TTL/DLX and dynamic parameters. `RabbitAdmin` typically auto-declares queue/exchange/binding beans when Spring AMQP connects with sufficient permissions. Policies are created separately on the broker using admin tools; the Java beans above **do not create policies**.

### 6.2. Policy for the Main Queue

In a dedicated test environment, this policy can be created **before or after the queue is declared**. The pattern is anchored to the exact queue name to avoid hitting the DLQ:

```bash
rabbitmqctl set_policy image-jobs \
  '^jobs\.image\.q$' \
  '{"message-ttl":600000,"max-length":10000,"dead-letter-exchange":"jobs.dlx","dead-letter-routing-key":"image.failed"}' \
  --priority 20 \
  --apply-to queues
```

Note the values:

- `message-ttl=600000` is 10 minutes, in milliseconds.
- `max-length=10000` caps count according to queue-type semantics.
- `dead-letter-exchange` is an exchange name that **already exists** or must exist when messages are dead-lettered.
- `dead-letter-routing-key` sets the key routing messages into the DLQ.

The pattern `^jobs\.image\.q$` does not match `jobs.image.dead.q`, avoiding accidentally assigning a DLX onto the dead-letter queue itself and forming a dead-letter loop.

### 6.3. Producer and Consumer Do Not Need to Know Where the Policy Lives

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class ResizeJobPublisher {
    private final RabbitTemplate template;

    ResizeJobPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void submit(String imageId) {
        template.convertAndSend(
                "jobs.commands.x", "image.resize", imageId);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ResizeJobListener {
    @RabbitListener(queues = "jobs.image.q")
    public void handle(String imageId) {
        // Demo: look up image data by imageId, process with idempotency.
        System.out.println("Resize image: " + imageId);
    }
}
```

For production applications, use structured message schemas and business IDs to prevent duplicate execution; when a listener fails, retries, ACK/NACK, and requeue behavior must still be configured **explicitly**. Adding a DLX policy does not mean every exception automatically lands in the DLQ.

## 7. Dynamic Policies Can Still Alter Business Behavior

Policies let you adjust settings without redeploying Java code, yet **dynamic does not mean harmless**. A new value can drop messages sitting in the queue, change how the broker confirms publishes, or affect active consumers.

### 7.1. Changing Message TTL on a Queue with a Backlog

Suppose `jobs.image.q` holds 8,000 waiting messages, some already queued for 7 minutes. The old policy set a 10-minute TTL; the new policy lowers it to 2 minutes.

Once the new policy takes effect, messages that have waited too long become eligible to expire and are dropped or dead-lettered per configuration. **There is no guarantee all expired messages are purged from memory/disk instantaneously:**

- RabbitMQ may process expiration when messages reach an appropriate position in the queue or when the queue processes the policy update.
- Exact behavior depends on queue type, TTL kind (per-message vs. per-queue), and broker version.
- Expired messages may still appear briefly in queue stats even though they will not be delivered to consumers.

If dropping uncompleted work is critical, treat lowering TTL as a **data-retention rule change**, with monitoring and backlog handling prepared.

**Distinction:** `message-ttl` limits how long *messages* stay in a queue; `expires` limits how long an *unused queue* survives under broker rules. Do not apply `expires` carelessly to queues holding work that must be preserved.

### 7.2. Lowering `max-length` and Choosing Overflow

Suppose a queue currently holds 7,000 ready messages and operations lowers the cap from 10,000 to 5,000. The broker handles the excess according to policy and queue type.

| Overflow strategy | General effect | Watch out for |
| --- | --- | --- |
| `drop-head` | Evicts or dead-letters older messages at the head to make room for new ones. | Risk of losing older work if no DLX or recovery path exists. |
| `reject-publish` | Rejects new publishes once the queue hits the limit. | Requires publisher confirms and NACK handling in the producer. |
| `reject-publish-dlx` | Rejects publishes and dead-letters new messages where supported by queue type. | Support and semantics vary by version and queue type. |

When publishing to **multiple queues**, one queue rejecting due to overflow does not mean the other queues rejected it too. The producer may receive a NACK even though some queues accepted the message. Producer retry strategies must therefore account for idempotency and partial acceptance across subscribers.

Example separate policy for a practice queue explicitly using `reject-publish`:

```bash
rabbitmqctl set_policy bounded-test \
  '^lab\.bounded\.q$' \
  '{"max-length":100,"overflow":"reject-publish"}' \
  --priority 30 \
  --apply-to queues
```

Testing requires enabling publisher confirms and observing confirm callbacks to detect rejected publishes. Never treat overflow as "free load shedding" unless rejecting messages is acceptable to the business.

### 7.3. Changing the Dead-Letter Exchange and Retries

A regular policy can update `dead-letter-exchange` for a group of queues supporting the feature. However, if a queue declared `x-dead-letter-exchange` in code and client arguments take precedence, a new policy **will not change the actual target** as operations expects.

Even when the policy applies cleanly, remember to:

1. Create the target exchange and binding before dead-letter routing happens.
2. Verify which queue types support the setting and have proper permissions.
3. Check how listeners handle errors with `requeue`; messages continuously requeued will not necessarily reach the DLX.
4. Avoid DLX cycles bouncing messages endlessly across queues.
5. Ensure monitoring, alerting, investigation workflows, and controlled DLQ replay are in place.

**Changing a policy does not create an atomic transaction across producer, broker, consumer, and database.** Publisher confirms, consumer ACKs, and business transactions must still be engineered independently.

## 8. Inspect Effective Policies Instead of Only Reading Config Files

A policy existing on the broker **does not guarantee** it applies to the queue you care about. The mismatch could stem from the wrong vhost, regex pattern, `apply-to`, priority, or client arguments / operator policies overriding it.

### 8.1. Checking Policies per Virtual Host

Command from RabbitMQ documentation for the default vhost:

```bash
rabbitmqctl --vhost "/" list_policies --formatter=pretty_table
```

With `rabbitmqadmin` versions supporting the `policies` command group:

```bash
rabbitmqadmin --vhost "/" policies list_in
```

Check a specific queue name with RabbitMQ Admin CLI v2:

```bash
rabbitmqadmin --vhost "/" policies list_matching_object \
  --name "jobs.image.q" \
  --type "queues"
```

In the RabbitMQ Management UI, go to **Admin → Policies** to inspect regular/operator policies, then open **Queues and Streams → target queue** to see the arguments and active policy attached to that queue. Menu labels can vary across management plugin versions.

### 8.2. Effective Value Investigation Checklist

| What to check | Why? |
| --- | --- |
| Queue and policy vhost | Different vhosts can share identical queue names with completely separate policies. |
| Regex `pattern` | Patterns match **queue names**, not message routing keys. |
| `apply-to` | Policy may target only exchanges or a different queue type. |
| Policy `priority` | A higher-priority policy may be shadowing the one you edited. |
| Full `definition` | Only keys present in the winning policy's definition apply. |
| Client `x-arguments` | Hardcoded TTL/DLX may still override regular policy settings. |
| Operator policies | Resource guardrails may cap numeric limits below policy values. |
| Queue type and broker version | Keys do not behave identically across classic/quorum/stream queues. |
| Queue metrics and logs | Did the updated policy actually affect backlog, TTL, overflow, or DLQ? |

**Analysis example:** You have a `jobs-lifecycle` policy with `message-ttl=60000`, yet the dashboard still shows messages older than 60 seconds. Do not jump to blaming RabbitMQ for ignoring the policy. Check which policy actually matched the queue, whether a client argument overrides TTL, where the messages sit in the queue, how the broker sweeps expirations, and whether stats have refreshed.

## 9. Safe Policy Change Process in Production

Even a simple change like lowering TTL can impact live data. For critical queues, manage policies as version-controlled, peer-reviewed infrastructure configuration.

```mermaid
flowchart TD
    R[Propose policy change] --> I[Capture baseline: policies, args, metrics, backlog]
    I --> D[Assess impact on TTL, overflow, DLX, delivery]
    D --> T[Test on staging with same queue type]
    T --> C{Results meet expectations?}
    C -->|No| F[Adjust policy and retest]
    F --> T
    C -->|Yes| P[Apply with control in production]
    P --> O[Monitor effective values, alerts, and message flow]
    O --> G{Any anomalies?}
    G -->|Yes| B[Apply prepared rollback config]
    G -->|No| K[Record new baseline]
```

Before deploying, record these details:

| Item | Example |
| --- | --- |
| Affected queue / group | `^jobs\.image\.q$` instead of `.*` |
| Broker version / queue type | Specific RabbitMQ release line; `quorum` queue |
| Current effective values | `message-ttl=600000`, `max-length=10000` |
| Desired values | `message-ttl=300000`, `max-length=8000` |
| Backlog and ingress/egress rates | `ready=4000`, `unacked=150`, publish/ACK rates |
| Risk | Some existing queued messages may expire after change |
| Monitoring signals | DLQ count, publisher NACKs, consumer errors, queue depth |
| Rollback | Complete previous policy definition, priority, pattern, and apply-to |

### 9.1. Rolling Back a Policy Does Not Restore Lost Messages

If lowering TTL from 10 minutes to 2 minutes causes 1,000 messages to expire, setting TTL back to 10 minutes **does not bring back** the 1,000 purged messages. The same holds when overflow drops messages.

Therefore, rollbacks for critical workloads must pair with business recovery options: original source data to regenerate tasks, dead-letter queues, event logs, transactional outboxes, or audit records. Never promise that rolling back a policy automatically undoes every side effect.

### 9.2. When Do You Need a Migration Instead of a Policy Change?

Suppose `orders.commands.q` is currently classic and new requirements demand quorum queue node-fault tolerance. That is a **queue type** change, not a dynamic parameter:

1. Declare a new queue `orders.commands.quorum.q` with `x-queue-type=quorum`.
2. Design updated routing and plan how publishers and consumers transition to the new queue.
3. Drain or handle messages remaining in the old queue, enforcing ID-based deduplication during any overlap window.
4. Verify ACKs, retries, DLX, consumer recovery, and broker failovers on the new queue.
5. Monitor backlogs until the old queue can be safely decommissioned.

Never edit `QueueBuilder` on the same name from classic to quorum and delete the old queue upon hitting `PRECONDITION_FAILED`: you risk losing unacked work or causing downtime.

## 10. Common Errors and Root-Cause Diagnostics

| Symptom | Likely cause | Check steps |
| --- | --- | --- |
| Updated policy, yet TTL did not change | Client `x-message-ttl` still governs, or policy did not match. | Inspect arguments, pattern, priority, vhost, and effective policy. |
| Policy for `jobs.*` misses target queue | Wrong regex pattern or confused with routing key. | Fix regex; use `^jobs\.` for prefix, `^jobs\.image\.q$` for exact name. |
| Policy lacks expected `max-length` | A higher-priority regular policy is winning. | List policies and combine required keys into the winning policy. |
| Operator policy config rejected | Operator policy does not support that key. | Check supported keys for your queue type and broker version. |
| Policy appears active, yet broker rejects declare | App altered immutable attribute or inequivalent client argument. | Inspect `PRECONDITION_FAILED` error and compare actual queue declarations. |
| Queue depth suddenly drops | Shortened TTL, lowered `max-length`, or overflow drop. | Inspect policy changes, DLX, and expired/dead-letter metrics. |
| Publishes get NACKs after setting `max-length` | `overflow=reject-publish` or queue cap reached. | Check confirm callbacks, ready count, and overflow policy. |
| Failed messages do not reach DLQ | Listener requeues, wrong DLX binding, missing permissions, or precedence override. | Inspect ACK/NACK/requeue, effective DLX, and target queue. |
| Policy has right name but no effect | Created in wrong vhost or wrong `apply-to`. | Compare vhost/queue type, pattern, and matching policy list. |
| Policy update takes time to show in metrics | Broker propagation time, busy queue, or metrics refresh interval. | Check logs, metrics, wait briefly, and verify effective configuration. |

## 11. Practice Labs

Test only in a dedicated practice vhost/queues. Changes to TTL, overflow, and queue expiration can delete or reject messages; never experiment on production queues holding live business data.

### Lab 1 — Letting a Policy Manage TTL

Create `lab.policy.email.q` using `QueueBuilder.durable(...)` **without setting `x-message-ttl`**. Use `rabbitmqctl set_policy` to create a policy with pattern `^lab\.policy\.email\.q$` and `message-ttl=60000`. Publish messages with `RabbitTemplate`, pause the consumer, and observe TTL under broker rules. Change the policy TTL to 10,000 ms without editing Java code. Record the effective policy and backlog.

### Lab 2 — Showing How Client Arguments Block TTL Changes

In a clean setup, create another queue `lab.policy.hardcoded.q` with `x-message-ttl=120000` directly in `QueueBuilder`. Create a regular policy setting `message-ttl=30000`. Observe the effective value on your broker. Update the policy and explain why hardcoding parameters on the client can block operations from making expected adjustments.

### Lab 3 — Policy Priority

Create two policies matching the same queue: Policy A (priority 5) with `message-ttl` and `max-length`, and Policy B (priority 10) with only `message-ttl`. Confirm Policy B wins and `max-length` from A **does not automatically merge** into B. Update Policy B's definition to include both keys and verify again.

### Lab 4 — Operator Policy Guardrails

In a practice environment with admin privileges, create a regular policy `max-length=10000`, then an operator policy `max-length=2000` for the same queue. Check the effective limit. Change the regular policy to `max-length=1000` and explain why the lower limit still applies. Observe the impact on backlog to reinforce that this is a resource guardrail, not message prioritization.

### Lab 5 — Immutable Attributes

Declare `lab.policy.classic.q` with `x-queue-type=classic`. In a test code branch, try declaring the same name with `x-queue-type=quorum`. Analyze `PRECONDITION_FAILED` and design a plan to create a new queue. Do not delete the old queue while messages remain; clean up lab resources cleanly afterward.

### Lab 6 — Overflow and Publisher Confirms

Create a dedicated queue `lab.bounded.q` with policy `max-length=5` and `overflow=reject-publish`. Pause the consumer and send 10 messages with distinct IDs. Enable publisher confirms and callbacks to detect rejected publishes. Compare ready message count against confirmed publishes; explain why applications need NACK handling and deduplication IDs when retrying.

### Lab 7 — Safely Switching DLX

Create a DLX and DLQ with a regular policy pointing dead-lettering to those declared resources. Push a failing message through a retry/reject flow with `requeue=false` and inspect the DLQ. Then update the policy to point to a second test DLX and verify routing actually shifts. Note that a queue with a hardcoded `x-dead-letter-exchange` may follow different precedence than one managed purely by policy.

### Review Questions

1. What is the difference between a regular policy's `priority` and a classic queue's `x-max-priority`?
2. Two regular policies match the same queue with different priorities: does the broker automatically merge all keys?
3. Why should you avoid hardcoding TTL and DLX in `QueueBuilder` when runtime tuning is needed?
4. Can an operator policy convert a queue type from classic to quorum?
5. For `max-length`, why should you inspect queue arguments, regular policies, operator policies, and feature documentation together?
6. Does lowering message TTL affect existing messages in the queue or only newly arriving ones?
7. If you roll back TTL after some messages have already expired, do those messages reappear?
8. When encountering `PRECONDITION_FAILED` after an application upgrade, why can immediately deleting the queue cause data loss?
9. Why might a correctly applied policy still fail to deliver messages to a DLQ?
10. Why do runtime-updatable policies still require staging tests and metric monitoring?

## 12. Official Documentation

- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): regular/operator policies, matching, priority, precedence, updates, and vhost administration.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declarations, mutable/immutable optional arguments, queue types, precedence.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): `message-ttl`, `expires`, and considerations when applying TTL to backlogged queues.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, overflow, impact on publishers.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): selecting DLX via policies and dead-letter mechanics.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): differences from classic queues and constraints when changing queue types.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, `RabbitAdmin`, exchange and binding declarations.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html#template-confirms): tracking publishes with `RabbitTemplate`.

**Key takeaway:** Treat queue declarations as the place to lock in **structure**, regular policies as the tool for **tunable behavior**, and operator policies as **operational guardrails** on supported keys. Because each source has distinct precedence rules, always verify **effective configuration** per key and queue type. Policy updates cannot make an immutable attribute mutable; whenever you must change queue type, durability, or priority level count, plan a full migration protecting backlogs, ACKs, retries, DLQs, and observability.
