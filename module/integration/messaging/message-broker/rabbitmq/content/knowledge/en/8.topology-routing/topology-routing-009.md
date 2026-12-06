# Managing Topology: Application-Declared or Infrastructure-Provisioned in RabbitMQ?

## 1. Objective and Problem Statement

In an asynchronous messaging system, **RabbitMQ topology** is the set of resources and routing relationships that guide messages from publishers to the right consumers. When deploying microservices, development teams often face a question:

> Who should create exchanges, queues, bindings, and policies: the Java/Spring AMQP application itself at startup, or infrastructure via a configuration/IaC pipeline before the application runs?

There is no single answer fitting every case. The difference lies in **ownership, lifecycle, deployment scale, change control, and recovery**.

This lesson belongs to the **Topology and Routing** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. Examples use AMQP 0-9-1 and RabbitMQ Java client/Spring AMQP; topology decisions underpin publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

After this lesson, you will be able to:

1. Distinguish **application-declared topology**, **infrastructure-provisioned topology**, and **hybrid models**.
2. Identify who owns exchanges, queues, bindings, policies, and AMQP permissions.
3. Describe declaration idempotence, `PRECONDITION_FAILED` errors, and drift risks.
4. Order provisioning so publishers do not emit events before required routing paths exist.
5. Write Java client and Spring AMQP examples for both strategies.
6. Design pipelines for topology changes, queue type/name migrations, rollbacks, and monitoring.
7. Choose the right management model for labs, small services, multi-team microservices, and controlled production environments.

> **Scope limit:** This lesson focuses on **AMQP 0-9-1** topology. Corresponding APIs and attributes for the Stream Protocol, AMQP 1.0, and MQTT differ; do not treat them as completely equivalent declarations.

## 2. What Is Topology and Why Manage It?

Minimal topology includes:

- **Exchange:** receives publishes and selects routing paths; e.g., `orders.events` (topic exchange).
- **Queue:** holds and delivers messages; e.g., `billing.order-created.q`.
- **Binding:** rule connecting an exchange to a queue with a routing key; e.g., `orders.created`.
- **Vhost:** isolated namespace for resource names and access permissions; e.g., `/shop-prod`.

Related mechanisms systems typically must also manage:

- **Queue type:** classic or quorum, determined at declaration.
- **Durability and lifecycle:** durable, auto-delete, exclusive.
- **Queue arguments/policies:** TTL, max-length, dead-letter exchange, appropriate delivery limits.
- **Users, permissions, limits:** `configure`, `write`, `read`, connection/channel limits.
- **Runtime configuration, TLS, secrets, cluster/backup:** usually infrastructure responsibilities, not per-message publisher concerns.

Example:

```mermaid
flowchart LR
    O["Order Service<br/>publisher"] -->|"exchange=orders.events<br/>routingKey=orders.created"| X["Topic exchange<br/>orders.events"]
    X -->|"binding orders.created"| B["Queue<br/>billing.order-created.q"]
    X -->|"binding orders.created"| A["Queue<br/>audit.order-created.q"]
    B --> BC["Billing consumer(s)"]
    A --> AC["Audit consumer(s)"]
    B -. "dead-letter on error" .-> DLX["Billing DLX"]
    DLX --> DLQ["billing.order-created.dlq"]
```

**One event, multiple subscribers:** If Billing and Audit must both receive every event, each group needs its **own queue** with matching bindings. If two Billing replicas share processing work, they normally consume from the **same queue** as competing consumers.

**Do not confuse publish conditions with processing success:** An exchange existing does not mean queues exist; queues existing does not guarantee correct bindings; a broker-confirmed publish does not mean consumers processed it. Topology is the transport graph, while reliability also requires confirms, returns, ACKs, persistence, and idempotency.

## 3. Two Primary Strategies

### 3.1. Application-Declared Topology

When an application starts up or opens an AMQP connection, it executes calls such as:

```text
exchange.declare("orders.events", type=topic, durable=true)
queue.declare("billing.order-created.q", durable=true, exclusive=false)
queue.bind("billing.order-created.q", "orders.events", "orders.created")
basic.consume("billing.order-created.q")
```

In the Java client, these commands run directly on a `Channel`. In Spring AMQP, `Exchange`, `Queue`, and `Binding` beans can be auto-declared by `RabbitAdmin` when a connection opens.

**Pros:**

- Easy for local/dev/test; cloning the app against an empty broker creates the topology.
- Service code and config live together; feature changes can evolve alongside binding/queue changes.
- Ideal for **session-temporary** resources such as anonymous/exclusive reply queues.
- Can recreate missing topology in certain situations if recovery is configured and permissions allow.

**Cons/Risks:**

- Runtime services must hold `configure` permission and sometimes binding permissions beyond message processing needs.
- Multiple replicas may declare concurrently; inconsistent arguments cause startup errors.
- Setting queue policies in code can hardcode `x-arguments` that are hard to tune operationally.
- If a publisher also declares consumer queues, the publisher becomes coupled to other services' internal topology.
- Harder to control **deployment order** when a publisher starts before subscribers/bindings exist.
- If apps unexpectedly "fix" topology, drift against documentation/IaC can be masked.

### 3.2. Infrastructure-Provisioned Topology

A platform pipeline or operations team creates exchanges, queues, bindings, vhosts, policies, and permissions before deploying applications. Tools may include:

- RabbitMQ **definitions import** (JSON definitions).
- RabbitMQ HTTP Management API or `rabbitmqadmin`.
- `rabbitmqctl` for supported operations.
- Terraform/IaC, Kubernetes operators/CRDs, or config pipelines with reconciliation logic.

At runtime, applications only **publish/consume** using pre-existing resources, without creating long-lived resources themselves.

**Pros:**

- Changes are reviewed, authorized, audited, and deployed in a clear order.
- Runtime publishers/consumers can use least-privilege permissions, shrinking blast radius.
- Easier to govern vhosts, quotas, policies, queue types, DLQs, and naming conventions centrally.
- Prevents startup declaration drift across instances.
- Enables validating topology before opening production traffic.

**Cons/Costs:**

- Services require a provisioning step; failures occur if the infra pipeline hasn't completed.
- Increases coordination workflows between app teams and platform teams.
- Ephemeral/randomly named resources do not fit hardcoded static definitions.
- Without post-deploy reconciliation, successful import alone may miss stale resources or out-of-band changes.

### 3.3. Comparison Table

| Criterion | Application-declared | Infrastructure-provisioned |
| --- | --- | --- |
| Where desired config lives | App code/config | IaC/definitions/config repository |
| Creation timing | Startup or on demand | Before apps receive traffic |
| Runtime permissions | Usually requires `configure`/binding | Can restrict to `write` for publisher and `read` for consumer |
| Local development | Convenient | Requires pipeline/env bootstrap |
| Multiple replicas | Can declare concurrently, must match | Share pre-provisioned resources |
| Review/approval | Through service code review | Through centralized topology change review |
| Temporary queues/bindings | Very suitable | Hard to manage names/lifecycles |
| Critical cross-team queues | Needs tight governance | Well-suited for stable, controlled topologies |
| Topology recovery | Client/framework can redeclare | Pipeline/definitions/operator re-provisions |
| Notable risks | Declare races, conflicting config, broad permissions | Deploy ordering dependencies, drift without reconciliation |

**In short:** It is not "app-declared is always wrong" or "IaC is always right". Choose consistent **owners, source of truth, execution permissions, and lifecycles** for each resource group.

## 4. One Topology, One Owner, and One Source of Truth

### 4.1. Who Decides, Who Executes?

Separate two roles:

- **Logical owner:** the team responsible for the purpose and configuration of the resource.
- **Provisioner:** the tool/team performing the physical declaration against the broker.

Example:

| Resource/decision | Suggested logical owner | Appropriate provisioner |
| --- | --- | --- |
| Event `orders.created` and schema | Order Service | Schema release pipeline |
| Public exchange `orders.events` | Order domain + platform | IaC/platform |
| Queue `billing.order-created.q` | Billing Service | Billing deployment or IaC |
| Binding `orders.events` → Billing queue | Billing Service, per Order contract | Billing deployment or IaC |
| Queue `audit.order-created.q` | Audit Service | Audit deployment or IaC |
| Billing Retry/DLQ | Billing Service with platform | Policy/IaC/Billing deployment |
| Vhosts, users, TLS, quotas | Platform/security | Platform/IaC |
| Anonymous RPC reply queue | Requester instance | Application at runtime |

**"Platform provisions it" does not mean platform becomes owner of handling Billing's backlog.** Platform owns tooling, security, and operability; Billing still handles business errors/poison messages and queue SLAs.

### 4.2. Avoid Two Sources of Truth Modifying the Same Resource

Example **to avoid**:

- Terraform declares `billing.order-created.q` with `x-queue-type=quorum`.
- Spring `RabbitAdmin` simultaneously re-declares that queue as classic or passes different `x-arguments`.
- Another app modifies TTL/DLX via code.

This can result in **`PRECONDITION_FAILED`**, queues created with unintended parameters, or hard-to-control policy changes.

Multiple parties can **repeat identical compatible declarations** for the same resource, though that should not serve as the primary ownership model in production. The source of truth must specify **who is allowed to change it** and **through which process**.

### 4.3. Choose by Resource Lifecycle

A practical policy:

1. **Shared/durable topology:** shared event exchanges, long-lived queues, DLX, quorum queues, policies, vhosts, permissions → prefer reviewed, controlled provisioning.
2. **Subscriber-specific topology:** one service's queues/bindings → app-declared can make sense if the service is truly the owner and holds appropriate permissions; in strict environments, move to IaC as well.
3. **Session-scoped topology:** anonymous/exclusive/auto-delete reply queues → created by the app at runtime, automatically cleaned up with connection lifecycle.
4. **Default exchange `""`:** provided automatically by RabbitMQ; requires neither IaC nor app declaration.

## 5. Why `declare` Is Idempotent Yet Not `ALTER`

AMQP 0-9-1 allows declaring an exchange/queue that already exists. When declared attributes are **compatible**, the command succeeds without creating a second object. This lets applications restart repeatedly without creating duplicate queues.

Example:

```java
// First call: creates the queue.
// Subsequent calls with identical attributes: asserts the queue exists.
channel.queueDeclare(
    "billing.order-created.q",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    null
);
```

If the existing queue was created with `durable=false` while code calls `durable=true`, RabbitMQ does not "upgrade" the queue. The broker typically sends a **channel-level exception `PRECONDITION_FAILED (406)`** and closes the offending channel.

```mermaid
flowchart TD
    A["App calls queue.declare"] --> B{"Queue already exists?"}
    B -->|"No"| C["Create queue with requested attributes"]
    B -->|"Yes"| D{"Are attributes compatible?"}
    D -->|"Yes"| E["Declare succeeds<br/>no new queue created"]
    D -->|"No"| F["PRECONDITION_FAILED (406)<br/>channel closed"]
```

Changes prone to conflicts:

- `durable`, `exclusive`, `autoDelete` differing from the existing queue.
- Incompatible `classic`/`quorum` queue type or queue arguments.
- Exchange type or `durable`/`autoDelete`/`internal` flags differing from the existing exchange.
- Changing immutable `x-arguments`, such as queue type or attributes unsupported for post-declare updates.

**Note:** RabbitMQ supports configurable **relaxed equivalence** in certain cases (especially default queue type). Always record the **actual queue type** on the broker and version in use; do not assume all test environments behave identically.

### 5.1. Change TTL, Dead-Letter, and Max-Length via Policies When Supported

RabbitMQ recommends using **policies** for many operationally tunable options (TTL, DLX, max-length...), instead of hardcoding all `x-arguments` in clients. Some fields like `x-queue-type` are **immutable at declaration time** and cannot be changed via policy.

Relevant precedence rules:

- Client-provided `x-arguments` can **take precedence over user policies** for the same key.
- **Operator policies** set resource guardrails and carry higher precedence; for numeric limits, the lower value can take effect.
- If platform should be able to adjust TTL/DLX without redeploying code, avoid hardcoding those keys in services when policy is the source of truth.

### 5.2. Declaration Errors Are Design Signals, Not Something to Suppress

If Spring `RabbitAdmin` hits an exception during declaration, the application may fail to start listeners. Setting `ignoreDeclarationExceptions=true` lets the admin continue with other declarations, but **does not fix incompatible resources**. Use it only when you understand the consequences; never use it to silence production config mismatches.

## 6. Option 1 — Java Client Declaring Topology Directly

Scenario: a small Billing service manages its own queue and has been granted `configure`, `write` on the queue to bind, `read` on the source exchange to create bindings, and required runtime permissions.

Java 17 example with RabbitMQ Java client (`com.rabbitmq:amqp-client`). Assumes RabbitMQ at `localhost:5672`; in a lab, `guest/guest` may work on loopback if allowed by the broker. In production, use dedicated service accounts and secret management.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class BillingAppDeclaredTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername(
            System.getenv().getOrDefault("RABBITMQ_USER", "guest"));
        factory.setPassword(
            System.getenv().getOrDefault("RABBITMQ_PASSWORD", "guest"));

        try (Connection connection = factory.newConnection("billing-setup");
             Channel channel = connection.createChannel()) {

            // Use exchange agreed upon with Order publisher.
            // In an app-owned setup, it may declare it itself:
            channel.exchangeDeclare(
                "orders.events",
                BuiltinExchangeType.TOPIC,
                true   // durable
            );

            // Long-lived Billing queue.
            channel.queueDeclare(
                "billing.order-created.q",
                true,  // durable
                false, // non-exclusive
                false, // non-auto-delete
                null
            );

            // Binding used by Billing to receive orders.created.
            channel.queueBind(
                "billing.order-created.q",
                "orders.events",
                "orders.created"
            );

            System.out.println("Topology declared");
        }
    }
}
```

**Explanation:**

1. Broker creates exchange/queue if missing.
2. If they already exist with compatible parameters, declare is safe to re-run.
3. `queueBind` establishes the route from `orders.created` to the Billing queue; repeated identical binds do not create infinite copies of the same binding.
4. Having a durable queue **is not enough** to guarantee messages survive: publishers need persistent messages and confirms, consumers need ACKs/idempotency.
5. Exiting the program does not delete durable, non-exclusive, non-auto-delete queues.

**Ownership risk in this example:** If `orders.events` is a platform-owned exchange, Billing **should not** call `exchangeDeclare` with a runtime account that only needs consume access. Infrastructure creates the exchange upfront, and Billing creates only its queue/binding (if the permission model allows).

### 6.1. When to Self-Declare?

- During an explicit topology-setup step at startup, before starting listeners/publishes.
- In a dedicated provisioning component running with a `configure` account, rather than giving every replica broad permissions.
- For anonymous reply queues/temporary queues created dynamically.
- When the topology belongs solely to that service and conflicts with no other source of truth.

**Never create/destroy queues per message** on the hot path. Opening channels and declaring continuously adds broker load; repeated declarations belong only to startup and lifecycle recovery.

## 7. Option 2 — Infrastructure Importing Definitions Before Running Apps

RabbitMQ supports **definitions JSON** to import resources and config such as vhosts, exchanges, queues, bindings, policies, and users/permissions depending on file scope. A reviewed definitions file can be stored as a deployment artifact.

**Abbreviated** JSON example illustrating resources in vhost `/shop-prod`:

```json
{
  "vhosts": [
    { "name": "/shop-prod" }
  ],
  "exchanges": [
    {
      "name": "orders.events",
      "vhost": "/shop-prod",
      "type": "topic",
      "durable": true,
      "auto_delete": false,
      "internal": false,
      "arguments": {}
    }
  ],
  "queues": [
    {
      "name": "billing.order-created.q",
      "vhost": "/shop-prod",
      "durable": true,
      "auto_delete": false,
      "arguments": {
        "x-queue-type": "quorum"
      }
    }
  ],
  "bindings": [
    {
      "source": "orders.events",
      "vhost": "/shop-prod",
      "destination": "billing.order-created.q",
      "destination_type": "queue",
      "routing_key": "orders.created",
      "arguments": {}
    }
  ]
}
```

**Notes:**

- This is a **documentation** example for provisioning topology, not a mandatory project file. Never commit passwords/secrets to Git just because definitions support user records.
- Choosing queue type `quorum` here illustrates an upfront deployment decision. Production requires assessing node/replica count, quorum majority, disk space, and cluster operations.
- Depending on RabbitMQ version, exported definitions include extra fields. The least error-prone way to generate a clean template for your version is to **export from a test broker**, then review and minimize per documentation.
- If the vhost already exists and the broker has differing DQT/policies, verify actual queues and declaration compatibility.

### 7.1. Importing Definitions

In an authorized operational environment once the file is placed on the target node/container:

```bash
# Import via RabbitMQ CLI on node; does not require Management plugin.
rabbitmqctl import_definitions /path/to/topology-definitions.json

# Or via rabbitmqadmin v2 if Management API is enabled and authorized.
rabbitmqadmin definitions import --file /path/to/topology-definitions.json
```

Alternatives include the Management HTTP API or loading definitions on node startup. Choose the approach matching your deployment environment and broker availability.

**Importing definitions is not "full GitOps reconciliation".** Do not assume removing a queue from the JSON file automatically deletes that queue on the broker. Deleting resources requires a separate operation and change process, checking backlogs and ownership first. IaC tools/controllers may implement their own reconcile/delete semantics; read your actual tool's documentation.

### 7.2. Classifying What Belongs in Infrastructure

| Category | Examples | Recommendation |
| --- | --- | --- |
| Durable topology | Public exchanges, quorum/classic queues, DLXs, bindings | Store in definitions/IaC, peer-reviewed |
| Dynamic policies | Message TTL, max-length, dead-letter routes | Apply via policy where suitable; avoid hardcoded `x-arguments` |
| Security | Vhosts, service accounts, permissions, TLS | Managed by platform/security, secrets outside repo |
| Guardrails | Connection/channel/user limits, resource alarms | Managed and load-tested by platform |
| Ephemeral topology | Exclusive reply queues, anonymous queues | App creates at runtime; omit from definitions |
| Data recovery | Message payloads/backlog, DB idempotency state | Needs a separate **data** plan; definitions cover topology only |

### 7.3. Deployment Sequence

A reliable sequence:

```mermaid
flowchart TD
    A["1. Create vhost + permissions, broker config"] --> B["2. Create exchanges, queues, DLX"]
    B --> C["3. Create bindings/policies; verify routing"]
    C --> D["4. Start consumers/listeners"]
    D --> E["5. Enable publisher traffic"]
    E --> F["6. Monitor returns, confirms, Ready/Unacked, DLQ"]
```

**Why not enable publishers right after creating the exchange?** An exchange can accept publishes before queue bindings exist. A publisher confirm ACK does not prove a message reached a queue; unroutable messages can be dropped. For flows requiring a destination, verify bindings before opening traffic and monitor `mandatory=true`/returns.

If a new subscriber is added after the system is already running, the new queue **receives only publishes routed to it after the binding takes effect**. Exchanges do not retain full history for automatic backfill.

## 8. Spring AMQP: Automatic Declaration and Avoiding Conflicts with IaC

### 8.1. App-Declared Mode with `RabbitAdmin`

With `spring-boot-starter-amqp` and automatic `RabbitAdmin` enabled, `Exchange`, `Queue`, and `Binding` beans can be declared on the broker when connections open.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("app-declares-topology")
public class BillingAppTopology {

    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.order-created.q").build();
    }

    @Bean
    Binding billingBinding(Queue billingQueue,
                           TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersEvents)
                .with("orders.created");
    }
}
```

When running with the `app-declares-topology` profile and an appropriate `RabbitAdmin`, Spring issues declaration commands. The account needs `configure` on exchange/queue, `write` on the queue, and `read` on the source exchange to bind per RabbitMQ requirements.

**Caveat:** Do not assume every bean in `ApplicationContext` is always declared by the same admin in every setup. Multiple connection factories/admins, conditional declarations, or disabled auto-declare may exist. Check the configuration of your Spring version.

### 8.2. Infra-Declared Mode: App Uses Existing Queues Only

When infrastructure has already provisioned everything, **do not enable the topology-declaration profile**. The runtime consumer only needs the queue name:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = "billing.order-created.q")
    public void onOrderCreated(String payload) {
        // Validate schema, ensure idempotency, write to database.
        // Return normally only after business processing succeeds.
        System.out.println("Billing received: " + payload);
    }
}
```

`@RabbitListener(queues = "...")` references an **already existing** queue; unlike annotation forms such as `queuesToDeclare` or `bindings`, this **does not ask to create a new queue**.

If infrastructure has not provisioned the queue yet, the listener may fail with missing-queue errors and retry initialization per container configuration. Do not solve this by granting `configure=.*` to every runtime app; fix provisioning order or readiness gates instead.

### 8.3. Keeping Runtime Publishers Decoupled from Consumer Queues

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void orderCreated(String eventJson) {
        template.convertAndSend(
                "orders.events",
                "orders.created",
                eventJson
        );
    }
}
```

Publisher code only needs the published exchange and routing key, never declaring `billing.order-created.q`. If Audit wants the same event, Audit/platform creates its own queue and binding without requiring Order to change code.

To detect failures, configure publisher confirms/returns (`publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true` when appropriate) and handle result callbacks. Messages sent to an existing exchange can still be unroutable.

### 8.4. Warning About `RabbitAdmin` Silently Re-Declaring

When `RabbitAdmin` manages declarable beans, it can re-declare exchanges/queues/bindings upon connection recovery. That helps with app-owned topology, yet easily causes **drift and conflicts** when platform is the owner.

When choosing infra-declared:

- Do not register `Queue`/`Exchange`/`Binding` beans merely to read resource names unless auto-declare is explicitly controlled.
- Do not use `queuesToDeclare` or `@QueueBinding` inside listeners outside intentional provisioning.
- If declarable beans are still needed for other reasons, use `shouldDeclare=false` or conditional `RabbitAdmin`/`explicitDeclarationsOnly` per your version.
- Never use `ignoreDeclarationExceptions=true` to mask mismatches between IaC and apps.

### 8.5. Hybrid Ownership Model

A hybrid layout might look like:

```text
Platform / IaC:
  vhost /shop-prod
  exchange orders.events (topic, durable)
  policies, DLX, security, limits

Billing owner / provisioning job:
  queue billing.order-created.q (durable, quorum)
  binding orders.events + orders.created → queue
  DLQ, alerting

Order runtime:
  publish only to orders.events

Billing runtime:
  consume only from billing.order-created.q
```

What matters is not which tool declares each resource, but that **only one place is responsible for creating/modifying it per environment**. If Billing wants to declare its queue in code, run that in an authorized provisioning step, not implicitly whenever a replica starts processing messages.

## 9. Role-Based RabbitMQ Permissions: Runtime vs. Provisioner

RabbitMQ checks **`configure`**, **`write`**, and **`read`** permissions against resource names in each **vhost**. A deployment can separate three service accounts:

| Role | Configure | Write | Read |
| --- | --- | --- | --- |
| Platform provisioner | Exchanges/queues/bindings in scope | Permissions needed to bind and declare DLX | Permissions needed to bind exchanges |
| Order publisher runtime | **None** on Billing queue | `orders.events` | None on Billing queue |
| Billing consumer runtime | **None** for pre-provisioned queues | None if consume-only | `billing.order-created.q` |

Some operations require non-obvious permissions:

- `exchange.declare` → `configure` on exchange.
- `queue.declare` → `configure` on queue.
- `basic.publish` → `write` on exchange.
- `basic.consume`/`basic.get` → `read` on queue.
- `queue.bind` → `write` on destination queue **and** `read` on source exchange.
- Declaring a queue with DLX also checks `read` on the queue and `write` on the DLX at declare time.

Actual permissions depend on additional resources/operation types; consult the RabbitMQ Access Control documentation for your broker version.

### How Does Separating Accounts Help?

- A compromised runtime credential cannot arbitrarily delete or redeclare another service's topology.
- One service cannot alter policies, queue types, or permissions across teams.
- `PRECONDITION_FAILED` crashes from wrong runtime declares disappear **because runtime never calls declare**.
- Administrators can review topology changes and audit who created/deleted resources.

**Do not treat queue name prefixes as security controls.** `billing.` helps humans infer ownership, yet only vhost permissions and authentication/TLS enforce broker access control.

## 10. Managing Drift and Inspecting Deployed Topology

**Drift** occurs when live broker state diverges from the source of truth, for example:

- IaC declares `orders.events` as `topic`, while an app declared `direct`.
- A queue was manually created as `classic` while YAML/definitions specify `quorum`.
- Binding `orders.created` was deleted out-of-band.
- A TTL/DLX policy was altered, causing unexpected expirations or DLQ routing.
- Same queue name exists in a **different vhost**.
- An obsolete queue is no longer used by apps yet still holds a backlog.

### 10.1. Inspecting on the Broker

On an admin-authorized node/container:

```bash
# Exchanges and routing attributes.
rabbitmqctl list_exchanges -p /shop-prod name type durable auto_delete internal

# Queues, queue types, backlog state.
rabbitmqctl list_queues -p /shop-prod name type durable auto_delete \
  messages_ready messages_unacknowledged consumers

# Bindings from source exchanges to queues.
rabbitmqctl list_bindings -p /shop-prod \
  source_name destination_name destination_kind routing_key

# Service account permissions in vhost.
rabbitmqctl list_permissions -p /shop-prod
```

Available columns/CLI capabilities vary by version; if a command lacks a field, check `rabbitmqctl help` in that environment or use the Management API/UI. Never conclude a resource is missing simply because a command requested an unsupported column.

### 10.2. Exporting Definitions and Controlled Reconciliation

```bash
# Export definitions on node; file may contain sensitive data.
rabbitmqctl export_definitions /secure/path/current-definitions.json
```

**Warning:** Cluster-wide definitions exports can include accounts, password hashes, permissions, and infrastructure metadata. Store files securely; never commit them to Git or dump them to logs. RabbitMQ also supports export transformations to strip or mask user details when needed.

Reconciliation workflow:

1. Fetch **desired state** from reviewed IaC/definitions.
2. Fetch **actual state** from API/CLI/Management UI.
3. Diff by **vhost + resource type + name**, then type, durable, auto-delete, internal, arguments, bindings, and policies.
4. Classify drift: safe additive changes, changes requiring migration, or stale resources holding backlog.
5. Delete/alter only after owners confirm impact and pending message counts.

**Never blindly run "delete every resource not in Git".** Abandoned queues may hold critical messages; deleting a queue permanently destroys its contents.

## 11. Startup Order, Service Health, and Failover

### 11.1. Prevent Publishers from Running Before Required Bindings Exist

This sequence can happen:

```text
T0: Platform creates exchange orders.events.
T1: Order Service begins publishing.
T2: Billing deploys later and creates its queue and binding.
```

Messages published at **T1** have no route to the Billing queue and may be dropped/returned depending on exchange, `mandatory`, and alternate-exchange config. Exchanges do not store history to replay after T2.

Therefore:

- Provision exchanges, queues, bindings, and policies **before enabling traffic**.
- Verify paths via an appropriate canary publish or permitted passive/introspection checks.
- For critical streams, monitor `mandatory` returns and publisher confirms separately.
- Separate **application readiness** from "TCP port is reachable": RabbitMQ may be reachable while required topology is not yet ready.

### 11.2. A Consumer Not Receiving Messages Is Not Always a Topology Error

Even when queues/bindings are right, messages may be in other states:

- Picked up and ACKed by another consumer in the same group.
- Sitting in `messages_unacknowledged` due to slow consumers.
- Expired by TTL or dropped/dead-lettered by max-length policy.
- In retry/DLQ per policy.
- Quorum queue lacking availability, undergoing node failover, hitting resource alarms, or blocked by permissions.

Do not blindly redeclare or delete queues to "fix" an incident. Inspect Ready/Unacked messages, consumers, permissions, routing, resource alarms, and broker logs first.

### 11.3. Recovery After Broker Restart

- **Eligible durable exchanges/queues/bindings** are recovered by RabbitMQ from metadata.
- **Transient/exclusive/auto-delete topology** disappears per lifecycle; Java client/Spring have recovery mechanisms if enabled.
- **Definitions/IaC** can re-provision missing resources, yet do not replace message data recovery, quorum replication, or backups.
- Reconnected publishers/consumers should verify topology readiness against the source of truth before resuming full traffic.

If both **Java client automatic recovery** and **Spring RabbitAdmin** manage recovery, clarify each layer's role so two actors do not conflict when restoring temporary topology.

## 12. Topology Changes, Migration, and Rollback

A common mistake is renaming queue `billing.order-created.q` to `billing.orders.v2.q` by editing code and deleting the old queue. AMQP/RabbitMQ has no **in-place queue rename**; creating a new name creates a **new queue** with an empty backlog.

### 12.1. Recommended Change Workflow

```mermaid
flowchart TD
    A["Review design<br/>owner, vhost, routing, queue type"] --> B["Provision new resources"]
    B --> C["Verify permissions, bindings, confirms/returns"]
    C --> D["Select cutover + idempotency strategy"]
    D --> E["Shift traffic in controlled steps"]
    E --> F["Measure Ready, Unacked, DLQ, errors"]
    F --> G{"Old queue drained<br/>and no dependencies left?"}
    G -->|"No"| F
    G -->|"Yes"| H["Remove old binding; delete old resource upon approval"]
```

Essential items in any plan:

1. **Identify owner:** who approves queue type, bindings, and deletion timing.
2. **Capture baseline state:** queue Ready/Unacked, consumer count, DLQ, publisher confirm latency.
3. **Create new topology in parallel** if needed, carefully assessing when both queues bind the same routing key.
4. **Choose data transition:** drain old queue, pause producer briefly, or run a bridge consumer → publisher with confirms + ACKs.
5. **Prevent business duplicates:** dual-binding sends two copies to two consumers; a bridge crashing after publish before ACK can duplicate messages.
6. **Define rollback steps:** ability to shift bindings/consumers back without deleting critical data.
7. **Clean up old resources only after proving safety**, not on a hunch that "v2 deployed fine".

### 12.2. Example: Migrating Classic Queue to Quorum Queue

Queue type is an attribute that **cannot be altered in-place by re-declaring**. If `billing.order-created.q` is already classic, changing code to:

```java
Map<String, Object> args = Map.of("x-queue-type", "quorum");
channel.queueDeclare(
    "billing.order-created.q", true, false, false, args);
```

does not turn the old queue into a quorum queue. Depending on compatibility settings, the broker can return `PRECONDITION_FAILED`.

Instead:

- Create a new queue, e.g., `billing.orders.quorum.q` with `x-queue-type=quorum`.
- Create bindings/routing per plan.
- Cut over consumers and process old backlog in a controlled way.
- Monitor load/quorum members, disk, redeliveries, and dead letters.
- Delete the old classic queue **only after proving all required data has been processed**.

**Policies cannot convert an existing classic queue directly into a quorum queue.** Queue type is chosen at queue creation, not via dynamic policy on an existing queue.

### 12.3. Changing Ownership Between Two Teams

Suppose Billing splits into Invoice Service and Reconciliation Service:

- If both services must receive every event, create **two queues** with two bindings—never share one queue just because the source event is the same.
- If replicas perform **the same task**, they consume the same queue to share load.
- Assign new owners for retries, DLQs, permissions, alerts, and runbooks.
- Execute cutover so orders/invoices are not processed twice.

**Asynchronous systems do not get automatic "exactly once" from topology alone.** Consumers need idempotency keyed by business key/event ID.

## 13. Reference Deployment Models by Scale

| Context | Reasonable strategy | Additional conditions |
| --- | --- | --- |
| Tutorial/localhost | App-declared | Lab credentials, never mix with production data |
| Single service owning private queue, minimal constraints | App-declared or service provisioning job | Clear owner and consistent declaration attributes |
| Multiple microservices sharing public exchanges | **Hybrid** or IaC | Producers never declare consumer queues; clear owners |
| Multiple teams, audit/compliance requirements | Infrastructure-provisioned | RBAC, approvals, drift detection, migrations |
| Critical quorum queues and DLX | Controlled IaC/provisioning | Quorum size, backlog, capacity, disaster recovery |
| Anonymous/exclusive reply queues | App-declared at runtime | Accept reply loss on client disconnect; timeouts |
| Cluster/vhost/user/TLS/limits setup | Platform/IaC | Secrets management, policies, monitoring |

### Suggested Operational Convention

```text
Publisher team:
  - Owns schema and exchange + routing key contract.
  - Never declares subscriber private queues.
  - Enables confirms/returns and monitors unroutable messages.

Subscriber team:
  - Owns queue name, queue type, bindings, backlog, retry/DLQ.
  - Implements idempotent consumers and migration plans.
  - Proposes topology via pipeline or provisioning job.

Platform/security:
  - Owns vhosts, ACLs, secrets, TLS, resource quotas.
  - Runs definitions/IaC pipelines, drift checks, and cluster management.
  - Protects against deleting queues with active backlogs.
```

The source of truth can be a central IaC repository, per-service config directories aggregated by a pipeline, or a service catalog with deployment workflows. Most important is **having an explicit ownership decision process**, not the specific tool name.

## 14. Scenario Exercises

**Q1.** Order Service is publishing successfully to `orders.events`. Billing deploys and creates its queue/binding 10 minutes later. Do events from the first 10 minutes appear automatically in Billing's queue?

**Answer:** No. Exchanges do not retain history; publishes lacking matching bindings could not route to Billing. Provision before traffic or use a separate event replay/backfill mechanism.

**Q2.** Terraform creates `billing.order-created.q` as quorum. A Spring Boot app defines `new Queue("billing.order-created.q", true)` and `RabbitAdmin` auto-declares it. What can go wrong?

**Answer:** Two config sources can produce inconsistent queue types/arguments. Depending on default queue type and broker compatibility rules, `PRECONDITION_FAILED` or environment-dependent behavior may occur. Pick one source of truth, or configure listeners to reference only pre-existing queues.

**Q3.** An app has `read` permission on the Billing queue but lacks `configure`. If infrastructure already created the queue and binding, does the app need `configure` to consume?

**Answer:** No. `basic.consume` needs `read` on the queue; `configure` is for declare/delete and other configuration commands. The app still needs permissions matching any additional operations it actually invokes.

**Q4.** Why is `ignoreDeclarationExceptions=true` a poor fix when IaC declares an exchange as `topic` yet code declares it as `direct`?

**Answer:** It merely lets the admin swallow the error and proceed to other objects without fixing the mismatch. The app may run against the wrong topology and misroute messages.

**Q5.** A definitions import script finishes cleanly. Can you conclude all obsolete queues removed from Git have been deleted?

**Answer:** No. Definitions import is not a full deletion reconciler. You must inspect live state and perform explicit deletions after owners confirm backlogs/impact.

**Q6.** Billing needs to change TTL on several queues. Should every app hardcode a new `x-message-ttl` or should you use a policy?

**Answer:** For attributes supporting dynamic updates, RabbitMQ recommends policies for simpler operations. If clients already hardcoded the same key, check precedence before applying the policy.

**Q7.** Two Billing replicas start up simultaneously and declare the same queue with identical parameters. Will that always create two queues?

**Answer:** No. Within the same vhost and queue name, compatible declarations are idempotent. However, if two replica versions use differing attributes, error 406 can happen. Keep rollout order and contracts consistent.

**Q8.** A migration temporarily binds both the old classic queue and new quorum queue to `orders.created`, and both consumers generate invoices. What is the risk?

**Answer:** The same event reaches both queues and both consumers run the same business action → duplicate processing. You need idempotency, a cutover strategy, and backlog monitoring.

**Q9.** RabbitMQ restarts; Spring `RabbitAdmin` successfully re-declares an anonymous queue. Are unacked messages from the old queue recovered too?

**Answer:** No. The old temporary queue may have been deleted on connection loss; re-declaring creates a fresh resource without recovering lost messages.

**Q10.** Platform created the exchange, yet publishers get confirm ACKs while Audit receives no messages. What should you check first?

**Answer:** Exchange/routing key/bindings to the Audit queue, vhost, returns/mandatory, queue Ready/Unacked, consumer ACKs, and logs. Confirm ACK does not prove messages reached the Audit queue or were processed by consumers.

## 15. Checklist Before Choosing a Topology Management Model

- **Exists a logical owner** for each exchange, queue, binding, policy, and DLQ?
- **Designated source of truth:** runtime code, provisioning job, or IaC? Are two parties modifying the same resource?
- **Publishers decoupled from consumer private queues** via named exchanges/routing keys?
- **Queue types and declaration flags** (durable/exclusive/auto-delete, quorum/classic) standardized and treated as immutable once created?
- **Policies** preferred for TTL/DLX/max-length where suitable, avoiding hardcoded `x-arguments`?
- **Least-privilege runtime permissions:** publisher writes exchange; consumer reads queue; provisioner holds configure/binding permissions?
- **Startup ordering** ensures queues/bindings exist before traffic and readiness checks are in place?
- **Recovery strategy** defined for durable topology and temporary queues without conflicting automatic recovery?
- **Live observability:** exchanges/queues/bindings, Ready/Unacked, returns/confirms, DLQ, alarms, and channel exceptions?
- **Drift detection/approval** enforced before altering or deleting topology?
- **Migration/rollback plans** defined when changing queue names/types without dropping backlogs or causing duplicates?
- **Data guarantees:** persistent messages, publisher confirms, consumer ACKs, idempotency, and appropriate backups/clustering?

## 16. Key Takeaway

**Application-declared topology** is convenient for labs, private resources, and temporary queues. **Infrastructure-provisioned topology** fits long-lived, critical, cross-team resources or environments requiring review, access control, and auditing. **Hybrid models** often work best when platform manages public exchanges/vhosts/policies while each subscriber owns its queues and bindings through a clear provisioning workflow.

Three principles to maintain:

1. **One owner and one source of truth per resource in each environment.**
2. **Create and verify routing paths before sending critical traffic; never rely solely on publisher confirms.**
3. **`declare` is not `ALTER`/`rename`.** When attributes are incompatible or queue type/name must change, plan migrations, idempotency, monitoring, and controlled cleanup.

Topology decisions are only the first layer of RabbitMQ reliability; pair them with publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, load limits, security, and cluster governance.

### References

- [RabbitMQ — Queues: Declaration, Property Equivalence, Optional Arguments](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Authentication, Authorisation, Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Configuring the Broker (RabbitAdmin)](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Listener Container and Missing Queues](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
