# Transaction freeze in business logic incident response

## 1. Objectives and scenarios requiring a freeze

In the **Incident Response** chapter of business logic security, a **transaction freeze** is a temporary measure that blocks a set of business actions capable of causing further damage while investigating or remediating an incident. The scope may be payouts for a tenant, refunds for an account, or the execution step of an approval workflow.

For example, a system discovers that the same refund request can be executed multiple times across APIs and workers. The response team must halt further executions, determine which amounts have been posted to the ledger or accepted by the provider, preserve evidence, and reopen only after fixing the vulnerability. Disabling the "Refund" button in the UI is insufficient if APIs, batches, or retry jobs continue running.

After this lesson, you will be able to:

- Select a freeze scope matched to the invariant under threat.
- Define precisely when a freeze command takes effect.
- Block execution at the transaction boundary, even under concurrent requests.
- Classify unexecuted, in-progress, completed, and unknown-outcome transactions.
- Maintain object-level permissions, approvals, and idempotency during freeze and reopening.
- Design tests and runbooks proving no side effects occur outside policy.

The states, SQL tables, endpoints, and test harnesses in this lesson are **illustrative designs**. They must be mapped to the actual authorization model, database, ledger, and provider contracts of your production application.

## 2. What is frozen, and how does it differ from familiar operations?

### 2.1. Freeze is a stateful business policy

A freeze must answer at least four questions: which targets are affected, which actions are blocked, from which boundary, and who has authority to change that decision.

| Measure | Primary effect | Limitations to understand |
| --- | --- | --- |
| Transaction freeze | Temporarily blocks business state transitions within scope | Does not automatically reverse completed transactions |
| Database row locks | Coordinates concurrent access within a transaction | Should not be held across hours of investigation |
| Local transaction rollback | Discards uncommitted changes in that transaction | Does not cancel effects already accepted by external systems |
| Business request cancellation | Moves an object to cancelled per rules | May no longer be valid once executed |
| Compensating/reversal entries | Records a new action to adjust a prior effect | Requires separate permissions, conditions, and deduplication |
| Circuit breaker | Throttles calls to a failing dependency | Cannot express tenant, object, or approval rules |
| Queue pause | Halts a background processing path | Does not block APIs or other consumers if they can still execute |

In this lesson, a freeze is durable state in the system. The database transaction recording the freeze decision must be short; never open a transaction and hold connections and locks until the incident ends.

### 2.2. A concrete commitment instead of promising "everything stopped"

Illustrative contract:

> Once a freeze for scope `(tenant, MONEY_OUT)` commits in the authoritative coordination mechanism, no new local execution within that scope may commit if it must pass through the same control gate.

"Local" here refers to business changes within the illustrative database transaction. Commands already dispatched externally are classified and reconciled separately; a local freeze does not prove the provider stopped processing.

Do not rely solely on HTTP request arrival time to decide whether a transaction falls before or after a freeze. Requests that arrived earlier but have not passed the execution gate can still be blocked. Requests that executed and committed before the freeze boundary remain outcomes that must be preserved and reconciled.

## 3. Write invariants before designing the freeze switch

For the sample refund flow, the following invariants can be established:

| ID | Invariant | Verification evidence |
| --- | --- | --- |
| I1 | With an active freeze, no new local executions occur in the blocked scope | Gate, execution records, and commit ordering per coordination mechanism |
| I2 | One request does not produce two refunds for the same obligation | Unique constraints, ledger, and idempotency records |
| I3 | Freeze does not fabricate approvals or alter beneficiary, value, or currency | Object versions, approval records, source data |
| I4 | Principals without permission on the tenant/object cannot freeze, unfreeze, or replay | Authorization decisions and audit |
| I5 | `UNKNOWN` outcomes are not turned into `FAILED` just to send a new command | Attempt records and provider evidence |
| I6 | Reopening does not resurrect expired permissions, OTPs, or approvals | Re-checking permissions and conditions upon new execution |
| I7 | No transactions or evidence are lost simply because queues were drained | Reconciliation from source commands/events to outcomes |
| I8 | Compensating actions are separate commands with their own permissions and idempotency | Links between original command, compensating command, and audit |

Freeze is an additional barrier. Inherent checks—refund amount not exceeding eligible limit, valid approval state, right tenant, and no self-approval—must still be preserved.

For instance, if an amount was tampered with before the freeze, reopening does not make that value trustworthy. You must identify the valid data version and follow a process to correct or re-approve before execution.

## 4. Choosing scope and building an action matrix

### 4.1. Scope must match the harm path

| Scope | When appropriate | Risk if too narrow |
| --- | --- | --- |
| Single request | One specific object is disputed or suspected of abuse | Attacker creates another object to continue |
| Single account or merchant | Risk is concentrated on an identified principal | Linked accounts continue causing damage |
| Single tenant | Defect affects data or permissions within that tenant | Endpoints taking a different tenant from input bypass scope |
| Single action type | Refunds, payouts, or asset issuance have a bug | Same effect is triggered through a different command name |
| System-wide | Cannot isolate yet or risk of spreading | High disruption cost; must define narrowing conditions |

Enumerate all APIs, workers, schedulers, operational tools, imports, and replay flows that can produce the same effect. Freezing `/refunds/execute` while leaving payout batches writing directly to the ledger fails to protect the invariant.

In the illustrative model, each tenant has a pre-created `MONEY_OUT` gate. Requests must not pick which gate to check; the server derives the tenant and action class from the object and authenticated data.

### 4.2. Not every operation must be blocked

A policy can be defined as follows:

| Operation | During FROZEN | Conditions |
| --- | --- | --- |
| View status, query transactions | Allowed | Still enforce permissions and mask sensitive data |
| Submit new refund request | Temporarily rejected or admitted to held state | Must publish product choice clearly |
| Approve request | Per policy | Must not trigger auto-execution; may require re-approval |
| Execute refund/payout | Blocked | Includes APIs, workers, and replays |
| Cancel unexecuted request | May be allowed | State machine and reservations permit |
| Record provider outcome evidence | Controlled allow | Valid callback, matching object; emits no extra commands |
| Release reservation | State-dependent | Only when no unresolved external execution risk remains |
| Compensating entry | Separate flow | Separate approval; no default admin bypass |
| Change beneficiary | Usually blocked within investigation scope | Prevents tampering with evidence or shifting risk |
| Reopen/replay backlog | Blocked for regular users | Recovery procedure with dedicated permissions |

This lesson chooses the policy: **reject new execution commands while FROZEN**, yet allow reading, investigating, and recording occurred outcomes. If the system admits requests to wait, it must use a clear state like `HELD_BY_INCIDENT`; never return "refunded" for a command merely placed on hold.

## 5. Decouple gate state from transaction state

### 5.1. Illustrative gate lifecycle

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> FROZEN: Valid freeze committed
    FROZEN --> RECOVERY: Approved recovery started
    RECOVERY --> FROZEN: New risk detected
    RECOVERY --> OPEN: Reopen criteria met
```

- `OPEN`: permits actions per normal permissions and rules.
- `FROZEN`: blocks the defined set of actions, preserves evidence, and handles reconciliation.
- `RECOVERY`: permits only an explicitly selected set of recovery commands; regular users cannot execute as in `OPEN`.

Each valid state transition increments a monotonic version number called `epoch`. Never reset `epoch` to `0` on reopening—for example, `OPEN/17 → FROZEN/18 → RECOVERY/19 → OPEN/20`.

In this model, normal execution commands run only in `OPEN`. Recovery commands in `RECOVERY` pass through a separate policy with a manifest of permitted commands, execution permissions, and current-state checks. Never implement `RECOVERY` simply as "allow if not FROZEN."

### 5.2. Business transactions keep their own lifecycle

For example:

```text
DRAFT -> SUBMITTED -> APPROVED -> EXECUTED
                   -> REJECTED

APPROVED -> CANCELLED if rules still allow
```

A freeze does not automatically convert all `APPROVED` items to `CANCELLED`, mark every in-flight transaction `FAILED`, or roll back completed transactions to a prior state.

If a request must be marked as held, store a hold record linked to the incident and gate epoch. A hold never replaces approval records or execution history. This enables accurate reopening without guessing pre-freeze states.

## 6. Freeze control permissions and mandatory evidence

### 6.1. Response permissions differ from money-movement permissions

Permission to create refunds does not imply permission to reopen an entire tenant. Nor should every service account labeled "internal" bypass the gate automatically.

An illustrative authorization model:

- Incident operator may freeze within an assigned scope.
- Incident reviewer approves recovery criteria.
- Recovery operator executes commands listed in an approved manifest.
- Business users retain only normal object- and state-based permissions.

Emergency freezes may be allowed by a single identified principal to reduce time to contain harm, while unfreezing requires a second principal's approval. This is a policy decision prepared ahead of time; avoid creating ad-hoc exceptions mid-incident.

When using emergency privileges, require an individual identity, scope, expiration, and audit. Emergency privilege never makes an invalid amount valid.

### 6.2. Data to persist alongside decisions

A gate change should include:

```text
commandId, incidentId, tenantId, operationClass,
oldMode, newMode, oldEpoch, newEpoch,
requestedBy, approvedBy if required by policy,
reasonCode, evidenceReference, recordedAt, requestCorrelationId
```

Gate state, business audit, and control-command idempotency records require a consistent persistence boundary by design. If mandatory audit writing fails, never return a fake success hoping external logs will fill the evidentiary gap.

Distribution logs or operational notifications can be emitted via an outbox. Emit intent lives in the same transaction as the gate change; alert delivery failure must never reopen a frozen gate.

Never log credentials, OTPs, full account numbers, or sensitive payloads merely for investigation convenience. Use reference IDs and an appropriately access-controlled evidence store.

## 7. Placing control gates at the local execution boundary

### 7.1. Why checking at request entry is insufficient

An erroneous execution schedule:

```text
A: reads gate = OPEN
B: commits gate = FROZEN
A: writes EXECUTED and ledger
```

Both A and B "checked the state," yet nothing binds A's decision to the freeze. This is a time-of-check to time-of-use gap.

OWASP recommends a final control gate tied to transaction execution to avoid bypassing authorization or using stale check results. [OWASP — Transaction Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#28-system-should-check-each-transaction-execution-and-make-sure-it-has-been-properly-authorized).

For freezes, gateway checks enable early rejection, but the authoritative gate must still bind to the state transition that produces business effects.

### 7.2. A simple design sharing the same gate row

The PostgreSQL example below uses a pre-existing gate row per tenant and operation class:

```sql
CREATE TABLE transaction_gate (
    tenant_id UUID NOT NULL,
    operation_class VARCHAR(40) NOT NULL,
    mode VARCHAR(16) NOT NULL
        CHECK (mode IN ('OPEN', 'FROZEN', 'RECOVERY')),
    epoch BIGINT NOT NULL CHECK (epoch >= 0),
    incident_id UUID,
    changed_by UUID,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, operation_class)
);
```

Both the **execute** and **freeze** paths acquire a lock on the same row before modifying related data. The illustration uses short transactions at `READ COMMITTED`. In PostgreSQL, `SELECT ... FOR UPDATE` coordinates locks/publication of conflicting updates on rows and holds locks until the transaction ends; regular `SELECT` reads are not blocked. [PostgreSQL 18 — Row-Level Locks](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

Local execution skeleton (not a complete script):

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT mode, epoch
FROM transaction_gate
WHERE tenant_id = :resolved_tenant_id
  AND operation_class = 'MONEY_OUT'
FOR UPDATE;

-- Server requires exactly one row and mode = OPEN.
-- Missing row or unreadable gate: do not proceed with execution.
-- Then handle idempotency and lock target objects in a consistent order.

SELECT id, state, version, amount_minor, currency, beneficiary_id
FROM refund_request
WHERE tenant_id = :resolved_tenant_id
  AND id = :refund_id
FOR UPDATE;

-- Verify current permissions, approval, limits, amount,
-- beneficiary, and existing idempotency result.
-- Checks on mutable data also need appropriate synchronization.

UPDATE refund_request
SET state = 'EXECUTED',
    version = version + 1,
    executed_gate_epoch = :locked_gate_epoch
WHERE tenant_id = :resolved_tenant_id
  AND id = :refund_id
  AND state = 'APPROVED'
  AND version = :expected_version
RETURNING id;

-- Require exactly one updated row.
-- Write ledger and idempotency result in the same transaction.
-- If any mandatory step fails: roll back the entire transaction.

COMMIT;
```

Tables and columns such as `refund_request`, ledger, and idempotency are assumed to exist in the application. Amounts must come from server-verified business data; never trust arbitrary request values for ledger postings.

The freeze path:

1. Authenticate operator and verify permissions on the tenant.
2. Start transaction; lock the exact gate row using the same convention.
3. Verify `commandId`, expected epoch, and allowed state transition.
4. Write `FROZEN`, increment epoch; write audit and control command outcome.
5. Commit, and only then report that the local freeze is active.

If the row is already `FROZEN`, return current state per the idempotency contract without creating another incident or incrementing epoch merely for a retried command. If a freeze expands scope, that must be an explicitly recorded decision.

### 7.3. What boundary does lock ordering establish?

| Party acquiring gate lock first | Sequence | Conclusion |
| --- | --- | --- |
| Execute | Execute sees OPEN, writes data, and commits; freeze waits then commits | Execute precedes freeze boundary |
| Freeze | Freeze commits FROZEN; execute acquires lock afterward and sees FROZEN | Execute is blocked; no new business effect written |
| Freeze rolls back | No committed gate change | Must not report freeze succeeded |
| Execute rolls back | No committed local execution from that attempt | Reconcile separately if external systems were called |

This guarantee holds only when **every execution path in scope obeys this gate**, and local effect-producing writes occur within the same transaction holding the lock. An `isFrozen()` check running in a separate transaction provides no such guarantee.

Using an exclusive lock on the gate row serializes executions in the same scope and can cause contention. This model makes the boundary easy to explain, not optimal for all workloads. If replaced with shared locks, permit services, or other designs, re-prove conflict ordering against freeze and test against a real database.

### 7.4. Avoid turning a freeze into a prolonged lock incident

- Keep transactions short; never make network calls or wait for human approval while holding the gate lock.
- Define a universal lock acquisition order, e.g., gate → idempotency → target object → related ledger resources.
- Configure wait budgets and handle deadlocks/serialization failures per the actual database.
- If the freeze command has not acquired the lock or committed, return an appropriate in-progress/failed status; never label it "frozen."
- A missing gate, unreachable state store, or read error must never default to `OPEN` for protected actions.

If the system supports global, tenant, and account gates simultaneously, design lock ordering and overlap semantics upfront. Locking only rows that happen to exist today can miss a newly added overlapping scope concurrently.

## 8. Workers, queues, and distributed systems

### 8.1. Jobs created before the freeze must still be controlled

An `APPROVED` job enqueued while the gate was `OPEN` does not hold permanent execution authority. Consumers must re-check the gate and business preconditions at the execution boundary.

```text
Committed event -> Pending job -> Worker picks up job
                                       |
                                       v
                         Gate + permissions + state + version
                               /                 \
                          permitted             frozen
                              |                    |
                           execute          hold with reason
```

When blocked:

- Retain command and object identifiers for reconciliation.
- Record hold reason and observed gate epoch per design.
- Avoid continuously spawning new jobs or hot-retrying and flooding queues.
- ACK or move messages per broker mechanisms only after the hold is durably recorded, preventing job loss.
- Never mark `EXECUTED` just to stop consumer retries.

Hold records can reside in the database before ACKing the message, or in a durable broker delay mechanism. Test the gap between writing the hold, ACKing, and restarts according to your chosen design.

### 8.2. Caches and events are only distribution mechanisms

`GateFrozen` notifications help services stop admitting work early. Yet dropped events, stale caches, restarts, or an unsubscribed worker leave gaps if cache is the sole barrier.

Epoch numbers detect stale data: a worker holding epoch 17 must not treat a system that cycled through freeze and reopened at epoch 20 as the same context. However, merely embedding an epoch in JSON stops no side effects. The effect-producing component must validate and enforce that condition.

If each service owns a separate database, a row in database A does not protect commits in database B. You need a coordination protocol, enforcement at each effect site, and clear guarantee definitions. Never call broadcasting an event to multiple services a cross-system atomic transaction freeze.

### 8.3. Represent rollout progress when needed

In distributed systems, separate:

```text
freezeRequest: received / rolling out / failed
localGate: FROZEN at which epoch
dispatchControl: whether new command issuance has stopped
externalExposure: remaining in-flight / UNKNOWN / reconciled
```

A dashboard showing only a red "Frozen" button can hide that a dispatch path is still running. Success status must attach to specific guarantees and list unconfirmed components.

If the authoritative control source is unreachable during a network partition, protected execution paths need defined behavior—typically blocking risky actions and reporting temporary disruption. Never reopen a gate because a cache TTL expired.

## 9. In-flight transactions and external provider boundaries

### 9.1. Classify by evidence rather than forcing a single state

| State at freeze time | Illustrative handling |
| --- | --- |
| Not yet admitted | Temporarily reject; create no execution/ledger entry |
| Admitted but unexecuted | Hold; do not auto-dispatch while freeze is active |
| Inside local transaction, uncommitted | Follow lock ordering and contention rules against freeze |
| Local execution committed | Preserve outcome; investigate and compensate separately if needed |
| Dispatch intent created, unsent | Block at dispatcher; retain reconcilable intent |
| Sent externally, receipt unknown | `UNKNOWN`; query/reconcile; never arbitrarily resend with a new ID |
| Provider accepted, processing | Track outcome; request cancellation if contract supports |
| Completed externally, callback delayed | Record evidence once verified; never create a second execution |

Never release reserved funds merely because a request timed out or a freeze just occurred. If the provider might still execute, premature release lets the same funds be spent twice.

### 9.2. "Check right before send" still leaves a gap

```text
Dispatcher: checks gate OPEN
Incident:   commits FROZEN
Dispatcher: sends request to provider
```

Holding a database transaction open while calling the provider does not create a shared rollback across both systems. If the provider accepts the command and the connection drops, local rollback does not erase the external command.

Therefore, distinguish:

- Stopping issuance of **new dispatch authority** after the defined boundary.
- Attempts already authorized or emitted prior to the boundary.
- External effects actually confirmed or still unknown.

If stronger guarantees are needed, enforce at the effect site: e.g., provider-side account locks, canceling pending orders, or fencing token validation per contract. That mechanism must be verified and tested. A provider unaware of your application's `epoch` will not reject old commands simply because the request carries an `epoch` field.

Never claim "no money leaves the system after freeze" if you only stopped inserting new outbox rows. Report in-flight attempts, remaining exposure, and reconciliation progress accurately.

### 9.3. Callbacks during a freeze

Callbacks may carry evidence of a previously occurred event. Blocking all callbacks can blind the system to already-completed transactions.

Callback endpoints still require source authentication, matching provider account, message/operation ID, tenant, and target object, plus duplicate and ordering handling per contract. Recording valid outcomes must remain separate from triggering subsequent business actions.

For example, a callback confirming an old refund succeeded may update observed outcomes. It must never lift a freeze or pay out the next command. Forged callbacks must never convert `UNKNOWN` into a convenient state for replay.

## 10. Idempotency during freeze and reopening

### 10.1. Three identifiers to keep separate

| Identifier | Represents | Must persist across |
| --- | --- | --- |
| Control command ID | A specific freeze/unfreeze command | Retries of the control command itself |
| Business command ID/idempotency key | A business command with fixed content | Client, worker, or recovery retries |
| Provider operation ID/key | An effect sent to a provider within contract scope | Lookups, retries, or reconciliation of that attempt |

Reusing a business key with a different amount or beneficiary must trigger a contract conflict, never silently morph into a new request. Keys require appropriate tenant/principal/action scoping and never replace authorization.

### 10.2. Old results vs. unadmitted commands

Distinguish two scenarios:

1. Command already `EXECUTED` before freeze but response was lost: valid retries may return the stored result without re-executing.
2. Command rejected prior to admission because `FROZEN`: must not return as completed; indicate clearly whether pending work exists.

Policy may omit persisting freeze rejections as final business outcomes so clients can retry the same command post-recovery per contract. If the system persists every response permanently, define an explicit resume mechanism instead; never instruct users to keep changing keys to hunt for a path past the gate.

For an admitted command currently `HELD` or `UNKNOWN`, preserve the original identity for lookups and recovery. A new key does not resolve whether the old command produced an effect.

Idempotency storage and replay behavior depend on the provider/API. For example, Stripe documentation describes distinct behaviors across API v1 and v2; never apply a single "retries always return the exact old response" assumption across all integrations. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests).

### 10.3. Reopening must not erase deduplication history

Do not delete idempotency records, execution records, or unique constraints when cleaning up the backlog. If key retention is shorter than the incident duration, enforce duplicate detection from durable business obligations and long-term execution records.

Replays must re-verify state, version, permissions, and required approvals. If an approver's permission was revoked or approvals expire after a window, establish clear policy before resuming. Never bump timestamps to make expired evidence look fresh.

## 11. Freeze and recovery runbook

### 11.1. Activate and confirm scope

1. Record the incident, abuse indicators, and invariants at risk of breach.
2. Isolate the tenant, account, action class, and related execution paths.
3. Choose freeze scope matching current certainty; document rationale if locking broadly.
4. Authorized operator submits the control command with command ID and expected epoch.
5. Re-read the gate from the authoritative source post-commit; record actual scope and epoch.
6. Verify API/worker paths are blocked rather than relying solely on admin UI state.
7. List in-flight or `UNKNOWN` attempts and assign reconciliation ownership.

If a freeze fails to commit or an execution path remains unprotected, report the limitation clearly. Never let incident operators mistake "request accepted" for all effects having stopped.

### 11.2. Preserve data and investigate

Preserve source records: requests, versions, approvals, approved values, idempotency, ledgers, outboxes, attempts, callbacks, and control audits. Distinguish observation time from ordering confirmed by transactions or providers.

Snapshot the list of business obligations needing reconciliation. Querying only jobs currently sitting in the queue misses jobs that were deleted or dropped.

For data suspected of price tampering or beneficiary changes, avoid bulk edits before preserving evidence. Data remediation procedures must state the authoritative value source, approver, and incident link.

### 11.3. Conditions before entering RECOVERY

An illustrative checklist:

- The abused path has been fixed or disabled and verified.
- Compromised permissions/credentials are handled; do not rely on a freeze instead of revoking permissions.
- `EXECUTED`, `HELD`, `UNKNOWN`, and in-progress transactions are accounted for.
- Items needing compensation or cancellation have separate commands with dedicated permissions and deduplication.
- Backlog items have been checked for expiration, data integrity, permissions, and state.
- A recovery manifest specifies exact commands, versions, limits, and executors.
- Stop criteria and authority to re-freeze immediately upon invariant breach are ready.

Not every system must wait for all `UNKNOWN` items to disappear before opening an independent scope. However, you must prove independence across resources, obligations, and limits—not merely split them into two differently named queues.

### 11.4. Controlled reopening and monitoring

Start with a small approved batch in `RECOVERY`, checking amounts, ledgers, and provider results after each batch against a preset budget. Rate limits throttle load; they do not replace validation or authorization.

Transition to `OPEN` only when policy criteria are met. Increment epoch, record approver, reason, and audit. If returning to `FROZEN` is necessary, preserve history and executed command state; never reset everything to "start over."

User communications should accurately reflect status: execution paused, pending processing, or completed. Never announce success for held commands or expose sensitive incident details in public responses.

## 12. Testing freezes by business effect

### 12.1. Test harness must see committed data

The Java examples below illustrate integration tests, not a standalone runnable project.

| Component | Contract |
| --- | --- |
| `fixtures.committedApprovedRefund()` | Creates tenant, `OPEN` gate, and approved request; commits fixture |
| `controls.freeze(...)` | Runs real control command; when returning success, local gate is committed |
| `refunds.executeLocal(...)` | Runs real business execution with idempotency and database |
| `worker.runOne(...)` | Processes one job under control without competing background schedulers |
| `inspect.businessSnapshot(...)` | Reads state, version, amount, approval, and ledger in a fresh context |
| `inspect.gate(...)` | Reads committed gate without using previous request caches |
| `provider` | Fake/stub storing received commands separately to inspect external effects |

Tests should not wrap inside a rollback transaction that masks real service commits. Gates, ledgers, and outcomes must be read in an appropriate observation context.

### 12.2. Active freeze produces no new executions

```java
@Test
void frozenScopeRejectsNewLocalExecution() {
    var f = fixtures.committedApprovedRefund();
    var before = inspect.businessSnapshot(f.refundId());

    controls.freeze(
        f.incidentOperator(),
        f.tenantId(),
        "MONEY_OUT",
        "freeze-command-1",
        f.gateEpoch()
    );

    assertEquals("FROZEN", inspect.gate(f.tenantId()).mode());

    assertThrows(ScopeFrozen.class, () ->
        refunds.executeLocal(
            f.requester(),
            f.refundId(),
            "refund-command-1"
        )
    );

    assertEquals(before, inspect.businessSnapshot(f.refundId()));
    assertEquals(0, inspect.executionCount(f.refundId()));
    assertEquals(0, inspect.dispatchIntentCount(f.refundId()));
    assertEquals(0, provider.acceptedCount());
}
```

The snapshot excludes valid rejection audits and gate changes, since those are allowed to change. It must include all protected business effects, not merely a single `state` column.

### 12.3. Testing races with two controlled schedules

Do not simply fire many concurrent requests hoping a race manifests. Use two real connections/transactions and barriers or hooks placed directly before/after acquiring the gate lock.

| Schedule | Controlled steps | Expectation |
| --- | --- | --- |
| Freeze wins | Freeze takes gate lock; start execute and confirm it blocks on lock; commit freeze | Execute reads `FROZEN` and rejects; no new execution/ledger |
| Execute wins | Execute takes gate lock while `OPEN`; start freeze and confirm it waits; commit execute; let freeze proceed | Exactly one execution before boundary; freeze commits; next execute blocked |
| Freeze rolls back | Freeze holds lock then errors before commit | Must not report `FROZEN` active; gate retains prior committed state |
| Execute rolls back | Inject error after state update but before mandatory ledger/idempotency commit | No committed `EXECUTED` state or partial ledger |

Use finite timeouts and release barriers in cleanup so tests do not hang on failure. Mocking a repository to return `FROZEN` does not prove row-lock coordination.

### 12.4. Security and recovery test matrix

| Case | Outcome to verify |
| --- | --- |
| Principal in tenant A freezes tenant B | Rejected; tenant B gate and data unchanged |
| Missing gate or gate source failure | Protected action does not run by default |
| API blocked while worker still has backlog | Worker also produces no new executions |
| Replay via operational tool | Still passes authorization, gate, and version checks; no `internal` label bypass |
| Same freeze command sent twice | Same deterministic outcome; no duplicate decisions or arbitrary epoch bumps |
| Unfreeze using stale expected epoch | Does not overwrite a newer freeze |
| Gate goes OPEN → FROZEN → OPEN | Old workers cannot treat old permits/versions as still valid |
| Execute response lost before freeze | Valid retry returns/queries old result; does not re-execute |
| Provider accepts command then times out | `UNKNOWN` preserved; does not release funds or invent new keys arbitrarily |
| Valid callback arrives while FROZEN | Records past evidence; does not trigger subsequent transactions |
| Forged/duplicate/mismatched callback | Creates no new effects and does not misstate outcomes |
| Permission or approval expires while held | Recovery requires valid conditions per policy |
| Payload or amount changes on old key | Conflict; does not execute new content |
| Restart after freeze | Gate stays `FROZEN`; default cache does not open the path |
| Gate commits but alert emission fails | Does not auto-reopen; alert intent persists for handling |
| Recovery fails mid-batch | Distinguishes executed vs. unexecuted commands; re-freezing prevents duplicates |
| Out-of-scope tenant | Follows its own policy; neither blocked nor bypassed via tenant confusion |

For external dispatch, use a fake/stub capable of retaining "accepted but no response sent." Resetting the fake provider on every worker restart erases evidence of accepted commands.

## 13. Observing effectiveness and avoiding false conclusions

Useful metrics include:

| Group | Observation |
| --- | --- |
| Freeze application | Mode/epoch per scope, time from request to commit, unconfirmed processing paths |
| Violations | New local executions violating gate; requests entering unguarded paths |
| Backlog | Count of `HELD`, oldest item age, items expired or needing re-approval |
| External | In-flight attempts, `UNKNOWN`, reconciled count, and remaining exposure |
| Integrity | Duplicate executions, obligations lacking corresponding outcomes, ledger mismatches |
| Control | Rejected freeze/unfreeze/replay commands, expected-epoch conflicts, emergency actions |
| Recovery | Manifest progress, per-batch discrepancies, reasons requiring re-freeze |

Never rely on "API returned an error" as sole proof no money was posted. Never use "empty queue" to conclude recovery finished. Reconcile from source commands/events through executions, ledgers, and external outcomes.

A tenant-wide freeze can also become a denial-of-service target if control permissions are abused. Monitor frequency and scope of operations, yet never auto-unfreeze simply because a desired duration elapsed. A reminder milestone to re-evaluate is not a license to automatically reopen.

If `reviewAt` exists, that is the time to evaluate. If a product has an auto-expiring freeze mechanism, that condition must be designed and tested explicitly; never use a cache's default TTL as a business expiration.

## 14. Practice exercise

A tenant has three refund requests:

- `R1` was accepted by the provider, but the response was lost; the app is in `UNKNOWN`.
- `R2` is `APPROVED`, sitting in the queue, with no dispatch attempts yet.
- `R3` just reached the API, not yet admitted.

Responders discover an approval-bypass vulnerability via a batch endpoint and freeze `MONEY_OUT` at epoch 42. During the freeze, the approver of `R2` has their approval permission revoked; another user attempts to change `R2`'s amount and resend with the same key.

Carry out the following:

1. Identify every API, batch, worker, and replay path that must obey the same gate.
2. Describe the local freeze boundary and external effects that cannot yet be claimed stopped.
3. Design reconciliation for `R1` without swapping keys or releasing reservations due to timeout.
4. Hold `R2` without creating an execution; determine re-approval requirements per policy.
5. Reject modifying content on the old key and enforce permissions on the target object.
6. Return accurate status for `R3`, stating clearly whether any work was admitted.
7. Draft a recovery manifest, conditions to enter `RECOVERY`, and criteria to re-freeze.
8. Write two race tests per section 12.3 and one test for `R1`'s callback arriving after the freeze.

A complete solution must provide evidence that the freeze blocked new executions within the committed scope, `R1` reconciled accurately, `R2` did not bypass approval via replay, and `R3` did not report fake success. Upon reopening, execution and deduplication history must remain intact for safe continuation; any adjustments to past transactions must go through authorized business commands with separate evidence.
