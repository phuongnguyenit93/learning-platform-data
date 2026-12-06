# Completing RabbitMQ Topology Documentation, Incident Matrix, and Operations Runbooks

## Integrated Practice Objectives

A RabbitMQ system is only truly ready for handover when another operator can answer: *where do messages travel from and to, who owns each resource, which failure must be handled first, which actions are safe, and how do we prove recovery?* A pretty exchange/queue diagram that cannot guide an on-call shift, or a runbook reading simply "restart RabbitMQ on errors", fails operational readiness.

In this **Integrated Hands-On Practice** for module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, you will complete an **as-built** operations documentation pack for an asynchronous order-processing service built with Java/Spring AMQP. It integrates all prior concepts: exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, idempotency, retries/DLX, quorum queues, performance/capacity, observability, security, clustering, and maintenance.

**The deliverable is a verifiable operational dossier**, comprising:

1. **Topology dossier:** message flow diagrams, resource inventory, vhosts/ACLs, queue types/replicas, DLX/DLQs, ownership, and sources of truth.
2. **Operational contract:** meaning of ACK/confirm, success conditions, retries, DLQs, replay, ordering, SLOs, and resource limits.
3. **Incident matrix:** symptoms → likely causes → read-only checks → mitigation → escalation/rollback gates.
4. **Runbooks:** **read-only** diagnostic commands, safe change sequence, publisher/consumer recovery, lost quorum, resource alarms, and DLQ handling.
5. **Validation pack:** staging fault-test scenarios, PASS/FAIL evidence, approvers, and handover checklist.

> **Scope:** This scenario is **intentionally synthetic** and does not depict any real organization's infrastructure. Cluster names, queues, endpoints, SLO thresholds, and on-call roles are placeholders to replace with real system values. Never run delete/purge commands, cluster resets, or force-deletions to complete exercises. Content targets RabbitMQ 4.x; verify version-specific features against official docs and live runtime configs before production rollout.

### How to Use This Lesson

You may maintain the dossier in Markdown, a wiki, or a Git repository. All templates are embedded **right inside this lesson** for learners to copy into a project docs repo—you do not need to create new project files or mutate a real broker just to study.

Blocks prefixed **SAMPLE** show illustrative data; items marked **TO FILL** must be completed using real observations from staging/production. Every real infrastructure change requires an owner, authorized access, a maintenance window, and a change ticket.

## 1. Sample System Context

### 1.1. Business Requirements

The **Order Processing** service receives `order.created` events from an API application, routes them through RabbitMQ, and processes them across a group of workers:

- Java/Spring publishers emit an event after the order-creation database transaction commits.
- A transactional outbox persists events so retries survive broker disconnects or uncertain confirms.
- A durable **topic** exchange routes only `order.created` events to a single **quorum work queue**.
- Three consumer instances share work from **one** queue; each consumer issues manual ACK after DB commit.
- Transient failures use bounded delayed retries—never infinite NACK-requeue loops.
- Unprocessable messages move to a **DLQ** with a clear owner, triage cadence, and controlled replay path.
- The RabbitMQ cluster has three nodes; quorum queues keep three members distributed across all three nodes.
- APIs and workers connect using AMQPS/TLS with least privilege; broker and application metrics are scraped continuously.
- Data remains safe when one node goes temporarily offline, though tail latency may rise during leader election/recovery.

### 1.2. Sample Input Parameters to Collect

| Attribute | **Hypothetical** value | Verify in real project |
| --- | --- | --- |
| Cluster | `rmq-orders-prod`, 3 nodes | Node names, zones, versions, Operator/VMs |
| Virtual host | `orders-prod` | Actual endpoints/vhosts |
| Producer | `orders-api`, 6 instances | Owner, build, endpoints, outbox |
| Consumer | `orders-worker`, 3 instances | Concurrency, ACK mode, DB dependencies |
| Event | `order.created`, JSON schema v2 | Contract/schema registry and versions |
| Arrival rate | Average 300 msg/s, peak 800 msg/s | p95/p99 bursts and fan-out |
| Payload size | p95 2 KiB | Actual bodies and headers |
| Quorum replicas | 3, one member/node | Live `quorum_status` |
| Consumer prefetch | 10/consumer | Per-consumer settings, latency/heap |
| Downstream | Orders DB, inventory API | Owners and timeouts |
| Max consumer outage | 20 minutes | Retention/backlog calculations |
| DLQ | `orders.created.dlq` | Triage/replay owner |
| Processing SLO | p95 event-to-commit ≤ 10 s at normal load | Approved data/SLO baseline |
| Publisher confirmation | p95 ≤ 200 ms at steady state | Benchmark with persistence/quorum |
| RTO/RPO | Approved by ops and business owners | Never infer RTO/RPO merely from 3 replicas |

**Never treat those sample numbers as RabbitMQ defaults.** They are practice inputs for verifying numbers against your own system's data and SLOs.

## 2. Dossier Structure and Update Rules

Suggested documentation layout:

```text
rabbitmq-operations/
├── 00-service-readme.md            # 60-second orientation map
├── 01-topology-as-built.md         # Data flow and live inventory
├── 02-contracts-and-slos.md        # Reliability, ordering, retry, limits
├── 03-incident-matrix.md           # Severity, symptoms, ownership
├── 04-runbooks.md                  # Triage, recovery, change, rollback
├── 05-game-days.md                 # Drills and evidence
└── evidence/                       # Secret-redacted snapshots
```

This is a **sample layout** for real projects, not an instruction to add extra module files. If your team uses a wiki page, keep the sections above as top-level headings. Every table or runbook entry must link to its **source of truth** and explain how to verify it remains current.

### 2.1. Metadata Header for Every Runbook

```yaml
# DOCUMENT TEMPLATE — replace with real metadata, not rabbitmq.conf
document_id: RMQ-ORDERS-OPS-001
title: Order Processing RabbitMQ - Topology and Runbook
environment: production
cluster: rmq-orders-prod
vhost: orders-prod
document_owner: team-orders-platform
incident_commander_group: oncall-messaging
service_owner: team-orders
data_owner: team-orders
reviewed_at: "2026-11-28"
next_review_due: "<per internal policy>"
last_verified_against_broker: "<UTC timestamp>"
rabbitmq_version: "<major.minor.patch>"
java_client_or_spring_amqp_version: "<version>"
change_ticket: "<ticket link>"
dashboard: "<internal URL>"
alert_channel: "<internal channel>"
runbook_revision: "v1.0"
```

**Never record** passwords, Erlang cookies, TLS private keys, tokens, credential-bearing URIs, or customer data inside docs; store only **references to the secret manager and authorized access paths**.

### 2.2. Criteria for an Actionable Runbook

Every operational procedure should explicitly define:

- **Trigger:** which metric, alert, log, or incident invokes the runbook?
- **Permissions and scope:** target cluster, nodes, vhost, queues, and required roles.
- **Preflight:** read-only checks and metrics that must PASS before touching state.
- **Actions:** who executes, what changes, and whether downtime or degradation occurs.
- **Stop criteria:** when to halt immediately and escalate to the incident commander.
- **Verification:** what signals confirm recovery and over what time window.
- **Rollback/recovery:** what prior state can be restored, and when rollback is not trivial.
- **Evidence:** timestamps, dashboard links, sanitized outputs, and reviewer sign-off.

A line reading "check RabbitMQ and restart" **fails** because it omits scope, blast radius, postconditions, and stop criteria.

## 3. Diagramming Topology Including Failure Paths

### 3.1. End-to-End Logical Flow

```mermaid
flowchart LR
    API["Orders API / DB transaction"] --> OUT["Transactional outbox<br/>eventId, targetExchange"]
    OUT --> PUB["Publisher Java / Spring AMQP<br/>confirms + mandatory returns"]
    PUB -->|"order.created"| EX["orders.events.x<br/>topic exchange"]
    EX -->|"binding order.created"| Q["orders.created.q<br/>quorum / 3 replicas"]
    Q --> C["Orders workers x3<br/>manual ACK + idempotency"]
    C --> DB["Orders DB / Inventory API"]
    C -->|"ACK after commit"| Q
    Q -->|"reject / delivery-limit"| DLX["orders.dead.x<br/>direct exchange"]
    DLX -->|"orders.dead"| DLQ["orders.created.dlq<br/>quorum / 3 replicas"]
    DLQ --> TRIAGE["DLQ triage + controlled replay"]
    TRIAGE -.->|"replay with approval + eventId"| OUT
```

The path from DLQ back to the outbox is a **controlled operational process**, not an automated RabbitMQ binding. Never wire a DLQ straight back to a work queue via DLX/TTL without bounded attempt tracking, as that causes infinite retry loops.

**Confirmation boundaries:**

```text
Outbox commit (DB) ── does NOT equal ── broker publisher confirm
Broker publisher confirm ── does NOT equal ── consumer ACK
Consumer ACK ── cannot replace ── business DB commit
ACK lost after business commit ── can trigger redelivery
=> eventId + idempotency / inbox table is a mandatory contract
```

### 3.2. Physical Diagram of Three RabbitMQ Nodes

```mermaid
flowchart TB
    LB["AMQPS service / LB<br/>Health-checked endpoints"] --> A["rmq-a<br/>node A / zone-a"]
    LB --> B["rmq-b<br/>node B / zone-b"]
    LB --> C["rmq-c<br/>node C / zone-c"]
    A <-->|"Erlang distribution + quorum replication"| B
    B <-->|"Replication"| C
    C <-->|"Replication"| A
    A --- DA["PVC/SSD A<br/>RabbitMQ data A"]
    B --- DB["PVC/SSD B<br/>RabbitMQ data B"]
    C --- DC["PVC/SSD C<br/>RabbitMQ data C"]
    A -.-> OBS["Prometheus / logs / alerts"]
    B -.-> OBS
    C -.-> OBS
```

When adapting this diagram for a real system, include:

- Exact RabbitMQ node names (short/long names), OS/zone, and version.
- Port map: AMQPS 5671, Management UI/API (typically 15672/15671), Prometheus (typically 15692), and internal cluster distribution/epmd ports.
- Data directory / PVC locations **per node**; never share one data directory across multiple nodes.
- Producer/consumer connection endpoints and failover mechanism (LB, DNS, or multi-host client recovery).
- On Kubernetes: `RabbitmqCluster`, StatefulSet, namespace, PVCs, PodDisruptionBudget, and Operator version.
- On VMs: systemd unit names, config file paths, firewalls, and Erlang cookie **references** in the secret manager.
- Remember **actual queue leaders/members** shift after failover; timestamp replica placement snapshots rather than hardcoding a leader permanently.

### 3.3. Never Infer Quorum Health Solely from Broker Node Count

Three cluster nodes **do not guarantee** every quorum queue has three replicas. Each queue is a distinct Raft group with its own member list. A 3-replica group needs **at least two online members** for majority. If one member is already offline, stopping another healthy node leaves the queue unable to process quorum writes or reads.

Topology docs must therefore track **per-queue `quorum_status`** and **pre-maintenance checks**, rather than showing three `Running` Pods as proof of health.

## 4. As-Built Inventory: Resources, Bindings, and Permissions

### 4.1. Resource Table to Populate from Live Broker

| Resource | Vhost | Type / flags | Routing / binding | Owner | Role / notes |
| --- | --- | --- | --- | --- | --- |
| `orders.events.x` | `orders-prod` | topic, durable | publish `order.created` | Orders API | Producer event ingress |
| `orders.created.q` | `orders-prod` | quorum, durable, 3 members | from `orders.events.x` key `order.created` | Orders Workers | Primary work queue |
| `orders.dead.x` | `orders-prod` | direct, durable | dead-letter key `orders.dead` | Orders Platform | DLX for unprocessable jobs |
| `orders.created.dlq` | `orders-prod` | quorum, durable, 3 members | from `orders.dead.x` key `orders.dead` | Orders On-call | Holds failed jobs for triage |
| `orders.publisher` | `orders-prod` | application user | write exchange; read: none | API owner | Least privilege |
| `orders.consumer` | `orders-prod` | application user | read work queue, ack | Workers owner | Cannot alter topology |
| `orders-provisioner` | `orders-prod` | provisioning identity | configure exchanges/queues/bindings | Platform | Used at deploy, never hot path |

User names above are **logical identity examples**, not real accounts. RabbitMQ permissions evaluate per-vhost regular expressions for `configure`, `write`, and `read`; always inspect **effective regexes** rather than guessing from role names.

### 4.2. Publisher / Consumer Contract Table

| Attribute | Publisher contract | Consumer contract |
| --- | --- | --- |
| Client | Java Client / Spring AMQP, TLS | Spring `@RabbitListener`, TLS |
| Message ID | Stable `eventId` across retries | Used as idempotency key |
| Delivery mode | Persistent | Never assume side effects succeeded from persistence alone |
| Serialization | UTF-8 JSON, schema v2 | Validate schema, version, and required fields |
| Exchange / key | `orders.events.x` / `order.created` | Consume `orders.created.q` |
| Confirms | Correlated publisher confirms | Independent of consumer `basicAck` |
| Unroutable | `mandatory=true` + returns | Never processes unrouted messages |
| Ack mode | N/A | `manual ACK` after DB commit |
| Prefetch | N/A | 10 per consumer (benchmark sample) |
| Error policy | Outbox backoff retries | Bounded transient retry; invalid → DLQ |
| Duplicate contract | Lost confirms may republish | At-least-once; unique `eventId` |
| Ordering | Partitioned by business key if needed | No global FIFO guarantee across multiple workers/retries |
| Schema migration | Versioned event contracts | Backward/forward compatibility across releases |
| Shutdown | Stop publishing and drain pending confirms | Stop accepting new work; finish in-flight or allow redelivery |

### 4.3. Sources of Truth and Change Precedence

| Artifact | Source of truth | Live verification |
| --- | --- | --- |
| Queues/exchanges/bindings | IaC / deployment provisioning / Spring beans (**single owner**) | `list_queues`, `list_exchanges`, `list_bindings` |
| Policies / DLX / TTL | Managed-as-code RabbitMQ policies | `list_policies`, API queue details |
| ACLs / users | RBAC / secret manager + vhost permissions | `list_permissions`, `list_users` (redacted) |
| Queue replica membership | Live cluster runtime | `rabbitmq-queues quorum_status` |
| SLOs / alerts | Monitoring-as-code | Prometheus/Grafana + alert rules |
| Java / Spring config | Build / Helm config + secrets | Effective runtime app config/logs |
| Service ownership | Service catalog / team directory | On-call schedule, handover sign-off |
| Broker version / upgrade path | Change policy & release docs | `rabbitmq-diagnostics status` |

**Live runtime can drift from Git.** If `RabbitAdmin` redeclares a queue with arguments differing from provisioned state, RabbitMQ raises `406 PRECONDITION_FAILED` and closes the channel—never "fix" that by deleting a queue holding backlog. Provision a versioned v2 resource and migrate cleanly when changing queue types.

## 5. Read-Only Commands for Gathering Topology Evidence

Before executing commands, confirm authorization for the target cluster and vhost `orders-prod`. Run commands from an admin host with RabbitMQ CLI and the matching Erlang cookie, or via `kubectl exec` in Operator/container setups per environment runbooks.

```bash
# 1. Runtime and cluster health
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics status
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# 2. Vhosts, queue types, and backlog
rabbitmqctl list_vhosts
rabbitmqctl -p orders-prod list_queues \
  name type durable state consumers messages_ready messages_unacknowledged

# 3. Inspect routing topology
rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings

# 4. Permissions, policies, and runtime parameters
rabbitmqctl -p orders-prod list_permissions
rabbitmqctl -p orders-prod list_policies
rabbitmqctl -p orders-prod list_parameters

# 5. Quorum queues — online leader and members
rabbitmq-queues quorum_status --vhost orders-prod orders.created.q
rabbitmq-queues quorum_status --vhost orders-prod orders.created.dlq

# 6. Before stopping any node: non-zero exit code = STOP
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Notes:**

- `rabbitmq-diagnostics check_if_node_is_quorum_critical` must target the **exact node about to stop**, not a random node; pass `-n rabbit@...` with the actual node name when running remotely.
- `rabbitmqctl list_connections` and `list_channels` are **node-scoped**; query every node or use the cluster-wide Management API for complete inventories.
- `list_parameters` and definitions exports can contain URIs or credentials—always **redact/scrub** before archiving evidence.
- When a node is down, some queue fields may fail to populate; **never treat missing fields as `0`**.
- CLI columns vary across RabbitMQ releases; check `rabbitmqctl help <command>` or the API and note any gaps rather than guessing.

### 5.1. Read-Only HTTP API Endpoints per Resource

```http
GET /api/overview
GET /api/nodes
GET /api/queues/orders-prod/orders.created.q
GET /api/queues/orders-prod/orders.created.dlq
GET /api/exchanges/orders-prod/orders.events.x
GET /api/exchanges/orders-prod/orders.events.x/bindings/source
GET /api/consumers/orders-prod
GET /api/definitions/orders-prod
```

Default vhost `/` must be URL-encoded as `%2F`, as must special characters in resource names. `/api/definitions` exports **topology and config only—no message bodies**; never mistake it for a backlog backup. Definitions data may also include password hashes or runtime secrets.

When the Management API is unreachable due to node/network issues, **do not conclude resources are missing**. Verify via CLI on a healthy node and logs, noting the evidence gap.

### 5.2. Topology Verification Card Template

```text
CHECK ID:           TOPO-01
Environment:        production / staging
Cluster & vhost:    ___________________________
Date/time (UTC):    ___________________________
RabbitMQ version:   ___________________________
Observed nodes:     ___________________________
Queue type:         ___________________________
Quorum members:     ___________________________
Exchange + key:     ___________________________
Queue binding:      ___________________________
DLX/DLQ health:     ___________________________
Policies / owner:   ___________________________
Evidence link:      ___________________________
Result:             PASS | FAIL | INCOMPLETE
Verified by:        ___________________________
```

## 6. Documenting Data Safety, Retries, and Responsibility Boundaries

### 6.1. Event State Machine

```mermaid
flowchart TD
    A["Business transaction + outbox commit"] --> B["PENDING: worker publish"]
    B --> C{"Confirm / mandatory return?"}
    C -->|"ACK + no return"| D["PUBLISHED / safely close outbox row"]
    C -->|"Return / NACK"| E["FAILED: fix route, retry with same eventId"]
    C -->|"Timeout / lost connection"| U["UNKNOWN: retry may duplicate"]
    E --> B
    U --> B
    D --> F["Consumer delivery (manual ACK)"]
    F --> G{"Business transaction outcome"}
    G -->|"Commit success"| H["basicAck"]
    G -->|"Transient failure"| I["Bounded retry/backoff"]
    G -->|"Invalid / exhausted"| J["Reject/dead-letter to DLQ"]
    I --> F
    J --> K["Triage / replay approval"]
```

**Never blur these boundaries:**

1. **Publisher confirm** means the broker accepted responsibility for the publish; it does not prove a consumer handled it.
2. **`mandatory/basic.return`** detects unroutable publishes when the target exchange exists; publishing to a **missing exchange** triggers `channel.close 404`, not `basic.return 312`.
3. **Consumer ACK** settles delivery at the broker. If the DB commits while ACK is lost, redelivery occurs.
4. **DB commit + unique `eventId`** protects business side effects against duplicate processing.
5. **DLX** routes failed deliveries—it **does not automatically keep messages forever** or repair poison messages.

### 6.2. Retry Policy Decision Matrix

| Error class | Examples | Consumer action | Termination condition |
| --- | --- | --- | --- |
| Transient | DB timeout, HTTP 503, rate limit | Retry **with delay/backoff** and attempt budget | Budget exhausted → DLQ |
| Invalid business payload | Bad JSON/schema, unsupported enum | Reject/dead-letter; no hot retries | Owner triage/replay once fixed |
| Valid idempotency conflict | `eventId` already committed | Skip business execution; ACK duplicate | ACK |
| Prolonged dependency outage | Downstream down for hours | Circuit breaker, pause consumer or scheduled delayed retry | Downstream recovers; rate-limited drain |
| App shutdown before ACK | Worker crashes mid-flight | Broker redelivers | Dedup + ACK after commit |
| Missing exchange | `404 NOT_FOUND` on publisher | Stop publishing to missing target; retain outbox | Provision/fix exchange then retry |
| Missing binding | `312 NO_ROUTE` (`mandatory`) | Fix routing; never treat confirm ACK as sufficient | Verify route + replay |
| Quorum unavailable | Only 1/3 members online | Apply backpressure/halt writes; restore quorum | Majority/replicas healthy |

**Documentation must specify exact retry mechanics:** TTL + DLX retry queues, schedulers, outbox retries, or plugins. Never write simply "retry 3 times" without specifying where attempt counters persist across process restarts.

### 6.3. Explicitly Document Quorum Queue and DLX Semantics

Important RabbitMQ 4.x semantics:

- **Quorum queues** use Raft majority—not classic mirrored queues (classic queue mirroring was removed in RabbitMQ 4.0).
- RabbitMQ **4.0+** enforces a default delivery limit of **20** on quorum queues unless configured otherwise.
- Starting in **RabbitMQ 4.3**, explicit `basic.nack(requeue=true)` no longer increments `delivery-count` under updated delivery-limit semantics. Infinite NACK-requeue loops will **not** automatically dead-letter after 20 attempts as in older versions.
- Quorum queues support **at-least-once dead-lettering** when enabled and prerequisites are met (e.g., `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, valid target DLX, and version/feature flags); **the default remains at-most-once**.
- Under at-least-once DLX, source queues **retain** messages awaiting destination confirmation; unreachable DLQs can build memory/disk pressure and produce duplicates on retries.
- Messages entering source queues should use persistent delivery mode with durable DLQs to survive restarts.
- Never flip policies casually (`at-least-once → at-most-once` or `reject-publish → drop-head`), as unconfirmed DLX transfers can be dropped from the source queue.

**TO FILL:** What delivery-limit does the queue currently enforce? Which DLX strategy? Which overflow policy? Who owns the DLQ? What are DLQ size caps and triage cadence? Every answer must cite live policies/runtime evidence rather than guessing defaults.

### 6.4. Ordering and Duplicate Contracts

For instance, billing cannot apply `order.paid` before `order.created`. Yet RabbitMQ **does not guarantee global FIFO across multiple consumers, retries, and requeues**. Document explicitly:

- Is ordering required **per business key** (`orderId`), or unordered?
- Could hash/partition keys and consumer counts deliver same-key events concurrently?
- Does the consumer check sequence/version numbers in the DB?
- Can retried older events arrive after newer events?
- Which DB state-machine guards block invalid out-of-order transitions?

Without an explicit ordering contract, operational docs must never claim "queues are FIFO so order is always preserved". Broker delivery order and business **commit order** are different things.

## 7. Capacity Documentation and Configured Limits

### 7.1. Calculating Backlog with Practice Numbers

Suppose ingress peaks at **800 messages/s** during a 20-minute consumer outage, feeding **one 3-replica quorum queue** with p95 payloads of **2 KiB**:

```text
Outage:            20 minutes = 1,200 seconds
Incoming:          800 msg/s
Backlog:           800 × 1,200 = 960,000 messages

Logical body bytes:
  960,000 × 2,048 = 1,966,080,000 bytes ≈ 1.83 GiB

Replication (3 members):
  ≈ 3 × 1.83 GiB = 5.49 GiB body payload across 3 replicas

Excludes headers, Raft WAL, indexes, compaction, DLQ, retries, and disk reserve.
```

**Never size total PVCs at just 5.49 GiB.** Measure actual bytes/message, add other queues, retention, replays, disk-free watermarks, and recovery headroom **per node**.

Suppose post-outage consumers commit **1,200 jobs/s** while publishers keep sending 800/s:

```text
Net drain rate:       1,200 - 800 = 400 jobs/s
Backlog clear time:   960,000 / 400 = 2,400 s = 40 minutes
```

If the DB tops out at 600 commits/s, **the backlog keeps growing** regardless of how high prefetch is set. Scale commit capacity or throttle publishers rather than raising prefetch blindly.

### 7.2. Limit Table to Populate

| Limit | Discussion template | Verification |
| --- | --- | --- |
| CPU / RAM / node | Production guideline starts around 4 cores / 4 GiB/node; benchmark load | CPU throttling, memory, schedulers |
| Memory watermark | Default relative ~0.6; containers often set absolute thresholds | `rabbitmq-diagnostics status` and cgroups |
| Disk free limit | Production must far exceed the tutorial 50 MB default | Disk free bytes vs. watermark |
| Storage performance | SSD/NVMe, fsync p95/p99, replica catch-up | Disk throughput/IOPS/latency per node |
| Open file descriptors | Size to connections, queues, and safety margin | `fd_used/fd_total`, OS `nofile` |
| Consumer prefetch | e.g., 10 per consumer, benchmarked | Unacked, throughput, memory |
| Connection / channel reuse | Pooled or long-lived; never per-message | Open/close churn rates |
| Queue depth / retention | Bounded per business policy | Policies, backlog, DLQ sizing |
| Quorum replicas | 3, verified live placement | `quorum_status` |
| DLQ governance | Owner, triage cadence, replay procedure | DLQ depth/age, incident history |
| Network | Private inter-node + AMQPS clients | RTT, retransmits, bandwidth |

Never raise watermarks merely to silence alarms. Alarms warn that headroom is nearly gone; pushing watermarks tight against cgroup/disk limits invites OOM kills or disk exhaustion.

## 8. Observability: Dashboards, Alerts, and Evidence

### 8.1. Layers to Measure

```text
[BUSINESS]
  event_created/s, event_committed/s, p95 event-to-commit,
  pending outbox age, duplicate_attempts, reconciliation_errors

[APPLICATION]
  publisher confirmations/returns/timeouts, client reconnects,
  consumer processing duration, error/retry/DLQ rates

[RABBITMQ QUEUES]
  ready, unacked, consumers, delivery/ack/redelivery rates,
  queue type, quorum leader/member health, DLQ backlog

[RABBITMQ NODES]
  mem used vs watermark, disk free vs limit, FD usage,
  CPU, network, alarms, listener/TLS errors, partitions

[INFRASTRUCTURE]
  PVC available/IOPS/fsync, pod/node status, kernel/OS,
  zone failures, alert pipeline availability
```

### 8.2. Official Metrics and Scrape Caveats

RabbitMQ `rabbitmq_prometheus` exposes `/metrics` on port `15692`; `/metrics/detailed` lets you filter metric families to avoid label cardinality explosions on multi-queue clusters. For RabbitMQ 4.x:

```text
/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics
```

Common detailed metrics:

| Metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Queued messages awaiting delivery |
| `rabbitmq_detailed_queue_messages_unacked` | Delivered messages awaiting ACK |
| `rabbitmq_detailed_queue_messages` | Total ready + unacked |
| `rabbitmq_detailed_queue_consumers` | Consumer registrations on queue |
| `rabbitmq_detailed_queue_messages_acked_total` | ACK counter |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Redelivery counter |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Manual-ACK deliveries |
| `rabbitmq_detailed_queue_messages_delivered_total` | Auto-ACK deliveries |

Exact metric names and labels depend on endpoint and version; **inspect live outputs** before building alert rules. Scrape **every node directly** rather than behind a random LB, and avoid double-counting quorum replicas via careless `sum()` queries.

### 8.3. Sample PromQL and Limitations

```promql
# Use only when detailed series are scraped with matching labels.
rabbitmq_detailed_queue_messages_ready{
  vhost="orders-prod", queue="orders.created.q"
}

rabbitmq_detailed_queue_messages_unacked{
  vhost="orders-prod", queue="orders.created.q"
}

rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="orders.created.q"
}

# Successful broker ACK rate; verify actual labels and node placement.
rate(rabbitmq_detailed_queue_messages_acked_total{
  vhost="orders-prod", queue="orders.created.q"
}[5m])
```

Measure **event age** using payload timestamps or app/consumer metrics rather than assuming every queue type/exporter exposes a built-in `oldest_message_age_seconds` gauge.

### 8.4. Sample Alert Rules — Tune After Benchmarking

| Alert | **Illustrative** condition | Priority | Verify |
| --- | --- | --- | --- |
| Queue worker absent | `consumers=0` for 5m during active schedule | P1/P2 | Not an approved maintenance pause |
| Backlog growth | Ready climbing for 10m + p95 lag breaches SLO | P1/P2 | Ack/s vs. publish/s, downstream DB |
| Unacked saturation | Unacked near `consumers × prefetch` while ACK/s drops | P2 | Hung consumer vs. slow processing |
| DLQ accumulation | DLQ spiking or poison-message burst | P1/P2 | Risk of dropped events / side effects |
| Publisher confirm loss | NACKs/timeouts rising, pending outbox age growing | P1 | Broker, network, quorum, alarms |
| Unroutable publish | `basic.return`/`NO_ROUTE > 0` outside planned tests | P1 | Bindings/routing keys, exchanges |
| Node memory/disk alarm | Alarm active on any cluster node | P1 | Publishers may block cluster-wide |
| Quorum degraded | Member offline, majority lost, or leader missing | P1/P0 by impact | Halt maintenance, restore members |
| FD near exhaustion | Per-node `fd_used/fd_total` above tested cap | P2 | Connection churn/ulimits |
| Missing metrics | Scrape failing while clients run | P2 | Blind telemetry; never assume broker down |

Severity labels P0/P1/P2/P3 are **illustrative conventions**, not replacements for your organization's incident policy. Calibrate durations to SLOs and baselines rather than copying numbers straight into Alertmanager.

### 8.5. Evidence Bundle Contents

```text
Incident ID / test ID:
Timestamp UTC:
Cluster / vhost / node:
App version / RabbitMQ version / Operator version:
Affected exchange, queue, routing key:
Before window:
  Publisher confirm rate / timeout:
  Ready / unacked / consumer count:
  DLQ depth / redelivery rate:
  Quorum leader/members:
  Memory/disk/FD alarms:
Action performed (with ticket):
After window:
  Same metrics + business p95 processing lag:
  Unique event IDs reconciled:
  Remaining unknown confirms:
Decision: PASS / FAIL / INCOMPLETE
Verified by / reviewed by:
```

Attach dashboard links, **PII/secret-scrubbed logs**, config diffs, and executed commands. Snapshots from one node alone do not prove the whole cluster is healthy.

## 9. Comprehensive Incident Matrix — Deliverable for On-Call

### 9.1. Priority Classification

| Sample severity | Operational definition | Action |
| --- | --- | --- |
| **P0** | Widespread outage, active data loss/breach risk, no clear recovery path | Incident commander, freeze risky changes, isolate, immediate escalation |
| **P1** | Primary publisher/consumer halted or severe SLO breach, fast-growing backlog | Immediate triage with both app and broker owners |
| **P2** | Degraded with headroom, one node down while quorum holds, controlled DLQ rise | Investigate and remediate per playbook |
| **P3** | Early warnings, doc drift, unused topology | Scheduled cleanup; no rushed changes |

This is a **template**, not an official RabbitMQ classification.

### 9.2. Ready-to-Use Incident Matrix

| ID | Symptom | Likely cause | Read-only check | Mitigation / recovery | What to avoid |
| --- | --- | --- | --- | --- | --- |
| INC-01 | `404 NOT_FOUND - no exchange`, channel closed | Wrong exchange/vhost; provisioning incomplete | `list_exchanges`, app effective vhost, logs | Fix exchange config/provisioning, open new channel, retry outbox | Creating a misspelled exchange just to clear 404 |
| INC-02 | `312 NO_ROUTE`/`basic.return` | Exchange exists yet missing binding or bad routing key | `list_bindings`, exchange type | Restore valid binding; replay pending events | Treating confirm ACK as proof of queue arrival |
| INC-03 | `403 ACCESS_REFUSED` | User lacks read/write/configure rights | `list_permissions`, auth logs | Fix least-privilege ACLs; check user/vhost | Granting admin creds to runtime apps |
| INC-04 | `406 PRECONDITION_FAILED` | Redeclaring queue/exchange with altered type/durable/args | `list_queues`/`list_exchanges`, IaC diff | Restore matching declaration; for type changes create v2 | Deleting queues with data to dodge 406 |
| INC-05 | Low publisher confirms, rising pending outbox | Quorum leader trouble, network/TLS, memory/disk alarm | Alarms, cluster status, confirms/timeouts | Preserve pending rows, throttle replays, fix root cause | Tight retries without backoff; treating timeouts as lost |
| INC-06 | `messages_ready` rising, `consumers=0` | Workers down, wrong queue/vhost, paused deploy | `list_consumers`, app pods/logs | Restore workers, verify DB, bounded catch-up | Purging queues to clear backlog |
| INC-07 | Ready growing despite `consumers>0` | ACK rate below arrivals; DB bottleneck | Ack/s, processing p95, DB metrics | Scale consumers/downstream wisely; cap ingress | Raising prefetch alone to mask CPU/DB limits |
| INC-08 | High unacked, low ACK/s | Hung workers, huge prefetch, DB timeouts | `list_channels`, unacked, traces | Inspect handlers, tune prefetch/scale, graceful restart | Mass force-closing channels mid-transaction |
| INC-09 | Redeliveries/duplicates rising | ACK lost after commit, worker crashes, retry loops | EventId logs, `redeliver/s`, recent deploys | Inbox unique-key dedup, bounded retries | Treating duplicates as "brand-new events" |
| INC-10 | DLQ growing, poison messages | Bad schema, prolonged downstream outage, delivery limit | DLQ depth, `x-death`/delivery counts, error logs | Triage, group failure modes, fix handler, approved replay | Infinite auto-replay, purging DLQ |
| INC-11 | Memory alarm, publishers blocked | Backlog, in-flight bloat, connection leaks, WAL pressure | `rabbitmq-diagnostics alarms`, memory breakdown | Throttle ingress, drain backlog, expand capacity cleanly | Raising watermark right up to cgroup limits |
| INC-12 | Disk alarm, high IO p99 | Backlog, retention, insufficient IOPS/space | Disk free/limit, `df -h` on volume, queue bytes | Expand volume/IOPS, cap publishers, triage DLQs | Manually deleting Raft WAL/segment/data files |
| INC-13 | One node down, queue stays up | Planned maintenance or node crash, quorum intact | `cluster_status`, `quorum_status`, node logs | Halt further maintenance, recover node, watch sync | Stopping another node before majority recovers |
| INC-14 | Quorum queue loses leader/majority | >1 replica down, network partition, disk loss | `quorum_status`, partitions, peers | P0/P1 incident; restore members/partition per runbook | `force_reset`/`forget_cluster_node` without data plan |
| INC-15 | Client `ACCESS_REFUSED` / TLS handshake failure | Expired cert, CA/SAN mismatch, bad user/vhost | TLS logs, listeners, cert expiry | Repair trust chain/config/cert rotation | Disabling TLS or hostname checks |
| INC-16 | High connection/channel churn, FD pressure | Per-message connects, broken pools/caches | `list_connections`/`list_channels` per node, FD ratio | Fix client lifecycle; adjust limits safely | Restarting the cluster to mask leaks |
| INC-17 | Consumer ACKs succeed yet business state missing | Premature ACK before DB commit, `autoAck`, broken tx boundary | App logs/DB, manual ACK config | Audit data gap, replay from source of truth | Treating empty queue as business success |
| INC-18 | Alerts silent, metrics vanished | Exporter down, scraping wrong node, label changes | `/metrics`, scrape targets, `rabbitmq-diagnostics status` | Restore telemetry; mark monitoring blind | Declaring system healthy because zero alerts fired |

This matrix is an **investigation framework**, not a rigid one-symptom-to-one-cause map. Start with evidence, bound blast radius, and inspect **broker + app + downstream** before mutating state.

## 10. Standard Runbook: Incident Triage and Investigation

### 10.1. Repeatable 7-Step Template

```mermaid
flowchart TD
    A["ALERT: confirm scope + severity"] --> B["EVIDENCE: logs, metrics, cluster/vhost"]
    B --> C{"Data loss / quorum / alarms?"}
    C -->|"Yes / suspected"| E["FREEZE risky changes; escalate; protect outbox"]
    C -->|"No"| D["ISOLATE: broker vs app vs DB, reproduce evidence"]
    E --> D
    D --> F["MITIGATE: minimal action, owner and rollback"]
    F --> G["VERIFY: confirms, ACK, backlog, DLQ, business lag"]
    G --> H{"SLOs met + zero unknown data?"}
    H -->|"No"| D
    H -->|"Yes"| I["CLOSE: evidence, RCA, follow-ups, doc update"]
```

**Step 1 — Confirm the incident.** Who reported it? Which environment? Are customer/business events impacted? Log start time, severity, on-call owner, and incident channel.

**Step 2 — Isolate scope.** Which nodes/vhosts/queues/exchanges? Whole cluster or one service? Publisher/consumer health? Active maintenance or rolling upgrade?

**Step 3 — Capture pre-change evidence.** Save cluster status, alarms, queue ready/unacked/consumers, quorum status, app logs, DB health, and pending outbox counts with explicit UTC timestamps.

**Step 4 — Protect durability first.** Never purge/delete queues. Keep unknown publisher confirms inside outbox. Never force-recover quorum before verifying replica state and data impact.

**Step 5 — Minimal mitigation.** Fix config/routing for topology errors; restore workers if apps are down; throttle producers for backlog/disk alarms; recover quorum/disks per owner runbooks.

**Step 6 — Verify and decide rollback.** Compare pre/post telemetry on the same metrics. If criteria fail within the approved window, halt or roll back per runbook—noting rollbacks aren't always trivial once messages move or DB commits happen.

**Step 7 — Close incident.** Data owner confirms business correctness and zero unreconciled unknown events; record RCA, preventive actions, and runbook updates.

### 10.2. First-Response Read-Only Commands

```bash
# Target exact node name if running CLI outside the broker host
rabbitmqctl cluster_status
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms

rabbitmqctl -p orders-prod list_queues \
  name type state consumers messages_ready messages_unacknowledged

rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_exchanges name type durable

# Critical quorum queue
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q

# Connections/channels on the queried node;
# poll every node or query Management API for cluster-wide totals.
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection consumer_count \
  messages_unacknowledged
```

If `rabbitmq-diagnostics ping` fails while Management UI still opens, check whether you are querying the **wrong node name or Erlang cookie**. Never declare the cluster dead off CLI authentication errors alone.

### 10.3. Sample Incident Timeline Log

```text
15:02 UTC  Alert queue backlog growth fired; severity P2; owner A
15:05 UTC  Confirm queue orders.created.q ready=... unacked=...
15:07 UTC  Cluster status healthy; no alarms; DB latency p99 increased
15:10 UTC  Mitigation: scaled worker after DB owner approved
15:13 UTC  Ack/s recovered; backlog slope negative
15:45 UTC  Ready & unacked back to expected baseline
15:50 UTC  Confirmed business event reconciliation; incident resolved
Follow-up: tune DB pool, alert on consumer ACK lag
```

This is a **timeline template**, not real incident metrics. Link every line to its dashboard/ticket and responsible operator.

## 11. Specialized Runbooks with Preconditions and Postconditions

### 11.1. RB-01 — Publisher Unroutable / Missing Exchange

**Trigger:** `404 NOT_FOUND - no exchange` or `basic.return 312 NO_ROUTE`; pending outbox grows.

**Preflight:** Verify effective app `vhost/exchange/routingKey`, cluster endpoint, permissions, and existing resources; record pending message IDs.

```bash
rabbitmqctl -p orders-prod list_exchanges name type durable
rabbitmqctl -p orders-prod list_bindings
rabbitmqctl -p orders-prod list_permissions
rabbitmq-diagnostics alarms
```

**Mitigation:**

1. On `404`: exchange is missing in the target vhost/cluster; check typos and deploy ordering. Remember the broker closes the offending **channel**. Fix source-of-truth config, provision exchange/bindings via approved pipeline, and open a fresh channel afterward.
2. On `312`: exchange exists without a matching route; fix bindings or routing keys. Note that confirm **ACK** may still arrive even when returned unroutable.
3. Keep outbox rows `UNKNOWN/PENDING`; never delete rows just because Java `basicPublish` returned normally.
4. Once routing tests pass, replay rate-limited batches with the exact same `eventId`.

**Verify:** zero unexpected returns, confirm p95 back to baseline, target queue receives messages, backlog and unique business IDs reconcile cleanly.

**Stop/rollback:** If policy permissions or topology versioning look ambiguous, never hack in a lookalike exchange ignoring the owner; roll back the bad deploy or pause publishing until verified.

### 11.2. RB-02 — Consumers Hung or Stopped Consuming

**Trigger:** unplanned `consumers=0`, rising `ready`, or high `unacked` with flat ACK/s.

**Preflight:** Inspect queue type/vhost, worker deployments, downstream DB/APIs, prefetch, and consumer exceptions.

```bash
rabbitmqctl -p orders-prod list_queues \
  name consumers messages_ready messages_unacknowledged
rabbitmqctl -p orders-prod list_consumers
rabbitmqctl list_channels connection consumer_count \
  messages_unacknowledged prefetch_count
```

**Mitigation:**

1. `consumers=0`: fix worker deployments, startup config, TLS/auth, wrong queue name, or upstream dependencies.
2. High `unacked`: verify whether workers are actively executing or deadlocked on DB locks; never manually ACK on behalf of workers from CLI.
3. When restarting workers, favor **graceful shutdown** so in-flight work commits/ACKs; dropped connections cause broker requeue.
4. Rely on idempotency so redeliveries produce zero duplicate side effects.
5. If downstream DB lacks capacity, throttle publishers or cap worker concurrency rather than blindly raising prefetch.

**Verify:** consumer counts recover, ACK/s increases, backlog slope turns negative, retry/DLQ rates stay bounded, and business lag meets SLO.

**Stop:** Never scale up workers against an overloaded DB without DB owner confirmation of capacity.

### 11.3. RB-03 — Memory / Disk Resource Alarms

**Trigger:** `rabbitmq-diagnostics alarms` reports memory or disk alarms; publishers experience flow control.

```bash
rabbitmq-diagnostics alarms
rabbitmq-diagnostics memory_breakdown
rabbitmq-diagnostics status
rabbitmqctl -p orders-prod list_queues \
  name type messages_ready messages_unacknowledged

# Inside the affected node/Pod matching data dir filesystem (Linux example):
df -h /var/lib/rabbitmq
df -i /var/lib/rabbitmq
```

**Mitigation:**

1. Identify **which node** raised the alarm; one node's alarm can pause publishing cluster-wide.
2. Disk: inspect the exact PVC/data dir, backlog size, WAL/retention, and fsync latency. Expand volumes/IOPS or apply controlled ingress throttling.
3. Memory: inspect connections, unacked counts, queue/WAL footprint, and cgroup hard limits. Cap ingress, drain backlog, and resize capacity against benchmarks.
4. Preserve outbox state, track uncertain confirms, and rate-limit replays.
5. After alarms clear, confirm recovered headroom and healthy message flow.

**Prohibited actions:** manually deleting Raft logs or queue segment/data files, raising memory watermarks right to cgroup limits, or purging ownerless DLQs. All risk permanent data loss.

### 11.4. RB-04 — Node Down or Quorum Majority Lost

**Trigger:** Cluster node unreachable, `quorum_status` missing members, unstable leader, or publish timeouts.

```bash
rabbitmqctl cluster_status
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.dlq

# Target the exact node about to stop—NEVER run against a random node
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

**Mitigation while 2/3 quorum members stay online:**

1. **Halt all other planned maintenance.**
2. Diagnose the lost node: Pod/VM power, DNS, Erlang distribution TCP, disk, cookie, certs, or OS exhaustion.
3. Restore the original node with its exact data directory/PVC and node name; never clone live data from another node onto it.
4. Wait for queue members/replicas to sync cleanly before draining or restarting any other node.
5. Watch confirm p95/p99 and consumer ACKs, as latency climbs briefly during leader election.

**When only 1/3 survives:** majority is lost; escalate P0/P1 immediately. Prioritize recovering the genuine missing member and data integrity per DR runbooks. Never run `force_reset`, `forget_cluster_node`, delete PVCs, or restart surviving nodes together "to force queues up" without full data-safety review for your release.

**Verify:** Majority and expected members online, leader stable, publisher confirms and consumer ACKs healthy, zero resource alarms.

### 11.5. RB-05 — DLQ Growth / Poison Messages

**Trigger:** Abnormal DLQ climb, rising redeliveries, schema failures, or exhausted retries.

**Preflight:** Check DLQ ready/unacked counts and sanitized metadata (`eventId`, `x-death`/delivery-count headers where available, schema version, producer/consumer source).

**Procedure:**

1. **Never purge**; open an incident/ticket and involve the data owner.
2. Sample a **small batch** safely in staging or read-safe tooling—avoid logging sensitive payloads or running production `basic.get` blindly.
3. Group errors: invalid schema, transient dependency failure, bad state, permission issues, or dead-letter routing gaps.
4. Fix the root cause and verify on synthetic events or in a replay sandbox.
5. With approval, replay small rate-limited batches **preserving original `eventId`s**, publisher confirms/mandatory returns, and consumer deduplication.
6. Confirm DLQ shrinks accurately as events commit and reconcile rather than bouncing back in a retry loop.

**Warning:** Replaying from DLQ and ACKing the DLQ copy before destination confirm completes risks losing messages. Even confirming destination before ACKing source can still produce duplicates if the source ACK drops. Accurately promise **at-least-once + idempotency**, never exactly-once.

### 11.6. RB-06 — TLS, Permissions, and Connectivity

**Trigger:** `ACCESS_REFUSED`, TLS handshake errors, authentication failures, or connection churn.

**Check:**

- Effective vhost, username, user tags/permissions; verify publisher vs. consumer role scoping.
- CA certificate, SAN/hostname, truststore, cert expiration, and allowed TLS versions.
- Listener ports, firewalls, DNS, LB health checks, and RabbitMQ node names.
- Java Client / Spring AMQP retry settings, heartbeats, automatic recovery/caching config.
- Per-node `list_connections`, `list_channels`, and FD usage.

**Mitigation:** Repair ACLs/secrets/certs via approved rotation procedures, test with one authorized client, and track connect/reconnect rates. Never disable TLS or hostname verification just to make errors vanish.

## 12. Change Runbook: Config, Topology, and Rolling Maintenance

### 12.1. Pre-Production Change Checklist

- [ ] Change ticket specifies owner, maintenance window, expected blast radius, and rollback plan.
- [ ] Topology diagrams and resource inventory match live cluster/vhost.
- [ ] Cluster holds healthy quorum, alarms are false, and disk/RAM/FD headroom is adequate.
- [ ] Publish/ACK/duplicate behavior and pending outbox state have been verified.
- [ ] Config/type/policy changes passed staging tests on the same queue type and replica count.
- [ ] For queue/exchange type changes, **provision v2 resources and migrate traffic** instead of redeclaring identically named resources.
- [ ] For DLX/TTL/overflow edits, evaluate active policies and potentially impacted messages.
- [ ] Publisher backpressure/freeze and graceful consumer shutdown procedures are ready.
- [ ] No active incidents or overlapping rollouts touch the cluster.
- [ ] Both business correctness verifier and broker operator are online.

### 12.2. Rolling Maintenance: Strictly One Node at a Time

**Never** stop the next node merely because two other Pods report `Ready`. Prior to each node stop:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms
rabbitmq-queues quorum_status \
  --vhost orders-prod orders.created.q

# Target the exact node to stop; inspect exit code
rabbitmq-diagnostics -n rabbit@rmq-a \
  check_if_node_is_quorum_critical
```

Runbook:

1. Run preflight on the target node; if `check_if_node_is_quorum_critical` fails, **STOP**.
2. On Kubernetes / Cluster Operator: follow the approved Operator/StatefulSet procedure, quorum-aware `preStop` hooks, PodDisruptionBudget for voluntary evictions, and proper termination grace periods (noting PDBs do **not** block involuntary failures or protect every StatefulSet update automatically).
3. On VMs / systemd: use `rabbitmq-upgrade drain` per your version's runbook so clients reconnect and queue leaders transfer cleanly before stopping.
4. Stop **one** broker node, apply OS/config maintenance, and restart the same node/data directory.
5. Wait for quorum/replica sync and client reconnects to stabilize; watch confirm/ACK rates, memory/disk, and sync status.
6. Repeat preflight before the next node. Never force-delete Pods or wipe PVCs to bypass quorum `preStop` checks.

### 12.3. Versioned Topology Migration

For example, upgrading `orders.created.q` from classic to quorum:

```text
V1 classic queue holding live backlog
      |
      +-- CREATE orders.created.q.v2 type=quorum
      +-- VERIFY queue v2 / replicas / policy / ACL
      +-- QUIESCE producers or ROUTE new events to v2 per plan
      +-- MOVE V1 backlog (Shovel on-confirm or confirming bridge)
      +-- RECONCILE event IDs, ready/unacked, and DLQ
      +-- CUTOVER v2 consumers/publishers
      +-- VERIFY SLOs and data integrity
      +-- RETIRE v1 after retention + approval
```

`x-queue-type` is immutable. Even using Shovel `on-confirm`, duplicates can still happen—never delete v1 until reconciliation finishes. Definitions exports **hold no message bodies**, so they cannot restore deleted v1 messages on rollback.

### 12.4. Rollback Is Not Always Flipping a Flag

| Change | Easy rollback? | Notes |
| --- | --- | --- |
| App routing key edit before live traffic | Possible | Check bindings and pending events |
| Adding a new binding | Usually unbindable | Any already-routed messages need duplicate/side-effect handling |
| Altering TTL/DLX policy | Config reversible | Already expired/dead-lettered messages stay dead-lettered |
| Starting a Shovel backlog migration | **Not trivial** | Source partially ACKed; events already moved to destination |
| Live quorum queue v2 processing traffic | **Not trivial** | Business DB commits occurred; needs dedup/replay reconciliation |
| Deleting queue / vhost / PVC | **Potentially impossible** | Without message backups, data is gone |
| Restarting a healthy node | Depends on quorum/replicas | Never stop next node until prior node fully catches up |

## 13. Game Days: Controlled Staging Chaos Drills with Evidence

**Rule:** Run all destructive tests in an **isolated staging lab** with rollback capability and test-data snapshots. Never inject node, disk, or certificate failures into production for practice.

### 13.1. Test Case Template for Every Drill

```yaml
# DRILL TEMPLATE — NOT A RABBITMQ CONFIG FILE
test_id: GD-01
environment: staging
owner: "<responsible engineer>"
hypothesis: "<explicit prediction>"
preconditions:
  - "Broker/cluster healthy; zero real customer data"
  - "Synthetic events with known eventIds ready"
action: "<fault injection / deployment switch>"
expected:
  - "<expected queue/routing/quorum state>"
  - "<expected application behavior>"
observations:
  - "<ready/unacked, confirms, ACK, DLQ>"
  - "<logs and dashboards>"
decision: "PASS | FAIL | INCOMPLETE"
cleanup: "<restore lab, archive evidence>"
```

### 13.2. Ten Practical Game-Day Scenarios

| Test | Staging scenario | Expected outcome / evidence | Avoid premature conclusions |
| --- | --- | --- | --- |
| GD-01 | Publish to misspelled exchange | `404 NOT_FOUND` closes channel; outbox keeps event | Java method returning cleanly `≠` publish succeeded |
| GD-02 | Exchange exists without binding (`mandatory=true`) | `basic.return 312 NO_ROUTE`; channel survives | Publisher confirm ACK `≠` message queued |
| GD-03 | Pause consumer group temporarily | Ready grows, `consumers=0`, outbox/publishers unaffected | Prior empty queue `≠` business work done |
| GD-04 | Worker commits DB then crashes before `basicAck` | Same `eventId` redelivers; DB applies effect once | `redelivered=false` never proves unseen before |
| GD-05 | Permanent poison message | Message rejected/dead-lettered; controlled DLQ rise | Growing DLQ doesn't explain root cause alone |
| GD-06 | Raise prefetch from 1 to 10 on slow workload | Peak unacked grows; dispatch fairness shifts | Higher prefetch alone doesn't multiply parallel execution |
| GD-07 | Stop **one** node in 3-member staging quorum cluster | Remaining 2 hold majority; brief confirm/reconnect blip | Pod `Ready` `≠` quorum member fully synced |
| GD-08 | Bounded resource pressure in **isolated lab** or synthetic alert | Alert routes to on-call; publisher flow control triggers | Never fill production disks "just to test alarms" |
| GD-09 | Shift routing from v1 to v2 via feature flag | Zero lost events; no unintended double routing | Seeing ready rise on v2 doesn't prove v1 drained |
| GD-10 | Export/import definitions into an **isolated** blank env | Topology recreates; message bodies are **absent** | Definitions export is not a message backup |

### 13.3. Standard Experimental Loop

1. **Baseline:** capture versions, topology, ready/unacked/DLQ depths, quorum status, p95 confirm latency, ACK/s, and business lag.
2. **Hypothesis:** write one concrete statement, e.g., "crashing worker before ACK triggers redelivery without duplicate DB commits".
3. **Inject:** change **one variable** at a time in staging.
4. **Observe:** archive time-series graphs and logs keyed by timestamp, `correlationId`/`eventId`.
5. **Restore:** recover workers/nodes/config safely and wait for queues and replicas to catch up.
6. **Reconcile:** verify unique `eventId`s, DB rows, publisher confirms, and DLQs.
7. **Judge:** mark PASS/FAIL/INCOMPLETE strictly against criteria, never just "no errors popped up".
8. **Update:** feed findings back into the incident matrix, alert thresholds, and runbooks.

### 13.4. Overall PASS / FAIL Acceptance Criteria

| Domain | PASS when | FAIL / INCOMPLETE when |
| --- | --- | --- |
| Topology | Diagrams match live inventory; owners/ACLs/queues/replicas accurate | Missing queue type, vhost, DLX, binding, or owner |
| Data integrity | Unique `eventId`s and DB effects reconcile completely | Unexplained missing events or duplicate side effects |
| Confirms / returns | Distinguishes ACK, NACK, UNKNOWN, NO_ROUTE, 404 | Treats `basicPublish` return as durable receipt |
| Consumers | Manual ACK post-commit; idempotent redelivery | Pre-commit ACK or unbounded infinite retries |
| Quorum / failover | Majority holds after single staging node stop; RTO met | Lost quorum or ad-hoc force recovery without runbook |
| DLQ | Poison events quarantined in DLQ with owner/replay gates | Purging or infinite dead-letter loops |
| Monitoring | Alerts fire; dashboards cover broker/app/business | Blind scrapes ignored while claiming "healthy" |
| Runbooks | Clear preflight, actions, STOP gates, verification, rollback | Writes only "restart" or "clear backlog" |
| Security | Secret references/ACLs/TLS sound; zero leaked secrets | Docs contain passwords/keys or tell operators to disable TLS |
| Evidence | Timestamps, versions, snapshots, and reviewer listed | Marked PASS with zero supporting evidence |

## 14. Handover Exercise: Transferring to an Unfamiliar Team

Operational documentation proves its worth when **someone outside the authoring team can run it without verbal walkthroughs**.

### 14.1. Running a 45–60 Minute Handover Session

- **10 min:** walk through message flow topology, exchanges/bindings/queues/replicas, and event contracts.
- **10 min:** run read-only inventory commands; the receiving team locates vhosts, depths, policies, and DLQs.
- **10 min:** simulate a "publisher NO_ROUTE" incident; the receiving team diagnoses root cause, chooses the runbook, and protects the outbox.
- **10 min:** walk through "worker crash after commit before ACK"; the receiving team explains redelivery/idempotency and DB verification.
- **10 min:** practice detecting a quorum-critical node and issuing **STOP maintenance**.
- **5–10 min:** log gaps, owners, and next review dates.

**Never hand over raw production passwords during onboarding.** Receiving operators authenticate via RBAC / secret managers or use an isolated lab.

### 14.2. Handover Sign-Off Sheet Template

```text
Document revision:                   ____________
Topology owner:                      ____________
Service/business owner:              ____________
Broker/on-call owner:                ____________
Data retention/DLQ owner:            ____________
Incident matrix reviewed by:         ____________
Runbooks validated in staging:       ____________
Last game day date:                  ____________
Known gaps/limitations:              ____________
RTO/RPO approvals (if any):          ____________
Next review due:                    ____________
Approved for handover?               YES / NO
Ticket / link to evidence:           ____________
```

Mark **"Approved"** only once both the **service owner** and **broker/on-call owner** agree on scope and responsibilities. If log/metric access is missing or data recovery steps remain unclear, mark handover **BLOCKED** with an assigned remediation owner.

## 15. End-of-Lesson Knowledge Check

**Q1.** A DLQ shows `consumers=0` yet holds 25 messages. Does that mean the resource is abandoned?

> **No.** DLQs often intentionally await manual inspection. Always involve the data owner and follow retention/replay policies before deleting.

**Q2.** Since publisher confirms are enabled, is `mandatory/basic.return` redundant?

> **False.** A broker can confirm an unroutable publication. `basic.return` catches `312 NO_ROUTE` when the exchange exists yet routes nowhere.

**Q3.** Our RabbitMQ cluster has three nodes, so every quorum queue automatically survives losing one node, right?

> **Insufficient information.** Check each queue's **replica set**, online members, and majority—cluster node count does not dictate individual queue membership.

**Q4.** Calling `basicNack(requeue=true)` 50 times on a RabbitMQ 4.4 quorum queue with default delivery-limit 20 guarantees automatic DLQ routing?

> **No.** Since RabbitMQ 4.3, explicit `basic.nack` requeue no longer increments `delivery-count` under updated semantics; maintain explicit retry budgets/backoff or verified alternatives.

**Q5.** Why shouldn't `dead-letter-strategy=at-least-once` simply be flipped on for every queue?

> It applies under specific quorum-queue prerequisites requiring matching overflow policies and resource headroom. Unconfirmed transfers force source queues to buffer dead-letter records, raising memory/disk pressure and risking duplicates.

**Q6.** Can exporting definitions restore a 100,000-message backlog after deleting a queue?

> **No.** Definitions capture topology and configuration, **not** message bodies. You need verified replay sources or message backups.

**Q7.** Node A checks out as quorum-critical right before a planned upgrade restart. What do you do?

> **STOP**. Restore missing replicas/majority first and re-verify on the target node. Never force-delete Pods or reset nodes to bypass safety checks.

**Q8.** After an incident, `messages_ready=0` while `messages_unacknowledged=200`. Is the backlog cleared?

> **No.** 200 deliveries remain unacknowledged. Wait for ACKs/commits or inspect worker recovery instead of checking `ready` alone.

**Q9.** Seeing a broker memory alarm on call, should your first move be raising the watermark close to the memory limit?

> **No.** Identify the affected node, memory footprint, connections, ready/unacked counts, and cgroup headroom; relieve the bottleneck via ingress caps or capacity upgrades.

**Q10.** Why must runbooks specify `STOP / rollback conditions`?

> So operators know **when to stop advancing**. Commands can succeed syntactically while silently breaking quorum, deleting messages, or multiplying duplicates.

**Q11.** Two workers consuming the same queue guarantee each event triggers at most one DB transaction?

> **Not automatically.** Each delivery normally goes to one consumer, yet redeliveries and retries still repeat processing—enforce DB idempotency on `eventId`.

**Q12.** Are neat diagrams and command tables enough to consider operational docs complete?

> **Not yet.** You also need clear owners, versions, sources of truth, test evidence, verified access paths, runnable recovery/rollback procedures, and sign-off from a separate team.

### Extended Practice — 100-Point Self-Scoring Rubric

| Criterion | Max points |
| --- | ---: |
| Complete as-built topology (exchanges/queues/bindings/replicas/vhosts) | 20 |
| Ownership, ACLs, sources of truth, message contracts | 15 |
| Explicit publisher confirms, consumer ACK, retry/DLQ, idempotency boundaries | 15 |
| Incident matrix with triage, evidence, severity, STOP gates | 20 |
| Runbooks with preflight, safe actions, verify, rollback | 15 |
| Staging game days with PASS/FAIL verdicts and reconciliation evidence | 10 |
| Handover, ownership, and review cadence | 5 |
| **Total** | **100** |

**Acceptance benchmark:** **85/100** or above with **zero** unaddressed blockers across data integrity, security, quorum, or rollback before handover. This is a **training rubric**, not an official RabbitMQ certification.

## 16. Final Checklist and Documentation Maintenance Schedule

### 16.1. Pre-Completion Checklist

- [ ] Identifies cluster, vhost, RabbitMQ version, owners, dashboards, and alert channels.
- [ ] Message-flow diagram covers publishers, exchanges, routing keys, main queues, workers, and DLX/DLQs.
- [ ] Node/zone/PVC diagram, queue types, and replica memberships verified against live runtime.
- [ ] Resource inventory lists names, types, durability, bindings, policies, users/permissions, and sources of truth.
- [ ] Publisher contract defines outbox, mandatory returns, correlated confirms, and UNKNOWN handling.
- [ ] Consumer contract defines manual ACK post-commit, prefetch, and `eventId` idempotency.
- [ ] Retries use backoff, attempt limits, and DLQ ownership—never infinite NACK-requeues.
- [ ] Quorum delivery-limit and DLX strategies match live version and effective policies.
- [ ] SLOs, resource limits/headroom, drain times, and failover capacity backed by calculations/tests.
- [ ] Dashboards track ready/unacked, consumers, ACK/redelivery/DLQ rates, confirms, and node alarms.
- [ ] Incident matrix covers 404/312/403/406, hung consumers, retry/DLQ, alarms, quorum loss, TLS, and FDs.
- [ ] Runbooks include read-only commands, preflight, approvers, and STOP/verify/rollback rules.
- [ ] Staging game days include evidence and verdicts—zero production chaos injection.
- [ ] Handover signed by on-call and service owners; zero secrets or PII in docs.
- [ ] Review cadence and accountable maintainers recorded explicitly.

### 16.2. When Must Documentation Be Updated?

| Trigger event | Required updates |
| --- | --- |
| Adding/removing queues, exchanges, or bindings | Topology diagrams, inventory, routing tables, ownership |
| Switching classic → quorum or changing replicas | Queue semantics, quorum health checks, sizing/runbooks |
| Upgrading Java / Spring AMQP / RabbitMQ versions | Tested confirm/return/ACK/recovery behaviors |
| Changing vhosts, users, TLS, or ACLs | Security matrix, connection endpoints, secret refs |
| Adjusting DLX, delivery limits, or retries | Error policy, DLQ ownership, game days, incident matrix |
| Modifying Kubernetes Operator, VMs, or node disks | Rolling upgrades, PDB/`preStop`, PVC/data dir recovery |
| Changing SLOs, retention, prefetch, or concurrency | Capacity sizing, alert thresholds, processing contracts |
| After any P0/P1 incident | RCA findings, reproducer tests, preventive fixes, version bump |
| Quarterly scheduled review (example) | Runtime drift checks, runbook ownership, cert expiries, dashboards |

**Key takeaway:** Topology docs are your **system map**, the incident matrix guides **symptom diagnosis**, and runbooks provide **verified execution paths**. Together they work only when kept faithful to live broker state, backed by owners and evidence, guarding confirms/ACKs/DB commits, respecting quorum math, and stating **exact STOP points** to prevent data loss.

## Official Reference Documentation

- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): capacity, clustering, limits, backup/security, and day-two operations.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): health stages, node/queue metrics, and broker diagnostics.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics`, `/metrics/detailed`, and queue metric families.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI/HTTP API and vhost/queue/exchange inventory.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): queue/exchange/binding details and node status.
- [RabbitMQ — Schema Definitions Export and Import](https://www.rabbitmq.com/docs/definitions): exporting topology, definition limits, and sensitive fields.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): pending/unknown publishes, manual ACK/NACK, and redeliveries.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, delivery limits, `basic.nack` changes in 4.3, and conditional at-least-once DLX.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, routing, dead-letter conditions, and policies.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer limits, `global=false`, and 4.3 differences.
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk alarms and publisher backpressure.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): network partitions and quorum member health.
- [RabbitMQ — Upgrading RabbitMQ](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, quorum-critical checks, and graceful maintenance.
- [RabbitMQ — rabbitmqctl CLI](https://www.rabbitmq.com/docs/man/rabbitmqctl.8) and [rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): configuration/status and read-only diagnostics.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `@RabbitListener`, channel management, confirmations, and error handling.
