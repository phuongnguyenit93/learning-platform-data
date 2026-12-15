# Emergency privileged identity

## 1. Objectives and context

In the **Privileged Identities** chapter, an *emergency privileged identity* is an identity prepared to perform privileged operations required during an emergency, when normal administrative paths are unusable or no longer trustworthy. This access mechanism is commonly called **break-glass access**.

PAM must both tightly control administrative privileges and preserve recovery capability if the identity system, vault, access portal, or approval workflow fails. If every means of fixing a system depends on the very system that is broken, the organization can lock itself out of recovery.

After this lesson, you will be able to:

- Distinguish an emergency identity, an emergency credential, and a break-glass procedure.
- Define when it may be used, who is accountable, and how much privilege is needed.
- Check dependencies that could eliminate backup access paths.
- Design credential custody, monitoring, revocation, and post-use handling.
- Produce evidence for audits and incident investigations without exposing secrets.

## 2. What is an emergency privileged identity?

An **emergency privileged identity** is an identity with a predefined permission scope intended to restore administrative capability or handle an emergency according to policy. It can be represented as a dedicated account, an emergency role, or another identity mechanism supported by the platform.

Three components must be separated:

| Component | Role | Conceptual example |
| --- | --- | --- |
| Identity | Subject recognized by the system and assigned permissions | A recovery account dedicated to an administrative domain |
| Credential or authentication method | Means of proving authority to use the identity | Separately safeguarded secret or hardware authentication token |
| Break-glass procedure | Rules for decision, usage, monitoring, and access termination | Incident-based activation, recording credential recipient, post-use review |

Merely having a backup password does not constitute a complete break-glass mechanism. It is also necessary to know who may use it, for what purpose, via which path, the actual permission scope, and how to restore a secure state afterward.

Conversely, an account named "emergency" that is routinely used for operations is effectively acting as a day-to-day administrative account. Purpose and usage behavior matter more than naming.

### 2.1. Relationship to normal administrative accounts

| Aspect | Normal administrative identity | Emergency identity |
| --- | --- | --- |
| Need | Scheduled administrative work | Recovery or handling a defined emergency |
| Access path | Through normally operating PAM mechanisms | Through paths prepared for specific failure scenarios |
| Usage frequency | According to valid tasks | Rare, justified, and reviewed |
| Permissions | Task-scoped, potentially JIT/JEA | Recovery-goal-scoped; may require broad privileges within a domain |
| Monitoring | Per operational policy | Must clearly detect every use and function even if primary monitoring fails |
| Termination | Per task lifecycle | Terminate access, handle credentials, reconcile changes, and restore backup readiness |

Built-in administrative accounts are not automatically managed emergency identities. If one is chosen for recovery, its permissions, owner, authentication methods, and corresponding procedures must still be inventoried.

### 2.2. Two scenarios that must be distinguished

- **Administrative system disruption:** need to restore authentication services, network paths, vault, or misconfigurations.
- **Suspected administrative system compromise:** need an appropriate execution path and trust anchor to avoid continuing to rely on a compromised component.

A backup path sufficient for a connectivity outage may not be suitable when the identity provider, admin workstation, or vault itself has been compromised. Design must explicitly state which scenarios it protects against and which assumptions must still hold.

## 3. When is use permitted?

Usage criteria must be defined in advance, tied to impact severity and the status of normal administrative paths.

Appropriate examples depending on approved scope:

- An authentication policy misconfiguration prevents valid administrators from logging in.
- A PAM component or identity federation service is down while an essential system requires recovery.
- Normal administrative credentials are suspected of exposure and need isolation, revocation, or control recovery.
- Time-bound privilege issuance mechanisms fail, preventing urgent recovery tasks through normal channels.

Using break-glass should not rest solely on a sense that "this way is faster". Routine administrative work, an unapproved request, or an urge to bypass privilege limits should be handled through the workflow appropriate to that work.

Each usage must answer:

1. What incident is occurring and what is the impact?
2. Why are normal administrative paths unusable or untrustworthy?
3. Which capability needs restoration, on which resources?
4. Who decides to use it, who executes, and who will review?
5. What conditions mark completion and access termination?

If the situation does not allow waiting for full normal approval steps, policy must predefine decision authority and exception logging. Do not wait until the approval system is down to decide who may use the emergency path.

## 4. Designing permissions around recovery objectives

### 4.1. Identify the administrative domain and required functions

Least privilege still applies to emergency identities. However, an identity-system recovery task may require stronger permissions than a small operational task. What is required is explaining what objective each permission serves and bounding it to the appropriate domain.

Examples:

| Recovery objective | Permissions that may be needed by design | Scope to constrain |
| --- | --- | --- |
| Fix a policy causing lockout | Read and edit relevant policies | Exact assigned identity domain or tenant |
| Restore administrative connectivity | Modify management network configuration | Devices and segments requiring recovery |
| Restore vault service | Authorized service or data recovery operations | Designated vault cluster and environment |
| Revoke exposed credentials | Disable or rotate affected credentials | Affected identities and targets |

These are examples for needs analysis, not default permission sets applicable to every product. Actual permissions must map to the platform's authorization model and recovery capabilities.

### 4.2. Do not combine every domain into a single identity

An emergency identity capable of simultaneously administering test environments, production, secret stores, and log systems carries an immense blast radius if compromised.

Consider separating by trust boundary, environment, and recovery objective. The number of identities must balance blast radius against manageability; a fixed number should not be mandated across every organization regardless of actual architecture.

Effective permissions must be verified from actual permission sources, including groups, roles, and inherited policies. Renaming labels or moving credentials to a different storage location does not reduce an identity's permissions.

### 4.3. JIT and standing privileges on emergency paths

If the JIT mechanism remains operational and sits outside the failed domain, it can be used to time-bound emergency privileges. However, if JIT depends on the very component needing recovery, it may be unusable in the intended scenario.

Some designs therefore must retain an identity with pre-staged recovery permissions. This is an exception requiring explicit governance: the narrowest scope meeting the objective, protected credentials, detection on every use, reviewed custodianship, and periodic usability testing.

One cannot assume "disable account when unused" suits every scenario. If unlocking depends on the already-broken system, that design defeats the backup purpose. Distinguish identity existence, permission state, and ability to retrieve or use authentication material.

## 5. Dependency checking: is the backup path actually usable?

### 5.1. Identifying circular dependencies

A common circular dependency is:

```text
To fix the identity system
    -> must log into the PAM portal
    -> PAM portal requires the broken identity system

To fix the vault
    -> need recovery credentials
    -> credentials live only inside the broken vault
```

A separate account can still suffer the same circular dependency if it relies on the same authentication service, same failing policy, same network path, or same access device.

### 5.2. Building a dependency table by scenario

| Component | Questions to ask |
| --- | --- |
| Authentication and federation | When the IdP or federation fails, can the emergency path still authenticate? |
| Additional factor | Does the alternative factor depend on the same disrupted service? |
| Credential store | If the primary vault is unusable, is there another properly protected way to obtain valid credentials? |
| Network and admin entry point | Can target systems be reached without passing through the failed component? |
| Documentation and contacts | Are they readable when internal portals or normal logins are disrupted? |
| Approval and notification | Are authorized decision makers and alternate channels available when primary systems are down? |
| Execution device | Is there a workstation or access point sufficiently trusted for that incident type? |
| Target system | Is it still running and does it support the chosen backup authentication method? |
| Evidence | How can activities be recorded and transferred for retention after the incident? |

The objective is independence from **dependencies assumed to fail**. It does not mean stripping all control layers or being able to operate when all underlying infrastructure is down. If the target system is no longer running or underlying platform access is absent, a separate backup identity cannot restore it on its own.

### 5.3. Independence does not mean abandoning strong authentication

Emergency identities should not default to disabling MFA or removing all authentication conditions. Choose strong authentication methods with an appropriate failure domain, managed backup tokens, or platform-supported recovery mechanisms.

If a normal access condition could lock out the recovery path itself, design a specific exception and compensate with suitable controls. Exceptions must define scope, rationale, accountable owner, and monitoring; avoid an identity exempted from every condition with no one able to explain why.

Check also who can alter or disable the emergency path. If every routine administrator can break it undetected, the desired independence may not exist.

## 6. Owners, custodians, and usage accountability

An accountability model can distinguish:

| Role | Responsibility |
| --- | --- |
| Identity owner | Validate purpose, permission scope, lifecycle, and ongoing need |
| Authentication material custodian | Protect, hand over, and check status of credentials or authenticators |
| Decision authority | Determine whether the situation meets emergency usage criteria |
| Operator | Exercise permissions for the objective, record activity, and close per procedure |
| Monitor or reviewer | Reconcile actual usage against decision and verify post-event handling |

A small organization may not have distinct individuals for every role. When roles are combined, explicitly document the responsibility and arrange reviews proportional to impact.

Separation of duties or multi-party requirements can reduce the risk of a single person pulling credentials and hiding usage. However, ensure assigned individuals can genuinely participate during an emergency. If dual control is used, verify after-hours coordination and resilience when a site is unavailable.

For shared target identities, the accountability chain must connect the person receiving authentication material, retrieval time, usage session, and incident ID. Seeing only the emergency account name in logs does not identify the operator.

## 7. Safeguarding credentials and authentication material

### 7.1. Target properties

Credentials must be sufficiently strong, unique to the assigned scope, and safeguarded via an appropriate mechanism. Never reuse the same secret across multiple independent recovery domains.

Storage approaches can include a secured vault with an appropriate fallback path, hardware authenticators, or managed offline custody. The choice must align with the platform and the outage scenarios it needs to survive.

Regardless of choice, define:

- Who can retrieve, inspect, or replace the authentication material.
- How retrieval or usage is detected.
- Whether the backup copy still matches current state on the target system.
- When one storage location or token is lost, what alternative remains usable.
- How to update without accidentally losing all valid recovery paths.

Do not record secret values in runbooks, tickets, incident chat messages, or audit reports. Those locations should hold only material identifiers, policy-managed locations, and necessary handover records.

### 7.2. Avoiding uncontrolled copies

Someone retrieving a credential and saving an extra copy on a personal machine destroys visibility into who holds the secret. Printed or offline copies must also be inventoried and lifecycle-managed, rather than treated as safe simply for being offline.

If credentials are changed on the target system while forgetting to update the backup copy, the emergency path may fail right when needed. If only the backup copy is updated without changing the target, management records misrepresent reality.

Updates require a verification step confirming correspondence between safeguarded material and the target system, without exposing authentication values in evidence.

### 7.3. Expiration and custodian changes

Credentials, certificates, or authenticators can expire, fail, or be revoked. Custodians can also change roles or leave the organization. Thus, emergency identity lifecycles must track permissions, authentication methods, and accountable individuals together.

Do not enforce an expiration policy without someone updating and verifying the backup path. At the same time, preserving recovery capability is no excuse to leave exposed credentials, lost devices, or former custodians' access active.

## 8. Usage procedure during an incident

### 8.1. Step 1 — Confirm situation and objective

The decision authority records the incident ID, impact scope, reason normal paths are unusable, and target outcome. If the primary ticketing system is down, use a prepared backup recording method and reconcile once restored.

Timestamps and information sources must be clearly noted. Manual records should not imply false precision if clocks or event timings remain unverified.

### 8.2. Step 2 — Retrieve material and prepare access point

The designated individual retrieves authentication material via the defined mechanism. Evidence must capture who retrieved it, when, and why, without recording secret values.

The access point must match the incident type. If normal workstations or identity systems are suspected of compromise, using emergency credentials from the same unevaluated environment can expose the recovery path as well.

### 8.3. Step 3 — Execute within necessary scope

The operator performs only changes required for the decided recovery or response objective. Significant scope changes must be documented and authorized under the corresponding incident authority.

Prefer explainable, reconcilable, and verifiable actions. Do not use an emergency session to handle unrelated routine work. If the platform supports time or session limits without sacrificing recovery capability, apply appropriate bounds.

### 8.4. Step 4 — Confirm recovery and end usage

Verify that the service or normal administrative path operates as required. Close the emergency session, end temporary access capabilities, and record changes made.

Closing a browser window does not guarantee all tokens, remote sessions, or connections have terminated. Termination methods must rely on actual platform mechanisms.

### 8.5. Step 5 — Post-use handling

After the event:

- Reconcile actual actions against recorded objective and authority.
- Review resulting changes to permissions, configurations, accounts, keys, or authentication methods.
- Rotate or revoke credentials, tokens, and related material per policy and exposure status.
- Terminate surviving sessions and check for unintended access paths.
- Update custody storage and verify the emergency path is valid for next use.
- Archive evidence and resolve identified gaps or discrepancies.

For shared passwords revealed to an operator, plan secret rotation after use. For hardware mechanisms or short-lived credentials, post-use handling must fit the material type and actual event; a generic "change password" action cannot apply to every case.

Avoid disabling or deleting the final recovery path before verifying normal administrative and backup alternatives. Equally, do not leave temporary privileges active indefinitely simply because the incident ended.

## 9. End-to-end example: IdP policy causes lockout

### 9.1. Context

A policy change locks administrators out of logging in via the IdP. The PAM portal also uses that IdP. Target systems remain operational, but all normal administrative paths depend on the misconfigured policy.

The organization prepared a recovery identity in the relevant administrative domain, with an authentication method independent of the failing federation component and supported by the target platform. Credentials or authenticators are safeguarded under a separately tested process.

### 9.2. Handling by design

| Phase | Action required | Evidence |
| --- | --- | --- |
| Confirmation | Check lockout scope and decide to use emergency path | Incident ID, decision maker, objective |
| Retrieval | Assigned person retrieves material via backup mechanism | Recipient, timestamp, material identifier |
| Access | Use appropriate admin entry point and prepared path | Target identity, access source, timestamp |
| Recovery | Inspect and fix only the policy causing lockout | Before and after changes, execution outcome |
| Verification | Test normal admin path within permitted scope | Recovery verification outcome |
| Closure | Close session, handle material, and review changes | Revocation result, custody update, reviewer |

The decisive factor is that the recovery path was prepared and does not share dependency on the failed component. If the backup identity still had to authenticate through the same locked IdP, creating an extra account would not solve this scenario.

### 9.3. If IdP compromise is suspected

When signs indicate the IdP has been compromised, merely editing the policy to log back in is insufficient. Assess the trust anchor used for recovery, authentication material potentially exposed, and permission changes created by the attacker.

Depending on incident scope, coordinate session revocation, credential handling, and configuration restoration from a verified source. An emergency identity is an execution capability within a response plan; it does not by itself guarantee the environment is clean after a successful login.

## 10. Monitoring when primary systems are also failing

Every use of an emergency identity must be detected. Alerts can rely on material retrieval, logins, sensitive actions, permission changes, or modifications to the emergency identity itself.

However, alert channels sharing the disrupted system may fail. Define alternative detection and recording suited to the anticipated scenario, such as target logs, independent notification channels, or controlled manual logging while collection systems recover.

Upon recovery, reconcile evidence sources and explicitly note any visibility gaps. Do not conclude "no activity occurred" simply because log collection was down during that window.

An evidence set should correlate:

```text
Incident ID
  -> usage decision
  -> recipient of authentication material
  -> target identity and session
  -> actions, resources, outcomes
  -> session termination and credential handling
  -> review and confirmation of next-time recovery readiness
```

Logs and session recordings must be protected so privileged users cannot arbitrarily erase all traces undetected. Independence, tamper resistance, and limitations of each evidence source must be understood; no single log store can be assumed immutable by default.

## 11. Inventory and recovery capability drills

### 11.1. Minimum inventory record

| Field | Content |
| --- | --- |
| Identifier and domain | Which system, environment, and trust boundary the identity belongs to |
| Objective | Scenarios where usage is authorized |
| Effective permissions | Recovery functions, permission sources, and resource scope |
| Owner | Person accountable for maintaining need and usability |
| Custodians | Who manages material, alternates, and handover |
| Dependencies | Authentication, network, vault, devices, documentation, and decision channel |
| Authentication method | Material type and management reference; do not record secrets |
| Monitoring | Events to alert on, recipients, and fallback when primary channel fails |
| Lifecycle | Expiration, material rotation, custodian changes, and revocation |
| Testing | Last test date, outcome, open gaps, and remediation owner |

### 11.2. Drills must test the real usage path

A test login while every system is healthy proves only a fraction of readiness. Validate assumptions tied to failure modes: can documentation be read, the right people reached, material retrieved, targets reached, and recovery functions executed?

Drill content must suit the environment and remain controlled so it does not trigger an actual outage. Combine tabletop checks, simulations, and scoped tests; breaking production services is not necessary to prove every assumption.

After a drill, confirm backup material remains valid, no stray sessions or temporary privileges remain, and any exposed secret information is handled per procedure.

Testing frequency should reflect system criticality and change rate. Changes such as swapping IdPs, editing access policies, altering management networks, migrating vaults, or changing custodians can invalidate prior test results.

## 12. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Preparing only a password in a document | Secret exposure, lack of accountability, unknown validity | Manage identity, material, and procedure together |
| Everything still depends on primary IdP or vault | Inaccessible when that exact component fails | Inspect failure domains and backup paths by scenario |
| Disabling all authentication layers by default | Recovery path becomes a weak entry point | Use suitable methods and clearly scoped exceptions |
| One identity administering every environment | Compromised credential has massive blast radius | Separate by trust boundary and recovery need |
| Routine usage for convenience | Loses emergency signal, increases exposure, hinders review | Fix routine operational workflows and track every use |
| Target credential and backup copy diverge | Login fails when recovery is needed | Update and verify correspondence in a controlled manner |
| No suitable alternate custodian | Material exists but cannot be retrieved in an emergency | Prepare roles, coordination, and fallback options |
| Closing incident without handling sessions and permissions | Temporary access path persists | Verify closure, review changes, and handle credentials |
| Cleaning up by deleting the last recovery path | Loses response capability for the next incident | Confirm valid paths before altering or removing |
| Relying only on failing central logs | Visibility gap mistaken for absence of activity | Prepare alternate sources and reconcile post-recovery |

## 13. Applied exercise

An organization has an account named `emergency-admin`. This account logs in via the same IdP as normal administrators, and its password resides only in a vault requiring that IdP to unlock. The on-call team uses the account weekly because it is faster than requesting access. After each use, nobody checks remaining sessions or created permission changes.

Analyze:

1. Which points prevent this path from meeting recovery objectives when the IdP fails?
2. Why does the account name not prove it is a governed emergency identity?
3. Which responsibilities should be separated and what evidence added?
4. How can weekly operational needs be handled without continuing to rely on break-glass?
5. What checks are needed before changing the authentication method or credential storage location?

**Answer guidance:** eliminate circular dependencies within the scenarios it must survive, define recovery objectives and permissions, and govern custodians and every use. Weekly work should be designed as normal administrative tasks with least privilege and suitable JIT/JEA. Transitions must verify the alternate path works before retiring the old path; post-use checks must inspect sessions, resulting permissions, and backup material status.

## 14. Key takeaways

An emergency privileged identity is part of control-recovery resilience. It must be prepared in advance, bounded by objective, safeguarded in its authentication material, and tested beforehand against dependencies that could fail.

An operable design must simultaneously answer three questions: **can it be accessed in anticipated scenarios, can usage be controlled and traced, and can a safe state be restored afterward**. Answers must cover accounts, permissions, credentials, sessions, accountable people, and evidence.
