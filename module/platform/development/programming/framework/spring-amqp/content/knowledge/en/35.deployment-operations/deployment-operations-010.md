# Rolling Broker/Application Upgrades and Compatibility Testing

## 1. Upgrading Is More Than Swapping Images or Dependency Versions

Suppose an ordering system has two services:

- **Orders** writes to its database and publishes `OrderCreated` via `RabbitTemplate` to direct exchange `orders.events.x`, routing key `orders.created`.
- **Fulfillment** consumes queue `orders.created.q` via `@RabbitListener`, saves fulfillment requests, ACKs after the business transaction commits, and routes permanent failures to a dead-letter queue.

Operations plans to upgrade RabbitMQ across a three-node cluster alongside upgrading Spring Boot/Spring AMQP. Mid-rollout, **old and new broker nodes**, **old and new publishers**, and **old and new consumers** coexist. A sound release must prove:

1. Messages still route to the **exact intended exchanges, bindings, and queues**.
2. New consumers understand old producer messages, and old consumers understand new producer messages during mixed operation.
3. When RabbitMQ nodes or app pods restart, connections/consumers recover and redelivered unacked messages produce **zero duplicate side effects**.
4. Publisher confirms, returned messages, retries, DLQs, and transactions continue honoring the business contract.
5. Clear **go/no-go** gates exist after every batch, along with a fallback plan when the broker cannot simply be downgraded.

This lesson belongs to the **Deployment and Operations** chapter of the `SPRING_AMQP` module, focusing on **rolling broker and application upgrades**, evaluating **compatibility across protocol, client, topology, and business layers**, and designing canaries, runbooks, rollbacks, and fault tests.

> **Remember:** Rolling deployments shrink the blast radius of each step; they **do not magically turn the system into exactly-once or zero-downtime**. Real availability depends on topology, replicas, consumer design, client reconnects, and recoverable data sources.

## 2. Map Compatibility Layers Before Upgrading

No single "RabbitMQ version ↔ Spring AMQP version" table describes the entire system. An upgrade spans multiple layers:

| Layer | Details to Lock Down | Potential Failures |
|---|---|---|
| RabbitMQ server | Exact **per-node** version, upgrade path across release series, release notes | New node fails to rejoin cluster; behavioral shifts |
| Erlang/OTP and runtime | Erlang versions supported by target RabbitMQ, OS/container base images | Broker refuses to start or TLS/runtime errors |
| Feature flags | Stable flags enabled in cluster and new flags in target | Nodes fail to rejoin; unsupported features in mixed-version cluster |
| Plugins | Bundled and third-party plugins, versions/ABI/configs | Plugins fail to load post-upgrade |
| AMQP client | RabbitMQ Java Client, AMQP 0-9-1 vs. AMQP 1.0, TLS/SASL | Handshake/connection errors, altered send/receive semantics |
| Spring Boot / Spring AMQP | BOM, minimum JDK, `RabbitTemplate`, container factories, converters | API/property changes, listener deserialization failures |
| Topology | Exchange type, queue type, durability, arguments, bindings, vhosts | `PRECONDITION_FAILED`, `NOT_FOUND`, unroutable |
| Wire contract | JSON/Avro/Protobuf, schema version, AMQP properties/headers | Old consumers choke on new events |
| Business logic | Idempotency keys, ACK after commit, event ordering, retry/DLQ | Duplicate charges, lost events, out-of-order processing |
| Operations | Readiness, graceful shutdown, observability, storage/replica health | Stalled rollouts or taking down too many nodes/pods at once |

### What Must Be Checked Against Your **Exact Versions**

RabbitMQ publishes an official **version upgradability** table and **RabbitMQ–Erlang/OTP** compatibility matrix. Across certain release series, skipping intermediate versions directly **is unsupported**; "a new container image runs in staging" does not prove an **in-place cluster rolling upgrade** is valid.

- Trace the upgrade path from **current version** to **target**, including intermediate hops.
- Read release notes/deprecations for **every intermediate release**.
- Confirm supported **Erlang/OTP** versions at every step, not just the final target.
- Check **plugins**, quorum/stream membership, metadata stores, and legacy queue modes.
- For Spring Boot, check the BOM, JDK, Spring AMQP, and RabbitMQ Java Client versions actually deployed—never mix major versions arbitrarily.

One major example: RabbitMQ **4.0 removed classic queue mirroring**. If your system still runs mirrored classic queues from 3.x, that requires a **topology migration**, not merely bumping the broker version tag. Certain combinations of **non-durable, non-exclusive queues** were also disallowed by default in RabbitMQ 4.3. Check removed features for your exact target rather than assuming every system is affected identically.

**Never hardcode a static version table into a permanent runbook:** support matrices evolve across patch releases. Record `source version`, `target version`, `Erlang version`, `upgrade path source URL`, verification date, and approver inside each **deployment ticket**.

## 3. Choosing a Strategy: Rolling Broker, Rolling App, or Blue-Green?

```mermaid
flowchart TD
    A["Change ready to deploy"] --> B{"Does broker support a<br/>rolling upgrade path?"}
    B -->|"Yes"| C["Rolling broker<br/>one node at a time"]
    B -->|"No"| D["Evaluate blue-green<br/>new cluster + data migration"]
    C --> E["Verify cluster stability"]
    D --> E
    E --> F{"Are client and contract<br/>two-way compatible?"}
    F -->|"Yes"| G["Rolling app<br/>canary by cohort"]
    F -->|"No"| H["Expand-contract / adapter<br/>deploy compatibility first"]
    H --> G
    G --> I["Compare metrics and business outcomes"]
    I --> J{"Go/no-go passed?"}
    J -->|"Yes"| K["Proceed to next wave"]
    J -->|"No"| L["Halt rollout, remediate/roll back<br/>per change layer"]
```

| Strategy | Fits When | Special Prerequisites |
|---|---|---|
| **Rolling broker in-place** | Cluster is healthy and the upgrade matrix allows mixed versions temporarily | Quorum holds with one node offline; sufficient capacity; stable feature flags |
| **Rolling application** | Old and new apps share topology/contracts and the broker serves both | Idempotency; competing consumers on the same queue; graceful drain |
| **Blue-green broker** | In-place upgrade unsupported or clean infra isolation desired | Backlog migration, controlled cutover, duplicate/ordering handling, fallback tests |
| **Blue-green app** | Complex changes needing isolated cohorts/canaries | Never accidentally dual-publish into live queues |
| **Full maintenance window** | Single-node broker or incompatible migration without safe dual-run | Announced downtime, backups, reconciliation, and recovery |

On a **single-node broker**, restarting means RabbitMQ service downtime for that duration; it cannot be called "zero-downtime" merely because apps reconnect. On a **three-member quorum queue**, stopping one node is safe only if **the remaining members truly form a majority**, not merely because the cluster has three nodes in total.

## 4. Preflight: Capture Baselines and Freeze Risky Changes

### 4.1. Mandatory Inventory

| Item | Evidence to Capture | Purpose |
|---|---|---|
| Broker cluster | Node list, server versions, Erlang, alarms/partitions | Baseline state pre-rollout |
| Queues/exchanges/bindings | Names, vhosts, durable, types, arguments, binding keys | Prevent unintended topology drift |
| Quorum and streams | Queue membership, leaders, follower health, replication catch-up | Never stop a node that breaks quorum |
| Feature flags | Enabled/disabled flags and target requirements | Prevent nodes failing to rejoin |
| Broker plugins | Bundled, custom plugins, TLS/LDAP/management | Avoid losing functionality mid-upgrade |
| Publishers | Connection counts, confirms, returns, in-flight, outbox | Spot unknown publish outcomes |
| Consumers | Listener IDs, concurrency, prefetch, ACK, retry, DLX/DLQ | Plan drain budgets and redelivery handling |
| Wire contract | Golden messages for old/new versions, properties/headers | Cross-version producer/consumer tests |
| Performance | Publish rate, confirm p95/p99, backlog, consumer latency | Catch regressions after each node/pod |
| Business state | Published/processed event IDs, order states, prevented duplicates | Reconcile correctness post-deploy |

**Document topology ownership:** if an app uses `RabbitAdmin` auto-declaration while IaC also manages queue arguments, the two sources can clash. A new `QueueBuilder.durable(...).quorum()` cannot **overwrite** an existing classic queue of the same name. RabbitMQ validates attribute equivalence; `PRECONDITION_FAILED` requires a migration, not endless retries.

### 4.2. Read-Only Inspection Commands

Run these on an **authorized RabbitMQ admin node**, not inside a Spring application container:

```bash
# Versions, running nodes, partitions, alarms.
rabbitmqctl status
rabbitmqctl cluster_status

# List feature flags (do not enable them during preflight inspection).
rabbitmqctl list_feature_flags

# Topology and backlog on vhost /; swap vhost for your real environment.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name durable arguments messages consumers
rabbitmqctl list_bindings -p / source_name destination_name routing_key
```

Listing commands **do not replace health checks** for quorum queues or streams. Also verify disk/memory alarms, cluster partitions, queue leader/member status, replica sync state, and **capacity headroom with one node removed**.

For definitions:

```bash
# Schema/topology only; output path must be secured.
rabbitmqctl export_definitions /secure-backup/rabbit-definitions.json
```

**Definitions do not contain queued messages.** Definitions files also include users/permissions and password hashes; never commit them to Git or distribute casually. Message data backup/restore must follow RabbitMQ-recommended snapshot/storage procedures that have been **restore-tested**, alongside business-source/outbox reconciliation. Snapshotting a random live node is not automatically a cluster-consistent backup.

### 4.3. Define Hard No-Go Gates

**No-go before upgrading the broker** if any of the following hold:

- No verified **supported upgrade path**, or Erlang runtime mismatch.
- Active disk/memory alarms, partitions, unhealthy queues, or severely lagging replicas.
- Stopping the next node causes any quorum queue or stream to **lose majority**.
- Missing stable feature flags required by the target, or incompatible third-party plugins.
- Untested backup/restore or no recovery path meeting committed RPO/RTO.
- Existing consumers/publishers are failing, backlog is climbing, and capacity cannot tolerate losing one node.

## 5. Feature Flags: Two Enabling Moments, One Irreversible Direction

RabbitMQ feature flags let nodes running **two supported versions** coexist during rolling upgrades. However, they are **not application feature toggles**:

1. **Pre-upgrade:** verify/enable all **stable feature flags of the current release** required by the target while all current nodes support them.
2. **Mid-rolling upgrade:** leave new target-only feature flags disabled while older nodes remain in the cluster.
3. **After all nodes run target and are healthy:** enable the new stable feature flags and re-verify the cluster.

```bash
# READ-ONLY: inspect status.
rabbitmqctl list_feature_flags

# ONLY after prerequisites pass and approval is granted:
rabbitmqctl enable_feature_flag all
```

**Once enabled, a feature flag normally cannot be turned off.** If a new flag is unsupported by an older node, that node may **fail to rejoin**. Therefore, once new flags are enabled, "rolling back by reverting the broker container image" is generally impossible.

Never run `enable_feature_flag all` **mid-upgrade while the cluster is mixed-version**. If release notes warn of incompatibilities, stop and investigate instead of forcing old nodes to join.

## 6. Rolling Broker Upgrade Runbook: Strictly One Node at a Time

Assume a **three-node cluster A, B, C** whose quorum queues hold enough members to tolerate losing one node. The steps below illustrate decision logic; exact stop/start commands depend on systemd, Kubernetes Operator, or your platform tooling.

### 6.1. Safe Cycle for Node C

```mermaid
sequenceDiagram
    participant O as Operator
    participant C as Broker node C
    participant AB as Nodes A+B
    participant APP as Spring clients
    O->>AB: Check cluster, alarms, quorum
    O->>C: Check if node is quorum-critical
    O->>C: Drain / maintenance mode
    C-->>APP: Close connections; clients reconnect
    APP->>AB: Re-establish connections, consumers
    O->>C: Stop, take valid backup, upgrade RabbitMQ/Erlang
    O->>C: Start node C
    C->>AB: Rejoin + sync queue/stream replicas
    O->>AB: Verify node C, backlog, confirms, health
    Note over O,APP: Move to node B only after gate C passes
```

Checks before stopping the **target node**:

```bash
# Run on target node or pass -n for that node.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Useful for automation: wait until online quorum exists
# even if the target node leaves the cluster.
rabbitmq-upgrade await_online_quorum_plus_one

# Enter maintenance: step down queue leaders,
# close client connections so apps reconnect.
rabbitmq-upgrade drain
```

`rabbitmq-upgrade drain` **mutates runtime state** and is not read-only; run it only during approved maintenance. If aborting **before restarting the node**, run:

```bash
rabbitmq-upgrade revive
```

Per RabbitMQ guidance, **restarting the node automatically exits maintenance mode**; `revive` is normally unnecessary after a successful upgrade restart. If the Kubernetes Cluster Operator already runs health/quorum checks in lifecycle hooks, do not inject duplicate manual commands without understanding the operator flow.

### 6.2. Stop → Upgrade → Start → Verify

After `drain`, stop node C with your supported tooling, take your planned backup, swap in compatible **broker and Erlang/OTP** versions, and start it again. Never run `reset`, `force_reset`, `forget_cluster_node`, or delete data directories as a routine upgrade step: those cluster-state operations can destroy data if misused.

Once node C returns, verify:

```bash
rabbitmqctl cluster_status
rabbitmqctl list_feature_flags
rabbitmqctl list_queues -p / name messages consumers
```

Beyond CLI checks, confirm **C rejoined**, zero new partitions/alarms appeared, quorum/stream replicas caught up, clients reconnected, leadership stabilized, and publisher confirms plus consumer ACKs continue flowing. Never judge solely from a Kubernetes pod showing `Running` or `Ready`.

### 6.3. Gate Before Moving to B, Then A

| Post-Node Criterion | Safe to Proceed When |
|---|---|
| Node C/B/A rejoined | Node is running, target version verified, no partitions |
| Quorum/stream health | Majority online, no broken or severely lagging replicas |
| Traffic | Publish/consume rates recovered, no abnormal throughput drop |
| Latency | Confirm p95/p99 and consumer latency stay within SLO |
| Business outcomes | Zero missing confirmed `eventId`s; duplicates cause no double effects |
| DLQ/retries | No spike from converter, routing, or network errors |
| Resource headroom | CPU, RAM, disk, file descriptors, and network can support the next node |

Proceed to B and then A **only after C's gate PASSES**. Once all nodes run the target version:

```bash
# ONLY after the entire cluster runs the target version:
rabbitmqctl enable_feature_flag all

# Afterward, if needed and scheduled separately, rebalance queue/stream leaders:
rabbitmq-queues rebalance all
```

Leader rebalancing introduces a brief wave of load/latency shift; check live metrics and avoid running it while the system is still recovering. Record per-node versions, feature flags, and baseline comparisons **after every step**, not just at the end of the day.

### 6.4. Can You Roll Back a Broker via Downgrade?

**Never rely on downgrades.** RabbitMQ does not officially support or test downgrading; data structures, feature flags, and queue metadata may have changed. If a new node fails while the cluster is **mixed-version**, follow **procedures documented in release notes** instead of guessing with an older container image.

When no in-place upgrade path exists, consider a **blue-green cluster**:

1. Provision a Green cluster with tested target RabbitMQ/Erlang, topology, vhosts, and permissions.
2. Design **backlog** migration and new publish cutover via Shovel/Federation/bridge or business-source replay.
3. Test ordering, duplicates, publisher confirms, DLX, and reconciliation.
4. Cut over client cohorts controllably; confirm no abandoned data remains on Blue.
5. Decommission Blue only after the defined observation/reconciliation window.

**Blue-green is not automatically safe** while two independent clusters accept traffic. Define a **single write authority** so identical events do not hit both clusters and double-write side effects, and remember Shovel transfers can alter delivery order.

## 7. Application Upgrade Plan: Expand → Canary → Contract

Upgrading Spring Boot/Spring AMQP often alters converters, Java runtime, Actuator, listener properties, or retry behavior. The **expand-contract** pattern lets old and new versions coexist:

1. **Expand:** add new schema/handlers **without** removing or mutating old fields; support both old and new formats.
2. **Canary:** deploy a small cohort of new publishers/consumers on compatible topology; verify business outcomes.
3. **Roll out:** scale new instances while keeping app rollback (image/deployment) viable throughout the observation window.
4. **Contract:** drop old fields/topics/queues only after zero old producers, backlogs, retries, DLQs, or replayable legacy events remain.

### 7.1. Data Contracts Independent of Java Classes

Example old version:

```json
{
  "eventId": "evt-001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-42",
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

New producer **adds an optional field** while keeping existing fields/types intact:

```json
{
  "eventId": "evt-001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-42",
  "occurredAt": "2026-11-26T03:00:00Z",
  "sourceRegion": "ap-southeast-1"
}
```

Keeping `schemaVersion=1` works when your project's schema policy allows **compatible expansion** with optional fields. If your contract increments versions on every change, follow that rule—and upgrade consumers before producers emit the new version. For **breaking changes** like turning `orderId` from a string into an object, run parallel schemas/adapters or a separate v2 route instead of pushing into the legacy queue immediately.

Spring Boot 3.x with Jackson 2 can use a DTO like:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderCreatedV1(
        String eventId,
        String eventType,
        int schemaVersion,
        String orderId,
        String occurredAt) {}
```

`ignoreUnknown` only skips unknown fields; it **does not protect against type changes on existing fields or semantic shifts**. Still test JSON Schemas, null/missing fields, enums, timestamps, money formats, and business IDs. If using Spring AMQP 4.x/Jackson 3, verify converter classes and Jackson APIs before reusing this snippet verbatim.

### 7.2. Never Make Java Type Headers Your Public Wire Contract

Spring AMQP 3.x's `Jackson2JsonMessageConverter` can attach headers like `__TypeId__` carrying Java class names; consumers on other versions or languages must never depend on legacy package/class names. A clean contract defines **body encoding, content-type, `schemaVersion`, and business IDs**, rather than forcing a refactored Java producer to preserve old package names so Python can parse JSON.

| Change | Compatible While Coexisting? | Must Test |
|---|---|---|
| Add optional JSON field while old consumers ignore unknown fields | Often yes | New → old, old → new |
| Remove a field old consumers still read | No | Contract migration first |
| Change integer to string or shift timezone format | Not by default | Schema + business invariants |
| Rename Java class carried in `__TypeId__` | Can break class-based deserialization | Converter/type mapper, trusted packages |
| Switch `AcknowledgeMode` from AUTO to NONE | **Alters reliability** | Crash pre-commit and redelivery |
| Change DLX/TTL arguments on same queue name | Broker may reject | `PRECONDITION_FAILED`, migration/policy |
| Change classic queue to quorum under same name | Cannot redeclare to swap type | New queue and backlog migration |
| Switch producer from AMQP 0-9-1 to AMQP 1.0 | Needs dedicated protocol tests | Addressing, headers/body, settlement, routing |

### 7.3. Consumer and Publisher Update Order

If a **new producer adds an optional field**, you can roll out the producer first only if existing consumers already ignore unknown fields. If a **new producer emits schema v2 that old consumers reject**, you must **upgrade consumers to accept v1+v2 first**, before enabling v2 emission on producers.

Similarly, never begin by changing queue bindings/routing keys while old producers still emit old keys. You can maintain **two bindings in parallel** during transition, provided you verify whether it causes **duplicate routing** into the same or separate queues; remove the old binding only after all old producers and legacy backlogs clear.

## 8. Spring Boot Example: Client Config Safe for Rolling Deployments

Config example for **Spring Boot 3.x, Spring AMQP 3.x, AMQP 0-9-1**. Verify property names against your exact app version. Values below are **testing starting points**, not universal tuning.

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
    requested-heartbeat: 30s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
        acknowledge-mode: auto
        force-stop: false
  lifecycle:
    timeout-per-shutdown-phase: 60s

management:
  endpoint:
    health:
      probes:
        enabled: true
```

`RABBITMQ_ADDRESSES` must list valid, reachable endpoints; listing multiple broker node addresses is not **multi-cluster transparent failover** or transactional load balancing. Keep DNS/LB/TLS certificates, vhosts, and credentials consistent across all endpoints of that cluster.

`publisher-confirm-type=correlated` lets the app track broker ACK/NACKs; `mandatory=true` with returns detects unroutable publishes when an exchange exists without a matching queue. **`RabbitTemplate.send()` returning does not mean the broker confirmed the event** when confirms arrive asynchronously.

`acknowledge-mode=auto` means the **Spring listener container ACKs after the method completes successfully**; this differs from RabbitMQ `autoAck=true`/`AcknowledgeMode.NONE` (broker considers delivery settled on dispatch). Returning before DB commit or dispatching async jobs and returning early sends ACKs prematurely.

### 8.1. Listener Container with Explicit Drain Time

When you need explicit consumer stop-wait bounds, configure a dedicated factory:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RollingConsumerConfiguration {

    @Bean("rollingListenerFactory")
    public SimpleRabbitListenerContainerFactory rollingListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        factory.setContainerCustomizer(container -> {
            // Give active deliveries time to finish during shutdown.
            container.setShutdownTimeout(60_000L);
            // Default: stop consumer and process remaining prefetched
            // deliveries if enough time remains.
            container.setForceStop(false);
        });
        return factory;
    }
}
```

`shutdownTimeout` bounds how long the container waits for in-flight deliveries on shutdown; if exceeded, `forceCloseChannel=true` (default) lets unacked deliveries **requeue**. `forceStop=true` is the alternative: stop after the current message and requeue prefetched messages rather than draining them all, fitting certain exclusive or single-active-consumer cases.

Depending on workload, `prefetch=20` across multiple consumers can hold many unacked deliveries when a pod stops. Always **benchmark shutdown time bounds**, rather than setting `terminationGracePeriodSeconds=90` and assuming everything always finishes.

### 8.2. Always Keep Listeners Idempotent During Rollouts

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedConsumer {
    private final IdempotentOrderService service;

    public OrderCreatedConsumer(IdempotentOrderService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "ordersCreatedListener",
            queues = "orders.created.q",
            containerFactory = "rollingListenerFactory")
    public void handle(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        // In implementation, transaction must insert inbox(eventId)
        // with side effect and commit before method returns.
        service.applyOnce(eventId, message.getBody());
    }
}

interface IdempotentOrderService {
    void applyOnce(String eventId, byte[] jsonBody);
}
```

In production, decide whether a **missing `eventId`** is permanent or recoverable and route to an appropriate DLQ; never let infinite exception loops act as a poison-message policy. With AUTO ACK, the service must commit its transaction before the listener returns. Old and new deliveries can **repeat the same event**, so a database unique key (`event_id`) must prevent duplicate side effects.

### 8.3. Deliberately Stopping and Starting a Listener

Spring AMQP provides `RabbitListenerEndpointRegistry` to manage `@RabbitListener` containers. In a controlled operational action:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerLifecycleControl {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerLifecycleControl(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stopOrdersConsumer() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersCreatedListener");
        if (container != null) {
            container.stop();
        }
    }

    public void startOrdersConsumer() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersCreatedListener");
        if (container != null) {
            container.start();
        }
    }
}
```

This is an **internal runbook/orchestration API**—never expose a public HTTP endpoint letting arbitrary callers stop consumers. Stopping a container **does not delete the queue**; messages remain queued while backlog builds. If an application pod receives SIGKILL before draining finishes, the broker requeues unacked deliveries on connection/channel closure.

## 9. Rolling Application Deployments on Kubernetes

For consumers running as a Kubernetes `Deployment` (not the RabbitMQ StatefulSet), configure pod-by-pod rollouts:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: fulfillment
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: fulfillment
  template:
    metadata:
      labels:
        app: fulfillment
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: fulfillment
          image: registry.example.com/fulfillment:VERSION_PINNED
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 15
```

This is **strictly a snippet for an HTTP app using Actuator** with probe endpoints enabled. Worker-only consumers **without HTTP** need appropriate non-HTTP probes; do not copy this YAML blindly to every service. Liveness should never probe the broker in a way that crash-loops pods during RabbitMQ maintenance; readiness must reflect true service readiness.

`maxUnavailable=0` temporarily adds replicas during rollouts, **increasing competing consumers** on the shared queue. Messages may finish **out of order** with higher in-flight counts. If your domain requires ordering by `orderId`, enforce sharded routing, version guards, or Single Active Consumer by design—rolling updates do not preserve processing-layer FIFO.

`terminationGracePeriodSeconds` must cover **SIGTERM → stop taking new work → drain → DB commit → ACK → shutdown** with headroom. Never mark a pod "healthy" simply because its HTTP port answers while consumer connections or schema contracts are broken.

### 9.1. Four Steps per Pod Cohort

1. **Canary 1 pod:** deploy the new version and assign a canary cohort if cohort routing exists. Verify listener startup, topology, and business fixtures.
2. **Observation window:** compare conversion errors, `ready/unacked`, redeliveries, DLQ, publisher returns/NACKs, business state, and p95/p99.
3. **Incremental expansion:** scale new pods per gate, avoiding simultaneous changes to `prefetch`, concurrency, or queue types.
4. **Retire old pods:** send timely SIGTERM, drain, verify backlog and in-flight counts, and never delete queues before traffic shifts.

**Never mix a "broker upgrade" and a "breaking app upgrade" in the same window** unless unavoidable and rigorously controlled. When errors hit, isolating blame across broker, client, schema, topology, and database becomes much harder.

## 10. Producer/Consumer Rollout Order and Coexistence Scenarios

A single **RabbitMQ broker** can serve old and new producers/consumers on the same vhost. The deciding requirement is that both understand the **same wire contract** and compatible topology.

| Producer | Consumer | Test Goal |
|---|---|---|
| Old | Old | Baseline |
| New | Old | New publisher does not break running consumers |
| Old | New | New consumer still handles backlog and old publishers |
| New | New | Future steady-state flow works |

When two consumers subscribe to the same queue, they act as **competing consumers**: each message normally reaches **one** consumer. To run **shadow tests** comparing both outputs on identical messages, bind a **separate shadow queue** that produces no real side effects.

When interoperating across Java and Python/Node, contracts must use language-agnostic JSON/Protobuf/Avro and AMQP properties rather than `__TypeId__` or Java class names. Test old consumers reading new messages containing Unicode, timestamps, monetary amounts, `messageId`, `correlationId`, headers, and retry metadata.

### Extending Routing Without Breaking Old Consumers

Suppose `orders.events.x` routes `orders.created` to `orders.created.q`. A new producer wants to migrate to `orders.created.v2`.

**Do not jump straight to:**

```text
New producer → routing key orders.created.v2
Exchange lacks new binding → unroutable
```

**Instead, phase it:**

1. Create the v2 queue/binding or adapter **controllably**; check DLX, retention, and ownership.
2. Expand consumers to handle v1/v2 or run v2 consumers **reading a dedicated queue** while checking duplicates.
3. Once every receiving path is ready, switch the new producer to routing key v2 via a feature flag.
4. Watch both v1 and v2 backlogs and DLQs.
5. Delete the v1 path only after zero old producers, retries/replays, or reconciliation items remain.

If both v1 and v2 land in the **same work queue**, guarantee old consumers never receive payloads they cannot parse. Use a shared consumer adapter or separate queues rather than hoping "new pods will pick up their own messages."

## 11. Measuring After Each Wave: Technical and Business Gates

Never wait for customer complaints to halt a rollout. Capture baselines pre-deploy and set concrete thresholds tied to real SLOs.

| Area | Metrics / Questions |
|---|---|
| Broker availability | Running nodes, cluster partitions, disk/memory alarms, file descriptors |
| Quorum / streams | Leader/member status, replica sync, quorum-critical nodes, leader elections |
| Publish reliability | Confirms ACK/NACK, returned unroutable, confirm timeouts, unsent outbox |
| Queue backlog | `messages_ready`, `messages_unacknowledged`, oldest message age, delivery rate |
| Consumer health | Active consumers per queue, reconnect counts, container startup errors |
| Retries and DLQ | Retry rates, poison message counts, DLQ size, dead-letter routing |
| Performance | Publish confirm p95/p99, listener latency p95/p99, DB latency, CPU/memory |
| Business correctness | Missing event IDs, prevented duplicates, order status mismatches, version gaps |
| Security | TLS/SASL/permissions, expired certs, plugin auth errors |

**Sample team-defined thresholds** (illustrative only, never universal default SLOs):

- Zero confirmed payment events missing in reconciliation.
- `business_outcome_mismatch = 0` on golden test messages.
- Zero new `PRECONDITION_FAILED`, `ACCESS_REFUSED`, or converter errors.
- DLQ/retries within approved baseline; confirm p99 and queue lag within limits.
- Every quorum queue holds online majority; zero new disk/memory alarms or partitions.

Throughput dips briefly during leader elections or consumer reconnects; go/no-go gates should specify **acceptable dips, recovery windows**, and tolerable error classes. Never treat a "brief spike" as an automatic fail or automatic pass without checking SLOs.

## 12. Compatibility Test Plan Across Four Combinations and Real Faults

### 12.1. Test Matrix Before Broker Upgrade and App Canary

| ID | Test | Pass Criteria |
|---|---|---|
| CT-01 | Current broker → target via documented path | Valid rolling path, compatible Erlang/plugins |
| CT-02 | Mixed-version broker in lab | New node rejoins; feature flags do not lock out old nodes |
| CT-03 | Old producer → new consumer | JSON and AMQP metadata parse cleanly; accurate side effects |
| CT-04 | New producer → old consumer | Optional fields ignored; zero schema crashes |
| CT-05 | New producer → new consumer | New flow works on target topology |
| CT-06 | Post-upgrade broker exchanges/queues/bindings | Names, arguments, routing keys, DLX intact |
| CT-07 | Inequivalent queue argument edit | Intentionally caught `PRECONDITION_FAILED`; zero data deletion |
| CT-08 | Publish to unbound routing key | `mandatory`/returns catch unroutable message |
| CT-09 | Publish then disconnect before confirm | Outcome UNKNOWN; retries reuse same `eventId` |
| CT-10 | Consumer commits DB then loses ACK | Redelivery → inbox blocks duplicate side effects |
| CT-11 | Transient consumer failure | Bounded backoff/retry; zero infinite hot requeues |
| CT-12 | Permanent consumer failure | Proper DLQ/parking routing; event remains traceable |
| CT-13 | Rolling stop/start one broker node | Cluster keeps quorum; clients reconnect and queues recover |
| CT-14 | Rolling stop/start one app pod | In-flight deliveries ACK or requeue; zero lost business work |
| CT-15 | Old/new consumers on same work queue | Neither assumes broadcast copy; version guards hold |
| CT-16 | Request/reply | `correlationId`, `replyTo`, timeouts, and late replies behave properly |
| CT-17 | TLS/permissions and vhost | New client authenticates cleanly and never creates resources in wrong vhost |
| CT-18 | App rollback via feature flag | Old app handles backlog/new events per contract |
| CT-19 | Blue-green broker rehearsal (if needed) | Backlog migrated/reconciled; duplicates managed |
| CT-20 | Observation across slow-retry window | Zero missing events or delayed DLQ spikes post-rollout |

### 12.2. Fault Injection Lab Exercise

```mermaid
sequenceDiagram
    participant P as New-version producer
    participant R as RabbitMQ cluster
    participant C as Rolling consumer
    participant D as DB + inbox
    P->>R: Publish E42
    R-->>P: Confirm ACK (or lost response)
    R->>C: Deliver E42
    C->>D: Transaction + inbox(E42) + side effect
    D-->>C: COMMIT
    Note over C,R: SIGTERM/Kill before ACK reaches broker
    R->>C: Redeliver E42 to surviving pod
    C->>D: E42 already in inbox -> no side effect
    C-->>R: ACK
```

Concrete steps:

1. Stand up a **lab** RabbitMQ cluster with full members; verify quorum queues hold expected member counts.
2. Emit N events with `eventId`s and business ordering; await publisher confirms.
3. Stop **one** RabbitMQ node under live traffic; observe reconnects, re-elections, and confirm latency.
4. Stop **one** consumer pod right after DB commit and before ACK (using test hooks or fault injection, not guessing with `sleep`).
5. Start the new consumer and reconcile event IDs: **zero lost confirmed events**, zero duplicate side effects.
6. Intentionally publish to an unbound routing key and verify returns; send malformed payloads and verify DLQ.
7. Rehearse an **app rollback**, verifying draining, idempotency, and old consumers reading new events within contract.

Never inject destructive faults—killing broker nodes, purging queues, applying data-dropping policies, or blocking networks—in production without an approved safety plan, authorization, and change window.

## 13. Rollback Differs for Every Change Layer

| Failed Change | What You Can Do | What You Must **Not** Assume |
|---|---|---|
| App image / consumer code | Revert deployment or flag to old version **if it still parses queued data** | Old app always parses new schemas |
| Producer v2 format | Disable v2 emission; keep v2-capable consumers until backlog clears | Turning off the flag converts already-published v2 messages back to v1 |
| Additive routing/binding | Stop new route after reconciling; keep old queue/wait for drain | Deleting v2 queue immediately loses no messages |
| `RabbitAdmin` mismatch | Restore equivalent declaration or run planned migration | Deleting and recreating queues is a safe rollback |
| Broker node version | Halt rollout, investigate; follow official docs/blue-green recovery | Downgrading RabbitMQ is supported |
| New feature flags | Keep target-compatible cluster or execute tested DR plan | New flags can be turned off so old nodes rejoin |
| DB schema | Expand-contract and forward-compatible migrations | Reverting app images reverts committed data |
| Duplicate events | Idempotent inbox/outbox and reconciliation | Switching protocols eliminates duplicates automatically |

**Clearly separate rollback from restore:** rolling back an app shifts code/traffic; restoring messages/databases recovers data per RPO/RTO and rehearsed backups. Never call a "rollback successful" while un-reconciled backlogs or DLQs remain.

### Runbook to Halt Rollout on Gate Failure

1. **Freeze** further upgrades; do not stop additional broker nodes or pods.
2. Capture versions, feature flags, timestamps, queues/vhosts, and failing correlation IDs.
3. Classify the failure: broker quorum/connections, publisher routing/confirms, converter/schema, consumer ACK/DB, or plugin/TLS.
4. For app canaries: disable new traffic via feature flag, drain/stop new listeners, preserve queues/backlog, and start the old version **only if contract-compatible**.
5. For brokers: prioritize **stabilizing the current target cluster** and restoring quorum rather than blindly downgrading.
6. Reconcile outbox ↔ publish outcomes ↔ inbox/DB ↔ retries/DLQ; replay confirmed-missing events.
7. Document root cause, add missing tests, and resume only after an owner signs **go**.

## 14. Concrete Walkthrough: RabbitMQ 3.x to 4.x Plus Spring App Upgrade

This is a **thought-process example**, not advice for a single specific version pair. Suppose a system runs RabbitMQ 3.x and Spring Boot 3.x and plans to move to RabbitMQ 4.x.

### Phase 0 — Assessment

- Identify exact patch releases and check the **version upgradability matrix**; some 3.x → 4.x paths require intermediate hops.
- Inventory queues: if any **mirrored classic queues** remain, plan migrating off that feature removed in RabbitMQ 4.0.
- Audit classic/quorum/stream queues, `x-queue-type`, DLX, TTL, quorum membership, Khepri (if used), and deprecated features.
- Compare **JDK/Spring Boot/Spring AMQP** against AMQP clients and the target broker; do not blindly upgrade everything simultaneously if the current client stays supported.

### Phase 1 — Lock Contracts and Prepare Code

- Add JSON test fixtures covering old/new producers and old/new consumers.
- Ensure durable `messageId`/business `eventId` and idempotent consumer inboxes.
- Enable publisher confirms/returns, DLQ monitoring, and Spring listener graceful shutdown.
- When migrating classic → quorum, create a **new queue** and cutover plan instead of redeclaring the same name.

### Phase 2 — Staging Broker Rehearsal

- Clone **realistic topology and load profiles** without sensitive customer data.
- Rehearse every hop of the supported upgrade path, verifying quorum before each node.
- Verify the mixed-version window, feature flags, replica sync, and post-restart recovery.
- Record step timings and error recovery; prepare blue-green/restore fallbacks if downgrades are unsupported.

### Phase 3 — Production Rolling Broker Upgrade

- Freeze unrelated topology changes.
- Upgrade one node, verify its gate, then move to the next.
- After all nodes pass health checks, enable new stable feature flags and rebalance if needed.
- Reconcile queue/exchange/binding counts, pending/outbox counts, consumer rates, and confirmed events.

### Phase 4 — Rolling Application and Canary

- Deploy one canary pod; test both old publisher → new listener and vice versa.
- Keep old consumers able to parse new formats before enabling new producer formats.
- Expand by cohort while watching p99, duplicates, DLQ, readiness, and shutdown draining.
- Remove legacy APIs/headers/queues only after zero old-version replays remain.

### Phase 5 — Post-Deploy Observation

- Keep dashboards and logs open long enough to catch delayed retries/backoffs/DLQs.
- Verify no stray old consumers remain connected, no orphaned queues exist, and no quorum gaps persist.
- Record results, tested version matrices, and lessons learned in runbooks; close the change ticket only after business reconciliation.

## 15. Go/No-Go Decision Checklist

| Question | Passed? |
|---|---|
| Broker upgrade path, Erlang, and plugins officially supported? | [ ] |
| Cluster healthy with zero abnormal alarms or partitions? | [ ] |
| Quorum/streams keep majority when stopping the next node? | [ ] |
| Stable feature flags checked before, during, and after upgrade? | [ ] |
| Definitions backup and rehearsed message backup/restore ready? | [ ] |
| Zero target-removed features left (e.g., classic queue mirroring)? | [ ] |
| Exchanges/queues/bindings and `RabbitAdmin` ownership clear? | [ ] |
| Old consumer ↔ new producer and new consumer ↔ old producer tests pass? | [ ] |
| Message IDs, schemas, headers, retries/DLQ tested? | [ ] |
| Publisher confirms/returns and post-commit ACKs verified? | [ ] |
| Consumers idempotent across SIGTERM and dropped connections? | [ ] |
| Readiness/graceful shutdown/termination grace sized for workload? | [ ] |
| SLOs, metrics, gate approvers, and rollout-halt runbooks defined? | [ ] |
| App rollback compatible with messages emitted by the new app? | [ ] |
| Broker fallback plan ready when downgrades are unsupported? | [ ] |
| Post-wave reconciliation plan covers outbox, inbox, backlog, and DLQ? | [ ] |

## 16. Common Misconceptions

1. **"Any old and new RabbitMQ versions can coexist during rolling upgrades."** Only **documented upgrade-matrix paths** are supported.
2. **"Three cluster nodes means stopping one is always safe."** Quorum depends on **actual per-queue/stream members**, not total cluster nodes.
3. **"Kubernetes reporting Pod Ready means quorum is healthy."** Pod readiness never proves Raft membership, disk headroom, or leader sync.
4. **"Enable all feature flags mid-mixed-version cluster to unlock features early."** New flags can block old nodes from rejoining; enable only after full cluster compatibility.
5. **"Swapping back to the old broker image is a rollback."** RabbitMQ does not support downgrades as a reliable operation.
6. **"Exporting definitions backs up messages too."** Definitions capture topology/config, **not** queued message backlogs.
7. **"`RabbitAdmin` redeclaring the same queue name swaps classic to quorum."** Queue type is immutable at creation and requires migration.
8. **"Deploying new producers first is always safe."** Old consumers may choke on new payloads/headers; run contract tests first.
9. **"Graceful pod stops never cause redeliveries."** Timeouts, crashes, or dropped connections still requeue unacked deliveries.
10. **"Attach old and new consumers to one queue to shadow-test."** They act as competing consumers instead of each getting copies.
11. **"Publisher confirm ACK means the consumer committed DB."** Publish confirms and consumer ACKs are independent; use business inbox/outbox.
12. **"Changing Java type headers won't affect other consumers."** Class/type-mapping consumers break even when JSON bodies match.
13. **"Changing `prefetch` and pod counts together won't affect outcomes."** In-flight counts, completion order, and DB load all shift; benchmark against SLOs.
14. **"Rolling back the app undoes database writes and published messages."** Reverting code/traffic never erases committed side effects.
15. **"Once the rollout finishes, we're done."** Keep an observation window for delayed retries, DLQs, lag, and reconciliation.

## 17. Self-Check Questions

1. Name **four** compatibility layers beyond broker version to check before rolling upgrades in Spring AMQP.
2. Why can't you assume a valid rolling upgrade path just because a target RabbitMQ Docker image exists?
3. At which stages should feature flags be checked/enabled, and why avoid enabling new flags while old nodes remain?
4. A cluster has three nodes, yet a quorum queue has only one member. Is stopping the node holding that member safe? Why or why not?
5. How do `rabbitmq-diagnostics check_if_node_is_quorum_critical`, `rabbitmq-upgrade await_online_quorum_plus_one`, and `rabbitmq-upgrade drain` differ?
6. If `rabbitmq-upgrade drain` already ran and you abort before restarting, how do you restore traffic?
7. Which classic queue feature did RabbitMQ 4.0 remove that forces some 3.x systems to migrate topology first?
8. Why are exporting definitions and backing up message data two separate problems?
9. When a new producer adds an optional JSON field, which old/new producer-consumer pairs must be tested?
10. Why doesn't `maxUnavailable=0` guarantee consumers finish messages in exact order?
11. If a consumer ACK drops after DB commit, what prevents a second side effect on redelivery?
12. If `PRECONDITION_FAILED - inequivalent arg` appears after a canary, should you delete the old queue so `RabbitAdmin` recreates it? Why or why not?
13. When should you pick a blue-green cluster over rolling broker upgrades, and what Shovel/bridge risks must be checked?
14. How must an app rollback plan handle messages emitted by the new producer during the canary?
15. Outline a runbook covering preflight, C → B → A node upgrades, consumer canary, and go/no-go metrics for an ordering system.

**Key takeaway:** Rolling RabbitMQ and Spring AMQP upgrades succeed only when you verify **valid version paths, quorum, Erlang, plugins, feature flags, and storage** before every step—while ensuring **old/new producers and consumers share compatible wire contracts**. Follow **expand → gated rolling broker → rolling app/canary → contract**, protecting data with publisher confirms, post-commit ACKs, outbox/inbox, and DLQs. When a gate FAILS, **halt expansion first**, diagnose, and recover cleanly for the exact layer—and **never treat broker downgrades as a default rollback**.

### Official References

- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): strategies, version upgradability matrix, Erlang/OTP, backups, downgrades, and quorum checks.
- [RabbitMQ — Rolling (in-place) Upgrade](https://www.rabbitmq.com/docs/rolling-upgrade): per-node cycles, mixed-version windows, feature flags, and Kubernetes examples.
- [RabbitMQ — Erlang Version Requirements](https://www.rabbitmq.com/docs/which-erlang): RabbitMQ/Erlang matrix to verify per patch release.
- [RabbitMQ — Feature Flags](https://www.rabbitmq.com/docs/feature-flags): flag enabling rules, node rejoin support, and irreversibility.
- [RabbitMQ — rabbitmq-upgrade CLI](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8): `drain`, `revive`, `await_online_quorum_plus_one`.
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions): definitions cover topology/permissions, not message data.
- [RabbitMQ — Blue-Green Upgrade](https://www.rabbitmq.com/docs/blue-green-upgrade): cluster migration, cutover, reconciliation, and downtime reduction strategies.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum membership and immutable queue types.
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/release-information/deprecated-features-list): classic queue mirroring and removed/restricted features.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): managing `RabbitListenerEndpointRegistry`, stopping/starting containers.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `shutdownTimeout`, `forceStop`, `forceCloseChannel`, prefetch.
- [Spring AMQP — Resilience and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): reconnects, `RabbitAdmin`, retries, and recovery.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): lifecycle timeouts and HTTP server shutdown.
- [Spring Boot — Configuration Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): RabbitMQ, listener, publisher confirm, and lifecycle properties.
