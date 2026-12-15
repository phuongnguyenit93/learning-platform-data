# Emergency Access (Break-glass Access)

Break-glass access is a mechanism for granting special access during emergency situations when normal administrative access workflows cannot respond quickly enough or when the authentication system itself is experiencing an outage. This mechanism may allow designated individuals to access backup administrative accounts, temporarily elevate privileges, or use an independent access path to restore services and protect assets.

Break-glass privileges carry very high impact. If credentials are exposed, accounts are misused, or activation procedures are overly lax, attackers can bypass normal security controls. Conversely, if the mechanism fails to work when needed, the organization may be unable to recover systems during an outage affecting identity, networking, the cloud control plane, or management systems.

Therefore, break-glass must be designed as a bounded emergency capability: with activation conditions, accountable owners, privilege scope, time limits, evidence, monitoring, revocation, and post-event review. The mechanism must remain sufficiently independent to function when part of normal infrastructure fails, while still authenticating the user and recording all actions.

This lesson focuses on the attack surface of break-glass access in application, cloud, infrastructure, identity, and operations administration. It covers use cases, identity design, just-in-time provisioning, approvals, vaults, session recording, monitoring, incident handling, and periodic testing.

## 1. What is break-glass access?

Break-glass access is a special access procedure activated when a severe incident renders normal administrative processes unavailable or too slow. Examples:

- The primary identity provider suffers an outage and administrators cannot log in.
- The MFA service experiences an outage affecting critical operational accounts.
- The cloud control plane or centralized management tool fails.
- An administrative account is locked out or compromised and needs isolation.
- Incident response needs temporary privileges to halt malicious access or restore services.
- Backups, networks, or security controls must be repaired during an outage.
- The primary PAM system or approval workflow is unavailable.

Break-glass can be implemented via dedicated emergency accounts, credentials sealed in a vault, an independent JIT provisioning workflow, or a provider-supported recovery method. The choice depends on system architecture and availability requirements.

Break-glass is not standing administrative access for routine convenience. It is a time-bound exception requiring clear justification and monitoring as a security event.

## 2. Distinguishing break-glass, emergency change, and daily administrative access

| Mechanism | Purpose | Key controls |
|---|---|---|
| Standard admin access | Routine administrative work | RBAC, MFA, PAM, approvals |
| Just-in-time elevation | Higher privileges for short durations | Eligibility, approval, TTL, and auto-revocation |
| Break-glass access | Preserve response capability when normal workflows fail | Triggers, alternate assurance, bounded privilege, and review |
| Emergency change | Modify systems during an incident | Scope, owner, evidence, and post-review |
| Recovery account | Restore access to identity/control planes | Credential custody, offline procedures, and testing |
| Service emergency identity | Emergency workload executing automated actions | Workload identity, narrow scope, and secret lifecycle |

These mechanisms can combine but are not synonymous. An emergency change may use a break-glass identity; however, access privileges and change approvals must still be recorded separately.

Never use the "emergency" label to bypass all policies. Only controls genuinely impossible to apply during the incident may be replaced by time-bound compensating measures.

## 3. Why is break-glass a high-risk attack surface?

Break-glass is typically designed to hold high privileges and operate outside standard login workflows. This makes it an attractive target if attackers seek administrative takeover.

Common risks:

- Emergency accounts with overly broad or non-expiring privileges.
- Credentials stored in documents, emails, chats, or shared files.
- Multiple people knowing the same password, eliminating accountability.
- Missing MFA or sufficiently strong alternate verification.
- Undefined emergency triggers, allowing anyone to declare an incident unilaterally.
- Requesters self-approving and executing sensitive operations.
- Credentials not rotated after use.
- Sessions unrecorded or audit logs deletable.
- Alerts routed through the very system suffering the outage.
- Break-glass accounts used for daily operational work.
- Backup accounts never tested, failing to log in during an actual incident.
- Recovery workflows depending entirely on the failing identity provider or network.
- Emergency privileges not revoked after the incident ends.
- Attackers inducing fake outages to pressure operators into activating break-glass.

Risk depends on privilege scope, mechanism independence, detectability, and access lifetime.

## 4. Defining permitted activation scenarios

Organizations must define triggers before incidents occur. Otherwise, activation decisions become subjective or driven by operational pressure.

Acceptable trigger categories:

- **Identity outage:** IdP, federation, or MFA service unavailable at scale.
- **Privileged account compromise:** administrative account hijacked or needing emergency isolation.
- **Critical service outage:** essential system unrecoverable through normal operational workflows.
- **Security containment:** urgent need to block compromised credentials, network paths, or abused privileges.
- **Recovery operations:** urgent restoration of backups, keys, networks, or control planes.
- **Control-plane failure:** administrative tools or PAM unable to execute required operations.

Each trigger must define:

- Minimum severity threshold.
- Impacted systems or assets.
- Evidence that normal workflows are unavailable.
- Minimum required actions.
- Authorized requesters.
- Approvers or alternate approval mechanisms.
- Time limits and termination conditions.
- Notification channels and post-event review.

Never activate break-glass merely because routine operations take longer or require waiting for standard approval.

## 5. Building a scenario-and-privilege matrix

Not every incident requires `root` or global administrator privileges. Predefine minimum privileges for each scenario.

| Scenario | Required actions | Privilege scope to consider |
|---|---|---|
| IdP outage | Access recovery console | Recovery account for the relevant control plane |
| Cloud workload outage | Restore instances or network | Privileges on specific accounts/resources |
| Credential compromise | Disable identities or revoke sessions | Identity containment privileges |
| Logging outage | Restore log pipelines | Privileges on logging services |
| Backup recovery | Restore approved datasets | Restore privileges scoped by vault and dataset |
| Network incident | Isolate segments or routes | Privileges on defined network scopes |
| KMS access failure | Restore key usage permissions | Separated key recovery privileges |

For each row, document permitted actions, prohibited actions, environment scope, accountable owner, and required evidence. Broad privileges should only be used when narrower scoping is impossible in that scenario.

## 6. Break-glass architecture and trusted components

A foundational architecture may consist of:

~~~mermaid
flowchart TD
    T[Incident trigger] --> R[Authorized requester]
    R --> V[Verify identity and incident]
    V --> P[Policy and approval]
    P --> C[Credential vault or JIT broker]
    C --> S[Short-lived privileged session]
    S --> A[Target admin plane]
    S --> L[Session and activity recording]
    A --> L
    L --> M[Independent monitoring]
    M --> O[Security / incident owner]
    O --> X[Revoke, rotate and close]
~~~

Key components:

- Requester: human or service proposing activation.
- Identity assurance: verifies the requester.
- Policy engine: evaluates trigger, scope, and duration.
- Approver: person responsible for authorization.
- Credential vault or JIT broker: issues credentials or sessions.
- Target system: cloud, identity, network, or platform requiring action.
- Session recording: preserves activity evidence.
- Independent monitoring: receives alerts outside primary operational paths.
- Recovery owner: accountable for revoking and closing the event.

Identify dependencies for every component. If the vault, IdP, network, and audit system all depend on the same control plane, a single outage can disable the entire break-glass capability.

## 7. Break-glass accounts and emergency identities

Some platforms require dedicated emergency accounts, such as recovery accounts for cloud organizations or identity tenants. These accounts must be managed as special high-value assets.

Principles:

- Create dedicated identities solely for emergency purposes.
- Never use them as daily administrative accounts.
- Never attach personal emails or phone numbers as sole recovery methods.
- Keep the number of backup accounts minimal.
- Separate accounts by control plane where needed.
- Never share identities across organizations or tenants.
- Assign an accountable owner and verifier.
- Name accounts clearly for audit visibility without exposing credentials.
- Document effective privileges and account dependencies.
- Periodically verify accounts still exist, remain protected, and function.

Emergency accounts should not hold higher privileges than required for anticipated scenarios. If a platform supports only a very broad recovery account, strengthen custody, approvals, alerting, and post-use inspection.

## 8. Identity assurance when primary authentication fails

Break-glass must operate when standard authentication components fail, while still verifying the rightful user.

Independent factors can be combined:

- Hardware security keys registered and stored under formal custody.
- Recovery credentials sealed inside a vault.
- In-person identity verification or independent out-of-band channels.
- Second-person approval via a channel independent of the primary IdP.
- Dedicated, controlled administrative workstations.
- Certificates or independent authentication methods supported by the provider.

Never use guessable security questions, team-shared codes, or social-media-discoverable facts as fallback factors. Never transmit passwords or recovery codes over standard chat/email.

Fallback methods must be checked for independence. Two channels relying on the same IdP, the same SIM, or the same network provider are not truly independent if that dependency fails.

## 9. Emergency accounts during IdP or MFA outages

If the IdP or MFA provider goes down, a break-glass account may serve as a provider-supported direct access path. Design it to avoid depending on the failing service.

Review:

- Does the account log in independently of primary federation?
- Do fallback MFA methods avoid relying on the same provider?
- Are recovery codes stored in an independent vault?
- Are login consoles or endpoints reachable via backup network paths?
- Are restrictions enforced by device, location, or IP?
- Can the operator prove identity outside the primary IdP?
- How are audit events delivered to an independent system?
- When the IdP recovers, can sessions be verified and temporary rights revoked?

Never disable MFA or relax global policies to work around an outage. Use dedicated recovery accounts and approved alternate methods with explicit durations and scopes.

## 10. Just-in-time elevation and privilege durations

While systems remain operational, prefer JIT privilege elevation rather than sharing permanent administrative account passwords.

JIT requires:

- Identifying the specific role or permission set to grant.
- Binding privileges to the requester and incident.
- Setting the shortest feasible duration.
- Applying strictly to required resources and environments.
- Automatically revoking upon expiration.
- Supporting early revocation when the incident ends.
- Preventing requesters from extending durations indefinitely.
- Recording approvals and policy versions.
- Alerting when privileges are granted or revoked.

TTLs must be enforced by the target system or provisioning broker. Merely noting an expected timeframe in a ticket without automated revocation is not time-bound access.

If extensions are needed, requests must state justification and re-evaluate scope. Very high privileges require fresh approval.

## 11. Least privilege during emergencies

Time pressure does not eliminate least privilege. Emergency privileges should match required actions rather than defaulting to system-wide administrative rights.

Scoping methods:

- Select roles by task.
- Restrict by account, subscription, project, tenant, or cluster.
- Restrict by resource group, namespace, or network segment.
- Separate read, change, delete, and policy administration permissions.
- Restrict operations that can delete logs or alter auditing.
- Use read-only access for diagnosis before elevating to change privileges.
- Separate data-restore privileges from backup-deletion privileges.
- Use short sessions and time-based conditions.
- Grant privileges incrementally as the incident progresses.

If an operation demands broad privileges, record justification and compensating controls. Never leave those privileges active once the operation finishes.

## 12. Two-person approval and fallback when approvers are unavailable

Dual control reduces the risk of a single individual unilaterally activating and using special privileges. For high-impact production operations, requester and approver should be distinct principals.

Standard workflow:

1. Requester submits a request with incident ID, justification, and scope.
2. System verifies requester eligibility.
3. Approver validates trigger, target, action, and duration.
4. Policy engine confirms requested privileges stay within permitted bounds.
5. Credentials or sessions are issued.
6. All actions are recorded.
7. Privileges are revoked and the event undergoes post-review.

In situations posing immediate damage where approvers are unreachable, predefined emergency exceptions may exist. Such exceptions require:

- Explicit triggers and high severity thresholds.
- Actions restricted strictly to minimal containment scope.
- Independent alerts triggered immediately upon activation.
- Mandatory post-review by another person within a defined deadline.
- Documented justification for why prior approval was unavailable.
- Prohibiting exceptions for convenience changes or routine work.

## 13. Credential custody and emergency vaults

Emergency credentials must be protected from unauthorized access while remaining retrievable during incidents.

Principles:

- Store in an enterprise vault or approved custody mechanism.
- Encrypt and restrict access permissions.
- Separate vault administrators from credential users where possible.
- Enforce dual control or split knowledge for very high-impact credentials.
- Audit viewing, checking out, exporting, or modifying secrets.
- Never store plaintext in shared files, wikis, tickets, or chats.
- Never store recovery codes on the very device needing recovery.
- Maintain protected backups in an independent environment.
- Test physical access or credential retrieval procedures.
- Rotate after every use or per policy.

If using physical sealed envelopes, control storage locations, authorized custodians, seal serial numbers, inspection schedules, and replacement procedures. Sealed envelopes do not inherently prove who opened them or whether credentials were copied; auditing and post-event reviews are still required.

## 14. Avoiding long-term shared credentials

A shared emergency password undermines accountability and complicates revocation. Where supported by the platform, issue distinct credentials or sessions per person and per activation.

If a shared emergency account is unavoidable:

- Restrict who is authorized to check it out.
- Require approval or dual control.
- Record who received the credential and when.
- Mandate credential rotation immediately after the session.
- Revoke issued sessions and tokens.
- Inspect target system audits to attribute actions.
- Check whether credentials were copied or saved elsewhere.
- Never reuse old credentials after an incident.

Never paste passwords into tickets to create history. Use secret references and checkout logs.

## 15. Break-glass for cloud and control planes

Cloud control planes can manage multiple accounts, subscriptions, projects, or tenants. An overly broad break-glass identity can impact the entire environment.

Design requirements:

- Separate emergency identities by organization or control plane where appropriate.
- Define privileges across management accounts and workload accounts.
- Protect root or owner accounts per provider guidance.
- Restrict long-lived access keys; prefer console recovery and short-lived credentials where supported.
- Never use emergency identities for routine automation.
- Enable alerts for logins and privileged operations.
- Inspect policies, federation, and role trusts after use.
- Maintain procedures to rotate keys, passwords, and recovery factors.
- Ensure audits ship to an independent log archive.
- Review permissions capable of altering logging, security policies, or creating new identities.

Do not create extra global administrators merely as backups. Use platform-supported emergency access mechanisms and document effective privileges.

## 16. Break-glass in Kubernetes and platform infrastructure

Cluster emergency access may require permissions on API servers, nodes, networks, or storage. These privileges can affect many teams' workloads and data.

Review:

- Emergency identities for the cluster API.
- Cluster-wide and namespace-scoped RBAC permissions.
- Service accounts and token recovery.
- Control plane and node access privileges.
- Kubelet and infrastructure provider credentials.
- Privileges to alter network policies, ingress, and storage.
- Capability to restore etcd or the control plane.
- Audit policies and API server logs.
- How to isolate malicious workloads without destroying evidence.
- How to revoke certificates, tokens, and kubeconfigs after an incident.

Never keep cluster-admin kubeconfigs on personal machines or in repositories. Emergency credentials must reside in vaults and be issued via controlled workflows.

## 17. Break-glass for databases, KMS, and backups

Data stores and encryption keys often hold irreplaceable privileges. Emergency access must separate read, restore, decrypt, and delete operations.

For databases:

- Separate emergency read access from emergency write/admin access.
- Restrict databases, schemas, and durations.
- Log queries/audits per policy.
- Avoid shared DBA accounts when individual options exist.
- Revoke sessions and credentials after use.

For KMS/HSM:

- Separate key administration from key usage.
- Prevent one identity from both altering key policies and deleting audits.
- Enforce dual control for key deletion or recovery.
- Protect recovery material and backup keys.
- Record key operations and context.

For backups:

- Separate restore privileges from backup-deletion privileges.
- Protect immutable backups and retention locks.
- Verify backup sources and integrity.
- Record datasets, timestamps, and restore destinations.
- Never allow emergency identities to delete all backups to free space.

## 18. Backup network paths and management devices

Break-glass can fail if access paths rely on the failing network. Assess network dependencies alongside identity dependencies.

Requirements may include:

- Management networks or out-of-band paths.
- Separately managed administrative devices.
- Bastions or privileged access workstations.
- Tested VPNs or alternate connectivity.
- Independent DNS and certificate paths.
- Incident communication channels independent of primary systems.
- Controlled physical access procedures where applicable.

Never open firewall rules or public management endpoints merely to create a backup path. Alternate access paths require allowlists, authentication, logging, and time limits. Backup devices must be patched, encrypted, and inventoried like production assets.

## 19. Session recording and command accountability

Session recording helps reconstruct actions taken during emergency sessions. It is especially vital when shared credentials or very high privileges are used.

Record:

- Principal and authentication method.
- Incident/request ID and approver.
- Start time, end time, and duration.
- Target system, account, and resource scope.
- Session ID, source device, and network context.
- Commands or administrative actions as supported by the platform.
- Outcomes, errors, and configuration changes.
- Credential checkout and revocation events.
- Who terminated the session and why.

Recordings must be protected against modification/deletion, access-restricted, and retained per policy. Never record plaintext secrets, recovery codes, or sensitive data beyond audit needs. If session recording is unavailable during an outage, apply predefined compensating controls such as command logs, dual observers, or manual activity logs, then reconcile against target system audits afterward.

## 20. Independent alerting channels

If break-glass activates during a primary system compromise, alerts should not rely solely on the same logging or chat system an attacker might control.

Design:

- Notify security operations and incident owners via independent channels.
- Alert on checkouts, logins, privilege elevations, and session starts.
- Alert whenever emergency accounts are used outside maintenance/test windows.
- Ship events to a log archive or SIEM with separated administrative permissions.
- Monitor changes to emails, MFA, recovery methods, and credentials.
- Alert when the audit pipeline stops or drops events.
- Maintain contact trees and escalations when alerts go unacknowledged.
- Periodically test alert delivery.

Never allow someone holding break-glass privileges to simultaneously disable all alerting channels without generating an independent alert.

## 21. Monitoring and detecting anomalous usage

Every break-glass usage must be treated as a high-priority security event. Monitor successful logins, failed attempts, and related changes.

Signals to monitor:

- Logins from unusual locations, devices, or times.
- Repeated failed login attempts.
- Credentials checked out without a valid incident.
- Sessions exceeding time limits.
- Privileges expanded beyond the request.
- Creation of new identities or credentials.
- Changes to MFA, federation, auditing, or logging.
- Changes to network controls or security policies.
- Out-of-scope data access.
- Credentials unrotated after the session.
- Repeated break-glass usage for routine daily work.
- Emergency accounts failing during periodic tests.

Alerts must specify owners, runbooks, and containment actions. A single successful login check is insufficient to close an event; inspect all actions executed afterward.

## 22. Break-glass activation workflow

A practical workflow should be written in advance and remain executable even when certain standard tools are unavailable.

Steps:

1. Identify the incident and impacted systems.
2. Check whether normal administration or JIT alternatives are available.
3. Create an incident record via available channels.
4. Verify requester and activation conditions.
5. Define minimum actions, targets, and scope.
6. Obtain approval or invoke the predefined emergency exception.
7. Check out credentials or issue a time-bound session.
8. Verify targets and effective privileges before acting.
9. Execute required actions, recording request/session IDs.
10. Monitor impact and stop once emergency objectives are met.
11. Revoke sessions, tokens, and temporary privileges.
12. Rotate credentials if required by policy.
13. Conduct post-event review and reconcile audits.

If tickets cannot be created in the primary system, use temporary offline incident references and synchronize after recovery.

## 23. Session termination, revocation, and rotation

Break-glass does not end when the operator logs out. Tokens, keys, sessions, role assignments, and credentials may remain active.

Closure checklist:

- Revoke sessions and refresh tokens.
- Remove JIT role assignments or temporary policies.
- Disable or rotate checked-out credentials.
- Revoke certificates or recovery factors if exposure risk exists.
- Verify no unplanned access keys, API tokens, or service accounts remain.
- Inspect changes to MFA, federation, trusts, and password resets.
- Inspect network rules, firewalls, and temporary endpoints.
- Remove temporary accounts or temporary permissions.
- Verify audits and recordings were preserved.
- Update inventory and break-glass account status.
- Close exceptions and schedule the next review.

Configure auto-expiry so privileges terminate automatically. However, inspect tokens or sessions issued prior to role revocation; do not assume removing a role always terminates existing active sessions.

## 24. Post-event review and reconciliation

Every activation must be reviewed by an accountable owner, even when procedures were followed properly.

Post-event review should verify:

- Was the trigger valid?
- Did requester and approver hold proper authority?
- Did scope exceed what was requested?
- Which actions were executed and with what outcomes?
- Were any unplanned changes made?
- Were any credentials or data exposed?
- Are logs and session recordings complete?
- Have privileges and sessions been revoked?
- Were credentials rotated where required?
- Are there signs an attacker exploited the incident to establish persistence?
- Did the runbook have bottlenecks or unexecutable steps?
- Are there remediation items or owners/deadlines to track?

Post-event review is not intended to blame operators who followed procedure. Its purpose is to verify integrity, detect abuse, and improve emergency mechanisms.

## 25. Periodic break-glass testing

An untested account may be expired, have a wrong password, lose an MFA factor, or break due to service changes. Test regularly to verify the mechanism actually works.

Testing activities:

- Verify credentials or recovery methods remain usable.
- Verify custodians and approvers are still accurate.
- Test independent communication channels.
- Run login tests in approved environments or procedures.
- Verify alerts fire when the account is used.
- Inspect session recordings and audit events.
- Verify effective privileges and scope.
- Test auto-expiry and revocation.
- Drill scenarios where the IdP or MFA provider is unavailable.
- Test offline procedures when primary ticketing or chat fails.
- Verify credentials rotate post-test if required.
- Record recovery times and blocked steps.

Never execute destructive operations or alter production merely to test an account. Use test targets, dry-runs, or appropriate read-only actions.

## 26. Tabletop exercises and simulated scenarios

Tabletops test roles and decision-making without executing live privileged actions.

Sample scenarios:

- Primary IdP loses authentication capability during peak hours.
- MFA provider suffers a widespread outage.
- Global administrator account is hijacked.
- Primary vault becomes unreachable.
- Cloud console is down while APIs remain operational.
- Network management plane is isolated.
- Emergency account login triggers an alert with no active incident.
- Credential custodian is unreachable.
- Two approvers cannot simultaneously confirm.
- Break-glass session disconnects mid-recovery.

Evaluate:

- Do participants know triggers and roles?
- Can identities be verified via backup channels?
- Can credentials be retrieved within target times?
- Are privileges properly scoped?
- Do alerts reach on-call staff?
- Is there a way to halt and revoke sessions?
- Is evidence available for post-event review?
- Are fallbacks ready if one independent dependency also fails?

Document gaps, owners, deadlines, and next test dates.

## 27. Common mistakes

**Using break-glass for routine daily work.** This blurs emergency signals and widens unnecessary privileges. Separate daily operational accounts and workflows.

**Creating one global-privilege account and forgetting it.** High privileges and stale credentials make prime targets. Periodically review privileges, custody, and login alerts.

**Storing passwords in wikis or chats.** Unintended readers can copy credentials. Use vaults and audited checkouts.

**Sharing credentials without tracking users.** Eliminates attribution and individual revocation. Use individual identities where supported; otherwise enforce dual control and session recording.

**Disabling MFA to bypass outages.** Widely weakens authentication assurance. Use approved independent recovery methods.

**Letting requesters self-approve all operations.** One compromised account can self-grant privileges. Separate requester, approver, and executor.

**Omitting TTLs.** Emergency privileges linger long after incidents end. Enforce auto-expiry and inspect live sessions/tokens.

**Logging only inside the failing system.** Evidence can be lost alongside the outage. Ship audits and alerts independently.

**Not rotating credentials after use.** Cannot rule out credential copying. Rotate or re-issue per policy after every use.

**Skipping tests for fear of disruption.** Accounts silently break until emergencies hit. Use test plans and controlled read-only actions.

**Treating logout as full revocation.** Tokens, keys, and role assignments may stay valid. Separately revoke sessions, tokens, privileges, and credentials.

**Skipping post-review on emergency exceptions.** Exceptions harden into permanent shortcuts. Review, close exceptions, and update policies post-incident.

## 28. Break-glass access review checklist

- [ ] Permitted activation scenarios and triggers are defined.
- [ ] Break-glass is separated from routine administrative accounts.
- [ ] Every emergency identity has an owner and clear purpose.
- [ ] Privileges are bounded by system, account, resource, and action.
- [ ] Identity assurance exists independently of the primary IdP.
- [ ] Credentials reside in a vault or approved custody mechanism.
- [ ] Passwords or recovery codes are never stored in chat, email, wikis, or repositories.
- [ ] Requester, approver, and executor are separated where appropriate.
- [ ] Emergency exceptions define triggers, scopes, TTLs, and post-reviews.
- [ ] JIT elevation enforces auto-expiry and revocation.
- [ ] Cloud, Kubernetes, databases, KMS, and backups have appropriate recovery procedures.
- [ ] Backup network/management paths are protected and tested.
- [ ] Session recordings and audits are shipped independently.
- [ ] Alerts fire on checkouts, logins, elevations, and policy changes.
- [ ] Audit view/delete permissions are separated from break-glass privileges.
- [ ] Credentials rotate after use per policy.
- [ ] Sessions, tokens, role assignments, and temporary endpoints are revoked.
- [ ] Post-reviews, reconciliation, and incident owners are assigned.
- [ ] Schedules exist to test accounts, recovery factors, and alerts.
- [ ] Tabletop exercises cover IdP, MFA, vault, and network outages.
- [ ] Exceptions have owners, expirations, and remediation deadlines.

## 29. Required deliverables

A break-glass access review should produce:

1. **Break-glass inventory:** accounts, identities, owners, systems, environments, and purposes.
2. **Activation matrix:** triggers, severities, requesters, approvers, and termination conditions.
3. **Privilege matrix:** actions, resources, environments, scopes, and TTLs.
4. **Identity assurance design:** primary/fallback authentication, MFA, and recovery factors.
5. **Credential custody procedure:** vaults, dual control, checkout, storage, and rotation.
6. **Dependency map:** IdP, MFA, PAM, vault, network, console, and audit dependencies.
7. **Emergency workflow:** request, approval, checkout, session, revocation, and post-review.
8. **Session recording standard:** events, commands/activity, access, retention, and reviewers.
9. **Independent alerting plan:** channels, recipients, escalation, and acknowledgements.
10. **Revocation checklist:** sessions, tokens, roles, keys, certificates, firewalls, and temporary accounts.
11. **Test plan:** logins, scopes, alerts, expirations, recovery, and credential rotation.
12. **Tabletop scenarios:** outages, compromises, vault failures, and unavailable approvers.
13. **Incident playbook:** containment, recovery, evidence preservation, and reconciliation.
14. **Exception register:** legacy emergency accounts, broad privileges, missing MFA, and remediation deadlines.

Deliverables must link emergency scenarios to identities, privileges, credentials, target systems, approvers, sessions, and evidence. When an incident strikes, operations teams must know who can activate, how to verify identity, which privileges apply, how to monitor, and how to close access afterward.

Break-glass access is integral to resilience and administrative governance. When triggers are defined, identities are verified over independent channels, privileges are bounded in scope and duration, credentials are protected, sessions are independently monitored, and all temporary privileges undergo verified revocation, organizations can resolve severe incidents without turning emergency access into an uncontrolled administrative backdoor.
