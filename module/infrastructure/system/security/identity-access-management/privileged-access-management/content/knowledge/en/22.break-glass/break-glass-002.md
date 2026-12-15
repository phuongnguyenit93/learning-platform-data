# Activation criteria

## 1. Break-glass activation is a bounded decision

Break-glass is an emergency access mechanism prepared to handle situations where the normal administrative path cannot meet critical recovery or response needs. In Privileged Access Management (PAM), this mechanism may cover outages of the IdP, PAM, privilege activation workflows, or a dependent component.

Activation criteria must answer: which situations are permitted, who holds authority, what work is to be performed, by which path, and when it must end. Having emergency permissions prepared on an account does not mean anyone holding credentials may use them at will.

After this lesson, the learner will be able to:

- Distinguish genuine emergency needs from normal workflow inconvenience.
- Build activation criteria based on impact, timing, and normal access path capability.
- Define authority along with escalation branches when approval or communication systems are affected.
- Bound scope, duration, and evidence for a single use.
- Test activation decisions and stop conditions in an authorized environment.

The incident levels, durations, roles, and forms in this lesson are design examples. They must be tailored for the organization by service owners and access control owners.

## 2. Scenario: PAM fails to open a session while a service needs recovery

The payment service is disrupted. The assigned on-call engineer needs to perform a recovery task on `app-pay-01`, but the PAM broker cannot create a session. An emergency path has been prepared for that exact system and eligible personnel.

Do not activate solely based on the statement “PAM is broken.” Determine the service impact, the task requiring privileges, the status of normal paths, and why waiting for the defined response time is not possible.

If the broker only fails for one client while another normal administrative path remains operational, sufficiently secure, and meets the required timeframe, that path may be used. If the failure eliminates all ability to perform the necessary recovery task, break-glass criteria may be evaluated per policy.

The decision does not permit expanding from “recover payment-worker on one host” to “use all administrative privileges for the entire shift.” Emergency scope must remain tied to the defined objective.

## 3. Types of situations that may warrant consideration

| Situation category | Issue to verify | Potentially relevant recovery scope |
|---|---|---|
| Identity path unavailable | Unable to authenticate via normal administrative path | Restore access or execute critical tasks via a prepared independent path |
| PAM/PIM workflow locked out | Unable to activate valid privileges due to failed dependency | Fix configuration or restore activation capability |
| Misconfigured policy causing lockout | Required administrators cannot fix the issue via normal path | Restore access configuration within permitted scope |
| Identity component suspected compromised | Normal path may no longer be trusted even if still working | Respond using the emergency path designed for that situation |
| Severe incident requiring timely action | Access delay increases impact beyond organizational tolerance | Defined containment or recovery tasks |

Microsoft cites emergency access examples such as unavailable federation, unusable normal authentication methods, or locked-out role activation workflows. These examples illustrate preparing for both technology and operational dependency failures; they do not automatically grant emergency usage rights for every similar case. [Microsoft emergency access guidance](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

Not every incident requires break-glass. A severe incident can still be handled through the normal path if that path remains trustworthy and meets requirements. Conversely, a still-working sign-in path does not automatically mean it is appropriate when the identity system itself is under investigation.

## 4. Task-driven activation criteria set

A single use may only be permitted when the following condition groups are met per policy:

1. **Sufficiently severe or urgent need:** current or imminent impact meets defined organizational criteria.
2. **Necessary and specific task:** clear knowledge of what the privileges will be used to contain, recover, or protect.
3. **Normal path unsuitable:** unavailable, no longer sufficiently trusted, or unable to meet permitted response times.
4. **Right subject and authority:** operator and decision-maker satisfy the authorized procedure.
5. **Suitable emergency path exists:** access capability is prepared, usable, and does not wrongly depend on the failing component.
6. **Boundaries and accountability exist:** scope, duration, stop conditions, recording, and reconciliation are defined.

Do not use a simple scoring formula to offset prohibited conditions. For instance, very high impact does not legitimize an unauthorized person using someone else's credential.

Some data may initially be incomplete. Policy must specify the minimum data required for a decision, what may be added later, and who is accountable. “Root cause not yet fully known” differs from “requester identity not yet verified.”

## 5. Determining impact and urgency

Impact may relate to critical services, risk of data loss, continued incident propagation, or loss of access control. Organizations should define thresholds using observable business and technical criteria.

Do not rely solely on the requester self-flagging the highest severity. There should be basis such as service status, monitoring events, coordinator confirmation, or response team intelligence.

Urgency must tie to a decision window. If a task can wait for the normal entitlement workflow without exceeding acceptable impact, break-glass is usually not yet required.

However, do not force operators to try every imaginable workaround or wait out a fixed timer while impact escalates rapidly. The procedure should have a short checklist, bounded wait time, and clear authority to switch branches.

The decision rationale may be recorded as follows:

```text
Observed impact:
  Critical service unresponsive; defined recovery task must be executed.

Consequence of waiting:
  Projected to exceed the handling window permitted by the coordinator.

Normal path:
  Unable to establish session; minimal checks indicate an issue at the relevant component.

Proposed emergency scope:
  Recovery task only on designated resource, with a re-evaluation checkpoint.
```

This rationale must be verified against the actual situation, not treated as copy-paste text making every request automatically qualify.

## 6. Checking the normal path before switching branches

A minimum verification set should be pre-defined by architecture. It may cover authentication capability, approval delivery, privilege activation, credential retrieval, and opening a session to the right resource.

Distinguish the following cases:

| Observation | Meaning to consider | Sufficient on its own to activate? |
|---|---|---|
| One user enters a wrong password | May be user error or an individual account issue | No |
| An authenticator is lost but a backup method works | Can be handled via an already permitted path | Not automatically |
| Request denied due to lack of permission | May be a control working properly | No |
| Broker cannot open a session to the resource needing recovery | May be a related administrative path failure | Evaluate impact, alternate paths, and authority |
| IdP is suspected compromised | May no longer be safe to trust the normal path | Requires response decision and suitable independent path |
| Normal approval is pending without urgent impact | Need to bypass workflow not yet proven | No |

Do not turn break-glass into a workaround for a valid policy denial. If a user needs new permissions for routine work, follow the appropriate provisioning or exception workflow rather than using an emergency account to grant themselves permissions.

Record checks performed, results, and timestamps. During an incident, a brief evidence-backed note is more useful than a generic “tried everything.”

## 7. The emergency path must fit the failure mode

Independence is relative to a specific failure mode. A backup path that still requires an external IdP will not solve an outage of that external IdP.

AWS documentation distinguishes emergency access configurations via direct federation when IAM Identity Center is unavailable while the IAM data plane and external IdP remain operational. If avoiding dependency on that IdP is desired, a different break-glass design must be evaluated. This example shows why operational assumptions for each path must be read carefully. [AWS emergency access guidance](https://docs.aws.amazon.com/singlesignon/latest/userguide/emergency-access.html).

Before activation, check whether the selected path resolves the actual failing dependency:

- Can credentials be retrieved if the normal vault is unavailable?
- Can decision-makers reach backup communication channels?
- Do devices and authentication methods still support the emergency flow?
- Does the network path share the same point of failure as the normal path?
- Does the emergency role require activation through the very workflow that is broken?

These issues must be prepared and drilled beforehand. Do not assume any role can be created or any secret retrieved after administrative privileges are locked out.

If the backup path also fails to meet needs, switch to an authorized recovery or support plan. Do not attempt to seize or expand privileges out of scope merely because the first emergency branch failed.

## 8. Activation authority and roles in the event

A design may distinguish the detector/requester, incident coordinator, activation approver, and operator. Roles may be held by the same individual in certain policy-permitted cases, but this must be stated explicitly.

For particularly sensitive actions, an independent verifier or two-person participation via a supported mechanism may be required. Do not impose multi-person requirements purely on paper if no one can fulfill them in the expected scenario and no alternate branch exists.

Separate three types of decisions:

| Type | Meaning |
|---|---|
| Pre-authorized by policy | Defines who may act in specific situations and boundaries |
| Per-event approval | Confirms this single use meets conditions and scope |
| Post-use review | Reconciles decisions, actions, and outcomes to identify deviations and improvements |

Post-event review does not turn an unauthorized use into pre-approved. Conversely, if policy pre-authorizes a qualified individual to act in a last-resort emergency branch, do not demand an impossible normal approval on top of it and render that branch useless.

A last-resort branch must be clearly designed: incident type, authorized actors, maximum privilege level, notification method, and check-in checkpoint. This is pre-defined authority, not the operator inventing authority on the spot.

## 9. Activation scope must fit the task, not expand arbitrarily

An activation should define at minimum:

- Relevant system, tenant, resource, or administrative domain.
- Recovery or containment objective and expected tasks.
- Account, role, or credential to be used.
- Operator and basis of authority.
- Start time, duration, or re-evaluation checkpoint.
- Conditions requiring stop, scope expansion, or handoff of ownership.

If an emergency account has broad technical permissions due to platform recovery requirements, the task scope must still be bounded and monitored. Do not call that account strict least privilege if it retains more permissions than the current task needs.

When a narrower capability option meets the need, use it per the prepared architecture. However, do not assume every platform can grant JEA or JIT privileges while the provisioning system itself is down.

New scope needs re-evaluation. Restoring an access policy does not permit reading unrelated business data or creating long-lived credentials for future work.

## 10. Authentication and devices during emergency use

Break-glass does not default to dropping MFA. It may require strong methods with different dependencies from the normal path, prepared administrative devices, and proper credential custody.

Microsoft's emergency access guidance discusses using strong authentication methods distinct from normal administrative accounts and controlling dependencies that could cause lockout. Therefore, designs must specify what changes in the emergency branch rather than broadly describing it as “turning off all controls.” [Emergency access requirements](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

Before use, verify the subject and credential delivery path. An urgent message from an unfamiliar account is insufficient to hand over secrets. If the normal identity channel is untrusted, use the authorized backup verification procedure.

If a workstation is suspected compromised, do not load emergency credentials onto it just because the work is urgent. Select an administrative environment per the designed plan or transfer to someone capable of using the proper path.

Do not place password values, private keys, OTPs, or recovery codes into the activation record. The record only needs managed references and accountability evidence, not copies of secrets.

## 11. Minimum evidence immediately upon activation

A record may start brief but must suffice to explain the decision. The following example is an internal model, not a product payload:

```json
{
  "activation_id": "BG-LAB-2202",
  "incident_reference": "INC-LAB-711",
  "trigger_type": "normal-access-path-unavailable",
  "observed_impact": "Critical service recovery requires an administrative action",
  "normal_path_evidence_reference": "diag-lab-711",
  "authority_reference": "emergency-policy-v4-section-b",
  "decision_owner": "incident-commander-lab",
  "executor_reference": "operator-an",
  "emergency_path_reference": "approved-recovery-path-a",
  "target_scope": ["asset-app-pay-01"],
  "task_scope": "approved-service-recovery-task",
  "review_deadline_reference": "server-managed-review-point-711",
  "notification_reference": "incident-channel-event-42"
}
```

Fields must be verified according to procedure. A client-supplied `authority_reference` string does not prove authority on its own; it points to the policy or decision requiring verification.

If ITSM is down and policy allows recording via a backup channel, a managed temporary identifier may be used and reconciled later. Do not fabricate a pre-approved ticket or lose history just because the primary intake system is unavailable.

Record timestamps, basis, decision-makers, and what was unknown at the time. When adding information later, preserve change history instead of rewriting the initial decision as if all facts were known upfront.

## 12. Activation decision model

The pseudocode below illustrates the chain of accountability; it does not grant actual privileges and does not replace a policy engine:

```text
function assessEmergencyActivation(event, operator, verifiedContext):
    if normalTrustedPathMeetsRequiredResponseNeed(event, verifiedContext):
        return USE_NORMAL_PATH

    if not eventMeetsApprovedEmergencyCriteria(event, verifiedContext):
        return NOT_ELIGIBLE_FOR_BREAK_GLASS

    if not specificNecessaryTaskDefined(event):
        return CLARIFY_SCOPE_OR_ESCALATE

    if not operatorIsAuthorizedForEmergencyPath(operator, event):
        return ESCALATE_TO_AUTHORIZED_PERSON

    authority = resolveApplicableDecisionAuthority(event, verifiedContext)
    if authority is UNKNOWN:
        return FOLLOW_PREDEFINED_LAST_RESORT_OR_STOP

    path = selectPreparedPathForFailureMode(event, verifiedContext)
    if not pathIsUsableAndAppropriate(path, event):
        return FOLLOW_APPROVED_RECOVERY_ALTERNATIVE

    if not boundedScopeAndReviewPointDefined(event):
        return DEFINE_REQUIRED_BOUNDARIES

    recordActivationBasisAndNotify(event, operator, authority, path)
    return AUTHORIZE_BOUNDED_EMERGENCY_USE
```

The name `FOLLOW_PREDEFINED_LAST_RESORT_OR_STOP` does not let the operator invent an unlimited exception. It simply represents two pre-defined branches: if an appropriate last-resort branch exists, apply it under exact conditions; if no authority exists, escalate via the authorized recovery/coordination process.

Authorizing emergency use does not mean the task has succeeded. Session management, action evidence, and stop conditions must continue to be enforced.

## 13. Situations lacking sufficient basis for activation

| Request | Why it is insufficient | Appropriate direction |
|---|---|---|
| “Approval takes too long” | No urgent impact or access path failure | Coordinate approval through the workflow |
| “I need higher permissions than my current role” | Likely a routine access provisioning need | Evaluate privileges and job scope |
| “I forgot my authenticator” | A valid backup recovery path may exist | Recover authentication method per procedure |
| “Handover deadline is approaching” | Schedule pressure does not create emergency authority | Coordinate tasks and owners |
| “I am an admin so I can use this account” | Usage conditions and scope not established | Check policy and accountability |
| “There is an incident so use all permissions” | Incident does not define task and boundaries | Clarify objective and required privileges |

A block caused by an account or device failing policy must be investigated for root cause. Do not treat a properly functioning control stopping access as a platform failure to justify a bypass.

If new information arises that increases impact, re-evaluation is possible. An “ineligible” ruling is not a permanent ban; it reflects the data and authority at that point in time.

## 14. Duration, re-evaluation, and stop conditions

Activations must have a review checkpoint suited to the work. There is no universal duration for all incidents, yet no activation should be granted without a subsequent check-in point.

Re-evaluation triggers may include the task no longer being sufficient, needing additional resources, reaching the time checkpoint, operator handoff, or signs that the emergency path is no longer trustworthy.

Stop or return to the normal path once required administrative capability is restored, the emergency objective is complete, or usage authority ends. If continuation is needed, document the basis for extension or new scope.

Distinguish task duration from recovery account readiness. Some architectures require emergency accounts to remain present and ready long-term. Closing an incident does not mean arbitrarily deleting or disabling all recovery paths; conclude the single use and handle sessions, temporary permissions, and credentials by design.

If a secret was disclosed or control may have been lost, evaluate rotation and dependencies. Do not treat an “incident closed” label as proof that credentials were handled.

## 15. Monitoring and post-use reconciliation

Every emergency path use must be visible to accountable parties. If primary alerting is affected, use a pre-designed backup recording and notification channel rather than silently skipping it.

Post-use reconciliation should determine:

- Did activation conditions match policy and facts at the time?
- Did the decision-maker and operator hold proper authority?
- Did actual actions stay within the authorized objective and scope?
- Do any permissions, sessions, tokens, changes, or credentials still require cleanup?
- Which failure point forced break-glass use and what needs improvement?

Investigations must be evidence-based rather than assuming every emergency use is abuse. Conversely, a successful recovery does not automatically prove every action stayed within scope.

NIST SP 800-61 Rev. 3 places preparation, detection, response, and recovery within broader risk management. For break-glass, a useful practice is feeding lessons learned back into policies, recovery paths, and drill plans rather than just filing a report and closing. [NIST incident response guidance](https://csrc.nist.gov/pubs/sp/800/61/r3/final).

## 16. Testing criteria with tabletops and labs

Drills are not real incidents. They need a plan, briefed participants, authorized resources, and alert classification. Do not cause a production outage just to see if activation criteria trigger.

| Scenario | Expected outcome |
|---|---|
| Critical service down, normal path broken, right person and backup path | Bounded emergency scope may be permitted per policy |
| Single user sign-in failure, another normal path meets need | Do not auto-activate break-glass |
| Valid permission denial during routine work | Route to access request flow; do not use emergency account |
| IAM Identity Center down but backup path relies on also-failing IdP | Detect mismatch between path and failure mode |
| Primary approval system unavailable | Apply backup authority branch properly; do not drop workflow |
| ITSM down but policy allows temporary record | Record minimum via permitted channel and reconcile later |
| Requester outside authorized list | Escalate to authorized person; do not hand out credentials arbitrarily |
| Scope needs expansion after start | Evaluate and record new decision appropriately |
| Normal path recovers mid-operation | Evaluate stopping or switching back to normal path |
| Checkpoint expires while work is incomplete | Re-evaluate; do not auto-extend indefinitely |
| Emergency path suspected untrusted | Stop or switch to an authorized alternative |
| Task completes but temporary tokens/permissions remain | Detect and clean up before closing the use |

Drill evidence must demonstrate decision quality, not merely that sign-in succeeded. A technical path might work while authorized decision-makers are missing, or activation criteria might be sound while the runbook depends on the very failing component.

## 17. Practice building activation criteria

Pick a specific failure mode in a lab, such as a PAM broker unable to create sessions during simulated service recovery. Define the impact, required task, normal path checks, and decision timeline.

Write criteria for allowing and disallowing activation, list of authorized roles, backup communication branches, and usage limits. Describe the emergency path alongside the assumptions it requires to operate.

Finally, run a tabletop with one qualifying scenario and one convenience-only scenario. The exercise succeeds when participants make consistent decisions, preserve proper authority, define useful boundaries, and know clearly when to stop or re-evaluate.
