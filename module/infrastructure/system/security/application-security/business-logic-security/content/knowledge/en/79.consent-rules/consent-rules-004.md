# Consent withdrawal: withdrawing consent in business workflows

## 1. Objectives and scope

In the **Consent Rules** chapter, consent withdrawal is the act of an authorized subject revoking previously granted consent for a specific processing scope. The system must turn that decision into an effective change at the points where data is actually used.

Hiding a "subscribe to newsletter" button or updating a `consent=false` column is not enough. Old jobs may remain in queues, caches may still return an allowed state, or a late-arriving event may overwrite the newer decision.

This lesson focuses on business logic security:

- Who may withdraw consent, for whom, and in what scope?
- When does the decision take effect?
- How are pending, in-flight, and externally dispatched jobs handled?
- Do retries, replays, and re-grants resurrect old state?
- How do you prove that relevant systems have applied the change?

Purposes, durations, and actions in this lesson are illustrative technical models. Actual applicable policies must be established by the organization; this lesson does not set legal deadlines or requirements for any specific jurisdiction.

After this lesson, you will be able to design state machines, transactions, outboxes, authorization checkpoints, and test suites for a traceable consent withdrawal workflow.

## 2. Distinguishing consent from related concepts

### 2.1. Consent is not access control

An employee having permission to use a notification-sending tool does not mean every recipient has consented to every notification type.

Conversely, a subject agreeing to receive certain content does not mean employees may read all of their data.

An operation may simultaneously require:

```text
correct tenant
AND actor has permission to perform the operation
AND data is used for the right purpose
AND required consent is currently valid for the exact scope
AND state and retention conditions are satisfied
```

Withdrawing consent changes one condition in this set. It does not replace object-level authorization checks.

### 2.2. Withdrawing consent does not automatically mean deleting all data

Distinguish:

| Operation | Technical meaning |
|---|---|
| Consent withdrawal | No longer permitting activities based on the withdrawn grant within the specified scope |
| Data deletion | Processing data records per deletion workflows and policies |
| Processing restriction | Blocking certain purposes or processing paths |
| Account closure | Changing account lifecycle |
| Revoking employee permissions | Changing an actor's permission to perform operations |
| Job cancellation | Stopping a specific processing intent |

Withdrawing consent may trigger other workflows, but should not collapse everything into an unscoped deletion operation.

Minimal withdrawal history, suppression markers, and business data with independent policies must be designed separately. Do not use "keeping audit" as an excuse to retain entire payloads that are no longer needed.

### 2.3. Do not switch purposes to keep an activity running

If a marketing flow no longer satisfies consent requirements, the system must not relabel it as a "transactional notification" to keep sending.

A flow with an independent policy must have its own established purpose, content, conditions, and authority. It is not an arbitrary fallback branch when consent is withdrawn.

## 3. Defining withdrawal scope

### 3.1. A global flag usually lacks semantics

A person may consent to one purpose but not another, or only consent through one channel.

An illustrative scope key:

```text
ConsentScope =
  tenant
  + subject
  + purpose
  + channel
```

Depending on the business domain, data categories, recipient groups, or context may also be needed. Not every system needs the same number of dimensions, but semantics must be clear and stable.

Example:

```text
tenant: Store A
subject: Customer U
purpose: product_recommendation
channel: email
```

Withdrawing this grant does not automatically withdraw all SMS grants or grants for another purpose. If the UI offers "withdraw all", the server must define the exact set of scopes that choice covers.

### 3.2. Scope must come from trusted data

- Tenant and actor come from verified authentication context.
- Subject must be the caller or a target the caller is authorized to represent.
- Purpose and channel must belong to a server-understood catalog.
- Delegation relationships must be checked against the system's authorization model.
- Referenced grants must belong to the right subject and tenant.

Do not trust a `subjectId` field in the request body as proof that the caller has authority to modify that subject's consent.

A support agent permitted to view status does not necessarily have permission to withdraw or re-grant consent on a customer's behalf.

### 3.3. Changing purpose catalogs requires a migration plan

If two purposes merge or one purpose splits, old grants must not be assumed to consent to the entire new scope.

Mapping policies, versions, and transition conditions are needed. A new display name is not evidence that the consent scope remains equivalent.

## 4. Grant, generation, and revision model

### 4.1. A grant is a specific consent instance

It can be modeled as:

```text
grant_id
scope
purpose_definition_version
granted_at
expires_at, if policy specifies
status
withdrawn_at
revision
evidence_reference
```

Where:

- `grant_id` identifies a specific consent grant instance.
- `revision` orders changes within the same authoritative state stream.
- `evidence_reference` points to required evidence, not necessarily a full copy of the entire interaction.
- Current state must not be inferred merely from a historical grant event having existed.

### 4.2. Re-granting consent creates a new generation

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> NO_ACTIVE_GRANT
    NO_ACTIVE_GRANT --> ACTIVE: Issue valid grant G1
    ACTIVE --> WITHDRAWN: Withdraw current grant
    ACTIVE --> EXPIRED: Expire per policy
    WITHDRAWN --> ACTIVE: Issue grant G2 via new interaction
    EXPIRED --> ACTIVE: Issue valid new grant
```

The arrow from `WITHDRAWN` to `ACTIVE` does not mean altering G1's history to pretend it was never withdrawn. The old grant remains withdrawn; current state points to the new grant.

As a result, jobs bound to G1 do not automatically become eligible to run again under G2.

### 4.3. Revision and grant ID solve two different problems

- Revision helps ignore stale events or detect concurrency conflicts.
- Grant ID distinguishes two different consent grants for the same scope.

Comparing `consent=true` alone is insufficient. A job from an old grant could see the true flag of a new grant and continue against original intent.

Revisions only have meaning within their defined ordering scope. Do not compare Subject A's revision number against Subject B's as if it were a global clock.

## 5. Semantics of withdrawal commands and retries

### 5.1. Choose clearly what the command targets

There are two different contracts:

1. Withdraw a specific grant the user saw.
2. Withdraw whichever grant is currently active across a set of scopes at commit time.

Both can be designed, but must not be mixed without informing the caller.

Throughout this example, the command targets a **specific grant**:

```text
scope
target_grant_id
idempotency_key
```

If that grant is still active, the command withdraws it. If it is already withdrawn, the command can return an already-applied outcome without creating new effects.

If a newer grant G2 already exists, a stale command targeting G1 must not silently withdraw G2 or report "no consent remaining" while G2 is active. The API must respond appropriately and provide current state per authorization.

For a "withdraw all current scopes" contract, handle the set of scopes and commit point under that exact semantics. Do not infer it from an old request that only named G1.

### 5.2. Idempotency is not replaying historical state

Keys can be bound by:

```text
tenant + authorized_actor + operation + idempotency_key
```

and store a fingerprint containing subject, scope, target grant, and essential command payload.

- Same key and same content: do not repeat effects.
- Same key but different content: conflict error.
- Retry does not overwrite `withdrawn_at` with a new timestamp.
- Retry does not emit extra dispatch commands or create new grants.
- Returning historical results must be distinguished from current consent state.

For example, a previously successful command granting G1 must not become a way to reactivate G1 when replayed after withdrawal. An outcome of "granted back then" does not mean "currently permitted to use".

### 5.3. Stale commands and races with re-granting

A delayed withdrawal command and a re-grant interaction may arrive at the system together.

Authoritative ordering and target-grant checks are required. Do not rely on client timestamps to decide which interaction is newer.

If a conflict occurs, the response must accurately reflect the outcome. Do not report full withdrawal when the command only applied to an old grant.

Re-granting consent must originate from a new action meeting the grant flow's policy. A sync message, retry, or normal profile update must not create new consent automatically.

## 6. Effective time and propagation limits

### 6.1. Separate three milestones

| Milestone | Meaning |
|---|---|
| `received_at` | Service received the command |
| `effective_at` | Withdrawn state committed at the authoritative source |
| `propagation_completed_at` | Components in scope confirmed application per criteria |

Receiving a request does not mean committed. Committing at the source does not mean every queue, cache, or partner has finished processing.

Responses must distinguish "applied at source, syncing the rest" from "all scope components completed".

If the system only accepted an unexecuted task, it should not describe consent as effectively withdrawn yet.

### 6.2. Action cutoff points must be defined

Suppose an email-sending system:

```text
T0: job is created while G1 is active
T1: withdrawal of G1 commits
T2: worker prepares to send
```

A job created before T1 does not automatically retain permission to send at T2. The worker must re-check and reject if it has not crossed the established cutoff point.

However, if an effect already crossed the point of no return before T1, it cannot be promised to vanish after withdrawal. For example, data already accepted by a recipient cannot be taken back with a database update.

### 6.3. Reading state then sending is not atomic

Racy pattern:

```text
worker reads G1 active
withdrawal commits
worker sends externally based on stale read
```

Define the ordering between withdrawal and authorizing an effect to start.

One design serializes claiming dispatch authority and withdrawal at the authoritative source:

- Withdrawal commits before claim: claim is rejected.
- Valid claim commits before withdrawal: task is classified as in-flight per contract, with cancellation capability defined separately.

Claims must be close to dispatch time, narrow in scope, and have an appropriate expiration. Do not pre-reserve send permission for an entire multi-day campaign and treat everything as in-flight.

Even this mechanism does not extend a database transaction across the network and partner systems. It establishes ordering and responsibility boundaries; stopping effects outside the system requires corresponding protocols.

### 6.4. Do not hide lag behind overly broad promises

If the system allows stale caches for a period or syncs with partners in batches, the corresponding guarantee boundaries must be documented.

An asynchronous withdrawal event helps propagate changes, but does not by itself guarantee all effects after `effective_at` are blocked.

For actions requiring a current decision, enforce a gate at the point of execution or an authorization mechanism with appropriate consistency guarantees.

## 7. Transaction at the authoritative source

### 7.1. Preconditions before updating

Before the transaction, the server must:

- Authenticate or verify the withdrawal flow's capability.
- Verify the actor is authorized to affect the subject and scope.
- Validate format, size, and target grant.
- Protect the request from forgery matching the authentication mechanism.
- Normalize the fingerprint per contract.

Withdrawing consent needs an accessible execution path; it should not become an admin-only requirement or an unnecessary chain of steps. Subject verification must still prevent others from arbitrarily changing a victim's choices.

### 7.2. Pseudocode

Assume consent state, idempotency binding, audit, and outbox reside in a single appropriate transactional store:

```text
authenticate_or_verify_withdrawal_capability()
authorize_subject_and_scope()

BEGIN TRANSACTION

  acquire_or_insert_idempotency_binding()

  if binding already exists:
      require_same_fingerprint()
      return_historical_command_result_with_current_state_semantics()
      COMMIT

  lock_current_scope_state()

  require_target_grant_matches_command_contract()

  if target grant is already withdrawn:
      store_idempotent_command_result()
      COMMIT
      return already_applied

  require_valid_transition_to_WITHDRAWN()

  update grant:
      status = WITHDRAWN
      withdrawn_at = authoritative_time
      revision = revision + 1

  append_minimal_audit_record()
  append_withdrawal_event_to_outbox()
  store_command_result()

COMMIT

return effective_result
```

In an actual implementation, return branches must be structured according to the framework's transaction handling. The core point is having no gap state where "withdrawn but missing trace to publish the event" occurs due to separate writes.

If data spans multiple systems, separate coordination and reconciliation protocols are required; do not assume this pseudocode creates a cross-service transaction.

### 7.3. Outbox and consumers

The outbox ties a durable change to the intent to emit an event. Messages can still be delivered multiple times.

An event can include:

```text
event_id
scope_reference
grant_id
revision
new_status
effective_at
policy_version
correlation_reference
```

Do not include the entire personal profile in the event if consumers only need to know which scope and grant lost validity.

Consumers must deduplicate, process in order within the same scope, and resync when encountering version gaps. Do not overwrite a newer state with an older event just because that event just arrived.

## 8. Handling pending, in-flight, and indeterminate jobs

### 8.1. Work must bind to a specific grant

A job can store:

```text
job_id
subject_and_tenant_reference
purpose
channel
grant_id
consent_revision_at_creation
job_state
dispatch_attempt_reference
```

The revision at creation helps trace lineage, not act as a perpetual license to run.

When processing, the worker must confirm the work still matches the scope, grant, and current state. Do not treat an `eligible=true` flag in an old payload as final proof.

### 8.2. Handling by state

| Job state | Required response to define |
|---|---|
| `QUEUED` | Cancel or mark ineligible; final gate must still block |
| `PREPARING` | Stop at checkpoint, do not emit unauthorized results |
| `DISPATCH_AUTHORIZED` | Handle per cutoff contract and actual cancellation capability |
| `PROVIDER_ACCEPTED` | Request cancellation if protocol supports it; do not claim retracted |
| `DELIVERED` | Do not rewrite history to unsent; block subsequent activities in scope |
| `DELIVERY_UNKNOWN` | Reconcile outcome; do not auto-resend just due to timeout |
| `FAILED_RETRYABLE` | Re-check consent before retrying; do not default to old permission |

Marking every job `CANCELLED` as soon as a withdrawal event arrives can produce inaccurate reporting. Some jobs have already been handed off externally or have indeterminate outcomes.

Consent state and execution state must be linked, not substituted for each other.

### 8.3. Retries to partners and idempotency

If a send command times out, the system may not know whether the partner received it.

Requirements:

- Keep a stable identifier for the send operation.
- Use the partner's deduplication mechanism if available and per contract.
- Reconcile status instead of arbitrarily issuing a new command.
- Check for withdrawal before performing a retry that could still cause an effect.
- Do not use idempotency as a reason to skip the consent gate.

A retry merely to read the status of an already-sent operation differs from a retry that might send content a second time.

### 8.4. Do not revive jobs when a new grant appears

Suppose:

```text
G1 active -> job J1 created
G1 withdrawn -> J1 canceled
G2 active -> user re-grants consent
```

J1 does not automatically return to the queue just because current consent is active.

If the system wants to create work under G2, it needs a newly qualified decision per policy, bound to the new grant and scope. Stale content, send timing, and expired data must also be re-evaluated.

## 9. Grant-checking gate in Java

The following example expresses an evaluation step before requesting dispatch authority. It does not call partners directly and does not create an atomic guarantee between the database and the network.

```java
import java.time.Instant;
import java.util.Objects;

public final class ConsentGate {
    public enum Status {
        ACTIVE,
        WITHDRAWN,
        EXPIRED
    }

    public record Scope(
            String tenantId,
            String subjectId,
            String purpose,
            String channel) {

        public Scope {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(channel);
        }
    }

    public record Snapshot(
            Scope scope,
            String grantId,
            long revision,
            Status status,
            Instant expiresAt) {

        public Snapshot {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(grantId);
            Objects.requireNonNull(status);

            if (grantId.isBlank() || revision < 0) {
                throw new IllegalArgumentException("Invalid consent snapshot");
            }
        }
    }

    public record WorkBinding(Scope scope, String grantId) {
        public WorkBinding {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(grantId);
        }
    }

    public record Decision(
            boolean eligible,
            String reason,
            long observedRevision) {
    }

    public static Decision evaluate(
            Snapshot current,
            WorkBinding work,
            Instant serverNow) {

        Objects.requireNonNull(work);
        Objects.requireNonNull(serverNow);

        if (current == null) {
            return new Decision(false, "NO_CURRENT_GRANT", -1);
        }

        if (!current.scope().equals(work.scope())) {
            return new Decision(false, "SCOPE_MISMATCH", current.revision());
        }

        if (!current.grantId().equals(work.grantId())) {
            return new Decision(false, "OLD_GRANT", current.revision());
        }

        if (current.status() != Status.ACTIVE) {
            return new Decision(false, "GRANT_NOT_ACTIVE", current.revision());
        }

        // expiresAt == null is only valid when policy permits non-expiring grants.
        if (current.expiresAt() != null
                && !serverNow.isBefore(current.expiresAt())) {
            return new Decision(false, "GRANT_EXPIRED", current.revision());
        }

        return new Decision(true, "ELIGIBLE_FOR_DISPATCH_CHECK", current.revision());
    }
}
```

Important integration conditions:

- Snapshots must come from a source sufficiently trusted for the action's assurance level.
- Scopes must be normalized and validated at the data-construction layer; the record does not verify authorization itself.
- `expiresAt=null` must reflect policy permission, not missing data silently passed through.
- `eligible=true` is not an immediate send command or a conclusion that all other conditions passed.
- Dispatch claims must re-check revision, grant, and state within the chosen serialization mechanism.
- If the revision changes between evaluation and claim, re-evaluate or reject per contract.
- Workers must not send using gate results from hours earlier.
- Object-level authorization, retention, and content conditions must still be checked separately.

This example uses Java 17 record syntax. A unit test for this method does not prove that the race between withdrawal and dispatch has been resolved.

## 10. Caches, projections, and out-of-order events

### 10.1. Stale caches can continue permitting activities

After withdrawal commits, a stale positive cache may still claim G1 is active.

Explicitly define:

- Which actions may use a cache and at what maximum staleness.
- Which actions must use a current decision at the source.
- How invalidation or versions are propagated.
- How to handle indeterminate freshness.
- Behavior when the consent service is unavailable.

For actions requiring current consent, never silently degrade from a check error to "use last active state indefinitely".

A stale negative cache can delay using a new grant, impacting availability. That is a different problem from a stale positive cache continuing to permit a withdrawn activity. Both need monitoring and explicit contracts.

### 10.2. Projections must prevent regression

Example within the same scope:

```text
revision 10: G1 active
revision 11: G1 withdrawn
revision 12: G2 active
```

A consumer already at revision 12 must not apply a revision 10 event to restore G1.

However, not overwriting the current projection does not mean ignoring all orchestration effects of an old event. A G1 withdrawal event might still need to cancel jobs bound to G1 if that cleanup step has not yet run.

Separate:

- Updating current consent state by revision.
- Processing grant-specific tasks with separate idempotency mechanisms.

Final gates bound to a grant help stop J1 from using G2, but do not replace backlog cleanup and reconciliation.

### 10.3. Event gaps and recovery

If a consumer sees revisions jump from 10 to 13, it must not assume all intermediate steps completed.

It may need to reload current state and the list of pending tasks per protocol. A current active snapshot alone is also insufficient to know which old-grant jobs need cancellation if the system lost orchestration history.

Backups, list imports, or profile syncs must not be treated as sources that automatically re-grant consent. Current decisions and generations must be protected during recovery.

## 11. Coordinating with receiving systems and transferred data

### 11.1. Scoping propagation

A workflow may involve:

- The authoritative consent service.
- Schedulers and queues.
- Content-preparation workers.
- Decision-serving caches or projections.
- Communication providers.
- Analytics stores or other systems serving the same purpose.

Know which components can stop new work, cancel pending work, handle already-received data, or merely confirm status.

Do not send the same "delete everything" command to every component when the actual semantics is simply ceasing to use a grant for one purpose.

### 11.2. Confirmations must reflect what actually happened

You can track:

```text
withdrawal_operation_id
scope_reference
grant_id
effective_revision
required_components
component_status
last_attempt_at
verified_at
unresolved_effects
```

Component statuses can be pending, applied, failed, needs reconciliation, or unable to cancel completed effects.

A queue acknowledging receipt of a message does not mean the executor blocked sending. A partner returning success for a request must also be interpreted accurately per contract, not over-generalized.

### 11.3. Suppression markers and minimal data

A system may need to keep a minimal marker to prevent old list imports from restarting an activity.

This marker needs a clear purpose, expiration, access control, and scope. It is not a reason to keep full user profiles forever.

If using pseudonymous codes or HMACs to reduce raw data, assess linkability and protect keys. Do not assume anti-resend metadata is anonymous by default.

### 11.4. Do not promise retraction of the unretractable

Content that already reached recipients or was processed externally does not vanish when a consent flag changes state.

The system must block subsequent activities within scope, execute follow-up workflows per policy, and record what remains unresolved. Do not alter audits to create the illusion the activity never happened.

## 12. Protecting the withdrawal endpoint

### 12.1. Object-level authorization and delegation

Scenarios to verify:

- Users withdrawing for themselves.
- Delegates withdrawing within authorized scope.
- Employees acting under an authorized workflow.
- Subjects using sessionless flows via verified capabilities.

Tenant admin rights do not automatically prove authority to create consent on behalf of every subject. Withdrawal permissions and grant permissions may differ.

All changes must be attributed to the actual actor, subject, and corresponding authority mechanism.

### 12.2. Fast-withdrawal capability or token

An unauthenticated withdrawal flow can use a server-verified token restricted to subject, purpose, channel, and action.

That token must not:

- Be usable to re-grant consent.
- Become a login token.
- Permit reading the full profile.
- Expand scope via caller-modified request bodies.
- Affect tenants or grants outside the contract.

Control replay via idempotent semantics, expiration, and a replacement flow when the token is no longer usable.

Because the token carries state-changing authority, prevent exposure through logs, analytics, or inappropriate URL-collection paths.

If the flow includes previews or confirmation steps, ensure software auto-opening links does not accidentally execute changes outside design. Interaction methods must match the chosen channel's contract.

### 12.3. Anti-forgery and resource abuse

With session cookies, protect state-changing requests under the application's anti-forgery model.

Rate limits can protect endpoints from spam, but must not become a lock preventing users from withdrawing consent indefinitely. Provide appropriate responses and retry paths, especially when multiple users share a source.

Error messages and status lookups should not leak the consent state of a subject the caller is unauthorized to view.

## 13. Auditing, receipts, and retention

### 13.1. Record enough to explain

A minimal audit record can include:

```text
command_reference
actor_reference
subject_and_scope_reference
target_grant_id
previous_status
new_status
effective_revision
effective_at
authority_method
policy_version
propagation_reference
```

There is no need to copy full processed content, personal profiles, or withdrawal tokens into audits.

Retention periods for audits, idempotency bindings, and suppression markers must be designed for their respective purposes. Deleting them too soon can break anti-replay; keeping all payloads indefinitely is also not a solution.

### 13.2. Receipts must have clear semantics

A user-facing result can distinguish:

- Command received but not yet applied.
- Grant effectively withdrawn at source.
- Components still processing.
- Effects already past the cancellation point.
- A different newer grant is currently active, if the caller is authorized to know.

Do not use a single checkmark to represent all levels of completion.

Current state information must come from current state. An old command's receipt must not be read as a guarantee that no newer grant will ever follow.

### 13.3. Changing purposes or data after withdrawal

Deletion, data minimization, retention, or usage-restriction workflows must be linked to the right scope and maintain separate states.

Do not arbitrarily cancel a completed financial transaction just because marketing consent was withdrawn. If a task type has its own consent conditions, define that relationship within the business logic itself.

Cross-workflow linkage must rely on explicit policy, not assumptions that everything shares the same single "consent".

## 14. Failure policies, reconciliation, and observability

### 14.1. Policies when dependencies fail

| Incident | Behavior to establish |
|---|---|
| Consent source fails to commit | Do not report effectively applied |
| Unable to check consent at mandatory gate | Defer or deny consent-requiring activity per policy |
| Outbox has not published event | Keep intent durable, retry, and monitor lag |
| One consumer fails to apply | Do not report propagation complete; reconcile |
| Partner times out after send command | Classify outcome as unknown; do not blindly resend |
| Cache cannot determine freshness | Do not default to active indefinitely |
| Audit or projection drift | Reconcile from authoritative source and operation history |
| Restore from old backup | Apply current decisions and generations before opening processing |

For flows independent of the withdrawn consent, the system continues applying those flows' independent policies. Do not use consent errors as a reason to bypass authorization or arbitrarily switch purposes.

### 14.2. What must reconciliation detect?

- Withdrawn grant that still has dispatchable jobs.
- Job bound to an old grant re-activated under a new grant.
- Consumer reporting applied while projection or gate remains falsely active.
- Withdrawal command missing required event.
- Published event lacking processing confirmation.
- Send operation with unknown outcome after withdrawal.
- Imports or restores causing stale active state to reappear.

Reconciliation must not create grants to "fix" mismatched state. When evidence is missing, do not infer consent.

### 14.3. Operational metrics

| Group | Suggested metrics |
|---|---|
| Ingestion | Successful commands, conflicts, retries, and authorization errors |
| Effectiveness | Latency from receipt to commit at source |
| Propagation | Unconfirmed components, task age, and repeated failures |
| Execution | Dispatches blocked due to withdrawn, expired, or old grant |
| Races | Tasks claimed before withdrawal, tasks rejected after boundary |
| External effects | Accepted, canceled, unknown outcome, unretractable |
| Anti-replay | Blocked stale events, stale grants, imports, and restores |
| Availability | Users unable to complete withdrawal, retry flows, and prolonged errors |

"Processed many withdrawal events" does not prove correctness. Verify actual post-boundary operations and separately classify tasks already in-flight per contract.

### 14.4. Versioning and rollback

Version scopes, policies, event protocols, and gate logic.

Software rollbacks must not restore withdrawn consent from an old snapshot. User-selected state must be preserved across deployments.

If running new logic in shadow mode, record only hypothetical decisions; do not create a second real grant, withdrawal, or send command.

## 15. Test scenario suite

| Scenario | Outcome to confirm |
|---|---|
| Withdraw exact active grant | Valid state transition, effective revision, and outbox |
| Retry same key, same content | No repeated effects or altered withdrawal timestamp |
| Same key, different scope or grant | Conflict, no accidental impact on wrong target |
| Two concurrent withdrawals | Consistent outcome, no duplicate effects outside contract |
| Withdraw another tenant's grant | Rejected by object authorization |
| Actor lacks delegation authority | Does not change another subject's consent |
| Job still pending when withdrawal commits | Not dispatched based on creation-time snapshot |
| Gate reads active then withdrawal happens | Final claim resolves by revision and cutoff point |
| Claim commits before withdrawal | Task classified accurately as in-flight; cancellation capability verified |
| Partner receives successfully but response drops | Does not auto-resend creating a new effect |
| G1 withdrawn then G2 active | G1 job is not automatically permitted to run |
| Stale withdrawal targeting G1 arrives after G2 | Executes per contract, does not misreport G2's state |
| Old active event arrives after withdrawal | Does not regress projection |
| G1 withdrawal event arrives after G2 grant event | Does not demote G2; still handles G1 cleanup if needed |
| Consumer misses a revision | Resync mechanism exists; does not guess state |
| Cache still holds stale active | Gate has consistency level matching the action |
| Consent service fails | Does not send using stale active indefinitely in current-consent flows |
| Withdrawal token scope tampered | Does not expand modification rights |
| Withdrawal token used to re-grant | Rejected |
| List import or stale restore | Does not re-grant consent from historical data |
| Replay old grant command after withdrawal | Does not reactivate withdrawn grant |
| Withdraw email for one purpose | Does not affect unrelated scopes outside established choice |
| Choose withdraw all | Scope and completion level match contract |
| One propagation component fails | Does not report full completion; retries and reconciles |
| Application rollback | Does not restore stale active state |
| Old receipt read after re-grant | Separates operation history from current state |
| Marketing content relabeled as transactional | Server prevents self-selecting labels to evade gate |

Tests must include real transactions, queues, workers, and partner protocols at an appropriate level. Mocking a function to always return `eligible=true` or checking only a boolean column cannot verify the workflow.

A useful scenario is: grant G1, create job, delay worker, withdraw G1, replay old active event, grant G2, then let job G1 run. The right result must keep G2 while still blocking the old work based on G1.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Updating only a boolean | Fails to distinguish scope, grant, and history | Grant, scope, and revision model |
| Checking only at job creation | Old work continues after withdrawal | Gate at point of execution |
| Reading active then sending without defining the race | Unclear whether withdrawal or dispatch wins | Cutoff point and authoritative claim mechanism |
| Treating database transaction as spanning partners | Promises non-existent stop capability | Clear sending, reconciliation, and in-flight status protocols |
| New grant revives old queue | Generates activity not covered by new decision | Bind jobs to specific grants |
| Ignoring all old events without checking grant tasks | May miss canceling G1 jobs | Separate current projection from grant-idempotent tasks |
| Receiving message equals completion | Misreports propagation | Confirm execution outcomes per component |
| Falling back to last active indefinitely on check failure | Continues withdrawn activities | Failure policy and staleness bounds |
| Withdrawing consent immediately deletes all records | Can break invariants and lose anti-replay traces | Separate workflows, scopes, and retentions |
| Self-changing purpose when blocked | Evades subject's decision | Server-controlled catalog and conditions |
| Profile import treated as new consent | Old data restores consent | Grant flow with new evidence |
| Rolling back user state as well | Consent restored against intent | Preserve authoritative state across deployments |

## 17. Applied exercise

You operate a multi-tenant system sending product recommendations via email and SMS. Jobs are queued, a partner handles communication delivery, and users can change choices across multiple devices.

Design the workflow by answering:

1. Which dimensions does the scope have, and what does a "withdraw all" option cover?
2. Based on what evidence may an actor withdraw for a subject?
3. How are grant IDs and revisions issued, stored, and used?
4. Do commands target a specific grant or current state at commit?
5. When is it reported as effective, and when is propagation reported complete?
6. Where does the cutoff sit between pending jobs and in-flight effects?
7. If claimed before withdrawal but partner receives after withdrawal, how does the system describe and handle it?
8. How can a partner timeout be retried without duplicating effects?
9. Does granting G2 after withdrawing G1 re-run G1 jobs?
10. How do consumers receiving out-of-order events both preserve newer state and clean up old jobs?
11. For what purposes are audits, anti-reimport markers, and related data retained?
12. Which tests prove rollbacks, restores, and retries do not recreate consent?

A complete design must bind the subject's decision to the exact scope, exact grant, and exact execution time. Consent withdrawal only has operational meaning when processing paths actually stop relying on the withdrawn grant, while truthfully reflecting effects that already crossed the point of cancellation.
