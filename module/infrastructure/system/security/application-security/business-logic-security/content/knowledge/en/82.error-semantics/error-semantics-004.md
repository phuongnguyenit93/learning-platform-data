# Expired operation response

## 1. Purpose and scope

An **expired operation response** indicates that a business operation can no longer be accepted according to its business expiration deadline. A proper response must explain enough for the caller to recover safely, without turning expiration into a way to bypass approvals, alter prices, or produce duplicate effects.

In the **Error Semantics** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, an “expired” notice must be grounded in authoritative state, business invariants, object-level authorization, transactions, and idempotency. A passed deadline does not by itself prove an operation was never accepted or never produced effects.

The running example is a time-bounded checkout confirmation session tied to an order, actor, and server-determined pricing conditions. All IDs, timestamps, states, and error codes in this lesson are illustrative design conventions, not mandatory API standards.

After this lesson, you should be able to:

- Distinguish business expiration from login expiration, timeouts, and unknown outcomes.
- Determine when deadlines are evaluated and identify authoritative time sources.
- Design error codes, outcomes, and recovery paths that do not cause duplicate effects.
- Preserve state machine correctness when confirm, expiry workers, and retries run concurrently.
- Return accurate historical outcomes when an operation was previously accepted.
- Test time boundaries, transaction failures, and abuse scenarios.

## 2. What expires, and what does it mean?

### 2.1. Do not conflate different kinds of expiration

| Expiration type | Meaning | What must not be inferred |
| --- | --- | --- |
| Business confirmation session | Deadline to consider accepting a bound selection | Expiration does not mean all prior results must be undone |
| Price quote | Validity window of pricing terms per policy | Creating a new session does not automatically keep the old price |
| One-time approval or challenge | Validity window of confirmation evidence/authority in the exact context | Issuing a new reference does not replace a fresh approval if policy requires one |
| Login token | Authentication lifetime per access mechanism | Re-authenticating does not extend a business operation |
| External reservation or authorization | Lifetime of a specific resource/dependency | An unexpired checkout session does not guarantee that dependency is still valid |
| Idempotency record | Retention period of outcomes to recognize retries | Record eviction does not mean the business action never occurred |
| Response wait timeout | Wait limit of caller or infrastructure | Timeout does not prove transaction rollback |

A UI might call several of these “session expired.” The backend must still preserve their distinct meanings to choose the right behavior. Do not force users to create a new command merely because the caller stopped waiting for the old command's response.

### 2.2. Deadlines need a defined boundary

An illustrative contract can choose the condition:

```text
Eligible for acceptance consideration when:
    operation is AWAITING_CONFIRMATION
    and decision_time < expires_at

Time-ineligible when:
    decision_time >= expires_at
```

`decision_time` is read from a trusted source at the evaluation step under the operation's coordination mechanism. It is not the browser's clock, page-open time, gateway arrival time, or the start of a transaction long before a lock was acquired.

Exact boundary equality must be specified. In this example, the validity interval excludes `expires_at`. Time resolution must also be unified; do not compare in seconds in one place and milliseconds in another and expect identical boundaries.

### 2.3. Acceptance deadline differs from completion deadline

This lesson adopts an illustrative policy: the time condition is evaluated at a coordinated decision point; acceptance is published only after the transaction commits. This policy does not promise that commit or external side effects always finish before `expires_at`.

If a product requires “must commit before deadline” or “provider must receive before deadline,” that is a different contract. Do not place an early check inside a transaction and claim every kind of deadline has been satisfied.

Define the decision point, coordination mechanism, and each dependency's conditions according to actual policy. The field name `expires_at` alone does not spell out those guarantees.

## 3. State machine must preserve what happened

### 3.1. An illustrative state model

| State | Meaning |
| --- | --- |
| `AWAITING_CONFIRMATION` | Waiting for selection; acceptance decision not yet committed |
| `ACCEPTED` | Acceptance decision committed at the source; subsequent work may still be pending |
| `PROCESSING` | Executing next steps, possibly involving external systems |
| `SUCCEEDED` | Completion outcome verified per contract |
| `EXPIRED` | No longer accepts new confirmation for this session per deadline |
| `CANCELLED` | Cancelled via a valid state transition |
| `RECONCILING` | A step's outcome is unclear; must reconcile before further decisions |
| `FAILED_FINAL` | Final failure outcome determined per workflow contract |

These states are an illustrative model. `FAILED_FINAL` does not automatically mean all side effects were undone; if a workflow has multiple effects, persist their outcomes and corresponding compensation steps.

```mermaid
stateDiagram-v2
    [*] --> AWAITING_CONFIRMATION
    AWAITING_CONFIRMATION --> ACCEPTED: Conditions met and transaction commits
    AWAITING_CONFIRMATION --> EXPIRED: Expired at coordinated evaluation point
    AWAITING_CONFIRMATION --> CANCELLED: Valid cancellation
    ACCEPTED --> PROCESSING: Begin execution step
    PROCESSING --> SUCCEEDED: Completion verified
    PROCESSING --> RECONCILING: Outcome unclear
    RECONCILING --> SUCCEEDED: Reconciliation confirms completion
    RECONCILING --> FAILED_FINAL: Reconciliation determines final failure
```

The diagram does not list every failure branch of a product. What matters is having no automatic edge from `ACCEPTED` or `SUCCEEDED` to `EXPIRED` simply because the clock moved past the confirmation deadline.

### 3.2. Accepted state must override clock inference

Suppose a session has a 09:10 deadline, was validly accepted at the decision point before the deadline, and committed. The client loses the response and retries at 09:12.

Do not merely check `now > expires_at` and return “not executed because expired.” The server must inspect stored results and state. The response can be the prior acceptance receipt or an in-progress status depending on contract; it does not create a new acceptance.

Conversely, a session that is genuinely `EXPIRED` must not return to waiting merely because the client changed its clock, swapped idempotency keys, or re-sent a token whose signature still validates.

### 3.3. Do not use a single boolean for every outcome

Flags like `expired=true` and `success=false` are insufficient if it is unclear whether they describe the confirmation session, current command, or external effect. An already accepted session may be waiting on a payment result even after the confirmation step's deadline passed.

Represent state and outcome along business boundaries. When multiple deadlines exist, use distinct names and definitions rather than letting a single `expired` column govern the entire workflow.

## 4. Response decision matrix

### 4.1. Evaluating after confirming read permission on the operation

| What the system determined | Meaningful response | Behavior not to perform |
| --- | --- | --- |
| Waiting, before deadline, other preconditions met | Proceed to consider acceptance in transaction | Do not skip checking revision, price, or permissions |
| Waiting, at or past deadline, no prior acceptance | `OPERATION_EXPIRED` for the confirmation step | Do not enqueue confirmation or extend from payload |
| Same command already accepted | Return stored command result and appropriate state context | Do not turn the old result into expired |
| Session already accepted, but caller uses a new command | Already accepted/processed result per once-only contract | Do not create a second side effect |
| Currently processing or reconciling | Pending/reconciling status with permitted reference | Do not assert not executed because deadline passed |
| Cancelled | Cancelled outcome per contract | Do not rewrite cancellation history as expired for convenience |
| Insufficient history or source unreadable | Undetermined or unavailable per contract | Do not fabricate expired with no side effect |
| Caller lacks permission | Access/unavailable error per information-concealment policy | Do not disclose state, deadline, or receipt |

If multiple preconditions fail simultaneously, classification order must be designed consistently. Never let detailed expiration messages become a way to probe the existence of unauthorized objects.

### 4.2. Priority order for idempotency

In an authorized flow, before inferring outcomes solely from a deadline, look up the command within the appropriate scope and fingerprint:

1. Same command and same payload already has a result: return the stored result per contract.
2. Same key but materially different payload: handle as idempotency conflict; do not apply the old intent's result to the new intent.
3. Command in progress or outcome unknown: return/query appropriate status; do not re-run as a new command.
4. No applied outcome for this call: evaluate operation state, deadline, and business preconditions.

This is the ordering of responsibilities after authorization checks—not a requirement to disclose an old command to anyone who knows a key.

### 4.3. Not found does not automatically mean expired

An ID with no record could be a bad ID, out of scope, purged data, or insufficient history. Never treat a timestamp inside a caller-supplied token as sole proof that no side effect ever occurred.

If tombstones or minimal retention records are used to distinguish old operations, specify what they prove and their retention period. Never regenerate the same ID for a new operation so that stale retries map to the new meaning.

## 5. Designing responses for safe recovery

### 5.1. Example of a session genuinely expired before acceptance

Suppose the server verified the caller is authorized, the session was waiting with no acceptance decision, and transitioned the session to `EXPIRED` in a transaction. An error body could be:

```json
{
  "error": {
    "code": "OPERATION_EXPIRED",
    "message": "The confirmation session has expired. Create a new session to review current terms."
  },
  "operation": {
    "ref": "checkout-op-731",
    "state": "EXPIRED",
    "expires_at": "2026-10-05T09:10:00Z",
    "observed_at": "2026-10-05T09:10:02Z"
  },
  "outcome": {
    "scope": "CHECKOUT_CONFIRMATION",
    "status": "NOT_ACCEPTED"
  },
  "recovery": {
    "same_operation_retry": "DO_NOT_RETRY",
    "action": "CREATE_NEW_OPERATION"
  },
  "request_ref": "request-905"
}
```

`NOT_ACCEPTED` speaks only to this session's confirmation step. It does not assert that no temporary reservation existed, no resources remain to be cleaned up, or no other order operations ever occurred.

Guidance to create a new session is appropriate only because the system determined the old confirmation step was not accepted. Do not return this guidance as a default for timeouts or reconciling states.

### 5.2. Machine codes for software, messages for humans

Clients should rely on stable codes and documented outcome/recovery structures, not parse human-readable text to decide retries. Messages may be localized or reworded without altering the machine contract.

Protocol status codes must also be chosen and mapped consistently across the API. Do not treat receiving an error response by itself as proof the transaction did not commit; that depends on the error type and the system-determined outcome.

Do not share the same “expired” code across login tokens, quotes, approvals, and timeouts if they require different recovery actions. If a shared code group is used, include sufficiently clear sub-classifications allowed for disclosure.

### 5.3. A single retryable flag usually lacks meaning

The question “can I retry?” must specify retry what:

- Resending the same command with the same key to retrieve an existing result.
- Resending confirmation on the same expired session.
- Reading status to reconcile an unknown outcome.
- Creating a new session with fresh terms.

These actions are not equivalent. `DO_NOT_RETRY` in the example applies to re-confirming the expired session; it does not forbid reading a receipt or creating a new selection through the proper workflow.

Do not advise waiting a few seconds and retrying the same session if the business deadline has passed and no extension mechanism exists by design. Backoff does not make a terminal operation valid again.

### 5.4. Return only data matching permissions and purpose

Operation reference, deadline, and request reference can help a client already permitted to view the session. Never include confirmation tokens, full signatures, secret keys, private payloads, or stack traces in error bodies.

A server timestamp returned to assist the UI still does not make the client clock authoritative. Final decisions stay in the backend per the state machine and the system's time source.

## 6. Server-side processing flow

### 6.1. Binding operation inputs

A confirmation session should bind decision-relevant facts, such as:

- Tenant, target object, and permitted subject/actor.
- Operation scope, content version, or proposal being confirmed.
- Server-selected price, currency, and terms per policy.
- Revision/generation to verify and server-issued deadline.
- Command identification and single-use mechanism per contract.

The client must not alter `expires_at`, `subject_id`, amount, or target while keeping old confirmation proof. A signed token only verifies origin/content under that mechanism; it does not by itself check current state, object permissions, or prior use.

### 6.2. Pseudocode for confirmation or expiration

```text
Authenticate caller and validate request shape
Resolve tenant from trusted context

BEGIN TRANSACTION
    Coordinate on operation and related data per design
    Read operation within the right scope
    Check object-level permissions and actor constraints

    Look up command/key within scope and verify fingerprint
    If stored result exists:
        select historical result per contract, do not re-apply
    If key conflict or outcome currently unknown:
        select appropriate result, do not auto-create replacement command
    If eligible to evaluate a new command:
        check operation state
        if already ACCEPTED/PROCESSING/SUCCEEDED:
            do not perform a second confirmation
        if already EXPIRED or CANCELLED:
            select corresponding terminal result
        if AWAITING_CONFIRMATION:
            decision_time = read time at the defined evaluation point
            if decision_time >= expires_at:
                transition to EXPIRED conditionally/with version
                persist NOT_ACCEPTED result for the confirmation step
                record required evidence per contract
            if decision_time < expires_at:
                check revision, proposal, price, and remaining invariants
                transition to ACCEPTED conditionally/with version
                persist command result
                record audit/outbox for accepted work
COMMIT

Build response from determined outcome after commit
```

This pseudocode does not require every application to use the same locking mechanism or schema. Other paths—including background jobs and admin tools—must also enforce state conditions, generation checks, and corresponding invariants.

### 6.3. Do not record expired and accidentally roll back what must persist

If the expiration branch updates state, saves the command result, and then throws an exception that rolls back the transaction, the expiration marker may not exist as the developer assumed.

In designs that persist terminal results durably, complete the decision's transaction and then map to an error response at the proper layer. Do not emit an “expired” event or claim a result was persisted if the transaction did not commit.

Some designs compute expiration on read rather than persisting state immediately. Even then, keep blocking acceptance properly and document evidence-persistence limits clearly. Never mix the two models—claiming terminal persistence while actually returning only a transient message.

### 6.4. Do not emit side effects before acceptance is persisted

If the system sends a payment request first and checks confirmation expiry afterward, an expired response can accompany an effect that already happened. Changing the message text does not fix this ordering bug.

Separate durable acceptance from execution intent using transactions/outbox appropriately. External effects need their own idempotency and reconciliation; an outbox does not automatically make all systems commit together or execute once.

## 7. Time sources and contention at deadlines

### 7.1. Client-side time is UI assistance only

The server issues the deadline per policy and stores it with the operation. Browser countdowns help user experience, but have no authority to extend or confirm on behalf of the backend.

Callers can adjust device clocks, forge timestamp fields, reuse stale pages, or call APIs directly. None of those actions may alter the session's bound time conditions and content.

Store absolute timestamps with an explicit timezone convention, such as UTC. Never compare two time strings in a way that drops timezone or precision.

### 7.2. Sample time at the actual check point

If a request enters the gateway at 09:09:59 but waits for a lock until 09:10:02, a 09:10 deadline may already be expired under this lesson's decision-point policy. Gateway arrival time does not reserve a decision not yet evaluated.

Conversely, if product policy uses another intake point, it must have intake proof and matching coordination. Do not retroactively pick a favorable timestamp after seeing a request arrived late.

Understand whether the time function used returns current execution time or a fixed value captured when the transaction/context began. A `now` captured before a long wait could let the backend accept a session using stale time.

### 7.3. Multiple nodes need a consistent time contract

If one node treats a session as expired while another still accepts it, callers can retry across nodes for a favorable outcome. Define the authoritative time source, acceptable skew, and how checks occur at the decision point.

Monitor clock skew or time-source failures. When validity cannot be reliably determined, neither grant access from the client clock nor assert expiration as a proven fact. Undetermined behavior needs an explicit policy, potentially including pausing acceptance and reconciling.

Persisted terminal states must not revive if a clock steps backward. In-memory timers also cannot replace durable deadlines across restarts or node failover.

### 7.4. Expiry workers must coordinate with confirm

A background job may find overdue sessions to transition state and clean up resources. The job must re-check conditions at update time rather than trusting an earlier snapshot.

The core condition in the model is: transition only from `AWAITING_CONFIRMATION` matching deadline and version/generation. If confirm already committed `ACCEPTED`, the stale job must not overwrite it to expired.

Use locks, conditional updates, or suitable coordination so two decisions cannot both win. If the update fails, re-evaluate state under permissions; do not report expired simply because the job picked that ID in an earlier query.

A slow job must not keep a session valid indefinitely. The confirm flow still checks the deadline at its decision point instead of waiting for a job to flip the state column before rejecting.

## 8. Idempotency and historical outcomes

### 8.1. Retries after the deadline may have to return the old acceptance result

Suppose command A was validly accepted, the transaction committed, and the response was lost. When A is resent after the deadline, the right result is returning A's decision per contract—not executing anew or denying history with an expired code.

You can return the original decision and current state separately: for instance, original decision accepted while current state is processing or succeeded. Label timestamps and roles clearly so the client does not mistake a historical receipt for final completion of every downstream effect.

Returning old results must still respect current permissions and data scope. Knowing an idempotency key does not grant permission to read someone else's receipt.

### 8.2. Changing keys does not turn an old session into a valid new operation

Single-use sessions need state or constraints beyond the key table. If A was already accepted, a caller sending key B for the same session must not trigger another confirmation merely because B is missing from the idempotency table.

If the session is already expired, a new key does not extend it. The backend returns terminal state per contract and enqueues no new side effect.

Same key with changed amount, target, or critical option is a different conflict. Do not treat it as a retry of the old payload; also do not advise swapping keys to bypass fingerprint verification.

### 8.3. Idempotency retention is not business validity

Idempotency records may have their own retention period. If purged after an effect already occurred, the system still needs to uphold the once-only invariant—such as via operation state, business uniqueness constraints, or reconciliation records aligned with retention policy.

Do not promise replay protection solely via a short-TTL key when callers can resend an old operation after the TTL expires. Retention of evidence and terminal states must match the retry window and product risk.

If historical records are no longer sufficient to conclude, reflect that limitation. Do not fabricate a `NOT_ACCEPTED` response merely because no key was found and encourage creating a replacement effect.

### 8.4. Expiration results must also be consistent

In designs persisting terminal outcomes, retrying the same command already rejected as expired does not produce repeated expired state transitions. Multiple audit attempts may exist, yet only the single terminal decision per the state machine.

When returning a stored outcome, distinguish the original decision timestamp from when the current response is served. Never update a historical receipt to make it look as if the decision just happened.

## 9. Reservations, external effects, and undetermined outcomes

### 9.1. Confirmation expiry does not mean all resources are cleaned up

A pending session may hold temporary inventory or prepared resources. On expiry, the confirmation step is not accepted, yet cleanup work may still be pending.

Responses must stay scoped: `CHECKOUT_CONFIRMATION=NOT_ACCEPTED` does not assert all external system state has returned to baseline. If cleanup-pending needs display, define an explicit state rather than inferring it from an error code.

Resource cleanup must be idempotent and bound to the exact operation/generation. A cleanup job from an old session must not release a reservation legitimately transferred to or created for a new session.

### 9.2. Accepted, but effect not yet sent

Once accepted, work may sit in an outbox. Passing the confirmation deadline does not cancel an already committed decision in this lesson's model.

Nevertheless, the worker must check conditions specific to the execution step. Dependent reservations, authorizations, or quotes may carry different deadlines. Valid checkout confirmation does not permit a worker to ignore a precondition that expired for the next step.

If no longer eligible to execute, follow the state machine and corresponding recovery/compensation policy. Do not silently substitute a new price, another resource, or a different approval without business basis.

### 9.3. Lost response from provider

A worker can send a request and time out. The effect may have occurred. In that case, a passed session deadline is not evidence that the old command can be ignored and a new command created.

Use external operation/references and provider reconciliation per their contract. Keep an appropriate processing or reconciling state. Never write `NOT_ACCEPTED` for a previously accepted step merely to give the UI a simpler message.

Retrying external effects needs its own idempotency. Having the confirmation API return receipts properly does not automatically ensure workers never emit two requests for the same effect.

### 9.4. Late callbacks

If an operation was accepted and the provider confirms success after the deadline, evaluate the callback by source, reference, state, and workflow ordering. Do not reject a valid result merely because callback arrival fell after the confirmation deadline.

If local state is expired yet a callback asserts an effect occurred, that is a contradiction requiring verification. There may be a spurious event, mislinked reference, ordering bug, or unrecorded effect.

Never reopen an operation from an unverified callback payload. Also never discard verified evidence of an effect simply because it complicates history. Preserve the evidence and route it into an appropriate reconciliation/remediation workflow.

## 10. Preventing abuse through error semantics

### 10.1. Check permissions before disclosing details

An unauthorized caller can use expired, cancelled, or already-accepted responses to probe IDs, states, and activity times of others.

Apply a consistent access/unavailability error policy. Do not place deadlines, prices, actors, or receipts into responses before the caller is permitted to view them. Explaining an error must not widen object read permissions.

Status-lookup flows for timeout recovery must enforce the same tenant, subject, and delegation constraints. Being read-only does not mean an endpoint skips authorization.

### 10.2. Do not let callers extend deadlines via payload

None of these may override server decisions:

- Modifying `expires_at` to a later timestamp.
- Sending `force=true` or `ignore_expiry=true` outside an authorized contract.
- Changing the device clock or sending a “clicked before deadline” timestamp.
- Generating a new key or replaying an old token to evade terminal state.
- Altering target, price, or scope while keeping prior confirmation proof.

If a product supports deadline extension, it requires dedicated permissions, conditions, and audits. Updating deadline/generation must coordinate with confirm and expiry workers while handling old proof per policy.

This lesson's default model does not reopen a terminal expired session. Creating a new session is a new decision with re-established terms and bindings.

### 10.3. Do not turn expiry errors into an approval bypass

An operation requiring approval can expire at the confirmation step. Recreating the operation must not auto-set `approved=true` because it was “previously approved.”

Determine which content/revision the old approval bound to and whether it remains valid under policy. If a fresh approval is required, error recovery must route the user through that step instead of silently reusing old approval marks.

Similarly, new quotes must be computed from current sources and present changes needing confirmation. Never use an expired error as an excuse for the backend to honor a stale invalid price.

### 10.4. Error paths must also restrict side effects

Never let an unauthorized expired request trigger cancellation, release, or data modification of another operation. Cleanup and compensation actions must have verified command origin, scope, and conditions.

Repeated calls against expired sessions can generate load. Load controls must preserve invariants and necessary result lookups; never create a new session or new resources on every failed request.

## 11. Client-side recovery behavior

### 11.1. Choose actions from meaningful outcomes

| Determined outcome | Appropriate client behavior |
| --- | --- |
| Expired and confirmation step not accepted | End old session; allow creating a new session and reviewing terms |
| Command already accepted or succeeded | Display receipt/status; do not send a replacement confirmation |
| Processing or reconciling | Poll status/reconcile as instructed; do not auto-create new effects |
| Login expired | Re-authenticate and query permitted outcome; do not treat as business extension |
| Insufficient data to determine outcome | Keep reference and follow lookup/support flow; do not conclude it did not happen |

Recovery guidance can vary across products, but must never rely on vague wording like “try again later.”

### 11.2. Creating a new session requires a new choice when terms change

For an expired checkout session, the client can ask the backend to create a new session. The backend re-checks permissions, object, limits, price, and current conditions.

If terms changed, show them to the user and require confirmation per policy. Never auto-confirm on the user's behalf or copy the old payload to initiate a new transaction when they only chose “review.”

A new command gets a new identifier per contract. Retries of that new command must still maintain proper idempotency. Do not mint a new key on every network error and lose recognition of the same intent.

### 11.3. Countdowns are assistance only

The UI can disable buttons when the displayed timer hits zero to reduce confusion, yet the backend must still validate every request. Conversely, an enabled button does not guarantee the operation remains valid when evaluated.

When a response says expired, stop looping old confirmation retries. When a response says outcome unknown, do not switch the screen to “definitely failed” and prompt the user to try another transaction.

## 12. Case studies on time boundaries

### 12.1. Case A: decided before deadline, response lost

Session `checkout-op-731` has `expires_at=09:10:00`. The system uses coordinated decision-point evaluation as in Section 2.

| Time | Event | Correct outcome |
| --- | --- | --- |
| 09:09:59 | Confirm holds coordination and time condition passes | Prepare accepted decision inside transaction |
| 09:10:00 | Expiry worker wants to update the same operation | Must coordinate; does not overwrite from stale snapshot |
| 09:10:01 | Confirm transaction commits | Accepted and command result persisted; no promise to commit before deadline |
| After commit | Response lost on the way to client | Stored decision is not lost |
| 09:10:05 | Client retries same command and payload | Returns original result with current state; no fake expired |
| Afterward | Expiry worker reads accepted state | Does not transition to expired |

Committing after the deadline is valid only because the illustrative contract uses that decision-point rule. Do not carry this conclusion to products requiring commit before the deadline.

### 12.2. Case B: request arrived early, evaluated late

Another session, `checkout-op-732`, also has a 09:10:00 deadline with no prior acceptance decision.

```text
09:09:59: request enters infrastructure
09:10:02: acquires coordination, reads state, and checks deadline
Outcome: new confirmation not accepted; record expired per design
```

This flow creates no new confirmation outbox. If temporary reservations exist, cleanup follows its separate workflow. Only after receiving the outcome and making a proper choice may the client create a new session with current terms.

### 12.3. Case C: external system outcome unknown

An operation was accepted and a worker sent the external request. The provider did not respond within the timeout, and the confirmation deadline has now passed.

The proper outcome is processing/reconciling or an unknown representation per contract—not “expired so not executed.” Query the external operation reference and maintain anti-duplication before allowing further decisions.

All three cases can occur after 09:10 yet demand three distinct behaviors. Comparing current time to the deadline alone is never enough to pick a response.

## 13. Testing abuse scenarios and system failures

| Scenario | What to verify |
| --- | --- |
| Waiting, evaluation just before deadline | Accepted only if all other invariants and permissions also pass |
| Evaluation exactly at deadline | Outcome matches the defined validity interval |
| Evaluation after deadline | New command not accepted and no unauthorized confirmation outbox created |
| Request enters gateway before deadline, waits for lock until after | Uses actual decision point, not stale arrival timestamp for convenience |
| Client alters clock, expires_at, or force flag | Server neither extends nor bypasses checks |
| Node uses stale time or unstable time source | No privilege granted from untrusted source; undetermined handled per policy |
| Expiry worker and confirm run concurrently | Cannot both win in conflicting states |
| Job reads snapshot before confirm commits | Does not overwrite accepted with expired from stale snapshot |
| Slow expiry job | Confirm still checks time itself; does not accept because job has not updated state |
| Same command accepted, retried after deadline | Returns original result; neither re-applies nor denies prior decision |
| Same key, changed payload | Old result not used for new intent; changing key to evade not advised |
| New key for already-accepted operation | Single-use constraint still prevents a second effect |
| Retry same command that received expired | Consistent terminal outcome; does not recreate session or resources |
| Idempotency record evicted | Once-only invariant still protected per contract; do not infer never happened |
| Transaction writing expired fails | Terminal state not reported as saved if transaction rolled back |
| Accepted transaction rolls back | Does not return accepted receipt or dispatch work as committed |
| Commit succeeds, client times out | Query by command; do not auto-create replacement command |
| Provider times out after sending | Do not assign expired/not accepted in place of unknown outcome |
| Success callback arrives after deadline | Verify source and state; do not discard valid result merely for arriving late |
| Callback contradicts local expired | Preserve evidence and reconcile; do not auto-reopen or ignore contradiction |
| Cleanup for old session runs after new session created | Does not release resources belonging to another operation/generation |
| Quote or approval content changed | New session does not keep old price/approval rights against policy |
| Wrong-tenant or wrong-subject caller | State, deadline, price, or receipt not leaked |
| Insufficient historical data found | Do not fabricate NOT_ACCEPTED or unfounded new-effect guidance |
| Serializer error or exception in error path | No sensitive tokens, raw payloads, or stack traces leaked |

Use controllable time sources in tests and synchronization points for contention. Test boundaries at the actual resolution the system supports; never rely on wall-clock sleeps to hit an exact instant.

Each case must inspect final data, revision/state, command result, audit/outbox, and mocked external effects if applicable. Comparing only error codes or message text cannot prove absence of duplicate charges, improper approvals, or wrong cleanups.

## 14. Observability and evidence for expired responses

An investigation record may require operation reference, command/attempt reference, verified actor, before/after state, deadline, decision time, and policy version. Distinguish request arrival time, decision time, and response persistence/serving time.

Log only data needed for that goal under product authorization and retention rules. Never log raw token values or full private payloads merely to prove a session expired.

Metrics can count rejected attempts with reason `operation_expired` over a finite set of operations/reasons. Error response counts do not equal the number of unique operations that transitioned to expired. A retrying caller can produce many attempts for a single terminal decision.

Never place operation IDs, user IDs, tokens, or free-form exception messages into metric labels. Keep detailed references in controlled logs/audits for reconciliation.

Signals warranting investigation include rising expiry rates due to latency, repeated attempts with stale tokens, confirm/expiry races, and states contradicting provider outcomes. Do not treat every expiration as an attack, nor weaken expiration policies merely to make charts look cleaner.

If telemetry emission fails, never re-execute the command or change the determined outcome. Mandatory durable audits, if any, must follow the workflow's own transaction contract.

## 15. Self-check questions

**Is a passed deadline enough to return NOT_ACCEPTED?**

No. You must inspect stored state and outcomes. The operation may already have been accepted earlier or have an undetermined external outcome.

**If the client clicked before the deadline, must the backend always accept?**

Not by default. The system must use its documented decision point and authoritative time source. Client timestamps do not replace server intake proof or decisions.

**Does retrying a committed command after the deadline require a new session?**

Not merely because time passed. First return/query the old command's outcome under authorization and idempotency to avoid duplicate execution.

**Does DO_NOT_RETRY mean the user can never redo the business action?**

No. Scope must be explicit. Not resending confirmation on the same expired session differs from creating a new session with full checks and selections.

**Why should the error response not promise all resources were cleaned up?**

Because confirmation non-acceptance and reservation cleanup are two separate outcomes. Assert only what the system has determined within its exact scope.

**Does re-logging in or changing the key make an operation valid again?**

No. Authentication, idempotency, and business expiration are separate controls. Each control must preserve its own invariants and be enforced together on the backend.

**Can a provider timeout after dispatch be treated as expired?**

Not if it is unknown whether the effect already occurred. An appropriate status and reconciliation workflow are required before allowing any replacement.

**When does an expired operation response help protect business logic?**

When it is decided from authoritative state and time, never denies committed history, discloses no unauthorized objects, and guides the caller toward recovery that preserves invariants, approvals, and anti-duplication.
