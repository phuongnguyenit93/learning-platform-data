# Migrating Away from Legacy Classic Queue Mirroring When Unsupported by the Broker

## 1. Why Must You Migrate?

In the **SPRING_AMQP** module, Java applications publish messages via `RabbitTemplate`, route using exchanges/routing keys/bindings, and consume via `@RabbitListener`. In production, beyond retries, dead-lettering, publisher confirms, consumer acknowledgements, and transactions, we also need **availability and data safety when a RabbitMQ node fails**.

Older RabbitMQ deployments may use **classic queue mirroring**, often called **classic mirrored queues (CMQ)**, to replicate messages across nodes. For example, a policy once used in RabbitMQ 3.x:

```json
{
  "ha-mode": "all",
  "ha-sync-mode": "automatic"
}
```

This policy tells classic queues to be mirrored. However, classic queue mirroring **was deprecated in 2021 and completely removed in RabbitMQ 4.0**. Upgrading without reviewing queue types and HA can leave the application publishing and consuming normally while **no longer having the replication guarantee the system previously relied on**.

Key distinctions:

| Concept | RabbitMQ 3.13 | RabbitMQ 4.x |
| --- | --- | --- |
| Regular classic queue (CQ) | Supported. | **Still supported**, but **without mirroring**. |
| Classic queue mirroring (CMQ) | Still supported in older branches; deprecated. | **Removed**. |
| Quorum queue (QQ) | Supports Raft-based replication. | Primary choice for **durable, replicated work queues**. |
| RabbitMQ Streams | Supports log/offset and stream-model replication. | Suitable for certain replay, retention, and large fan-out use cases; semantics differ from queues. |

**Lesson topic:** safely migrating off legacy `ha-mode`/mirroring configurations, choosing the right target queue type, and upgrading both the broker and Spring AMQP applications without sacrificing message integrity.

> **Migration ≠ deleting the old queue and creating a quorum queue with the same name.** Queue types and storage engines differ; RabbitMQ will not convert an existing classic queue holding data into a quorum queue via redeclaration.

### Running Scenario

Suppose an order service runs as follows:

```mermaid
flowchart LR
    P["Order API<br/>RabbitTemplate"] --> EX["orders.events<br/>direct exchange"]
    EX --> Q["orders.work<br/>classic mirrored queue"]
    Q --> A["@RabbitListener<br/>orders-consumer"]
    Q -->|"reject / DLX"| D["orders.dead<br/>DLQ"]
```

Cluster **Blue** runs RabbitMQ 3.13 on three nodes with `orders.work` using a mirroring policy. The goal is to stand up **Green** running RabbitMQ 4.x, convert the work queue to a **quorum queue**, update Spring AMQP, drain/transfer the backlog, and keep these guarantees intact:

- Events accepted by the API are never silently lost.
- Messages may be redelivered, but **must never cause duplicate business side effects**.
- Producers distinguish confirms, returns, and timeouts/unknown outcomes.
- DLX/DLQ and retries do not lose routes; new workers run stably.
- Rollback paths, checkpoints, and reconciliation data exist before decommissioning Blue.

## 2. Understanding HA Architecture Differences

### 2.1. Legacy Mirrored Classic Queues

```text
RabbitMQ 3.13 cluster (Blue)

Node A                      Node B                Node C
orders.work (leader) -----> orders.work mirror -> orders.work mirror
                            (synced per policy)
```

A classic mirrored queue has one leader and mirrors/followers. Operations pass through the leader and propagate to mirrors via the legacy mechanism. With `ha-mode: all` or `exactly`, the policy dictates mirroring scope; `ha-sync-mode` and promotion options govern synchronization and failover.

Some mirrors can be **unsynchronized** during node failures or while syncing backlogs. Never assume "three copies exist" means **all three copies are up to date and zero messages can ever be lost**.

### 2.2. Modern Quorum Queues

```text
RabbitMQ 4.x cluster (Green)

Node A (leader)       Node B (member)       Node C (member)
      |--------------------|---------------------|
      |            Raft replication            |
      +------ majority agreement / quorum -----+
```

A quorum queue is a **Raft**-replicated queue with a leader and members. With a replication factor of 3, majority is **2/3**; losing one member still allows progress as long as majority remains and cluster conditions hold. If majority is lost, the queue cannot serve operations requiring consensus even if the remaining node stays alive.

When publisher confirms are properly used, RabbitMQ confirms according to the quorum queue's replication guarantees. Consumers still need acknowledgements and idempotent processing; **quorum queues do not automatically provide end-to-end exactly-once semantics**.

### 2.3. Quick Comparison

| Criterion | Mirrored Classic Queue | Quorum Queue |
| --- | --- | --- |
| Status in RabbitMQ 4.x | Mirroring removed. | Supported. |
| Message replication | Legacy mirroring mechanism. | Raft consensus/majority. |
| Data safety and failover | Depends on mirror sync/promotion; harder to predict under some faults. | Explicit consistency/failover guarantees by design. |
| Queue type on declare | Classic, mirrored via policy. | `x-queue-type=quorum` or matching DQT. |
| Durable/exclusive | Classic supports various queue variants. | Quorum must be durable; never for transient/exclusive queues. |
| Poison-message handling | Relies on retry/DLX/app logic. | Supports `delivery-limit` per version/config. |
| DLX | Supported, but lacks quorum at-least-once DLX mode. | Offers extra dead-lettering modes when prerequisites are met. |
| Disk/replication | Legacy mirror replication cost. | Raft log and majority replication: requires disk I/O, node capacity, and throughput sizing. |

**Version compatibility note:** Features such as priorities, delayed retries, and quorum policies evolved across RabbitMQ 3.13, 4.0, and newer 4.x releases. Do not apply a newer 4.x feature table blindly to older 4.x releases; check documentation for your **exact target broker version**.

## 3. Choosing Quorum, Non-Mirrored Classic, or Stream

Not every queue once covered by `ha-mode` should become a quorum queue. An overly broad regex policy may have accidentally mirrored reply queues or transient queues.

| Workload Type | Typical Best Choice | Reason |
| --- | --- | --- |
| Orders/payments/long-lived tasks needing HA, consumer ack, and producer confirms | **Quorum queue** | Durable replication and resilience. |
| Transient request/reply, connection-scoped reply queues, non-persistent messages | **Non-mirrored classic queue** or **Direct Reply-To** | Quorum is not designed for exclusive/transient or high-churn queues. |
| Messages needing no replication and easily regenerated | **Non-mirrored classic queue** | Lower overhead; accepts risk if the hosting node fails. |
| Long-lived event logs, multiple independent consumers, offset/retention replay | **RabbitMQ Stream** | Log/offset semantics differ from queue consume/ack. |

**Base decisions on SLO/RPO/RTO and data contracts**, not merely swapping `ha-mode` for a different JSON key. For AMQP 0-9-1 apps using `RabbitTemplate` and `@RabbitListener`, migrating a work queue to quorum preserves most interfaces. Moving to Streams requires redesigning offsets, routing, retention, consumer groups, and client/container APIs.

### 3.1. Signs Quorum Is the Wrong Choice

- Queues are created and deleted thousands of times per hour per request.
- Exclusive or non-durable queues used for transient RPC.
- Messages do not need retention; the app accepts at-most-once delivery.
- The primary need is very long log replay/retention with massive backlogs.
- The cluster lacks sufficient nodes, disk I/O, or quorum placement for HA targets.

**Classify every queue** before drafting a migration manifest: `TO_QUORUM`, `KEEP_CLASSIC_NONREPLICATED`, or `REDESIGN_STREAM`.

## 4. Inventorying Mirroring Footprints Before Upgrading

Run inventory commands only on **approved brokers/vhosts**, saving outputs with timestamps and source versions. Start with read-only commands:

```bash
rabbitmqctl status
rabbitmq-diagnostics cluster_status
rabbitmqctl list_feature_flags

rabbitmqctl list_vhosts
rabbitmqctl list_policies -p /orders

rabbitmqctl list_queues -p /orders \
  name type durable arguments messages messages_ready \
  messages_unacknowledged consumers

rabbitmqctl list_bindings -p /orders
```

### 4.1. Detecting Legacy `ha-*` Policies

RabbitMQ **3.13** provides two diagnostic commands specifically for classic queue mirroring:

```bash
# Run only while broker 3.13 still supports these commands.
rabbitmq-diagnostics check_if_cluster_has_classic_queue_mirroring_policy

rabbitmq-diagnostics list_policies_with_classic_queue_mirroring \
  -s --formatter=pretty_table
```

The first check exits non-zero if the cluster still has any mirroring policy. The second lists matching policies. **Do not run them on RabbitMQ 4.x and assume no mirrors exist because the commands do not exist**: mirroring was removed from 4.x.

Legacy keys to look for:

```json
{
  "ha-mode": "exactly",
  "ha-params": 2,
  "ha-sync-mode": "automatic",
  "ha-promote-on-shutdown": "when-synced",
  "ha-promote-on-failure": "when-synced",
  "ha-sync-batch-size": 4096
}
```

The JSON values above are merely examples of previously used keys, **not a recommended policy**. Some systems used `ha-mode: all` or `nodes`. During migration, strip these legacy keys from policies/definitions and never bring them into Green configs; **there is no feature flag in RabbitMQ 4.x to re-enable classic mirroring**.

### 4.2. Inventorying Replica State

On a **3.13** broker, record:

- Which queues are mirrored, where leaders reside, and whether mirrors are synced.
- Which queues hold ready/unacked backlogs, large payloads, or long retention.
- Whether the cluster has memory/disk alarms, network partitions, or unhealthy nodes.
- Consumer counts, publisher counts, connection counts, ingress, and ack rates.
- Which policies combine **DLX, TTL, max-length, overflow** alongside `ha-*` keys.
- DLQs, retry queues, alternate exchanges, queue bindings, and owners.

When stopping or restarting old nodes, **sync mirrors first** to reduce message loss risk. RabbitMQ 3.13 includes a health check:

```bash
# Useful only for mirrored classic queues on RabbitMQ 3.13.
rabbitmq-diagnostics check_if_node_is_mirror_sync_critical
```

This check identifies whether a node leads any unsynchronized mirrors. Never perform rolling node restarts when replication status is unclear. Before migrating, have tested snapshots/backups, recovery procedures, and a rehearsed rollback plan.

### 4.3. Use an Inventory Matrix Instead of Editing Cluster-Wide Policies

| Vhost / Queue | Mirrored? | Purpose | DLX/TTL | Target | Owner |
| --- | --- | --- | --- | --- | --- |
| `/orders / orders.work` | Yes | Order processing | DLX `orders.dlx` | Quorum | Orders team |
| `/orders / orders.dead` | Yes | Poison DLQ | Separate retention | Quorum or storage per SLO | SRE |
| `/orders / amq.reply.*` | Yes due to broad regex | Temp replies | Auto-expire per lifecycle | Classic / Direct Reply-To | Application team |
| `/logs / audit.events` | Yes | Replay/long-term log | Retention | Evaluate Stream | Platform team |

Never assume an `ha` policy affects only one queue. A `.*` regex inside a vhost can match multiple queues with completely different lifecycles.

## 5. Compatibility Rules When Upgrading RabbitMQ 3.x → 4.x

### 5.1. Separate Two Tasks: Changing Queue Type vs. Upgrading Cluster Version

**Upgrading the broker** does not automatically convert mirrored classic queues to quorum. **Changing queue types** also does not happen just by editing a Spring bean:

```java
// Broker already has an existing classic queue named orders.work.
// This does NOT convert the queue in place:
QueueBuilder.durable("orders.work").quorum().build();
```

If the old queue still exists, redeclaring with `x-queue-type=quorum` usually triggers `406 PRECONDITION_FAILED` (aside from cases where equivalence checks are relaxed via config, which **still does not migrate data**). You must plan to **create new queues and transfer messages/consumers/publishers**, or build a **new cluster/vhost** and import the target topology.

### 5.2. Upgrade Paths Depend on Source and Target Versions

Per RabbitMQ 4.0 documentation, direct in-place upgrades to **4.0** are supported from **3.13**, provided required stable feature flags are enabled beforehand. If your system is still on 3.10, 3.11, or 3.12, never "jump" blindly: read the target version's support matrix and release notes for each hop.

```bash
# Read-only during planning:
rabbitmqctl list_feature_flags --formatter=pretty_table
```

Enabling feature flags is an **irreversible change** that affects version compatibility during rolling upgrades; only enable them at approved checkpoints. RabbitMQ 3.13 also has cases like experimental `khepri_db` that cannot upgrade in place to 4.0; choose **blue-green migration** there instead of forcing a rolling upgrade.

**Important:** Upgrade instructions for `4.0` do not guarantee a shortcut from 3.13 straight to every future 4.x release. Always verify version upgradability, Erlang/OTP compatibility, plugins, feature flags, disk formats, OS, and backup procedures for your **exact target version**.

### 5.3. Do Not Keep Applying Mirroring Policies After Upgrading

Keys like `ha-mode`, `ha-params`, `ha-sync-mode`, `ha-promote-*`, and `ha-sync-batch-size` are legacy configuration. They **do not** make classic queues in 4.x replicated. If definitions contain them, transform or clean them during import or policy setup per documentation. Never leave legacy policies around as a false indicator of HA.

Also remember: a non-mirrored classic queue in 4.x works normally while all nodes are healthy; **a passing "publish/consume" test does not prove the queue is replicated**.

## 6. Choosing a Migration Strategy

| Strategy | Best When | Pros | Risks / Control Points |
| --- | --- | --- | --- |
| **Dual-cluster blue-green** | High safety desired; changing broker version and queue type together. | Blue remains intact for rollback; Green can be provisioned/tested ahead of time. | Requires temporary infrastructure, topology sync, and clean backlog transfer. |
| **Blue-green + Queue Federation** | Minimal downtime needed; connectivity exists between clusters. | Green consumers can pull messages from Blue during cutover. | Links/policies/consumer ordering, lag, and cleanup must be verified. |
| **Blue-green + Shovel** | Explicit backlog transfer needed; brief transfer phase acceptable. | Shovel moves messages between brokers/queues. | At-least-once semantics, ordering, duplicates, credentials, rate limits. |
| **New vhost on same cluster** | Not changing broker version yet; shifting queue types by vhost with manageable connection changes. | Isolates new namespace. | Does not isolate cluster-wide risks; must move messages, permissions, and bindings. |
| **In-place same vhost, v2 queues** | Maintenance window allows pausing per-queue producers/consumers with solid rollback. | Less extra infrastructure. | Requires tight cutover, avoiding premature deletion of old queues, downtime/ordering care. |
| **Drop mirroring, keep classic** | Queue truly does not need replication. | Minimal semantic change. | Node failure hosting the queue affects availability/data safety. |

**Recommendation for critical business queues:** prefer **blue-green with quorum queues** and `eventId` reconciliation. For temporary queues needing no HA, use non-mirrored classic or Direct Reply-To instead of forcing everything into quorum.

### 6.1. Distinguishing Definitions from Data

```text
Export/import DEFINITIONS:
  users, vhosts, permissions, policies,
  exchanges, queues, bindings, parameters...
  DOES NOT include queued messages

Federation / Shovel / App replay:
  transfers MESSAGES from source to target
  has delivery/ack semantics and possible duplicates
```

Successfully exporting/importing definitions **does not** mean Blue's backlog appeared on Green. This is a very common migration mistake.

## 7. Blue-Green Migration Following Modern RabbitMQ Guidance

RabbitMQ has documented an upgrade flow using **`rabbitmqadmin` v2**, tested against Blue 3.13.7 and Green 4.1.2. The commands below illustrate concepts from that guide; **never run them verbatim in production** before verifying tool versions, credentials, vhosts, SSL policies, queue features, and your organization's rollout plan.

```mermaid
flowchart LR
    P["Legacy producer"] --> B["Blue: RabbitMQ 3.13<br/>CMQ"]
    B -->|"Controlled Queue Federation<br/>or Shovel"| G["Green: RabbitMQ 4.x<br/>Quorum queue"]
    G --> C["Consumers migrated to Green"]
    N["Producers cut over to Green<br/>after checkpoint"] --> G
```

### Phase 0 — Prepare and Safeguard the Blue Source

1. Identify the supported target RabbitMQ 4.x version, Erlang/OTP, and compatible plugins.
2. Verify the 3.13 cluster is healthy, free of critical alarms, with synced mirrors and enough disk/CPU to drain backlog.
3. Inventory every vhost/queue/exchange/policy, consumer group, producer routing, outbox, DLX, and retention rule.
4. Prepare dedicated Green credentials/permissions, TLS/mTLS trust, inter-cluster networking, and transfer tools.
5. Prepare backup/restore per runbook; **definitions JSON backs up metadata only**, not messages.
6. Record the time window, accepted/processed event IDs, ready/unacked counts, retry/DLQ state, node counts, and queue leaders before starting.
7. Rehearse fully on staging, including rollback and disconnects between publish and confirm.

### Phase 1 — Provision Green with Right Capacity

Critical work quorum queues need an appropriate member count—**typically 3** across at least 3 suitable nodes for HA. A 3-node cluster does not guarantee every quorum queue has 3 well-placed members: verify member and leader placement **per queue**.

```bash
# Observation commands, e.g., on Green after provisioning:
rabbitmq-diagnostics cluster_status
rabbitmqctl list_queues -p /orders \
  name type durable messages messages_ready \
  messages_unacknowledged consumers
```

Ensure Green has adequate disk IOPS, memory, network, replication bandwidth, and consumer capacity; quorum queues write Raft logs and replicate by majority, so their performance profile differs from legacy mirrors.

### Phase 2 — Export Definitions from Blue and Transform Policies

`rabbitmqadmin` v2 provides **transformations** tailored for CMQ → QQ:

```bash
# Assumes rabbitmqadmin v2 is configured for the Blue node:
# Export contains METADATA ONLY, NO messages.
rabbitmqadmin --host blue definitions export \
  --file blue.json \
  -t prepare_for_quorum_queue_migration,drop_empty_policies
```

The `prepare_for_quorum_queue_migration` transform **converts queues matched by mirroring policies into quorum queues in the definitions** and strips incompatible mirroring keys. `drop_empty_policies` removes policies left empty after stripping legacy keys.

**Before importing:**

- Review the `blue.json` diff carefully to verify which queues become `quorum` and which remain `classic`.
- Inspect bindings/exchanges, DLX/TTL policies, queue arguments, and queue types per vhost.
- Watch out for `.*` policy regexes: if a mirroring policy matched temporary queues, the transform may mark them as quorum **inappropriately**; remove non-replicated queues from mirroring before exporting or adjust the manifest explicitly.
- Never publish/commit `blue.json` containing users, permissions, or secret-related fields to public repos, chats, or logs.
- Transformations handle common patterns; verify compatibility of all queue features before approving the file.

### Phase 3 — Import Definitions into Green

```bash
# Assumes Green has import permissions and rabbitmqadmin v2:
rabbitmqadmin --host green definitions import --file ./blue.json
```

Verify:

- `orders.work` on Green has **type=quorum** if selected for migration.
- No `ha-mode`/`ha-sync-mode` remains in target policies or definitions.
- DLX, bindings, TTL, retry queues, users/vhosts, and permissions are valid.
- Queue leaders/members are distributed across desired nodes; **do not just check queue counts**.
- Ready/unacked on Green may still read **0** because **messages have not transferred yet** — this is expected during import.

If import hits `PRECONDITION_FAILED inequivalent arg`, Green may already hold a resource with the same name and different type/arguments. Never delete queues blindly; identify the manifest/owner and resolve conflicts in staging or per migration plan.

### Phase 4 — Configure Queue Federation Between Blue and Green

In RabbitMQ's recommended approach, Green links to Blue via **queue federation**. On Green:

1. Enable/verify the federation plugin and management integration.
2. Create a **federation upstream** pointing to Blue with a dedicated user, TLS, and permissions on the exact vhost.
3. Apply a federation policy to target queues. For queues with an existing policy, `rabbitmqadmin` v2 supports **policy overrides**; for queues unmatched by any policy, use a dedicated blanket policy.
4. Confirm federation links report **running** before switching applications.

Reference inspection commands:

```bash
rabbitmqadmin --host green federation list_all_links
rabbitmqadmin --host green policies list
```

Conceptual policy commands (verify exact names in the vhost; do not run outside a migration window):

```bash
# Policy override for an existing "orders" policy on Green:
rabbitmqadmin --host green policies declare_override \
  --name orders \
  --definition '{"federation-upstream":"cmq-qq-migration"}'

# Blanket policy for queues not covered by another policy:
rabbitmqadmin --host green policies declare_blanket \
  --name cmq-qq-migration_blanket \
  --apply-to queues \
  --definition '{"federation-upstream":"cmq-qq-migration"}'
```

Here the `cmq-qq-migration` upstream must be **created beforehand** and the federation plugin must be active. Because upstream creation takes URIs with credentials, this lesson omits embedded passwords; use a **secret manager or `rabbitmqadmin` v2 config**. Refer to the 2025 guide for full organizational syntax.

**Semantics to understand:** Queue federation transfers messages from upstream Blue on demand when Green consumers need work and the local queue is empty. Thus a `running` link **does not prove all backlog has transferred**. Monitor Blue/Green queue depths, federation status, consumer ACKs, and business event reconciliation.

### Phase 5 — Cut Over Consumers to Green *First*

In the Queue Federation blue-green sequence:

1. Grant Green credentials to consumers and verify Spring AMQP compatibility, ack modes, and converters.
2. Start a canary consumer on Green and publish/consume a tagged canary event with a distinct ID.
3. Measure Green `messages_ready/unacknowledged`, ack rates, DB transactions, and DLQs.
4. Roll remaining consumers over in waves. Watch federation links pull messages from Blue and verify idempotent processing.
5. Ensure no listener accidentally consumes both Blue and Green simultaneously with un-deduplicated side effects.

**Important:** Federation works best with prepared topology and consumer models; having Blue and Green consumers active together can cause message contention or duplicates across failure windows. If ordering matters, plan an **aggregate-level pause/drain**.

### Phase 6 — Cut Over Producers to Green *Afterward*

Once Green consumers are healthy and Blue's backlog is drained/transferred as planned:

1. Throttle or stop Blue producers **after durably persisting accepted events in the outbox**, so no new requests are lost.
2. Record a final checkpoint: attempted/confirmed/returned/unknown publishes, Blue ready/unacked counts, retry/DLQ state, and non-terminal event IDs.
3. Point `RabbitTemplate`/outbox dispatchers to Green, keeping the same `eventId` and routing contract or verified versioned routing.
4. Enable Green producers **in phases**, monitoring publisher confirms, mandatory returns, and consumer business completions.
5. If Blue has a massive backlog that cannot drain fast enough, RabbitMQ docs note adding a **Shovel**; never run multiple transfer paths over the same messages simultaneously without evaluating races, duplicates, and ordering.

**Never treat a publish confirm ACK as consumer completion.** Reconcile by event ID and DB state, especially for `UNKNOWN` publish outcomes during connection cutover.

### Phase 7 — Validate, Keep Blue for Rollback, Then Clean Up

Only after verifying:

- Producers and consumers actually connect to Green on the right vhost/user.
- No unintended ingress reaches Blue.
- Federation/shovel has no backlog remaining beyond approved thresholds.
- Green queues replicate across healthy members with zero quorum/resource alarms.
- DLQ/retries are normal and event IDs reconcile cleanly.

Proceed to remove **temporary override/blanket policies**, federation upstreams, and transfer resources per change request. Do not delete Blue the moment Green dashboards show traffic; keep a rollback window matching data sensitivity and operational SLAs.

## 8. Two Alternatives: Shovel Backlog Transfer or Controlled Downtime

### 8.1. When to Use Shovel

**RabbitMQ Shovel** is a plugin that moves messages from a source to a destination, including across clusters or vhosts. It fits when you need deterministic backlog transfer along an explicit path rather than relying purely on queue federation pull behavior. During migration, a shovel can consume from a Blue classic queue and republish to a Green queue/exchange.

```mermaid
sequenceDiagram
    participant B as Blue classic queue
    participant S as Shovel
    participant G as Green quorum queue
    participant C as Consumer Green
    B->>S: deliver eventId=E-51
    S->>G: republish E-51
    G-->>S: publisher confirm
    S->>B: acknowledge source delivery
    G->>C: deliver E-51
    C->>G: consumer ack
```

To prioritize safety, configure Shovel to ack the source **after the destination publish is confirmed**, where supported by your version/plugin. This limits message loss if the target path fails, though a crash **between destination confirm and source ack** can transfer the same message **twice**. Thus **Shovel never replaces idempotent consumers and event IDs**.

### 8.2. Never Enable Multiple Transfer Paths Over the Same Backlog

If **Queue Federation is transferring messages** and you add a Shovel reading the same source, the two mechanisms compete for messages and complicate ordering and tracking. Using both should follow a rehearsed RabbitMQ playbook with explicit sources/destinations, rates, ack modes, and idempotency.

In every case:

- Verify the source is the **exact Blue vhost/queue**, not accidentally a DLQ or retry queue.
- Bound in-flight counts, transfer rates, and memory footprint.
- Monitor `source ready/unacked`, `destination ingress/ready`, shovel errors/reconnects, and consumer commits.
- Never rely on `source ready=0` alone; `unacked` messages may still sit in Shovel or consumers.
- Decommission Shovel only after both sides and business state are reconciled.

### 8.3. Short Application Downtime Option

If the system allows a maintenance window:

1. Stop **new publishes to Blue** while persisting accepted requests in the outbox or having the API return planned maintenance responses.
2. Wait for outstanding publisher confirms or record `UNKNOWN` outcomes.
3. Gracefully shut down consumers, recording in-flight work and potential redeliveries.
4. Transfer Blue → Green messages using a tested Shovel/tool and await destination confirms.
5. Reconcile source ready/unacked, destination counts, and event IDs; inspect retries/DLQ.
6. Start Green consumers, run a canary, and then enable Green producers.

**Do not delete the source queue right after the transfer tool finishes.** Keep an audit trail and rollback plan, and verify whether any source messages were acked without recorded business completion.

## 9. Updating the Spring AMQP Application

Changing the broker queue type **does not necessarily require replacing all producer/consumer Java APIs**. With Spring AMQP over AMQP 0-9-1, applications can continue using `RabbitTemplate`, `Queue`, `DirectExchange`, `Binding`, `@RabbitListener`, and `RabbitAdmin`. However, **topology ownership and quorum constraints** must be made explicit.

### 9.1. Declaring Quorum Queues in Spring

On the **new Green cluster** (or a new v2 queue namespace), provisioner code:

```java
package example.orders;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("topology")
public class OrdersQuorumTopology {

    @Bean
    Declarables ordersTopology() {
        DirectExchange events =
                new DirectExchange("orders.events", true, false);

        Queue work = QueueBuilder.durable("orders.work")
                .quorum()
                .build();

        DirectExchange deadLetters =
                new DirectExchange("orders.dlx", true, false);
        Queue dead = QueueBuilder.durable("orders.dead")
                .quorum()
                .build();

        return new Declarables(
                events, work, deadLetters, dead,
                BindingBuilder.bind(work)
                        .to(events).with("orders.created"),
                BindingBuilder.bind(dead)
                        .to(deadLetters).with("orders.failed"));
    }
}
```

This is an **illustrative topology for a new environment**. It does not yet attach a DLX to `orders.work`; for the broker to dead-letter messages, add a **`dead-letter-exchange` / `dead-letter-routing-key` policy** or appropriate queue arguments per your migration plan. Merely declaring an exchange named `orders.dlx` and a binding to a DLQ **does not** automatically make it the DLX of `orders.work`.

Example target policy in staging:

```bash
# This policy matches only queues named orders.work
# and uses NO ha-mode/ha-sync-mode keys whatsoever.
rabbitmqctl set_policy -p /orders \
  orders-work-dlx '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues
```

If other broker policies or queue arguments overlap, inspect the **effective policy**. Review quorum queue dead-lettering strategies carefully in the next section.

### 9.2. Avoiding `PRECONDITION_FAILED` on Redeclaration

When Blue and Green are **two separate clusters**, both can keep the queue name `orders.work` — each resource lives on a different broker and can have a different queue type. However, **inside the same vhost on the same cluster**, you cannot redeclare an existing classic `orders.work` as a quorum queue with the same name:

```java
// Valid only if orders.work is new or already a matching quorum queue.
QueueBuilder.durable("orders.work").quorum().build();
```

If migrating **within the same cluster**, create a new name like `orders.work.v2` and migrate bindings/routing per plan. Avoid letting a `RabbitAdmin` bean declare across both Blue and Green with the wrong type. When managing multiple admins, check `setExplicitDeclarationsOnly(true)` and `setAdminsThatShouldDeclare(...)`.

### 9.3. Spring Boot Runtime Should Not Auto-Manage Topology During Migration

```yaml
spring:
  rabbitmq:
    host: green.rabbitmq.internal
    port: 5671
    virtual-host: /orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    dynamic: false
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 32
```

This is a **reference** config, not an optimal production recommendation. TLS requires CA/hostname verification; flipping `enabled: true` alone does not make a complete production TLS setup.

`spring.rabbitmq.dynamic=false` stops Spring Boot from auto-creating an `AmqpAdmin` bean. **It does not remove custom `RabbitAdmin` beans defined by your application code**; check component scanning, profiles, multi-broker configs, and library beans.

When topology is pre-imported/provisioned, at runtime:

- **Producers** need `write` permission on the target exchange, not queue creation rights.
- **Consumers** need `read` permission on the queue, not topology modification rights.
- **Topology provisioners** hold elevated `configure/write/read` permissions needed for binding/DLX setup.

Never grant `.*` permissions to runtime services just to silence migration errors.

### 9.4. Keeping `RabbitTemplate` and Routing Stable

```java
package example.orders;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CorrelationData publish(String eventId, String payload) {
        CorrelationData correlation = new CorrelationData(eventId);
        template.convertAndSend(
                "orders.events", "orders.created",
                payload, correlation);
        return correlation; // Does NOT mean the broker already confirmed.
    }
}
```

With `publisher-confirm-type=correlated`, `CorrelationData` lets you track broker confirms; `publisher-returns=true` and `mandatory=true` detect unroutable publishes. Callers must **await or handle callbacks** and update outbox state; never mark a send finished merely because `convertAndSend` returned.

A publisher confirm timeout during cutover has an **unknown outcome**: the broker may have received the message while the confirm never reached the producer. Retries must reuse the same `eventId`, bound outstanding work, and rely on downstream idempotency.

### 9.5. `@RabbitListener`, Consumer ACK, and Transactions

```java
package example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private final OrderProjectionService service;

    public OrdersListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void handle(String eventId) {
        service.applyIdempotently(eventId);
        // AUTO: container ACKs after the method completes normally.
    }
}
```

`OrderProjectionService` is application-implemented. It should use `@Transactional` to record the `processed_events` marker and apply business changes in **the same transaction**, returning only afterward so the container ACKs. If the Blue → Green migration triggers redeliveries or duplicates, the DB must never apply side effects twice.

**Critical distinction:** Spring AMQP's `AcknowledgeMode.AUTO` means the listener container ACKs **after the method succeeds**; it is not RabbitMQ no-ack. `AcknowledgeMode.NONE` corresponds to broker auto-ack and is unsuitable for pipelines needing delivery guarantees.

### 9.6. Quorum Queues and Prefetch

Quorum queues support consumer ACKs and per-consumer prefetch; **they do not support AMQP 0-9-1 global QoS prefetch in the same way as classic queues**. Audit any code calling `basicQos(..., global=true)`, custom container factories, and legacy configs. During migration, re-measure prefetch/concurrency and DB load rather than blindly copying values tuned for legacy mirrors.

## 10. Behavioral Differences to Test Thoroughly

### 10.1. Retries, Poison Messages, and Delivery Limits

Starting in RabbitMQ 4.0, quorum queues have a **default delivery limit of 20** depending on version; when a message fails delivery past the limit, the broker can dead-letter it per DLX or drop it if no DLX path exists. RabbitMQ 4.3 changes how `delivery-count` is incremented: not every `basic.nack/requeue` increments the failure counter like older versions. Therefore:

- **Never guess** attempt counts from the `redelivered` flag alone.
- Check `delivery-limit`/`x-delivery-limit` and how your target broker version counts failed deliveries.
- Verify Spring Retry interceptors and `defaultRequeueRejected` / `AmqpRejectAndDontRequeueException` policies.
- Configure a **terminal DLQ** and test that messages are not lost upon exceeding the delivery limit.
- Never disable the delivery limit indefinitely just to mimic 3.13; enforce business retry budgets and backoff.

Example policy (run in staging or per change request):

```bash
rabbitmqctl set_policy -p /orders \
  orders-quorum-retry '^orders\.work$' \
  '{"delivery-limit":20,"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to quorum_queues
```

If another DLX policy already matches the queue, applying a new policy may **replace the active policy** by priority rather than merging JSON objects. Author **one effective policy** containing all required keys (or use operator policies for safety caps), and verify precedence and effective configuration.

### 10.2. At-Least-Once Dead-Lettering Is Not Enabled Automatically

Quorum queues support **at-least-once dead-lettering**, keeping messages on the source until the target confirms. However, the default is typically **at-most-once**. Enabling the safer mode requires the prerequisites documented by RabbitMQ, including:

- Source queue is **quorum**.
- `dead-letter-strategy = at-least-once`.
- `overflow = reject-publish` (not `drop-head`).
- Valid `dead-letter-exchange` and existing target/bindings.
- Matching feature flags and broker version.

Even at-least-once DLX can produce **duplicates** at the target on delayed confirms or failover; consumers must be idempotent. Switching the strategy back from `at-least-once` to `at-most-once` while unconfirmed dead letters remain risks **deleting pending dead-lettered messages**. Never flip policies mid-incident without evaluation.

### 10.3. TTL, Max-Length, Queue Arguments, and Policies

Some classic queue metadata no longer fits quorum queues, such as exclusive/non-durable lifecycles. Check:

| Field | Pre-Cutover Question |
| --- | --- |
| `durable / autoDelete / exclusive` | Does the new queue contract satisfy quorum requirements? |
| `x-queue-type` | Was `quorum` set explicitly at creation or left to DQT? |
| `x-message-ttl` / `message-ttl` | Could backlog messages expire faster than on Blue? |
| `x-dead-letter-exchange` / DLX policy | Do the DLX, bindings, and permissions exist on Green? |
| `x-max-length` / overflow | Under Green load spikes, can `drop-head` silently lose messages? |
| `delivery-limit` | Do poison messages reach the DLQ at the expected attempt count? |
| Queue priorities | Do features and semantics match the legacy classic behavior on the target version? |
| `queue-leader-locator`, members | Are replicas/leaders distributed across the right failure domains? |

Client-supplied `x-arguments` generally take precedence over user policies; **operator policies** enforce separate bounds. Never inspect only a policy name and assume effective queue settings.

### 10.4. Message Ordering and Consumer Assignment

When transferring via Queue Federation or Shovel, messages can be routed, redelivered, or processed across clusters. Never promise strict global ordering when:

- Multiple consumers process from one queue.
- Retries/requeues or DLQ redrives occur.
- Two clusters and two ingress paths are active simultaneously.
- Multiple queues exist by version or partition/key.

If an `orderId` must be processed sequentially, enforce **aggregate-level fencing/cutover** and DB sequence/version checks rather than relying on RabbitMQ FIFO snapshots.

## 11. Data Reconciliation to Avoid Missing Events

### 11.1. Two Independent Sources That Must Be Joined

**RabbitMQ** reports whether messages are ready, unacked, forwarded, dead-lettered, or acked at the broker. Yet the broker is not the sole source of truth for whether business events processed properly. Combine:

- **Outbox / accepted events:** events durably recorded by the API (your accountability scope).
- **Processed event ledger / business DB:** events whose business side effects committed.
- **Broker metrics & transfer records:** Blue and Green ready/unacked counts, Shovel/Federation status, retries/DLQ.

Keep `eventId` immutable across payloads/headers throughout the migration. If a transferred message cannot be decoded by a consumer after a schema upgrade, classify and handle it rather than ignoring it.

### 11.2. Illustrative Schema

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    event_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    publish_status VARCHAR(20) NOT NULL
);

CREATE TABLE processed_events (
    consumer_group VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);
```

This is a sample schema omitting leases, retry metadata, routing targets, schema versions, and full production auditing. The outbox row must be written in the **same DB transaction** as the originating business write; the processed marker must commit in the **same transaction** as the consumer's side effect.

### 11.3. Querying Unmarked Events

```sql
-- [start, end) range is an illustrative UTC window.
SELECT o.event_id, o.event_type, o.created_at, o.publish_status
FROM outbox_events o
LEFT JOIN processed_events p
       ON p.event_id = o.event_id
      AND p.consumer_group = 'orders-projection-v1'
WHERE o.created_at >= TIMESTAMPTZ '2026-11-25 00:00:00+00'
  AND o.created_at <  TIMESTAMPTZ '2026-11-26 00:00:00+00'
  AND p.event_id IS NULL
ORDER BY o.created_at, o.event_id;
```

Returned rows are **candidates to investigate**, not automatically lost messages. They may sit in Blue ready, Green unacked, federation transit, retry queues, DLQ, or an in-flight consumer. When replaying confirmed gaps, preserve the **original `eventId`** and enforce idempotency so no duplicate side effects occur.

### 11.4. Do Not Compare Aggregate Counts Mechanically

```text
Blue:
  1000 events accepted

Green:
  1000 processing runs logged

Conclusion "zero events lost"?
  NO: 1 event could be lost while another ran twice.
```

Always reconcile **sets of IDs**, inspect DB state, and assign an owner/next action to every `UNKNOWN` event.

## 12. Pre-Upgrade Testing Against Real Brokers

Testing should include at least **two environments matching Blue/Green**, especially for Queue Federation or Shovel. Testcontainers works well for fast integration tests; multi-node staging clusters are required for **quorum failover and soak/performance** tests, because a single local broker never proves HA.

### 12.1. Integration Test for Quorum Declaration + Consumption

Typical test dependencies (Maven with an appropriate BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Example Spring Boot test setup using a broker container; topology should be provisioned by a `QueueBuilder.quorum()` bean or `RabbitAdmin`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class QuorumQueueSmokeIT {
    @Container
    static final RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void rabbitProps(DynamicPropertyRegistry props) {
        props.add("spring.rabbitmq.host", rabbit::getHost);
        props.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        props.add("spring.rabbitmq.username", rabbit::getAdminUsername);
        props.add("spring.rabbitmq.password", rabbit::getAdminPassword);
    }

    @Test
    void contextStartsAndQuorumTopologyIsProvisioned() {
        // Add assertions via RabbitAdmin/Management API:
        // orders.work has x-queue-type=quorum; bindings match;
        // publish -> consume -> commit -> ack; bad payload -> DLQ.
        // This test is only a context skeleton, NOT an HA test yet.
    }
}
```

**Limitation:** A single RabbitMQ container runs only **one node**, and a 1-member quorum queue does not prove majority failover. For real failover testing, run a multi-node staging cluster, kill the leader under load, and verify publisher confirms, consumer redeliveries, and business DB consistency.

### 12.2. Minimum Regression Matrix

| Test | Action | Expected Result |
| --- | --- | --- |
| Queue declaration | Create quorum queue with target type/flags/policy. | No `406 PRECONDITION_FAILED`. |
| Confirmed publish | Send event with correlation ID; await confirms. | Confirm/return recorded accurately; queue receives per binding. |
| Listener success | Consumer processes event and commits DB. | ACK after commit; business marker persisted. |
| Consumer crash | Kill channel after DB commit before ACK. | Redelivery causes zero duplicate side effects. |
| Poison message | Handler fails repeatedly. | Retry budget and DLQ behave properly; no silent drop. |
| DLX target down | Make target temporarily unavailable. | Outcome matches chosen at-most/at-least-once policy. |
| TTL/max-length | Send backlog triggering expiry/queue limits. | No out-of-contract drops. |
| Federation transfer | Publish to Blue; Green consumer receives. | Exact event IDs preserved without loss; link/lag observable. |
| Shovel failure window | Break connection between target confirm and source ack. | Duplicates possible, yet DB stays idempotent. |
| Broker leader failover | Stop leader in a 3-node cluster. | Quorum retains majority and recovers; business invariants hold. |
| Migration rollback | Point clients back to Blue at checkpoint. | No duplicate side effects; event IDs remain traceable. |

### 12.3. Performance and Capacity Testing

Benchmark using **identical payload sizes, persistence, confirms, consumer acks, retry/DLX, prefetch, and workload**. Quorum queues have different disk and replication costs than mirroring; never treat a "non-persistent / no-confirm" PerfTest run as proof of production capacity. Measure p50/p95/p99 publish confirm and end-to-end latencies, ready/unacked counts, memory/disk alarms, leader/member distribution, and post-burst drain time.

## 13. Rollback Is Not Simply Reverting the Hostname

Blue may still hold the legacy queues. However, once producers have cut over to Green, new events exist that **Blue has never seen**. Simply flipping DNS/URIs back to Blue causes:

- New events on Green to be missed by Blue consumers.
- Events already processed on Green to be re-processed if also present on Blue.
- Ordering shifts between Blue and Green queues.
- Outbox `CONFIRMED`/`UNKNOWN` records needing to distinguish broker target and cutover epoch.

### 13.1. Rollback Rules

1. Incident commander identifies the exact **cutover checkpoint** (UTC, outbox sequence, event IDs, producer target).
2. Pause new publishes or hold them durably in the outbox; never open two arbitrary publish paths at once.
3. Reconcile **Green-only events** and business state; choose between backfilling them to Blue or letting Green drain first.
4. Verify no parallel consumers are creating side effects outside idempotency guards.
5. Transfer **non-terminal event IDs** over a path with confirms/acks while preserving keys.
6. Restore Blue producers/consumers in canary waves while watching backlogs and DLQs.
7. Roll back only when the **cost and risk of back-transfer** is smaller than fixing forward on Green. Sometimes rolling forward is safer.

**Never turn rollback into an unconditional "revert Helm values".** Code rollback and broker/data state live at two different layers.

## 14. Migration Go/No-Go Checklist

| Decision Gate | GO When | NO-GO When |
| --- | --- | --- |
| Inventory | Complete list of queues/vhosts/policies, owners, and purposes. | Unclear which queues are matched by `ha-mode` policies. |
| Queue design | Every queue classified as quorum/classic/stream. | Exclusive/transient queues blindly converted to quorum. |
| Green capacity | Cluster healthy, member/quorum placement verified, sufficient disk I/O. | Memory/disk alarms or insufficient majority. |
| Definitions | Legacy keys cleanly transformed; export/import diffs reviewed. | Unsupported policy imports or wrong queue types. |
| Message transfer | Federation/Shovel links healthy; source/dest observable. | Metadata import confused with backlog transfer. |
| App compatibility | Spring Boot/AMQP config, auth/TLS, publisher confirms, and listener ACKs PASS. | 406, 403, 404, converter/schema errors, or global prefetch errors. |
| Reliability | Idempotency/transaction tests and DLQ/TTL/limit tests PASS. | Unexplained message drops or duplicate side effects. |
| Cutover | Canary, cohort event IDs, and rollback checkpoints defined. | No approver or impossible to identify processed events. |
| Recovery | Ready/unacked/outbox age/DLQ and p99 within SLOs. | Backlog grows uncontrollably after opening traffic. |

### 14.1. Sample Verification Report

```text
MIGRATION ID: RMQ-CMQ-TO-QQ-YYYYMMDD
BLUE VERSION / NODES: ...
GREEN VERSION / NODES: ...
VHOST / QUEUES IN SCOPE: ...

LEGACY POLICIES FOUND: ...
LEGACY POLICIES REMOVED/TRANSFORMED: ...
TARGET QUEUE TYPES: ...
GREEN MEMBERS / QUORUM HEALTH: ...

DEFINITIONS IMPORT: PASS/FAIL
TRANSFER LINKS: PASS/FAIL
BLUE READY / UNACKED: ...
GREEN READY / UNACKED: ...
RETRY / DLQ STATE: ...

ACCEPTED EVENT IDS: ...
PROCESSED UNIQUE IDS: ...
UNKNOWN IDS (OWNER/ACTION): ...
CORRELATED CONFIRMS / RETURNS: ...

CANARY PUBLISH -> CONSUME -> DB -> ACK: PASS/FAIL
FAULT/LEADER FAILOVER TEST: PASS/FAIL
ROLLBACK CHECKPOINT: ...
GO/NO-GO APPROVED BY: ...
```

## 15. Common Pitfalls

| Symptom | Likely Cause | Correct Action |
| --- | --- | --- |
| RabbitMQ 4.x has classic queues with no replicas. | Mirroring was removed; queues do not auto-convert to quorum. | Identify queues needing HA and execute migration. |
| Definitions import fails on `ha-mode`. | Legacy policies were not transformed. | Use `rabbitmqadmin` v2 transformations and review diff. |
| Queue type change hits `406 inequivalent arg`. | Redeclaring an existing classic queue as quorum under the same name. | Create a new queue/vhost/cluster; do not delete data. |
| Consumer gets `ACCESS_REFUSED` on Green. | Missing `read` permission or wrong vhost. | Provision proper credentials/ACLs. |
| Producer confirms ACK yet queue stays empty. | Wrong routing key/binding or unroutable publish. | Enable mandatory returns and inspect topology. |
| Federation link healthy yet Blue depth stays high. | Federation pulls on consumer demand or backlog remains. | Measure consumer drain, source/dest, policies, and lag. |
| Shovel transfers a message twice. | Crash between destination confirm and source ack. | Event IDs + idempotent consumers; normal failure window to tolerate. |
| New queue has no DLQ. | Missing DLX policy/route after import. | Declare proper DLX/binding/limit and test poison handling. |
| Poison messages suddenly disappear. | Quorum delivery limit or TTL/overflow differs from Blue. | Inspect effective policy and terminal DLQ. |
| Green queue lacks true quorum. | Only one member or bad member placement. | Audit members/leaders/failure domains and fix in staging. |
| Low consumer throughput after cutover. | Different prefetch/DB/replication/disk I/O profile. | Measure the real bottleneck instead of raising concurrency blindly. |
| Rollback reveals missing events. | New events existed only on Green, unknown to Blue. | Use checkpoints and backfill/reconcile before rolling back. |
| Multiple apps declare same queue with different types. | Unscoped `RabbitAdmin` ownership. | Dedicated provisioner, `dynamic=false` at runtime, audit admin beans. |
| New version fails on global QoS. | Quorum does not support legacy global prefetch semantics. | Switch to per-consumer prefetch and test. |

## 16. Hands-On Labs

### Lab A — Classifying Queues from Policies

Suppose vhost `/orders` has `orders.work`, `orders.dead`, and `reply.temp.*` all matched by `ha-mode=all`. Build a source/target table classifying quorum vs. classic, and explain why reply queues should not become quorum queues merely because a policy matched them.

### Lab B — Blue-Green Metadata

1. On a test RabbitMQ 3.13 environment, create an `ha-mode` policy and matching queues.
2. Run `rabbitmq-diagnostics` to list legacy policies.
3. Export definitions using `rabbitmqadmin` v2 with the two transformations covered.
4. Review the JSON: queue types, bindings, DLX, zero legacy keys, and no messages included.
5. Import into a test Green 4.x broker and verify queue types and policies.

### Lab C — Idempotent Backlog Transfer

1. Publish 100 events with unique `eventId`s to Blue and save the accepted list.
2. Configure Queue Federation **or** Shovel on staging (never both without an explicit plan).
3. Start Green consumers and verify unique processed ID counts.
4. Deliberately drop connections near transfer confirm/ack boundaries.
5. Reconcile missing/duplicate counts and prove each event's business side effect ran once.

### Lab D — Spring AMQP Compatibility

1. Provision quorum queues with `QueueBuilder.quorum()` on Green.
2. Run a producer with publisher confirms/returns and a listener in `AUTO` ack mode.
3. Send valid payloads and bad payloads to exercise DLX; observe `ready/unacked`.
4. Run a legacy consumer using `globalQos` in an integration test to observe the real error, then switch to per-consumer prefetch.
5. Compare throughput/latency against Blue under identical workload and persistence guarantees.

### Lab E — Rollback Drill

Send a few test events to Green, then simulate a rollback decision. List Green-only events, write a reconciliation script, and demonstrate why merely reverting the broker URL back to Blue is insufficient.

## 17. Self-Assessment Questions

1. Did RabbitMQ 4.0 remove **classic queues**, or only **classic queue mirroring**?
2. Which policy keys indicate legacy mirroring?
3. Why does changing `x-queue-type` on an existing classic queue not convert its data into a quorum queue?
4. What replication mechanism do quorum queues use, and what is the majority for 3 members?
5. Why should you not convert every reply queue to a quorum queue?
6. Does exporting/importing definitions also transfer queued messages?
7. Which RabbitMQ 3.13 commands detect legacy mirroring policies?
8. Why does Queue Federation in blue-green typically migrate consumers before publishers?
9. When is Shovel used, and why can it still produce duplicate messages?
10. Does `spring.rabbitmq.dynamic=false` guarantee no custom `RabbitAdmin` beans exist?
11. Why must publisher confirms and consumer ACKs be tracked separately?
12. What can change for poison messages when moving to quorum queues in RabbitMQ 4.x?
13. Why should you not disable `delivery-limit` just to imitate 3.13?
14. If quorum DLX uses `at-least-once`, can duplicate messages still appear at the target?
15. Why must rollback procedures account for Green-only events?
16. Why does testing a quorum queue on a 1-node Testcontainers instance not prove HA?
17. During cutover, why is reconciling by `eventId` more trustworthy than total message counts?
18. Once fully cut over to Green, what must be cleaned up?

**Suggested Answers:** (1) Only mirroring; non-replicated classic queues remain supported. (2) `ha-mode`, `ha-params`, `ha-sync-mode`, `ha-promote-*`, `ha-sync-batch-size`. (3) Queue types are immutable and storage differs. (4) Raft; majority is 2/3. (5) Transient/exclusive/high-churn queues are unsuitable. (6) No, definitions hold metadata only. (7) `check_if_cluster_has_classic_queue_mirroring_policy` and `list_policies_with_classic_queue_mirroring`. (8) Green consumers pull Blue backlog over federation before producers switch targets. (9) For explicit backlog transfer; crashing between target confirm and source ack causes duplicate transfer. (10) No. (11) Broker publish acceptance differs from consumer completion. (12) Delivery limit, DLX, and retry semantics. (13) Prevents poison hot loops and loss of protection. (14) Yes. (15) Blue never received events published after cutover. (16) No multi-node majority failover occurs. (17) Equal totals can mask 1 lost event plus 1 duplicated event. (18) Temporary federation/override/blanket policies, links, Shovel, and Blue per checkpoint/approval.

## 18. Conclusion

**Classic queue mirroring is no longer supported starting in RabbitMQ 4.0**, though classic queues remain available as **non-replicated**. For Spring AMQP applications requiring HA and data safety, the standard path is migrating work queues to **quorum queues**; temporary workloads may stay classic, and certain event logs warrant evaluating Streams.

To upgrade safely:

1. **Inventory** `ha-*` policies, mirror health, vhosts/queues/consumers, and incompatible features.
2. **Classify** which queues need quorum, which stay classic, and where stream redesign fits.
3. **Provision Green** and export/import definitions with transformations, recognizing **metadata excludes messages**.
4. **Transfer backlogs** with planned Queue Federation or Shovel; in modern federation flows, migrate **consumers before producers**.
5. **Update Spring AMQP**: clear topology ownership, `QueueBuilder.quorum()` for new resources, confirms/returns, ACK after DB commit, idempotency, and matching DLX/delivery-limit policies.
6. **Reconcile event IDs**, rehearse failover/rollback, and decommission Blue only after all GO/NO-GO gates pass.

The goal is not merely silencing legacy policy warnings: it is **preserving business contracts and message integrity** across both a replication-model change and a RabbitMQ version upgrade.

## References

- [RabbitMQ — Classic Queue Mirroring (RabbitMQ 3.13, Deprecated)](https://www.rabbitmq.com/docs/3.13/ha): `ha-mode`, mirroring policies, and legacy limitations.
- [RabbitMQ — Deprecated Features List](https://www.rabbitmq.com/release-information/deprecated-features-list): confirms classic queue mirroring removal in RabbitMQ 4.0.
- [RabbitMQ — Migrating from Classic Mirrored Queues to Quorum Queues in 2025](https://www.rabbitmq.com/blog/2025/07/29/latest-benefits-of-rmq-and-migrating-to-qq-along-the-way): `rabbitmqadmin` v2, export transformations, Blue/Green, Queue Federation, and cleanup.
- [RabbitMQ 3.13 — Migration to Quorum Queues](https://www.rabbitmq.com/docs/3.13/migrate-mcq-to-qq): mirror policy diagnostics, compatibility checklist, and migration paths.
- [RabbitMQ — Upgrading RabbitMQ 4.0](https://www.rabbitmq.com/docs/4.0/upgrade): 3.13 → 4.0 upgrade path, stable feature flags, Khepri, and blue-green.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, queue declaration, members, poison handling, DLX, delivery limit, and version-specific behavior.
- [RabbitMQ — Blue-Green Upgrade Strategy](https://www.rabbitmq.com/docs/blue-green-upgrade): migrating topology, queue federation, consumers, and producers.
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel): inter-broker transfer and acknowledgement semantics.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, consumer acknowledgements, redelivery, and unknown publish outcomes.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, `Declarables` beans, and conditional declarations.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms, returns, correlation data, and routing.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ack modes, prefetch, concurrent consumers, and recovery.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): real broker in integration tests.
