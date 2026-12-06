# Verifying Business Behavior After the Process Recovers

An API pod starts cleanly, its readiness probe returns 200, and CPU and memory settle back to normal. Yet customers still cannot complete payments. A queue worker restarts, yet older backlog sits untouched while redelivered messages risk duplicate charges. An order page loads, yet status stays stuck on "processing" even though the payment provider already confirmed capture. At the infrastructure layer, the process recovered; at the business layer, the service may still be broken.

**Process recovery and business recovery are two distinct conditions.** Process recovery confirms the runtime, container, endpoint, or replica is running. Business recovery confirms users can complete workflows accurately, data and business state remain consistent, side effects execute once per system semantics, and backlogged work is cleared or assigned an owner.

This lesson belongs to the **Application Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, building service incident management capabilities from detection, impact classification, and Incident Command organization through investigation, mitigation, and recovery verification, alongside emergency communication, blameless postmortems, runbook improvements, and drills. It focuses on **verifying business behavior after processes recover** across APIs, web/mobile apps, payments, orders, inventory, identity, queue workers, batches, and distributed systems. Figures, service names, and timestamps in examples are hypothetical learning aids; production work must align with organizational SLOs, business semantics, access permissions, and procedures.

> **Recovery Principle:** Never close an incident solely because processes came back up, Pods turned Ready, health endpoints turned green, or aggregate error rates dropped. Verify end-to-end business journeys, data states, side effects, backlogs, reconciliations, and previously impacted user cohorts. Every unverified item needs an owner, deadline, and check method.

## Learning Objectives

After this lesson, learners will be able to:

1. Separate process health, service health, dependency health, and business health.
2. Define recovery criteria around user journeys, business outcomes, state invariants, and SLOs.
3. Verify synchronous requests, asynchronous workflows, queues, scheduled jobs, webhooks, and side effects.
4. Validate correctness across payments, orders, inventory, entitlements, authentication, and post-incident data.
5. Analyze idempotency, retries, duplicates, out-of-order events, partial success, and eventual consistency.
6. Design safe synthetic/business probes without creating live transactions or unintended side effects.
7. Reconcile backlogs, pending transactions, DLQs, retry queues, and interrupted jobs.
8. Segment outcomes by cohort, tenant, region, client version, operation, and timeframe.
9. Organize Incident Command, assign business verification owners, communicate accurately, and close incidents per DoD.
10. Turn findings into postmortems, corrective actions, and testable drills.

## 1. Four Health Layers: Running Processes Are Not Business Health

| Layer | Question | Evidence Examples |
| --- | --- | --- |
| **Process/runtime health** | Is the process running without crash loops or OOMs? | Process state, restart count, CPU/memory, startup logs. |
| **Service/technical health** | Do endpoints, routing, dependencies, and protocols work? | Readiness, HTTP errors, latency, TLS, DB/cache connectivity. |
| **User journey health** | Can users complete end-to-end actions? | Login, order creation, payment confirmation, report export. |
| **Business/data health** | Are outcomes accurate with no lost, duplicated, or exposed data/permissions? | Ledgers, order states, inventory reservations, reconciliation, audits. |

A health endpoint generally answers "can this process accept traffic?" It cannot verify that a ledger recorded one exact debit, an email sent once, an order transitioned cleanly, or revoked privileges stopped working.

### Examples: Green Endpoints with Broken Business Flows

- `POST /orders` returns 200 without committing the order to the authoritative store.
- Payment API returns 202 while downstream workflow consumers never receive the confirmation event.
- Workers run while consumer offsets never advance.
- Login returns 200 with a wrong-audience token, causing subsequent API calls to return 403.
- Inventory service reports success while creating duplicate reservations.
- Report endpoint returns a file containing only pre-incident snapshots.
- Webhook endpoint returns 2xx while the downstream handler fails to commit side effects.

**HTTP success measures one transport step.** Always verify the operation's contract and final business outcome.

## 2. Defining Business Recovery Before Testing

Recovery criteria depend on service type and impact. One generic synthetic ping cannot cover every workflow.

### Definition Template

| Element | Questions to Answer |
| --- | --- |
| **User / persona** | Who initiates the flow—customer, operator, admin, or service? |
| **Entry point** | Web, mobile, API, partner integration, batch, or internal tool? |
| **Business intent** | What is the user trying to accomplish? |
| **Preconditions** | Are accounts, entitlements, inventory, balances, roles, and state valid? |
| **Steps** | Which APIs, events, and workers participate? |
| **Expected outcome** | What must the final state and user-visible response be? |
| **Invariants** | What must never happen—double charges, overselling, cross-tenant leakage? |
| **Evidence** | Which stores, metrics, or audits prove the outcome? |
| **Window** | How long must we observe to cover retries, async processing, and peak load? |
| **Owner** | Who confirms business recovery and who clears backlogs? |

### Example Recovery Definition for Checkout

- Persona: buyer with a valid account.
- Intent: create an order and pay.
- Preconditions: valid cart, verified price/inventory, working payment method.
- Expected outcome: order gets an ID, payment state settles accurately, order transitions per state machine.
- Invariants: zero double charges; zero duplicate orders per idempotency key; inventory reservations never exceed available stock.
- Evidence: order store, payment provider references, ledger, inventory reservations, event consumer status.
- Owner: Checkout Business Owner + Payments/Data Owner.
- Window: long enough to cover queue processing, webhooks, and SLA reconciliation.

Never create live side-effecting transactions on real user accounts without sandbox mechanisms and approval. Any synthetic transaction with side effects needs idempotency, cleanup/void/refund procedures, and an owner.

## 3. Recovery Definition of Done (DoD)

Transition an incident to Resolved/Recovered only when required conditions pass or unresolved items are explicitly tracked with owners per policy.

### Sample DoD

1. **Runtime:** processes/instances steady without crash loops or abnormal resource saturation.
2. **Routing:** traffic routes to right replicas/regions with adequate capacity.
3. **Technical SLOs:** error rate, latency, throughput, and dependency health within targets.
4. **User journeys:** critical journeys pass across previously affected cohorts.
5. **Data integrity:** state transitions, ledgers, inventory, permissions, and records match invariants.
6. **Async completion:** queue lag, retries, DLQs, scheduled jobs, and webhooks inspected.
7. **Side effects:** zero unhandled duplicate, missing, or late side effects.
8. **Coverage:** relevant clients, tenants, regions, roles, and versions checked.
9. **Communication:** stakeholders received verified status and known remaining limits.
10. **Ownership:** every backlog item, reconciliation, follow-up, and unknown has an owner and deadline.

### Not Every Long-Tail Item Blocks De-Escalation

Incidents may step down to Monitoring or Resolved per policy once core service criteria pass, while extended reconciliations continue as owned follow-up tasks. Never hide backlogs or claim everything is complete without proof.

## 4. End-to-End User Journey Verification

A user journey often crosses multiple services and external partners. Checking individual endpoints in isolation misses integration failures.

~~~mermaid
flowchart LR
    A["User action"] --> B["API / Gateway"]
    B --> C["Application service"]
    C --> D["Authoritative write"]
    D --> E["Event / Queue"]
    E --> F["Worker / Downstream"]
    F --> G["Business state update"]
    G --> H["User-visible confirmation"]
    H --> I["Reconciliation / Audit"]
~~~

### Checkpoints Along the Journey

- Requests authenticate and authorize properly.
- Business validation accepts valid inputs.
- Authoritative writes commit cleanly.
- Outbox/domain events emit for async paths.
- Consumers pull and process events.
- Downstream side effects confirm.
- State machines reach expected transitions.
- Users observe accurate final confirmation per contract.
- Audits/reconciliations match across shared business identifiers.

### Selecting Critical Journeys

Prioritize high-impact flows: login, checkout/payment, order creation, inventory reservation, data exports, admin permissions, subscription renewals, webhooks, and scheduled settlements. Complex services do not test every minor feature at each checkpoint—focus on journeys tied to the incident and SLOs.

## 5. State Machines and Business Invariants

Post-recovery, checking that a record exists is not enough. Confirm it sits in a **valid state** and followed valid transitions.

### Sample Order State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> PaymentPending
    PaymentPending --> Paid
    PaymentPending --> PaymentFailed
    Paid --> FulfillmentPending
    FulfillmentPending --> Shipped
    Shipped --> Delivered
    PaymentFailed --> Cancelled
    Created --> Cancelled
    Delivered --> [*]
~~~

Production state machines often add refund, partial fulfillment, dispute, or manual-review states; this diagram is illustrative.

### Sample Invariants

| Domain | Invariant to Check |
| --- | --- |
| Payment | One business payment intent is never charged twice outside contract. |
| Order | Orders never move to fulfilled before payment/fulfillment gates pass. |
| Inventory | Reservations never exceed allocatable stock under concurrency rules. |
| Account | Revoked privileges never continue permitting protected actions. |
| Subscription | One billing cycle is never billed repeatedly past retry policies. |
| Messaging | Events process once per idempotency/deduplication contract. |
| Multi-tenant | Records and responses never cross tenant boundaries. |
| Reporting | Snapshots/versions and data freshness timestamps display accurately. |

### Inspect Transitions, Not Just Final Status

An order showing `Paid` can look healthy while audits reveal two charges followed by an auto-refund. Final inventory counts may look right after someone manually patched a negative reservation. Check transition histories, event IDs, transaction references, and audits to see every side effect that happened.

## 6. Synchronous vs. Asynchronous Verification

| Flow | Example | Recovery Check |
| --- | --- | --- |
| **Synchronous** | API updating profile or reading order. | Request response, commit, read-after-write, business validation. |
| **Asynchronous** | Queue worker handling payment events. | Publish, consume, ack, retries, state transitions, backlog. |
| **Scheduled** | Daily settlement or expiry jobs. | Schedule, last successful run, next run, missed windows, idempotency. |
| **Webhook** | Payment provider callbacks. | Delivery attempts, signature verification, dedupe, final state. |
| **Stream** | CDC, event projections, analytics. | Offsets, lag, checkpoints, projection consistency, replays. |
| **Batch/file** | Exports, imports, reconciliations. | Input/output counts, partial files, checkpoints, duplicate rows. |

### Synchronous Can Succeed While Asynchronous Fails

An API returning `202 Accepted` proves only request acceptance; workers may still be broken. If workers stalled during an incident, backlogs keep building even after the API looks normal. Verify both enqueueing and eventual completion.

### Asynchronous Work Can Complete After the User Timed Out

A request timeout never guarantees zero side effects. A payment provider may capture funds after the webhook or API response timed out. When the user retries, systems without idempotency keys and state lookups create duplicates.

## 7. Idempotency, Retries, and Duplicate Side Effects

Idempotency lets the same logical operation be retried without creating extra side effects beyond contract—crucial after crashes, timeouts, worker restarts, and network partitions.

### Verification Questions

- Does the operation enforce an idempotency key?
- Is the key scoped by user, tenant, endpoint, or business transaction?
- Does the key's TTL/retention outlive the retry window?
- Do both application and provider share identical idempotency semantics?
- Can concurrent retries run simultaneously across multiple workers?
- Can timeouts occur after downstream commits?
- Can duplicate detection/audits locate shared business intents?
- How are key collisions or payload-mismatch key reuses handled?

### Retry Policies

Safe retries enforce:
- maximum attempt counts and total time budgets;
- exponential backoff and jitter;
- clear separation of retryable vs. non-retryable errors;
- deadlines and cancellation;
- idempotency or deduplication;
- dead-letter / quarantine queues for unprocessable messages;
- observability over attempts and final outcomes.

Never blindly retry non-idempotent operations like charging cards, transferring funds, creating bookings, or sending notifications. Query authoritative provider/business state first.

## 8. Payments: Verifying Transaction States and Reconciling

Payments illustrate full complexity because one action spans apps, gateways, providers, webhooks, ledgers, and orders.

### Possible States

- Created/initiated;
- Pending/processing;
- Authorized;
- Captured/settled;
- Failed/declined;
- Reversed/voided;
- Refunded/partially refunded;
- Unknown/indeterminate.

Exact names vary by provider. Never automatically map timeouts to `Failed`.

### Recovery Checks

1. Pull payment intents inside the affected window/cohort via authorized workflows.
2. Compare application state against provider transaction references.
3. Verify amounts, currencies, merchants, idempotency keys, and statuses.
4. Spot requests that timed out after provider capture.
5. Check webhook deliveries, signature validation, retries, and deduplication.
6. Reconcile ledger entries and order states.
7. Route pending/unknown items to Payments Owner; never blindly re-charge.
8. Verify audits and terminal states for any refunds/voids/reversals.

### Illustrative Reconciliation Table

| Business Intent | App State | Provider State | Ledger | Handling Direction |
| --- | --- | --- | --- | --- |
| P-101 | Paid | Captured | One debit | Accurate; confirm. |
| P-102 | Pending | Captured | No debit | Inspect webhook and ledger posting. |
| P-103 | Failed | Captured | One debit | Mismatch; never retry charge; escalate to Payments Owner. |
| P-104 | Paid | Captured twice | Two debits | Duplicate side effect; run reversal/refund workflow. |
| P-105 | Pending | Unknown | No entry | Query provider by reference before deciding retry. |

Never use hypothetical tables to decide live production records—this shows how to cross-check authoritative sources under proper ownership.

## 9. Orders and Inventory: Preventing Oversells and Orphan Reservations

Once processes recover, orders may flow while inventory reservations or fulfillment remain inconsistent.

### Order Checks

- Order IDs created during the incident window.
- Order states and transition histories.
- Payment links and provider references.
- Customer confirmations/notifications.
- Cancellations, partial fulfillments, and refunds.
- Whether retried requests created duplicate logical orders.

### Inventory Checks

- Available, on-hand, and reserved quantities per data model.
- Reservation leases and expirations.
- Reservation releases for failed/cancelled orders.
- Duplicate reservations or orphan reservations unlinked to orders.
- Event lag across inventory, order, and warehouse systems.
- Reconciliation between authoritative stores and read models.

### Example Invariant

Total reserved quantity must never exceed allocatable stock per domain rules; reservations only consume or release via valid state transitions. Never manually edit inventory counts to clean dashboards—Inventory/Data Owners govern authoritative state and repairs.

## 10. Authentication, Authorization, and Subscriptions

Processes may recover while users remain blocked by stale tokens, permission caches, or unrefreshed entitlements.

### Authentication Checks

- Login/token issuance succeeds using authorized test identities.
- Access tokens carry right issuer, audience, scopes, and expiry.
- Refresh flows work across representative lifetimes.
- Sessions/cookies and logout semantics behave properly.
- MFA and identity-provider callbacks work if used.
- Background service identities checked separately from user sessions.

### Authorization Checks

- Positive test: authorized roles succeed on allowed actions.
- Negative test: unauthorized roles remain denied.
- Revocation test: newly revoked rights stop working within policy bounds.
- Tenant isolation: users cannot read or mutate other tenants' records.
- Audits log actor, resource, and decision.

### Subscriptions / Entitlements

- Plan states and billing cycles.
- Grace periods, suspensions, and reactivations.
- Feature access matching entitlements.
- Caches and read models updated post-payment/renewal.
- Scheduled renewals and retries.
- Never broaden privileges just to pass requests; Business/IAM Owners enforce policy.

## 11. Queues, Events, and Workers: Did Backlogs Clear Cleanly?

Ready workers do not prove queue recovery. Backlogs may persist, consumer lag may climb, or messages may pile in DLQs.

### Recovery Metrics

| Metric | Question |
| --- | --- |
| Queue depth / backlog | How many messages await processing? |
| Oldest message age | How long has the oldest message waited? |
| Consumer lag / offset | Are consumers advancing steadily? |
| Ack/nack rate | Are messages completing or stuck retrying? |
| Retry count | Are poison messages or downstream errors blocking progress? |
| DLQ depth | Are messages landing in dead-letter queues? |
| Processing throughput | Does drain rate exceed incoming arrival rate? |
| Duplicate / dedupe count | Are duplicates occurring? |
| End-to-end completion time | How long from publish to final business state? |

### Inspect by Message Class

Do not watch aggregate backlog alone. Segment by topic, partition, event type, tenant tier, schema version, priority, and age. An empty queue may mean messages were dropped or dead-lettered; verify `accepted = processed + pending + intentionally rejected` per system semantics.

### Replays and Redrives

Before replaying:
- confirm whether messages already triggered side effects;
- verify idempotency/deduplication;
- bound exact offsets, partitions, and time windows;
- estimate downstream capacity;
- choose stoppable batch sizes and rate caps;
- log audits and owners;
- watch duplicates, DLQs, and final states.

Never reset offsets or purge queues just to erase backlog alerts without Data/Business Owner approval.

## 12. Webhooks and Partner Integrations

APIs may recover while partner webhooks stay pending or keep retrying—or duplicate webhook deliveries trigger repeated downstream effects.

### Checks

- Partner delivery statuses and retry schedules;
- signature and timestamp validation;
- event IDs and deduplication stores;
- endpoint HTTP response codes and latency;
- webhook consumer backlogs;
- partner ordering guarantees;
- callback states compared against authoritative order/transaction stores;
- expired events past partner retention windows.

### Handling Out-of-Order Deliveries

If `PaymentCaptured` arrives before `PaymentAuthorized` due to retries/ordering, consumers must respect state-machine rules and provider semantics rather than assuming arrival order equals business order. Use event versions, sequence numbers, or authoritative provider queries where needed.

## 13. Batches, Scheduled Jobs, and Reporting

Processes may recover after a scheduled job missed its window or recorded a bad checkpoint.

### Batch Recovery Checklist

- Job run ID, schedule window, and owner.
- Input counts, checksums, and sources.
- Output counts, partial files, and finalization markers.
- Checkpoints, offsets, and last committed watermarks.
- Retry attempts and duplicate-row checks.
- Downstream import acknowledgements.
- Reconciliation across input, processed, skipped, and failed counts.
- Backfill scope and capacity headroom.

### Reports and Read Models

A report API returning 200 may serve a stale projection/index. Verify:
- source watermarks;
- projection lag;
- snapshot timestamps;
- record counts and spot samples;
- partition/tenant/region coverage;
- visible data-freshness labels;
- last successful job run;
- backfill completion.

Never advertise reports as up-to-date when serving stale snapshots without surfacing the data timestamp.

## 14. Data Integrity and Reconciliation

Reconciliation compares data sources or workflow stages to expose mismatches—essential whenever timeouts, crashes, or retries leave ambiguous states.

### Reconciliation Types

- **Record-level:** do states/values match for the same business ID?
- **Count-level:** does `accepted = completed + pending + rejected` hold?
- **Financial:** do debits, credits, settlements, and refunds balance?
- **Inventory:** do reservations, consumptions, and releases balance?
- **Event-level:** were events published, consumed, and acked?
- **Permission-level:** do policies, roles, and audit decisions align?
- **Temporal:** did state transitions happen in valid order and time?
- **Cross-system:** do app, provider, ledger, CRM, and warehouse agree?

### Reconciliation Workflow

1. Define incident window and affected cohort.
2. Identify the source of truth for each entity.
3. Pick minimal identifiers and comparison fields.
4. Pull data via approved read paths and access controls.
5. Bucket records into match, mismatch, unknown, and pending.
6. Quantify record counts and business impact.
7. Hand mismatches to owners to approve repairs/replays/reversals.
8. Execute changes with approval, audit trails, and idempotency.
9. Re-run reconciliation post-repair.
10. Document residual risks, deadlines, and stakeholder updates.

### Never Turn Reconciliation into Arbitrary Bulk Updates

Finding 1,000 orders stuck in `Pending` does not justify bulk-updating all 1,000 to `Paid` just because provider totals look close. Join exact provider references, currencies, amounts, tenants, idempotency keys, and statuses, with Data/Business Owner sign-off on repair logic.

## 15. Partial Success and `Unknown` States

Distributed workflows can succeed on early steps and fail later. Maintain explicit `Unknown` / `NeedsReconciliation` states instead of forcing every outcome into `Success` or `Failed`.

| Outcome | Example | Action |
| --- | --- | --- |
| **Success** | Write and downstream confirmations verified. | Continue workflow. |
| **Failed safely** | Validation failed before any side effect. | Safe to report error or retry per policy. |
| **Pending** | Enqueued; worker has not finished yet. | Track completion and SLA deadlines. |
| **Unknown** | Timed out calling provider; side effect uncertain. | Query authoritative provider/source before retrying. |
| **Partial** | Payment captured while order update failed. | Reconcile and complete missing step carefully. |
| **Compensating** | Saga voiding/refunding/releasing reservations. | Track compensation through terminal state. |

Never coerce `Unknown` to `Failed` just to let users click retry, and never coerce `Partial` to `Success` before downstream confirmation. API/UI contracts should surface ambiguous states clearly so users avoid creating duplicates.

## 16. Sagas and Compensating Actions

A workflow may chain local transactions: reserve inventory, capture payment, create shipment. When a late step fails, compensating actions undo earlier effects rather than rolling back a distributed transaction atomically.

### Example

~~~mermaid
flowchart TD
    A["Create order"] --> B["Reserve inventory"]
    B --> C["Capture payment"]
    C --> D["Create shipment"]
    D --> E["Order fulfilled"]
    C -. "shipment step fails" .-> F["Void/refund payment"]
    F --> G["Release inventory"]
    G --> H["Order cancelled / compensation complete"]
~~~

### Post-Recovery Verification

- Saga state and current step.
- Whether compensation commands emitted and ran.
- Payment void/refund status.
- Inventory release status.
- Whether shipment/fulfillment requests exist.
- Duplicate commands and retries.
- Terminal state and audit trail.

Compensation cannot undo every side effect completely: sent emails cannot be unsent; shipped parcels need returns; payment refunds follow settlement timelines. Business Owners define acceptable terminal states and customer notices.

## 17. Synthetic Transactions and Business Probes

Synthetic checks simulate end-to-end or partial journeys to catch failures before users report them, provided they are engineered safely.

### Probe Levels

| Level | Example | Purpose |
| --- | --- | --- |
| **Liveness** | Does the process respond? | Catch dead/hung processes. |
| **Readiness** | Should this instance receive traffic? | Routing and capacity control. |
| **Dependency check** | Can it reach DB/cache/identity? | Dependency health. |
| **API contract probe** | Does endpoint return right schema/status? | Technical contract. |
| **Business synthetic** | Place sandbox test order and verify state. | User journey and business outcome. |
| **Reconciliation probe** | Cross-check transaction/event states across stores. | Data correctness. |

### Safe Synthetic Design

- Use sandboxes, test tenants, test accounts, or approved synthetic fixtures.
- Tag test transactions with explicit identification markers.
- Use dedicated, stable idempotency keys.
- Prevent sending real emails/SMS, charging real cards, or triggering physical shipments.
- Include cleanup/void/refund workflows and owners for any side effects.
- Avoid unnecessary real personal data.
- Keep rates low with explicit timeouts, deadlines, and circuit breakers.
- Exclude or filter synthetic traffic out of live business KPIs.
- Test both positive and negative authorization/validation paths.
- Ensure probes never overload dependencies during outages.

### Probes Do Not Replace Reconciliation

A passing synthetic order proves a test journey currently works; it never proves live incident-window transactions succeeded cleanly. Combine probes with cohort metrics, audits, and reconciliations.

## 18. Segmenting Recovery by Cohort

Aggregate metrics hide specific cohorts still failing. Segment post-recovery results by:
- tenant/account class;
- region/zone;
- client version/platform/browser;
- role/entitlement;
- API operation / business journey;
- payment provider / identity provider;
- queue topic / partition / event version;
- time windows before, during, and after mitigation;
- app version, config revision, and feature flags;
- customer tier or SLA where policy permits.

### Illustrative Table

| Cohort | Journey Attempts | Completed | Pending | Failed | Completion Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Region A, client v8.4 | 2,000 | 1,940 | 40 | 20 | 97.0% |
| Region B, client v8.4 | 1,500 | 1,490 | 5 | 5 | 99.3% |
| Region A, client v8.3 | 800 | 792 | 4 | 4 | 99.0% |

Completion rate is one view—never enough alone. Inspect denominators, unique users, workflow criticality, pending ages, side effects, and controls. Avoid slicing so finely that identities leak or metric cardinality explodes.

## 19. Verifying SLOs and Business KPIs Together

Technical SLOs and business KPIs answer complementary questions.

| Technical SLI / SLO | Business Indicator |
| --- | --- |
| Availability / error rate | Share of users completing journeys |
| p95/p99 latency | End-to-end order/transaction completion time |
| Request throughput | Completed orders, payments, or subscriptions |
| Queue lag | Pending or overdue business workflows |
| DB/cache health | Record consistency, ledger/inventory match |
| Auth success | Users granted accurate, least-privilege access |
| Webhook delivery | Partner events applied cleanly to state |
| Batch duration | Reconciled input/output counts |

A service can satisfy availability SLOs while business completions drop due to business-logic errors; conversely, technical timeouts may still complete downstream. Check both lenses before declaring recovery.

## 20. Impact and SEV Classification After Process Recovery

Once processes come back up, incident severity may need to remain unchanged during verification. Never downgrade SEV solely because technical error rates fell while data/transaction states remain ambiguous.

| Signal | Assessment Needed |
| --- | --- |
| Process healthy, journey still fails | Business service has not recovered. |
| Journey passes, transaction state unknown | Reconcile before retrying or closing. |
| One tenant still broken | Cohort-specific impact and SLA/contractual risk. |
| Large backlog actively draining | Track recovery progress and ETA via throughput and age. |
| Duplicate payments or data exposure | Escalate as Security/Financial/Data incident. |
| Synthetic passes, live cohort fails | Probe lacks real coverage or cohort bug persists. |
| Technical SLOs met, KPIs lagging | Residual business impact, lag, or state mismatch. |

The IC applies the organization's SEV matrix. A small impacted slice can still warrant high SEV if financial, data, safety, or security consequences are severe.

## 21. Incident Command and Business Verification Roles

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Own incident state, DoD, priorities, checkpoints, and Comms. |
| **Technical Lead (TL)** | Synthesize technical recovery, dependencies, and evidence. |
| **Application Owner** | User journeys, API contracts, app state transitions. |
| **Business / Product Owner** | Define expected outcomes, business invariants, and acceptance. |
| **Data / DB Owner** | Authoritative sources, reconciliations, repairs, and audits. |
| **Payments / Finance Owner** | Payment providers, ledgers, settlements, refund/duplicate handling. |
| **Queue / Integration Owner** | Backlogs, offsets, webhooks, retries, DLQs, downstreams. |
| **Security / IAM Owner** | Auth, permissions, tenant isolation, access audits. |
| **SRE / Observability Owner** | SLOs, cohort metrics, synthetic probes, dashboards. |
| **Operator** | Execute changes, replays, and repairs within approval and scope. |
| **Communications Lead** | Stakeholder updates, customer-facing status, next update times. |
| **Scribe** | Timeline, evidence links, unknowns, decisions, owners, deadlines. |

### Role-Separation Principle

The Technical Lead confirms process and service health; **the Business Owner confirms expected business outcomes**; Data/Payments Owners confirm records and ledgers; the IC sets incident status against the DoD. Never let one person reading technical dashboards sign off all business verification alone.

## 22. Verification Flow in the First 30 Minutes Post-Technical Recovery

30 minutes is an illustrative coordination rhythm—not a substitute for windows matching token TTLs, queue SLAs, batch schedules, or business contracts.

1. **T0 — Log technical recovery:** processes, deployments, routing, dependencies.
2. **T+3 — Select critical journeys:** incident-affected flows and direct downstreams.
3. **T+5 — Run safe synthetic tests:** test tenants/sandboxes across positive and negative paths.
4. **T+8 — Segment production cohorts:** attempts, successes, failures, pending, unique affected users.
5. **T+10 — Verify state transitions:** authoritative sources, transaction states, event IDs.
6. **T+12 — Inspect async paths:** queue lag, webhooks, retries, DLQs, crons, backlogs.
7. **T+15 — High-risk reconciliation:** payments, inventory, permissions, or data integrity.
8. **T+20 — Catalog remaining items:** pending/unknown/partial/duplicate items with owners and deadlines.
9. **T+25 — Evaluate SLOs/KPIs:** technical and business indicators per cohort.
10. **T+30 — IC checkpoint:** stay in Monitoring, expand investigation, escalate, or confirm DoD.

If business workflows need longer windows, document the rationale and observation window rather than forcing every incident into 30 minutes.

## 23. Business Recovery Verification Runbook

1. Record incident window, mitigation/restart timeline, and affected cohorts.
2. Select critical user journeys aligned to business impact.
3. Identify sources of truth and expected terminal states.
4. Confirm technical readiness and dependency health.
5. Execute safe synthetic probes using test identities/tenants.
6. Check production journey completion by cohort and denominator.
7. Cross-check application state against providers, ledgers, inventory, and identity stores.
8. Inspect queues, webhooks, scheduled jobs, retries, and DLQs.
9. Hunt pending, unknown, partial, and duplicate side effects.
10. Assign Data/Business Owners to handle mismatches under approval.
11. Monitor SLOs and KPIs over a representative window.
12. Update stakeholders: recovered, monitoring, known impact, and next update.
13. Review DoD jointly between IC and business owners.
14. Close incident or transition remaining backlog to owned follow-up tasks with deadlines.

### Sample Decision Brief

~~~text
INC-410 | 15:20 ICT | Business recovery checkpoint
Technical: app-api Ready, dependency health steady, error rate at baseline.
Journeys: login passes; create-order passes on test tenant.
Production cohort: order completion 98.8%; pending 1.0%; failed 0.2%.
Data: 12 payment intents in window still UNKNOWN; provider query running.
Queue: backlog shrinking, oldest age 7 minutes; webhook consumer still lagging.
Invariants: zero duplicate charges seen in sample; full-cohort reconciliation ongoing.
Business Owner: confirms new checkout journeys are working.
Payments Owner: owns the 12 UNKNOWN intents; zero retries before provider check.
IC: transition to Monitoring; do not claim all transactions completed.
Next checkpoint: 15:40 ICT; customer update 15:45 ICT.
~~~

## 24. Approval and Controls for Business Repairs

Post-technical recovery may require redriving messages, replaying events, voiding/refunding payments, releasing inventory, or patching records. Every one of these carries side effects.

### Before Executing

- Confirm exact sources of truth and record identifiers.
- Understand current state, valid transitions, and already-committed side effects.
- Verify idempotency/deduplication and exact replay windows.
- Obtain Data/Business/Payments Owner approval.
- Operator reads back exact scope, batch size, rate limit, and stop conditions.
- Maintain audit trails and rollback/compensation plans where feasible.
- Dry-run or simulate on test data if possible.
- Reconcile afterward and report exact succeeded vs. failed record counts.

### Sample Readback

~~~text
Operator: I confirm this redrive targets solely event type ORDER_PAYMENT_CONFIRMED
within the specified time window, capped at 100 events per batch.
Payments Owner verified provider states; idempotency/dedupe is active.
I will not reset the full topic, replay UNKNOWN events, or edit the ledger directly.
After batch one, I will pause to reconcile counts and business states.
If duplicates, provider mismatches, or DLQ counts rise, I will halt and notify IC.
~~~

## 25. Communicating After Processes Recover

### Internal Update

~~~text
[INC-410] 15:25 ICT — Technical service restored; business verification ongoing
checkout-api instances are active and key technical checks meet thresholds.
The team continues verifying payment/order states and processing a set of
pending transactions from the incident window. We have not yet confirmed
completion for all backlogged transactions.
Next update: 15:45 ICT.
~~~

### When Business Recovery Passes

~~~text
[INC-410] 16:10 ICT — Service recovered
Critical checkout journeys have been verified across affected user cohorts.
Pending transactions from the incident window have been reconciled per
business procedures. The team continues monitoring metrics and completing
post-incident preventive actions.
~~~

### When Backlog Remains Ongoing

~~~text
[INC-410] 16:10 ICT — Service operating; follow-up reconciliation ongoing
The service is now processing new requests successfully. A subset of
transactions from the incident window still requires final state confirmation
with partner systems. Those items have dedicated owners; users do not need
to retry actions unless specifically instructed.
Next update: 16:30 ICT.
~~~

Never say "everything is back to normal" before verifying backlogs. Clearly distinguish **technical restored**, **business recovered**, and **reconciliation ongoing**.

## 26. Scenario 1 — API Back Up While Payments Remain Pending

Checkout API is Ready post-restart and 5xx returned to baseline, yet several payment intents from the outage stay `Pending`. The provider may already have captured funds while webhooks went unprocessed.

### Investigation

- Match app payment states against provider transaction references.
- Inspect webhook backlogs, signature validation, and deduplication.
- Identify requests that timed out after provider side effects.
- Reconcile ledger entries and order states.
- Isolate `UNKNOWN` intents; never retry charges blindly.

### Recovery

Payments Owner queries the provider by reference and directs capture/void/refund/reconciliation per state. Queue Owner redrives webhooks/events after confirming idempotency. Business Owner confirms final orders and customer outreach. Technical recovery is incomplete until pending transactions have owners and outcomes.

## 27. Scenario 2 — Worker Back Up While Backlog and DLQ Persist

A consumer restarts cleanly and its health endpoint turns green, yet queue depth climbs, oldest message age breaches SLA, and the DLQ fills with schema-incompatible events.

### Investigation

- Consumer lag/offsets and processing throughput;
- event versions/schemas and consumer compatibility;
- retry rates, poison messages, and DLQ failure reasons;
- downstream capacity and rate limits;
- partition skew or hot keys.

### Recovery

Deploy compatibility/forward fixes, redrive DLQs in approved batches, preserve idempotency, and watch end-to-end completions. Never delete DLQ messages just to make dashboards green. Account for all accepted messages as processed, pending, or intentionally rejected per contract.

## 28. Scenario 3 — Login Works While Authorization Remains Broken

The identity service recovers and issues tokens cleanly, yet some users still hit 403s because role mappings/caches stayed stale—while others risk retaining revoked access.

### Verification

- Token issuer/audience/scope and claims metadata.
- Authorization policies and role mappings.
- Permission cache invalidation and versions.
- Positive and negative tests across roles.
- Revocation propagation and audits.
- Tenant isolation.

Never grant admin broadly just to recover fast. IAM/Security Owners verify accurate permissions across both allow and deny paths.

## 29. Scenario 4 — Inventory API Returns 200 After Oversell Occurred

Inventory service recovers and reports normal available stock. During the outage, lock/transaction timeouts allowed two requests to reserve the same stock; final display counts look corrected while orders already confirmed past true inventory.

### Verification

- Reservation history and transaction timestamps.
- Order, payment, and warehouse records.
- Concurrency/locking/optimistic version handling.
- Reservation expiry/release logs.
- Fulfillment commitments and customer impact.
- Reconciliation across available, reserved, and allocated counts.

Inventory/Business Owners decide backorders, cancellations, fulfillment, or customer compensation. Never adjust total counts manually to hide an oversell.

## 30. Scenario 5 — Duplicate Webhooks Delivered Post-Recovery

A partner retried webhooks during the outage. Once the endpoint recovered, multiple deliveries carrying the same event ID processed simultaneously—returning 2xx while sending duplicate downstream notifications.

### Verification

- Partner event IDs and delivery attempt histories.
- Deduplication store and retention window.
- Handler side effects and idempotency.
- Downstream queues and notification providers.
- Event ordering and versions.

### Recovery

Halt further duplicate side effects, reconcile duplicate records per policy, and confirm each event applied once per business contract. Sent notifications cannot be unsent; Comms/Business Owners decide whether customer outreach is needed.

## 31. Scenario 6 — Batch Recovers Yet Skipped a Window

Job schedulers and workers came back online, yet the 02:00 run failed halfway through and the 03:00 run succeeded—advancing the checkpoint past the unprocessed slice.

### Verification

- Job run IDs, schedule windows, and watermarks.
- Input/output counts, checksums, and partial files.
- Last committed checkpoint.
- Duplicate/skip detection.
- Downstream import acknowledgements.
- Backfill scope and capacity headroom.

Never simply rerun the entire batch if outputs are not idempotent. Batch/Data Owners pick safe replay from valid checkpoints, reconcile counts, and confirm downstream state.

## 32. Scenario 7 — Search/Read Model Remains Stale

App API and database are healthy. Users create records successfully yet cannot find them in search because the indexer consumer lags and projection checkpoints stalled.

### Verification

- Authoritative database records.
- Outbox/event publishing and consumer offsets.
- Indexer lag, failed documents, and schema versions.
- Search index watermarks and refresh semantics.
- Tenant/region partition coverage.

Recovery may require index redrives/backfills. Search Owner verifies records appear accurately without duplicates and obey query filters/permissions. Never treat successful API writes as recovered search journeys.

## 33. Scenario 8 — Process Ready While One Tenant Remains Broken

A multi-tenant service recovers overall, reaching a 99.8% completion rate, yet one tenant using custom SSO/config/region affinity still fails every transaction.

### Verification

- Tenant cohort and contractual SLA.
- Custom integrations, identity providers, entitlements, and routing.
- Region/replica/config versions.
- Data residency and tenant-specific feature flags.
- Customer journeys and business-owner confirmation.

Never downgrade SEV merely because the cohort is small if contractual or customer impact remains severe. Assign owners and communicate via approved channels.

## 34. Sample Incident Record and Business Recovery Decision Log

~~~yaml
# Illustrative template; contains zero PII or real transaction data.
incident_id: "INC-2026-410"
service: "checkout-platform"
chapter: "Application Incidents"
state: "monitoring"
timezone: "Asia/Ho_Chi_Minh"
technical_recovery_at: "2026-12-01T15:10:00+07:00"
incident_commander: "A"
technical_lead: "B"
application_owner: "C"
business_owner: "D"
payments_owner: "E"
queue_owner: "F"
data_owner: "G"
impact:
  - "Checkout API restored to technical baseline"
  - "Some payment intents from the incident window remain pending/unknown"
technical_checks:
  process: "healthy"
  routing: "healthy"
  dependencies: "within guardrails"
  slo: "within target window"
business_checks:
  login_journey: "pass"
  create_order_journey: "pass on test tenant"
  payment_reconciliation: "in progress"
  queue_backlog: "decreasing; oldest age monitored"
  duplicate_side_effects: "no confirmed duplicate in checked sample"
unknowns:
  - "12 payment intents require provider confirmation"
  - "One scheduled consumer has not yet crossed its next run"
decisions:
  - id: "DEC-410-1"
    action: "Continue monitoring; do not retry unknown payment intents"
    owner: "Payments Owner"
    due: "2026-12-01T16:00:00+07:00"
  - id: "DEC-410-2"
    action: "Verify scheduled consumer at next approved checkpoint"
    owner: "Queue Owner"
    due: "2026-12-01T17:00:00+07:00"
next_checkpoint: "2026-12-01T15:40:00+07:00"
~~~

### Timeline Separating Facts, Hypotheses, and Decisions

| Time ICT | Type | Content | Source |
| --- | --- | --- | --- |
| 15:10 | Technical fact | API replicas Ready and dependencies stable. | Platform/SRE. |
| 15:15 | Business test | Test tenant completes create-order. | Business Owner. |
| 15:20 | Data finding | 12 payment intents lack verified terminal state. | Payments Owner. |
| 15:25 | Decision | Do not retry unknown intents; query provider. | IC/Payments. |
| 15:30 | Async finding | Queue lag falling; scheduled consumer has not run yet. | Queue Owner. |
| 15:40 | Checkpoint | Keep Monitoring; preserve owners and deadlines. | IC/Scribe. |

## 35. Recovery Checklist

### Technical

- [ ] Processes/containers/Pods/instances stable without abnormal crash loops or OOMs.
- [ ] Routing, endpoints, capacity, and failure domains adequate.
- [ ] Dependencies, authentication, databases/caches, and providers healthy.
- [ ] Error rates, latency, throughput, and saturation meet SLOs across appropriate windows.
- [ ] Technical synthetic checks pass.

### Business Journeys

- [ ] Selected critical journeys matched to incident impact.
- [ ] Used authorized test identities/tenants with safe side effects.
- [ ] Verified both positive and negative authorization paths.
- [ ] Verified valid state-machine transitions and terminal outcomes.
- [ ] Confirmed user-visible confirmations match authoritative state.
- [ ] Compared affected cohorts against control cohorts.

### Data and Side Effects

- [ ] Reconciled payment/order/inventory/entitlement records where applicable.
- [ ] Assigned owners to pending, unknown, and partial transactions.
- [ ] Checked idempotency, retries, and duplicates.
- [ ] Accounted for queue, webhook, DLQ, cron, batch, and stream backlogs.
- [ ] Confirmed zero unresolved data loss, cross-tenant exposure, or permission regressions.
- [ ] Secured approvals and audits for any repairs or replays.

### Incident Closure

- [ ] Recorded technical recovery and business recovery separately.
- [ ] Obtained Business/Data Owner sign-off on outcomes.
- [ ] Communicated known impacts and residual work.
- [ ] Assigned owners, deadlines, and checkpoints for remaining backlog.
- [ ] IC verified DoD per policy and logged decision.
- [ ] Postmortem and action items have verification criteria.

## 36. Common Anti-Patterns

| Pitfall | Consequence | Right Practice |
| --- | --- | --- |
| Closing incident at Pod Ready. | User journeys and data may still fail. | Multi-layer DoD and Business Owner sign-off. |
| Checking only health endpoints. | Misses side effects and state transitions. | Synthetic journeys + reconciliation. |
| Retrying every timed-out request. | Duplicate charges, orders, or notifications. | Query source of truth and enforce idempotency. |
| Coercing `Unknown` to `Failed`. | Users retry and trigger duplicate side effects. | Preserve `Unknown` state until owner verifies. |
| Deleting backlogs/DLQs to turn dashboards green. | Drops messages and hides unfinished business work. | Reconcile counts and run controlled redrives. |
| Reading only aggregate KPIs. | Small cohorts/tenants stay broken. | Segment by journey and affected cohort. |
| Testing only with test tenants. | Live production/provider state stays broken. | Combine synthetics with production reconciliation. |
| Treating 2xx webhook response as applied. | Handlers/downstreams may not have committed. | Verify state transitions and deduplication. |
| Editing ledgers/inventory directly. | Creates audit gaps and mismatches. | Owner-approved repairs with audit and recheck. |
| Using synthetics creating live transactions. | Real charges, shipments, or unwanted notices. | Sandboxes, markers, idempotency, cleanup. |
| Downgrading SEV because total error rate fell. | Financial, data, or security impacts remain. | Evaluate impact and obligations per cohort. |
| Hiding remaining backlog in comms. | Customers repeat risky actions. | State current status, safe guidance, next update. |

## 37. Practice Exercises

### Exercise A — Process Ready While Payments Stay Pending

Checkout API is Ready and 5xx returned to baseline, yet 20 payment intents remain `Pending`. Which evidence do you require before confirming recovery?

*Hint:* Provider references/statuses, webhook backlogs, ledgers, order states, idempotency, and unique business intents. Pending items need an owner; never retry charges blindly.

### Exercise B — Queue Backlog Disappeared

Queue depth drops to 0 while DLQ spikes sharply. Can you conclude workers recovered?

*Hint:* No. Account for processed, pending, rejected, and DLQ counts; inspect event types/schemas, terminal business states, and redrive plans.

### Exercise C — Synthetic Passes While Production Cohort Fails

Test tenants complete the journey, yet one enterprise tenant still gets 403s. Which dimensions must you segment by?

*Hint:* Tenant config, SSO issuer, roles/entitlements, region, feature flags, policy revisions, and app versions. Business/Security Owners confirm.

### Exercise D — Timeout After Side Effect

A client times out calling the payment provider. Should the client retry immediately?

*Hint:* Query provider transaction state via idempotency/business reference first. `Unknown` does not equal `Failed`.

### Exercise E — Inventory Mismatch

The API reports normal available stock while reservation audits reveal two reservations for one order. What must be reconciled?

*Hint:* Order, reservation IDs, stock ledgers, consumes/releases, event IDs, and fulfillment records. Inventory Owner decides repairs.

### Exercise F — Business Recovery Window

Access tokens live 60 minutes, settlement crons run daily, and partner webhooks retry for 24 hours. What determines the recovery observation window?

*Hint:* Covering relevant lifecycles or using authorized owners/alternative checks rather than claiming 5-minute checkpoints prove everything.

### Exercise G — 30-Minute Game Day

Assign IC, TL, App Owner, Business Owner, Data/Payments, Queue, Security, Operator, Comms, and Scribe. Facilitator delivers injects:

1. **Minute 0:** API processes recover, Pods turn Ready, error rates drop.
2. **Minute 4:** Test tenant login and create-order pass.
3. **Minute 8:** Production payment cohort shows 15 `Pending`/`Unknown` intents.
4. **Minute 12:** Queue backlog drops while DLQ grows.
5. **Minute 16:** One enterprise tenant still receives 403s.
6. **Minute 20:** Someone proposes retrying all payment intents and purging the DLQ.
7. **Minute 24:** Payments Owner confirms one intent captured; Queue Owner spots duplicate webhooks.
8. **Minute 27:** IC demands business decisions, owners, guardrails, and customer communications.
9. **Minute 30:** Team decides Monitoring vs. Recovered per DoD.

Evaluation: did the team separate technical from business health, preserve `Unknown` states, prevent duplicates, check cohorts, assign owners, and communicate truthfully?

## 38. Prevention and Blameless Postmortems

### Designing Business Observability

- Track end-to-end user journey completion, not merely endpoint availability.
- Propagate safe correlation/business IDs across services.
- Instrument state transitions, event lag, and terminal outcomes.
- Track pending, unknown, partial, and duplicate counts.
- Monitor queue ages, DLQs, webhook retries, and scheduled-job watermarks.
- Build domain-specific reconciliation dashboards.
- Segment by cohort with cardinality bounds and privacy controls.

### Recovery Readiness

- Give every service a documented business DoD and designated owner.
- List sources of truth and business invariants in runbooks.
- Run sandbox/test-tenant synthetic checks with idempotency.
- Pre-approve reconciliation queries and workflows.
- Build replay/redrive tools with dry-run, batch caps, rate limits, and stop conditions.
- Maintain escalation rosters for Business/Payments/Data/Security Owners.
- Use incident templates separating technical restored, business recovered, and ongoing follow-ups.

### Postmortem Questions

1. When did processes recover versus when did business journeys recover?
2. Why did health checks miss the business failure?
3. Did any transactions end up pending, unknown, partial, or duplicated?
4. Were sources of truth and business invariants clearly defined?
5. Were async queues, webhooks, crons, and backfills covered?
6. Did retries, idempotency, and deduplication behave per contract?
7. Did synthetic probes cause side effects or miss coverage?
8. Did any cohort, tenant, or client stay broken post-aggregate recovery?
9. Was business-recovery and DoD authority clear?
10. Did backlog items receive owners, deadlines, and customer comms?
11. Did runbooks guard against blind replays, purges, and bulk repairs?
12. Do corrective actions include retest criteria?

### Sample Actions

| Finding | Improvement | Verification |
| --- | --- | --- |
| Green health check masked pending payments. | Payment reconciliation dashboard and DoD. | Timeout-after-provider-capture Game Day. |
| Retries created duplicate orders. | Idempotency keys and pre-retry state queries. | Replay identical logical requests repeatedly. |
| Queue depth dropped into growing DLQ. | Alerts on oldest age, DLQ, and final business outcomes. | Inject poison messages. |
| Tenant stayed 403 post-recovery. | Cohort-based authorization synthetic tests. | Test positive/negative roles per tenant. |
| Missed cron window. | Watermark/missed-run detection and backfill runbook. | Skip a scheduled execution cleanly. |
| Business owner absent from closure. | RACI/DoD gates and escalation roster. | Closure-approval tabletop. |
| Bulk repair lacked audit trail. | Approved repair workflow with dry-run and audit. | Simulate partial/mismatch records. |
| Comms announced recovery too early. | Templates separating technical vs. business state. | Incident communications drill review. |

Every action needs an owner, deadline, completion criteria, and retest. Never blame an on-call responder for trusting green technical dashboards; upgrade observability, state models, idempotency, reconciliation, and recovery sign-off controls instead.

## Key Takeaways

**Processes running again do not mean the business has recovered.** Verify across multiple layers: runtime, service, user journeys, data integrity, and side effects. Select critical journeys, check sources of truth, state machines, and invariants; inspect payments/orders/inventory/auth, queues/webhooks/crons, pending/unknown/partial/duplicate states, and impacted cohorts. Pair safe synthetic probes with production metrics, audits, and reconciliation. Never blindly retry, replay, purge backlogs, or patch data before verifying side effects and approvals. **Business recovery is sufficient only when users complete workflows accurately, data and state are consistent, backlogs and pending transactions have outcomes or owners, SLOs/KPIs pass, and stakeholders are updated.** Blameless postmortems turn these lessons into business DoDs, idempotency, reconciliation, journey observability, and stronger runbooks.
