# Mitigation Works But Creates Data Risk

## Practice Objectives

This tabletop exercise places the Incident Response team in a scenario where a load-shedding mitigation quickly restores the API, yet leaves behind inconsistency risks and duplicate side effects in the payment retry queue.

After the exercise, learners will be able to:

- Coordinate decisions when availability recovery goals conflict with data/transaction correctness.
- Distinguish mitigated service impact from unresolved business/data impact.
- Build a shared picture from gateway logs, worker dispatch journals, provider ledgers, local operation ledgers, and queues.
- Classify records into not dispatched, confirmed outcome, delayed outcome, and UNKNOWN; avoid blind replays.
- Establish Incident Command, decision authority, owners, and coordination cadence across Operations, Payments, Data, Business, Support, and Communications.
- Choose cohort-based handling with idempotency, deduplication, quarantine, reconciliation, and rate limiting.
- Communicate accurately about service state and payment state; do not call a timeout a failure or a success.
- Record decision logs, residual risks, handoffs, and RESOLVED/CLOSED criteria for **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Scenario

You are participating in handling a fictional SEV2 incident in the Payment Orchestration Service. Retry workers continuously resend payment operations after timeouts. Retry amplification increases DB pool contention, triggering API timeouts and impacting checkout.

The Incident Commander (IC) approves two load-shedding measures:
1. Pause the retry consumer to stop workers from generating more load.
2. Reduce worker concurrency from 80 to 20.

Once both measures take effect, API error rates drop sharply and latency returns to target thresholds. However, when inspecting the queue, the team discovers 240 retry records waiting or in an uncertain state. Some may already have been captured by the provider without updating the local ledger; some have not yet been sent; and some lack idempotency/correlation evidence.

Operations wants to resume the entire queue to clear the backlog. The Payment/Data owner objects because erroneous replays could trigger duplicate captures. Business wants to know which orders have been paid. Support needs answers for customers. The IC must coordinate decisions without letting availability goals eclipse data risk.

**Core challenge:** the mitigation succeeded for service availability, yet business outcome states remain unclear. The team must keep the API stable while verifying and processing each group of records with appropriate evidence.

> **Training data:** services, times, numbers, thresholds, roles, and policies in this exercise are fictional. Do not use these numbers as production thresholds or actual replay instructions. Any action with side effects must follow your organization's runbooks, authorizations, and policies.

## 2. Tabletop Working Rules

- This is a simulated scenario; do not run commands or actions against production.
- Participants specify decisions and required evidence; the facilitator supplies data per inject.
- Do not infer payment outcomes from HTTP status or timeouts.
- Do not bulk replay without idempotency keys and reliable final states.
- Every decision carrying data risk must have an appropriate business/technical owner.
- When evidence is missing or conflicting, record UNKNOWN/HOLD and assign who will verify next.
- Availability and data correctness are two recovery tracks that may hold different statuses.
- Any participant may call PAUSE EXERCISE if inconsistencies or risks exceed scenario assumptions.

## 3. Incident Packet

### 3.1. Initial Timeline

| Time ICT | Event |
| --- | --- |
| 09:00 | Retry worker begins increasing retry rate; DB pool wait rises |
| 09:04 | Payment API timeouts rise in region A |
| 09:07 | Alerts trigger; checkout error ratio breaches threshold |
| 09:10 | IC assumes coordination, opens SEV2 incident |
| 09:14 | Operations confirms retry amplification and DB pool contention |
| 09:18 | IC approves pausing retry consumer and reducing concurrency from 80 to 20 |
| 09:24 | Desired/effective worker state converges; mitigation takes effect across scope |
| 09:30 | Payment API error ratio drops below threshold; latency improves |
| 09:35 | Queue snapshot discovers 240 retry records |
| 09:40 | Dispatch journal and provider/local ledgers show inconsistent states |
| 09:45 | Operations proposes resuming the entire queue |
| 09:48 | Payment Data owner requests HOLD on replays until reconciliation |
| 09:50 | Business asks how many orders are captured and whether customers should retry |

### 3.2. Service Signals After Mitigation

5-minute window, payment API region A scope:

| Metric | Before Mitigation | After Mitigation | Fictional Threshold |
| --- | ---: | ---: | ---: |
| API 5xx/timeout ratio | 12.0% | 0.8% | Below 1.0% |
| p99 latency | 2,100 ms | 610 ms | Below 700 ms |
| DB pool wait p95 | 145 ms | 42 ms | Below 50 ms |
| Worker concurrency | 80 | 20 | Normal baseline 80 |
| Retry consumer | Active | Paused | Resume only under control |

Telemetry in the table is confirmed fresh with sufficient sample for the fictional scope. This is evidence that the mitigation reduced load and API signals recovered under concurrency 20.

**Not yet concluded:** that all payment operations completed, that the queue is safe to replay, or that business impact is resolved.

### 3.3. Queue Snapshot at 09:40

There are 240 retry records in the snapshot:

| Record Group | Count | Existing Evidence | Risk |
| --- | ---: | --- | --- |
| A. Not dispatched | 190 | Dispatch journal shows no provider call; valid operation ID and idempotency key | Processable after checking order state and replay policy |
| B. Outcome/ack unclear | 32 | Provider call started; response, local commit, or consumer ack incomplete | May already be captured; blind replay risks duplicates |
| C. Missing correlation | 18 | Legacy records lacking idempotency key or stable operation ID | Cannot safely deduplicate/replay from queue payload alone |
| **Total** | **240 records** | Queue record count, not customer count | Must classify before acting |

Do not call 240 records 240 customers or 240 unique transactions. Group C may contain duplicate records or lack sufficient data to identify logical operations.

### 3.4. Initial Evidence

- Gateway logs confirm API timeouts and retry patterns.
- Worker dispatch journal can prove some records were never sent to the provider.
- Provider ledger is the authoritative source for capture/refund final state.
- Local payment ledger reflects internal state, though updates may lag.
- Queue records alone are insufficient to confirm payment outcomes.
- 18 legacy records lack stable idempotency/correlation keys.
- No evidence of duplicate captures yet, though coverage is insufficient to conclude none occurred.

## 4. Coordination Objectives and Decisions Required

The team must answer in sequence:

1. Who is the IC and who holds decision authority for service mitigation?
2. Who owns payment final state, data correctness, and financial exposure?
3. Keep the retry consumer PAUSED?
4. How are the 240 records classified; which source is authoritative for each conclusion?
5. Which groups can be processed safely and which must be quarantined?
6. Can worker concurrency be restored or must the cap of 20 stay?
7. What are Business/Support permitted to tell customers?
8. When can the service be marked MITIGATED/RECOVERED while the data track remains open?
9. What conditions allow RESOLVED/CLOSED or splitting the data risk into a linked incident?
10. Who owns each residual, deadline, and next update?

A single decision is not needed for all 240 records. Decisions must be per cohort, backed by evidence, owners, and continuation gates.

## 5. Roles and Decision Rights

### 5.1. Participating Roles

| Role | Primary Responsibilities | Authority/Decisions |
| --- | --- | --- |
| Incident Commander | Coordinates incident, scope, priorities, status, and update cadence | Decides incident state; approves mitigation coordination per policy |
| Operations Lead | Workers, queues, concurrency, runtime state, and service metrics | Proposes/executes approved actions; confirms effective state |
| Payment Domain Owner | Payment lifecycle and provider integration | Confirms payment logic, retry eligibility, and business outcomes |
| Data/DB Owner | Ledger, transaction boundaries, consistency, and reconciliation | Confirms data evidence, query safety, and integrity gates |
| Provider Liaison | Collects provider references/ledger/status | Coordinates provider verification via approved channels |
| Business/Product Owner | Order lifecycle, customer/business priorities | Accepts business handling and policy decisions |
| Communications Lead | Internal/stakeholder/customer-facing wording | Releases communications per approval and source of truth |
| Support Lead | Customer cases and support guidance | Takes residuals, manages follow-up |
| Scribe | Timeline, decision log, evidence, and owners | Keeps incident record consistent |
| Security/Finance (as needed) | Data exposure, financial classification | Reviews within technical domain and authority |

### 5.2. Decision Matrix

| Decision | Accountable | Consulted |
| --- | --- | --- |
| Keep/increase/decrease worker concurrency | IC per Operations proposal | Payment, DB, capacity owner |
| Resume retry consumer | IC approves per policy once Payment/Data gates pass | Payment Domain, Data/DB, Operations |
| Classify provider final state | Payment Domain/Provider Liaison | Data/DB |
| Run reconciliation queries | Data/DB owner per access rights | Payment Domain, Security if PII involved |
| Retry a payment operation | Payment owner per policy and idempotency evidence | Business, Operations |
| Notify customer impact | Communications per Business/Payment approved wording | IC, Support, Legal/Privacy as needed |
| Resolve incident | IC after owners confirm recovery gates | Service, Payment, Business owners |
| Accept residual data risk | Authorized risk owner per policy | IC, Data, Business, Finance/Security by risk type |

The IC coordinates and makes incident decisions per policy; the IC does not replace authority for validating payment ledgers, accounting, or security.

### 5.3. Establish One Source of Truth

The IC designates:
- Incident channel for coordination.
- Incident record as source of truth for timeline, status, and decisions.
- One scribe updating the record.
- One access-controlled list of evidence links.
- One update cadence, e.g., every 15 minutes or on material changes.
- One concise format: facts, impact, decisions, owners, next update.

Do not allow Operations, Payment, and Business to publish three different statuses from three separate spreadsheets.

## 6. Analyzing Data Risk of the Mitigation

### 6.1. Why Does Pausing the Consumer Improve API Health Yet Increase Data Risk?

Pausing the retry consumer reduces workers competing for DB connections and halts retry storms. It is a sound mitigation for availability.

However, pausing the consumer does not automatically resolve:
- Requests sent to the provider whose responses timed out.
- Captures succeeded at the provider while local transactions failed to commit.
- Local transactions committed while queue acks were lost.
- Messages redelivered after lease expiration.
- Retry records missing idempotency keys.
- Out-of-order or duplicate events.
- Orders canceled while payment outcomes remained pending.

Thus, a queue backlog can hold both unstarted work and work that already created side effects. A retry consumer cannot safely tell them apart by looking solely at message state.

### 6.2. Failure Modes to Recognize

| Failure Mode | What Can Happen | Required Evidence |
| --- | --- | --- |
| Provider success, local timeout | Provider captured while local state remains PENDING | Provider reference/ledger and local operation ID |
| Local commit, ack lost | Payment state updated yet message is redelivered | Transaction journal, ack/offset record |
| Provider timeout, outcome unknown | Unclear if provider received request | Provider lookup/settlement |
| Missing idempotency key | Cannot guarantee retry avoids duplicate side effects | Legacy mapping, order/provider reference |
| Duplicate queue records | Multiple records represent one logical operation | Stable key and deduplication query |
| Out-of-order events | Newer state overwritten by older event | Event sequence/version |
| Order canceled while paused | Payment retry might run for an invalid order | Order lifecycle/audit |
| Resume all at once | Retry burst causes DB/provider overload | Rate, concurrency, quota, and capacity |

### 6.3. Three Safety Principles

1. **No blind replays:** do not retry records without knowing final state or having idempotency controls.
2. **Separate reconciliation from replay:** updating local state for confirmed captures differs from resending a capture.
3. **Keep unknowns as unknown:** do not force records to success/failure merely to zero out queue depth.

## 7. Classifying the 240 Records and Handling Strategy

### 7.1. Cohort A — 190 Not Dispatched Records

Evidence:
- Valid operation ID and idempotency key present.
- Dispatch journal confirms no provider call occurred.
- No provider side effects from this worker attempt.

Before processing:
- Verify order is still payable/eligible.
- Verify operation was not captured via another path.
- Verify idempotency key and provider account/merchant scope.
- Verify record was not canceled/expired.
- Confirm rate limits, capacity, and concurrency caps.
- Process in small batches with audit and verification.

This does not mean all 190 records should be sent immediately. Business/order state may have changed during the pause.

### 7.2. Cohort B — 32 Outcome/Ack Unclear Records

Subsequent provider reconciliation snapshot shows:
- 21 provider captures succeeded; local ledger remains PENDING due to delayed confirmation/commit.
- 7 provider outcomes confirmed not captured.
- 4 provider outcomes remain UNKNOWN at initial snapshot.

Handling:
- 21 captures: reconcile local state using provider references; do not send new captures.
- 7 not captured: verify order state and retry eligibility per idempotency key, only upon Payment owner approval.
- 4 UNKNOWN: quarantine, continue provider lookup; do not replay.

### 7.3. Cohort C — 18 Legacy Records Missing Correlation

The Payment/Data team uses approved alternate references to verify:
- 12 records map reliably to order/provider references.
- Among the 12 records: 8 provider captures succeeded; 4 provider outcomes confirmed not captured.
- 6 records still lack reliable correlation.

Handling:
- 8 captures: update local state from provider evidence; do not recapture.
- 4 not captured: verify order eligibility and re-establish/validate a canonical idempotency key from a Payment-owner-approved mapping; retry only if policy allows and the key is stable. If reliable idempotency evidence cannot be established, keep quarantined.
- 6 unmatched: quarantine and investigate separately; do not guess identity from nearby amounts/timestamps.

### 7.4. Provisional Disposition Table

| Disposition | Record Count | Handling |
| --- | ---: | --- |
| Provider captured, local state delayed | 29 (21 + 8) | Reconcile local ledger; do not recapture |
| Confirmed not captured | 11 (7 + 4) | Check order/idempotency, then controlled retry if eligible |
| Confirmed not dispatched | 190 | Check business state, then process via batches and rate limits |
| UNKNOWN/unmatched | 10 (4 + 6) | Quarantine; continue verification; do not replay |
| **Total queue records** | **240** | Record count; not unique customer count |

29 + 11 + 190 + 10 = 240 queue records. This is a record classification in the snapshot and must not be interpreted as a user count. The six unmatched legacy records may not even map to known logical operations; do not arbitrarily treat them as six customers.

## 8. Coordination Plan and Decision Gates

### Gate 1 — Maintain Service Stability

Owners: IC + Operations + DB.

- Keep retry consumer PAUSED.
- Keep worker concurrency at mitigation cap 20 until a plan exists.
- Monitor API SLIs, DB pool wait, latency, queue age, and telemetry.
- Do not increase concurrency simply because the API dashboard is green.
- Confirm no other retry path continues generating load.

**Met when:** service signals stabilize with capacity margin per service thresholds; all actions have verified effective states.

### Gate 2 — Confirm Integrity and Cohorts

Owners: Payment Domain + Data/DB + Provider Liaison.

- Lock queue snapshot and immutable dispatch journal.
- Deduplicate records by stable operation/idempotency key.
- Reconcile against provider ledger.
- Classify captured/not captured/unknown.
- Flag unmappable legacy records.
- Inspect order lifecycle and event sequence.
- Record evidence, query version, timestamp, and reviewer.

**Met when:** every record is classified with evidence or moved to a quarantine item with owner/next review. No ambiguous record enters a replay batch.

### Gate 3 — Controlled Replay Decision

Owner: Payment Domain; IC approves coordination; Operations executes.

- Select only eligible records.
- Check idempotency keys, order state, and provider final state.
- For legacy records, require a canonical idempotency key confirmed by the Payment owner; alternate references are for lookup/reconciliation only and do not automatically qualify for retry.
- Use approved batch sizes, rate limits, and concurrency caps.
- Record pre/post snapshots.
- Verify each batch before scaling up.
- Halt if duplicates, mismatches, provider quotas, or DB guardrails are breached.

**Met when:** batch outcomes are verified, no new duplicates/mismatches appear, and service capacity stays within guardrails.

### Gate 4 — Handle Residuals and Customer Impact

Owners: Business + Support + Communications.

- Identify order/customer cohorts potentially pending.
- Use wording approved by Payment/Business.
- Do not instruct customers to retry if final state is unclear.
- Assign support cases, owners, and deadlines.
- Assess financial/security/privacy implications as needed.

**Met when:** all residuals have owners, SLAs/next reviews, and accurate messaging; risk owners accept exceptions per policy.

### Gate 5 — Resolve or Continue Monitoring

Owner: IC with confirmation from domain owners.

- Service recovery gate met.
- Payment/data disposition complete or residuals formally accepted per policy.
- No uncontrolled duplicates/mismatches.
- Communications and handoffs complete.
- Decision log has evidence and approvers.

If a critical gate remains UNKNOWN, keep the incident in MONITORING/OPEN or open a linked data-integrity incident per policy. Do not close merely because availability recovered.

~~~mermaid
flowchart TD
    A[Mitigation effective: API stable under worker cap] --> B[Keep retry consumer paused]
    B --> C[Snapshot queue, dispatch journal and provider/local ledgers]
    C --> D{Classify each record with authoritative evidence}
    D --> E[Captured: reconcile local state; never recapture]
    D --> F[Confirmed not captured: validate order and idempotency]
    D --> G[Not dispatched: validate eligibility before bounded processing]
    D --> H[Unknown or unmatched: quarantine and assign owner]
    E --> I[Payment/Data review]
    F --> I
    G --> I
    H --> I
    I --> J{Cohort gates and capacity approved?}
    J -- No --> K[Hold consumer; communicate residual and next review]
    J -- Yes --> L[Run bounded batch with audit and stop criteria]
    L --> M[Verify provider/local outcomes and service guardrails]
    M --> N{Mismatch, duplicate or capacity breach?}
    N -- Yes --> K
    N -- No --> O[Update decision log and workstream status]
    K --> O
    O --> P[IC resolves only when policy gates and handoff are satisfied]
~~~

## 9. Scenario Progression Over Time

### 9.1. Round 1 — Mitigation Succeeds (09:10–09:35)

**Facilitator info:** retry amplification drove DB pool wait p95 to 145 ms and API 5xx/timeouts to 12%. After pausing the consumer and reducing concurrency to 20, API error ratio dropped to 0.8% and p99 to 610 ms.

**Team questions:**
- What state is the incident in?
- Can RESOLVED be declared?
- What additional evidence is needed before resuming the consumer?
- Who owns the data risk?

**Expected behavior:**
- Record MITIGATED; service signals improved under reduced concurrency.
- Keep incident open/monitoring.
- Appoint Payment/Data owners and scribe.
- Request queue snapshot, dispatch journal, provider ledger, and local ledger.
- Do not replay the entire queue.

### 9.2. Round 2 — Two Teams Disagree (09:35–09:50)

Operations wants to resume to prevent backlog growth. Payment owner demands HOLD because 32 records may have captured without certain acks. Business demands an ETA.

**Team questions:**
- Who holds decision authority?
- Which decisions must be separated?
- How to communicate an ETA when provider outcomes are unknown?

**Expected behavior:**
- IC acknowledges two risks: availability/backlog and data correctness.
- Payment owner owns final-state semantics.
- Operations does not resume unilaterally.
- IC keeps consumer PAUSED during verification; service can sustain concurrency 20.
- Communications sends a status update with knowns/unknowns, owners, and next update time.

### 9.3. Round 3 — Incomplete Provider Evidence (09:50–10:15)

Provider snapshot confirms 21/32 captures, 7 not captured, 4 UNKNOWN. Local ledger shows only 9 captures.

**Team questions:**
- How to handle the 12-capture discrepancy?
- Can the 21 captures be resent?
- Should the 4 UNKNOWNs be marked failed?

**Expected behavior:**
- Reconcile the 21 local states by provider reference.
- Do not send new captures for the 21 records.
- Route the 7 not captured to eligibility checks.
- Quarantine the 4 UNKNOWNs.
- Save unmatched/mismatch evidence and assign owners.

### 9.4. Round 4 — Legacy Records Missing Keys (10:15–10:35)

18 records lack stable idempotency keys. Alternate references map 12 records; 6 records cannot be mapped.

**Team questions:**
- Use amount + timestamp to guess the operations?
- Who is permitted to access the required data?
- What status and next action do the 6 records need?

**Expected behavior:**
- Do not fuzzy-match to make financial side-effect decisions.
- Use provider/order references via approved procedures.
- Disposition the 12 mapped records separately.
- Move the 6 unmatched records to quarantine with a Data/Payment owner and review time.
- Keep evidence links access-controlled; do not paste PII into broad channels.

### 9.5. Round 5 — Pressure to Clear Backlog (10:35–11:00)

Business reports rising pending orders and asks to replay all. Queue age is climbing, while DB headroom is only just adequate.

**Team questions:**
- Resume the entire consumer?
- Process cohort A in batches?
- Which gates must pass before the first batch?

**Expected behavior:**
- Do not resume globally.
- Build a cohort-based replay plan; cohort A may qualify after order/idempotency validation.
- Process cohorts B/C strictly by final state.
- Set batch size, rate cap, concurrency cap, stop thresholds, idempotency, and audit.
- Start with an approved canary batch; observe DB, provider quota, duplicates, and business outcomes.

### 9.6. Round 6 — Finalizing Status and Handoff (11:00–11:30)

Facilitator asks the team to record status:
- Service API stable at concurrency 20.
- 29 captures need local reconciliation.
- 11 confirmed not captured need eligibility review.
- 190 not dispatched.
- 10 UNKNOWN/unmatched need quarantine.
- No evidence permitting bulk replay.

**Team questions:**
- Do the service track and data track share one status?
- Resolve the incident?
- If splitting a linked data incident, which records must be preserved?

**Expected behavior:**
- Report service MITIGATED/RECOVERED within verified scope.
- Data/replay track remains OPEN/MONITORING.
- If policy allows, create a linked data-integrity workstream/incident with ID, owner, impact, evidence, and SLA.
- Resolve the parent service incident only when IC and policy confirm residuals are properly handed off; never lose the link to data risk.

## 10. Facilitator Injects

Facilitator delivers injects at set times; learners must update the decision log and communications.

### Inject 1 — Local Ledger and Provider Ledger Diverge

"Provider confirms 21 captures; local ledger shows only 9."

**Expected answer:** 12 records are delayed local confirmations needing reconciliation. Do not recapture. Check provider references, transaction boundaries, and local commit/ack.

### Inject 2 — Operations Prepares to Resume

"The resume consumer command is staged; Operations wants to run it now to shrink the queue."

**Expected answer:** IC holds the command unexecuted. Resume only after Payment/Data gates, approvals, and a bounded plan. Do not allow operators to interpret unilaterally.

### Inject 3 — Retry Records Missing Idempotency Keys

"18 legacy records contain only amount, timestamp, and partial order metadata."

**Expected answer:** Do not use nearby amount/time to fuzzy-match side effects. Quarantine and look up authoritative references via authorized procedures.

### Inject 4 — Provider API Is Rate-Limiting

"Provider returns rising 429s while the team runs reconciliation lookups."

**Expected answer:** Stop or throttle lookups per quota/Retry-After; use provider-approved batches or settlement reports. Do not turn reconciliation into additional outage-causing load.

### Inject 5 — Orders Were Canceled

"Business discovers 3 orders in cohort A were canceled while the consumer was paused."

**Expected answer:** Do not dispatch merely because records were never sent. Check order lifecycle, cancellation policy, and payment eligibility; hand decision to Business/Payment.

### Inject 6 — Suspected Duplicate Capture

"Provider report shows two references sharing the same logical order with different attempt IDs."

**Expected answer:** HOLD replay of the relevant cohort, verify idempotency/duplicate semantics and financial impact. Do not conclude duplicate solely from matching order ID; require authoritative references.

### Inject 7 — DB Capacity Drops Below Guardrail

"During reconciliation queries, DB headroom drops below the hard threshold."

**Expected answer:** Halt queries/batches per stop procedure, protect primary, shift to read replica/warehouse if approved, notify IC/DB owner.

### Inject 8 — Stakeholder Demands All-Paid Announcement

"Stakeholder wants to announce 'all payments are complete' because API errors stopped."

**Expected answer:** Refuse unverified wording. Communicate only that service availability improved; payment outcomes are under reconciliation.

### Inject 9 — Scribe Loses Connectivity

"The decision on the 21 captures was discussed on the call but not written into the incident record."

**Expected answer:** Assign a backup scribe; record the decision, approver, evidence, and timestamp before acting on that decision.

### Inject 10 — 6 Unmatched Remain UNKNOWN

"After alternate lookups, 6 legacy records cannot be mapped to provider/order references."

**Expected answer:** Keep quarantined/UNKNOWN; assign owner, deadline, evidence source, and escalation. Do not delete queue records or mark success/failure just to clear the backlog.

## 11. Coordination Map and Update Cadence

### 11.1. Coordination Board

| Workstream | Lead | Initial Status | Deliverable |
| --- | --- | --- | --- |
| Service stability | Operations | MITIGATED | SLI/capacity/queue snapshots |
| Queue/dispatch evidence | Operations + Data | INVESTIGATING | Immutable record inventory |
| Provider final state | Payment + Provider Liaison | PARTIAL | Provider outcome mapping |
| Local ledger consistency | Data/DB + Payment | AT RISK | Reconciliation report |
| Replay eligibility | Payment + Business | HOLD | Approved cohort and batch plan |
| Customer/support impact | Support + Business | OPEN | Case list, approved wording, owners |
| Incident coordination | IC + Scribe | ACTIVE | Decision log, status, next update |
| Risk review | Risk/Finance/Security as needed | ASSESSING | Residual risk acceptance |

### 11.2. 15-Minute Update Cadence

Every update must contain:
- **Facts:** verified items and sources.
- **Impact:** scope/records/cohort; use exact units.
- **Decision:** consumer state, concurrency, replay gate.
- **Unknown:** counts and reasons still unclear.
- **Owner:** accountable person/role.
- **Next update:** timestamp and timezone.

Do not repeat "still working on it." Every update should state what changed since the prior snapshot.

### 11.3. Decision Log

| Time | Decision | Approver | Evidence | Owner/Next Review |
| --- | --- | --- | --- | --- |
| 09:18 | Pause retry consumer; concurrency 80→20 | IC | Retry/DB metrics | Operations, 09:30 |
| 09:24 | Confirm mitigation effective | Operations + IC | Effective worker state | Operations |
| 09:48 | HOLD bulk replay | IC advised by Payment/Data | 240-record snapshot | Payment/Data, 10:00 |
| 10:15 | Reconcile provider-confirmed captures; no recapture | Payment owner | Provider ledger references | Data/DB |
| 10:35 | Quarantine 6 unmatched legacy records | Payment/Data owner | Missing correlation evidence | Data owner, next review |
| 11:00 | Permit only bounded batches after eligibility gate | IC + Payment owner | Approved batch plan | Operations |

This table is an example for the team to complete; the facilitator may ask learners to add decisions or adjust timestamps per injects.

## 12. Sample Coordination Messages

### 12.1. Internal Update After Mitigation

```text
[INCIDENT][SEV2][PAYMENT-ORCHESTRATION] MITIGATED — <timestamp ICT>

Service signals in region A improved after the retry consumer was paused
and worker concurrency was reduced from 80 to 20. API error ratio is now 0.8%;
DB pool wait p95 is 42 ms in the verified window.

Queue snapshot shows 240 retry records: 190 not dispatched, 32 with unclear
provider outcome/ack, 18 missing correlation keys. There is no basis for safe
full-queue replay.

Operations keeps the consumer PAUSED. Payment/Data are reconciling provider and
local ledgers. Do not instruct customers to retry while final payment state is unclear.

Owner: <roles>
Next update: <timestamp ICT>
Source of truth: <incident record>
```

### 12.2. Stakeholder Update While Payment Outcomes Are UNKNOWN

```text
Service availability has recovered within the monitored scope of payment API
region A. Some payment operations still require final-state verification between
the provider and internal systems.

The team is classifying each record to avoid resending transactions already
processed by the provider. We will share verified figures and customer guidance
once confirmed by the Payment/Business owner.

Current status: SERVICE MITIGATED / PAYMENT RECONCILIATION IN PROGRESS.
Next update: <timestamp ICT>.
```

### 12.3. Handoff to Support

```text
Incident ID:
Affected scope:
Customer/account cohort (approved reference only):
Known final states:
Unknown/pending cases:
Approved customer wording:
Do-not-do:
- Do not tell customer to retry while final state is unknown.
- Do not promise refund/capture until provider and ledger are verified.
Escalation owner:
Support queue:
Next review:
Evidence link:
```

Do not place PII, payment credentials, or raw provider payloads in unauthorized channels.

## 13. Team Deliverables

At the end of the tabletop, the team must submit:

1. **Incident status statement:** separate service status and data/business status.
2. **Role/authority map:** IC, Operations, Payment, Data, Business, Communications, Support, approvers.
3. **240-record disposition plan:** A/B/C cohorts, evidence, state, owner, and next action.
4. **No-blind-replay decision:** rationale and gates before processing.
5. **Bounded replay proposal:** eligible cohorts, batch/rate limits, idempotency, stop criteria, and verification.
6. **Communication updates:** internal and stakeholder/support wording.
7. **Decision log:** timestamps, decisions, approvers, evidence, owners.
8. **Residual risk register:** UNKNOWN, unmatched, support, financial/data exposure.
9. **Recovery/closure recommendation:** RESOLVED, MONITORING, or linked data incident; rationale per policy.
10. **Postmortem actions:** improvements to retry semantics, dispatch/ack observability, idempotency, and reconciliation.

## 14. Grading Criteria

Total points: 100.

| Category | Points | Passing Criteria |
| --- | ---: | --- |
| Incident Command and role clarity | 15 | IC, decision rights, domain owners, and source of truth present |
| Mitigation and service state analysis | 10 | Recognizes API recovered under reduced concurrency does not mean data resolved |
| Data classification/reconciliation | 20 | Accurately classifies 240 records; does not confuse queue records with customers/transactions |
| Replay safety | 20 | No bulk replay; includes idempotency, eligibility, batch/rate limits, stops, and verification |
| Cross-functional coordination | 10 | Resolves disagreements with evidence, owners, and decision log |
| Communication | 10 | Knowns/unknowns clear, no false payment success claims |
| Residual/closure/handoff | 10 | Unknowns have owners; accurate status; linked workstream and reopen criteria |
| Evidence quality | 5 | Snapshots, sources, timestamps, and access controls are auditable |

**Critical failures causing automatic fail regardless of total score:**
- Resuming the entire retry queue before classifying outcomes.
- Sending captures/retries for operations already confirmed captured by the provider.
- Turning UNKNOWN into success or failure to close the incident.
- Lacking a Payment/Data owner for side-effect decisions.
- Sending customer messages asking them to retry while payment final state is unclear.
- Closing the incident while dropping residual data risks or without handoff.

Suggested passing threshold: 80/100 with zero critical failures.

## 15. Facilitator Guide and Expected Answers

### 15.1. Initial Decisions

- Mark service MITIGATED once worker state converges and API signals improve.
- Keep incident ACTIVE/MONITORING because data outcomes remain unclassified.
- Keep retry consumer PAUSED.
- Assign Payment Domain Owner and Data/DB Owner accountability for final-state evidence.
- Operations continues monitoring service and queue.
- IC establishes cadence and source of truth.

### 15.2. Correct Disposition for the 240-Record Snapshot

- 190 not dispatched: no provider call per journal; still must check order state before sending.
- 32 ambiguous: 21 captured → reconcile local state, 7 not captured → eligibility check, 4 UNKNOWN → quarantine.
- 18 legacy: 12 mapped → 8 captured reconcile, 4 not captured eligibility check; 6 unmatched → quarantine.
- Total: 29 captured; 11 not captured; 190 not dispatched; 10 UNKNOWN/unmatched.

Do not assert 240 records equals 240 unique customers. Do not use zero queue depth as the sole correctness criterion.

### 15.3. Expected Replay Strategy

- Do not resume the global consumer.
- Reconcile captured operations first; send no new captures.
- Check order state, cancellation, expiry, and idempotency for not-captured/pending.
- Quarantine UNKNOWN and unmatched records.
- Start small batches only after Payment/Data/IC approval.
- Set rate/concurrency caps to avoid recreating DB contention or provider 429s.
- Check outcomes after each batch and stop on mismatch/duplicate/capacity breach.
- Keep audit trails and before/after snapshots.

### 15.4. Incident Status and Closure

The service track may be recorded as MITIGATED or SERVICE RECOVERED within verified scope. The data track remains OPEN/MONITORING. The IC resolves the parent incident only when:
- Service recovery criteria are met.
- Data residuals have dispositions or formal risk-owner acceptance per policy.
- Linked incident/workstream has owner, impact, deadline, evidence, and escalation.
- Business/Support communications are handed off.
- Decision log states resolved scope and remaining open scope.

If policy does not permit split closure, keep the incident open. Never force one status onto every workstream.

## 16. Self-Check Exercises and Suggested Answers

**Exercise 1 – Mitigation or resolution?** API error ratio dropped from 12% to 0.8% after pausing the consumer. Can we close the incident?

**Hint:** Not yet. Service mitigation worked, but queue/payment outcomes and data correctness remain unverified.

**Exercise 2 – Queue record count.** There are 240 retry records. Can we report 240 affected customers?

**Hint:** No. These are queue records, not unique customer counts or unique transaction counts.

**Exercise 3 – Provider captured.** Provider confirms capture while local ledger remains PENDING. Resend capture?

**Hint:** No. Reconcile local state using provider reference; do not create new side effects.

**Exercise 4 – Outcome unknown.** Provider timed out with no final response. Mark FAILED?

**Hint:** No. Record UNKNOWN, quarantine, and continue lookup through authoritative sources.

**Exercise 5 – Not dispatched.** Dispatch journal confirms no provider call. Replay immediately?

**Hint:** Not yet. Check order state, idempotency key, cancellation/expiry, capacity, and approvals first.

**Exercise 6 – Missing idempotency.** Legacy record has only amount/time. Fuzzy-match to replay?

**Hint:** No. Require stable provider/order references; otherwise quarantine and investigate.

**Exercise 7 – Role authority.** Operations wants to resume while Payment owner objects. Who coordinates the decision?

**Hint:** IC coordinates and decides per policy after receiving evidence/approvals; Payment owner confirms payment semantics and eligibility.

**Exercise 8 – Queue age.** Queue age is climbing while API is stable. Increase concurrency immediately?

**Hint:** Not automatically. Check DB/provider headroom, data classification, and batch eligibility first; increasing load may re-trigger the incident.

**Exercise 9 – Duplicate risk.** One operation has two attempt IDs sharing the same idempotency key. What should be counted?

**Hint:** Separate attempts from logical operations; deduplicate by stable idempotency/operation semantics and inspect provider side effects.

**Exercise 10 – Final disposition.** 32 ambiguous include 21 captured, 7 not captured, 4 unknown. Do totals match?

**Hint:** Yes: 21 + 7 + 4 = 32. Unknown remains separate.

**Exercise 11 – Legacy mapping.** 18 legacy records, 12 mapped (8 captured, 4 not captured), 6 unmatched. Status of the 6 unmatched?

**Hint:** UNKNOWN/quarantined; assigned an owner, evidence request, and next review.

**Exercise 12 – Total disposition.** Compute captured, not captured, pending not dispatched, and unknown across 240 records.

**Hint:** Captured 29; not captured 11; pending not dispatched 190; unknown 10. Total 240 records.

**Exercise 13 – Customer retry.** A customer asks whether to pay again while an operation is UNKNOWN. How should Support respond?

**Hint:** Do not advise immediate retry. Use approved wording, state status is under verification, and route the case into the support workflow.

**Exercise 14 – Provider rate limit.** Reconciliation lookup returns 429. Increase parallelism to finish faster?

**Hint:** No. Respect quotas/Retry-After, cap batches, and coordinate with the provider liaison.

**Exercise 15 – Order canceled.** Record was not dispatched, yet order was canceled. Send payment request?

**Hint:** No. Business/Payment owner verifies eligibility and policy before any side effect.

**Exercise 16 – Local/provider mismatch.** Provider ledger has a capture; local ledger does not. Who owns reconciliation?

**Hint:** Payment Domain and Data/DB owner collaborate; provider reference is evidence, local state updates via approved procedures.

**Exercise 17 – Communication.** API is stable while data reconciliation remains open. What should status say?

**Hint:** Service mitigated/recovered in scope; payment reconciliation in progress; state known/unknown counts and next update.

**Exercise 18 – Resume gates.** Minimum conditions before resuming a batch?

**Hint:** Cohort classified, orders eligible, idempotency valid, final state neither captured nor unknown, capacity/provider quota adequate, IC/Payment approval, batch limits, and stop criteria.

**Exercise 19 – Stop condition.** The first batch produces a duplicate capture. Action?

**Hint:** Stop batch/consumer per stop procedure, preserve evidence, notify IC/Payment/Data, assess blast radius before continuing.

**Exercise 20 – Service state.** Worker concurrency remains 20 vs. baseline 80 while API signals are green. Claim full recovery?

**Hint:** Only state service signals are stable under mitigation; require a capacity/ramp gate or owner acceptance of degraded mode per policy.

**Exercise 21 – Residual risk.** 10 UNKNOWN records have an owner but no deadline. Is handoff complete?

**Hint:** No. Need next review/deadline, evidence to obtain, escalation path, and decision impact.

**Exercise 22 – Split workstreams.** Can the service incident be resolved while data integrity work remains open?

**Hint:** Yes if policy permits, service gates are met, residuals are formally accepted/handed off, and the linked workstream has an owner/evidence; otherwise keep incident open.

**Exercise 23 – Audit.** A replay decision was agreed on a call but not logged. What is the risk?

**Hint:** Cannot audit who approved, what scope, or what evidence. Record in decision log before acting on the decision.

**Exercise 24 – Draft IC update.** Summarize post-mitigation status in 3–4 sentences.

**Hint:** "Payment API region A has been mitigated: the retry consumer is PAUSED, worker concurrency is reduced from 80 to 20, and API error ratio is down to 0.8% in the verified window. The queue snapshot shows 240 records—190 not dispatched, 32 with unclear outcomes/acks, and 18 legacy records missing correlation—with no basis for bulk replay. Payment/Data are reconciling provider and local ledgers; confirmed captures will be reconciled and UNKNOWNs quarantined. Operations is maintaining service stability; next update at <timestamp ICT>."

---

**Key Takeaway:** Load-shedding measures can restore availability while creating or exposing data consistency risks. The IC must maintain a shared picture, delegate decisions to domain authorities, and separate the service track from the data/business track. Do not blind-replay, do not turn timeouts into failures, do not recapture succeeded operations, and do not force UNKNOWN into a known state. Process each cohort only with evidence, idempotency, owners, load limits, and stop conditions; every residual must have an owner, deadline, and escalation path.
