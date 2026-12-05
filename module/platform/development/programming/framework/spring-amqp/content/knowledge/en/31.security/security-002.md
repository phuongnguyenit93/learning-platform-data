# Separating Producer, Consumer, and Topology Administration Permissions in Spring AMQP

## 1. Why Shouldn't Every Application Share the Same RabbitMQ Account?

A **Spring AMQP** application may use `RabbitTemplate` to emit events, `@RabbitListener` to consume messages, and `RabbitAdmin` to declare exchanges, queues, and bindings. Those three responsibilities have **different purposes and privilege boundaries**. If all services connect using an account with `configure = write = read = ".*"`, a misconfiguration or leaked credential could allow:

- Producers not only to send messages, but also to alter or delete queues, exchanges, or bindings.
- Consumers not only to read their own queue, but also to access other business queues.
- A runtime application to accidentally redeclare topology, causing `PRECONDITION_FAILED` or changing routing behavior.
- An attacker who obtains the producer's password to perform operations outside the scope of sending events.

This topic belongs to the **Security** chapter of the **SPRING_AMQP** module: applying the **least privilege** principle in RabbitMQ, coordinating Spring Boot configuration, and verifying with allow/deny tests. The goal is to build an asynchronous pipeline with retries, dead-lettering, transactions, and observability without granting broader permissions than the functionality actually requires.

**Three sample identities used throughout this lesson:**

1. `orders-publisher`: only publishes to the `orders.events` exchange.
2. `orders-consumer`: only consumes from the `orders.work` queue.
3. `orders-topology`: declares `orders.events`, `orders.work`, DLX `orders.dlx`, DLQ `orders.dead`, and the required bindings.

All three accounts use the same `/orders` virtual host, but have **different permission sets**. Do not share passwords across them, and do not grant the `administrator` user tag to application services.

## 2. Three Access Control Layers to Distinguish

```mermaid
flowchart LR
    P["orders-publisher<br/>write: orders.events"] --> E["Exchange<br/>orders.events"]
    E -->|"routing key: orders.created"| Q["Queue<br/>orders.work"]
    Q --> C["orders-consumer<br/>read: orders.work"]
    Q -->|"reject / dead-letter"| DX["Exchange<br/>orders.dlx"]
    DX --> D["Queue<br/>orders.dead"]
    A["orders-topology<br/>configure + bind privileges"] -.-> E
    A -.-> Q
    A -.-> DX
    A -.-> D
```

| Layer | Security question | RabbitMQ mechanism |
| --- | --- | --- |
| **Authentication** | Who is this connection? | Username/password, TLS client certificate, or configured authentication backend. |
| **Virtual host** | Which broker namespace can the user access? | User permissions are assigned **per vhost**; queues with the same name in two vhosts are two distinct resources. |
| **Resource authorisation** | Which resources can the user create/modify, publish to, or read from? | The `configure`, `write`, `read` regex set for queue/exchange names in the vhost. |

In addition, RabbitMQ has **topic authorisation** to restrict routing keys on topic exchanges, and **user tags** to control Management UI access. User tags such as `management`/`administrator` **do not replace** `configure/write/read` permissions on AMQP resources.

> **Scope note:** The permission tables in this lesson cover **AMQP 0-9-1**, the protocol commonly used by `spring-rabbit`/`RabbitTemplate`/`@RabbitListener`. The RabbitMQ Stream protocol, MQTT, and AMQP 1.0 have their own permission-checking details; do not blindly copy the same table across every protocol.

## 3. What Do `configure`, `write`, and `read` Mean?

RabbitMQ expresses a user's permissions within **one vhost** using **three regular expressions** in order:

```text
set_permissions -p <vhost> <user> <configure-regex> <write-regex> <read-regex>
```

- **`configure`**: declare or delete exchanges/queues, and alter certain resource attributes.
- **`write`**: publish to exchanges and perform certain resource-linking operations.
- **`read`**: consume/get from queues and perform certain binding management operations.

Do not infer solely from the permission names that `write` only means "send messages" or `read` only means "receive messages". **Specific AMQP commands perform different permission checks.**

### 3.1. Important Permission Check Matrix

| AMQP 0-9-1 operation | `configure` | `write` | `read` |
| --- | --- | --- | --- |
| `exchange.declare` / `exchange.delete` | Exchange being declared/deleted. | — | — |
| `queue.declare` / `queue.delete` | Queue being declared/deleted. | — | — |
| `basic.publish` | — | Target **Exchange**. | — |
| `basic.consume` / `basic.get` | — | — | Target **Queue**. |
| `queue.purge` | — | — | **Queue** being purged. |
| `queue.bind` / `queue.unbind` | — | Target **Queue**. | Source **Exchange**. |
| `exchange.bind` / `exchange.unbind` | — | Target **Exchange**. | Source **Exchange**. |
| `queue.declare` with `x-dead-letter-exchange` | **Queue**. | **DLX exchange**. | **Queue**. |
| `exchange.declare` with alternate exchange | **Exchange**. | **Alternate exchange**. | **Exchange**. |

**Two important traps:**

1. `queue.bind` requires **write on the queue and read on the exchange**, **not** configure on both. An account with only `configure` permission may not be able to create bindings.
2. `queue.declare` with `x-dead-letter-exchange` requires **configure on the queue, read on the queue, and write on the DLX exchange** at declaration time. An account with only queue configure permission can hit `ACCESS_REFUSED`.

`read` permission on a queue can also allow `queue.purge` in AMQP 0-9-1. This shows that **resource permissions are not a per-operation permission model with absolute granularity**. You still need to manage credentials, network access, Management API access, and auditing; do not claim that a consumer user can only call `basic.consume`.

### 3.2. Regexes and the Default Exchange

RabbitMQ matches regexes against **resource names**. Therefore:

- `^orders\.events$` matches only the exchange name `orders.events`.
- `orders.*` is a broad, unanchored regex; moreover, `.` means "any single character".
- `.*` is a broad permission over every resource name in the vhost.
- `^$` is a regex matching only the empty string, used to **grant no permissions on normal resources**.

In the protocol, the default exchange has an empty name `""`; **RabbitMQ uses the name `amq.default` during permission checks**. A producer calling `RabbitTemplate.convertAndSend("", "orders.work", payload)` may need to be granted **write on `amq.default`**. That is quite a broad permission within the vhost because the default exchange provides a direct path to many queues by queue name.

**Recommendation:** when you need to restrict a producer to emitting only a specific event stream, use a **named exchange** such as `orders.events` and grant `write` only on that exchange. Do not grant `amq.default` unless truly needed and its scope is understood.

## 4. Designing the Least-Privilege Matrix

The sample system has:

- Exchange `orders.events` (`direct` type): receives events sent by the producer with routing key `orders.created`.
- Queue `orders.work` (durable): business-processing consumer.
- Exchange `orders.dlx` and queue `orders.dead`: dead-letters messages rejected without requeue.
- Bindings `orders.events` —`orders.created`→ `orders.work` and `orders.dlx` —`orders.failed`→ `orders.dead`.

### 4.1. Target Matrix

| Identity | `configure` | `write` | `read` | Used for |
| --- | --- | --- | --- | --- |
| `orders-publisher` | None | `orders.events` | None | `RabbitTemplate.convertAndSend(...)`. |
| `orders-consumer` | None | None | `orders.work` | `@RabbitListener(queues = "orders.work")`. |
| `orders-topology` | Both exchanges, both queues | `orders.work`, `orders.dead`, `orders.dlx` | `orders.events`, `orders.dlx`, `orders.work` | Declare exchanges/queues/bindings, declare queue with DLX. |
| Broker operator | Permissions per operational/cluster process | Permissions as needed | Permissions as needed | Create vhosts, users, grant/revoke permissions, policies. |

The `orders-topology` account has `read` on `orders.work` **not to run a consumer**, but because declaring a queue with a DLX requires this permission. It has `write` on `orders.work` and `orders.dead` for `queue.bind`. It has `write` on `orders.dlx` for `queue.declare` with DLX. The permissions differ because the required operations differ—not because an admin automatically gets `.*`.

**When using policies for DLX:** If DLX is attached via a RabbitMQ policy instead of client-side x-arguments, the declaration-time check details change according to the actual operation. However, you must still govern permissions of whoever configures policies and ensure the target DLX/binding actually exists. Never assume an unprivileged user can modify policies on its own.

### 4.2. Distinguishing User Tags and Topology Accounts

The `orders-topology` account in the table is only granted **resource permissions** to declare the required resources via AMQP. It **does not** need the `administrator` tag just so `RabbitAdmin` can execute `exchange.declare`, `queue.declare`, and `queue.bind` within the vhost. Conversely, human operators who truly need to create users/vhosts or change broker permissions and policies must use a separate operational workflow.

## 5. Granting Permissions with `rabbitmqctl`

The following commands assume **users and the vhost have already been created by an administrator** in a test environment. Do not use the `guest` account for production applications, and do not put real passwords in documentation, source code, or shell history.

### 5.1. Creating the Vhost and Users as an Administrator

Example on a test broker:

```bash
# Only an operator with administrative privileges runs this command.
rabbitmqctl add_vhost /orders

# Create three separate users via the organization's provisioning process
# (CLI, HTTP API, definitions, IaC, or secret manager).
# Usernames: orders-publisher, orders-consumer, orders-topology.
```

How `rabbitmqctl add_user` accepts a password varies by version/tooling and environment. Do not reuse fixed sample passwords from tutorials; set a distinct secret for each identity and distribute it through your system's secure mechanism.

### 5.2. Granting Producer Permissions

```bash
rabbitmqctl set_permissions -p /orders orders-publisher \
  '^$' \
  '^orders\.events$' \
  '^$'
```

Breakdown in exact `configure write read` order:

- `configure = ^$`: the producer cannot declare/delete queues or exchanges.
- `write = ^orders\.events$`: the producer can publish to `orders.events`.
- `read = ^$`: the producer has no permission to consume from queues.

A `basic.publish` to `orders.dlx` or the default exchange `amq.default` must be rejected because the write regex does not match.

### 5.3. Granting Consumer Permissions

```bash
rabbitmqctl set_permissions -p /orders orders-consumer \
  '^$' \
  '^$' \
  '^orders\.work$'
```

The consumer can perform `basic.consume`/`basic.get` on `orders.work`. It cannot run `exchange.declare`, normal `queue.declare`, or `basic.publish`. The broker performs dead-lettering when the consumer rejects a message; **the consumer does not need `write` permission on `orders.dlx` just to call nack/reject**.

### 5.4. Granting Permissions for the Topology-Declaration Account

```bash
rabbitmqctl set_permissions -p /orders orders-topology \
  '^(orders\.events|orders\.dlx|orders\.work|orders\.dead)$' \
  '^(orders\.work|orders\.dead|orders\.dlx)$' \
  '^(orders\.events|orders\.dlx|orders\.work)$'
```

Because this account will perform:

1. `exchange.declare`: `configure` on `orders.events` and `orders.dlx`.
2. `queue.declare`: `configure` on `orders.work` and `orders.dead`.
3. `queue.declare` with DLX: additionally `write` on `orders.dlx` and `read` on `orders.work`.
4. `queue.bind` for the work queue: `write` on `orders.work` and `read` on `orders.events`.
5. `queue.bind` for the dead queue: `write` on `orders.dead` and `read` on `orders.dlx`.

This regex only illustrates **one specific topology**. If you add an alternate exchange, retry queue, reply queue, or other resource, rebuild the matrix from the actual operations; **do not immediately widen it to `.*`** just to bypass errors.

### 5.5. Verifying and Revoking Permissions

```bash
rabbitmqctl list_permissions -p /orders
rabbitmqctl list_user_permissions orders-publisher
rabbitmqctl list_user_permissions orders-consumer
rabbitmqctl list_user_permissions orders-topology

# Example of completely revoking a user's vhost permissions:
# rabbitmqctl clear_permissions -p /orders orders-publisher
```

Permissions are evaluated **per vhost**. A user having permissions in `/orders` does not mean it can connect to `/payments`; at the same time, a vhost is not a physical firewall and does not replace network segmentation, TLS, user management, and monitoring.

## 6. Spring AMQP Implementation: Separating Provisioner from Runtime Apps

Deployment diagram:

```mermaid
flowchart TB
    OP["Broker operator / IaC<br/>create vhost, users, ACLs"] --> B[("RabbitMQ /orders")]
    PR["Topology provisioner<br/>RabbitAdmin<br/>orders-topology"] -->|"declare exchange/queue/binding"| B
    PA["Producer app<br/>RabbitTemplate<br/>orders-publisher"] -->|"basic.publish"| B
    B -->|"basic.consume delivery"| CO["Consumer app<br/>@RabbitListener<br/>orders-consumer"]
    B -->|"Internal DLX"| DLQ["orders.dead"]
```

**Architectural principle:** topology is pre-provisioned infrastructure; producer/consumer runtimes **do not need** configure permissions. Many systems manage topology via Terraform, Helm, RabbitMQ definitions, or operational tooling instead of a separate Spring app. This lesson uses `RabbitAdmin` to demonstrate Spring AMQP capabilities and permission boundaries.

### 6.1. Common Configuration for Each Runtime Application

```yaml
# application.yml of the runtime producer or consumer.
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
```

Each deployment supplies a **separate credential pair**: the producer uses `orders-publisher`, and the consumer uses `orders-consumer`. `spring.rabbitmq.dynamic=false` tells Spring Boot **not to auto-create an `AmqpAdmin` bean**; in an application that only sends/receives, there is no reason to redeclare exchanges/queues/bindings.

**Important:** setting `dynamic=false` does not remove a `RabbitAdmin` bean if the application **explicitly declares** one; check component scanning, auto-configuration, profiles, libraries, and `Queue`/`Exchange`/`Binding` declarations so you do not accidentally keep another admin active at runtime.

If a listener uses `@RabbitListener(queues = "...")`, ensure the queue is already provisioned. The listener container may check queue existence using **passive declaration**. Per RabbitMQ documentation **starting in 4.3.1**, passive declaration requires at least one of `configure`, `write`, or `read` on the resource; a consumer that already has `read` on `orders.work` satisfies this. Other broker versions may differ in passive-declaration check details.

### 6.2. Publish-Only Producer

```java
package example.orders;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;

@Profile("producer")
@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String eventId, String orderId) {
        String payload = eventId + "|" + orderId;
        rabbitTemplate.convertAndSend(
                "orders.events", "orders.created", payload);
    }
}
```

Calling `convertAndSend` uses `basic.publish`, so user `orders-publisher` only needs **write on `orders.events`**. The producer does not need `read` on `orders.work`, and does not need to declare queues if the topology already exists.

Do not use:

```java
// Incompatible with an ACL that only allows orders.events:
rabbitTemplate.convertAndSend("", "orders.work", "EVENT-1|ORDER-1");
```

The call above sends through the **default exchange**, meaning `amq.default` when RabbitMQ checks permissions. The sample producer is not granted this permission, and rejecting it is **by design**, not a bug to fix by adding `.*`.

**Delivery guarantees:** `convertAndSend` returning does not mean the broker persisted/routed the message or that a consumer processed it; when reliability is needed, enable correlated publisher confirms, publisher returns, and `mandatory`, and use event IDs/outbox to tolerate retry duplicates.

### 6.3. Consume-Only Consumer

```java
package example.orders;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Profile("consumer")
@Component
public class OrderEventConsumer {

    @RabbitListener(queues = "orders.work")
    public void onCreated(String payload) {
        String[] parts = payload.split("\\|", -1);
        if (parts.length != 2 || parts[0].isBlank() || parts[1].isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid message format");
        }

        // In practice: invoke a @Transactional service and process idempotently by eventId.
        System.out.println("Received eventId=" + parts[0]);
    }
}
```

The consumer needs `read` on `orders.work` for `basic.consume`. With `AcknowledgeMode.AUTO`, Spring AMQP acks after the listener succeeds; exceptions trigger reject/nack per policy. If a message is rejected with `requeue=false` and the queue has a valid DLX/binding, **the broker** dead-letters it to `orders.dead` without requiring the consumer user to publish to the DLX.

When a consumer must **itself publish replies, retry messages, or emit audit events** via `RabbitTemplate`, a "read-only consumer" role no longer reflects its actual work. Use an account/connection factory dedicated to outputs with `write` permission on the exact exchange, rather than elevating all consumers to `write = ".*"`. For DB processing, ensure ack happens after transaction commit and enforce idempotency for redeliveries.

### 6.4. Topology Provisioner Using `RabbitAdmin`

In the application running the **`topology` profile** with `orders-topology` credentials, enable `spring.rabbitmq.dynamic=true` so Spring Boot can create `RabbitAdmin`. Alternatively, instantiate `RabbitAdmin` explicitly from the appropriate connection factory.

```java
package example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("topology")
public class OrdersTopology {

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersWork() {
        return QueueBuilder.durable("orders.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();
    }

    @Bean
    Queue ordersDead() {
        return QueueBuilder.durable("orders.dead").build();
    }

    @Bean
    Binding ordersWorkBinding(
            @Qualifier("ordersWork") Queue ordersWork,
            @Qualifier("ordersEventsExchange") DirectExchange ordersEventsExchange) {
        return BindingBuilder.bind(ordersWork)
                .to(ordersEventsExchange).with("orders.created");
    }

    @Bean
    Binding ordersDeadBinding(
            @Qualifier("ordersDead") Queue ordersDead,
            @Qualifier("ordersDeadLetterExchange") DirectExchange ordersDeadLetterExchange) {
        return BindingBuilder.bind(ordersDead)
                .to(ordersDeadLetterExchange).with("orders.failed");
    }
}
```

**Permission cross-check:** the provisioner's `RabbitAdmin` needs `configure` on both queues and both exchanges, `write` on both queues to bind them, `read` on the exchanges to bind them, plus `write` on the DLX and `read` on the source queue when declaring a queue with a DLX. That is why the `orders-topology` regex in Section 5 looks more complex than "configure alone is enough".

To run as a **one-shot** provisioning job, you can start a separate deployment/command with the `topology` profile and `orders-topology` credentials, establish a connection so the admin runs auto-declaration, verify the topology, and exit. In the example, the two runtime classes already have `@Profile("producer")` and `@Profile("consumer")`; when running **only the `topology` profile**, they will not be instantiated. Set `spring.rabbitmq.dynamic=true` specifically for this provisioning run, while keeping runtime at `false`. The topology provisioner does not need to be a long-running process. Verify startup ordering and permissions so producers/consumers **do not** start before topology is provisioned.

**Note on `RabbitAdmin` auto-declare:** auto-declaration is typically triggered by connection lifecycle events and `Declarable` beans in the Spring context. Specifying `@Profile("topology")` alone does not open a connection if nothing uses it; the provisioner must actively open a connection/trigger declarations or use controlled IaC/CLI tooling. With multiple `RabbitAdmin`s or multiple brokers, use `setExplicitDeclarationsOnly(true)` and `setAdminsThatShouldDeclare(...)` to limit each admin's scope.

## 7. When Should Policies Be Used Instead of x-arguments?

The `orders.work` example above declares its DLX using:

```java
QueueBuilder.durable("orders.work")
    .deadLetterExchange("orders.dlx")
    .deadLetterRoutingKey("orders.failed")
    .build();
```

These are **queue arguments** sent by the topology account. In production operations, RabbitMQ recommends using **policies** for dynamically adjustable attributes such as dead-letter exchanges, TTL, and appropriate queue limits. Policy administration is an operational action and must be authorized via CLI/Management API/system roles; do not turn producers/consumers into admins just so they can change retries/DLX themselves.

When using policies, verify that the target queue, DLX, binding, and required permissions are in place. If the queue already exists with different x-arguments, redeclaring may fail with `PRECONDITION_FAILED - inequivalent arg`: this is a migration/configuration issue, not something to solve by granting full permissions to the app.

## 8. Topic Authorisation: Restricting Routing Keys When Needed

Resource `write` only checks the **exchange name**; it does not automatically restrict every routing key a producer might use on that exchange. For example, a user with `write` on `orders.events` could attempt to publish with a routing key other than `orders.created`; if new bindings appear later, messages could reach unintended queues.

With a **topic exchange** and a requirement to restrict routing keys per application/tenant, RabbitMQ supports **topic permissions** (an additional authorization layer). For example, **if `orders.events` is changed to a topic exchange per architecture and policy**:

```bash
rabbitmqctl set_topic_permissions -p /orders \
  orders-publisher orders.events \
  '^orders\.created$' '^$'
```

Syntax: `set_topic_permissions -p <vhost> <user> <topic-exchange> <write-regex> <read-regex>`. It **does not replace** the base `configure/write/read` permissions. Topic permissions help control routing keys for the corresponding operations; in AMQP 0-9-1, consumers normally consume from a **queue**, so `read` on the queue remains the primary control for `basic.consume`.

**Example limitation:** the topology in Section 6 uses `DirectExchange`, so **do not run a topic permission command and assume it automatically restricts routing keys on a direct exchange**. If you need event-type-level authorization with direct exchanges, design separate exchanges, routing policies, or another protection mechanism, and test on your RabbitMQ version and auth backend.

## 9. Securing Connections: TLS, Secrets, and Rotation

Least privilege is ineffective if passwords leak through source code, logs, or unprotected connections.

### 9.1. Configuring TLS and Secret Injection

```yaml
# Example when the broker has a TLS listener and CA trust is properly configured.
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    virtual-host: /orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
      validate-server-certificate: true
      verify-hostname: true
    dynamic: false
```

In real environments, configure truststore/CA and SSL options appropriate for your Spring Boot version. Never disable certificate validation or hostname verification to "quick-fix" a TLS error. In systems requiring mTLS, use client certificates and the corresponding RabbitMQ auth backend.

### 9.2. Managing Credential Lifecycles

- Each application/deployment has its own credentials; do not use `guest/guest` remotely or human operator accounts.
- Secrets are supplied by a secret manager, appropriately protected Kubernetes Secrets, or secure environment variables following organizational policy.
- Never put passwords in committed `application.yml` files, logs, Git, copy/pasted support commands, or message headers.
- When changing passwords/permissions, existing RabbitMQ connections may stay open and the broker may cache permission results; perform a **controlled reconnect/connection rotation** to verify new permissions take effect as expected.
- Revoking a user or vhost permissions is not the only way to close active connections; inspect and terminate connections that need to be severed as part of incident response.

## 10. Testing Both Allowed Permissions and Forbidden Actions

Run the following cases on a **test broker/vhost** after provisioning topology, never against production data.

### 10.1. ACL Test Matrix

| Acting user | Operation | Expected outcome |
| --- | --- | --- |
| `orders-publisher` | Publish to `orders.events`. | **Allowed**. |
| `orders-publisher` | Publish to `orders.dlx`. | **Denied** because write on DLX is missing. |
| `orders-publisher` | Declare `orders.work`. | **Denied** because configure on queue is missing. |
| `orders-publisher` | Consume `orders.work`. | **Denied** because read on queue is missing. |
| `orders-consumer` | Consume `orders.work`. | **Allowed**. |
| `orders-consumer` | Consume `orders.dead`. | **Denied** because read on DLQ is missing. |
| `orders-consumer` | Publish to `orders.events`. | **Denied** because write on exchange is missing. |
| `orders-consumer` | Reject with `requeue=false` for broker dead-lettering. | **Allowed** on source queue; DLX handled by broker if validly configured. |
| `orders-topology` | Declare exact exchanges, queues, bindings from Section 6. | **Allowed**. |
| `orders-topology` | Declare a queue outside granted namespace. | **Denied**. |

Authorization errors are usually reported with `ACCESS_REFUSED`; the broker may close the **channel** or reject the operation depending on the command. Spring AMQP may wrap it in `AmqpException` or a subclass. **Do not assert only on exception message strings** in tests; verify AMQP reply codes, broker logs, and whether the action actually succeeded or failed.

### 10.2. Sample Direct Java Client Checks

Use this snippet only in integration tests with low-privilege credentials, closing the channel/connection after each case so active listeners are unaffected.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory raw = new ConnectionFactory();
raw.setHost("localhost");
raw.setVirtualHost("/orders");
raw.setUsername("orders-publisher");
raw.setPassword(System.getenv("RABBITMQ_PUBLISHER_PASSWORD"));

try (Connection connection = raw.newConnection();
     Channel channel = connection.createChannel()) {
    // Must succeed if orders.events is already provisioned:
    channel.basicPublish(
            "orders.events", "orders.created", null,
            "EVT-1001|ORDER-1001".getBytes(java.nio.charset.StandardCharsets.UTF_8));

    // In a separate test, queue.declare should fail with ACCESS_REFUSED:
    // channel.queueDeclare("forbidden.q", true, false, false, null);
}
```

**Do not** run negative tests on a connection/channel currently handling real traffic. A rejected protocol command can close the channel and cause cascading failures in subsequent code, masking the original permission cause.

### 10.3. Testing DLX Without Consumer Publish Permission

1. Provision `orders.dlx`, `orders.dead`, and the `orders.failed` binding using `orders-topology`.
2. Connect the consumer as `orders-consumer` and receive an invalid message.
3. Throw `AmqpRejectAndDontRequeueException` so the framework rejects without requeuing.
4. Inspect the message in `orders.dead` via the Management UI as an **appropriately authorized operator**—do not grant DLQ read to the consumer just for observation.
5. Inspect `x-death`, queue depths, retry counts, and logs to distinguish poison messages from transient failures.

### 10.4. Testing Disabled Topology Permissions at Runtime

- Run producer/consumer with `spring.rabbitmq.dynamic=false` and **no manually created `RabbitAdmin` bean**.
- Verify startup and operation when queues exist, while neither account can declare new resources.
- Intentionally misspell a queue or exchange name in a test environment: the system must clearly warn about missing topology rather than silently creating resources with an over-privileged account.
- After modifying ACLs, restart/reconnect the application to verify the new permissions and avoid misinterpreting cached connection state.

## 11. Multi-Broker Administration and Monitoring

In environments with multiple RabbitMQ brokers/clusters or multiple vhosts, each account should have permissions only on the **target/vhost** it truly needs. `AbstractRoutingConnectionFactory` can select a broker by lookup key, but **does not grant extra permissions**; RabbitMQ checks the credentials of the **target connection factory** on the selected broker.

If a Spring application has multiple `RabbitAdmin` beans, an admin may by default declare any `Queue`/`Exchange`/`Binding` beans it sees. Use `RabbitAdmin.setExplicitDeclarationsOnly(true)` and `Declarable.setAdminsThatShouldDeclare(...)` to avoid declaring onto the wrong broker. This is a **Spring-side behavioral safeguard**, not a substitute for RabbitMQ permissions.

In operations, monitoring and auditing should collect:

| Component | What to monitor |
| --- | --- |
| Broker auth | Authentication failures, `ACCESS_REFUSED`, connection attempts, username/vhost, connection origin. |
| ACLs | Granted regex patterns, permission changes, user tags, unused accounts, topic permissions. |
| Topology | Existence and correctness of exchanges/queues/bindings and DLX/DLQ, `PRECONDITION_FAILED` errors. |
| Producer | Publish confirms/nacks, returns, timeouts, duplicate retries, exchanges used. |
| Consumer | Consumer count, ready/unacked messages, ack/nack/requeue rates, DLQ depth, processing errors and idempotency. |
| Credentials/TLS | Rotation dates, certificate expiration, TLS handshake failures, stale connections. |

**Do not** include passwords, tokens, or sensitive message payloads in metrics/logs. Usernames, vhosts, and resource names are useful for auditing, but access to those logs must also be controlled.

## 12. Misconceptions to Avoid

| Claim | Explanation |
| --- | --- |
| "A producer needs `configure` to publish to an exchange." | False. `basic.publish` requires **write on an existing exchange**. |
| "A consumer needs `write` permission on the DLX to reject messages." | False for internal broker dead-lettering on reject; DLX permission applies specifically **when declaring a queue with a DLX**. |
| "Having `configure` on a queue guarantees binding the queue." | False. `queue.bind` requires **write on the queue and read on the exchange**. |
| "`RabbitAdmin` must have `.*` permission across the vhost." | False. You can grant regexes scoped to the specific resources and operations. |
| "`AcknowledgeMode.AUTO` means RabbitMQ auto-acks immediately." | False. The Spring container typically acks after the listener succeeds; `NONE` mode corresponds to broker auto-ack. |
| "Granting write on `amq.default` only allows sending to one queue." | False. The default exchange can route by queue name within the vhost; evaluate its broad scope carefully. |
| "The `administrator` tag automatically grants all AMQP permissions." | No. User tags and resource permissions are two separate mechanisms. |
| "Just adding `spring.rabbitmq.dynamic=false` makes every `RabbitAdmin` disappear." | No. The property disables Spring Boot's `AmqpAdmin` auto-configuration; it does not remove manually declared admin beans. |
| "`read` permission on a queue is only used for `basic.consume`." | No. `queue.purge` also uses `read` permission; manage credentials and auditing accordingly. |
| "Changing permissions immediately updates all checks on open connections." | Never assume this; RabbitMQ may cache authorization results per connection/channel. |
| "Topic permissions restrict all routing keys on a direct exchange." | No; topic authorisation has its own applicability scope and does not replace resource ACLs. |

## 13. Hands-On Exercise and Self-Check Questions

### Hands-On Exercise

1. On a test RabbitMQ instance, create vhost `/orders` and three separate accounts.
2. Run `set_permissions` from Sections 5.2–5.4; save the `list_permissions` output for reference.
3. Use `orders-topology` and `RabbitAdmin` to provision `orders.events`, `orders.work`, `orders.dlx`, `orders.dead`, and their bindings.
4. Run the producer with `orders-publisher` and the consumer with `orders-consumer`, both with `spring.rabbitmq.dynamic=false`.
5. Send a valid message; verify the queue receives it and the consumer processes and acks it.
6. Send an invalid payload so the consumer rejects without requeuing; verify the broker dead-letters it into `orders.dead`.
7. Attempt a forbidden command with the producer/consumer in an isolated test; confirm the broker returns `ACCESS_REFUSED`.
8. Temporarily revoke the producer's `write` permission in the test environment, open a new connection, and verify publish is denied; restore permissions so the system works again.
9. Test accidental routing key changes; if per-routing-key permissions are needed, design a topic exchange + topic permissions or separate exchanges.

### Questions

**Question 1.** User `orders-publisher` only has `write` on `orders.events`. Does it also need `configure` to send via `RabbitTemplate`?

**Question 2.** For `queue.bind(orders.work, orders.events)` to succeed, which resources need permissions?

**Question 3.** Why does the topology user declaring a queue with `x-dead-letter-exchange` need extra permission on the DLX?

**Question 4.** Can a consumer that only has `read` on `orders.work` cause the broker to move a message to the DLQ via nack/reject without requeue?

**Question 5.** Why can sending messages through the default exchange `""` violate a least-privilege policy for a producer?

**Question 6.** What does `spring.rabbitmq.dynamic=false` guarantee, and what does it not guarantee?

**Question 7.** Does `topic permissions` replace `write` permission on an exchange?

**Question 8.** When permissions are changed but an open connection still appears to allow the old operation, what should be checked?

**Suggested answers:** (1) No; `basic.publish` requires `write` on the exchange. (2) `write` on the target queue and `read` on the source exchange. (3) Because RabbitMQ also checks `write` on the DLX and `read` on the queue when declaring a queue with a DLX. (4) Yes, if the queue/DLX/binding are valid; the broker performs dead-lettering internally. (5) `amq.default` permission can route by name to many queues in the vhost. (6) It disables Spring Boot's auto-creation of `AmqpAdmin`; it does not disable manually defined admin beans or alter broker ACLs. (7) No; it is an additional check layer. (8) Per-connection/channel permission caching, credential rotation/reconnection, and authorization logs.

## 14. Conclusion

To use **Spring AMQP** safely in production, do not give a single full-privilege RabbitMQ account to `RabbitTemplate`, `@RabbitListener`, and `RabbitAdmin`. Separate:

- **Producer**: only `write` on the exchanges it needs to publish to.
- **Consumer**: only `read` on the queues it needs to consume from.
- **Topology provisioner**: `configure` on the resources to declare, plus the additional `write`/`read` permissions required by binding/DLX operations.

Combine **per-vhost ACLs**, anchored resource regexes, avoiding overuse of `amq.default`, topic permissions when needed, `spring.rabbitmq.dynamic=false` at runtime, controlled topology provisioning, TLS/secrets, auditing, and allow/deny tests. Security is enforced **at the broker**; Spring is only the client exercising those permissions. Retries, dead-lettering, transactions, and idempotency must still be designed for reliable asynchronous delivery.

## References

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): configure/write/read model, AMQP 0-9-1 operations table, default exchange, passive declarations, topic authorisation, and user tags.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_permissions`, `list_permissions`, `list_user_permissions`, `set_topic_permissions`, and `clear_permissions`.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): managing DLX, TTL, and queue limits via policies.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): transport encryption, server/client authentication, and certificate validation.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, automatic declaration, and conditional declaration.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ack modes, container options, and cases where `RabbitAdmin` is used by listener containers.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic`, AMQP connection, and TLS-related properties by version.
