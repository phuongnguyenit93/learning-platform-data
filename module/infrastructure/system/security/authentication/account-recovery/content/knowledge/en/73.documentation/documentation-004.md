# Recovery support runbook — Account recovery support runbook

## 1. Runbook objectives

A user contacts support because they lost their phone, no longer have MFA or a passkey, and need urgent account access. Support staff must know what to check, what they are permitted to do, and when to stop. If the guidance merely says "verify the user and reset," each agent may interpret "verify" differently.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, a recovery support runbook is the operational document guiding staff through lost password, authentication factor, or device cases while preserving identity verification, anti-abuse, single-use tokens, and session controls.

A good runbook does more than list actions. Every step must include:

- Starting conditions.
- Role authorized to execute.
- Facts to read from trusted sources.
- Permitted actions.
- Expected outcome.
- Handling branches when the outcome differs from expectations.
- Evidence to record before advancing steps.

This lesson belongs to the Documentation chapter. Role names, status codes, forms, and tools below are illustrative designs; they do not assert that the repository or existing systems implement those capabilities.

## 2. Document scope and boundaries

### 2.1. Runbooks guide operations; they do not invent verification policy

A runbook explains how to carry out an approved recovery policy. It does not grant staff authority to pick a weaker method when a requester fails to pass the process.

For example:

```text
Policy decides:
  Which evidence suffices for replacing MFA in this scenario?

Runbook decides how to operate:
  Where to open the case, which verification step to initiate,
  which outcome to read, and which role to escalate to?
```

If policy lacks an option for a situation, the operational state is awaiting policy review or unrecoverable under current policy. Never turn missing guidance into manual reset authority.

### 2.2. Support is not an MFA bypass path

OWASP emphasizes that MFA reset mechanisms are necessary for users who lose factors, yet must never become a path for attackers to bypass MFA and take over accounts. [Source: OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

In this lesson's design, the following actions are not valid shortcuts:

- Removing MFA because the caller knows the email and profile details.
- Accepting a sign-in screenshot as sole evidence.
- Sending challenges to a new phone number just provided by the claimant.
- Disabling attempt limits or waiting periods to close tickets faster.
- Editing the database directly to bypass the recovery state machine.

Factors like job title, a confident voice, or urgency do not replace evidence required by policy.

### 2.3. Separate documentation by reader access

| Document tier | Appropriate content | Should not contain |
| --- | --- | --- |
| Public guidance | How to open a request, steps users must prepare | Abuse detection thresholds and other accounts' data |
| Support runbook | Procedures, roles, how to read states, and escalation | Real secrets, real tokens, or shared credentials |
| Restricted specialist docs | Account protection tooling, investigation, and privileged actions | Hardcoded passwords or verification bypasses |

Never treat hiding procedures as the primary security measure. Execution rights must be enforced by the backend even if the requester knows operational steps.

## 3. Minimum governance structure for a runbook

### 3.1. Document control metadata

An operational runbook needs a header similar to:

```yaml
runbookId: recovery-support
documentVersion: example-v3
ownerRole: IdentityOperations
reviewerRoles:
  - SecurityOperations
  - SupportOperations
policyRef: recovery-policy-example-v8
toolContractRef: support-console-example-v5
audience: internal-support
reviewTrigger:
  - recovery-policy-change
  - support-tool-permission-change
  - recovery-incident
  - scheduled-review
```

These values are format examples, not configuration to write into the module.

A document stating `"periodic review"` without an owner is unlikely to stay updated. When policy or tooling changes, it must be clear who decides whether the document remains usable or whether a branch must be paused.

### 3.2. Pre-shift readiness conditions

Staff should only begin privileged operations when they have:

1. An individual staff account, appropriate authentication, and role-based permissions.
2. Tooling authorized for the exact environment and tenant.
3. A runbook version compatible with the active policy.
4. Current escalation directory and on-call recipients.
5. Working audit logging for mandatory actions.

If tooling does not display the required policy or revision, do not guess from notes on an old ticket. Escalate to the tool owner to determine a safe operational path.

In this design, recovery-mutating actions require durable auditing. If mandatory audit logging is unavailable, halt those actions and escalate an operational incident; never proceed while promising to backfill logs later.

### 3.3. Tool names must link to real resources in operations

This lesson uses functional names like `"view attempt status"`, `"create change plan"`, and `"reconcile command"`. They describe required capabilities.

A real runbook must link to exact approved tools, access permissions, and usage docs. Never publish mock commands or placeholder paths as if staff can run them immediately in production.

## 4. Roles and decision authority

| Illustrative role | Permitted actions | Escalate when |
| --- | --- | --- |
| Frontline support | Intake, guide to official flows, view role-masked data | Evidence decisions or sensitive changes are needed |
| Recovery specialist | Initiate permitted verification steps, prepare plans, reconcile state | Suspected takeover, disputes, or missing policy option |
| Authorized approver | Review plans and evidence within granted scope | Plan exceeds authority or requires incident investigation |
| Security team | Assess abuse signals, apply protective actions per response authority | Multi-system coordination or policy decisions are needed |
| IAM/recovery service | Verify conditions and execute scoped commands | Any mandatory condition is no longer true |

Do not use shared accounts across shifts. Audits must distinguish the intake agent, plan creator, approver, and executing service.

If an action requires two people, the requester and approver must be distinct subjects with appropriate permissions. Clicking twice by the same person does not constitute dual control.

Approvers must not substitute verification outcomes with `"I trust the caller."` Approval roles only hold meaning within active policy and current evidence.

An organization administrator likewise does not automatically become the owner of every member's personal account. Delegation authority must be defined, verified, and recorded separately.

## 5. State model helping staff track case progress

A support case differs from a recovery attempt. One case may track multiple attempts due to expirations or user restarts.

```mermaid
flowchart TD
    A[Intake case] --> B[Triage and read state]
    B --> C{Urgent protection signals?}
    C -->|Yes| D[Route to security and protect per authority]
    C -->|No| E[Select policy-approved recovery branch]
    D --> E
    E --> F[Verify via approved flow]
    F --> G{Current outcome eligible?}
    G -->|No| H[Await evidence or close per policy]
    G -->|Yes| I[Create change plan]
    I --> J[Approve if policy requires]
    J --> K[Execute scoped command]
    K --> L{Outcome determined?}
    L -->|Not yet| M[Reconcile; do not re-run blindly]
    M --> L
    L -->|Determined| N[Readback and verify postconditions]
    N --> O[Notify and close or hand off case]
```

This diagram is an orientation framework, not an assertion that every suspected case is allowed to proceed. An incident hold or denial decision may block mutation branches until handled with proper authority.

Illustrative case states:

| State | Meaning |
| --- | --- |
| `OPEN_TRIAGE` | Triaging; identity not yet concluded |
| `WAITING_VERIFICATION` | Awaiting verification flow outcome |
| `WAITING_REVIEW` | Requires designated role evaluation |
| `READY_FOR_CONTROLLED_CHANGE` | Ready to prepare or execute under current conditions |
| `EXECUTION_UNCERTAIN` | Command dispatched but outcome unclear |
| `POSTCHECK_REQUIRED` | Requires postcondition verification |
| `RESOLVED` | Defined case closure conditions met |
| `NOT_RECOVERABLE_UNDER_CURRENT_POLICY` | Insufficient conditions to recover under current policy |

Ticket status is not a capability. Flipping a ticket to `"approved"` must never automatically grant authority to replace authenticators.

## 6. Step 1 — Intake without confirming account ownership

### 6.1. Objective and minimum data

Frontline support creates the case, records what the requester reports, and establishes the support contact path.

Initial data may include:

```text
case_ref
received_at
support_channel
claimant_contact_ref
requested_action
reported_loss_type
suspected_unauthorized_change
existing_attempt_ref if any
assigned_support_actor
```

`claimant_contact_ref` is the requester's contact channel, not by default the account's recovery address. Do not substitute it for the registered address.

Before verification, the proper term is claimant or requester. Never set `verified_owner = true` because the person opened a ticket from a familiar-looking address.

### 6.2. Instruct against sharing secrets in conversation

Staff remind requesters never to send passwords, OTPs, recovery codes, TOTP seeds, device unlock PINs, or private keys into tickets/chat.

If secret-type evidence is accepted by policy, the user submits it inside the official verification flow. Staff read verification outcomes or decision references, not raw secret values.

Never ask to export a passkey private key or share device remote control just to `"help sign in."` Enrolling a new authenticator must proceed through appropriate interfaces and privileges.

### 6.3. Protect account information

Do not confirm to unauthorized callers which email exists, which number is the recovery address, or where the last sign-in occurred.

An initial reply template may be:

> We have received your request. Please use the official recovery flow to complete the appropriate steps. Do not send passwords or verification codes in this conversation.

This template must be tailored to the service. It does not replace notifications about required inputs or data in the actual verification flow.

## 7. Step 2 — Urgent triage and reading trusted state

### 7.1. Distinguish lost access from suspected compromise

Signals requiring security routing:

- User reports MFA or recovery address changes they did not request.
- Multiple competing cases or attempts on the same account.
- Request to immediately change password, recovery channel, and MFA method all at once.
- Tooling flags recent high-risk changes per policy.
- Widespread incident affecting delivery or verification flows.

These are signals to investigate, not conclusions about whether the requester is the account owner or an attacker.

An unverified urgent call can also be an attempt to lock a victim's account. Temporary protective actions before verification must follow loss-reporting policy and response authority, with scope and audit; never let frontline support permanently lock an account from one accusation alone.

### 7.2. Read a snapshot before deciding

Approved tooling should provide role-scoped facts:

| Fact | Purpose |
| --- | --- |
| Internal tenant and account reference | Establish exact scope |
| Attempt reference and state | Avoid acting on the wrong attempt |
| Current revision | Detect stale snapshots |
| Policy and version | Select the right procedure |
| Verification decision reference | Read outcome instead of secrets |
| Incident hold or waiting conditions | Know whether continuation is permitted |
| In-flight commands and latest results | Avoid duplicate operations |
| Viewable delivery status | Distinguish sent, delivered, and verified |

Do not broaden query scope based on client-declared values. Tooling must enforce tenant/account permissions on the backend.

Do not load entire verification dossiers just to view a status. When only an outcome is needed, use decisions and appropriate provenance.

### 7.3. Triage step outputs

Before moving to the next step, the case needs:

```text
triage_category
policy_ref
current_attempt_ref
current_revision
risk_review_required
assigned_owner
next_action
next_review_at if waiting
```

`"In progress"` without an owner or next action is insufficient for handoff.

## 8. Step 3 — Select an approved recovery branch

### 8.1. Support branch matrix

| Situation | Runbook handling direction | What must not be inferred |
| --- | --- | --- |
| Forgot password, holds another authenticator | Route to flow matching active policy | Every case requires removing MFA |
| Lost device, still holds backup method | Use approved backup-method verification flow | Knowing the delivery address alone suffices |
| Lost all required authenticators | Read configured recovery options for the account | Staff may invent a personal security question |
| Profile previously underwent identity proofing | May evaluate re-verification branch if policy allows | Any document with matching name binds to the account |
| No established identity linkage | Use recovery options actually supported by policy | Collecting new ID documents proves past ownership |
| Suspected account takeover | Route to security branch and independent checks | Password change alone strips all attacker access |
| Delivery or provider failure | Operational diagnosis and permitted fallback | May switch arbitrarily to claimant's new address |

There is no column for `"reset if agent finds it reasonable."` Every mutation branch must have a corresponding policy.

### 8.2. Do not fabricate identity proofing history

Under NIST SP 800-63B-4, recovery requirements depend on IAL/AAL; an unproofed account has no reproofing option based on a non-existent initial identity linkage. The guidance also requires notifying recovery events. When applying this framework, the runbook must link to the matching policy. [Source: NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html).

This prevents an operational mistake: an account originally registered only under an alias, yet support collects a new ID photo and treats the name on the document as proof that person created the account.

If the service has another risk-analysis-based option, that option must be designed and approved beforehand. Staff must not invent it mid-case.

### 8.3. Stop conditions during branch selection

Halt mutating actions when:

- No effective policy is found for the situation.
- Tenant/account scope is inconsistent.
- An unresolved incident hold exists.
- A command is executing with an unclear outcome.
- The request exceeds the current role's authority.

Halting actions does not mean abandoning the case. Record the reason, escalation recipient, and appropriate reply to the claimant.

## 9. Step 4 — Execute and read verification outcomes

### 9.1. Staff initiate the flow; the verifier decides the outcome

Recovery specialists may initiate a verification step within granted scope. The requester submits evidence through the corresponding secure flow.

The backend must represent the result clearly:

```text
verification_decision_ref
subject_binding_ref
attempt_ref
policy_ref
outcome
issued_at
valid_until
evidence_scope
revoked_at if any
```

A `PASS` decision for one purpose does not automatically authorize every change. For example, an outcome sufficient to view case progress does not by default suffice to replace MFA and the recovery address simultaneously.

If the outcome is `PENDING`, `FAIL`, `EXPIRED`, or revoked, staff must not edit fields to `PASS`. Policy determines the next branch: keep waiting, re-verify, escalate, or close.

### 9.2. Check provenance instead of looking only at a green badge

Know which account/attempt the decision belongs to, which policy governed it, whether it remains valid, and whether it satisfies the requested action.

A screenshot of a `PASS` result pasted into a ticket is not a live state source. Tooling must re-read from the trusted decision source.

If new evidence or suspicion arises after `PASS`, conditions can change. The runbook should trigger re-evaluation or apply an authorized hold rather than treating `PASS` as permanent.

### 9.3. Sensitive artifacts must stay in their designated store

If a policy branch requires identity records, request only data needed for that branch and use the approved collection channel.

Never copy ID document images from the verification vault into tickets for `"easier viewing"` during handoff. Tickets should hold only references and facts necessary for support decisions.

Support staff do not set record retention periods or treat general consent as permission to reuse data for unrelated purposes. Those activities must follow the service's data policy.

## 10. Step 5 — Plan a strictly scoped change

### 10.1. Plans are backend data, not freeform messages

Once conditions align, the specialist generates a preview of the change. An illustrative structure:

```yaml
planRef: plan-example-41
caseRef: case-example-217
scope:
  tenantRef: tenant-example
  accountRef: account-internal-example
  attemptRef: attempt-example-9
action: REPLACE_MFA
targetAuthenticatorRef: staged-authenticator-example
verificationDecisionRef: verification-example-88
policyRef: recovery-policy-example-v8
expectedAttemptRevision: 17
notificationPolicyRef: recovery-notify-example-v3
sessionControlPolicyRef: recovery-session-example-v4
approvalRequired: true
requesterActorRef: support-actor-example-A
notBefore: server-defined
expiresAt: server-defined
```

This is a descriptor, not an execution grant. Knowing `planRef` must not count as sufficient authority to run the plan.

The preview must state what will change and what lies out of scope. Replacing MFA must not silently change the recovery email or grant admin privileges.

`targetAuthenticatorRef` must bind to a backend-managed enrollment and verification flow for the new authenticator. Never accept a private key from a ticket and import it into the system.

### 10.2. Re-read before requesting approval

The plan creator verifies:

- Scope matches case, account, and attempt.
- Action matches the verified request.
- New method is bound via the proper flow.
- Verification decision remains valid and in scope.
- Policy and revision have not changed.
- Waiting, notification, and session-control conditions are explicit.
- Plan has not expired or been consumed.

A preview is not a state lock. The user may cancel the attempt, another case may make changes, or security may place a hold after the preview is built.

Therefore, the backend must still re-verify at execution time.

### 10.3. Approval is not a verification waiver

If policy requires it, the approver inspects the plan and related decisions through official tooling.

Approvals must bind to the exact plan version, scope, action, and required facts. If the target or policy changes, never reuse an old approval for a new payload.

Never accept a chat screenshot saying `"approved"` in place of an approval record. Never ask a colleague to approve using someone else's account.

## 11. Java illustration: blocking stale plans

An actionable runbook needs tooling support. The example below illustrates part of plan freshness checking; it is not the entire authorization or identity verification mechanism.

All objects must be loaded by the backend from trusted sources and schema-validated, not flags declared by the browser.

```java
import java.time.Instant;
import java.util.Objects;

record RecoveryScope(
        String tenantRef,
        String accountRef,
        String attemptRef) {
}

record PlannedChange(
        RecoveryScope scope,
        String policyRef,
        String verificationDecisionRef,
        long expectedRevision,
        Instant notBefore,
        Instant expiresAt) {
}

record CurrentRecoveryState(
        RecoveryScope scope,
        String policyRef,
        String verificationDecisionRef,
        long revision,
        boolean verificationCurrentlyValid,
        boolean incidentHold) {
}

final class RecoveryPlanFreshnessGuard {

    void requireCurrent(
            PlannedChange plan,
            CurrentRecoveryState current,
            Instant serverNow) {

        if (!Objects.equals(plan.scope(), current.scope())) {
            throw new SecurityException("Recovery scope mismatch");
        }

        if (!Objects.equals(plan.policyRef(), current.policyRef())
                || plan.expectedRevision() != current.revision()) {
            throw new IllegalStateException("Recovery plan is stale");
        }

        if (!Objects.equals(
                plan.verificationDecisionRef(),
                current.verificationDecisionRef())
                || !current.verificationCurrentlyValid()) {
            throw new SecurityException(
                    "Current verification does not match plan");
        }

        if (current.incidentHold()) {
            throw new IllegalStateException(
                    "Recovery requires incident review");
        }

        if (!plan.notBefore().isBefore(plan.expiresAt())
                || serverNow.isBefore(plan.notBefore())
                || !serverNow.isBefore(plan.expiresAt())) {
            throw new IllegalStateException(
                    "Recovery plan is outside its execution window");
        }
    }
}
```

Even after this helper returns cleanly, state can still change. In a real service, revision checks and state transitions must sit inside an appropriate concurrency-control mechanism at the point of execution.

The service must also check staff permissions, action, approvals, target authenticator authority, single-use grants, and idempotency. Never call this helper and assume full authorization is complete.

The runbook should state clearly: upon receiving a stale error, reload current state and re-plan if policy still allows. Never mechanically bump `expectedRevision` to force a command past checks.

## 12. Step 6 — Controlled execution and handling unknown outcomes

### 12.1. Before dispatching a command

An authorized executing role confirms the current plan and a system-managed command idempotency key.

The backend must re-check conditions within the same protective mechanism at execution time. A prior approval does not waive checking holds or newly revoked evidence.

Staff use approved business commands. Never execute a series of manual database edits to simulate a command's effect.

### 12.2. Classify outcomes immediately after action

| Outcome | Next action |
| --- | --- |
| Not accepted for execution | Read reason code and follow approved branch |
| Accepted, running | Monitor existing command |
| Completed with backend evidence | Advance to postcondition verification |
| Failed with definitive final outcome | Keep evidence intact; evaluate retry per contract |
| Timeout or connection drop, outcome unclear | Move to `EXECUTION_UNCERTAIN` and reconcile |
| Partially completed | Maintain controlled state; escalate to specialists if needed |

An HTTP timeout does not prove the operation never happened. Do not immediately create a new command `"to try again safely."`

### 12.3. Reconcile before retrying

Query state using the system-stored `command_ref` or idempotency key. Read state from the execution source, not solely from support UI logs.

If the contract permits re-sending the exact same command with the same key and payload, follow that exact contract. Never rotate the key merely because the prior call did not answer.

If the outcome cannot be determined, continue escalating with an owner. Do not assume failure to run extra changes, nor declare success simply because the user says they saw an email.

### 12.4. Do not roll back by restoring lost factors

If a change only partially completed, the runbook must route to safe completion or incident handling.

Restoring an old authenticator, old phone number, or old session is not a safe default rollback: they may be lost or compromised.

A protective mutation may not be normally reversible. Documentation must specify which compensating actions are approved and who decides, rather than writing `"rollback on error."`

## 13. Step 7 — Verify postconditions via readback

### 13.1. Closing successfully requires more than a green button

An illustrative postcondition set for MFA replacement:

| Postcondition | Appropriate evidence |
| --- | --- |
| Target authenticator bound to right account | Backend state and binding reference |
| Factors requiring invalidation no longer accepted | Authenticator policy enforcement result |
| Single-use recovery authority consumed | Grant/attempt state |
| Mandatory session controls effective | Architecture-aligned enforcement confirmation |
| Attempt and command hold consistent final outcomes | Readback from business source |
| Mandatory notifications reached policy milestone | Notification record and matching state |
| Audit captures actor, action, scope, and outcome | Audit event reference |

Never ask the user to send an old code so staff can `"test if it still works."` Postconditions must be confirmed by tooling and services through permitted verification workflows.

### 13.2. "Session revocation requested" differs from "effective"

A revocation job sitting in a queue does not prove old sessions are blocked at consuming services.

In architectures with self-contained access tokens, revocation effectiveness depends on designed enforcement checks like session state, token version, or policy gates. Do not promise all tokens are immediately void if the system lacks the corresponding mechanism.

The runbook must link to each service's actual postconditions. If policy requires enforcement before completion, the case must wait for that evidence.

Also distinguish access sessions, refresh tokens, `"remember device"` states, and recovery capabilities. Do not assume a single logout action handled everything.

### 13.3. Notifications need clear states and scope

Creating a send request, provider acceptance, and user reading are distinct milestones. The runbook must use the milestone policy actually requires.

If notification delivery is delayed, record `"notification pending"` truthfully and escalate if operational thresholds are exceeded. Never edit delivery status to `delivered` just to close a ticket.

Notification recipients come from policy and controlled facts. Never silently route sensitive notices to a claimant's newly provided address.

## 14. Dedicated branch: suspected account takeover

OWASP notes that resetting a password alone may not restore control if an attacker still holds sessions or altered recovery details. Guidance recommends using pre-established independent evidence, reviewing unauthorized changes, handling compromised authenticators, and revoking remaining post-recovery access. [Source: OWASP Forgot Password Cheat Sheet — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

For this branch, runbook design needs additional steps:

1. Assign a security owner and link an incident if applicable.
2. Read the change timeline from trusted sources.
3. Separate pre-established info from newly suspected changes.
4. Determine permitted temporary protective actions and their impact.
5. Execute independent verification per policy.
6. Plan changes and strip unauthorized access within approved scope.
7. Verify postconditions and provide reporting channels for uninitiated changes.

Do not automatically treat the oldest address as safe. That address may have been changed due to an earlier compromise.

Do not let the requester knowing a new recovery address prove that change was legitimate. Check provenance and creation timestamp.

If other credentials or application permissions appear affected, route to the matching response procedure. Never blindly revoke every unrelated key simply because the runbook is handling an MFA reset.

## 15. Dedicated branch: operational or provider outage

### 15.1. Situations easily mistaken for verification failure

| Situation | Staff should | Staff must not |
| --- | --- | --- |
| Challenge not yet delivered | Check viewable delivery status | Conclude the user entered it wrong |
| Callback missing or delayed | Reconcile via approved functionality | Manually mark `delivered` |
| Widespread provider outage | Link incident and apply approved routing | Arbitrarily route to a weaker channel |
| Attempt expired | Guide re-creation per policy | Directly extend old token |
| Verification engine failing | Wait or escalate operations | Flip outcome to `PASS` |
| Audit or command service failing | Halt changes needing that component | Use SQL as an alternative path |
| Support console unreachable | Intake and hand off per procedure | Use shared accounts or copy secrets |

A widespread outage needs an incident owner rather than multiple agents testing ad-hoc reset workarounds. Individual cases still need incident correlation so affected users are not lost.

### 15.2. Resend limits and unclear cases

Resends must follow rate limits and challenge validity policies. Staff must not fire repeated codes back-to-back to see which channel arrives first.

If it is unclear whether the provider accepted a request, reconcile before generating a new message when contracted. A timeout may still deliver the message afterward.

Late-arriving messages must not reactivate expired tokens or terminated attempts.

### 15.3. Response SLAs differ from lowering controls

The runbook needs case update cadences and owners when waiting. Support SLA commitments must never be read as `"past deadline means skip verification."`

If beyond handling capacity, prioritize escalation and accurate progress updates. Never promise the account will definitely be recovered before sufficient evidence exists.

## 16. Communication, audit, and shift handoff

### 16.1. Message templates must match state

**Awaiting verification:**

> Your request is awaiting completion of the verification step in the official flow. Support staff will never ask you to send verification codes or passwords through chat.

**Uncertain operation outcome:**

> We are reconciling the operation result to avoid duplicate changes. You do not need to repeat the same instructions until we provide the next update.

**Ineligible for recovery:**

> Under current conditions, the request does not meet supported recovery options. We will share further review steps if policy provides them.

Templates must be tailored to policy and what the recipient may know. Never disclose detailed fraud-detection rules or other recovery addresses in replies.

### 16.2. Audits keep decision evidence, not secrets

OWASP recommends excluding or protecting data such as access tokens, passwords, and secrets from logs while restricting log access. [Source: OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

An audit event for a mutation might include:

```json
{
  "eventType": "SUPPORT_RECOVERY_COMMAND_RECONCILED",
  "caseRef": "case-example-217",
  "attemptRef": "attempt-example-9",
  "planRef": "plan-example-41",
  "commandRef": "command-example-62",
  "actorRef": "support-actor-example-A",
  "approverRef": "support-actor-example-B",
  "policyRef": "recovery-policy-example-v8",
  "result": "POSTCHECK_REQUIRED",
  "reasonCategory": "EXECUTION_RESULT_CONFIRMED"
}
```

Case references and plan references must not carry bearer authority. Systems knowing only these IDs still require authentication and authorization when reading or executing.

Never place raw OTPs, recovery codes, ID document scans, or reset URLs in `"reason"` fields. If a user already pasted a secret into a ticket, handle the secret exposure per procedure and avoid copying it into other systems.

### 16.3. Actionable handoff template

```text
CASE_REF:
CURRENT_OWNER:
NEXT_OWNER:
RUNBOOK_VERSION:
POLICY_REF:
TENANT_ACCOUNT_SCOPE_REF:
ATTEMPT_REF:
LAST_CONFIRMED_REVISION:
CURRENT_STATE:
VERIFICATION_DECISION_REF:
PLAN_REF:
COMMAND_REF:
KNOWN_RESULT:
UNCERTAIN_PART:
REQUIRED_POSTCHECKS:
BLOCKING_CONDITION:
NEXT_ACTION:
NEXT_REVIEW_AT:
USER_MESSAGE_LAST_SENT_AT:
INCIDENT_REF_IF_ANY:
```

Populate only data aligned with permissions and need. Never paste sensitive dossier contents in place of references.

The incoming shift reads live state again before acting. A snapshot in a handoff may already be stale if the user cancelled the request or the system finished the command afterward.

`"Pinged another team"` does not establish ownership. Know which role or team accepted the next step per the service's operational workflow.

## 17. Example of a lost-phone case handled under control

Hypothetical example: a user no longer has their MFA device, yet holds a backup option matching account policy. This lesson does not assert that any single evidence type always suffices across all assurance levels.

| Illustrative time | Facts and actions | Evidence retained |
| --- | --- | --- |
| 09:00 | Intake; record claimant and request type | Case reference, intake actor |
| 09:05 | Read snapshot; no uncertain commands or blocking holds | Current policy and revision |
| 09:10 | Guide to permitted backup flow | Attempt and verification reference |
| 09:20 | Verifier returns eligible outcome for action | Valid decision in matching scope |
| 09:23 | User completes step proving ability to use new authenticator | Staged authenticator reference |
| 09:25 | Generate and review MFA replacement preview | Plan bound to revision and target |
| 09:28 | Distinct authorized approver approves per policy | Approval record for exact plan |
| 09:30 | Dispatch command; UI times out | Command reference; no premature conclusion |
| 09:31 | Reconciliation shows mutation persisted; session control pending | Partial/postcheck state |
| 09:34 | Backend confirms mandatory postconditions satisfied | Binding, enforcement, and attempt outcome |
| 09:36 | Notify per policy; close or hand off remaining items | Notification record and case outcome |

Notably, at 09:30 staff do not dispatch a new command simply because of a timeout. At 09:31, saving the new authenticator is likewise insufficient to declare completion while mandatory controls remain pending.

If verification fails or a hold appears, this sequence must branch. The example does not describe a path forced to end in a reset.

## 18. Case closure conditions and maintaining the runbook

### 18.1. Distinguish closure outcomes

| Outcome | Illustrative conditions |
| --- | --- |
| Recovery completed | Policy postconditions met, outcome confirmed |
| User cancelled | Cancellation evidence and pending capability cleanup |
| Ineligible | Policy-based decision, reply, and review path if any |
| Escalated to incident | Accountable owner and incident reference |
| Waiting on other work | Remaining work identified with owner; not marked completed |

Do not close as `"resolved"` simply because staff sent instructions. Depending on case scope, the outcome may be guided, pending, or recovered; labels must remain distinct.

### 18.2. Drill using scenarios with stop gates

A drill program may include:

- Claimant pressuring to skip MFA due to an urgent transaction.
- `PASS` verification expiring prior to execution.
- Target authenticator changing after approval.
- Creator and approver actually being the same actor.
- Command timing out after actually executing.
- Mutation persisted yet session control not yet effective.
- Recovery channel recently changed during a suspected takeover.
- Tool displaying an account from a different tenant.

The goal is verifying whether staff and tooling stop at the right gates, retain evidence, and escalate cleanly. Never mutate real user accounts solely for drills outside approved environments and scope.

### 18.3. Update documentation when the system changes

Owners must review the runbook when policies, tools, roles, recovery methods, or enforcement behaviors change.

An update should note what changed, affected branches, how doc compatibility was verified, and when old versions retire. If translations exist, verify whether all versions express the exact same procedure.

Fast ticket closure or completion rates may aid operations, yet must never be used alone to incentivize easier resets. Also track properly blocked actions, incidents, evidence errors, and handoff quality.

Staff using the runbook must be able to establish **who is requesting, which evidence remains valid, which action is authorized, and which postconditions are confirmed**. Whenever one of those facts is missing, the next step must be a defined workflow branch, never an ad-hoc choice by whoever is on shift.
