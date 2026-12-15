# Emergency approval

## Lesson objectives

In Privileged Access Management (PAM), **emergency approval** is the decision authorizing privileged access through a flow designed for urgent handling, with clear boundaries on people, purpose, assets, and time.

In a break-glass context, the normal flow may be unusable: IdP outage, PAM failing to issue sessions, a change causing administrative lockout, or a severe system incident. Urgency does not create authority on its own. Activation conditions, decision-makers, and controls must be defined in advance.

After this lesson, you will be able to:

- Distinguish expedited approval in a normal flow from break-glass activation.
- Define emergency conditions, authority, and minimum decision data.
- Design approval options when ticketing, IdP, or primary communication channels are unavailable.
- Bound scope, duration, and renewal capability.
- Link decisions to credentials, grants, sessions, and target actions.
- Reconcile evidence, revoke access, and conduct post-incident review.

## 1. What problem does emergency approval solve?

A normal approval flow may suit planned changes but fail to meet recovery times when critical services go down. In other incidents, the very component used to authenticate or grant access may be broken.

A flow is needed that is fast enough to act yet still answers:

- Who confirms the situation qualifies?
- Who is permitted to activate?
- Who will perform the work?
- Which permissions are actually needed?
- When must the access end?
- Who verifies the outcome and revokes access?

If those questions are only discussed after credentials are issued, the organization struggles to tell whether an action was authorized or an uncontrolled bypass.

### Running example

A configuration change prevents the identity platform from serving administrative sign-ins. Lan needs to restore an approved configuration on a specific set of assets.

A pre-designed break-glass flow lets an authorized incident coordinator and a technical approver confirm the scope. Lan uses an emergency identity or credential from an accepted administrative environment for a short window. Actions are recorded via an operational evidence mechanism.

Upon completion, the responsible team verifies normal access is restored, revokes emergency sessions and privileges, handles the used credentials, and performs post-use review.

## 2. Not every urgent task needs break-glass

| Situation | Flow to consider | Control point |
|---|---|---|
| Urgent deadline while PAM and IdP remain operational | Expedited approval in normal flow | Keep normal identity, approval, JIT, and audit |
| Severe incident, normal admin path cannot meet needs | Defined emergency flow | Separate authority, scope, and duration |
| IdP or PAM is disrupted | Break-glass with suitable independent operation | Do not depend completely on the failing component |
| Requester lacks a prepared ticket or wants to avoid waiting | Not automatically a break-glass condition | Complete or escalate via valid process |
| Request violates an absolute prohibition | Do not use emergency label to bypass prohibition | Handle via authorized authority and mechanism |

Impact and required timeframe must have verifiable basis. An “urgent” checkbox self-selected by a requester is not enough to issue privileged credentials.

### Emergency does not mean dropping all conditions

A system may allow deliberate deviations from the normal flow, such as backup authentication or evidence channels. Those differences must be defined in emergency policy.

Do not open access to all assets, extend indefinitely, or discard all evidence merely because one component failed.

## 3. Authority must be designed beforehand

An emergency approval policy must state:

1. Incident types and activation conditions.
2. Roles authorized to confirm the incident.
3. People or roles authorized to approve access.
4. Independence requirements between requester, approver, and operator.
5. Alternates and delegation rules.
6. Scopes or capabilities that may be granted.
7. Maximum duration, renewal rules, and stop points.
8. Channels used when primary systems are unavailable.
9. Evidence recording and reconciliation methods.
10. Owners responsible for revocation and post-use review.

Authorized personnel lists must stay updated with staff lifecycle and on-call schedules. An outdated document listing someone who changed roles cannot validate current authority.

### Business need and technical safety

The incident commander can confirm business impact and recovery need. The system owner or designated technical authority can evaluate actions, scope, and risk.

An organization may require two independent parties for sensitive privileges. Two accounts belonging to the same person do not count as two independent people.

Every situation does not require the same headcount, but any reduced-approver or self-activation option must be pre-authorized with clear conditions. An approver's absence does not grant authority to the requester.

### Pre-approved policy vs. per-instance approval

A pre-authorized flow may exist where an on-call responder is permitted to activate when specific conditions are met, triggering immediate alerts. In that case, authority comes from the active policy, not from the post-use review occurring later.

The system must still record who activated, basis, scope, and applicable policy. Do not use post-use review to legitimize actions that lacked authority from the start.

## 4. Minimum data to make a decision

An emergency request should be brief enough for incident use yet specific enough not to become a blanket license.

| Field | Required content |
|---|---|
| Incident reference | Which incident is being handled? |
| Requester and operator | Which identities, and who is accountable? |
| Emergency basis | Impact, timing, and why the normal flow is unsuitable |
| Assets | Locked target set or clearly defined scope |
| Capability | Tasks or roles needed to recover |
| Objective | Desired state and stop conditions |
| Duration | Start, end, grant or session limits |
| Access path | Permitted device, broker, account, or recovery method |
| Evidence | Recording source and accountable owner |
| Closure plan | Revocation, credential handling, and verification |

Do not require pasting passwords, private keys, or recovery codes into the form to prove a plan exists.

### Scope must fit the task, not expand by gut feel

Prefer narrow capabilities and specific targets. If the platform only offers a broad privilege for recovery, document the technical limitation and residual risk.

Do not call an unrestricted root account JEA just because the ticket description says “fix one config only.” Independent observation, prepared commands, route restrictions, and auditing may be needed, while clearly stating what is actually enforced.

### Version binding

A decision authorizing configuration recovery on asset A does not automatically apply if the operator moves to asset B or adds permission-modifying actions.

Meaningful scope changes require approval under the corresponding emergency mechanism. Do not keep an approved flag on a request while allowing arbitrary edits underneath.

## 5. Approving while normal channels still work

If normal systems still operate, leverage them to preserve controls and reduce post-incident reconciliation:

1. Record the emergency request and incident reference.
2. Verify requester, operator, and administrative source.
3. Confirm emergency criteria.
4. Route to the right approver or alternate.
5. Approve scope and duration.
6. Issue grant or session per policy.
7. Log milestones and outcomes.

An incident-prioritized UI can reduce input steps or speed up routing, yet it must not bypass server-side checks.

Notifications via chat or email can help summon approvers. The binding decision must still be authenticated, bound to the request, and written properly to the authoritative data source by design.

## 6. Approving when IdP, ticketing, or PAM is disrupted

A break-glass flow must check for circular dependencies:

```text
Need to unlock IdP recovery account
    -> must sign in to IdP
    -> IdP is down
```

Similarly, an emergency credential stored in a vault that can only be unlocked via the failing component may fail to serve that recovery goal.

### Analyzing survivability per component

| Potentially failing component | Design question |
|---|---|
| IdP or directory | Which verification mechanism and emergency identity still work? |
| PAM control plane | Is there an authorized path to retrieve or use recovery credentials? |
| Ticketing | How is a temporary incident reference logged and reconciled later? |
| Primary chat or phone | Which backup channel has been tested and verified? |
| Central audit store | Where is evidence kept, protected, and forwarded later? |
| Management network | Which recovery path exists without opening arbitrary access? |
| Secret issuance or decryption service | Who holds required material and what dependencies remain? |

An emergency flow need not survive all simultaneous failures. Define the designed scenarios, minimum preconditions, and unresolved limitations.

### Out-of-band approver verification

A message claiming to be from the incident commander is not enough. Use managed contact lists, callbacks over known channels, or an appropriate independent verification mechanism.

Urgency, accurate incident details, or a familiar voice do not prove authority on their own. Backup channels also need an anti-spoofing model and operating instructions.

If offline lists or permission snapshots are used, manage versions, staleness, and replacement. Do not assume a previously valid list remains valid after staff changes.

### Recording verbal decisions

If policy allows verbal approvals in certain scenarios, read back the content: who may do what, on which assets, until when, and under which incident reference.

Record identity, verification channel, timestamp, and recorder. If using witnesses or voice recordings, apply appropriate conditions and privacy rules.

Do not record audio or take screenshots containing secrets. If clocks are unsynchronized, state the time source and uncertainty rather than fabricating timestamps to make the process look cleaner than reality.

### Temporary incident IDs

When ticketing is down, use a temporary identifier per a defined procedure. Link it afterward to the main record, preserving both event time and entry time.

Do not create a ticket afterward and backdate it to look as if the primary system approved beforehand. Reconciliation must preserve the truth about the path used.

## 7. Emergency credentials and custody separation

Storage depends on technology: a vault with a backup path, protected offline material, dedicated authenticators, or other supported recovery mechanisms.

Check:

- Does the credential work in the stated scenario?
- Who can retrieve, use, or rotate it?
- Where is decryption or unlocking material held?
- Does it share the same failure dependency as the system needing recovery?
- Is access to the material logged?
- How is the credential handled after use?

Access approval and ability to retrieve a secret are two separate layers. Custodians are not automatically allowed to self-use material outside policy.

### Multiple holders do not automatically mean secure

If multi-party or threshold mechanisms are used, use a designed and verified solution. Do not manually split a password into fragments and treat that as a complete security protocol.

Have backup holders and a plan for lost material, while preventing a compromised storage location from yielding everything.

Do not make the procedure so complex that recovery is impossible under committed scenarios. Balance must be based on drills, recovery time, and accepted risk.

## 8. Lifecycle of a single activation

```mermaid
flowchart TD
    A[Identify incident] --> B[Check emergency criteria]
    B -->|Not eligible| C[Normal flow or deny]
    B -->|Eligible| D[Verify people and authority]
    D --> E[Lock scope, duration, and evidence]
    E --> F[Approve per active policy]
    F --> G[Issue credential, grant, or session]
    G --> H[Execute and monitor]
    H --> I{Need change or extension?}
    I -->|Yes| E
    I -->|No| J[Terminate and revoke]
    J --> K[Reconcile at target]
    K --> L[Post-use review and improve]
```

The approval step may be an approver's decision or validating a pre-approved activation right. Both require corresponding data and evidence.

### States reflecting reality

```text
REQUESTED -> AUTHORIZED -> ACTIVATING -> ACTIVE
                                |
                          ACTIVATION_FAILED

ACTIVE -> ENDING -> REVOKED_AND_VERIFIED
                 -> CLEANUP_PENDING
```

State names may vary. Do not transition straight from “termination requested” to “verified revoked” before the target responds.

If a grant command times out, the result may be unknown rather than definitely failed. Reconcile or use idempotency mechanisms before retrying to avoid creating duplicate grants.

## 9. Duration and extensions

Emergency approvals need a clear end point. For example, a session approved for up to 20 minutes within the stated task scope; this number is illustrative only.

Distinguish:

| Limit type | Meaning |
|---|---|
| Activation deadline | After what point must a new decision be requested before activating? |
| Permitted work window | During which interval may the work occur? |
| Grant or credential TTL | How long does the privilege or credential persist? |
| Session limit | Until when can an open session remain active? |
| Incident review checkpoint | When must continued need for access be re-confirmed? |

Page refreshes, reconnects, or an unclosed alert do not automatically extend these limits.

### Extensions require a reasoned decision

Before expiry, the operator reports status, remaining work, and why extra time is needed. The authority reviews scope, risk level, and ability to return to the normal flow.

Do not auto-reset 20 minutes on every activity. If a system has a pre-approved grace or rollover window, conditions and limits must be defined in advance—not invented while access is about to expire.

### Automatic expiry does not solve every layer

An expired credential may only stop new authentications without closing open sessions. Removing a role might not invalidate all issued tokens.

Emergency flows need revocation and verification suited to target capabilities. If full automation is impossible, state accountability, mitigations, and pending status clearly.

## 10. Monitoring while privileges are held

Emergencies increase error rates under time pressure. Monitoring proportional to impact is needed:

- Link the session to the incident reference.
- Log major milestones and scope changes.
- Ensure a party is aware an emergency session is active.
- Track actions on target assets where possible.
- Alert on out-of-window use or unapproved sources.
- Maintain communications and stop conditions.

Screen recordings, if available, do not replace target auditing and cannot capture every API or background task. When central session recording is down, backup evidence must preserve integrity within its designed scope.

### Do not expand tasks while holding privileges

Operators may discover additional tasks. If work changes assets, capabilities, or goals outside approved scope, route through an authorized change step.

Do not leverage an emergency session to clean up old permissions, fix unrelated bugs, or perform a change waiting in normal approval queues.

If the target only offers broad privileges, scope boundaries in the decision still bind operator accountability; at the same time, recognize that such boundaries may not be fully enforced technically.

## 11. Closure, revocation, and credential handling

Do not wait for post-use review to start closing privileges. Once the objective is met or a stop condition occurs:

1. Stop operations and confirm business status.
2. Close or invalidate emergency sessions via supported mechanisms.
3. Remove temporary grants, memberships, or roles.
4. Invalidate related tokens or leases where needed and feasible.
5. Handle used credentials based on type and exposure.
6. Revoke temporary changes like routes, exceptions, or helper permissions.
7. Verify at the target and record anything incomplete.

Passwords potentially exposed may require rotation per procedure. For keys, certificates, or tokens, handling differs; changing a password does not automatically revoke other credential types.

### Checking persistent privileges

A short session can create:

- New accounts or credentials.
- Privileged memberships.
- Long-lived tokens.
- Trust or federation changes.
- Automated tasks.
- Policy exceptions.

Do not assume these vanish when the session closes. Distinguish valid recovery changes to keep from temporary privileges to remove, with owner confirmation.

### Avoid losing the last recovery path

Before disabling an emergency credential, verify the normal administrative path or next recovery path is ready per procedure.

This is not an excuse to keep emergency privileges active indefinitely. A transition plan, deadline, and clear ownership are needed instead of blindly shutting all paths or leaving them all open.

## 12. Post-use review does not replace initial authorization

Post-use review must confirm:

- Did activation conditions comply with policy?
- Who verified and who approved?
- Which channel was used and did it match backup capabilities?
- Did approved scope match actual actions?
- Were there any changes or extensions?
- Why were backup controls used?
- To what extent were privileges, sessions, tokens, and credentials handled?
- Were there unintended impacts or signs of abuse?
- What design fixes are needed to prevent recurrence?

If unauthorized actions are found, record and handle per procedure. Do not alter timestamps, rewrite reasons, or backdate an approval to make the record look valid.

### Evidence reconciliation upon system recovery

Re-enter offline information with clear provenance and timestamps. Preserve protected originals and link records instead of replacing them with an unverifiable summary.

Distinguish decision time, action time, and time entered into the primary system. Those differences are audit facts, not errors to hide.

## 13. Illustrative approval record

```yaml
# Illustrative data model, not a product configuration.
emergency_request_reference: emergency-example-18
incident_reference: incident-example-63
request_version: 2
requester_reference: principal-example-lan
executor_reference: principal-example-identity-operator
activation_basis: identity_platform_recovery
normal_path_status: unavailable
approved_scope:
  assets:
    - identity-service-example-1
  capability: restore_approved_configuration
approved_window:
  start: "2026-01-01T08:00:00Z"
  end: "2026-01-01T08:20:00Z"
approval_authority:
  policy_version: emergency-access-example-v5
  decision_reference: decision-example-29
  verification_reference: authority-check-example-29
access_path: approved_recovery_admin_environment
evidence_plan_reference: evidence-plan-example-7
revocation_owner: team-example-identity-operations
review_owner: team-example-security-review
```

References avoid placing secrets and unnecessary personal data into the record. If there are not two approvers in a policy-authorized pre-activation model, the schema must accurately record that basis rather than inventing two fake identities to fill fields.

A decision must bind to version and scope. A shared incident ID does not automatically turn other requests into approved ones.

## 14. Common mistakes

### Activating via the very failing dependency

An IdP recovery credential retrievable only after signing in to the IdP fails that scenario. Test the entire dependency chain in drills.

### On-call staff assuming authority

An operational on-call role does not automatically confer the right to grant all privileges. Active policy, delegation, and scope are required.

### Treating post-use review as retroactive approval

Post-use review inspects past work; it does not recreate authority at the earlier time. If self-activation is permitted, the basis must exist beforehand.

### Same person using two accounts to claim independence

Identities with different names do not make two people. Verify individuals and accountability relationships.

### Approvals without expiry

Access may persist after the incident ends or if users forget to close it. Set deadlines, monitor, and handle extensions explicitly.

### Reporting revoked merely because session closed

Grants, tokens, and persistent privileges may remain. Reconcile at the target and track cleanup failures.

### Sharing secrets over calls or tickets

Protected credential retrieval or usage channels are needed. Records should only store references, not secret values.

## 15. Verification lab exercise

Use a lab environment and synthetic credentials. Do not disrupt production IdP or PAM to practice this lesson.

### Preparation

Create a simulated incident, a test identity asset, and a narrow recovery task. Assign roles for operator, approval authority, alternate, and post-use reviewer.

Design two scenarios:

- Normal flow works, but urgent handling is needed.
- A key dependency is unavailable and a prepared path must be used.

Write down activation criteria, scope, limits, evidence plan, and revocation responsibilities before starting.

### Test cases

| Case | Action | Expected outcome |
|---|---|---|
| Ineligible | Requester only claims urgency without valid basis | Break-glass not activated |
| Proper authority | Valid approver approves specific request | Decision bound to scope and duration |
| Unauthorized person | Another member sends approval | Not counted as a valid approval |
| Two accounts, same person | Requester uses another account to self-approve | Fails independence if policy requires it |
| Approver absent | Use authorized alternate | Authority preserved without lowering criteria |
| Channel spoofing | Message claiming to be incident commander | Must pass designed channel verification |
| Ticketing down | Use temporary ID per procedure | Record created and linked for later reconciliation |
| IdP down | Use authorized recovery plan | No circular dependency or silent fallback |
| Scope changed | Add asset after decision | Requires change handling; old approval not reused arbitrarily |
| Expired | Continue action past end time | Restricted or handled per documented capability |
| Extension | Request extra time with basis | Appropriate new decision; no auto-reset of TTL |
| Grant retry | Response lost after target received command | Reconcile; do not create duplicate grants |
| Primary audit down | Use authorized backup evidence | Originals preserved and imported with accurate timestamps |
| Revocation failed | Simulate failing to remove grant at target | Pending state and assigned owner recorded |
| Post-use review | Reconcile decision against actions and remaining access | No rewriting history to legitimize deviations |

Measure verification, approval, activation, and revocation times, without optimizing solely for grant speed. A flow that opens fast but cannot close privileges fails PAM goals.

### Evidence to submit

Submit the request with scope, authority basis, event timestamps, target outcomes, credential status, and revocation report. For backup channels, note verified capabilities and limits.

If session termination or token invalidation was not checked, do not conclude all emergency access has been revoked.

## 16. Self-check questions

1. Why is an “urgent” request insufficient to activate break-glass?
2. How does approving a self-activation policy differ from legitimizing via post-use review?
3. If the IdP goes down, what dependencies must the approval path avoid?
4. Does an approval for asset A apply to asset B under the same incident?
5. After closing an emergency session, what else must be checked?

### Reference answers

1. Defined incident criteria, authority, scope, and controls are required.
2. Activation authority has a basis prior to use; post-use review only evaluates afterward and does not recreate authorization.
3. Avoid having verification, secret retrieval, or approval steps all depend on the failing IdP.
4. Not automatically. Decisions must bind to approved scope and follow change handling.
5. Grants, memberships, tokens, used credentials, derived privileges, and ability to return to the normal path.

Emergency approval achieves its goal when the organization can grant the right privileges to recover under difficult conditions while clearly knowing the basis of authority and the stopping point. Break-glass flows must be prepared, drilled, and reconciled from decision to actual privileges, rather than relying on promises to check later.
