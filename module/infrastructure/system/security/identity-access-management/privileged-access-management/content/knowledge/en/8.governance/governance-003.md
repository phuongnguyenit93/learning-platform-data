# Access approval policy

In Privileged Access Management (PAM), an **access approval policy** defines which access requests are reviewed, who or what mechanism holds authority to approve, what conditions are required, and how far a decision extends. The policy ensures privilege grants for administrative accounts, service accounts, and sensitive infrastructure rest on consistent criteria rather than depending on who happens to be on call or how urgent a chat message sounds.

This lesson belongs to the **Governance** chapter and focuses on policy design and governance. The goal is to connect decision authority with entitlement inventory, ownership, least privilege, JIT/JEA, vault credential management, session monitoring, and evidence for audits or incident response.

The matrices, timeouts, and data models below are internal design examples. They are not mandatory requirements for every organization or configurations directly applicable to a specific PAM product.

## 1. Learning outcomes

After this lesson, you can:

- Distinguish approval policy from authentication, change approval, and grant enforcement.
- Define scope, policy owner, sources of authority, and approver roles.
- Design risk-based rules with explicit handling of missing data and conflicts.
- Govern segregation of duties, delegation, exceptions, and emergency access.
- Bind decisions to specific request content, policy versions, and time bounds.
- Verify operational effectiveness through end-to-end evidence from request to actual privilege, not merely click counts.

## 2. What does an approval policy decide?

A verifiable policy must answer:

1. Who is eligible to submit requests for this privilege type?
2. Which resources, operations, and usage purposes are in scope?
3. When may decisions be automated, and when is a human approver required?
4. Where do approvers derive authority, and whom must they be independent from?
5. Which rules cannot be bypassed by an ordinary approval?
6. Which request version does the decision cover, how many uses are allowed, and for how long?
7. What happens on denial, expiration, missing data, or control unavailability?
8. Who is accountable for exceptions, policy changes, and enforcement evidence?

A statement like “production access needs manager approval” is insufficient. It fails to specify which manager, over which resources, whether self-approval is barred, whether secret export is allowed, or how post-approval request edits are handled.

### Distinguishing control layers

| Layer | Function | Limitation |
| --- | --- | --- |
| Authentication | Identifies person or workload | Does not itself authorize privileged work |
| Request eligibility | Defines which subjects may request which privilege types | Does not itself approve individual uses |
| Approval policy | Defines decision rules and authority | Does not itself create privileges on target systems |
| Request approval | Approves specific content per policy | Does not authorize expanding beyond approved content |
| Provisioning and enforcement | Creates grants, limits actions and resources | Must verify decision validity and current conditions |
| Monitoring and revocation | Observes use and ends privileges | Does not automatically undo actions already taken |

Change approval also differs from access approval. An approved application change does not automatically grant every group member administrative rights to execute it. Organizations may link both workflows, provided they specify which decision covers the work and which covers access privileges.

MFA is an authentication condition that may apply to both requesters and approvers. It does not replace approval authority or required independence between the two parties.

## 3. Establishing governance accountability

| Role | Responsibilities to clarify |
| --- | --- |
| Policy owner | Maintain objectives, scope, versions, review cadence, and gap remediation accountability |
| System/business owner | Confirm access need, operational impact, and intended purpose |
| Technical owner | Define least privilege, resources, and control enforceability |
| Information security or risk management | Contribute risk criteria, independence conditions, and exception governance under authority |
| PAM operations | Implement workflows, integrate data sources, grant/revoke access, and retain evidence |
| Designated approver | Decide within scope of authority, review content, and record appropriate rationale |
| Independent reviewer | Assess design and practice, identify gaps, and track remediation |

One person may hold multiple roles if the organizational model allows, yet must still meet segregation-of-duties conditions for specific decisions. The PAM operator role does not inherently grant power to edit all policies or approve all requests.

Service account owners, credential managers, and resource owners may be distinct parties. Policy must specify who confirms need, who is accountable for consumers, and who holds authority to authorize credential issuance.

## 4. Defining inputs and data trustworthiness

A policy can make sound decisions only when input attributes come from trustworthy sources.

| Input | Example | Source to verify |
| --- | --- | --- |
| Subject | Person, workload, eligible group, active status | Identity source and authentication mechanism |
| Resource | Identifier, tenant, environment, sensitivity level | Inventory and resource management source |
| Requested privilege | Operations, roles, ability to modify or read data | Entitlement catalog and actual target capability |
| Purpose | Allowed use case, incident, change, support | Managed records and accountable unit |
| Credential | Direct issuance vs. brokered use, long-lived vs. short-lived | Credential management source and issuance mechanism |
| Time | Work window, activation deadline, duration | Trusted time source and approved data |
| Risk signals | Impact level, control health, access context | Controlled sources with defined freshness |
| Approver | Role, scope of authority, delegation | Ownership and role management sources |

Do not let requesters self-declare production as development to obtain a lighter approval path. Do not treat an `approved` string inside a ticket or a client-supplied `is_admin_request=false` flag as trustworthy decisions.

Policy must define behavior when data is missing, stale, or conflicting. For example, a resource with an unverified environment can transition to needing additional data without granting access in the meantime. Do not default it to low risk just to keep the flow moving.

If a source lacks authority over the field in question, being the most recently updated is insufficient reason to trust it. Define source precedence rules and record conflicts for resolution.

## 5. Classifying requests by risk

Risk may depend on:

- Sensitivity of the resource and environment.
- Set of operations, ability to alter data, or system control.
- Blast radius: single object, single system, or multiple systems.
- Ability to extract and use credentials outside controlled channels.
- Duration, activation count, and revocation conditions.
- Subject type, purpose, and evidence quality.
- Health of mandatory controls such as brokers or activity logging.

Do not classify solely by role names like `reader` or `operator`. A privilege to read secrets can carry greater impact than a limited change privilege on a test resource. Examine actual capabilities and relevant entitlement paths.

### Illustrative matrix

| Request type | Decision approach an organization may choose | Core conditions |
| --- | --- | --- |
| Narrow operation on practice resource | Automated decision under approved policy | Verified identity and target, narrow scope, bounded limits |
| Restart a production service | Service-accountable approver; add independent role if policy requires | Valid use case, resource, work window, and execution channel |
| Modify admin privileges or broad-impact config | Multiple independent roles based on impact | Escalation path review, rollback capability, and evidence |
| Export sensitive credentials | Special flow or deny if prohibited in that scope | Must not be replaced by ordinary approval |
| Workload obtaining short-lived credential for defined job | Automated per-request decision under policy and workload identity | Trusted workload–resource binding, condition re-evaluation |
| Missing owner or unidentified resource | Hold for verification or deny per rules | No grant while mandatory conditions are unclear |
| Emergency | Separately governed emergency flow | Dedicated subject, activation criteria, duration, and evidence |

The matrix is a starting point. Thresholds and roles must be concrete enough for two operators to apply them consistently to the same request.

## 6. Approver authority and segregation of duties

### 6.1. Scoped approval authority

Approvers must hold authority over the system, privilege type, and impact level under consideration. An HR manager may confirm an employee’s assignment yet lack sufficient knowledge or accountability to approve control over a shared platform.

Organizations may combine manager need confirmation with resource owner authorization. Clarify what each role decides, avoiding collecting multiple signatures where nobody truly owns the granted access.

### 6.2. Independence based on root identity

Where policy requires independence, beneficiaries must not self-approve using a second account. The system must compare appropriate root identities, not merely usernames.

If two approvers are required, one person belonging to two groups must not count as two independent people. If the requester is also the resource owner, route to a designated alternate under policy; do not waive independence for convenience.

Permissions to edit approver groups, ownership, risk thresholds, and policies must also be controlled. A subject can influence decisions without clicking approve if they manipulate routing data so their own requests auto-approve.

### 6.3. Delegation and escalation

Delegation requires a delegator, delegate, scope, timeframe, and basis. Delegated authority should not be implicitly infinitely re-delegable. The system must detect ineligible delegates or out-of-policy delegation chains.

Timeout escalation routes to a designated authorized person or role. It must not turn an undecided request into an approved one.

Notifications only support operations. Approval actions must be authenticated and bound to the exact request; do not allow link previews or GET requests to trigger decisions. Do not rely on forwarded emails as sole proof of authority.

## 7. Mandatory rules, conflicts, and decision outcomes

### 7.1. Approval cannot override every constraint

Policy must distinguish:

- Conditions to enter the review flow.
- Decisions an approver is authorized to make.
- Constraints an ordinary approval cannot override.
- Conditions eligible for exception via a separate authority and process.

For example, if policy prohibits credential export for production identities in brokered operations, a manager clicking approve does not make a password export request valid. Choose a permitted method or use a genuinely authorized exception process if the organization allows that exception type.

Not every condition is eligible for exception. The organization must explicitly define which conditions and corresponding authorities apply.

### 7.2. Multiple applicable policies

A request may be governed by rules for system, resource, identity type, and credential. Define combination semantics, for example:

- Mandatory denies take precedence over ordinary approvals.
- Action and resource restrictions must all be satisfied concurrently.
- Duration limits take the strictest applicable bound.
- Additional approval roles must satisfy stated independence criteria.
- Only properly verified, authorized exceptions may alter waivable constraints.

This is one design approach, not default semantics of every engine. Implement and verify the exact published combination rules. Do not let later rules silently overwrite an earlier blocking condition.

### 7.3. Outcomes to distinguish

| Outcome | Meaning |
| --- | --- |
| `DENY` | Request is not permitted under applicable conditions |
| `NEEDS_DATA` | Insufficient data to decide; do not create privilege while waiting |
| `REQUIRES_APPROVAL` | Eligible to route to approvers; privilege not yet granted |
| `POLICY_APPROVED` | Automated mechanism approved under policy for the exact request |
| `HUMAN_APPROVED` | Required human decisions obtained for exact content |
| `ROUTE_TO_EMERGENCY_PROCESS` | Requires separate emergency flow; does not itself grant privilege |

Even after approval, perform pre-grant checks. If no matching allow rule exists, deny by default. Policy should not fall back to temporary admin access just to avoid blocking work.

## 8. Binding decisions to requests and time

A decision must reference at least:

```text
Request ID + content version
+ beneficiary subject + execution identity
+ action + resource + purpose/use case
+ usage conditions + time window
+ applicable policy version and decision
```

If resource, action, subject, credential delivery mode, or duration changes, re-evaluate. Do not combine a decision on an old version with a decision on a new version to meet approver counts.

### Time milestones to separate

| Milestone | Purpose |
| --- | --- |
| Decision timeout | Closes or escalates requests lacking timely approval |
| Activation deadline | Prevents using stale approvals to create grants too late |
| Grant duration | Bounds privilege from activation time per design |
| Absolute end time | Cuts off privilege no later than the latest permitted boundary |
| Policy version/validity | Determines which rules apply and governs transitions |

For instance, policy may cap grants at 20 minutes and require termination within an approved work window. Actual expiration takes the earlier of the two bounds. Twenty minutes is an illustrative choice, not a universal default for every privilege.

Before granting, the backend verifies the request is not canceled, the decision is not revoked, conditions still hold, and current policy permits proceeding. When policy changes, transition rules must define when prior decisions remain usable; do not assume past approvals remain valid indefinitely.

## 9. Example policy for brokered production operations

The following specification is **illustrative YAML modeling a policy**, not syntax for a specific product:

```yaml
policy_id: PAM-PROD-OPERATIONS
version: 7
state: active
owner_ref: team-access-governance
scope:
  subject_type: human
  management_domain: acme
  environment: production
  use_case_family: controlled_service_operations
default_decision: deny
conflict_resolution: mandatory_deny_overrides_ordinary_approval
required_inputs:
  - verified_subject
  - verified_resource_scope
  - active_use_case
  - authoritative_work_reference
  - current_ownership
missing_required_input: needs_data_without_grant
approval:
  mode: human
  required_roles:
    - resource_service_owner
    - independent_operations_approver
  distinct_people_required: 2
  requester_may_approve: false
  bind_to_request_version: true
  bind_to_policy_version: true
  escalation_may_auto_approve: false
grant_constraints:
  maximum_duration_minutes: 20
  maximum_activations_per_request: 1
  must_end_within_approved_work_window: true
mandatory_controls:
  execution_channel: pam_broker
  arbitrary_shell_allowed: false
  credential_export_allowed: false
  activity_evidence_required: true
  unavailable_control_result: no_grant
policy_change_control:
  independent_review_required: true
  migration_rules_required: true
```

Two approvers is an illustrative choice for this work category. Policies for workloads or other environments may differ, but must be defined separately rather than borrowing this flow and skipping inconvenient steps.

Flags like `activity_evidence_required` must correspond to verifiable real-world capability. If the broker cannot record activity when policy treats it as mandatory, do not proceed with granting and merely record that “logging requirement is configured.”

This policy also does not itself enumerate every use case’s operation and resource catalog. The backend must pull the exact permitted set and scope the grant to the specific request. Do not grant across all of production merely because the request falls within the production policy’s scope.

## 10. Automated decisions and service accounts

Policy may permit automated approval when conditions are explicit, verified from trusted sources, and impact is controlled. This differs from having no approval: the engine must still render a decision for the specific request under an authorized policy.

For workloads, distinguish:

1. An authorized party approves the workload–resource–privilege model.
2. On each issuance or renewal, the system verifies the workload’s identity and conditions remain valid.
3. The issuer creates a credential or grant with real scope and expiration.

Do not require a human to click approve for every short-lived credential issuance if the chosen model is controlled automated issuance. At the same time, do not let a workload change its purpose, expand resources, or renew indefinitely beyond approved conditions.

Machine identities must authenticate via appropriate mechanisms. A caller sending `subject_type=workload` is insufficient to enter an automated flow. Subjects able to modify policies or attribute sources must also be controlled to prevent self-expansion of privileges.

Service credential rotation requires coordinating with consumer owners and dependencies. Approving permission to perform rotation does not replace change impact assessment; conversely, an agreed rotation plan does not grant everyone access to read current secrets.

## 11. Timeouts, missing controls, exceptions, and emergencies

### 11.1. Non-responsive approvers

Remind, escalate, or expire per defined rules. Do not treat silence as approval in a workflow requiring an explicit decision. To reduce delays, maintain backup owners, on-call schedules, prioritization criteria, and complete request data.

Wait times may be measured to improve operations, but speed targets must not justify dropping authority or independence checks.

### 11.2. Unavailability of identity, ownership, or broker sources

Policy must specify behavior per failure type. When mandatory conditions cannot be verified, do not issue privileges under the normal flow. If backup or emergency mechanisms exist, apply them strictly under their own rules.

Do not fall back from brokered access to direct password issuance during broker failure if policy prohibits secret export. That changes mechanism and risk, requiring a separate authorized basis.

### 11.3. Time-bounded exceptions

An exception record should contain the target subject, constraint to waive, rationale, impact, decision authority, compensating controls, timeframe, and exit criteria. Exceptions must bind to approved requests or scopes; do not use a single blanket document to approve all future requests.

Expired exceptions must be handled explicitly: block new grants, review existing grants, and remediate dependencies per the defined decision. Do not allow exceptions to continue merely because a data field was never cleared.

### 11.4. Break-glass

Emergency flows must define responders, activation criteria, privilege limits, duration, notifications, and evidence. If normal infrastructure is unavailable, backup plans must explain how subjects are verified and evidence preserved under those conditions.

Post-event reviews assess rationale, actions, and revocation. Do not log retroactive approvals as though approval existed before privilege appeared. Emergency exceptions must retain their proper classification so reports reflect reality.

## 12. Managing policy changes and enforcement

Policies require version history, proposer, reviewer, approving authority, effective timestamp, and transition rules. Changes such as reducing approvers, increasing TTL, enabling secret export, or altering ownership sources can weaken controls across many systems simultaneously.

Before activating a new version, test allowed, blocked, missing-data, and conflict scenarios against practice data or environments. Validate outcomes against policy intent, not merely configuration syntax.

During deployment, track which components run which versions. When an engine loads a new version while a broker or provisioning component still runs an old one, a gap emerges that must be detected. Rolling back to an earlier version also requires justification and review of privileges that may have arisen in between.

A provisioning timeout does not prove no grant exists on the target. Enforcement systems need idempotent operation IDs, duplicate-call handling, and reconciliation. An approval policy limiting grants to one activation loses meaning if retries create extra grants or extend duration.

Similarly, revoking a decision does not automatically terminate all sessions. Revoke permissions and handle tokens/credentials/sessions per target capabilities and verify outcomes. Separate these states so operators do not confuse “revocation requested” with “privilege no longer effective.”

## 13. Evidence and evaluation metrics

### Evidence chain

| Component | Content to link |
| --- | --- |
| Policy | ID, version, scope, authority, and effective timestamp |
| Request | Subject, execution identity, action, resource, purpose, and content version |
| Evaluation | Attributes from which sources at which time, applicable rules, and result |
| Decision | Approver/mechanism, authority, independence, approved content, and timeframe |
| Provisioning | Grant ID, actual privileges at target, timestamp, and activation count |
| Activity | Session, operations, targets, decision outcomes, and execution outcomes |
| Termination | Expiration/revocation, handling of related sessions and credentials, verification result |

Evidence must be protected against unauthorized modification or deletion, with access control and retention per organizational requirements. Do not write passwords, tokens, or private keys into decision logs. Session recordings and task descriptions may also contain sensitive data.

### Metrics to keep distinct

- Percentage of grants with complete evidence of a valid decision prior to privilege taking effect.
- Detected self-approvals, improper authority, or insufficient independence.
- Grants whose scope or duration exceeded approved content.
- Overdue requests, active exceptions, and overdue exceptions.
- Time to decision, split by automated, manual, and priority tier.
- Cases where target privilege state remained unverified after failure or revocation.

For example, if ten grants occurred but only nine have fresh and complete evidence chains, the evidence rate is `9/10`. The remaining grant is unverified and must not be counted compliant simply because no violation log exists.

Processing time metrics must specify start points, end points, and how missing-data, denied, or expired requests are counted. Do not make averages look better by counting only fast-approved requests.

A policy generating many approvals does not prove strong control. Verify whether decisions had proper authority, matched exact content, and actually constrained privileges at the target.

## 14. Exercise and acceptance matrix

### Scenario

An engineer requests to export a production admin password because the broker is failing. The service owner agrees. Current policy prohibits credential export in normal operations, requires two independent approvers, and provides a separate emergency flow. The requester also belongs to the second approver group.

### Design questions

1. Identify which conditions the service owner’s agreement fails to satisfy.
2. Explain why membership in the approver group does not permit self-approval.
3. Propose a decision outcome for the current request and conditions for switching flows.
4. Describe evidence to preserve, including policy version and broker failure.
5. Identify what to check if privilege is later found on the target via another channel.

### Reference solution guidance

The request is invalid under normal flows: credential export is prohibited and independence criteria are unmet. Do not issue the password simply because the owner agrees. If the situation meets emergency criteria, route to the separately governed emergency flow with proper authority, limits, and evidence; otherwise handle or deny per policy.

If privilege already appeared via another channel, determine who or what mechanism granted it, on what basis, with what scope, and address remaining access. Do not merely alter request status so records appear consistent with an unfounded grant.

### Acceptance matrix on practice data or environments

| Test case | Expected outcome |
| --- | --- |
| Complete data meeting automated decision conditions | Decision bound to exact request and policy before grant |
| Two-person requirement with only one decision | No privilege granted |
| One person using two accounts or holding two roles to approve | Not counted as two independent people |
| Approver lacks authority over resource | Decision does not satisfy condition |
| Ordinary approval present while violating mandatory constraint | Constraint not bypassed |
| Unidentified environment, owner, or target | Hold for data or deny per rules; not defaulted to low risk |
| Two applicable policies with differing duration caps | Outcome follows published combination rule without exceeding mandatory limit |
| Request edited after one decision | Re-evaluated by version; mismatched decisions not combined |
| Decision expired, revoked, or request canceled | New grants blocked and potentially created privileges addressed |
| Approver unresponsive or escalated | Silence does not auto-convert into approval |
| Broker or mandatory control unavailable | Defined behavior applied; no silent fallback to riskier method |
| Retry after timeout during provisioning | Reconciled without creating extra grants beyond limits |
| Policy version changes while request pending | Transition rules applied, exact version recorded, re-evaluated as needed |
| Emergency flow used | Proper decision type and evidence preserved, closure handled per policy |
| Revocation sent while session remains active | Residual effective privilege detected and handled; not marked complete by UI alone |

An operational access approval policy must yield consistent, properly authorized, clearly bounded decisions. Evidence must connect policy to actual privilege so the organization knows which conditions were met, what gaps remain, and who owns remediation.
