# Race incident response — Responding to incidents caused by race conditions

## 1. Objectives and scope

A race condition becomes a business incident when concurrent operations cause the system to violate a rule that must hold: refunding beyond limits, redeeming promo codes multiple times, overselling inventory, both canceling and fulfilling an order, or serving data after permissions were revoked.

In the **Race Conditions** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, this lesson focuses on **responding when signs or evidence of a race have already occurred**. Objectives include stopping ongoing damage, preserving evidence, scoping impact, fixing concurrency controls, recovering data, and reopening operations under verifiable criteria.

After this lesson, learners will be able to:

- Distinguish normal contention signals from confirmed invariant violations.
- Choose appropriate containment measures for APIs, workers, queues, and external side effects.
- Reconstruct the chain of checks, decisions, and commits from multiple evidence sources.
- Reconcile data without deleting history or creating duplicate compensating effects.
- Verify the fix using controlled execution schedules and clear reopening criteria.
- Write an incident report stating what is known, what is unknown, and next actions.

NIST SP 800-61 Rev. 3 connects incident response with CSF 2.0 risk management, including preparation, detection, response, and recovery. The workflow in this lesson is an adaptation for business logic races, not a mandatory checklist copied verbatim from NIST. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final)

Examples, schemas, and code in this lesson are illustrative models. Any data modification or external service call during a real incident must go through operational procedures with appropriate authorization; this lesson does not ask you to run illustrative snippets on production.

## 2. Identify the incident accurately before drawing conclusions

Races can stem from a user double-clicking, client retries after timeouts, duplicate worker deliveries, out-of-order callbacks, or deliberate exploitation. An unknown root cause does not eliminate the need to protect business rules, nor is it enough by itself to accuse a user of attacking.

| Signal | What can be inferred | What cannot yet be inferred |
|---|---|---|
| Many requests to the same object in a short time | Contention or retries occurred | The invariant was broken |
| Spike in HTTP 409 or optimistic-lock failures | Guardrails are catching conflicts or system is abnormal | All those requests succeeded |
| Two 200 responses for the same intent | Must inspect idempotency and effects | Two transfers or value grants occurred |
| Two different ledger entries for a single-use grant | Uniqueness violation or model needs clarification | Both external side effects executed |
| Provider confirms two effects exceeding budget | Confirmed external impact per that data | The entire incident scope has been found |
| DB shows only one "valid" state | May simply be the last-write result | No excess effects occurred earlier |

Separate four certainty levels:

1. **Suspicion:** an execution schedule or request pattern worth investigating.
2. **Reproduced vulnerability:** the invariant can be broken in a test environment.
3. **Confirmed data violation:** production evidence shows the rule was broken.
4. **Confirmed external impact:** goods shipped, value transferred, permissions granted, or data actually returned.

Response may begin before all four levels are established. Certainty levels must be documented in reports rather than mixing suspicion with proven damage.

OWASP highlights that critical sections following a read-value, decide, then write pattern can create races in flows such as balance deductions, coupon redemptions, or reservations. Atomicity must protect that exact rule. [OWASP — Business Logic Security](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html)

## 3. Running scenario: two refunds both seeing the old remaining limit

Consider capture C101, currency VND:

- Captured: 1,000,000.
- Successfully refunded: 200,000.
- Two requests R1 and R2 both request refunding an additional 600,000.
- Both read "800,000 remaining refundable" before recording their decisions.

Monetary amounts in the example are integers configured per currency; for VND, illustrated as dong. Never use binary floating point for limit calculations, and never sum across different currencies.

Dangerous schedule:

| Order | R1 | R2 |
|---|---|---|
| 1 | Reads refunded = 200,000 | |
| 2 | | Reads refunded = 200,000 |
| 3 | Checks 600,000 <= 800,000, allows | |
| 4 | | Checks 600,000 <= 800,000, allows |
| 5 | Creates refund F1 and dispatches effect | |
| 6 | | Creates refund F2 and dispatches effect |
| 7 | Writes result | Writes result |

If both effects execute, total refunded is 1,400,000, exceeding the capture by 400,000. These are illustrative figures; a provider might block over-refunds, so actual outcomes must be reconciled rather than inferred from two accepted requests.

The invariant to protect is not just the succeeded total:

```text
total_successfully_refunded
+ total_pending_reserved_or_unknown_refund_obligations
<= refundable_captured_amount
```

An `UNKNOWN` refund after a timeout may still have succeeded. Releasing the limit immediately and accepting a new refund lets the system continue over-issuing.

Related invariants:

- Actors may only request refunds within authorized tenant, object, and scope.
- Approvals bind to the exact transaction, amount, and recipient.
- One refund intent produces at most one valid business effect.
- Distinct intents must still compete on the same capture budget.
- Duplicate or late callbacks must not alter amounts twice.
- Data repairs must not erase evidence or rewrite history as if the incident never happened.

## 4. Organize response around invariants and blast radius

The workflow can be organized as follows:

```mermaid
flowchart TD
    A[Detect signals] --> B[Assess invariant and certainty level]
    B --> C[Contain actions capable of causing damage]
    B --> D[Preserve evidence]
    C --> E[Reconcile scope and in-flight effects]
    D --> E
    E --> F[Reproduce and identify race mechanism]
    F --> G[Fix invariant protection mechanism]
    E --> H[Plan data repair and compensation]
    G --> I[Independent verification]
    H --> I
    I --> J[Controlled reopening]
    J --> K[Monitor invariants and backlog]
    K --> L[Close incident and improve]
    K --> C
```

Do not wait to find the full root cause before containing if damage is ongoing. Conversely, containment must not destroy evidence sources or prevent reconciliation tasks from continuing.

A minimal coordination matrix:

| Responsibility | Tasks |
|---|---|
| Incident commander | Set goals, decide stop/start scope, maintain timeline and owners |
| Business owner | Define invariants, state meanings, compensation basis, and data correctness criteria |
| Application/worker | Map write paths, deploy guardrails and fixes |
| Data/DB | Produce consistent investigation source, evaluate locks/constraints and repair plans |
| External reconciliation | Match effect IDs with real outcomes, resolve UNKNOWNs |
| Verification | Reproduce old schedule, evaluate fix, and verify recovery plan |

One person may hold multiple roles in a small team. What must be preserved is decisions and evidence clear enough for others to verify; the person repairing data must not treat their own fix as proof that reconciliation is finished.

## 5. Containment: blocking the ability to create new effects

### 5.1. Choose the smallest scope that still stops the broken invariant

You can pause refund actions on suspect captures, one tenant, one operation type, or all tasks if scope is not yet established. The stop level must rest on evidence of effect-producing paths, not just the first endpoint appearing in logs.

| Measure | Useful when | Limits to remember |
|---|---|---|
| Disable intake of new actions | Stopping additional intents via API | Workers, admin APIs, and in-flight requests may still run |
| Pause dispatching new effects | Stopping outbox/workers from sending more commands | Already-sent intents or unstopped old workers still need tracking |
| Hold on authoritative aggregate | Blocking all admissions joining the protocol | Legacy paths not checking the hold may still bypass it |
| Restrict suspect objects/tenants | Reducing service blast radius | Insufficient if the same bug exists in other tenants |
| Rate limiting | Slowing exploitation rate and load | A single pair of concurrent requests can still break the rule |
| Reduce concurrency | Temporarily lowering probability in one component | Multiple instances, callbacks, or admin paths still create contention |
| Pause auto-compensation | Preventing wrong compensating side effects | Still need to ingest outcomes and track existing obligations |

Never use "running one replica" or "adding a delay" as proof the race is eliminated. Those are at best temporary risk reductions within a defined scope.

### 5.2. Enumerate every path capable of modifying the same resource

For capture C101, the list may include:

- User APIs, internal APIs, and ops tooling.
- Consumers, retry schedulers, outbox relays, and dead-letter replays.
- Provider callbacks and reconciliation jobs.
- Batch jobs and old application versions still running.
- Data-fix scripts or manual compensation workflows.

Blocking the frontend does not block these paths. Durable guardrails belong near where budget changes or state transitions are authorized.

If using `incident_hold`, checking the hold must participate in the same transaction/lock as admission. Reading a boolean from cache before waiting for a lock does not form an atomic guardrail.

### 5.3. Rolling out containment also has races

Record config/deployment version, effective timestamp, and which processes received the config. Verify old instances, leased jobs, and already-dispatched commands.

Bumping an epoch can block stale write authority if mutation receivers genuinely check the epoch. It does not recall already-sent provider requests or already-issued download URLs. Those possibilities must go on the reconciliation list.

Do not blindly stop every consumer: result-intake consumers, cleanup tasks, or reconciliation jobs may need to continue to drain UNKNOWN states. Separate blocking new side effects from ingesting facts that already happened.

### 5.4. Do not purge backlogs to make dashboards look clean

Queues and outboxes hold business intents that may already be partially executed. Purging them can sever effect ID links or make jobs unrecoverable.

Keep backlogs in a traceable, classifiable state for controlled replay. Never replay before knowing whether a message is a new intent, a retry of the same effect, or an already-processed duplicate.

## 6. Preserve evidence before modifying history

### 6.1. Evidence sources

| Source | Investigation value |
|---|---|
| Request/audit logs | Actor, tenant, action, object, outcome, and correlation |
| Traces | Reads, service calls, retries, and wait durations |
| DB rows and version history | Current state, checked values, recorded mutations |
| Ledger and reservations | Value-grant intents, held limits, and settled effects |
| Outbox/inbox | Event IDs, dispatch state, delivery, and deduplication |
| Provider | Operation references and external side-effect outcomes |
| Build/config snapshots | Code version, feature flags, isolation, and routing during the incident |
| Appropriate DB/broker metadata | Snapshot points, stream positions, or partition/offset to correlate |

OWASP recommends application logs include who, what, where, when, and an interaction identifier to correlate events. Application logs should complement infrastructure logs while stripping unnecessary secrets. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)

Take a consistent investigation copy or snapshot using your platform's tools. Record source, collector, timestamp, snapshot/replication point if applicable, and access scope. A query on a lagging replica does not automatically reflect state when containment took effect.

Do not wait for snapshots to finish before stopping ongoing damage. Clearly record the order of containment and collection actions so investigators understand which changes came from incident response.

### 6.2. Keep raw copies and analysis copies separate

Store raw evidence in a controlled location with restricted edits and access. Copies shared or used for reproduction should have sensitive data redacted.

Checksums can detect later modification of collected files, yet checksums do not prove original log sources were authentic or complete. Proper provenance, access controls, and chain-of-custody records are also required.

Never enable full request-body, token, or payment-data dumps just to "get more logs". Select fields needed for invariants and encode inputs when logging to prevent log injection.

### 6.3. A useful audit event for races

```json
{
  "event": "REFUND_ADMISSION_ATTEMPTED",
  "tenantId": "tenant-a",
  "captureId": "cap-101",
  "logicalOperationId": "refund-intent-12",
  "attemptId": "attempt-2",
  "interactionId": "interaction-8a",
  "actorId": "user-17",
  "amountMinor": 600000,
  "currency": "VND",
  "aggregateVersionRead": 7,
  "expectedVersion": 7,
  "decision": "RESERVATION_ACCEPTED",
  "applicationBuild": "build-example",
  "recordedAt": "2026-11-22T03:00:00.120Z"
}
```

This is illustrative data only. A pre-commit "accepted" log does not prove the transaction committed; you need a matching post-commit event or evidence along with whatever operation/transaction context the system provides.

Distinguish logical operation, attempt, event, and provider operation. Multiple attempts do not necessarily mean multiple effects; conversely, one attempt with buggy code can dispatch multiple effects.

## 7. Reconstruct timelines without confusing timestamps with causality

### 7.1. Locate the check-then-act gap

For each suspect operation, determine:

1. Was data read from primary, replica, cache, or projection?
2. Which value and version were used for the decision?
3. When were permissions, approvals, and limits checked?
4. Which mutation committed and under what conditions?
5. Was the effect sent before or after commit?
6. Were there retries, timeouts, duplicate deliveries, or late callbacks?
7. Which guardrail should have blocked this execution schedule?

An evidence table:

| Event | Evidence | Certainty level |
|---|---|---|
| R1 reads refunded = 200,000 | Trace/test hook or audit capturing read value | Confirmed if recorded by trusted source |
| R2 reads same version | Matching trace/DB history | Confirmed or hypothesis |
| F1 committed | Ledger/transaction record | Confirmed per source |
| F2 committed | Ledger/transaction record | Confirmed per source |
| Provider executes F1 | Provider reference and reconciled outcome | Confirmed external impact |
| Provider executes F2 | No authoritative result yet | Unknown, never assume failed |

If read values were not logged, reproduction can prove **a plausible mechanism**, but reproduction results must never be turned into a claim that production followed those exact steps.

### 7.2. Limits of chronological ordering

Clock skew, buffering, and async logging can cause events to be recorded later even if they happened earlier. Record timezones, known skew/reliability, and distinguish event time from ingestion time.

Certain markers are meaningful only within their own scope:

- Row versions can prove mutation order on the same aggregate.
- Broker offsets establish order only within that partition/stream.
- Assigned transaction IDs are not automatically commit order.
- Commit positions in a DB log interpreted by trusted tools can order events within that DB, without creating a global clock across all shards and providers.
- Traces show call/wait relationships, yet a missing span does not prove an operation never existed.

The goal is constructing **happens-before relationships sufficient to prove invariant violation**, not forcing every log into an artificial absolute order.

## 8. Scope impact with verifiable data

### 8.1. Open investigation windows by version and in-flight state

Do not search only for requests in the few minutes around an alert. Examine:

- When the buggy code or config first became capable of serving traffic.
- Every entry point sharing the rule, including admin and batch paths.
- Backlogs, retries, and callbacks for intents created before containment that finished afterward.
- Objects in abnormal states even if HTTP request logs already expired retention.
- Tenants/shards/regions running different versions.

Document **observed window**, **potentially affected window**, and **reconciled scope** separately. Finding zero cases in a sample does not prove the remainder is unaffected.

### 8.2. Find candidates with read-only queries

The example below uses PostgreSQL and an illustrative schema:

- `payment_capture`: one row per authoritative capture, containing tenant, ID, currency, and captured amount.
- `refund_operation`: one current-state row per logical refund.
- States `RESERVED`, `DISPATCHED`, `UNKNOWN`, `SUCCEEDED` still consume budget under the example policy.
- `FAILED_CONFIRMED` and `RELEASED` no longer consume budget once release conditions are met.

```sql
WITH refund_totals AS (
    SELECT
        tenant_id,
        capture_id,
        currency,
        SUM(CASE
            WHEN state = 'SUCCEEDED' THEN amount_minor
            ELSE 0
        END) AS confirmed_refunded_minor,
        SUM(CASE
            WHEN state IN ('RESERVED', 'DISPATCHED', 'UNKNOWN', 'SUCCEEDED')
                THEN amount_minor
            ELSE 0
        END) AS exposure_minor,
        COUNT(*) FILTER (WHERE state = 'UNKNOWN') AS unknown_count
    FROM refund_operation
    GROUP BY tenant_id, capture_id, currency
)
SELECT
    capture.tenant_id,
    capture.capture_id,
    capture.currency AS capture_currency,
    refunds.currency AS refund_currency,
    capture.captured_minor,
    refunds.confirmed_refunded_minor,
    refunds.exposure_minor,
    refunds.unknown_count
FROM payment_capture AS capture
JOIN refund_totals AS refunds
  ON refunds.tenant_id = capture.tenant_id
 AND refunds.capture_id = capture.capture_id
WHERE refunds.currency <> capture.currency
   OR refunds.confirmed_refunded_minor > capture.captured_minor
   OR refunds.exposure_minor > capture.captured_minor
   OR refunds.unknown_count > 0;
```

The query groups currencies separately. If currencies mismatch, that is a data-error candidate; never interpret cross-currency comparisons as damage in a single unit.

This is an **investigation candidate list**, not a verdict of financial loss:

- Local state may be missing callbacks or misrecorded.
- Multi-row event tables for one effect must be collapsed by canonical identity/version first; do not sum every event as distinct refunds.
- Refunds missing a capture, invalid amounts, wrong tenant links, and missing source data must be reported separately.
- If your state machine differs from the example, redefine the budget-consuming state set.
- Queries on a consistent snapshot must record the source point; queries on live mutating data can see mixed points in time.

Use appropriate investigation copies and bound query impact per system capacity. Never run unplanned full scans on an overloaded primary and worsen loss of observability.

### 8.3. Classify reconciliation results

| Category | Meaning | Next action |
|---|---|---|
| No violation after reconciliation | Retries or lagging projections; actual effect valid | Record evidence and improve observability if needed |
| Duplicate local ledger, one external effect | Misrepresented data | Repair representation/ledger under a traceable plan |
| Two external effects exceeding invariant | Confirmed impact | Prepare business handling plan per effect |
| UNKNOWN effect present | Final obligation unknown | Retain appropriate budget/hold and reconcile |
| Insufficient data | Cannot assert clean | Document gaps and additional requirements |
| Accompanied by permission/tenant error | Not solely a limit race | Expand access-control investigation accordingly |

Never merge "unknown" into "unaffected". Reports should state confirmed figures and unresolved buckets separately.

## 9. Reproduce under control without creating another incident

### 9.1. Use synthetic data and controllable dependencies

Set up an isolated environment with:

- Matching DB engine, isolation level, and relevant constraints.
- Suspect code/build or logic path.
- Minimal fixture satisfying the invariant initially.
- A fake provider able to accept requests, delay responses, and emit duplicate callbacks.
- Two or more clients/threads with barriers at the inspection point.
- Ledger/audit sufficient to inspect outcomes.

Never use real transactions to re-prove damage you already have evidence for. Production load testing, if an organization genuinely needs it, must be a separate operational exercise with clear scope and guardrails.

Scenario reproducing a read-then-write bug:

```text
Given:
  captured = 1,000,000 VND
  confirmed_refunded = 200,000 VND
  no pending reservations

When:
  let T1 read remaining limit and pause before write decision
  let T2 read same limit and pause
  release both to proceed requesting 600,000
  fake provider receives whatever effects are actually dispatched

Then:
  record committed/sent reservations, refund operations, and effects
  evaluate total exposure vs captured
  do not assert solely that two HTTP responses succeeded
```

### 9.2. Place barriers at the right spot when testing the fix

The buggy version lets both transactions reach a post-read barrier. A fix using row locks may prevent the second transaction from ever reaching that barrier because it waits on the first transaction.

Keeping a barrier requiring both to already hold the lock before running will deadlock the test itself. For the fix, synchronize both requests **before admission/lock acquisition**, then inspect commit outcomes under the locking protocol. Use intentional timeouts so tests never hang indefinitely.

A single clean stress test does not prove the fix works. Test specific schedules: same key, different keys, committed with lost response, duplicate callbacks, and unknown side effects.

## 10. Identify the failure mechanism instead of patching symptoms

| Mechanism | Investigation question | Typical appropriate defense |
|---|---|---|
| Check-then-act | Are condition checks and mutation atomic? | Conditional UPDATE or aggregate lock |
| Lost update | Does saving stale data overwrite newer values? | Version/CAS and mutations from current values |
| Write skew | Do two transactions edit different rows yet break one rule? | Guard row, matching constraint, or serializable with retry |
| Duplicate execution | Is an intent re-processed after timeout/redelivery? | Idempotency and ledger identity |
| State transition race | Do cancel, approve, complete share an arbitration source? | State machine and conditional state transitions |
| Stale authorization | Did permissions change between check and side effect? | Point-of-use check, epoch, and proper admission |
| Cross-service gap | Are DB commits and external effects durably coordinated? | Outbox, effect journal, and reconciliation |
| Stale worker | Did lease expire while process still wrote? | Fencing at the mutation receiver |
| Read replica/cache | Were decisions based on stale limits or permissions? | Authoritative source for admission |

You must explain all three parts:

1. Which invariant broke?
2. Which execution schedule produced the violation?
3. Why did existing mechanisms fail to block that schedule?

For instance, root cause should not stop at "the user sent two requests". The system must tolerate retries and concurrency within its contract. Similarly, "missing transaction" may be inaccurate if the code already had a transaction whose isolation/locks failed to preserve the rule.

## 11. The fix must protect the same budget across all write paths

### 11.1. Separate duplicate-request prevention from total-limit enforcement

Idempotency resolves repeating the same intent. Two valid refunds with two different keys must still compete on the same capture.

Therefore, you need both:

- Keys/constraints for refund business identity and idempotency requests.
- An atomic mechanism for the total budget.
- Permissions/approvals on the exact capture and amount.
- Durable effect coordination with stable identifiers.

If you add only client-chosen idempotency keys, an abuser can send two different keys. If you lock only the budget without preventing duplicate effects, a crash after provider success can still create duplicate effects.

### 11.2. Atomic reservation example

Once affected budgets are isolated and reconciled to a trusted baseline, a model can use:

```text
captured_minor
refunded_minor
reserved_minor
incident_hold
version
```

`reserved_minor` covers unfinished refunds, including UNKNOWN per policy. Amount fields are checked bounded integers/scale-0 decimals in matching currency.

Illustrative SQL fragment:

```sql
UPDATE refund_budget
SET reserved_minor = reserved_minor + :amount_minor,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND capture_id = :capture_id
  AND currency = :currency
  AND incident_hold = FALSE
  AND :amount_minor > 0
  AND refunded_minor + reserved_minor + :amount_minor <= captured_minor;
```

Only updating one row permits creating a new refund. Updating budget, creating the `RESERVED` operation, saving the idempotency result, and writing the outbox must share the same transaction. If any step fails, roll back everything.

The SQL does not automatically check permissions, approvals, or baseline correctness. Those checks belong in the transaction contract and corresponding authoritative data sources.

If choosing `SELECT FOR UPDATE`, every refund-granting path must lock the same budget/capture under the same protocol. Serializable is an option for certain invariants, yet serialization failures must be handled; it never rolls back a provider request already executed outside the DB. [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)

### 11.3. Outcome transitions without releasing budget prematurely

- Confirmed success: move the amount from reserved to refunded in the same transaction as operation state and ledger.
- Confirmed definitive failure: release the reservation exactly once.
- Timeout or unknown outcome: keep the obligation unresolved; never auto-return limit.
- Duplicate callback: never alter budget a second time.
- Stale callback: record facts by identity/source version without forcing state against workflow.

When using outbox, the operation and send intent commit together. Relays can redeliver, so consumers/provider adapters still need idempotency; outbox does not promise end-to-end exactly-once delivery. [AWS — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

### 11.4. Deploying constraints requires handling legacy data and legacy writers

A correct unique constraint does not automatically fix existing duplicate records. Never arbitrarily delete a "losing" row if both rows already triggered real external effects.

Before enforcing constraints or migrating models:

1. Identify the business key that must be unique, not just technical keys already unique.
2. Quarantine violating legacy data and plan representation/adjustments.
3. Determine whether old writers can still generate data violating the model.
4. Choose backfill/validate/migration steps suited to DB capabilities and real load.
5. Verify constraints post-rollout and maintain containment until all relevant writers comply.
6. Preserve identities of old effects while continuing processing.

Never drop new guardrails just to let an old binary run again. If a code rollback is incompatible with the schema or repaired data, keep operations paused and roll forward with a compatible build.

## 12. Block recurrence paths during investigation

Incidents can recur during recovery itself:

- Replaying a queue with new keys creates extra refunds.
- Late callbacks increment/decrement budgets again.
- A "fix balance" script runs concurrently with old workers.
- Admin tools bypass service-layer constraints.
- Backfills from old snapshots overwrite new mutations.
- Feature flags disabled on APIs do not apply to batch jobs.
- Reopening other tenants before knowing whether they share the same bug history.

Every recovery action must be treated as a business operation with concurrent writers, permissions, idempotency, and preconditions. Calling something an "ops script" does not exempt it from business invariants.

## 13. Plan data repairs and impact handling

### 13.1. Separate three kinds of work

| Type | Goal | Example |
|---|---|---|
| Fix data representation | Make DB reflect verified truth | Cancel out double-counted projection impact via traceable adjustments |
| Complete valid intents | Resolve in-flight operations without unintended new effects | Reconcile UNKNOWN then record true outcome |
| Handle business impact | Address real consequences that occurred | Plan for over-issued value or shipped resources |

Never use one "set refunded to the right number" command to replace all three. If the counter looks right while the ledger or provider still disagrees, the incident is unresolved.

If the system includes reversals, adjustments, or obligations transferred from other sources, balance reconstruction must follow the full ledger model. The candidate query earlier does not automatically include concepts absent from the illustrative schema.

### 13.2. A repair plan verifiable before execution

Each item should store:

```text
incident_id
repair_plan_id
plan_revision
item_id
tenant_id
business_key
source_snapshot_or_checkpoint
expected_current_version
observed_state_digest
proposed_local_change
external_effect_if_any
stable_effect_id
idempotency_key
reason_and_evidence_refs
approval_reference
execution_state
verification_result
```

Dry runs generate the list of expected changes, object counts, totals per currency, and preconditions. Reviewers must see specifically which item changes from what to what, why, and whether external services will be called.

Dry runs do not freeze the world. When applying, re-read authoritative data and check matching versions/digests. If changed, pause the item or replan; never use `force` just to keep expected counts neat.

### 13.3. Repairs also need transactions and idempotency

Example processing one item:

```text
BEGIN
  verify authority to execute approved repair plan
  lock aggregate by exact tenant/business key
  verify repair item has not already been applied
  verify current version and preconditions
  write adjustment/repair links per business model
  update matching projection/budget
  insert repair_application with unique constraint
  if external effect required:
      write intent/outbox with stable effect ID
  write audit and item status
COMMIT
```

A constraint might look like:

```text
UNIQUE (incident_id, repair_plan_id, plan_revision, item_id)
```

If creating new plan revisions is permitted, also link to already-applied effects so a later revision does not repeat the same work under a new item ID. Technical uniqueness only protects the exact scope designed.

If a worker dies after commit yet before updating display progress, reruns must read that the item is already applied. Never recompute side effects simply because status in an orchestration tool has not updated.

For external effects, `APPLIED_LOCAL` and `CONFIRMED_EXTERNAL` may be two separate states. Never treat outbox commit as provider execution.

### 13.4. Sample reconciliation decisions

| Verification outcome | Handling approach |
|---|---|
| Two local rows representing one external effect | Keep provenance, link canonical identity, and adjust projection/ledger per model |
| Two real effects, total still within valid limit | Determine whether two valid intents or a duplicate bug needing remediation |
| Two real effects exceeding invariant | Preserve evidence and build business resolution plan; fixing counters does not erase impact |
| One UNKNOWN effect | Hold matching obligation, reconcile using effect/provider reference |
| Provider has no record yet old sender might still send | Insufficient to release limit; close late-send possibility or obtain firm confirmation |
| Missing authoritative source data | Quarantine item, record insufficient basis and next owner |

Never send another refund to "fix an over-refund". Also never deduct user value based solely on a heuristic of two duplicate requests. Value-altering actions require clear business grounds and authorization.

### 13.5. Never delete history or restore the whole DB to pretend it never happened

Ledgers/audits must preserve real events. When adjustments are required, use adjustment mechanisms or superseding records per system model.

Restoring the whole database to a point before the race can lose valid transactions and still fails to recall external side effects. Investigation snapshots differ from disaster recovery decisions. Never choose restore simply because it resets counters to old numbers.

Run repairs in small controlled batches, keep holds on needed objects, and measure lock/latency impact. For partially failed batches, track which items committed, which did not, and which are uncertain.

## 14. Verify the fix and recovery plan

The code fix and recovered data require two separate bodies of evidence:

- **Fix works:** dangerous execution schedules no longer break invariants.
- **Data is clean:** affected objects are reconciled against authoritative sources or held in an owned unresolved bucket.

Passing tests does not prove legacy data is clean. A clean reconciliation pass also does not prove new code blocks the race.

| Test | What to verify |
|---|---|
| Same key, same payload | One logical operation, one reservation, and one valid effect |
| Same key, different payload | Conflict; recorded intent unchanged |
| Different keys, same capture | Total budget never exceeded |
| Same intent, retry after timeout | No new provider key/effect created |
| Multiple instances | Guardrails live outside one JVM's memory |
| Requests from admin/batch | Use same admission mechanism and valid permissions |
| Two transactions near commit | No lost updates or state overwrites |
| Provider succeeds, response lost | UNKNOWN reconciled, budget not released early |
| Duplicate/out-of-order callbacks | Ledger/budget updates validly only once |
| Old worker after rollout | Blocked or handled under explicit cutover |
| Outbox/dead-letter replay | Preserves old identity and reads current state |
| Repair rerun | Does not apply adjustment/effect twice |
| Repair sees version differing from dry run | Does not force-overwrite newer data |
| Crash mid-repair batch | Resumable per already-committed items |
| Lagging read replica | Stale state never used to grant mutation authority |
| Wrong tenant/permissions | Neither repair nor admission expands scope |

When testing DB errors, include deadlocks/serialization failures and lost commit responses. When testing providers, include "executed yet response never returned", not just pre-send failures.

Assertions should read final state and ledgers from authoritative sources. Never merely count success responses or check that exceptions stopped occurring.

## 15. Reopen services by criteria, not by feeling things look fine

### 15.1. Criteria before enabling new actions

A checklist can include:

1. Invariants and effect-producing paths identified.
2. Adequate fixes or guardrails deployed across all relevant writers.
3. Old race schedule, retries, distinct keys, and ops paths verified.
4. Aggregates with untrusted baselines remain on hold.
5. In-flight commands and UNKNOWNs have tracking lists and owners.
6. Old idempotency/effect identities remain usable across cutover or have alternative reconciliation plans.
7. Suitable constraints/schemas in place and old writers unable to produce model-violating data.
8. Invariant metrics and a kill switch ready if new violations appear.
9. Backlog has a replay plan organized by state and risk level.
10. Reopening decision recorded alongside evidence.

Not every historical UNKNOWN must vanish before reopening an independent, sufficiently safe part of the system. However, never treat those UNKNOWNs as free quota or omit them from reports.

### 15.2. Reopen incrementally with observability

Start with a small scope, bounded budget, and verified writers; monitor before expanding. If multiple regions touch one aggregate, a canary in one region does not isolate contention from other regions.

Measure:

- New invariant violations from authoritative sources.
- Admissions rejected due to budget/permission/hold.
- Duplicates handled idempotently.
- Total UNKNOWN obligations and their age.
- Outbox, callback, and reconciliation latency.
- Lock waits, deadlocks, and transaction retry rates.
- Ledger/projection/provider discrepancies.
- Repair progress and items whose preconditions changed.

Rising blocked conflicts may indicate guardrails working. Dropping HTTP 500s does not prove invariants are intact. Pick signals aligned with business outcomes.

### 15.3. Replay backlog through re-admission matching true intent

Classify every message:

- Valid unsent intent.
- Retry of already-sent but uncertain effect.
- Duplicate of completed effect.
- Stale command no longer permitted.
- Late outcome needing fact recording.

Never "resend everything" and never swap keys to bypass duplicate errors. For already-sent effects, inspect state/provider identity before deciding whether calling again is allowed per contract.

Persist replay checkpoints and process in stoppable/resumable batches. If a batch hits an error, never assume all items rolled back: operations may commit individually.

### 15.4. Cutover does not erase history

A callback arriving after reopening may belong to an effect dispatched before containment. Never automatically treat it as a new vulnerability based solely on arrival time.

Conversely, an invariant-violating admission genuinely committing after cutover is a signal to pause/reopen investigation. Classify using logical operation, generation, source checkpoints, and effect IDs—not ingestion log timestamps alone.

If a deployment rollback is needed, preserve containment guardrails and data compatibility. Never roll back to a race-vulnerable version merely because the new build sees more 409s or lock waits than expected.

## 16. Communicate incidents with explicit certainty levels

An internal update template may look like:

```text
Incident:
  IR-RACE-EXAMPLE

Affected rule:
  Total refund obligations on a capture must not exceed eligible captured amount.

Confirmed:
  Specific operations and impacts backed by authoritative source evidence.

Undetermined:
  UNKNOWN effect count, unreconciled scope, and log gaps.

Containment:
  Blocked actions/scope, guardrail version, writers still needing verification.

Recovery:
  Items reconciled, repaired, still on hold, or needing action.

Next decision:
  Evidence required, owner, and expected update time.
```

Never write "fully resolved" just because code deployed. Never report financial loss by adding exposure and confirmed losses as if they were two independent amounts.

When estimating:

- State confirmed impact separately.
- State the unknown set and upper-bound assumptions.
- Separate by currency and units.
- Note data coverage, avoiding words like "all" while portions remain unchecked.

Communications to users or external stakeholders must go through proper organizational channels, rely on verified facts, and avoid putting customer data into unauthorized channels. The template here is only material to prepare, not an instruction to send notifications directly.

## 17. Post-incident reviews must drive verifiable changes

A good report does not end at "added a lock". It must explain why earlier design, testing, and observability failed to hold the invariant.

Outline:

1. **Impact:** who/what was affected, confirmed impact, unknown portion.
2. **Invariant:** exact rule and concurrency scope requiring protection.
3. **Timeline:** detection, containment, source events, repair, and reopening; note certainty levels.
4. **Failure mechanism:** minimal race schedule, read sources, commit points, and external effects.
5. **Missing guardrails:** permissions, state transitions, transactions, uniqueness, idempotency, or fencing.
6. **Detection:** present/missing signals, why alerts or reconciliation did not catch it sooner.
7. **Recovery:** data/effect changes, unfinished items, and verification basis.
8. **Improvements:** concrete tasks, owners, due dates, and verification methods.
9. **Remaining risks:** lagging read models, idempotency retention, providers lacking fencing, or un-unified writers.

Examples of verifiable improvement actions:

| Action | Completion evidence |
|---|---|
| All refund paths share common admission | Writer inventory reconciled and API/admin/batch tests added |
| Add test with two different keys sharing budget | Test with pre-admission barrier verifying final ledger/budget |
| Track UNKNOWNs as live obligations | Dashboard and test for timeout after provider success |
| Repairs use stable item/effect IDs | Rerun and crash tests produce no duplicate adjustments |
| Alert on invariants instead of request rate alone | Synthetic data test reliably triggers alert |
| Runbook halts dispatch while keeping callback intake | Drill proves in-flight outcomes are not lost |

Never blame "customers clicking too fast" or "workers running too fast". Concurrency is something the system must handle within its committed contract.

## 18. Reactions likely to worsen an incident

| Reaction | Risk | Appropriate handling |
|---|---|---|
| Immediately restarting all components | Loses context, external requests still run, retries surge | Apply targeted containment and preserve needed evidence |
| Purging queues/outboxes | Destroys identities, intents, and reconciliation capability | Retain and classify backlog |
| Marking all timeouts FAILED | Releases limits when effects may have succeeded | Keep UNKNOWN with reconciliation |
| Resending with a new key | Creates a second side effect | Preserve business identity |
| Enabling WAF/rate limits alone | Slows traffic without preserving invariant | Atomic admission and valid permissions |
| Using an in-JVM mutex | Other instances still race | Guardrail at authoritative state source |
| Fixing only counters | Ledger/provider still diverge | Reconcile authoritative sources, traceable adjustments |
| Arbitrarily deleting "duplicate" rows | Destroys evidence or misses real effects | Classify by logical operation and provider reference |
| Running repairs without version guards | Overwrites newer mutations | Preconditions, locks, and re-verification |
| Reopening because alerts stopped | Alerts may drop data or tasks are still paused | Correctness criteria, coverage, and monitored canary |
| Testing only same-key retries | Misses two intents racing for same limit | Test different keys and multiple entry points |

## 19. Applied drill

Suppose a learning-credit issuance system has a rule that each invoice receives credit at most once. Alerts indicate some invoices have two grants.

Information given to the drill team:

- Both the API and admin tool can issue credit.
- Consumers process messages under at-least-once redelivery.
- Some responses timed out after the DB already committed.
- Ledger has complete history, yet HTTP logs are only partially retained.
- One batch is waiting to retry and old-version workers are still running.

Produce:

1. The invariant and a table distinguishing suspicion, confirmed violation, and confirmed impact.
2. Containment checklist across API, admin, consumer, retries, and old workers.
3. Evidence inventory including timestamp/coverage limitations.
4. Read-only query or algorithm finding candidates by invoice and logical grant.
5. Reproduction schedules for same-key and different-key cases.
6. Repair plan with dry run, version guard, idempotency, and audit.
7. Reopening criteria alongside backlog replay plan.
8. Incident update template highlighting verified facts and remaining gaps.

Evaluation criteria: the plan must stop creating additional erroneous credits, preserve history, avoid duplicate issuance during recovery, and never declare data clean without sufficient evidence.

## 20. Key takeaways

Race incident response starts from the threatened invariant and every path capable of producing effects—not merely the endpoint receiving the most requests. Containment must block new actions while keeping result intake and recovery of in-flight states alive.

Investigation must distinguish requests, logical operations, committed mutations, and external side effects. Timestamps, success responses, or current DB state alone cannot prove the full history.

Fixes protect the rule going forward; reconciliation and repair address existing data and impacts. Both require evidence, idempotency, and concurrency controls before reopening and closing the incident.
