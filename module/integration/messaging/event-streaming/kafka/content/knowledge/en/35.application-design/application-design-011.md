# Design Dossier Covering Assumptions, Guarantees, and Failure Scenarios

A Kafka system can run smoothly in testing and still fail when a broker disconnects, a consumer slows down, a schema evolves, or a dependency goes down. A design document listing only topics, producers, and consumers does not give development, operations, and incident-response teams enough clarity on how the system will behave.

A **design dossier** gathers the context, assumptions, architectural decisions, technical guarantees, limits, and failure scenarios of an event stream. It answers critical questions ahead of time: what must always hold true, what can go wrong, how the system reacts, and what evidence proves the design meets requirements.

In the Kafka module, this dossier connects business decisions directly to Kafka mechanics: topics and partitions, keys, replication, producer acknowledgements, consumer offsets, retries, transactions, schemas, KRaft, observability, and recovery. Treat it as a living document—update it whenever traffic, data contracts, topology, or service requirements change.

## 1. What Is a Design Dossier For?

A design dossier establishes a shared reference across roles:

- **Product and domain owners** confirm which events carry business meaning, what data may be shared, and what level of data loss is acceptable.
- **Developers** understand producer/consumer contracts, ordering, retries, idempotency, and schema evolution rules.
- **Platform and SRE teams** understand topology, capacity, SLOs, alerts, maintenance workflows, and recovery steps.
- **Security and compliance teams** see which topics carry sensitive data, who can read them, how long data is retained, and how deletion requests are executed.
- **Design reviewers** audit assumptions, evidence, and trade-offs before production launch.

A dossier is not a promise that failures will never happen. It states the exact scope of each guarantee, the preconditions required for it to hold, and what happens when those preconditions break.

## 2. Suggested Dossier Structure

A dossier can live as a Markdown document in the repository linking out to schemas, dashboards, and runbooks. For systems with multiple independent streams, create one dossier per stream or bounded context instead of stuffing every decision into one massive document.

| Section | What to Document |
|---|---|
| Purpose and scope | Problem statement, producers, consumers, data flow, and explicit out-of-scope items |
| Requirements and SLOs | Throughput, latency, availability, RPO, RTO, retention, and security requirements |
| Assumptions | Conditions assumed true, owner, verification method, and impact if false |
| Architecture | Topics, partitions, keys, brokers, controllers, schemas, consumer groups, and dependencies |
| Design decisions | Chosen options, alternatives considered, rationale, trade-offs, and approvers |
| Guarantees and limits | Guarantees, scope, preconditions, and explicit non-guarantees |
| Failure scenarios | Trigger, blast radius, detection, expected behavior, response, recovery, and verification |
| Operations | Dashboards, alerts, runbooks, capacity plan, backups, and ownership |
| Testing and evidence | Contract tests, integration tests, fault injection, measurements, and artifact links |
| History and status | Version, review dates, accountable owner, and open decisions |

Give each dossier a stable ID or name, version, status (`Draft`, `Review`, `Accepted`, `Deprecated`), and next review date. `Accepted` is meaningful only after accountable owners sign off on critical assumptions and risks.

## 3. Writing Verifiable Assumptions

An **assumption** is a condition the design temporarily treats as true to move decisions forward. It is neither a Kafka guarantee nor a verified fact until measured.

Common examples:

- Every order has a stable `orderId`, and all events for that order use it as the Kafka key.
- Producers may re-emit the same event when send outcomes are uncertain; `eventId` remains unchanged across retries.
- Consumer services can stay offline for several hours without exceeding topic retention.
- Consumers tolerate duplicate deliveries and enforce idempotency at their target stores.
- Peak traffic and record sizes fall within benchmarked limits, not just average traffic estimates.
- Controller voters are distributed across independent failure domains per approved topology.

Every assumption should capture an ID, statement, rationale, verification method, owner, verification deadline, and fallback if wrong.

| ID | Assumption | How to Verify | If False |
|---|---|---|---|
| A-01 | `orderId` exists and never changes over the order lifecycle | Inspect domain model and contract tests | Finalize identity rules before choosing keys |
| A-02 | Consumers lag at most 24 hours | Measure expected outages and backlog in drills | Extend retention or lower backlog recovery RTO |
| A-03 | Consumers write idempotently by `eventId` | Test redelivering the same event multiple times | Add inbox/deduplication before enabling automatic retries |
| A-04 | Peak traffic stays below benchmarked limits | Load test with realistic payloads and key distributions | Add partitions/capacity or throttle ingress |

Avoid vague assumptions like "Kafka is always fast" or "the network is stable." Translate them into measurable bounds: p95 latency, error rates, bandwidth, outage duration, record sizes, or retry counts.

### 3.1. Distinguishing Assumptions, Requirements, and Verified Facts

- **Requirement:** what the system must satisfy, e.g., RPO = 0 for acknowledged records within the agreed durability failure model.
- **Assumption:** what must hold for the design to meet requirements, e.g., at least two ISR replicas remain reachable.
- **Verified fact:** what has direct evidence, e.g., load tests sustained 18,000 records/s under a specific configuration.
- **Risk:** the likelihood and impact if an assumption fails or an unmitigated scenario occurs.

When evidence is missing, mark it `Unverified` with an owner and target date. Never turn estimates into commitments simply because they appear in an architecture doc.

## 4. Stating Service Requirements and Limits Clearly

Before picking Kafka settings, record measurable requirements:

| Attribute | Questions to Answer | Example Specification |
|---|---|---|
| Throughput | What are average, peak, and burst rates? | 5,000 records/s average, 20,000 records/s for 10 minutes |
| Record size | What are p50, p95, and maximum payload sizes? | p95 8 KB, max 256 KB |
| Latency | Time from event emission to consumer completion? | p95 under 2 seconds at baseline load |
| Availability | Which components and flows must stay up? | Producer API at 99.9% monthly |
| RPO | Maximum acceptable data loss on failure? | Zero loss of acknowledged records within agreed failure model |
| RTO | How fast must recovery complete? | Restore primary consumption flow within 30 minutes |
| Retention | How far back must consumers be able to replay? | 7 days for business topics |
| Ordering | At what scope must ordering hold? | Per `orderId`; no global ordering required |
| Privacy | Which fields are allowed and who may read them? | No tokens; customer identifiers restricted to authorized groups |

These examples show how to write specifications, not universal defaults. RPO, RTO, and SLOs must be agreed upon by domain owners, product, and operations based on business impact.

## 5. Documenting Architecture and Event Contracts

### 5.1. Diagram Data Flows and Trust Boundaries

Diagrams should depict producers, databases/outboxes (if used), topics, partitions, consumer groups, target systems, Schema Registry, retry or dead-letter topics, plus authentication and encryption boundaries.

```mermaid
flowchart LR
    A[Order Service] --> B[(Order DB + Outbox)]
    B --> C[Outbox Relay]
    C --> D[(orders.fact.v1)]
    D --> E[Billing Consumer Group]
    D --> F[Analytics Consumer Group]
    E --> G[(Billing DB)]
    E --> H[(orders.billing.dlt)]
    D -. schema .-> S[Schema Registry]
    C -. metrics .-> M[Observability]
    E -. metrics .-> M
```

Every arrow should note protocol, authentication mechanism, payload type, and behavior when the target is unavailable. A diagram of boxes and lines without data ownership is insufficient as an operational reference.

### 5.2. Defining Topic Contracts

For every topic, record at minimum:

- Topic name and accountable owner.
- Business purpose, event types, and schema subject/version.
- Key, partitioning rule, and ordering requirement.
- Partition count, replication factor, `min.insync.replicas`, and rack awareness.
- `cleanup.policy`, `retention.ms`, `retention.bytes`, and record size limits if any.
- Authorized producers/consumers, ACLs, and sensitive data classification.
- Schema compatibility policy, replay, deprecation, and migration rules.

Abbreviated contract example:

| Attribute | Illustrative Value |
|---|---|
| Topic | `orders.fact.v1` |
| Owner | Order Platform |
| Event | `OrderPaid` |
| Key | `orderId` |
| Value | `OrderPaidV1` (Avro or Protobuf per platform standard) |
| Partitions | 12 (requires benchmark and capacity review before finalizing) |
| Replication factor | 3 |
| `min.insync.replicas` | 2 |
| Producer `acks` | `all` |
| Consumer groups | `billing-projection`, `analytics-sink` |
| Retention | 7 days (validate against replay needs and disk capacity) |

Never copy these numbers into production without sizing partitions, throughput, replica placement, disk capacity, and retention for your actual workload.

### 5.3. Keys and Ordering

Kafka guarantees record order within a single partition. When all updates to an order must apply sequentially, use `orderId` as the key so they route to the same partition under the configured partitioner.

The dossier must specify:

- Whether ordering is per aggregate, per customer, per partition, or stream-wide.
- Whether producers can emit events for the same key concurrently.
- Whether consumers process sequentially or concurrently, and whether later records can finish before earlier ones.
- Behavior when partitions increase, partitioners change, or topics migrate.
- How `aggregateVersion` detects stale, duplicate, or missing versions.

Kafka does not provide global ordering across partitions. If business logic demands global ordering, document the cost and custom coordination mechanism—never infer global order simply because a topic has one consumer group.

## 6. Writing Guarantees with Scope and Preconditions

A well-written guarantee follows the formula: **what is guaranteed + in what scope + under what preconditions + what is explicitly excluded**.

| Topic | What Kafka Can Support | Preconditions and Limits to Document |
|---|---|---|
| Ordering | Record order within one partition | No global order across partitions; keys and producer emission order determine layout |
| Durability | Replication and acknowledgements reduce data loss risk | Depends on `acks`, ISR, `min.insync.replicas`, replication factor, unclean election disabled, correlated failures, and storage |
| Producer idempotence | Reduces duplicates from producer retries within supported session/protocol scope | Does not replace business `eventId` and does not deduplicate independent re-creations |
| Consumer delivery | Consumers may receive records again on retries or offset rewinds | Handlers must tolerate duplicates; offset commits and side effects must coordinate |
| Kafka transactions | Atomic writes across multiple Kafka records and offsets | Consumers need `read_committed` when appropriate; external databases/APIs are outside Kafka transactions |
| Retention | Records stay stored per policy and disk health | Not a backup; records expire or disappear via compaction/retention |
| KRaft quorum | Metadata commits via quorum | Requires voter majority; alive broker processes do not guarantee a healthy controller quorum |

### 6.1. Example Durability Guarantee Statement

A design may choose replication factor 3, `min.insync.replicas=2`, and producer `acks=all`. State the guarantee precisely:

> Provided the topic has replication factor 3, at least two replicas remain in the ISR, brokers run verified configurations, and unclean leader election is disabled, a producer using `acks=all` receives acknowledgement only after Kafka meets the ISR acknowledgement condition. If ISR drops below `min.insync.replicas`, writes fail rather than weakening data durability.

This is not a blanket promise against all data loss. Document the failure model too: how many broker losses, simultaneous rack/zone outages, storage faults, operator errors, data corruption, or full-cluster loss are tolerated. Cross-region replication, backups, and disaster recovery must be designed separately if requirements exceed a single cluster.

### 6.2. Distinguishing At-Most-Once, At-Least-Once, and Exactly-Once

- **At-most-once:** processing may be lost, but normally does not repeat; e.g., committing offsets before executing side effects drops records if the consumer crashes.
- **At-least-once:** side effects run before committing offsets; crashing between steps causes redelivery and repeated processing.
- **Exactly-once within Kafka:** Kafka transactions atomically combine writing output topics and committing input offsets so `read_committed` consumers observe committed results under supported semantics.

When consumers update an external database, Kafka transactions do not encompass the database transaction. Pair with inbox/idempotency keys, transactional outbox, CDC, or an explicit coordination protocol. Never label a system "exactly-once" merely because producer idempotence is enabled.

## 7. Defining Failure Scenarios in a Consistent Template

Document every failure scenario with:

1. **Trigger:** observable fault condition.
2. **Blast radius:** affected topics, partitions, consumer groups, services, and data.
3. **Detection:** metrics, logs, alerts, or application signals.
4. **Expected behavior:** retry, pause, failover, queue backlog, or reject requests.
5. **Response:** automated and on-call operator actions.
6. **Recovery:** returning to healthy state and draining backlogs.
7. **Data risks:** duplicates, data loss, out-of-order records, stale reads, or exposure.
8. **Verification evidence:** test cases, chaos test outputs, or runbook drills.

### 7.1. Minimum Failure Scenario Matrix

| Scenario | Signals | Design Behavior to Define |
|---|---|---|
| Producer disconnects after send before receiving ack | Timeouts, ambiguous send status | Retry with stable event identity; consumers handle duplicates safely |
| Broker or partition leader stops | Leader elections, request retries, ISR changes | Producers refresh metadata/retry; verify min ISR and recovery time |
| ISR drops below threshold | `NOT_ENOUGH_REPLICAS` or falling ISR metrics | Enforce durability policy, alert, and restore replicas |
| Consumer crashes after side effect before offset commit | Record redelivered on restart | Idempotent handlers or inbox transactions prevent duplicate side effects |
| Consumer commits offset before side effect | Offsets advance while target data is missing | Avoid this order unless loss is acceptable; define delivery semantics |
| Consumer rebalances mid-processing | Partition revocation, duplicate work, or timeouts | Bound processing time, handle revocations cleanly, commit safely |
| Poison message or unreadable schema | Repeated deserialization/validation exceptions | Classify errors, bounded retries, DLT, and fix/replay workflow |
| Downstream service slows or goes down | Rising consumer lag, timeouts | Backoff, concurrency caps, hold backlog within retention |
| Skewed partition keys | One partition shows abnormal lag/throughput | Investigate key skew, adjust key/partition strategy and capacity |
| Schema incompatibility | Older consumers fail reading new records | Enforce compatibility checks, ordered rollouts, and rollback plans |
| Full disk or offline log directory | I/O errors, ISR shrink, broker faults | Expand/clean safely; never delete segments manually; monitor replica recovery |
| KRaft controller quorum loss | No controller leader or metadata stalls | Restore voter majority; avoid arbitrary metadata formatting/deletion |
| Network partition across zones | Request timeouts, replica lag | Validate failure domains, quorum, routing, and heal behavior |
| Retention expires before consumer recovers | Offset out of range or expired data | RPO/replay plan, backups, or rebuild from source of truth |

### 7.2. Detailed Example: Consumer Database Write Followed by Crash

Suppose a consumer reads `OrderPaid`, inserts into `billing_entry`, and then commits its offset. Crashing after the database commit but before the offset commit causes Kafka to redeliver the record upon restart or rebalance.

If the handler executes an unchecked `INSERT`, two accounting entries are created. An idempotent design uses an inbox table:

```sql
CREATE TABLE processed_event (
    event_id VARCHAR(64) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Inside the same database transaction:

1. Attempt to insert `eventId` into `processed_event`.
2. If the key already exists, treat the event as handled and skip side effects.
3. If the insert succeeds, update `billing_entry`.
4. Commit the database transaction; only then let the listener finish so the framework commits the offset per configuration.

Illustrative logic:

```java
@Transactional
public void apply(OrderPaid event) {
    if (!processedEventRepository.insertIfAbsent(event.eventId())) {
        return;
    }

    billingRepository.createEntry(event.orderId(), event.total());
}
```

Implement `insertIfAbsent` using a primary/unique key conflict-handling statement native to your database—never a separate `SELECT` then `INSERT` without concurrency protection. The transaction must cover both the marker and business mutation, and Spring Kafka's commit mode must align with listener transaction boundaries.

## 8. Specifying Retries, Backoff, and Dead-Letter Handling

Not every error should retry indefinitely. Classify at least:

- **Transient errors:** network timeouts, leader elections, overloaded dependencies. Retry with backoff, jitter, and attempt or time bounds.
- **Data errors:** invalid schemas, missing required fields, bad values. Retrying identical payloads will not succeed; route to data repair or DLT.
- **Configuration/permission errors:** authentication, authorization, wrong serializers, or missing ACLs. Infinite retries create noise and hide root causes; alert for configuration fixes.
- **Unprocessable business errors:** missing references or invalid state transitions. Domain owners must confirm whether to retry, wait for compensating events, or reject.

The dossier should document:

- Retry count, backoff intervals, jitter, and total retry window.
- Whether retries block the partition or allow later records to proceed ahead of failing ones.
- Whether retries happen in-memory or via retry topics, and how per-key ordering is preserved.
- Which metadata the DLT captures: original payload, exception, timestamp, topic/partition/offset, and correlation ID.
- Who reads the DLT, triages failures, fixes data, and approves replays.
- Whether replays reuse original `eventId`s or generate new events, aligned with business semantics.

Routing records to a DLT does not solve the failure. Maintain dashboards tracking DLT depth and oldest record age, alert on growth, and keep runbooks ready. Never leak credentials or sensitive data into exception strings or headers accidentally.

## 9. Capacity Planning and Recovery

The dossier must link throughput to partitions, networking, disk, and retention. A baseline storage estimate starts from:

\[
\text{RawBytes} = \text{records/s} \times \text{avgBytes} \times \text{retentionSeconds}
\]

\[
\text{StoredBytes} \approx \text{RawBytes} \times \text{replicationFactor}
\]

This is a rough baseline. Factor in index overhead, segments, filesystems, compaction, traffic spikes, replication/recovery catch-up, operational headroom, and compression effects. Never size storage strictly from average payloads while ignoring peaks and consumer downtime.

For partitions, specify:

- Target per-partition throughput and supporting benchmarks.
- Maximum active consumer parallelism per group (typically bounded by partition count under standard assignment).
- Broker CPU, disk IOPS, network, and controller limits.
- Impact of partition expansion on key mapping and ordering.
- Replica recovery and consumer catch-up rates after outages.

Retention must exceed the longest supported outage/recovery window plus backlog drain time. If consumers stay down past retention, committed offsets can fall out of log range; the dossier must explain how to rebuild from authoritative sources or backups.

## 10. Security and Data Governance

Document trust boundaries and controls at every layer:

- Encrypt broker-client and broker-broker connections with proper TLS settings.
- Enforce organization-approved authentication; never hardcode secrets in source code, payloads, or logs.
- Apply least-privilege ACLs/RBAC for produce, consume, describe, and topic management.
- Enforce authentication/authorization and schema-registration permissions on Schema Registry.
- Encrypt disks/backups as required and restrict access to log directories and backup archives.
- Classify personal data, trade secrets, and payment data; publish only strictly required fields.
- Align retention, compaction, backups, and DLTs with retention limits and deletion obligations.
- Maintain credential rotation, permission revocation, and anomaly investigation procedures.

Kafka retention and tombstones do not automatically purge copies from downstream consumer databases, caches, backups, or analytical warehouses. The dossier should trace where data flows after leaving Kafka and how deletion requests execute in each store.

## 11. Observability and Runbooks

Designs must explain how operators detect trouble. Monitor at minimum:

| Category | Metrics or Signals |
|---|---|
| Producer | Send rate, error rate, retry rate, request latency, record size |
| Broker | Request latency, bytes in/out, request handler idle, network processor idle, disk usage |
| Replication | Under-replicated partitions, offline partitions, ISR shrink/expand, replica lag |
| Consumer | Per-group/partition lag, consumed rate, processing latency, commit rate, rebalance count |
| KRaft | Controller leader, quorum voters, metadata high watermark, replication lag, election events |
| DLT/retry | Record count, oldest record age, retry attempts, error categories |
| Application | Business success rate, end-to-end completion time, deduplicated count |

Tie alerts to impact and action. Rising consumer lag during a brief producer burst is not always an incident; alert on lag growth rate, oldest unread record age, remaining retention margin, and processing SLOs.

Every runbook needs an owner, entry criteria, inspection commands, mitigation steps, stop criteria, recovery criteria, and escalation paths. Commands altering data or metadata must note scope and risk. Link dashboards, log queries, and drill scenarios directly from the dossier.

## 12. Testing Assumptions and Failure Scenarios

A dossier is credible only when critical decisions are tested. Build a verification matrix:

| Test Type | Examples | Evidence to Retain |
|---|---|---|
| Contract test | Producers serialize valid schemas; consumers read compatible schemas | Schema version, test results, and sample events |
| Integration test | Produce/consume, keys and partitions, offset commits | Test reports and environment configs |
| Idempotency test | Redeliver identical `eventId` repeatedly | Proof only one database side effect occurred |
| Failure injection | Stop broker, sever network, or crash consumer between DB commit and offset commit | Observed recovery time, duplicates, or losses |
| Load test | Peak throughput, key skew, p95 record sizes | Throughput, p95/p99 latency, CPU, disk, and network |
| Recovery drill | Replay backlog, recover replicas, process DLT | Executed runbook, measured RTO, and findings |
| Security test | ACLs, TLS, DLT and schema permissions | Authorization test logs and audit checks |

Run tests on environments whose topology and configuration resemble production closely enough. Where full failure domains cannot be reproduced, record unverified gaps and residual risk explicitly.

## 13. Copy-Ready Compact Dossier Template

The template below provides a starting point for an `OrderPaid` stream. Replace placeholders with measured, approved values.

```markdown
# Design Dossier: OrderPaid

## Ownership
- Domain owner: Order Platform
- Technical owner: <team>
- Status: Draft
- Reviewed at: <date>

## Goal and scope
- Goal: publish payment facts for billing and analytics.
- In scope: producer, Kafka topic, consumers, retry and DLT.
- Out of scope: payment gateway internals.

## Requirements
- Throughput: <average / peak>
- End-to-end latency: <p95 / p99>
- Retention: <duration>
- RPO / RTO: <approved values>
- Ordering: per orderId

## Assumptions
- A-01: orderId is stable; evidence: <contract test>.
- A-02: consumers tolerate duplicate delivery; evidence: <test>.
- A-03: outage recovery completes before retention expires; evidence: <exercise>.

## Topic contract
- Topic: orders.fact.v1
- Key: orderId
- Schema: OrderPaidV1
- Partitions: <measured value>
- Replication factor / min ISR: <approved values>
- Retention and cleanup policy: <approved values>
- Owners and ACL: <groups>

## Guarantees and limits
- Ordering: within a partition only.
- Producer durability: <acks, ISR and failure assumptions>.
- Consumer semantics: at-least-once plus idempotent database writes.
- External side effects: <inbox/outbox/compensation design>.

## Failure scenarios
- Producer timeout after send: retry with stable eventId.
- Consumer crash before offset commit: duplicate is deduplicated by inbox.
- Poison event: bounded retry, DLT, owner and replay procedure.
- Broker/controller failure: <runbook and RTO>.

## Observability and operations
- Dashboard: <link>
- Alerts: <links>
- Runbook: <link>
- On-call owner: <team>

## Evidence and decisions
- Contract tests: <link>
- Load/fault tests: <link>
- Open risks: <items, owners, due dates>
```

Never let template placeholders become implicit production defaults. Before marking a dossier `Accepted`, confirm every critical value or log it as a tracked risk with an owner and due date.

## 14. Architecture Decision Record (ADR) Example

Dossiers typically include major decisions written as Architecture Decision Records (ADRs), capturing context, choice, alternatives considered, consequences, and status.

**ADR-004: Use `orderId` as the Key for `orders.fact.v1`**

- **Context:** Billing needs to apply updates for a single order in business sequence.
- **Decision:** Producers set `orderId` as the Kafka key; consumers additionally verify `aggregateVersion`.
- **Alternatives considered:** Random keying by `eventId`, or using a single partition for the whole topic.
- **Rationale:** Keying by aggregate keeps an order's events on one partition; a single partition caps scalability.
- **Consequences:** Ordering holds only within a partition; skewed keys can create hot partitions; adding partitions later shifts key mappings and requires a migration plan.
- **Verification:** Test identical `orderId`s routing to the same partition under the active partitioner; benchmark key distribution under realistic traffic.
- **Status:** Accepted after the business owner confirmed per-order ordering requirements.

Do not write ADRs for minor implementation details. Reserve them for decisions carrying meaningful trade-offs, cross-team impact, or high reversal cost.

## 15. Reviewing and Maintaining the Dossier

Review the dossier whenever any of the following occur:

- Changes to schemas, event semantics, keys, or topic contracts.
- Partition expansion or changes to replication factor, retention, or cleanup policy.
- Changes to producer acknowledgements, transactions, retries, or consumer offset strategies.
- Onboarding new consumers, changing target stores, or updating data access controls.
- Kafka upgrades, static/dynamic KRaft quorum shifts, or topology changes.
- Changes to SLOs, throughput, RPO/RTO, retention requirements, or data classification.
- Incidents or drills showing an assumption or runbook no longer holds.

Log each review with date, participants, updated decisions, fresh evidence, and residual risks. When retiring a stream, mark the dossier `Deprecated`, point to the replacement topic/schema, and document the sunset plan for old producers and consumers.

A thorough design dossier turns implicit team assumptions into verifiable engineering decisions. When assumptions have owners, guarantees state their preconditions, failure scenarios have tested recovery paths, and claims have evidence, a Kafka system becomes far easier to evolve and operate under both steady load and outages.
