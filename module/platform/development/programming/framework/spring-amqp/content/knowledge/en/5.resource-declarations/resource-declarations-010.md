# Topology Ownership Between Applications and Operations Teams

In Spring AMQP, declaring a `Queue`, `Exchange`, or `Binding` in Java looks simple. In real-world environments, however, the more critical question is: **who has permission to create, modify, and delete RabbitMQ resources; and who is responsible when broker configuration mismatches application needs?** That is the problem of **topology ownership**.

This lesson belongs to the **Resource Declarations** chapter of the **SPRING_AMQP** module. The content applies to systems integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; it also connects resource declarations with message routing requirements, delivery confirmations, retries, dead-lettering, transactions, and system observability for reliable asynchronous operations.

After this lesson, you will be able to:

- Distinguish **who defines the topology contract** from **who executes topology declarations**.
- Choose between application self-declaration, operations-managed IaC, or a hybrid approach by environment.
- Control `RabbitAdmin`/`Declarables` behavior and restrict application account permissions.
- Design a change process for queues, exchanges, bindings, and policies with migration and rollback.
- Create a topology contract and an operational responsibility matrix for producers/consumers.

> Spring AMQP examples in this lesson use the RabbitMQ AMQP 0.9.1 stack (`spring-rabbit`). Generic AMQP 1.0 has different APIs and addressing conventions; do not directly apply `spring-rabbit`'s `RabbitAdmin` mechanism to AMQP 1.0 clients.

## 1. What Does Topology Include?

**Topology** is the set of resources and routing relationships configured on the broker:

| Component | Role | What Needs an Owner |
| --- | --- | --- |
| **Virtual host (vhost)** | Namespace and permission boundary | Vhost name, environment isolation standard, quotas, access permissions |
| **Exchange** | Receives messages and routes by exchange type | Name, type `direct`/`topic`/`fanout`, durability, publish permissions |
| **Queue** | Stores messages for consumers | Name, queue type, `durable`, retention policy, ownership |
| **Binding** | Links an exchange to a queue or another exchange | Routing key/pattern, recipient, and when routes change |
| **Policy and operator policy** | Adjusts resource behavior | DLX, TTL, capacity limits, infrastructure-level constraints |
| **User/permission** | Defines who can configure/write/read | Runtime accounts, IaC pipelines, incident response teams |

Topology is **broker structure**; message payloads and ACK states are separate concerns. A `@RabbitListener` successfully processing and ACKing a message does not mean it owns or declares the queue.

### 1.1. Example: two consumers needing the same event

Suppose `order-service` emits an order-confirmed event, while `mail-service` and `loyalty-service` must process it independently:

```mermaid
flowchart LR
    O[order-service<br/>RabbitTemplate]
    X{{Exchange<br/>orders.events}}
    Q1[(mail.order-confirmed)]
    Q2[(loyalty.order-confirmed)]
    M[mail-service<br/>@RabbitListener]
    L[loyalty-service<br/>@RabbitListener]
    O -->|order.confirmed| X
    X -->|binding: order.confirmed| Q1
    X -->|binding: order.confirmed| Q2
    Q1 --> M
    Q2 --> L
```

Here, **two separate queues** ensure each service receives a copy of the event and tracks its backlog independently. If both services consume from **one queue**, RabbitMQ normally distributes messages among competing consumers; it does not send a copy to each service by default.

Two kinds of decisions are involved:

1. **Business need:** `order-service` emits `order.confirmed`; `mail-service` needs its own queue; `loyalty-service` needs its own queue.
2. **Implementation and operations:** who creates both queues, who sets queue type/TTL/DLX, who grants permissions, who handles policy mismatches, and who owns migrations.

### 1.2. Distinguishing contract, owner, provisioner, and operator

| Concept | Question | Example |
| --- | --- | --- |
| **Contract** | What topology does the application require? | Exchange `orders.events`, routing key `order.confirmed`, queue `mail.order-confirmed.v1` |
| **Owner** | Which team owns the lifecycle and approves changes? | Mail team owns the mail subscription and queue |
| **Provisioner** | Which component actually sends create/delete commands to the broker? | `RabbitAdmin` or an IaC pipeline |
| **Operator** | Who maintains the broker and owns alerting/recovery? | Platform/SRE |

In small projects the same team may wear several hats, yet roles must still be **documented transparently**. Creating a resource via a pipeline does not by itself prove the team writing the pipeline is the business owner of the queue.

## 2. Three Common Ownership Models

### 2.1. Application self-declaration

The application declares `Queue`, `Exchange`, `Binding`, and `Declarables` beans and lets `RabbitAdmin` register resources with RabbitMQ.

**Suitable for:** local development, integration tests, sandbox environments, demos, or small services with independent ownership scope.

**Pros:** topology lives alongside code; fast experimental deployment; easy to spin up clean environments for testing.

**Trade-offs:** runtime needs configure permissions; multiple instances may declare concurrently; incompatible changes can break deployments; hard to manage lifecycles of queues holding data.

### 2.2. Operations/IaC-managed

Application teams publish a **topology contract**; infrastructure pipelines provision exchanges, queues, bindings, and policies; applications only publish/consume.

**Suitable for:** production, multi-service/multi-team systems, shared brokers, and environments with strict change-management and permission controls.

**Pros:** create/modify/delete permissions are separated from runtime accounts; changes undergo review, audit, migration, and rollback; consistent HA, queue type, and policy configs.

**Trade-offs:** requires coordination between app/platform teams; risk of **drift** if code contracts diverge from IaC; rollouts require sequencing.

### 2.3. Hybrid by environment

| Environment | Declaration Approach | Control Rules |
| --- | --- | --- |
| Local / integration test | App uses `RabbitAdmin` or test fixtures | Resources live only in test vhosts/containers |
| Shared development | IaC or auto-declaration scoped to dedicated namespaces | Must not affect other teams' queues |
| Staging | Infrastructure pipeline closely mirroring production | Test contract, permissions, retries, DLQ, and rollback |
| Production | Controlled Platform/SRE and IaC | Runtime holds minimal required permissions; topology changes go through change process |

**Key point:** environments may differ in how declarations are executed, yet **contracts must be versioned and consistent**. Never test only self-declared topology locally and hope production with different policies behaves identically.

## 3. Spring AMQP's Declaration Mechanism

In `spring-rabbit`:

- `Queue`, `Exchange`, and `Binding` are beans representing resources on the application side.
- `Declarables` groups multiple declarations into one manageable bean.
- `RabbitAdmin` implements `AmqpAdmin` and can declare resources when connected to the broker.
- `RabbitTemplate` sends messages; `@RabbitListener` creates consumers. Neither API is required to be the place that creates resources.

### 3.1. Example: application self-declaration locally

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.*;

@Configuration(proxyBeanMethods = false)
@Profile("local")
public class LocalOrderTopology {

    @Bean
    Declarables mailTopology() {
        DirectExchange exchange =
                new DirectExchange("orders.events", true, false);

        Queue mailQueue = QueueBuilder
                .durable("mail.order-confirmed.v1")
                .build();

        Binding mailBinding = BindingBuilder
                .bind(mailQueue)
                .to(exchange)
                .with("order.confirmed");

        return new Declarables(exchange, mailQueue, mailBinding);
    }
}
```

For the beans above to be declared on RabbitMQ, the application must have an active `RabbitAdmin` paired with the matching connection factory. You can let Spring Boot create the admin when supported by your version's auto-configuration, or configure it manually:

```java
@Bean
@Profile("local")
RabbitAdmin localRabbitAdmin(
        org.springframework.amqp.rabbit.connection.ConnectionFactory factory) {
    return new RabbitAdmin(factory);
}
```

`RabbitAdmin` lives in `org.springframework.amqp.rabbit.core.RabbitAdmin`. When configured with auto-startup, it can declare `Declarable` beans as connections are established; `initialize()` can be called to explicitly redeclare when needed.

**Note:** if Spring Boot already auto-creates an appropriate admin, do not create an unnecessary second admin. Merely declaring a `Queue` bean without a suitable `RabbitAdmin` does not guarantee the queue is created on the broker.

Business logic stays the same:

```java
@Service
class OrderEventPublisher {

    private final RabbitTemplate template;

    OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void orderConfirmed(String orderId) {
        template.convertAndSend(
                "orders.events",
                "order.confirmed",
                orderId
        );
    }
}

@Component
class MailOrderConsumer {

    @RabbitListener(queues = "mail.order-confirmed.v1")
    void onOrderConfirmed(String orderId) {
        // Process business logic and prevent duplicate processing.
    }
}
```

In IaC-managed production, producers and consumers still use the same exchange, routing key, and queue names. **Permission to publish/consume is distinct from permission to create or alter those resources.**

### 3.2. Auto-redeclaration on connection

A `RabbitAdmin` setup can automatically redeclare resources it manages when a connection is established after a broker restart or connection recovery. This is useful when the application owns the topology, yet requires care with multiple instances:

- Two running application versions may carry different queue configurations.
- Runtime credentials may lack `configure` permission even when granted publish/consume permissions.
- The broker may be restored from definitions while the application tries to redeclare a resource with different arguments.
- Starting multiple consumers simultaneously guarantees no migration ordering.

Repeatedly declaring **the same name and equivalent properties** is generally safe, yet **redeclaring is not a queue schema migration tool**.

### 3.3. Selecting admins and scoping declarations

In environments with multiple `RabbitAdmin` instances or multiple brokers, Spring AMQP provides:

| API | Meaning |
| --- | --- |
| `setShouldDeclare(false)` on `Declarable` | Exclude this bean from auto-declaration |
| `setAdminsThatShouldDeclare(admin)` | Specify which admins are allowed to declare the bean |
| `RabbitAdmin#setExplicitDeclarationsOnly(true)` | Admin only declares resources explicitly bound to it |
| `Declarables` | Groups exchange, queue, and binding declarations |

Example of a queue declared only by a designated admin:

```java
@Bean
Queue auditQueue(RabbitAdmin auditAdmin) {
    Queue queue = QueueBuilder.durable("orders.audit.v1").build();
    queue.setAdminsThatShouldDeclare(auditAdmin);
    return queue;
}
```

When using multiple admins, keep **queue, exchange, and binding** scopes aligned so broker A's bindings are not sent to broker B. This is a topology ownership concern, not just Java configuration.

### 3.4. Disabling auto-declaration in IaC-managed production

A Spring Boot configuration for RabbitMQ AMQP 0.9.1 can use:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    dynamic: false
```

In Spring Boot versions supporting this property, `spring.rabbitmq.dynamic=false` prevents **Spring Boot from auto-creating the `AmqpAdmin` bean**. However, if the application **manually defines a `RabbitAdmin`**, this property does not disable that manual bean. Check all admins and any other declaration annotations used by the application.

`@RabbitListener(queues = "...")` references a queue that must exist; the listener container can **passively check** queue existence at startup and retry/fail depending on configuration. A passive check differs from creating new resources.

## 4. Permission Matrix and Responsibility Boundaries

RabbitMQ enforces permissions per vhost and resource across three main groups: **configure**, **write**, and **read**.

| Role | Typical Permissions | Responsibilities |
| --- | --- | --- |
| Provisioning pipeline | `configure` and related permissions to create/bind in RabbitMQ | Create and update approved topology |
| Producer service | `write` to authorized exchanges | Send messages and monitor send outcomes |
| Consumer service | `read` from corresponding queues | Process messages, ACK/NACK, and report business errors |
| Platform/SRE | Role-based administrative permissions | Broker policies, quotas, monitoring, recovery |
| Local developer | Declaration permissions in dedicated sandbox vhosts | Spin up and tear down resources for development |

**This table is directional**, not a substitute for official per-operation permission rules. Declaring bindings, dead-lettering, or special features may require additional `read`/`write` permissions on source/target resources.

Recommended practices:

- Give each service dedicated credentials scoped to required vhosts and resources.
- Runtime accounts should not hold cluster admin privileges merely to call `RabbitTemplate`.
- Pipelines hold create/update/delete permissions; services run with least privilege.
- Production permissions change via review/audit workflows; secrets live in a secret management system.
- If a service needs to read/write across multiple vhosts, revisit service boundaries and explicitly verify each permission.

### 4.1. Producers own events, consumers own subscriptions

A useful convention:

| Resource / Contract | Proposed Owner |
| --- | --- |
| Exchange `orders.events`, exchange type | Event-producing team or designated integration team |
| Routing key `order.confirmed`, payload schema, event version | `order-service` |
| Queue `mail.order-confirmed.v1`, processing time, DLQ | `mail-service` |
| Queue `loyalty.order-confirmed.v1`, retries and idempotency | `loyalty-service` |
| Bindings from `orders.events` to queues | Consumer owner coordinating with exchange owner |
| Policy, queue type, quotas, provisioning | Platform/SRE reviews and deploys per approved requests |

Rationale: consumers understand their backlog, retries, and SLAs; producers understand the emitted event contract. Still, teams must agree on **who has final decision authority** for shared resources.

## 5. Topology Properties Affecting Compatibility

Not every topology change can be applied directly to a resource that already holds data.

| Property | Consequence When Changed | Resolution Direction |
| --- | --- | --- |
| Queue/exchange name | Consumers/producers cannot find the old target | Create new name, update according to plan |
| `durable` | Resource may be inequivalent to old declaration | Migrate instead of redeclaring with different properties |
| `exclusive`, `autoDelete` | Changes queue lifecycle | Use only for genuinely temporary cases; never for long-lived work queues |
| Queue type (classic/quorum) | Differs in storage/replication and features | Create new queue, cut over, and drain backlog |
| Exchange type (`direct`, `topic`, `fanout`) | Changes routing algorithm | Evaluate a new exchange and route transition |
| Client `x-arguments` | Many parameters cannot change after declaration | Classify whether policy is supported or migration is required |
| Binding/routing key | Changes the set of messages reaching consumers | Test routes, sequence rollout; guard against duplicates |
| Policy | Can affect multiple queues at once | Review pattern, precedence, and rollback |

If an application redeclares a queue with the same name but different properties, RabbitMQ may return:

```text
PRECONDITION_FAILED - inequivalent arg
for queue 'mail.order-confirmed.v1'
```

This situation can close the channel. The fix is to **compare actual topology against the contract**, identify the cause of the discrepancy, and choose an appropriate migration. Never delete a queue holding messages just to let the app start.

### 5.1. Policies and `x-arguments`

Java example setting DLX directly:

```java
@Bean
Queue mailQueue() {
    return QueueBuilder.durable("mail.order-confirmed.v1")
            .deadLetterExchange("mail.dlx")
            .build();
}
```

This configuration sets `x-dead-letter-exchange` from the client side. For properties that RabbitMQ supports managing via **policies** (e.g., dead-lettering, TTL), consider letting operations own them via policies rather than hardcoding all `x-arguments` in the application, since many `x-arguments` cannot be modified directly once the queue is declared.

Policies, operator policies, and client `x-arguments` follow **specific precedence rules**; do not assume updating a policy always overrides client-set values. The contract should specify the **authoritative configuration source per property** and compatibility checks.

### 5.2. Durable does not guarantee exactly-once

Even when a queue is durable and the broker is configured for durability, business processing still requires additional mechanisms:

- **Publisher confirms**: producer receives broker confirmation of publish under the configured mechanism.
- **Publisher returns/`mandatory`**: helps detect messages unroutable to any queue in applicable scenarios.
- **Consumer ACK/NACK**: records message processing status on the consumer side.
- **Retries, dead-letter exchanges/queues**: handle transient errors, permanent errors, and poison messages.
- **Idempotency**: prevents duplicate side effects when messages are redelivered.
- **Transactional outbox**: bridges the gap between DB commits and message publishing.

**Successful topology declaration differs from successful sending, successful receiving, and successful business processing.** Topology ownership is only one part of reliable asynchronous design.

## 6. Safe Topology Change Process

Suppose `mail-service` wants to switch `mail.order-confirmed.v1` from classic to quorum. Changing `x-queue-type` in code and redeploying **is not a reliable migration strategy**.

```mermaid
flowchart TD
    A[App team proposes new contract]
    B[Platform assesses impact and permissions]
    C[Finalize migration + rollback]
    D[Provision v2 topology in staging]
    E[Test publish, consume, DLQ, retry]
    F[Provision v2 in production]
    G[Deploy compatible app + cutover]
    H[Reconcile backlog and side effects]
    I[Remove old resource after safety window]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

### 6.1. Migration using a new queue

A standard path:

1. Define `mail.order-confirmed.v2`, queue type, DLX, quotas, permissions, and consumer owner.
2. Have platform create the v2 queue/binding via pipeline, enabling dashboards and alerts for the new queue.
3. Deploy consumers capable of reading v2 messages with idempotent handling.
4. Shift routing according to a tested plan, ensuring producers never lose a publish path.
5. Keep v1 consumers running to **drain** existing backlog; check related DLQs as well.
6. Reconcile counts, eventIds, side effects, and business timeouts.
7. Delete the v1 queue only after confirming no dependencies remain and rollback/replay options are ready.

**Caution:** if both v1 and v2 are bound to the same exchange with the same routing key, RabbitMQ sends **one copy of each message to each queue**. Both consumers may execute the same business action; have an explicit cutover or deduplication plan. That is fan-out, not automatic "message migration".

### 6.2. Binding changes also require management

Adding a binding can cause new subscribers to receive messages without changing the producer. Conversely, removing a binding can cut off events to a consumer. Before changing routes:

- Check which routing keys and event versions producers/consumers are using.
- Provision target destinations before producers emit new data.
- Test rollback and parallel-run windows.
- Measure publisher returns, queue depth, and end-to-end latency.
- Clearly define how events emitted during the transition window are handled.

### 6.3. Dividing responsibilities during rollout

| Task | App Team | Platform/SRE |
| --- | --- | --- |
| Define events, payloads, idempotency | Lead | Consult on security/operations |
| Define queue subscriptions and SLAs | Lead | Consult on sizing, HA |
| Choose queue type, limits, DLX, policies | Propose requirements | Approve and implement |
| Author/approve IaC or definitions | Review contract | Lead |
| Test publish/consume/retry | Lead | Provide staging and verification tools |
| Monitor backlog, DLQ, side effects | Lead business aspects | Lead broker and alerting aspects |
| Rollback, replay, and decommission | Confirm data safety | Coordinate infrastructure changes |

For every critical queue, record a **primary owner**, backup contacts, and incident escalation paths.

## 7. Common Errors When Ownership Is Unclear

### 7.1. Instances concurrently redeclare two different configs

**Scenario:** v1 declares a classic queue, v2 changes the bean to a quorum queue while keeping the name. During a rolling deployment, both versions remain active.

**Consequence:** RabbitMQ can reject the inequivalent declaration (`PRECONDITION_FAILED`), dropping channels and breaking listener startup.

**Fix:** migrate via a differently named v2 queue, align release ordering, and provision before switching routes.

### 7.2. Production grants least privilege yet app still runs `RabbitAdmin`

**Scenario:** producer has `write`, consumer has `read`, yet Spring still enables an admin that auto-declares `Declarable` beans.

**Consequence:** `configure` requests fail (`ACCESS_REFUSED`), even though runtime only needs to send/receive.

**Fix:** audit auto-configured/manual admins, disable unintended auto-declaration, and keep provisioning in pipelines.

### 7.3. Using temporary queues for durable workloads

**Scenario:** an `exclusive` or `autoDelete` queue is used for long-running tasks.

**Consequence:** the queue may disappear when connection/consumer deletion criteria trigger, risking loss of pending work routes.

**Fix:** choose appropriate queue type and lifecycle; also verify message persistence, queue type, and broker recovery strategy.

### 7.4. App hardcodes DLX while SRE wants to change policy

**Scenario:** code sets `x-dead-letter-exchange`, SRE updates policy.

**Consequence:** unexpected precedence, config changes do not take effect, or property equivalence errors occur.

**Fix:** maintain a single source of truth per property; run tested migrations when moving from client args to policies.

### 7.5. Deleting a queue to bypass a redeclare error

**Scenario:** production queue holds a backlog, app fails startup, project team deletes the queue to recreate it.

**Consequence:** queued messages may be lost, producers continue publishing while the target is briefly absent, causing business risk.

**Fix:** halt changes, inspect queue depth, DLQ, data retention, drain plan, and rollback; execute changes through the designated owner.

## 8. Observability and Recovery with Clear Ownership

Separating declaration permissions does not mean the application team stops being accountable for end-to-end processing quality.

| Signal | Watcher | Meaning |
| --- | --- | --- |
| Publisher confirms, returns, publish failures | Producer owner | Possible lost routes or failed publishes |
| Ready/unacked, publish/ACK rate | Consumer owner + SRE | Backlog buildup, stuck consumers, capacity imbalance |
| Message age, latency from event to side effect | Consumer owner | SLA breach even when APIs return fast |
| Redelivery, retry, DLQ count | Consumer owner + SRE | Poison messages, dependency failures, retry loops |
| `PRECONDITION_FAILED`, `ACCESS_REFUSED` | App owner + SRE | Topology drift and permission mismatches |
| Connection/channel count, memory/disk alarms | Platform/SRE | Broker overload or resource limits hit |
| Drift between IaC and broker | Platform/SRE | Manual edits or inconsistent configurations |
| CorrelationId/eventId, outbox state | App owner | Message tracing and side-effect reconciliation |

When a broker fails or must be rebuilt, the recovery order should be rehearsed beforehand:

1. Restore vhosts, identities, permissions, and required cluster settings.
2. Provision exchanges, queues, bindings, and policies from approved sources.
3. Verify actual queue types, properties, and bindings against the contract.
4. Start producers/consumers and verify connections, passive queue checks, and routing.
5. Assess message recovery per the broker's actual durability mechanism; process remaining backlogs.
6. Replay from outbox/DLQ only after idempotency and business data reconciliation are verified.

**Restoring topology** does not automatically restore every message without corresponding data persistence/recovery mechanisms.

## 9. Sample Topology Contract Document

When applications do not declare production directly, maintain a concrete **topology contract** for both app teams and operations to follow.

| Field | Illustrative Value | Owner |
| --- | --- | --- |
| Vhost | `orders-prod` | Platform |
| Exchange | `orders.events`, topic, durable | Producer owner + platform |
| Routing key | `order.confirmed` | `order-service` |
| Queue | `mail.order-confirmed.v1`, durable, quorum | Consumer owner + platform |
| Binding | `orders.events` + `order.confirmed` → queue | Consumer owner |
| Message | `OrderConfirmed.v1`, unique `eventId` | Producer + consumer |
| SLO | 99% of jobs complete within 5 minutes | Consumer owner |
| Retry/DLQ | Bounded retries, error classification, dedicated DLQ | Consumer owner + platform |
| Permissions | Producer write, consumer read, provisioning configure as needed | Platform/security |
| Monitoring | Queue age, backlog, DLQ, publisher returns | Consumer owner + SRE |
| Migration | PR, staging test, cutover, rollback, and decommission | Jointly approved by teams |

Contracts can be stored alongside architecture docs or versioned IaC repositories. A manifest only holds governance value if reviewed and checked for alignment against live topology.

Illustrative YAML structure (**descriptive**, not a config file directly read by Spring AMQP or RabbitMQ):

```yaml
topologyContract:
  vhost: orders-prod
  exchange:
    name: orders.events
    type: topic
    durable: true
  queue:
    name: mail.order-confirmed.v1
    type: quorum
    durable: true
  bindingKey: order.confirmed
  producerOwner: order-service
  consumerOwner: mail-service
  provisioningOwner: platform-team
  policyOwner: platform-team
  processingSlo: 5m
```

## 10. Hands-On Lab: Transitioning from App-Managed to Platform-Managed

**Context:** `order-service` publishes to `orders.events`; `mail-service` receives from `mail.order-confirmed.v1`.

### Part A — Local: application self-declares

1. Use the `Declarables` config from section 3.1 with `RabbitAdmin` in the `local` profile.
2. Grant the local account permissions to create exchanges, queues, and bindings in the test vhost.
3. Run the application and verify exchange/queue/binding in the RabbitMQ Management UI.
4. Publish with `RabbitTemplate` and receive with `@RabbitListener`.
5. Restart the application and confirm resources and routes remain accurate.

### Part B — Staging: pipeline declares

1. Pre-create an equivalent topology via definitions/IaC managed by the platform team.
2. Disable unnecessary auto-declaration while keeping publish/consume code unchanged.
3. Grant producer/consumer minimal runtime permissions per broker rules.
4. Start the application; confirm send/receive paths work even without runtime topology-configuration rights.
5. Change the queue name in the listener to a non-existent queue; observe logs/startup/retries per container config, then revert.

### Part C — Incompatible migration

1. In a **disposable test environment**, create queue v1 and place a few messages in the backlog.
2. Attempt to redeclare the same name with inequivalent properties; observe `PRECONDITION_FAILED` and channel errors.
3. Provision `mail.order-confirmed.v2` with the new queue type.
4. Deploy the v2 consumer and plan routing to avoid duplicates.
5. Drain v1 backlog, observe DLQ, verify idempotency, and reconcile business events.
6. Write a rollback/cutover runbook and v1 queue deletion criteria.

**Self-Check Questions:**

- Why can a runtime with only `read`/`write` permissions still process messages, yet an improperly enabled `RabbitAdmin` causes failures?
- Why can adding a binding with the same routing key to two queues cause an event to be processed twice?
- When changing `x-queue-type`, why should you not edit the Java bean and redeploy directly?
- Who owns the DLQ, replay permissions, and actions when message age exceeds SLA?
- When a broker is rebuilt, how do you distinguish topology recovery from message recovery?

## 11. Takeaways

Topology ownership is the **coordination rule between business needs and execution rights on RabbitMQ**. Applications should own event/consumer contracts; operations teams typically own production provisioning, policies, access control, and migrations. `RabbitAdmin` is convenient for local/test environments yet must be used deliberately in multi-service, multi-instance, multi-team systems.

A reliable topology requires more than three names—exchange, queue, and binding: it requires **accountable owners, versioned contracts, least-privilege permissions, safe change procedures, recovery plans, and end-to-end message observability**.
