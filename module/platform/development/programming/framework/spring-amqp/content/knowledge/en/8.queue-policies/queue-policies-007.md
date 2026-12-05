# Policies, Operator Policies, and Application-Declared x-Arguments

When creating a queue in RabbitMQ, a Spring AMQP application can configure attributes such as message lifetime, dead-letter exchange, or queue length limits using **optional arguments** (often called `x-arguments`). However, hardcoding every limit in Java code means operational adjustments can require code edits, redeployments, and sometimes resolving conflicts when redeclaring existing queues.

RabbitMQ provides **policies** to manage many attributes from the broker side and **operator policies** so operators can enforce system-protection limits. Because all three configuration sources can target the same queue, you must understand their **precedence order**, **scope of application**, and **which attributes can change after a queue is created**.

This lesson belongs to the **Queue Policies** chapter of the **SPRING_AMQP** module. In the hands-on example, Spring Boot uses `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to send and receive messages; RabbitMQ policies control TTL, dead-lettering, and queue limits. Delivery confirmations, retries, transactions, and observability are placed in their proper roles to build reliable asynchronous processing.

After this lesson, you will be able to:

- Distinguish application-declared queue settings from regular policies and operator policies.
- Map equivalent configuration names across both places: `x-message-ttl` in Java and `message-ttl` in policies.
- Predict effective attributes when x-arguments, policies, and operator policies conflict.
- Use regex patterns and priorities to apply targeted policies without affecting unintended queues.
- Declare Spring AMQP topology, update policies on the broker, and observe the impact.
- Diagnose common errors: failed queue redeclarations, messages not dead-lettering, unexpected TTLs, and wrong vhosts.

## 1. Why Does RabbitMQ Have Multiple Queue Configuration Layers?

Suppose an order-management system publishes `order.created` events to `orders.created.q`. Developers want messages to live at most two minutes; operations wants the ability to lower it to one minute under heavy load; cluster admins want to enforce a 50,000-message ceiling so no single queue exhausts broker resources.

If you only use Java code:

```java
@Bean
Queue createdQueue() {
    return QueueBuilder.durable("orders.created.q")
            .withArgument("x-message-ttl", 120_000)
            .withArgument("x-max-length", 50_000)
            .build();
}
```

then these parameters become **client-declared arguments at queue creation time**. Modifying them later is not as simple as tweaking a config variable: RabbitMQ can reject redeclaring the same queue name with incompatible attributes.

A more flexible approach is separating responsibilities:

| Source | Typically managed by | Purpose |
|---|---|---|
| **Client x-arguments** | Application development team | Choices tied directly to queue declaration in code |
| **Regular policy** | Application owner or broker operations | Tuning policy-supported attributes by resource name |
| **Operator policy** | RabbitMQ platform administrators | Guardrails, resource protection, and cluster-wide operational rules |

All three sources affect the broker, yet they are **not three Spring Boot config files**. Policies are stored and managed inside RabbitMQ; the application simply creates the right queue and holds permissions to access it.

```mermaid
flowchart TD
    APP["Spring Boot / RabbitAdmin<br/>Queue + x-arguments"] --> BR["RabbitMQ queue declaration"]
    P["Regular policy<br/>pattern + priority + definition"] --> EF["Compute effective config"]
    O["Operator policy<br/>operator-enforced limits"] --> EF
    BR --> EF
    EF --> Q[("orders.created.q")]
    PUB["RabbitTemplate"] --> EX{"orders.events"}
    EX -->|"order.created"| Q
    Q --> CON["@RabbitListener"]
```

The diagram shows the sources shaping a queue's **effective configuration**. Message flow remains `producer → exchange → binding → queue → consumer`.

## 2. Client x-Arguments: Configured at Queue Declaration Time

In AMQP 0-9-1, when declaring a queue, a client sends its name, flags like `durable`, `exclusive`, and `auto-delete`, and an *arguments* table. RabbitMQ uses many optional `x-`-prefixed keys in this table.

With Spring AMQP, you can declare arguments via `QueueBuilder`:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue ordersQueueWithArguments() {
    return QueueBuilder.durable("orders.args-example.q")
            .withArgument("x-message-ttl", 120_000)
            .withArgument("x-dead-letter-exchange", "orders.dlx")
            .withArgument("x-dead-letter-routing-key", "orders.expired")
            .build();
}
```

Meaning:

- `x-message-ttl`: maximum message lifetime in the queue in milliseconds, governed by RabbitMQ TTL rules.
- `x-dead-letter-exchange`: exchange to which eligible dead-lettered messages are forwarded.
- `x-dead-letter-routing-key`: routing key used when forwarding to the DLX; if omitted, the broker follows rules preserving the original routing key where applicable.
- `x-max-length`: caps queue message count, with nuances regarding ready vs. unacknowledged messages and overflow behavior.

### 2.1. Advantages and Limitations

The advantage of x-arguments is declaring options explicitly alongside topology; this is convenient when an attribute is intrinsic to the queue and controlled by application deployments.

Limitations to note:

1. Many optional arguments become attributes subject to **declaration equivalence**. Redeclaring the same queue name with changed arguments can return `PRECONDITION_FAILED`.
2. Hardcoding in application code makes adjusting TTL, DLX, or limits in operations inflexible.
3. Certain attributes such as **queue type** (`x-queue-type: quorum`) must be chosen at queue declaration time; you cannot expect a policy to convert an existing classic queue holding data directly into a quorum queue.
4. Not all optional arguments support policies. Verify support for each key and RabbitMQ version.

**Rule of thumb:** when an attribute is supported by RabbitMQ policies and may need operational adjustment, prefer policies. Attributes valid only at creation time remain managed via topology/deployment.

## 3. Regular Policies: Broker-Side Configuration Management

A **regular policy** is a configuration resource within a RabbitMQ **virtual host (vhost)**. It has at least these fields:

| Attribute | Meaning | Example |
|---|---|---|
| Name | Policy identifier within the vhost | `orders-retention` |
| Pattern | Regular expression matching queue/exchange **names** | `^orders[.]` |
| Apply-to | Target resource type | `queues` |
| Priority | Precedence when multiple policies match | `10` |
| Definition | Map of policy keys and values | `{"message-ttl":60000}` |

For example, pattern `^orders[.]` matches queues starting with `orders.`, such as `orders.created.q`, `orders.cancelled.q`, and `orders.retry.q`. It does not inspect message routing keys.

### 3.1. Creating a Policy with rabbitmqctl

On a host/container with RabbitMQ CLI and appropriate admin permissions, declare:

```bash
rabbitmqctl set_policy -p / --apply-to queues --priority 10 orders-retention '^orders[.]' '{"message-ttl":60000}'
```

Explanation:

- `-p /`: default vhost in this example; other environments must specify the application's actual vhost.
- `--apply-to queues`: applies only to queues, avoiding unintended effects on exchanges.
- `--priority 10`: precedence level when multiple regular policies match.
- `orders-retention`: policy name.
- `^orders[.]`: regex matching queue names starting with `orders.`.
- `{"message-ttl":60000}`: 60-second TTL; policy keys **do not have the `x-` prefix**.

> The example syntax uses Unix shell quoting. When running from PowerShell, CMD, or Docker exec, JSON quoting depends on how the shell passes arguments. Verify the JSON string received before blaming RabbitMQ.

List existing policies:

```bash
rabbitmqctl list_policies -p /
```

Clear the policy once the lab is finished:

```bash
rabbitmqctl clear_policy -p / orders-retention
```

Clearing a policy does not delete the queue. It changes the active configuration source; **how messages already sitting in the queue behave can depend on the attribute, queue type, and timing of the policy change**.

### 3.2. Policies Can Change Dynamically, but Not Everything Adjusts Instantly

Updating a policy does not require modifying Java queue beans, but that does not mean every attribute shifts immediately through the same mechanism. For example:

- TTL has its own expiration and message-removal rules; changing a policy may make existing messages eligible to expire.
- Dead-lettering requires an existing DLX, valid binding, and an eligible target queue.
- Some attributes are fixed at queue creation or take effect only under queue-type-specific conditions.
- Setting a policy does not create queues, exchanges/bindings, or fix connection/permission errors.

When modifying policies on queues holding many messages, understand the potential for DLQ bursts, message eviction, or added broker load before applying in production.

## 4. When Multiple Regular Policies Match: Priority

Suppose two regular policies exist in the same vhost:

| Policy | Pattern | Priority | Definition |
|---|---|---:|---|
| `all-orders` | `^orders[.]` | 10 | `{"message-ttl":60000}` |
| `created-orders` | `^orders[.]created[.]q$` | 20 | `{"max-length":10000}` |

Queue `orders.created.q` matches **both** patterns. RabbitMQ picks the **regular policy with the higher priority** (20) for that queue. **It does not automatically merge definitions from two regular policies into one combined config.**

This leads to a common mistake: operations adds a higher-priority policy specifying `max-length` and assumes the queue still inherits `message-ttl` from the lower-priority policy. The right approach is to include all needed keys in the **winning policy** or redesign the patterns/priorities.

Example:

```bash
rabbitmqctl set_policy -p / --apply-to queues --priority 20 created-orders '^orders[.]created[.]q$' '{"message-ttl":60000,"max-length":10000}'
```

Within the same policy tier, avoid having two policies with equal priority matching the same pattern, as the selected effective policy may defy operational expectations. Choose priorities and regexes so the winner is unambiguous.

**Do not confuse policy priority with message processing order.** Policy priority only selects which configuration definition applies; it is not AMQP message priority.

## 5. Operator Policies: Operator-Enforced Guardrails

An **operator policy** is used by RabbitMQ administrators to constrain how queues/exchanges consume resources or to enforce broker-supported limits. An operator policy has a name, pattern, scope, priority, and definition similar to a regular policy, but operates at the **limit-enforcement layer**.

For example, a platform team can require queues matching `orders.*` to retain no more than 50,000 messages:

```bash
rabbitmqctl set_operator_policy -p / --apply-to queues --priority 10 orders-guardrails '^orders[.]' '{"max-length":50000}'
```

Inspect operator policies:

```bash
rabbitmqctl list_operator_policies -p /
```

Clear the demo policy when done with the lab:

```bash
rabbitmqctl clear_operator_policy -p / orders-guardrails
```

These commands require appropriate permissions. A standard application user granted publish/consume permissions is not necessarily allowed to manage policies or operator policies.

Operator policies **are not a way to attach arbitrary `x-arguments` on the broker**. RabbitMQ supports only a specific set of keys, resource types, and rules per version. For supported numeric limits, operator policies are designed to impose protective ceilings, typically by selecting the **smaller/stricter value** relative to client or regular policy settings.

### 5.1. Why Do Operator Policies Matter?

Suppose a team deploys an application with `x-max-length: 1000000`. The team's regular policy specifies `max-length: 100000`. Without an operator policy, the client-declared x-argument would beat the regular policy. Cluster admins want no queue in this group to exceed 50,000 messages. An operator policy enforces that global guardrail.

This creates clear boundaries of responsibility:

- The application team decides business characteristics and appropriate defaults.
- Operations tunes settings centrally via regular policies.
- Broker admins enforce safety caps via operator policies for supported keys.

Do not use operator policies to silently mask unreasonable application configs without communication: discrepancies between expected and effective values can confuse developers when messages expire, overflow, or dead-letter.

## 6. Precedence Order Between x-Arguments, Regular Policies, and Operator Policies

This is the single most important concept in this lesson.

### 6.1. General Rules

1. Among **regular policies** matching the same resource, the one with higher priority wins.
2. Among **operator policies** matching a resource, the one with higher priority wins according to operator policy rules.
3. If the same key is declared in both **client x-arguments** and a **regular policy**, the client value generally **takes precedence over** the regular policy value.
4. **Operator policies** can enforce constraints over client/regular policy configs for supported keys. For numeric limits, RabbitMQ applies protective enforcement, typically taking the **smaller value**.
5. When neither an x-argument nor a policy sets a key, RabbitMQ's defaults and queue-type/version defaults apply.

These are rules for **effective configuration**, and do not imply every key can appear in all three sources. Individual keys have their own support and mutability rules.

### 6.2. TTL Conflict Example

Suppose RabbitMQ supports `message-ttl` across these configs. Queue `orders.created.q` receives the following settings:

| Source | Key | Value |
|---|---|---:|
| Client x-arguments | `x-message-ttl` | 120,000 ms |
| Regular policy | `message-ttl` | 60,000 ms |
| Operator policy | `message-ttl` | 30,000 ms |

Outcome:

- **Regular policy only:** 60-second TTL.
- **Client x-argument + regular policy:** client TTL wins at 120 seconds (because client beats regular policy for the same key).
- **All three:** operator policy enforces the 30-second cap via minimum-limit rules for this supported attribute; effective TTL is 30 seconds.

```mermaid
flowchart TD
    A["Client x-message-ttl = 120s"] --> B{"Operator policy<br/>message-ttl = 30s exists?"}
    P["Regular policy<br/>message-ttl = 60s"] --> C["Client beats regular policy<br/>baseline = 120s"]
    A --> C
    C --> B
    B -->|"Yes; numeric cap"| D["Effective TTL: 30s"]
    B -->|"No"| E["Effective TTL: 120s"]
```

This illustrates a **conflict on the same key**. Non-conflicting keys can still come from different sources: a regular policy supplying DLX, client arguments supplying a queue-specific flag, and an operator policy enforcing a length cap. Always inspect **each effective key** when troubleshooting.

### 6.3. Quick Decision Table

| Scenario | Expected outcome |
|---|---|
| No x-argument; one regular policy matches | Policy value applies if supported by key |
| x-argument and regular policy set the same key | Client-declared value usually wins |
| Two regular policies match | Only the higher-priority policy wins; they do not merge |
| Regular policy and operator policy both match | Operator policy enforces supported constraints |
| Client sets a large limit, operator sets a small limit | Effective value may be the smaller cap per numeric-key rules |
| No policies match the queue | Client x-arguments and broker defaults apply |
| Operator policy removed | Reverts to x-arguments, regular policy, and defaults; does not recreate the queue |
| Client changes an attribute requiring declaration equivalence on an existing queue | Broker may reject; policies do not resolve declaration conflicts |

Specifically avoid assuming that **operator policies overwrite configs in a "last write wins" fashion for every key**. Several numeric limits take the smaller value; some keys do not support operator policies; attributes immutable after queue creation require separate migration strategies.

## 7. Key Mapping Reference: Policies vs. x-Arguments

Many attributes use different names between the client optional arguments table and policy definitions:

| Purpose | Client x-argument | Regular policy definition | Notes |
|---|---|---|---|
| Message TTL in queue | `x-message-ttl` | `message-ttl` | Units in milliseconds |
| Queue expiration when unused per broker rules | `x-expires` | `expires` | **Queue TTL**, distinct from message TTL |
| Set dead-letter exchange | `x-dead-letter-exchange` | `dead-letter-exchange` | DLX must exist and be bound |
| Override routing key on dead-letter | `x-dead-letter-routing-key` | `dead-letter-routing-key` | Must match target binding |
| Cap message count in queue | `x-max-length` | `max-length` | Check overflow behavior |
| Cap total message bytes in queue | `x-max-length-bytes` | `max-length-bytes` | Units in bytes |
| Behavior when queue exceeds limit | `x-overflow` | `overflow` | Supported values depend on queue type |
| Cap delivery attempts (queue type/version dependent) | `x-delivery-limit` | `delivery-limit` | Especially relevant for quorum queues |
| Queue type | `x-queue-type` | **Do not use regular policy to switch queue type** | Classic/quorum/stream have separate constraints |
| Single active consumer | `x-single-active-consumer` | **Not a general policy key** | Must be declared per broker support |

Not every key above supports **operator policies**, nor does every queue type support the same values. For critical features, confirm against your specific RabbitMQ version and queue type.

### 7.1. Message TTL vs. Queue Expiration

Two easily confused concepts:

- **Message TTL** (`message-ttl`): messages have a limited lifetime **while waiting in the queue**. Expiration under broker rules can drop or dead-letter them. This is not an execution timeout for Java consumer methods.
- **Queue expiration** (`expires`): the queue is deleted after remaining unused under RabbitMQ's inactivity rules; this is not a way to purge individual overdue messages.

For instance, setting `expires: 60000` does not mean every message inside expires after one minute. It means **the queue itself** can be deleted once unused conditions are satisfied.

### 7.2. Queue Type and Immutable Arguments

Some attributes must be locked in **at queue creation time**. For example:

```java
QueueBuilder.durable("orders.important.q")
        .withArgument("x-queue-type", "quorum")
        .build();
```

If `orders.important.q` already exists as a classic queue, editing this bean or applying a policy will not convert it into a quorum queue. Changing queue type requires planning a migration, coordinating producers/consumers, moving or replaying messages, and verifying data.

For arguments requiring declaration equivalence, RabbitMQ can also return errors if two applications declare conflicting settings for the same queue. That is a **topology declaration issue**, not a regular policy priority conflict.

## 8. Spring Boot Practice: Policy-Controlled TTL and Dead-Lettering

The following example shows a Spring AMQP application that **does not hardcode TTL/DLX onto the queue**. A RabbitMQ policy is created separately to govern message retention. This is useful when deploying the same codebase across environments with different retention requirements.

### 8.1. Preparing the Lab Broker

You can run a RabbitMQ node with the Management UI:

```bash
docker run -d --rm --name rabbitmq-policy-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

- AMQP: `localhost:5672`.
- RabbitMQ Management: `http://localhost:15672`.
- Demo credentials: `demo` / `demo-local-only` (lab use only).

To run `rabbitmqctl` inside the Docker container:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /
```

Policy commands in subsequent sections can be prefixed with `docker exec rabbitmq-policy-lab`. If another container name or broker is already running, adjust accordingly.

### 8.2. Setting Up the Spring Boot Project

Declare dependencies in Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

Configure `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Spring Boot automatically creates the connection factory, `RabbitTemplate`, `RabbitAdmin`, and listener container factory when dependencies are on the classpath. `RabbitAdmin` declares queues/exchanges/bindings; **regular policies and operator policies remain RabbitMQ-side configurations** and are not created automatically by these beans.

### 8.3. Declaring the Exchange, Source Queue, and DLQ

Create `PolicyLabTopology.java` in a package scanned by Spring Boot:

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
public class PolicyLabTopology {
    public static final String MAIN_EXCHANGE = "orders.events";
    public static final String MAIN_QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    public static final String DLX = "orders.dlx";
    public static final String DEAD_QUEUE = "orders.expired.q";
    public static final String DEAD_ROUTING_KEY = "orders.expired";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(MAIN_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue createdQueue() {
        // Do not attach x-message-ttl or x-dead-letter-exchange here.
        return QueueBuilder.durable(MAIN_QUEUE).build();
    }

    @Bean
    Queue expiredQueue() {
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    Binding createdBinding(
            @Qualifier("createdQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }

    @Bean
    Binding deadLetterBinding(
            @Qualifier("expiredQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_ROUTING_KEY);
    }
}
```

This topology has two paths:

```mermaid
flowchart LR
    P["RabbitTemplate"] -->|"order.created"| X{"orders.events"}
    X --> Q[("orders.created.q")]
    Q -->|"message expired,<br/>via DLX policy"| D{"orders.dlx"}
    D -->|"orders.expired"| L[("orders.expired.q")]
    Q --> C["@RabbitListener"]
```

**Note:** this provides the topology required for dead-lettering; the DLX configuration is not yet attached to the queue because it will be supplied by a policy. Without the policy, expired messages have no DLX target and will not automatically appear in `orders.expired.q`.

### 8.4. Sending with RabbitTemplate

Create `PolicyLabPublisher.java`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PolicyLabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public PolicyLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                PolicyLabTopology.MAIN_EXCHANGE,
                PolicyLabTopology.ROUTING_KEY,
                orderId
        );
    }
}
```

Create a demo HTTP controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PolicyLabController {
    private final PolicyLabPublisher publisher;

    public PolicyLabController(PolicyLabPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/demo/orders/{id}/created")
    public ResponseEntity<Void> send(@PathVariable String id) {
        publisher.publishCreated(id);
        return ResponseEntity.accepted().build();
    }
}
```

### 8.5. Consuming Messages

Create a standard listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PolicyLabListener {
    @RabbitListener(queues = PolicyLabTopology.MAIN_QUEUE)
    public void handle(String orderId) {
        System.out.println("Processing " + orderId);
    }
}
```

The listener reads only the **main queue**; the dead-letter queue in this lab has no listener so you can observe messages accumulating after expiration. If the main consumer processes immediately, messages will be ACKed and leave the queue before expiring. To test TTL, pause consumption on the main queue; you can disable listener auto-startup for a dedicated test run:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        auto-startup: false
```

The YAML snippet above is an **addition** under `spring.rabbitmq` in the previous config, not a full `application.yml` replacing all settings. With the listener stopped, the controller/publisher can still publish while messages remain in the queue so you can observe TTL and the DLQ. Restore `auto-startup: true` or remove this property after practicing.

### 8.6. Applying a Regular Policy to the Source Queue

Important: the regex in this lab matches only the **source queue**, avoiding applying TTL/DLX to the DLQ itself and creating a dead-letter loop.

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy -p / --apply-to queues --priority 10 orders-created-ttl '^orders[.]created[.]q$' '{"message-ttl":60000,"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.expired"}'
```

In the policy definition:

- `message-ttl: 60000` caps message wait time in the main queue at 60 seconds.
- `dead-letter-exchange: orders.dlx` specifies the exchange receiving dead-lettered messages.
- `dead-letter-routing-key: orders.expired` matches the binding leading to `orders.expired.q`.

Do not write `x-message-ttl` or `x-dead-letter-exchange` inside the **policy JSON definition**. The `x-` prefix is for client-declared arguments tables.

Once the application has declared the topology, verify:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /

docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / name arguments messages_ready messages_unacknowledged
```

You can inspect in the Management UI: `orders.created.q` should show the applied policy; `orders.expired.q` is the DLQ target. With the listener stopped, send a message via the endpoint:

```bash
curl -X POST http://localhost:8080/demo/orders/order-123/created
```

Wait until expiration is eligible per broker mechanics, then observe the message leave the source queue and appear in the DLQ. TTL is not a precision timer for messages already in flight; a message delivered to a consumer and unacked behaves differently from a message waiting in the queue. Across different queue types, the timing of expired message removal can vary.

### 8.7. Changing the Policy Without Editing the Java Bean

Lower the TTL to 30 seconds by updating the same policy:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy -p / --apply-to queues --priority 10 orders-created-ttl '^orders[.]created[.]q$' '{"message-ttl":30000,"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.expired"}'
```

Applications continue using `QueueBuilder.durable(MAIN_QUEUE).build()`. You do not need to change the topology bean just to lower the policy TTL.

Observe the queue and DLQ after the update; do not assume every message already in the queue reacts instantaneously like an individual scheduler. If the lab behaves unexpectedly, check the vhost, whether the policy matches the queue, whether the listener is stopped, whether the DLX/binding exists, and whether broker permissions allow routing to the target.

## 9. Separate Experiment: x-Argument Beats Regular Policy

To observe precedence **without modifying arguments on an existing source queue**, add a **new** test queue:

```java
@Bean
Queue clientArgsQueue() {
    return QueueBuilder.durable("orders.client-args.q")
            .withArgument("x-message-ttl", 120_000)
            .build();
}
```

This is an **additional bean** placed in a Spring-scanned configuration class. The demo policy below targets that new queue specifically:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy -p / --apply-to queues --priority 10 client-args-ttl '^orders[.]client-args[.]q$' '{"message-ttl":60000}'
```

Even though the regular policy requests a 60-second TTL, the client queue declared a 120-second TTL. By the rule that **client optional arguments beat regular policies** for the same key, the client setting determines the effective TTL for this queue.

This is solely a check of effective configuration; to actually send messages to the new queue, add a matching binding and publisher call. You can inspect queue and policy details in the Management UI to compare.

**Do not test by changing x-arguments on an existing queue without a plan:** redeclaring with different arguments can be rejected by RabbitMQ. Creating a new queue is the safer lab approach.

### 9.1. Adding an Operator Policy to Enforce a Cap

In an environment where you have broker admin rights, create an operator policy for the test queue:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_operator_policy -p / --apply-to queues --priority 10 client-ttl-cap '^orders[.]client-args[.]q$' '{"message-ttl":30000}'
```

When all three values coexist and the attribute is supported as in this example, the operator policy enforces a 30-second TTL cap over the 120-second x-argument and 60-second regular policy.

Check table:

| Source | Requested TTL |
|---|---:|
| Client x-argument | 120 seconds |
| Regular policy | 60 seconds |
| Operator policy | 30 seconds |
| **Effective TTL** | **30 seconds** |

Afterward, clean up the lab configuration:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl clear_operator_policy -p / client-ttl-cap

docker exec rabbitmq-policy-lab rabbitmqctl clear_policy -p / client-args-ttl
```

Once the operator policy is cleared, the client-declared TTL takes effect again for this key. Inspect **effective arguments/effective policy** in the Management UI or diagnostic tools rather than reading application YAML alone.

## 10. Boundaries Between Policies, Dead-Lettering, Retries, and Confirmations

Policies can **route expired, rejected, or overflowed messages** to a configured DLX. However, policies do not design an end-to-end retry flow, do not confirm consumer processing succeeded, and do not create an atomic transaction between RabbitMQ and a database.

### 10.1. Three Confirmation Stages

```mermaid
sequenceDiagram
    participant P as Producer (RabbitTemplate)
    participant X as Exchange
    participant Q as Queue with policy
    participant C as @RabbitListener
    P->>X: Publish(message, routingKey)
    X->>Q: Route by binding
    X-->>P: Publisher confirm (when enabled)
    Q->>C: Deliver
    alt Handler succeeds
        C-->>Q: Consumer ACK
    else Handler fails
        C-->>Q: Reject/NACK or retry
        Note over Q: May requeue, dead-letter, or drop
    end
```

**Publisher confirms** report that the broker handled the publish per its confirm semantics; **publisher returns** notify when a message reaches no queue if `mandatory`/returns are enabled; **consumer ACKs** indicate the consumer acknowledged a delivery per listener logic.

If an application simply calls `convertAndSend(...)` and returns HTTP 202, that does not mean the consumer has finished or even that a publisher confirm was observed. Choose how to track publish outcomes and handle indeterminate states.

### 10.2. Dead-Lettering Is Not a Complete Retry Strategy

When `dead-letter-exchange` and `dead-letter-routing-key` are configured, messages can dead-letter due to TTL expiration, rejection with `requeue=false`, or other conditions depending on queue type. However:

- **The DLX and DLQ must exist**, and bindings must match.
- If a message is continually requeued, TTL/DLX policies do not automatically bound processing attempts.
- A poison message needs bounded retries, backoff, and an investigation path.
- On quorum queues, mechanisms like delivery limits and dead-letter strategies depend on broker version support.
- When the DLX target is temporarily unavailable, message forwarding guarantees depend on configuration, queue type, and dead-letter strategy.

With Spring AMQP, you can configure retry interceptors, recoverers, or explicit reject/dead-letter handling. Never combine policies ad hoc without testing success, failure, and recovery paths end-to-end.

### 10.3. Idempotency and Outbox

If a listener updates the database successfully and loses connection before sending ACK, the message can be redelivered. A queue with perfect policies still cannot prevent duplicate side effects. Consumers require idempotency via `eventId` and proper database transactions.

If a producer commits data and then fails to publish to RabbitMQ, queue TTL/DLX policies will not ensure the event is emitted. A **transactional outbox** records business state changes and event records in **one database transaction**, followed by a publisher that tracks confirms and retries sends. That is a cross-system consistency concern outside queue attribute management.

## 11. Managing Policies Safely Across Environments

A regex-based policy can affect many queues the moment it is applied. Choose sufficiently specific patterns and preview affected queues beforehand.

Examples:

| Pattern | Potentially matching queues | Assessment |
|---|---|---|
| `.*` | Almost every queue in the apply-to scope | Too broad for business TTL policies |
| `^orders[.]` | Every queue prefixed with `orders.` | Risks accidentally hitting retry/DLQ queues |
| `^orders[.]created[.]q$` | Exactly `orders.created.q` | Good for single-queue labs |
| `^orders[.](created|cancelled)[.]q$` | The two specified event queues | Useful when sharing the same policy |
| `[.]dlq$` | Every queue ending in `.dlq` | Only use if you truly intend to govern DLQs |

**Special caution for DLQs:** an overly broad TTL or dead-letter policy can match both the source queue and the DLQ, creating unwanted loops or expiring messages needed for investigation. Keep queue names, patterns, and dead-letter routing keys distinct.

### 11.1. Recommended Change Process

1. Identify the queue/vhost, owner, and business impact.
2. Check currently matching regular and operator policies; inspect queue `x-arguments`.
3. Verify whether the intended key supports policy/operator policy for your queue type and RabbitMQ version.
4. Determine the effective configuration on conflicts rather than relying on a single YAML file.
5. Test in an environment mirroring real queue structure, message sizes, and backlog.
6. Apply a narrow pattern/priority and observe publishing, delivery, TTL, dead-lettering, and resource usage.
7. Prepare a policy rollback plan and handling for already-expired or dead-lettered messages; rolling back a policy **does not restore lost messages**.

### 11.2. Who Should Have Permission to Change Policies?

RabbitMQ separates vhost resource access from configuration administration permissions. Standard application accounts may hold configure/write/read permissions for queues/exchanges, yet **should not automatically be allowed to manage all policies and operator policies**. Operator policies are operational controls; restrict permissions and audit changes.

For production Spring Boot applications, manage broker accounts and secrets via secure configuration instead of hardcoding passwords in code. Treat policies like infrastructure: peer review, change history, and rollback capability.

## 12. Troubleshooting When Policies Do Not Take Effect as Expected

| Symptom | Possible cause | Check steps |
|---|---|---|
| Created policy, yet queue TTL did not change | Regex mismatch, wrong vhost, or client set `x-message-ttl` | Check queue name, vhost, arguments, and effective policy |
| Two policies match, yet one key is missing | Higher-priority policy won; definitions do not merge | Compare priorities; put all needed keys in the winning policy |
| Effective value is smaller than client setting | Operator policy is enforcing a cap | Inspect operator policies and compute effective value |
| Spring Boot startup queue declaration fails with `PRECONDITION_FAILED` | Bean declares incompatible arguments/flags vs. existing queue | Compare actual declaration; plan migration if needed |
| Messages do not arrive in DLQ on TTL expiration | Missing DLX, wrong binding/routing key, write permissions, or not yet expired per semantics | Check source queue, DLX, and DLQ |
| Adding policy caused messages to vanish | TTL/overflow applied and evicted messages | Check policies, queue metrics, DLQ, and logs |
| Messages enter queue, yet consumer receives none | Listener stopped, missing consumer, connection issue, or ACK failure | Check consumer count, ready/unacked, and listener errors |
| Changed `x-queue-type`, yet queue stays classic | Queue type cannot be converted in place by policy | Check actual queue type; migrate queues |
| Policy unexpectedly applied to DLQ | Pattern too broad | Tighten regex with anchors and explicit queue names |
| Cannot run `set_operator_policy` | Insufficient permissions or unsupported key | Check user permissions, broker version, and key support |
| Displayed TTL differs from "actual message residence time" | Difference between TTL, queue wait, consumer processing, and expiration sweep timing | Observe ready/unacked, arrival timestamps, and DLX |

### 12.1. Following the Right Investigation Order

When receiving reports of "lost messages" or "policy not working," check in order:

```text
1. Are you looking at the right broker and vhost?
2. Does the queue exist with the exact expected name and type?
3. What x-arguments did the client declare?
4. Which regular policies match, and at what priorities?
5. Which operator policies match, and what numeric caps apply?
6. What are the queue's effective arguments?
7. Do the exchange, binding, DLX, and DLQ exist with the right routing keys?
8. What do publish confirms/returns, consumer ACKs, retries, and logs show?
```

This separates **queue configuration errors** from **routing or message-processing errors**.

## 13. Practice Exercises

### Exercise 1 — Precedence Order

Queue `orders.created.q` has client `x-message-ttl=90000`, regular policy `message-ttl=120000`, and operator policy `message-ttl=45000`. What is the effective TTL under numeric cap rules? How does the result change if the operator policy is removed?

### Exercise 2 — Two Matching Regular Policies

Policy A has pattern `^orders[.]`, priority 10, and definition `{"message-ttl":60000}`. Policy B has pattern `^orders[.]created[.]q$`, priority 20, and definition `{"max-length":10000}`. Does `orders.created.q` receive the TTL from Policy A? If you want both attributes active together, propose a fix.

### Exercise 3 — Designing Safe Regexes

A system has these queues:

- `orders.created.q`
- `orders.cancelled.q`
- `orders.created.dlq`
- `orders.retry.q`
- `payments.created.q`

Write a regex matching only `orders.created.q` and `orders.cancelled.q`, and explain why `^orders[.]` can cause issues for DLQ/retry queues.

### Exercise 4 — Practicing TTL and DLX

Run the section 8 example, stop the listener, and set a 30-second TTL policy with a DLX. Send two events, monitor ready messages in the source queue, and check the DLQ after expiration. Then remove the DLX config from the policy and observe the effect on newly expired messages.

### Exercise 5 — Conflict with Spring AMQP

Service A creates `orders.created.q` with `x-message-ttl=60000`, and Service B tries to declare the same queue with `x-message-ttl=120000`. If the broker returns `PRECONDITION_FAILED`, why won't raising a policy priority fix it? Propose a stable way for both services to share the queue.

### Exercise 6 — Operational Thinking

The application team sets `x-max-length=1000000`, a regular policy sets `max-length=100000`, and an operator policy sets `max-length=50000`. What can happen when the queue exceeds the effective limit? Consider `overflow`, DLX, backlog alerts, and potential message loss.

### Exercise 7 — Delivery Confirmations and Duplicates

A producer sends a message but misses the publisher confirm due to a network blip; meanwhile, a consumer writes to the database successfully and loses connection before sending ACK. Where do duplicate risks arise in both cases? Why doesn't adding an operator policy or lowering TTL solve either one? Design an event ID, outbox, and idempotent consumer solution.

## 14. Core Takeaways

- **Client x-arguments** are optional arguments sent by the application at queue declaration time, typically prefixed with `x-`.
- **Regular policies** match resources via regex/apply-to/priority and configure RabbitMQ-supported attributes; higher priority wins among matching regular policies.
- **Operator policies** are operational guardrails protecting the broker; for many numeric limits, the effective value is capped by the stricter rule.
- **Same-key conflicts:** client settings generally beat regular policies, while operator policies can enforce caps on supported keys. Do not assume all x-arguments can be controlled via policies.
- **Policies do not create topology:** exchanges, queues, bindings, and dead-letter destinations must still exist with matching names.
- **Policies do not provide end-to-end reliability:** publisher confirms/returns, consumer ACKs, retries, dead-lettering, idempotency, outboxes, and monitoring must all be designed together.

By clearly understanding these three configuration layers, you can use Spring AMQP to keep application code clean, manage TTL/DLX and limits flexibly in RabbitMQ, and know which source truly governs queue behavior in production.
