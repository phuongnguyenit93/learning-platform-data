# PRECONDITION_FAILED When Declaring a Resource with Different Properties

## Learning Objectives

You deploy a new Spring Boot version; the producer still connects over TCP, yet the consumer fails to start. Logs show:

```text
reply-code=406, reply-text=PRECONDITION_FAILED -
inequivalent arg 'durable' for queue 'orders.billing.q' in vhost '/orders':
received 'false' but current is 'true',
class-id=50, method-id=10
```

Another team sees `inequivalent arg 'x-queue-type'` after switching a classic queue to a quorum queue; another hits the error when changing `x-message-ttl` or switching an exchange from `direct` to `topic`. The common cause is that **a resource with the same name already exists, and the new declaration is not equivalent to its actual state**.

This lesson belongs to the **Troubleshooting** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, connecting exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retries, DLX, quorum queues, load limits, security, and cluster operations. After this lesson, you can:

1. Read `406 PRECONDITION_FAILED` logs and identify the queue/exchange, vhost, conflicting field, and received/current values.
2. Distinguish **redeclaring with different properties** from non-existent resources (404), insufficient permissions (403), exclusive queues owned by another connection (405), and other version/config errors.
3. Understand **property equivalence** rules and why having the same name **does not** overwrite existing configuration.
4. Compare `durable`, `exclusive`, `autoDelete`, exchange `type`, `internal`, `x-arguments`, queue type, and default queue type.
5. Diagnose using `rabbitmqctl`, Management HTTP API, RabbitMQ logs, Spring `RabbitAdmin`, and CRDs/Operators on Kubernetes.
6. Recover the channel after `406`, coordinate publishers/consumers, and handle `CONFIRM UNKNOWN` without causing a retry storm.
7. Decide between fixing the **application declaration** vs migrating topology, without deleting queues holding messages just to "clear the error."
8. Write Java/Spring AMQP examples, integration tests, dashboards/alerts, runbooks, and pre-production safety checklists.

> **Scope note:** This lesson illustrates RabbitMQ AMQP 0-9-1. Exact exception/callback names, enums, and available properties vary by RabbitMQ/Spring AMQP version. Commands that create or delete queues must only run on an **isolated lab broker**, avoiding production queues holding unacknowledged events. Content is complete at the documentation stage; technical/content QA occurs separately.

## 1. Understanding Error 406 at the Protocol Level

RabbitMQ uses AMQP 0-9-1 `queue.declare` and `exchange.declare` to **declare a resource if absent** or **verify an equivalent declaration if it already exists**:

```mermaid
flowchart TD
    C["Client calls queue.declare / exchange.declare"] --> E{"Name + vhost already exists?"}
    E -->|"No"| A["Create resource with declared properties"]
    E -->|"Yes"| P{"Are properties equivalent?"}
    P -->|"Yes"| OK["Idempotent declare, OK"]
    P -->|"No"| F["406 PRECONDITION_FAILED"]
    F --> CLOSE["Broker closes channel (channel.close)"]
    CLOSE --> FIX["Fix mismatch, then open a new channel"]
    A --> DONE["Create/bind/consume per topology"]
    OK --> DONE
```

### 1.1. The Most Important Point

**Declare is NOT UPDATE.** If queue `orders.billing.q` currently has `durable=true`, you cannot redeclare the same name with `durable=false` to turn it non-durable. RabbitMQ returns `PRECONDITION_FAILED` and closes the **channel** because the two declarations are inequivalent.

Fields subject to comparison:

| Resource | Property Worth Checking | Mismatch Example |
| --- | --- | --- |
| Queue | `durable` | Existing queue is `true`, code declares `false` |
| Queue | `autoDelete` | Existing queue is `false`, new client declares `true` |
| Queue | `exclusive`/ownership | Static exclusive declaration conflicts with shared durable queue |
| Queue | Optional `arguments` | Presence/difference in `x-message-ttl`, `x-max-priority`, `x-dead-letter-exchange`, `x-max-length`, etc. |
| Queue | `x-queue-type` | Classic vs quorum, or explicit header differs from current default/type |
| Exchange | `type` | Existing is `direct`, new code declares `topic` |
| Exchange | `durable`, `autoDelete`, `internal`, `arguments` | Config from another app/Helm/Topology Operator disagrees |

Not **every optional argument** can be changed after queue creation. `x-queue-type` and `x-max-priority` are key examples of creation-time properties. Options that support **policies** should generally use policies instead of hardcoding into applications, though a policy cannot turn a classic queue into a quorum queue either.

### 1.2. Channel Closes, Connection May Stay Alive

`406` from a mismatched declare is normally a **channel-level exception**. RabbitMQ sends `channel.close`, making that channel unusable; the application/library may wrap the error as `IOException`, `ShutdownSignalException`, or Spring `AmqpIOException`/`AmqpException` depending on the call path.

- Never reuse the channel just closed by the broker.
- Never infinitely retry the **exact same bad declaration** on new channels: it causes a loop of channel opens/closes and floods logs.
- The **connection** may remain open and other channels can keep running; do not mislabel every `406` as a broker outage.
- Outstanding publisher confirms on the closed channel may have an **UNKNOWN** outcome; reconcile the outbox and retry with idempotency.
- If a listener opens a new channel and re-runs the same wrong definition, it will fail again. **Fix the root configuration first.**

```mermaid
sequenceDiagram
    autonumber
    participant A as Spring Boot / Java Client
    participant CH as AMQP Channel 1
    participant R as RabbitMQ
    A->>CH: queue.declare("orders.billing.q",durable=false)
    CH->>R: queue.declare
    Note over R: Existing queue: durable=true
    R-->>CH: channel.close(406, inequivalent durable)
    CH-->>A: IOException / ShutdownSignalException
    Note over A: Channel 1 closed, don't reuse
    A->>R: Inspect actual queue and source of declaration
    A->>A: Fix app spec or plan migration
    A->>R: Create Channel 2, declare durable=true
    R-->>A: queue.declare-ok
```

### 1.3. One Log Line Contains Enough Information If Read Properly

Example:

```text
PRECONDITION_FAILED - inequivalent arg 'x-message-ttl'
for queue 'events.retry.q' in vhost '/orders':
received the value '120000' of type 'signedint'
but current is the value '60000' of type 'signedint'
```

Read in order:

1. **Resource:** `queue events.retry.q`, not an exchange or binding.
2. **Vhost:** `/orders`. The same name in `/` is a **different resource**; check the right vhost.
3. **Field:** `x-message-ttl`, not `x-queue-type`.
4. **Received:** `120000` sent by this client attempt (120s).
5. **Current:** `60000` on the broker (60s).
6. **Type:** `signedint` in the AMQP field table; check both value and encoding type if relevant.

**Do not conclude from one log line that RabbitMQ changed the TTL on its own.** Another deployment, `RabbitAdmin`, or Operator may be declaring conflicting values. Trace back to the **owner/source-of-truth**.

## 2. Distinguishing 406 from Similar Errors

| AMQP Code / Symptom | Typical Meaning | Action |
| --- | --- | --- |
| **406 PRECONDITION_FAILED** | Redeclared resource with inequivalent properties, or another precondition violated | Read exact error text, method id, current/received; fix declaration |
| **404 NOT_FOUND** | Consume/bind/passive declare for non-existent resource in that vhost | Check topology creation/vhost and startup ordering |
| **403 ACCESS_REFUSED** | User lacks permissions on vhost/resource or operation denied | Review `configure/write/read` and authorization |
| **405 RESOURCE_LOCKED** | Usually an exclusive queue owned by another connection | Check exclusive lifecycle and client reconnect races |
| **404 for missing exchange** | Publish/passive declare to non-existent exchange | Check topology provisioning and channel error |
| **Connection reset/TLS/heartbeat** | Network or protocol connection dropped | Investigate network/TLS/credentials/alarms; not inequivalent args |
| **No route + basic.return** | Valid publish whose routing key matches no binding with `mandatory=true` | Fix binding/routing, not 406 |

`406` covers **precondition failures** broadly, not only property inequivalence. This lesson focuses on **inequivalent arg** cases; always read `reply-text` before acting.

## 3. Real-World Scenarios That Commonly Cause Mismatches

### 3.1. Two Services Declare the Same Queue with Different `durable`

`orders-service` declares:

```java
channel.queueDeclare("orders.billing.q", true, false, false, null);
```

`billing-service` declares:

```java
channel.queueDeclare("orders.billing.q", false, false, false, null);
```

Because `orders.billing.q` already exists with `durable=true`, the second declaration triggers `406`. If startup order flips in a new environment, the queue gets created **non-durable** first, and then the first service fails. That explains why the error only appears after a deploy or cold start.

**Fix:** unify the topology contract and let one owner/platform manage the queue. Do not change `durable` to `false` just to get the second service to boot, as that degrades required durability.

### 3.2. Different Exchange Types with the Same Name

```java
channel.exchangeDeclare("orders.events", "direct", true);
// Another application tries to declare the same name as type topic:
channel.exchangeDeclare("orders.events", "topic", true);
```

If the exchange is already `direct`, declaring `topic` triggers a mismatch. Changing an exchange type also changes **routing semantics**. Create a new exchange and migrate producers/bindings/consumers deliberately; never delete the old exchange to "update its type" while traffic is flowing.

### 3.3. Differing Queue TTL, Priority, DLX, and Length Limits

```java
import java.util.Map;

channel.queueDeclare(
        "orders.retry.q", true, false, false,
        Map.of("x-message-ttl", 60_000));

// Another service tries to set 120 seconds via x-argument:
channel.queueDeclare(
        "orders.retry.q", true, false, false,
        Map.of("x-message-ttl", 120_000));
```

When clients hardcode differing `x-arguments`, equivalence validation rejects declarations. Dynamically manageable options such as TTL, DLX, and max length should generally be configured via **policies** per RabbitMQ rules—though see section 7 before assuming a policy removes all client-set x-arguments.

**`x-max-priority` is special:** classic queue priority count is a creation-time property and cannot be increased from 5 to 10 on the same queue via policy or redeclaration.

### 3.4. Classic vs Quorum Queue

```java
channel.queueDeclare(
        "orders.billing.q", true, false, false,
        Map.of("x-queue-type", "quorum"));
```

If the existing resource is classic, declaring `quorum` can return `406`. **Queue type cannot be changed in place** via declaration or policy. There is a **relaxed equivalence check option specifically for `x-queue-type`**, and vhost/node `default_queue_type` (see section 7), but they **do not migrate data or type**. They only affect certain declaration checks.

### 3.5. Exclusive/Auto-Delete Queue Reused Improperly

A client's temporary anonymous/reply queue should usually be **broker-named**, `exclusive=true`/`autoDelete=true`. Using a fixed name like `reply.q` across multiple instances easily causes ownership contention, delete/redeclare races, or 405/406 errors.

**Solution:** use broker-named exclusive queues or RabbitMQ Direct Reply-To for RPC where suitable; never declare a shared durable business queue as exclusive to "optimize."

### 3.6. Different Vhost or Namespace Than Expected

Two same-named queues in `/orders` and `/` **are not the same resource**. Changing `spring.rabbitmq.virtual-host` or credentials can make an app declare a queue in another vhost (creating a new resource or hitting 404/403), creating confusion akin to property mismatches. Always record the full key **cluster + vhost + type + name** when comparing.

### 3.7. Races Between Multiple Topology Management Sources

A queue may be declared by:

- Producer's Spring Boot `@Bean Queue` / `RabbitAdmin`.
- Consumer's Spring Boot `@Bean Queue` / `RabbitAdmin`.
- Java Client startup code.
- Management UI/HTTP API scripts / `rabbitmqadmin`.
- Helm/IaC/Definitions import.
- RabbitMQ Messaging Topology Operator (Kubernetes).
- An older release of the same service still running during a rolling deploy.

With conflicting configs, the broker holds **one actual resource state** while each client believes it owns the topology. Establish **one source of truth** before fixing the error.

## 4. First 5-Minute Runbook: Reading Logs and Locating the Error

### 4.1. Collect Minimum Facts

Do not modify the queue before reading:

| Fact | What to Know |
| --- | --- |
| RabbitMQ cluster/node, vhost | Have you identified the right environment and resource? |
| Resource kind/name | Queue or exchange? Exact name? |
| `reply-code` and `reply-text` | `406`? Which `inequivalent arg`? |
| `received` and `current` | What did the app define? What does the broker hold? |
| Client identity | App version, Pod, service, connection name, user/vhost |
| Deployment timeline | New release, rollback, restart, migration, policy update? |
| Queue state | Ready, Unacked, consumers, message bytes, DLQ/quorum |
| Source of truth | Which CRD/Helm/definitions/Java config manages it? |

```mermaid
flowchart TD
    LOG["Log 406 inequivalent arg"] --> RV["Identify resource + vhost + current/received"]
    RV --> ACT["Read broker actual properties"]
    ACT --> SRC["Compare with GitOps / Spring / Java / Operator"]
    SRC --> Q{"Does resource hold data / matter?"}
    Q -->|"Yes"| SAFE["Keep resource; fix declaration or plan migration"]
    Q -->|"No, lab only"| LAB["Can recreate test resource with approval"]
    SAFE --> DEC{"Mutable policy or immutable property?"}
    DEC -->|"Mutable"| POLICY["Use planned policy, check precedence"]
    DEC -->|"Immutable"| MIG["Versioned queue/exchange migration"]
    POLICY --> VER["Verify declaration OK + publish/consume + data"]
    MIG --> VER
    LAB --> VER
```

### 4.2. Questions to Answer Before Intervening

1. Does the queue hold `messages_ready`, `messages_unacknowledged`, or quorum replicated data?
2. How many producers/consumers use the resource, and is a rolling deploy running concurrently?
3. Are message ordering and prevention of duplicate side effects mandatory?
4. Do durable outbox/inbox, publisher confirms, dead-letter policies, and backup/restore exist?
5. Is the mismatch caused by a **typo** in one service, or did the business contract actually **change**?
6. Can you **recover immediately** by aligning code to the existing property without touching the broker?

In production incidents, **fixing the client declaration to match the existing resource** is usually safer than deleting the queue. If the existing property violates business requirements, migrate properly rather than "leaving it wrong."

## 5. Inspecting Actual Resources via CLI and Management API

### 5.1. Reading Queues via `rabbitmqctl`

On an authorized broker node, **read-only**:

```bash
# List vhosts; never assume every resource lives in '/'.
rabbitmqctl list_vhosts

# Actual columns for queues in vhost /orders.
rabbitmqctl list_queues -p /orders \
  name type durable auto_delete arguments \
  policy operator_policy messages_ready \
  messages_unacknowledged consumers

# Exchanges in the same vhost.
rabbitmqctl list_exchanges -p /orders \
  name type durable auto_delete internal arguments

# Check policies that may affect effective options.
rabbitmqctl list_policies -p /orders
rabbitmqctl list_operator_policies -p /orders
```

Some RabbitMQ versions do not support all `list_queues` fields; check `rabbitmqctl help list_queues` for your version and drop unsupported fields rather than altering the broker. Notes:

- `arguments` are the x-arguments **stored in the declaration**.
- `policy`/`operator_policy` reflect applied policies, not that every key became a client-sent x-argument.
- `type` is the actual queue type, such as `classic` or `quorum`.
- `messages_unacknowledged`/`messages_ready` indicate **data-loss risk if deleted**.

For an exchange mismatch, check `type` first: changing `direct` to `topic` alters binding/routing semantics and cannot be "quick-fixed" via policy when exchange types differ.

### 5.2. Management HTTP API: Reading a Specific Queue

Suppose vhost is `/orders` and queue is `orders.billing.q`; URL-encode both vhost and resource name. For vhost `/`, the path segment is `%2F`; for `/orders`, it is `%2Forders`:

```bash
# curl prompts interactively for password when only username is provided.
# Use HTTP localhost in lab only; use HTTPS in production.
curl --fail --silent --show-error \
  --user "$RMQ_ADMIN_USER" \
  'http://127.0.0.1:15672/api/queues/%2Forders/orders.billing.q'

# Corresponding exchange (GET only).
curl --fail --silent --show-error \
  --user "$RMQ_ADMIN_USER" \
  'http://127.0.0.1:15672/api/exchanges/%2Forders/orders.events'
```

If resource names contain spaces, `#`, `?`, `/`, or Unicode characters, URL-encode **each path segment** rather than concatenating raw names. Avoid passing credentials in command-line arguments, chats, or CI logs. If an approved admin script with tokens/Secret Manager exists, use it.

Example queue object (many fields omitted):

```json
{
  "name": "orders.billing.q",
  "vhost": "/orders",
  "type": "quorum",
  "durable": true,
  "auto_delete": false,
  "arguments": {
    "x-queue-type": "quorum"
  },
  "messages_ready": 1200,
  "messages_unacknowledged": 36
}
```

This is an **illustrative example**, not real output from an environment. If a queue holds 1,200 Ready and 36 Unacked messages, **never** delete and recreate it to fix `durable` or `x-queue-type`, as messages and delivery states will be lost.

### 5.3. Passive Declare Only Checks Existence

```java
channel.queueDeclarePassive("orders.billing.q");
channel.exchangeDeclarePassive("orders.events");
```

**Passive declare is not an update or full property comparison tool.** It mainly checks whether the resource exists; a passive queue declare returns message/consumer counts, but does not verify all of `durable`, `x-queue-type`, TTL, and effective policy. To compare properties, use `rabbitmqctl`/HTTP API/topology definitions for your version.

If passive declare targets a missing resource, the broker returns `404` and closes the channel; therefore use a **separate diagnostic channel**, never a channel holding important publish confirms or consumer ACKs.

### 5.4. Collecting Logs and Answering "Who Declared It?"

On the application side:

- Search for `PRECONDITION_FAILED`, `inequivalent arg`, queue/exchange name, vhost, `reply-code`, and channel ID.
- Record pod version/image Git SHA and deployment timestamp.
- Inspect Java/Spring config classes for `@Bean Queue/Exchange/Binding`, `RabbitAdmin`, `Declarables`, `AnonymousQueue`, `QueueBuilder`, or startup scripts.
- On Kubernetes, check **Deployment/Helm/Argo CD/Flux** versions and Topology Operator CR status, not just one pod's logs.
- Determine **how many app replicas** are running across two different versions; a rolling deploy can cause old and new code to alternate redeclaring.

On the broker side:

- Check channel closure logs, connection name, user, and vhost.
- Check actual resource properties/queue type and message counts.
- Check user/operator policies and default queue type (DQT).
- Check whether anyone imported definitions or edited via Management UI right before the failure.

### 5.5. Do Not Use "Try and See" on Production Queues

Calling `queueDeclare` with various combinations of x-arguments to see when 406 stops both closes multiple channels and risks **creating unintended resources** if the name/vhost is wrong. **Read** the state first and redeclare only after verifying the contract.

## 6. Java Client: Safely Reproducing Mismatch on a Dedicated Test Resource

This lab runs against a RabbitMQ Java Client and test broker. Use a random queue name and `durable=false` so production queues are untouched. Never run on a vhost holding real business traffic.

### 6.1. Maven Dependency

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
</dependency>
```

The `amqp-client` version should come from your project's BOM/dependency management or be pinned appropriately. Never copy an arbitrary version from an old article into a production app.

### 6.2. Queue Durable Mismatch Demo

```java
package com.example.rabbitmq.troubleshooting;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.UUID;

public final class QueueDeclareMismatchDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("lab_user");
        factory.setPassword("lab_password");
        factory.setVirtualHost("/");

        String queue = "lab.inequivalent." + UUID.randomUUID();

        try (Connection connection =
                factory.newConnection("declare-mismatch-lab")) {

            // 1. First declaration succeeds.
            try (Channel create = connection.createChannel()) {
                create.queueDeclare(
                        queue, false, false, false, null);
            }

            // 2. Same name, different durable => 406.
            try (Channel wrong = connection.createChannel()) {
                try {
                    wrong.queueDeclare(
                            queue, true, false, false, null);
                    throw new AssertionError("Expected a mismatch");
                }
                catch (IOException expected) {
                    // The client may wrap a ShutdownSignalException
                    // with the channel.close(406) reason.
                    Throwable cause = expected.getCause();
                    System.out.println("Expected declare failure: "
                            + expected.getMessage());
                    if (cause instanceof ShutdownSignalException signal) {
                        System.out.println("Shutdown reason: "
                                + signal.getReason());
                    }
                }
            }

            // 3. New channel; declaration matches actual state.
            try (Channel correct = connection.createChannel()) {
                correct.queueDeclare(
                        queue, false, false, false, null);
                System.out.println("Matched existing queue");

                // Cleanup ONLY our uniquely named empty lab queue.
                correct.queueDelete(queue, true, true);
            }
        }
    }
}
```

**Read the code before running:**

1. Use a dedicated lab user/vhost; do not use `guest/guest` from a remote machine because RabbitMQ restricts `guest` remote access by default.
2. `IOException` from `queueDeclare` is how the Java Client typically surfaces server errors; exact exception strings/causes vary by client version.
3. Once a channel closes with `406`, **never** send `basicPublish`/`basicAck` on it.
4. `correct.queueDeclare(...)` only re-verifies; it **does not change** `durable` from false to true.
5. `queueDelete(queue, ifUnused=true, ifEmpty=true)` is a guarded cleanup for the **randomly named lab queue**. If non-empty or in use by a consumer, the broker refuses; never use similarly on production queues.
6. `try-with-resources` closing an already-closed channel may need no extra handling; avoid relying on exact exception text when automated tests can inspect the broker reply code.

### 6.3. Reading Error Code 406 from `ShutdownSignalException`

To classify by protocol reply:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.ShutdownSignalException;

static boolean isPreconditionFailed(Throwable error) {
    for (Throwable cursor = error;
            cursor != null; cursor = cursor.getCause()) {
        if (cursor instanceof ShutdownSignalException signal
                && signal.getReason() instanceof AMQP.Channel.Close close) {
            return close.getReplyCode() == 406;
        }
    }
    return false;
}
```

**Do not retry 406 as a transient error:** if the application keeps sending the same wrong queue/exchange definition, opening a new channel only triggers 406 again. Mark it as a **configuration error**, alert/roll back the deployment, and restart only after the definition or migration is fixed.

### 6.4. Exchange Mismatch on Another Channel

```java
// Run ONLY with a random exchange name and lab vhost.
String exchange = "lab.exchange." + UUID.randomUUID();
try (Channel ch = connection.createChannel()) {
    ch.exchangeDeclare(exchange, "direct", false);
}

try (Channel ch = connection.createChannel()) {
    // Existing type=direct, received type=topic: 406.
    ch.exchangeDeclare(exchange, "topic", false);
}
```

Do not copy this snippet directly into production; clean up the non-durable lab exchange only after verifying no real bindings/traffic use it. This snippet is for **error diagnosis**, not a standard deployment topology.

## 7. Optional Arguments, Policies, and Default Queue Type: Subtle Corner Cases

### 7.1. Client `x-arguments` vs Policy-Defined Values

RabbitMQ allows configuring several options via **user policies**, such as TTL, dead-letter exchange, and queue length limit. When all three exist simultaneously:

- **Client-provided `x-arguments`** set when declaring the queue.
- **User policy** matched by regex/tags.
- **Operator policy** setting administrative bounds.

you cannot simply say "policies always override code." For matching keys, **client `x-arguments` generally take precedence over user policies**, while **operator policies enforce constraints under their own rules** (especially numeric limits, which typically pick the more restrictive value). Policies cannot turn an **immutable** property into a mutable one.

### 7.2. A More Flexible Design

**Avoid hardcoding in every service:**

```java
Map<String, Object> args = Map.of(
        "x-message-ttl", 60000,
        "x-dead-letter-exchange", "orders.dlx");
channel.queueDeclare(
        "orders.retry.q", true, false, false, args);
```

**Prefer (when approved by the topology owner):**

```bash
# First inspect current state and data:
rabbitmqctl list_queues -p /orders \
  name type durable auto_delete arguments
rabbitmqctl list_policies -p /orders

# Lab / approved change ONLY:
rabbitmqctl set_policy -p /orders retry-ttl \
  '^orders\.retry\.q$' \
  '{"message-ttl":60000,"dead-letter-exchange":"orders.dlx"}' \
  --apply-to queues
```

Applications can then declare the queue with only `durable`/`autoDelete` and mandatory **immutable arguments** (such as `x-queue-type`) rather than pinning every mutable `x-arg`. **However, switching from hardcoded `x-arguments` to policies on an existing queue must be checked for equivalence and behavior first**; simply dropping keys in code does not automatically make declarations valid across all versions.

A new TTL/DLX policy can cause **waiting messages** to expire/dead-letter or alter queue routing unexpectedly. Changes need a rollout plan, not "tricks" to dodge 406.

### 7.3. Queue Type Is Immutable

`x-queue-type` selects `classic`, `quorum`, or `stream` at creation time. You **cannot** convert an existing classic queue to quorum merely by editing:

```yaml
# NOT a migration syntax!
arguments:
  x-queue-type: quorum
```

If the old queue is classic, you need a **new queue + data/consumer/producer migration** as shown in section 11.

### 7.4. DQT (Default Queue Type) and Relaxed Equivalence Checks

RabbitMQ supports setting a **default queue type** per vhost or node. When a client omits `x-queue-type`, the broker applies DQT to **newly created queues**; changing DQT **does not alter existing queues' types**.

Some versions support:

```ini
# Consider ONLY when transition compatibility is required
# and docs/version are checked; do not apply broadly to hide mismatches.
quorum_queue.property_equivalence.relaxed_checks_on_redeclaration = true
```

When enabled, equivalence checks on the `x-queue-type` header can be relaxed within documented limits—**which does not convert a classic queue into a quorum queue**. It is a conditional compatibility tool, not a fix for mismatches in `durable`, `exclusive`, or all `x-args`.

**Best practice:** have clients declare the exact actual type, with a clear topology owner and explicit migration. If relaxing checks temporarily for legacy transitions, narrow the scope, verify remaining invariants, and plan to remove reliance on the exception.

### 7.5. Numeric Types in `x-arguments`

In AMQP field tables, `120000` may be encoded as different numeric types depending on whether Java code uses `Integer`, `Long`, or a different serializer. Depending on argument and broker version, values/types may appear in the `received/current` diagnostic. Do not work around this by turning every value into a string; standardize typed contracts across producers and check docs per argument.

```java
// Example: x-message-ttl represents milliseconds.
Map<String, Object> typed = Map.of(
        "x-message-ttl", Integer.valueOf(120_000));
```

If an error shows differing received/current types, inspect API serialization and config binding. Do not assume every `Integer`/`Long` mismatch causes 406 across all RabbitMQ versions; rely on the **server reply** and actual documentation.

## 8. Spring AMQP and Spring Boot: Errors Occur Right at Startup

Spring AMQP can auto-declare topology via `RabbitAdmin` when the app opens a connection. Thus a change to `@Bean Queue` or `@Bean Exchange` can break startup before business code ever invokes `RabbitTemplate.convertAndSend`.

### 8.1. Correct Example for a Durable Quorum Queue

```java
package com.example.billing.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingTopology {
    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        // Valid ONLY if queue is new or existing queue is already quorum.
        return QueueBuilder.durable("orders.billing.q")
                .quorum()
                .build();
    }

    @Bean
    Binding billingBinding(
            Queue billingQueue, DirectExchange billingExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(billingExchange)
                .with("orders.created");
    }
}
```

**Critical limitation:** this code **assumes** `orders.events` is `direct` and `orders.billing.q` is `quorum`. If the broker actually holds a `topic` exchange or `classic` queue of the same name, the app hits 406; the code cannot magically convert them. **Do not switch `QueueBuilder.quorum()` to `classic()` just to make the app start if the project requires an HA quorum queue.**

In Spring Boot, depending on auto-configuration/`ConnectionFactory`, `RabbitAdmin` discovers `Queue`, `Exchange`, and `Binding` beans and declares them. A consumer app that only wants to *consume an existing queue* may **not** need to redeclare every resource if the platform manages topology and ownership is agreed upon.

### 8.2. Symptoms in Spring AMQP Logs

Common symptom:

```text
org.springframework.amqp.AmqpIOException:
  java.io.IOException
  ...
Shutdown Signal: channel error;
  protocol method: #method<channel.close>
  (reply-code=406, reply-text=PRECONDITION_FAILED -
   inequivalent arg 'x-queue-type' ...)
```

After a declare error, the listener container may fail to start or repeatedly attempt recovery depending on configuration. Other queues might not get declared because `RabbitAdmin` stops processing declarations by default upon an exception. Do not immediately raise `recoveryInterval`/retries; this is likely a **persistent config mismatch**, not RabbitMQ being slow.

### 8.3. Catching `DeclarationExceptionEvent`

Spring AMQP publishes `DeclarationExceptionEvent` when a declaration fails. Use it for structured logging and metrics:

```java
package com.example.billing.monitoring;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.core.DeclarationExceptionEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitDeclarationMonitor {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitDeclarationMonitor.class);

    @EventListener
    public void onDeclarationFailure(DeclarationExceptionEvent event) {
        Object resource = event.getDeclarable();
        Throwable error = event.getThrowable();
        log.error("RabbitMQ topology declaration failed; resource={}",
                resource, error);
        // Increment counter metric with bounded labels:
        // service, resourceType, errorClass.
        // Never put connectionId/eventId into Prometheus labels.
    }
}
```

`event.getDeclarable()` may be `null` for broker-named queues. The event signals a failed operation; **it does not replace** broker state inspection, and handlers must never delete resources automatically.

### 8.4. Why `ignoreDeclarationExceptions` Is Not a Topology Fix

Spring `RabbitAdmin` provides:

```java
RabbitAdmin admin = new RabbitAdmin(connectionFactory);
admin.setIgnoreDeclarationExceptions(true);
```

When enabled, `RabbitAdmin` may log the error and continue declaring remaining resources, depending on version and element. However:

- **The actual queue keeps its old properties.**
- A consumer may receive/ACK messages on a queue whose semantics **violate the contract** (e.g., classic instead of quorum, different TTL).
- The 406 error still happens; only Spring's exception handling changed.
- During mixed production deployments, warnings are easily ignored, leaving topology drift unresolved.
- If the app truly needs quorum, "continuing to run" on a classic queue is an unacceptable **data-safety degradation**.

**Recommendation:** fail-fast by default or surface a clear degraded state for critical topology; use ignore only with approval during temporary migrations, paired with monitoring/alerts, an expiration deadline, and a remediation plan. Never enable globally as a trick to bypass 406.

### 8.5. Multiple `RabbitAdmin`s and Auto-Declare Ownership

In a Spring app with multiple `ConnectionFactory` or `RabbitAdmin` beans, admins with auto-startup enabled may declare all `Declarable` beans unless explicitly scoped. Consider:

- `RabbitAdmin#setExplicitDeclarationsOnly(true)`: admin declares only explicitly assigned beans.
- `Declarable#setAdminsThatShouldDeclare(...)`: assigns owner admin(s) to a `Queue`/`Exchange`/`Binding`.
- `Declarable#setShouldDeclare(false)`: lets platform/Topology Operator create the resource while the app only references the name (when appropriate).

Example bean that **does not self-declare** when runtime only consumes:

```java
@Bean
Queue existingBillingQueueReference() {
    Queue queue = new Queue("orders.billing.q", true);
    queue.setShouldDeclare(false);
    return queue;
}
```

Depending on container setup, you may not need a `Queue` bean at all—just `@RabbitListener(queues = "orders.billing.q")`. In that case, **provision topology before app rollout** and verify startup/permissions. `setShouldDeclare(false)` does not alter existing queues or stop RabbitMQ from rejecting mismatches elsewhere; it only skips declaring from that bean.

### 8.6. `missingQueuesFatal` Is Not a 406 Workaround

Listener container attribute `missingQueuesFatal` applies when a queue **does not exist or cannot be found** at startup. Turning it off does not fix a queue that **exists with inequivalent properties**. Nor should you randomly toggle `autoDeclare` or recovery settings while the source of truth is unclear.

## 9. Kubernetes and Messaging Topology Operator: Two Control Systems

If RabbitMQ runs on Kubernetes, distinguish:

- **RabbitMQ Cluster Operator**: manages RabbitMQ brokers, Pods, StatefulSets, PVCs, Services, TLS, and the `RabbitmqCluster` CR.
- **RabbitMQ Messaging Topology Operator**: creates/maintains `Queue`, `Exchange`, `Binding`, `Policy`, `User`, `Vhost`, and other resources inside RabbitMQ.

The Topology Operator cannot "force" the broker to mutate an immutable property. If you edit a `Queue` CR spec while the actual queue has incompatible properties, the Operator logs reconciliation errors; if apps also self-declare the same resource, reconciliation continues to fight them.

### 9.1. Inspecting Queue/Exchange CRs

```bash
kubectl -n messaging get queues.rabbitmq.com
kubectl -n messaging get exchanges.rabbitmq.com
kubectl -n messaging get bindings.rabbitmq.com

kubectl -n messaging describe queue orders-billing
kubectl -n messaging get queue orders-billing -o yaml
kubectl -n messaging describe exchange orders-events
```

These commands work only if Messaging Topology Operator CRDs are installed. The CR name `orders-billing` is the **Kubernetes resource name**, which may differ from `spec.name: orders.billing.q` inside RabbitMQ; do not compare the wrong names.

### 9.2. Sample CR and Delete/Recreate Risk

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-billing
  namespace: messaging
spec:
  name: orders.billing.q
  vhost: /orders
  durable: true
  autoDelete: false
  type: quorum
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: orders-rmq
```

This is a **contract illustration**: verify the field schema for your installed Topology Operator version via `kubectl explain queue.spec`. On Operator versions supporting `deletionPolicy: retain`, deleting the Kubernetes CR keeps the RabbitMQ resource; the default `delete` can **delete the queue and lose messages** when the CR is deleted. Never guess CR names or `deletionPolicy` in production.

**Remember:** CR `spec.type: quorum` differs in syntax from AMQP client `x-queue-type=quorum`, yet both aim to create a quorum queue. If the existing queue is classic, changing the CR to quorum is not an in-place migration.

### 9.3. Finding the Culprit When Both Spring and Operator Manage Resources

A common situation:

```text
GitOps/Topology Operator:
  orders.billing.q  durable=true  type=quorum

Old Spring service release:
  QueueBuilder.durable("orders.billing.q")
  // Does not declare x-queue-type; DQT might differ

New Spring service release:
  QueueBuilder.durable("orders.billing.q").quorum()

RabbitMQ actual queue:
  classic or quorum, depending on whichever created it first.
```

Runbook:

1. Read the actual queue `type/durable/arguments` on the broker.
2. Read the `Queue` CR and Operator status conditions/events.
3. Read Spring bean/runtime configuration across **all replicas**.
4. Identify RabbitMQ version, DQT, and relaxed equivalence policy.
5. Designate **one** owner; if the platform manages it, disable **app redeclaration** or align the app declaration to the exact contract.
6. If the actual queue type violates business goals, plan a migration to a new queue.
7. Verify messages/consumers, not just CR Ready or Pod Running.

### 9.4. GitOps "Reconcile" Cannot Update Immutable RabbitMQ State

Never use:

```text
kubectl delete queue orders-billing
kubectl apply -f new-queue.yaml
```

as a default fix. Deleting a CR can trigger deletion of the RabbitMQ queue depending on `deletionPolicy`, wiping out all Ready/Unacked data. Even if apps use outbox/idempotency, migrations must still be managed rather than treating data loss as harmless.

## 10. Deciding How to Fix: Keep As-Is, Change Policy, or Migrate?

| Requirement | Action | Need a New Resource? |
| --- | --- | --- |
| Code mistakenly sets `durable=false`, broker correctly has `true` | Fix bean/declare to `true`; roll back bad release | No |
| Code declares `topic`, broker exchange is rightly `direct` | Revert code to `direct` if contract requires `direct` | No |
| Want to change actual exchange from `direct` to `topic` | Create a new versioned exchange, migrate bindings/publishers | **Yes** |
| Want to move classic queue to quorum | Create a **new quorum queue**, migrate data and consumers | **Yes** |
| Want to change `durable` or `autoDelete` of an existing queue | Use a new resource/migration when truly needed | Usually yes |
| Want to change `x-max-priority` of a classic queue | Create a new queue with the right priority count | **Yes** |
| Want to change policy-managed TTL/DLX/max length | Update policy within scope with verification | Usually no |
| App sends x-args inequivalent to existing queue | Align contract/owner; review policies and redeclaration rules | Depends on argument type |
| Wrong vhost | Fix client vhost/permissions; do not merge data silently | Depends on existing data |
| Dedicated RPC reply queue hits `RESOURCE_LOCKED` | Use broker-named queue with proper exclusive lifecycle | Create new temporary queue |

Before any change, **prefer fixing the client declaration** to restore service if the broker's actual state matches the contract. If the business contract requires changing an immutable property, create a data/rollback plan rather than editing one key and hoping RabbitMQ auto-converts types.

## 11. Safe Migration When Immutable Properties Truly Must Change

### 11.1. Why Not "Delete + Redeclare"?

Suppose queue `orders.billing.q` holds 120,000 Ready and 2,000 Unacked messages and is classic. The platform team wants to switch to quorum for node fault tolerance.

**Wrong:**

```text
1. rabbitmqctl delete_queue orders.billing.q
2. Redeclare orders.billing.q x-queue-type=quorum
3. Resume producers/consumers
```

Deleting the queue can **wipe out all Ready/Unacked messages** and bindings; active publishers/consumers will error, and there is no rollback to recover messages if the outbox is incomplete. Changing `x-queue-type` **is not** an in-place migration.

**Right:** create a **new versioned queue**, shift traffic and verify, and retire the old queue only after zero messages and zero publishers/consumers remain. Use `Shovel`/controlled replay for existing backlog, combined with idempotency and message reconciliation.

### 11.2. Classic → Quorum Migration Diagram

```mermaid
flowchart TB
    PUB["Producers: Order service"] --> X{{"orders.events exchange"}}
    X -->|"Routing key orders.created"| OLD[("orders.billing.q<br/>Classic, OLD")]
    X -->|"After cutover / new binding"| NEW[("orders.billing.v2.q<br/>Quorum, NEW")]
    OLD -->|"Shovel or migration worker<br/>ACK source after target confirm"| NEW
    OLD --> C1["Old consumer / drain"]
    NEW --> C2["Billing v2 consumer<br/>Idempotent inbox"]
    SRC[("Durable Outbox / event source")] -.-> PUB
    C2 --> DB[("Billing DB + unique eventId")]
```

This diagram shows **options across different phases**, not a recommendation to enable all arrows at once. If the exchange has **two bindings** to OLD and NEW during an overlap window, every publish is routed to **both queues**. If Shovel simultaneously moves OLD→NEW, NEW receives **two copies** of the same event. Design the transition deliberately so you do not accidentally enable all three paths at once.

### 11.3. Step-by-Step Migration Process

1. **Baseline:** snapshot config (definitions, policies, type, arguments), Ready/Unacked/bytes, DLQ, consumer count, routing, quorum health, and event ID watermark.
2. **Ensure recoverability:** verify durable outbox or replay source, sufficient storage/IOPS, retry limits, and event ID reconciliation capability.
3. **Create the new queue:** `orders.billing.v2.q` with `x-queue-type=quorum`, durable, proper DLX/policies, verified membership/leader. Do not delete the old queue.
4. **Deploy new consumers:** roll out Billing v2 with inbox/idempotency. Initially keep consumers **paused** if needed to verify topology and security.
5. **Choose cutover strategy:** pause publishers/consumers briefly if strict FIFO ordering is required; or accept at-least-once/duplicates during overlap with inbox deduplication.
6. **Move old messages:** use Shovel or a consumer→publisher forwarder with confirms: ACK source only after destination publish is confirmed/routed. Account for retries/UNKNOWN and preserve `eventId`.
7. **Switch bindings/producers:** within a controlled window, route new publications to the new queue; monitor `mandatory returns` and publisher confirms.
8. **Drain old queue:** confirm Ready/Unacked reach 0, no producers still route to OLD, and no Shovel messages remain pending.
9. **Reconcile:** compare unique event IDs across outbox, old+new queues, downstream inbox/DB, DLQ, confirm logs, and consumer side effects.
10. **Keep a rollback window:** if rollback is needed, restore routing cleanly without leaving two consumers causing uncontrolled double side effects. Retain the old queue for a policy-defined period.
11. **Retire old:** after approval, remove old bindings/CR/queue per runbook once data safety is confirmed; export definitions beforehand.

**Never promise zero downtime and zero duplicates universally for every migration.** Preserving every event across confirm/ACK timeouts requires understanding at-least-once delivery and designing idempotent side effects. If strict global ordering is mandatory, use a single-writer/cutover barrier or application-level ordering.

### 11.4. Creating the Destination Queue with Spring AMQP

This bean is for the **new queue**, without modifying the old queue:

```java
package com.example.billing.config;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingV2Queue {
    @Bean
    Queue billingV2QuorumQueue() {
        return QueueBuilder.durable("orders.billing.v2.q")
                .quorum()
                .build();
    }
}
```

For a consumer-only app, if the Topology Operator manages the new queue, this bean may not be needed at runtime; prefer a single owner.

### 11.5. Creating the Destination Queue with Messaging Topology Operator

```yaml
apiVersion: rabbitmq.com/v1beta1
kind: Queue
metadata:
  name: orders-billing-v2
  namespace: messaging
spec:
  name: orders.billing.v2.q
  vhost: /orders
  durable: true
  autoDelete: false
  type: quorum
  deletionPolicy: retain
  rabbitmqClusterReference:
    name: orders-rmq
```

**Do not apply** to production without checking Topology Operator version, CR schema, and owner. When switching routing, creating the new queue alone is not enough: you also need new bindings, publisher mappings, listener queue names, and matching vhost permissions.

### 11.6. Shovel for Moving Old Messages: Where Duplicates Can Happen

RabbitMQ Shovel reads from the old queue and publishes to the new queue. With `on-confirm` acknowledgement mode, Shovel waits for a destination publisher confirm before ACKing the source, reducing message loss during transfer. However, if the destination receives a message and the confirm/ACK is lost, Shovel may resend the **same event**. Therefore:

- Preserve stable `messageId`/`eventId`.
- Monitor Shovel status, transfer throughput, source backlog, and target queue arrival.
- Never ACK source before destination confirms **and routes properly**.
- Never unknowingly enable dual OLD+NEW fanout bindings simultaneously with Shovel.
- Check DLX, message persistence, TTL, and headers during transfer.
- Always enforce an idempotent consumer inbox.
- If strict order is required, verify prefetch/concurrency and cutover barriers separately.

### 11.7. Exchange Type Migration Is Even Riskier Because Routing Changes

To move `orders.events` from `direct` to `topic`, create `orders.events.v2` as `topic`, write exact binding patterns, and switch producer routing:

```text
OLD:
  exchange orders.events       type=direct
  binding key orders.created   -> queue orders.billing.q

NEW:
  exchange orders.events.v2    type=topic
  binding pattern orders.*     -> queue orders.billing.v2.q
```

In `topic`, `*` matches **one** word in the routing key and `#` matches **zero or more** words; in `direct`, binding keys match exact strings. Never create a new exchange with unreviewed wildcard patterns that could over-route or under-route events. Enforce `mandatory=true` and returns to catch unroutable publishes after cutover.

### 11.8. Changing Mutable TTL/DLX Policies Differs from Immutable Migration

If the business only wants to raise retry TTL from 60s to 120s, first verify the key can be managed dynamically via policy on that queue/version and that clients **do not hardcode conflicting x-arguments**. Stage the new policy in a lab, verify expiry/dead-letter behavior, and roll out by vhost/pattern with approval. Do not needlessly create a "queue v2" when a dynamic policy handles it safely; conversely, never try to use a policy to change `x-queue-type`.

## 12. Preserving Data: Publisher Confirms, Consumer ACKs, DLQ, and Idempotency

Declaration errors usually surface before listeners/producers serve normally, yet during rolling deployments or network recovery, messages may already be **in-flight**:

### Publisher Side

- If exchange/queue declaration fails before publishing, **do not mark the outbox row as SENT**.
- If a channel closes with outstanding publisher confirms, unsettled attempts are **UNKNOWN**; do not assume the broker never stored them.
- When retrying an attempt, preserve the **business `eventId`**, use a new `attemptId`, and apply backoff/jitter.
- Enable **publisher confirms** and handle **mandatory returns**: a confirm ACK does not prove a message entered a queue if the publish was unroutable.
- Never re-emit an entire batch with new event IDs; that creates duplicate side effects that are hard to deduplicate.

### Consumer Side

- Send consumer manual ACKs or container-managed ACKs **after DB transaction commit**, never earlier just to "shrink the queue."
- When a consumer loses its channel due to a declaration error, unacked deliveries may be requeued/redelivered.
- Every business side effect needs an **idempotency key**/unique inbox constraint on `eventId`.
- When a message cannot be processed, use bounded retries, DLX/DLQ, and owner triage. Never use infinite `basicNack(requeue=true)` causing a hot loop.
- During migration, old/new consumers might both process the same logical event; reconcile unique event IDs.

### Sample SQL Inbox/Outbox

```sql
-- PostgreSQL illustration; migrations and indexes must be reviewed.
CREATE TABLE consumed_event (
    event_id       varchar(128) PRIMARY KEY,
    consumer_name  varchar(128) NOT NULL,
    processed_at   timestamptz NOT NULL DEFAULT now()
);

-- Within one DB transaction:
-- 1. INSERT eventId into inbox if not present.
-- 2. If INSERT conflicts, skip business side effect.
-- 3. If new, write side effect + commit, then send AMQP ACK.
```

If **multiple independent consumer groups** must process the same event, keying solely on `event_id` in a shared table fails because group A's insert makes group B treat it as a duplicate. Use a composite primary key **`(consumer_name, event_id)`** or a separate inbox table per consumer service.

```sql
CREATE TABLE consumed_event_per_service (
    consumer_name varchar(128) NOT NULL,
    event_id      varchar(128) NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

**Exactly-once effect** applies only within the protected transaction/side effect boundary; RabbitMQ AMQP can still **deliver at-least-once** and create physical duplicates. If the side effect is an HTTP API lacking idempotency keys, a local DB inbox alone cannot guarantee exactly-once external side effects.

## 13. Automated Diagnostics, Metrics, and Observability

### 13.1. Metrics to Emit from the Application

RabbitMQ can expose connections/channels, yet `PRECONDITION_FAILED` itself is usually detected fastest via application error logs, Spring `DeclarationExceptionEvent`, and protocol close reasons. Suggested custom metrics:

| Suggested Metric | Low-Cardinality Labels | Meaning |
| --- | --- | --- |
| `app_rabbitmq_declare_failure_total` | `service`, `resource_kind`, `reply_code`, `environment` | Failed declaration count |
| `app_rabbitmq_channel_closed_total` | `service`, `reason_class` | Abnormal channel closures |
| `app_rabbitmq_topology_expected_version` | `service`, `topology_version` | Expected contract version |
| `app_rabbitmq_topology_check_success` | `service`, `vhost_group` | 1 when startup compatibility check passes |
| `app_rabbitmq_publisher_unknown_total` | `service`, `exchange` | Unsettled attempts after channel close |
| `app_rabbitmq_consumer_startup_failure_total` | `service`, `listener_id` | Containers failing to start |

These are **custom metric names**, not built-in RabbitMQ series. Never use `queueName` if thousands of queues are created dynamically, and never use `messageId`/`eventId`/`channelId` as Prometheus labels. Specific IDs belong in **structured logs/traces** with redaction and retention policies.

### 13.2. Illustrative Alert and Dashboard

```promql
# Any topology declaration failure in past 10 minutes.
increase(
  app_rabbitmq_declare_failure_total{
    environment="prod"
  }[10m]
) > 0
```

For critical services, this can act as a **deployment blocker**, though do not page critically on an optional lab resource that has no business impact. Dashboard panels:

- Deployments/version/canary status.
- Rate of `406` errors broken down by queue/exchange and service.
- Consumer count vs expected listeners; per-queue Ready/Unacked/Total.
- Publisher confirmed/returned/UNKNOWN attempts.
- RabbitMQ channel churn and connection recovery.
- Quorum queue type/leader, TTL/DLX policy changes.
- Topology Operator reconcile status and GitOps drift.

### 13.3. Useful Structured Log

```json
{
  "time": "2026-11-28T03:00:00Z",
  "environment": "prod",
  "service": "billing-worker",
  "release": "billing-2.4.1",
  "rabbitmqCluster": "rmq-orders",
  "vhost": "/orders",
  "resourceKind": "queue",
  "resourceName": "orders.billing.q",
  "amqpReplyCode": 406,
  "mismatchedProperty": "x-queue-type",
  "received": "quorum",
  "current": "classic",
  "action": "blocked-rollout"
}
```

This log is **abbreviated and illustrative**, not a real event. Never log credentials, connection URIs with passwords, full message payloads, or customer details.

### 13.4. CI/CD Topology Contract Tests

A solid pipeline verifies:

1. Definitions/CRs/Java Queue builders across services agree on **cluster/vhost/name/type**.
2. `durable`/`exclusive`/`autoDelete` and immutable x-arguments match.
3. Mutable changes owned by **policies** are checked for scope/priority.
4. Spin up an ephemeral lab RabbitMQ broker of a compatible release.
5. First declaration succeeds; **second declaration with the same contract** is idempotent.
6. A second declaration violating contract properties triggers 406 on a separate channel.
7. Production resources are never auto-deleted when schema migration fails.
8. Verify publisher mandatory returns/confirms and consumer idempotency after rollout.

Do not only "test app startup on an empty broker": production already holds **queues from previous releases**, so test **redeclaration against persisted topology** or seed the broker from source-of-truth definitions.

## 14. Integration Tests with Testcontainers and JUnit 5

To verify the broker actually returns `406`, tests need a real RabbitMQ instance in isolation, not just a mocked `RabbitAdmin`. Testcontainers provides `RabbitMQContainer` for an isolated test broker without touching production.

### 14.1. Test Dependencies

```xml
<!-- Test scope only; versions managed by BOM/test platform. -->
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
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <scope>test</scope>
</dependency>
```

The code below illustrates Testcontainers Java 1.x. For newer Testcontainers major versions, adjust artifact coordinates/APIs per release docs. CI must provide an approved Docker/container runtime; never connect integration tests to production RabbitMQ.

### 14.2. Testing Redeclare, 406, and Channel Recovery

```java
package com.example.rabbitmq.troubleshooting;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class QueuePropertyEquivalenceIT {
    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.3-management"))
                    .withEnv("RABBITMQ_DEFAULT_USER", "lab_user")
                    .withEnv("RABBITMQ_DEFAULT_PASS", "lab_password");

    @Test
    void mismatchedDurableClosesOnlyDeclarationChannel()
            throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(rabbit.getHost());
        factory.setPort(rabbit.getAmqpPort());
        factory.setUsername("lab_user");
        factory.setPassword("lab_password");

        String name = "lab.406." + UUID.randomUUID();
        try (Connection connection = factory.newConnection()) {
            try (Channel create = connection.createChannel()) {
                create.queueDeclare(name, false, false, false, null);
            }

            IOException failure;
            try (Channel wrong = connection.createChannel()) {
                failure = assertThrows(IOException.class,
                        () -> wrong.queueDeclare(
                                name, true, false, false, null));
                assertFalse(wrong.isOpen());
            }

            assertTrue(isPreconditionFailed(failure));
            assertTrue(connection.isOpen());

            // New channel and correct declaration.
            try (Channel correct = connection.createChannel()) {
                correct.queueDeclare(
                        name, false, false, false, null);
                correct.queueDelete(name, true, true);
            }
        }
    }

    static boolean isPreconditionFailed(Throwable error) {
        for (Throwable t = error; t != null; t = t.getCause()) {
            if (t instanceof ShutdownSignalException signal
                    && signal.getReason() instanceof AMQP.Channel.Close close
                    && close.getReplyCode() == 406) {
                return true;
            }
        }
        return false;
    }
}
```

**What this test demonstrates:**

1. Test queue uses a dedicated prefix/UUID, never touching production queues.
2. First declaration succeeds; second declaration with different `durable` triggers 406.
3. The error hits only the **channel**, leaving the connection usable for other channels.
4. Opening a new channel with matching properties succeeds and cleans up the test resource via conditional delete.
5. It does not try to turn an existing non-durable queue into durable by redeclaring.

**Version note:** `rabbitmq:4.3-management` is illustrative; choose a tag supported by your registry/CI and compatible version. This documentation step does not execute Maven/JUnit/Gradle.

### 14.3. Spring Boot Contract Tests

Applications should also test:

- `RabbitAdmin` startup against a broker holding **definitions from the prior release**, not just an empty broker.
- Redeclaring with the same contract succeeds; x-arguments do not serialize differently.
- For quorum queues, verify actual `type=quorum` via HTTP API/CLI, not just the app bean name.
- Listeners subscribe and receive messages via the expected routing key/binding.
- An intentional mismatch on an immutable property fails fast without deleting the queue.
- Publisher confirms, mandatory returns, and consumer idempotency continue working after rollout.

CI testing only on a "clean install" misses **old resources persisted from past releases**. Use seeded topology/contract snapshots and test multiple app versions when doing rolling deploys.

## 15. Scenario-Based Diagnostic Exercises

Run all exercises below on a **lab RabbitMQ / test vhost**, with queues/exchanges dedicated to training. Never delete or modify any resource holding production messages, even via Kubernetes CRs.

### Exercise 1 — Durable Mismatch

Create queue `lab.406.durable` with `durable=true`, then declare the same name with `durable=false` on a **new channel**.

**PASS:** capture error 406, identify `received/current`, and prove the broker kept existing `durable` intact. Declaring on a new channel with matching properties succeeds.

### Exercise 2 — Exchange Type Mismatch

Create exchange `lab.406.ex` of type `direct`, then declare type `topic`. Read error text and check `rabbitmqctl list_exchanges`.

**PASS:** exchange stays `direct`; explain why changing type alters routing semantics.

### Exercise 3 — TTL Mismatch in `x-arguments`

Create queue `lab.406.ttl` with `x-message-ttl=60000`, then redeclare `120000`. Read `arguments` via HTTP API.

**PASS:** identify milliseconds, `received/current`, and when controlled policy management is preferable.

### Exercise 4 — `autoDelete` vs `durable`

Create `durable=true,autoDelete=false` and try `autoDelete=true` on another channel. Compare against changing `durable`.

**PASS:** understand these are independent properties and why declarations never auto-update them.

### Exercise 5 — Classic vs Quorum

Create a test classic queue, then try `x-queue-type=quorum`. If the broker uses relaxed checks and skips 406, use CLI to prove the queue is still classic.

**PASS:** never claim relaxed equivalence performs a migration.

### Exercise 6 — Default Queue Type

On a test vhost, change DQT per your RabbitMQ version docs. Create a new queue **omitting `x-queue-type`**, and inspect existing queues' types.

**PASS:** DQT affects only newly created queues, not existing ones.

### Exercise 7 — Immutable Classic Priority

Declare a test classic queue with `x-max-priority=5`, then try `10`.

**PASS:** observe the mismatch/behavior and design a v2 queue plan rather than attempting in-place updates.

### Exercise 8 — Exclusive Reply Queue

On the lab broker, have two connections try declaring the same exclusive queue name, then switch to broker-named exclusive reply queues.

**PASS:** distinguish `405 RESOURCE_LOCKED` from `406`, and explain reconnect races.

### Exercise 9 — Wrong Vhost

Create same-named queues in `/` and `/orders` with different properties. Log in to each vhost with matching credentials, inspect CLI/API, and observe the difference.

**PASS:** understand a resource key is **cluster + vhost + kind + name**.

### Exercise 10 — `RabbitAdmin` and `DeclarationExceptionEvent`

In a Spring Boot lab, define `@Bean Queue` conflicting with an existing resource. Capture `DeclarationExceptionEvent`, log the exception, and fix the bean.

**PASS:** do not leave `ignoreDeclarationExceptions` enabled as a permanent fix.

### Exercise 11 — Consumer Referencing Existing Queue Only

With platform-managed topology, use `@RabbitListener(queues="orders.billing.q")` without declaring unowned resources.

**PASS:** consumer starts when the queue is provisioned properly, with no competing sources of truth.

### Exercise 12 — Two-Release Rolling Deployment

Run service v1 defining a `direct` exchange and v2 defining a `topic` exchange of the same name in the lab.

**PASS:** see v2 fail with 406 while v1 keeps publishing; explain why this is cross-deployment config drift.

### Exercise 13 — Policy vs Client `x-argument`

On a test queue, try setting TTL via policy and via hardcoded `x-argument`. Inspect `arguments`, applied `policy`, and effective behavior; adjust the policy safely in the lab.

**PASS:** understand precedence and never use policies to alter `x-queue-type`.

### Exercise 14 — HTTP API Path Encoding

Query the queue via `/api/queues/%2Forders/orders.billing.q` and intentionally try the wrong path `/api/queues/%2F/...`.

**PASS:** distinguish wrong vhost/404 from declaration mismatch/406.

### Exercise 15 — Topology Operator Drift

On a Kubernetes lab running Messaging Topology Operator, create a `Queue` CR with `type=quorum`; let a Spring app try declaring classic. Inspect `kubectl describe queue`, Operator status, and RabbitMQ logs.

**PASS:** identify controller owner, actual type, and remediation/migration path.

### Exercise 16 — `deletionPolicy: retain`

On an **empty test queue**, create a `Queue` CR with `deletionPolicy: retain` if supported by your Operator version. Delete the lab CR and verify the queue remains in RabbitMQ. Compare against default `delete` on another empty test resource.

**PASS:** recognize deleting a CR can delete broker data; never use as a production rollback.

### Exercise 17 — Classic → Quorum Migration

Create an old classic queue and a new quorum queue with **two distinct names** on a test cluster with adequate quorum members. Publish 100 event IDs, run Shovel/migration worker confirming destination before ACKing source.

**PASS:** downstream inbox holds all unique event IDs; duplicate deliveries may happen without duplicate side effects.

### Exercise 18 — Direct → Topic Migration

Create a new exchange `lab.events.v2` instead of redeclaring the old exchange. Test binding patterns `orders.*` and `orders.#`, observing mandatory returns when keys miss.

**PASS:** no over-routing or under-routing during cutover.

### Exercise 19 — Consumer Redelivery After Channel Error

Have a lab consumer receive manual-ACK messages, then close its channel via a declaration error on that same test channel. On client reconnect, observe redeliveries and check the idempotent inbox.

**PASS:** business side effects commit once despite redeliveries. Never ACK on a closed channel.

### Exercise 20 — Seeded Topology Integration Test

Seed `RabbitMQContainer` with v1 definitions, then run v2 auto-declaration. Test one compatible case and one incompatible case.

**PASS:** CI blocks releases causing 406 before production without deleting resources or ignoring errors.

### Exercise 21 — Publisher Confirm UNKNOWN on Channel Close

In the lab broker, create an outstanding confirm attempt and trigger a declaration error on the same publishing channel. Track unsettled attempts and retry from the outbox using the same `eventId`.

**PASS:** never blindly mark sent/confirmed; consumer performs inbox deduplication.

### Exercise 22 — Writing a Rollback Runbook

Simulate a new release hitting `406 inequivalent x-queue-type` while the old classic queue holds 10,000 messages. Choose between rolling back code, aligning declarations, or migrating to a v2 queue.

**PASS:** includes owner, timeline, publish pause decision, message handling, rollback conditions, and **no queue purge/delete**.

## 16. Troubleshooting: Symptom → Cause → Next Step

| Symptom | Priority Diagnosis | Safe Action | Do Not Do |
| --- | --- | --- | --- |
| `inequivalent durable received false current true` | New app declares non-durable; queue is durable | Change app to `durable=true`; verify contract | Delete durable queue holding messages |
| `inequivalent type for exchange` | Exchange type `direct`/`topic` mismatch | Check business routing; roll back code or create exchange v2 | Try to "change type" by redeclaring |
| `inequivalent x-message-ttl` | Client hardcoded TTL differs from actual argument | Read arguments, policies; unify owner | Drop TTL or set 0 in production arbitrarily |
| `inequivalent x-queue-type` | Classic/quorum or DQT/relaxed check | Read actual `type`, server version; migrate if truly needed | Treat relaxed check as type conversion |
| `x-max-priority` mismatch | Max priority is immutable | Create v2 queue / roll back contract | Policy update to "change" max priority |
| `inequivalent auto_delete` | Client reply/temp queue vs shared queue | Fix lifecycle/queue name/owner | Blindly disable `autoDelete` if cleanup is needed |
| `RESOURCE_LOCKED 405` | Exclusive queue owned by another connection | Use broker-named reply queue | Retry reconnect/declare loop on same name |
| `NOT_FOUND 404` | Queue/exchange/vhost missing | Provision resource before app starts | Treat all 404s as 406s |
| `ACCESS_REFUSED 403` | Wrong permissions/user/vhost | Check `configure/write/read` ACLs | Use admin user in app to bypass |
| Spring app fails at bootstrap | `RabbitAdmin` auto-declared wrong resource | Read `DeclarationExceptionEvent` and actual state | Enable ignore exceptions globally |
| Some queues missing after deploy | Admin halted declarations after 406 | Fix first error; redeploy and verify | Treat missing queues as the sole root cause |
| Only one pod fails | Mixed app versions/rollout; per-pod config | Compare pod image/env/Secret/vhost | Restart all RabbitMQ nodes |
| K8s `Queue` CR `Ready=False` | Topology Operator reconcile error / CR mismatch | Read CR status, broker actual state, Operator logs | Delete CR immediately |
| Queue CR type change rejected by webhook | Immutable Queue CR field or broker property | Create planned v2 resource | Force delete CR/PVC to bypass validation |
| App still runs while ignoring 406 | Broker keeps **old actual state**, not desired state | Inspect side effects/SLO; enable alerts | Treat warnings as success |
| Publisher never gets confirm | Channel closed before settlement | Mark pending attempts UNKNOWN; retry from outbox | Resend with new ID and delete outbox |
| Consumer gets duplicate after restart | ACK lost / channel closed | Idempotent inbox then ACK | Blame duplicate delivery on RabbitMQ bug |
| `No route` despite exchange declare OK | Wrong binding key or vhost | Mandatory returns, check bindings | Edit unrelated durable/queue type |
| Messages lost after "fixing queue" | Queue was purged/deleted/recreated | Incident response / data reconciliation | Keep deleting DLQ/other queues |
| `rabbitmqctl list_queues` misses resource | Wrong vhost, name, offline queue, permission | Inspect vhosts/topology/status | Randomly create a same-named queue of another type |
| CLI/HTTP shows different type than app | Multiple owners or differing DQT | Contract diff, migration release plan | Hide mismatch with unreviewed relaxed config |

### 16.1. When the Error Recurs After Reconnect

RabbitMQ Java Client and Spring have automatic recovery. That **does not fix** a durable/TTL/type mismatch. Upon recovery, the client re-runs the bad declarations and the broker closes the channel again:

```text
network disconnect
  -> reconnect succeeds
  -> Spring RabbitAdmin redeclares queue
  -> 406 mismatch
  -> channel closed
  -> retry/recovery loop
```

Investigation path: halt unnecessary publish retries, capture the first exception, prepare a **compatibility patch** in the app/CR, and roll back if needed. Do not raise reconnect threads/retry rates to "power through" metadata errors.

### 16.2. When the Error Appears Only After a Production Environment Restore

After restoring definitions or reattaching data volumes, actual properties may reflect an **old schema** while the new app declares a new schema. Inspect:

1. RabbitMQ server version before/after restore.
2. Vhost DQT/policies/operator policies.
3. Restored queue/exchange definitions and whether data remains.
4. App image/config, Spring AMQP version, and `RabbitAdmin` behavior.
5. Feature flags/queue type compatibility and supported upgrade paths.

Never hand-edit database files in RabbitMQ's data directory or run `force_reset` to alter metadata; use a controlled migration.

## 17. Production Runbook: Fixing Without Losing Data

### Phase A — Detect and Isolate

1. Alert on `406` or consumer startup failures. Record **cluster, vhost, resource kind/name, mismatched property, `received/current`**.
2. Determine scope: one app release, all replicas, or multiple services? Is a rolling deploy active?
3. Identify the failing change/deployment and consider **pausing rollout** instead of deploying more instances with the wrong schema.
4. Inspect actual broker state using **read-only** CLI/HTTP, checking queue Ready/Unacked/Total and DLQ.
5. Collect declaration sources: Spring beans, Java Client, GitOps/Topology Operator, definitions/policy, and versions.
6. Record source of truth, owner, last known-good release, and incident start time.

### Phase B — Decide

**When actual broker properties match the business contract:**

- Fix the wrong app/CR declaration; roll back the app release or patch the declaration.
- Verify **all** producers/consumers follow the same contract.
- Redeploy only after testing against a broker with equivalent existing resources, avoiding hidden new queues.

**When the business contract truly requires a different immutable property:**

- Prepare a migration to a new versioned resource while leaving the old queue intact.
- Use outbox/replay/Shovel with confirms/ACKs, clear routing maps, and clear ownership.
- Verify events reach the destination and produce idempotent side effects.
- Retire the old queue only after draining, reconciliation, and approval.

**When the property can be adjusted via policy:**

- Apply a scoped/versioned/prioritized policy after testing.
- Confirm clients no longer hardcode conflicting `x-arguments`.
- Evaluate how TTL/DLX/overflow affects **existing messages**.
- Monitor rollout and keep a policy rollback plan.

### Phase C — Restore Service

1. Confirm the updated declaration returns `queue.declare-ok` or `exchange.declare-ok`.
2. Confirm zero `406` errors across all pods and healthy Operator/admin reconciliation.
3. Verify consumers subscribe to the right queue/vhost and Ready/Unacked/ACK rates recover.
4. Publish a safe lab/probe event through the real exchange/routing key with **mandatory returns + publisher confirms**.
5. For quorum queues, check queue type and leader/members/quorum status—never rely on Pods Ready alone.
6. Monitor publisher UNKNOWN attempts from the rollout, outbox pending, and DLQ/retry backlog.
7. Reconcile unique `eventIds` between source outbox and downstream inbox/DB.

### Phase D — Postmortem and Prevention

1. Record root cause: competing owners, code drift, accidental queue type change, definitions import, DQT, or policy.
2. Save exact error code/property/values and link to the service release.
3. Add CI seeded-topology equivalence tests and alert on declaration failures.
4. Establish ownership ("platform manages topology" or "app manages topology") per resource.
5. Enforce a migration review gate for any change to `durable`/`exclusive`/`autoDelete`/type/immutable arguments.
6. Update runbooks, dashboards, and production release checklists.

### Stop and Request Approval When...

- A queue holds Ready/Unacked messages and the proposed fix is `delete/purge`.
- Switching classic→quorum/stream or exchange `direct`→`topic` is required.
- It is unclear whether all producers updated routing/bindings.
- No durable outbox/replay or consumer idempotency exists.
- Proposed changes to `x-message-ttl`, overflow, or DLX could cause messages to expire/drop.
- Signs show broker quorum unavailability or data volume errors.

**Core message:** 406 signals "topology contract inconsistency." Restore contract alignment first; if the contract must change, run a controlled migration. **Never treat deleting resources as a configuration fix.**

## 18. Production Deployment and Troubleshooting Checklist

### Topology and Ownership

- [ ] Every resource has **one clear owner** (application/Topology Operator/IaC), without competing sources of truth.
- [ ] Inventory tracks **cluster/vhost/resource kind/name**, not just queue name.
- [ ] Exchange type, `durable`, `autoDelete`, `internal`, and optional arguments are reviewed.
- [ ] Queue `durable`, `exclusive`, `autoDelete`, and immutable arguments are verified.
- [ ] Queue type (classic/quorum/stream) is a contract guarded by a migration review gate.
- [ ] `default_queue_type` and relaxed equivalence checks are documented per version, never treated as migration tools.
- [ ] Policies are used only for keys RabbitMQ supports dynamically; client `x-arguments` precedence checked.
- [ ] Exchange/binding/routing key, TTL/DLX/overflow, and producer mandatory returns are aligned.
- [ ] Topology Operator CR version/schema/`deletionPolicy` verified before applying; CRs are never deleted to "update" queues.
- [ ] Spring `RabbitAdmin`, `@Bean Queue`, `@Bean Exchange`, and multiple admins are properly scoped.

### When `PRECONDITION_FAILED` Occurs

- [ ] Capture `reply-code=406`, `reply-text`, class/method, `current/received`.
- [ ] Distinguish 406 from `404 NOT_FOUND`, `403 ACCESS_REFUSED`, and `405 RESOURCE_LOCKED`.
- [ ] Do not trial-and-error declare combinations against production resources.
- [ ] Do not reuse channels closed by the broker.
- [ ] Do not continuously retry 406 like a transient network error.
- [ ] Use read-only CLI/HTTP to inspect actual arguments/type/policy rather than trusting app config alone.
- [ ] Check Ready/Unacked/Total, consumers, DLQ, and quorum before any destructive action.
- [ ] **Pause rollout** and roll back the app declaration if the broker already holds the right contract.
- [ ] Do not enable `ignoreDeclarationExceptions` permanently for critical mismatches.
- [ ] Do not use `missingQueuesFatal=false` or infinite retries to mask config errors.

### Migration and Data Integrity

- [ ] For immutable changes, create a **new versioned queue/exchange** with a cutover plan and rollback window.
- [ ] Never delete/purge the old queue while messages remain or outbox/inbox are unreconciled.
- [ ] Publisher uses confirms and mandatory returns, retrying UNKNOWN with the same business `eventId`.
- [ ] Consumer ACKs after business commit, enforces inbox idempotency, and bounds DLQ/retries.
- [ ] Backlog transfers confirm destination before ACKing source and track unknown outcomes.
- [ ] Strict ordering requirements have barriers/single-writer or another ordering guarantee.
- [ ] Migration tested against an environment with **persisted resources from prior releases**, not just an empty broker.
- [ ] Compare unique `eventId` sets across source/destination, not just `queue depth = 0`.
- [ ] Confirm rollout introduces zero new 406s, channel churn, or consumer startup failures.

### Monitoring, CI, and Security

- [ ] Alerts exist for declaration failures, consumer failed-to-start, and Topology Operator reconcile errors.
- [ ] Logs capture service version, resource identity, mismatched field, `received/current` without exposing credentials.
- [ ] Metric labels have bounded cardinality; never include `eventId`/`orderId`/payloads.
- [ ] CI runs seeded-topology tests, property equivalence tests, and migration compatibility gates.
- [ ] Java Client/Spring AMQP/RabbitMQ/Operator versions are pinned/tested for compatibility.
- [ ] App users hold least-privilege `configure/write/read`; never use admin credentials to bypass 403.
- [ ] Runbook defines on-call, ownership, stop conditions, and escalation for deletes/migrations.
- [ ] Post-incident reconciliation covers outbox/inbox/DLQ/ACK/confirm and updates topology contracts.

## 19. Self-Check Questions

1. What reply code does AMQP 0-9-1 `PRECONDITION_FAILED` have?
2. When a queue already exists with properties matching the declaration, what does RabbitMQ return?
3. Why is `queue.declare` not a resource update?
4. Does `406` usually close the **channel** or necessarily close the entire connection?
5. Why can a client not keep using a channel that received 406?
6. In the log `received false, current true`, which side reflects the current client's request?
7. Why are same-named queues in different vhosts distinct resources?
8. Which queue properties besides `durable` must be checked?
9. Can an existing `direct` exchange be changed to `topic` by redeclaring it?
10. Can a classic queue become a quorum queue solely via `x-queue-type` or a policy?
11. Does `default_queue_type` affect already-existing queues?
12. Does relaxed property equivalence for `x-queue-type` migrate data or convert queue types?
13. Is `x-max-priority` dynamically changeable via policy?
14. When should broker-named exclusive reply queues be used instead of fixed names?
15. How do `405 RESOURCE_LOCKED` and `406 PRECONDITION_FAILED` differ?
16. Which fields should `rabbitmqctl list_queues` inspect during diagnosis?
17. What does `rabbitmqctl list_exchanges` verify?
18. What does the Management API path `/api/queues/%2Forders/...` signify?
19. Can `queueDeclarePassive` compare all `x-arguments`?
20. Why might switching code from hardcoded `x-message-ttl` to a policy still not resolve all declaration conflicts?
21. How do user policies and operator policies prioritize relative to client `x-arguments`?
22. When does `RabbitAdmin` automatically declare resources?
23. What data does `DeclarationExceptionEvent` provide?
24. Why can enabling `ignoreDeclarationExceptions(true)` introduce data-safety risks?
25. Does `missingQueuesFatal=false` solve 406 when queue type is wrong?
26. If a Spring producer and consumer both define `@Bean Queue` differently, how does the error loop during a rolling deploy?
27. How does Messaging Topology Operator differ from Cluster Operator in the resources it manages?
28. Why can deleting a `Queue` CR in Kubernetes delete the RabbitMQ queue and its data?
29. When should `deletionPolicy: retain` be set, and does it automatically migrate data?
30. What are the key creation/migration/verification steps for moving classic→quorum?
31. When Shovel and dual-route bindings run simultaneously, how do duplicates appear?
32. Why must ACKing the source happen only after destination publish confirmation?
33. Does a publisher confirm ACK automatically prove the message routed to the right queue?
34. If the channel closes before publisher confirm arrives, what state are pending attempts in?
35. Why must the business `eventId` stay constant across retries?
36. When consumer redelivery occurs after channel loss, how do you prevent duplicate DB side effects?
37. Does RabbitMQ 406 mean the RabbitMQ broker is down or hit a memory/disk alarm?
38. Why can integration tests running only against an empty broker miss 406s in production?
39. Name three situations requiring pausing rollout/escalation before touching a resource.
40. Besides `406` logs disappearing, what criteria confirm full incident recovery?

## 20. References

The official documentation below covers property equivalence rules, queue/exchange declarations, policies, Spring `RabbitAdmin`, Kubernetes Operators, and migration. Always verify against the **exact RabbitMQ/Java Client/Spring AMQP/Operator versions** deployed:

- [RabbitMQ — Queues: Declaration and Property Equivalence](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges: Properties and Optional Arguments](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Quorum Queues: Declaring and Equivalence](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Virtual Hosts and Default Queue Type](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Optional Arguments and Policies](https://www.rabbitmq.com/docs/parameters)
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Clustering and Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Management HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Migrating Classic to Quorum Queues](https://www.rabbitmq.com/blog/2023/03/02/quorum-queues-migration)
- [RabbitMQ — Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP — Broker Configuration / RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — DeclarationExceptionEvent API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/DeclarationExceptionEvent.html)
- [Spring AMQP — Sending Messages with RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring Boot — RabbitMQ AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Kubernetes Cluster Operator](https://www.rabbitmq.com/kubernetes/operator/using-operator)
- [RabbitMQ — Messaging Topology Operator](https://www.rabbitmq.com/kubernetes/operator/using-topology-operator)
- [RabbitMQ — Messaging Topology Operator API](https://github.com/rabbitmq/messaging-topology-operator/blob/main/docs/api/rabbitmq.com.ref.asciidoc)
- [Kubernetes — Custom Resources and Controllers](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
