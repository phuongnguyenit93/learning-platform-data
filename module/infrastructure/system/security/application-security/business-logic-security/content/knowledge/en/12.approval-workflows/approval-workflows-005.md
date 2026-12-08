# Approval expiration — Approval expiration and execution validity

## 1. Approval is conditional and time-bounded authority

A payment order approved at 09:00 is not necessarily still permitted to execute the next day. Prices may have changed, payee details may have been edited, the approver's authority may have been revoked, or the validity window granted by that very decision may have expired.

In business logic security, an approval must be treated as authorization evidence for **a specific action, on exact data, within the exact scope and time window permitted by policy**. An `APPROVED` label is not an indefinite execution permit.

If expiration design is loose, an attacker can:

- Hold onto an approval token and use it after the decision has expired.
- Exploit scheduler delays to execute records still bearing an `APPROVED` label.
- Submit a request right before the deadline while letting a worker execute far later, exceeding the true validity contract.
- Replay a prior round's decision after the record is resubmitted for approval.
- Change the amount or payee and reuse an unexpired approval.
- Extend validity by editing `expiresAt` instead of obtaining a fresh authoritative decision.

This lesson explains how to model approval deadlines, check time at the authorization gate, handle multiple approvers, and test races around expiration boundaries. The running example is a payment order approval workflow.

## 2. Distinguishing time limits that are often conflated

| Deadline type | Question to answer | Example |
|---|---|---|
| Decision deadline | Until when may reviewers still accept this request? | Request submitted at 09:00 must be decided within 48 hours |
| Decision validity period | Until when does an accepted decision continue granting authority? | Once approved, execution may be claimed within 2 hours |
| Underlying data or condition expiration | Are the related quote, limit, or delegation still valid? | Quote expires at 15:00 |
| Execution claim or dispatch deadline | By when must an authorized command begin which execution stage? | Dispatch permit valid for 30 seconds under a separate contract |
| Processing or reconciliation timeout | When does an in-flight job need alerting or recovery? | Command processing over 10 minutes requires status lookup |
| Data retention period | How long are approval, audit, or idempotency records kept? | Historical records retained per system policy |

Never use one `expiredAt` field to represent all of the meanings above. A decision made on time may still expire before execution. Conversely, exceeding an operational processing timeout does not prove the decision was invalid when the command was accepted.

Example:

```text
09:00  Submit approval request.
12:00  Decision deadline.
11:50  Authorized person approves.
13:50  Decision expires if TTL is 2 hours.
13:00  Related quote expires.
```

If policy requires the quote to remain valid at command-acceptance time, execution authority in this example does not extend to 13:50. It is bounded by 13:00.

A specific policy may define:

```text
approval.not_after = min(
    approval.granted_at + approval_ttl,
    quotation.not_after,
    business_request.execution_deadline,
    other limits required by policy
)
```

Include a condition in the formula only when the business contract actually requires it. For instance, whether a delegation must be valid at approval time or also at execution time is a policy decision that must be stated explicitly.

## 3. Approval evidence model

A decision record may contain:

| Field | Role |
|---|---|
| `approval_id` | Immutable identifier of the decision |
| `tenant_id`, `request_id` | Scope of the approved object |
| `approval_round` | Review round to which the decision belongs |
| `content_version`, `content_digest` | Version and fingerprint of the approved data |
| `approver_subject_id` | Subject accountable for the decision |
| `decision` | Accept or reject per system model |
| `granted_at` | Server timestamp when the decision took effect per contract |
| `not_before`, `not_after` | Time window during which an acceptance decision may be used |
| `policy_revision` | Policy used to evaluate the decision |
| `lifecycle_state` | Such as `ACTIVE`, `REVOKED`, `SUPERSEDED`, `EXPIRED` |
| Evidence references | Step-up authentication, delegation, or signatures if business requires |

In this model, `ACTIVE` only indicates the decision has not been revoked or superseded in its recorded lifecycle. It is insufficient to conclude the current time still lies within the validity window.

The condition under which an acceptance decision can be used at time `t` is:

```text
usable(approval, request, t) =
    approval.decision == APPROVE
    AND approval.lifecycle_state == ACTIVE
    AND approval.tenant_id == request.tenant_id
    AND approval.request_id == request.id
    AND approval.approval_round == request.approval_round
    AND approval.content_version == request.content_version
    AND approval.content_digest == request.content_digest
    AND policy_still_accepts_this_evidence
    AND approval.not_before <= t
    AND t < approval.not_after
```

Other rules must also be checked, such as reviewer independence from the creator, proper authority group, and sufficient reviewer count. An unexpired approval can still be invalid because it was revoked or because content changed.

### 3.1. What data must bind to the decision?

For a payment order, the content fingerprint typically needs to cover fields affecting decision semantics: amount, currency, payee, destination account, payment purpose, and policy-relevant fields.

The server computes the fingerprint from a stable canonical representation of trusted data. Never accept a client-sent `contentDigest` and treat it as proof of which real data was approved. Monetary formatting and data normalization must be consistent; using integer minor currency units alongside currency codes is generally preferable to binary floating-point numbers.

## 4. Validity windows and time sources

### 4.1. Using half-open intervals

A clean rule is the half-open validity interval `[not_before, not_after)`:

```text
not_before <= check_timestamp < not_after
```

For example, `not_after=2026-12-01T10:00:00Z`:

- Before 10:00:00Z, it may still be valid if other conditions hold.
- At exactly 10:00:00Z, it is expired.
- After that boundary, the decision must not be reused for a new authorization claim.

Do not let the UI use `<=` at the upper bound while the backend uses `<`, or let two services interpret the final second differently.

### 4.2. Verification timestamps must come from a trusted source

Never let clients determine `now`, `grantedAt`, or `notAfter`. Countdown timers in the browser exist solely for user experience.

With a single shared database, the database clock can serve as the time source at the authorization gate. Across multiple services, specify time sources, synchronization methods, and acceptable clock skew. If validity cannot be determined within required bounds, do not automatically extend authority just to keep flows moving.

Store absolute instants using appropriate types, such as `Instant` in Java and timezone-aware timestamp types in the database. Formatting for the user's local timezone is a separate presentation step.

If a rule states "by 17:00 on the next business day", that is a calendar rule bound to a specific timezone and working calendar, not always adding 24 hours. Compute and store deadlines per the explicitly defined calendar policy.

### 4.3. Watch out for transaction start time and lock wait time

In PostgreSQL, `CURRENT_TIMESTAMP` and `now()` reflect transaction start time. A transaction starting before the deadline that waits on a lock until after the deadline may still see the stale pre-deadline timestamp if those functions are used as the current validity clock.

`statement_timestamp()` reflects statement start time, whereas `clock_timestamp()` reflects actual wall time when evaluated. Function choice must match the defined authorization gate, especially when statements may block on locks.

In this lesson's implementation example, the service locks the record first, and the claim statement reads a fresh check timestamp via `clock_timestamp()`. Never capture a timestamp in a controller before waiting on a lock and pass it down as if it were still current.

Locking data does not freeze time. While a transaction holds a row lock, an approval can still cross its expiration boundary.

## 5. Choosing the exact point where approval must remain valid

Consider these instants:

```text
t_click   : user clicks execute
t_receive : server receives request
t_gate    : database checks and claims execution authority
t_commit  : claim transaction commits
t_send    : worker sends request to provider
t_accept  : provider accepts request
t_finish  : real-world effect completes
```

There is no default rule that validity at `t_click` guarantees validity at every later point. The system must explicitly pick its business semantics.

### 5.1. Check-at-claim-gate policy

The code example in this lesson uses this contract:

> Approval must be valid at `t_gate`, the check timestamp inside the execution-claim transaction once the record is locked. Only a committed transaction yields an accepted command.

Under this contract, a validly claimed command may continue after the approval expires. Expiration does not automatically cancel that command or reverse already transferred funds.

`t_gate` is not strictly identical to commit time. The transaction must remain short, avoid external network calls, and persist the check timestamp as evidence. If business requirements truly tie to external dispatch or provider acceptance time, never use this claim contract and pretend it satisfies the stricter requirement.

### 5.2. Valid-at-dispatch or valid-at-external-acceptance policies

If the command must be sent before the deadline, check at the dispatch path and manage a permit for the existing command. Never mint a fresh command on each re-check.

If an external party may only accept before the deadline, a mechanism enforced by that external party is needed, such as a protected command deadline supported by the provider. Checking a local clock and then sending an HTTP request still leaves network transit and processing time.

One cannot promise absolute prevention of late external acceptance solely with `if (now < expiresAt)` in application code. If the provider lacks matching support, disclose the limitation and choose an appropriate business process.

### 5.3. Never turn queuing into unintended indefinite authority

A workflow may add a separate bound for claimed commands, such as a short-lived dispatch permit or re-confirmation if queued too long. That is an additional policy, not a silent change to approval semantics.

When a permit expires unsent, prove the command produced no side effect before reopening the path to claim fresh authority. Timeouts or a worker losing its lease do not alone prove no effect occurred.

## 6. State machine: status labels do not replace time checks

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit for approval
    PENDING_APPROVAL --> APPROVED: Sufficient valid decisions
    PENDING_APPROVAL --> DECISION_EXPIRED: Decision deadline passed
    APPROVED --> APPROVAL_EXPIRED: No longer enough valid evidence
    APPROVED --> EXECUTING: Claim authority while approval valid
    APPROVAL_EXPIRED --> PENDING_APPROVAL: Submit new round
    DECISION_EXPIRED --> PENDING_APPROVAL: Submit new round
    EXECUTING --> SUCCEEDED: Execution confirmed
```

Rejection, revocation, execution failure, and reconciliation branches must be added when building real systems. This diagram depicts only edges directly related to expiration.

If a scheduler has not yet transitioned `APPROVED` to `APPROVAL_EXPIRED`, the execution-claim path must still reject when valid approvals are no longer sufficient at check time.

Conversely, never automatically move `EXECUTING` back to `APPROVAL_EXPIRED` and reopen execution merely because time passed. A claimed command must be tracked by its execution state and effect identifier.

### 6.1. Expiration is not rejection

Approvers failing to decide before the deadline differs from approvers rejecting. Keeping the two causes separate prevents skewing audits, SLAs, and resubmission rules.

Similarly, an approval revoked for suspected fraud differs from one naturally expiring by time. Never let an expiration job overwrite `REVOKED` or `SUPERSEDED` reasons.

## 7. Multiple approvers and validity window of the evidence set

### 7.1. Meeting headcount still requires roles and independence

Suppose policy requires one person from finance and one from risk management. Two approvals from two finance members do not satisfy policy, even if both are unexpired.

Similarly, never count the same human twice merely because they hold two roles or use two delegated accounts. Identifying independent subjects must align with the organization's identity model.

### 7.2. Do not always take the earliest expiration across all approvals

Suppose policy requires any two of three independent people and all other conditions hold:

| Approval | Expires at |
|---|---|
| A | 10:00 |
| B | 10:30 |
| C | 11:00 |

At 09:55, selecting `{A, B}` limits that evidence set to before 10:00. Selecting `{B, C}` remains usable until before 10:30. Approval A expiring does not necessarily break the two-approver condition because B and C remain sufficient.

Therefore:

- For a chosen mandatory set, the set's time bound is the earliest expiration within that set.
- When policy permits alternative sets, evaluate whether any qualifying set remains valid.
- Never take the earliest expiration across every approval and accidentally let an optional approval invalidate the whole record.
- Likewise, never take the latest expiration and treat the whole multi-approver requirement as still valid.

If mandatory roles exist, one required-role approver expiring can break eligibility even when total unexpired approval count suffices. Choosing the evidence set must apply full policy, not just `COUNT(*)`.

### 7.3. Recording the exact set actually used

At the claim gate, persist the approval IDs, check timestamp, policy revision, and approved data. This explains why a command was valid at claim time, even after those approvals later expire.

If policy requires approvers' authority to remain valid at execution time, enforce matching checks then. If policy accepts authority as of approval time, state that explicitly as well. Never shift interpretations across different code branches.

## 8. Java example: claiming a command using an unexpired approval

### 8.1. Example assumptions

To focus on timing, the example requires one independent approver. Real systems with quorum must replace evidence selection with full policy evaluation as shown earlier.

Other assumptions:

- Uses PostgreSQL and one transaction manager across relevant repositories.
- All changes to payment requests, approvals, revocations, and execution claims lock the same payment request record first.
- Clients send only ID, expected version, and idempotency key; they never dictate validity timestamps.
- `policy_revision` is evaluated under the example's current-revision approval policy.
- Validity contract is at `t_gate`; a validly claimed command does not automatically lose authority merely because the approval expires afterward.
- No provider calls occur inside the claim transaction.

### 8.2. Data and constraints

| Table or data group | Role |
|---|---|
| `payment_request` | State, tenant, version, content version, digest, round, and policy revision |
| `approval_grant` | Decision, subject, validity window, and bound data |
| `execution_command` | Durable execution command and claim authorization evidence |
| `idempotency_record` | Key, fingerprint, and accepted command receipt |
| `workflow_audit`, `outbox` | History and events written in the same transaction |

An important constraint is that a business effect identifier is never recreated solely because a new approval exists. For example, if a payment intent may be disbursed only once, uniqueness must bind to the payment intent and effect type, not only approval ID or approval round.

Depending on the model, one intent may have multiple attempt records while still allowing only one successful effect. Design must separate attempts from payment obligations so recovery is not wrongly blocked nor double payouts permitted.

### 8.3. Illustrative service

Repositories, policies, and types below are components to implement, not a standalone runnable application. Constructor injection is omitted to focus on the invariant-protection sequence.

```java
@Service
public class ApprovedPaymentExecutionService {
    private final PaymentRequestRepository requests;
    private final ExecutionCommandRepository commands;
    private final IdempotencyRepository idempotency;
    private final WorkflowAuditRepository audits;
    private final OutboxRepository outbox;
    private final ExecutionPolicy policy;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public ExecutionReceipt requestExecution(
            Actor actor,
            ExecuteApprovedPaymentCommand input) {

        actor.requireAuthenticated();
        input.validateSyntaxAndLimits();

        PaymentRequest current = requests.lockForUpdate(
                actor.tenantId(), input.requestId())
            .orElseThrow(PaymentRequestNotFoundException::new);

        // Check current object permission, even when returning an old receipt.
        // State and time guards are checked separately.
        policy.requireExecutionPermission(actor, current);

        CommandScope scope = new CommandScope(
                actor.tenantId(), current.id(), actor.id(),
                "EXECUTE_APPROVED_PAYMENT", input.idempotencyKey());
        String fingerprint = fingerprints.forExecution(input);

        var previous = idempotency.find(scope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        if (current.version() != input.expectedVersion()) {
            throw new StaleVersionException();
        }
        if (current.state() != PaymentState.APPROVED
                || current.executionRef() != null) {
            throw new ExecutionNotAllowedException();
        }

        // Check limits, data, and revision per policy.
        // Never use client time as authorization time.
        policy.requireRequestEligible(current);

        UUID executionId = UUID.randomUUID();

        // Repository captures fresh DB clock time at gate, after locking.
        // Selects valid approval and updates state in one statement.
        ApprovalClaim claim = requests.claimWithUsableApproval(
                actor.tenantId(), current, executionId)
            .orElseThrow(ApprovalNotUsableException::new);

        commands.insertAccepted(
                executionId, current.paymentIntentId(),
                current, claim);
        audits.appendExecutionAuthorized(
                actor, executionId, current, claim);
        outbox.appendExecutePayment(
                UUID.randomUUID(), executionId,
                actor.tenantId(), current.id());

        ExecutionReceipt receipt = new ExecutionReceipt(
                executionId,
                current.id(),
                claim.requestVersionAfterClaim(),
                claim.checkedAt());
        idempotency.insert(scope, fingerprint, receipt);
        return receipt;
    }
}
```

`final` fields must be constructor-initialized in real code. With standard proxy-based Spring transactions, calls must pass through a managed bean for annotations to apply. Every repository in the method must participate in that exact transaction.

A retry with the same key and content returns the prior command before checking current version or approval validity. This does not grant new authority after expiration: no new command or side effect is created. If the contract imposes a separate dispatch deadline, handling of the prior command must still honor that deadline.

### 8.4. SQL illustration of the time-check gate

Assume the service has already locked the `payment_request` row. The statement below illustrates capturing a gate timestamp, selecting an eligible approval, and claiming execution authority:

```sql
WITH gate_time AS MATERIALIZED (
    SELECT clock_timestamp() AS checked_at
), usable_grant AS MATERIALIZED (
    SELECT a.id AS approval_id,
           a.not_after,
           g.checked_at
    FROM approval_grant a
    CROSS JOIN gate_time g
    WHERE a.tenant_id = :tenantId
      AND a.request_id = :requestId
      AND a.decision = 'APPROVE'
      AND a.lifecycle_state = 'ACTIVE'
      AND a.approval_round = :approvalRound
      AND a.content_version = :contentVersion
      AND a.content_digest = :contentDigest
      AND a.policy_revision = :policyRevision
      AND a.approver_subject_id <> :requesterSubjectId
      AND a.not_before <= g.checked_at
      AND g.checked_at < a.not_after
    ORDER BY a.not_after DESC, a.id
    LIMIT 1
)
UPDATE payment_request r
SET state = 'EXECUTING',
    execution_ref = :executionId,
    execution_claimed_at = u.checked_at,
    version = r.version + 1,
    updated_at = u.checked_at
FROM usable_grant u
WHERE r.tenant_id = :tenantId
  AND r.id = :requestId
  AND r.state = 'APPROVED'
  AND r.version = :expectedVersion
  AND r.approval_round = :approvalRound
  AND r.content_version = :contentVersion
  AND r.content_digest = :contentDigest
  AND r.policy_revision = :policyRevision
  AND r.execution_ref IS NULL
RETURNING r.id,
          r.version,
          u.approval_id,
          u.checked_at,
          u.not_after;
```

Colons denote data-access bind parameters, not concatenated input strings. Exactly one row must return; zero rows means authority could not be claimed under the statement's conditions.

This SQL intentionally handles only a single-approver model. It does not itself enforce arbitrary organizational reviewer permissions, multi-role quorum, or external system bounds. Those conditions must be enforced per policy within the same consistency protocol, not assumed merely because a row exists in `approval_grant`.

`MATERIALIZED` ensures a single `checked_at` value is used for the check. That is the chosen gate instant, not a guarantee that statement completion and commit happen instantaneously. Therefore, never use this value to claim the provider also accepted the command before `not_after`.

## 9. Schedulers record expiration, they are not the authorization barrier

A background job can scan expired approvals to update labels and emit notifications. However, jobs can lag, stop, batch, or retry.

A secure design must guarantee:

```text
Expiration job has not run yet
    still cannot use an approval past not_after
```

A lifecycle-recording update can enforce:

```sql
UPDATE approval_grant
SET lifecycle_state = 'EXPIRED'
WHERE id = :approvalId
  AND tenant_id = :tenantId
  AND lifecycle_state = 'ACTIVE'
  AND not_after <= clock_timestamp();
```

This is only an example of updating a single grant record. When the job also updates aggregate request status, audit, or outbox, use transactions and consistent lock ordering matching the execution-claim path. Never update aggregate labels from stale reads.

### 9.1. Expiration events must target the exact decision

Event payloads should include approval ID, request ID, round, and respective expiration bound. Consumers must not interpret an "approval expired" event from round 3 as an expiration command for the entire request now on round 4.

Scenario to prevent:

```text
Round 3 expires, event is delayed.
Request is resubmitted and approved in round 4.
Round 3 event arrives, consumer sets whole request to APPROVAL_EXPIRED.
```

Consumers must verify decision identifier, round, and current state. With quorum, re-evaluate whether a valid evidence set still exists; one expired grant does not automatically strip authority from the whole request.

### 9.2. Notifications must also guard against duplicate processing

When sending approval reminders or expiration notices, use suitable identifiers to prevent infinite sends when jobs rerun. Sending notifications must never sit as a mandatory blocking step between security checks and claiming financial execution.

## 10. Expiration of requests awaiting decision

Decision deadlines are enforced on the decision-acceptance path, not only on the approval-request display page.

An email or screen opened before the deadline does not keep approval authority open forever. When a reviewer clicks confirm, the server must still check:

- Right person and right permission on the record.
- Right round, content version, and data to approve.
- Record is still accepting decisions.
- Acceptance timestamp per contract is still before `decision_deadline`.
- No duplicate or conflicting decision per that reviewer's rules.

By default, the server's decision-acceptance timestamp can serve as the boundary. If integrating an external signing authority and accepting late-arriving decisions signed before the deadline, a different protocol is required: trusted time source, signature covering deadline and content, replay protection, and explicit late-acceptance bounds.

Never accept an `approvedAt` field from the browser to prove approval happened before the deadline. A payload timestamp is untrusted data without an appropriate verification mechanism and time contract.

## 11. Extensions, resubmissions, and content changes

### 11.1. Extensions are not arbitrary timestamp edits

Extending validity widens the window during which sensitive actions may execute, making it a business permission change in itself.

Options may include:

- Requiring a fresh decision where an authorized person re-confirms current content.
- A dedicated extension action, if policy allows, with its own permissions, limits, and audit.
- Disallowing extensions; users must initiate a new review round.

Never let clients submit a later `expiresAt` and never silently set `not_after = now + TTL` on every read or retry. That turns time-limited authority into self-renewing authority.

### 11.2. Preserving round history

Example:

```text
Round 3: content V8, approval A expires at 10:00.
Round 4: content V8 or V9 is re-confirmed, approval B gets a fresh bound.
```

Approval A remains in history and is never mutated into a round 4 decision. Requests, tokens, and events from round 3 do not automatically apply to round 4 even if content happens to match.

Any edit affecting decision basis must invalidate related evidence per policy, such as incrementing round, bumping content version, and requiring re-approval. A generous remaining TTL does not permit using a decision for altered content.

### 11.3. Never reopen commands with unknown outcomes

If a record is `EXECUTING` and the response was lost, the approval subsequently expiring does not prove the command failed. Before permitting resubmission with a new approval, query or reconcile the original command.

Otherwise, the system could create two payouts: one that succeeded with a lost response, and another claimed using the new approval. Idempotency and effect constraints must bind to the payment business entity, not only the approval round.

## 12. Tokens, signatures, caching, and displayed time

### 12.1. An unexpired token does not guarantee an unexpired approval

An access token speaks to identity or access rights under an authentication scheme. An approval token represents a separate business evidence artifact. Their lifetimes do not substitute for one another.

An approval token may need bindings to tenant, object, action, round, content digest, approval ID, and validity window. A valid signature does not prove the decision was not revoked or that content still matches on the server.

If token validation includes clock-skew leeway, never silently add that leeway onto business deadlines without explicit policy. Technical leeway in an authentication protocol and execution deadlines on a payout are two distinct contracts.

### 12.2. Caching must not extend authority

A cache storing `approved=true` for 5 minutes can grant unauthorized access if the approval expires in 30 seconds. Cache TTLs must be bounded by data validity, yet TTL bounding alone does not solve early revocation or content edits.

Sensitive authorization paths should read state sources with appropriate consistency guarantees. If caching participates in authorization, demonstrate how expiration, revocation, and concurrent updates are handled. UI caches may lag slightly, but the server must never execute based on stale cached labels.

### 12.3. UI countdowns are guidance only

The UI may display absolute deadlines with timezones alongside countdown timers. Near expiration, inform users that the server will re-verify at the defined execution point.

Changing the client device clock must not control validity. Keeping a modal open before the deadline must not preserve execution authority no longer accepted by the server.

## 13. Reserved resources and expiration side effects

Approval expiration does not necessarily mean canceling the entire record. Explicitly decide:

- Does the record stay open for re-approval or close?
- When are inventory or limit reservations released?
- If an execution command might still be running, is releasing safe?
- If releasing in another service fails, where is that obligation tracked?

Never refund resources every time a scheduler detects expiration. Releases must reference the exact reservation and use transitions or business locks preventing duplicate execution.

If reserve and release commands can arrive out of order, the resource service needs mechanisms preventing stale reserve commands from recreating cancelled reservations. A response of "reservation not found" does not always prove every old reserve request has lost its ability to execute.

For commands validly claimed before the deadline, follow the chosen execution contract. Never simultaneously let a worker keep disbursing while releasing budget limits as if no command existed. Execution evidence and resource-reservation evidence must account for the same business obligation.

## 14. Critical race conditions

| Race | Protection needed |
|---|---|
| Execution claim vs. clock crossing deadline | Capture fresh time at defined gate after necessary lock waits |
| Execution claim vs. approval revocation | Both paths follow same locking protocol or conditional updates |
| Execution claim vs. amount edit | Never claim using an approval for an old content version |
| Expiration job vs. new review round | Old job must not expire decisions or rounds of a newer round |
| Two concurrent execution requests | Only one business effect claimed per intent constraint |
| Execution callback vs. resubmission | Never reopen payout while original command outcome is unknown |

### 14.1. Waiting on a lock past the deadline

```text
09:59:58  T1 begins transaction.
09:59:59  T1 waits for record lock.
10:00:00  Approval expires.
10:00:02  T1 acquires lock and attempts claim.
```

Using a timestamp captured at 09:59:58 would wrongly grant authority under a post-lock gate contract. A fresh check at 10:00:02 must reject.

### 14.2. Claiming before deadline, committing after deadline

```text
09:59:59.900  Transaction passes gate check while holding lock.
10:00:00.050  Transaction commits successfully.
```

Under the gate contract in this lesson, this may be a valid claim. Audit records must log the exact check timestamp, not pretend commit happened before the deadline.

If product contracts demand something stricter, change the design and enforcement mechanism accordingly. Never resolve the gap by backdating timestamps or loosening deadlines in code.

### 14.3. Writing an expired label then throwing an exception

A common implementation mistake:

```text
Inside claim transaction:
  detect expired approval
  update request to APPROVAL_EXPIRED
  throw exception rolling back transaction
```

If the exception rolls back the transaction, the written label disappears too. The claim path remains safe if it rejects properly, but never rely on that label as a committed change.

Use a dedicated recording job or a result-handling flow designed to commit expiration state. There is no need for complex auxiliary transactions just so the guard path depends on updating the label; validity checking at the gate is what is mandatory.

## 15. Audit and observability

Audits must explain authorization decisions over time:

- Which record, tenant, payment intent, and execution command are involved?
- Who decided, in which round, and on which content version?
- What were `not_before`, `not_after`, and policy revision?
- When was the gate checked, and which approval IDs were used?
- Did the approval expire naturally, get revoked, or get superseded?
- If extended or resubmitted, who acted and what new decisions exist?

Never delete evidence that a command was valid merely because the approval has since expired. During investigations, distinguish "valid at claim time" from "able to grant new authority now".

Never log raw approval tokens, access tokens, or sensitive account details. User-supplied reasons and notes require length limits, access controls, and proper escaping when displayed.

| Signal | What to inspect |
|---|---|
| Many requests using expired approvals | Are clients holding stale data, is the scheduler lagging, or are replays occurring? |
| Many requests right near deadlines | Are lock waits and processing latency affecting predictability? |
| Records still `APPROVED` without enough valid grants | Aggregate label unupdated; is the authorization path checking directly? |
| Expiration events repeatedly targeting old rounds | Queue lag or missing round checks in producers/consumers |
| Many commands queued too long after claim | Does the gate contract fit needs, and is a dispatch deadline needed? |
| Repeated extensions | Is there abuse to retain authority or hold resources? |

## 16. Testing boundaries and logic-attack scenarios

### 16.1. Controlled time testing

For pure Java logic, inject a `Clock` or time abstraction to test fixed instants. Never write tests depending on wall-clock time or `sleep` to wait for expiration.

A simple window check function might be:

```java
boolean insideValidityWindow(ApprovalGrant grant, Instant checkedAt) {
    return !checkedAt.isBefore(grant.notBefore())
            && checkedAt.isBefore(grant.notAfter());
}
```

This function checks time only, not the full set of approval usage conditions. Tests must also cover state, round, data, and permissions.

| Check point | Expected time result |
|---|---|
| Before `not_before` | Invalid |
| Exactly `not_before` | Potentially valid |
| Just before `not_after` | Potentially valid |
| Exactly `not_after` | Expired |
| After `not_after` | Expired |

In integration tests, use actual column and driver precision. Never assume nanosecond differences in an `Instant` are preserved intact if the database stores coarser precision.

### 16.2. Testing authorization, content, and replay

| Scenario | Result to prove |
|---|---|
| Actor lacks permission on record but holds approval ID | Gains no execution authority or out-of-scope read access |
| Tenant A uses tenant B's approval | Rejected even if ID and signature are syntactically valid |
| Amount, currency, or payee changed post-approval | Old approval cannot execute against new data |
| Approval unexpired yet `REVOKED` | Grants no authority |
| Unexpired approval from prior round | Cannot be used for current round |
| Signature or token valid yet grant expired | Grants no new authority |
| Client sends old `approvedAt` or fresh `notAfter` | Does not alter trusted server timestamps |
| Changing device clock or browser timezone | Does not change authorization outcome |
| Retrying already-claimed request post-expiry | Returns prior command, produces no new effect |
| Using new key post-expiry | Cannot bypass guards or business-effect constraints |
| Expiration scheduler stopped completely | Expired approvals are still rejected on claim paths |

### 16.3. Testing multiple approvers

Test at minimum:

1. One optional approval expires while a valid alternative set remains sufficient.
2. One mandatory-role approver expires even though total approval count suffices.
3. Two accounts representing one principal do not count as two people if policy requires independence.
4. Fresh approval in a later round is not invalidated by a prior round's expiration event.
5. Evidence set recorded in the execution command matches the exact set evaluated at the gate.

### 16.4. Testing concurrency and lock wait time

Use independent transactions and barriers or latches to control ordering. Critical cases include:

```text
A. One transaction holds lock past not_after.
   Claim transaction starts pre-deadline but acquires lock post-deadline.
   Outcome: no authority claimed under post-lock gate.

B. Revocation transaction and claim transaction contend.
   Outcome: matches valid protocol serialization; grant revoked before claim
   cannot produce a new command.

C. Content-edit transaction and claim transaction contend.
   Outcome: cannot claim command on new content using old approval.

D. Old-round expiration job runs after new round is approved.
   Outcome: does not invalidate new round via stale event.
```

In the PostgreSQL example, also test a transaction starting before the deadline to catch accidental use of `now()` or `CURRENT_TIMESTAMP` instead of the required gate clock. Java time mocks alone do not verify SQL clock semantics.

### 16.5. Testing failures at commit boundaries and external systems

- If writing the execution command, audit, or outbox fails, the claim transaction must roll back all mandatory changes.
- If commit succeeds but the response is lost, retrying with the same key must locate the existing command.
- If a command was sent and response timed out, subsequent approval expiration must not open a second payout path.
- If the system enforces a dispatch deadline, delayed queue messages must not bypass the command's deadline.
- If contracts require provider-side deadlines, test or verify the provider's enforcement mechanism; testing local clocks alone is insufficient.

These tests must verify persisted records and side effects, not just HTTP statuses or `APPROVED` labels.

## 17. Design pitfalls to avoid

| Practice | Why it creates a logic flaw | Alternative |
|---|---|---|
| Checking only `state == APPROVED` | Label can linger past deadline | Check evidence and time at the gate |
| Relying on schedulers running on time | Jobs can lag or stop | Authorization path evaluates validity directly |
| Capturing timestamp before waiting on locks | Lets stale pre-expiry timestamps pass | Capture fresh timestamp at chosen checkpoint |
| Misusing transaction start time | Long transactions preserve pre-expiry time | Choose DB time function with right semantics |
| Checking only tokens or signatures | Misses revocations, old rounds, or changed content | Reconcile current business state |
| Extending on read or retry | Authority self-renews without fresh decision | Explicit renewal with permission, policy, and audit |
| Taking latest expiration across all approvals | Part of required set may already be expired | Evaluate full policy-compliant evidence set |
| Expiration events updating records by generic ID | Can invalidate newer rounds | Bind approval ID, round, and check current state |
| New approval minting new payout obligation | Can pay twice for the same intent | Bind effects to the business object |
| Setting in-flight command back to pending on expiry | Loses track of unknown-outcome effects | Track commands and reconcile before reopening |
| Caching `approved=true` for authorization | Can extend or resurrect authority | Use consistent source on sensitive paths |
| Checking server clock then promising no late external receipt | Ignores network and processing latency | Protocol-level deadlines actually supported externally |

## 18. Design exercise

Design a payment order requiring two independent people: one from finance and one from risk management. Each decision is valid for 30 minutes; the quote expires at 17:00; re-approval must never create an additional payment obligation for the same payment intent.

Describe:

1. Which deadlines must be stored and which instant governs execution-claim authority?
2. Which evidence set is selected and how is that set's expiration calculated?
3. What happens if a transaction begins before 17:00 but acquires the lock after 17:00?
4. If a command was validly claimed but the worker lags, does the contract allow sending past the deadline? If not, what mechanism enforces it at dispatch or at the provider?
5. When an approval expires, how do the record and reserved resources change?
6. How are expiration events from an old round handled once a new round already has enough approvers?
7. If the previous payout attempt timed out and a new approval was granted, what prevents double payment?
8. Which audit evidence proves a command was valid at claim time even though the approval has since expired?

A sound design must specify clearly what data was approved, who held authority, which instant governs authorization, and how the same business obligation is protected across retries and multiple approval rounds.
