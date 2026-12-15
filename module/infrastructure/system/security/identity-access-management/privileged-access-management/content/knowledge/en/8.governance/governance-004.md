# Emergency access policy

## 1. Purpose of an emergency access policy

In Privileged Access Management (PAM), an **emergency access policy** defines when, who, and how an emergency access path may be used to protect or recover critical systems.

This mechanism is commonly called **break-glass**. It must serve two goals simultaneously:

- Enable reaching systems when normal access processes or components no longer meet the situation.
- Preserve clear accountability, privilege scope, usage duration, and evidence to control risk.

For example, an Identity Provider (IdP) outage prevents administrators from signing in to recover services. A backup path may be necessary. Yet if that path still depends entirely on the failing IdP, the policy exists only on paper.

Emergency access is a pre-designed exception. The label “emergency” does not itself confer administrative rights, replace identity verification, or guarantee credentials are revoked after use.

This lesson focuses on governing this mechanism for administrative accounts, service accounts, and sensitive infrastructure. Durations, incident severities, and configuration fields in examples are design assumptions that must be adapted to real environments.

## 2. When can it be activated?

A situation should be evaluated against three questions:

1. Is there sufficiently severe impact or threat requiring immediate action?
2. Is the normal access path available, trustworthy, and fast enough for that action?
3. Does the activator fall within scope and authority permitted by policy?

Policy must define concrete criteria rather than letting users decide on their own that their task is “urgent.”

| Situation | How to evaluate |
| --- | --- |
| IdP or authentication component fails, preventing normal recovery of critical services | May fit a recovery path prepared for identity failures |
| Vault or PAM gateway unavailable during a severe incident | Use only the backup option designed for that component |
| Evidence indicates the normal identity path is compromised | Assess trustworthiness of identity, device, and control channel before selecting another path |
| Need to isolate a resource to contain impact | Execute within incident response authority and permitted scope |
| Approver unresponsive while work lacks defined emergency impact | Escalate or handle via normal workflow |
| Desire to bypass session recording, command limits, or change procedures | Not itself a valid basis for break-glass |
| Scheduled work where practitioner forgot to request access | Address planning issue; do not convert into an emergency |

“Normal path unavailable” can stem from failure or loss of trust. The two causes require different handling. During suspected compromise, an alternate connection path is not necessarily safe if it still relies on the affected device, credentials, or authentication source.

If the incident management system is also down, policy should permit issuing a temporary incident ID and reconciling later. Do not require a failing dependency to operate before an emergency situation can be recorded.

## 3. Defining scope, accountability, and authority

Every emergency path must link to resources, incident types, and accountable owners.

| Role | Responsibilities to define |
| --- | --- |
| Policy owner | Maintain scope, criteria, exceptions, review schedule, and drills |
| Resource owner | Define recoverability, impact levels, and technical resource requirements |
| Incident commander or coordinator | Confirm objectives, priorities, and coordinate actions within delegated authority |
| Activation authorizer | Approve use per policy path and conditions |
| Access material custodian or issuer | Manage retrieval of credentials, devices, or recovery materials under controlled mechanisms |
| Operator / Performer | Use privileges strictly for objective, log actions, and terminate access |
| Recorder or monitor | Track timestamps, scope, and evidence when automated mechanisms are incomplete |
| Post-use reviewer | Reconcile activation criteria, actual privileges, changes, and revocation outcomes |

One person may hold multiple roles if policy permits. Where two independent people are required, verify actual identities; two accounts owned by one person do not establish independence.

Distinguish:

- **Pre-use approval:** someone renders an activation decision.
- **Activation under pre-delegated authority:** policy authorizes a role to self-activate under defined criteria.
- **Post-use review:** evaluation of the event after it occurred.

Do not record activation under pre-delegated authority as “approved by someone else” if that did not happen. Post-use review also does not retroactively create prior approval.

If an approver is unavailable, apply only pre-designed fallback paths or pre-delegated conditions. Practitioners must not invent new exceptions while actively using access.

## 4. Choosing emergency access forms

### 4.1. Emergency roles via the identity system

Special roles with separate JIT, authentication, and duration settings may be used. This preserves linkage to user identity and reduces standing privileges.

However, it works only when activation dependencies remain operational and trustworthy. A role requiring login through an IdP is not a recovery path for a total authentication failure of that same IdP.

### 4.2. Independent recovery accounts

Some resources may require dedicated accounts or authentication mechanisms when central paths fail.

Determine:

- Which resources genuinely require an independent path.
- Where credentials or authentication factors are protected.
- Who may access them and who monitors usage.
- How narrowly privileges can be scoped.
- How post-use handling is executed.
- How path readiness is verified without exposing credentials.

Do not assume every emergency account must always remain disabled. If re-enabling the account requires an administrative path that is itself broken, the design may be unusable. Readiness state must align with protection mechanisms and failure models, explicitly evaluated rather than governed by a formalistic rule.

### 4.3. Out-of-band recovery media or backup credentials

Some designs require independently stored media, such as authentication devices, recovery credentials, or recovery material authorized for a specific system.

“Backup” does not mean copying secrets into multiple unmanaged locations. Maintain inventory IDs, usage scope, access controls, inspection schedules, and update procedures when credentials change.

Long-lived credentials held for recovery still carry persistence risk. Policy must define protection, testing, replacement, and handling once disclosed to an operator.

### 4.4. Out-of-band console or administrative channel

An out-of-band console or admin channel can assist when normal networks or gateways fail. That channel still has its own authentication, privileges, and dependencies.

Do not treat having a console as grounds to bypass platform authentication requirements. Verify the entire access chain, including device, connectivity, identity, and target execution capabilities.

## 5. Mapping dependencies before an incident

An emergency path is trustworthy only when its required dependencies are understood.

| Failed or untrusted component | Question to answer | Evidence required before declaring path ready |
| --- | --- | --- |
| IdP | Can admins authenticate without depending on the same failure point? | Test results of alternate path and eligible identities |
| Vault | Can required materials be retrieved via an authorized fallback? | Inventory, access controls, and latest test |
| PAM proxy or gateway | Is there a constrained alternate admin channel? | Connection path, target privileges, and usage logging |
| Monitoring system | Where can evidence be recorded if central collection fails? | Local or independent logging and subsequent transfer method |
| Ticketing or communication system | How are events and participants verified? | Backup communication and recording methods |
| Management network | Is there a managed alternate reachability path? | Connectivity test and end-to-end authentication results |
| Time source | How are deadlines and action order determined if clocks drift? | Reference source and method for recording uncertainty |

Consider simultaneous failures as well. For example, an “offline” material does not solve a vault outage if the custodian must sign in via the failing IdP to find instructions or contact details.

Independence must match the scenario. A path cannot be assumed safe merely because it has a different product name or access address.

During suspected compromise, verify participants and use devices and control channels of appropriate trustworthiness. Do not expose emergency credentials over an unverified channel merely due to time pressure.

## 6. Minimum policy contents

A policy should include:

1. Objectives and in-scope resources.
2. Permitted and prohibited activation conditions.
3. Authorized roles, operators, and independence requirements.
4. Normal paths, backup paths, and dependencies of each path.
5. Privilege scope, duration, and renewal process.
6. Authentication, credential management, and monitoring requirements.
7. Fallback plans when a control component is unavailable.
8. Closure, revocation, and target verification procedures.
9. Evidence, post-use review, and deviation handling.
10. Operational testing and update schedule.

The following YAML is an illustrative model, not directly runnable configuration:

~~~yaml
emergency_access_policy:
  policy_id: production-recovery
  version: 3
  accountable_team_reference: team-platform-security
  scope:
    environment: production
    resource_set_reference: approved-recovery-targets
  activation:
    requires_qualifying_incident: true
    requires_incident_reference: true
    permitted_routes:
      - independent_recovery_console
      - preapproved_offline_credential_route
    authority_model: route_specific
    record_actual_authorization_method: true
  access:
    minimum_scope_for_recovery: true
    requested_duration_minutes: 30
    automatic_extension: false
    deadline_enforcement_must_be_documented_per_route: true
  credential:
    disclose_only_to_authorized_operator: true
    record_reference_without_secret: true
    post_use_handling_required: true
  evidence:
    use_central_recording_when_available: true
    fallback_record_reference: approved-independent-record
    mark_recording_gaps_explicitly: true
  closure:
    end_emergency_sessions: true
    handle_exposed_credentials: true
    inspect_relevant_access_changes: true
    verify_target_state: true
    independent_review_required: true
~~~

A flag like `end_emergency_sessions` expresses design intent. It does not prove target systems support or execute it. Each route must document real mechanisms and test evidence.

## 7. Incident declaration and activation authorization

### 7.1. Confirming recovery objective

Before obtaining privilege, record at a minimum:

- Event or threat being addressed.
- Why normal paths cannot meet the need.
- Resources requiring access.
- Planned actions and required privilege level.
- Operator, basis of authority, and authorization method.
- Expected termination deadline.
- Missing controls and policy-permitted compensating measures.

Entries may use a backup mechanism if the central platform is unavailable. Reconcile later into official records while preserving original timestamps and authors.

### 7.2. Checking authority and conflicts

If a path requires two people, distinguish who decides and who uses the privilege. A witness or custodian does not automatically become an approver without authority.

If a path allows a role to self-activate under pre-delegated criteria, verify the person holds the role and the event meets the criteria. Do not alter the record to claim two-person approval just to fit a form.

When mandatory conditions cannot be verified, do not issue new access on that route. Switch to another route only if permitted for that scenario and its own conditions are met.

### 7.3. Scope must be concrete

“Recover system” is too broad to justify arbitrary operations. Broad privileges may genuinely be required in an incident, but must specify target, goal, and why narrower privileges cannot suffice.

Where possible, separate tasks: verify status, restore configuration, check service, then terminate. Do not open privileges across entire infrastructure because one component needs repair.

## 8. Activation, time limits, and renewal

### 8.1. Recording specific usage instances

Each activation requires a unique ID linked to:

~~~text
incident_reference
policy_version
emergency_route_reference
operator_identity_reference
authorization_basis_reference
target_resources
allowed_scope
activation_time
operational_deadline
credential_or_session_reference
known_control_gaps
~~~

Do not record credential values in this record. If a shared account must be used, record enough detail to link the operator to credential retrieval and associated sessions.

### 8.2. Distinguishing operational deadlines from self-expiration

With JIT grants or temporary credentials having proper enforcement, systems can enforce hard deadlines.

With a static recovery password or local account, writing “30 minutes” in a record does not expire the password. That route must specify:

- Which component can close sessions or block actions.
- Who tracks the deadline without automated enforcement.
- How the credential is rotated or disabled.
- How disclosed copies are verified unusable.
- Measures if completion misses the deadline.

Do not report “auto-expired” when only a manual reminder existed. Technical limitations must appear in risk assessments and revocation plans.

### 8.3. Renewal is a new decision

If recovery is incomplete before the deadline, record remaining goals, rationale, scope, and authorized approval for additional time under policy.

Do not let an active session automatically extend privilege. Do not reset the full duration simply because a control plane restarted or an activation call was retried.

Limits on total duration and renewal count should match incident type. Where deadlines cannot be auto-enforced, each renewal still requires tracking and verification, preventing conversion into a permanent admin path.

## 9. Rules during active use

Operators must keep activities within the authorized recovery objective.

Practical requirements:

- Use identity and device per verified route.
- Keep resource and operation scope as narrow as the task permits.
- Record significant changes and rationale.
- Restrict disclosing or copying credentials outside approved mechanisms.
- Do not create persistent access paths beyond assigned goals and authority.
- If protective mechanisms must be modified for recovery, document conditions, scope, and restoration to an acceptable state.
- Protect logs and evidence, even when immediate central forwarding is impossible.
- Report scope changes or new threats to the coordinator per procedure.

JEA — Just-Enough Access — remains valuable in emergencies if the platform supports needed actions. If a situation genuinely requires broad privileges, document why and apply appropriate time, monitoring, and accountability controls.

Emergency access is not solely for humans. If service accounts must be used or modified for recovery, assess dependent workloads. Changing credentials without updating services can trigger additional outages.

If session recording is unavailable, do not claim a complete session record exists. Use permitted compensating options and flag gaps so reviewers evaluate evidence quality accurately.

## 10. Returning to normal paths and ending privilege

Once normal paths recover, coordinators must determine an appropriate handover point. Do not continue using break-glass for convenience.

However, restoring a component does not mean cutting off all running actions blindly without assessing impact. Identify handover points, receiving staff, and incomplete changes.

Access closure should handle each layer separately:

| Layer to handle | What must be verified |
| --- | --- |
| New grant capability | No further grants or credential retrievals from the closed activation |
| Existing sessions | Administrative sessions terminated or constrained per decision |
| Disclosed credentials | Replaced, disabled, or handled per effective mechanism at authentication point |
| Added privileges | Temporary roles, memberships, or assignments revoked |
| Created access paths | Changes enabling future access reviewed and addressed |
| Running tasks | Identities, privileges, and lifecycles controlled; do not assume session close stops background jobs |
| System configuration | Post-recovery state confirmed |
| Backup materials | Updated and re-secured for future readiness |

Changing a password does not guarantee open sessions disconnect. Closing a session does not invalidate password copies. Verify behavior on each platform.

For shared service credentials, replacement must coordinate dependencies. If immediate replacement is not possible, document residual risk, accountable owner, interim measures, and remediation deadline. Do not mark revocation complete when only a plan exists.

## 11. Evidence and post-use review

### 11.1. What to retain?

A review-ready record typically includes:

- Activation conditions and evidence normal paths could not meet the need.
- Policy version and emergency route used.
- Operator, authorizer, or pre-delegated basis.
- Start time, planned deadline, renewals, and end time.
- Actual resources, privileges, and changes.
- Session, credential, and log references without secret values.
- Non-functioning controls and actual compensating measures.
- Revocation, credential handling, and target-state verification results.
- Unresolved items with assigned owners.
- Review conclusions and required improvements.

Data requires appropriate read permissions and retention periods. Do not place all sensitive details into widely distributed reports.

### 11.2. When only local evidence exists

Resource logs, operator notes, or independent channel data may need collection after connectivity is restored.

Preserve source, collection timestamp, and evidence limitations. If clocks were unsynchronized, document uncertainty when reconstructing sequence.

Local logs controlled by a user with full system admin rights have trustworthiness limits. Forward data to independent management where possible and cross-check multiple sources. A hash verifies whether data changed relative to the collected copy; it does not prove pre-collection data was never altered.

### 11.3. Review requires appropriate independence

Reviewers must examine whether activation met criteria, scope was reasonable, and closure has evidence.

Review goes beyond confirming “service restored.” Look for leftover privileges, unhandled credentials, newly created persistent access, and gaps in the backup route.

If resources do not allow immediate independent review, keep status pending and assign an authorized recipient. Do not let the operator mark independent review complete.

## 12. End-to-end example: IdP and PAM gateway unavailable

Assume an incident prevents administrators from using the IdP and PAM gateway to recover a critical service. The organization has an independent console route, separately protected recovery credentials, and a two-person authorization process for this use.

Because the route uses a static password, operational deadlines must be tracked procedurally. The password loses validity only when handled at the authentication store; recording a deadline does not disable it automatically.

| Time | Event | Evidence or condition to record |
| --- | --- | --- |
| 02:00 | Confirm qualifying incident | Incident ID, impact, and why normal paths cannot be used |
| 02:03 | Complete authorization and retrieve backup material | Identities, authority, resources, and material reference |
| 02:05 | Start console access | Operator, scope, and 02:35 operational deadline |
| 02:10 | Perform recovery changes | Purpose, changes, and collectible evidence |
| 02:18 | IdP and PAM gateway recover | Verification results and route-transition plan |
| 02:22 | Hand over to normal path | Recipient, remaining work, and resource state |
| 02:23 | Close emergency session | Session closure confirmed; do not assume old password is invalid |
| 02:25 | Handle credential and update backup material | Authentication-store result and new custody record |
| 02:26 | Verify post-use state | Privileges, sessions, access changes, and residual items |
| Post-incident | Independent review | Conclusions, evidence gaps, and improvement actions |

If the credential cannot be handled at 02:25, keep that layer marked incomplete even if the service has stabilized. Accountable owners must apply permitted interim measures and track until verified complete.

If the console route also depended on the failing IdP, the scenario could not complete as designed above. This is a dependency flaw to catch during drills, not an excuse to invent an unauthorized access path.

## 13. Testing and operational drills

A sound policy requires testing with scenarios reflecting real failures. Start with tabletop exercises and test environments, then conduct authorized operational checks.

Do not break production IdPs, vaults, management networks, or services solely to test break-glass without appropriate scope and control plans.

| Drill scenario | Outcome to prove |
| --- | --- |
| IdP unavailable | Route designed for that failure still authenticates eligible staff |
| Vault unreachable | Fallback retrieves proper material without exposing secrets out of scope |
| Primary approver absent | Backup route or pre-delegated criteria function correctly |
| Unauthorized user requests credential retrieval | Request rejected despite being labeled emergency |
| Session recorder down | Compensating option produces real data and logs gaps clearly |
| Near deadline with work incomplete | Renewal decision or proper closure occurs |
| Central service restarts | Does not reopen activation or reset full deadlines |
| Credential used | Handled at target and recovery material updated |
| Staff or group changes | Only currently eligible staff can access route |
| Normal path recovers | Verifiable handover and emergency access closure succeed |

Test both usability and closure. A path enabling successful login while failing post-use credential management retains a critical gap.

When testing on live systems, pick safe, authorized verification methods. Do not cause repeated failed logins or arbitrary credential changes that lock recovery accounts or disrupt services.

## 14. Governance metrics and improvement

Metrics should reflect both readiness and control quality:

- Resources needing emergency paths vs. those with verified paths.
- Paths overdue for testing or with unverified dependencies.
- Accounts or recovery materials lacking a valid accountable owner.
- Time from incident declaration to properly authorized access.
- Usage counts by scenario type and route.
- Renewals, scope changes, or exception uses.
- Uses lacking complete mandatory evidence.
- Post-use credential handling time and open backlog.
- Residual privileges, sessions, or access changes remaining after declared closure.
- Emergency access uses caused by recurring normal-process issues.

State denominators and scope clearly. For example, if 10 paths exist in the catalog and 8 passed testing in the period, the rate is 8 / 10 for the known catalog. It does not prove every critical resource has a suitable path.

Short access times do not prove a policy is strong if authentication, scope, or revocation failed. Conversely, procedures so complex they are unusable during incidents also require fixing.

Frequent break-glass due to waiting on routine approvals signals a need to fix normal workflows, JIT/JEA scope, or on-call staffing. Do not solve it by normalizing emergency paths.

## 15. Practice exercise: building an emergency path

Select a simulated service and assume the IdP, vault, or PAM gateway can fail independently. Do not use real credentials in exercise documents.

### 15.1. Deliverables

1. Description of qualifying and non-qualifying scenarios.
2. List of resources, accounts, or materials required.
3. Dependency diagrams for normal and emergency paths.
4. Table of roles, authority, independence rules, and missing-person fallbacks.
5. Privilege scope, operational deadlines, and renewal mechanism.
6. Evidence recording method when central systems are down.
7. Session closure, credential handling, and target verification plan.
8. Drill scenario and pass criteria.

### 15.2. Questions that must be answered

- If the IdP fails, how is the operator verified?
- If the vault fails, does material retrieval still depend on the vault?
- If using a static password, what actually invalidates the old password?
- Without automated enforcement, who monitors deadlines and what happens on overrun?
- If one person uses two accounts, does the system detect the conflict?
- Without session recordings, what substitute evidence exists and what is missing?
- If a session closes while background jobs or created privileges remain, who handles them?
- If revocation cannot complete, how is the record kept open and escalated?

### 15.3. Example assessment of a deficient design

A team reports having an emergency account whose password sits in the vault, instructions sit behind the IdP, no backup exists, and only a reminder is scheduled to change the password after use.

That design fails to prove recoverability during IdP or vault outages. A reminder also fails to prove the credential lost validity.

Improvement involves defining target scenarios, designing independent dependencies, controlling backup materials, stating real time bounds, and verifying target credential handling—not merely adding a “break-glass” label to an account.

## 16. Common policy pitfalls

| Pitfall | Consequence | Remediation |
| --- | --- | --- |
| Any urgent task treated as an emergency | Backup path becomes a process bypass | Define criteria and review usage causes |
| Emergency path shares same failure point as normal path | Unusable when needed | Map and test dependencies per scenario |
| Backup credentials copied freely | Unclear who can use them | Inventory, restrict access, and handle after disclosure |
| Paper deadlines with no enforcement | Privileges or credentials remain usable after expiration | State real limits, owners, and target revocation |
| Missing approver triggers self-authorization | Authority expands outside policy | Use only valid fallback paths or pre-delegation |
| Session close treated as full revocation | Credentials, privileges, and tasks may persist | Handle and verify each layer |
| Logging marked complete while recorder was down | Records create false sense of control | Record actual data and gaps |
| Testing only login, not closure | Recoverability exists but risk lingers | Drill activation, handover, revocation, and material updates |
| Service recovery immediately closes access event | Misses credentials, privileges, or post-use review | Track open items until verification evidence exists |

An emergency access policy works when authorized staff can reach the right resources in defined scenarios, understand exact privilege and time limits, and conclude with verified revocation. Evidence of what actually occurred lets organizations strengthen resilience while preserving accountability over special privileges.
