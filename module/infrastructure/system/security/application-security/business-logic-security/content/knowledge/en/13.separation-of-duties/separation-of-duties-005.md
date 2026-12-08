# Privileged action dual control

In the **Separation of Duties** chapter, dual control is a mechanism requiring a sensitive action to receive valid participation from at least two independent people according to policy before execution. For privileged actions, the goal is to prevent a single individual from using their privileges to self-create, self-approve, and complete a high-consequence change.

In the business logic protection module, dual control must be enforced through business invariants, states, object-level permissions, and transactions. Two UI buttons or two differently named accounts do not automatically constitute two independent controllers. The decision must also bind to the exact content and remain valid when the system applies the change.

This lesson uses the example of granting a temporary production deployment role. The same approach applies to security configuration changes, sensitive data exports, changing payout accounts, or high-risk administrative operations.

After this lesson, you will be able to:

- Distinguish dual control from multi-factor authentication and holding multiple roles.
- Identify who counts as the requester, approver, and beneficiary.
- Bind decisions to the exact privileged action and content version.
- Design the execution gate, retries, and revocation without losing independence.
- Test self-approval via alternate accounts, content modification, and direct admin paths.

## 1. One person with multiple permissions can create a bypass

Suppose an administrator is permitted to create grant requests and also belongs to the approval group. If the system only checks each endpoint independently:

```text
POST /privileged-grants              → has create permission: allowed
POST /privileged-grants/g-17/approve → has approve permission: allowed
POST /privileged-grants/g-17/execute → has execute permission: allowed
```

All three role checks may pass, yet the entire workflow remains controlled by one person. That person can grant privileged access to themselves or to an account they manage.

Even `requesterAccountId != approverAccountId` is insufficient if a staff member holds two accounts: an operational account and an administrative account. Switching accounts does not introduce a second controller.

The question to answer at the business level is:

> Is there sufficient independent participation under policy for the exact change about to be executed, and is there any path left for one individual to manufacture all of that evidence alone?

Dual control reduces the risk of one individual acting unilaterally or a single compromised account causing damage. It does not by itself prevent collusion between two people, compromise of both identities, or an approver clicking approve without inspecting the content.

## 2. How dual control differs from similar mechanisms

| Mechanism | What it proves | Limitation regarding dual control |
|---|---|---|
| Multi-factor authentication | One principal satisfied multiple authentication factors | May still be the exact same person |
| Two accounts | Two login identifiers exist | Both may belong to the same individual |
| Two roles | Two distinct permission sets exist | One person may hold both roles |
| Re-authenticating before action | The session has an appropriate assurance level | Does not introduce an independent approver |
| Independent requester and approver | Separation of responsibilities per policy | Requires binding to the exact action and blocking bypass paths |
| Two approvers besides requester | An extra level of consensus if policy requires it | Stronger requirement than the basic two-person model |

In this lesson's example, the two control roles are:

- **Maker**: the person who creates and submits the privilege grant proposal.
- **Checker**: the independent person who reviews that exact proposal.

The service executes the grant after conditions are met. That service must not be counted as a second person merely because it has its own service account.

If a system requires a creator, two approvers, and a separate operator, all of those conditions must be explicitly modeled. Never apply the same "two-person" label to rules with different headcounts and independence relationships.

## 3. Example: temporary production deployment privilege grant

Suppose an application manages proposals to grant `PROD_DEPLOYER` to a staff account within a specific project and environment. This role permits performing a defined set of deployment operations and must not be arbitrarily interpreted as all production administrative privileges.

Example policy:

1. The maker must be an authenticated individual user with request permissions within the project scope.
2. The checker must hold permission to approve this grant type on the exact project and environment.
3. The checker must not be the maker or anyone who modified material content of the proposal.
4. The checker must not be the beneficiary, including approving via another account.
5. One person may request access for themselves if policy permits, but still requires an independent checker.
6. The content must specify the exact target account, role, role definition version, and granted time window.
7. Approval has its own expiration; provisioning may only begin within the permitted window.
8. Each proposal and content version produces only one provisioning operation with a stable identifier.
9. The granted privilege must have an end time and appropriate expiration enforcement on the target system.

This path is intended for human staff accounts. When granting to a service principal, a dedicated policy is required to identify the controller or owner of that principal; never use an empty `personId` to bypass the beneficiary check.

Core invariants:

```text
checker.personId != maker.personId
checker.personId is not in the set of material content editors
checker.personId != beneficiary.personId

approvedSpec == executedSpec
approval is still valid at the execution-claim boundary
executed operation does not exceed approved scope or time window
```

These are conditions layered on top of object-level authorization. Two different people who both lack permissions on the target environment do not constitute a valid change.

## 4. Independent identities must come from a trusted source

An identity model may distinguish:

| Field | Meaning |
|---|---|
| `accountId` | Account or principal used for authentication |
| `personId` | Individual whom the organization identifies as owning the account |
| `tenantId` | Organizational scope of the identity relationship |
| `principalType` | Individual human user, service, or other principal type |
| Delegation context | Who is actually acting and on whose behalf, if applicable |

The server must obtain account–person relationships from a managed identity source, never taking `personId` from the request body. IDs must be stable within the policy scope; do not use mutable email addresses or display names to decide whether two people are different.

For example:

```text
person-21
  ├─ account-ops-21
  └─ account-admin-21

These two accounts are still one individual for dual control.
```

Shared accounts destroy the ability to prove which person fulfilled a control role. A bot receiving commands from a maker and calling the approve API also does not automatically create an independent checker.

For delegation or acting on behalf of others, store both the actual actor and the represented person. Policy must define which relationships break independence; never compare only an `effectiveUserId` field and ignore who controls the session.

If a required identity cannot be resolved or identity relationships conflict, never assume two accounts are different people to let the call through. Block the action per the error contract and fix the identity data first.

## 5. Approved content must precisely describe the privilege to grant

A proposal stating only "grant deployment access" is far too vague if a worker can pick the environment or role at execution time.

The snapshot must cover all scope-determining fields:

| Content | Risk if unbound |
|---|---|
| Tenant, project, and environment by canonical ID | Approved for staging but executed in production |
| Target account and beneficiary individual | Recipient swapped after approval |
| Role ID and permission definition version | Role name kept while underlying permissions expand |
| Start and end timestamps | Granted longer or extended on every retry |
| Action type | Using approval for one grant to delete or alter another policy |
| Justification and work scope when policy requires | Checker lacks basis to evaluate the action |
| Applicable policy version | Unable to explain which conditions and approval route were used |

The server normalizes and validates proposed data before sealing the snapshot. The checker must view that exact version; the executor must apply that exact approved version.

If the definition of `PROD_DEPLOYER` changes after approval, the system must have a clear rule: execute the immutable approved permission version if still supported, or require re-review. Never assume the same role name implies the same privilege scope.

A hash can assist with matching normalized content. A client-supplied hash does not prove approval exists. A snapshot ID is also only trustworthy when the underlying content cannot be silently mutated.

Distinguish three expirations:

```text
approvalValidUntil: until when the approval decision may still be used
executionDeadline: until when the execution claim may still be accepted
grantEndsAt: when the granted privilege itself expires
```

Do not infer that a still-valid approval extends the target privilege. On retry, preserve the approved absolute end time rather than recalculating "another 30 minutes from the latest attempt."

## 6. Workflow and trust boundaries

```mermaid
flowchart TD
    M["Maker: proposal within permitted scope"] --> S["Immutable snapshot & policy version"]
    S --> C["Checker: independent, authorized, views exact content"]
    C -->|Reject| R["End round, no privilege granted"]
    C -->|Approve| A["Persist approval evidence"]
    A --> G["Execution gate: check permissions, version, and validity"]
    G --> O["Write durable operationId & execution intent"]
    O --> E["Executor with narrow technical privilege"]
    E --> T["Target system enforces scope & duration"]
    T --> V["Confirm outcome, audit, and revoke on expiration"]
```

States may include:

| State | Protective meaning |
|---|---|
| `DRAFT` | Still editable per permissions; no grant evidence yet |
| `PENDING_APPROVAL` | Snapshot sealed, awaiting eligible checker |
| `APPROVED` | Decision exists for a specific snapshot; not yet equivalent to granted access |
| `EXECUTION_QUEUED` | Execution claim acquired and intent durably recorded |
| `EXECUTING` | Calling or awaiting response from target system |
| `APPLIED` | Evidence confirms change was applied |
| `REJECTED`, `EXPIRED`, `REVOKED` | Cannot spawn new execution attempts via normal paths |
| `RECONCILING` | External outcome unclear; reconciliation required |

Editing material content after submission must create a new version and invalidate dependent evidence per policy. If only `targetAccountId` changes while keeping `APPROVED`, dual control is effectively nullified.

The UI may suggest approvers, but the server must verify the chosen person has sufficient permission and independence. Clients must not pick a weaker approval route by changing `approverGroupId`.

## 7. APIs must not allow direct writes of approval evidence

Example proposal creation:

```http
POST /privileged-grants
Content-Type: application/json

{
  "projectId": "project-7",
  "environmentId": "env-prod-2",
  "targetAccountId": "account-ops-21",
  "roleId": "PROD_DEPLOYER",
  "requestedStartsAt": "2026-11-22T03:00:00Z",
  "requestedEndsAt": "2026-11-22T03:30:00Z",
  "justification": "Scheduled hotfix deployment"
}
```

This is the maker's proposal. The server verifies scope, looks up the target account, resolves the beneficiary individual, enforces time bounds, and locks the role version. Never accept `makerPersonId`, `beneficiaryPersonId`, or `approved=true` as truth from the body.

The checker submits a separate command:

```http
POST /privileged-grants/g-17/approve
Idempotency-Key: approve-g17-revision3-01
Content-Type: application/json

{
  "expectedRequestVersion": 8,
  "expectedSpecRevision": 3,
  "comment": "Verified work scope and grant window"
}
```

The server obtains the checker's identity from the authenticated session and checks object-level permissions. If re-authentication or higher assurance is required, that is an additional condition, not a replacement for verifying the checker differs from the maker and beneficiary.

The approve command must not accept bundled changes to the role, target account, or time window. If the checker wants to change material fields, the system must treat that as a content edit and re-evaluate independence and the approval round, never editing and approving a different version simultaneously.

## 8. Java illustration: checking independence and content binding

The following code checks part of the invariants over server-loaded and verified data. The records are internal domain models, not DTOs for clients to fabricate evidence. The example uses Java 16+ records.

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

record GrantSpec(
        UUID requestId,
        UUID tenantId,
        UUID projectId,
        UUID environmentId,
        long revision,
        UUID targetAccountId,
        UUID beneficiaryPersonId,
        String roleId,
        long roleDefinitionVersion,
        Instant startsAt,
        Instant endsAt) {
}

record ApprovalWitness(
        UUID checkerPersonId,
        GrantSpec approvedSpec,
        Instant validUntil) {
}

final class DualControlPolicy {
    private DualControlPolicy() {
    }

    static void requireIndependentApproval(
            GrantSpec current,
            UUID makerPersonId,
            Set<UUID> materialEditorPersonIds,
            ApprovalWitness witness,
            Instant now) {
        Objects.requireNonNull(current);
        Objects.requireNonNull(makerPersonId);
        Objects.requireNonNull(witness);
        Objects.requireNonNull(now);

        Set<UUID> editors = Set.copyOf(materialEditorPersonIds);
        UUID checker = Objects.requireNonNull(witness.checkerPersonId());
        UUID beneficiary = Objects.requireNonNull(
                current.beneficiaryPersonId());

        require(!checker.equals(makerPersonId),
                "MAKER_CANNOT_CHECK");
        require(!editors.contains(checker),
                "MATERIAL_EDITOR_CANNOT_CHECK");
        require(!checker.equals(beneficiary),
                "BENEFICIARY_CANNOT_CHECK");
        require(current.equals(witness.approvedSpec()),
                "APPROVED_SPEC_MISMATCH");
        require(current.startsAt().isBefore(current.endsAt()),
                "INVALID_GRANT_WINDOW");
        require(now.isBefore(witness.validUntil()),
                "APPROVAL_EXPIRED");
        require(now.isBefore(current.endsAt()),
                "GRANT_WINDOW_ENDED");
    }

    private static void require(boolean condition, String code) {
        if (!condition) {
            throw new IllegalStateException(code);
        }
    }
}
```

`GrantSpec` is immutable in this model. Comparing the entire record illustrates that an approval for a different account, environment, role, or time window cannot be used for the current content. In real implementations, you may compare a database-protected snapshot ID instead of repeating every field.

This function does not itself verify checker permissions, the source of identity links, round state, `executionDeadline`, or the executor's technical privileges. Nor does it decide whether provisioning may start ahead of `startsAt` for scheduling or only execute inside that window; that rule must be explicitly enforced by the execution gate and target system.

Required fields must be validated when constructing domain data. If evidence is missing or data conflicts, block the action; never catch all exceptions and default to approved.

## 9. Receiving approval inside a transaction

The decision-intake flow can execute as follows:

```text
BEGIN TRANSACTION
  claim idempotency key processing right
  load and protect current proposal, snapshot, and approval round
  check expectedRequestVersion and expectedSpecRevision
  verify state is still PENDING_APPROVAL
  verify checker has permission on the exact project and environment
  resolve human identity and representation links from trusted source
  verify independence from maker, editors, and beneficiary
  verify authentication assurance level and other policy guards
  record decision bound to snapshot and policy version
  transition state to APPROVED, increment version
  write audit, outbox if needed, and idempotency result
COMMIT
```

Unique constraints prevent duplicate decision writes for the same duty. Conditional updates or locks prevent a concurrent edit request from producing a modified version that still carries the old decision.

A committed approval is not proof that the action has been applied. If sending a notification email fails, retry notification from saved intent; never revert the proposal back to unapproved merely due to an email failure.

The example policy requires the checker to still hold sufficient permission when execution is claimed. Therefore, the execution gate must re-verify permission validity against an authoritative source and a defined consistency boundary. A stale cached membership copy may be insufficient if the system requires permission revocation to take immediate effect at that boundary.

## 10. The execution gate is where the execution claim is consumed

Before granting privileged access, check more than `status == APPROVED`:

```text
current snapshot matches approved snapshot
AND round and decision remain valid
AND maker, checker, and beneficiary satisfy independence conditions
AND checker and executing principal still hold appropriate permission scope
AND execution claim deadline has not passed
AND role definition has not changed contrary to policy
AND target account and environment remain valid
AND no existing execution precludes a new grant
AND current privilege state does not form a prohibited permission combination
```

The final condition is vital when two separate proposals could create a dangerous combination—for instance, the same person receiving two conflicting roles via two concurrent requests. Checking each proposal in isolation does not protect the recipient's combined privilege state.

The execution gate may need to protect the version of the target's privilege set or shared resource. Locking, conditional updates, or permission-decision sources must align with where privileges are actually stored and enforced.

In the local transaction, the system claims execution by generating a unique `operationId` for the proposal and revision, transitioning state appropriately, and writing to the outbox. That is when execution intent becomes durable.

```text
APPROVED
  → write operationId and execution intent in same transaction
  → EXECUTION_QUEUED
  → worker executes with the same operationId
```

Do not mark a token consumed and then write execution intent in an unrelated transaction. Crashing in between can drop a valid operation. Conversely, never allow multiple workers to spawn multiple new operations from the same approval.

## 11. External execution, retries, and ambiguous outcomes

When the target system is an external IAM service or deployment platform, application database transactions do not span external changes.

A protocol must specify:

- A stable operation identifier to recognize the same grant attempt.
- An immutable payload containing target account, scope, role, and approved end timestamp.
- A deadline until which the target system may still accept the operation, if supported by the protocol.
- Idempotency or reconciliation mechanisms to avoid duplicate grants or extensions.
- Evidence of application and handling when outcomes are unknown.

For example, a timeout after sending a request does not prove the privilege was not granted. Retries must continue the exact same operation, preserve the exact `grantEndsAt`, and check the real outcome; never create a fresh technical proposal whose lifetime starts over.

A stale message arriving after the deadline must not grant access simply because it was once validly queued. Executors and enforcement points need rules for late operations. If time bounds cannot be guaranteed on the target system, evaluate and handle that lag in the design rather than treating a local deadline as a full guarantee.

When receiving callbacks, match operation, snapshot, target account, scope, and outcome. Already-applied callbacks must be processed idempotently. Genuinely late success evidence must be recorded and reconciled; never discard it just to preserve a tidy but inaccurate status label.

## 12. Revocation before and after execution is claimed

Determine the exact point at which revocation can still stop side effects:

| Timing | Handling semantics |
|---|---|
| Pending approval | Cancel or reject round per policy; no operation created |
| Approved but not yet claimed for execution | May revoke approval via an update that excludes queuing |
| Queued or in flight | Requires stop protocol, operation check, and reconciliation; never assume no side effect |
| Already applied | Revoking granted access is a new business action |

Revocation and claiming execution must contend over authoritative data. If revocation wins, no new operation may be created from that approval. If the operation already crossed a point that cannot be halted instantaneously, return a status reflecting in-progress handling and track through to resolution.

Expiring at `grantEndsAt` must also be enforced wherever permissions are checked. A job marking status "expired" in the app is insufficient if the target system keeps accepting old roles or tokens.

The design must account for sessions, tokens, permission caches, and running tasks according to target-system semantics. Time-bounded entitlements, live permission checks, or supplemental revocation flows may be needed; never assume deleting a membership row immediately invalidates all issued credentials.

## 13. Blocking bypass paths and protecting the approval mechanism itself

Dual control fails if a direct provisioning path remains available to the same operator:

- An admin API accepting `approved=true` or allowing arbitrary `status` edits.
- A CLI, script, bulk tool, or pipeline holding credentials capable of self-granting privileges.
- A worker trusting messages without checking snapshot and operation.
- An administrator able to change the checker group to themselves and approve immediately.
- A person able to alter `personId` mappings so their two accounts look like two people.
- A role definition edit widening an already-approved privilege.

All execution paths must share the same safeguards or be funneled through an authoritative enforcement point. The executor needs technical privileges narrow enough for its assigned change type rather than an omnipotent admin key usable for any action.

Approval policies, reviewer groups, identity mappings, and executor credentials are part of the trust boundary. Sensitive changes to them require commensurate controls; if a maker can turn off policy and execute, the invariant is no longer guaranteed.

The application must also state its assurance scope clearly. If an external platform super-admin can bypass the entire service, adding an application workflow cannot control that path. Apply restrictions and processes at the layer holding real execution power, and monitor exceptions.

## 14. Emergencies and delegation must not become implicit self-approval

When a checker is unavailable, some systems fall back to letting the maker substitute or auto-approving on timeout. That immediately breaks the independence condition dual control demands.

A substitution policy may route the task to another authorized person while still performing all checks:

- Who is actually making the decision.
- Whether that person holds permission for this scope and action type.
- Whether any conflict exists with the maker, editors, or beneficiary.
- Whether delegation is valid and permitted for privileged actions.

If an emergency path exists, explicitly model its scope, activation criteria, duration, required permissions, auditing, and post-event review. Prefer preserving a two-person requirement when the emergency workflow is designed for it.

If the business intentionally permits one individual to act in an extraordinary situation, that is an exception outside normal dual-control guarantees. Exceptions must be identified and tracked; never report that two-person requirements were met merely because a service account participated.

An approval timeout must transition to pending, expired, or escalated per policy. It must never automatically produce an approval decision.

## 15. Testing independence, content binding, and object permissions

| Test case | Result to preserve |
|---|---|
| Two valid people process an exact proposal | Creates operation only for the exact snapshot and scope |
| Maker also holds checker role | Still cannot self-approve their own proposal |
| Maker uses another admin account sharing `personId` | Blocked as the same individual |
| Checker is the beneficiary via another account | Blocked by beneficiary identity |
| Material content editor switches to approving | Cannot act as independent checker under example policy |
| Two different people, checker outside project or tenant | Permission denied; no valid evidence created |
| Body self-declares a different `personId` | Does not alter server-resolved identity |
| Service account sends approve command itself | Not counted as a human checker on this path |
| Missing identity mapping | Not treated as an independent person by default |
| Caller selects a weaker approval group | Does not alter the authoritative approval route |

Content modification tests must include:

- Changing target account, project, or environment after approval.
- Keeping the role name while changing the underlying permission version or content.
- Extending `endsAt` or shifting start time during a retry.
- Reusing an approval from an old revision for a new revision.
- Using evidence of this role grant to request a different action type.
- Creating two separate proposals that form a prohibited privilege combination for the same recipient.

Do not assert only that the API returns an error. Verify no unintended operation, provisioning outbox entry, or target privilege change occurred.

## 16. Testing contention, retries, and administrative paths

| Scenario | Result to preserve |
|---|---|
| Content edit concurrent with approval | No new snapshot carries the old version's approval |
| Two workers claim the same approved proposal | Only one logical operation for the proposal and revision |
| Approve retry with same key after lost response | Returns old result; creates no new decision |
| Same key with changed revision or meaningful payload | Rejects key reuse for a different intent |
| Revocation concurrent with execution queuing | Outcome follows the defined decision boundary |
| Checker loses permission before execution claim | Blocked per validity policy at that moment |
| Crash after outbox commit but before calling target | Resumes the same operation; creates no new grant |
| Target system applied grant but response timed out | Reconciles or retries idempotently; does not extend duration |
| Stale message arrives after execution window | Does not grant access past approved expiration |
| Duplicate or mismatched callback operation | Never double-applied or attributed to another proposal |
| Credentials or policy config altered via another path | Controls at corresponding layer detect or block per design |
| Privilege expired while old session still exists | Actual behavior matches the system's documented expiration guarantee |

Transaction and contention tests must run against an appropriate storage and authorization mechanism. Mock repositories returning success do not prove execution claiming, version checks, or unique constraints work under concurrency.

Test coverage must span APIs, CLIs, pipelines, bulk operations, workers, and callbacks capable of creating the same privilege. Testing only the approval UI leaves direct admin paths as potential bypasses.

## 17. Auditing to prove what both parties controlled

A useful audit trail must link:

```text
requestId, snapshotId or revision, policy version
makerAccountId and makerPersonId
material content editors
checkerAccountId and checkerPersonId
delegation relationship if any, timestamps, and appropriate auth evidence
beneficiary account, project, environment, and role with version
approvalValidUntil, executionDeadline, and grantEndsAt
operationId, before/after state, and target-system outcome evidence
justification, correlation ID, and related revocation or expiration events
```

Never record "two people satisfied" via an opaque flag that cannot be traced back to identities and reviewed content. Distinguish blocked self-approval attempts, committed decisions, queued intents, and privileges actually applied.

Permission and identity data can be sensitive. Restrict audit viewers, retain necessary fields, and never log executor tokens, credentials, or secrets.

Signals worth monitoring include repeated alternate-account self-approval attempts, post-approval edits, expired messages, duplicate operations, and checker-group changes right before a privileged action. They aid investigation; the execution gate must still block violations at processing time.

## 18. Applying dual control to a privileged action

1. Identify the action, its consequences, and where the real power to apply changes resides.
2. Document who counts as maker, checker, beneficiary, and executor; define independence using trusted identities.
3. Fully specify the action snapshot: target object, scope, privileges, and time bounds.
4. Define object-level permissions, auth assurance levels, and validity checks required at approval and execution time.
5. Design the decision-intake transaction and execution-claim transaction with anti-duplication constraints.
6. Bind all retries and external outcomes to the same operation, preserving approved content and expirations.
7. Block direct provisioning paths and protect configs, identity mappings, and credentials that could defeat policy.
8. Design revocation, expiration, and emergency exceptions as explicit conditional actions.
9. Test single-person multi-account attempts, content tampering, contention, and operations across all admin paths.

Dual control has value when two independent people jointly govern a precisely defined change, and the system executes that change strictly within the approved scope. Identity, approval evidence, and the execution point must link into one verifiable decision chain.
