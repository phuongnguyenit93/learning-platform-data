# Defining Consistency Requirements and Staleness Tolerance

A distributed system may store the same data across a primary database, read replicas, caches, search indexes, and downstream services. After a transaction is successfully written, these copies are not necessarily updated simultaneously. A user who just updated their shipping address may see the new address on the account screen while the order page still shows the old one. A support agent might look up payment status from a read replica before the update event has synchronized. These situations are not necessarily bugs if the delay stays within limits accepted by the business; they become incidents when stale data causes users or systems to make wrong decisions.

**Data consistency** describes the guarantees a system provides regarding the ordering, visibility, and values of read/write operations across multiple clients, replicas, or services. **Data staleness** is the gap between the state observed by a reader and the latest confirmed state at the authoritative source. **Staleness tolerance** is the limit the business allows a flow to operate with outdated data, evaluated by time, version count, or the impact of stale data.

In the DevOps Reliability Operations module, consistency requirements must be defined per business flow, not solely by database choice. Development teams, SREs, and business owners need to know which data must update immediately, which data can lag, how threshold breaches are detected, and how reconciliation works after recovery. This is a critical input for setting SLIs/SLOs, designing architecture, and conducting Operational Readiness Reviews (ORR).

## 1. Start from Business Rules and What Must Always Hold True

Before choosing strong consistency or eventual consistency, identify the business outcomes that must be protected. A system can tolerate catalog data lagging by a few minutes, but cannot allow two orders to reserve the same last remaining seat.

A **business invariant** is a business condition that must always hold true, regardless of distributed execution, retries, or asynchronous processing. Examples:

- A transaction ID must not record a successful payment twice.
- Total reserved quantity must not exceed sellable quantity per inventory rules.
- An order must not transition to paid status without a valid confirmation.
- A user must not read data belonging to another tenant.
- A balance must not drop below the permitted limit if prohibited by business rules.
- A durably accepted event must not silently vanish.

Invariants can apply at multiple levels: a single record, an aggregate, a database transaction, a single service, or a workflow spanning multiple services. Explicitly define the boundary where each invariant is enforced. If inventory checks and order creation live in two independent services, a local transaction in the order database does not automatically enforce an invariant across both systems.

### Distinguishing Data from Decisions Based on Data

The same data field can be used for decisions carrying different risk levels. For example, inventory quantity may be displayed on a catalog page for user reference, while confirming a hold requires checking authoritative state and performing a controlled reservation operation.

| Data / function | Tolerates staleness? | Rationale |
|---|---|---|
| Product thumbnails and descriptions | Usually yes | Short-term stale versions rarely affect transactions |
| Search product listings | Bounded | Search index can update asynchronously, but needs an age limit |
| Displayed price | Conditional | Can display recent price, but must re-verify before finalizing transaction |
| Displayed stock quantity | Conditional | Informational only; must not be treated as a reservation confirmation |
| Payment status | Very limited | Stale data can cause duplicate transactions or incorrect notifications |
| Access rights and revocation status | Very limited | Stale data can permit unauthorized access |
| Balances or credit limits | Per invariant | Stale reads can lead to overspending or wrong overwrites |
| Analytical reports | Usually yes | Can lag within published update windows |

Do not assign a single staleness level across an entire database or service. Requirements must be tied to specific data fields, operations, and the business decisions using that data.

## 2. Distinguishing Consistency Models

Consistency models describe how read and write operations observe state in a distributed system. Each model involves trade-offs across latency, availability, throughput, complexity, and fault tolerance.

### Strong Consistency and Linearizability

Strong consistency is often used as a general term for guarantees where reads see write results under a strict consistency contract. A more precise concept is **linearizability**: each operation appears to occur atomically at an instant between its start and completion, respecting real-time ordering across non-overlapping operations.

If client A writes a new balance and receives a success acknowledgment, another client reading afterward must see the new value under a linearizable contract. This guarantee is useful for data requiring immediate decisions, but typically requires coordination across replicas and can increase latency or reduce availability during network partitions.

### Transaction Serializability

**Serializability** is a property of concurrent transactions: their outcome is equivalent to some serial execution order. It protects transaction correctness, but does not automatically mean every read on every replica sees the latest commit in real time.

**Strict serializability** combines serializability with real-time ordering. When specifying requirements, state clearly which property is needed: correctness across concurrent transactions, real-time ordering of operations, or reading the latest committed state immediately after commit.

### Eventual Consistency

Under **eventual consistency**, if no new updates occur and data propagation continues working, replicas will eventually converge to the same state. This model allows replicas to serve reads while updates propagate asynchronously, but does not guarantee a fixed convergence time without additional bounds.

Eventual consistency fits data that can tolerate delay, such as search indexes, feeds, statistics, or analytical copies. It requires conflict handling, replication lag monitoring, and reconciliation if data can be updated from multiple places.

### Bounded Staleness

**Bounded staleness** adds a measurable limit to outdated data. The system may allow reading data stale by at most a specified time interval or number of versions, per a defined contract.

For example, a catalog page may allow data up to 60 seconds stale. If a replica exceeds the threshold, the system can fail over reads to the primary, display stale data with a warning, or reject operations requiring fresh data. The handling depends on the function and business impact.

### Causal Consistency

**Causal consistency** guarantees that causally related operations are observed in the same order. If operation B depends on the result of A, a client should not see B without seeing A under the committed model. Causally unrelated operations may be observed in different orders.

This model is useful for collaboration flows, comments, profile updates, or dependent event streams when global synchronization for every operation is unnecessary.

### Session Guarantees

Some systems provide guarantees scoped to a user session:

- **Read-your-writes:** after a user writes successfully, subsequent reads in their session see at least that write.
- **Monotonic reads:** a session does not regress to an older version after having seen a newer version.
- **Monotonic writes:** writes within the same session are applied in their committed order.
- **Writes-follow-reads:** a write following a read preserves causal dependency on the version read.

Session guarantees improve user experience when reading from replicas or caches, though they do not mean all users see the same state instantaneously. Understand whether the platform natively supports these guarantees or whether the application must maintain session tokens, versions, or routing to the appropriate source.

### Model Comparison

| Model | Primary guarantee | Trade-offs / limitations | Common use cases |
|---|---|---|---|
| Linearizable / strong | Reads after commit in real-time order see latest result | Can increase latency and require replica coordination | Balances, permissions, reservations, critical transaction states |
| Serializable | Concurrent transactions match some serial order | Does not guarantee reading latest state on all replicas | Multi-record updates with invariants |
| Eventual | Replicas converge when updates stop and propagation succeeds | Can serve stale reads; unbounded unless extended | Feeds, search indexes, analytics |
| Bounded staleness | Stale data stays within a defined time or version bound | Requires lag measurement and threshold-breach handling | Catalogs, operational dashboards, reference data |
| Causal | Causally linked operations are observed in order | Does not necessarily enforce a global total order | Collaboration, linked event streams |
| Session guarantees | Certain guarantees within a single client session | Not necessarily consistent across different sessions | User profiles, post-update UI views |

Exact model names and guarantee details vary across databases and platforms. Never infer semantics solely from a vendor calling a mode strong, session, or eventual. Read the product contract and test with real operations.

## 3. Defining Staleness Tolerance

Staleness tolerance must be defined based on the consequences of using outdated data, not merely the technical capabilities of a cache or replica.

For each data type, answer:

1. Where is the data created or updated?
2. Which system is the source of truth?
3. Who or what systems read the data?
4. What decisions are made from that data?
5. What is the maximum age of data that can still be used safely?
6. Can stale data be detected via timestamp or version?
7. When thresholds are exceeded, what fallback behavior does the system switch to?
8. Who approves the limits and who is accountable when limits are breached?

### Time-Based Staleness

A policy can specify a maximum data age:

| Data type | Illustrative limit | Behavior when limit is exceeded |
|---|---:|---|
| Catalog content | 5 minutes | Background refresh or display stale data with label |
| Search index | 2 minutes | Show latest available results; re-verify before critical operations |
| Analytics dashboard | 15 minutes | Display last updated timestamp |
| Order status | 5 seconds or per contract | Read from authoritative source or show updating status |
| Informational inventory | 10 seconds | Do not use to confirm reservations |
| Payment status | Per transaction flow; do not rely on stale data to record payment | Query provider or reconcile indeterminate state |
| Access permissions | Per revocation policy and risk | Check authoritative source or deny when unable to verify |

These numbers are illustrative only. Actual limits must be agreed upon by the business owner, service owner, and operations team. A 5-second value is not automatically safe for every order; a 5-minute value is not automatically too long for every catalog.

### Version-Based Staleness

Time is not the only measurement. A system may require read replicas not to lag more than 3 versions behind the primary. This is useful when write rates fluctuate sharply and age in seconds does not accurately reflect lag.

Options include:

- Commit sequence or log sequence number (LSN).
- Aggregate version number.
- Message stream event offset.
- Timestamp of the latest update.
- Data pipeline watermark.

Define how versions are compared, how clock skew is handled, and what timestamps signify. Timestamps from different machines can suffer clock drift; sequences or versions issued by the authoritative source are generally better for determining order.

### Business-Impact-Based Staleness

Some stale data has no adverse consequence if used purely for display; other data stale by only a few hundred milliseconds can lead to wrong decisions. Policies must therefore describe both technical thresholds and usage conditions.

For example, inventory quantities may be displayed approximately, but holding stock must execute an atomic reservation or re-check at the authoritative source. Screen latency and transaction correctness are separate requirements.

## 4. Classifying Data by Consistency Requirements

A service profile should categorize data by criticality and operation type. You can start with the following groups:

### Reference and Content Data

Catalogs, descriptions, images, taxonomies, or content data can usually tolerate staleness if timestamps or refresh mechanisms exist. Pay special attention to fields influencing transaction decisions such as pricing, sellability, legal terms, or safety warnings.

### Transactional Data

Orders, payments, reservations, ledgers, and balances typically require strong invariants. Write operations need idempotency, transaction boundaries, version checks, and handling for indeterminate outcomes. Replicas or caches may serve informational reads, but should not be the sole basis for write decisions.

### Permissions and Security Data

Identity, access rights, token revocation status, memberships, and policies require tight staleness bounds. Stale permission data can permit access after privileges have been revoked. Define maximum propagation time, permission caching rules, revocation mechanisms, and behavior when verification is unavailable.

### Analytics and Reporting Data

Dashboards, aggregates, search indexes, and warehouses are usually updated asynchronously. They can tolerate delay per freshness SLAs, but should display when the data was last updated and alert when pipelines breach thresholds. Financial or compliance reports may require stricter controls, reconciliation, and period-close procedures than standard dashboards.

### Reference Data Matrix

| Category | Invariant / requirement | Potentially suitable model | Staleness to manage |
|---|---|---|---|
| Catalog | Content and displayed price must have source and update timestamp | Bounded staleness | TTL by field type |
| Search index | Search results must eventually resolve to valid records | Eventual or bounded | Index lag and reindex duration |
| Inventory | No overselling per reservation rules | Strong transaction at reservation boundary | Display reads may be stale; reservation commits must be authoritative |
| Payment | No duplicate recording or wrong state | Local strong transaction + integrated reconciliation | Unknown states must not be guessed |
| User profile | Users see their own changes | Read-your-writes / bounded | Session guarantee or version |
| Authorization | Privilege revocation takes effect within policy limits | Strong or very tightly bounded | Revoke propagation |
| Analytics | Report results may lag but must be transparent | Eventual / bounded | Freshness SLO |
| Audit log | Events must be complete, ordered, and traceable | Durable append / ordered stream | Delivery lag and retention |

A reference table does not replace detailed analysis. For each group, document authoritative source, owner, consumers, behavior when stale, and recovery method.

## 5. Understanding Replication Lag, Freshness, and Staleness

These concepts are related but distinct.

- **Replication lag** measures how far a replica trails the primary, typically in time or unapplied log position.
- **Data freshness** describes how up to date data is relative to the time or version required by the business.
- **Staleness** is how much older the read data is compared to the authoritative or required state.
- **Propagation delay** is the time it takes for a change to reach relevant consumers or copies from its origin.

A replica with low replication lag can still return stale data if the primary changed immediately after the last sync. An analytics pipeline with 10 minutes of lag may still satisfy hourly reporting needs. Choose metrics aligned with the business question.

### Measuring Lag by Time

You can measure the gap between source commit time and consumer apply time:

\[
\text{Propagation lag} = t_{\text{applied}} - t_{\text{committed}}
\]

This measurement requires synchronized clocks and consistent timestamp definitions. With significant clock skew, subtracting timestamps across machines can produce negative or misleading values. Where possible, use log positions, event offsets, or sequence numbers to measure lag.

### Measuring Freshness with Watermarks

For event-processing pipelines, a watermark indicates the point up to which the system has completely processed data according to defined rules. For instance, a dashboard may indicate data is updated up to 10:15 while current time is 10:20, telling users the report lags by roughly 5 minutes.

A watermark does not guarantee every event before that mark is correct or that no late events exist. Define late-arriving data handling, corrections, and when data is considered finalized.

### Do Not Use Averages to Hide Tail Lag

If 99% of events are applied within 2 seconds but 1% take 20 minutes, averages hide the impact on the delayed segment. Track p50, p95, p99, contextual max, and the count of items breaching thresholds. For critical data, alert per tenant, partition, or event type if lag is unevenly distributed.

## 6. Designing Consistency Boundaries in Architecture

Not every component must use the same consistency model. An architecture can use strong transactions at the transactional boundary, event-driven eventual consistency for downstream updates, and bounded-staleness caches for reads.

### Source of Truth

Each critical dataset needs an identified authoritative source. Examples:

- The transactional database is the primary source of order status.
- The payment provider is the authoritative confirmation source for external transaction status, while the internal database stores records and reconciliation history.
- Inventory service owns reservations and available quantities per business rules.
- Identity provider or authorization service manages identities and permissions.

Do not treat multiple systems as the primary source for the same attribute without arbitration rules. If multiple systems can write the same data, define ownership, versioning, conflict policy, and synchronization methods.

### Transaction Boundary

Database transactions typically guarantee atomicity only within a single transaction and a single data system. When a flow spans multiple services, never assume an ACID transaction automatically covers everything.

Common patterns:

- **Transactional outbox:** write business state and outgoing events in the same local transaction; a worker publishes events afterward.
- **Inbox / idempotent consumer:** record processed event IDs to avoid duplicate side effects upon broker redelivery.
- **Saga:** split long workflows into local transactions with compensating steps when a step fails.
- **Reconciliation:** compare states across systems when outcomes are indeterminate or discrepancies arise.
- **Version check / optimistic concurrency:** update only when the current version matches the version read.

These patterns help manage consistency across distributed boundaries, though they do not create a global distributed transaction. Define intermediate states, timeouts, retries, compensations, and procedures for non-compensable failures.

### Read-Your-Writes

If a user updates their profile and navigates to another page, reading from a replica that has not received the write can make the UI display old data. Solutions include:

- Reading from the primary for a short window after a write.
- Using a session token or version to wait until a replica catches up to at least the written version.
- Returning the updated data directly from the write result for the current session.
- Controlled post-commit cache invalidation or cache updates.

Each option trades off load, latency, and complexity. Do not assume cache invalidation is instantaneous across multiple nodes or asynchronous consumers.

### Monotonic Reads

A client may be routed across multiple replicas. If the first read hits version 12 and the next read hits a lagging replica at version 10, the user sees state move backward. Session affinity, version tokens, or routing based on replica catch-up progress can preserve monotonic reads.

Consider failovers or topology changes, as session guarantees may break if clients switch regions or lose session metadata.

## 7. Handling Conflicts and Concurrent Updates

When multiple writers update the same data simultaneously, the system needs rules to determine the outcome. No single conflict-resolution strategy fits all data types.

### Last-Write-Wins

Last-write-wins selects the update deemed latest by timestamp or version. It is simple, but can silently drop valid updates if clocks skew or independent operations should not overwrite each other.

Do not use last-write-wins for balances, payments, or data requiring preservation of every change unless backed by a ledger or additional invariants.

### Versioning and Optimistic Concurrency

Each record carries a version. A client reads version N and can write only if the current version is still N. If another client has already updated it, the operation is rejected or requires reloading and merging.

Logic pattern:

~~~text
read record and version N
compute intended change
update record only if current version is still N
if update count is zero:
    reload current state
    resolve conflict or ask caller to retry
~~~

This mechanism prevents lost updates within boundaries supporting conditional updates. Applications still need to define business conflict resolution and avoid blind retries.

### Business-Aware Merging

Some data can be merged rather than picking one version over another. For instance, two users adding different items to a list can be merged. However, two concurrent edits changing a shipping address or reservation quantity may require explicit business rules.

Conflict resolution must evaluate:

- Are the changes independent?
- Can they be summed, merged, or must one value win?
- Is there priority order by source or user?
- Can an applied change be reversed?
- Should the user be notified or asked for confirmation?

### CRDTs and Mergeable Data

Conflict-free Replicated Data Types (CRDTs) are data structures designed to be updated across multiple replicas and converge mathematically as updates are exchanged. They suit specific data types such as counters, sets, or collaborative state. CRDTs are not a universal solution for all transactions; designs must pick the right structure and understand merge semantics.

For example, a distributed counter can merge increments without losing updates. However, an invariant such as "do not sell more tickets than remain" usually requires reservations or coordination to prevent multiple replicas from confirming beyond the limit.

## 8. Data Reconciliation and Divergence Recovery

Eventual consistency requires organizations to detect and resolve cases where data fails to converge on time or systems hold conflicting states.

**Reconciliation** is the process of comparing data or state across sources to detect and resolve discrepancies. It may run on a schedule, be event-triggered, or run after an incident.

### What to Reconcile

- Counts of created versus processed records or events.
- Total transaction amounts between internal systems and providers.
- Order, payment, refund, and reservation states.
- Missing, duplicate, or out-of-order event IDs.
- Versions or watermarks between sources and consumers.
- Dead-lettered data or items exceeding processing deadlines.
- Committed changes not yet emitted downstream.

### Designing Safe Reconciliation

A reconciliation process requires:

1. Choosing the authoritative source for each attribute.
2. Defining stable matching keys such as transaction ID or event ID.
3. Selecting data windows and handling late-arriving records.
4. Classifying discrepancies: missing, duplicate, wrong status, wrong amount, or wrong order.
5. Automating fixes only for unambiguous rules with idempotent operations.
6. Routing ambiguous cases to authorized personnel.
7. Auditing all changes executed.
8. Verifying post-fix state and saving results.

Do not automatically overwrite one system with another without identifying the primary source. For example, when a payment provider and internal database disagree, query the transaction by reference ID and apply the approved reconciliation procedure.

### Ensuring Events Are Not Lost

Transactional outbox writes state and events in the same transaction. If the application commits an order but fails to publish the message due to broker failure, a worker reads the outbox and publishes later. Consumers need idempotency or an inbox to handle at-least-once delivery without duplicate side effects.

Do not claim a system is end-to-end exactly-once merely because a broker advertises an exactly-once feature within a narrow scope. Define guarantee boundaries across producer, broker, consumer, database, and external side effects. Many production systems rely on at-least-once delivery combined with idempotent processing.

## 9. Setting SLIs/SLOs for Data Consistency and Freshness

If stale data affects users or workflows, freshness and consistency must be measured as part of service quality.

Potential SLIs include:

- **Replication lag:** time or version count a replica trails the primary.
- **Event propagation lag:** time from commit until consumer application.
- **Data freshness:** age of the newest data in served results.
- **Queue age:** age of the oldest unprocessed event or percentile age.
- **Read-your-writes success:** percentage of sessions reading back their written version.
- **Reconciliation mismatch rate:** percentage of records or transactions with discrepancies.
- **Duplicate processing rate:** percentage of events or side effects processed redundantly beyond expectations.
- **Stale-read rate:** percentage of reads exceeding the committed freshness threshold.

### Freshness SLO Examples

An operational dashboard might set an SLO: 99% of displayed data is updated within 5 minutes. A profile sync flow might require 99.9% of changes visible within 10 seconds. These numbers are examples only; owners must determine targets based on the decisions the data supports.

A freshness SLO must clarify:

- Does the clock start at commit time, event creation, or source emission?
- Does the clock stop when the consumer receives, processes, or makes the data readable?
- Which data is included in the measurement set?
- How are dropped or dead-lettered events counted?
- How are late-arriving events and corrections handled?
- Does it distinguish fresh-but-wrong data from stale-but-valid data?

A pipeline can have low propagation lag and still deliver incorrect data due to transformation bugs. Freshness does not replace data quality and correctness checks.

### Threshold and Trend Alerting

Alert before staleness breaches business limits. Examples:

- p95 replication lag approaches the freshness SLO.
- Oldest event age increases steadily.
- Consumer lag grows while producer rate stays flat.
- Reconciliation mismatch rate exceeds baseline.
- Read-your-writes failures spike after routing changes.
- Dead-letter event counts rise.
- Watermark fails to advance over a defined interval.

Alerts must specify an owner, severity, and runbook. A "high replication lag" alert should pinpoint which replica, partition, tenant, or business flow is impacted and which actions to pause or reroute.

## 10. Process for Defining Consistency Requirements

Follow these steps:

1. **Select business flow.** Identify users, outcomes to protect, and data-driven decisions.
2. **Catalog data.** Record attributes, source of truth, writers, readers, consumers, and sensitivity.
3. **Define invariants.** Describe what must never be wrong, lost, duplicated, or reordered.
4. **Choose consistency models.** Decide where linearizable, transactional serializability, causal, session guarantees, bounded staleness, or eventual consistency are needed.
5. **Set staleness budget.** Define limits in time, versions, or watermarks with business justification.
6. **Design threshold-breach behavior.** Choose primary reads, waiting for replicas, showing updating status, rejecting operations, or degraded modes.
7. **Design conflict handling and recovery.** Define versioning, idempotency, outbox/inbox, sagas, and reconciliation.
8. **Define SLIs/SLOs and alerts.** Measure lag, freshness, stale reads, mismatches, and queue age.
9. **Test and collect evidence.** Simulate lag, partitions, duplicates, out-of-order events, and recovery.
10. **Include in service profile and ORR.** Document owners, residual risks, runbooks, and acceptance decisions.

~~~mermaid
flowchart TD
    A["Identify business flow"] --> B["Catalog data and source of truth"]
    B --> C["Document business invariants"]
    C --> D["Select consistency model"]
    D --> E["Set staleness budget"]
    E --> F["Design threshold-breach behavior"]
    F --> G["Design conflict resolution and reconciliation"]
    G --> H["Define SLIs/SLOs and alerts"]
    H --> I["Test lag, failures, and recovery"]
    I --> J["Record evidence in ORR"]
~~~

### Sample Data Consistency Profile

~~~yaml
data_contract:
  name: order-status
  owner: commerce-orders
  source_of_truth: order-database
  readers:
    - customer-order-api
    - support-dashboard
    - analytics-pipeline

  invariants:
    - "An order_id has only one valid state transition per version"
    - "Do not mark paid without payment confirmation"

  consistency:
    write_model: transactional
    customer_read: read-your-writes
    support_read: bounded-staleness
    analytics_read: eventual

  staleness:
    customer_read_max_age_seconds: 2
    support_dashboard_max_age_seconds: 30
    analytics_max_age_seconds: 900

  on_staleness_breach:
    customer_read: "read-authoritative-source-or-return-updating"
    support_dashboard: "show-last-updated-and-alert"
    analytics: "mark-data-delayed-and-alert-owner"

  recovery:
    idempotency_key: order_event_id
    reconciliation: enabled
    runbook: "link-to-approved-runbook"
~~~

This sample only illustrates how to describe a data contract, not a standard schema or production config. Staleness values, read models, and threshold-breach behaviors must be confirmed with the business owner and verified in a realistic environment.

## 11. Testing Consistency and Staleness Tolerance

Testing must verify normal behavior, latency, network faults, concurrency, and recovery.

| Scenario | What to verify |
|---|---|
| Read immediately after write | Does the client see the new record per the read-your-writes contract? |
| Rising replica lag | Does the system measure lag, alert, and execute threshold-breach behavior? |
| Network partition | Does the system preserve invariants and exhibit expected consistency limits? |
| Concurrent updates | Are lost updates prevented or conflicts resolved per rules? |
| Duplicate events | Is the consumer idempotent and free of duplicate side effects? |
| Out-of-order events | Does the system detect stale versions or preserve necessary ordering? |
| Consumer outage | Do outboxes/queues durably retain events and alert on backlog? |
| Stale cache | Is stale data prevented from misuse in critical operations? |
| Failover | After switching replicas or regions, are session guarantees and versions preserved? |
| Reconciliation | Are discrepancies detected, corrected at the right source, and audited? |
| Recovery burst | When consumers recover, is the backlog drained without overload or duplicates? |

### Invariant-Based Testing

Each invariant requires one or more tests proving it cannot be broken under selected scenarios. For example, for a no-oversell invariant:

- Multiple clients concurrently order the last remaining item.
- A request times out after the reservation has committed.
- A consumer receives the same event multiple times.
- A read replica lags while users continue submitting new writes.
- A region becomes unavailable while reservations are in progress.

Pass criteria go beyond API error or success codes. Verify final state, reservation counts, ledger entries, events, and reconciliation behavior.

### Testing the Staleness Budget

Create an update with a known version or timestamp, then measure how long it takes other readers to observe it. Tests should cover normal load, peak load, slow consumers, and network interruptions. Record p50/p95/p99, breach counts, and recovery times.

If the system only measures lag at the broker while users read through caches and search indexes, measure all the way to the endpoint users actually observe. Total propagation paths can be longer than individual components.

## 12. Comprehensive Example: Orders, Payments, and Support Dashboard

An e-commerce platform has these components:

- Order service owns order status.
- Payment service stores internal payment processing state and integrates with the provider.
- Inventory service manages reservations.
- Event broker propagates updates to support dashboards and analytics.
- Read replicas and caches serve read queries.

### Identifying Invariants

- Orders are marked paid only with valid payment confirmation.
- A payment reference does not create multiple payment records.
- Reservations do not exceed allowed hold quantities.
- Committed status update events must be emitted or replayable.
- Dashboards must not present stale status as final if updates are pending.

### Choosing Consistency Levels by Flow

| Flow | Requirement | Model / technique |
|---|---|---|
| Record payment | No duplicate recording and accurate status | Local transaction, idempotency, and provider reconciliation |
| Reserve inventory | No overselling | Atomic reservation or conditional update at authoritative source |
| Customer checks order immediately | See at least session-confirmed status | Read-your-writes or read from authoritative source |
| Support agent views order | Short lag acceptable if update timestamp is displayed | Bounded staleness |
| Analytics dashboard | Lag acceptable per reporting window | Eventual consistency with freshness SLO |

### Handling Dashboard Update Delays

If the broker or consumer fails, Order service still commits order state and outbox records in its transaction. The dashboard can display the latest updated status with a timestamp while alerting when oldest event age breaches thresholds. Once the consumer recovers, events are replayed in order and processed idempotently. Reconciliation checks committed orders not yet reflected on the dashboard.

If customers need immediate order placement results, the customer-facing API must not depend on the analytics dashboard. It must read from the authoritative source or guarantee read-your-writes per contract.

### ORR Decision

ORR needs evidence that:

- Source of truth and owners for each attribute are clear.
- Invariants are enforced at write boundaries.
- Read-your-writes or bounded staleness has been tested.
- Freshness SLOs have metrics and alerts.
- Outbox, retries, and consumer idempotency have been tested.
- Reconciliation has runbooks, owners, and audit trails.
- When data exceeds the staleness budget, the application does not make wrong decisions.
- Residual risks are approved by authorized personnel.

## 13. Common Pitfalls

**Choosing a consistency model before understanding the business.** A database supporting strong consistency does not automatically guarantee multi-service workflows preserve invariants. Define transaction boundaries and authoritative data.

**Using one staleness budget for all data.** Catalogs, balances, access rights, and reports carry different consequences. Set limits per field and decision.

**Assuming eventual consistency always converges quickly.** Eventual consistency does not inherently guarantee a time bound. Measure propagation lag, queue age, and define threshold-breach behavior.

**Confusing replication lag with end-to-end freshness.** A replica may catch up while a cache or search index remains stale. Measure at the point the reader consumes.

**Using timestamps across machines without accounting for clock skew.** Ordering or data age can be miscalculated. Use versions, sequences, or synchronized clocks with clear bounds.

**Assuming database transactions span multiple services.** Local transactions do not guarantee end-to-end atomicity. Use outbox, sagas, idempotency, and reconciliation.

**Using last-write-wins for transactional data.** Valid updates can be overwritten. Use versioning or business-driven merge rules.

**Calling asynchronous processing exactly-once.** Broker delivery guarantees do not ensure external side effects happen only once. Define scope and use idempotency.

**Failing to display last-updated timestamps.** Users cannot tell data is stale. Dashboards and APIs should expose freshness metadata where appropriate.

**Not testing consumer recovery.** Backlog replays can trigger duplicates or overload. Test both draining and reconciliation.

**Having no owner for divergence.** When mismatches appear, it is unclear which team investigates or has authority to fix. Data owners, service owners, and runbooks must be defined.

## Conclusion

Consistency requirements must start from invariants and the business decisions supported by the data. Reference or analytical data can accept eventual consistency or bounded staleness; transactions, balances, permissions, and reservations require strong guarantees at critical boundaries. The same data can use different read models for customers, support agents, and analytics, provided contracts and limits are clearly documented.

Staleness tolerance must be measurable by time, version, or watermark, with defined threshold-breach behavior and accountable owners. Telemetry, SLIs/SLOs, lag testing, idempotency, and reconciliation provide the evidence ORR needs to confirm the system upholds business rules when data is unsynchronized. Once these requirements are defined and verified, operations teams can take over the service with a clear understanding of consistency, data risks, and recovery procedures.
