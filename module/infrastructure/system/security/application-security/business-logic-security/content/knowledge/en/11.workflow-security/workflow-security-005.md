# Workflow timeout — Time limits of business workflows

## 1. Timeout is part of business rules

**Workflow timeout** defines how long a workflow, a step, or an authority to perform an action remains valid, and what the system must do when that limit is exceeded. This is a backend-enforced condition, not merely a countdown timer on the UI.

In the **Workflow Security** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, timeouts help prevent exploiting stale approvals, holding prices or resources for too long, continuing expired workflows, and resending requests to create additional business effects. It must work in concert with business invariants, state machines, object-level authorization, transactions, and idempotency.

The running example is a purchase requisition awaiting approval:

- A workflow run may only be approved within at most 30 minutes from submission for approval.
- The current approval step may have a shorter deadline than the overall workflow limit.
- The approver must have permission on the exact requisition and exact tenant, and must not self-approve their own requisition.
- Price, total amount, and approved document version must be determined by the server.
- Once expired, no new approval is allowed; if resources are held, the system must reclaim them per policy.
- To execute again after expiration, a new workflow run must be created and conditions re-checked, rather than reviving the old run by editing timestamps.

A common vulnerability occurs when the backend only checks `state == PENDING_APPROVAL`. A cleanup job runs every minute, so an overdue workflow that the job has not yet transitioned to `EXPIRED` still gets approved. The job schedule then accidentally becomes the security boundary.

The goal of this lesson is to design deadlines with a trusted source, place time checks at the exact decision point, handle races between approval and expiration, and avoid conflating timeout with undoing effects that already occurred.

## 2. Distinguish timeout types

| Limit type | Question it answers | What does it not guarantee by itself? |
| --- | --- | --- |
| HTTP/request timeout | How long does one party wait for a response? | That the server stopped processing or the transaction rolled back |
| Session timeout | Is the login session still valid? | That the workflow or specific approval authority is still valid |
| Credential/challenge timeout | Can the link, confirmation code, or authorization evidence still be used? | That the object is still at the right step and unchanged |
| Step timeout | How long can a step wait or execute? | That the overall workflow has not exceeded the total limit |
| Absolute workflow timeout | What is the maximum lifetime of a workflow run? | That external resources have already been reclaimed immediately |
| Inactivity timeout | Has too much time passed without policy-recognized activity? | That users cannot keep it alive forever if every request refreshes the limit |
| Worker lease/heartbeat timeout | Does the worker still hold execution rights or report progress? | That the old worker died and can no longer write data |
| Storage TTL | How long is a record retained or eligible for deletion? | That business actions will be blocked at the exact deadline |

For example, a client times out after 5 seconds while the backend already approved and committed. The client must not infer the request is unapproved and create a new request with another key. Conversely, a multi-hour login session must not automatically extend a 30-minute approval window.

Time-limiting authorization evidence is a useful defense layer. OWASP recommends bounded authorization windows and enforcing execution permission bound to the transaction execution step. However, specific durations must fit the business domain; there is no single right number for every workflow. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 3. Define deadlines before writing code

### 3.1. Choosing start milestones and applicable limits

For a workflow with multiple limits, the effective deadline for an action can be:

```text
effective_deadline = min(
    workflow_expires_at,
    step_expires_at,
    authorization_expires_at if the action requires authorization evidence
)
```

Not every action has the same deadline. For example, a confirmation link may expire before the workflow; the user may request a new link if policy permits, but issuing the link must not automatically extend the workflow.

Clarify:

1. Does the overall workflow clock start at draft creation or at submission for approval?
2. Does the step clock start upon entering the step, upon assignment, or when the approver opens the screen?
3. May retries, re-logins, and heartbeats alter the deadline?
4. Does timeout block only one action, end one step, or end the entire workflow run?
5. Are extensions allowed, who may extend, and is there a total cap?
6. After timeout, which resources or authorization evidence must be revoked?

In this lesson's example, the overall workflow starts at submission for approval. The backend persists the absolute deadline at that moment. Opening the page, checking status, and resending requests do not refresh the deadline.

### 3.2. Exact convention at boundary timestamps

Use a half-open validity interval:

```text
Accepted with respect to time when: decision_at < effective_deadline
Already expired when:               decision_at >= effective_deadline
```

For example, if the deadline is `2026-11-22T03:30:00Z`:

| Decision time | Time check result |
| --- | --- |
| `03:29:59.999999Z` | Not yet expired, if storage precision represents this timestamp |
| `03:30:00.000000Z` | Already expired |
| `03:30:00.000001Z` | Already expired |

Align timestamp precision across Java, driver, and database. Avoid one side rounding to seconds while another compares at microsecond precision and yields different results at the boundary.

### 3.3. Where is "before deadline" measured?

The following policies differ:

- Request arrives at the API before the deadline.
- The server acquires processing rights and decides the action before the deadline.
- The transaction must commit before the deadline.
- An external effect must complete before the deadline.

This lesson chooses the second policy: **the server fetches the decision timestamp from the database after locking the required data, checking permissions, and checking business conditions, immediately before writing the state transition**. That timestamp is stored alongside the outcome. If the transaction rolls back, no successful approval exists.

A request entering a queue before the deadline that only acquires the lock after the deadline will be rejected. A client self-sending `requested_at` before the deadline does not alter the outcome.

A transaction may commit after the deadline even if a valid decision was made before the deadline. This aligns with the chosen policy. If the domain requires commit or external effect completion before the deadline, a mechanism meeting that requirement must be designed; a time check before `COMMIT` does not itself prove the actual commit time.

## 4. State model and invariants

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL: SUBMIT
    PENDING_APPROVAL --> APPROVED: APPROVE before deadline
    PENDING_APPROVAL --> EXPIRED: deadline reached
    PENDING_APPROVAL --> CANCELLED: Valid CANCEL
    APPROVED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

This is a simplified single-step model. `EXPIRED`, `APPROVED`, and `CANCELLED` are terminal states of this workflow run. Downstream processing workflows can be modeled separately.

Main invariants:

```text
Committed APPROVE
    => source is PENDING_APPROVAL
    AND authorized on the exact object
    AND approved data is the exact revision
    AND decision_at < effective_deadline.

PENDING_APPROVAL and deadline reached
    => do not accept new APPROVE,
       even if the stored database state has not yet updated to EXPIRED.

EXPIRED
    => does not return to PENDING_APPROVAL in the same run via normal operations.

Retry of the same completed operation
    => does not create additional state transitions or side effects.
```

### 4.1. Logical expiration and state update are two separate things

At the deadline, the time condition logically strips the workflow of its eligibility for approval immediately. A job may flip the state to `EXPIRED` a few seconds later. The system stays safe if every action-accepting path checks the authoritative current deadline.

The design can be viewed through two requirements:

- **Safety:** no new action is accepted after the deadline under defined policy.
- **Liveness:** overdue workflows are eventually recorded as expired, resources reclaimed, and necessary notifications sent.

The deadline guard on the execution path protects the first requirement. Schedulers, on-access handling, and recovery mechanisms protect the second. Having only one of the two is insufficient.

### 4.2. Do not immediately delete records to represent timeout

If workflows are deleted immediately upon expiration, late callbacks may be misinterpreted as new requests or lack data for reconciliation. Retain terminal states for a duration matching retry, investigation, and retention obligations. Business expiration policy and data deletion policy must be designed separately.

## 5. Common ways timeouts are abused

| Abuse method | Weak design | Defensive direction |
| --- | --- | --- |
| Disabling JavaScript or altering local machine clock | Countdown timer only on frontend | Server enforces deadline using a trusted time source |
| Sending a later `expires_at` in body | Mass assignment into workflow entity | Deadline is a server-managed field |
| Opening page or calling API continuously | Every request refreshes inactivity timeout | Only meaningful activities refresh; still enforce an absolute cap |
| Sending before deadline then stalling request for locks | Checking at start of request with stale timestamp | Check at decision point after acquiring locks |
| Waiting for slow cleanup job then calling approve | Only checking whether state flipped to `EXPIRED` | Check deadline on every protected state-transition path |
| Using old link after resubmitting for approval | Token bound only to order ID | Bind token to workflow run, action, and relevant version/context |
| Sending old callback after another worker took over | Not checking attempt or current write authority | Verify callback source and use attempt/fencing token |
| Timing out then resending to charge or hold resources again | Retry without idempotency | Persist operation result and deduplicate at every side-effect boundary |
| Creating many workflows to hoard resources | Limiting time per workflow only | Enforce count limits, quotas, and resource budgets per actor/tenant |

A short timeout shrinks the abuse window but does not replace authorization. Unauthorized actors must not approve just because they submit before the deadline. Likewise, an unexpired signed link does not itself prove the order has not been cancelled or already approved.

## 6. Time source and data model

### 6.1. Use one authoritative source for decisions

In a single relational database model, the database clock can be chosen as the deadline comparison source. Application nodes all use this source when deciding on database-managed data.

Do not take decision time from the client, webhook payload, or browser countdown timer. An externally signed timestamp may be a fact to verify, but whether it determines an event occurred before the deadline is a separate policy.

In PostgreSQL, `CURRENT_TIMESTAMP` and `now()` reflect transaction start time. If a transaction starts before the deadline and waits on locks until after the deadline, that value can still lie before the deadline. `clock_timestamp()` reflects the time when called; in this design, call it after acquiring necessary locks. [PostgreSQL documentation on current date/time](https://www.postgresql.org/docs/current/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

A single shared time source does not eliminate clock adjustments or primary failover to a host with clock skew. Synchronize clocks, monitor drift, and define anomaly handling policies. For highly sensitive time windows, specify acceptable clock skew bounds. Do not silently add a "grace period" in individual services, as it makes effective deadlines diverge from policy.

A monotonic clock inside a process is useful for measuring local processing durations. It does not directly replace absolute timestamps that must be persisted and compared across restarts or across machines.

### 6.2. Illustrative schema

```sql
CREATE TABLE approval_workflow (
    id                    uuid PRIMARY KEY,
    tenant_id             uuid NOT NULL,
    document_id           uuid NOT NULL,
    document_version      bigint NOT NULL,
    state                 varchar(32) NOT NULL,
    version               bigint NOT NULL DEFAULT 0,
    submitted_at          timestamptz NOT NULL,
    workflow_expires_at   timestamptz NOT NULL,
    step_expires_at       timestamptz NOT NULL,
    decision_at           timestamptz,
    decided_by            uuid,
    policy_version        varchar(128) NOT NULL,

    CHECK (state IN (
        'PENDING_APPROVAL', 'APPROVED', 'EXPIRED', 'CANCELLED'
    )),
    CHECK (version >= 0 AND document_version >= 0),
    CHECK (workflow_expires_at > submitted_at),
    CHECK (step_expires_at > submitted_at),
    CHECK (
        state <> 'APPROVED'
        OR (
            decision_at IS NOT NULL
            AND decided_by IS NOT NULL
            AND decision_at < LEAST(workflow_expires_at, step_expires_at)
        )
    ),
    CHECK (
        state <> 'EXPIRED'
        OR (
            decision_at IS NOT NULL
            AND decision_at >= LEAST(workflow_expires_at, step_expires_at)
        )
    )
);
```

Each `id` represents one workflow run. A new run gets a new ID, even for the same `document_id`. `document_version` binds the decision to specific requisition data; editing prices or critical data must render old approval runs unusable per policy.

The schema above illustrates the case without an extra challenge. If an action requires an earlier-expiring challenge, the effective deadline must also account for the challenge on the execution path. Do not let `NULL` accidentally mean "no expiration" when business rules mandate a deadline.

Constraints help protect data shape and relationships between stored timestamps and deadlines. They do not prove `decision_at` came from a trusted source, do not replace authorization checks, and do not stop an overly privileged database account from forging data. The backend must control which fields clients are permitted to send.

## 7. Approval and expiration must contend on the same data

### 7.1. Lock first, then check time

An easy-to-reason-about implementation is a short transaction with row locking:

1. Read the workflow by both tenant and ID using `SELECT ... FOR UPDATE`.
2. Verify current object-level permissions.
3. Handle idempotency to recognize already-completed operations.
4. For a new operation, check state, version, and business data; acquire additional locks needed for invariants.
5. Fetch decision time from the database after steps that may wait for locks.
6. If expired, write transition to `EXPIRED`; if still valid, write `APPROVED`.
7. Save audit, side-effect intent, and idempotency result in the same transaction.
8. After the transaction commits, map the result to the API response.

Locks must not be held while waiting for user confirmation on the UI or waiting for a network service response. If multiple resources require locking, approval, expiration, and cancellation paths must follow a consistent lock order.

### 7.2. Illustrative Java skeleton

The snippet below uses Spring's `TransactionTemplate`. Repositories, policies, and result types are illustrative contracts, not a complete program ready to copy and run directly.

```java
public ApprovalOutcome approve(ApproveCommand cmd, TrustedActor actor) {
    return transactions.execute(tx -> {
        ApprovalWorkflow wf = workflows.lockByTenant(
            actor.tenantId(), cmd.workflowId());

        // Object-level permission check; do not fold state conditions in here.
        access.requireApprovalScope(actor, wf);

        IdempotencyClaim claim = idempotency.claim(
            actor.tenantId(), actor.subjectId(), "APPROVE_WORKFLOW",
            cmd.idempotencyKey(),
            fingerprints.approval(cmd.workflowId(), cmd.expectedVersion()));

        if (claim.isCompleted()) {
            return claim.originalOutcome();
        }

        if (wf.version() != cmd.expectedVersion()) {
            throw new StaleWorkflowException();
        }
        if (wf.state() != WorkflowState.PENDING_APPROVAL) {
            throw new InvalidWorkflowStateException();
        }

        // Use server data; lock or check document version as needed.
        approvalRules.requireAllowed(actor, wf);

        // SELECT clock_timestamp() on the same database/transaction.
        // Fetch after lock-waiting steps, right before deciding the write.
        Instant decisionAt = databaseClock.currentInstant();

        ApprovalOutcome outcome;
        if (!decisionAt.isBefore(wf.effectiveDeadline())) {
            outcome = expiration.expireLocked(wf, decisionAt);
        } else {
            int changed = workflows.approveIfPending(
                actor.tenantId(), wf.id(), wf.version(),
                actor.subjectId(), decisionAt);

            if (changed != 1) {
                throw new ConcurrentWorkflowChangeException();
            }

            UUID eventId = audit.appendApproved(wf, actor, decisionAt);
            outbox.enqueueApprovalAccepted(eventId, wf.id());
            outcome = ApprovalOutcome.approved(
                wf.id(), wf.version() + 1, eventId);
        }

        idempotency.complete(claim, outcome);
        return outcome;
    });
}
```

Mandatory contracts to understand the example accurately:

- `TrustedActor` comes from verified authentication. Queries and permission checks must scope to the exact tenant, workflow, and related documents.
- `approvalRules` checks creator differs from approver, permissions/limits, and relevant data versions. If that data lies outside the workflow row, locking the workflow row alone does not protect it.
- `IdempotencyClaim` is durably persisted, has a unique constraint on the proper scope, and verifies the fingerprint. Same key with different business content must be rejected. If the command adds other meaningful fields, the fingerprint must include them.
- `databaseClock` fetches time from the database; do not use the application node's `Instant.now()` in an implementation choosing the database as the authoritative source.
- `expireLocked` checks and updates the locked workflow to `EXPIRED`, increments version, writes audit, and writes resource-reclamation outbox if needed. It returns an expired outcome rather than throwing an exception that would roll back that very expiration update.
- All repositories inside the callback participate in the same transaction. Failures writing state, audit, outbox, or idempotency result must roll back everything; do not swallow exceptions causing partial commits.

Returning an expired response is a business outcome. If the controller needs to return an HTTP code indicating inability to continue, it does so after the transaction has committed the expired outcome. The specific HTTP status code must align with the API contract and not disclose workflows the caller is unauthorized to know about.

### 7.3. Conditional update in the database

Approval SQL may look like:

```sql
UPDATE approval_workflow
SET state = 'APPROVED',
    version = version + 1,
    decision_at = :decision_at,
    decided_by = :actor_id
WHERE tenant_id = :tenant_id
  AND id = :workflow_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND :decision_at < LEAST(workflow_expires_at, step_expires_at);
```

Corresponding expiration SQL:

```sql
UPDATE approval_workflow
SET state = 'EXPIRED',
    version = version + 1,
    decision_at = :decision_at
WHERE tenant_id = :tenant_id
  AND id = :workflow_id
  AND state = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND :decision_at >= LEAST(workflow_expires_at, step_expires_at);
```

`:decision_at` is a value fetched by the backend from the database while holding the lock, not a parameter freely chosen by the client. The affected row count must be checked. The timestamp is used consistently for both decision and audit; do not produce two conflicting results via two separate clock reads for the same decision.

These two SQL statements are presented within the locking protocol described above. Do not pull reading the deadline or fetching time outside the transaction and assume the SQL condition alone will fix all remaining race bugs.

### 7.4. Race at the deadline

Suppose the deadline is `03:30:00Z`:

| Sequence of events | Outcome under this lesson's policy |
| --- | --- |
| Approval command holds lock and decides at `03:29:59.9Z` | May approve; expiration job reading later sees `APPROVED` and does not overwrite |
| Request arrives at `03:29:59Z` but acquires lock at `03:30:01Z` | Cannot approve; decision time is past the deadline |
| Expiration job holds lock and writes `EXPIRED` first | Approval request reads terminal state and is rejected |
| Approval command checked conditions but transaction rolled back | No valid approval exists; subsequent handling must re-read state and time |

Limiting transaction duration and lock timeout aids operational stability, but lock timeout does not replace the business deadline. If acquiring the lock fails, return an error result or appropriate retry prompt; do not fall back to an approval branch skipping the lock check.

## 8. Expiration jobs: ensuring reclamation without deciding on behalf of the backend

Three mechanisms can be combined:

- **Check on the write path:** every protected action verifies the deadline.
- **On-access handling:** a valid operation may record the workflow as expired within its transaction.
- **Background job or delayed message:** proactively finalize workflows that no one accesses anymore.

A background job can fetch a candidate batch in PostgreSQL:

```sql
SELECT tenant_id, id
FROM approval_workflow
WHERE state = 'PENDING_APPROVAL'
  AND LEAST(workflow_expires_at, step_expires_at) <= clock_timestamp()
ORDER BY LEAST(workflow_expires_at, step_expires_at), id
LIMIT :batch_size
FOR UPDATE SKIP LOCKED;
```

After holding the lock, the worker fetches fresh time and re-checks conditions before transitioning each workflow to `EXPIRED`. State changes, audit, and outbox commit in the same transaction. Batch size must be small enough not to hold locks for long; locked candidates will be handled on another pass.

An index on the effective deadline expression for pending workflows can be created to match actual workload. The batch query does not replace monitoring for stuck records or records repeatedly skipped due to locks.

A delayed message should carry only identifiers and the deadline/version observed when scheduled. When the message arrives, the worker must re-read the current deadline. Messages can arrive early, late, duplicated, or carrying a stale deadline after a valid extension. They have no authority to force workflow expiration simply because the payload timestamp has passed.

If the scheduler stops for 10 minutes, deadline guards must still block overdue approvals. However, resources may not be reclaimed during that gap; that is an availability and resource-hoarding issue needing alerting, not a reason to reopen approval rights.

## 9. Retries, late callbacks, and external side effects

### 9.1. Retry after deadline is not necessarily a new operation

A workflow is validly approved at `03:29:59Z`, but the response is lost. The client retries with the same key at `03:30:05Z`. If the outcome committed and the caller still has permission to read it per policy, the backend returns the old result without approving a second time or extending the workflow.

Therefore, the branch recognizing already-completed operations precedes time conditions applied to **new operations**. This is not bypassing timeout; the system is returning evidence of an action that already validly occurred.

Idempotency results must be bound to tenant, actor, action, and command content. Do not return someone else's result just for knowing a key. Nor should key retention be set so short that valid retries are easily mistaken for new operations. State machines and versions must still protect the system once keys expire from retention.

If the backend does not know whether the transaction committed, keep the same key when querying/retrying. An HTTP timeout alone does not prove business failure.

### 9.2. Old callbacks must not resurrect workflows

Callbacks must verify the sender source and bind at least to the right workflow/run, action, and related object. A valid signature does not mean the callback still matches current state.

For example, suppose a step is reassigned to another worker. Callbacks from the old attempt must be rejected or recorded as late per policy. If the system reuses the same workflow ID across multiple attempts, a monotonically increasing `step_attempt_id` or generation is needed and checked at the update site. Do not rely solely on the string `PENDING` reappearing to conclude a callback is still valid.

If a callback merely confirms an event that already happened at another system, distinguish:

- **Granting authority for a new post-deadline action:** disallowed by default in this lesson's model.
- **Recording an external fact that already occurred:** must be persisted and reconciled, never discarded just because the internal workflow expired.

When accepting an external timestamp to determine an event occurred before the deadline, define clear rules on signing source, skew bounds, anti-replay, transaction linkage, and actual state. Do not use browser-claimed time as grounds.

### 9.3. Timeout does not automatically cancel effects that already occurred

A call to an external service that times out may have created an effect at the recipient. Closing the connection or marking the workflow `EXPIRED` does not undo it.

If timeout needs to release held inventory or held limits:

1. Record expiration and reclamation intent durably in the same transaction.
2. Send the release command through a mechanism with retries; each command binds to a specific `reservation_id`.
3. The resource manager executes release idempotently, conditioned on current hold state.
4. Increment available quantity back only once. Do not add resources back unconditionally on every message delivery.
5. Track cases not yet released and reconcile with the authoritative system.

If the resource was already consumed by a valid action, do not treat release as if it were still held. Compensation or dedicated exception handling may be needed. `EXPIRED` indicates workflow continuation authority ended; release state may need separate tracking such as `RELEASE_PENDING` and `RELEASED`.

## 10. Inactivity timeout, heartbeat, and extension

### 10.1. Do not allow keeping workflows alive indefinitely

If an inactivity timeout exists, the new limit usually must respect an absolute ceiling:

```text
new_step_deadline = min(
    last_qualifying_activity_at + idle_limit,
    workflow_expires_at
)
```

`qualifying activity` must be defined as a meaningful, authenticated action. A status read request, image load, or automatic ping does not inherently prove the user is progressing the business workflow. Throttle refresh frequency to avoid unnecessary database writes.

Do not recompute `workflow_expires_at = now + 30 minutes` on every request. That turns an absolute limit into a sliding window that can be stretched forever.

### 10.2. Heartbeats only prove progress under a defined contract

A heartbeat can extend a task lease or signal that a worker is alive, but must not silently extend the overall business deadline. One example is AWS Step Functions: a heartbeat resets the heartbeat clock, while the task's maximum timeout still applies regardless of heartbeat count. [AWS: SendTaskHeartbeat](https://docs.aws.amazon.com/step-functions/latest/apireference/API_SendTaskHeartbeat.html).

A worker losing its lease may still be running due to a network partition or pausing and resuming. If a new worker took over, use monotonically increasing fencing tokens/generations and require the write target to check current write authority. A token printed in logs without the write target verifying it does not stop the old worker from causing effects.

### 10.3. Extension is a separate business action

Extension must have its own permission, reason, count limit, and version check. Extension decisions and expiration decisions must contend on the same data via locks or an equivalent atomic mechanism.

In the example policy:

- Only extend a step while the workflow is still valid.
- The new step deadline must not exceed the workflow run's absolute deadline.
- An `EXPIRED` workflow cannot be resurrected; create a new run with a new ID if allowed.
- Audit old/new deadlines, actor, reason, policy version, and decision time.
- Update or invalidate old challenges by version/attempt; issuing a new challenge does not expand an old challenge's authority.

If business rules permit exceptions to the total limit, model and approve that exception explicitly. Do not let a general profile-update endpoint edit deadlines like ordinary attributes.

## 11. Observing and investigating timeouts

Audit logs for a timeout decision should suffice to distinguish the actual deadline from when a worker processed it:

```text
workflow_id, tenant_id, document_id, workflow_version
action and before/after state
effective_deadline, decision_at, policy_version
executing actor or service
request/command ID and idempotency reference when applicable
reason_code: DEADLINE_EXCEEDED, STALE_ATTEMPT, EXTENSION_DENIED...
```

Do not log raw confirmation codes, access tokens, or callback secrets. Reading audits must also obey data and tenant access controls. A rejected event must not be described as if the workflow were approved successfully.

Useful operational metrics:

| Metric | What to investigate |
| --- | --- |
| Max age of overdue workflows not yet marked `EXPIRED` | Is the scheduler stuck or backlog too large? |
| Resources still held after workflow expiration | Is reclamation being retried and reconciled? |
| Request rejection rate due to deadline | Is UX causing delays, or is there abusive behavior? |
| Stale or duplicate callbacks per attempt | Are there abnormal retries, queue lag, or integration issues? |
| Lock wait time at decision point | Is contention causing many requests to miss valid windows? |
| Extension counts per actor/tenant | Are there signs of prolonged resource hoarding or privilege misuse? |
| Clock skew and time-source failover events | Are deadline decisions exposed to time infrastructure risks? |

When reconciling audits with current state, account for in-flight transactions and event delivery lag. Do not treat expiration job lag as extra time during which a workflow is permitted to act.

## 12. Testing boundaries and attack scenarios

You do not need to wait 30 real minutes to test. Abstract the time source so pure logic tests can set timestamps before, at, and after the deadline. For execution paths using the database clock, separate integration tests are required to verify locks, transactions, and time-fetching truly interact properly.

| Scenario | Result to observe |
| --- | --- |
| Decision before, at, and after deadline | Accepted, rejected, and rejected respectively per half-open convention |
| Step deadline earlier than workflow deadline | Step deadline applies |
| Challenge expires earlier than the other two deadlines | Expired evidence is not accepted |
| Alter client clock or send arbitrary `expires_at` | Does not alter authoritative deadline |
| Disable expiration job | No overdue approvals allowed; when job recovers, reclamation proceeds |
| Transaction starts before deadline, waits on lock past deadline | Does not use stale transaction start timestamp to approve |
| Approval and expiration job run concurrently | Only one valid outcome commits, terminal state not overwritten |
| Audit or outbox insert fails | State and idempotency result roll back with transaction |
| Expiration branch returns API error | Transition to `EXPIRED` still commits if that is the branch design |
| Retry with same key after valid approval and past deadline | Returns old result, does not re-execute effects |
| Same key but different workflow or content | Rejected as conflict |
| Stale expiration message arrives after valid extension | Re-reads deadline, does not expire based on old payload |
| Callback from prior attempt or old workflow | Does not mutate current run |
| Duplicate resource release command delivered | Releases only once; does not increment available resource multiple times |
| Use key or workflow ID of another tenant | Does not leak outcome, deadline, or object data |
| Continuous pings to stay alive | Does not exceed absolute limit or valid activity policy |
| Old worker writes after losing lease | Write target rejects unauthorized token/generation |
| Database clock adjusted abnormally | Alerts and behaves per defined skew policy |

To test races, use two real connections and coordinate holding/releasing locks around the deadline, rather than merely calling two functions sequentially. Read committed results from another connection and inspect state, version, audit, outbox, and valid side-effect counts.

The scenarios above are testing requirements for real deployed systems; the code skeleton in this lesson has not been run as a complete application.

## 13. Design exercise

A system allows holding inventory for 10 minutes, confirming via a 5-minute link, and executing a background task with a 30-second lease. Users may request a new link, while the background task has heartbeats.

Design:

1. Which deadline governs confirmation authority at each point in time? May a new link extend the inventory hold duration?
2. Which state machine prevents confirmation after inventory hold expires even before the cleanup job reclaims it?
3. Which fields bind the link to the exact workflow run and exact confirmed data?
4. How is a request arriving before the deadline but waiting on locks past the deadline handled under your chosen policy?
5. When an external task executed but the callback arrived late, how do you record the fact without unlawfully resurrecting the workflow?
6. How do two identical release commands return inventory only once?
7. How long must idempotency results and terminal states be retained relative to retry/callback windows?
8. Which tests prove heartbeats and requesting new links cannot create an infinitely lived workflow?

A complete design must state clearly the time source, decision point, atomic update conditions, and handling of effects that already occurred. Workflow timeout only protects business rules when deadlines are enforced on every action path, and termination and reclamation operate durably afterward.
