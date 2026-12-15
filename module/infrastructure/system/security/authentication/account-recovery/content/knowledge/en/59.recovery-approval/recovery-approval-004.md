# Approval separation of duties: separating duties when approving account recovery

## 1. Why does recovery need separation of duties?

An account recovery workflow can allow a requester to re-enroll MFA, replace a passkey, or regain access after losing an authentication device. If a single staff member can create a case, confirm evidence, approve it, and issue recovery capability on their own, the entire outcome depends on one person's decision. One mistake, one compromised admin session, or one insider act can become an account takeover vector.

**Separation of duties**, abbreviated SoD, is the division of conflicting responsibilities so that a single principal cannot unilaterally complete a sensitive chain of actions. In recovery approval, the common rule is that the requester/creator cannot self-approve. At higher risk levels, policy may require multiple independent people to concur or separate the executor as well.

In `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, SoD serves secure recovery when users lose passwords, MFA, passkeys, or authentication devices. It must operate alongside identity verification, risk evaluation, one-time tokens, anti-abuse controls, and session management. Two people clicking "Approve" does not turn weak identity evidence into strong evidence.

The goal of this topic is to design an approval decision that the system can explain and enforce: who may participate, which people must be independent, what exactly they approved, whether the decision remains valid, and who may activate recovery afterward.

## 2. Separate responsibilities before naming roles

Roles are useful only when they represent clear responsibilities. Start with business actions, and only then map them to application permissions.

| Responsibility | Task | What must be separated |
|---|---|---|
| Proposer | Opens case and proposes recovery scope | Cannot become an independent approver for that case |
| Verifier | Evaluates evidence via accepted methods | Cannot fabricate evidence and treat their own decision as an independent check |
| Approver | Approves or rejects a specific proposal | Must satisfy independence and authority checks on the target account |
| Executing actor or service | Activates the approved recovery capability | Cannot alter scope or supply missing approvals on its own |
| Auditor | Inspects history and signs of abuse | Read access to history does not include capability issuance |

Not every system needs five distinct people for five responsibilities. A policy may allow the proposer to also collect evidence while requiring a different person as approver. Privileged accounts may require an additional approver from security. Permitted combinations must appear in policy rather than being left to each employee's interpretation.

Splitting technical services also does not automatically create SoD. If one employee controls both the case-creation API and the approval API, two separate microservices still let them self-approve. Conversely, a single application can enforce SoD if it has the right identity model, policy, and state controls.

## 3. Independence must be counted by real principal, not by account count

One person may own a regular support account, an admin account, and a break-glass account. Counting those three usernames as three approvers defeats separation of duties.

The system should resolve to a **canonical principal identifier** whenever policy requires human-person independence. Operational accounts associated with the same human must be recognized as the same principal for conflict checks and quorum counting.

Cases that must be handled explicitly:

- Two admin accounts belonging to the same employee.
- One account delegated to act on behalf of another person.
- A service account executing commands at an employee's request.
- The target account belonging to the person proposing or approving recovery.
- A user who is simultaneously an administrator of the tenant containing the account to be recovered.

Both the acting identity and the represented identity may be relevant to conflict checks. Never let someone bypass "no self-approval" by switching to a secondary account or using impersonation.

Depending on policy, independence may also require different work groups or reporting lines. "Two different people" and "two people from two independent departments" are distinct requirements. If the second condition is required, the system must use authoritative group data rather than self-entered department labels.

Separation of duties reduces the risk of one person manipulating the entire flow; it does not eliminate collusion. Independent auditing, privilege limits, anomaly monitoring, and evidence quality remain necessary.

## 4. Approval policies must bind to risk and resources

No single approver count fits every recovery type. Policy should be selected server-side based on account type, requested action, tenant scope, and current risk level.

An illustrative matrix:

| Scenario | Illustrative approval requirement | Additional constraints |
|---|---|---|
| Regular user lost one factor | One approver other than the proposer | Valid evidence; replace only the specified factor |
| Tenant admin lost all factors | Two independent approvers from designated groups | Neither approver is the beneficiary; apply post-recovery restrictions |
| Account showing signs of compromise | Route to security review before granting capability | Do not activate merely because signature count is met |
| Support agent needs recovery themselves | Route to a different handler and approver | Secondary support account does not count as an independent person |

Numbers in the table are design examples, not compliance requirements applicable to every organization. What matters is that policy is published, versioned, and consistently enforced.

A conceptual configuration might look like:

```yaml
policyId: privileged-account-factor-recovery
policyVersion: 7
requiredDistinctApprovers: 2
minimumIndependentGroups: 2
requesterMayApprove: false
beneficiaryMayApprove: false
executorMayBeApprover: false
approvalMustMatchCaseVersion: true
freshAdminAuthenticationRequired: true
```

This configuration still requires defining who belongs to authorized groups, how principals are resolved, approval expiration, evidence rules, and execution behavior. A config file full of flags creates no control if APIs or background services ignore them.

Do not allow the requester to pass `requiredDistinctApprovers=1`, self-declare low risk, or swap the approver list with unauthorized users. Decision parameters must be computed or validated by the server from authoritative policy.

## 5. RBAC permits the action; SoD decides whether it is allowed on this case

An employee holding the `RECOVERY_APPROVER` role cannot necessarily approve every recovery case. Both action permission and resource-specific conditions must be checked.

For example, Lan is an approver for tenant A. Lan may approve a case in tenant A if no conflict exists. Lan must not approve a tenant B case, a case Lan created if policy forbids it, or recovery for Lan's own personal account.

Server-side conditions to evaluate can include:

1. Does the approver hold current authority for the tenant, account tier, and action type?
2. Has the approver completed sufficiently strong, fresh admin authentication and required step-up?
3. Does the approver match the proposer, beneficiary, or a principal in a prohibited delegation chain?
4. Is the case still in an approvable state and unexpired?
5. Does the scope displayed to the approver match the scope of the stored decision?
6. Does the decision satisfy distinct-person and distinct-group requirements?

Hiding the "Approve" button in the UI only helps user experience. The exact same authorization checks must exist in the API and other execution paths such as background jobs or admin tools. Clients must not send `isIndependent=true` and have the server trust it as an SoD check result.

Evidence viewing permissions also need scoping. Approvers must have enough information to evaluate, without automatically being allowed to download every identity document in the system. Verification outcomes and evidence references can be presented according to role permissions.

## 6. Approvers must approve a specific decision

Approving "case #42" without locking down its content is dangerous. The proposer could alter the target factor, token delivery channel, or target account after signatures have been collected.

A decision should bind at least the relevant components:

```text
tenantId + accountId + recoveryAction + targetFactorReferences
requestedCapability + approvedDeliveryChannelReference
caseVersion + evidenceVersion + policyVersion
maximumRecoveryExpiry + postRecoveryRestrictions
```

An immutable snapshot or a digest of canonicalized content can be used to identify the approved scope. A digest helps detect content changes; it does not replace authenticating the approver or protecting the approval record.

Approvers must see the business meaning: which factor is being replaced, what capability is granted, which channel receives the recovery capability, and what restrictions follow completion. A dialog merely reading "Approve recovery?" does not give enough context for an accountable decision.

If content affecting the decision changes, the case must increment its version and re-collect required approvals. Purely cosmetic changes may not require re-approval if policy clearly distinguishes them, but changing the account or token delivery channel must never be classified as "editing notes."

Approvals also expire. Evidence that was once valid does not remain valid forever. At activation time, the server must re-check risk, account state, approval validity, and conditions that could have changed.

## 7. Quorum: enough people does not guarantee enough eligibility

Quorum is the quantitative threshold required before a proposal can proceed. For recovery, counting `APPROVED` rows is insufficient.

A conceptual calculation:

```text
validApprovals = approvals for the exact case and version,
                 matching scope and policy,
                 unexpired and unrevoked,
                 performed by a currently authorized principal,
                 satisfying independence constraints

quorum = number of distinct canonical principals in validApprovals

eligible = quorum meets threshold
           AND required independent groups met per policy
           AND evidence remains valid
           AND no blocking condition exists
```

One person clicking repeatedly does not create extra votes. Two accounts belonging to the same person do not create two independent votes either. If policy requires someone from security, three people solely from support still fail eligibility.

Define what rejection means. Under one policy, any valid rejection closes the case and requires reopening with a new evaluation. Under another policy, rejection returns the case to needing additional information. Never silently turn a rejection vote into an abstention and keep soliciting signatures until enough approvals arrive.

Changing assigned reviewers, withdrawing votes, or losing permissions must update quorum eligibility under current policy. Signature history must be retained; never delete old records as though the decision never existed.

## 8. Java example: checking independent approvals

The following code illustrates filtering approvals and counting canonical principals. It is a pure decision gate and does not update state or issue tokens. Fields such as `currentlyAuthorized`, `canonicalPersonId`, and `independenceGroup` must be verified server-side from authoritative sources, never taken directly from the approver's request.

To focus on SoD, the example assumes all required IDs have been checked for non-nullness, `scopeDigest` covers the sensitive fields noted earlier, and each person belongs to a policy-defined independence group. Systems with complex group relationships require a richer policy evaluator.

```java
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class RecoveryApprovalGate {
    public record CaseSnapshot(
            String tenantId,
            String caseId,
            long version,
            String scopeDigest,
            String policyVersion,
            Instant expiresAt,
            boolean evidenceValid,
            boolean blocked,
            Set<String> excludedPersonIds) {
        public CaseSnapshot {
            excludedPersonIds = Set.copyOf(excludedPersonIds);
        }
    }

    public record Policy(int requiredPeople, int requiredGroups) {}

    public record Approval(
            String tenantId,
            String caseId,
            long caseVersion,
            String scopeDigest,
            String policyVersion,
            String canonicalPersonId,
            String independenceGroup,
            Instant approvedAt,
            Instant expiresAt,
            boolean revoked,
            boolean currentlyAuthorized,
            boolean requiredAuthenticationSatisfied) {}

    public record Decision(
            boolean eligible, int people, int groups, String reason) {}

    public static Decision evaluate(
            CaseSnapshot recoveryCase,
            Policy policy,
            List<Approval> approvals,
            Instant now) {
        Objects.requireNonNull(recoveryCase);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(approvals);
        Objects.requireNonNull(now);

        if (policy.requiredPeople() < 1 || policy.requiredGroups() < 1
                || policy.requiredGroups() > policy.requiredPeople()) {
            return new Decision(false, 0, 0, "INVALID_POLICY");
        }
        if (recoveryCase.blocked() || !recoveryCase.evidenceValid()
                || recoveryCase.expiresAt() == null
                || !now.isBefore(recoveryCase.expiresAt())) {
            return new Decision(false, 0, 0, "CASE_NOT_ELIGIBLE");
        }

        Set<String> people = new HashSet<>();
        Set<String> groups = new HashSet<>();

        for (Approval approval : approvals) {
            boolean boundToCase =
                    recoveryCase.tenantId().equals(approval.tenantId())
                    && recoveryCase.caseId().equals(approval.caseId())
                    && recoveryCase.version() == approval.caseVersion()
                    && recoveryCase.scopeDigest().equals(approval.scopeDigest())
                    && recoveryCase.policyVersion().equals(approval.policyVersion());

            boolean valid = boundToCase && !approval.revoked()
                    && approval.currentlyAuthorized()
                    && approval.requiredAuthenticationSatisfied()
                    && approval.approvedAt() != null
                    && !approval.approvedAt().isAfter(now)
                    && approval.expiresAt() != null
                    && now.isBefore(approval.expiresAt())
                    && !recoveryCase.excludedPersonIds()
                            .contains(approval.canonicalPersonId());

            if (valid && people.add(approval.canonicalPersonId())) {
                groups.add(approval.independenceGroup());
            }
        }

        boolean eligible = people.size() >= policy.requiredPeople()
                && groups.size() >= policy.requiredGroups();
        return new Decision(eligible, people.size(), groups.size(),
                eligible ? "QUORUM_MET" : "INDEPENDENT_APPROVALS_REQUIRED");
    }
}
```

`excludedPersonIds` must include the proposer, beneficiary, and conflicting principals defined by policy. If the executor must also be independent of approvers, the list checked at execution time must include the executor too. Recording each individual approval must apply the same rules to reject invalid actions immediately, rather than merely ignoring votes silently at the end of the flow.

The input list contains only approval decisions under evaluation; a blocking rejection must already be reflected in the case state before calling this function. In the example, `blocked=true` closes the decision gate.

Returning `eligible=true` only means the current snapshot meets evaluation criteria. It is not a credential to unlock the account and does not guarantee state remains valid after another transaction alters the case.

## 9. Concurrency control when recording votes and activating recovery

Separation of duties can be broken by race conditions even if every screen checks rules properly. For example, an approver is confirming version 8 while the proposer changes the token delivery channel and creates version 9. If the API simply writes `approved=true` onto the current case, a signature for the old version can be applied to the new content.

When recording an approval, the server must read and validate a consistent snapshot, and write only if version and scope still match. Appropriate locking or optimistic concurrency with version predicates can be used.

An illustrative data constraint:

```sql
CREATE UNIQUE INDEX uq_case_approver_version
ON recovery_approval (
    tenant_id,
    case_id,
    case_version,
    canonical_approver_person_id
);
```

This constraint helps prevent one person from being counted multiple times for the same version. It does not check whether the person holds authority, has conflicts, is still active, or completed step-up authentication. If the design stores approval events in an append-only log, an equivalent model is needed for active decisions while retaining change events in history.

Before activating recovery:

```text
BEGIN TRANSACTION
  lock or verify case version and account recovery state
  confirm case is not rejected, revoked, or expired
  read active scope, approvals, evidence, and policy
  re-verify permissions and independence conditions
  compute quorum on the exact snapshot
  transition APPROVED -> ACTIVATING exactly once
  issue restricted recovery capability
  write audit and outbox within the same transaction
COMMIT
```

Checking version solely on the case is insufficient if approval tables or account states can change independently. Protect the related dataset so that a vote withdrawal or case revocation cannot be missed during activation.

In systems with external identity or risk services, a local transaction cannot lock every source. The design must define how validity, version markers, or revocation signals are checked and how to deny when information is insufficient. Never cache old permissions indefinitely merely to reduce latency.

The activation point is a boundary that must be clearly defined: if revocation happens before valid activation, block it; if it happens after, the system must revoke the issued capability and address changes that may already have occurred. Never merely change the case label to `REVOKED` while leaving the token usable.

## 10. Approval is not execution; execution is not full login

At least three outcomes should be separated:

```mermaid
flowchart LR
    A[Case has sufficient evidence] --> B[Sufficient independent approvals]
    B --> C[Re-verify and activate]
    C --> D[Restricted recovery session]
    D --> E[Enroll and verify new factor]
    E --> F[Complete with session controls]
```

An approved case only allows the system to consider activation within the approved scope. The execution service must not turn `REPLACE_FACTOR` into "delete all factors," switch token delivery channels, or extend expiration.

When issuing a recovery capability, the server must bind it to the case and version, restrict its purpose, set an expiration, and enforce one-time use. Tokens should not be displayed to approvers or stored in support tickets. Approval permission must not include permission to consume the capability on the user's behalf.

The recovery session should only perform necessary operations such as enrolling a replacement factor and checking recovery status. It does not implicitly hold permissions to read private data, create API keys, change administrators, or execute sensitive transactions.

Upon completion, the system must also handle old factors, recovery codes, and sessions or tokens subject to revocation. Good approval does not compensate for leaving an attacker able to keep using a live refresh token. Post-recovery restrictions must be enforced via session and authorization policies, not merely via user notifications.

## 11. Loss of authority, delegation, and operational exceptions

### Approver loses authority before execution

A validly created approval remains a valid historical event. However, whether it still counts toward permitting execution depends on current policy. A conservative policy may require every approver to still hold authority at activation time; the Java example applies that choice.

If an organization wishes to preserve validity of certain approvals across staffing changes, this must be explicitly specified along with rules for incident-driven revocation. Never let behavior depend accidentally on role-cache TTL.

### Delegated approvers

Delegations need explicit scope, expiration, and principals. Never treat a delegate as an additional independent person if the same person still controls both decisions. Auditing must preserve both the acting actor and the principal they represented.

### Not enough approvers on shift

Insufficient quorum is an operational condition requiring coordination, not a reason to silently lower thresholds. The system can route to a policy-permitted backup group or queue the request. Emergency access requires a pre-designed break-glass workflow with privilege limits, expiration, and proper independent logging.

Post-hoc auditing is useful for emergency paths, but post-hoc review does not turn a self-approval into normal SoD compliance. Exceptions must be recorded under their proper name and authority.

### Automated services participating in decisions

A risk system may provide blocking conditions or recommendations. If policy requires two human approvers, two service accounts or two runs of the same evaluator must not count as two people. Where policy allows automated approval, the principal type and accountability for the decision must be modeled separately.

## 12. Auditing: proving independence and scope

Storing only the final `approvedBy` loses information about the initial proposal, withdrawn votes, per-version scope, and rejections. Auditing should preserve the event chain to reconstruct decisions.

Useful fields include:

- Case, target account, tenant, action, and requested factor.
- Case version, evidence version, policy version, and scope snapshot reference.
- Operating account, canonical principal, and represented principal if any.
- Role or independence group used to evaluate authority at decision time.
- Outcome—approval, rejection, withdrawal, or expiration—with reason codes.
- SoD check results, timestamps, and admin authentication context references.
- Executing actor, issued capability reference, and related revocation results.

Do not write token secrets, MFA secrets, passwords, backup codes, or full identity documents into logs. Evidence references should suffice for investigation while allowing only authorized personnel to access raw source data.

Business and audit events must be persisted reliably to avoid "recovery activated without approval history." Forwarding logs or notifications to other systems can use an outbox and idempotent consumers; consistency at the decision point must still be protected.

Monitoring can spot pairs of employees repeatedly approving each other, abnormally short review times, multiple recoveries for privileged accounts, or one person using multiple accounts on the same case. These are investigative signals to interpret in context, not automatic conclusions of collusion in every case.

## 13. End-to-end example: recovering a tenant administrator

Hung is a tenant A administrator who lost his authentication devices. Support agent Mai opens a case proposing factor re-enrollment after collecting evidence per policy. Because the account holds administrative privileges, policy requires two independent approvers including a security representative, and forbids the proposer or beneficiary from acting as an approver.

Lan from an authorized support group and Phuc from the security team inspect the exact same case snapshot. Each completes required admin authentication and submits a decision. The system stores the canonical principal ID, independence group, scope version, and expiration for each approval.

If Mai signs in with another admin account and tries to approve, the request is blocked because it resolves to the same principal who proposed it. If Lan submits twice, the system counts only one person. If someone in tenant B tries to approve by changing `caseId`, resource-level authorization rejects the action.

After two approvals, Mai discovers the recovery delivery channel was entered incorrectly and edits the case. The system creates a new version; signatures for the old version cannot be used for the new scope. Lan and Phuc must review the change and decide on the new snapshot.

Once eligible again, the service re-checks permissions, evidence, risk, and quorum before issuing the capability once. Hung receives only a restricted recovery session to enroll and verify a new factor. Completion also handles old factors, revocable sessions, and post-recovery restrictions per policy.

If Phuc withdraws approval before activation time, quorum is no longer met and the flow must stop in a state awaiting approval. If revocation occurs after capability issuance, the system must invalidate the live capability and handle resulting effects; simply updating the signature count on screen is insufficient.

## 14. Common design mistakes

| Mistake | Why it fails SoD objectives | Proper design |
|---|---|---|
| Comparing only account usernames | One person can hold multiple accounts | Resolve canonical principals and delegation relationships |
| Only hiding the self-approve button | APIs or other tools can still be called | Enforce policy server-side on all write paths |
| Counting all `APPROVED` records | Includes duplicates, expired votes, or wrong versions | Filter valid conditions first, then count distinct humans |
| Approving by `caseId` while content is mutable | Old signatures can authorize new requests | Bind scope and version; require re-approval when needed |
| System-wide approver roles | Authorized in one tenant affects another | Check permissions per resource and tenant |
| Skipping risk once quorum is met | Approvers do not replace identity controls | Keep evidence and risk gates as independent checks |
| Revoking approval while keeping tokens alive | Recovery capability can still be used | Bind capability validity to revocation state |
| Using a service account as second vote | Same control source counted twice | Distinguish humans, services, and policy rules |
| Letting support lower thresholds when busy | Exceptions become routine bypass paths | Use queues and predefined emergency procedures |

Separation of duties is meaningful only when the system actually blocks chains of actions controlled by a single principal while preserving the exact scope evaluated by independent people. Workflow quality rests on linking identity, resource permissions, evidence, case versions, still-valid decisions, and controlled execution.
