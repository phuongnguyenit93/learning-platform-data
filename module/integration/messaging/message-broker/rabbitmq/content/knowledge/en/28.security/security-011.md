# How User Tags Differ from Resource Read and Write Permissions

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user tags** (`management`, `policymaker`, `monitoring`, `administrator`) from **resource permissions** (`configure`, `write`, `read`) in RabbitMQ.
2. Explain why a user **with no tags** can still publish/consume via AMQP, whereas a user carrying the `administrator` tag **is not automatically** allowed to `basic.publish` to an unpermitted exchange.
3. Understand the scope of tags in the **Management UI/HTTP API**, the scope of regexes inside a **virtual host**, and why tags must never substitute for resource permissions.
4. Create separate accounts for publisher, consumer, monitoring, policymaker, and administrator with least privilege, verifying via RabbitMQ CLI.
5. Independently test UI access, administrative operations, and AMQP operations; recognize `ACCESS_REFUSED`, vhost errors, and over-privilege risks.
6. Design safe operational workflows: never using administrator for runtimes, managing credentials/TLS, auditing, updating tags, revoking, and re-testing permissions.

This lesson belongs to the **Security** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module explores asynchronous messaging with RabbitMQ, from exchanges, queues, bindings, and routing to Java/Spring AMQP, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and cluster operations. This lesson focuses on a common source of misconfiguration: **management UI login rights do not equal message read/write rights**.

> **Bottom line first:** **User tags** govern which feature groups a user can access and execute through the **Management UI/HTTP API**. **Resource permissions** govern whether a user can **configure, write, or read** exchange/queue names inside a **specific vhost**. Both are **separate** authorization layers that must be combined according to actual operations.

## 1. Three Independent Questions in the Authorization System

When an application or operator accesses RabbitMQ, distinguish:

| Question | Control Mechanism | Example |
| --- | --- | --- |
| **Who are you?** | Authentication: username/password, OAuth 2, TLS client certificate per backend | `svc-orders` authenticates successfully |
| **Which messages/resources may you act on?** | Per-vhost permissions `configure`/`write`/`read`, optionally plus topic permissions | `svc-orders` can only write to `orders.events.x` |
| **What may you do in Management UI/HTTP API?** | User tags combined with resource permissions and vhost scope | `ops-observer` has tag `monitoring` to view metrics |

Two contrasting scenarios:

- A Java consumer has no tags at all yet holds `read` on `inventory.orders.q`: it **still receives messages** over AMQP normally; it **cannot log into the Management UI** without an appropriate tag.
- An account has tag `monitoring`, yet regexes `configure=^$`, `write=^$`, and `read=^$`: the account can observe management metrics, yet **has no permission to publish/consume/declare** standard queues or exchanges.

~~~mermaid
flowchart TD
    U["Authenticated RabbitMQ user"] --> P{"Access path?"}
    P -->|AMQP 0-9-1 Java/Spring| V{"Allowed on vhost?"}
    V -->|No| DENY["Denied"]
    V -->|Yes| ACL{"configure/write/read<br/>regex matches resource?"}
    ACL -->|Yes| MSG["Allow AMQP operation"]
    ACL -->|No| DENY
    P -->|Management UI/HTTP API| TAG{"Has appropriate user tag?"}
    TAG -->|No| DENY
    TAG -->|Yes| SCOPE["Check tag capabilities<br/>and vhost/resource permissions"]
    SCOPE --> API["Allow matching API/UI operation"]
~~~

**Never infer exchange/queue permissions from tags.** An account with `administrator` can **manage users and ACLs via the Management API**—so it could grant itself resource permissions if authorized—yet **the tag itself** does not directly make every `basic.publish` or `basic.consume` valid.

## 2. What Are User Tags?

User tags are labels attached to a RabbitMQ identity, primarily evaluated by the **management plugin** to authorize UI and HTTP API access. Newly created users in the internal backend have **no tags by default**. Common tags are:

| Tag | Management UI/HTTP API Capabilities | Key Caveats |
| --- | --- | --- |
| *(No tag)* | No access to the management plugin | Can still publish/consume over AMQP if granted resource permissions |
| `management` | Log into UI; view queues/exchanges/bindings in permitted vhosts; view related stats and own connections/channels | Does not inherently grant operations on every resource |
| `policymaker` | `management` rights **plus** managing policies/parameters in accessible vhosts | Editing policies affects TTL, DLX, max-length; not a read-only tag |
| `monitoring` | `management` rights **plus** cluster/node metrics, vhost list, all connections/channels, and global stats | Grants **broader visibility**, not publish/consume permissions |
| `administrator` | Combines `policymaker` and `monitoring`; manages users, vhosts, permissions, and can close others' connections | Can **escalate its own resource access by editing ACLs**; never use for app runtime |

### Two Common Misconceptions

**First:** `monitoring` is not "higher" than `policymaker` on a single linear scale. `monitoring` expands **observability**, whereas `policymaker` expands **policy mutation**. `administrator` combines both. For a given need, choose the **single lowest tag that meets the goal** rather than piling on extra tags.

**Second:** a `monitoring` user can view global information such as vhost lists and node metrics beyond vhosts it can AMQP-login to; however, **object details and queue/exchange actions** remain bounded by vhost scope and resource permissions. Never assume "has monitoring ⇒ can read every queue's payload."

### Tags Are Not AMQP Protocol Permissions

No AMQP `basic.publish` or `basic.consume` command checks "does the user hold tag `monitoring`?" to decide send/receive rights. RabbitMQ evaluates operations against vhost/resource authorization; user tags grant none of those permissions. This rule applies identically across the Java Client, `RabbitTemplate`, and `@RabbitListener`.

## 3. Resource Permissions: configure, write, read

These are trios of **regular expressions per virtual host**:

~~~text
rabbitmqctl set_permissions -p VHOST USER CONFIGURE_REGEX WRITE_REGEX READ_REGEX
~~~

| Permission | Common AMQP Operations | Resource Checked |
| --- | --- | --- |
| `configure` | `exchange.declare` / `exchange.delete`, `queue.declare` / `queue.delete` | **Exchange name** or **queue name** |
| `write` | `basic.publish` | Destination **exchange name** |
| `read` | `basic.consume`, `basic.get`, `queue.purge` | **Queue name** |
| `write` + `read` | `queue.bind` / `queue.unbind` | **Write on destination queue** + **read on source exchange** |
| `write` + `read` | `exchange.bind` / `exchange.unbind` | **Write on destination exchange** + **read on source exchange** |

Accordingly:

- **Publishers** normally need only `write` on the target exchange.
- **Consumers** normally need only `read` on their queue.
- **Provisioners** creating exchanges/queues/bindings need `configure` plus auxiliary permissions for bindings.
- A user holding only `administrator` without permissions on a vhost cannot inherently operate on that vhost's resources over AMQP.

### Proper Regexes

| Regex | Meaning |
| --- | --- |
| `^$` | Matches no normal resource name; used to **grant none** of that permission category |
| `.*` | Matches everything; **overly broad** for normal service accounts |
| `^lab\.orders\.x$` | Only exchange `lab.orders.x` |
| `^lab\.inventory\.q$` | Only queue `lab.inventory.q` |
| `^(lab\.orders\.x\|lab\.inventory\.q)$` | Either of the two exact names |

Regexes evaluate against **resource names**, not routing keys. Literal dots need `\.`; unescaped dots match any character. Anchors `^` and `$` constrain start and end to avoid accidentally matching lookalike prefixes.

**Default AMQP exchange:** the protocol passes an empty exchange string `""` when publishing to the default exchange; RabbitMQ maps this to `amq.default` during permission checks. Never grant `amq.default` unless the app genuinely needs it, because it lets callers publish straight to queues using the queue name as routing key.

**Topic permissions:** to restrict routing keys on a **topic exchange**, RabbitMQ also supports `set_topic_permissions`. This is an extra check layer distinct from both user tags and the three resource regexes. Never assume "having `write` on an exchange" restricts routing keys.

## 4. Comparing via a Two-Dimensional Matrix

Suppose vhost `tags-lab` contains exchange `lab.orders.x` and queue `lab.inventory.q` connected by a binding.

| User | User Tag | Configure / write / read in `tags-lab` | UI Login? | Publish to `lab.orders.x`? | Consume `lab.inventory.q`? |
| --- | --- | --- | --- | --- | --- |
| `svc_orders_pub` | None | `^$` / `^lab\.orders\.x$` / `^$` | **No** | **Yes** | No |
| `svc_inventory_cons` | None | `^$` / `^$` / `^lab\.inventory\.q$` | **No** | No | **Yes** |
| `ops_observer` | `monitoring` | `^$` / `^$` / `^$` | **Yes**, view monitoring | No | No |
| `ops_policy_manager` | `policymaker` | `^$` / `^$` / `^$` | **Yes**, manage vhost policies | No | No |
| `ops_admin` | `administrator` | `^$` / `^$` / `^$` | **Yes**, manage users/vhosts/ACLs | **No, while ACL stays as-is** | **No, while ACL stays as-is** |
| `deploy_topology` | None | `^(lab\.orders\.x\|lab\.inventory\.q)$` / `^lab\.inventory\.q$` / `^lab\.orders\.x$` | No | No per this table | **No on queue** |

**Explaining `deploy_topology`:** it has `read` on the exchange for binding, **not `read` on the queue**; it has `write` on the queue for binding, **not `write` on the exchange** to publish. It can provision topology without gaining access to send/receive application messages.

**Explaining `ops_admin`:** "not allowed to publish under the current ACL" describes a **direct AMQP operation** at the moment checked. Because an `administrator` user can edit permissions via the Management API, anyone holding admin credentials can **grant themselves write/read** later. Thus it remains a **high-privilege** identity and must never be considered safe merely because the three regexes currently read `^$`.

~~~mermaid
flowchart LR
    PUB["svc_orders_pub<br/>no tag, WRITE exchange"] -->|AMQP publish OK| X{"lab.orders.x"}
    X -->|order.created| Q[("lab.inventory.q")]
    Q -->|AMQP consume OK| CON["svc_inventory_cons<br/>no tag, READ queue"]
    OPS["ops_observer<br/>monitoring, ACL ^$ ^$ ^$"] -->|HTTP API metrics| MON["Management UI"]
    OPS -. "AMQP publish/consume denied" .-> X
    ADM["ops_admin<br/>administrator, ACL ^$ ^$ ^$"] -->|manage users/ACL| MON
    ADM -. "direct AMQP lacks read/write" .-> Q
~~~

### Why Does This Example Matter in Practice?

When running microservices:

1. **Never grant `management` to AMQP-only services.** Runtime still publishes/consumes normally via ACLs, while leaked credentials cannot enter the Management UI.
2. **Never grant `read=.*` to monitoring accounts** just to read metrics. The `monitoring` tag plus an **empty permission entry** is the official pattern for observing without consuming/purging.
3. **Never grant `administrator` when an app hits `ACCESS_REFUSED` at startup.** Fix resource ACLs or separate topology provisioning, since admin grants user/ACL control across the system via HTTP API.
4. **Never grant `policymaker` just to view charts.** That account can modify TTL, DLX, and other policies on accessible vhosts.

## 5. Lab: Creating Separate User Tags and Resource ACLs

> **Use only a RabbitMQ lab or Testcontainers.** `rabbitmqctl` commands are node-level admin actions, not arbitrary user AMQP calls. Never alter tags/permissions on production accounts for exercises.

### 5.1. Prerequisites

- A test RabbitMQ node with the Management Plugin and AMQP 0-9-1 listener.
- An operator or automation holding admin privileges to run `rabbitmqctl`.
- Separate test passwords prepared per account; never write real passwords into Git, shell history, or logged commands.
- Distinguish the **AMQP path** (typically port 5672/5671 TLS) from the **Management HTTP API/UI** (typically 15672/15671 TLS); ports may vary by configuration.

Create the vhost:

~~~bash
rabbitmqctl add_vhost tags-lab
rabbitmqctl list_vhosts
~~~

A new vhost starts with no permissions for regular accounts, though some clusters configure **default user permissions** upon vhost creation. Always verify empirically instead of assuming every environment matches.

### 5.2. Create Six Users Without Passing Passwords on the Command Line

~~~bash
# add_user without a password argument prompts interactively
# on supported RabbitMQ CLI versions; or use stdin/secret APIs.
rabbitmqctl add_user svc_orders_pub
rabbitmqctl add_user svc_inventory_cons
rabbitmqctl add_user ops_observer
rabbitmqctl add_user ops_policy_manager
rabbitmqctl add_user ops_admin
rabbitmqctl add_user deploy_topology
~~~

In non-interactive automation, use secure password delivery or salted password hashes per RabbitMQ docs—never put `rabbitmqctl add_user user 'secret123'` in command history.

### 5.3. Assign Tags per Role

~~~bash
# Two runtime services and provisioner do not need Management UI:
rabbitmqctl set_user_tags svc_orders_pub
rabbitmqctl set_user_tags svc_inventory_cons
rabbitmqctl set_user_tags deploy_topology

# Three distinct administrative roles:
rabbitmqctl set_user_tags ops_observer monitoring
rabbitmqctl set_user_tags ops_policy_manager policymaker
rabbitmqctl set_user_tags ops_admin administrator

# Displays only USERNAME and TAGS:
rabbitmqctl list_users
~~~

**Important:** `set_user_tags USER TAG...` **replaces the entire existing tag set**, rather than appending a tag. Example:

~~~bash
# Replaces administrator with monitoring — does NOT retain administrator.
rabbitmqctl set_user_tags ops_admin monitoring

# Restore admin role in the LAB vhost after testing:
rabbitmqctl set_user_tags ops_admin administrator

# Remove all tags:
rabbitmqctl set_user_tags svc_orders_pub
~~~

Never practice "downgrading" directly on a live cluster's **only admin account**: you can lock yourself out of the Management API/UI. In labs, always keep a fallback node-admin path.

### 5.4. Grant Vhost/Resource Permissions for Publisher and Consumer

~~~bash
rabbitmqctl set_permissions -p tags-lab svc_orders_pub \
  '^$' '^lab\.orders\.x$' '^$'

rabbitmqctl set_permissions -p tags-lab svc_inventory_cons \
  '^$' '^$' '^lab\.inventory\.q$'
~~~

These permissions apply **within `tags-lab`** and do not alter tags. `svc_orders_pub` can send to `lab.orders.x` without declaring exchanges or reading queues; `svc_inventory_cons` can only read queue `lab.inventory.q`.

### 5.5. Grant Empty Permission Entries for Monitoring/Policymaker/Admin

~~~bash
rabbitmqctl set_permissions -p tags-lab ops_observer \
  '^$' '^$' '^$'

rabbitmqctl set_permissions -p tags-lab ops_policy_manager \
  '^$' '^$' '^$'

rabbitmqctl set_permissions -p tags-lab ops_admin \
  '^$' '^$' '^$'
~~~

Why not skip `set_permissions` altogether? Accounts need a **vhost permission entry** to access the corresponding vhost/resources across management paths, even when the regexes allow zero configure/write/read operations on resources. RabbitMQ officially documents `monitoring` accounts configured with three empty regexes.

**Differences in risk:**

- `ops_observer` with `monitoring` can inspect metrics without publishing/consuming/declaring. `monitoring` still reveals cluster-wide connection/node info, so protect its credentials.
- `ops_policy_manager` can manage policies/parameters on accessible vhosts; via policies it can change TTL, queue limits, DLX, and more. Despite lacking direct `configure` on queues, it is **not** a read-only account.
- `ops_admin` can manage users, vhosts, and ACLs cluster-wide through the management API. It can **rewrite** `^$` to `.*`. Never run services under this account.

### 5.6. Grant Permissions for the Topology Provisioning Workflow

~~~bash
rabbitmqctl set_permissions -p tags-lab deploy_topology \
  '^(lab\.orders\.x|lab\.inventory\.q)$' \
  '^lab\.inventory\.q$' \
  '^lab\.orders\.x$'
~~~

Rationale:

| Operation | Required Resource Permission |
| --- | --- |
| `exchange.declare(lab.orders.x)` | Configure on `lab.orders.x` |
| `queue.declare(lab.inventory.q)` | Configure on `lab.inventory.q` |
| `queue.bind(queue, exchange)` | Write on **queue**, read on **exchange** |

This account carries no tags, yet can declare resources over AMQP. If an app uses dead-letter exchanges or alternate exchanges, **additional permissions** apply during declaration; this lab keeps topology minimal to observe tags and ACLs independently.

### 5.7. Inspect Tags and ACL State

~~~bash
# Tags per user:
rabbitmqctl list_users

# All resource permissions in one vhost:
rabbitmqctl list_permissions -p tags-lab

# Vhosts/regexes granted to each user:
rabbitmqctl list_user_permissions svc_orders_pub
rabbitmqctl list_user_permissions svc_inventory_cons
rabbitmqctl list_user_permissions ops_observer
rabbitmqctl list_user_permissions ops_policy_manager
rabbitmqctl list_user_permissions ops_admin
rabbitmqctl list_user_permissions deploy_topology
~~~

**Never infer AMQP permissions solely from `list_users`.** It reports only usernames and tags. Conversely, `list_user_permissions` cannot replace `list_users` when checking whether a user can open the Management UI. To audit an identity, read **both**.

## 6. Java Client Example: Verifying Permissions Independently of Tags

First, declare the topology as `deploy_topology` in a separate step:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ProvisionLabTopology {
    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing secret: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("tags-lab");
        factory.setUsername("deploy_topology");
        factory.setPassword(required("RMQ_DEPLOY_PASSWORD"));

        try (Connection connection =
                 factory.newConnection("tags-lab-provisioner");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "lab.orders.x", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                "lab.inventory.q", true, false, false, null);
            channel.queueBind(
                "lab.inventory.q", "lab.orders.x", "order.created");
            System.out.println("Topology provisioned");
        }
    }
}
~~~

Note: `set_user_tags deploy_topology` left this account **tagless**, yet `exchangeDeclare`/`queueDeclare`/`queueBind` still succeed with the right ACL. That proves **tags do not govern AMQP resource operations**.

### 6.1. Tagless Publisher Still Sends Messages

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class LabPublisher {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_ORDERS_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing publisher secret");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("tags-lab");
        factory.setUsername("svc_orders_pub");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("tags-lab-publisher");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                "lab.orders.x", "order.created",
                MessageProperties.PERSISTENT_TEXT_PLAIN,
                "ORD-1001".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5000);
            System.out.println("Publish confirmed");
        }
    }
}
~~~

The publisher holds `write` on `lab.orders.x` without the `management` tag. It needs no Management API access to send messages. **Publisher ACK** confirms broker acceptance, not that Inventory wrote to its DB; to detect unroutable messages, add mandatory returns alongside confirms.

### 6.2. Tagless Consumer Still Receives Messages

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class LabConsumer {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RMQ_INVENTORY_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing consumer secret");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(System.getenv()
            .getOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setVirtualHost("tags-lab");
        factory.setUsername("svc_inventory_cons");
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("tags-lab-consumer");
             Channel channel = connection.createChannel()) {
            GetResponse received = channel.basicGet(
                "lab.inventory.q", false);

            if (received == null) {
                System.out.println("Queue is empty");
                return;
            }

            String payload = new String(
                received.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received: " + payload);

            // In real systems, commit idempotent business work
            // before sending ACK.
            channel.basicAck(
                received.getEnvelope().getDeliveryTag(), false);
        }
    }
}
~~~

Here `basicGet(queue, false)` fetches a delivery **unacked**; the consumer sends `basicAck` after processing. Because the account has queue `read`, it works. Do not call `queueDeclare` with this account: it lacks `configure`.

**Exercise goal:** run `ProvisionLabTopology`, `LabPublisher`, and `LabConsumer` with their three credentials; none has a Management UI tag, yet the full AMQP messaging flow succeeds.

## 7. Spring Boot: RabbitTemplate and @RabbitListener Need No User Tags

On Spring Boot 3.x/4.0–4.1, RabbitMQ AMQP 0-9-1 typically uses `spring-boot-starter-amqp`; from Boot 4.2, the starter is `spring-boot-starter-rabbitmq`. Connection config still supplies username/password/vhost:

~~~yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:tags-lab}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    dynamic: false
    listener:
      simple:
        acknowledge-mode: auto
~~~

When running **Orders**, inject `RABBITMQ_USERNAME=svc_orders_pub` and its password; when running **Inventory**, inject `svc_inventory_cons`. Never add `management` or `administrator` just to make `RabbitTemplate`/`@RabbitListener` work.

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrdersService {
    private final RabbitTemplate rabbitTemplate;

    OrdersService(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String orderId) {
        rabbitTemplate.convertAndSend(
            "lab.orders.x", "order.created", orderId);
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class InventoryService {
    @RabbitListener(queues = "lab.inventory.q")
    public void receive(String orderId) {
        // Business transaction must commit before returning.
        System.out.println("Update inventory for " + orderId);
    }
}
~~~

**`spring.rabbitmq.dynamic=false`** disables Boot's auto-configured default `AmqpAdmin` bean, matching runtime accounts lacking `configure`. If code manually registers a `RabbitAdmin`, `Declarables`, or calls `queueDeclare`, `ACCESS_REFUSED` can still occur; separate topology provisioning instead of adding an admin tag to "fix" the error.

Do not confuse Spring's `acknowledge-mode=AUTO` with the broker's `autoAck=true`: Spring's container ACKs after the listener succeeds. Having no Management UI tag has zero impact on that ACK behavior.

## 8. Testing Denied Cases

To prove ACLs work, run both **positive** and **negative** tests using real users against a lab broker/vhost:

| Test | User | Operation | Expected | What It Proves |
| --- | --- | --- | --- | --- |
| A1 | `svc_orders_pub` | `basic.publish` to `lab.orders.x` | Succeeds | Tagless user still has `write` |
| A2 | `svc_orders_pub` | `basic.consume`/`basic.get` from `lab.inventory.q` | `ACCESS_REFUSED` | No queue `read` |
| A3 | `svc_orders_pub` | Declare `lab.orders.x` | `ACCESS_REFUSED` | No exchange `configure` |
| B1 | `svc_inventory_cons` | `basic.get` from `lab.inventory.q` | Succeeds | Tagless user still has `read` |
| B2 | `svc_inventory_cons` | Declare `lab.inventory.q` | `ACCESS_REFUSED` | `read` does not imply `configure` |
| M1 | `ops_observer` | Log into Management UI | Succeeds if plugin/config valid | `monitoring` tag grants UI access |
| M2 | `ops_observer` | `basic.publish` / `basic.get` | `ACCESS_REFUSED` | `monitoring` does not grant AMQP write/read |
| P1 | `ops_policy_manager` | Manage policies in `tags-lab` via UI/API | Succeeds per tag/vhost rights | `policymaker` operates policies |
| P2 | `ops_policy_manager` | `basic.publish` / `basic.get` | Denied | `policymaker` does not grant AMQP ACL |
| D1 | `deploy_topology` | Declare exchange/queue + bind | Succeeds | Tagless user has `configure`/bind |
| G1 | `ops_admin` | Manage users/permissions via Management API | Allowed by `administrator` tag | Admin holds high management rights |
| G2 | `ops_admin` | AMQP publish before editing ACL | Denied per `^$` | Admin tag does not grant `write` automatically |

**Warning on G2:** afterward the admin **can grant itself `write`** using its management rights. Thus `administrator` remains highly sensitive and must never be used as "monitoring-only."

### 8.1. Negative AMQP Operations May Close the Channel

JUnit 5 example against the RabbitMQ lab—never run against production users:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ResourcePermissionsIT {
    @Test
    void publisherWithoutConfigureCannotDeclareExchange()
            throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("tags-lab");
        factory.setUsername("svc_orders_pub");
        factory.setPassword(
            System.getenv("RMQ_ORDERS_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            assertThrows(IOException.class, () ->
                channel.exchangeDeclare(
                    "lab.forbidden.x",
                    BuiltinExchangeType.DIRECT, true));
        }
    }
}
~~~

This is an **integration test skeleton** requiring a running RabbitMQ lab and valid credentials. Asserting `IOException` proves only that the call failed, **not yet** specifically `ACCESS_REFUSED`: a thorough test inspects `ShutdownSignalException`/`AMQP.Channel.Close` for broker reply code **403** while also verifying the connection opened cleanly first. Never let a test pass due to a down broker or wrong password.

When an operation is denied, the broker usually **closes the channel**. Never reuse that failed channel for a subsequent positive publish test. With `basic.publish`, frames send asynchronously; permission errors can arrive as channel shutdowns after the method returns, so never equate "no synchronous exception" with "publish permitted."

### 8.2. Management UI Tests Do Not Replace AMQP Tests

With `ops_observer`:

1. Log into the Management UI and view node statistics and vhost listings permitted by the tag.
2. View queue metadata visible under vhost permissions.
3. Try publishing/getting/declaring a lab resource via the UI; with `^$ ^$ ^$`, those AMQP resource actions should be denied.
4. Try logging into the UI as `svc_orders_pub` (no tag): management plugin access is denied even though Java `basic.publish` succeeds.

When the API returns `401 Unauthorized` or `403 Forbidden`, distinguish **authentication failure**, **insufficient tag**, and **insufficient resource ACL**. Inspect access logs and broker logs; never assume every 403 shares one root cause.

## 9. User Tags Do Not Replace Topic Permissions

Three independent controls:

| Mechanism | Evaluated Against | Example |
| --- | --- | --- |
| User tag | Management UI/HTTP API capability tiers | `monitoring` |
| Resource permission | Exchange/queue names in a vhost | `^lab\.orders\.topic\.x$` for write |
| Topic permission | Routing keys on topic exchanges | `^order\.created$` |

Example **if the app uses a separate topic exchange** `lab.orders.topic.x` rather than the lab's direct exchange:

~~~bash
# First grant resource write on the new topic exchange:
rabbitmqctl set_permissions -p tags-lab svc_orders_pub \
  '^$' '^lab\.orders\.topic\.x$' '^$'

# Next restrict the publisher to routing key order.created only:
rabbitmqctl set_topic_permissions -p tags-lab \
  svc_orders_pub lab.orders.topic.x \
  '^order\.created$' '^$'

rabbitmqctl list_user_topic_permissions svc_orders_pub
~~~

This command targets a **separate** topic exchange topology; it **overwrites** the publisher's prior resource permissions in `tags-lab`, so do not run it while expecting Section 6's direct-exchange test to keep working. `set_permissions` replaces the whole regex trio in the vhost rather than "adding write."

On a topic exchange, resource permissions check the exchange name while topic permissions check the routing key. Topic exchange binding key `order.*` follows AMQP wildcard syntax, which **differs** from regex `^order\.created$`. Never assign a `management` tag expecting the broker to filter routing keys.

## 10. Common Misconceptions

### Misconception 1 — "Holding the `administrator` tag allows publishing to any exchange"

**False for direct AMQP checks.** The user still needs vhost/resource `write` permissions. However, an administrator **can modify permissions via the Management API**, so in a threat model those credentials carry **privilege-escalation capability**. Never assign `administrator` to runtime services even while all three regexes are restricted.

### Misconception 2 — "Without the `management` tag, a Java client cannot connect"

**False.** AMQP connections check credentials and vhost permissions; AMQP operations check resource ACLs. A tagless user can publish and consume normally.

### Misconception 3 — "Monitoring needs `read=.*` on every queue"

**False.** The `monitoring` tag permits viewing statistics in the Management UI/HTTP API, and a vhost permission entry of `^$ ^$ ^$` is RabbitMQ's documented **monitoring-only** setup. Granting `read` on queues can allow **consume, `basic.get`, and `queue.purge`**, violating read-only monitoring.

### Misconception 4 — "The `policymaker` tag only views policies"

**False.** It grants permission to **create/edit/delete** policies and runtime parameters on matching vhosts. Altering TTL or DLX can drop or reroute messages. Enforce change control and dedicated auditing on this account.

### Misconception 5 — "User tags are per-vhost permissions"

**False.** Tags attach to the **user** and define management plugin capabilities. Resource permissions are stored **per vhost**. A `monitoring` user has a degree of global visibility, yet does not gain AMQP permissions across vhosts.

### Misconception 6 — "`rabbitmqctl` runs only under a user with the `administrator` tag"

**Inaccurate.** `rabbitmqctl` is a node-administration CLI running via OS/Erlang distribution control, not an AMQP session checking Management UI user tags. The Management UI/HTTP API has its own authentication and tag-based authorization.

### Misconception 7 — "Queue `read` permission means metadata-only viewing"

**False.** Queue `read` allows consuming messages, and `queue.purge` also checks `read`. When only metrics/metadata are needed, avoid granting `read` and use `monitoring` paired with empty resource regexes.

## 11. Troubleshooting Table

| Symptom | Possible Cause | Check / Resolution |
| --- | --- | --- |
| Java/Spring app publishes fine yet cannot open Management UI | User has no tag | If the app needs no UI, **change nothing**; confirm via `list_users` |
| Monitoring user logs into UI yet `basicGet` fails | Has tag yet `read=^$` | Expected monitoring-only behavior; do not grant `read` unless consuming |
| `administrator` user hits `ACCESS_REFUSED` on `basic.publish` | Lacks resource `write` in vhost | Check `list_user_permissions`; tags do not auto-grant AMQP rights |
| Service has `management` tag yet cannot declare exchange | Missing `configure` on exchange name | Pre-provision topology or grant exact configure regex |
| `policymaker` changes TTL/DLX yet cannot consume queue | Tag allows policy edits; resource `read` is empty | Independent layers; inspect exact access path |
| Newly created user cannot reach AMQP | Missing vhost permission entry | Run `set_permissions -p ...` with minimal regexes |
| Tagless account gets `401/403` from UI | Management plugin requires a tag for UI/API | Check broker/UI logs; do not alter resource read/write unnecessarily |
| Out-of-scope topic routing keys still publish | Resource write vs. topic permission mismatch | Verify `set_topic_permissions` on the **topic exchange** |
| Changing tags did not change resource rights | `set_user_tags` and `set_permissions` are separate | Inspect both `list_users` and `list_permissions` |
| Adding a tag removed old tags | `set_user_tags` replaces all tags | Pass the full desired list of tags |
| ACL changed yet old connection behaves differently | Connection/channel authorization caching | Reconnect, inspect broker logs, re-test on fresh session |
| Read-only consumer can purge queue | `queue.purge` uses `read` permission | Add app/process guardrails; never grant `read` to monitor-only users |
| Admin credentials leaked despite `write/read = ^$` | Can modify ACLs/users via Management API | Treat as high-privilege compromise: revoke, rotate, drop sessions |
| Runtime app lacks `configure` and fails at `RabbitAdmin` startup | Boot/app auto-declaring topology with restricted account | Pre-provision; check `dynamic=false` and custom `RabbitAdmin` beans |

## 12. Security and Governance Checklist

1. **User inventory:** document owner, service, environment, tags, vhosts, `configure/write/read` regexes, and topic permissions.
2. **Service identities:** tagless, holding only required AMQP rights; one account/identity per app and environment.
3. **Monitoring-only:** `monitoring` tag; `^$ ^$ ^$` on observed vhosts per RabbitMQ pattern; never grant queue `read` just for metrics.
4. **Policy automation:** dedicated `policymaker` account, restricted vhosts, change control, and policy reviews.
5. **Administrators:** minimal count, protected by secret manager/TLS/network policies, HTTP API audited, never reused in workloads.
6. **Topology deployment:** dedicated account with `configure` and binding permissions per resource; never default admin inside Spring apps.
7. **Permission tests:** test both allowed and **denied** operations against a test broker across both AMQP and Management API.
8. **Credentials:** rotate periodically, keep plaintext out of source/logs, and close connections during emergency revocations.
9. **Versions/backends:** with LDAP, OAuth 2/JWT, certificates, or custom plugins, verify how the backend supplies tags and resource authorization.
10. **Change audits:** snapshot tags/perms before edits; `set_user_tags` replaces tags and `set_permissions` replaces the whole regex trio in a vhost; read back after changes.

### Revocation and Rollback in the Lab

~~~bash
# Operate only on test users/vhosts; never touch production.
rabbitmqctl set_user_tags ops_observer
rabbitmqctl clear_permissions -p tags-lab ops_observer
rabbitmqctl list_users
rabbitmqctl list_user_permissions ops_observer

# To delete the lab account when finished:
# rabbitmqctl delete_user ops_observer
~~~

**Caution:** `clear_permissions` removes one vhost entry and does not guarantee existing connections drop immediately due to authorization caching. With the internal user database, `delete_user` closes active connections for that user and fits better when revoking leaked credentials; with OAuth/LDAP, also handle revocation in the identity provider/backend.

Changing tags likewise does not require an automatic cluster restart. To verify an updated permission immediately, use a **fresh connection**, inspect results via UI/AMQP and server logs, and never rely on a long-lived session as proof of updated permissions.

## 13. Hands-On Practice

### Exercise A — Two Users with Opposite Privileges

1. Create tagless `svc_orders_pub` with exchange `write`; send `ORD-1001` cleanly via `LabPublisher`.
2. Try logging into the Management UI with that account: plugin access is denied despite AMQP publishing working.
3. Create `ops_observer` with `monitoring` tag and `^$ ^$ ^$`; log into the UI and view node/vhost metrics.
4. Try publishing/consuming as `ops_observer` on a **dedicated lab channel**: receive `ACCESS_REFUSED` despite having a tag.

**Expected outcome:** tagless users can still message; tagged users still have zero AMQP access to ungranted resources.

### Exercise B — Tags Do Not Replace configure/write/read

1. Use tagless `deploy_topology` to create the exchange, queue, and binding.
2. Use `svc_inventory_cons` to fetch one message via `basicGet` and ACK it.
3. Try `queueDeclare` or `exchangeDeclare` with `svc_inventory_cons`: denied for lacking `configure`, not for lacking a management tag.
4. Use `ops_admin` (`administrator` tag, `^$ ^$ ^$`) to attempt a direct AMQP publish before adding permissions: denied.
5. Explain why `ops_admin` remains a dangerous high-privilege identity even though direct AMQP fails.

### Exercise C — Policymaker and Monitoring

1. Log into the UI as `ops_policy_manager` and inspect policy management in `tags-lab`.
2. Log in as `ops_observer`: observe how visibility differs from `policymaker`; never assume both are "read-only."
3. Do not alter TTL/DLX on active queues; if testing policy creation, use a **dedicated test name/pattern in the lab vhost**, verify, and roll back.
4. Document the risk: `policymaker` can alter traffic and retention despite lacking direct AMQP `write`.

### Self-Evaluation Questions

1. Can a user without the `management` tag connect over AMQP? What conditions are required?
2. Why does the `administrator` tag not directly equal `write=.*`, yet still represent high privilege?
3. Does a metrics-only account need `read=.*`? Why or why not?
4. During `queue.bind`, which permissions does the broker check on the queue and exchange?
5. Does `set_user_tags username monitoring` append a tag or replace all tags?
6. Why must an audit check **both `list_users` and `list_user_permissions`**?
7. How do topic permissions differ from user tags and resource permissions?
8. Why can a user holding queue `read` pose a data risk even with only the `management` tag or no tag at all?

**Completion criteria:** given any combination of `user tag + vhost + configure/write/read regex`, predict UI/API and AMQP outcomes **independently**; configure monitoring-only accounts with no message permissions; and identify `administrator`/`policymaker` risks before deployment.

## 14. Official References

- [RabbitMQ — Management Plugin: Access and Permissions](https://www.rabbitmq.com/docs/management): table of `management`, `policymaker`, `monitoring`, and `administrator` tags plus the monitoring-only example.
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control): separating authn/authz, vhosts, resource regexes, and user tags.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_user_tags`, `list_users`, `set_permissions`, `list_permissions`, `list_user_permissions`.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): per-vhost user permissions, soft isolation, and cluster boundaries.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): APIs for managing users, permissions, vhosts, and policies.
- [RabbitMQ — OAuth 2.0 Authentication Backend](https://www.rabbitmq.com/docs/oauth2): tag and resource-scope models with JWTs/identity providers.
- [RabbitMQ — TLS](https://www.rabbitmq.com/docs/ssl): transport security for AMQP and management endpoints.
- [RabbitMQ Java Client — API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `ConnectionFactory`, `basicPublish`, `basicGet`, publisher confirms, and consumer ACKs.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html) and [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitTemplate`, `@RabbitListener`, `RabbitAdmin`, and topology declaration.

> **Key Takeaway:** **Tags answer "what may I do in the Management UI/API?"**, whereas **resource ACLs answer "what may I do with exchanges/queues in a vhost?"** Publishers/consumers **need no tags**, `monitoring` accounts **need no message read rights**, and while `administrator` does not automatically grant AMQP write/read, its management powers let it **alter ACLs**. That is why both layers must be kept minimal and tested **separately**.
