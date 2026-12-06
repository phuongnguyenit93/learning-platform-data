# `configure`, `write`, and `read` Permissions Using Resource Name Regexes

A Java or Spring Boot application can connect to RabbitMQ with a valid account and still receive an `ACCESS_REFUSED` error when declaring a queue, publishing a message, creating a binding, or consuming messages. The reason is that **successful account authentication does not mean the account holds every permission on exchanges and queues**. RabbitMQ evaluates permissions by **virtual host (vhost)**, **operation type**, and **resource name**.

In AMQP 0-9-1, the foundational resource authorization mechanism uses three regular expressions: **`configure`, `write`, and `read`**. An event-publishing account might only be permitted to `write` to one exchange; a consumer only to `read` from one queue; while a topology-deployment account requires different permissions to declare exchanges, queues, bindings, and dead-letter exchanges. Granting `.*` across all three permissions to every service makes it difficult to contain blast radius when an application malfunctions or credentials leak.

This lesson belongs to the **Security** chapter of the RabbitMQ module. We will build an accurate map between AMQP commands and permissions, design **least-privilege** regexes, practice granting permissions via `rabbitmqctl`, test denied cases in Java/Spring AMQP, and analyze special cases such as `queue.bind`, DLX, alternate exchanges, the default exchange, passive declarations, and topic authorization. Examples connect directly to exchanges, queues, bindings, routing, consumer acknowledgements, retries, DLQs, and real-world application operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **authentication**, **vhost access**, **resource permissions**, and **management UI tags**.
2. Explain that `configure/write/read` regexes match **exchange or queue names**, not routing keys or message bodies.
3. Map the exact permissions required for `exchange.declare`, `queue.declare`, `queue.bind`, `exchange.bind`, `basic.publish`, `basic.consume`, `basic.get`, and `queue.purge`.
4. Use `^$` to grant no permissions, `^...$` to lock down exact names, and `[.]` to match literal dots, avoiding overly broad regexes.
5. Create dedicated accounts for **publisher**, **consumer**, and **topology provisioner** with just-enough permissions inside a vhost.
6. Understand the extra permissions checked when declaring a queue with a **dead-letter exchange (DLX)**, declaring an exchange with an **alternate exchange (AE)**, or operating against the default exchange `amq.default`.
7. Distinguish resource permissions from **topic permissions** that restrict routing keys on topic exchanges.
8. Troubleshoot `ACCESS_REFUSED` via username, vhost, AMQP command, regex, and connection state; verify using both **allow** and **deny** tests.

## 2. Three Control Layers When a Client Connects to RabbitMQ

```mermaid
flowchart TD
    C["Spring Boot / Java Client"] --> N["TCP or TLS connection"]
    N --> A{"Authentication: user/password, JWT, or x.509"}
    A -->|Invalid| R1["Connection rejected"]
    A -->|Valid| V{"User permitted on target vhost?"}
    V -->|No| R2["ACCESS_REFUSED when opening vhost"]
    V -->|Yes| P["Send AMQP command in vhost"]
    P --> O{"Resource name matches required permission regex?"}
    O -->|No| R3["403 ACCESS_REFUSED, typically closes channel"]
    O -->|Yes| S["Command passes ACL check"]
    S --> X["Broker also checks existence/properties/quota ..."]
```

**Authentication** answers "who are you?" **Authorization** answers "what are you allowed to do?" RabbitMQ enforces permission checks in two tiers:

- **Vhost tier:** A newly created user must be granted permissions in **at least the vhost it intends to connect to**. A user with an existing account and valid password still cannot open a connection to `orders-dev` if it lacks permissions on that vhost.
- **Resource tier:** Once inside the vhost, commands accessing exchanges and queues must satisfy the permission regexes. For example, publishing requires `write` on the **exchange**, not on the receiving queue.

Do not confuse **TLS/mTLS** with ACLs. TLS protects the transport channel and can authenticate peers; even a client with a trusted certificate must still satisfy RabbitMQ's configured authentication and authorization mechanisms. When using SASL EXTERNAL to derive the username from a client certificate, the mapped user still undergoes vhost and resource permission checks.

### Virtual Hosts Are Logical Boundaries

```text
RabbitMQ Cluster
├── vhost orders-dev
│   ├── exchange orders.events
│   ├── queue orders.created.q
│   └── permissions user=orders_publisher, orders_consumer ...
└── vhost orders-prod
    ├── exchange orders.events
    ├── queue orders.created.q
    └── completely independent permissions
```

Two exchanges with the same name in two vhosts are **two distinct resources**. Granting `write` on `orders.events` in `orders-dev` does **not** grant the same permission in `orders-prod`. Vhosts provide **logical** isolation, not full isolation of cluster CPU, RAM, or disk.

**User tags** such as `management`, `monitoring`, `policymaker`, and `administrator` govern Management UI/API capabilities. The `administrator` tag **does not automatically replace** `configure/write/read` permissions on resources in a vhost. Conversely, a user with AMQP consume permission does not necessarily have permission to log into the UI.

## 3. The ACL Model Is a Regex Trio Matched Against Resource Names

Conceptually, a permission entry looks like:

```text
user + vhost
  ├── configure = "<regex for resource name>"
  ├── write     = "<regex for resource name>"
  └── read      = "<regex for resource name>"
```

Example:

```bash
rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'
```

The three parameters after the username **are always in this order**:

1. `configure` = `^$`: prevents the user from declaring/deleting normally named resources.
2. `write` = `^orders[.]events$`: allows publishing only to the exchange **literally named** `orders.events`.
3. `read` = `^$`: prevents consuming from normally named queues.

RabbitMQ evaluates the **resource name** against the regex corresponding to the operation. It does **not** compare this regex against routing keys, message bodies, `type` headers, or Java class names.

### Why `^...$` and `[.]` Matter

| Regex | Example Match | Common Pitfall |
|---|---|---|
| `^orders[.]events$` | Only `orders.events` | Safe when targeting a single exact exchange |
| `^orders[.]` | Any name starting with `orders.` | Appropriate only if intentionally granting the entire namespace |
| `^orders[.](created\|cancelled)[.]q$` | `orders.created.q`, `orders.cancelled.q` | Allows a specific list of queues |
| `^orders.*` | `orders.events`, `orders_private`, `ordersX` | `.` is a wildcard, making the pattern broader than expected |
| `.*` | Any resource name | Effectively full access for that operation type in **that vhost** |
| `^$` or `''` | Matches no normal resource name | Represents granting **no** permissions in that category |
| `^amq[.]gen.*$` | Broker-generated queue names, e.g., `amq.gen-...` | Use only if the application genuinely requires server-named queues |
| `^amq[.]default$` | Default exchange ACL check name | Do not grant by default just because the exchange exists |

**Never use an unescaped dot to stand for a literal dot in a name.** In regex, `orders.events` has a `.` meaning "any single character," so it also matches `ordersXevents`. Use `orders[.]events` or `orders\\.events` when escaped appropriately for the context.

**Do not omit `^` and `$` anchors when an exact name match is required.** If intentionally granting prefix-based access, use an explicit prefix like `^orders[.]` and review every intended and unintended resource that could carry that prefix.

### Regexes Are Not Topic Binding Patterns

The three expressions below are **not equivalent**:

| Mechanism | Example | Evaluated Against |
|---|---|---|
| Resource permission regex | `^orders[.]events$` | Exchange or queue name |
| Topic exchange binding key | `orders.created.*`, `orders.#` | Dot-delimited routing keys |
| Topic permission regex | `^orders[.]created[.]v1$` | Routing key under topic authorization |

In **topic routing**, `*` and `#` have special semantics. In **ACL regexes**, `*` repeats the preceding token and `#` is just a literal character. Do not copy a binding pattern like `orders.#` into an ACL expecting it to restrict `orders.*` queues.

## 4. AMQP 0-9-1 Permission Table: Which Operation Checks What?

This is the core table per **RabbitMQ Access Control** for AMQP 0-9-1. Blank cells mean the standard operation does not require that permission category on the stated resource; certain options such as DLX/AE perform additional checks.

| AMQP Command | `configure` | `write` | `read` |
|---|---|---|---|
| `exchange.declare` | **Exchange being declared** | — | — |
| `exchange.delete` | **Exchange being deleted** | — | — |
| `queue.declare` | **Queue being declared** | — | — |
| `queue.delete` | **Queue being deleted** | — | — |
| `queue.bind` / `queue.unbind` | — | **Destination queue** | **Source exchange** |
| `exchange.bind` / `exchange.unbind` | — | **Destination exchange** | **Source exchange** |
| `basic.publish` | — | **Target exchange** | — |
| `basic.consume` / `basic.get` | — | — | **Queue being read** |
| `queue.purge` | — | — | **Queue being purged** |
| `queue.declare` with DLX | **Queue being declared** | **DLX exchange** | **Queue being declared** |
| `exchange.declare` with alternate exchange | **Exchange being declared** | **AE exchange** | **Exchange being declared** |

**A very common mistake:** `queue.bind("orders.created.q", "orders.events", "created")` requires:

```text
write permission  on destination QUEUE  = orders.created.q
read permission   on source EXCHANGE    = orders.events

NOT:
write exchange + read queue as in publish/consume.
```

Binding methods alter **the link between two resources**, so RabbitMQ checks permissions on **both resources**. Having `configure` on a queue is **not sufficient** to bind that queue to an exchange.

### Step-by-Step Permission Calculation Example

Suppose:

```text
direct exchange: orders.events
  binding "created" -> queue orders.created.q
```

**Producer publish**:

```java
channel.basicPublish("orders.events", "created", null, body);
```

RabbitMQ checks **write** on `orders.events`. The broker routes to `orders.created.q` via the existing binding; the producer **does not need read on the queue** nor write directly on that queue.

**Consumer consume**:

```java
channel.basicConsume("orders.created.q", false, deliverCallback, cancelCallback);
```

RabbitMQ checks **read** on `orders.created.q`. The consumer does not need write on the exchange to ACK its own deliveries. ACK/NACK must still use the right `deliveryTag`/channel and follow QoS.

**Topology provisioner creating a binding**:

```java
channel.queueBind("orders.created.q", "orders.events", "created");
```

RabbitMQ checks **write** on queue `orders.created.q` and **read** on exchange `orders.events`. Holding both of these permissions does not mean it is allowed to publish to `orders.events`: publishing still requires **write on the exchange**.

### Safety Note on `queue.purge`

In the AMQP 0-9-1 table, `queue.purge` requires **read** on the queue. This means a consumer with read permission on a queue **may be able to delete Ready messages by purging** that same queue. Thus, the `read` permission name **does not mean "read-only" in the database sense**.

Protect consumer credentials, restrict tooling/purge execution within the organization, implement monitoring, and isolate high-sensitivity queues. If you need a service to consume from a queue while being prevented from purging that same queue, the three resource permission regexes **do not natively provide** a "consume-but-never-purge" permission; additional controls outside basic ACLs are required.

## 5. Special Permissions When Declaring a DLX and Alternate Exchange

Suppose queue `orders.created.q` needs to dead-letter into `orders.dead`:

```java
channel.queueDeclare(
    "orders.created.q",
    true, false, false,
    Map.of(
        "x-dead-letter-exchange", "orders.dead",
        "x-dead-letter-routing-key", "created.failed"
    )
);
```

When declaring a queue with a DLX, RabbitMQ checks:

- **`configure`** on queue `orders.created.q`.
- **`read`** on queue `orders.created.q` itself.
- **`write`** on DLX exchange `orders.dead`.

When declaring a standard queue without a DLX, checking `configure` on the queue is the primary requirement. For special queue types/options, always check the documentation for the running version.

Similarly, when declaring exchange `orders.events` with **alternate exchange** `orders.unroutable`, RabbitMQ requires **configure + read on the primary exchange** and **write on the alternate exchange**. That is why an account may succeed at creating a plain direct exchange yet hit `ACCESS_REFUSED` when adding the `alternate-exchange` x-argument.

**A DLX is not an ACL.** A `dead-letter-exchange` policy controls where dead-lettered messages go, whereas user permissions determine whether declare/publish/bind operations are allowed. Managing DLX via a **user policy** can reduce hardcoded x-arguments in Spring, but you must still evaluate permissions and test actual broker behavior.

**Warning:** Do not grant write on the DLX to every publisher just because a DLQ exists. Regular publishers need write on the **business exchange**. Additional permissions on the DLX mainly apply to declaring queues with a DLX and intentionally publishing directly to the DLX when explicitly permitted.

## 6. Default Exchange and Broker-Named Queues

The AMQP 0-9-1 default exchange has an empty name `""` when a client calls `basic.publish`:

```java
channel.basicPublish("", "orders.created.q", null, body);
```

RabbitMQ uses the name **`amq.default`** to evaluate resource permissions for the default exchange. Therefore, an account with only `write=^orders[.]events$` will **not** be allowed to publish directly through the default exchange to queue `orders.created.q`.

This is an important security distinction:

| Publish | Actual Exchange | `write` ACL Must Match |
|---|---|---|
| `basicPublish("orders.events", "created", ...)` | Business exchange | `orders.events` |
| `basicPublish("", "orders.created.q", ...)` | Default exchange | `amq.default` |

To grant permission for both, you can write an explicit expression:

```text
^(orders[.]events|amq[.]default)$
```

However, **only add `amq.default` when the application truly needs it**. The default exchange can publish to many queues using the queue name as the routing key, so granting write on it typically opens a broader sending path than granting write on a single business exchange. When destination constraints are desired, prefer a dedicated exchange and grant permissions only on that exact name.

### Server-Named Queues `amq.gen-...`

Some patterns such as callback/RPC reply queues use broker-named exclusive/auto-delete queues. Their names typically start with `amq.gen-`. If an application needs to declare, bind, and read those queues, regexes must cover the required permissions on **server-generated queue names**, such as `^amq[.]gen.*$`.

However, granting access to all `amq.gen.*` queues may be broader than expected in a shared vhost. Treat this as a sensitive namespace: consider a separate vhost for RPC workloads, direct reply-to when suitable, or reply queues with controlled names.

## 7. Least-Privilege Design for Three Roles in an Order System

Assume vhost `orders-dev` has this topology:

```mermaid
flowchart LR
    P["orders_publisher"] -->|"write: orders.events"| E["Direct exchange: orders.events"]
    E -->|"routing key created"| Q["Queue: orders.created.q"]
    Q -->|"read: orders.created.q"| C["orders_consumer"]
    Q -.->|"reject/requeue=false"| D["DLX: orders.dead"]
    D -->|"created.failed"| DLQ["Queue: orders.created.dlq"]
    T["orders_topology"] -->|"configure queue/exchange + bind"| E
    T -->|"configure + read/write for DLX/binding"| Q
    T -->|"provision"| D
```

We separate three accounts:

| User | `configure` | `write` | `read` | Permitted Actions |
|---|---|---|---|---|
| `orders_publisher` | `^$` | `^orders[.]events$` | `^$` | Publish to business exchange; cannot declare or consume |
| `orders_consumer` | `^$` | `^$` | `^orders[.]created[.]q$` | Consume main queue |
| `orders_topology` | `^orders[.](events\|created[.]q\|dead\|created[.]dlq)$` | `^orders[.](created[.]q\|created[.]dlq\|dead)$` | `^orders[.](events\|created[.]q\|dead)$` | Declare exchanges/queues, declare queue with DLX, create two bindings |

Explanation of provisioner permissions:

- `configure` matches **two exchanges + two queues** so it can create them.
- `write` matches `orders.created.q` when binding the main queue, `orders.created.dlq` when binding the DLQ, and `orders.dead` when declaring the main queue with a DLX.
- `read` matches `orders.events` when binding the main queue, `orders.dead` when binding the DLQ, and `orders.created.q` when declaring the queue with a DLX.
- The provisioner **does not need** write on `orders.events` to declare the exchange or bindings; the runtime publisher holds that permission.

If you add a retry queue `orders.retry.q`, quorum queues, or new exchanges, update the regexes according to **the commands that actually need to run** rather than defaulting to `.*` across the entire vhost.

## 8. Hands-On: Creating an Isolated RabbitMQ and Virtual Host

Practice only on an **isolated test broker**. To restrict external network access, Docker ports are bound to the host loopback interface:

```bash
docker run -d --name rabbitmq-security-acl-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=acl_lab_admin \
  -e RABBITMQ_DEFAULT_PASS=acl_demo_local_only \
  rabbitmq:4-management

# Create a vhost dedicated to this lesson:
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl add_vhost orders-dev

# The demo admin account needs permissions on the newly created vhost.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev acl_lab_admin \
  '.*' '.*' '.*'
```

The password `acl_demo_local_only` is solely an **easy-to-remember illustrative value** inside a local container and is unsafe for shared environments or production. Real environments must use random secrets/a secret manager, TLS, and restricted access to the broker/Management API.

### Creating Three Service Accounts

```bash
# Run in a TTY-capable terminal; the CLI prompts for passwords interactively.
docker exec -it rabbitmq-security-acl-lab \
  rabbitmqctl add_user orders_publisher

docker exec -it rabbitmq-security-acl-lab \
  rabbitmqctl add_user orders_consumer

docker exec -it rabbitmq-security-acl-lab \
  rabbitmqctl add_user orders_topology
```

At this point, the new users **have not yet been granted permissions** in `orders-dev`. RabbitMQ does not grant full access just because a user was created.

### Granting Permissions with Regexes

```bash
# Producer: write only to orders.events.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'

# Consumer: read only from orders.created.q.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_consumer \
  '^$' '^$' '^orders[.]created[.]q$'

# Provisioner: only exact resources and dependent permissions for DLX/bindings.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_topology \
  '^orders[.](events|created[.]q|dead|created[.]dlq)$' \
  '^orders[.](created[.]q|created[.]dlq|dead)$' \
  '^orders[.](events|created[.]q|dead)$'

# Read back. Column order: user, configure, write, read.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_permissions -p orders-dev

docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_user_permissions orders_publisher
```

**Do not assign the `administrator` tag to the three service accounts.** Only operator/provisioning users need user/vhost administration via CLI/Management; application runtime accounts should not see every vhost.

### How to Clear Permissions

```bash
# Revoke permissions on a specific vhost (LAB ONLY):
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl clear_permissions -p orders-dev orders_publisher
```

`clear_permissions` removes the user's permission entry in the vhost. If you want to continue the lab, re-run `set_permissions` above. **Note on open connections:** the broker may cache authorization results per connection/channel, so permission changes may require reconnecting to verify.

## 9. Declaring Topology with an Authorized Account

We use **Spring Boot 3.5 + Java 17+** and the dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

On Spring Boot 4.x, the dedicated starter for RabbitMQ AMQP 0-9-1 is `spring-boot-starter-rabbitmq`. The Java examples below use Spring AMQP APIs and focus on broker permissions without changing ACL semantics.

Create the main application class `AclSecurityApplication.java` in package `example.rabbitsecurity` so Spring scans the example classes:

```java
package example.rabbitsecurity;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AclSecurityApplication {
    public static void main(String[] args) {
        SpringApplication.run(AclSecurityApplication.class, args);
    }
}
```

Create `SecurityTopology.java`:

```java
package example.rabbitsecurity;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("acl-topology")
public class SecurityTopology {
    static final String EVENTS = "orders.events";
    static final String MAIN_QUEUE = "orders.created.q";
    static final String DEAD = "orders.dead";
    static final String DEAD_QUEUE = "orders.created.dlq";

    @Bean
    Declarables orderDeclarables() {
        DirectExchange events = new DirectExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DEAD, true, false);

        Queue created = QueueBuilder.durable(MAIN_QUEUE)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("created.failed")
                .build();
        Queue failed = QueueBuilder.durable(DEAD_QUEUE).build();

        return new Declarables(
                events,
                dead,
                created,
                failed,
                BindingBuilder.bind(created).to(events).with("created"),
                BindingBuilder.bind(failed).to(dead).with("created.failed")
        );
    }
}
```

**Why are all three permission categories needed?**

1. `RabbitAdmin` declares `orders.events` and `orders.dead`: requires `configure` on **both exchanges**.
2. `RabbitAdmin` declares `orders.created.q` with a DLX: requires `configure` + `read` on the queue and `write` on `orders.dead`.
3. Declaring `orders.created.dlq`: requires `configure` on the DLQ.
4. Binding the main queue to `orders.events`: requires `write` on the main queue + `read` on the main exchange.
5. Binding the DLQ to `orders.dead`: requires `write` on the DLQ + `read` on the DLX.

Both `queue.bind` calls above can succeed **even though the provisioner is not allowed to publish to the business exchange**.

### Actively Triggering Declaration Under the Topology Profile

`RabbitAdmin` typically declares `Declarables` automatically when the first connection opens; if an application never opens a connection, merely defining the beans may not send declare commands immediately. In a small provisioning app, you can use:

```java
package example.rabbitsecurity;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("acl-topology")
class TopologyStartupCheck {
    @Bean
    ApplicationRunner verifyQueueExists(RabbitTemplate template) {
        return (ApplicationArguments args) ->
                template.execute(channel -> {
                    // Open connection so RabbitAdmin auto-declares,
                    // then verify the queue exists.
                    channel.queueDeclarePassive("orders.created.q");
                    return null;
                });
    }
}
```

With user `orders_topology`, the passive check has valid permissions on that queue. If you encounter 403 or 406, inspect the nested AMQP reply code and broker logs to distinguish **missing permissions** from **inequivalent resource declarations**.

## 10. Spring Boot Configuration: Separating Provisioner, Publisher, and Consumer Profiles

Create the shared `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:orders-dev}
    dynamic: false
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
```

Create a separate `application-acl-topology.yml`:

```yaml
spring:
  rabbitmq:
    dynamic: true
```

When running with `acl-topology`, supply `RABBITMQ_USERNAME=orders_topology` and the password entered during `add_user`. Activating this profile registers `SecurityTopology` and tells Boot to configure the default `RabbitAdmin` to declare resources.

When running with `acl-publisher` or `acl-consumer`:

- `SecurityTopology` is **not** loaded into the context because of `@Profile("acl-topology")`.
- `spring.rabbitmq.dynamic=false` skips creating Boot's default `AmqpAdmin`, preventing runtime from accidentally declaring topology that requires `configure`.
- If a project still defines a **custom RabbitAdmin** or annotations that auto-create queues such as `queuesToDeclare`/`bindings`, inspect and disable/restrict them separately; setting `dynamic=false` **does not guarantee** every custom admin stops.

A Spring AMQP listener requires the queue to exist and the user to hold `read`; it does not need `configure` merely to consume from an already-provisioned queue.

### Publisher with Exchange Write Only

```java
package example.rabbitsecurity;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("acl-publisher")
public class OrderPublisherDemo implements ApplicationRunner {
    private final RabbitTemplate template;

    public OrderPublisherDemo(RabbitTemplate template) {
        this.template = template;
    }

    @Override
    public void run(ApplicationArguments args) {
        template.convertAndSend(
                "orders.events", "created", "order-created:O-1001");
    }
}
```

The account running this profile needs only `write` on `orders.events`. It needs neither queue read access nor exchange configure access. In production, add publisher confirms/mandatory returns and an outbox to handle uncertain publish outcomes; ACLs **do not replace** messaging reliability.

### Consumer with Queue Read Only

```java
package example.rabbitsecurity;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("acl-consumer")
public class OrderConsumerDemo {
    @RabbitListener(queues = "orders.created.q")
    public void onOrder(String payload) {
        System.out.println("Received order event: " + payload);
        // Production: validation, idempotent business work, retry/DLQ.
    }
}
```

Run this profile with `RABBITMQ_USERNAME=orders_consumer`. The broker checks only `read` on `orders.created.q` when the consumer registers, and Spring ACKs the message after the handler returns normally under `acknowledge-mode=auto`. When a handler throws an exception, apply an appropriate retry/NACK/DLQ policy; that is a reliability concern, not a reason to broaden ACLs.

### Profile Execution Order for the Lab

After creating the Maven project and adding all classes from Sections 9–10, run sequentially in a shell with `RABBITMQ_HOST=localhost` and `RABBITMQ_VHOST=orders-dev`:

1. **Provisioner:** set `RABBITMQ_USERNAME=orders_topology` and `RABBITMQ_PASSWORD` to that account's password, and run with `--spring.profiles.active=acl-topology`. Verify in the Management UI that the exchanges, queues, DLQ, and bindings exist.
2. **Consumer:** open a second process with `RABBITMQ_USERNAME=orders_consumer` and its password, running profile `acl-consumer`. Verify the broker shows one consumer on `orders.created.q`.
3. **Publisher:** open a third process with `RABBITMQ_USERNAME=orders_publisher` and its password, running profile `acl-publisher`. The `ApplicationRunner` publishes one message, which the consumer from step 2 receives.
4. **Negative cases:** run `AclProbe` below with each user, recording `ACCESS_REFUSED` errors for unauthorized operations.

Example launch commands once environment variables are set for **each process**:

```bash
# Run each separately with the matching RABBITMQ_USERNAME/RABBITMQ_PASSWORD
# for topology / consumer / publisher. Never put real passwords on the command line.
./mvnw spring-boot:run -Dspring-boot.run.profiles=acl-topology
./mvnw spring-boot:run -Dspring-boot.run.profiles=acl-consumer
./mvnw spring-boot:run -Dspring-boot.run.profiles=acl-publisher
```

The three lines represent **three separate run modes**, not sequential commands inside the same terminal occupied by the consumer. On Windows PowerShell, set `$env:RABBITMQ_USERNAME` and `$env:RABBITMQ_PASSWORD` in each window; never store real passwords in committed scripts. Do not deploy all three profiles inside a single production JVM: the roles represent **separate privileges and responsibilities**.

## 11. Negative Testing: Operations That Must Be Denied

Good security testing does not merely verify that **allowed** operations succeed; it must prove that **prohibited** operations actually return errors.

### ACL Verification Table

| User | AMQP Command | Expected | Reason |
|---|---|---|---|
| `orders_publisher` | `basic.publish("orders.events", ...)` | **ALLOW** | Write on main exchange |
| `orders_publisher` | `exchange.declare("orders.events")` | **DENY** | No configure on exchange |
| `orders_publisher` | `basic.get("orders.created.q")` | **DENY** | No read on queue |
| `orders_publisher` | `basic.publish("", "orders.created.q", ...)` | **DENY** | No write on `amq.default` |
| `orders_consumer` | `basic.consume("orders.created.q")` | **ALLOW** | Read on main queue |
| `orders_consumer` | `queue.declare("orders.created.q")` (active) | **DENY** | No configure on queue |
| `orders_consumer` | `basic.publish("orders.events", ...)` | **DENY** | No write on exchange |
| `orders_consumer` | `queue.bind("orders.created.q", "orders.events")` | **DENY** | No write on queue / read on exchange |
| `orders_topology` | Declare demo exchanges/queues + bindings | **ALLOW** | Regexes cover dependent permissions |
| `orders_topology` | `basic.publish("orders.events", ...)` | **DENY** | No write on main exchange |
| Any `orders-dev` user | Connect to unauthorized `orders-prod` | **DENY** | Independent vhost ACLs |

**Testing note:** When RabbitMQ returns `403 ACCESS_REFUSED` for an AMQP command after a connection is open, the channel issuing the command is usually closed. Therefore, **each negative case should use its own channel**; do not send subsequent commands on a closed channel and attribute the resulting failure to ACLs.

### Java Client Probe for Allow/Deny

`AclProbe.java` below demonstrates testing different commands in vhost `orders-dev`. Passwords are passed via environment variables rather than hardcoded in source:

```java
package example.rabbitsecurity;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public final class AclProbe {
    private AclProbe() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: AclProbe <publish|declare|bind|get|default|passive>");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv().getOrDefault(
                "RABBITMQ_HOST", "localhost"));
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            byte[] body = "acl-probe".getBytes(StandardCharsets.UTF_8);
            switch (args[0]) {
                case "publish" -> channel.basicPublish(
                        "orders.events", "created",
                        MessageProperties.PERSISTENT_TEXT_PLAIN, body);

                case "declare" -> channel.exchangeDeclare(
                        "orders.events", BuiltinExchangeType.DIRECT, true);

                case "bind" -> channel.queueBind(
                        "orders.created.q", "orders.events", "created");

                case "get" -> {
                    GetResponse response =
                            channel.basicGet("orders.created.q", false);
                    if (response != null) {
                        // Probe actually consumes; avoid running on production data.
                        channel.basicAck(
                                response.getEnvelope().getDeliveryTag(), false);
                    }
                }

                case "default" -> channel.basicPublish(
                        "", "orders.created.q",
                        MessageProperties.PERSISTENT_TEXT_PLAIN, body);

                case "passive" ->
                        channel.queueDeclarePassive("orders.created.q");

                default -> throw new IllegalArgumentException(
                        "Unknown probe: " + args[0]);
            }
            System.out.println("Operation completed: " + args[0]);
        }
    }
}
```

**Reading the results:** With `orders_publisher`, `publish` succeeds while `declare`/`get`/`default` are denied. With `orders_consumer`, `get` and `passive` can succeed while `publish`/`declare`/`bind` are denied. For `get`, if no message is present then `response=null`, yet the read permission check still ran.

**A probe is not a complete integration test:** it demonstrates AMQP commands and ACLs without managing containers/brokers or asserting reply codes. In CI, run an isolated broker, provision service accounts, verify the underlying `403` error, and open a fresh channel per case. Returning from `basicPublish` on the client is insufficient to prove a message was stored; when testing reliability, enable publisher confirms.

### Inspecting Broker Logs

```bash
docker logs rabbitmq-security-acl-lab

docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_permissions -p orders-dev

docker exec rabbitmq-security-acl-lab \
  rabbitmqctl list_user_permissions orders_consumer
```

Logs typically contain messages like:

```text
operation queue.declare caused a channel exception access_refused:
access to queue 'orders.created.q' in vhost 'orders-dev'
refused for user 'orders_consumer'
```

This is an illustrative error description. Read the actual **operation**, **resource**, **vhost**, **username**, and reply code rather than just searching for the string `ACCESS_REFUSED`.

## 12. Passive Declaration: Notable Change in RabbitMQ 4.3.1

A runtime application that only needs to check whether a queue exists sometimes calls:

```java
channel.queueDeclarePassive("orders.created.q");
```

Passive declaration **does not create a queue** and does not alter queue properties. Starting in **RabbitMQ 4.3.1**, passive `queue.declare`/`exchange.declare` requires the user to hold **at least one** of the three permissions `configure`, `write`, or `read` on the target resource. Active declaration still specifically requires **`configure`** because it can create or redeclare resources.

Accordingly:

- A consumer user with only `read=^orders[.]created[.]q$` can perform a **passive check** on that queue in RabbitMQ 4.3.1+.
- A publisher user with only `write=^orders[.]events$` can perform a passive check on that exchange if the resource exists.
- Both are still denied on **active declare** of the same resource due to missing `configure`.

On older versions, passive declaration permission checks can differ; test against the exact broker version used in production. **Do not add `configure` to every consumer** just to get past an unnecessary active declare step.

### Distinguishing Passive Checks from 404 NOT_FOUND

If the queue does not exist yet, `queueDeclarePassive` can return `404 NOT_FOUND` and close the channel. That is a **missing resource** error, not necessarily an ACL error. If the queue exists and the user lacks permission, `403 ACCESS_REFUSED` is returned per the version's policy.

In Spring Boot, also check for unintended `RabbitAdmin` auto-declarations; set `spring.rabbitmq.dynamic=false` for runtime-only apps and avoid registering custom admins unnecessarily.

## 13. Topic Authorisation: Restricting Routing Keys Requires Another Layer

Suppose a publisher has `write` on topic exchange `orders.events`, yet should only publish event type `orders.created.v1` and never `orders.refunded.v1`. **Resource permission regexes check only the exchange name**; they do not restrict the routing key of `basic.publish`.

RabbitMQ provides **topic permissions** as an additional authorization layer for **topic exchanges** (when configured):

```bash
# Only when exchange orders.events is declared as type topic.
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_topic_permissions \
  -p orders-dev \
  orders_publisher \
  orders.events \
  '^orders[.]created[.]v1$' \
  '^$'
```

The last two regexes of `set_topic_permissions` specify **write routing key** and **read routing key**. With the topic permission above, the publisher can publish with key `orders.created.v1` provided it also holds resource write on `orders.events`, and is denied when publishing keys outside the regex.

**Do not apply this command directly to the direct-exchange lab in Section 9** expecting behavioral changes; this is an **extension example for a topic exchange**. When testing in practice, create a separate topic exchange and use appropriate routing keys.

Notes:

- Topic permissions and resource permissions are **two separate checks**. Missing resource `write` on the exchange cannot be compensated for by topic permissions.
- In AMQP 0-9-1, consumers read **queues**; resource `read` on the queue is foundational. When creating a **binding** to a topic exchange, RabbitMQ can also check topic permissions against the binding routing key if configured.
- When no topic permissions are defined in the default internal backend, topic authorization generally **imposes no extra restriction**. Therefore, never assume the broker restricts routing keys merely because a topic exchange is used.
- Protocols like MQTT/STOMP have different topic authorization semantics from Java AMQP 0-9-1; choose mechanisms according to the actual protocol.

**Do not treat routing keys as the sole access control for sensitive data**: publishers/consumers may still use other authorized resources. Test the entire permission model and avoid placing secrets into events with broad subscribers.

## 14. Management via RabbitMQ Management UI/API

The RabbitMQ Management UI commonly listens on port `15672` and serves administration/monitoring only—it is **not an AMQP port**. Management login permissions rely on **user tags** and management permissions, whereas publishing/consuming still checks resource ACLs.

Example:

| Role | Management Tag | Resource Permissions | Effective Access |
|---|---|---|---|
| Service publisher | No tag needed | Write on one exchange only | Publishes via AMQP; normally no Management UI access |
| Service consumer | No tag needed | Read on queue only | Consumes via AMQP; normally no Management UI access |
| Observer | `monitoring` | Can be `^$ ^$ ^$` | Views metrics per tag capabilities; cannot publish/consume |
| Operator | `administrator` | Needs matching ACL if operating via protocol | Administers users/vhosts/permissions; tag does not grant full resource ACL |

When using the HTTP API to grant ACLs, the endpoint typically looks like:

```text
PUT /api/permissions/{vhost}/{username}
```

Example body for `orders_publisher`:

```json
{
  "configure": "^$",
  "write": "^orders[.]events$",
  "read": "^$"
}
```

Only authorized administrative accounts should call this API; never embed admin credentials in Spring Boot runtime apps. When a vhost contains special characters such as `/`, **percent-encode** it in the URL (vhost `/` becomes `%2F`).

**Change auditing:** record which user granted/modified/deleted permissions, the regex changes, vhost, approval reason, and rollout timestamp. Use definitions import/GitOps across multiple environments to avoid manual permission drift.

## 15. Permissions in Spring AMQP: Why Does RabbitAdmin Often Cause 403?

Spring Boot can auto-create `AmqpAdmin`/`RabbitAdmin` and, upon opening a connection, declare `Exchange`, `Queue`, and `Binding` beans. If you run the application with a **consumer account that has only queue read**, auto-declaring topology can fail with `403 ACCESS_REFUSED` before the listener even subscribes.

Example:

```java
@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.created.q")
            .deadLetterExchange("orders.dead")
            .build();
}
```

For that bean, `RabbitAdmin` may issue an **active** `queue.declare`, requiring:

```text
configure on orders.created.q
read      on orders.created.q  (because of DLX)
write     on orders.dead       (DLX)
```

A consumer with only queue read **lacks sufficient permissions**. Expanding all permissions for the consumer just so the app boots is overly permissive. Choose one of two intentional strategies:

1. **Pre-provision:** A job/account with topology permissions declares exchanges, queues, and bindings; runtime producers/consumers do not auto-declare; use `spring.rabbitmq.dynamic=false` and manage custom `RabbitAdmin`/annotations appropriately.
2. **Application owns topology:** A service owns declarations and is granted the needed configure/write/read **only for resources it manages**; all other services are runtime-only.

Across deployment versions, align on the topology contract. `406 PRECONDITION_FAILED` from mismatched durability/arguments **differs from** `403 ACCESS_REFUSED` for missing permissions; widening ACLs does not resolve queue property conflicts.

### When Connection Succeeds Yet Publish/Consume Fails

| Failure Point | Typical Symptom | What to Check |
|---|---|---|
| Opening connection | `ACCESS_REFUSED` or authentication failure | Username/password; does the user have a vhost permission entry? |
| `RabbitAdmin.exchangeDeclare` | `403 ACCESS_REFUSED` on exchange | Does the configure regex match the exchange name? |
| `RabbitAdmin.queueDeclare` | `403 ACCESS_REFUSED` on queue | Configure; if DLX, also read queue / write DLX |
| `RabbitAdmin.declareBinding` | `403 ACCESS_REFUSED` | Write on destination queue and read on source exchange |
| `RabbitTemplate.convertAndSend` | `403 ACCESS_REFUSED` on exchange | Does the write regex match the target exchange? |
| `@RabbitListener` registering consumer | `403 ACCESS_REFUSED` | Does the read regex match the queue? Is the listener auto-declaring? |
| Publisher using default exchange | `403 ACCESS_REFUSED` | Does it have write on `amq.default`? |
| `queueDeclarePassive` | `404 NOT_FOUND` or `403` | Does the queue exist? Passive ACL rules for this version? |
| `queue.declare` with different attributes | `406 PRECONDITION_FAILED` | Are durable, queue type, and x-arguments equivalent? |

Never suppress all exception logs or set `ignoreDeclarationExceptions=true` on required queues to mask security errors; doing so can leave the app "running" while messages are never routed or consumed as designed.

## 16. Permissions with Retries, DLQs, Quorum Queues, and Streams

Resource permissions still apply with other queue types, and **additional resources/features** can introduce extra permission requirements.

| Architecture | ACL Checks to Watch |
|---|---|
| Retry via queue TTL + DLX | Provisioner needs to declare retry queue, DLX, bindings; client declaring queue with DLX needs read on queue and write on DLX |
| Consumer rejecting messages | Needs read on queue to consume; `basic.reject/basic.nack` does not imply permission to publish directly to DLX |
| Publisher resending to retry exchange | Publisher must have **write on the retry exchange** if republishing directly |
| Quorum queue | Provisioner needs configure when declaring the queue plus relevant binding/DLX permissions; queue type does not grant permissions |
| Stream via AMQP 0-9-1 | Resources remain scoped to vhost, though stream/retention features and other protocols can add semantics |
| RabbitMQ Stream Client | Do not blindly copy the AMQP 0-9-1 command table to the stream protocol; check stream protocol access control separately |
| Topic exchanges | Resource ACL on exchange/queue names, optionally combined with topic permissions on routing keys |
| Publisher confirms | Confirms prove the broker accepted the publish per semantics, **not permission to read queues** |

**Do not handle ACL errors with infinite retries.** An `ACCESS_REFUSED` caused by misconfiguration requires investigation or permission correction; retrying endlessly only closes more channels and fills logs. For business retries and DLQs, ensure messages are neither lost nor duplicated on failure using ACKs, publisher confirms, idempotency, and bounded retry limits.

## 17. Permission Changes on Already-Open Connections

RabbitMQ may cache permission check results per **connection or channel**. Therefore, after running:

```bash
docker exec rabbitmq-security-acl-lab \
  rabbitmqctl set_permissions -p orders-dev orders_publisher \
  '^$' '^orders[.]events$' '^$'
```

an application may not observe the new permissions immediately if it reuses an old connection. During diagnosis, confirm the ACL via `list_user_permissions`, then perform a **controlled application reconnect** to test on a fresh connection.

### Revoking Permissions and Incident Response

If credential compromise is suspected:

1. Identify affected users/vhosts/resources and inspect activity logs.
2. Revoke or disable the affected user per procedure; **deleting the user** closes that user's active connections per RabbitMQ guidance.
3. Generate/rotate credentials, update secrets on services, and perform a rolling restart/reconnect.
4. Grant **least-privilege** permissions to the new account; test both allow and deny cases.
5. Watch for unfamiliar connections, abnormal publishes/consumes, queue purges, and topology changes.

**Calling `clear_permissions` alone does not always immediately terminate all actions on open connections** due to caching. For urgent security incidents, prefer revoking the user and closing connections per the broker version's guidance.

### TLS and Environment Separation

ACLs do not encrypt passwords or payloads on the network. Production should enforce TLS, certificate verification, and secret management; separate vhosts can isolate dev/staging/prod, though vhosts must not be treated as infrastructure isolation against malicious tenants. Mutually untrusted tenants may require **separate clusters** to prevent shared-resource contention.

## 18. Advanced Practice: Automated ACL Testing

When security is a critical requirement, add ACL tests into CI rather than relying solely on manual probes:

1. Use **Testcontainers RabbitMQ** or a disposable broker for the integration suite, creating users/vhosts from provisioning scripts.
2. Have a test admin declare exchanges, queues, DLXs, and bindings with exact names; avoid two tests fighting over the same resource.
3. Open a publisher connection as `orders_publisher`, test ALLOW publishing to the right exchange; on a **fresh channel**, test DENY for `exchange.declare` and default-exchange publish.
4. Open a consumer connection as `orders_consumer`, test ALLOW for `basic.consume` or `basic.get`, and DENY for active `queue.declare` and publish.
5. Open a provisioner connection, test ALLOW for topology declaration, and DENY for publishing to the business exchange.
6. Test faulty prefix regexes using lookalike names like `ordersXevents`: write/configure must not be granted accidentally.
7. Test that a user without permissions on another vhost is rejected when opening the connection.
8. Test permission updates/revocations; always open a fresh connection when evaluating ACLs after changes.

### Assertions Should Not Rely Only on "Succeeded / No Exception"

A negative test should verify the **actual broker reason**:

```java
// Pseudocode illustrating an assertion on a DEDICATED Channel.
try {
    channel.exchangeDeclare("orders.events", "direct", true);
    throw new AssertionError("Publisher unexpectedly declared exchange");
} catch (java.io.IOException ex) {
    // Verify cause is ShutdownSignalException,
    // AMQP reply-code = 403 ACCESS_REFUSED.
    // Do not treat just any IOException as proof of correct ACL enforcement.
    assertBrokerReplyCode(ex, 403);
}
```

The snippet above is **deliberately pseudocode**: `assertBrokerReplyCode` must be implemented in the test project by walking the exception chain/`ShutdownSignalException` and reading `AMQP.Channel.Close.getReplyCode()`. Never send a second AMQP command on a channel already closed after a 403 error.

For positive producer tests, enable publisher confirms and verify the message actually lands in the test queue; valid publish permission does not guarantee correct bindings. For consumers, ACK after side effects succeed and are idempotent by event ID.

## 19. Common Regex Mistakes and Anti-Patterns

| Misconfiguration | Impact | Fix |
|---|---|---|
| `set_permissions user '.*' '.*' '.*'` for all services | Every service can declare/delete, publish, and consume overly broadly | Grant three role-specific regexes with exact resource names |
| Using `^orders.*` when intending `orders.` | Also matches `ordersX`/`orders_private` | Use `^orders[.]` and anchor full names where needed |
| Leaving `configure` other than `^$` for runtime publishers | Publisher can create/delete resources matching the regex | Publisher only needs write on the business exchange |
| Consumer granted `read` on `.*` across the vhost | Can read/purge queues outside its scope | Read only owned queues or namespaces |
| Granting `write` on `amq.default` unnecessarily | Opens direct publishing to many queues | Use a business exchange with an exact regex |
| Thinking `queue.bind` needs exchange write / queue read | Excessive or missing permissions; topology fails | Write on destination queue + read on source exchange |
| Granting only `configure` for a queue with a DLX | Active declare with DLX gets denied | Add read on queue and write on DLX for provisioner |
| Treating the `administrator` tag as a full ACL | App still fails or admin gets overly broad UI rights | Manage resource permissions separately from tags |
| Assuming resource regex filters routing keys | Producer can send any routing key on the permitted exchange | Use topic permissions when routing keys must be restricted |
| Sharing one user across dev/prod | One leaked secret impacts multiple environments | Separate accounts/vhosts/secrets; separate clusters when needed |
| Creating a user and forgetting `set_permissions -p ...` | Login succeeds yet vhost connection is refused | Grant permission entry on the right vhost |
| Widening ACLs to fix `406 PRECONDITION_FAILED` | Attributes still mismatch; permissions needlessly broadened | Fix queue declaration contract/migration |
| Calling `clear_permissions` and assuming open connections drop immediately | Cached authorization may persist | Revoke/close connections per procedure |
| Spring runtime auto-declaring with consumer-only user | `403 ACCESS_REFUSED` at startup | Provision topology separately, `dynamic=false` |
| Relying on `guest/guest` outside loopback | Connection rejected, default credentials exposed | Create service users, random secrets, and TLS |

## 20. Practice Exercises

### Exercise A — Fixing a Broken ACL

An application holds only:

```text
configure = ^$
write     = ^orders[.]events$
read      = ^$
```

The application calls `RabbitTemplate.convertAndSend("", "orders.created.q", payload)` and receives `ACCESS_REFUSED`. Identify which **exchange** RabbitMQ checked. Should you grant `amq.default` or change the producer to publish to `orders.events`? Explain the security implications of both choices.

### Exercise B — Topology with Dead-Letter Exchange

The provisioner needs to declare `payments.events`, `payments.pending.q` with DLX `payments.dead`, `payments.failed.dlq`, and two bindings. Write the three minimal `configure/write/read` regexes that **do not** permit publishing to `payments.events`. Then explain why `configure` on the queue alone is insufficient.

### Exercise C — Topic Permissions Differ from Bindings

A producer has write on topic exchange `orders.topic`, but may only publish `orders.created.v1` and `orders.cancelled.v1`. Write the **topic permission regex** matching only these two keys while keeping the resource permission on `orders.topic`. Also test `orders.refunded.v1` and explain the result.

### Exercise D — Verifying 403/404/406

On a test broker, create three scenarios: (1) a user lacking `configure` calling `queue.declare`, (2) `queue.declare(passive)` on a nonexistent queue, and (3) actively redeclaring an existing queue with a different `durable` setting. Record the reply code, reply text, and channel lifecycle. Why is reporting only "RabbitMQ error" insufficient for operations?

### Exercise E — Does Read Mean Safe Against Purge?

Suppose an Audit account has read permission on `audit.events.q` to persist records into an audit store. From the AMQP table, which other command allowed by this permission can wipe the backlog? Propose operational controls and secret protections to mitigate the risk.

## 21. Self-Check Questions

1. How does authentication differ from authorization in RabbitMQ?
2. Can a user with the right password but no permissions in `orders-prod` connect to it?
3. Does regex `^orders[.]events$` match `ordersXevents`? Why?
4. Why is `^$` used to represent "no permission granted"?
5. Does `basic.publish("orders.events", ...)` check write on the exchange or the queue?
6. Which permission category does `basic.consume("orders.created.q")` require?
7. Which resources does `queue.bind("orders.created.q", "orders.events")` require write/read on?
8. Does `exchange.bind(source, destination)` require write on source or destination?
9. Why is `queue.purge` a risk for a consumer account with read permission?
10. When declaring a queue with a DLX, besides `configure`, what other permissions on the queue/DLX are needed?
11. When publishing through the default exchange `""`, which exchange name must the ACL regex cover?
12. Does `@RabbitListener(queues="orders.created.q")` necessarily require `configure` permission?
13. How can automatic `RabbitAdmin` cause a 403 for a runtime account?
14. Starting from RabbitMQ 4.3.1, can passive declaration succeed with queue read while active declare is denied?
15. Do resource permission regexes automatically restrict routing keys on a topic exchange?
16. Does the `administrator` user tag automatically grant full access to all exchanges and queues?
17. Why might permission changes not take effect immediately on an open connection?
18. Should `403 ACCESS_REFUSED` be handled with infinite retries or ACL investigation?
19. Do two identically named queues in two vhosts share the same access permissions?
20. When responding to a severe secret leak, why might you need to delete the user/close connections rather than only clearing permissions?

**Answer hints:** (1) identifying the user vs. deciding permitted operations; (2) no; (3) no, because `[.]` matches only a literal dot; (4) matches no normal resource name; (5) exchange; (6) read on queue; (7) write on destination queue + read on source exchange; (8) write on destination exchange and read on source exchange; (9) `queue.purge` also uses read; (10) read on queue, write on DLX; (11) `amq.default`; (12) no, if the queue already exists and is not actively declared; (13) auto-declaring queues/exchanges/bindings without permission; (14) yes; (15) no, topic permissions are needed; (16) no; (17) authz caching; (18) investigate ACL; (19) no; (20) permission caches and open connections must be safely revoked.

## 22. Key Takeaways

- RabbitMQ controls resources by **user + vhost + three `configure/write/read` regexes**. These match **resource names**, not routing keys.
- **Producers** typically need write on the exchange; **consumers** need read on the queue; **provisioners** need configure plus dependent permissions for bindings, DLX, and alternate exchanges.
- **`queue.bind` requires write on the destination queue + read on the source exchange**. Base permission design on the AMQP command table, not intuition about "read/write."
- Use `^$` to grant no permissions, `^...$` to match exact names, `[.]` for literal dots, and avoid `.*` outside genuinely required scopes.
- The default exchange is checked under the name **`amq.default`**; granting write on it can expose direct publishing to queues broader than intended.
- **`queue.purge` uses the queue read permission**: granting read is not equivalent to a harmless read-only role.
- Spring Boot runtimes should be separated from topology declaration when running least-privilege producers/consumers; `spring.rabbitmq.dynamic=false` disables only the default admin, not custom `RabbitAdmin` beans.
- Test both **ALLOW and DENY** against a test broker, inspect AMQP 403/404/406 reasons, and use fresh connections after permission changes; never retry ACL errors infinitely.
- ACLs are one layer of security: combine **TLS, secret hygiene, appropriate vhost isolation, user rotation, Management API restrictions, monitoring, and alerting**.

## References

- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): AMQP 0-9-1 permission table, `configure/write/read` regexes, DLX/AE, passive declarations, topic authorization, and permission revocation.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): vhost-scoped permissions, logical resource separation, and creating vhosts.
- [RabbitMQ — rabbitmqctl Command Reference](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): syntax for `set_permissions`, `clear_permissions`, `set_topic_permissions`, and `list_permissions`.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI/API, user tags, management rights, and access requirements.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): broker verification, connection security, and client certificates.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, dead-letter routing, policies, and permission checks when declaring queues.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publish/consume reliability independent of ACLs.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables`, exchanges/queues/bindings, and declaration permissions.
- [Spring AMQP — Annotation-Driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and listener containers.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ connection properties, listeners, and auto-configuration.
