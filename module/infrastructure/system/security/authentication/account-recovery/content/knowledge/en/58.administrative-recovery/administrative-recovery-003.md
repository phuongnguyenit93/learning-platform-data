# Administrator dual control in account recovery

## 1. Why should a single administrator not complete recovery alone?

Account recovery can change who holds access without requiring presentation of all old authentication factors. When a user loses their password, MFA, passkey, or authentication device, administrators may be permitted to open an alternative recovery path. This authority must be tightly controlled because it can become a bypass for account takeover.

A deceived support agent may accept weak evidence. A stolen administrative session may be used to remove MFA. An insider administrator may change the code-delivery address themselves and take over an account. If the same person can intake the request, evaluate evidence, approve, and execute, every layer of verification sits behind a single point of failure.

**Administrator dual control** requires at least two independent administrative subjects to participate in the decision for a sensitive operation. For account recovery, the goal is to prevent a single person or a single administrative identity from unilaterally creating full recovery access.

Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this mechanism complements risk assessment, identity verification, single-use tokens, abuse prevention, and session controls. It does not replace those mechanisms. Two people both approving a request backed by forged evidence can still result in an account takeover.

A typical execution condition is:

```text
Executed =
    identity evidence is still valid
    AND risk assessment permits
    AND sufficient independent approvers per policy
    AND all approvals bind to the exact request version
    AND administrative permissions remain valid at execution time
    AND not expired, not cancelled, and never previously consumed
```

## 2. Dual control and separation of duties

The two concepts are related but not identical:

- **Dual control** requires multiple subjects to jointly authorize an action.
- **Separation of duties** divides tasks so that one subject does not control the entire processing chain.

A simple model is **maker–checker**: one person creates a recovery proposal, and another reviews and approves that proposal. However, whether the first person counts toward the approval vote count must be explicitly defined. “Two people participated” does not mean “two independent approvals.”

For example, a policy might require:

| Role | Responsibility | Limits |
| --- | --- | --- |
| Requester | Create case, collect evidence, propose scope | Cannot approve their own proposal |
| Approver A | Review evidence and decide if the proposal is justified | Must differ from the requester and the target account owner |
| Approver B | Independently verify risk, scope, and recovery conditions | Must differ from A; may belong to a different control group per policy |
| Execution service | Apply the exact authorized action | Cannot add actions or change the target account |

The model above has a requester plus two approvers, thus requiring three people. Another organization might use maker–checker with just two people for a lower-risk operation. Do not share a single “dual control” label and leave each UI to interpret the required headcount on its own.

Policy must specify the headcount, relationships between roles, eligible votes, and independence conditions. For example:

```text
Illustrative policy: RESET_LOST_MFA
  requester cannot be an approver
  target account owner cannot be an approver
  requires 2 distinct approvers by person_id
  one approver belongs to Recovery Operations
  one approver belongs to Security Operations
  both must hold permissions on the exact target tenant and account type
  executed by service, not arbitrarily executed from the admin browser
```

These thresholds are design examples, not mandatory values for every system. Privileged accounts or accounts capable of managing multiple tenants may require stricter workflows.

## 3. Independence must be based on human identity, not just login accounts

Checking `approverA.userId != approverB.userId` is insufficient. One person may own both a standard support account and a privileged administrative account. Two service accounts may also share a secret or be under the control of the same person.

Systems should use a stable human identifier from the identity management system, such as `person_id`, alongside the login principal identifier. Do not use email as the unique key because emails can change or be reassigned. Data about owners, roles, and administrative domains must be protected from modification by the person requesting approval.

Independence conditions may include:

- Two votes belong to two different `person_id` values.
- The requester cannot switch to another account of their own to approve.
- The target account owner cannot self-approve recovery of that account.
- An approver cannot self-grant permissions to satisfy the policy of the same request.
- Certain operations require approvers from two different teams or administrative domains.
- Shared accounts must not count as an individually accountable vote.

Two people cannot be proven independent simply because they use two IP addresses. Two people in the same office may legitimately share an IP; an attacker can also use multiple IPs. Device, session, and network signals support risk assessment rather than replacing identity and authorization.

Dual control raises the cost of unilateral abuse, but it does not eliminate collusion or simultaneous compromise of two administrative identities. Therefore, monitoring, least privilege, independent permission governance, and tamper-evident logs remain necessary.

## 4. Approve an immutable proposal, not a generic ticket

An “Approve recovery” button attached to a ticket whose content can be freely edited is dangerous. An approver may see a proposal to remove one lost MFA factor, only for the requester to later change it to deleting all MFA factors and changing the primary email.

Create a **recovery proposal snapshot** containing at least:

| Data group | Example |
| --- | --- |
| Target | Tenant, stable account ID, account type |
| Action | Revoke lost factor; issue session solely for MFA re-enrollment |
| Limits | No email change; no admin privilege grant; no full-access session creation |
| Evidence | Verification case reference, outcome, timestamp, and validity window |
| Risk | Assessment outcome, version, and conditions requiring resolution |
| Policy | ID, version, and approver requirements |
| Lifecycle | Request ID, proposal version, expiration timestamp |
| Post-processing | Which sessions to revoke, which channels to notify |

Approval must bind to `request_id`, proposal version, and a content fingerprint produced via consistent serialization. A hash helps detect modified content when stored and verified properly; a hash by itself does not prove who approved. Approver identity, authentication, authorization, and server-side records remain foundational.

Whenever a security-relevant change occurs—target account, action, recovery channel, scope, evidence, risk, or applicable policy—create a new snapshot and require re-approval. Administrative notes that do not affect the decision can be managed separately so they do not inadvertently alter the snapshot.

Each decision record should reflect the approver, human identity, approved snapshot, outcome, timestamp, validity window, and reference to the step-up authentication event. Do not accept a browser-declared `approved=true` flag as proof of approval.

## 5. Processing flow from intake to execution

```mermaid
flowchart TD
    A[Intake request] --> B[Verify identity and assess risk]
    B --> C[Create scoped proposal snapshot]
    C --> D[Collect independent approvals]
    D --> E{Current conditions met?}
    E -->|Not yet| D
    E -->|Rejected or expired| X[Close or recreate request per policy]
    E -->|Met| F[Consume single-use execution authority]
    F --> G[Apply exact recovery plan]
    G --> H[Revoke sessions and notify per plan]
    H --> I[Record outcome and close case]
```

### Step 1: Intake and triage

Bind the request to the target account and tenant using server-side identifiers. Classify whether it is a lost password, lost MFA, lost passkey, lost device, or simultaneous loss of multiple factors. Identify the account's privilege level and related anomalous activity.

Someone contacting via support desk is not yet treated as the account owner simply for providing the right name, email, or employee ID. Such data can often be collected from public sources or other data breaches.

### Step 2: Verification and proposal creation

Collect evidence via policy-permitted channels. Record outcomes and provenance rather than copying secrets into the ticket. If a callback is needed, use an independently verified channel rather than defaulting to a phone number just supplied by the caller.

The proposal should grant the smallest capability sufficient for recovery. For example: revoke the lost MFA factor and issue a restricted session to enroll a new factor. Do not bundle email changes, deleting all passkeys, and bypassing all checks just to move faster.

### Step 3: Independent review and approval

Each approver views the same snapshot from the authoritative system. The UI should clearly display the target account, privilege level, actions, consequences, verified evidence, and unresolved risk signals.

Require appropriate step-up authentication before sensitive decisions. An administrative login session lasting several hours is not automatically proof of current presence. The server checks authentication freshness and binds the authentication event to the decision, rather than trusting a timestamp sent by the client.

Approvers need the ability to reject or request additional evidence. Policy must specify how rejections, vote withdrawals, and approver changes are handled. A simple design is that rejection terminates the current snapshot; to reconsider, a new proposal linked to the old case is created.

### Step 4: Re-check immediately before execution

Having enough votes earlier does not guarantee current eligibility. An approver may have had permissions revoked, the request may have expired, or the system may have detected signs of account compromise.

At the execution point, re-verify request status, snapshot, currently accepted policy version, evidence validity, risk, and permissions of the actors counted as votes. If policy changes such that the proposal no longer complies, route back through review; do not use an old version to circumvent new requirements.

### Step 5: Execution and post-processing

The execution service accepts only the finalized plan and server-issued execution authority. It does not accept arbitrary extra parameters like `disableAllSecurity=true` from the admin portal after approval completes.

After applying changes, handle session revocation, invalidation of old recovery tokens, and notifications per policy. Clearly distinguish “recovery operation applied” from “all notifications sent successfully” so an email provider error does not cause the system to rerun factor resetting.

## 6. Data model and invariants

A design may use the following entities:

```text
RecoveryRequest
  request_id, tenant_id, target_account_id
  requester_principal_id, requester_person_id
  proposal_version, proposal_digest, policy_version
  evidence_reference, risk_reference, expires_at, state

RecoveryApproval
  request_id, proposal_version, proposal_digest
  approver_principal_id, approver_person_id
  decision, decided_at, expires_at, authentication_event_id

RecoveryExecution
  execution_id, request_id, proposal_version, proposal_digest
  idempotency_key, state, started_at, completed_at

RecoveryAuditEvent
  event_id, request_id, actor_id, action, outcome, occurred_at
  proposal_version, execution_id, reason_code
```

Evidence references should not let everyone arbitrarily read full documents or personal data. Separate evidence-viewing permissions, approval permissions, and execution permissions on a need-to-know basis.

Invariants that must be enforced server-side:

1. Only votes matching the exact current snapshot are counted.
2. One person contributes at most one vote per snapshot, even when using multiple principals.
3. Anyone excluded by policy cannot contribute a vote.
4. Approvers must still hold permissions on the exact tenant, account, and action at execution time.
5. Enough votes cannot compensate for expired evidence or unacceptable risk.
6. Each accepted proposal produces at most one effective execution outcome per contract.
7. Old decisions are preserved for traceability rather than being edited directly into new decisions.

A unique constraint on `(request_id, proposal_version, approver_person_id)` helps prevent double counting. However, this database constraint does not itself check permissions, independence, or expiration; those conditions still need to be evaluated.

If decision changes are allowed, use separate decision and withdrawal events, then derive effective decisions under clear rules. Do not simply count all `APPROVE` rows in history.

## 7. Avoiding the gap between check and execution

A common flaw is checking that two votes exist in API A, returning `canExecute=true` to the client, and then having API B execute based on that flag. Between the two calls, the snapshot may have changed or a vote may have been withdrawn. This is the **time of check to time of use** problem, commonly abbreviated as TOCTOU.

With data in the same transactional database, the conceptual flow may be:

```text
BEGIN TRANSACTION
  lock the request record and snapshot under consideration
  read effective decisions under the same synchronization convention
  re-check policy, evidence, risk, permissions, and independence
  if ineligible: deny
  consume execution authority for the exact request + snapshot
  write the fixed execution plan with deduplication key
  write outbox event for the execution service to receive the plan
COMMIT
```

Every path that writes decisions, cancels requests, or changes snapshots must follow the same synchronization mechanism so changes cannot slip in against check results. Locking the request row only works if related operations actually coordinate with that lock. Locks, version checks, or appropriate isolation levels can be used; do not assume a single `SELECT` solves all concurrency races.

If administrative permissions come from an external system, a local database transaction cannot lock that external state. The design must clearly specify permission data freshness, revocation effective timing, and how to handle unavailability of the authority source. If mandatory conditions cannot be verified, do not issue new execution authority.

With a separate execution service, an outbox supports reliable plan delivery, though events may be redelivered multiple times. The receiver must deduplicate and accept only plans matching the snapshot. Do not claim “exactly once” across multiple systems solely because an outbox row was used.

When execution encounters a timeout, use `execution_id` to query the outcome or resume the accepted plan. Do not create a new recovery authority simply because the caller missed a response. If part of the plan has already been applied, clearly record what completed and execute controlled remediation; do not silently undo security or bypass approval.

## 8. Example independence check in Java

The snippet below illustrates only checking whether two selected individuals are independent under a two-approver policy. It is not the entire approval engine. Records must be loaded from server-side sources, not constructed directly from client-sent JSON.

```java
import java.util.Set;
import java.util.UUID;

record RecoveryProposal(
        UUID requesterPersonId,
        UUID targetOwnerPersonId) {
}

record ApprovalActor(
        UUID principalId,
        UUID personId,
        Set<String> approvalDomains) {
}

final class IndependentApprovers {
    static boolean eligiblePair(
            RecoveryProposal proposal,
            ApprovalActor first,
            ApprovalActor second) {

        if (proposal == null || first == null || second == null
                || proposal.requesterPersonId() == null
                || proposal.targetOwnerPersonId() == null
                || first.principalId() == null
                || second.principalId() == null
                || first.personId() == null
                || second.personId() == null
                || first.approvalDomains() == null
                || second.approvalDomains() == null) {
            return false;
        }

        if (first.principalId().equals(second.principalId())
                || first.personId().equals(second.personId())) {
            return false;
        }

        Set<UUID> excludedPeople = Set.copyOf(
                java.util.List.of(
                        proposal.requesterPersonId(),
                        proposal.targetOwnerPersonId()));

        if (excludedPeople.contains(first.personId())
                || excludedPeople.contains(second.personId())) {
            return false;
        }

        return coversRequiredDomains(first, second)
                || coversRequiredDomains(second, first);
    }

    private static boolean coversRequiredDomains(
            ApprovalActor operations,
            ApprovalActor security) {
        return operations.approvalDomains().contains("RECOVERY_OPERATIONS")
                && security.approvalDomains().contains("SECURITY_OPERATIONS");
    }
}
```

Notably, both principals and humans are compared, while excluding the proposer and target account owner. Domains are sourced from an authoritative authorization store. For non-personal accounts or accounts with multiple responsible owners, dedicated identification and exclusion policies are required; do not skip checks simply for lacking a simple `person_id`.

A `true` result in the example above only states that the pair satisfies part of the independence condition. Before execution, the system must still verify that the decisions are approvals, signatures or decision records are valid per architecture, snapshots match, expiration has not passed, step-up authentication is valid, current permissions hold, and evidence and risk checks pass. Do not use this method alone to unlock an account.

## 9. Recovery scope and session controls

A good approval permits a specific action, has an expiration time, and cannot be reused for another purpose. A recovery grant can be designed bound to:

```text
request_id + proposal_version + target_account_id
allowed_actions + audience + expires_at + single_use_identifier
```

If the grant is a self-contained token, verifying token integrity is not enough to guarantee single-use. Server-side state or an equivalent consumption mechanism is required to reject replay, while supporting grant revocation per policy.

Approvers do not need to see the user's new password, MFA codes, or recovery tokens. If staff can read the token and use it to sign in on the user's behalf, dual control at the approval stage will not prevent subsequent abuse.

A restricted recovery session may only be allowed to enroll the approved replacement authentication factor. It should not automatically permit reading sensitive data, changing email, creating API keys, or granting permissions. Once the user completes enrollment, invalidate the recovery session and require authentication per policy to open a normal session.

Session revocation must cover web sessions, refresh tokens, and related access credentials according to the incident scope. Already-issued access tokens may not immediately become invalid if services only verify signatures and expiration. The architecture must have a way to enforce revocation requests, such as checking session version or centralized state when needed; a “revoke all” button in the UI does not itself prove that revocation occurred.

## 10. Notifications, evidence, and logging

Notifications help the account owner detect unauthorized recovery, but they are not themselves identity evidence. Send notifications via registered and policy-permitted channels, taking into account the possibility that the channel is compromised. Do not switch the notification channel to an address just supplied by the caller and treat successful delivery as a sign of safety.

Logs must be sufficient to answer:

- Who created the request, who verified, and who approved?
- Which human individuals did those identities belong to at the time of the decision?
- Which snapshot did they view and approve?
- Based on which evidence, risk level, and policy?
- What action did the service execute, and with what outcome?
- When were sessions or tokens invalidated, and were notifications sent or resent?

Log denied events as well: self-approval, duplicate-person votes, mismatched snapshots, expired permissions, and duplicate executions. Use structured reason codes for investigation rather than logging a generic “recovery failed” line.

Do not log passwords, OTPs, full tokens, or raw identity documents in operational logs. Separate access-controlled evidence records from audit events using appropriate references. Logs should be shipped where recovery operators cannot arbitrarily modify or delete them, with retention periods set by data policy.

## 11. Emergencies or missing approvers

Emergencies should not be represented by a checkbox that bypasses all checks. If the same administrator can select `emergency=true` to self-complete, the system still has a single-control path.

Exception workflows must be designed in advance: trigger scenarios, authorized personnel, maximum actions, duration, backup contact channels, and recording mechanisms. An on-call approver pool or a two-person procedure over a verified backup channel can be maintained. Post-incident review is an additional layer, not equivalent to independent pre-execution approval.

If the organization accepts a single-person exception in an extraordinary situation, it must explicitly label it as an exception that reduces dual-control assurance. Do not describe it as maintaining the two-person model. Restrict accounts, permissions, duration, and reusability according to pre-approved risk governance decisions.

When no valid exception workflow exists, keep the request pending or fail safely. Do not unilaterally lower the vote threshold because a shift ended, the identity system lost connectivity, or someone claiming to be leadership applied pressure.

## 12. Designs that easily create a false sense of security

| Design | Problem | Proper handling |
| --- | --- | --- |
| Two accounts of the same employee both approve | Only one person controls the decision | Check `person_id` and ownership relationships |
| Requester self-approves under a different role | UI role split without real separation | Exclude server-side by human identity |
| Approve ticket then edit actions | Decision no longer bound to viewed content | Immutable snapshot and re-approval upon changes |
| Simply counting `APPROVE` rows | Counts duplicate, stale, or withdrawn votes | Compute effective decisions per snapshot and person |
| Retaining votes of an admin whose rights were revoked | Permissions are no longer valid at time of use | Re-verify permissions before execution |
| Two votes overriding weak evidence | Multiple people legitimizing a mistake | Keep identity verification and risk gates separate |
| Check then let client call arbitrary reset | TOCTOU gap and scope expansion | Consume authority for fixed plan on server |
| Retry creates a new reset attempt | Side effects applied multiple times | Execution ID, deduplication lock, and outcome lookup |
| Staff viewing recovery token | Can take over account after approval | Deliver secrets via channels meant for the appropriate user |
| Unbounded emergency exceptions | Shortcut becomes the default workflow | Dedicated exception policy, narrow scope, and traceability |

## 13. End-to-end scenario

An employee loses their MFA phone and reports being unable to sign in. Support agent Lan creates a recovery request. The target account lacks administrative rights but accesses important internal data.

Lan completes the permitted evidence collection process and creates snapshot version 1: revoke only the lost factor, issue a short-lived session solely to enroll replacement MFA, handle related sessions per policy, and send notifications via verified channels. Lan is blocked from self-approving the snapshot she created.

Minh from Recovery Operations and Ha from Security Operations view the snapshot, inspect the evidence, complete step-up authentication, and independently approve. The server verifies they are two different people with permissions in the exact scope.

Before execution, the caller asks to redirect the token to a new personal email because they cannot access the old email. This is a channel change with direct risk impact. The system does not execute using the two prior votes. If the channel change is permitted by policy, additional verification, a new snapshot, and fresh decisions are required.

When the final valid snapshot becomes eligible, the service consumes execution authority once. If the connection drops after revoking MFA, the retry queries or resumes the existing execution rather than creating a second recovery attempt. The user completes replacement factor enrollment via the restricted session; logs link every decision and side effect to the same case.

The value of dual control lies in independent decisions being bound to the exact action and still checked at execution time. Merely adding two approval buttons to the UI without those bindings will not protect the account recovery path.
