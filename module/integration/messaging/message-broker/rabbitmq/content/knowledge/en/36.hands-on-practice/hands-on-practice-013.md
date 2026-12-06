# Design Review for Data Safety, Security, and Operating Cost

## 1. Objective of This Hands-On Practice

A RabbitMQ-based system can work cleanly in a demo and still suffer severe production incidents: messages lost during a service restart, an order processed twice, sensitive data consumed by an unrelated application, or cluster costs spiking when queues accumulate a backlog. This hands-on practice puts you in the role of an **architecture design reviewer** before an asynchronous messaging system enters production.

After completing it, you will know how to:

1. Trace the **publisher → exchange → binding → queue → consumer** flow and define the data-durability boundaries across RabbitMQ, Java/Spring AMQP apps, and databases.
2. Spot gaps in **publisher confirms, consumer acknowledgements, idempotency, retries, dead-letter queues, quorum queues**, and incident recovery.
3. Evaluate account management, vhosts, permissions, TLS, secrets, and the RabbitMQ management plane.
4. Size broker resources from throughput, payload size, backlog depth, replica count, and headroom; connect sizing to compute, storage, network, monitoring, and staffing costs.
5. Produce a **risk register**, define required tests, score acceptance criteria, and issue an evidence-backed **GO / GO WITH CONDITIONS / NO-GO** decision.

> This is a design-review practice for module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, focusing on asynchronous integration with RabbitMQ, routing, reliability, security, and cluster operations. All service names, numbers, costs, and review findings below are **synthetic exercise assumptions**; do not treat them as live production parameters.

## 2. Scenario: Order Processing Flow

An online store has three services:

- **Order Service** (Java/Spring Boot) persists orders in PostgreSQL, then publishes an `order.created.v1` event.
- **Billing Service** consumes the event, creates an invoice, and records payment state. If an event arrives repeatedly, the system **must not create a second invoice or charge twice**.
- **Notification Service** receives the same event to send notifications. A few minutes of notification delay is acceptable, provided it never disrupts the billing flow.

Requirements stated by the product team:

| Criterion | Requirement to validate |
| --- | --- |
| Normal traffic | Average **100 events/second**, average payload **2 KiB/event**. |
| Data loss | Must not lose broker-confirmed events on a single-node failure, assuming a majority of queue replicas remain safe. |
| Duplicate processing | Billing's business side effects must be **idempotent** by `eventId`. |
| Availability | When one RabbitMQ node stops, the critical path recovers within a **2-minute** target; must be proven by testing. |
| Consumer outage | Billing may experience up to a **24-hour** consumption outage; the system must provision backlog storage and a drain plan. |
| Recovery throughput | Once Billing recovers, drain the 24-hour backlog within **1 hour** while keeping pace with incoming traffic. |
| Security | All production connections use TLS, permissions scoped per service/vhost, and no admin credentials inside app configs. |
| Cost control | Must account for the cost of replicas, backlog sizing, cross-zone transfer, and capacity headroom. |

### Initial Design Under Review

The development team proposes: a single RabbitMQ broker; Order Service writes to the DB then calls `basicPublish` directly; a `topic` exchange `ex.orders.events`; two non-durable queues; consumers using `autoAck=true`; on processing error, immediately requeue infinitely; every service shares an `admin` account; AMQP uses port `5672` without TLS. There are no backlog limits, no DLQ, no publish-confirm monitoring, and no cost forecast.

This design gets events flowing, yet **fails the requirements above**. Your task is to propose justified changes, verify them with evidence, and state the operational impact of those changes.

## 3. Proposed Architecture for Evaluation

```mermaid
flowchart LR
    subgraph O["Order Service"]
        API["REST API"] --> DB[("Orders DB")]
        DB --> OUT[("Transactional outbox")]
        OUT --> PUB["Outbox publisher + confirms"]
    end
    PUB -->|"order.created.v1"| EX["topic exchange: ex.orders.events"]
    EX -->|"binding"| QB["q.billing.orders · quorum (3 members)"]
    EX -->|"binding"| QN["q.notify.orders · queue per SLO"]
    QB --> BC["Billing consumer · manual ack"]
    BC --> ID[("Idempotency + Billing DB")]
    BC -->|"transient error, bounded retry"| R["Retry delay / backoff"]
    R --> QB
    BC -->|"retries exhausted or permanent error"| DLQ["q.billing.dlq"]
    QN --> NC["Notification consumer"]
```

The diagram shows **design intent**; it does not imply RabbitMQ configures every arrow automatically. Inspect actual queues, exchanges, bindings, DLX rules, retry policies, and consumer code before approving.

**Reliable Order → Billing flow:**

1. Order Service persists the order record and an **outbox** record in the **same database transaction**. If the transaction rolls back, no event is emitted for a non-existent order.
2. The outbox publisher polls unsent records, publishes with a stable `messageId/eventId`, `deliveryMode=2`, and `mandatory=true`, waits for **publisher confirms**, and handles `basic.return` if unroutable. Only after positive confirmation does it mark the outbox record sent.
3. The `topic` exchange routes `order.created.v1` to the Billing and Notification queues via appropriate bindings; names/routing keys are managed under versioned config.
4. The Billing consumer receives events with **manual ack**. It checks `eventId` in an idempotency table backed by a **unique** constraint and commits invoice creation plus the processed marker in the **same DB transaction**. Only after the commit succeeds does it issue `basicAck`.
5. If the consumer stops after DB commit and before `basicAck`, the broker can **redeliver**. The idempotency check prevents repeating business side effects while still ACKing the message.
6. On transient errors, the consumer routes the event into a backoff-and-bounded-retry flow; permanent errors or exhausted retries go to a DLQ for triage, repair, and controlled replay.

**Boundary to remember:** a publisher confirm verifies the broker accepted the message under the queue's durability semantics; it does **not** prove the consumer processed it. Consumer ack tells the broker a delivery was handled; it does **not** replace business transactions/idempotency. This design provides **at-least-once delivery + idempotent processing**, never promising cross-system exactly-once delivery.

## 4. Part A — Data Safety Review

### A1. Locating Data-Loss Points Along Each Hop

Fill in *Evidence required* after inspecting the actual system. Use this table as a checklist when reviewing Java/Spring AMQP code and RabbitMQ configuration:

| Hop / scenario | Risk without controls | Proposed control | Evidence required |
| --- | --- | --- | --- |
| DB commit succeeds, app crashes before publish | Order exists yet event never leaves | Transactional outbox, polling & retry job | DB tx includes order + outbox; crash test |
| Publisher sends yet gets no confirm | Unknown whether broker persisted event | Publisher confirms + track unknown state + retry same `eventId` | Confirm/return/timeout logs; outbox row |
| Exchange fails to route to queue | `basicPublish` succeeds over wire yet never reaches consumer | `mandatory=true`, `basic.return`, topology/binding checks | Bad routing-key test; observe `basic.return` |
| Leader node stops | Leader election pause, clients lose connection | 3-member quorum queue on 3 nodes, majority alive; reconnect to surviving node | `quorum_status`, outage duration, confirm after failover |
| 2/3 quorum members lost | No majority to commit new writes | Quorum health alerts; recover old nodes; runbook | Confirm cannot succeed while quorum lost |
| Consumer crashes before ack | Message will be redelivered | `autoAck=false`; ack only after business tx | Kill consumer and observe redelivery |
| Consumer crashes after commit, before ack | Business side effect could repeat | `eventId` + unique constraint + idempotent logic | Two deliveries produce only one invoice |
| Transient failure requeued immediately forever | Retry storm, CPU/network spike, blocked queue | Delayed backoff retries with limit; DLQ | Retry count, DLQ count, broker load |
| Unmanaged DLQ | Messages pile up or get deleted improperly | Owner, retention, alerts, redrive process | Runbook and batch replay drill |
| User accidentally deletes queue | Replication replicates the deletion too | IaC/definitions, RBAC, change control, replay/DR plan | Topology + event source recovery drill |

**Exercise A1:** Pick at least **six** rows from the table above. For each row, mark `PASS`, `FAIL`, or `NOT VERIFIED` against the initial design. Every `FAIL` must include one architecture change and one test proving the fix works. Never treat `NOT VERIFIED` as `PASS`.

### A2. Choosing Suitable Queue Types, Durability, and Topology

| Component | Recommendation in this scenario | Rationale / notes |
| --- | --- | --- |
| `ex.orders.events` | **Durable** topic exchange | Decouples producers from target queues; routes by versioned routing key. |
| `q.billing.orders` | **Quorum queue**, 3 members across 3 RabbitMQ nodes in independent failure domains | Needs `2/3` majority; suited for critical business state. Membership and leader must be verified. |
| `q.notify.orders` | Size per SLO and notification replayability | If dropping notifications is unacceptable, provide matching durability; do not blindly replicate every queue 3x. |
| `q.billing.retry` | Delayed retry queue/pipeline via TTL or scheduler with bounded retries | Prevents tight `requeue` loops; track clearly when retries re-enter the main queue. |
| `q.billing.dlq` | Durable queue with clear ownership and alerting | DLQs can also lose data; choose queue type and dead-letter strategy matching requirements. |
| Producers | Persistent messages, publisher confirms, `mandatory`, timeouts, idempotent retries | Monitor both `basic.return` and publisher confirms. |
| Consumers | Manual ack, bounded prefetch, business transaction, idempotency | Avoid premature ack, protect DB under heavy backlog, block duplicate business effects. |

With a **3-member quorum queue**, `2/3` allows writes to commit; `1/3` lacks majority. Distinguish **quorum queue replication** from **backups**: replicas tolerate node loss, yet do not undo buggy logic, deleted events, total failure-domain loss, or authorized queue deletion. Maintain replay capability from an outbox/event store plus separate recovery procedures for definitions, credentials, and policies.

Never bump replica counts arbitrarily. With `N` members, majority is `floor(N/2) + 1`. A 3-member group tolerates 1 failure; 5 members tolerate 2, at higher disk, network, I/O, consensus, and operational cost. Having 3 nodes in a RabbitMQ cluster **does not automatically ensure every quorum queue has 3 members**; check every queue individually.

### A3. Designing Retry/Dead-Letter Flows Without Losing or Duplicating Data

**Classify errors before retrying:**

| Error type | Examples | Appropriate handling |
| --- | --- | --- |
| Transient | DB timeout, downstream dependency returning `503`, brief network blip | Exponential backoff with jitter, capped retry count and total duration. |
| Non-recoverable | Invalid JSON schema, violated business rule, invalid ID | Route to DLQ for investigation; do not loop endlessly. |
| Uncertain outcome | Producer disconnected waiting for confirm; consumer died between commit and ack | Stable `eventId`, durable state, idempotent handling; reconcile before replay. |

An illustrative schedule: retry after **10 seconds, 1 minute, 5 minutes**, then move to the DLQ after three failures. That policy is solely for this exercise; tune it to business expiration windows, recovery rates, and available headroom. Track explicitly **where an event lives at every stage**, who ACKs the original delivery, and when. If the application republishes a retry copy itself, wait for confirm on the new copy **before ACKing the old one**; the crash window between those two steps still requires duplicate tolerance.

For dead-lettering from quorum queues, reviewers must verify the **safe dead-letter strategy** for their RabbitMQ release. The default mechanism and **at-least-once dead-lettering** do not offer identical guarantees; preventing drops during DLQ transitions requires enabling the proper features and testing behavior even when the target queue is temporarily unavailable. Never assume declaring `x-dead-letter-exchange` alone provides end-to-end at-least-once DLQ transfer.

### A4. Mandatory Acceptance Experiments

| ID | Fault/condition injected in test environment | Evidence for PASS |
| --- | --- | --- |
| D-01 | Kill publisher right after DB commit, before publish | When publisher recovers, outbox dispatches and Billing receives event. |
| D-02 | Block/drop connection while awaiting confirm | Outbox does not mark `SENT` without confirm; retry preserves ID with zero duplicate effect. |
| D-03 | Publish routing key with no binding | Observe `basic.return` or explicit unroutable handling. |
| D-04 | Stop leader of 3-member quorum queue | Queue elects new leader with 2/3 alive; publisher confirms recover after failover. |
| D-05 | Stop one more node leaving 1/3 | No new writes receive confirm ACK; old node recovery restores 2/3. |
| D-06 | Kill Billing consumer after DB transaction, before ack | Event redelivers; DB holds exactly one business effect for `eventId`. |
| D-07 | Send schema-invalid or repeatedly failing event | Bounded retries exhaust and event moves to DLQ; alerts fire and controlled redrive works. |
| D-08 | Pause Billing for 24 hours with representative rate/size test data | Does not hit unexpected disk alarms; measure backlog drain rate on recovery. |

> **Lab safety rule:** use an isolated test environment with synthetic data, never disrupting a production-shared broker. Log start/end timestamps, RabbitMQ version, queue names, `eventId`, confirm/ack results, and business row counts after every test.

## 5. Part B — Security Review

### B1. Lightweight Threat Model

Assume a service leaks its password or another application shares access to the broker. Answer: **which exchanges can an attacker publish to, which queues can they consume, which queues can they delete, what data can they read, and what can they administer?**

| Asset to protect | Threat | Architectural control | Verification evidence |
| --- | --- | --- | --- |
| Order events | Eavesdropping or tampering in transit | AMQPS/TLS between client and broker, certificate/hostname check | Valid TLS succeeds; plaintext blocked by env policy. |
| Billing data | Another service consumes Billing queue | Dedicated vhost, per-service user, minimal `read` permission | Notification user denied access to Billing queue. |
| Exchanges/events | Unauthorized account publishes fake events | Exchange-scoped `write` permission, source validation, business checks | Read-only test user fails to publish. |
| Topology | Deleting/modifying queues, exchanges, bindings | Restrict `configure`; deploy via dedicated account/IaC | Runtime app account cannot delete or recreate topology. |
| Management UI/API | Broker takeover | Isolated admin network, SSO/VPN/ACLs, RBAC, audit logs | Port scan shows no public exposure; app user denied admin APIs. |
| Credentials | Leaked via source, logs, container images | Secret manager, rotation, never log passwords; per-service accounts | Repo/config scan + key rotation drill. |
| Broker cluster | Reading/tampering internode traffic, leaked Erlang cookie | Cluster network isolation, protected cookie, internode TLS if required | Check internode ports, secret scope, firewall policy. |
| Events in DLQ | Sensitive payloads stored longer than expected | Data minimization, retention, DLQ ACLs | Inspect payloads, valid purge/expiry schedule, access audit. |

RabbitMQ enforces authorization using **users, vhosts, and regex-based `configure` / `write` / `read` permissions**. Vhosts isolate naming and permissions, though they do **not** isolate physical compute/disk or cluster-wide quotas. Never share a single admin credential across producers and consumers. Example least-privilege matrix:

| Hypothetical account | Scope | `configure` | `write` | `read` |
| --- | --- | --- | --- | --- |
| `orders-publisher` | Vhost `orders` | None | Exchange `ex.orders.events` | None |
| `billing-consumer` | Vhost `orders` | None | Permitted retry/DLX exchange **only if consumer republishes directly** | Queue `q.billing.orders` |
| `notification-consumer` | Vhost `orders` | None | None | Queue `q.notify.orders` |
| `topology-deployer` | Vhost `orders` | App-owned topology names only | As required for declare/bind | As required for declare/bind |
| `broker-operator` | Management | Per operator duties | Per operator duties | Per operator duties |

Entries in this table represent **intended logical permissions**, not verbatim CLI strings. When implementing, translate them into exact regexes matching your exchanges/queues and verify with real test accounts. Queue declaration itself also needs `configure`; if `topology-deployer` owns topology, runtime apps should not auto-create/alter queues.

### B2. Configuration and Secret Management Checklist

**TLS and network:** production uses TLS for AMQP (commonly port `5671`), verifies CA and server hostname, keeps TLS versions/ciphers updated, and considers mTLS where trust boundaries require it. TLS on AMQP **does not automatically encrypt** the management API, internode cluster links, or data at rest. Review each path separately: service clients, management interface, Erlang distribution/internode links, monitoring, and backups. Restrict AMQP/management ports to authorized networks; never expose the management UI to the public Internet.

**Identity:** provision separate users per publisher/consumer group, separate topology deployment accounts from runtime accounts, eliminate `guest`/default passwords in real environments, rotate secrets, disable unused accounts, and audit admin roles.

**Data handling:** payloads carry minimal fields (e.g., `orderId` and `eventId` rather than payment card numbers); never log full payloads or credentials; enforce message size limits, queue/DLQ retention/erasure policies, and disk encryption per data sensitivity.

**Patching & auditing:** inventory RabbitMQ/Erlang, plugin, Java client, and Spring AMQP versions; maintain a patch schedule, track CVEs, test compatibility in staging; control changes to definitions/policies and retain administrative audit logs.

### B3. Three Authorization Tests

1. Log in as `notification-consumer` and try to **consume** `q.billing.orders`: expected result is rejection by RabbitMQ due to missing `read` permission.
2. Log in as `orders-publisher` and try to **declare/delete** an exchange or queue: expected result is rejection due to missing `configure`.
3. Log in as `billing-consumer` and try to **publish** to `ex.orders.events`: expected result is rejection if `write` is scoped solely to the allowed retry exchange.

Also record **legitimate allowed actions** to confirm overly strict rules do not break business traffic. Use test accounts mirroring policy without pasting passwords into reports. In Java, permission errors typically surface as AMQP channel exceptions; recognize them explicitly instead of silently retrying forever.

## 6. Part C — Load, Backlog, and Operating Cost Estimation

### C1. Basic Capacity Model

Let:

- `R`: messages published per second.
- `S`: **average payload bytes** per message; metadata, logs, and overhead must be measured separately or covered via `H`.
- `T`: backlog accumulation duration in seconds.
- `N`: number of quorum queue members.
- `H`: headroom multiplier for indexing, Raft logs, disk compaction, bursts, retries, and estimation error.

Rough sizing for **one queue** (excluding other queues):

```text
messages_backlog    = R × T                       (messages)
logical_backlog     = R × S × T                   (bytes)
replicated_backlog  ≈ logical_backlog × N        (bytes across all N members)
capacity_target    ≈ replicated_backlog × H     (bytes across all N members)
drain_rate_needed  = messages_backlog / recovery_time + R
```

Here `replicated_backlog` is only an **order-of-magnitude estimate** for payload bytes across replicas. Quorum queues use Raft logs with extra metadata and segment cleanup behavior; **never treat this formula as an exact disk-usage measurement**. If consumers remain partially active at rate `C` msg/s during an outage, net accumulation rate is closer to `max(R − C, 0)` rather than `R`.

For this case study: `R = 100 msg/s`, `S = 2 KiB = 2,048 bytes`, `T = 24 hours = 86,400 seconds`, `N = 3`, and `H = 2`:

| Quantity | Calculation | Approximate result |
| --- | --- | --- |
| Queued messages after 24h if Billing stops completely | `100 × 86,400` | **8,640,000 messages** |
| One logical payload copy | `8,640,000 × 2,048` | **16.48 GiB** |
| Payload across 3 replicas | `16.48 × 3` | **49.44 GiB** cluster-wide |
| Illustrative 2x headroom | `49.44 × 2` | **98.88 GiB** provisioned cluster capacity (~**32.96 GiB/member** for this backlog alone) |
| Consumer throughput to drain in 1h while keeping up with new traffic | `8,640,000 / 3,600 + 100` | **2,500 messages/second** |

**Review critique:** consumer capacity needs to reach **25x normal steady-state rate** to drain a 24-hour backlog in 1 hour, all else being equal. If Billing's database tops out at 400 transactions/second, a 1-hour drain target is impossible regardless of how much disk the broker has. Validate worker concurrency, DB throughput, network bandwidth, and prefetch bounds before committing to the SLO.

For this single queue, an initial test setup might allocate **60 GiB disk/member** across 3 members to leave margin for logs/metadata/alarms. That is **not** a universal recommendation. If the same nodes host other queues, retry queues, DLQs, broker logs, or local backups, add every workload and account for disk alarm thresholds before locking storage sizes.

### C2. Network and Quorum Replication

With 3 replicas, the leader replicates entries to up to 2 followers. A rough baseline of internal replication payload assuming each event enters the queue once:

```text
replication_payload_per_day ≈ R × S × 86,400 × (N − 1)
                            = 100 × 2,048 × 86,400 × 2
                            ≈ 32.96 GiB/day
                            ≈ 989 GiB/30 days
```

This figure covers **theoretical payload replication** only, excluding protocol framing, client traffic, redeliveries, retries, DLQs, replica catch-up, and fanout to other queues. Nor does it mean **all such traffic incurs cross-zone billing**: actual bills depend on node placement, routing topology, and cloud pricing. Spreading 3 replicas across 3 availability zones improves zone resilience while increasing latency and cross-AZ data transfer fees.

### C3. Illustrative Monthly Cost Estimate

Prices below are **synthetic exercise assumptions**, not real cloud quotes and not proof that CPU/RAM/IOPS sizing is sufficient.

| Line item | Assumed unit price | Quantity / formula | Illustrative monthly total |
| --- | ---: | --- | ---: |
| RabbitMQ compute | \$120 / node / month | 3 nodes | **\$360** |
| Storage | \$0.10 / GiB / month | 3 × 60 GiB | **\$18** |
| Billable data transfer | \$0.02 / GiB | Assumed 989 GiB/month billable | **\$19.78** |
| Monitoring / logging | \$40 / month | Dashboards, metrics, logs | **\$40** |
| Backup / DR tooling | \$20 / month | Definitions, configs, drills/storage | **\$20** |
| **Example total** | | | **\$457.78 / month** |

Actual expenses can vary sharply with compute tiers, storage IOPS, retention, egress, retry amplification, replica placement, queue count, managed support, on-call staffing, and spare capacity. In particular, **having backup/DR tools does not mean quorum queues themselves are backed up**; you must prove message recovery or replay per business commitments.

### C4. Comparing Three Architectural Options

| Option | Data safety | Security | Cost / operational impact | Recommendation |
| --- | --- | --- | --- | --- |
| A. Single node, non-durable, auto-ack | Fails single-node resilience and retry durability | Initial draft uses shared admin and plaintext | Lower infra spend yet high downtime and incident cost | **NO-GO** for Billing |
| B. 3-node quorum for Billing, confirms/outbox/idempotency | Credible path to requirements once failover & replay tests pass | Per-service RBAC, TLS, secrets, auditing | Higher resources and monitoring complexity; size to tested capacity | **Preferred candidate for acceptance testing** |
| C. 5-node quorum for every queue | Tolerates one extra member failure where 5 replicas apply | No security gain if IAM/TLS are weak | Extra compute/storage/network; likely overkill for Notification | Consider only if SLO & failure model justify it |

Never approve based solely on **monthly cloud spend**. Include the business cost of lost orders, downtime, manual incident recovery, and operational staffing. Even when hard to quantify precisely, state those costs explicitly as risks and model limits.

## 7. Part D — Collecting Operational Evidence

Once granted read-only access on **staging/lab**, a reviewer can run the commands below to inspect RabbitMQ state. They are read-only and do not alter queues or the cluster. Substitute your actual vhost and queue names; never paste credentials into reports.

```bash
# Cluster nodes, running state, alarms
rabbitmqctl cluster_status
rabbitmq-diagnostics alarms

# Queue list, backlog depth, and consumer counts
rabbitmqctl list_queues -p orders name type durable messages_ready messages_unacknowledged consumers

# Exchanges / bindings to verify routing
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders source_name destination_name routing_key

# Quorum membership and leader of critical queues
rabbitmq-queues quorum_status --vhost orders q.billing.orders

# Runtime policies and permissions (only with authorized inspection permissions)
rabbitmqctl list_policies -p orders
rabbitmqctl list_permissions -p orders
```

In Docker, Kubernetes, or managed brokers, execute equivalent inspections through authorized access paths. `quorum_status` only applies when the queue is genuinely a quorum queue; command failures can stem from permissions, version differences, wrong vhost, or cluster health. Never alter configuration ad-hoc just to "make the checklist PASS".

Beyond CLI snapshots, collect time-series charts over **at least one representative load cycle**:

| Metric group | Observations | Thresholds / interpretation needed |
| --- | --- | --- |
| Producer | Publish rate, confirm ACK/NACK, confirm latency p95/p99, unroutable returns | Detects missing confirms, routing mistakes, or latency spikes. |
| Queue | `messages_ready`, `messages_unacknowledged`, total depth, message age | Growing backlog, slow consumers, events nearing SLA breach. |
| Consumer | Ack rate, consumer count, redeliveries, processing errors/latency | Measures real throughput and duplicates/retries. |
| Quorum / cluster | Leader, online members, node restarts, replication health | Loss of majority and election pauses. |
| Resources | Memory/disk alarms, CPU, RAM, disk free, IOPS, network | Guides scaling thresholds and headroom; disk alarms block publishes. |
| Security | Failed logins, permission denials, topology changes, audit trail | Detects bad credentials, unauthorized edits, misoperations. |
| Cost drivers | Compute hours, provisioned disk, cross-zone transfer, metric/log retention | Reconciles capacity formulas against real billing. |

A dashboard showing `queue_depth = 0` is **never sufficient** to declare data safe: producers may be failing, routing may be dropping messages, or consumers may be auto-acking prematurely. Always correlate publish/confirm, routing, consume/ack, and business state.

## 8. Part E — Building the Risk Register and Acceptance Decision

### E1. Scoring Method

Rate each risk on **Impact (I)** and **Likelihood (L)** from 1 to 5. Priority score `Risk = I × L` orders remediation work; it is a communication tool for review, **not a statistical probability forecast**.

| Score | Impact | Likelihood |
| --- | --- | --- |
| 1 | Minor, trivial to repair | Rare, protected by frequent checks/tests |
| 2 | Small delay, few users affected | Occasional, few triggers |
| 3 | SLA breach requiring manual recovery | Possible under load or dependency failure |
| 4 | Multiple orders lost or misprocessed | Observed in testing or historical incidents |
| 5 | Severe data loss, data breach, or duplicate charges | Recurring or trivially triggered |

Priority bands: `1–5 = low`, `6–11 = medium`, `12–19 = high`, `20–25 = critical`. Any risk directly causing **confirmed-event loss, duplicate financial charges, sensitive data exposure, or loss of majority without a runbook** is a **release blocker** even if the overall checklist score looks good.

### E2. Sample Risk Register (Synthetic Scenario)

| ID | Finding and evidence | I | L | Score | Mitigation | Owner | Exit criterion |
| --- | --- | ---: | ---: | ---: | --- | --- | --- |
| R-01 | Order Service commits DB then publishes without outbox; crashes lose events | 5 | 4 | **20** | Transactional outbox + publisher confirms | Order Team | D-01 and D-02 PASS |
| R-02 | Billing consumer uses `autoAck=true`; crash drops retries | 5 | 4 | **20** | Manual ack after tx + idempotency | Billing Team | D-06 PASS, zero double charges |
| R-03 | Single-node broker, non-durable queues | 5 | 3 | **15** | 3-node quorum, durable topology, reconnect strategy | Platform Team | D-04/D-05 PASS and RTO measured |
| R-04 | Shared admin password, plaintext AMQP | 5 | 4 | **20** | Dedicated users, RBAC, TLS, secret rotation | Security/Platform | B3 PASS, TLS and IAM evidence |
| R-05 | Infinite requeue without backoff or DLQ | 4 | 4 | **16** | Bounded retry/backoff/DLQ + alert | Billing Team | D-07 PASS |
| R-06 | No 24h backlog sizing; disk estimated from average only | 4 | 3 | **12** | Sizing, alerts, load test + drain drill | SRE/Platform | D-08 PASS, graphs & forecast saved |

**Exercise E2:** update `I` and `L` scores using **real evidence** from the environment you inspect. For instance, if verified DB idempotency already exists, `R-02` has lower residual risk, though `autoAck` and requeue policy still require review. Add at least one risk covering the **management API** and one covering **dead-lettering**.

### E3. Architecture Decision Form

Copy this template into the review record. Every finding needs a link to logs, dashboard screenshots, reviewed config, or test reports—never write merely "checked".

```text
DESIGN REVIEW — RabbitMQ / Order Events
Review date: ______________    RabbitMQ version: __________
Reviewer: _________________   Team owners: ______________
Topology: vhost / exchange / queue / membership: __________

DATA SAFETY
[ ] Transactional outbox + confirm + return paths reviewed
[ ] Queue durability / quorum membership / leader verified
[ ] Consumer manual ack + idempotency verified by crash test
[ ] Retry/backoff/DLQ/redrive and recovery evidence attached

SECURITY
[ ] Per-service identity, vhost, RBAC confirmed
[ ] TLS and network exposure checked on every relevant path
[ ] Secrets rotation, audit, management permissions reviewed
[ ] Payload / DLQ data minimization and retention reviewed

OPERATIONS & COST
[ ] 24h backlog + headroom estimate documented
[ ] Drain-time/load test proves business SLO feasible
[ ] Cluster alarms, queue metrics and actionable alerts configured
[ ] Monthly compute/storage/network/monitoring estimate reviewed
[ ] Failure and recovery runbook exercised

BLOCKING RISKS / EVIDENCE:
- ID: ______  Owner: ______  Deadline: ______  Evidence: ______
- ID: ______  Owner: ______  Deadline: ______  Evidence: ______

DECISION: [ ] GO  [ ] GO WITH CONDITIONS  [ ] NO-GO
Rationale: ____________________________________________
Residual risks accepted by: ___________________________
Re-review date: _______________________________________
```

**Decision rules:**

- **GO:** all mandatory requirements are verified via config, code, and test evidence; remaining residual risks are formally accepted by owners at acceptable levels.
- **GO WITH CONDITIONS:** no business/security blockers remain, while minor operational/measurement items have clear due dates and tracking mechanisms.
- **NO-GO:** missing evidence or controls on a blocker such as event loss after DB commit, duplicate charging, exposed admin credentials, inadequate quorum safety, or inability to meet recovery targets.

For the **initial scenario design**, the only sound decision is **NO-GO** due to multiple blockers: no outbox, non-durable queues, auto-ack, shared admin credentials, and unencrypted AMQP. Under Option B, the decision can only flip to GO once **D-01 through D-08**, the B3 authorization tests, and throughput/backlog drain tests supply proof that SLOs are achievable.

## 9. Deliverable Exercise

Role-play a 45–90 minute architecture review board. Take Section 2 as input; if you have a real staging environment, substitute measured figures for assumptions. Deliverables:

1. **Proposed diagram:** nodes, vhosts, exchanges, bindings, queue types, member counts, consumers, retry flows, and DLQs; explicitly mark transactional outbox and idempotency locations.
2. **Data safety matrix:** at least 6 failure paths from A1, plus test outcomes for D-01 through D-08 or justification for any untested item.
3. **Security matrix:** accounts/vhosts/permissions, TLS boundaries, secret lifecycle, and three unauthorized-access test outcomes.
4. **Cost worksheet:** backlog formulas, per-node disk sizing, required drain throughput, and a USD/month table with explicit assumptions.
5. **Risk register and decision:** at least 8 risks with Impact/Likelihood scores, owners, mitigations, evidence links, and formal acceptance decision.

### Suggested Scoring Rubric (100 Points)

| Category | Points | Full credit criteria |
| --- | ---: | --- |
| Data safety | **45** | Separates confirm/ack/business commit; outbox + idempotency; queue/quorum design; retry/DLQ; failover and duplicate tests. |
| Security | **25** | Threat model, accounts/vhosts/RBAC, TLS coverage, secrets, management isolation, and authorization tests. |
| Capacity and cost | **20** | Correct formulas, consistent units, backlog/replication/drain calculations, cost and headroom rationale. |
| Evidence and decision | **10** | Risk register with owners, log/metric/test links, well-justified GO/NO-GO decision. |

Point scores evaluate work quality; they **never override release blockers** in real deployments. Scoring 90/100 while missing duplicate billing risk or exposed admin privileges is still unfit for production.

## 10. Discussion and Extension Questions

1. Why does `publisher confirm = ACK` not mean `Billing` wrote an invoice? What additional signal confirms business completion?
2. If a producer hits a timeout after publish, how can it retry safely? Why must `eventId` stay constant and the consumer hold a unique constraint?
3. A 3-member quorum queue survives 1 node stopping, so why must Java/Spring AMQP clients still implement reconnection logic?
4. When critical queues use quorum while others use cheaper options, what criteria determine queue classification?
5. If sensitive data lands in a DLQ, how should retention/replay/deletion differ from normal messages?
6. If the DB handles at most 400 events/s while the target is draining a 24h backlog in 1 hour, does the bottleneck sit in the broker or in the consumer architecture?
7. Should you raise `prefetch` and consumer count indefinitely to drain faster? Analyze DB contention, memory, ordering, and redeliveries.
8. Why can quorum replication never replace backups, auditing, or event-replay plans after accidental queue deletion?
9. When cross-AZ network charges climb, can you pack all 3 nodes into one zone to save money? Explain the trade-off against fault-tolerance SLOs.
10. When should you consider a streaming/event-log system instead of expanding quorum queues for massive backlogs? Cite history replay and consumer-model needs.

## 11. Reference Documentation for Implementation Checks

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): guarantee scope, manual acknowledgements, and redelivery.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): majority, replication, leader election, delivery limits, and dead-lettering.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher/consumer failures, message durability, and recovery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, dead-letter routing, and policy configuration.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): users, vhosts, and configure/write/read permissions.
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl): AMQPS, certificates, and transport security.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): metrics, alarms, throughput, and health checks.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): configuration and operational conditions to verify.

**Expected learning outcome:** learners should not merely state "using quorum queues is safe"—they must demonstrate an event's end-to-end path from the Order transaction to the Billing outcome, per-service access boundaries, failure limits, and the resource/cost footprint the architecture demands.
