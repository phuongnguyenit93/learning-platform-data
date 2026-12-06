# Virtual Hosts for Environments, Application Groups, and Tenants

> **Chapter:** Security  
> **Scope:** RabbitMQ with AMQP 0-9-1, virtual host authorization, Java/Spring AMQP applications, multi-tenancy, and cluster operations.

## 1. The Problem: Why Does One Broker Need Multiple Independent Spaces?

A company uses RabbitMQ to integrate order, payment, and notification services. Different teams all want to use the queue name `orders.created`, yet their operational needs differ:

- **Development** needs to experiment with events without affecting real orders.
- **Staging** runs integration tests and occasionally purges queues.
- **Production** requires strict access controls, durability, and change management.
- A **multi-tenant** product must prevent tenant A from reading tenant B's messages.
- Independent application teams want to avoid accidentally overwriting each other's exchanges or bindings.

RabbitMQ provides **virtual hosts (vhosts)** to create a **logical isolation** boundary between groups of resources within the same broker or cluster. Exchange and queue names can match across two vhosts while remaining completely separate objects.

**After this lesson, you will be able to:**

1. Explain what a vhost is, what it isolates, and what it does not isolate.
2. Choose a vhost strategy by **environment**, **application group**, or **tenant**.
3. Create vhosts, create service accounts, and grant appropriately scoped `configure`, `write`, and `read` permissions.
4. Configure `spring.rabbitmq.virtual-host` and `CachingConnectionFactory` to connect to the right vhost.
5. Practice two vhosts with identical queue/exchange names that never directly exchange messages.
6. Set connection/queue limits, manage policies, guard against accidental vhost deletion, and monitor per tenant.
7. Recognize when a vhost is not enough and a separate broker/cluster is required for strong isolation.

## 2. What Is a Virtual Host?

A RabbitMQ **virtual host** is a namespace and access-control boundary for AMQP resources:

- Exchanges (including default/predefined exchanges inside the vhost).
- Queues and the messages inside them.
- Bindings between exchanges and queues.
- Connections opened to that vhost.
- User permissions on resource names.
- Policies and certain vhost-scoped limits/configurations.

When establishing **an AMQP 0-9-1 connection**, the client specifies a single vhost. Channels on that connection operate only on resources inside the **selected vhost**. There is no operation to "switch vhost" on an open channel; to access another vhost, open another connection with the corresponding configuration.

```mermaid
flowchart TB
    subgraph CL["Single RabbitMQ cluster"]
        subgraph DEV["vhost: app.dev"]
            DX["orders.events"]
            DQ[("orders.created")]
            DX --> DQ
        end
        subgraph PROD["vhost: app.prod"]
            PX["orders.events"]
            PQ[("orders.created")]
            PX --> PQ
        end
        subgraph TEN["vhost: tenant.alpha"]
            TX["orders.events"]
            TQ[("orders.created")]
            TX --> TQ
        end
    end
    A["Dev connection"] --> DEV
    B["Prod connection"] --> PROD
    C["Tenant Alpha connection"] --> TEN
```

Identical names like `orders.events` or `orders.created` across three vhosts **do not refer to the same exchange or queue**. A message published in `app.dev` is never automatically routed into `app.prod` just because the names match.

**The true identifier is not merely the queue name**, but the pair **(vhost, queue name)**. Similarly, an exchange is uniquely identified within its vhost.

## 3. Logical Isolation vs. Physical Isolation

A vhost is often misunderstood as "a mini RabbitMQ running inside a bigger RabbitMQ." In reality, a vhost **does not** create dedicated nodes, disks, CPUs, processes, or networks.

| Aspect | What a Vhost Provides | What a Vhost Does Not Provide |
| --- | --- | --- |
| Queue/exchange names | Separate namespace; identical names across vhosts allowed | Cross-vhost namespace with automatic message routing |
| Access control | Users need permissions in the **corresponding vhost** | Strong isolation against malicious high-privilege users |
| Messages | Queues and messages belong to a specific vhost | Dedicated physical storage/disks per tenant |
| Policies | Policies apply within the designated vhost | Hard guardrails guaranteeing one vhost never impacts another |
| Operations | Per-vhost statistics and limits for certain resource types | Completely independent performance SLAs across tenants |
| Broker outages | Logical grouping of resources | Immunity from shared outages when a node/cluster goes down |

**Important security point:** RabbitMQ refers to vhosts + permissions + limits as **soft isolation**. Every vhost in the same cluster still shares CPU, RAM, disk, and the metadata store; one overloaded workload can trigger memory/disk alarms or flow control affecting other workloads. For **mutually untrusted tenants** or strict performance/security isolation requirements, consider **separate clusters** rather than just adding vhosts.

Vhosts prevent confusion and scope permissions across cooperative teams, but they are not a sandbox against every kind of resource abuse.

## 4. Three Vhost Partitioning Strategies

### 4.1. By Environment: dev, test, staging, and production

Example naming:

```text
commerce.dev
commerce.test
commerce.staging
commerce.prod
```

| Goal | Benefit | Watch-Out |
| --- | --- | --- |
| Dedicated dev queues | Devs can test topology/TTL/retry without touching prod queues | Dev still shares cluster resources on a shared broker |
| Dedicated test queues | Avoids purging other integration data | Never give test accounts permissions on prod |
| Staging mirrors production | Validates bindings/schemas before rollout | If on the same cluster, load tests can impact production |
| Dedicated prod permissions | Reduces misconfiguration/accidental reads | Critical production should generally reside on a separate cluster from non-prod |

**Separate vhosts do not replace separate clusters for production.** For critical workloads, separating clusters by environment is generally safer, and you can still use multiple vhosts **within** each cluster.

### 4.2. By Application Group or Bounded Context

Example within a single environment:

```text
prod.orders
prod.payments
prod.notifications
```

Useful when each team owns its own topology, deployment schedule, retry queues, DLQs, and access permissions. In return, services that need to send messages **directly** across exchanges become more complex when placed in two different vhosts.

If `OrderService` publishes to an exchange in `prod.orders` while `NotificationService` connects only to `prod.notifications`, exchanges and queues in two vhosts **cannot bind directly** to each other. You need a forwarding component connected to both vhosts, or RabbitMQ Shovel, or else place integrating services in a shared vhost when isolation requirements allow.

**Decision rule:** If multiple services share a common event contract and require direct binding-based routing, placing them in the **same vhost with restricted resource permissions** is often simpler and cleaner than creating a vhost per service.

### 4.3. By Tenant

Example:

```text
tenant.alpha
tenant.beta
tenant.gamma
```

Appropriate when queues, policies, permissions, and resource lifecycles must be separated per customer. For instance, tenants Alpha and Beta can both have `invoice.events` while never consuming each other's messages.

However, **vhost-per-tenant is not the default choice for every SaaS**:

- Each tenant adds metadata, queues, bindings, connections, and operational overhead.
- Creating many vhosts simultaneously is a cluster-wide operation with cost.
- Monitoring, backup/restore, and provisioning must scale as tenant count grows.
- Resource limits must be enforced because tenants still share the cluster.
- If tenants do not trust one another, use hard isolation with separate clusters/locations when requirements demand it.

With dozens or hundreds of cooperative tenants, vhost-per-tenant may work once limits are tested. At very large tenant scales, a **shared vhost with partitioned queues/routing keys, ACLs, and strict application enforcement**—or a different broker architecture—may fit better, though data-leak risk and complexity must be evaluated rather than merely optimizing vhost count.

## 5. Choosing a Vhost Design: Decision Matrix

| Scenario | Typically Reasonable Split | Reason |
| --- | --- | --- |
| Local development | Dedicated broker/container, arbitrary test vhosts | Easy to reset, zero risk to prod |
| Dev and prod sharing a broker due to budget | Minimum **separate vhosts and accounts**; plan broker split soon | Reduces config mistakes, does not eliminate noisy neighbors |
| Two services binding to a shared exchange | **Same vhost**, separate read/write/configure permissions | No cross-vhost bridge needed |
| Two bounded contexts with little overlap and separate ops teams | Separate vhosts | Reduces resource and permission conflicts |
| Tenants with separate data and operational mix-up risk | Vhost-per-tenant + service accounts + limits | Separate namespaces, ACLs, and observability |
| Tenants requiring strong isolation or untrusted tenants | Dedicated cluster per tenant or tenant tier | Vhost soft isolation is insufficient |
| Load/chaos testing workloads | Dedicated test cluster | Tests can exhaust broker resources |
| Strict regulatory/data-compliance environments | Consider separate clusters/networks/storage/keys | Vhosts do not replace physical separation |

Vhost boundaries should follow **trust boundaries and data flows**, not simply microservice count. An organization can combine all three levels: clusters by environment, vhosts by bounded context, and accounts/permissions by tenant.

## 6. How Are Users and Permissions Organized?

RabbitMQ maintains **user accounts at the broker/cluster level**, while resource permissions are granted **per vhost**. A username can hold permissions in multiple vhosts, yet **does not automatically hold permissions in every vhost** merely because the account exists.

A new vhost is typically created with default exchanges and **no permissions granted to any user**. Permissions must be granted before applications can connect to that vhost.

In RabbitMQ, a standard permission entry is a trio of **regular expressions**:

| Permission | Primary Effect | Example |
| --- | --- | --- |
| `configure` | Declare/delete queues and exchanges; compatible structural changes | `^orders\..*$` |
| `write` | Publish to exchanges; certain binding and dead-letter operations require extra resource rights | `^orders\.events$` |
| `read` | Consume/get from queues; certain binding and exchange-reference permissions | `^orders\.created$` |

**Guiding examples:**

- A publisher sending to exchange `orders.events`: usually needs **write** on that exchange name.
- A consumer reading queue `orders.created`: usually needs **read** on that queue name.
- A deployment agent declaring queues/exchanges/bindings: needs **configure** plus auxiliary rights matching the exact AMQP operations; for instance, `queue.bind` involves **write on the queue** and **read on the exchange**.
- Grant `configure` only to workloads that must self-declare topology—never broadly to every publisher/consumer.

Regex `.*` permits every resource **within the target vhost**; `^$` matches no normal resource name and is commonly used to **grant no permission** in that slot. For the default exchange, RabbitMQ uses the name `amq.default` during permission checks, so publishers sending to the empty exchange name require an ACL designed specifically for that case.

**Note:** User tags such as `administrator` or `management` affect Management UI/API capabilities and differ from resource ACLs. Never treat tags as a substitute for granting exact `configure/write/read` permissions in a vhost.

## 7. CLI Practice: Creating Two Vhosts and Two Separate Accounts

Commands in this section are **intended only for local RabbitMQ or a test broker** and require administrative privileges. Never run them casually against production or shared vhosts.

### 7.1. Start a Test RabbitMQ Instance

```bash
docker run -d --name rabbit-vhost-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

If those ports are already in use on your machine, adjust host port mappings and Java configuration accordingly. Do not use the default `guest` password outside local environments; by default RabbitMQ also restricts `guest` from remote connections.

### 7.2. Create Two Vhosts

```bash
docker exec rabbit-vhost-lab rabbitmqctl add_vhost "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl add_vhost "lab-orders-b"

docker exec rabbit-vhost-lab rabbitmqctl list_vhosts name
```

Next, create two accounts **interactively so passwords do not leak into shell history**:

```bash
docker exec -it rabbit-vhost-lab rabbitmqctl add_user "lab-app-a"
docker exec -it rabbit-vhost-lab rabbitmqctl add_user "lab-app-b"
```

For each command, the RabbitMQ CLI can prompt interactively for a password. In CI, use a provisioning/secret manager mechanism or proper password hashes—**never place plaintext passwords in Git or command history**.

### 7.3. Grant Each Account Permissions in Exactly One Vhost

To keep the Java topology-creation lab simple, grant all three permissions **only within each account's respective vhost**:

```bash
docker exec rabbit-vhost-lab rabbitmqctl set_permissions \
  -p "lab-orders-a" "lab-app-a" ".*" ".*" ".*"

docker exec rabbit-vhost-lab rabbitmqctl set_permissions \
  -p "lab-orders-b" "lab-app-b" ".*" ".*" ".*"

docker exec rabbit-vhost-lab rabbitmqctl list_permissions -p "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl list_permissions -p "lab-orders-b"
```

These are **broad permissions for lab convenience** inside two isolated vhosts. Production must separate provisioning accounts from runtime accounts and narrow permissions using regexes as shown next.

**Expected:** `lab-app-a` has no access to vhost `lab-orders-b`; `lab-app-b` cannot enter `lab-orders-a`. Identically named queues on both sides remain separate queues.

## 8. Least Privilege: Separating Publisher, Consumer, and Topology Administrator

In a production environment assuming vhost `prod.orders`, a sound model typically looks like:

| Principal | `configure` | `write` | `read` | Rationale |
| --- | --- | --- | --- | --- |
| `orders-topology-deployer` | Managed resources only | As needed for binds/policies | As needed for binds/policies | Declares topology during deployment |
| `orders-publisher` | None | Permitted publish exchanges | None | Cannot delete queues or read data |
| `orders-consumer` | None | None, unless workflow needs specific reply/DLQ | Permitted consume queues | Cannot alter bindings/topology |
| `ops-monitor` | Monitoring-role permissions | None | Monitoring visibility per admin model | Observes without becoming a publisher |

Example ACL commands for runtime accounts **on an already-provisioned vhost**:

```bash
# Create accounts via a secure administrative workflow before running these commands.
rabbitmqctl set_permissions -p "prod.orders" "orders-publisher" \
  '^$' '^orders\.events$' '^$'

rabbitmqctl set_permissions -p "prod.orders" "orders-consumer" \
  '^$' '^$' '^orders\.created$'

rabbitmqctl list_permissions -p "prod.orders"
```

This is only the minimal configuration for a **publish-only producer** and a **consume-only consumer**. If the application:

- Uses `RabbitAdmin` to self-declare queues/exchanges/bindings;
- Creates temporary reply queues for RPC;
- Publishes failed messages to a separate exchange;
- Configures a DLX/alternate exchange requiring extra permission checks;

then add specific permissions accordingly. Never default to granting `.*` across the board.

**Spring Boot note:** When `RabbitAdmin` auto-declaration is enabled and the application defines `Queue`, `Exchange`, and `Binding` beans, a runtime account with only publish/consume permissions can encounter `ACCESS_REFUSED` during topology declaration. You have two choices: pre-provision topology with a separate account and keep runtime restricted, or grant exact `configure` permissions if the application truly owns its topology. Do not mix the two approaches inadvertently.

## 9. Connecting Spring Boot to the Right Vhost

With Spring Boot and RabbitMQ AMQP 0-9-1, the application configures the vhost via `spring.rabbitmq.virtual-host`.

Example `application-dev.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: lab-orders-a
    username: lab-app-a
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 30s
```

In another environment (such as another tenant or staging), change **vhost + credentials + endpoint** according to the granted configuration:

```yaml
spring:
  rabbitmq:
    host: rabbit-staging.internal.example
    port: 5672
    virtual-host: commerce.staging
    username: commerce-staging
    password: ${RABBITMQ_PASSWORD}
```

These staging hostnames and accounts are examples only, not real resources. Production requires TLS/mTLS or appropriate transport security; vhosts **do not encrypt TCP traffic** and do not replace TLS or network ACLs. Vhost names should not contain secrets.

You can use the same exchange, routing key, and queue names in code across multiple environments when **each environment has its own vhost**. Attempting to connect to a different vhost without permissions fails connection opening; it never silently falls back to `/` or to an identically named queue in another environment.

### 9.1. When Using an AMQP URI

An AMQP URI also encodes the vhost, for example:

```text
amqp://user:password@localhost:5672/lab-orders-a
```

The default vhost `/` is a slash character that must be properly encoded in the URI path (typically `%2F`). Do not improperly mix `spring.rabbitmq.addresses` with `host/port/virtual-host` properties and assume both always take effect together; consult your Spring Boot version's documentation and verify which vhost the connection actually enters.

**Avoid leaking credentials:** never log raw AMQP URIs containing usernames/passwords, never hardcode passwords in deployment docs, and never use `guest/guest` as a production configuration.

## 10. Java/Spring AMQP: Two Connections for Different Vhosts

If a component genuinely must access two vhosts, use **two connection factories** or a carefully designed routing connection factory. Never attempt to switch a single `Channel` between two vhosts.

The Java code below runs against the **lab broker**, using the two accounts provisioned in Section 7. It creates **identically named** topologies in both vhosts and demonstrates that messages never cross the boundary:

```java
import java.util.Objects;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class VhostIsolationDemo {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.created";
    private static final String KEY = "order.created";

    static CachingConnectionFactory connect(
            String vhost, String username, String password) {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");
        factory.setPort(5672);
        factory.setVirtualHost(vhost);
        factory.setUsername(username);
        factory.setPassword(Objects.requireNonNull(password));
        return factory;
    }

    static void declareTopology(CachingConnectionFactory factory) {
        RabbitAdmin admin = new RabbitAdmin(factory);
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE).build();
        admin.declareExchange(exchange);
        admin.declareQueue(queue);
        admin.declareBinding(
                BindingBuilder.bind(queue).to(exchange).with(KEY));
    }

    public static void main(String[] args) throws Exception {
        CachingConnectionFactory a = connect(
                "lab-orders-a", "lab-app-a",
                System.getenv("LAB_APP_A_PASSWORD"));
        CachingConnectionFactory b = connect(
                "lab-orders-b", "lab-app-b",
                System.getenv("LAB_APP_B_PASSWORD"));

        try {
            declareTopology(a);
            declareTopology(b);

            RabbitTemplate templateA = new RabbitTemplate(a);
            RabbitTemplate templateB = new RabbitTemplate(b);

            templateA.convertAndSend(EXCHANGE, KEY, "from-A");

            Object inB = templateB.receiveAndConvert(QUEUE, 500);
            Object inA = templateA.receiveAndConvert(QUEUE, 3_000);

            if (inB != null || !Objects.equals(inA, "from-A")) {
                throw new AssertionError(
                        "Unexpected cross-vhost routing or test state");
            }
            System.out.println("PASS: same names, distinct vhosts");
        } finally {
            a.destroy();
            b.destroy();
        }
    }
}
```

**Expected in a fresh lab environment with empty queues:** `templateA` reads `from-A` from `lab-orders-a`; `templateB` receives no message from `lab-orders-b`. Both queues share the name `orders.created` yet belong to distinct vhosts.

**Experiment limitations:** Because `RabbitAdmin` declares topology in code, both lab accounts currently hold `configure/write/read = .*` in their respective vhosts. Never grant such broad permissions to production runtime services. Also, if you rerun the sample when queue B already contains leftover messages, the negative assertion becomes unreliable; use clean test vhosts/queues and never purge shared queues.

**Correctness note:** Calling `receiveAndConvert` is a destructive read that mutates queue state (the broker delivers and the template consumes/acks the message). It is not a non-destructive "peek." Run it only against test vhosts/queues that you own.

## 11. Giving One User Access to Two Vhosts Does Not Merge Them

Technically, the same RabbitMQ user can be granted permissions in both `lab-orders-a` and `lab-orders-b`. That user must still open **separate connections** to operate in each vhost.

```text
user = integration-bridge
  connection #1 -> vhost: lab-orders-a -> consume queue A
  connection #2 -> vhost: lab-orders-b -> publish exchange B
```

Two points apply here:

1. **Permissions granted to `integration-bridge` are broader** because it can read and write across two spaces by intentionally holding two connections. Protect its credentials and audit the bridge.
2. RabbitMQ **does not offer a direct binding** connecting an exchange in vhost A to a queue in vhost B. Forwarding requires an explicit application bridge or a tool such as RabbitMQ Shovel.

```mermaid
flowchart LR
    A[("Queue in vhost A")] -->|"consume + ACK per policy"| BR["Bridge (2 connections)"]
    BR -->|"republish, confirms"| B{{"Exchange in vhost B"}}
    B --> C[("Queue in vhost B")]
```

A bridge must define clear strategies for publisher confirms, source ACKs, retries, duplicates, loops, and DLQs. Never ACK the source message before ensuring the event has been durably forwarded to the required extent. If at-least-once delivery across vhosts is required, the bridge still needs idempotency because lost confirmations can produce duplicates.

## 12. Setting Resource Limits per Vhost

RabbitMQ supports **vhost limits**, such as maximum connections and maximum queues, to reduce the risk of one group overusing specific resources. Example on the **lab broker**:

```bash
docker exec rabbit-vhost-lab rabbitmqctl set_vhost_limits \
  -p "lab-orders-a" '{"max-connections":25,"max-queues":200}'

docker exec rabbit-vhost-lab rabbitmqctl list_vhost_limits -p "lab-orders-a"
```

Depending on the version, CLI/Management API options allow setting or viewing limits by key; check documentation for your exact RabbitMQ release.

| Limit / Control | Controls | Does Not Replace |
| --- | --- | --- |
| `max-connections` | Caps total open connections to the vhost | QoS/prefetch, messages-per-second rate limits |
| `max-queues` | Caps number of queues created in the vhost | Per-queue size limits, message TTL |
| Queue length / `max-length-bytes` | Caps per-queue backlog via policies/arguments | Isolated total RAM/CPU per tenant |
| Consumer prefetch | Caps unacked messages per consumer | CPU/RAM quotas for a vhost |
| Flow control / resource alarms | Protects broker under memory/disk pressure | Absolute performance isolation SLAs |

**Do not treat these two limits as comprehensive quotas.** A tenant with few queues that publishes rapidly or holds large messages can still pressure shared resources. Vhost-per-tenant designs must combine queue policies, publisher rate controls, resource alarms, capacity planning, and cluster-wide monitoring.

On a cluster serving many tenants, you can configure default limits for vhost naming patterns to avoid forgetting limits during new provisioning. Still, suitable limits depend on load and node/quorum queue layout.

## 13. Policies and Topology Configuration per Vhost

RabbitMQ policies are managed within **one vhost** and select resources by regex. Two vhosts with identical queue names can still have different policies.

Example on the lab broker:

```bash
docker exec rabbit-vhost-lab rabbitmqctl set_policy \
  -p "lab-orders-a" "lab-ttl" '^orders\.' \
  '{"message-ttl":60000}' --apply-to queues

docker exec rabbit-vhost-lab rabbitmqctl list_policies -p "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl list_policies -p "lab-orders-b"
```

In this example, the policy on `lab-orders-a` does not apply to `lab-orders-b`. Keep in mind, however, that RabbitMQ applies precedence rules across client `x-arguments`, user policies, and operator policies depending on the attribute; adding a policy does not necessarily override hardcoded arguments.

**Default queue type (DQT)** can also be defined at the vhost level. For example, vhost A can default new queues to quorum while vhost B defaults to classic. Changing DQT **does not convert** existing queues to the new queue type. Moving classic → quorum requires a migration plan; do not rely on setting DQT and redeclaring the same queue name.

Each vhost maintains its own queues, bindings, and policies while **sharing the same cluster**. If many vhosts define quorum queues, their replicas/leaders still draw resources from the same pool of RabbitMQ nodes.

## 14. Tenant Authorization: Where Does the Real Boundary Lie?

In a SaaS architecture, two authorization layers typically exist:

1. **RabbitMQ-level permissions:** which service account may connect to a vhost and publish/consume which resources.
2. **Application-level authorization:** which tenant may call which API, which tenant owns an event payload, and whether the service is permitted to process it.

Vhosts do not replace the second authorization layer. A backend service holding credentials to read all tenant queues must still validate and enforce tenant ownership at the business layer.

To prevent cross-tenant data leaks:

- Never share administrative credentials across tenants.
- Give service accounts the exact vhost and minimal resource permissions required.
- Create queues/exchanges by explicit contract; never accept arbitrary `replyTo` destinations from untrusted sources.
- Include `tenantId`/`eventId` in message envelopes; verify the tenant upon receipt and before writing to DB or calling downstream services.
- Protect secrets, TLS, network policies, and audit logs.
- Prevent one tenant from declaring bindings to sensitive exchanges via ACLs; review permissions for `queue.bind` and related exchanges.
- For mutually untrusted tenants or strict legal/data-residency requirements, consider **dedicated clusters, infrastructure, and encryption keys**.

**Note:** RabbitMQ user-permission regexes restrict **resource names**, not message contents. A `read` permission on a queue holding messages for multiple tenants does not filter out messages belonging to only one tenant. If tenants are multiplexed by routing key into a single queue, RabbitMQ cannot stop a consumer from reading another tenant's messages using queue ACLs alone.

## 15. Deleting a Vhost and Changing Isolation Strategies

Deleting a virtual host is a **destructive** operation: RabbitMQ deletes all queues, exchanges, bindings, policies, and permissions in that vhost along with associated data. Accordingly:

- Never treat `delete_vhost` as a command to "disconnect users."
- Before deletion, verify the exact vhost, owner, environment, queue depth, unacked count, DLQs, and data retention/migration plan.
- Never run wildcard cleanup scripts deleting every vhost starting with `test` without an ownership registry and dry run.
- To rename/move a vhost, create the new vhost and plan topology/message migration and publisher/consumer cutover. The broker has no command to rename a vhost in place while preserving all state.
- For critical production vhosts, RabbitMQ versions supporting **deletion protection** offer vhost-level safeguards against accidental deletion.

Reference commands **only in a lab environment and after confirming no data needs to be kept**:

```bash
# Inspect before making changes; do not apply blindly to production vhosts:
docker exec rabbit-vhost-lab rabbitmqctl list_queues \
  -p "lab-orders-a" name messages_ready messages_unacknowledged

# Only when certain this is a test vhost that you own:
docker exec rabbit-vhost-lab rabbitmqctl delete_vhost "lab-orders-a"
```

Vhost creation is also a cluster-wide configuration operation with cost; continuously creating thousands of vhosts can increase provisioning latency. On large platforms, manage vhost lifecycles via IaC, definitions import, rate limiting, and scheduled cleanup—never spin up a new vhost per HTTP request.

## 16. Observing and Troubleshooting Vhost Connection Issues

| Symptom | Common Cause | Check / Action |
| --- | --- | --- |
| Right username/password yet cannot connect | Missing vhost permissions or wrong vhost name | `list_vhosts`, `list_user_permissions`, `list_permissions -p` |
| Dev publishes yet staging receives nothing | Two apps on different vhosts or clusters | Log/metric connection `vhost` and endpoint |
| Right queue name yet `NOT_FOUND` | Queue exists only in another vhost | Check connection's vhost and that vhost's topology |
| Spring `RabbitAdmin` throws `ACCESS_REFUSED` | Runtime user lacks `configure`/binding permissions | Separate provisioning or grant exact permissions |
| Consumer cannot read queue | Missing `read` on queue name | Check regex and queue name |
| Publisher throws permission error | Missing `write` on exchange or unauthorized default exchange | Check exchange and ACL |
| Tenant A affects Tenant B's latency | Soft isolation: shared CPU/RAM/disk | Limit load, monitor metrics, consider separate cluster |
| App suddenly cannot open new connections | Hit vhost `max-connections` or node limit | `list_vhost_limits`, connection count |
| Queue creation rejected as tenants grow | Hit `max-queues` or cluster limit | Measure queue count and plan capacity |
| Vhost loses queues after cleanup | Vhost deleted or resources deleted by mistake | Audit admin actions; check backups/definitions |

Diagnostic commands for the **lab broker**:

```bash
docker exec rabbit-vhost-lab rabbitmqctl list_vhosts name
docker exec rabbit-vhost-lab rabbitmqctl list_user_permissions "lab-app-a"
docker exec rabbit-vhost-lab rabbitmqctl list_permissions -p "lab-orders-a"
docker exec rabbit-vhost-lab rabbitmqctl list_queues \
  -p "lab-orders-a" name messages_ready messages_unacknowledged consumers
docker exec rabbit-vhost-lab rabbitmqctl list_connections user vhost state
```

Some permission changes require reconnecting connections/channels to take effect because RabbitMQ caches permission check results. Do not confuse vhost/permission failures with pure networking failures; adding aggressive retries will not fix missing ACLs.

**Per-vhost and cluster-wide monitoring:** per-vhost metrics identify which tenant is building a backlog, yet you still need memory/disk alarms, flow control, connection/channel counts, and cluster-wide health to catch cross-vhost interference.

## 17. Verified Hands-On Labs

### Exercise A — Two Vhosts with Identical Queue Names

1. On RabbitMQ lab, create `lab-orders-a` and `lab-orders-b`.
2. Create two accounts, each permitted in only one vhost.
3. Run `VhostIsolationDemo`, ensuring queues start empty.
4. Publish `from-A` to `orders.events` in A.
5. Verify `orders.created` in A receives the message while B does not.

**Pass criteria:** Distinguish `(vhost A, orders.created)` and `(vhost B, orders.created)` as two distinct queues even when sharing the same node and port.

### Exercise B — Verifying Deny-by-Default Across Vhosts

1. Using `lab-app-a` credentials, attempt to connect to `lab-orders-b`.
2. Observe the broker rejecting the connection because no permission was granted.
3. Verify `lab-app-a` still works in `lab-orders-a`.
4. Do not alter permissions just to "make the test pass"; document the authn/authz reason.

**Pass criteria:** A user created in the cluster is not granted access to every vhost by default.

### Exercise C — Runtime Publish-Only Producer

1. Create a publisher account in a test vhost with `configure=^$`, `write` on one exchange only, and `read=^$`.
2. Publish to the permitted exchange and verify broker receipt/routing.
3. Try publishing to another exchange, reading a queue, and declaring a new queue.
4. Verify out-of-scope operations are rejected; never run this test on real environments.

**Pass criteria:** Explain why publish-only services normally do not need permissions to declare/delete topology.

### Exercise D — Policies Scoped to a Single Vhost

1. Set a `message-ttl` policy on `lab-orders-a`.
2. Verify `lab-orders-b` does not inherit that policy.
3. Observe the effective TTL if a queue also specifies a hardcoded `x-message-ttl`.
4. Clean up the lab policy after testing.

**Pass criteria:** Understand policy scoping and precedence without confusing identically named resources.

### Exercise E — Containing Noisy Neighbors

1. Set a small `max-queues` limit on lab vhost A.
2. In the test environment, create queues up to the limit and attempt one more.
3. Verify vhost B has its own quota while observing cluster metrics still share physical resources.
4. Never run load/chaos tests on a production broker to measure cross-vhost impact.

**Pass criteria:** Distinguish queue/connection quotas from full physical resource isolation.

### Exercise F — Integration Design Across Two Bounded Contexts

1. Diagram `prod.orders` and `prod.notifications`.
2. Explain why a direct exchange in Orders cannot bind directly to a Notifications queue in another vhost.
3. Propose either a bridge or keeping both services in one vhost with narrow ACLs.
4. Describe confirms, ACKs, retries, and idempotency if using a bridge.

**Pass criteria:** Do not assume cross-vhost routing happens automatically.

### Exercise G — Tenants and Choosing Hard Isolation

1. Suppose 20 trusted internal tenants share a cluster; propose vhosts, accounts, policies, and limits.
2. Suppose an external untrusted tenant has unpredictable workloads and strict security requirements; evaluate a separate cluster.
3. List which resources remain shared under vhost-per-tenant.
4. Design monitoring for queue depth, unacked counts, CPU, RAM, disk alarms, and resource limits.

**Pass criteria:** Recognize vhost soft isolation and when infrastructure separation is warranted.

## 18. Self-Check Questions

1. Can an AMQP connection switch vhosts mid-session using `queue.declare`?
2. Does queue name `orders.created` across two vhosts represent the same queue?
3. Does a vhost provide logical isolation or CPU/RAM/disk isolation?
4. Why should production be separated from development on distinct clusters whenever possible?
5. When should you split by bounded context vs. keep services in the same vhost?
6. Can an exchange in vhost A be bound directly to a queue in vhost B?
7. Why does a newly created vhost normally reject service accounts right away?
8. How do `configure`, `write`, and `read` differ in purpose?
9. Which permission does a producer publishing only to `orders.events` need?
10. Why can `RabbitAdmin` in Spring cause a publish-only runtime account to receive `ACCESS_REFUSED`?
11. Does giving one user access to two vhosts cause messages to move between them automatically?
12. Why does `set_permissions -p prod.orders ...` not grant permissions in `prod.payments`?
13. Why does vhost-per-tenant not fully protect against a malicious tenant?
14. Do `max-connections` and `max-queues` block a tenant from publishing too many bytes per second?
15. Does changing a vhost's DQT automatically convert existing classic queues into quorum queues?
16. What happens if you delete a vhost whose queues still hold messages?
17. Why should `guest/guest` or admin credentials never be used as production application accounts?
18. How do you verify a dev app cannot accidentally connect to the production vhost?
19. If you update an ACL yet the app keeps failing, why examine permission caches and reconnecting?
20. When would you choose a separate cluster instead of adding another vhost?

## References

- [RabbitMQ — Virtual Hosts: Logical Separation, Tenant Isolation, Client Connections](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Resource Limits and Timeouts](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — Queues and Queue Lifecycles](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — RabbitMQ CLI Tool: rabbitmqctl](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [Spring Boot — AMQP 0-9-1 RabbitMQ Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
