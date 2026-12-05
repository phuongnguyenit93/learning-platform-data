# RabbitMQ Accounts and `configure`, `write`, `read` Permissions per Virtual Host

A system using **Spring AMQP** typically has two kinds of components: producers that send messages with `RabbitTemplate` and consumers that process messages with `@RabbitListener`. They connect to RabbitMQ to use exchanges, queues, and bindings. If all components use an administrative account with full privileges, a misconfiguration or leaked credential could allow an application to alter topology, read out-of-scope messages, or send messages to an unintended destination.

In the **Security** chapter of **SPRING_AMQP**, this lesson focuses on **RabbitMQ accounts and the three AMQP permissions `configure`, `write`, and `read` scoped to a virtual host (vhost)**. The goal is to design least-privilege permissions for producers, consumers, and topology-declaration processes; configure Spring Boot with the right credentials; recognize authorization errors; and verify protective boundaries when the application needs retries, dead-lettering, and system observability.

## 1. Three Distinct Questions: Authentication, Vhost Selection, and Authorization

RabbitMQ performs multiple checks before allowing an application to use a queue or exchange:

1. **Authentication — Who are you?** The client sends credentials according to the configured mechanism, such as username/password via AMQP SASL or another method supported by the broker.
2. **Vhost access — Are you allowed to open a connection to this vhost?** An AMQP connection is bound to a specific vhost; the user must be granted access to that vhost.
3. **Resource authorization — What can you do with which resources?** RabbitMQ checks `configure`, `write`, and `read` against the name of the exchange/queue being used.

```mermaid
flowchart TD
    A["Spring AMQP client"] --> B{"Authenticate user"}
    B -->|Invalid| X["Reject connection"]
    B -->|Valid| C{"Has permission on vhost?"}
    C -->|No| X
    C -->|Yes| D{"Resource operation"}
    D --> E["configure: declare / modify topology"]
    D --> F["write: publish and write operations"]
    D --> G["read: consume and read operations"]
    E --> H{"Matching permission regex?"}
    F --> H
    G --> H
    H -->|Yes| I["Operation succeeds"]
    H -->|No| J["ACCESS_REFUSED or permission error"]
```

**A vhost is not a user.** A user can be granted permissions on multiple vhosts; multiple users can share a vhost. A user's permissions on vhost `sales` do not automatically apply to vhost `billing`, even if both have a queue named `orders.work`.

For example:

```text
RabbitMQ broker
├── vhost /sales
│   ├── exchange orders.events
│   └── queue    orders.work
└── vhost /billing
    ├── exchange orders.events
    └── queue    orders.work

app_sales is only granted permissions on /sales
app_billing is only granted permissions on /billing
```

Having the same queue name does **not** make them the same queue. A producer cannot send from one vhost to another by adding `tenantId` to a header or changing the routing key; transferring data across vhosts requires a separately designed and authorized bridging mechanism.

## 2. Exact Meaning of `configure`, `write`, and `read`

RabbitMQ uses three **regular expression** permission patterns to control resource names within a vhost.

| Permission | Typical operations | Matched resource | Example use case |
|---|---|---|---|
| `configure` | Declare/delete queues or exchanges, alter certain topology attributes | Queue/exchange name | `RabbitAdmin` creating `orders.work` |
| `write` | Publish via `basic.publish`, and certain binding-related operations | Exchange name or operation-specific resource | `RabbitTemplate` sending to `orders.events` |
| `read` | `basic.consume`, `basic.get`, and certain binding-related operations | Queue name or operation-specific resource | `@RabbitListener` reading `orders.work` |

Operations such as **declaring a binding** may require checking multiple permissions on the involved resources, not just `configure` on the queue. Therefore, the user creating the topology must be granted **sufficient permissions for each actual operation**; a user that only sends/receives messages does not necessarily need permission to declare bindings.

### 2.1. `configure` Is Not Permission to "Send"

A pure producer may only need `write` on an existing exchange. Granting `configure` as well means expanding the ability to manipulate topology; it is not a prerequisite for publishing to a pre-declared exchange.

Conversely, an application using `RabbitAdmin` to auto-create queues/exchanges/bindings may be rejected if it only has `write`/`read`. In that case, the issue is not that the listener cannot receive payloads, but that **the runtime is attempting to perform a topology administration operation**.

### 2.2. `write` Applies to the Exchange, Not `tenantId` in the Body

A producer granted `write` on `orders.events` can publish to that exchange subject to the exchange's routing rules and any additional permission mechanisms configured. Standard `write` permission **does not mean** RabbitMQ will inspect JSON and only accept messages with a valid `tenantId`.

If authorization by routing key on a **topic exchange** is needed, RabbitMQ also provides a specialized *topic permissions* mechanism where supported. That permission is an additional check layer; it does not replace exchange/vhost-level resource permissions and does not apply by default to all exchange types.

### 2.3. `read` Does Not Allow Reading Every Queue in the Same Vhost

A consumer needs `read` on the queue it wants to subscribe to. When using a regular expression restricted strictly to `orders.work`, the consumer does not automatically have permission to read `payments.work`.

**Note:** Permissions apply to **resource names** and operation types. RabbitMQ does not automatically know which two queues "belong to the same customer" if the application uses a user granted `.*` across the entire vhost.

## 3. How to Read and Design Permission Regexes

RabbitMQ typically accepts three regexes in the order **configure, write, read**. Using the anchors `^` and `$` helps restrict the exact names to grant.

Suppose vhost `/sales` has:

```text
Exchange: orders.events
Queue:    orders.work
Routing:  created
```

| Regex | Meaning |
|---|---|
| `^orders\.events$` | Matches only the name `orders.events` |
| `^orders\.work$` | Matches only the name `orders.work` |
| `^orders\..*$` | Matches any name starting with `orders.`; **much broader** |
| `.*` | Matches any name; should only be used when broad access is truly intended |
| `^$` | Typically used to grant no permissions on normally named resources; watch out for special resources such as the default exchange |

In regex, a dot `.` by itself matches **any single character**, not necessarily a literal dot in a resource name. Thus `^orders.events$` could match unintended names; to represent a literal dot, use `\.`.

For example, `^orders\..*$` is used for all exchanges/queues starting with `orders.`, whereas `^orders\.events$` grants permission to exactly **one exchange**. When designing least privilege, prefer exact names over broad prefixes if the resource list is stable.

**Do not treat `^$` as a flawless "deny all" mechanism for every special resource.** RabbitMQ's default exchange has a special protocol name and specific permission-checking rules that must be tested. If the application uses the default exchange or server-generated queue names, verify the exact broker version and behavior before concluding that a regex blocks every access path.

## 4. Three Typical Identities: Publisher, Consumer, and Topology Administrator

An easily auditable policy separates the role of each component:

| Identity | `configure` | `write` | `read` | Responsibility |
|---|---|---|---|---|
| `orders_publisher` | None on normal resources | `orders.events` | None | Send order events |
| `orders_consumer` | None | None | `orders.work` | Read and process messages |
| `orders_provisioner` | Allowed declarable resources | Permissions needed for binding | Permissions needed for binding | Create exchanges, queues, bindings |

The rows above represent **separation of permissions by responsibility**, not the single mandatory permission list for every application. For example:

- A listener that both receives messages and **sends replies** or emits a new event may additionally need `write` permission on the reply/event exchange.
- A service using `RabbitTemplate.convertSendAndReceive()` may need permissions to receive replies, depending on the reply queue mechanism, direct reply-to, and how the client operates.
- A system handling errors with a **dead-letter exchange** needs topology/permissions suited to the broker mechanism and manual republishing flow. Do not assume the runtime always needs `write` permission on the DLX just because the queue uses dead-lettering.
- A listener calling `RabbitAdmin` on startup will need declaration permissions, or declaration responsibility must be moved to a provisioning process.

### Why Separate the Provisioner from Runtime?

When exchanges, queues, and bindings are already managed via IaC or deployment pipelines, producers and consumers rarely need permission to alter topology. If a runtime account is compromised, lacking `configure` limits an attacker's ability to delete or modify resources that only the provisioner is allowed to declare.

Separating accounts also aids auditing: creating a queue belongs to provisioning, not to a consumer processing messages.

## 5. Hands-On Permission Assignment with `rabbitmqctl`

The commands below assume they are executed in an appropriate RabbitMQ administration environment with rights to manage users/vhosts. **Do not run them with regular application credentials.** In real environments, use automation/IaC, administrative access controls, and a secret manager.

### 5.1. Creating a Vhost and Preparing Users

```bash
# Create a vhost for the sales system.
rabbitmqctl add_vhost /sales

# Assume three accounts have already been provisioned through the organization's
# secure identity and password management process:
#   orders_publisher, orders_consumer, orders_provisioner
#
# Do not put real passwords into committed scripts or command history.
```

You can create users, rotate passwords, and revoke users using the appropriate RabbitMQ tools, but you should use a secret-provisioning mechanism that does not expose passwords in command history or process lists. Creating a user **does not automatically grant full permissions on all vhosts**.

### 5.2. Granting Separate Permissions to Publisher and Consumer

```bash
# Configure / Write / Read, in exact order.
# Publisher only has write on the orders.events exchange.
rabbitmqctl set_permissions -p /sales orders_publisher \
  '^$' '^orders\.events$' '^$'

# Consumer only has read from the orders.work queue.
rabbitmqctl set_permissions -p /sales orders_consumer \
  '^$' '^$' '^orders\.work$'

# Provisioner is allowed to manage the two example resource names.
# Accompanying write/read permissions support binding declaration operations.
rabbitmqctl set_permissions -p /sales orders_provisioner \
  '^orders\.(events|work)$' \
  '^orders\.(events|work)$' \
  '^orders\.(events|work)$'
```

In the example, the vhost is written as `/sales`; this is the literal vhost name, not a file path. When using the default vhost `/`, you must pass `-p /` verbatim on the CLI or escape/URL-encode appropriately in context if accessing the Management HTTP API.

**Verify immediately after granting:**

```bash
rabbitmqctl list_vhosts
rabbitmqctl list_permissions -p /sales
rabbitmqctl list_user_permissions orders_publisher
rabbitmqctl list_user_permissions orders_consumer
rabbitmqctl list_user_permissions orders_provisioner
```

At this point, accounts cannot yet use an exchange/queue that **does not exist** if their permissions do not allow declaring it themselves. Provisioning must create `orders.events`, `orders.work`, and the `created` binding in `/sales` before the runtime services start.

### 5.3. Revoking Permissions

```bash
# Revoke the publisher's AMQP permissions for vhost /sales.
rabbitmqctl clear_permissions -p /sales orders_publisher

# Least-privilege permissions can be re-granted once the root cause is resolved.
rabbitmqctl set_permissions -p /sales orders_publisher \
  '^$' '^orders\.events$' '^$'
```

Revoking permissions does not necessarily immediately handle all already-open connections/channels and in-flight messages in the way the application expects. When invalidating compromised credentials, you need a procedure to close/inspect existing connections, rotate secrets, verify new connections are rejected, and audit the impact.

## 6. Which Permissions Are Checked for Each AMQP Operation?

Let us look at the lifecycle of a message from producer to consumer:

```mermaid
sequenceDiagram
    participant D as Topology provisioner
    participant R as RabbitMQ /sales
    participant P as RabbitTemplate publisher
    participant C as @RabbitListener consumer
    D->>R: Declare exchange / queue / binding
    Note over D,R: Requires appropriate declaration permissions
    P->>R: basic.publish to orders.events
    Note over P,R: Requires write on exchange
    R->>R: Route via binding created
    C->>R: basic.consume queue orders.work
    Note over C,R: Requires read on queue
    R-->>C: Deliver message
    C->>R: basic.ack after successful processing
```

The `basic.ack` operation acknowledges delivery; it **does not grant `read` permission** on another queue. With `@RabbitListener` running in `AUTO` acknowledge mode, the container acknowledges based on the method outcome; if an exception is thrown, the retry/requeue/dead-letter configuration determines what happens next. Do not confuse the `read` ACL with `basic.ack`: they are two different concepts.

### Difference Between `ACCESS_REFUSED` and `NOT_FOUND`

- **`ACCESS_REFUSED`:** the user is authenticated but lacks sufficient permissions for the resource/operation, or is restricted from the vhost.
- **`NOT_FOUND`:** the exchange/queue does not exist in the connected vhost, even though the resource might exist in another vhost.
- **`PRECONDITION_FAILED`:** declaring a resource with the same name but different properties from the existing resource, such as differing durability or queue arguments. This is not necessarily a permission error.
- **Authentication/TLS error:** the connection is rejected before reaching the resource authorization step.

Therefore, encountering a queue-not-found error does not mean you should grant `.*` to the user. First inspect the **host, vhost, queue/exchange name, permissions, and topology**.

## 7. Integrating into Spring Boot with Least-Privilege Credentials

The example uses **Spring Boot 3.x, Java 17+, and Spring AMQP**. The producer and consumer are implemented in the same demo application but use **two separate accounts**. In production, these two components typically live in separate services, each receiving only the credentials it needs.

### 7.1. Dependencies and Configuration

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

Example `application.yml`:

```yaml
app:
  amqp:
    host: localhost
    port: 5672
    virtual-host: /sales
    publisher:
      username: orders_publisher
      password: ${AMQP_ORDERS_PUBLISHER_PASSWORD}
    consumer:
      username: orders_consumer
      password: ${AMQP_ORDERS_CONSUMER_PASSWORD}
```

Both environment variables must be supplied by an appropriate secret management mechanism. The example uses a local broker for ease of learning; real environments require TLS, server certificate verification, timeout configuration, credential rotation, and network access policies.

**Prerequisites before running:** vhost `/sales` already exists; the `direct` exchange `orders.events`, queue `orders.work`, and binding with routing key `created` have been declared by the provisioner. Do not expect a runtime with restricted permissions to both auto-create topology and have every declaration succeed.

### 7.2. Creating Two Connection Factories and One Sending Template

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RestrictedAmqpConnections {

    @Bean("ordersPublisherConnectionFactory")
    public CachingConnectionFactory ordersPublisherConnectionFactory(
            @Value("${app.amqp.host}") String host,
            @Value("${app.amqp.port}") int port,
            @Value("${app.amqp.virtual-host}") String vhost,
            @Value("${app.amqp.publisher.username}") String username,
            @Value("${app.amqp.publisher.password}") String password) {
        return create(host, port, vhost, username, password);
    }

    @Bean("ordersConsumerConnectionFactory")
    public CachingConnectionFactory ordersConsumerConnectionFactory(
            @Value("${app.amqp.host}") String host,
            @Value("${app.amqp.port}") int port,
            @Value("${app.amqp.virtual-host}") String vhost,
            @Value("${app.amqp.consumer.username}") String username,
            @Value("${app.amqp.consumer.password}") String password) {
        return create(host, port, vhost, username, password);
    }

    private static CachingConnectionFactory create(
            String host, int port, String vhost,
            String username, String password) {
        CachingConnectionFactory factory =
                new CachingConnectionFactory(host, port);
        factory.setVirtualHost(vhost);
        factory.setUsername(username);
        factory.setPassword(password);
        return factory;
    }

    @Bean("ordersPublisherTemplate")
    public RabbitTemplate ordersPublisherTemplate(
            @Qualifier("ordersPublisherConnectionFactory")
                    ConnectionFactory connectionFactory) {
        return new RabbitTemplate(connectionFactory);
    }
}
```

Key point: `ordersPublisherTemplate` **only has a connection factory with publisher credentials**. You should not use a bean with administrative permissions for all `RabbitTemplate` instances just to avoid writing configuration.

If an application has multiple `ConnectionFactory` beans, Spring Boot may not automatically select a default bean. You must use `@Qualifier` at injection points and configure the listener factory explicitly. Do not add `@Primary` indiscriminately, because an injection missing a qualifier could silently pick up the wrong account or vhost.

### 7.3. Listener Factory with `read` Permission

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class RestrictedListenerConfiguration {

    @Bean("ordersConsumerFactory")
    public SimpleRabbitListenerContainerFactory ordersConsumerFactory(
            @Qualifier("ordersConsumerConnectionFactory")
                    ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Because the queue already exists and the listener uses `queues = "orders.work"`, the consuming runtime does not need to perform topology auto-creation. To uphold least privilege, avoid configuring `RabbitAdmin`/auto-declare to run with listener credentials if that account is not granted `configure`.

`setDefaultRequeueRejected(false)` is only an illustrative policy to prevent infinite requeue loops when processing fails: rejected messages are not requeued and can be dead-lettered if the queue has a valid DLX. Without a DLX, a DLQ does not appear automatically. You need to design retries, dead-lettering, and idempotency specifically for real business requirements.

### 7.4. Sending and Receiving Events

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.stereotype.Component;

@Service
public class OrderCreatedPublisher {
    private final RabbitTemplate template;

    public OrderCreatedPublisher(
            @Qualifier("ordersPublisherTemplate") RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId) {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is blank");
        }
        template.convertAndSend("orders.events", "created", eventId);
    }
}

@Component
public class OrderCreatedConsumer {

    @RabbitListener(
            queues = "orders.work",
            containerFactory = "ordersConsumerFactory")
    public void process(String eventId) {
        // In practice: handle idempotently and persist business state.
        System.out.println("Consumed event: " + eventId);
    }
}
```

The two `public` classes in the snippet should be placed in **two separate Java files** when implemented. With the default `SimpleMessageConverter` and a `String` payload, these methods are easy to test. When using DTO/JSON, the producer and consumer must agree on the message converter, content type, and schema version.

**Do not assume a successful send call means the broker/consumer has completed all steps.** `RabbitTemplate.convertAndSend()` returning is not equivalent to a publisher confirm or consumer ack. For higher publish reliability, enable publisher confirms, handle returned messages when needed, and implement retries/outbox along with idempotency.

## 8. When `RabbitAdmin` Needs `configure` Permission

In Spring AMQP, `RabbitAdmin` can automatically declare `Exchange`, `Queue`, and `Binding` beans when an appropriate connection is established. This is convenient for learning environments, but may not suit a runtime using least-privilege permissions.

Example topology declaration:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {

    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange("orders.events");
    }

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable("orders.work").build();
    }

    @Bean
    public Binding ordersBinding() {
        return BindingBuilder.bind(ordersQueue())
                .to(ordersExchange()).with("created");
    }
}
```

**This topology snippet is an alternative deployment option** compared to the "pre-provisioned" assumption in Section 7. If you include these beans in an application with multiple connection factories/admins, you must control **which admin is allowed to declare** them. Do not include them in a least-privilege runtime demo project without verifying a `RabbitAdmin` with suitable permissions bound to the right vhost.

Two common strategies:

1. **Separated provisioning:** an administrative pipeline creates the topology beforehand; the runtime only uses `RabbitTemplate` and `@RabbitListener` with `write` or `read` permissions. This is usually the better choice for production.
2. **Application self-declaration:** use an account with `configure` permission (and permissions required for bindings); control via `RabbitAdmin` bound to the appropriate `ConnectionFactory` and restrict the resources declared. Avoid giving this account to every consumer/producer unless necessary.

If configuring multiple `RabbitAdmin` instances for multiple vhosts, you can use `setExplicitDeclarationsOnly(true)` along with `setAdminsThatShouldDeclare(...)` on each resource to prevent cross-declaration by admins. The level of control should be tested against a real broker because the same exchange/queue name can exist in multiple vhosts.

## 9. User Tags and Management UI Do Not Replace AMQP Permissions

RabbitMQ also has **user tags**, such as roles related to the Management UI/API like `management`, `monitoring`, or `administrator` (depending on version, plugins, and authentication backend). They differ from the three AMQP permissions:

| Mechanism | Purpose |
|---|---|
| `configure`, `write`, `read` per vhost | Restrict operations on AMQP resources |
| User tags for the Management plugin | Define scope of access to management/monitoring features |
| Authentication backend | Verify user identity when connecting |
| TLS/network policy | Protect the transport and restrict where connections can originate |
| Application-level tenant checks | Verify authorization for the business object in the payload |

Do not grant `administrator` simply because an application needs to publish messages. Similarly, do not assume having the `management` tag grants permission to read every queue over AMQP; resource permissions still must be evaluated per vhost and resource.

**Administrative accounts, provisioning accounts, and runtime accounts should be managed separately**, with independent auditing and credential lifecycles.

## 10. A Case to Watch Out For: Topic Exchanges and Routing Keys

With a topic exchange, a key like `tenant.alpha.order.created` may carry authorization semantics. However, standard `write` permission on the `orders.topic` exchange only checks the **exchange name**; it does not automatically restrict every routing key that can be sent.

RabbitMQ supports **topic permissions** to additionally control routing keys on topic exchanges, if the backend and version in use apply this mechanism:

```bash
# Illustration: publisher is only allowed to publish topic keys matching tenant.alpha.*
# Resource write permission on orders.topic must still be checked separately.
rabbitmqctl set_topic_permissions -p /sales \
  orders_publisher orders.topic \
  '^tenant\.alpha\..*$' '^$'
```

The trailing regexes belong to **write/read topic permissions**, not the configure/write/read order of `set_permissions`. This command does not grant permission to create exchanges and does not replace basic user permissions. It should only be applied after testing compatibility with the topic topology and how routing keys are enforced on the current RabbitMQ setup.

If the goal is strict customer isolation, **separate vhosts + separate users** are still usually clearer than relying solely on routing keys, especially when a service is allowed to publish multiple message formats.

## 11. Protecting Credentials and Transport

Resource permissions lose much of their value if credentials are leaked. Several important operational rules:

- **Do not use the default `guest` user in production.** RabbitMQ's default configuration restricts `guest` to loopback connections; do not expand remote access for the default user as a substitute for proper account management.
- **Do not hardcode passwords** in Java source code, committed `application.yml` files, or debug examples. Use a secret manager, secure environment variables/volumes, and a rotation mechanism.
- **Encrypt connections with TLS** when traffic crosses untrusted networks; verify certificates and hostnames. TLS does not replace AMQP permissions.
- **Give each service or role its own credentials.** Avoid sharing one secret across multiple customers or environments.
- **Restrict network access** to the AMQP port and Management API; do not expose the management console to the Internet without a specific protection design.
- **Rotate credentials on a schedule:** create/test new accounts, update secrets and deploy, monitor reconnects, then revoke old accounts.
- **Audit permission changes:** know who ran `set_permissions`, who manages topology, and when a user was granted new permissions or disabled.

If an application runs multiple replicas, rotating credentials can cause connection churn. Test connection reload/restart procedures, in-flight processing time, and RabbitMQ's redelivery behavior for unacknowledged messages.

## 12. How Authorization Relates to Reliable Asynchronous Processing

A least-privilege policy must go hand in hand with delivery reliability requirements.

| Stage | Related permission or configuration | Risk if missing |
|---|---|---|
| Producer sends to `orders.events` | `write` on exchange | Publish is rejected |
| Topology created before running | Provisioner's `configure` and binding permissions | Queue/exchange does not exist or declare is rejected |
| Consumer receives from `orders.work` | `read` on queue | Cannot register consumer |
| Publisher confirm | Broker confirms publish per enabled mechanism | Uncertain publish outcome after network failures |
| Mandatory/returns | Check messages not routed to any queue | Publish is confirmed but no consumer queue receives it |
| Consumer ack/retry | Listener container policy | Unfinished message acked prematurely or requeued infinitely |
| DLX/DLQ | Topology and permissions matching the concrete path | Failed messages are not routed/observed as intended |
| Idempotency | Event keys, inbox/DB constraints | Redelivery or retry causes duplicate side effects |

A noteworthy scenario: a producer has `write` on the right exchange but uses the wrong routing key. The broker may **accept the publish** even with no matching binding; valid permissions **do not guarantee a message is routed to the intended queue**. You must verify exchanges, bindings, publisher confirms, and returns as required.

Similarly, a consumer with valid `read` permission that receives a message and fails during processing still needs bounded retries, dead-lettering, and idempotent handling. ACLs do not turn a consumer into "exactly-once".

## 13. Testing Real Permissions with RabbitMQ

Unit tests can prove the application selects the right `ConnectionFactory` and `@Qualifier` beans. However, to know whether the broker truly denies unauthorized access, you need integration tests against RabbitMQ using restricted accounts like production.

| Scenario | Expected result |
|---|---|
| `orders_publisher` publishes to `orders.events` | Allowed if the exchange exists in `/sales` |
| `orders_publisher` calls `basic.consume` on `orders.work` | Denied due to missing `read` |
| `orders_consumer` reads `orders.work` | Allowed; can ack delivery after processing |
| `orders_consumer` publishes to `orders.events` | Denied due to missing `write` |
| Runtime user attempts to declare a new queue | Denied without appropriate `configure` |
| `orders_provisioner` declares valid exchange, queue, and binding | Succeeds when all required permissions are present |
| User with permissions only on `/sales` tries to open `/billing` | Denied at the vhost boundary |
| Granting overly broad regex `orders.*` | Test detects unintended names also match |
| Rotating credentials while listener is running | Appropriate warning/reconnect without losing track of unacked messages |
| Message carries `tenantId` of another customer | Consumer/DB authorization rejects out-of-tenant operation |
| Publishing to right exchange with wrong routing key | Unroutable detected when proper returns configuration is enabled |
| Listener throws an exception | Retry/requeue/DLQ behavior works properly, independent of `read` ACL |

When investigating an `ACCESS_REFUSED` error, record at least: username (never log passwords), broker endpoint, vhost, exchange/queue name, operation being performed, and error code. Combine `rabbitmqctl list_user_permissions` with the actual Spring AMQP configuration to find discrepancies.

### Troubleshooting Workflow for Authorization Errors

1. **Verify connection:** are host, port, TLS, vhost, username, and deployed secret all correct?
2. **Verify resource:** does the exchange/queue exist in the right vhost? Is there a typo or wrong name?
3. **Identify operation:** is the app publishing, consuming, or trying to declare topology?
4. **Check regex:** does the assigned `configure`, `write`, or `read` permission match the **actual resource name**?
5. **Check `RabbitAdmin`:** is an auto-declare bean accidentally using restricted runtime credentials?
6. **Fix with least privilege:** grant only the needed resource, do not "hotfix" with `.*` across all vhosts.
7. **Re-test both positive and negative cases:** valid actions must succeed, and out-of-scope actions must still be denied.

## 14. Choosing a Permission Model

| Context | Recommendation | Trade-off |
|---|---|---|
| Small single app, single vhost | Dedicated runtime user, exact resource regexes | Simple, but auto-declare must be controlled |
| Producer and consumer deployed independently | Separate publisher/consumer users | Extra secret management, but limits blast radius on credential leak |
| Topology managed by IaC | Dedicated provisioner with `configure`; runtime only `read`/`write` | Requires deploying topology before services |
| Multi-tenant | Dedicated vhost/user per tenant or verified group | Shares broker resources; requires vhost lifecycle management |
| Tenants with strict SLO or isolation requirements | Dedicated broker/cluster, separate accounts and policies | Higher operational cost, stronger fault isolation |
| Topic exchange with multiple routing key groups | Consider additional topic permissions | Harder to operate if routing keys/schemas change frequently |

### Self-Check Questions

1. How does `configure` differ from `write` and `read` across the operations of `RabbitAdmin`, `RabbitTemplate`, and `@RabbitListener`?
2. Why is creating a RabbitMQ user not enough for that user to access a queue in a vhost?
3. Why is `^orders\.events$` safer than `.*` when only allowing publishing to a single exchange?
4. Does a consumer that only has `read` necessarily need `configure`? When does the answer change?
5. Are two queues with the same name in two vhosts the same queue? Can credentials for one vhost read from the other?
6. Does `write` permission on a topic exchange automatically block routing keys belonging to other tenants?
7. Why are publisher confirms, consumer acknowledgements, and idempotency still necessary even when AMQP permissions are properly configured?

**Key takeaway:** **The user defines identity, the vhost defines the connection scope, and `configure`/`write`/`read` define permitted operations on resources.** In Spring AMQP, give `RabbitTemplate` least-privilege publish permissions, give `@RabbitListener` least-privilege consume permissions, and let a provisioning process manage topology whenever possible. Test both *allowed* and *must-be-denied* permissions, protect secrets/TLS, and maintain publisher confirms, acks, retries, dead-lettering, and idempotency to build an asynchronous system that is both secure and reliable.
