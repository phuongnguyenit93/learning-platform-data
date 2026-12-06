# Topic Permissions and Controlling Routing Keys

## Learning Objectives

In an asynchronous messaging system built with **RabbitMQ**, multiple applications can use the same topic exchange to publish and subscribe to events. Exchanges, queues, bindings, and routing keys enable flexible routing, yet **routing capability does not imply access permission**. If a publisher can arbitrarily choose routing keys, an application can emit events into another domain. If a consumer can bind any topic, it can receive data outside its authorized scope.

This lesson belongs to the **Security** chapter and focuses on RabbitMQ **topic authorisation** and how it combines with resource permissions on virtual hosts, the Java Client, or Spring AMQP. After this lesson, you will be able to:

1. Distinguish authentication, virtual hosts, `configure/write/read` on resources, and **topic permissions** on routing keys.
2. Understand exact permission checks during `basic.publish` to a **topic exchange**, `queue.bind`, and `basic.consume` on a queue.
3. Grant permissions using `rabbitmqctl set_permissions` and `set_topic_permissions` with **least-privilege** regexes.
4. Distinguish permission regexes from topic routing/binding wildcards `*` and `#`.
5. Configure publishers to emit only permitted routing keys, and consumers to bind only valid keys and read only their own queues.
6. Practice testing **allow/deny** cases, handling `ACCESS_REFUSED`, updating permissions, and accounting for open connections.
7. Recognize the limits of topic permissions: they are **not a per-message filter on a queue**, and do not replace vhost isolation, TLS, schema validation, publisher confirms, or idempotency.

> **Scope:** RabbitMQ **AMQP 0-9-1** with topic exchanges, Java Client, and Spring AMQP. On Spring Boot 3.x or 4.0–4.1, the dependency is typically `spring-boot-starter-amqp`; on Boot 4.2+, use `spring-boot-starter-rabbitmq` to continue using `RabbitTemplate` and `@RabbitListener`. Topic permissions also apply to MQTT/STOMP, though those protocols have their own subscribe/authorization rules.

## 1. Context: Multiple Applications Sharing a Topic Exchange

Suppose there are three services:

- **Orders Service** publishes `order.created.v1` and `order.cancelled.v1`.
- **Billing Service** is permitted to subscribe only to `order.created.v1` to issue invoices.
- **Audit Service** is authorized to inspect multiple event types per internal policy.

Messages flow through topic exchange `commerce.events.topic` on vhost `/commerce`. Billing owns queue `billing.order-created.q` and may bind only routing key `order.created.v1`.

```mermaid
flowchart LR
    P["Orders publisher<br/>orders_pub"] -->|"basic.publish<br/>order.created.v1"| X{{"commerce.events.topic<br/>type=topic"}}
    X -->|"binding: order.created.v1"| Q[("billing.order-created.q")]
    Q --> C["Billing consumer<br/>billing_consumer"]
    X -->|"intentional binding"| A[("audit.events.q")]
    A --> U["Audit consumer"]
    TW["Topic WRITE regex<br/>on exchange"] -.-> P
    TR["Topic READ regex<br/>on binding key"] -.-> C
    RP["Resource permissions<br/>vhost/queue/exchange"] -.-> Q
```

**Authorization goals:**

| Account | Allowed Operations | Must Be Denied |
| --- | --- | --- |
| `orders_pub` | Publish to `commerce.events.topic` with key `order.created.v1` or `order.cancelled.v1` | Publish `billing.admin.v1`, `payment.refund.v1`; create/delete queues or exchanges |
| `billing_consumer` | Declare queue `billing.order-created.q`, bind key `order.created.v1`, consume that queue | Bind `order.#`, `payment.#`; consume `audit.events.q`; publish events |
| `platform_admin` | Provision vhost/exchange/queue and manage permissions per workflow | Never used for publisher/consumer runtime |

Application accounts must have distinct identities; never share `guest` or administrator accounts. Identify the **owners of exchanges and queues** before granting permissions.

## 2. Three Control Layers: Vhost, Resource, and Topic

```mermaid
flowchart TD
    A["Client connects with username/password or authn mechanism"] --> B{"Allowed on vhost?"}
    B -->|"No"| X["Close connection / ACCESS_REFUSED"]
    B -->|"Yes"| C{"Resource permission<br/>configure / write / read?"}
    C -->|"No"| Y["Deny AMQP operation"]
    C -->|"Yes, topic exchange"| D{"Topic permission<br/>routing key / binding key?"}
    D -->|"No"| Z["Deny publish/bind"]
    D -->|"Yes"| E["Operation allowed"]
    C -->|"Non-topic check case"| E
```

### 2.1. Authentication and Virtual Host

Authentication verifies **who is connecting**; a virtual host (`vhost`) creates a logical namespace for exchanges, queues, bindings, and permissions. A user can hold different permissions on different vhosts.

Example:

```text
vhost: /commerce
  commerce.events.topic
  billing.order-created.q
  audit.events.q

vhost: /finance
  payments.events.topic
  ledger.events.q
```

A user with permissions on `/commerce` does **not automatically** gain permissions on `/finance`. For sensitive data or tenants requiring stronger isolation, separating vhosts or clusters and accounts is easier to prove than relying solely on routing keys.

### 2.2. Resource Permissions: configure, write, read

RabbitMQ applies **three regexes against resource names** within each vhost:

| AMQP 0-9-1 Operation | Required Permission | Resource |
| --- | --- | --- |
| `exchange.declare` / `exchange.delete` | `configure` | Exchange |
| `queue.declare` / `queue.delete` | `configure` | Queue |
| `basic.publish` | `write` | Exchange |
| `basic.consume` / `basic.get` | `read` | Queue |
| `queue.bind` / `queue.unbind` | `write` on **destination queue**, `read` on **source exchange** | Both resources |
| `exchange.bind` / `exchange.unbind` | `write` on destination exchange, `read` on source exchange | Both exchanges |

When declaring a queue with a dead-letter exchange, RabbitMQ may also require `read` on the queue and `write` on the DLX. Using an alternate exchange adds corresponding checks. Therefore, review **every actual operation** performed by the application and `RabbitAdmin` when granting permissions.

**Example:** Billing needs to bind `billing.order-created.q` to `commerce.events.topic`. It must hold:

1. `write` resource permission on `billing.order-created.q`;
2. `read` resource permission on `commerce.events.topic`;
3. if topic permissions are defined for the exchange, a `read` **topic permission** matching binding key `order.created.v1`.

`basic.consume` does not read directly from the exchange: the consumer needs only `read` on the queue to receive deliveries.

### 2.3. Topic Permissions: Extra Routing-Key Restrictions

**Topic authorisation** is checked **additionally** by RabbitMQ for operations involving topic exchanges:

- **Publish:** requires `write` resource permission on the exchange **and** `write` topic permission matching the **message's routing key**.
- **Bind queue/exchange:** requires the resource permissions for `queue.bind`/`exchange.bind` **and** `read` topic permission matching the **binding routing key**, when topic authorization applies.
- **Consume queue:** checks `read` resource permission on the queue; **does not re-filter individual messages by topic regex** when delivering from a queue to an AMQP 0-9-1 consumer.

RabbitMQ documentation describes topic authorisation for topic exchanges, not as a universal ACL across all direct/fanout/headers exchanges. **Do not assume** topic permissions still constrain a publisher if the application can publish through another path (default exchange, direct exchange, or alternate routes allowed by another design).

### Checks Are Independent

| Case | Resource Permission | Topic Permission | Outcome |
| --- | --- | --- | --- |
| Publish to blocked exchange | Lacks `write` | Key even if allowed | **Denied** immediately at resource check |
| Publish to allowed exchange, forbidden key | Has `write` | Does not match `write` regex | **Denied** by topic check |
| Bind queue without permission | Lacks queue `write` or exchange `read` | Valid binding key | **Denied** at resource check |
| Bind queue with permission, forbidden key | Has resource permissions | Does not match `read` regex | **Denied** by topic check |
| Consume authorized queue | Has queue `read` | No per-delivery topic filtering | Can read any message **already routed into the queue** |

## 3. Crucial Characteristic: Topic Permissions Are Opt-In

With the **RabbitMQ internal/default authorization backend**, topic permissions are an **optional** control layer. When **no topic permissions are defined** for the evaluated context, the broker may allow the topic operation once resource permissions pass. Therefore, **having no topic permission record does not mean deny-by-default**.

This is a common security misconfiguration: a platform grants resource `write` on an exchange thinking all unlisted routing keys are blocked. Without explicit topic-level policies, the user can still publish arbitrary keys to that exchange.

**Safe deployment procedure:**

1. Identify all `topic`-type exchanges and all users holding matching `write` or `read` resource permissions.
2. Create **explicit topic permissions for each principal/exchange requiring restriction** before relying on this layer.
3. Test using the actual runtime accounts, including **keys that must be blocked**; a single happy-path run proves nothing about security.
4. After changes, verify the broker enforces the permissions on **fresh connections**; access checks may be cached on existing connections/channels.
5. Do not grant broad resource permissions on other exchanges: an alternate path can bypass topic authorization expectations on the protected exchange.

**Warning:** the explanation above applies to the internal authorization backend. With LDAP, OAuth 2.0, HTTP custom backends, or combined backends, consult the active backend's rules rather than copying internal regexes into token scopes without verifying semantics.

## 4. Routing Keys and Regexes: Two Different Languages

A RabbitMQ **topic exchange** routes using **dot-delimited segments**:

- `*` in a **binding key** matches **exactly one segment**.
- `#` in a **binding key** matches **zero or more segments**.
- `order.*.v1` matches `order.created.v1` but not `order.created.mobile.v1`.
- `order.#` is very broad: it matches `order.created.v1`, `order.cancelled.v1`, and any other key starting with `order`.

By contrast, `rabbitmqctl set_topic_permissions` accepts **regular expressions** (regexes) evaluated against the routing/binding key string. Regexes follow different syntax:

| Purpose | Example | Meaning |
| --- | --- | --- |
| Exact topic binding | `order.created.v1` | Routes messages with this exact key |
| Wildcard topic binding | `order.*.v1` | One segment between `order` and `v1` |
| Broad topic binding | `order.#` | All branches under `order` |
| Exact key permission regex | `^order\.created\.v1$` | Only the string `order.created.v1` |
| Two-key permission regex | `^order\.(created\|cancelled)\.v1$` | Only those two v1 event types |
| Per-tenant permission regex | `^tenant42\.order\.[a-z]+\.v1$` | Keys like `tenant42.order.created.v1` |

The last example illustrates escaping the dot before `v1`: write `\.v1`, not `\v1` (a special escape, not a literal dot). The regex can be written as:

```regex
^tenant42\.order\.[a-z]+\.v1$
```

**Always anchor** both start (`^`) and end (`$`) when intending a single key or fixed list of keys. Using bare `order.created` in a regex allows the dot to match any character and permits unwanted prefixes/suffixes.

### Does a Read Permission Regex Match Wildcard Binding Keys?

A very common AMQP 0-9-1 misconception: when **creating a binding to a topic exchange**, the broker checks topic permissions against the **requested binding key string**.

For example, a consumer holds topic `read`:

```text
^order\.created\.v1$
```

| Binding Key Consumer Requests | Matches Permission Regex? | Result |
| --- | --- | --- |
| `order.created.v1` | Yes | Allowed if resource permissions also suffice |
| `order.cancelled.v1` | No | Denied |
| `order.*.v1` | No | Denied, even though the wildcard could match `order.created.v1` during routing |
| `order.#` | No | Denied |
| `payment.refund.v1` | No | Denied |

These are two distinct steps: **authorization when declaring a binding** uses regex; **routing as messages traverse the exchange** uses topic wildcards. If a subscriber should receive only one event, do not grant permission for `order.#` hoping the server will later filter out other messages per delivery using regex.

### Distinguishing a Deny Regex from an Empty Key

`^$` matches no **normal resource name** because resource names are non-empty, so it is used to grant no resource permissions. However, an **empty routing key can be valid** in AMQP; when denying **all topic keys**, use an **unmatchable regex** such as `a^` (`a` cannot precede the start anchor) instead of accidentally permitting empty routing keys with `^$`.

In this lesson:

- `^$` is used only in resource permissions to grant no `configure/write/read` on any resource.
- `a^` is used for **topic write/read** when forbidding any routing key.

## 5. Lab: Authorizing Publisher and Consumer

### 5.1. Preparation by an Administrative Account

Assume an operator has created:

```text
vhost: /commerce
topic exchange: commerce.events.topic (durable, type=topic)
publisher user: orders_pub
consumer user: billing_consumer
consumer-owned queue: billing.order-created.q
```

Names here are illustrative; run only on a **RabbitMQ lab**, never altering production permissions casually. If accounts/vhosts do not exist yet, create them via your organization's IAM/secrets workflow and store credentials in a secret store. Avoid putting passwords directly into shell history or source-controlled documents.

Create the vhost via CLI if appropriate for the lab:

```bash
rabbitmqctl add_vhost /commerce
```

Run this only if the vhost does not yet exist. An admin account or separate provisioning step must declare exchange `commerce.events.topic` before the publisher runs. For RabbitMQ vhosts starting with `/`, HTTP Management API calls must **URL-encode** the vhost (`/commerce` becomes `%2Fcommerce`).

### 5.2. Resource Permissions for the Publisher

The publisher needs only `write` on the exchange. Grant neither `configure` on exchanges/queues nor `read` on queues:

```bash
rabbitmqctl set_permissions -p /commerce orders_pub \
  '^$' \
  '^commerce\.events\.topic$' \
  '^$'
```

The parameter order of `set_permissions` is **configure → write → read**. Mixing up the order can accidentally allow publishing/consuming or break the application.

### 5.3. Topic Write Permissions for the Publisher

Permit only the two routing keys from the Orders domain:

```bash
rabbitmqctl set_topic_permissions -p /commerce \
  orders_pub commerce.events.topic \
  '^order\.(created|cancelled)\.v1$' \
  'a^'
```

The parameter order of `set_topic_permissions` is **user → exchange → write regex → read regex** (after the vhost option). There is no `configure` parameter at the topic level. `configure` always lives at the resource level.

Expected outcomes:

| Publish | Resource `write` Exchange | Topic `write` | Result |
| --- | --- | --- | --- |
| `order.created.v1` | Yes | Matches | Allowed |
| `order.cancelled.v1` | Yes | Matches | Allowed |
| `order.updated.v1` | Yes | Does not match | Denied |
| `payment.refund.v1` | Yes | Does not match | Denied |
| Same key to another exchange | Other exchange lacks resource `write` | Irrelevant | Denied |

### 5.4. Resource Permissions for the Consumer

Billing needs:

- `configure` on its own queue to declare it at deploy time;
- `write` on its own queue for `queue.bind`;
- `read` on its own queue for `basic.consume`;
- `read` on the shared exchange for `queue.bind`.

```bash
rabbitmqctl set_permissions -p /commerce billing_consumer \
  '^billing\.order-created\.q$' \
  '^billing\.order-created\.q$' \
  '^(billing\.order-created\.q|commerce\.events\.topic)$'
```

If the platform/IaC team manages queue declaration and binding, the runtime consumer can hold narrower permissions; in that case, **do not let `RabbitAdmin` keep auto-declaring/binding under a consume-only account**, or startup may hit `ACCESS_REFUSED`.

### 5.5. Topic Read Permissions for the Consumer

Billing may bind only `order.created.v1`, never broad patterns:

```bash
rabbitmqctl set_topic_permissions -p /commerce \
  billing_consumer commerce.events.topic \
  'a^' \
  '^order\.created\.v1$'
```

Here, topic `read` permission on the exchange governs **registering the binding key**, not consuming directly from the exchange. Resource `read` permission **on the queue** is still required to consume.

### 5.6. Inspect Granted Permissions

```bash
# Resource permissions in vhost /commerce:
rabbitmqctl list_permissions -p /commerce

# Topic permissions in vhost /commerce:
rabbitmqctl list_topic_permissions -p /commerce

# Summary of each user's permissions across vhosts:
rabbitmqctl list_user_permissions orders_pub
rabbitmqctl list_user_topic_permissions orders_pub
rabbitmqctl list_user_permissions billing_consumer
rabbitmqctl list_user_topic_permissions billing_consumer
```

**Do not stop at viewing command output:** run both **positive tests** and **negative tests** using the application's actual credentials, ideally over fresh connections after permission changes.

## 6. Java Client: Testing Allowed and Denied Publishes

The Java Client uses `com.rabbitmq.client.ConnectionFactory` and `Channel.basicPublish`. Example publisher sending an allowed event:

```java
package com.example.security;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public final class AllowedTopicPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("/commerce");
        factory.setUsername("orders_pub");
        factory.setPassword(
                System.getenv("RABBITMQ_ORDERS_PUB_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // Exchange is provisioned by platform; publisher does not declare it.
            String exchange = "commerce.events.topic";
            String routingKey = "order.created.v1";
            byte[] body = "OrderCreated:DH-42"
                    .getBytes(StandardCharsets.UTF_8);

            channel.confirmSelect();
            channel.basicPublish(
                    exchange,
                    routingKey,
                    true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body);
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Publish accepted by broker");
        }
    }
}
```

This is a **positive example**. It reads `RABBITMQ_ORDERS_PUB_PASSWORD` from the lab environment/secret injection rather than hardcoding passwords; production must add TLS and restrict credential exposure. On a cluster, supply the real hostname, certificate settings, and vhost.

**Negative test:** change the routing key to `payment.refund.v1` on a **separate lab channel**.

```java
// For permission testing only, never in a production producer.
channel.basicPublish(
        "commerce.events.topic",
        "payment.refund.v1",
        true,
        MessageProperties.PERSISTENT_TEXT_PLAIN,
        "test-deny".getBytes(StandardCharsets.UTF_8));
```

RabbitMQ can return `ACCESS_REFUSED` and **close the channel** when topic write permission is violated. Because AMQP publishing is asynchronous, `basicPublish(...)` **does not necessarily throw immediately within the call itself**; the error can surface while waiting for confirms, via a shutdown listener, or on the next channel operation.

When testing negative cases:

1. Open a **dedicated connection/channel** just for the forbidden case.
2. Attach a `ShutdownListener`/inspect `ShutdownSignalException` or wait with a bounded deadline for channel closure.
3. Verify broker logs contain `access_refused` for the user/vhost/exchange/routing key.
4. Confirm the target queue **did not receive** the forbidden message.
5. **Never reuse** a broker-closed channel for subsequent assertions.

Never assert solely that `basicPublish(...)` did not throw immediately and conclude permissions work or fail.

## 7. Spring Boot: Separating Publisher and Consumer Configurations

### 7.1. Dependency by Version

On Spring Boot **3.x or 4.0–4.1**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

On Spring Boot **4.2+**, for classic RabbitMQ **AMQP 0-9-1**:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Let the Spring Boot parent/BOM manage versions of Spring AMQP, the RabbitMQ Java Client, and related dependencies. Topic authorization is enforced **on the broker**, not via an annotation telling Spring to authorize locally in place of RabbitMQ.

### 7.2. Publisher Configuration

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: /commerce
    username: ${RABBITMQ_USERNAME:orders_pub}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Note: `spring.rabbitmq.*` configures only the connection and publisher confirms/returns. **There is no Java client `allowed-routing-keys` property that replaces broker topic permissions.** If the application also validates routing keys before publishing, that is strictly an additional check.

### 7.3. Publisher Knows Only the Exchange and Routing Key

```java
package com.example.security;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {
    private static final String EXCHANGE =
            "commerce.events.topic";
    private final RabbitTemplate rabbitTemplate;

    public OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId, String payload) {
        rabbitTemplate.convertAndSend(
                EXCHANGE,
                "order.created.v1",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

There is no `TopicExchange` or `Queue` bean in the publisher because `orders_pub` lacks `configure`. If the codebase has a `@Configuration` auto-declaring the exchange, `RabbitAdmin` can trigger `ACCESS_REFUSED` at startup even though the user's publish commands are valid.

`RabbitTemplate.convertAndSend(...)` returning normally does not prove the broker ACKed or routed the message; when reliable delivery is required, check **correlated confirms + mandatory returns** and persist business events in an outbox. Topic permission violations normally fail the channel rather than producing a standard `basic.return(NO_ROUTE)`.

### 7.4. Consumer Configuration and Dedicated Queue

The Spring Boot consumer uses a **different account**:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: /commerce
    username: ${RABBITMQ_USERNAME:billing_consumer}
    password: ${RABBITMQ_PASSWORD}
```

Billing's queue and binding:

```java
package com.example.security;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class BillingTopology {
    public static final String QUEUE =
            "billing.order-created.q";
    public static final String EXCHANGE =
            "commerce.events.topic";

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding billingBinding() {
        // Bind by exchange name without declaring a TopicExchange bean
        // in a service that does not own the shared resource.
        return new Binding(
                QUEUE,
                Binding.DestinationType.QUEUE,
                EXCHANGE,
                "order.created.v1",
                null);
    }
}
```

Listener:

```java
package com.example.security;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    @RabbitListener(queues = BillingTopology.QUEUE)
    public void onCreated(String payload) {
        // Validate payload; process idempotently by business event ID.
        System.out.println("Billing received: " + payload);
    }
}
```

With `RabbitAdmin` dynamic declaration enabled by default, Billing can declare the queue and binding it owns. The exchange must already exist; otherwise, binding declaration fails. **Do not import configuration beans that redeclare the shared exchange** into Billing, since this user lacks `configure` on the exchange.

If the platform team creates queues and bindings via IaC as well, the Billing runtime account can hold only queue `read` without needing declare/bind permissions; in that case, properly disable or restrict auto-declaration so the app does not emit denied commands.

## 8. Testing Positive and Negative Cases

A permission setup is trustworthy only when backed by **negative tests**. Successfully sending `order.created.v1` does not prove the user cannot send `payment.refund.v1`.

### Application Test Matrix

| Account | Test | Expected Outcome | Relevant Permission Layer |
| --- | --- | --- | --- |
| `orders_pub` | Publish `order.created.v1` to `commerce.events.topic` | **Allowed** | Resource `write` + topic `write` |
| `orders_pub` | Publish `order.cancelled.v1` | **Allowed** | Topic `write` |
| `orders_pub` | Publish `order.updated.v1` | **Denied** | Topic `write` |
| `orders_pub` | Publish `payment.refund.v1` | **Denied** | Topic `write` |
| `orders_pub` | Declare `commerce.events.topic` | **Denied** | Resource `configure` |
| `orders_pub` | `basic.consume` `billing.order-created.q` | **Denied** | Resource `read` queue |
| `billing_consumer` | Declare queue `billing.order-created.q` | **Allowed** | Resource `configure` queue |
| `billing_consumer` | Bind key `order.created.v1` | **Allowed** | Resource `write` queue + `read` exchange + topic `read` |
| `billing_consumer` | Bind `order.#` or `order.*.v1` | **Denied** | Topic `read` regex |
| `billing_consumer` | Bind `payment.refund.v1` | **Denied** | Topic `read` regex |
| `billing_consumer` | Consume `billing.order-created.q` | **Allowed** | Resource `read` queue |
| `billing_consumer` | Consume `audit.events.q` | **Denied** | Resource `read` queue |
| `billing_consumer` | Publish to `commerce.events.topic` | **Denied** | Resource `write` exchange |

### Testing Forbidden Bindings with the Java Client

With `billing_consumer`, use a **separate** channel for each case:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;

ConnectionFactory cf = new ConnectionFactory();
cf.setHost("localhost");
cf.setVirtualHost("/commerce");
cf.setUsername("billing_consumer");
cf.setPassword(System.getenv("RABBITMQ_BILLING_PASSWORD"));

try (Connection conn = cf.newConnection();
     Channel channel = conn.createChannel()) {

    // Queue and exchange are already provisioned by platform/Billing.
    channel.queueBind(
            "billing.order-created.q",
            "commerce.events.topic",
            "order.created.v1"); // expected: allowed
}

try (Connection conn = cf.newConnection();
     Channel forbidden = conn.createChannel()) {

    // Expected: channel-level ACCESS_REFUSED.
    // Do not reuse this connection/channel for positive assertions.
    forbidden.queueBind(
            "billing.order-created.q",
            "commerce.events.topic",
            "order.#");
}
catch (IOException expectedDenial) {
    System.out.println("Binding denied: " + expectedDenial);
}
```

This snippet illustrates a test sequence, not a standalone Java class. In JUnit, assert the exception/`ShutdownSignal` according to your client type and version; check broker logs to confirm **`ACCESS_REFUSED`** actually came from topic permissions rather than a missing queue or exchange.

With the current topic regex, `order.created.v1` is allowed while `order.#` is denied even though the routing wildcard could match many keys. **Do not rely on a pre-existing broad binding** to "bypass" verification: inspect the actual binding list on the lab broker.

### Broker State Note After Negative Tests

AMQP protocol errors usually **close the channel**, sometimes causing Spring listener containers or `RabbitAdmin` to reconnect/redeclare repeatedly. If negative tests share an application context with normal tests, a closed channel can produce unexpected side effects.

- Run deny tests on **separate connections/channels** or separate test application instances.
- Never call `basicAck`, `queueBind`, or `basicPublish` on an already-closed channel.
- Use bounded waits when detecting asynchronous errors; never assume denial is always thrown synchronously on the `basicPublish` line.
- Never hot-retry an **`ACCESS_REFUSED`** error; it is a permission or configuration error, not a transient network glitch.

## 9. Topic Permissions Are Not a Per-Delivery Filter

Suppose the platform accidentally created `billing.order-created.q` with an **overly broad** binding `order.#` using an admin account, and then granted Billing topic `read` `^order\.created\.v1$`. Billing still holds **resource `read` on the queue**, so it can consume **every message already routed into that queue** by the overly broad binding.

```mermaid
flowchart LR
    A["Publisher order.cancelled.v1"] --> X{{"commerce.events.topic"}}
    X -->|"Binding order.#<br/>pre-created by admin"| Q[("billing.order-created.q")]
    Q -->|"basic.consume via queue read"| C["Billing consumer"]
    ACL["Topic read regex<br/>^order\\.created\\.v1$"] -.->|"Does not filter deliveries"| C
```

**Lesson:** topic permissions restrict **users from creating new bindings**, but do not guarantee the queue lacks bindings created by another user. After granting permissions:

1. List all existing bindings on the queue.
2. Delete/fix bindings outside the contract using an authorized account and approved change process.
3. Never share a single queue across different trust domains; any consumer with read on a queue receives everything routed into it.
4. Assign queue ownership and restrict `configure/write` on the queue so other users cannot add bindings.
5. Combine schema/data classification with vhost isolation for data requiring strict partitioning.

Do not misinterpret `read` topic permission as a **per-message authorization filter** in `@RabbitListener`.

### Topic Permissions Apply Only Along the Topic Exchange Path

A publisher granted `write` on the **default/direct exchange** can send messages into queues via that exchange's routing if resource permissions permit. Topic ACLs on `commerce.events.topic` do not cover other paths.

Therefore, you must:

- Audit every exchange to which a user has publish permission.
- Audit all other bindings leading into the queue.
- Avoid granting `write=.*` across the vhost expecting a topic ACL on one exchange to suffice.
- Restrict permissions simultaneously across **vhost, resource, topic key, and runtime identity**.

## 10. Topic Permissions Differ from Policies and Broker Topology

| Mechanism | Applies To | Purpose |
| --- | --- | --- |
| User/vhost authentication | Connections | Verifies identity and namespace |
| Resource permissions | Exchange/queue names | Permits creating, writing, reading resources |
| Topic permissions | Routing/binding keys on topic exchanges | Restricts the key space a user can publish/bind |
| Queue policy | Queues matching regex | TTL, DLX, max-length, overflow, retry-related behavior |
| Publisher confirms/returns | Publish attempts | Detects broker ACK/NACK and routing failures |
| Consumer ACK/NACK | Deliveries | Settles, requeues, or dead-letters messages |
| Schema validation | Payload contents | Checks structure, version, and business data |
| Idempotency/outbox | Business events/DB | Prevents duplicate side effects and lost events across retries |

**Do not confuse** `rabbitmqctl set_topic_permissions` with `rabbitmqctl set_policy`: one is **authorization**, and the other is **behavior/resource policy**. A queue policy does not restrict which routing keys a user may publish; topic permissions do not control message TTL or DLX.

## 11. Topic Permissions in Management UI and HTTP API

The RabbitMQ Management HTTP API provides endpoints for resource and topic permissions, for example:

```text
GET /api/permissions
GET /api/permissions/{vhost}/{user}
GET /api/topic-permissions
GET /api/topic-permissions/{vhost}/{user}
GET /api/users/{user}/topic-permissions
```

For vhost `/commerce`, API paths must use URL encoding:

```bash
# Read-only example against a lab broker with the Management API enabled.
# Uses an admin account authorized to inspect permissions.
curl -u "$RABBITMQ_MGMT_USER:$RABBITMQ_MGMT_PASSWORD" \
  'http://localhost:15672/api/topic-permissions/%2Fcommerce/orders_pub'
```

The `PUT /api/topic-permissions/{vhost}/{user}` API has its own JSON schema; in some versions API docs list `exchange`, `write`, `read`, and `configure` fields. CLI `set_topic_permissions` **takes only `write` and `read` regexes**, with no `configure` at the topic level. **Do not confuse** HTTP API payload fields with CLI parameter order; consult documentation for your exact version and verify afterward with `list_topic_permissions`.

**Managing permissions with IaC** is ideal for versioning and reviewing changes. When deploying permissions from definitions or automation, store both resource permissions and topic permissions; check for drift and run negative tests after rollout.

## 12. Changing and Revoking Permissions While Applications Are Running

RabbitMQ may **cache authorization results** per connection or channel. Consequently, updating `set_permissions` or `set_topic_permissions` **does not necessarily affect every existing channel immediately**.

A safe revocation workflow:

1. Inventory the user's active connections and in-flight work; assess zero-downtime requirements.
2. Update the ACL in staging and run positive/negative tests over **fresh connections**.
3. Apply production permission updates per plan; record an audit log of who made the change and the regex diffs.
4. **Proactively instruct applications to reconnect** or close the user's connections when immediate enforcement is needed, following the operational runbook.
5. After reconnecting, test publishing/binding with allowed and forbidden keys; verify logs/metrics.
6. Revoke permissions or delete unused users; never leave old accounts active with shared passwords.

RabbitMQ recommends **deleting the user** when full immediate revocation is needed, because deleting a user closes its connections. Updating a permission record alone can take effect with a delay due to caching. When critical publishers/consumers are running, coordinate rollback and reconnect plans to avoid message loss.

### Clearing Topic Permissions

```bash
# Remove topic permissions for this exchange on vhost /commerce.
# Use ONLY in lab or per approved runbook.
rabbitmqctl clear_topic_permissions -p /commerce \
  orders_pub commerce.events.topic

# Verify all remaining topic permissions in the vhost.
rabbitmqctl list_topic_permissions -p /commerce
```

**Extremely important:** on the internal/default auth backend, **deleting a topic permission entry can return the exchange to having no topic authorization applied for that user**, rather than creating a "deny all." When you need to **block all topic keys** while keeping the account/resource permissions, set an **explicit non-matching regex** such as `a^` for `write/read` and negatively test on a fresh connection; never use `clear_topic_permissions` as a "deny" mechanism.

If access must be cut off completely, revoke resource `write` permission on the exchange or delete the user per procedure. Both actions require considering authorization caches and impact on active connections.

## 13. Variables in Topic Permissions and Multi-Tenancy

The RabbitMQ internal authorization backend supports **variable expansion** inside topic permission regexes:

- `{username}` — the currently connected username;
- `{vhost}` — the virtual host name;
- `{client_id}` — applies only in **MQTT**.

Example of a tenant-specific topic key prefixed by username:

```bash
rabbitmqctl set_topic_permissions -p /commerce \
  tenant42 commerce.events.topic \
  '^{username}\.order\.(created|cancelled)\.v1$' \
  '^{username}\.order\.created\.v1$'
```

When user `tenant42` connects, the pattern expands to keys prefixed with `tenant42`. This reduces repetitive configuration across many accounts **when topic schemas are standardized from the start**.

Limitations to remember:

1. Variables do not automatically grant vhost/resource permissions; exact exchange and queue permissions are still required.
2. Because this is a regex, escape `\.` when the dot is a literal separator.
3. Do not treat `{client_id}` as a default claim in AMQP 0-9-1.
4. For tenants with sensitive data, username prefixes alone do not replace vhost separation or auditing every binding on a queue.
5. With OAuth 2.0/LDAP/HTTP backends, token scopes and variable expansion rules may differ; check the backend documentation.

## 14. Common Mistakes and Troubleshooting

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| User publishes unlisted keys without rejection | No topic permission set, or using a different exchange | Check `list_topic_permissions`, resource `write`, and exchange type |
| Has resource `write`, yet publishing to the exchange hits `ACCESS_REFUSED` | Topic `write` regex does not match key | Compare actual key, regex anchors, escaping, and vhost |
| Billing cannot bind despite queue `configure` | `queue.bind` needs queue `write`, exchange `read`, and topic `read` | Grant those exact three conditions without opening `.*` |
| Binding `order.created.v1` succeeds, `order.#` denied | Topic read regex matches the **literal binding key** | This is the intended security behavior |
| Consumer still reads `order.cancelled.v1` | Queue has another overly broad binding created by an admin | Audit `list_bindings`, remove extra binding, protect queue ownership |
| `set_topic_permissions` has no immediate effect | Connection/channel caches prior result | Controlled reconnect and re-run negative test |
| Clearing topic permission widens user access | Internal backend topic auth is opt-in | Use explicit deny regex or revoke resource permission |
| Regex `order.created` matches too broadly | Unescaped `.` and missing `^`/`$` | Use `^order\.created$` |
| User has queue `read` yet cannot enter vhost | Missing vhost access or login error | Check authn, vhost, and credentials |
| Spring Boot startup fails declaring exchange | Service defines `TopicExchange` bean without `configure` | Separate shared topology provisioning from runtime |
| `RabbitTemplate` throws no immediate error on forbidden publish | Async publish; channel closes afterward | Watch shutdown/confirms and broker logs |
| Can log into Management UI yet AMQP publish is denied | UI tags do not replace resource/topic permissions | Verify UI tags, vhost ACLs, and protocol permissions |
| Valid topic key yet message never reaches queue | Missing binding/queue, stopped consumer, return routing | Check topology and publisher returns; do not confuse ACL with routing |

## 15. Practice Exercises

**Exercise 1 — Create a least-privilege publisher.** Create user `orders_pub` on a lab vhost, grant resource `write` only on `commerce.events.topic`, and topic `write` only for the two v1 Orders keys. Publish three events including one forbidden key; verify only the two permitted events succeed.

**Exercise 2 — Resource deny precedes topic check.** Temporarily remove resource `write` on the exchange for the lab user while keeping the topic regex. Publish an allowed key and confirm the request is denied at the resource layer.

**Exercise 3 — Wildcard binding denied.** As `billing_consumer`, bind `order.created.v1`, then try `order.*.v1` and `order.#` on separate channels. Explain the difference between topic wildcards and ACL regexes.

**Exercise 4 — Pre-existing admin queue binding.** Have an admin bind `order.#` to Billing's queue in the lab environment. Billing can consume the queue even though its topic read regex is only `order.created.v1`. Send `order.cancelled.v1` and observe that **topic permissions do not filter deliveries already routed to the queue**. Remove the broad binding afterward.

**Exercise 5 — No topic entry.** In the lab, remove `orders_pub`'s topic permissions while keeping exchange resource `write`. Verify that the internal backend allows other keys again; then restore the explicit ACL. Never test this in production.

**Exercise 6 — Username variable.** Using user `tenant42` and regex `^{username}\.order\.created\.v1$`, try publishing `tenant42.order.created.v1` and `tenant99.order.created.v1` to observe variable expansion.

**Exercise 7 — Reconnect after permission changes.** Keep a long-lived AMQP connection open in the lab. Change topic permissions, compare behavior before and after reconnecting, and note why ACL edits cannot be relied upon to terminate active permissions instantaneously.

**Exercise 8 — Independent Spring Boot producer/consumer.** Run two applications with two credential sets. The producer only publishes; the consumer only declares/binds its own queue. Ensure `RabbitAdmin` does not try to declare the shared exchange in the restricted runtime.

**Exercise 9 — Audit alternate publish paths.** List every exchange on which a publisher has resource `write`. Test an allowed route through a second intentionally configured exchange in the lab, and explain why an ACL on one topic exchange does not protect the entire vhost.

**Exercise 10 — Audit and CI.** Design a test matrix covering both positive/negative operations executed with runtime credentials. Use a separate channel per ACL error; collect broker logs, avoid leaking passwords, and restore permissions after tests.

### Completion Checklist

- [ ] Dedicated vhosts and accounts for publisher, consumer, and platform.
- [ ] Resource `configure/write/read` granted strictly by **resource and operation**, avoiding unjustified `.*`.
- [ ] Topic `write` restricts publish keys; topic `read` restricts binding keys.
- [ ] Both **allowed keys** and **forbidden keys** tested over fresh connections.
- [ ] Clear distinction between ACL regexes and routing wildcards `*`/`#`.
- [ ] Never rely on topic ACLs as a per-message queue filter.
- [ ] Audit all existing bindings, not just bindings created by runtime users.
- [ ] Control publish rights across **every exchange capable of reaching sensitive queues**.
- [ ] Handle `ACCESS_REFUSED` and channel shutdown properly without hot retries.
- [ ] Store ACL configs in IaC, check for drift, and maintain revocation/reconnect plans.
- [ ] Protect credentials/TLS and keep secrets out of code/logs.
- [ ] Pair routing checks with schema validation, confirms, retry/DLQ, and idempotency.

## Self-Check Questions

1. Why is resource `write` on a topic exchange insufficient to restrict which routing keys can be published?
2. Which permissions does RabbitMQ check during `queue.bind` from a topic exchange to Billing's queue?
3. In AMQP 0-9-1, why does topic `read` not stop a consumer from reading messages routed into its queue via an admin-created binding?
4. How does `order.#` in a binding differ from `^order\..*$` in a permission regex?
5. If a publisher is granted only `^order\.created\.v1$`, is publishing `order.cancelled.v1` allowed?
6. Why should `clear_topic_permissions` never be used as a "deny everything" command on the internal backend?
7. Why is `^$` safe for blocking resource names, yet potentially unsafe if used to block all routing keys?
8. What happens if Spring Boot auto-declares a shared exchange using a runtime user without `configure`?
9. A publisher hits `ACCESS_REFUSED` during `basicPublish`. Why might the exception arrive asynchronously?
10. Why is reconnecting or closing connections required when permission revocation must take effect immediately?
11. Can `{client_id}` be used as a tenant identity variable in AMQP 0-9-1?
12. What additional protections complement topic permissions when a queue carries sensitive data?

## References

- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — rabbitmqctl: set_permissions, set_topic_permissions and list commands](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Management HTTP API: topic-permissions](https://www.rabbitmq.com/docs/http-api-reference)
- [RabbitMQ — Exchanges, topic routing and bindings](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — OAuth 2.0 Authorization Examples](https://www.rabbitmq.com/docs/oauth2-examples)
- [Spring AMQP — Configuring the Broker: RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
