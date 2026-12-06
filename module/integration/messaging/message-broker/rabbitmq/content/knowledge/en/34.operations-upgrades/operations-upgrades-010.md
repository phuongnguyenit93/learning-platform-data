# Migrating from Legacy Mirrored Classic Queues to Quorum Queues

## Lesson objectives

After this lesson, you can:

1. Explain why legacy **mirrored classic queues** (MCQ) in older RabbitMQ are no longer appropriate and why **quorum queues** (QQ) are the replicated work-queue choice for modern RabbitMQ.
2. Distinguish **changing queue types** from **upgrading RabbitMQ versions**, understanding why an existing queue's `x-queue-type` cannot be altered in place to migrate data.
3. Inventory mirrored queues, `ha-*` policies, message backlogs, bindings, retry/DLX, and incompatible features prior to planning.
4. Choose among **blue–green cluster**, **new vhost on existing cluster**, or **in-place with downtime**; accurately interpret the roles of Queue Federation and Shovel.
5. Prepare quorum topology with proper members, publisher confirms, consumer acknowledgements, idempotency, disk budgets, and load-shedding plans.
6. Transition publishers, consumers, and remaining backlogs without losing track of `eventId`; know when duplicates/reordering can occur and how to reconcile.
7. Design smoke tests, go/no-go gates, conditional rollback or roll-forward plans, measure backlog/replication/failover, and sign off post-migration.

This lesson belongs to the **Operations and Upgrades** chapter in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging with RabbitMQ, exchanges/queues/bindings/routing, Java or Spring AMQP; using publisher confirms, consumer ACKs, retries, DLX, quorum queues, load limits, security, and cluster operations.

> **Core rule:** Migrating MCQ → QQ is a **data and application-routing migration**, not a "turn on replication" command or queue-type flag flip. Never delete an MCQ holding messages. Never upgrade an old cluster to 4.x before resolving MCQs that require replication.

## 1. Version context: mirrored classic queues disappeared from RabbitMQ 4.x

### 1.1. Key milestones

| Version/feature | Status | Planning impact |
| --- | --- | --- |
| RabbitMQ 3.9+ | Classic queue mirroring deprecated since 2021 | Never build new HA designs on MCQs |
| RabbitMQ **3.13** | MCQs still supported with legacy policies; a common migration source branch | Inventory, stop/move messages, and migrate to target cluster |
| RabbitMQ **4.0+** | **Classic queue mirroring removed** | `ha-mode` policies give classic queues zero replicas |
| RabbitMQ **4.x classic queues** | Still exist yet **non-replicated** | Suit ephemeral/unreplicated workloads; do not replace QQ for HA |
| RabbitMQ **4.x quorum queues** | Durable replicated Raft work queues | Require sufficient members, majority, disk/IO, and matching consumer semantics |
| RabbitMQ streams | Replicated append-only logs retaining records by retention | Not a 1:1 replacement for ACK-and-delete work queues |

Official sources: [RabbitMQ 3.13 — Migrate Mirrored Classic Queues to Quorum Queues](https://www.rabbitmq.com/docs/3.13/migrate-mcq-to-qq), [Classic Queue Mirroring](https://www.rabbitmq.com/docs/3.13/ha), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [RabbitMQ 4.0 What's New](https://www.rabbitmq.com/docs/4.0/whats-new).

**Important:** never assume every statement of "quorum doesn't support X" from RabbitMQ 3.13 docs remains true forever. For instance, **RabbitMQ 4.3 added strict message priorities** (0–31), whereas older releases had different priority semantics or differed from classic `x-max-priority`. Always check the **exact version of Green** and test expected behavior rather than relying on stale feature matrices.

### 1.2. What makes MCQ and QQ different?

~~~mermaid
flowchart LR
    subgraph Old["RabbitMQ 3.13: Mirrored Classic Queue"]
        MCL["MCQ Leader"] --> MM1["Mirror 1"]
        MM1 --> MM2["Mirror 2"]
    end
    subgraph New["RabbitMQ 4.x: Quorum Queue"]
        QL["Raft Leader"] --> QF1["Raft Follower 1"]
        QL --> QF2["Raft Follower 2"]
    end
    MCL -. "No direct in-place conversion" .-> QL
~~~

| Property | Mirrored classic queue (legacy) | Quorum queue |
| --- | --- | --- |
| Replication | Classic mirroring, mirrors via policy | **Raft** with members and leader |
| HA configuration | `ha-mode`, `ha-params`, `ha-sync-mode`… | `x-queue-type=quorum`, membership/majority; no `ha-*` |
| Queue durability | Configurable; verify per queue | **Mandatory durable** |
| Message safety | Classic mirroring edge failure cases | Consensus and QQ publisher confirm semantics |
| Consumer ACK behavior | Work queue data freed logically | ACK appends log activity; reclaim via WAL/compaction |
| Multi-node behavior | Mirrors can lag/unsync | Members can lag/unhealthy; monitor majority |
| 3-member quorum | No Raft majority concept | **2/3** healthy keeps majority; 1/3 loses it |
| Priority/overflow/lazy | Legacy MCQ/classic feature set | Check support per target version and policy |
| Storage format | MCQ storage layout | Dedicated QQ storage, **not convertible by metadata edits** |

**Conclusion:** a cluster having three nodes **does not** replicate a RabbitMQ 4.x classic queue. And naming a queue `orders.quorum.q` **does not** prove it is quorum; verify its `type` field, member status, and publisher/consumer behavior.

## 2. Dangerous pre-migration mistakes

### 2.1. Cannot modify an existing queue into quorum

Once a queue is declared in vhost `/orders`:

~~~text
name = orders.events.q
type = classic
durable = true
messages_ready = 125000
messages_unacknowledged = 700
~~~

Equivalent Java call:

~~~java
channel.queueDeclare(
    "orders.events.q", true, false, false,
    java.util.Map.of("x-queue-type", "quorum"));
~~~

**Does not migrate the old queue!** Because the queue already exists as `classic`, RabbitMQ typically returns `PRECONDITION_FAILED` for non-equivalent declaration and closes the channel. Editing `x-queue-type`/default queue type policies will not turn existing storage into Raft logs either. You need a **new destination queue**, or move messages to staging first then **delete and recreate safely** once source data is protected.

### 2.2. Migration differs from upgrade

| Operation | What changes? | What remains required? |
| --- | --- | --- |
| Upgrading RabbitMQ 3.13 → 4.x | Broker/runtime/node metadata/features | MCQ mirroring is gone; migrate beforehand |
| Creating a new QQ in RabbitMQ 3.13 | Queue type and Raft members of a distinct queue | Move publishers, consumers, backlogs |
| Provisioning Green 4.x cluster | Entirely new infrastructure | Export/import definitions, bridge messages, switch client endpoints |
| Editing `ha-mode` policy | Legacy classic mirroring behavior | Does not move messages to QQ |
| Changing vhost & default queue type | Namespace and default for **newly created queues** | Old-vhost messages remain in old queues |

For environments still on 3.13, **blue–green onto a fresh 4.x cluster** reduces risk when upgrading the broker and changing queue types together. It lets you build and test Green before switching apps, rather than upgrading a live 3.13 with MCQs directly and hoping messages convert.

**Rolling broker upgrades follow version-specific supported paths**, distinct from standing up a new Green cluster: for instance, current upgrade docs require 3.13/4.0/4.1 lines to step through **4.2 before rolling to 4.3/4.4**. Never guess you can rolling-upgrade straight from any old version to Green's version; check [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade), Erlang compatibility, and feature flags. **Blue–green** migrates between two separate clusters, not rolling-upgrading one data directory.

### 2.3. Avoid data-destroying "shortcuts"

- Never run `rabbitmqctl delete_queue` before backlogs are transferred/reconciled.
- Never `purge` queues just to report "old queue empty".
- Never edit RabbitMQ data directories, message stores, Raft WALs, or metadata files directly.
- Never switch queue types in consumer code before provisioning the target queue.
- Never let a bridge and dual producers write the same event into QQ without deduplication controls.
- Never treat `messages_ready=0` as empty when `messages_unacknowledged>0` or DLX/retry queues hold events.
- Never disable publisher confirms/consumer ACKs to "speed up migration" while assuming equal message safety.

## 3. Audit the source system (Blue) before touching data

### 3.1. Inventory metadata and policies

On the **source RabbitMQ 3.13** cluster with approved operational privileges:

~~~bash
# Read-only status checks:
rabbitmq-diagnostics status
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_cluster_has_classic_queue_mirroring_policy
rabbitmq-diagnostics list_policies_with_classic_queue_mirroring \
  -s --formatter=pretty_table

# Lab vhost example: /orders.
rabbitmqctl list_queues -p /orders \
  name type durable arguments policy \
  messages_ready messages_unacknowledged consumers
rabbitmqctl list_policies -p /orders
rabbitmqctl list_bindings -p /orders
rabbitmqctl list_exchanges -p /orders name type durable
~~~

`check_if_cluster_has_classic_queue_mirroring_policy`/`list_policies_with_classic_queue_mirroring` belong to versions supporting them (typically 3.13). On 4.x sources, MCQs no longer exist. If an older CLI lacks the `type` column or command, inspect `rabbitmqctl help`/version and the live Management API; **never treat missing output as zero mirrored queues**.

Legacy keys to flag:

~~~yaml
# LEGACY policy example for identification ONLY; NEVER apply on Green.
ha-mode: exactly
ha-params: 3
ha-sync-mode: automatic
ha-promote-on-shutdown: when-synced
ha-promote-on-failure: when-synced
~~~

Also check `ha-sync-batch-size`, `queue-master-locator`, and effective policies coming from operator policies or inheritance. Client code may hardcode `x-queue-type=classic` or `x-queue-mode=lazy`, so **a clean policy export does not mean applications are clean**.

### 3.2. Snapshot data required in your migration worksheet

| Scope | Fields to collect | Why it matters |
| --- | --- | --- |
| Vhost/queue | Vhost, queue name, type, durable, exclusive/auto-delete | QQ requires durable, non-exclusive |
| Mirroring | Effective `ha-*` policies, mirror/leader status | Identify queues actually mirrored |
| Backlog | Ready, unacked, oldest event age, retry/DLQ | Estimate data volume and drain window |
| Routing | Exchanges, bindings, routing keys, alternate exchanges | Must preserve publish → destination paths |
| Size/rate | Body/headers bytes, ingress/ACK rates, burst peaks | Size disk, network, downtime |
| Consumer | Prefetch, global QoS, concurrency, ACK mode, transactions | Behavioral differences on QQ |
| Reliability | Confirms, mandatory returns, retry/TTL/DLX, idempotency | Duplicates, lost/unroutable events |
| Security | Users, vhost ACLs, TLS certificates, client URIs | Green must authenticate/authorize apps properly |
| Business | Event IDs, DB outcomes, ordering requirements, SLAs | Reconciliation and cutover criteria |

**Especially:** `unacked` messages may represent deliveries sent where DB hasn't committed yet, or where DB committed yet ACK hasn't reached the broker. **Stop/quiesce consumers** and settle outstanding deliveries into verifiable states pre-cutover—do not transfer `ready` only and delete the source queue.

### 3.3. Data omitted from definitions exports

RabbitMQ definitions exports (users/vhosts/queues/exchanges/bindings/policies/parameters) capture **metadata only**, **not message payloads or delivery state**. Having `blue.json` does not mean 100,000 queued messages in an MCQ were backed up or migrated. Plan separately for:

- Messages **published and not yet ACKed**.
- Events in retry queues and DLQs/parking queues.
- Producer outbox events not yet broker-confirmed.
- Timestamps, message IDs, headers, content types, priorities, expirations.
- Committed business outcomes so side effects never run twice.

For critical data, maintain a **reconcilable source of truth** (outbox/durable event ledger, order/completion IDs) or app-level verification, never just comparing two queue depths.

## 4. MCQ → QQ compatibility matrix: resolve before moving messages

### 4.1. Attributes requiring removal or redesign

| Legacy MCQ/app feature | Change when migrating to QQ | Mandatory action |
| --- | --- | --- |
| `ha-mode`, `ha-params`, `ha-sync-mode`, `ha-sync-batch-size`, `ha-promote-*` | Classic mirroring does not apply to QQ; removed in 4.x | **Strip from Green definitions/policies**; rely on real membership |
| `queue-master-locator` | Legacy setting; QQ leader/member placement uses different mechanisms | Evaluate leader/member placement per Green docs |
| `x-queue-type=classic` | QQ type fixed at queue creation | Change declaration on new queues or set appropriate default queue type |
| `durable=false` | QQ requires durable | Redesign or keep classic non-replicated if suitable |
| `exclusive=true`, `auto-delete=true` | QQ does not suit exclusive/auto-delete temporary queues | Keep classic queues for reply/temporary queues |
| `x-queue-mode=lazy` | Classic lazy mode not used on QQ | **Remove** legacy argument/policy |
| `x-max-priority` | Classic argument; QQ priority semantics **depend on version** (4.3+ supports strict priority 0–31) | Test mapping instead of copying arguments blindly |
| `overflow=reject-publish-dlx` | No direct equivalent mode on QQ | Use `reject-publish` and handle publisher NACKs, or design parking |
| `basic.qos` `global=true` | Channel-wide global QoS unsupported on QQ | Switch to per-consumer prefetch and re-benchmark |
| `x-cancel-on-ha-failover` | Tied to MCQ failover | Remove option dependencies; ensure idempotency |
| Message TTL / queue length / DLX | Supported yet counting limits, delayed/DLX, and reclaim differ | Re-test retries, poison, TTL, overflow semantics |
| Consumer priority | Supported per QQ/release features | Test with multi-tier consumers |
| ACK, redelivery, publisher confirm | Supported yet failure timing and Raft logs differ | Enforce idempotency, confirm + return, and fault injection tests |

**Never conclude "quorum has no priority"** from outdated 3.13 docs. In RabbitMQ 4.3, QQ supports **strict message priorities** 0–31, with unset priorities handled per QQ semantics. Meanwhile `x-max-priority` remains classic-only; compare priority mappings and ordering on your exact target version. If strict legacy priority rules cannot be preserved on your chosen Green version, consider **splitting into multiple quorum queues by priority tier** with dedicated consumers/routing and verify SLA in tests.

### 4.2. Verify producers handle publish NACKs properly

Suppose a legacy MCQ policy specifies:

~~~json
{
  "max-length": 100000,
  "overflow": "reject-publish-dlx"
}
~~~

Quorum queues do not support `reject-publish-dlx`. Alternative:

~~~json
{
  "max-length": 100000,
  "overflow": "reject-publish"
}
~~~

However, that change **alters logic**. Under `reject-publish`, producers can receive NACK when the queue hits the cap; applications must:

1. Enable publisher confirms, handling **ACK/NACK/UNKNOWN**.
2. Never mark an outbox record "delivered" on NACK or unresolved outcome.
3. Implement a **safe retry/parking path** with caps and idempotency, or upstream backpressure.
4. Never publish directly to DLX and delete the outbox without confirming the real destination.
5. Test an event hitting a full target queue to ensure **zero silent drops**.

**Note:** exchange publisher confirms can ACK even if a message routed to zero queues; use `mandatory=true`/returns for events requiring a destination. That is a **different** failure path from queue `reject-publish` due to full capacity.

### 4.3. Global QoS and prefetch increases

When a legacy consumer calls:

~~~java
// Legacy MCQ, global prefetch per channel:
channel.basicQos(200, true);
~~~

For QQ, **do not use global QoS**. Replace with:

~~~java
// Per-consumer prefetch on channel per RabbitMQ semantics:
channel.basicQos(200, false);
~~~

Do not assume "keeping 200 preserves identical throughput": changing credit scope can raise `unacked` counts when multiple consumers share a channel. Monitor `messages_unacknowledged`, RAM, DB transaction latency, and requeues/redeliveries. With Spring AMQP, set `prefetch` on listener containers and verify container type/concurrency.

### 4.4. Queue priority and processing order

Classic priority queues and quorum priority queues can dispatch messages differently, particularly with prefetch/unacked messages or older releases. Never assume strict FIFO when:

- **Multiple competing consumers** read one queue.
- Redeliveries/retries re-enqueue messages.
- Bridges pull from two concurrent sources.
- Dual-publishing feeds two routes asynchronously.
- Quorum priority dispatch depends on version/config.

If your domain requires **ordering by `orderId`**, use partitioning/serial consumers or sequence numbers with idempotent state machines, explicitly accepting throughput trade-offs. `Single Active Consumer` helps single-queue delivery ordering yet **does not restore order across bridges and redeliveries**.

### 4.5. Message delivery limits on QQ

RabbitMQ 4.x releases enforce **delivery limits** on quorum queues, where repeatedly requeued messages get dead-lettered or dropped per topology/policy. Legacy MCQs allowing infinite requeues behave differently. Pre-cutover:

~~~text
MCQ:
  Consumer error -> basicNack(requeue=true) -> can loop forever

QQ:
  Consumer error -> requeue -> delivery count/limit -> routes to DLX
  Without a valid DLX, messages may be dropped past the limit
~~~

For critical events, configure bounded retries and explicit **DLX/parking**, test poison events, and monitor `x-death`/`x-delivery-count` per your release's semantics. Never test happy paths alone and declare zero data loss.

## 5. Three migration strategies: choose by downtime and rollback needs

| Strategy | Where new QQ lives | Can apps keep running? | Backlog transfer | Trade-offs |
| --- | --- | --- | --- | --- |
| **A. Blue–green cluster** (**recommended** when upgrading RabbitMQ 3.13 → 4.x concurrently) | Independent Green cluster | Mostly yes, with cutover window | Queue Federation and Shovel if needed | Needs new cluster, disk/network, URI/TLS cutover |
| **B. New vhost, same cluster** | New Green vhost on cluster still supporting MCQ | Clients can migrate gradually | In-cluster queue Federation; Shovel for tail drain | Shares broker version/failure domain; must still be on MCQ-capable release |
| **C. In-place, same vhost/name** | Delete and recreate same-named queue post-staging | **No** for migrating queue; requires downtime | Move to **temporary queue**, then Shovel back | High risk, hard rollback; requires freezing all publishers/consumers |

### 5.1. Decision tree

~~~mermaid
flowchart TD
    START["MCQs still on 3.13?"] --> U{"Upgrading broker to 4.x too?"}
    U -->|Yes| BG["A: Green 4.x cluster<br/>export/import definitions + Federation"]
    U -->|Not yet| DOWN{"Can add new vhost and switch client URIs?"}
    DOWN -->|Yes| VH["B: New vhost on 3.13 cluster<br/>Federation + switch vhost"]
    DOWN -->|No| STOP{"Can halt producers/consumers<br/>and safely stage backlog?"}
    STOP -->|Yes| IP["C: In-place via temp queue<br/>with downtime"]
    STOP -->|No| PLAN["Not ready to migrate:<br/>design idempotency/cutover first"]
~~~

**Prefer A** when upgrading to 4.x because it avoids carrying legacy mirroring metadata across a broker version jump. Option B fits only while the cluster **still supports MCQs**; Option C involves destructive steps requiring strict rollback/recovery plans.

### 5.2. Align on ordering requirements

| Requirement level | Approach |
| --- | --- |
| No total ordering required; at-least-once acceptable | Federation/bridge + batch client migration, dedupe `eventId` |
| Per-key ordering (e.g., `orderId`) | Key/partition/sequence-aware consumers; test crossing boundary |
| **Strict queue-wide FIFO** across cutover | Freeze all producers, settle in-flight, **drain/copy entire backlog via one path**, start Green producers/consumers only after verified barrier |
| Exactly-once side effects | Never rely on broker alone; DB unique constraints/idempotent transactions + source/dest reconciliation |

Under strict ordering, letting **Green consumers process new messages** before Federation/Shovel finishes pulling old messages breaks order. Pausing writers and consumers at the cutover boundary, moving the backlog, and checking a sequence barrier before opening Green is far safer than guessing Federation scheduler timing.

## 6. Preparing Blue–Green: infrastructure, data safety, and capacity

Illustrative example:

~~~text
Blue 3.13:
  cluster: rmq-blue
  vhost  : /orders
  exchange: orders.events.x
  queue   : inventory.orders.q (mirrored classic)
  queue   : inventory.orders.retry.q (classic mirrored)

Green 4.x:
  cluster: rmq-green
  vhost  : /orders
  exchange: orders.events.x
  queue   : inventory.orders.q (quorum, 3 members)
  queue   : inventory.orders.retry.q (type/retention per design)
~~~

### 6.1. Prerequisite checklist

1. **Independent Green cluster** on a 4.x version verified via support matrices; at least three nodes if QQ must survive one node loss.
2. Green has the management plugin (for `rabbitmqadmin v2`) and **queue federation plugin**; Green can reach Blue over TLS/network ACLs.
3. Required **stable feature flags** on Green enabled and verified.
4. Definitions exported, reviewed, and transformed; never import raw `ha-mode`/MCQ policies onto Green.
5. Green has matching vhosts, users/ACLs/permissions, certificates, DNS/LB, and monitoring, **sharing zero data directories**.
6. Message sizes/backlogs, publish rates, consumer ACK rates, retry/DLX flows, and Green disk reserves calculated and load-tested.
7. Producers use **publisher confirms + mandatory returns** and durable outboxes/retries; consumers ACK **after business commit**, idempotent by event ID.
8. Defined **freeze window** (if strict ordering needed), rollback decision gates, on-call owners, and post-cutover observation limits.
9. Producer/consumer business schemas before and after cutover handle **older messages still in backlog**.
10. Reconciliation table tracks confirmed event IDs, terminal outcomes, and pending events—not merely queue-depth snapshots.

**Disk budget:** A 3-member quorum queue typically stores full copies on three nodes; add WAL/segments/compaction/replica catch-up and headroom. Never assume "50 GB source data means Green needs exactly 50 GB" or divide cluster totals evenly when member placement may be skewed.

### 6.2. Maintain security when linking two clusters

Federation/Shovel needs an account reading from Blue and publishing/writing to Green. Use a **dedicated migration identity** scoped strictly to target vhosts/resources, with TLS CA/hostname verification and leak-free secret injection.

~~~text
Green --> TLS AMQP connection --> Blue
  (queue federation pulls old backlog on demand)

Blue/Green bridge --> AMQP connection --> Green
  (Shovel moves pending backlog, ACKing source upon dest confirm)
~~~

Even in RabbitMQ 4.x, Federation links and policies belong to the **migration data plane**: never grant cluster-wide admin across all vhosts when only specific resources migrate. Use `rabbitmqadmin` profiles/configs or secret managers to keep credentials out of shell history and CI logs.

### 6.3. Canary Green before pulling real data

Provision a **dedicated canary quorum queue**; publish a test message with `messageId`, `occurredAt`, `correlationId`, and payload SHA-256; verify:

- Publisher receives confirm ACK with zero mandatory return.
- Queue is declared as quorum with expected members/leader/majority.
- Test consumer receives exact event ID/headers/body and ACKs after validation.
- Zero disk/memory alarms; ample resource headroom.
- Green's production consumer schema parses a sample event **matching Blue's data format**.

Never run `basic.get`/purge on live business queues to "test routing". Keep canaries separate from production data streams.

## 7. Runbook A — Blue–Green cluster with `rabbitmqadmin` v2 and Queue Federation

This is the **preferred** path when migrating from RabbitMQ 3.13 MCQs to RabbitMQ 4.x. RabbitMQ published a tested reference path **Blue 3.13.7 → Green 4.1.2**, and `rabbitmqadmin v2` provides built-in transformations tailored for MCQ definitions.

~~~mermaid
flowchart LR
    subgraph Blue["Blue: RabbitMQ 3.13 /orders"]
        OP["Old Orders producer"] --> OX{"orders.events.x"}
        OX --> MCQ[("inventory.orders.q<br/>mirrored classic")]
    end
    subgraph Green["Green: RabbitMQ 4.x /orders"]
        GX{"orders.events.x"} --> QQ[("inventory.orders.q<br/>quorum 3 members")]
        QQ --> NC["Inventory consumer v2"]
        NP["New Orders producer"] --> GX
    end
    MCQ -->|"Queue Federation (pull)<br/>or Shovel (drain)"| QQ
~~~

### Step A0 — Capture baseline, freeze unplanned topology changes

Before importing:

1. Capture `cluster_status`, disk/memory alarms, queue types, queue memberships, old ready/unacked counts, DLQ/retry depths, and outstanding business event IDs.
2. Confirm **no competing migration job** touches the same queues, preventing dual-bridge contention.
3. Freeze unrelated policy/binding edits via change control.
4. Budget for Blue and Green **running concurrently** on independent disks/networks.
5. Tag every change with a release ID and timestamp into a shared log free of credentials/PII.
6. Establish **GO/NO-GO** criteria and the last easy rollback point before Green accepts new live writes.

### Step A1 — Export transformed metadata without touching source queues

From a host with `rabbitmqadmin v2` reaching Blue's Management API:

~~~bash
# Read-only metadata export transforming MCQ definitions for QQ import.
# --host blue is illustrative; configure HTTPS API auth/TLS properly.
rabbitmqadmin --host blue definitions export \
  --file blue-migration.json \
  -t prepare_for_quorum_queue_migration,drop_empty_policies
~~~

This transformation strips legacy MCQ policies/arguments and converts mirroring-targeted queues into quorum queues inside the **exported JSON**, dropping empty policies. It **does not** touch live queues/data on Blue.

**Review the JSON before importing:**

- Which queues **must** become QQ? Which temporary/exclusive queues must stay classic?
- Are any incompatible `ha-mode`/`ha-sync-mode`/`x-queue-mode`, `x-max-priority`, or `reject-publish-dlx` keys left behind?
- Are vhosts, queue names, exchanges/bindings, and DLX routes complete?
- Were users/password hashes/permissions/parameters exported unnecessarily? Restrict file permissions and storage.
- Should any `durable=false`/`exclusive=true`/`auto-delete=true` queues be excluded from QQ conversion?
- Are network/TLS URIs or secrets present in parameters? Never commit raw JSON into Git.

**Warning:** definitions export **does not export message bodies**. Importing cleanly without setting up Federation/bridges leaves Green **empty of Blue's backlog**.

### Step A2 — Import into Green, verify queue types and members

~~~bash
# Execute ONLY on GREEN cluster lacking conflicting target queues.
rabbitmqadmin --host green definitions import \
  --file ./blue-migration.json

# Verify from a Green node in the exact vhost.
rabbitmqctl list_queues -p /orders \
  name type durable messages_ready messages_unacknowledged consumers
rabbitmq-queues quorum_status -p /orders inventory.orders.q
rabbitmq-diagnostics cluster_status
~~~

**Never assume JSON import balanced replicas properly:** membership is selected at declaration time and can skew onto one node if imported via a **single connection to one node**. Even with `queue-leader-locator=balanced`, balanced **leaders** do not guarantee balanced **members**. Across many queues on 5+ node clusters, inspect member placement per node and rebalance where needed.

If Green already has a queue with a differing type or arguments, do not force an overwrite. Investigate declaration equivalence and rename/re-provision **only on target queues holding zero business data**—never delete Green queues holding live messages.

### Step A3 — Configure Queue Federation from Green to Blue

First enable `rabbitmq_federation` and (when using Management UI/API) `rabbitmq_federation_management` on Green, verifying Green → Blue network reachability.

~~~bash
# Run on GREEN with plugin/config privileges.
# Never expose brokers to public Internet for testing.
rabbitmq-plugins enable rabbitmq_federation
rabbitmq-plugins enable rabbitmq_federation_management
~~~

On each destination vhost, configure `rabbitmqadmin v2` with an upstream URI injected via a **secret manager**, never hardcoded passwords:

~~~bash
# GREEN management API profile must target vhost /orders.
# FEDERATION_UPSTREAM_URI contains authenticated Blue AMQPS URL for the exact vhost.
rabbitmqadmin --host green \
  federation declare_upstream_for_queues \
  --name cmq-qq-migration \
  --uri "$FEDERATION_UPSTREAM_URI"
~~~

For **existing Green policies**, override policies may be needed to inject `federation-upstream` while keeping original definitions; `rabbitmqadmin v2` provides:

~~~bash
# Example if Green already has policy 'orders-policy':
rabbitmqadmin --host green policies declare_override \
  --name orders-policy \
  --definition '{"federation-upstream":"cmq-qq-migration"}'

# Catch-all for queues not matching a specific policy:
rabbitmqadmin --host green policies declare_blanket \
  --name cmq-qq-migration-blanket \
  --apply-to queues \
  --definition '{"federation-upstream":"cmq-qq-migration"}'
~~~

`declare_override`/`declare_blanket` are **`rabbitmqadmin v2`** features, not `rabbitmqctl` commands. Repeat per target vhost/policy group. Review override/blanket priorities and patterns carefully so temporary queues are not mistakenly federated or looped.

**Never run exchange federation and queue federation concurrently** for the same migration without duplicate controls; official docs instruct removing conflicting exchange federation policies during transition.

### Step A4 — Verify links are running; do not move producers yet

~~~bash
rabbitmqadmin --host green federation list_all_links
~~~

Requirements:

- Links point to the right Blue source, vhost/queue, and report status `running`.
- Green connects over TLS/AMQPS with proper migration-identity ACLs.
- No federation policies accidentally hit DLQs or system queues.
- Quorum targets have healthy members and disk headroom.
- Blue/Green queue depths do not surge unexpectedly from routing loops.

**Queue Federation is fundamentally pull-driven:** Green queues pull messages from Blue queues only when **Green consumers demand deliveries** and local Green queues lack available messages. Seeing links `running` **does not mean messages are already copied to Green**. If you must drain backlogs immediately, use Shovel deliberately.

### Step A5 — Move application consumers to Green first

1. Deploy consumers compatible with both old and new schemas and **idempotent**.
2. Stop or scale down old Blue consumers per queue/traffic slice to avoid unplanned work splitting.
3. Update AMQP URIs, vhosts, CA/TLS trust, permissions, and topology declarations on new consumers.
4. Start Green consumers; monitor consumer counts, ACK success rates, unacked counts, and business commits.
5. Reconcile event IDs processed by Green against Blue outbox/accepted IDs.
6. When Green's local queue empties, Federation pulls from Blue; watch source backlog drop as work proceeds.
7. Keep producers on Blue during this phase so publishing has **a single active source**, avoiding uncontrolled dual-writes.

**Stop condition:** If Green consumers repeatedly hit `PRECONDITION_FAILED`, lack read permissions, reject old schemas, or stall on DB, **do not move producers**. Fix and re-test before Green takes live ingress.

### Step A6 — Switch producers with an explicit "write fence"

Goal: by the end of this step, **zero publishers write to Blue**.

1. Watch Blue backlog, ACK rates, Green backlog, DLQ/parking, and Federation status.
2. Under strict ordering requirements, **freeze producers** and even Green consumers until the backlog drains behind a sequence-ID barrier.
3. Wait for Blue to near empty or drain the tail via Shovel (Step A7), reconciling any `unacked` messages.
4. **Fencing:** block/stop all Blue writers for the migrating service and verify no legacy process/connection retains write access to this flow's exchange.
5. Wait for Blue outbox publishes to settle confirms or mark `UNKNOWN` for reconciliation; never discard unresolved events.
6. Switch producer endpoints to Green; verify topology/routing with correlated confirms + mandatory returns enabled.
7. Open Green producers gradually; confirm synthetic events reach business completion on Green.
8. Observe a production traffic window; retire Blue only after go/no-go sign-off.

**Flipping a single DNS record cannot guarantee all producer connections moved**: connection pools, automatic recovery, retries, and background jobs can keep writing to Blue. Track and fence processes/identities explicitly to prevent **split writers**.

### Step A7 — Shovel remaining un-drained backlog

If Federation pulls cannot keep up, use **Shovel** to actively consume from Blue and publish to the matching QQ on Green. For migrations, set Shovel `ack-mode=on-confirm` so source ACKs only after destination confirms; this gives **at-least-once** semantics where duplicates remain possible.

Illustrative runtime parameter **config sample** (apply via secure secret-managed admin tooling; never paste real URIs/passwords into docs/CI logs):

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://BLUE_MIGRATION_USER:BLUE_SECRET@blue.internal/%2Forders",
  "src-queue": "inventory.orders.q",
  "dest-protocol": "amqp091",
  "dest-uri": "amqps://GREEN_MIGRATION_USER:GREEN_SECRET@green.internal/%2Forders",
  "dest-queue": "inventory.orders.q",
  "ack-mode": "on-confirm",
  "src-prefetch-count": 200,
  "reconnect-delay": 5
}
~~~

Activate and monitor when:

- Migration identities hold proper `read` on Blue / `write` on Green with valid TLS CAs.
- Green destination QQ is pre-declared and healthy.
- **No** overlapping bridges copy the same messages repeatedly; sequence Federation vs. Shovel cleanly.
- Throughput is bounded so Green disks and consumer DBs are not overwhelmed.
- Source ACK and destination confirm tracking are verified.

Configure Shovels via Management UI/API or `rabbitmqctl set_parameter -p /orders shovel MIGRATION_NAME JSON` passing parameters securely; **never expose secrets in process arguments** on shared hosts. Once backlog and audits clear, delete the Shovel matching its exact vhost/name.

**Pre-provision the target QQ before starting Shovel:** if `dest-queue` does not exist, certain AMQP 0-9-1 Shovel configs auto-declare a **durable classic queue** unless `dest-queue-args` specifies otherwise. The bridge may "run fine" while creating the wrong queue type. Verify `rabbitmqctl list_queues ... type`/`quorum_status` on Green both before and after starting Shovel.

**Trap:** Shovel `on-confirm` is not exactly-once. If Green accepts and confirms yet the source ACK drops on a broken socket, Blue can redeliver the event and send it **again** to Green. **EventId + idempotent consumers** remain essential.

### Step A8 — Post-checks, remove temporary links, retire Blue conditionally

Only once Blue has zero writers, all source ready/unacked/retry/parking data is handled per plan, business reconciliation PASSES, and Green stabilizes:

~~~bash
# Re-inspect links and temporary policies; use exact names recorded in runbook:
rabbitmqadmin --host green federation list_all_links
rabbitmqadmin --host green policies list

# Example deleting EXACTLY the temporary migration policies created on GREEN:
rabbitmqadmin --host green policies delete \
  --name cmq-qq-migration-blanket
rabbitmqadmin --host green policies delete \
  --name overrides.orders-policy
rabbitmqadmin --host green federation delete_upstream \
  --name cmq-qq-migration
~~~

Never run these deletions while queues still rely on Federation to pull remaining backlog, and never delete real business policies. Official override names may look like `overrides.<policy_name>`; always **list before deleting** as naming varies across versions/tools/vhosts.

After the approved soak window, isolate Blue, archive audits/backups per policy, and decommission safely. Never delete Blue vhosts/clusters merely because **Green's ACK rate rose**; verify all **outstanding business events** reached terminal states.

### Summary of Blue–Green checkpoints

| Gate | GO evidence | If FAIL |
| --- | --- | --- |
| A2 Green provision | QQ type, durable, 3 members, majority healthy, exact exchanges/bindings | Halt; do not move clients |
| A4 Federation | Links running, valid TLS/ACLs, zero duplicates/loops | Halt; fix policies/URIs |
| A5 Consumer cutover | Green ACKs post-commit, old schema parsed cleanly | Keep Blue producers; fix app |
| A6 Producer cutover | Blue writers fenced, Green confirms/returns OK | Halt new producers; reconcile UNKNOWN |
| A7 Backlog migration | Blue ready/unacked drained per target, Green business IDs complete | Keep source intact; keep reconciling |
| A8 Decommission | Green stable, SLO/alarms green, zero legacy traffic | Retain Blue and bridges per runbook |

## 8. Runbook B — New vhost on the existing legacy cluster

If you are **not yet upgrading from 3.13 to 4.x**, yet clients can switch vhosts, you can create a fresh namespace for quorum queues without standing up a second cluster. This remains a **cross-vhost data and routing migration**, not changing queue type inside the same vhost.

~~~mermaid
flowchart LR
    subgraph Cluster["One RabbitMQ 3.13 cluster"]
        subgraph Old["Vhost /orders-legacy"]
            MCQ[("inventory.orders.q<br/>mirrored classic")]
        end
        subgraph New["Vhost /orders-green"]
            QQ[("inventory.orders.q<br/>quorum")]
        end
        MCQ -->|"Queue Federation<br/>or Shovel"| QQ
    end
~~~

### 8.1. Create destination vhost and check default queue type

Commands below illustrate a **lab** only; provision restricted accounts, permissions, and verify source/dest vhosts first:

~~~bash
# Run on a cluster still supporting MCQs (e.g., 3.13).
rabbitmqctl add_vhost /orders-green \
  --default-queue-type quorum

# Check new vhost and apply permissions in a separate provisioning step.
rabbitmqctl list_vhosts name
rabbitmqctl list_queues -p /orders-green \
  name type durable messages_ready messages_unacknowledged
~~~

**Default queue type** applies only to **newly created** queues where clients omit an explicit type. It **never alters** existing queues or converts hardcoded `x-queue-type=classic` client declarations into QQ. If reply/temporary classic queues are needed, declare their explicit type intentionally.

### 8.2. Internal Federation upstream

RabbitMQ supports `amqp:///OLD_VHOST` URIs for **intra-cluster** Federation (omitting hostname), needing no credentials in the URI since it stays local to the cluster:

~~~bash
# Sample using vhost name without leading slash; adjust real URI encoding.
rabbitmqctl set_parameter -p /orders-green \
  federation-upstream quorum-migration-upstream \
  '{"uri":"amqp:///orders-legacy"}'
~~~

Beforehand, enable the Federation plugin on the cluster and scope policies strictly to migrating queues; never enable **both exchange and queue federation** simultaneously for this path:

~~~bash
# Example scoping ONLY to the migrating queue.
rabbitmqctl set_policy -p /orders-green \
  migration-inventory '^inventory\.orders\.q$' \
  '{"federation-upstream":"quorum-migration-upstream"}' \
  --apply-to queues
~~~

**Key insight:** `/orders-legacy` and `/orders-green` can hold queues with **the exact same name** because vhosts are separate namespaces. Consumers switching URIs to Green alone does not guarantee old backlogs drained or old producers stopped.

### 8.3. Cross-vhost migration order

1. Provision definitions in `/orders-green`, strip legacy policy keys in destination definitions, and declare durable QQs with proper membership.
2. Verify TLS/ACLs on the new vhost, queue types/bindings, and Federation link health.
3. Move consumers to the Green vhost and verify parsing of legacy-schema events.
4. Monitor source backlog/retry/DLQ; prepare writer freezes if ordering matters.
5. Stop/fence producers on the old vhost and switch endpoints to Green vhost.
6. If backlog remains, run Shovel `/orders-legacy` → `/orders-green` with `ack-mode=on-confirm`.
7. Reconcile confirmed event IDs and durable outcomes across a soak window.
8. After approval, remove temporary Federation/Shovel policies and retire the old vhost.

**Limitation:** both vhosts share **CPU, disk, network, and the failure domain of the same cluster**. Approach B **does not** magically create a seamless 3.13 → 4.x upgrade; once all MCQs finish migrating, plan the **RabbitMQ version upgrade**, compatibility matrix, feature flags, and upgrade path separately.

## 9. Runbook C — In-place in the same vhost and queue name (with downtime)

This is a **last resort** when clients cannot change clusters, vhosts, or queue names and you can stop both producers and consumers within a clear window.

### 9.1. Data-safety principle

To replace `inventory.orders.q` from classic to quorum **under the exact same name**, the old queue cannot exist when declaring the new one. You must **stage existing data somewhere durable first**, never deleting the old queue until the entire backlog is transferred and verified.

~~~mermaid
flowchart LR
    OLD[("inventory.orders.q<br/>MCQ, source")]
    TMP[("inventory.orders.migration.temp.q<br/>durable staging")]
    NEW[("inventory.orders.q<br/>QQ after recreate")]
    OLD -->|"Shovel ACK on dest confirm"| TMP
    TMP -->|"Shovel ACK on dest confirm"| NEW
    OLD -. "Delete ONLY once source is clean<br/>and staging is verified" .-> NEW
~~~

### 9.2. Phased checkpoints

| Phase | Action | Gate to proceed |
| --- | --- | --- |
| C0 | Stop/lock publishers and consumers for the target queue | Zero connections keep writing/consuming on old queue |
| C1 | Wait for legacy unacked deliveries to finish or requeue via closed consumer connections | Source state cleanly reconcilable |
| C2 | Provision a durable **temp queue**; Shovel `on-confirm` old → temp | Source ready/unacked at 0; temp confirmed with audited IDs |
| C3 | **Manually verify** temp backup/audit; lock topology mutations | Sign-off before destructive step |
| C4 | Delete **only the staged old queue**; declare QQ with same name and bindings | `type=quorum`, healthy members, accurate routing |
| C5 | Shovel temp → new QQ; reconcile eventIds and counts/duplicates | Temp cleanly emptied; QQ holds full set |
| C6 | Start consumers per ordering rules, then producers per cutover plan | Business commits/ACKs/latency pass |
| C7 | Remove temp queue/migration tools only after rollback and audit window | Zero pending/unknown events |

**Never copy-paste `rabbitmqctl delete_queue` from tutorials into production.** It is destructive and requires an authorized operator, change ticket, readiness gate, and confirmation of **exact vhost, exact queue, exact message count, and exact timing**.

### 9.3. Using Shovel for temporary staging

Sample runtime parameter config for same-cluster source/destination with differing queue names:

~~~json
{
  "src-protocol": "amqp091",
  "src-uri": "amqp:///orders-legacy",
  "src-queue": "inventory.orders.q",
  "dest-protocol": "amqp091",
  "dest-uri": "amqp:///orders-legacy",
  "dest-queue": "inventory.orders.migration.temp.q",
  "ack-mode": "on-confirm",
  "src-prefetch-count": 200
}
~~~

This is an **illustrative config**, not a ready-to-run file: `orders-legacy` is an example vhost name; if your vhost is `/orders`, percent-encode the AMQP URI path properly and specify `-p` consistently when creating the Shovel.

Once the temp queue is verified and the old queue is confirmed clean, recreate the queue under the same name as a QQ. A second Shovel then uses `src-queue=inventory.orders.migration.temp.q` and `dest-queue=inventory.orders.q`.

### 9.4. Downtime windows and rollback limits

**Rollback is simplest before C4**, while the source MCQ still exists: halt the bridge and resume old applications after checking outstanding state. Once the MCQ is deleted and recreated as QQ under the same name, rollback **is no longer** "just revert code":

- New messages may have entered QQ or consumers may have committed business effects.
- Returning to MCQ requires a **reverse migration**, staging queues, protecting event IDs, and reconciling.
- RabbitMQ 4.x lacks MCQ support altogether: binary rollbacks cannot re-enable mirroring.
- Staging data and audit logs must be preserved long enough to recover if needed.

**Approach C is ill-suited for 24/7 workloads** with multiple independent publishers or large schemas/backlogs. If you cannot reliably fence every writer, use blue–green with versioned queue names/vhosts and idempotency.

## 10. Shovel and Queue Federation are not two names for the same action

| Aspect | Queue Federation | Shovel |
| --- | --- | --- |
| Purpose in migration | Green consumers pull Blue backlog on demand | **Actively drains** remaining messages to target QQ |
| When do messages move? | Driven by downstream consumer demand and empty local queue | Worker consumes source and republishes to destination |
| Direction | Upstream → downstream per queue federation | Source endpoint → destination endpoint per config |
| Confirmation | Manages transfer/ACK across federation link | `on-confirm` confirms target before ACKing source |
| Ordering impact | Can interleave with new Green messages | Can interleave if source/dest receive concurrent live traffic |
| Duplicate window | Possible on errors/ACKs, topology shifts, writer switches | Possible when destination confirms yet source ACK drops |
| When to clean up | Once all old sources stop and pulls are unneeded | Once source backlog drains and audits PASS |
| Common misconfigurations | Overbroad policies, wrong source URI/vhost, non-running links | Wrong src/dest queues, unsafe `ack-mode` |

**Never treat "Federation link running" or "Shovel status running" as business success.** They prove only that the bridge is alive. Proving a **zero-loss migration** requires event-ID reconciliation and downstream durable completion checks.

### 10.1. Risks when running bridges concurrently

1. **Dual paths to one target:** queue federation + Shovel + Green producers writing simultaneously create duplicates.
2. **Reordering:** two bridges with different throughput/latency deliver messages to Green out of order.
3. **Wrong vhost:** defaulting URI to `/` instead of `/orders` succeeds silently onto the wrong resource.
4. **Source ACK before dest confirm:** unsafe ack modes lose messages if Green errors.
5. **Forgetting DLQs/retries:** main source queue looks empty while business events remain in delayed retry queues.
6. **Split Blue/Green consumers:** competing versions process unevenly, breaking incompatible schemas/side effects.

Countermeasures: know **who owns each queue/writer** at every step, track event-ID inventories, enforce destination confirms, separate phases, and record "barrier event"/watermark timestamps on source switches. For strict FIFO, halt streams before cutover and verify sequence completion.

### 10.2. "Backlog migrated" numbers should not rely on `messages_ready` alone

~~~text
Blue before:
  messages_ready           = 50,000
  messages_unacknowledged  =    200

Blue after:
  messages_ready           =      0
  messages_unacknowledged  =      0

Green:
  messages_ready           = 30,000
  messages_unacknowledged  =  3,000
  business_committed       = 17,000
~~~

This might be **fine** if 50,200 messages transferred/consumed with Green processing in parallel—yet might also hide expired/DLX/dropped events offset by duplicates. To verify:

- Lock the source set from publisher-confirmed IDs/outbox.
- Confirm **every ID** sits in Green pending or completed/parked/terminal per policy.
- Separate allowed duplicate deliveries from **forbidden duplicate business effects**.
- Inspect retry/DLQ queues and secondary source queues.
- Mark complete only when any missing/unknown IDs are fully accounted for.

## 11. Java Client: declaring a new quorum queue and checking publisher confirms

In production, provision topology via IaC/`rabbitmqadmin` under dedicated credentials. The two Java examples below target a **dedicated lab queue**, never touching production MCQs. They demonstrate the difference between **type declaration** and **data migration**, while verifying broker confirm + routing.

### 11.1. Lab prerequisites

Assumptions:

~~~text
Java                  : 17+
RabbitMQ cluster      : true 3-node cluster
Virtual host          : /migration-lab
Exchange              : orders.migration.x (direct)
Quorum queue          : inventory.orders.quorum.q (durable)
Routing key           : order.created
Environment variables : RMQ_PROVISION_URI, RMQ_PUBLISH_URI
~~~

In Maven:

~~~xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <version>5.28.0</version>
</dependency>
~~~

**Do not treat the snippet's version as an assertion of the latest release.** Choose the Java Client version approved by your BOM/security team and verified compatible with RabbitMQ and your frameworks. When Spring Boot manages the client version, let the BOM manage it rather than hardcoding overrides.

### 11.2. Provisioner: declaring an explicit queue type

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.Map;

public final class QuorumMigrationLabTopology {
    static final String EXCHANGE = "orders.migration.x";
    static final String QUEUE = "inventory.orders.quorum.q";
    static final String KEY = "order.created";

    private static String required(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        String uri = required("RMQ_PROVISION_URI");
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        if (uri.startsWith("amqps://")) {
            factory.enableHostnameVerification();
        }

        try (Connection connection =
                 factory.newConnection("qq-provisioner");
             Channel ch = connection.createChannel()) {

            ch.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);

            ch.queueDeclare(
                QUEUE,
                true,  // durable: mandatory for quorum
                false, // non-exclusive
                false, // non-auto-delete
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3));

            ch.queueBind(QUEUE, EXCHANGE, KEY);
            System.out.printf(
                "Declared %s, exchange %s, key %s%n",
                QUEUE, EXCHANGE, KEY);
        }
    }
}
~~~

**Constraints:**

- `x-quorum-initial-group-size=3` is an **initial declaration hint**, not proof all three members formed and are healthy. Verify via `quorum_status`.
- If the queue name already exists as classic, `queueDeclare` with `quorum` **does not migrate data**—it throws a declaration equivalence error.
- If the lab cluster has only one node, never claim 3-member HA just because the queue name says "quorum".
- Never run the provisioner with runtime app credentials when `configure` permissions are separated.
- Configure TTL, DLX/parking, delivery-limit, and max-length via **reviewed policies** instead of stuffing all arguments into code. Never copy legacy `ha-mode`.

### 11.3. Producer: handling confirms and mandatory returns

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;

public final class QuorumMigrationLabPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RMQ_PUBLISH_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Missing RMQ_PUBLISH_URI");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setUri(uri);
        f.setConnectionTimeout(5_000);
        if (uri.startsWith("amqps://")) {
            f.enableHostnameVerification();
        }

        String eventId = UUID.randomUUID().toString();
        long occurredAtMs = System.currentTimeMillis();
        String bodyJson = """
            {"eventId":"%s","kind":"migration-canary",
             "occurredAtEpochMs":%d,"safe":true}
            """.formatted(eventId, occurredAtMs);

        AtomicReference<String> returned =
            new AtomicReference<>();

        try (Connection connection =
                 f.newConnection("qq-migration-publisher");
             Channel ch = connection.createChannel()) {

            ch.confirmSelect();
            ch.addReturnListener(message ->
                returned.set(message.getReplyText()));

            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .correlationId(eventId)
                    .timestamp(Date.from(
                        Instant.ofEpochMilli(occurredAtMs)))
                    .contentType("application/json")
                    .deliveryMode(2) // persistent
                    .headers(Map.of(
                        "app-event-occurred-at-ms",
                        occurredAtMs,
                        "schema-version", 1))
                    .build();

            ch.basicPublish(
                QuorumMigrationLabTopology.EXCHANGE,
                QuorumMigrationLabTopology.KEY,
                true,  // mandatory = return if unroutable
                props, bodyJson.getBytes(StandardCharsets.UTF_8));

            ch.waitForConfirmsOrDie(10_000);
            if (returned.get() != null) {
                throw new IllegalStateException(
                    "Unroutable event: " + returned.get());
            }
            System.out.printf(
                "Broker confirmed eventId=%s%n", eventId);
        }
    }
}
~~~

**PASS condition:** confirm ACK **and** zero mandatory return. An unroutable publish can still receive confirm ACK at the exchange; skipping return checks creates false greens.

**Limitation:** this snippet **does not** demonstrate outbox durability if the producer dies mid-confirm. On timeout, outcome is `UNKNOWN`: the broker may have accepted the event while the ACK was lost. Real systems keep the original `eventId` across controlled retries with idempotent consumers—never generating a fresh UUID per retry for the same business event.

### 11.4. Smoke tests must never consume business messages

Never let a test consumer steal from `inventory.orders.quorum.q` alongside real business consumers. Provision a dedicated **quorum canary queue**, bind a separate routing key, or use an **approved sandbox entity**. Verify:

1. RabbitMQ nodes/cluster ready, quorum members hold healthy majority.
2. Canary producer receives confirm ACK with zero return.
3. Canary consumer receives exact `eventId`, `contentType`, timestamp, bytes; manual ACKs **post-verification**.
4. For **synthetic business runs** on the real pipeline, downstream DB commits idempotently with a matching `eventId` row.
5. Zero DLQ/parking/error spikes or unexpected alarms.

A pure client canary proves **transport**, not business side effects. If your system uses schema registries/JSON converters, also test with the **exact production serializer**.

## 12. Spring AMQP: migrating topology and container semantics

### 12.1. Declaring target resources via `Declarables`

Spring Boot/Spring AMQP example. **Never run on a vhost holding a same-named MCQ**; use a new namespace/queue or Green vhost:

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class QuorumMigrationTopology {
    @Bean
    public Declarables ordersMigrationResources() {
        DirectExchange exchange =
            new DirectExchange(
                "orders.migration.x", true, false);

        Queue quorum = QueueBuilder
            .durable("inventory.orders.quorum.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-quorum-initial-group-size", 3)
            .build();

        return new Declarables(
            exchange,
            quorum,
            BindingBuilder.bind(quorum)
                .to(exchange).with("order.created"));
    }
}
~~~

**Auto-declare interaction:** `RabbitAdmin` declares `Declarables` at startup. If the runtime app only has `read/write` permissions, auto-declare fails; **provision in a separate pipeline** or configure appropriately rather than elevating app credentials to admin just to silence startup errors.

When running against Green after importing definitions, declaration arguments must be **equivalent** to the existing queue; mismatching `durable`, queue type, or equivalence-checked arguments triggers `PRECONDITION_FAILED`. Never fix mismatches by deleting queues holding backlogs.

### 12.2. Spring listener configuration for QQ

~~~yaml
spring:
  rabbitmq:
    # URI/host/vhost and credentials injected via secret manager.
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 200
        concurrency: 2
        max-concurrency: 8
        default-requeue-rejected: false
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

**Distinction:** Spring container `acknowledge-mode: auto` **ACKs after the listener succeeds**; it differs from AMQP `autoAck=true`, where the broker considers messages complete as soon as delivered. For QQ, use manual ACK or Spring AUTO ACK after business commits.

With `default-requeue-rejected: false`, configure a safe **DLX/parking** failure path; without a valid DLX, rejected messages can be discarded. Never alter retry/error handlers just to make migration dashboards "free of redeliveries".

### 12.3. Idempotent consumer inside a DB transaction

~~~java
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class IdempotentInventoryMigrationListener {
    private final InventoryIdempotentService service;

    public IdempotentInventoryMigrationListener(
            InventoryIdempotentService service) {
        this.service = service;
    }

    @RabbitListener(queues = "inventory.orders.quorum.q")
    public void onMessage(Message message) throws IOException {
        String eventId =
            message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException(
                "Missing eventId");
        }

        // Service is a SEPARATE Spring bean; transaction must commit
        // before returning, never executing async past listener return.
        service.applyOnce(eventId, message.getBody());
        // Spring AUTO ACKs after listener returns cleanly.
    }
}
~~~

~~~java
public interface InventoryIdempotentService {
    /**
     * Within ONE durable transaction:
     * - unique constraint on eventId
     * - if unseen: apply business effect, commit
     * - if already seen: return without re-applying side effect
     * - throw if transaction fails
     */
    void applyOnce(String eventId, byte[] payload);
}
~~~

Example PostgreSQL idempotency ledger table:

~~~sql
CREATE TABLE IF NOT EXISTS processed_migration_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Real implementations must place **the unique insert + business side effect in the same DB transaction**. Never use in-memory `ConcurrentHashMap`/sets for dedupe across multi-pod deployments/restarts, and never record "processed" in a separate transaction before the business effect commits.

**Duplicate windows:** When a Green consumer commits DB yet loses the socket before ACK, the broker redelivers; when Shovel confirms at dest yet loses source ACK, events transfer twice; or when producers retry `UNKNOWN`. Idempotency on a **stable business `eventId`** ensures at most one side effect across >1 deliveries.

### 12.4. Spring publisher using confirms and returned messages

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public final class MigrationEventPublisher {
    private final RabbitTemplate template;

    public MigrationEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    // Illustrates one event only; production needs a durable outbox
    // and bounded asynchronous confirms for high throughput.
    public void publish(String eventId, String bodyJson)
            throws Exception {

        CorrelationData correlation =
            new CorrelationData(eventId);

        template.convertAndSend(
            "orders.migration.x",
            "order.created",
            bodyJson,
            msg -> {
                msg.getMessageProperties()
                    .setMessageId(eventId);
                msg.getMessageProperties()
                    .setContentType("application/json");
                msg.getMessageProperties().setDeliveryMode(
                    org.springframework.amqp.core
                        .MessageDeliveryMode.PERSISTENT);
                return msg;
            },
            correlation);

        var result = correlation.getFuture()
            .get(10, TimeUnit.SECONDS);
        if (!result.isAck()) {
            throw new IllegalStateException(
                "NACK: " + result.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable event: " + eventId);
        }
    }
}
~~~

**Converter note:** With Spring `convertAndSend(String)`, serialization follows the configured `MessageConverter`. For strict JSON/schema contracts, configure Jackson/protocol converters or publish exact raw contract bytes and test against both old and new consumers. Never assume `contentType=application/json` guarantees valid payloads.

### 12.5. Never tweak parameters just "for prettier throughput"

Never turn off confirms, switch consumers to protocol auto-ACK, strip DLXs, drop messages, or remove prefetch bounds merely because migration benchmarks look slower. QQ uses Raft replication, giving different throughput/disk/latency profiles from MCQ; compare at **equal data safety** (persistent + confirms + ACK after commit) under realistic message sizes and traffic.

## 13. Capacity, replication, and performance during the transition window

### 13.1. Quorum storage is more than triple raw payload

Let:

- `λ`: ingress to **one queue** (messages/s).
- `S`: average bytes/message **after serialization + headers/properties**.
- `T`: max seconds consumers/bridges may pause.
- `R`: actual QQ members for the queue (e.g., `R=3`).
- `K_storage`: WAL/index/log/compaction/metadata overhead factor measured for the workload.
- `U_target`: max target volume utilization at peak.

Ideal backlog with zero consumer ACKs:

\[
N_{\mathrm{backlog}} \approx \lambda \times T
\]

Logical bytes:

\[
B_{\mathrm{logical}} \approx \lambda\times T\times S
\]

Raw replicated bytes across members:

\[
B_{\mathrm{raw}} \approx B_{\mathrm{logical}}\times R
\]

Provisioned capacity must be sized **per node per member**, never averaged blindly:

\[
C_{\mathrm{node}} \gtrsim
\frac{B_{\mathrm{raw,node}}\times K_{\mathrm{storage}}}
{U_{\mathrm{target}}}
\]

**Illustrative example** for one queue crossing cutover:

~~~text
Ingress                         200 messages/s
Avg body                        2 KiB = 2048 B
Avg headers/properties          256 B
S_effective                     2304 B/message
Consumer paused                 90 minutes = 5400 seconds
Quorum replicas                 3 across nodes A/B/C
K_storage                       1.30 (LAB ASSUMPTION)
U_target                        0.70 (70%)

Backlog                         200 × 5400 = 1,080,000 messages
Logical data                    1,080,000 × 2304
                                = 2,488,320,000 B ≈ 2.49 GB
Raw cluster                     2.49 × 3 ≈ 7.46 GB
Raw per node                    ≈ 2.49 GB
Operational footprint per node  ≈ 2.49 × 1.30 = 3.23 GB
Provisioned for this queue only ≈ 3.23 / 0.70 = 4.62 GB/node
~~~

**Never assume 4.62 GB suffices for a production volume:** add OS/broker baseline, other quorum queues, retry/DLQ/parking, WAL backlogs, snapshots, disk alarms, and recovery/catch-up margins. During blue–green, budget disk for **both Blue and Green simultaneously**. With dual-publishing or overlapping bridges, physical footprint rises before dropping.

### 13.2. Member placement and hotspots

A five-node Green cluster with three-member QQs **does not** automatically spread `3/5` of every queue onto every node. Importing dozens of queues over one Management connection on node A can concentrate members onto node A; `queue-leader-locator=balanced` balances leaders only, not member data distribution.

~~~bash
# Run on GREEN to inspect actual placement:
rabbitmq-diagnostics cluster_status
rabbitmqctl list_queues -p /orders \
  name type messages_ready messages_unacknowledged consumers
rabbitmq-queues quorum_status -p /orders inventory.orders.q
~~~

Pre-cutover, identify the node with lowest free disk, highest disk IOPS, and concentrated leaders/members. Rebalance membership, declare queues across varied target nodes, or manage placement per RabbitMQ runbooks; never kill a leader while a queue holds a critical backlog.

### 13.3. Drain time while producers keep running

If Green consumers ACK `μ_ack` messages/s while producers emit `λ_new` messages/s against backlog `B_0`:

\[
T_{\mathrm{drain}} \approx
\frac{B_0}{\mu_{\mathrm{ack}}-\lambda_{\mathrm{new}}}
\quad\text{only when}\quad
\mu_{\mathrm{ack}}>\lambda_{\mathrm{new}}
\]

Example `B_0=100,000`, consumer ACK `1,000/s`, new producer rate `600/s`:

~~~text
Net drain rate = 1000 - 600 = 400 messages/s
Theoretical drain time = 100000 / 400 = 250 s (4 minutes 10 seconds)
~~~

**This is a simplified model**, ignoring bridge throughput, network hiccups, redeliveries, poison messages, DB slowdowns, or contention between federation and Green consumers. Under Queue Federation, source messages transfer only on link/consumer demand; measure real transfer rates. Never divide `B_0/1000=100s` while Green keeps receiving new ingress.

### 13.4. Pre-production stress testing

| Phase | Workload | Measurements |
| --- | --- | --- |
| Green baseline | Persistent 1–2 KiB publish, confirms, and consume ACK | Confirm P95/P99, ACK rate, leader/member disk |
| Soak | Near-peak load for 30–60 minutes | Backlog/IO/disk trends, memory, compaction |
| Burst | 3–5× baseline load for bounded window | Resource alarms, queue swell, TCP blocked |
| Drain | Controlled consumer stop/restart | Peak backlog, net drain, duplicates |
| Link reconnect | Disconnect Queue Federation/Shovel in lab | Outstanding IDs, reconnects, target confirms |
| Failover | Lose one QQ member in 3-node staging | Leader election, confirms, redeliveries, catch-up |
| Incompatible payload | Legacy schema / poison message | DLQ/parking, delivery-limit, zero silent drops |

Benchmark with **real message sizes** and queue counts; QQ Raft WALs depend heavily on disk throughput/latency. Never extrapolate throughput from a single-node non-persistent classic queue onto a 3-replica QQ.

## 14. Verifying zero lost events: business reconciliation

### 14.1. Denominator must be event IDs, not publish attempts

One source outbox event may publish 2–3 times on timeouts, and Shovel may resend; broker counters show extra deliveries for **one business event**. Define:

~~~text
S = set of unique eventIds publisher-confirmed on Blue
G = set of eventIds with durable Green business completion
P = set of eventIds sitting validly in Green pending/retry/parking
F = set of eventIds with approved terminal failure
U = set of eventIds with UNKNOWN outcome needing triage

Completion reconciliation criteria:
  S - (G union P union F) = empty
  U = empty or assigned explicit action-owner/deadline

If requiring full completion post-drain:
  S = G  (by unique eventId, at cutoff)
~~~

**Never treat `messages_ready + messages_unacked` = 0 on Blue as sufficient.** That is only a **point-in-time queue snapshot**; events can sit in delayed retries, DLQs, un-published outboxes, pending Federation, or expired/dropped via TTL.

### 14.2. Durable completion ledger

Illustrative table tracking migration reconciliation:

~~~sql
CREATE TABLE migration_event_outcomes (
    event_id VARCHAR(128) PRIMARY KEY,
    source_cluster VARCHAR(32) NOT NULL,
    destination_cluster VARCHAR(32) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    outcome VARCHAR(32) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

For critical migrations, tie this ledger to **real business transactions/state**, rather than standalone log tables. Classify outcomes explicitly:

| Outcome | Meaning |
| --- | --- |
| `PUBLISHED_CONFIRMED_BLUE` | Blue broker confirmed; business success not yet known |
| `DELIVERED_GREEN` | Green delivered; may be a redelivery |
| `COMPLETED` | Green business transaction committed |
| `DUPLICATE_IGNORED` | EventId already durably completed |
| `RETRYING` | Event on bounded retry path, non-terminal |
| `PARKED` | Event stored in parking queue or approved terminal state |
| `UNKNOWN` | Producer/bridge timed out; outcome unconfirmed; must reconcile |

**Never equate `DELIVERED_GREEN` or `ACK_ATTEMPTED` with `COMPLETED`.** Misconfigured consumers can ACK before DB commit, or commit and drop the ACK causing redelivery.

### 14.3. Reconciling payloads and contracts

For transport canaries, compare pre/post-bridge SHA-256 of **raw bytes** if untransformed. For business events undergoing valid schema transforms across versions, verify **semantic fields**:

- `eventId` stays unchanged across retries/migration.
- Essential fields (`orderId`, `tenantId`, `amount`, etc.) remain unaltered.
- Original event `occurredAt` is preserved so E2E latency is not artificially reset.
- `contentType`, `schemaVersion`, and trace headers conform to contract.
- `deliveryMode=PERSISTENT` and destination quorum queue durable.
- One eventId yields at most one durable business effect.

**A SHA-256 header is not a security signature**: anyone able to tamper with body and hash could forge both. Rely on TLS/ACLs and app-level HMAC/signatures where tamper resistance against active attackers is required.

### 14.4. Message counts can mislead

Example:

~~~text
Blue source published IDs    = 100,000
Blue queued before           =  90,000
Already business completed   =  10,000
Green deliveries             =  91,200  (includes 1,200 redeliveries)
Green newly committed IDs    =  90,000
Green duplicate ignored      =   1,200
Missing event IDs            =       0
~~~

**91,200** deliveries does not mean 1,200 extra business events occurred; **90,000 newly committed + 10,000 prior completed = 100,000 unique outcomes**. Simply subtracting publish counts from ACK counts without distinguishing duplicates/epochs can falsely report data loss or surplus.

**Align time windows:** count pre-migration, mid-migration, and post-migration IDs against explicit cutover watermarks. New events published by Green producers **after** locking source `S` must not mix into Blue backlog reconciliation.

## 15. Observing clusters during and after migration

### 15.1. Minimum broker and link metrics

RabbitMQ management/Prometheus plugins expose:

| Source | Metrics | Why needed |
| --- | --- | --- |
| Blue broker | `messages_ready`, `messages_unacknowledged` | Has source backlog left the queue? |
| Blue broker | Publish, deliver, ACK/redelivery rates | Are legacy writers still publishing? |
| Green broker | QQ ready/unacked, consumers, ACK rates | Is the new queue serving clients? |
| Green quorum | Leader/member status, majority, leader elections | Sufficient redundancy and failover? |
| Federation | Links `running`, connections, errors/reconnects | Is Green still pulling from Blue? |
| Shovel | Status, source/dest URIs, reconnects, last error | Is the bridge moving messages? |
| Node metrics | Disk free/limit, memory alarms, CPU, IO, network | Avoid resource exhaustion during catch-up |
| Application | Business success/failure/duplicate counters | Never confuse broker ACKs with business commits |
| Outbox/ledger | Old unconfirmed, pending IDs, oldest outstanding age | Spot stuck events even when queues look empty |

### 15.2. Prometheus plugin

~~~bash
# Only on authorized Green/Blue lab nodes.
rabbitmq-plugins enable rabbitmq_prometheus
~~~

`/metrics` serves aggregate metrics while `/metrics/detailed` filters queues/families per workload. Example queries for the detailed endpoint (verify exact names on your version):

~~~promql
# Green QQ ready + unacked backlog when metrics are scraped.
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders", queue="inventory.orders.q"
}
+
rabbitmq_detailed_queue_messages_unacked{
  vhost="/orders", queue="inventory.orders.q"
}
~~~

~~~promql
# 5-minute ACK rate of Green QQ.
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/orders", queue="inventory.orders.q"
  }[5m])
)
~~~

**Always separate `cluster=blue` and `cluster=green` in Prometheus labels**. Both clusters often share vhost/queue names; dashboards filtering only `queue="inventory.orders.q"` and summing will mix Blue and Green backlogs uselessly during cutover.

### 15.3. Alert signals

- Blue **publish rate > 0 after write fence**: old producers remain active; do not delete Blue.
- Green publisher confirms NACK/returns/UNKNOWN rising: routing/capacity issue.
- Green `messages_ready` climbing continuously or `unacked` stuck: consumer/DB/prefetch bottleneck.
- Missing quorum member or lost majority: HA gate FAILS.
- Federation/Shovel link not `running` while source holds backlog: migration stalled.
- Source oldest outstanding event age breaches SLA: stuck events exist.
- DLQ/parking surging post-rollout: incompatible schema/retry policy.
- Low node free disk: stop raising ingress/migration; clear resource headroom.
- Falling business completion rate or duplicate business effects: NO-GO.

### 15.4. Alert on deadlines, not just empty queues

Example application SLO:

> 99% of `OrderCreated` events confirmed by Blue broker must commit in the Inventory DB within 30 seconds during normal operation, or within 15 minutes post-cutover during approved planned maintenance.

Migration SLOs must declare **cutover windows and allowances**. Never overwrite `occurredAt` with Green's arrival time just to keep histograms looking fast; migration downtime is real user-experienced latency unless the business contract excludes it.

Events sitting in DLQs or pending without completion samples must still count as **outstanding/deadline misses**, rather than vanishing from dashboards when stopped consumers stop emitting histogram samples.

## 16. Rollback, roll-forward, and the point of no easy return

### 16.1. Rollback is only straightforward before Green accepts new traffic

| Phase | Where primary data lives | Viable option | Warning |
| --- | --- | --- | --- |
| Before enabling Federation | Blue MCQ; Green holds definitions/canary only | Abort plan, fix Green | Never delete Blue |
| Federation active, new consumers processed part | Both Blue and Green; DB holds partial completions | Halt migration and reconcile; Blue consumers can resume if schema allows | Business effects committed on Green; never reset IDs |
| Producers partially switched to Green | **Both clusters hold new writes** | Fence all writers, reconcile, consider reviewed reverse bridge | Flipping DNS back to Blue **does not** move Green backlog to Blue |
| Blue writers fenced, Green takes all writes | Green is source of new events | Prefer **roll-forward** fixing Green; rollback requires reverse data migration | Legacy MCQ knows nothing of new events |
| Blue decommissioned | Only Green/archives/ledger | Roll-forward/rebuild from backups/outbox | No automatic "switch back" exists |

**Define the rollback boundary clearly:** the safest stop point avoiding complex reverse migrations is **prior to producer cutover**. Once Green producers emit new events, any fallback must handle **messages sitting on Green** and committed business effects.

### 16.2. Runbook for FAIL before producer cutover

1. Halt migrating further consumers; keep Blue producers running safely per plan.
2. Stop bridges causing duplicates/loops **only after settling outstanding confirmations**.
3. Diagnose Green: queue type, membership, schema/DLX, DB errors, ACL/TLS, disk alarms.
4. Record all eventIds business-committed by Green so idempotent Blue consumers skip re-applying them.
5. Roll consumers back to Blue only if the old app parses current event schemas and retry/ACK paths remain safe.
6. Never delete recently received Green messages just to "reset back"; they may lack business outcomes yet.
7. Re-run preflight/canary and per-queue reconciliation after fixes.

### 16.3. Runbook when Green already received producer writes

This is a **two-sided data split** that cannot be fixed simply by restarting apps:

~~~mermaid
flowchart TD
    FAIL["Green FAILS after producer cutover"] --> FENCE["FENCE Blue + Green publishers<br/>record outstanding confirms"]
    FENCE --> SNAP["Snapshot event ledger/queues,<br/>Green committed outcomes"]
    SNAP --> DEC{"Can Green be fixed without violating SLO/data?"}
    DEC -->|Yes| FW["Roll-forward:<br/>fix Green, replay pending IDs"]
    DEC -->|No| REV["Approved reverse migration plan:<br/>temp target, Shovel/replay, idempotency"]
    FW --> VERIFY["Reconcile IDs + Canary + SLO"]
    REV --> VERIFY
~~~

**Invariant:** never delete sources or flip DNS while `UNKNOWN` unconfirmed publishes remain unresolved. If a Green publisher actually succeeded yet lost its ACK, outbox retries replay with the **original `eventId`**.

### 16.4. Recovering from migration failures

| Symptom | Likely cause | Safe action |
| --- | --- | --- |
| Green queue throws `PRECONDITION_FAILED` | App still declares classic type/legacy arguments | Fix declaration; never delete QQ holding data |
| `ACCESS_REFUSED` on Green | Different ACL/vhost/URI | Fix scoped permissions; test with probe identity |
| Federation not `running` | Unreachable upstream, TLS/cert, policy/vhost mismatch | Inspect link status and logs; do not switch producers |
| Green pulls no Blue messages | Queue federation is pull-driven, local messages exist, or no consumer demand | Check consumer demand, queues, or use Shovel appropriately |
| Shovel sends duplicates | Source ACK lost post-dest confirm | Idempotent consumer; reconcile event IDs |
| Source shrinks yet business completions stay flat | Events routed to retry/DLQ or consumers fail commits | Inspect all destinations and durable outcomes |
| Quorum queue has 1 member | Wrong initial group/placement or missing nodes | Halt HA cutover; fix membership safely |
| Node hits disk alarm | Excessive quorum/WAL/bridge backlog | Pause traffic growth; restore headroom |
| Producers switched DNS yet old publish rate >0 | Connection pools/old pods/cron jobs still running | Fence old writers and inspect connection lists |
| Legacy consumer schema fails on new events | Wrong rollout/compatibility order | Preserve messages safely; deploy compatible consumer first |
| DLQ spikes suddenly | Different delivery-limit/overflow/retry behavior | Triage poison events; update policies under change control |
| Out-of-order events post-cutover | Dual bridges/consumer interleaving | Halt writes, enforce sequence barriers, reprocess idempotently |

### 16.5. When is binary rollback insufficient?

- Queue type already changed while old apps hardcode `x-queue-type=classic` → cannot declare QQ.
- Old apps cannot parse `schemaVersion` already emitted by Green producers.
- Events landed in Green/retry/parking with no copy in Blue.
- DB already committed a batch processed by Green consumers.
- Cluster upgraded to 4.x, unable to re-enable legacy MCQ mirroring.

Every rollback plan must specify **reverse migration or roll-forward** for these cases. Never promise "30-second rollback" when millions of messages and event-ID reconciliations sit in the path.

## 17. Integration test matrix for migration

| ID | Scenario | Expected PASS/FAIL evidence |
| --- | --- | --- |
| M01 | 3.13 MCQ with `ha-mode` mirroring policy | Inventory flags legacy policies accurately |
| M02 | Definitions export transformation | Zero `ha-*` remaining; replication-needing queues converted to quorum |
| M03 | Source export with active backlog | Metadata JSON **never** treated as message backup |
| M04 | Green quorum declare | Queue `type=quorum`, durable, non-exclusive/non-auto-delete |
| M05 | Green 3 members | `quorum_status` confirms expected majority/membership |
| M06 | Legacy `x-max-priority` queue | Version-specific priority mapping verified by tests |
| M07 | `reject-publish-dlx` on MCQ | Green rejects broken import; publisher handles NACK under `reject-publish` |
| M08 | Legacy global QoS | Per-consumer prefetch tested across multiple consumers |
| M09 | Legacy lazy queue argument | Zero `x-queue-mode=lazy` left in QQ declarations |
| M10 | Non-durable or exclusive queue | Excluded from incompatible QQ declaration |
| M11 | Queue Federation link | `running`, valid TLS/ACL/source vhost |
| M12 | Green consumers pull from Blue | Legacy eventIds commit on Green without duplicate side effects |
| M13 | Old consumers stop/requeue unacked | Unacked items reconciled with zero loss |
| M14 | Shovel `ack-mode=on-confirm` | Source ACKs only post-target confirm; duplicates deduped |
| M15 | Bridge connection drop | Reconnects preserve all eventIds; duplicates handled cleanly |
| M16 | Green producer endpoint switch | Mandatory returns/confirm NACK/UNKNOWN handled |
| M17 | Legacy writer still active | Write fence gate FAILS; Blue kept intact |
| M18 | Blue ready=0 yet retry queue non-empty | Gate rejects completion while pending business IDs remain |
| M19 | Synthetic transport canary | Valid `messageId`, checksum, content type, publisher confirm OK |
| M20 | Synthetic business outcome | DB commits by eventId; exactly-once side effect via idempotency |
| M21 | Poison message / delivery limit | Valid DLX/parking; zero hot requeue loops or silent drops |
| M22 | Persistent+confirm burst/soak | Throughput/latency/disk stay within SLO and capacity |
| M23 | Lose one quorum member in staging | Majority holds; failover/reconnect and catch-up within RTO |
| M24 | Lose two of three members in staging | Service marked unavailable when majority is lost |
| M25 | Green disk alarm in staging | Blocked/timed-out publishers handled accurately and recover cleanly |
| M26 | Strict-order cutover | Sequence barrier confirms old before new within defined scope |
| M27 | Intentional shadow/dual publish | Dedupe and source counts never double-count business events |
| M28 | Rollback pre-producer-switch | Blue retains data and cleanly resumes app path |
| M29 | Rollback post-producer-switch | Does not flip DNS alone; runs reverse data plan/audit |
| M30 | Post-checks and migration link cleanup | Zero Blue writers; temporary Federation/Shovel cleanly removed |

**Never run fault injection in production during live migrations.** Tests like M23–M25 belong in staging or approved environments. Production cutovers rely on read-only health, safe canaries, observability, and business reconciliation.

## 18. Gate-by-gate GO/NO-GO checklists

### Gate G0 — Before deploying Green

- [ ] Blue/Green RabbitMQ releases and supported upgrade paths confirmed.
- [ ] All MCQs with `ha-*` policies, source/DLQ/retry queues, and producers/consumers inventoried.
- [ ] Ephemeral classic queues classified as **staying non-quorum**.
- [ ] Priority, global QoS, lazy mode, overflow, delivery-limit, and DLX behaviors aligned with Green version.
- [ ] Backlogs, event IDs, latency baselines, cluster nodes, and disk alarms recorded.
- [ ] Idempotency, publisher confirms, and consumer ACK-after-commit ready.
- [ ] Writer stop/fencing and rollback/roll-forward runbooks prepared.

### Gate G1 — Before enabling Federation

- [ ] Green cluster/vhosts/queue types/permissions/TLS and user secrets provisioned.
- [ ] Green QQ leaders/members, majority, and node placement meet HA SLO.
- [ ] Green disks/IOPS/network sized for replicated backlog and catch-up.
- [ ] Definitions stripped of `ha-*` and incompatible legacy arguments.
- [ ] Canary publish/consume verifies exchange/binding/queue and payloads.
- [ ] Zero conflicting Green queues or orphaned Green data.

### Gate G2 — Before switching producers

- [ ] Green consumers parse legacy schemas and commit idempotently.
- [ ] Federation/Shovel paths and retries/DLQs tested in staging.
- [ ] Owners/connections of **all legacy writers** identified.
- [ ] Freeze window or business acceptance for out-of-order delivery finalized.
- [ ] Blue backlog draining as planned; pending eventIds traced.
- [ ] Dashboards track Ready/unacked and oldest age separately for Blue and Green.

### Gate G3 — Before deleting/closing Blue

- [ ] Zero producers/connections writing to Blue across observation window.
- [ ] Source ready and unacked at 0 **or** every exception audited with explicit outcome.
- [ ] Legacy retry/DLQ/parking queues migrated or covered by clear ops plan.
- [ ] All pre-cutoff confirmed event IDs reconciled across completed/pending/terminal states.
- [ ] Green publisher ACK/NACK/returns healthy; consumer commits meet SLO.
- [ ] Quorum members healthy, zero disk/memory alarms, backlog and P95/P99 within targets.
- [ ] Operators approved removing temporary Federation/Shovel links without touching business policies.
- [ ] Rollback boundary/post-migration recovery plan archived and handed over.

**Gate verdict:** if any **UNKNOWN** stays uncategorized, source data is unreconciled, Blue producers remain unfenced, or Green lacks quorum majority, record **NO-GO**. Never force PASS by shrinking test scope or deleting data.

## 19. Migration practice labs across tiers

### Lab A — Inventory mirrored classic queues and incompatibilities

**Environment:** **3.13 lab** three-node cluster with a lab-only mirroring policy MCQ in vhost `/migration-lab`.

1. Record broker version, cluster members, and `rabbitmq-diagnostics list_policies_with_classic_queue_mirroring`.
2. Run `rabbitmqctl list_queues -p /migration-lab`; inspect type/durable, ready/unacked, arguments, and mirror policies.
3. Identify one queue using `x-max-priority`, one with `reject-publish-dlx`, and one with `x-queue-mode=lazy`.
4. Produce a "Keep/remove/redesign" table matched to your exact Green version.
5. Explicitly list exclusive/auto-delete queues **not** converting to quorum.
6. Find any producer/consumer code calling `basicQos(..., true)` or hardcoding `x-queue-type=classic`.

**Pass criteria:** inventory driven by **actual live metadata**, not queue names or node counts; migration plan addresses every legacy feature.

### Lab B — Migrate a queue across vhosts on the old cluster

1. On the 3.13 lab cluster, create source vhost `/blue-lab` and target `/green-lab`; source MCQ, target QQ.
2. Send 1,000 persistent events with unique `eventId`s, publisher confirms, and mandatory returns.
3. Create Queue Federation from Green vhost to Blue, scoping the policy strictly to the test queue.
4. Start an idempotent consumer on Green; watch Blue queue depth shrink while Green business completions grow.
5. Stop the Blue producer cleanly; verify unresolved event IDs.
6. If backlog remains, test lab Shovel with `ack-mode=on-confirm`.
7. Reconcile all 1,000 event IDs and replay one eventId twice to verify idempotency.
8. Only after audit PASSES, remove test policies/upstreams and lab-owned resources.

**Pass criteria:** zero **missing event IDs**; duplicate deliveries detected with business side effects applied once.

### Lab C — Test blue–green 3.13 → 4.x via `rabbitmqadmin` v2

1. Provision **two separate clusters** (not two vhosts), Blue 3.13 and Green 4.x in the lab.
2. Verify CA/TLS, Green → Blue DNS/network routes, users/permissions, plugins, and Green stable feature flags.
3. Export Blue definitions using `prepare_for_quorum_queue_migration,drop_empty_policies`.
4. Review the exported JSON; confirm zero messages are inside and protect any files holding secrets.
5. Import to Green; check `list_queues`/`quorum_status` to verify QQ membership/majority.
6. Create Queue Federation upstreams/policies; verify `list_all_links` shows `running`.
7. Switch Green consumers first and watch business completions; then freeze/switch producers.
8. Drain remaining backlog via Federation/Shovel and reconcile per-event IDs + retry/DLQs.
9. Run canaries; measure confirm/ACK latency, free disk, P95/P99, and log GO/NO-GO.
10. Remove temporary migration policies/upstreams by recorded name without deleting Green business queues.

**Pass criteria:** Green 4.x serves live traffic, zero data lost, legacy producer write rate at 0, migration links safely removed.

### Lab D — Testing race conditions and duplicates

1. Publish an `eventId` into Blue; bridge moves it to Green.
2. Simulate connection drop **after Green accepts** yet before Blue ACKs, lab only.
3. Observe redelivery; Green's idempotent consumer commits exactly one effect.
4. Trigger a producer retry with the same `eventId` on an `UNKNOWN` confirm outcome.
5. Inspect delivery counts, duplicate counters, and the durable completion ledger.
6. Send a poison event to observe `delivery-limit`/DLX and parking without silent drops.

**Pass criteria:** never confuse **duplicate deliveries** with **duplicate business effects**, and never regenerate `eventId`/`occurredAt` across retries.

### Lab E — Ordering and strict cutover

1. Send events with `sequenceNumber` 1 through 1,000 for **the same `orderId`**.
2. In the lab, let Green consumers run alongside source/bridge and observe ordering under load.
3. Repeat by **freezing producers**, stopping consumers, moving all source messages over one path, and verifying the barrier.
4. Start Green consumers with designed concurrency/ordering semantics and verify sequence.
5. Document to what extent **per-key** ordering holds and how state machines handle redeliveries.

**Pass criteria:** never claim unconditional global FIFO across multiple consumers, priorities, or concurrent bridges.

### Lab F — Failover and capacity

1. Build a healthy 3-member Green quorum queue; verify `quorum_status`.
2. Drive load with persistent messages + confirms; record disk IOPS/confirm P95/ACK throughput.
3. Stop one node in the **staging lab**; check majority/leader election/recovery.
4. Restore the node; watch replica catch-up, per-node disk, and event IDs.
5. Test a 10-minute backlog and measure `T_drain` under ongoing ingress.
6. Never delete data directories or force-reset nodes to "prove failover".

**Pass criteria:** meets designed RTO/RPO, recovers cleanly, loses zero confirmed events, and maintains disk headroom.

## 20. Common migration mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Upgrading Blue with live MCQs directly to 4.x | Mirroring removed in 4.x | Migrate queues/data first or use blue–green |
| Thinking editing `x-queue-type` converts a queue | `PRECONDITION_FAILED`; storage unchanged | Create new QQ / cut over data |
| Importing definitions and assuming messages migrated | Green queues empty while source retains backlog | Federation/Shovel + reconciliation |
| Leaving `ha-mode` in Green | Legacy mirroring semantics gone | Transform/scrub policies |
| Turning every classic queue into quorum | Reply/exclusive/temp queues incompatible | Classify by SLA and durability |
| Copying `x-max-priority` blindly to QQ | Different semantics or inapplicable argument | Test on Green version; map explicitly |
| Copying `reject-publish-dlx` | Overflow mode unsupported on QQ | Use `reject-publish` + NACK/parking handling |
| Running global QoS on QQ | Incompatible | Switch to per-consumer prefetch and re-test |
| Skipping delivery-limit/DLX setup | Poison messages drop/park differently from MCQ | Bounded retries and parking |
| Assuming a 5-node cluster gives every QQ 5 members | Broken disk/HA sizing | Check `quorum_status` and per-queue placement |
| Balancing leaders and assuming balanced member data | Node hotspots/full disks | Inspect member distribution |
| Enabling queue+exchange Federation concurrently | Duplicate/looped routing | Enable only designed bridge paths |
| Checking only Federation link `running` | Link may have moved zero messages | Check backlog/ACK/business IDs |
| Shovel ACKing source before dest confirms | Data loss if Green fails | Use `ack-mode=on-confirm` |
| Running old/new consumers together uncoordinated | Unclear side effects/schemas/ordering | Transition in explicit ownership phases |
| Flipping DNS without fencing old producers | Split-brain dual writers | Inspect connections; enforce write fences |
| Checking only `messages_ready=0` | Misses unacked/retry/DLQ | Track outstanding IDs across all queues |
| Equating delivery count with business success count | Redeliveries inflate fake counts | Dedupe by `eventId` after DB commit |
| Resetting `occurredAt` in Shovel/retries | Artificially hides E2E lag | Preserve original event timestamp |
| Deleting Blue immediately after cutover | Loses backlog/fallback path | Audit, soak window, sign-off |
| Rolling back app without reverse data migration | Green events absent on Blue | Roll-forward or reverse data migration |
| Insufficient Green headroom | Raft replication/WAL/catch-up trips alarms | Per-node sizing, load testing |
| Running migration scripts as admin user | Privilege and secret leak risks | Dedicated identities, TLS, secret store |

## 21. Self-evaluation questions

1. Why can mirrored classic queues in RabbitMQ 3.13 no longer remain "mirrored" when moving to RabbitMQ 4.x?
2. Why does `x-queue-type=quorum` fail to convert a classic queue already holding data into quorum?
3. What is the difference between exporting definitions and migrating message backlogs?
4. What does `rabbitmqadmin v2`'s `prepare_for_quorum_queue_migration` transformation do?
5. Why inspect `ha-mode` and `ha-sync-mode` policies before importing into Green?
6. When should a queue stay non-replicated classic rather than becoming quorum?
7. What happens if a legacy client keeps calling global QoS prefetch on a QQ?
8. How is `reject-publish-dlx` replaced in publisher handling?
9. Why is it no longer accurate to say "quorum queues have zero message priority support"?
10. When does Queue Federation pull messages from Blue, and when is Shovel more useful?
11. Why does a `running` link not prove all data transferred?
12. Why move Green consumers before producers in standard blue–green runbooks?
13. When must both producers and consumers freeze to prevent reordering?
14. Why can Shovel `on-confirm` still produce duplicates?
15. What happens when a consumer DB commits yet the broker ACK drops?
16. How do you reconcile message IDs across retry/DLQs and incomplete events?
17. In a five-node cluster, does a three-member quorum queue write five copies to disk?
18. How can one Green node hitting a disk alarm impact publishers on peer nodes?
19. When is simple rollback to Blue viable, and when is reverse data migration required?
20. Why shouldn't you delete the old queue solely because `messages_ready=0`?
21. Why can importing a hundred QQs over one connection skew member placement?
22. When Green publishers already sent v2 events and you roll back old consumers, what can happen?

## 22. Official references

- [RabbitMQ 3.13 — Migrate Mirrored Classic Queues to Quorum Queues](https://www.rabbitmq.com/docs/3.13/migrate-mcq-to-qq): official guide on MCQ policies, incompatible features, new vhosts, Queue Federation/Shovel, and in-place migration.
- [RabbitMQ — Migrating from Classic Mirrored Queues to Quorum Queues in 2025](https://www.rabbitmq.com/blog/2025/07/29/latest-benefits-of-rmq-and-migrating-to-qq-along-the-way): blue–green 3.13 → 4.x and `rabbitmqadmin v2` export/import/transform/policies.
- [RabbitMQ — Classic Queue Mirroring (3.13)](https://www.rabbitmq.com/docs/3.13/ha): legacy mechanism, deprecation, and mirror limitations.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): non-replicated classic queues on RabbitMQ 4.x and suitable use cases.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, membership, majority, version-dependent priority, delivery limits, dead lettering, and storage.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, declaration equivalence, durability/exclusive/auto-delete, and consumer behavior.
- [RabbitMQ — Queue Federation](https://www.rabbitmq.com/docs/federated-queues): source/target, upstreams/policies, how Green pulls messages from Blue.
- [RabbitMQ — Shovel](https://www.rabbitmq.com/docs/shovel): cross-cluster move/republish, dynamic shovels, ACK modes, and monitoring.
- [RabbitMQ — Shovel Dynamic Parameters](https://www.rabbitmq.com/docs/shovel-dynamic): `src-queue`, `dest-queue`, `ack-mode`, and AMQP endpoint authentication.
- [RabbitMQ — Blue-Green Deployment](https://www.rabbitmq.com/docs/blue-green-upgrade): migrating across clusters or RabbitMQ versions.
- [RabbitMQ — Feature Flags](https://www.rabbitmq.com/docs/feature-flags): stable flags, version compatibility, and upgrade prerequisites.
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/release-information/deprecated-features-list): `classic_queue_mirroring` removed in 4.0 and obsolete settings.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): vhost permissions, users, configure/write/read, least privilege.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): AMQPS, CA verification, and client certificate auth.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnects, unknown publisher outcomes, duplicates/idempotency.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): broker publish confirms and consumer delivery/ACKs as separate boundaries.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retry/parking routing and `x-death`.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): disk watermarks, publisher blocking, and operational reserves.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): node/queue metrics, scrape families, and dashboards.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `queueDeclare`, confirms/returns, manual ACK, and connection recovery.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): topology via `Declarables`/`RabbitAdmin`.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener ACK modes, prefetch, error handlers, and concurrency.

> **Takeaway:** **3.13 MCQs and 4.x QQs cannot swap types in place.** Safe migration follows: **inventory legacy policies/features → provision new quorum resources → verify majority/ACLs/TLS → move consumers → fence producers → drain backlogs via Federation/Shovel with dest confirms → reconcile every event ID and DB outcome → monitor SLOs/alarms → only then retire Blue and remove migration links**. Keep rollback/roll-forward designed upfront, because once Green accepts new messages, pointing URIs back to Blue **does not automatically move data back**.
