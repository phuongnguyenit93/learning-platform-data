# Approval Before JIT Provisioning

In Privileged Access Management (PAM), approval is the decision authorizing a request to use privileges within a defined scope. With just-in-time access (JIT), this decision must take effect **before privileges are provisioned or activated**, when policy requires prior approval. Adding a confirmation entry after a user already has privileges does not satisfy that condition.

This lesson belongs to the **JIT and JEA** chapter and focuses on approving access for admin accounts, service accounts, and sensitive infrastructure. The goal is to design flows that support operations while preserving least privilege, deadline control, and sufficient evidence for auditing or incident investigation.

## 1. Learning outcomes

After this lesson, learners can:

- Distinguish identity authentication, access request eligibility, approval, and privilege provisioning execution.
- Identify people or mechanisms authorized to approve based on risk level and separation of duties.
- Bind decisions to the exact subject, operation, resource, request version, and expiration.
- Design request lifecycles so privileges do not appear while approval is missing.
- Handle request changes, expired decisions, asynchronous errors, revocation, and emergency situations.
- Retain evidence connecting approvers to actual provisioned privileges and subsequent activity.

## 2. Where does approval sit in JIT and JEA?

**JIT** controls when privileges appear and how long they remain valid. **JEA**, understood as the just-enough access principle in this lesson, controls sufficient permissions: exact operations, resources, and job conditions. Approval confirms that a specific request satisfies policy to proceed to provisioning.

The following steps carry distinct meanings:

| Step | Question answered | What is not yet proven |
|---|---|---|
| Authentication | Who is submitting the request? | Whether that person is allowed to perform this job |
| Eligibility check | Does the subject belong to a group permitted to request this access? | Whether the current request has been approved |
| Policy evaluation | Does the request comply with mandatory constraints? | Whether all required approvals are complete |
| Approval | Which person or mechanism authorizes this request version? | Whether permissions actually exist on the target system yet |
| Provisioning/activation | Which effective permissions did the target system create? | Whether all subsequent actions stay within scope |
| Monitoring and revocation | How were privileges used and have they ended? | Whether already-made impacts were automatically reversed |

MFA raises assurance when authenticating subjects or approvers. MFA does not substitute for an independent approval decision. Likewise, having a ticket ID does not mean an authorized party approved the requested special privilege.

Someone authorized to approve does not necessarily need direct admin privileges on the resource either. Decision-making roles and technical provisioning identities should be bounded to separate responsibilities.

## 3. Requests must be specific enough to approve

Approvers need to know exactly what will happen if they select approve. A request saying "need admin rights for urgent handling" lacks data to assess scope and impact.

An auditable request should include the following fields:

| Information group | Details to clarify |
|---|---|
| Receiving subject | Personal or workload identity, management domain/tenant, identity receiving permissions |
| Purpose | Specific task or incident, reference ID, and desired outcome |
| Resources | Target identifiers, environment, owner, and sensitivity level |
| Operations | Actions to perform; avoid bundling into "full admin" when unnecessary |
| Timing | Permitted activation window, maximum duration, absolute end time |
| Usage channel | Broker, admin session, API, or controlled access path |
| Accompanying controls | Auth conditions, activity logging, credential export restrictions, and revocation mechanism |
| Version | Content version and policy version forming the decision basis |

Attributes affecting risk level must come from controlled sources. Do not let requesters declare a production host as development to qualify for a lighter approval flow. Ticket IDs must also be cross-checked for target, status, and relevance when policy uses them as a condition.

### Example of rewriting a request

Original request:

> Grant production admin for 30 minutes to handle INC-2088.

Approvable request:

> Grant `engineer-184` permission to view status and restart service instance `svc-72e8` in domain Acme, production environment, to handle INC-2088. Operations go through the PAM broker, with no shell opened and no credential export. Activation allowed only within the approved window, at most 20 minutes per grant, with one activation for this request.

The second example narrows both operations and resources. Approval must not become a rubber stamp legitimizing broad requests simply because the usage duration is short.

## 4. Choosing approvers and separation of duties

### 4.1. Authority must match decision scope

Someone authorized to approve access for system A does not automatically hold approval authority for system B. Approver selection rules should rely on resource owners, environment, privilege type, and assigned responsibilities.

Illustrative assignment examples:

| Request type | Person/mechanism an organization may designate | Reason |
|---|---|---|
| Narrow, low-impact operation in lab environment | Automated policy or environment owner | Conditions easy to verify and impact already bounded |
| Restart one production service | Service owner or delegated on-call lead | Understands operational impact and suitable timing |
| Read sensitive secrets or alter admin permissions | Additional independent approver per policy | Broader impact and risk of opening other access paths |
| Emergency work | Designated responder role, or separate emergency flow | Needs short response time while preserving accountability |

This is not a mandatory approver count for every organization. Select controls matching actual risk and system governance requirements.

### 4.2. Do not let self-approval undermine independence

If policy requires independent approval, the privilege recipient must not approve their own request. Compare root identities, not just account names: the same person using two accounts can still constitute self-approval.

For requests requiring two approvers, both decisions must meet established independence rules. Two clicks by the same person, or the same identity appearing via two groups, do not constitute two independent approvers.

Also examine conflicts of interest and policy-editing rights. Someone unable to self-approve directly might still edit the approver group or alter flows so their requests pass automatically. Such changes must be controlled commensurate with impact.

### 4.3. Delegation and shift handoff

Approval delegation requires scope and expiration: who delegates, to whom, applying to which resources or request types, from when until when. Never use a forwarded email as sole proof of authority.

When an approver is absent, the system can route to a pre-designated alternate. Lack of response never generates access. A timed-out request must transition clearly rather than being treated as auto-approved.

Authority must be checked at decision time. Before provisioning, verify decisions have not been revoked and still comply with current policy; handling when an approver changes roles post-approval must be explicitly defined, never guessed from prior validity.

## 5. Bind decisions to the exact request version

A decision applies strictly to the specific approved content. If content changes, re-evaluate its impact on that decision.

One can picture the data package to bind:

```text
request_id + request_version
+ receiving subject + management domain
+ resource set + operation set
+ activation window + maximum duration + end deadline
+ usage channel + mandatory conditions
+ relevant policy version
```

The system should store a snapshot of approved content or an immutable reference to it. If using a digest to detect tampering, data must have consistent canonicalization and the decision record must still be protected. A hash sent by an untrusted party does not replace authentication and integrity controls.

### Changes that typically require re-approval

- Adding resources or switching to an environment with a different sensitivity level.
- Expanding operations, switching to a broader role, or allowing credential export.
- Changing the recipient, execution identity, or management domain.
- Extending duration, adding activations, or shifting the usage window.
- Altering the access channel in a way that removes session or operation controls.

If an approver wants to narrow a request, the UI must clearly present the final permission set and store that version. Never let one person approve version 2 while another approves version 3 and merge both decisions as if approving identical content.

For simplicity and auditability, require all mandatory decisions to reference a single final version. Purely cosmetic edits can be handled more lightly only if policy distinguishes them and retains history.

## 6. Distinguish timing milestones

The following milestones are not synonymous:

| Milestone | Meaning |
|---|---|
| Approval wait deadline | Past this point, requests lacking enough decisions cannot proceed on the old flow |
| Decision activation deadline | Past this point, decisions cannot be used to create a new grant |
| Operational window | Time interval during which privileged work is allowed to occur |
| Maximum grant duration | Duration privileges remain valid from successful activation per design |
| Absolute end deadline | Privileges must expire no later than this milestone |

Illustrative example, all timestamps on the same day in `+07:00`:

```text
09:00  Submit request version 3.
09:03  Service owner approves version 3.
09:05  Independent approver approves version 3.
09:15  Deadline to start activation from these decisions.
09:40  Absolute end deadline for privileges.
20 min Maximum duration for one grant.
```

If activation succeeds at 09:10, access expires no later than 09:30. Having an activation deadline at 09:15 does not mean a grant created at 09:10 must expire at 09:15; those are two separate constraints in the example design.

```text
expires_at = min(activated_at + maximum_duration, absolute_end_at)
```

An activation attempt starting at 09:16 must be rejected under the activation window, even though the absolute end deadline has not arrived. If provisioning takes time and crosses timing conditions before privileges become effective, the system must re-check or apply mechanisms ensuring late grants are never issued out of bounds.

Boundary-handling rules must be explicit, such as using half-open intervals `start <= now < end`. Clocks used for decisions must be reliably managed; never rely solely on time supplied by the requester's machine.

## 7. Request lifecycle and state transition conditions

A reference flow:

```text
DRAFT → SUBMITTED → PENDING_APPROVAL → APPROVED → GRANTING → ACTIVE
                         │                 │          │         │
                         ├→ REJECTED       ├→ EXPIRED │         ├→ REVOKED
                         ├→ EXPIRED        └→ CANCELLED         └→ EXPIRED
                         └→ CANCELLED                 │
                                                     ├→ FAILED
                                                     └→ RECONCILIATION_REQUIRED
```

Simplified diagram distinguishing key states; real systems may split request state and grant state into two separate objects. For instance, a request canceled while provisioning still requires cleaning up a grant that may already exist on the target.

- **PENDING_APPROVAL:** missing mandatory decisions; do not provision effective permissions from this request.
- **APPROVED:** sufficient decisions for the exact version; does not mean permissions already exist at the target.
- **GRANTING:** applying changes on the target system; must control duplicate calls and concurrent cancellations.
- **ACTIVE:** evidence exists of the actual grant with exact scope and expiration.
- **REJECTED/EXPIRED/CANCELLED:** no further new provisioning from that request.
- **RECONCILIATION_REQUIRED:** target system state uncertain; must reconcile and handle privileges that may have appeared.

### 7.1. Checks right before provisioning

The following logic is **pseudocode**, not configuration or runnable code for a product:

```text
function prepare_grant(request_id, requested_version, caller):
    request = load_current_request_with_concurrency_control(request_id)
    require caller_can_activate_for_subject(caller, request.subject)
    require request.version == requested_version
    require request.state == APPROVED
    require not request.cancelled
    require activation_window_is_open(trusted_now())
    require request.activation_count < request.maximum_activations

    decisions = load_decisions_for(request.id, request.version)
    require required_approvals_are_satisfied(decisions)
    require decisions_are_authentic_and_not_revoked(decisions)
    require approver_authority_rules_are_satisfied(decisions)
    require separation_of_duties_rules_are_satisfied(decisions)

    require subject_is_still_eligible(request.subject)
    require targets_still_match_approved_scope(request.resources)
    require mandatory_controls_are_available(request)
    require policy_still_allows_this_grant(request)

    grant_operation = reserve_one_activation_and_record_intent(
        request,
        idempotency_key_for_this_activation
    )
    return grant_operation
```

Only after preparation does the provisioning component call the target system and verify the created privilege. Protect the gap between check and use: lock or version-check in the request store, re-check needed conditions, and handle target-side reconciliation.

Concurrency control in the request store does not automatically make changes on external systems atomic. Design must anticipate cases where one side succeeded while the other has not yet recorded the result.

### 7.2. Never use APPROVED as direct access permission

An "approved" URL, a client-sent boolean field, or a ticket ID is not a provisioning credential. The backend must load decisions itself, check versions, and confirm conditions before issuing a grant.

Email or chat notifications should only route approvers into an authenticated flow displaying the full request. Never let link previews or a plain GET request trigger an approval decision. Approval actions must be authenticated, bound to content, and explicitly logged.

## 8. Example approval policy for a production operation

The specification below is **illustrative YAML**, not syntax of a specific PAM platform:

```yaml
request_id: JIT-2088
request_version: 3
subject:
  type: human
  id: engineer-184
management_domain: acme
work_reference: INC-2088
resources:
  - type: os_service_instance
    id: svc-72e8
actions:
  - service.status
  - service.restart
approval:
  mode: human
  required_roles:
    - service_owner
    - independent_operations_approver
  distinct_people_required: 2
  requester_may_approve: false
  decisions_bound_to_request_version: true
  activation_deadline: '2026-11-26T09:15:00+07:00'
activation:
  maximum_count: 1
  maximum_duration_minutes: 20
  absolute_end_at: '2026-11-26T09:40:00+07:00'
execution:
  channel: pam_broker
  arbitrary_shell_allowed: false
  credential_export_allowed: false
  activity_evidence_required: true
policy_version: pam-production-v7
```

In the example, two people is a specific requirement of the hypothetical policy for this scenario. Obtaining two decisions does not allow expanding to all services, increasing duration, or changing the recipient. Those constraints remain intact.

`activity_evidence_required` must be implemented via verifiable real mechanisms. Setting this flag in the request does not generate logs or session recordings by itself. If a mandatory control is unavailable, allow/deny behavior must follow defined policy; for flows requiring that control as a grant precondition, never silently bypass it to proceed with provisioning.

When provisioning succeeds, also record grant ID, effective target identity, actual timestamps, actual deadline, and references to decisions. If the target cannot enforce the approved scope, do not automatically fall back to a broader admin role.

## 9. Automated approval and service accounts

Not every JIT model requires a human clicking approve for every issuance. Organizations can permit automated decisions when policy clearly defines eligible cases and impacts are controlled.

For example, an authenticated workload may receive short-lived credentials to read one exact resource needed for its job, inside a defined environment. Conditions can include workload identity, resource attributes from trusted inventory, narrow operation sets, duration caps, and verified risk signals.

Distinguish:

- **Pre-approved policy:** authorized humans permit a class of requests under defined conditions.
- **Per-request automated decision:** engine checks whether the current request satisfies that policy.
- **Per-request provisioning:** creates grant or credential with actual scope and expiration.

Never treat "runs as a service account" as a reason to skip controls. The identity used to provision privileges must not be able to arbitrarily edit auto-approval policies or spoof input attributes.

For continuously operating workloads, policy may permit repeated issuance or conditional renewal. Define re-evaluation conditions, session or job cycle limits, and how to stop issuance when the workload is no longer valid. Never turn a short-term approval into an unintended endless chain of renewals.

Requests exceeding thresholds, changing resources, or elevating privileges must enter appropriate review flows rather than being treated as routine renewals. Automated policies also need versioning, modification controls, and decision audit trails.

## 10. Handling errors, changes, and emergencies

### 10.1. Approver does not respond

Send reminders or escalate per defined roles. Upon expiration, close the request or require resubmission per policy. Never apply a "silence equals consent" rule when a flow requires explicit approval.

To reduce delays, maintain on-call schedules, backup approvers, complete request details, and priority criteria. The operational workaround must not be provisioning first and waiting for approval afterward.

### 10.2. Both rejection and approval decisions exist

Decision-combination rules must be explicit. A design may stipulate that any valid rejection within the current approval round blocks provisioning. Never simply count approvals while ignoring rejections.

If the request must be edited to address a rejection reason, create a new version and collect decisions per rules for that version. Late-arriving decisions for an old version must not automatically apply to the new version.

### 10.3. Provisioning API timeout or duplicate events

Timeouts can happen after the target system already provisioned access. Do not conclude "not provisioned" solely from lack of response and retry in a way that creates extra grants or prolongs deadlines.

Require a stable operation ID per activation, duplicate-request detection, queries for actual permissions, and reconciliation. Repeating the same operation must not create an extra grant outside approved limits. Increment activation counts only under a consistent, crash-recoverable rule.

When state is uncertain, pause further activations from that request and handle permissions that may have appeared. If a wrong or half-built grant is found, revoke per system capability and log the outcome. Never mark FAILED and abandon lingering target privileges.

### 10.4. Cancellation or revocation during provisioning

A cancel command in the request store does not automatically stop a provisioning operation already dispatched to an external system. The execution component must re-check state, reconcile outcomes, and revoke if privileges appeared after the request became invalid.

For active grants, revoking a decision and revoking privileges are related yet distinct actions. There must be a workflow to remove permissions, handle tokens/sessions, and verify effect. Changing a vault password or removing a group does not guarantee all open sessions terminate.

### 10.5. Expanding scope mid-incident

If config edits or extra resources are needed after a restart, submit an addendum or new version per policy. Highlight additions clearly for approvers to evaluate. Never let a broker auto-escalate to admin because a narrow task failed.

### 10.6. Emergency access

If an organization maintains a break-glass flow, that flow needs activation conditions, permitted subjects, short durations, minimal enforceable scope, notifications, and appropriate evidence. Policy must also define who is accountable for post-use cleanup.

When a situation cannot wait for prior approval, that is a separately governed exception flow. Never record a retroactive approval as evidence that "approval before JIT provisioning" was satisfied. Post-event review remains valuable to verify justification, impact, and revocation.

## 11. Evidence for auditing and incident response

The evidence chain must answer: **who requested, who approved, what content was approved, which permissions appeared, and how those permissions were used**.

| Event | Data to correlate |
|---|---|
| Request submission | Request ID, version, subject, purpose, resources, operations, and timestamp |
| Approve/reject decision | Decision-making human or engine identity, authority, timestamp, request version, and policy version |
| Pre-grant checks | Validation results for decision validity, subject conditions, targets, and mandatory controls |
| Provisioning/activation | Operation ID, grant ID, effective identity, actual permissions, target, and actual expiration |
| Privilege usage | Subject, session or token reference, operation, resource, outcome, and timestamp |
| Cancel/expire/revoke | Reason, timestamp, related permissions/sessions, and verification outcome |

Decision records must be protected against unauthorized alteration or deletion. Use append-only event histories combined with access controls and durable storage; never rely solely on a single mutable `approved=true` field lacking history.

Never record passwords, tokens, private keys, or secret contents in evidence. Command outputs and session recordings can also contain sensitive data, so they require appropriate viewer permissions and retention periods.

During investigations, compare when privileges actually took effect against when sufficient approvals completed. Also reconcile granted permissions against the approved version. A system marking APPROVED early yet acting on a wrong-version decision still fails the control objective.

Signals worth investigating include: the same person requesting and approving via two accounts, rapid bulk approvals, approver group edits right before sensitive requests, post-deadline activations, privileges persisting after revocation, or target actions lacking a corresponding grant.

## 12. Design exercise and acceptance testing

### Practice scenario

An on-call engineer needs to restart `svc-72e8` to handle an incident. A hypothetical policy requires two independent approvers, one activation, and a maximum 20-minute duration. While waiting, the requester adds config-edit permission. After dispatching provisioning, the target API times out.

### Design tasks

1. Define mandatory request fields, authority of the two approvers, and defenses against self-approval via another account.
2. Specify a new version when config-edit permission is added and how old-version decisions are invalidated.
3. Distinguish activation deadline, grant duration, and when privileges must end.
4. Design an operation ID for one activation, target permission lookup, and timeout handling.
5. Identify evidence required to prove privileges appeared only after valid approvals completed.
6. Describe revocation if the request is canceled while the target already granted access before the backend received a response.

### Reference solution approach

Freeze each version's content so approval decisions have an unambiguous reference target. Adding config edits alters privileges, so it must pass through appropriate decisions for the new version. Never combine decisions across two versions. Before activation, verify sufficient decisions, current conditions, and the single-grant limit.

If the API times out, keep a reconciliation-needed state and query the target system using the operation ID or supported reference. Never blind-retry provisioning. If privileges already appeared, verify scope and expiration; if the request was canceled or the grant is invalid, execute revocation and record the outcome. Declare access ended only when verification grounds matching the target system exist.

### Test matrix

Execute in an authorized lab environment with test permissions and resources.

| Test case | Expected outcome |
|---|---|
| No decision or only one of two required decisions | No effective privileges created |
| Two independent approvers approve same version and all conditions pass | Exactly one grant created with exact rights and duration |
| Same person approves via two accounts | Fails two-independent-approvers check |
| One decision arrives for an old version | Cannot satisfy requirements for the new version |
| Modifying resources, operations, or duration post-approval | Cannot reuse old decision to provision expanded rights |
| Decision revoked, request canceled, or past activation deadline | Blocks new provisioning and cleans up any grant that may have formed |
| Target API times out then receives same operation ID again | Reconciles; does not create duplicate grants or extend beyond approval |
| Target supports only a role broader than approved request | Does not automatically grant the broader role |
| Mandatory controls like broker channel or activity evidence unavailable | Handled per defined policy, never silently bypassed |
| Grant expires while session stays open | Blocks further privileged actions per design; verifies revocation and session handling |
| Access exercised via another standing admin account | Separate access path detected; narrow JIT grant not treated as bounding all subject rights |

Outcomes must be proven using state and logs on both the orchestrator and target systems. A UI displaying "approved" or "expired" is insufficient to replace evidence of actual privileges.
