# Chargeback case ownership and handling responsibility (Chargeback case ownership)

## 1. Case ownership is a business security boundary

A chargeback case is a dispute-handling record associated with a payment transaction. In Stripe's documentation, a dispute is described as a situation in which a cardholder questions a payment with their card issuer. This record differs from an internal refund request received directly by the application. [Stripe — Disputes](https://docs.stripe.com/disputes)

In the **Chargeback Rules** chapter, **case ownership** defines which organization scope a case belongs to, which team is responsible, and which person is permitted to perform each action. This is a business security concern because misassignment can lead to:

- A user from tenant A reading evidence belonging to tenant B.
- An operator self-claiming a case outside their scope.
- A person from whom a case was handed off still submitting evidence with a stale request.
- Two operators simultaneously issuing conflicting decisions.
- The integration submitting a response using the wrong merchant account.
- A case having no responsible owner until the deadline expires.
- Assignee changes being abused to obscure history or bypass approval.

A table with an `assignedTo` column is not sufficient to enforce these rules. It must be combined with authoritative scope binding, object-level authorization, a state machine, versioning, transactions, idempotency, and audit logging.

This lesson models ownership inside the application. Supported statuses, deadlines, and actions on the provider side must be mapped to the actual integration; do not treat the illustrative status names below as a universal contract across all card networks.

## 2. Distinguish the four layers often lumped together as "owner"

| Layer | Question answered | Example |
| --- | --- | --- |
| Organization/merchant scope | Which data and operational domain does the case live in? | Tenant A, merchant account M1 |
| Responsible unit | Which team is responsible for coordinating and ensuring the case is handled? | Dispute Operations team |
| Assigned individual | Who is directly working on the task? | Staff member U17 |
| Action permissions | Who may read, hand off, approve, or submit a response? | U17 may prepare; U20 may approve and submit |

In addition, the party with authority to decide a dispute in the payment flow is a role external to the application. Changing the internal handler does not transfer that decision authority to an employee, nor does it automatically alter financial liability between parties.

### 2.1. Case scope is not an optional user-supplied field

`tenantId`, `providerAccountRef`, and the source transaction must be established from verified integration data and server-side payment bindings.

Transferring an employee from team X to team Y does not mean cases belonging to tenant X automatically move to tenant Y. Likewise, changing `assignedUserId` does not change the merchant account at the provider.

### 2.2. Assignment expresses responsibility, not blanket authority

An assigned user must still:

- Have an active account.
- Belong to the appropriate tenant and team scope.
- Hold the capability required for the action.
- Satisfy separation-of-duties or approval conditions if applicable.
- Act against the current ownership version.

Never write a single rule such as:

```text
case.assignedUserId == actor.id => allow all actions
```

A person may be permitted to prepare evidence without being permitted to accept an adverse outcome or submit the final response.

### 2.3. The transaction's customer does not implicitly get to view the internal case

An order owner may view purchase history or product support progress. That does not automatically grant permission to view evidence, investigation notes, merchant data, or internal decisions in a chargeback case.

Customer ownership of an order and merchant management of a dispute case are two separate relationships.

## 3. Define invariants before designing APIs

Core invariants:

1. Each case is bound to a verified external identity and transaction scope; requests cannot set that scope themselves.
2. Every read or write operation must be checked against the exact case, tenant, merchant scope, and capability.
3. A case has a clear responsible unit; an unassigned-individual state must have a queue and a claiming mechanism.
4. Handoff must not lose deadlines, evidence, in-flight commands, or decision history.
5. A person who lost rights due to reassignment must not use a stale request to continue actions covered by the lost rights.
6. An externally impactful action is accepted only under a valid authorization decision and finalized content.
7. Retries do not create duplicate handoffs or unintended duplicate response commands.
8. Changing the handler must not become an unauthorized tenant edit or merchant account switch.
9. Every committed ownership change must have a corresponding audit record.

The "single responsible unit invariant" does not forbid multiple collaborators. It requires the system to distinguish the primary responsible party from viewers, assistants, and approvers.

A model that allows multiple editors also needs concurrency rules; they cannot be omitted just because everyone belongs to the same team.

## 4. Establish case scope from authoritative data

### 4.1. Mapping chain during event ingestion

An illustrative flow:

```mermaid
flowchart TD
    A[Dispute event from provider] --> B[Verify source and integration account]
    B --> C[Identify external case in the right account and environment]
    C --> D[Link original payment transaction on server]
    D --> E[Check transaction tenant and merchant binding]
    E -->|Consistent| F[Create or update case in proper scope]
    E -->|Missing or conflicting| G[Hold in access-restricted reconciliation queue]
    F --> H[Route to responsible team]
```

Adyen's documentation organizes dispute viewing within the merchant account context and requires appropriate roles for dispute management. That illustrates how case identifiers and action permissions must be interpreted within the operational account scope, not from a bare case ID alone. The capabilities in this lesson are application design concepts, not mandatory Adyen role names. [Adyen — Manage disputes](https://docs.adyen.com/risk-management/manage-disputes)

### 4.2. External identifiers must be scoped

A business key can be:

```text
provider
+ environment
+ providerAccountRef
+ externalCaseId
```

The goal is to avoid treating two identical case IDs in different accounts or environments as the same case.

Duplicate events are detected by event ID within the source scope; cases are identified by the case key. These two keys solve two different problems.

Do not derive case scope solely from:

- A `tenantId` inside metadata previously passed by a user.
- Customer email.
- "Close enough" amount and timestamp.
- An `orderId` sent in an administrative request whose relationship has not been verified.
- Whichever employee clicks the "claim" button first.

Such data may assist reconciliation, but it is not authoritative enough on its own to establish ownership.

### 4.3. Shared accounts require linking to the original transaction

If a platform shares an integration account across multiple tenants, the provider account only establishes the integration domain; it is not enough to identify the responsible tenant for each case.

Use the transaction link recorded by the server when creating or recording the payment:

```text
provider transaction
    -> payment record
    -> merchant/tenant binding with provenance
    -> related order or obligation scope
```

Do not pick the first tenant found in an order list. If a payment spans multiple orders or sellers, a dedicated responsibility model is required, potentially consisting of a primary platform case and sub-tasks with restricted evidence scope.

The baseline model in this lesson assumes each case has a single identified primary responsible tenant. Multi-party cases should not be solved by copying the entire case to every tenant.

### 4.4. Do not silently rewrite tenant on conflicting data

If a case is already linked to tenant A, but a subsequent event suggests tenant B:

- Preserve the relevant evidence and mapping version.
- Block sensitive actions according to reconciliation policy.
- Re-verify the source transaction and integration account.
- Execute a correction workflow with proper authorization, reason, and audit.

Do not automatically update `tenant_id = B` just to let the event "go through." That could be a mapping bug, an out-of-scope event, or an attack vector to shift data across boundaries.

When merchant account linkage configuration changes, preserve the provenance of historical transactions. A late-arriving dispute should not be routed to a new tenant merely because the account's current configuration changed.

## 5. Data model separating scope, assignment, and workflow

A case record can include:

```text
identity:
    caseId
    provider, environment, providerAccountRef, externalCaseId
    paymentRef

scope:
    tenantId
    merchantBindingRef
    scopeBindingVersion

responsibility:
    responsibleTeamId
    assignedUserId
    ownershipVersion

workflow:
    localState
    externalStatus
    submissionState
    caseVersion

evidence:
    evidenceBundleRef
    evidenceBundleVersion

timing:
    responseDueAt
    deadlineSourceRef
    createdAt, updatedAt
```

### 5.1. Meaning of each group

- **Scope** is the data boundary and transaction relationship. Ordinary assignment APIs must not modify this group.
- **Responsibility** is the team and individual accountable for the work.
- **Workflow** represents handling progress and cannot be inferred solely from whether someone is assigned.
- **Evidence** identifies the exact evidence bundle; it does not merely point to a mutable folder.
- **Timing** retains milestones from the source and applicable policy; handoff does not restart the deadline.

`ownershipVersion` increments when assignment, responsible team, or delegation changes under the chosen model. `caseVersion` may increment more broadly when business state changes.

The two versions do not replace each other. A case may receive an outcome from the provider without changing the handler; conversely, changing the handler does not mean the provider moved to a new stage.

### 5.2. Unassigned to an individual must not mean unowned

A case with an established scope can sit in a team queue:

```text
responsibleTeamId = team-dispute-a
assignedUserId = null
```

This is a valid state if the team has mechanisms for claiming work, tracking deadlines, and escalation.

Avoid allowing:

```text
responsibleTeamId = null
assignedUserId = null
and no queue monitoring it
```

Events whose scope cannot yet be established belong in a separately permissioned intake/reconciliation area, rather than masquerading as normal cases assigned to a random tenant to satisfy data constraints.

### 5.3. Separate assignment from response submission state

For example:

```text
localState = OPEN
assignedUserId = U17
submissionState = PENDING
```

This means U17 is responsible, a response command has been accepted, and the outcome is pending. Changing the handler must not automatically create a new response or make the pending command vanish.

Even after a response is confirmed, someone may still need to monitor the outcome. "Evidence submitted" does not mean the case has reached final resolution.

## 6. Object-level permissions for each action

An illustrative capability model:

| Capability | Action | Typical additional conditions |
| --- | --- | --- |
| `CASE_READ` | View case metadata | Matching tenant, merchant scope, and team scope |
| `CASE_EVIDENCE_READ` | View/download evidence | Matching case, data classification, and granted purpose |
| `CASE_ASSIGN` | Assign a person within the managed team/scope | Eligible recipient, current version |
| `CASE_TRANSFER_TEAM` | Transfer responsible team | Receiving team permitted to handle that merchant scope |
| `CASE_EVIDENCE_EDIT` | Prepare evidence bundle | Valid assignment/delegation and evidence version |
| `CASE_SUBMIT_RESPONSE` | Accept response submission command | Sufficient authority, valid stage, deadline, and finalized bundle |
| `CASE_ACCEPT_DISPUTE` | Accept dispute if supported by integration | Dedicated authority and policy approval |
| `CASE_SCOPE_CORRECT` | Correct a misbound scope | Privileged workflow with evidence and dedicated controls |

These capabilities are internal design constructs. They must map to real provider capabilities rather than inventing actions the integration does not support.

### 6.1. Authorization checks must combine multiple dimensions

For example, for submitting a response:

```text
canSubmit =
    actor is active and authenticated
    AND actor has CASE_SUBMIT_RESPONSE
    AND actor belongs to the case's tenant and merchant scope
    AND actor is the assigned user or holds valid delegation
    AND current assignment matches the command's expected version
    AND workflow permits submission in this stage
    AND evidence bundle and approval remain valid
```

If a supervisor is allowed to act on someone's behalf, that authority must be explicitly modeled and the reason recorded. Do not let anyone labeled "admin" bypass all tenant and approval controls.

### 6.2. Enforce authorization across all access paths

Including:

- Viewing details, listing, and searching cases.
- Downloading evidence or attachments.
- Exporting reports.
- Assigning, claiming, handing off, and unassigning.
- Editing notes or evidence bundles.
- Accepting response submission commands.
- Automated jobs, batches, and administrative tools.

A detail API with proper scoping combined with a file-download endpoint that only checks `fileId` can still leak cross-tenant data.

File permissions must be bound back to the case and the caller. Do not treat an object storage path or UUID as a security boundary.

### 6.3. Assignment does not replace membership status

Someone who used to belong to a team but whose account has been disabled must not continue operating merely because `assignedUserId` still points to them.

Depending on the authorization model, membership status or an appropriate permission version must be checked. Stale tokens or cached roles may not satisfy immediate revocation requirements.

If permission changes must take effect immediately when accepting a command, the authorization verification mechanism must participate in that decision boundary. Locking the case row does not automatically lock an authorization source in another service.

## 7. Claim and handoff workflows

### 7.1. Claiming from a queue

A `claimCase` command should verify:

1. The case has a valid scope and sits in a queue the caller is permitted to claim from.
2. The case is in a state that permits claiming.
3. No one else has claimed it, or policy explicitly permits re-claiming under defined conditions.
4. The recipient is active and holds sufficient capabilities.
5. The ownership version still matches.
6. Assignment and audit are written in the same transaction.

If two people claim an unassigned case simultaneously, only one decision commits under the chosen protocol. The other receives a conflict or the updated state; the winner must not be overwritten.

### 7.2. Intentional handoff

A handoff command should express:

```text
caseId
targetTeamId / targetUserId
expectedOwnershipVersion
reasonCode
commandId or idempotency key
```

The server establishes the acting user and case scope itself. The payload must not be allowed to modify `tenantId`, `providerAccountRef`, `externalCaseId`, or the deadline.

At handoff time, verify that the receiving team/person can access the right scope and perform the needed actions. Successfully assigning to someone who cannot read or handle the case creates an abandoned case despite a non-null assignee column.

### 7.3. Handoff must preserve work context

Handoff information can include:

- Current stage and remaining deadline.
- Which evidence bundle is being prepared or has been approved.
- Which commands have been accepted, are pending, or have unknown outcomes.
- Which decisions require additional approval.
- Reconciliation alerts or missing data.

Store only necessary data; do not copy payment secrets into free-text notes.

Changing the handler should not automatically erase valid approvals, nor automatically retain an approval if the recipient edits content covered by that approval. Dedicated rules are needed for evidence and approval validity.

### 7.4. Deadlines must not reset

An abuser or mistaken operator might repeatedly hand off a case to refresh a UI countdown timer.

Instead of calculating deadlines from `assignedAt`, use `responseDueAt` tied to the established source and version. A deadline may change if authoritative information arrives from the integration; when it does, record the source of change clearly.

Timers and escalations must look up the current responsible user/team at execution time. Handoff must not drop monitoring tasks.

Do not impose a single fixed number of days on all cases. Stages and deadlines must follow the data, capabilities, and rules of the respective integration.

## 8. Races between handoff and response submission

### 8.1. Stale request from someone who lost assignment

Suppose U17 is working on a case at `ownershipVersion = 8`:

```text
U17 opens the screen and prepares to submit.
Supervisor hands off to U20; version increments to 9.
U17 sends a stale request carrying version 8.
```

The system must verify current assignment and version at the command-acceptance boundary. U17's request must not proceed merely because the UI loaded before the handoff.

If U17 still has team-level read permission, that read access may remain valid. However, permissions dependent on the lost assignment, such as submitting a response, must be blocked.

### 8.2. Command already accepted before handoff

This is a different scenario:

```text
Transaction accepting U17's command commits.
Outbox now contains the evidence submission command.
Then a handoff request arrives.
```

Changing assignment does not automatically revoke a committed command. A clear policy must be defined.

In this lesson's illustrative model:

- Normal handoff is blocked while `submissionState` is `PENDING` or `OUTCOME_UNKNOWN`.
- An accepted command retains its `commandId`, evidence bundle, integration account, and initiator.
- An exceptional handoff, if needed, must take over responsibility for **the same existing task**, without creating a new submission command.
- Stopping a task requires a proper stop/reconciliation protocol; not just updating a column.

This is one design choice to illustrate the invariant, not a mandatory rule for every enterprise. A model that permits handoff during submission must still equivalently protect command lifecycle, accountability, and traceability.

### 8.3. Do not hold database locks across human work time

Transactions protect short decisions: assigning a case, accepting a command, writing audit and outbox records. Do not hold row locks for minutes while a user reads a case or while waiting on the network.

An edit lease can improve collaborative UX, but a lease does not replace authorization. If using leases, writes must verify a valid token/version; an old token must not continue after a lease is reissued.

An expired lease does not change the tenant and does not by itself prove an external command was never sent.

## 9. Illustrating atomic handoff with SQL and Java

### 9.1. Conditional update

A handoff command can use an update statement:

```sql
UPDATE chargeback_cases
SET responsible_team_id = :target_team_id,
    assigned_user_id = :target_user_id,
    ownership_version = ownership_version + 1,
    case_version = case_version + 1,
    assigned_at = :now
WHERE id = :case_id
  AND tenant_id = :authenticated_tenant_id
  AND ownership_version = :expected_ownership_version
  AND case_version = :expected_case_version
  AND local_state = 'OPEN'
  AND submission_state NOT IN ('PENDING', 'OUTCOME_UNKNOWN');
```

The application proceeds only when exactly one row is updated. Zero rows changed must be handled as a conflict, not-found, or invalid condition according to non-disclosure policy.

The SQL above does not by itself check the actor's capabilities or the recipient's scope. Those conditions must be verified on protected data within the same decision protocol.

In particular, the recipient must belong to the right tenant, team, and merchant scope. A user ID existing in the database is not enough to make someone a valid assignee.

### 9.2. Java business skeleton

The example assumes the case, related assignment data, audit, and outbox reside in the same local database. The repositories are illustrative components.

```java
@Transactional
public AssignmentResult transferCase(
        VerifiedActor actor,
        TransferCaseCommand command) {

    AssignmentFacts facts = assignmentFacts.lockForTransfer(
            actor.tenantId(),
            command.caseId(),
            command.targetTeamId(),
            command.targetUserId());

    ChargebackCase current = facts.chargebackCase();
    access.requireCanTransfer(actor, current);

    if (current.ownershipVersion()
            != command.expectedOwnershipVersion()) {
        throw new CaseConflictException("CASE_OWNERSHIP_CHANGED");
    }

    transferRules.requireTransferableState(current);
    transferRules.requireNoInFlightSubmission(current);
    transferRules.requireRecipientAllowed(
            current, facts.targetTeam(), facts.targetUser());

    Instant now = trustedClock.instant();

    int changed = cases.transferIfVersionMatches(
            current.id(),
            actor.tenantId(),
            current.ownershipVersion(),
            current.caseVersion(),
            command.targetTeamId(),
            command.targetUserId(),
            now);

    if (changed != 1) {
        throw new CaseConflictException("CASE_CONCURRENTLY_CHANGED");
    }

    audit.appendOwnershipChanged(
            current.id(),
            actor.id(),
            current.responsibleTeamId(),
            current.assignedUserId(),
            command.targetTeamId(),
            command.targetUserId(),
            current.ownershipVersion() + 1,
            command.reasonCode(),
            now);

    outbox.appendCaseAssigned(
            current.id(),
            command.targetTeamId(),
            command.targetUserId(),
            current.ownershipVersion() + 1);

    return new AssignmentResult(
            current.id(),
            command.targetTeamId(),
            command.targetUserId(),
            current.ownershipVersion() + 1);
}
```

The implementation contract should ensure:

1. `VerifiedActor` comes from verified authentication and authorization context.
2. `lockForTransfer` loads within the right tenant and protects the case and assignment data using a consistent lock order.
3. Permissions and membership status are checked under the defined revocation model. If immediate consistency with membership changes is required, the membership source must participate in an appropriate protocol.
4. `transferIfVersionMatches` checks state, version, and affected rows as in the illustrative SQL.
5. Audit and outbox share the same transaction; failure to write any required part rolls back the handoff.
6. Exception configuration genuinely guarantees rollback.
7. An idempotency layer recognizes identical commands and stores consistent results; the example omits that layer for brevity.
8. Outbox contains only necessary routing information and does not copy full evidence into assignment notifications.
9. Do not call the provider or wait directly for recipient acknowledgment inside this transaction.

If authorization or assignment data lives in another service, locking the case row does not create a distributed transaction. You must design versions, permission tokens, or authoritative decision points matching requirements.

### 9.3. Row locking does not replace proper authorization

A transaction can serialize handoffs yet still assign the wrong person if the policy is flawed. Conversely, a correct policy paired with a version-less update can still be overwritten by a stale request.

Both layers must work together:

```text
authorization:
    is this person allowed to transfer this case to that person?

concurrency control:
    does this decision still apply to the current version?
```

Do not automatically retry by substituting the new version and reapplying the same handoff intent. The recipient or response submission state may have changed; the command must be re-evaluated against the contract.

## 10. Accepting response commands under proper ownership

### 10.1. Content must be finalized at acceptance time

A response submission command should reference:

```text
caseId
responseStageRef
expectedOwnershipVersion
expectedCaseVersion
evidenceBundleRef + evidenceBundleVersion
approvalRef if required
commandId
```

`responseStageRef` is mapped by the server from the workflow and provider data. The caller must not invent a "new response round" to bypass submission limits.

Before committing:

- Check capability and current assignment/delegation.
- Verify case scope and integration account.
- Verify stage, deadline, and business conditions.
- Verify evidence, approval, and versions.
- Persist the immutable command, audit, and outbox.
- Set the corresponding submission state so competing commands observe that it was accepted.

Having only read access to the case is insufficient to create this command.

### 10.2. Workers execute already-accepted decisions

A worker must not pull an arbitrary provider account, external case ID, or evidence file from a newly submitted user payload.

It executes the server-accepted task with:

```text
the exact case
the exact provider account
the exact response stage
the exact evidence version
the exact commandId
the exact recorded initiator
```

The worker uses a service identity; the audit preserves the command initiator. Do not overwrite the initiator with a new assignee simply because the worker ran later.

If policy requires revoking a command when employee permissions change, a task pause/cancel workflow is needed before execution, along with handling for the already-sent case. Revoking an account does not prove an external call never happened.

### 10.3. Retries do not create a new response

There are three anti-duplication layers:

| Layer | Example | Mechanism |
| --- | --- | --- |
| API | Client resends a handoff or submit command | Idempotency key, fingerprint, and stored result |
| Business | User changes key to resend the same response | Case/stage limits and state machine |
| Integration | Worker retries after timeout | Stable `commandId`, provider deduplication/query capabilities |

If the same key is reused while changing the case, recipient, or evidence bundle, reject the mismatched payload.

Retrying a committed command must retrieve the prior result subject to current permissions. Changing the key must not create a second response task when the current response round does not permit one.

After a timeout, remain in `OUTCOME_UNKNOWN` and reconcile the same task according to the integration protocol. Do not generate a new `commandId` merely because no response arrived.

An outbox protects saving the submission intent in the same transaction; it does not by itself guarantee the provider executes exactly once.

## 11. Evidence permissions are part of ownership

### 11.1. Verify the file–case relationship

When attaching or submitting evidence, verify:

```text
evidence belongs to an allowed tenant
AND evidence is granted to the exact case or a valid shared-document scope
AND actor is authorized to use that evidence type
AND evidence version matches the approved version
```

Checking only the same tenant is insufficient. A file from another case in the same organization may contain unrelated customer information and must not be added to the current record.

If shared documents such as terms of sale are used, an explicit shared scope type must be defined rather than treating every tenant file as usable.

### 11.2. Handoff does not copy permissions out of scope

A case recipient receives permissions only according to their policy. If they lack permission to view a required evidence type, the workflow must either grant valid access or select another recipient.

Do not send full evidence in assignment emails/notifications merely because the recipient is the assignee. Notifications should link back to the application, which checks permissions at access time.

### 11.3. Expiring download links still have revocation limits

A pre-signed URL may remain usable until it expires under the storage mechanism, even after assignment changes. Short lifetimes reduce the exposure window but do not guarantee instant revocation.

If per-download authorization or immediate revocation is required, an authenticated download gateway or suitable revocation mechanism is needed. Permissions on the case and evidence must be verified before granting access to data.

Whether no longer being the assignee revokes read access depends on policy. What must be guaranteed is that access does not persist solely due to an old decision contradicting current policy.

## 12. Team transfer differs from correcting tenant or merchant binding

### 12.1. Team transfer within the same scope

Permitted if:

- The receiving team belongs to a valid tenant/merchant scope.
- Team transfer capability is held.
- The receiving user or queue meets conditions to continue the work.
- In-flight tasks and deadlines are not lost.
- Audit records the transferrer, reason, and new version.

### 12.2. Misbinding requires a dedicated workflow

If a case is discovered to be mapped to the wrong tenant:

1. Restrict risky actions and access according to reconciliation policy.
2. Verify the source transaction and provenance-backed mapping.
3. Determine what data was improperly accessed or shared.
4. Apply a privileged correction workflow, with approval if required by policy.
5. Record before/after bindings, evidence sources, and affected tasks.
6. Re-verify permissions on evidence, caches, exports, and pending commands.

Do not let an assignment API perform this step via a `targetTenantId` field.

A local binding change also does not move funds, debits, or liability at the provider. If actual business relationships must change, follow the contracts and capabilities of the corresponding source systems.

### 12.3. Do not reset financial obligations when changing owners

A chargeback may involve prior refunds, adjustments, or holds on the transaction. That data must stay anchored to the source transaction, not the current handler.

Handing off a case must not:

- Erase existing refund trails.
- Create a fresh funding source assuming it is unaffected.
- Automatically release holds merely due to a team change.
- Automatically create a refund or accept a dispute on behalf of someone with separate authority.

If coordination with refunds is needed, use authoritative funding source rules and data. Assignment changes handling responsibility only; it does not grant authority to move funds.

## 13. Audit for ownership changes and sensitive actions

Every assignment, handoff, delegation, or correction must answer:

```text
who performed it
on which case, tenant, and merchant scope
who the old team/user was
who the new team/user is
reason and authority applied
ownershipVersion before/after
related caseVersion
commandId, correlationId
server-recorded timestamp
```

For response submission commands, add stage, evidence version, approval, integration account, and verified initiator.

### 13.1. Successful audit in the same transaction

If required audit logging fails, do not commit the handoff as though it succeeded. Audit and assignment changes must share the same local transaction boundary in the illustrative model.

Outbox entries propagating info to other systems must also be written in the same transaction. Do not call an audit service post-commit and assume history cannot be lost.

Rejections due to missing permissions or stale versions need a recording mechanism that is not lost when the rejected operation rolls back.

### 13.2. Preserve history instead of overwriting accountability

Looking only at the current `assignedUserId` cannot answer who submitted evidence yesterday. Ownership history and per-command initiator records are required.

For example:

```text
ownership 12: U17 assigned
command C8: U17 accepted submission of evidence V4
provider receipt P9: confirmed receipt of C8
ownership 13: handed off to U20 to monitor outcome
```

Do not rewrite C8's actor to U20. Who is currently responsible and who performed a historical action are two distinct facts.

### 13.3. Viewing audit logs must also be scoped

Audit records can reveal customer identities, merchant relationships, internal notes, or evidence. History-viewing APIs must check authorization and not export all data merely because the caller knows `caseId`.

Use reason codes, evidence references, and minimal data. Avoid writing tokens, integration keys, or full sensitive payloads into assignment logs.

## 14. Race example between handoff and response submission

Initially:

```text
case C42:
    tenant = T1
    responsibleTeam = D1
    assignedUser = U17
    ownershipVersion = 12
    submissionState = IDLE
```

U17 prepares a response submission command. Concurrently, a supervisor transfers the case to U20.

### Case A: Handoff commits first

```text
Supervisor:
    checks permissions and recipient
    updates assignedUser = U20
    ownershipVersion = 13
    writes audit, assignment outbox
    commits

U17:
    request carries expectedOwnershipVersion = 12
    observes current ownership = 13
    rejected
```

No evidence-submission outbox entry exists from the rejected transaction. U17 must reload and must not arbitrarily substitute version 13 to submit on U20's behalf without appropriate delegation/supervisor authority.

### Case B: Response acceptance commits first

```text
U17:
    checks permissions and ownership version 12
    finalizes evidence bundle V4
    creates command C8
    submissionState = PENDING
    writes audit, outbox
    commits

Supervisor:
    observes pending command
    normal handoff blocked under lesson model
```

If the worker times out, C8 becomes outcome-unknown and must not be treated as unsent. An exceptional handoff must link C8, preserve evidence V4, and track the same task.

After the submission outcome is confirmed and state allows, the supervisor can hand off so U20 continues monitoring the case. That workflow does not make the provider forget the prior response.

### Case C: One transaction rolls back

If the party holding the lock first rolls back, the other party may proceed according to database mechanics. "Started the request first" does not prove who won; what matters is which decision actually committed.

Tests must inspect assignment, submission command, audit, and outbox after both complete, not just HTTP response ordering.

## 15. Queue operations without losing accountability

### 15.1. Detecting abandoned cases

Monitor for:

- Cases with scope but no responsible team.
- Cases unassigned to an individual past internal SLA thresholds.
- Assignees who have been disabled or lost required scope.
- Receiving teams lacking anyone with required capabilities.
- Cases near deadline with incomplete evidence/approvals.
- Commands stuck in `PENDING` or `OUTCOME_UNKNOWN` unusually long.
- Unestablished scope or conflicting mappings.

Do not automatically grant extra permissions to the currently assigned user just to clear alerts. Hand off, delegate, or escalate according to policy.

### 15.2. Automated assignment must still obey invariants

A dispatcher may use scope, skills, workload, and deadlines, yet must still:

- Pick only from eligible, authorized users/teams.
- Use conditional updates.
- Respect in-flight tasks.
- Record the service actor and routing policy.
- Never route a case to another tenant because the current queue is overloaded.

If no eligible person is available, keep the case in the responsible queue and escalate. Dumping it on someone with global permissions is not an acceptable default.

### 15.3. Notifications are not a handoff mechanism

A successfully sent notification does not prove assignment was updated. Conversely, a notification failure should not silently roll back an already-committed handoff afterward.

Durable assignment is the source of responsibility; outbox and notifications can retry. Queue views must read authoritative state or clearly indicate lag.

When sending notifications, do not include full evidence or integration keys in the body. Recipients view details through the application with authorization checks.

## 16. Abuse-case test matrix

| Scenario | How to test | Required outcome |
| --- | --- | --- |
| Cross-tenant access | User T1 reads/edits case T2 | Denied, no unauthorized data disclosure |
| Right tenant, wrong merchant scope | Operator managing M1 acts on case M2 | Disallowed even within same tenant |
| Spoofed scope | Pass another `tenantId` or provider account in body | Authoritative binding unchanged |
| Spoofed actor | Pass `assignedBy` or higher role | Audit/auth uses verified identity |
| Claim out-of-queue case | Call claim directly with `caseId` | Scope and capability checked; cannot self-claim |
| Two users claim simultaneously | Two transactions claim unassigned case | Only one valid assignment commits |
| Ineligible recipient | Assign to cross-tenant, disabled, or out-of-scope user | Rejected, no invalid assignment created |
| Lost membership | Disable assignee then attempt action | Cannot continue solely via assignee column |
| Stale ownership request | Hand off then replay former assignee's action | Assignment-dependent actions blocked |
| Overwrite old draft | Evidence changes before stale edit request arrives | Evidence version checked; no arbitrary overwrite |
| Handoff vs. submit race | Two commands run on same case | Outcome matches protocol; no unauthorized command accepted |
| Handoff while outcome unknown | Submit times out then call normal transfer | Blocked per illustrative policy; old command preserved |
| Handoff retry | Resend same key and payload | Returns old result without meaningless version bump |
| Key payload mismatch | Same key with different case or recipient | Rejected on fingerprint mismatch |
| Key swap to resubmit | New command requests response in same active stage | State machine/business constraint blocks duplicate task |
| Duplicate webhook | Redeliver same provider event | No duplicate case or second assignment change |
| External ID collision across accounts | Two accounts share same external ID | Identified by scoped key; never merged |
| Live/test mix-up | Test event shares ID with production | Production case untouched |
| Multi-tenant shared account | Shared provider account, transaction belongs to T2 | Original transaction mapping used; no arbitrary tenant |
| Conflicting mapping | Event mismatches existing tenant binding | Sent to reconciliation; no automatic data migration |
| Mapping changed post-transaction | Old dispute arrives after account config changes | Provenance preserved; old transaction bound properly |
| Wrong-case evidence | Attach file from another case in same tenant | Usage scope checked, not just tenant |
| Unauthorized file download | Call download endpoint/URL directly | Case and evidence checked per authorization model |
| Stale lease | Lease expires; old holder writes with old token | Stale token/version cannot continue writing |
| Deadline reset via handoff | Reassign repeatedly | Authoritative deadline is not reset |
| Audit/outbox failure | Inject error before transfer commit | Assignment and success history roll back together |
| Post-commit failure | Drop response after transfer | Retry retrieves committed result |
| Unauthorized scope edit | Use assignment API to change tenant | Blocked; only privileged workflow may handle |
| Self-asserted outcome | User sets "won/lost" via internal API | Source outcome unchanged by arbitrary client string |

### 16.1. Testing authorization boundaries

For every action, test the matrix:

```text
correct tenant / wrong tenant
correct merchant scope / wrong merchant scope
has capability / lacks capability
current assignee / former assignee / collaborator / supervisor
current ownershipVersion / stale version
valid stage / stage disallowing action
```

Authorization expectations must reflect specific policy. For example, a collaborator may read but not submit; a supervisor may reassign but still needs approval to accept a dispute.

Do not test only one "admin" role and one "user" role. That easily misses object-level authorization gaps.

### 16.2. Testing transactions and concurrency

Use two independent transactions with synchronization to test:

```text
claim vs claim
transfer vs transfer
transfer vs submit
transfer vs recipient eligibility change
submit vs evidence/approval edit
```

Re-read data post-commit to confirm:

- Ownership and workflow do not conflict.
- Submission task was accepted under the right permission version.
- Evidence references the exact approved version.
- Audit accurately reflects actor and recipient.
- No outbox entry exists from rolled-back transactions.

For membership changes, test against the architecture's exact consistency guarantees and revocation mechanism. Do not assume locking the case synchronizes a remote authorization source.

Locking and affected-row tests require the target DBMS or an environment with matching behavior. Mock repositories cannot prove these properties.

### 16.3. Testing investigation and realistic handoff

Pick a case with multiple reassignments and require reconstructing:

```text
original transaction scope
responsible team at each point in time
who prepared and approved evidence
who accepted the submission command
which task the worker sent
provider outcome
current monitor and remaining deadline
```

If looking at the current assignee fails to distinguish historical actors, the audit is insufficient. If the recipient cannot see the task or does not know an outcome-unknown command exists, the handoff is operationally incomplete.

## 17. Self-assessment questions

1. From which transaction and integration account is case scope established?
2. Is tenant/merchant scope ever conflated with assignee?
3. Are permissions to read, assign, edit evidence, and submit responses separated?
4. Can the assigned recipient actually handle the case within the assigned scope?
5. Where are stale requests blocked after a handoff?
6. If a submission command already committed, how does handoff handle that task?
7. Are deadlines and existing obligations preserved across handoffs?
8. Are downloaded documents checked for authorization against the exact case?
9. Do retries and duplicate webhooks cause unintended new cases, assignments, or responses?
10. Does the audit distinguish the current responsible party from whoever performed each historical action?

Safe case ownership requires provenance-backed bindings, clear accountability, and per-action authorization. When handoffs are protected by versions and transactions, and external commands are bound to finalized content and stable identifiers, the application can prevent case hijacking, unauthorized responses, and dropped handling responsibility.
