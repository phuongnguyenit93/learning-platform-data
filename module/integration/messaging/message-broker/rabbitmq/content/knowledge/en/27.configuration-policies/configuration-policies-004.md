# Policies, Operator Policies, and Client Optional Arguments

In asynchronous messaging systems with **RabbitMQ**, developers often set TTL, queue length limits, dead-letter exchanges, or queue types using arguments passed to `queueDeclare(...)`. Later, operations may want to update TTL in bulk, cap queues from growing too large, or change dead-letter routing **without redeploying dozens of Java/Spring Boot services**. For this reason, RabbitMQ provides **policies** and **operator policies** alongside **client-declared optional arguments (`x-arguments`)**.

These three configuration sources can act on the same queue, yet they are **not three simple left-to-right overrides**. RabbitMQ selects a policy by resource name and priority, applies precedence rules between client arguments and policies, and then combines operator policy limits according to each parameter and queue type. Without understanding these rules, applications can hit `PRECONDITION_FAILED`, see unexpected TTL behavior, dead-letter messages prematurely, or have queues capped without developers realizing it.

This lesson belongs to the **Configuration and Policies** chapter of the RabbitMQ module. We will use `rabbitmqctl`, the Management API, and Java/Spring AMQP to verify precedence order, runtime policy updates, limits per queue type, and safe operation alongside publisher confirms, consumer ACKs, retries, DLQs, quorum queues, and streams.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **client optional arguments**, **user policies (policies)**, and **operator policies** by purpose, scope, and application time.
2. Explain `name`, `pattern`, `definition`, `priority`, `apply-to`, and `vhost` of a RabbitMQ policy.
3. State the exact precedence order: **client arguments vs. user policy**, feature-specific exceptions, and **operator policy guardrails**.
4. Use `set_policy`, `set_operator_policy`, `list_policies`, `list_operator_policies`, and `list_queues` to configure, update, and verify effective settings.
5. Distinguish policy keys `message-ttl`/`dead-letter-exchange` from client keys `x-message-ttl`/`x-dead-letter-exchange`.
6. Identify parameters updatable dynamically (such as TTL, DLX, queue length) versus immutable queue-creation parameters (such as `x-queue-type`, `x-max-priority`).
7. Design Java/Spring AMQP applications to minimize hard-coded `x-arguments` and resolve declaration conflicts without accidentally deleting messages.
8. Test policy impact and roll back safely without treating `publisher confirm ACK` or messages disappearing from a queue as proof of business processing.

## 2. Three Configuration Tiers with Different Responsibilities

```mermaid
flowchart TB
    APP["Java / Spring AMQP Client"] -->|"queue.declare + x-arguments"| Q["Queue: orders.created"]
    DEV["Application / Platform team"] -->|"User policy: pattern + priority"| Q
    OPS["RabbitMQ operators"] -->|"Operator policy: resource guardrails"| Q
    Q --> E["Effective value per key and queue type"]
    E --> TTL["TTL, max-length, DLX ..."]
    E --> LIMIT["Operator cap for resources"]
    Q --> CON["Consumer ACK / retry / DLQ"]
```

| Mechanism | Who Usually Manages It? | How Targets Are Identified | Strengths | Limitations |
|---|---|---|---|---|
| **Client-provided optional arguments** | Application/publisher-consumer developers | Passed directly in `queue.declare`/`exchange.declare` | Per-resource specificity, supports creation-only arguments | Changes often require code updates; mismatched redeclaration can raise `406 PRECONDITION_FAILED` |
| **User policy** (`set_policy`) | Authorized application or platform team | Resource name regex, vhost, `apply-to`, priority | Bulk application and runtime updates for supported keys | At most **one winning user policy** per resource |
| **Operator policy** (`set_operator_policy`) | Broker operations team | Regex, vhost, `apply-to`, priority in the **operator-policy namespace** | Sets safety caps, reduces risk of resource abuse | Supports only a limited parameter set; not every key or queue type is supported |

These three mechanisms **do not** replace mandatory queue properties such as `durable`, `exclusive`, and `auto-delete`. Nor do they recreate lost data or convert a running classic queue into a quorum queue.

**Policies are scoped per virtual host.** A policy in vhost `orders-dev` does not automatically apply to a same-named queue in `orders-prod`; exporting/importing definitions must preserve exact vhosts and user permissions.

## 3. Optional Arguments: Parameters Sent by the Client on Declare

AMQP 0-9-1 uses an `arguments` table in `queue.declare` or `exchange.declare`. RabbitMQ prefixes many extended options with `x-`.

Java Client example:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");

try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {

    channel.queueDeclare(
            "demo.policy.client",
            true,   // durable
            false,  // exclusive
            false,  // autoDelete
            Map.of(
                    "x-message-ttl", 45_000,
                    "x-queue-type", "classic"
            )
    );
}
```

Meaning:

- `x-message-ttl=45000`: per-queue message TTL is 45 seconds (in milliseconds), not the lifetime of the queue itself.
- `x-queue-type=classic`: selects the queue type at declaration time. On RabbitMQ with a **default queue type**, queues omitting the type use the vhost/broker default.
- `durable=true` is a **mandatory flag on declare**, not an `x-argument`.
- `x-arguments` are re-sent when the app restarts and redeclares the same resource name; if they are inequivalent to the existing resource, the broker may close the channel with `406 PRECONDITION_FAILED`.

### Client Arguments and Policy Keys Have Different Names

| Capability | Client Argument | User Policy Definition | Notes |
|---|---|---|---|
| Per-queue message TTL | `x-message-ttl` | `message-ttl` | Numeric value in **milliseconds** |
| **Queue expiration when unused** | `x-expires` | `expires` | Distinct from message TTL |
| Message count limit | `x-max-length` | `max-length` | Check overflow behavior |
| Total body size limit | `x-max-length-bytes` | `max-length-bytes` | Bytes of message bodies; excludes full overhead |
| Dead-letter exchange | `x-dead-letter-exchange` | `dead-letter-exchange` | Target exchange must exist or be provisioned |
| Dead-letter routing key | `x-dead-letter-routing-key` | `dead-letter-routing-key` | Uses original routing key if omitted |
| Behavior when full | `x-overflow` | `overflow` | Varies by queue type and version; verify docs before applying |
| Queue type | `x-queue-type` | **Not supported via policy** | Immutable after creation |
| Classic priority levels | `x-max-priority` | **Not supported via policy** | Immutable after creation |

**Do not use `x-`-prefixed keys inside user policy JSON** when feature docs specify the unprefixed name. For instance, `set_policy` takes `{"message-ttl":60000}`, not `{"x-message-ttl":60000}`.

### Per-Message TTL Is a Different Layer

Producers can also attach `expiration` to **individual messages'** `MessageProperties`. That is not a queue policy. When both per-message TTL and per-queue TTL exist, messages expire under the tighter constraint; check semantics and when messages are actually removed from the queue, especially with large backlogs and slow consumers.

## 4. User Policy: Dynamic Rules by Resource Name

A policy has these main attributes:

```json
{
  "name": "orders-runtime",
  "pattern": "^orders[.]",
  "apply-to": "queues",
  "priority": 10,
  "definition": {
    "message-ttl": 120000,
    "max-length": 1000
  }
}
```

- **`name`**: policy identifier within a vhost.
- **`pattern`**: regex matched against queue/exchange names, e.g., `^orders[.]` matches names starting with `orders.`.
- **`apply-to`**: resource type; common values include `queues`, `classic_queues`, `quorum_queues`, `streams`, `exchanges`, `all`. Many features **do not** support all resource types.
- **`priority`**: precedence when multiple **user policies** match a resource name.
- **`definition`**: JSON map of parameters RabbitMQ supports updating via policy.

Policies are not applied only at queue creation. Updating or deleting a policy causes RabbitMQ to re-evaluate matching resources, usually very quickly, though it can take longer on clusters with thousands of resources or heavy load.

### Priority: Matching Policies Do Not Stack

Suppose queue `orders.created` matches:

| Policy | Pattern | Priority | Definition |
|---|---|---:|---|
| `all-orders` | `^orders[.]` | 5 | `{"message-ttl":120000}` |
| `orders-created` | `^orders[.]created$` | 15 | `{"max-length":500}` |

**Only user policy `orders-created` (priority 15) is selected.** The TTL from priority 5 **is not merged in**. If you want both `message-ttl` and `max-length`, put **both keys in the winning policy**, or design patterns/priorities accordingly.

When two user policies match and have **equal priority**, the winner can be **indeterminate**. Never rely on creation order or alphabetical naming; define explicit non-colliding priority tiers.

**Similarly, operator policies have their own priority selection.** A resource can simultaneously have **one winning user policy** and **one winning operator policy**; those two definitions are then combined according to per-key semantics.

## 5. Operator Policy: A Guardrail, Not Just Another User Policy

User policies help applications adjust runtime behavior. **Operator policies** help broker administrators constrain configurations that could cause excessive resource consumption: message TTL, queue max length, byte limits, backlog limits, and other RabbitMQ-supported parameters.

Example:

- The application team wants `max-length=1000`.
- The operations team sets an operator policy `max-length=500`.
- The queue gets an effective limit of **500** because the stricter limit applies.

If the application asks for `max-length=200`, the operator policy allows 200 because it is stricter than 500; a guardrail does not force applications up to the cap.

**Operator policies cannot arbitrarily override every feature.** RabbitMQ 4.4 documentation restricts operator policies to a specific set of keys; for example:

| Operator Policy Parameter | Classic Queue | Quorum Queue | Stream |
|---|---|---|---|
| `message-ttl` | Yes | Yes | No |
| `max-length` | Yes | Yes | No |
| `max-length-bytes` | Yes | Yes | Yes |
| `expires` | Yes | Yes | No |
| `delivery-limit` | No | Yes | No |
| `max-in-memory-bytes` / `max-in-memory-length` | No | Yes | No |
| `overflow` | Yes | Yes | No |
| `target-group-size` | No | Yes | No |

Supported features and key combination rules can vary by **RabbitMQ version and queue type**. This table reflects RabbitMQ 4.4 documentation and should not be assumed identical for all 3.x, 4.x, or stream variants.

**Never use an operator policy to switch a queue from classic to quorum**, set `x-max-priority`, assign a dead-letter exchange, or fix a bad binding. For DLX routing, use **user policies**, definitions/provisioning, or topology declarations.

### Why Call It a "Guardrail" Instead of an "Absolute Override"?

For many numeric keys such as TTL and max-length, the effective value is the **smaller/stricter** of the requested value and the operator limit. However, there are **per-feature exceptions**: `overflow` typically uses the operator policy value, quorum queue `target-group-size` uses larger-value semantics, and streams have distinct precedence rules.

Therefore, never claim "operator policy always overrides with its exact value" for all keys. Consult the **Conflict Resolution with Regular Policies** table for your exact version and verify effective settings on the broker.

## 6. Precedence Order of Client Arguments, User Policies, and Operator Policies

A more accurate mental model has **three steps**:

1. **Select a user policy** (if any) by `pattern`, `apply-to`, `vhost`, and **highest priority**. Select an operator policy independently using the same principle.
2. **Compute the base value** from the client argument and user policy per **per-key rules**. Generally, client-provided `x-arguments` take precedence over user policies, **but exceptions exist**.
3. **Apply the operator policy** according to key/queue-type rules. For typical numeric limits, the value is bounded by the operator policy, commonly via **min**.

```mermaid
flowchart TD
    C["Queue declaration with x-arguments"] --> M["Per-key base value"]
    U["One winning user policy by priority"] --> M
    O["One winning operator policy by priority"] --> G["Per-key/type guardrail"]
    M --> G
    G --> E["Effective queue behavior"]
    E --> V["Inspect policy, operator_policy, and queue arguments"]
```

### Example Calculation Table for Message TTL

Assuming a **classic queue** and key `message-ttl` in RabbitMQ 4.x:

| User Policy TTL | Client `x-message-ttl` | Operator TTL Cap | Effective TTL | Explanation |
|---:|---:|---:|---:|---|
| 120,000 ms | None | None | 120,000 ms | User policy governs |
| 120,000 ms | 45,000 ms | None | 45,000 ms | Client TTL takes precedence per standard rules |
| 120,000 ms | None | 60,000 ms | 60,000 ms | Operator enforces stricter cap |
| 120,000 ms | 45,000 ms | 60,000 ms | 45,000 ms | Client is already stricter than cap, not relaxed |
| 120,000 ms | 90,000 ms | 60,000 ms | 60,000 ms | Operator prevents TTL from exceeding 60 seconds |
| None | 90,000 ms | 60,000 ms | 60,000 ms | Operator also constrains client argument |

**Do not calculate TTL by thinking "user policy priority 10 vs. operator priority 20, so operator wins."** Priority only selects a policy **within its own kind**. The final value is resolved **after** policies are chosen, using key semantics.

### Exceptions: Queue Length, Quorum Overflow, and Streams

In the `Queue Length Limit` documentation, RabbitMQ states that when `max-length` is specified via both `x-arguments` and a policy, the **smaller value** is applied. So you must not generalize "client always beats user policy" to all numeric parameters. Similarly, the RabbitMQ 4.4 Policies documentation lists exceptions for stream settings and quorum queue `overflow`, where policies have special precedence.

**Testing principle:** whenever a key affects durability, retention, or overflow, verify the effective value for your **exact version + queue type**, rather than relying solely on a generic precedence chart.

## 7. What Policies Affect and What They Do Not

| Feature | Configurable via User Policy? | Updatable at Runtime? | Notes |
|---|---|---|---|
| Queue message TTL | Yes | Yes, consider existing messages | Reducing TTL can expire/dead-letter older messages |
| Queue length / length bytes | Yes | Yes | Overflow may drop, dead-letter, or reject publishes depending on config |
| Dead-letter exchange / routing | Yes | Yes | DLX and bindings must be created/managed separately |
| Alternate exchange for exchanges | Yes | Yes per exchange support | Redirects unroutable messages |
| Unused queue expiration | Yes | Yes for supported queue types | `expires` is not `message-ttl` |
| Queue type (classic/quorum/stream) | **No** | **No** | Chosen at declare time or via default queue type |
| Classic priority level count | **No** | **No** | Chosen at declare time, cannot be altered by policy |
| Durable, exclusive, auto-delete | **Not policy keys** | Cannot change via policy | Resource declaration properties |
| Queue bindings, user permissions | No | Managed by other commands/APIs | Policies do not create bindings or grant permissions |
| Listener prefetch, ACK mode | No | Client/consumer config | Broker policies do not configure `@RabbitListener` |

**Policies do not create queues or exchanges.** If pattern `^orders[.]` is configured before the queue is provisioned, the policy simply waits for matching resources to appear; it creates nothing.

**Policies are not subscriptions either.** Exchange routing is still governed by exchange type, routing keys, and bindings; TTL, max-length, DLX, and overflow only control queue behavior after a message is routed.

## 8. Local Lab: Start RabbitMQ and Declare Two Queues

Use a **dedicated** lab broker to avoid modifying policies on a running system. If ports 5672/15672 are in use, adjust port mappings or use an existing test environment.

```bash
docker run -d --name rabbitmq-policy-lab \
  -p 5672:5672 -p 15672:15672 \
  -e RABBITMQ_DEFAULT_USER=policy_demo \
  -e RABBITMQ_DEFAULT_PASS=policy_demo_local_only \
  rabbitmq:4-management

# Inspect broker version and status inside the container.
docker exec rabbitmq-policy-lab rabbitmqctl version
docker exec rabbitmq-policy-lab rabbitmq-diagnostics status
```

Management UI: `http://localhost:15672`, log in with `policy_demo / policy_demo_local_only`. This is a **fixed illustrative password for an isolated local container**, not a secure secret; if sharing the environment or exposing ports externally, use a random secret and restrict network access. Using a dedicated user also avoids the default `guest` loopback restriction when accessing RabbitMQ over Docker port forwarding.

We will create two **classic queues**:

- `demo.policy.orders`: **no** client-set message TTL; let user policy and operator policy decide.
- `demo.policy.client`: intentionally sets `x-message-ttl=45000` to test interaction between `x-arguments` and policies.

To demonstrate declaring from Java, create `PolicyQueuesDemo.java` in a Maven project with a compatible `com.rabbitmq:amqp-client` dependency:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class PolicyQueuesDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("policy_demo"); // Local lab only.
        factory.setPassword("policy_demo_local_only");
        factory.setVirtualHost("/");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(
                    "demo.policy.orders",
                    true, false, false,
                    Map.of("x-queue-type", "classic"));

            channel.queueDeclare(
                    "demo.policy.client",
                    true, false, false,
                    Map.of(
                            "x-queue-type", "classic",
                            "x-message-ttl", 45_000));

            System.out.println("Created two queues for the policy lab");
        }
    }
}
```

**Lab order:** create the queues in this step, then apply policies in the next step to observe the broker updating existing resources. If you re-run the class, declarations with identical attributes succeed; do not arbitrarily change arguments on an already-existing queue.

## 9. Create a User Policy: 120s TTL and Max 100 Messages

Run from a shell on the Docker host (JSON quoting follows POSIX shell syntax; adjust quoting for PowerShell):

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 10 \
  --apply-to queues \
  demo-user-policy \
  '^demo[.]policy[.]' \
  '{"message-ttl":120000,"max-length":100}'

docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /
```

Explanation:

- `-p /` selects the default `/` vhost. If a service uses another vhost, create the policy in that **exact vhost**.
- `^demo[.]policy[.]` matches both lab queues without matching `orders.created` outside the demo scope.
- `--priority 10` sets precedence among matching **user policies**.
- `--apply-to queues` scopes the policy to queues/streams; the keys in this definition fit the **lab's classic queues**.
- `message-ttl=120000` is 120 seconds; `max-length=100` limits message count per queue-type semantics.

**Initial expectation:** `demo.policy.orders` takes its TTL from the user policy, whereas `demo.policy.client` hard-coded `x-message-ttl=45000`; the resolved TTL of the second queue remains 45 seconds, not 120 seconds.

### Inspect Matching Policies

```bash
docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name type durable arguments policy operator_policy effective_policy_definition
```

At this step:

- `policy` should be `demo-user-policy` for both matching queues.
- `operator_policy` is empty because no operator policy has been created yet.
- `arguments` shows **client-declared arguments** (e.g., `x-message-ttl` on the client queue); never use this column alone to infer effective values.
- `effective_policy_definition` shows the resolved policy definition combining user/operator policies; still account for client arguments and key rules when deducing actual behavior.

In the Management UI, navigate to the right vhost and check the queue details page under **Arguments**, **Policy**, **Operator policy**, and **Effective policy definition**. Exact layout/labels can vary by UI version.

## 10. Create an Operator Policy: Cap TTL at 60s and Max-Length at 50

Operations wants to prevent any queue in this group from retaining messages over 60 seconds or growing a backlog past 50 messages. Add an operator policy:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_operator_policy \
  -p / \
  --priority 20 \
  --apply-to queues \
  demo-operator-guardrail \
  '^demo[.]policy[.]' \
  '{"message-ttl":60000,"max-length":50}'

docker exec rabbitmq-policy-lab rabbitmqctl list_operator_policies -p /
docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name arguments policy operator_policy effective_policy_definition
```

Once the operator cap is applied, expected results:

| Queue | Client TTL | User Policy TTL | Operator Cap | Effective TTL |
|---|---:|---:|---:|---:|
| `demo.policy.orders` | None | 120,000 ms | 60,000 ms | **60,000 ms** |
| `demo.policy.client` | 45,000 ms | 120,000 ms | 60,000 ms | **45,000 ms** |

For `max-length`, with no other client max-length set, the effective cap in the lab becomes **50 messages**. If the app sets a smaller limit, it keeps fewer than the operator ceiling.

**Note:** do not compare user policies and operator policies by priority numbers: operator `priority 20` is not competing directly against user `priority 10`. They belong to **two separate selection groups**, and their winners are then combined.

### What Happens If the Operator Policy Is Removed?

```bash
docker exec rabbitmq-policy-lab rabbitmqctl clear_operator_policy \
  -p / demo-operator-guardrail

docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name arguments policy operator_policy effective_policy_definition
```

For `demo.policy.orders`, effective TTL can revert to 120 seconds per the user policy; for `demo.policy.client`, the 45-second `x-argument` remains unchanged. **Removing a cap does not restore messages that already expired or were dropped due to overflow.**

After observing rollback, you can re-apply the operator policy using the command at the start of section 10 for subsequent steps. In production, every such action requires change review, alerting, and a clear rollback plan.

## 11. Testing Priority Across Multiple User Policies

Create a more specific policy with higher priority:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 30 \
  --apply-to queues \
  demo-client-special \
  '^demo[.]policy[.]client$' \
  '{"max-length":20}'

docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /
docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name policy operator_policy effective_policy_definition
```

For `demo.policy.client`, the **winning user policy** is now `demo-client-special`, so its policy definition **only** contains `max-length=20`. It **does not inherit** `message-ttl=120000` from the lower-priority `demo-user-policy`. The client queue's 45s TTL still exists because of its `x-argument`, but without that `x-argument` the old policy's TTL would vanish.

For `demo.policy.orders`, the user policy remains `demo-user-policy` because the new policy's regex does not match it.

To get both `max-length=20` and `message-ttl=120000` in the new policy, declare both keys:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 30 \
  --apply-to queues \
  demo-client-special \
  '^demo[.]policy[.]client$' \
  '{"message-ttl":120000,"max-length":20}'
```

With an operator cap of max-length 50, `20` is stricter and accepted. With the 60-second operator TTL cap still active, the client's 45s TTL remains tighter. Avoid having multiple user policies with the same priority 30 matching the same queue, as selection becomes indeterminate.

## 12. Spring AMQP: What Should Policies Manage?

With Spring Boot/Spring AMQP, `RabbitAdmin` can automatically declare `Queue`, `Exchange`, and `Binding` beans when the connection opens. If operations should control TTL, max-length, or DLX **via policies**, `Queue` beans **should not hard-code the corresponding `x-*` keys**.

### Recommended Queue for Policy Management

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersQueueTopology {

    @Bean
    Queue policyManagedOrdersQueue() {
        // Do not attach x-message-ttl, x-max-length, or x-dead-letter-exchange.
        // These parameters can be changed via broker policies.
        return QueueBuilder.durable("demo.policy.orders").build();
    }
}
```

### Queue with Client-Owned Optional Arguments

```java
@Bean
Queue clientOwnedQueue() {
    return QueueBuilder.durable("demo.policy.client")
            .ttl(45_000) // x-message-ttl: hard-coded in declaration.
            .build();
}
```

If the queue already exists with `x-queue-type=classic` or other `x-arguments`, **redeclaring it with a bean missing those arguments can be treated as inequivalent**. Do not paste example beans into an application that already declared the queue from the Java client in section 8 without checking the exact declaration contract.

**Important:** avoid having two parties act as conflicting "owners" of a queue. Preferably, a provisioning team manages **immutable** queue properties, runtime-tunable operational parameters use user policies, and runtime applications only publish/consume with least-privilege permissions.

### Using Spring Boot

Example `application.yml` for RabbitMQ connectivity:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:policy_demo}
    password: ${RABBITMQ_PASSWORD:policy_demo_local_only}
    virtual-host: ${RABBITMQ_VHOST:/}
```

These properties **only configure the connection**. `spring.rabbitmq.*` does not mean the application has permission to alter operator policies. Policy/ACL governance is an operational/provisioning responsibility handled via RabbitMQ CLI, HTTP API, or Management UI.

In real messaging systems, production requires dedicated accounts, TLS, secret management, and vhost permissions. Never log connection URIs containing passwords; never use demo passwords or defaults in production code/configs.

## 13. HTTP Management API and Policy Deployment via IaC

Besides the CLI, the RabbitMQ Management HTTP API supports creating/updating policies. Endpoints:

```text
PUT    /api/policies/{vhost}/{policy-name}
DELETE /api/policies/{vhost}/{policy-name}

PUT    /api/operator-policies/{vhost}/{operator-policy-name}
DELETE /api/operator-policies/{vhost}/{operator-policy-name}
```

The vhost must be properly **URL-encoded**—for example, vhost `/` is `%2F`, making the endpoint `/api/policies/%2F/demo-user-policy`.

Sample JSON body for a **user policy**:

```json
{
  "pattern": "^demo[.]policy[.]",
  "definition": {
    "message-ttl": 120000,
    "max-length": 100
  },
  "priority": 10,
  "apply-to": "queues"
}
```

Sample JSON body for an **operator policy**:

```json
{
  "pattern": "^demo[.]policy[.]",
  "definition": {
    "message-ttl": 60000,
    "max-length": 50
  },
  "priority": 20,
  "apply-to": "queues"
}
```

The Management API requires an appropriately authorized account; ordinary runtime accounts **should not** have permission to set operator policies. For production, use GitOps/IaC, keep policy definitions in version control (without secrets), review diffs, apply per vhost in a controlled manner, and verify **effective policies** after rollout.

Some environments disable operator policy modifications via Management UI/API using:

```ini
management.restrictions.operator_policy_changes.disabled = true
```

This restricts **UI/API changes**; it does not imply all RabbitMQ CLI actions or every admin role are blocked. Review your organization's permission model and operational procedures.

## 14. Dead-Letter Exchanges: Policies vs. Operator Policies

A practical example: route rejected/NACKed (`requeue=false`) or TTL-expired messages from `orders.work` to `orders.dlx` for error handling.

First, **provision the DLX and target binding** using an authorized account:

```text
orders.work (queue)
   |
   | reject(requeue=false), expired, or dead-letter condition
   v
orders.dlx (direct exchange)
   |
   | routing key "orders.failed"
   v
orders.dlq (queue)
```

Set a user policy (not an operator policy) on the right queue:

```bash
docker exec rabbitmq-policy-lab rabbitmqctl set_policy \
  -p / \
  --priority 10 \
  --apply-to queues \
  orders-dlx \
  '^orders[.]work$' \
  '{"dead-letter-exchange":"orders.dlx",
    "dead-letter-routing-key":"orders.failed"}'
```

Notes:

- Policies **do not automatically create** exchange `orders.dlx`, queue `orders.dlq`, or bindings between them. They must be provisioned separately; the policy only specifies the DLX name/key.
- A queue declared with `x-dead-letter-exchange` by the client is usually not overridden for that key by a user policy. To let policies manage it, remove hard-coded arguments **via a proper migration**, rather than changing code and carelessly redeclaring a queue with live data.
- RabbitMQ checks DLX-related permissions when declaring queues/configuring topology; provisioning accounts need appropriate rights. Runtime consumers should not hold full admin rights just to ACK.
- For quorum queues, **at-least-once** dead-lettering requires explicit configuration; do not assume all DLX paths provide exactly-once or identical durability guarantees.
- Publisher confirms acknowledge initial broker acceptance; they **do not prove** a message hasn't expired or been moved to a DLQ later. Monitor queues and consumer outcomes.

### Why Shouldn't You Use Operator Policies for DLX?

Operator policies support only guardrail keys permitted by RabbitMQ (such as TTL, max-length, overflow). **`dead-letter-exchange` is not a general operator policy key** in RabbitMQ 4.4. Use user policies/provisioning for DLX routing and operator policies for resource guardrails.

## 15. Queue Types, Streams, and What Policies Cannot Magically Do

Certain settings must be chosen when creating the queue:

```java
channel.queueDeclare(
        "orders.quorum",
        true, false, false,
        Map.of("x-queue-type", "quorum"));
```

You cannot turn `orders.classic` into quorum via:

```bash
# INVALID for changing queue type:
rabbitmqctl set_policy queue-type-upgrade \
  '^orders[.]classic$' '{"queue-type":"quorum"}'
```

Likewise, `x-max-priority` on a classic queue is a declaration-time choice; you cannot alter priority levels of an existing queue via user/operator policies. Changing queue types requires a **migration with a new queue name, bindings, cutover, drain/backfill, and idempotency**.

### Streams Have Precedence Exceptions

RabbitMQ Streams/super streams use retention and segment configurations that differ from classic/quorum queues; certain stream settings allow policy precedence **different from standard client `x-args` rules**. Do not copy classic-queue TTL or message-count `max-length` assumptions onto streams without checking stream protocol/docs. Operator policy `max-length-bytes` supports streams in RabbitMQ 4.4; many other keys in the operator table **do not** support streams.

When using the RabbitMQ Java Stream Client, use its corresponding APIs/configurations; the `Channel.queueDeclare` and `Spring AMQP RabbitTemplate` examples in this lesson are for **AMQP 0-9-1**.

## 16. Declaration Conflicts with `PRECONDITION_FAILED`

An existing queue has:

```text
name = demo.policy.client
durable = true
x-message-ttl = 45000
```

Then a new service in the same vhost declares:

```java
channel.queueDeclare(
        "demo.policy.client",
        true, false, false,
        Map.of("x-message-ttl", 90_000));
```

The broker may reply:

```text
406 PRECONDITION_FAILED - inequivalent arg 'x-message-ttl'
for queue 'demo.policy.client' in vhost '/':
received 90000 but current is 45000
```

This is an **inequivalent resource declaration** error, closing the offending **channel**. Adding a user policy `message-ttl=60000` **does not resolve** the mismatch between two client declarations. Nor can an operator policy change `x-queue-type` on an already-created queue.

### How to Handle Correctly

1. Inspect `reply-code=406`, `reply-text`, queue name, and vhost in the nested exception/logs.
2. Inspect `arguments`, `policy`, `operator_policy`, and `effective_policy_definition` on the broker.
3. Identify the **authoritative configuration source**: legacy client declaration, user policy, operator policy, or provisioning definitions.
4. If the broker state is right, update code/bean declarations to match existing properties.
5. For policy-tunable parameters, create a **plan to transfer ownership** from `x-arguments` to policies; test migration and impact on queued messages. Do not just delete the argument in code assuming redeclaration will always succeed.
6. For immutable parameters, create a new queue per migration plan and keep the old queue until data is drained/reconciled.
7. Deploy only after checking queue depth, consumer count, durability, DLX, broker version/queue type, and rollback plan.

**Never delete a production queue to "fix a 406 error."** Deleting loses queued messages and disrupts other consumers/producers; this is a contract design issue, not a missing retry.

## 17. Runtime Policy Updates Can Drop or Reroute Messages

Dynamic policies are powerful, but runtime updates carry risk.

| Change | Potential Impact | Action Before Rollout |
|---|---|---|
| Lower `message-ttl` | Older messages expire faster; may dead-letter or be discarded | Check backlog, DLX, retention/SLA |
| Lower `max-length` | Overflow may drop, dead-letter, or reject publishes per `overflow` setting | Test overflow on the actual queue type |
| Change `dead-letter-exchange` | Subsequently rejected/expired messages take a different route | Provision DLX/bindings first, test end-to-end |
| Add `expires` | Idle/unused queues may be auto-deleted | Check queue type, lifecycle, and idle period |
| Change `overflow` | Alters how broker handles full backlogs | Check publisher confirms, NACKs/returns, metrics |
| Change `pattern`/`priority` | Resources match a different policy than intended | Preview matching queue/exchange list |
| Apply broad vhost-wide operator cap | Many apps throttled simultaneously | Roll out narrowly by prefix, measure, then expand |

**Impact on publisher confirms:** if a queue reaches its limit and overflow is set to `reject-publish`, publishers can receive NACKs per queue semantics; if set to `drop-head`, older messages can be evicted even though the publisher previously received confirm ACKs. Tests must observe the **exact queue type and overflow mode**—never treat a publisher confirm as a promise that a message stays in the queue forever.

**Impact on DLQs:** setting a short TTL can flush messages to the DLX early, causing DLQ spikes and disk/replication pressure. Operator caps must account for SLAs, retry delays, and slow consumers; too low a cap can break business requirements even while saving broker disk space.

## 18. Verification with a Repeatable Scenario

To test policies with minimal dependence on TTL timing:

### Test A — Policy Matches the Right Resources

1. Run `PolicyQueuesDemo` to create the two queues.
2. Apply the user policy from section 9, then inspect `policy` via `list_queues`.
3. Add the operator policy from section 10 and inspect `operator_policy`.
4. Compare `arguments` and `effective_policy_definition`; explain why the two queues can have different effective TTLs.

### Test B — User Policy Priority

1. Set `demo-client-special` with priority 30 for `demo.policy.client`.
2. Observe `policy` change from `demo-user-policy` to `demo-client-special`.
3. Verify the winning policy **does not inherit keys** from the lower-priority policy.
4. Update the winning policy to contain both TTL and max-length, then re-verify.

### Test C — Lowering Max-Length

1. On a demo queue **with no consumer**, set max-length to 10 and publish 20 messages with distinct IDs.
2. Observe queue depth and whether messages are dropped/dead-lettered or publishers rejected per **actual overflow mode**.
3. If the test requires not losing originals, use a test queue with valid DLX/bindings or `reject-publish` as needed, with publisher confirms enabled.
4. Report not only remaining message count, but also confirm outcomes, DLQ depth, and affected event IDs.

### Test D — Client Declaration Conflict

1. On `demo.policy.client` (which has `x-message-ttl=45000`), attempt to redeclare the same name with `x-message-ttl=90000` on a **separate test channel**.
2. Observe `PRECONDITION_FAILED` and channel closure.
3. Fix the declaration to match, open a new channel, and verify declaration succeeds.
4. Conclusion: dynamic policies cannot bypass client declaration **equivalence checks**.

### Test E — Policy Rollback

1. Save the JSON/policy definition before making changes.
2. Update the policy via `set_policy` or Management API.
3. Inspect effective settings/queue metrics on matching resources.
4. Restore the old definition or run `clear_policy` with exact vhost/name, then re-read broker state.
5. Emphasize: rolling back configuration **does not restore** messages that already expired by TTL, were dropped, or were dead-lettered.

## 19. Production Policy Operations Workflow

A policy change must be treated as a data-impacting infrastructure change:

1. **Inventory** all vhosts, queue types, patterns, and resources that will match; inspect currently winning policies and existing operator caps.
2. **Version-control** policy definitions and business rationale; standardize naming/priorities so two policies never match one resource with equal priority.
3. **Preview** changes to TTL, queue-length, overflow, DLX, and stream retention; evaluate real backlogs and SLAs.
4. **Test in lab/staging** matching production queue types and RabbitMQ version, using test data and publisher confirms.
5. **Roll out in narrow scopes** (specific regex prefix/vhost) before broadening across a vhost; avoid unjustified `.*`.
6. **Monitor** queue depth, expired/dead-letter/drop rates, blocked connections, publisher NACKs, confirm latency, message age, and consumer lag.
7. **Roll back conditionally** while handling affected data separately; never promise rollback resurrects discarded messages.
8. **Clarify ownership:** who can edit user policies, who can edit operator guardrails, and who can declare topology.

Never grant runtime service accounts wildcard `.*` permissions just to tweak policies or queue types. Separate **provisioning**, **operator**, and **runtime publisher/consumer** accounts per vhost and resource regex.

### CLI Observation

```bash
docker exec rabbitmq-policy-lab rabbitmqctl list_policies -p /
docker exec rabbitmq-policy-lab rabbitmqctl list_operator_policies -p /

docker exec rabbitmq-policy-lab rabbitmqctl list_queues -p / \
  name type arguments policy operator_policy \
  effective_policy_definition messages_ready messages_unacknowledged consumers
```

Combine with Management HTTP API/Prometheus metrics for time-series visibility. `list_queues` is a point-in-time snapshot; newly updated policies can take a brief moment to propagate across resources, especially under heavy load.

### Cleaning Up the Lab Without Affecting Other Environments

```bash
# Strictly for the rabbitmq-policy-lab test broker.
docker exec rabbitmq-policy-lab rabbitmqctl clear_policy -p / demo-client-special
docker exec rabbitmq-policy-lab rabbitmqctl clear_policy -p / demo-user-policy
docker exec rabbitmq-policy-lab rabbitmqctl clear_operator_policy \
  -p / demo-operator-guardrail

# Only once certain the container is an isolated demo broker:
docker stop rabbitmq-policy-lab
docker rm rabbitmq-policy-lab
```

Never copy queue or container deletion commands to production. If a lab shares a broker, clean up only explicitly authorized resources confirmed unused by any other application.

## 20. Common Errors and Misconceptions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Updated policy TTL, but queue didn't change as expected | Queue has client-declared `x-message-ttl` | Check `arguments`, per-key precedence, and operator cap |
| Applied two policies, only part of definitions took effect | Only **one user policy wins** by priority | Combine needed keys into the winning policy |
| Two policies match, unstable results | Equal priority | Assign distinct priorities and unambiguous patterns |
| Operator cap is 60s, but queue keeps messages only 30s | Client/user setting is already stricter | Expected behavior; operator does not relax settings |
| Tried to use operator policy to set DLX | DLX is not a supported operator policy key | Use user policy and provision DLX/bindings |
| Added `x-message-ttl` to code on an existing queue | Inequivalent redeclaration | Fix contract or migrate; never delete queues with data |
| Tried to change `x-queue-type` via policy | Queue type is immutable | Create a new queue and migrate |
| Created policy on `/` vhost, queue is in another vhost | Wrong scope | Check `-p`/URI and vhost permissions |
| Used `apply-to streams` with classic queue keys | Unsupported for that resource type | Use stream-compatible keys and policy types |
| Lowering TTL caused sudden DLQ spike | Older messages expired prematurely | Roll out carefully, verify DLX capacity |
| Lowered max-length and messages went missing | Overflow dropped/dead-lettered them | Check overflow mode, queue type, and publisher metrics |
| Publisher confirmed ACK, consumer never received message | TTL/overflow/DLX, routing, or consumer issue | Check queue depth, policies, and DLQ; confirm is not business ACK |
| `effective_policy_definition` differs from `arguments` | One shows policy definitions, the other client args | Compute per-key precedence and verify behavior |
| Ran `clear_policy`, messages didn't return | Retention/overflow already acted earlier | Requires recovery/replay from another data source if available |
| Spring Boot app gets `ACCESS_REFUSED` declaring topology | User lacks `configure/write/read` permissions | Separate provisioning/runtime and scope permissions properly |
| Regex `^orders.*` matched unintended queues | Overly broad pattern | Use anchors, escape dots (`[.]`), and preview scope |

## 21. Self-Check Questions

1. How do RabbitMQ policies differ from optional arguments declared by a Java client?
2. Why doesn't a resource merge keys across all matching user policies?
3. If user policy A (priority 10) sets TTL 120s and user policy B (priority 20) sets only max-length, will a queue matching both keep the 120s TTL?
4. An operator policy sets `message-ttl=60000`, and the client declared `x-message-ttl=30000`. What is the typical effective TTL?
5. Why can't priority 20 on an operator policy be compared directly with priority 10 on a user policy?
6. What do `pattern`, `apply-to`, and `vhost` mean? Why is `^orders[.]` safer than `orders.*`?
7. Why can't `x-queue-type` and `x-max-priority` be changed via policies?
8. What is the difference between `message-ttl` and `expires`?
9. Why shouldn't `x-dead-letter-exchange` be hard-coded across all services when the platform intends to manage DLX via policies?
10. When lowering `max-length` from 1000 to 100, does a publisher's previous confirm ACK guarantee old messages remain in the queue?
11. Why can't `effective_policy_definition` completely replace reading `arguments`?
12. When a queue already has `x-message-ttl=45000` and a new service redeclares `x-message-ttl=90000`, what happens?
13. Do user policies and operator policies apply cluster-wide regardless of vhost?
14. For streams, why shouldn't you blindly apply classic-queue TTL/max-length assumptions?
15. What evidence is needed before declaring a policy change safe?

**Answer hints:** (1) client sets at declare, policy uses regex/vhost and updates supported keys at runtime; (2) only one user policy wins; (3) does not inherit A's TTL; (4) 30 seconds because it is stricter than the cap; (5) each policy type is selected independently; (6) regex, resource type, vhost scope, and tighter pattern; (7) immutable creation properties; (8) message expiration vs. unused queue expiration; (9) client argument precedence and difficult migration; (10) no, retention/overflow act independently; (11) client `x-arguments` and key semantics still apply; (12) `406 PRECONDITION_FAILED`, channel closes; (13) no, vhost-scoped; (14) streams have distinct config/precedence rules; (15) match scope, effective behavior, queue depth, DLQ/confirm metrics, rollback plan, and test data.

## 22. Key Takeaways

- **Optional arguments** belong to client declarations; **user policies** are dynamic regex/vhost-scoped configs; **operator policies** are operational guardrails on supported keys.
- RabbitMQ picks **one winning user policy** and **one winning operator policy** by priority within each group. Multiple user policies do not stack, and priorities cannot be compared across the two namespaces.
- Client `x-arguments` usually take precedence over user policies, **with key/queue-type exceptions**. Operator caps apply their own logic; for numeric TTL/max-length, the **stricter value** generally applies.
- Use policies for **TTL, max-length, DLX, alternate exchange** where supported. Never use policies to change queue types, priority levels, or immutable declaration properties.
- Inspect **`arguments`, `policy`, `operator_policy`, and `effective_policy_definition` together**; looking at a single field is insufficient.
- Policy changes can affect **queued messages** as well as publishers and consumers. Combine publisher confirms, consumer ACKs, DLQs, idempotency, monitoring, and realistic rollback plans.

## References

- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user/operator policies, priority, `apply-to`, precedence, supported keys, and runtime effect.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, optional arguments, policies vs. client arguments, and immutable properties.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`/`max-length-bytes`, precedence, and overflow behavior.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiration, operator caps, and policies.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, user policies, and why to avoid hard-coding `x-dead-letter-exchange`.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange arguments, alternate exchanges, and policies.
- [RabbitMQ — rabbitmqctl Command Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_policy`, `set_operator_policy`, `list_queues`, and policy/effective definition columns.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): stream queue type, retention, and appropriate configuration rules.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, `Declarables`, `RabbitAdmin`, and Spring topology declaration.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ AMQP 0-9-1 integration and connection configuration.
