# Preparing Emergency Access with Time Limits and Post-Use Reviews

During a severe production incident, operations teams may need privileges higher than their day-to-day permissions to restore service, isolate a compromised component, fix network configurations, or inspect locked data. If an emergency access procedure is not prepared in advance, on-call engineers may waste time tracking down approvers, fall back to shared accounts, or retain elevated privileges longer than necessary. Conversely, if emergency access is always available without limits, it becomes a standing access path open to abuse.

Emergency access (often called break-glass access) is special access granted under defined conditions, with clear scope, time limits, accountable owners, and post-use review. Preparing this capability means defining beforehand who can activate it, under what conditions, which permissions are granted, how authentication works if the primary identity system fails, how actions are audited, and how access is completely revoked once the incident ends.

In `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, emergency access is part of pre-production operational security readiness. A service needs owners, SLIs/SLOs, alerts, runbooks, and incident response mechanisms; those components are only useful if assigned responders can reach the right systems when required. An Operational Readiness Review (ORR) must verify both emergency reachability and post-incident access closure. A single successful login does not prove the process is safe; you must verify that expiration actually takes effect, sessions and tokens are revoked, actions are audited, and underlying permissions are not left behind.

## 1. Understanding Emergency Access and Intended Use

### 1.1. Emergency Access vs. Routine Administrative Access

Routine administrative access supports planned work and is granted by role, task, or on-call rotation. Emergency access is used only when a defined condition occurs and routine permissions are insufficient to perform the required action within the allowed timeframe.

Examples of valid needs:

- Restoring a database or control plane when standard operational permissions are insufficient.
- Isolating workloads, revoking credentials, or blocking network flows during a security incident.
- Restoring identity service access when the primary login system fails.
- Executing a runbook-approved recovery action during a severe incident.
- Accessing privileged resources to verify and remediate a widespread outage.

Tasks such as routine feature deployments, convenience queries, non-urgent configuration changes, or bypassing approval processes are not valid reasons to use break-glass. If a need recurs frequently, review standard roles or JIT workflows rather than continuing to treat it as an emergency.

### 1.2. Distinguishing Emergency Access, Just-in-Time, and Standing Privileges

| Model | Characteristics | Appropriate Usage |
|---|---|---|
| Standing privilege | Elevated permissions held permanently | Only for select platform roles truly needing continuous access with strict controls |
| Just-in-time (JIT) | Permissions granted on request, within a specific scope and duration | Operational work with workflow-based approval or confirmation |
| Emergency/break-glass | Special access path for incidents, usable even when normal workflows are disrupted | Restoring or isolating systems under defined emergency conditions |

JIT and break-glass can share technical infrastructure while differing in activation triggers and control levels. JIT can typically wait for routine approval; break-glass needs a fallback path when approvers or the primary identity system are unavailable. Both require time limits and auditing.

### 1.3. Defining Permission Objectives

Before designing, specify:

- Which systems or failure domains may require access.
- Minimum actions on-call responders need to perform.
- Which roles are responsible for activation and usage.
- Which conditions permit bypassing the routine workflow.
- Target response time and maximum permission duration.
- Which evidence must exist during and after usage.
- Who confirms completion, revocation, and review.

Permissions must bind to specific actions and resources. "Environment-wide admin" is not a sufficiently clear requirement if responders only need to restart a workload or adjust a narrowly scoped policy.

## 2. Defining Activation Triggers and Emergency Levels

### 2.1. Defining Verifiable Triggers

Do not let break-glass decisions rely solely on a feeling of "needing to move fast." Triggers should link to incident severity, service impact, and runbooks. For example:

- A Sev-1/critical incident causing widespread disruption or risk of data loss.
- Signs of compromise requiring immediate isolation of accounts, workloads, or network paths.
- Primary control plane or identity provider unavailability blocking routine access workflows.
- A specific recovery action identified in a runbook as requiring elevated privileges.
- Delays waiting for routine approval would significantly increase damage or prolong the outage.

Each organization should map triggers to its incident classification. A high CPU alert or high-priority ticket does not automatically qualify for break-glass account usage.

### 2.2. Decision Matrix

| Scenario | Access Path to Use | Required Controls |
|---|---|---|
| Planned, non-emergency change | Standard/JIT access | Ticket, approval, and appropriate time limit |
| Incident needing elevated action while workflows still function | Emergency JIT or incident-scoped elevated role | Incident ID, expedited approval, scope, and expiry |
| Primary identity provider or approval workflow is down | Fallback break-glass | Clear trigger, independent authentication, local audit, and post-activation notification |
| Suspected credential or account compromise | Security incident response path | Isolation, revoke/rotate, evidence preservation, and escalation |
| Impact or owner cannot be determined | Pause for incident commander to assign accountability | Do not open broad access just to experiment |

### 2.3. Authorized Activators

Pre-designate roles authorized to activate emergency access, such as incident commander, on-call lead, security incident lead, or service owner by incident type. Do not make activation dependent on a single individual who might be unavailable.

Where circumstances allow, require two-person approval or confirmation from both the incident commander and security/platform owner. When an incident cannot wait for two people, the process may allow single-person activation paired with mandatory immediate notification and independent post-review. Exceptions must be codified in policy, never improvised mid-incident.

### 2.4. Rules When Evidence Is Incomplete

If affected systems, needed permissions, or accountable owners are unclear, prioritize establishing the incident commander and minimal scope. Prepare read-only access or low-impact diagnostic steps before granting write permissions. Do not broaden permissions merely to compensate for an under-documented runbook.

## 3. Designing Permission Scope with Least Privilege

### 3.1. From Task to Specific Permissions

Describe the required actions first, then map them to permissions. For example, "isolating a compromised pod" might only require permission to scale or modify network policies within one namespace—not `cluster-admin`. "Restoring a database" might require an operational role on one instance and snapshot read permissions, not full cloud account administration.

For each permission, define:

- Resource scope: service, project, account, cluster, namespace, database, or region.
- Action scope: read, restart, scale, update policy, restore, revoke, or delete.
- Data scope: types of data permitted to be read or changed.
- Environment: specific production environment, tenant, and failure domain.
- Time scope: start time and expiration time.
- Network/device conditions: managed devices, network zones, or permitted workstations.

### 3.2. Separating Roles by Task

Do not bundle all emergency actions into a single role. Separate read/diagnostic roles, compute recovery roles, database recovery roles, identity recovery roles, and security containment roles. Separation ensures responders receive only the rights needed for their task and limits blast radius if credentials are exposed.

### 3.3. Avoiding Unintended Inherited Permissions

Emergency roles can inherit permissions from groups, projects, folders, or other policies. Before approving, check effective permissions rather than inspecting only direct permission lists. Pay special attention to wildcards, impersonation, service account delegation, new credential creation, and audit/logging modification rights.

A role named "EmergencyReadOnly" can still hold write permissions if inheritance is misconfigured. ORR requires evidence from policy evaluation or testing in a representative environment.

### 3.4. Separating Activation Rights from Execution Rights Where Appropriate

The person requesting access need not be the person executing the action. Separating requester, approver, executor, and reviewer reduces the risk of one individual creating, granting, and using special privileges. For small incidents or lean on-call teams, defined exceptions may exist, provided auditing and post-use review are enforced.

## 4. Preparing Fallback Identities and Authentication

### 4.1. Individual, Traceable Identities

Prefer individual identities linked to verified employees/on-call personnel. Never use shared accounts where who performed an action cannot be determined. If a system requires a fallback emergency account, establish controls for unlocking, distributing access, and recording the actual user.

### 4.2. MFA and Strong Authentication Factors

Elevated privileges require strong authentication, favoring phishing-resistant factors such as security keys or platform equivalents. Avoid relying solely on SMS or a single device tied to the same failing failure domain.

If the primary identity provider itself can cause an outage, evaluate an independent yet managed fallback authentication path. The fallback path must be tested regularly, not left as a static credential nobody knows is still valid.

### 4.3. Emergency Accounts and Credential Escrow

Some environments require sealed emergency accounts or credential escrow to recover when the primary identity system is down. The design must specify:

- Who manages storage and who is authorized to unseal it.
- MFA or physical/technical access controls.
- How the unsealer and actual user identities are recorded.
- How resources, actions, and duration are constrained.
- How credentials are replaced after use or suspected exposure.
- How testing occurs without exposing secrets to people who do not need them.

Never write real passwords, private keys, recovery codes, or tokens in runbooks, tickets, or documentation repositories. Documentation should reference only the procedure and controlled storage location.

### 4.4. When the Primary Identity System Is Unavailable

Runbooks must describe fallback authentication, how authorized users are verified, and how actions are logged if the central audit service is also failing. Local logging or protected temporary evidence storage can be used and synchronized back to the central system upon recovery.

Fallback paths must not become uncontrolled bypasses. Enforce network, device, time, and resource constraints; monitor every usage; and test scenarios where both the identity provider and primary audit system are unavailable.

## 5. Time-Bound Provisioning and Automatic Expiration

### 5.1. Expiration Must Be Predefined

Every grant must have a start time and an expiration time. Duration is based on the task, risk level, and expected recovery time. Do not grant permissions "until revocation notice" if the platform supports automatic expiry.

Short durations reduce the abuse window, though overly short limits can interrupt recovery mid-flight. Choose a sufficient window and allow controlled renewal if the incident still requires access.

### 5.2. JIT Grants and Expiry

A JIT provisioning workflow typically includes:

1. The on-call responder creates a request tied to an incident/change ID.
2. Selecting the specific role, resource scope, and justification.
3. The system verifies identity, MFA, and device conditions.
4. Authorized approvers approve, or emergency approval rules trigger.
5. The role is granted with a specific expiration.
6. The user executes the task in a monitored/audited session.
7. Permissions expire automatically and sessions/tokens are handled per policy.
8. Accountable personnel confirm revocation and complete post-use review.

Expiry must be enforced at the permission issuer or identity control plane. Setting calendar reminders or asking users to remember to log out is insufficient.

### 5.3. Renewing Permissions

Renewals require justification and a new expiration tied to an active incident. Where possible, require confirmation from a different reviewer. Do not auto-renew indefinitely merely because a session remains active.

Each renewal should re-evaluate scope: downgrade permissions or narrow resources once initial emergency steps finish. Record who renewed, when, why, and which permissions were extended.

### 5.4. Role Expiration Does Not Always End All Access

Some systems issue access tokens, refresh tokens, session cookies, or temporary credentials with independent lifetimes. Revoking a role might not immediately invalidate already-issued tokens. Check:

- Token lifetimes and revocation/introspection mechanisms.
- Whether open sessions are closed or downgraded.
- Whether temporary credentials, keys, or certificates created during the session remain valid.
- Whether permissions assigned directly or via groups linger.
- Whether automation/jobs launched using emergency privileges continue running after expiry.

Post-use verification must check effective access after expiration, not merely confirm the workflow marked the request expired.

### 5.5. Clocks and Expiration System Failures

Expiration must rely on standardized time and account for clock skew. If the provisioning service fails, policy must dictate fail-closed behavior or an alternative controlled emergency path. Never allow scheduler or webhook failures to leave permissions active indefinitely without alerting.

Configure alerts for grants nearing expiry, overdue unrevoked grants, failed expiry jobs, and unusually long-lived sessions. Conduct periodic reviews of active grants.

## 6. Approval, Notification, and Role Assignment During Incidents

### 6.1. Pre-Approval or Emergency Approval

When normal workflows operate, access requests require risk-appropriate approval. During severe incidents, policy-permitted expedited or emergency approval mechanisms may apply. These mechanisms must state triggers, approving roles, maximum permission scope, and duration.

If single-person self-activation is allowed when reviewers cannot be reached, record the justification, timestamp, and incident ID, and notify reviewers as soon as feasible. This is an exception requiring independent post-incident review.

### 6.2. Incident Commander and Service Owner

The incident commander coordinates incident goals and priorities. The service owner confirms actions align with service and business risk. The security lead joins when compromise is suspected or evidence preservation is needed. The platform/IAM owner manages provisioning and revocation mechanisms.

Runbooks must specify decision authority when roles disagree, and delegates when primary owners are absent. Never make a critical privileged action depend on a single individual.

### 6.3. Need-to-Know Notifications

When emergency access is activated, notify required roles: incident commander, service owner, security/platform owner, and audit owner. Notifications should include the user, incident ID, role/scope, expiration time, and purpose. Never send credentials or secrets through notification channels.

Notifications need a fallback when primary chat/email systems are down, such as a backup incident channel or an approved out-of-band communication procedure.

## 7. Session Monitoring and Audit Trail Retention

### 7.1. Recording the Full Permission Lifecycle

Audit trails must enable reconstructing:

- Who requested access, who approved it, and who actually used it.
- Incident/change ID and activation justification.
- Role, permissions, resource scope, and environment.
- Grant, renewal, expiration, and revocation timestamps.
- Identity/session/device and authentication method per policy.
- Privileged actions, API calls, or commands requiring auditing.
- Outcomes, errors, decisions, and post-use confirmer.

Do not write secrets, passwords, or unnecessary sensitive data into audit logs. Audits must be detailed enough for investigation while adhering to data classification and retention policies.

### 7.2. Session Recording and Command Auditing

For high-risk systems, record sessions or command metadata for investigation. Notify users per policy, protect recordings, restrict viewers, and define retention periods. Session recording does not replace platform audit events because it may miss API or automation actions.

If session recording is unavailable during an incident, use alternative logging and review afterward. Do not cite missing recording as a reason to delay service recovery if policy permits an emergency path.

### 7.3. Protecting Audits from Shared Failure Domains

If audit logs are sent only to a system currently experiencing an outage, break-glass actions might go unrecorded. Consider local logging or an independent write path with restricted access and post-recovery synchronization.

Check emergency user permissions: responders should not be able to delete or alter trails of their own sessions without independent controls. Audit storage should have tamper-resistance per organizational requirements.

### 7.4. Alerting on Anomalous Activity

Create alerts for events such as:

- Break-glass activation or emergency account unsealing.
- Grants exceeding approved scope templates.
- Grants nearing expiry while sessions remain active.
- Repeated renewals or abnormally long grants.
- Logins from non-compliant devices, network zones, or locations.
- Changes to IAM, audit policies, or credentials during an emergency session.
- Failed expiry/revocation jobs or missing audit events.

Alerts must have owners and runbooks. Do not merely emit notifications with no one accountable for monitoring them.

## 8. Revoking Access and Closing Sessions After Use

### 8.1. Revoke Immediately Upon Task Completion

When the emergency task ends or permissions are no longer needed, revoke early rather than waiting for expiration. Confirm role assignments, group memberships, policy bindings, and direct grants are removed. Check both user accounts and service identities created during mitigation.

### 8.2. Closing Sessions and Tokens

Revoking a permission does not always close open sessions. Revoke sessions, refresh tokens, or temporary credentials per platform capabilities. For tokens that cannot be immediately revoked, determine remaining validity, restrict network access, and monitor until expiration.

### 8.3. Credential Rotation

If emergency credentials were unsealed, shared, or potentially exposed, rotate them per procedure. For private keys/certificates, replace keys and revoke old certificates where appropriate. For secrets used by automation, update secret references and verify workloads adopt the new credential.

Do not rotate blindly if a recovery system actively relies on the credential and changing it could cause a secondary outage. Plan around dependencies, confirm status, and coordinate with owners beforehand.

### 8.4. Checking for Residual Permissions

After revocation, check for:

- Direct and group-based role assignments.
- Temporary policy bindings or permission grants.
- Newly created access keys, API tokens, certificates, and service accounts.
- Temporary SSH authorized keys, local accounts, or sudo rules.
- Created Kubernetes `RoleBinding`/`ClusterRoleBinding`, kubeconfigs, or secrets.
- Open database users, grants, stored credentials, or sessions.
- Firewall rules, temporary allowlists, or network tunnels.
- Jobs, scripts, agents, or automations continuing to run with elevated privileges.

Verify against the specific platform and permission types used. Never conclude access is revoked based solely on a ticket status.

## 9. Post-Use Review

### 9.1. Purpose of Post-Use Review

Post-use review confirms that permissions were used for their intended purpose within authorized scope and duration; the service returned to its desired security posture; and all trails, exceptions, or residual access were addressed.

Reviews are not meant to punish responders for using access during a valid incident. They help uncover ill-fitting policies, missing runbook steps, broken expiration, overly broad roles, or recurring needs requiring architectural redesign.

### 9.2. Review Checklist Areas

| Review Area | Questions to Answer | Evidence |
|---|---|---|
| Trigger | Did break-glass conditions genuinely occur? | Incident timeline, severity, and decision |
| Approval | Did the right roles activate/approve per policy? | Approval record, notifications, and exception reason |
| Scope | Did permissions match needed resources/actions? | Before/after effective permission snapshots |
| Duration | Did grants expire or get revoked on time? | Grant/revoke timestamps, token/session state |
| Activity | What actions were executed and with what outcome? | Audit logs, command/API records, and session evidence |
| Credentials | Were any secrets/keys created, unsealed, or exposed? | Credential inventory and rotation records |
| Residual access | Do any lingering permissions or sessions remain? | IAM diffs, active sessions, and resource reviews |
| Service state | Have configs, networks, and workloads returned to expected state? | Configuration diffs, health checks, and owner confirmation |
| Follow-up | Are there findings or corrective actions? | Action items, owners, and due dates |

### 9.3. Review Completion Deadlines

Set review deadlines by risk level—for example, an initial review right after incident stabilization and a full review within the organization's mandated window. If permissions cannot be revoked yet due to dependencies, document the reason, mitigations, accountable owner, and next check time.

Never leave permissions lingering without an owner simply because post-use review has not been scheduled. Revocation and containment are operational actions executed as soon as safe; review is the follow-up verification and improvement step.

### 9.4. Classifying Review Outcomes

- **Pass:** permissions matched scope, expiry/revocation worked, audits are complete, and no residual access remains.
- **Pass with conditions:** known, bounded exceptions exist with owners, deadlines, and monitoring controls.
- **Fail:** permissions exceeded scope, failed to expire, lacked critical audits, or left uncontrolled credentials.
- **Insufficient evidence:** unable to fully reconstruct actions or state; requires investigation and audit improvements.

Failed findings must link to incident/problem or security actions with clear owners and closure criteria.

## 10. Emergency Access Activation Runbook

A runbook should contain the following sections:

1. **Activation triggers:** severity, impact, incident types, and why routine permissions are insufficient.
2. **Accountable roles:** incident commander, requester, approver, executor, security lead, and IAM/platform owner.
3. **Identity and authentication:** user verification, MFA, device requirements, and fallback path if the primary IdP fails.
4. **Permissions granted:** role, resource, action, environment, and maximum duration.
5. **Approval path:** standard approval, emergency approval, and single-person activation rules.
6. **Notifications:** primary incident channels and fallback channels.
7. **Execution:** operational steps, dashboards, stop conditions, and evidence preservation.
8. **Monitoring:** audit events, session/command records, alerts, and assigned watchers.
9. **Revocation:** role removal, session termination, token revocation, and rotation when needed.
10. **Post-use review:** scope, activity, residual access, service state, and follow-up checks.

Runbooks must point to controlled credential storage rather than embedding credentials directly. Commands and steps should be tested in representative environments and updated whenever IAM, cloud platforms, or incident workflows change.

## 11. Example: Recovering Order API When the Primary Identity Provider Fails

Suppose production Order API stops accepting requests because an IAM change prevents workloads from obtaining credentials from the primary identity provider. Responders must access the control plane to restore the policy, yet routine login and approval workflows also depend on the failing identity provider.

**Pre-incident preparation:** the organization defined triggers for a Sev-1 identity outage and designated the on-call lead and incident commander as authorized to activate the fallback path. The emergency role allows only reading policies and restoring specific bindings defined in the runbook, scoped to the Order API project/cluster. Fallback MFA uses an independent factor and traceable individual identities.

**Activation:** the incident commander opens an incident ID and confirms impact. The on-call lead requests emergency access with specific resource scope and justification. Because the approval service is also unavailable, policy permits single-person activation by the designated responder while dispatching alerts over a fallback channel and requiring independent post-review.

**Execution:** access is granted for a defined short window. The responder restores only the affected binding without altering account-wide policies. Audit events write to an independent store; an overseer monitors actions and API health checks.

**Expiration and revocation:** once workloads obtain credentials and the API recovers, the responder terminates the session and revokes the grant early. The system confirms the role binding is removed, tokens/sessions retain no access, and no new service accounts or keys were left behind. If fallback emergency credentials were unsealed, the owner checks and rotates them per procedure.

**Post-use review:** the team compares before/after effective permissions, inspects audit logs, confirms trigger validity, evaluates grant duration, and checks all IAM changes. Review reveals the runbook needs an added step to verify tokens issued before expiry; an owner is assigned to update and re-drill it.

This example shows emergency access must work even when the primary identity system fails, while preserving traceable identity, scoped permissions, independent auditing, and verified revocation once the service stabilizes.

## 12. Drills and Periodic Testing

### 12.1. Testing Workflows Without Exposing Credentials

Workflows can be drilled using test accounts or representative environments to verify request, approval, grant, expiry, revoke, and audit steps. Real secrets never need to be shared with participants just to prove the workflow operates.

### 12.2. Scenarios to Drill

- Designated responder activates an emergency role during an incident.
- Primary approver is unavailable and the escalation path is used.
- Primary identity provider is unavailable.
- Approval workflow or primary audit backend fails.
- Grant expires while a session remains active.
- User attempts repeated renewals or requests broader scope.
- Emergency credentials are potentially exposed and require rotation.
- Permissions granted indirectly via groups/policies require residual access checks.

### 12.3. Testing Actual Expiration

Do not merely check whether the configuration contains an `expires_at` field. Create a test grant, wait until expiration, and verify effective access is removed. Test whether tokens, sessions, group memberships, and automations continue using the privilege.

If the platform does not support immediate revocation, measure the maximum time access persists and assess whether that risk is acceptable or requires added measures like session termination or credential rotation.

### 12.4. Testing Fallback Audit Paths

Drill scenarios where the primary audit backend is down. Verify where events write, who can access them, how synchronization occurs after recovery, and how gaps are detected. Never rely on an unprotected local file as sole evidence.

### 12.5. Drill Cadence and Re-Testing Triggers

Set cadence based on service criticality and privilege risk. Re-drill after changes to IAM, identity providers, MFA, cloud account structures, incident workflows, or when post-use reviews uncover gaps. Emergency accounts left untested for long periods can expire, lose permissions, or become incompatible with the platform.

## 13. Evidence for Operational Readiness Review

| Item | Evidence to Prepare | Verification Method |
|---|---|---|
| Triggers and policy | Activation conditions, incident tiers, and permitted actions | Cross-check against incident classification and runbook |
| Ownership | Role roster, delegates, and escalation paths | Tabletop exercise when primary owner is absent |
| Least privilege | Role definitions, resource/action scopes, and effective permissions | Policy evaluation or test account in a representative environment |
| Identity/MFA | Individual identities, MFA, and IdP failure fallback | Fallback login drill without exposing credentials |
| Approval | Routine workflow, emergency approval, and exception path | Inspect audit records and notifications |
| Time bound | Grant expiry, renewal, and token/session lifetimes | Test grant expiration and verify effective access |
| Audit | Grant/revoke events, command/API audits, and session evidence | Reconstruct a usage session end-to-end |
| Revocation | Role removal, session closure, token revocation, and secret rotation | Compare before/after IAM state and check residual access |
| Post-use review | Checklists, reviewers, deadlines, and action tracking | Review a prior drill or incident |
| Resilience | Fallback access/audit paths when primary IdP or backend fails | Drill failure scenarios and verify evidence preservation |

### 13.1. Readiness Criteria

The emergency access process is ready when:

- Clear triggers and prohibited break-glass cases are defined.
- Owners, activators, approvers, executors, and reviewers are assigned.
- Permissions are scoped by resource, action, environment, and time limit.
- User identities are traceable; MFA and fallback paths have been tested.
- Emergency credentials are stored under control and absent from docs/logs.
- Grants, renewals, and expirations are automated or backed by proven compensating controls.
- Sessions, tokens, keys, and indirect permissions are verified after revocation.
- Auditing operates even during primary identity or logging outages.
- Alerts cover activations, abnormal renewals, and expiry/revocation failures.
- Post-use reviews have deadlines, owners, and finding-tracking processes.
- Key scenarios have been drilled and evidence saved.

If only a backup admin account exists with no clarity on who can unlock it, how long permissions last, or how post-use checks work, the service lacks a reliable emergency access process.

## 14. Pre-Production Checklist

### Policy and Accountability

- [ ] Conditions permitting emergency access activation are defined.
- [ ] Routine work, JIT, and break-glass are distinguished.
- [ ] Incident commander, approver, executor, reviewer, and delegates are assigned.
- [ ] Escalation paths exist when the primary IdP or approval workflow fails.
- [ ] Constraints exist for single-person self-activation scenarios.

### Permissions and Authentication

- [ ] Roles grant only permissions needed for specific tasks.
- [ ] Scope by resource, action, environment, and data has been reviewed.
- [ ] Effective permissions and inherited rights have been verified.
- [ ] User identities are traceable and enforce appropriate MFA.
- [ ] Emergency credentials are stored, unsealed, and rotated per procedure.
- [ ] No real secrets appear in runbooks, tickets, or logs.

### Time Limits and Monitoring

- [ ] All grants have explicit expirations and automatic expiration mechanisms.
- [ ] Renewals require justification, incident ID, and appropriate review.
- [ ] Token, session, and automation lifetimes have been evaluated.
- [ ] Alerts exist for grants, renewals, expirations, and revocation failures.
- [ ] Audits function when the primary logging system is unavailable.

### Revocation and Post-Review

- [ ] Procedures exist to revoke roles, sessions, tokens, and credentials.
- [ ] Checks cover residual indirect permissions, keys, accounts, network rules, and jobs.
- [ ] Rotation runs when emergency credentials are unsealed or suspected exposed.
- [ ] Post-use review has deadlines and independent reviewers.
- [ ] Owners/due dates exist for all failed findings.
- [ ] Activation, expiry, revocation, and auditing have been drilled.

## 15. Common Mistakes

**Keeping standing shared admin accounts.** Impossible to trace users and blast radius is excessive. Use individual identities or credential-unsealing workflows with auditing, limits, and rotation.

**Granting environment-wide permissions because an incident is active.** Incidents do not automatically justify broad access. Map required actions to minimal resources/actions.

**Setting expiration only on the ticket.** Closing a ticket does not invalidate roles, tokens, or sessions. Verify effective access and real revocation mechanisms.

**Assuming revoking a role closes active sessions.** Issued tokens or temporary credentials may stay valid. Check each authentication and session layer.

**Depending solely on the primary IdP.** If the IdP causes the outage, responders cannot log in to recover. Prepare and drill an independent fallback path.

**Skipping audits because the log system is down.** A protected fallback evidence path and post-recovery synchronization are required.

**Failing to check inherited permissions.** A narrow role may gain extra permissions via groups or wildcards. Inspect effective permissions before granting.

**Auto-renewing indefinitely.** Extended grants widen the abuse window. Each renewal requires justification, an owner, and a new expiration.

**Skipping rotation after unsealing emergency credentials.** Credentials may have been viewed or copied. Assess exposure and rotate per procedure.

**Post-use reviews checking only tickets.** Tickets do not prove permissions were revoked. Reconcile IAM, tokens/sessions, credentials, audits, and resource configurations.

## 16. Maintaining Emergency Access Across the Service Lifecycle

Emergency access evolves as the organization changes on-call rotations, staff, cloud account structures, clusters, databases, identity providers, or audit systems. Service owners and platform/security owners must periodically review authorized activators, roles, scopes, durations, MFA, fallback paths, and evidence retention.

After every real usage or drill, update runbooks and policies based on evidence. If a permission is repeatedly used for non-emergency tasks, create a standard role or JIT workflow with appropriate approval. If expiry or revocation fails to behave as expected, treat it as a security issue to fix before continuing to rely on the process.

Service handoff documentation should link to the emergency access policy, authorized role list, runbooks, alert dashboards, controlled credential storage, rotation procedures, and post-use review templates. Responders must know how to activate access without hunting for secrets in docs, and managers must know how to confirm permissions are completely closed.

Well-prepared emergency access means the right person can access the right resource at the right time and for the right duration. When triggers, least privilege, fallback authentication, expiry, auditing, revocation, and post-use reviews are tested as an end-to-end chain, teams can respond swiftly to incidents while maintaining control and traceability over elevated privileges.
