# Creating Per-Application Accounts and the Principle of Least Privilege

## Lesson Objectives

After this lesson, you will be able to:

1. Distinguish RabbitMQ **authentication** (verifying identity) and **authorization** (granting permissions).
2. Design **per-application and per-environment service accounts** with virtual hosts and the principle of *least privilege*.
3. Use `rabbitmqctl add_user`, `set_permissions`, `list_user_permissions`, `clear_permissions`, and `delete_user` to manage accounts.
4. Accurately understand the three permissions `configure`, `write`, and `read`, and map them to `exchange.declare`, `queue.declare`, `queue.bind`, `basic.publish`, and `basic.consume`.
5. Separate the **topology provisioning account** from publisher/consumer accounts when applications do not need to create exchanges, queues, or bindings themselves.
6. Test both **allowed** and **denied** operations, protect secrets/TLS, rotate passwords, and revoke permissions.

This lesson belongs to the **Security** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module focuses on building asynchronous messaging systems with RabbitMQ: exchanges, queues, bindings, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and cluster operations. Those mechanisms are only secure when each component **has only the RabbitMQ permissions needed to perform its job**.

**Scenario:** Orders publishes `order.created` events to an exchange; Inventory reads those events from a queue. A separate deployment pipeline creates the exchange, queue, and binding. If all three shared an administrator account, a bug in Inventory could delete the Orders exchange or read queues belonging to other services. We will separate permissions by role.

> **Scope:** This lesson uses RabbitMQ **AMQP 0-9-1** with the internal user database and the `rabbitmqctl` tool for illustration. RabbitMQ also supports LDAP, OAuth 2, TLS client certificates, and other backends; the least-privilege principle stays the same, though identity/permission provisioning varies by backend.

## 1. Two Control Layers: Connection Authentication and Resource Permissions

When a Java or Spring AMQP client connects to RabbitMQ:

1. The application presents credentials (such as username/password; or a token or certificate depending on the backend).
2. RabbitMQ verifies **who this is**.
3. The client opens a connection to a **virtual host** (`vhost`). The broker checks whether this identity has permission to access that vhost.
4. When the client publishes, consumes, declares, or binds, the broker checks the corresponding permission against the **exchange/queue name**.

~~~mermaid
flowchart TD
    A["Orders / Inventory service"] --> B["TLS + credentials"]
    B --> C{"Authentication succeeded?"}
    C -->|No| X["Reject connection"]
    C -->|Yes| D{"Allowed to access vhost?"}
    D -->|No| X
    D -->|Yes| E["AMQP operation: publish, consume, declare, bind"]
    E --> F{"Resource permission allows operation?"}
    F -->|No| G["ACCESS_REFUSED; typically closes channel"]
    F -->|Yes| H["Operation executed"]
~~~

**Creating a user does not automatically grant permissions.** An account with the right password can still be rejected by the broker at `connection.open` if it has not been granted permissions in the requested vhost.

### Virtual Hosts Are the First Isolation Layer

Exchanges, queues, bindings, and resource permissions are scoped to a vhost. Two identically named queues in two vhosts are still two distinct resources:

~~~text
RabbitMQ cluster
├── vhost: shop-dev
│   ├── svc_orders_pub_dev
│   └── svc_inventory_cons_dev
├── vhost: shop-staging
│   ├── svc_orders_pub_staging
│   └── svc_inventory_cons_staging
└── vhost: shop-prod
    ├── svc_orders_pub_prod
    └── svc_inventory_cons_prod
~~~

Do not reuse development users and passwords for production. A vhost provides **soft isolation**: all vhosts in the same cluster still share RAM, CPU, disk, the metadata store, and certain resource limits. When tenants have different trust levels or require hard isolation, consider separate clusters rather than only creating separate vhosts.

## 2. Three Permissions: configure, write, read

RabbitMQ expresses resource permissions as **three regular expressions per vhost**:

~~~text
rabbitmqctl set_permissions -p VHOST USER CONFIGURE_REGEX WRITE_REGEX READ_REGEX
~~~

| AMQP 0-9-1 Operation | Required Permission | Resource to Match |
| --- | --- | --- |
| `exchange.declare`, `exchange.delete` | `configure` | **Exchange** name |
| `queue.declare`, `queue.delete` | `configure` | **Queue** name |
| `basic.publish` | `write` | Target **exchange** name |
| `basic.consume`, `basic.get` | `read` | **Queue** name |
| `queue.purge` | `read` | **Queue** name |
| `queue.bind` or `queue.unbind` | `write` on destination queue, `read` on source exchange | **Both resources** |
| `exchange.bind` or `exchange.unbind` | `write` on destination exchange, `read` on source exchange | **Both exchanges** |

**Common pitfall:** a consumer reading `shop.inventory.orders.q` only needs `read` on the **queue** to call `basic.consume`; it does not need `read` on the source exchange just because messages flow through that exchange. However, if the application calls `queue.bind` itself, it needs `write` on the **queue** and `read` on the **exchange**.

When declaring a queue with `x-dead-letter-exchange`, RabbitMQ also checks `configure` and `read` on the queue, plus `write` on the DLX. Similarly, an exchange with an alternate exchange triggers additional checks. Therefore, the account that **declares topology** usually needs broader permissions than accounts using the topology at runtime.

### Commonly Used Regular Expressions

| Regex | Meaning | When to Use |
| --- | --- | --- |
| `.*` | Matches any resource name | Almost never used for application accounts |
| `^$` | Matches no normal resource name | Used when the corresponding permission type is not needed |
| `^shop\.orders\.events\.x$` | Only this exact exchange name | Publisher allowed to publish to only one exchange |
| `^shop\.inventory\.orders\.q$` | Only this exact queue name | Consumer allowed to read only one queue |
| `^shop\.inventory\..*` | Any name prefixed with `shop.inventory.` | Use only if the service truly owns the entire namespace |
| `^(shop\.orders\.events\.x|shop\.inventory\.orders\.q)$` | Either of the two names | Topology deployment account |

**Always escape dots**: in regex, `.` means any character, whereas `\.` matches a literal dot. Anchors `^` and `$` prevent unexpected prefix/suffix matches.

### Default Exchange and Broker-Generated Queue Names

When an application publishes to the AMQP default exchange `""`, RabbitMQ maps that name to **`amq.default`** during permission checks. Consequently, the regex `^shop\.orders\.events\.x$` does **not** allow sending through the default exchange. If the default exchange is needed, add `amq.default` only after analyzing which queues could be routed to.

Broker-named queues carry the `amq.gen` prefix. When an application genuinely uses exclusive temporary queues, ensure the regex accommodates this name, but do not grant `amq.gen.*` indiscriminately to services that do not need it.

## 3. Splitting Identities by Responsibility

Example in **vhost `shop-security-lab`**:

- Exchange `shop.orders.events.x` of type **direct**, routing key `order.created`.
- Queue `shop.inventory.orders.q` receives events via a binding.
- The deployment pipeline creates the topology; Orders runtime only publishes; Inventory runtime only consumes.

| Identity | Role | Configure | Write | Read |
| --- | --- | --- | --- | --- |
| `svc_orders_pub` | Orders publish-only | `^$` | `^shop\.orders\.events\.x$` | `^$` |
| `svc_inventory_cons` | Inventory consume-only | `^$` | `^$` | `^shop\.inventory\.orders\.q$` |
| `svc_shop_topology` | Declare exchange, queue, and binding | `^(shop\.orders\.events\.x\|shop\.inventory\.orders\.q)$` | `^shop\.inventory\.orders\.q$` | `^shop\.orders\.events\.x$` |

The `\|` symbol in the table represents regex **alternation**, written as `|` in the CLI commands below. The three users are granted permissions **only in this test vhost**, not cluster-wide.

~~~mermaid
flowchart LR
    T["svc_shop_topology<br/>configure + bind"] -->|provision| X{"shop.orders.events.x"}
    T -->|provision| Q[("shop.inventory.orders.q")]
    P["svc_orders_pub<br/>write exchange"] -->|basic.publish| X
    X -->|"order.created"| Q
    Q -->|basic.consume| C["svc_inventory_cons<br/>read queue"]
    P -. "NO read / configure" .-> DENY["ACCESS_REFUSED"]
    C -. "NO write / configure" .-> DENY
~~~

### Why Separate the Provisioner?

When Spring Boot uses `Declarables`/`RabbitAdmin` to declare exchanges, queues, and bindings at startup, the application may require `configure` permission. When topology is pre-provisioned by CI/CD or an operations tool, runtime publishers/consumers **do not need that permission**.

Separating the provisioner enables:

- A single pipeline owning resource names, types, durability, and arguments.
- Restricted runtime accounts that reduce blast radius on bugs or credential leaks.
- Avoiding multiple services redeclaring shared queues with mismatched properties and causing `PRECONDITION_FAILED`.
- Independent rotation and revocation per service.

There is no single rule forcing every system to separate the provisioner: if each microservice manages its own queues/exchanges, you can grant `configure` on **exact resource names** as needed. What matters is *being able to explain why every permission is granted*.

## 4. Creating Users and Granting Permissions with rabbitmqctl

> **Run only on a test broker/vhost.** `rabbitmqctl` commands require node administrative privileges; never practice deleting production users/vhosts. Do not put real passwords into lessons, shell history, or CI logs.

### 4.1. Create the Test Vhost

~~~bash
rabbitmqctl add_vhost shop-security-lab
rabbitmqctl list_vhosts
~~~

Creating a vhost does not automatically grant permissions to existing users. Some deployments configure **default user permissions** on vhost creation; if used, review them to avoid granting unintended access.

### 4.2. Create Three Service Accounts

~~~bash
# rabbitmqctl prompts for a password when run interactively.
rabbitmqctl add_user svc_orders_pub
rabbitmqctl add_user svc_inventory_cons
rabbitmqctl add_user svc_shop_topology

# New users have no tags by default.
# This command clears any existing tags to ensure services have no UI tags.
rabbitmqctl set_user_tags svc_orders_pub
rabbitmqctl set_user_tags svc_inventory_cons
rabbitmqctl set_user_tags svc_shop_topology
~~~

**Password protection:** commands passing passwords as command-line arguments can leak them via shell history or process listings. RabbitMQ supports password input via interactive prompt/standard input or salted password hashes. In production, use a secret manager and automation that avoids writing secrets to logs; never commit literal passwords or connection URIs containing userinfo.

### 4.3. Grant Permissions to Orders Publisher

~~~bash
rabbitmqctl set_permissions -p shop-security-lab \
  svc_orders_pub \
  '^$' \
  '^shop\.orders\.events\.x$' \
  '^$'
~~~

The order is **configure → write → read**. This user can call `basic.publish` to `shop.orders.events.x`, but cannot declare exchanges/queues or consume `shop.inventory.orders.q`. Nor can it publish to `shop.payments.events.x`.

### 4.4. Grant Permissions to Inventory Consumer

~~~bash
rabbitmqctl set_permissions -p shop-security-lab \
  svc_inventory_cons \
  '^$' \
  '^$' \
  '^shop\.inventory\.orders\.q$'
~~~

This user reads from the Inventory queue and has no permission to publish or declare resources. **Limitation of the three-permission model:** `queue.purge` is also checked by RabbitMQ using `read` on the queue. Therefore, an account allowed to consume from a queue may also be able to purge **that same queue** if it invokes the corresponding API. The `configure/write/read` trio does not provide a separate "consume but forbid purge" permission for the same queue; add controls in code, APIs, auditing, and organizational boundaries if this risk is significant.

### 4.5. Grant Permissions to the Topology Provisioning Pipeline

~~~bash
rabbitmqctl set_permissions -p shop-security-lab \
  svc_shop_topology \
  '^(shop\.orders\.events\.x|shop\.inventory\.orders\.q)$' \
  '^shop\.inventory\.orders\.q$' \
  '^shop\.orders\.events\.x$'
~~~

The provisioner has `configure` on exactly two resources, `write` on the destination queue, and `read` on the source exchange for `queue.bind`. It cannot declare other queues such as `shop.payments.secret.q`, nor is it a cluster-wide `administrator` account.

When extending the topology with DLX, alternate exchanges, exchange-to-exchange bindings, or server-named queues, update the permission matrix accordingly. **Never change permissions to `.* .* .*` just to silence startup errors** without identifying which AMQP operation was denied.

### 4.6. Verify the Result

~~~bash
rabbitmqctl list_users
rabbitmqctl list_permissions -p shop-security-lab
rabbitmqctl list_user_permissions svc_orders_pub
rabbitmqctl list_user_permissions svc_inventory_cons
rabbitmqctl list_user_permissions svc_shop_topology
~~~

`list_users` displays users and tags; it does **not** prove vhost access. `list_user_permissions` shows each vhost granted to a user; each service account in this lab should have only a single `shop-security-lab` entry.

## 5. Provisioning Topology with the Java Client

Run `ProvisionShopTopology.java` below using `svc_shop_topology` in a **controlled deployment job**. Requires the RabbitMQ Java Client `com.rabbitmq:amqp-client`; the example uses AMQP 0-9-1.

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ProvisionShopTopology {
    static final String EXCHANGE = "shop.orders.events.x";
    static final String QUEUE = "shop.inventory.orders.q";

    static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing secret: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("shop-security-lab");
        factory.setUsername("svc_shop_topology");
        factory.setPassword(required("RMQ_TOPOLOGY_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("shop-topology-provision");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");
            System.out.println("Topology declared");
        }
    }
}
~~~

**Permission check table for the class above:**

| Operation | Resource | Permission |
| --- | --- | --- |
| `exchangeDeclare` | `shop.orders.events.x` | Configure exchange |
| `queueDeclare` | `shop.inventory.orders.q` | Configure queue |
| `queueBind` | Source exchange and destination queue | Read exchange + write queue |

This class does not administer users; creating users/vhosts/ACLs beforehand is still done by an account with RabbitMQ administrative privileges.

If the queue already exists with different durability, queue type, or arguments, `queueDeclare` can fail with `PRECONDITION_FAILED`. Do not resolve this by deleting a production queue that holds messages; prepare a proper topology migration plan.

## 6. Java Publisher with Write Permission Only

Create `OrdersPublisher.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class OrdersPublisher {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_ORDERS_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing publisher secret");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("shop-security-lab");
        factory.setUsername("svc_orders_pub");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("orders-publisher");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                "shop.orders.events.x", "order.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                "ORD-1001".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed publish");
        }
    }
}
~~~

This code **does not call `exchangeDeclare` or `queueDeclare`** because the runtime publisher has no `configure` permission. It only publishes to the pre-provisioned exchange and awaits confirmation. Mandatory returns are not enabled in this example: a publisher confirm ACK does **not** prove the message routed to a queue; for high-reliability applications, enable mandatory and handle the return callback alongside confirms.

### Passive Declaration Note

Since RabbitMQ **4.3.1**, `exchange.declare` and `queue.declare` with **passive=true** require only that the user hold at least one of `configure`, `write`, or `read` on the resource, while standard declarations still require `configure`. Therefore, **do not use passive declare as proof that a user has `configure`**; test an operation requiring `configure` in a lab environment when verifying ACLs.

## 7. Java Consumer with Read Permission Only

Create `InventoryConsumer.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

public class InventoryConsumer {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_INVENTORY_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing consumer secret");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("shop-security-lab");
        factory.setUsername("svc_inventory_cons");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("inventory-consumer");
             Channel channel = connection.createChannel()) {
            channel.basicQos(10);
            DeliverCallback callback = (tag, delivery) -> {
                String orderId = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                try {
                    // In production: validate and commit idempotently here.
                    System.out.println("Update inventory for " + orderId);
                } catch (RuntimeException ex) {
                    // Illustrative only; do not infinitely requeue poison messages.
                    channel.basicNack(
                        delivery.getEnvelope().getDeliveryTag(),
                        false, true);
                    return;
                }
                // ACK outside catch: if basicAck itself fails due to
                // connection loss, do NOT send a second NACK on the old delivery tag.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            };
            channel.basicConsume(
                "shop.inventory.orders.q", false, callback,
                tag -> System.err.println("Consumer cancelled: " + tag));
            System.out.println("Listening; ENTER to stop");
            System.in.read();
        }
    }
}
~~~

The consumer needs `read` on the queue for `basicConsume`, but does not need `configure` on the queue or `read` on the source exchange. It uses manual ACK after successful processing; ACK alone does not guarantee exactly-once processing, because if the DB commit succeeds and the ACK is lost, RabbitMQ can redeliver. In real failure scenarios, use bounded retries, backoff, DLX/DLQ, and idempotency instead of infinite `requeue=true`.

## 8. Spring Boot: Runtime Accounts Should Not Self-Provision

For RabbitMQ AMQP 0-9-1, Spring Boot 3.x/4.0–4.1 typically uses `spring-boot-starter-amqp`; Boot 4.2+ uses `spring-boot-starter-rabbitmq`. `RabbitTemplate` and `@RabbitListener` still require the service's right vhost and credentials.

~~~yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:shop-security-lab}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
~~~

In the Orders deployment, secrets inject `RABBITMQ_USERNAME=svc_orders_pub` and its corresponding password. In the Inventory deployment, use `svc_inventory_cons`; never reuse credentials.

**`spring.rabbitmq.dynamic=false`** disables Boot's default auto-configuration of `AmqpAdmin`. If code manually creates a `RabbitAdmin` or explicitly calls `queueDeclare`, it may still require `configure` and raise `ACCESS_REFUSED`. Provision topology only via a separately authorized workflow before starting runtime apps:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderEventPublisher {
    private final RabbitTemplate template;

    OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String orderId) {
        template.convertAndSend(
            "shop.orders.events.x", "order.created", orderId);
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {
    @RabbitListener(queues = "shop.inventory.orders.q")
    void onOrder(String orderId) {
        // Execute/commit synchronously before returning for Spring AUTO ACK.
        System.out.println("Received: " + orderId);
    }
}
~~~

If the listener container cannot find the queue because topology has not been provisioned yet, fix the deployment/binding workflow or vhost—do not open `configure=.*` for the consumer just to bypass startup errors.

### Operating Secrets and TLS

- Never commit passwords to Git, Docker images, logs, or metrics. Avoid connection URIs with usernames/passwords in stack traces.
- Use a secret manager or Kubernetes Secret protected by RBAC/encryption at rest and a rotation process.
- Use TLS for AMQP connections, verifying CA and hostname; consider mTLS/X.509 when supported by the backend. TLS protects **data in transit** and does not replace authorization.
- Restrict network access to AMQP and Management UI ports; do not expose `5672`/`15672` to the Internet without controls.
- Each application/environment has independent credentials and a clearly documented operational owner.

## 9. Topic Permissions: Restricting Routing Keys When Needed

The `configure/write/read` trio applies regexes to **exchange/queue names**, not routing keys. If a publisher has write permission on a **topic exchange**, depending on configuration it can publish many different routing keys. RabbitMQ supports **topic permissions** by user, vhost, exchange, and routing key regex for further restriction.

Example **specifically for a topic exchange** `shop.orders.topic.x` (different from the main lab's direct exchange):

~~~bash
# Resource write permission on shop.orders.topic.x must be granted first.
# Next, allow publishing only order.created on this topic exchange:
rabbitmqctl set_topic_permissions -p shop-security-lab \
  svc_orders_pub shop.orders.topic.x \
  '^order\.created$' '^$'

rabbitmqctl list_user_topic_permissions svc_orders_pub
~~~

The last two regexes control topic **write** and topic **read**, respectively. With AMQP 0-9-1, a publisher undergoes both the resource write check on the exchange and the topic key check. Topic read permission can be checked when creating a binding to a topic exchange; normal AMQP 0-9-1 consumers still consume from queues based on resource read.

In the default authorization backend, if **no topic permissions are declared**, routing keys are generally allowed once resource permissions are satisfied. Do not assume that granting `write` on an exchange automatically blocks other routing keys.

| Expression Type | Example | Meaning |
| --- | --- | --- |
| Resource permission | `^shop\.orders\.topic\.x$` | Regex on **exchange name** |
| Topic permission | `^order\.created$` | Regex on **routing key** |
| Topic exchange binding | `order.*` | AMQP pattern: `*` matches one word, `#` matches zero or more words |

**Do not confuse regexes with binding wildcards**: `order.*` in an AMQP routing pattern means something different from `order.*` in a regular expression.

## 10. Administrative User Tags Differ from Resource Permissions

RabbitMQ uses user tags such as `management`, `monitoring`, `policymaker`, and `administrator` to control access/capabilities through the Management UI/HTTP API when the management plugin is enabled.

- Runtime publishers/consumers do not need `administrator` just to connect over AMQP.
- A user without tags can still send/receive over AMQP if given appropriate vhost/resource permissions.
- A user with a management tag **does not automatically gain all resource permissions in every vhost**; the two permission layers must be checked separately.
- Monitoring accounts should receive only the tags/permissions needed for observability, never shared with business-write accounts.

~~~bash
rabbitmqctl list_users

# Clear tags from a service account if granted by mistake.
rabbitmqctl set_user_tags svc_orders_pub

# NOT needed for a runtime publisher:
# rabbitmqctl set_user_tags svc_orders_pub administrator
~~~

`set_user_tags` **replaces the entire set of tags** on a user rather than adding one tag to the old set. For administrative accounts in active use, assess impact before modifying.

## 11. Positive and Negative Permission Testing

**A proper ACL is not just valid operations working; out-of-scope operations must also be denied.**

| Case | Account | Operation | Result |
| --- | --- | --- | --- |
| A1 | `svc_orders_pub` | Publish `shop.orders.events.x` | **Allow** |
| A2 | `svc_orders_pub` | Publish `shop.payments.events.x` | **Deny**, missing write |
| A3 | `svc_orders_pub` | Declare `shop.orders.events.x` | **Deny**, missing configure |
| A4 | `svc_orders_pub` | Consume `shop.inventory.orders.q` | **Deny**, missing read |
| B1 | `svc_inventory_cons` | Consume `shop.inventory.orders.q` | **Allow** |
| B2 | `svc_inventory_cons` | Publish `shop.orders.events.x` | **Deny**, missing write |
| B3 | `svc_inventory_cons` | Declare/delete `shop.inventory.orders.q` | **Deny**, missing configure |
| C1 | `svc_shop_topology` | Declare exchange/queue and bind | **Allow** |
| C2 | `svc_shop_topology` | Declare `shop.payments.secret.q` | **Deny**, outside regex |
| V1 | Lab user | Open unauthorized vhost `shop-prod` | **Connection denied** |

### Negative Tests Should Use Dedicated Channels/Connections

When an operation lacks permission, RabbitMQ typically returns `ACCESS_REFUSED` (reply code **403**) and **closes the channel**; do not keep using that channel to run further assertions.

JUnit 5 example demonstrating a negative case against a **test broker**:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class RabbitPermissionsIT {
    static ConnectionFactory factory(
            String user, String password) {
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("localhost"); // Replace with Testcontainers host in CI.
        f.setVirtualHost("shop-security-lab");
        f.setUsername(user);
        f.setPassword(password);
        return f;
    }

    @Test
    void publisherCannotDeclareExchange() throws Exception {
        try (Connection connection = factory(
                 "svc_orders_pub",
                 System.getenv("RMQ_ORDERS_PASSWORD")).newConnection();
             Channel channel = connection.createChannel()) {

            assertThrows(Exception.class, () ->
                channel.exchangeDeclare(
                    "shop.orders.events.x", "direct", true));
            // After ACCESS_REFUSED the channel may already be closed.
            // Do not reuse this channel for positive publish tests.
        }
    }
}
~~~

The test above only proves an exception occurred. A rigorous integration test should inspect the **shutdown reason and reply code 403** in the exception/broker logs to rule out failures caused by a wrong password or a down broker. With `basicPublish`, the send call can return before the broker reports the permission error; monitor **channel shutdown/confirm** with a bounded timeout rather than concluding from the method not throwing immediately.

### Caching Note When Changing Permissions

RabbitMQ may cache authorization results per connection/channel. Consequently, changing `set_permissions` while an application is connected **does not guarantee all operations on old connections obey the new policy immediately**. When verifying after a permission change, open a new connection and check broker logs; for emergency revocation, follow the procedure to close connections or delete the account appropriately.

## 12. Secret Lifecycle Management, Rotation, and Revocation

### Provisioning

Recommended workflow:

1. Record the owner, environment, vhost, resource list, and required operations.
2. Create a dedicated account and strong password via a secret manager; never pass passwords in tickets/chat/logs.
3. Provision topology using the appropriate deployment identity.
4. Grant the exact three regexes, plus topic permissions if business rules require them.
5. Run positive/negative tests, then deploy the runtime service.
6. Document the rotation schedule, owner, contact, and revocation policy.

### Rotation

With the internal backend, passwords can be updated via protected CLI/API:

~~~text
# rabbitmqctl syntax; NEW_PASSWORD is a required argument.
# Never paste real secrets into a terminal that records shell history/logs.
rabbitmqctl change_password USERNAME NEW_PASSWORD
~~~

**Changing a password does not necessarily close open connections.** Already-authenticated applications may continue on old sessions. Coordinate the new secret, reconnect/restart workloads, or use `rabbitmqctl close_all_user_connections` when forcing reconnects is needed.

A zero/low-downtime approach is to **create a new account** `svc_orders_pub_v2` with the same **narrow permissions**, gradually roll pods/applications to the new account, verify traffic, and then **delete the old account**. Maintain a list of temporary accounts so cleanup is not forgotten.

### Revocation

~~~bash
# Remove user permissions on the lab vhost:
rabbitmqctl clear_permissions -p shop-security-lab svc_orders_pub

# Delete a user from the internal authentication backend:
rabbitmqctl delete_user svc_orders_pub
~~~

`clear_permissions` only removes permissions in one vhost and does not guarantee immediate termination of all active connections due to caching. With the internal backend, `delete_user` closes existing connections for that user and is a more effective revocation action when credentials are compromised. With LDAP/OAuth 2, disabling accounts/tokens must be done in the respective backend; RabbitMQ CLI does not manage external users the same way.

**Never run revocation commands on production users just for experimentation.** During a credential leak incident, follow incident response: record affected permissions/vhosts, revoke and close connections, rotate secrets, inspect broker logs, and check for messages that may have been read or published without authorization.

## 13. Common Troubleshooting

| Symptom | Suspected Cause | Resolution |
| --- | --- | --- |
| `access to vhost refused` | Valid user lacking vhost permission | `list_user_permissions`, check `virtual-host`, grant minimal permissions |
| `guest` remote login rejected | Default user restricted to loopback login | Create a service account; do not enable remote `guest` |
| Orders can publish, but startup fails declaring exchange | Account lacks `configure` while app still uses `RabbitAdmin` | Pre-provision exchange; runtime does not declare |
| Consumer receives no data despite queue `read` | Queue/binding missing or wrong routing key/vhost | Fix topology; do not grant full permissions to consumer |
| `queue.bind` denied | Missing queue `write` or exchange `read` | Grant those two exact permissions to the provisioner |
| User has `administrator` tag but AMQP operation fails | UI tags differ from resource permissions | Check permissions on vhost/resources |
| Topic exchange accepts unwanted routing keys | Topic permissions not configured | Add topic write regex per backend |
| New permissions not reflected on old connection | Connection/channel authorization cache | Reconnect and check broker logs |
| New password set, but old connection keeps running | Session already authenticated | Close user connections or switch to `v2` user and delete old user |
| Consumer with `read` can still purge queue | `queue.purge` is checked via `read` | Add application/process controls; no separate purge right exists in the trio |
| `basicPublish` throws no error, yet channel closes | Permission error returned asynchronously | Monitor channel shutdown and broker logs |
| `PRECONDITION_FAILED` on queue | Queue exists with different type/arguments | Fix topology migration; do not confuse with ACL error |
| Password appears in source/logs | Literal secret or leaked connection URI | Rotate, fix secret injection, audit exposure history |

### Distinguishing Authentication and Authorization Failures

- **Authentication failure:** invalid username/password, token, or certificate; the broker rejects the connection before running business logic.
- **Authorization failure:** valid identity lacking vhost access or resource permissions; the broker refuses opening the vhost or closes the channel upon receiving the operation.

Find the root cause using server logs (user, vhost, operation, resource); never raise all permissions to `.* .* .*`. Do not log passwords or message bodies containing sensitive data during investigation.

## 14. Hands-On Exercise

1. Create `shop-security-lab`, the three separate accounts, and the regex permissions from Section 4.
2. Run `ProvisionShopTopology` as `svc_shop_topology`, confirming the exchange, queue, and binding exist.
3. Run `OrdersPublisher` as `svc_orders_pub` and `InventoryConsumer` as `svc_inventory_cons`, verifying `ORD-1001` is sent and received.
4. Attempt to declare the exchange or consume the queue with the publisher user on **separate channels**; observe `ACCESS_REFUSED` and reply code 403.
5. Attempt to publish from the consumer user or declare another queue with the provisioner, confirming both are denied.
6. In Spring Boot, test runtime `spring.rabbitmq.dynamic=false` against the pre-provisioned topology, ensuring the listener needs no `configure`.
7. Inspect `list_user_permissions` for each user: only the approved vhost and regexes should appear.
8. On a **different** topic exchange topology, configure `set_topic_permissions` and test allowed/blocked routing keys.
9. Practice rotating to `svc_orders_pub_v2` in the lab environment and deleting the old user; confirm the old connection closes upon user deletion.
10. Write an account inventory table: owner, environment, vhost, resource permissions, topic permissions, next rotation date, and revocation method.

**Completion criteria:** select the right `configure/write/read` permissions per operation, assign dedicated accounts per application/environment, prevent runtime services from self-managing topology when unnecessary, test both **allow and deny** cases, and know how to protect, rotate, and revoke credentials.

## 15. References

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): users, vhosts, AMQP 0-9-1 permission table, topic permissions, tags, and credential rotation.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `add_user`, `set_permissions`, `list_user_permissions`, `set_topic_permissions`, `clear_permissions`, and `delete_user`.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): vhost boundaries, soft isolation, and considering separate clusters for hard isolation.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): user tags and administrative capabilities via UI/HTTP API.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): TLS and certificate verification on broker/client.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): accounts, network access restrictions, secret protection.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): managing users, permissions, and topic permissions via HTTP API.
- [RabbitMQ Java Client — API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `ConnectionFactory`, publishers, consumers, and acknowledgements.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, and topology declaration.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `RabbitTemplate`, `@RabbitListener`, properties.

> **Key Takeaway:** A service account needs only **the right vhost, the right resources, and the right operations**. Publishers typically need `write` on an exchange; consumers need `read` on a queue; provisioners need `configure` plus auxiliary permissions for bindings/DLX. Never grant `.* .* .*` or the `administrator` tag to mask startup errors: separate topology responsibility, use secrets/TLS, test blocked cases, and manage the credential lifecycle.
