# Handling Emergency Access in IAM: Break-Glass, JIT/PAM, and Verified Revocation

## 1. Why Does Emergency Access Need a Dedicated Runbook?

**Emergency access** is a mechanism allowing authorized humans or workloads to perform **a necessary action within bounded scope and duration** when standard access flows cannot handle an urgent event—such as a production outage, Identity Provider (IdP) unavailability, accidental admin lockout, or needing to block a compromised identity.

Within the **IAM operations** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, emergency access is a **Joiner–Mover–Leaver (JML) identity lifecycle** and **access governance** concern—not simply how to unlock an admin account. It requires coordinating **IdP, SSO, SCIM, RBAC/ABAC, Privileged Access Management (PAM), service identities, auditing**, and eliminating **residual access** after the situation ends.

A sound operational process balances two potentially conflicting mandates:

1. **Availability and incident response:** accountable responders retain the ability to restore services, isolate hijacked accounts, revoke credentials, or enforce Leaver blocks even when an IAM component fails.
2. **Security and accountability:** emergency paths must never become ways to bypass MFA, approvals, separation of duties (SoD), monitoring, or everyday privilege boundaries.

Emergency access can take the form of **just-in-time (JIT) elevation** via PAM, **pre-managed break-glass accounts**, or **pre-designed and tested backup admin paths**. Never assume every system already provides these options; which path applies depends on organizational architecture and procedures.

**Learning objectives:** after this lesson, readers can classify emergency access needs, evaluate genuine necessity, select the right emergency path, verify requesters, control approvals/scope/duration, monitor sessions, revoke rights/credentials/sessions, and close cases with evidence.

> **Scope:** This is a reference runbook, not instructions to create or use unauthorized privileged accounts. SLA targets, durations, roles, approver counts, MFA forms, and orchestration authority must align with specific policies, regulations, and platforms. Never arbitrarily disable system-wide security to resolve an urgent request.

## 2. Distinguishing Types of Emergency Access

| Mechanism | When Appropriate | Control Characteristics |
|---|---|---|
| **JIT elevation** | Valid account holder needs elevated access briefly | Request-based approval, scoped entitlement, TTL, audit, auto-revocation per platform support |
| **PAM privileged session** | Sensitive admin actions needed on hosts, databases, clouds, or networks | Vault/credential checkout, session brokering/recording if supported, scope, post-review |
| **Break-glass account** | Normal admin paths unusable due to IdP/PAM/policy outage or lock | Pre-provisioned, specially governed, alerts on every use, credential protection, periodic tests |
| **Emergency role/access package** | Confirmed incident requires an existing non-standing role | Approved grant, owner, expiry, operational constraints, verified revocation |
| **Local emergency admin** | App/appliance has an approved independent local admin path by design | Use only if approved; control local credentials, logs, and revocation timing |
| **Target-side authority during IdP failure** | Leaver/compromise needs instant revocation while central connector fails | App owner/PAM acts under delegated authority; sync and reconcile post-recovery |
| **Workload recovery identity** | Critical automation needs restoration when identity dependencies fail | Service owner, trusts, short-lived secrets/credentials, dependencies, least privilege |

### 2.1. Invalid Justifications

- Wanting to skip normal access request workflows because they feel slow.
- User forgot their password without confirmed emergency impact.
- Wanting standing admin "just in case" instead of JIT or tested workflows.
- Using a colleague's account or sharing passwords over chat because the requester lacks rights.
- Bypassing a security hold, Leaver, or suspension issued by an authoritative source.
- Disabling MFA, dropping SSO signature checks, or turning off audits just to enter an application.

**Rule:** requests labeled "urgent" still require **purpose, accountable owner, target systems, and exit criteria**. Urgency adjusts processing priority, not unlimited privileges.

## 3. IAM Architecture and Placement of Emergency Access Paths

~~~mermaid
flowchart LR
    HR[HRIS / Contractor source] --> JML[JML Orchestrator]
    JML --> POLICY[RBAC / ABAC / SoD / Approval]
    POLICY --> IDP[IdP / Directory]
    IDP -->|SSO: OIDC / SAML| APP[Applications / Cloud]
    JML -->|SCIM / API| APP
    REQUEST[Incident / Request] --> APPROVAL[Incident Commander / Owner / Security]
    APPROVAL --> PAM[PAM / JIT]
    PAM --> APP
    VAULT[Secret store / Break-glass control] --> EMERG[Emergency access path]
    EMERG --> APP
    PAM --> AUDIT[Audit / SIEM]
    EMERG --> AUDIT
    IDP --> AUDIT
    APP --> AUDIT
    AUDIT --> REVIEW[Reconcile & Post-review]
    REVIEW --> POLICY
~~~

**Critical point:** IdP generally manages authentication and groups, while applications manage sessions, authorization, and many local rights. **Successful SSO login does not prove emergency roles were granted right**; successful role-grant API calls also do not prove old sessions vanish upon expiry. Always reconcile **actual/effective access** inside the application.

### 3.1. Authentication and Provisioning Planes Can Be Independent

During an IdP incident:

- **SSO** may fail to issue new login sessions while apps keep honoring old sessions/tokens.
- **SCIM/API provisioning** may keep working or fail independently; check each connector's status.
- **Local access** or break-glass may remain reachable, yet only if managed and tested.
- A **Leaver** may retain API keys, SSH keys, app sessions, or delegated access even with a disabled IdP account.

Hence emergency access must pair with revocation and reconciliation workflows, avoiding opening fresh access paths IAM cannot close.

## 4. Pre-Incident Design Principles

### 4.1. Least Privilege and Contextual Constraints

Every emergency grant must specify:

1. **Who:** subject verified via persistent ID, eligible JML status.
2. **Why:** specific incident/request, impact, and needed actions.
3. **What:** roles, actions, resources, data, and environments to access.
4. **Where:** tenant, project, application, host, region, or namespace.
5. **When:** start time, expiration time, renewal rules, and revocation.
6. **How:** PAM/JIT path, backup admin account, or approved workflow, with authentication/MFA and logging.
7. **Who approves/reviews:** data owner, Incident Commander, Security/PAM, and appropriate post-reviewer.

**RBAC** should provide narrow emergency roles per task (e.g., restart service or read logs only). **ABAC** can constrain resources, trusted devices, incident sessions, environments, and times where supported; avoid overly broad conditions granting tenant-wide access.

### 4.2. Segregation of Duties (SoD)

Requesters must not self-approve their own privileges when policy mandates independent approval. When standard approvers are unreachable due to an outage, organizations need **pre-approved fallback paths**: alternate on-call duty, Incident Commander, Security duty officer, or alarmed emergency activation with mandatory post-review.

**Never build a workflow relying solely on the failing system.** If emergency access is needed to restore the IdP, activating it must not require signing into that exact IdP; however, the fallback path still requires verification, credential protection, controls, and auditing.

### 4.3. Break-Glass Is Not an "Unmanaged" Account

Valid break-glass accounts typically lack a tie to a specific HR user, yet must have a **Security/PAM owner**, inventory entry, secure credential storage/retrieval method, periodic testing procedure, and independent monitoring. Never flag or delete them as **orphan accounts** merely for missing an HR row; conversely, self-proclaimed break-glass accounts lacking owners, policies, and alerts are exceptions requiring remediation.

### 4.4. Fail-Safe and Conditional Availability

When systems cannot verify identity/policy, **do not default to broad access**. Emergency paths must be pre-designed as bounded, verifiable exceptions; depending on risk, sensitive resources may deny access until trusted sources recover.

## 5. Emergency Access Control Inventory to Prepare Ahead of Time

| Component | Required Before Incident | Risk If Omitted |
|---|---|---|
| **Break-glass/JIT role inventory** | Account/role, owner, purpose, target, scope, expiry | Unclear which rights exist or who may use them |
| **Activation workflow** | Triggers, severity, decision-makers, backup comms channels | Urgent requests stalled or opened without authority |
| **Identity proofing** | How to verify requesters when SSO/email are down | Attackers impersonating Help Desk to grab admin |
| **Credential protection** | Vault/PAM, emergency retrieval, dual control where applicable | Passwords/secrets copied or shared informally |
| **Appropriate auth/MFA** | Factors not solely dependent on potentially failing components | Total lockout or forced security bypasses |
| **Test accounts** | Safe testing of emergency paths and alerts | Discovering broken emergency accounts mid-outage |
| **Permission bounds** | TTL, scope, narrow roles, resource limits, revoke mechanisms | Lingering access lasting days or forever |
| **Independent audit** | Logs, SIEM alerts, session recording if supported, post-reviewers | Unclear who performed what actions |
| **Dependency/failover plans** | DNS/IdP/PKI/PAM/vault/backup contacts aligned | Emergency accounts knocked out by same outage |
| **Reconciliation & closure** | Checklists for stripping rights, sessions/tokens, key rotation, evidence | Incident closed while admin access remains live |

**Periodic testing:** execute under approved plans in safe environments/scopes, verifying both access capability and revocation/alerting. Never leave test-created admin credentials lingering long term.

## 6. Roles, Responsibilities, and Decision Authority

| Role | Responsibility |
|---|---|
| **Requester / Responder** | State incident, specific task, targets, duration; operate strictly within scope |
| **Incident Commander (IC)** | Confirm urgency, priority, coordination, and incident-path activation per policy |
| **IAM Operations** | Check identity/JML, roles/SCIM/IdP, execute provisioning/revocation, reconcile |
| **PAM / Privileged Access Owner** | Manage JIT, vault, break-glass, credential checkout, sessions, and revocation |
| **Application/Data Owner** | Confirm needed permissions, impact, and business verification |
| **SOC / Security** | Assess risk, compromise, approve/monitor exceptions, preserve evidence |
| **HR / Sponsor** | Confirm identity, Active/Suspended/Terminated state, contract expiry, role changes |
| **Platform / SRE** | Perform service recovery, availability checks, and production impact assessment |
| **Audit / Compliance** | Independently review emergency actions, privilege durations, and exceptions |

**RACI must bind to concrete actions** such as activation, credential checkout, elevation, extension, revocation, and closure confirmation—not merely listing who gets "informed."

## 7. SOP-EA01 — Intake and Verification of Emergency Need

**Trigger:** incident/service outage, admin lockout, active security incident remediation, or inability to block Leaver access via normal channels.

**Mandatory inputs:** `incident_id`, `request_id`, `requester_subject_id`, `target_system`, intended actions, rationale, severity, start time, expected duration, and approver/owner.

### 7.1. Intake Workflow

1. **Confirm event:** is there an active incident or documented urgent impact? If routine access, route to standard access requests.
2. **Confirm requester:** use persistent identity IDs, HR/sponsor sources, and policy-compliant identity proofing. Never rely solely on requester email or chat display names.
3. **Check JML:** is the requester Active and eligible for this duty? Any security hold, Suspended, Leaver, contractor expiry, or recent Mover transfer?
4. **Confirm target and purpose:** what minimum right solves the issue? Merely reading logs, restarting a service, or truly editing policies?
5. **Identify approval chain:** app/data owner, IC, Security/PAM; explicitly invoke on-call alternates if standard approvers are unreachable.
6. **Estimate TTL and exit criteria:** shortest window sufficient for the task—never default to "until done"; enforce expiry or compensating controls if the target lacks enforcement.
7. **Specify security controls:** appropriate MFA/auth methods, devices, networks, session monitoring, logging, alerts.
8. **Decide:** `APPROVE_SCOPED`, `REQUEST_MORE_EVIDENCE`, `DENY`, or `ESCALATE_SECURITY`. Never auto-grant just because the requester typed "urgent."

### 7.2. Decision Tree

~~~mermaid
flowchart TD
    A[Receive emergency access request] --> B{Valid incident / urgent case?}
    B -->|No| C[Standard access request]
    B -->|Yes| D{Identity & lifecycle verified?}
    D -->|No| E[Block / escalate: do not grant privileges]
    D -->|Yes| F{Suitable JIT/PAM role exists?}
    F -->|Yes| G[Approval + scope + TTL + MFA]
    F -->|No| H{Pre-approved break-glass path?}
    H -->|No| I[IC/Security select valid alternative]
    H -->|Yes| J[Activate via dual control / owner]
    G --> K[Audit + monitoring]
    J --> K
    K --> L[Execute within scope]
    L --> M[Revoke / expire + verify]
    M --> N[Post-review & close incident access]
~~~

### 7.3. Valid Request Record Example

| Field | Mock Value |
|---|---|
| Incident | `INC-2026-081`: payment system stopped processing queue |
| Requester | `person-1042`, member of authorized on-call group |
| Target | Single namespace of payment service |
| Action | Restart specific deployment and read error logs |
| Scope | `payment-namespace-ops`, no IAM edit rights |
| TTL | E.g., 30 minutes, extendable per policy |
| Approval | IC and application owner per policy |
| Control | Appropriate MFA, PAM session logs, and alerts |
| Exit | Queue working, permissions revoked, verified, and audited |

The 30-minute duration is **illustrative only**. Platforms may specify other limits; what matters is enforceable TTL and justified extensions only.

## 8. SOP-EA02 — Activating JIT/PAM Permissions

**Use when:** standard IAM paths work and short-lived permissions can be granted to the needed target.

### 8.1. Steps

1. **Compute desired emergency entitlement** from the approved request: actions, resources, namespace/tenant, ABAC attributes, duration.
2. Verify requester is not **Terminated, Suspended, or under security hold**. For Movers, grant only within current roles; never rely on old groups.
3. IAM/PAM executes the grant via a tracked workflow with ID, approval reference, and expiry; avoid standing global admin when a narrow role works.
4. Require appropriate auth factors and trusted endpoints/devices per policy.
5. Where platform-supported, bind sessions and actions to `incident_id`, start logging/session recording, and alert SOC/owners.
6. Verify **effective access at the target** before acting. Never rely on a `200` API response to prove role accuracy.
7. Monitor TTL and status throughout the session; responders execute only approved actions and never spawn out-of-scope credentials/roles.
8. Upon completion or expiry, initiate revocation and verification in SOP-EA06 even if the business incident ticket stays open.

### 8.2. Example: Resource-Scoped Temporary Grant

~~~yaml
request_id: EMG-ACCESS-EXAMPLE-082
incident_ref: INC-2026-081
requester_subject_id: person-1042
target_system: k8s-payments
resource_scope: namespace/payments
desired_role: deployment-operator
allowed_actions:
  - read-application-logs
  - restart-deployment
prohibited_actions:
  - change-cluster-admin
  - view-secrets
  - modify-identity-policy
approval_refs:
  - ic-approval-082
  - application-owner-approval-082
authentication_policy: approved-strong-authentication
activated_at: "2026-11-23T10:00:00+07:00"
expires_at: "2026-11-23T10:30:00+07:00"
audit_ref: pam-session-082
status: ACTIVE
~~~

This example illustrates **intent and permission bounds**, not directly runnable Kubernetes or PAM configs. Confirm the actual role permits no extra actions via inherited permissions, groups, or old tokens.

### 8.3. When Target Roles Are Not Narrow Enough

If a platform only offers an overly broad admin role for a small task, never auto-grant without assessment. Options may include:

- An approved workflow executing one **specific action** instead of interactive admin.
- Recorded privileged sessions with brief duration and two-person oversight.
- Emergency change with explicit IC/Security/owner risk acceptance.
- Post-incident role catalog improvements splitting admin duties by task.

Never turn a one-off exception into default permissions for every on-call shift.

## 9. SOP-EA03 — Activating Break-Glass When IdP/PAM Is Unavailable

**Use when:** normal admin channels are down and urgent recovery is proven necessary, using a pre-prepared, managed, and tested break-glass mechanism.

### 9.1. Activation Conditions

1. Confirmed incident where emergency access is genuinely required for restoration or containment.
2. Account/path is **pre-registered and pre-approved**; clear owner and purpose-fit scope.
3. User undergoes identity proofing via an **appropriate fallback channel**; never rely solely on failing email/SSO.
4. IC/Security/PAM approve per workflow. If electronic approvals also fail, follow predefined attestation/witness procedures with mandatory post-review.
5. Credentials are retrieved from secure emergency stores/vaults—never pasted into tickets/chat or shared openly.
6. Minimum monitoring or evidence capture exists even if SIEM/central logging is disrupted; sync audits post-recovery.

### 9.2. Operating Procedure

| Step | Action | Criteria |
|---|---|---|
| 1 | IC confirms outage scope and objective | Incident ID, target, operator recorded |
| 2 | PAM/Security verify operator and owner | Not a Leaver/unauthorized user |
| 3 | Approve/attest via fallback plan | Clear record and accountability |
| 4 | Retrieve credentials via secure channel | Zero secret/OTP leakage in logs/tickets |
| 5 | Sign in via exact tested emergency path | Never disable signatures/MFA elsewhere |
| 6 | Perform only approved recovery tasks | Monitor actions and expiry limits |
| 7 | Revoke sessions/credentials or rotate per policy | Zero residual access left behind |
| 8 | Reconcile accounts/roles/SCIM and review audits | Owner and Security confirm closure |

### 9.3. Special Note on MFA and Independence

Architecturally, an emergency account may require an **authentication factor independent of the failing IdP/MFA provider**. This **does not mean dropping MFA arbitrarily**. Organizations must evaluate suitable alternatives, phishing resistance, physical/device access, recovery credential protections, and monitoring to restore safely without permanent bypasses.

### 9.4. Never Recover a Tenant by Opening All Policies

Never disable Conditional Access for everyone, drop OIDC/SAML signature checks, or open "allow all" firewalls/IAM policies to fix one login flow. Fix the cause at the right layer: network, directory, signing keys, SSO, MFA, policy, or app.

## 10. SOP-EA04 — Operating Emergency Access Sessions

**Execution phase** must protect **operators**, **resources**, **data**, and **evidence**. Receiving access is only the starting milestone, not final success.

### 10.1. In-Session Controls

- **Bound resources and actions:** perform only incident-related tasks; never widen roles or targets without approval.
- **Bind identity to session:** actor, request/incident ID, target, role, session ID, timestamp, and device origin where permitted.
- **Separate read from write:** reading logs differs from changing production, rotating secrets, or editing IAM policies.
- **Track expiry:** alert prior to expiration; never self-extend sessions beyond approvals.
- **Watch anomalies:** granting admin to others, minting new keys/tokens, bulk data exports, disabling audits, editing MFA/policies, creating local accounts.
- **If compromise is detected:** halt the session/revoke privileges and escalate to SOC per workflow; never wipe logs to "clean up."
- **Do not share access:** approved operators must never share an emergency account across multiple responders.
- **Maintain evidence:** session recordings/PAM logs if available, change IDs, resource audits; store only needed metadata without raw passwords or keys.

### 10.2. If PAM / Session Recording Fails

When central logging is down, whether work may proceed depends on **policy and risk**. If fallback operation is permitted, enforce recording/witnessing, minimal actions, and post-recovery audit sync. Never claim "full audit logged" when holding only unverified manual notes.

### 10.3. Minting New Credentials During Emergencies

If recovery forces creating new workload credentials, record owner, issuer, secret store, scope, expiry, and rotation/revocation plan. Never store private keys or client secrets in source, terminal histories, tickets, or shared chat. Post-incident, verify emergency credentials were revoked or migrated to standard management.

## 11. SOP-EA05 — Extensions, Downgrades, or Early Termination

### 11.1. Extensions Require a Fresh Decision

If work outlasts the TTL:

1. Requester updates the incident, pending actions, and concrete rationale.
2. Owner/IC/Security verify whether old rights are still needed, scope shifted, or new sensitive data/risks apply.
3. Extend via approval, logging time, owner, and new expiry; never auto-renew indefinitely.
4. Check tokens/sessions, policies, and monitoring matching the extended window.
5. Downgrade to lower rights if only post-fix observation remains.

### 11.2. Early Revocation Triggers

- Incident contained or tasks finished.
- Responder ends shift, changes duties, or loses accountability.
- HR/sponsor emits a JML change rendering the person ineligible.
- Security detects compromise, unauthorized actions, wrong scope, or account suspension.
- Approval/contract expires prior to planned end.

**Never wait for the business ticket to close** before revoking unnecessary privileges.

## 12. SOP-EA06 — Revocation, Verification, and Post-Emergency Reconciliation

This is the step most often missed. **Ending a session or TTL expiring in a portal does not prove effective access vanished** if apps retain sessions/tokens, direct grants, inherited roles, or independent credentials.

### 12.1. Revocation Workflow

1. **Snapshot before-state:** emergency grants, target roles, session IDs, key refs, and approvals; verify granted scope.
2. **Revoke JIT/PAM grant:** strip temporary memberships/roles/bindings per target, close sessions, or release privileged checkouts per platform support.
3. **Revoke related sessions/tokens/credentials:** sign out, revoke refresh tokens, API keys, SSH/mTLS keys, local admin sessions as policy and risk dictate; never assume issued tokens vanish upon role removal.
4. **Restore standard policies:** remove temporary policy exceptions, firewall bypasses, service credentials, or incident local access.
5. **Readback actual state:** check IdP/Directory, SCIM, app-local roles, cloud IAM/PAM, nested grants, and change timestamps.
6. **Verify effective access:** responder can no longer perform incident privileged actions; daily rights still work per current RBAC/ABAC.
7. **Reconcile JML:** apply Mover/Leaver updates, blocking old jobs from re-granting emergency roles or accounts.
8. **Preserve data and audits:** reconcile actions taken against purpose, recording resource edits, new credentials, and test outcomes.
9. **Track residual exceptions:** failed or unverified targets require an owner, deadline, mitigations, and escalation.
10. **Independent post-review:** Security/PAM/owners inspect access timelines and residual rights before confirming emergency access closure.

### 12.2. States and Completion Criteria

| State | Meaning | Closable? |
|---|---|---|
| `REQUESTED` | Requested, awaiting approval | No |
| `APPROVED` | Scope, actor, TTL, and owner confirmed | No |
| `ACTIVE` | Emergency access currently in effect | No |
| `EXPIRED_PENDING_VERIFICATION` | TTL lapsed yet privilege loss unverified | No |
| `REVOKED_APPLIED` | API/connector/PAM reported removal | Requires readback |
| `REVOKED_VERIFIED` | Target lacks grant/credential and effective access matches | May close target |
| `EXCEPTION_OPEN` | Remaining permission/session or unverified target | Never report fully closed |
| `REVIEW_COMPLETED` | Post-review of actions, policies, credentials, and evidence done | Can close workflow |

**Principle:** request state ≠ change state ≠ **effective access in the app**. Never use a SCIM/API `200 OK` or PAM dashboard alone as proof when target sessions/roles can persist independently.

## 13. Emergency Access Within Joiner–Mover–Leaver

### 13.1. Joiner — Never Use Emergencies to Skip Onboarding

Unverified new hires, pre-start-date joiners, or users without MFA **are not eligible for emergency access by default**. If newly hired into an on-call rotation per workflow:

1. HR/sponsor confirms identity and effective date.
2. IdP/SCIM provisions accounts and valid baseline roles; required MFA/auth factors complete.
3. On-call/eligible-JIT assignment approved by owner; actual elevation triggers only on valid requests.
4. Verify no standing admin came from templates or manual workarounds.
5. Audit both eligibility rights and individual activations.

### 13.2. Mover — Leave Former Position's Privileges Behind

Upon changing roles, staff may lose authority over production or former department data:

- Revoke old-duty JIT/PAM **eligibility** immediately per Mover.
- Audit ACTIVE emergency grants and revoke early if invalid.
- If the new role needs emergency access, approve new eligibility/roles rather than copying old rights.
- Check app/cloud sessions/tokens/grants, SoD, and ABAC for the new department/project.
- Block stale events from reassigning previous admin roles.

### 13.3. Leaver — Revoke Both Normal and Emergency Access

Urgent Leavers may need blocking before IdP/SCIM recovers. Inspect:

1. IdP/SSO, VPN, and directory accounts.
2. PAM/JIT eligibility, standing admin grants, break-glass checkouts, or privileged sessions.
3. App-local accounts, service consoles, SSH keys, PATs/API keys, OAuth grants, and refresh tokens.
4. Delegations, shared credentials, resource ownership, and nested group rights.
5. Job retries/old events able to re-enable accounts or re-grant roles.

If a responder holding active emergency access becomes a Leaver/Suspended or receives a security hold, those rights must be **re-evaluated and blocked per latest lifecycle**—never kept open because an old incident remains open. Hand off tasks to an eligible responder via a fresh workflow.

### 13.4. Guests and Contractors

External responders need valid sponsors, active contracts/engagements, resource lists, expiries, and dedicated approvals. Never assign system-wide admin merely because they are support vendors. Post-incident, revoke B2B access, API keys, sessions, and local rights even if the guest account remains needed for another project.

## 14. Special Cases: Leavers, Credential Compromise, or IdP Outages

### 14.1. Emergency Access to Revoke Compromised Accounts

When admin credentials leak, SOC/PAM may need elevated authority to revoke, rotate signing keys, or lock accounts:

1. Confirm the incident and an **independent recovery actor**, avoiding using the suspected compromised account itself.
2. Scope targets, isolation steps, and risks of active credentials.
3. Activate **pre-approved** admin paths with evidence.
4. Revoke/disable affected accounts, tokens, keys, sessions, or roles at exact issuers and resource servers.
5. Sweep for rogue grants, app consents, service principals, local accounts, and persistence.
6. Restore trust and verify the emergency actor lost added privileges once finished.

Never use emergency access to skip abuse investigations or erase logs.

### 14.2. Emergency Access During Widespread IdP Failures

Confirm IdP/network/MFA/SSO faults before invoking break-glass. Distinguish:

- **IdP fails new sessions:** existing app sessions may stay valid.
- **PAM relies on IdP auth:** may fail concurrently, so backup paths must be pre-tested.
- **SCIM sync fails:** target permission control may continue via app owners.
- **Signing key/JWKS breaks:** never disable signature validation to fix logins.

Once the IdP recovers, test OIDC/SAML, MFA, Conditional Access, permission policies, and provisioning queues. Audit **all emergency bypasses, local sessions, tokens, and roles** used during the outage.

### 14.3. Emergency Access for Urgent Leavers

If HR reports immediate termination while IdP/SCIM APIs fail, delegated app owners may need admin access to disable local accounts, revoke PATs, and terminate sessions. The runbook must track:

- **Authoritative Leaver source**, immutable subject ID, and effective time.
- **Target set to block**, prioritizing sensitive resources with independent logins.
- **Operator distinct from Leaver**, approval/emergency path, and audit.
- **Unhandled states** with owners/alternate blocks; never report fully offboarded.
- **Post-recovery reconciliation** once IdP/SCIM restores so zero access paths survive.

### 14.4. Suspected Compromise of Break-Glass Credentials

This is an independent security incident affecting system-wide recovery capability:

1. Engage SOC/PAM and assess issuer, scope, usage history, vault logs, and sessions/tokens.
2. Based on risk, revoke/rotate credentials, lock or replace the account per availability plans; avoid keeping untrusted backup accounts.
3. Audit grants, tokens, roles, and secrets created by the suspected account.
4. Confirm **remaining emergency paths** stay functional and protected; never spin up unaudited new accounts.
5. Complete post-reviews of every use and update emergency drills.

## 15. Emergency Access for Service Accounts and Workload Identities

Not all "emergencies" involve interactive humans. Workloads fail to fetch tokens, CI/CD pipelines halt, or service principals lose needed rights. Yet emergency workload permissions require **owners and change control**.

| Scenario | Approach |
|---|---|
| Service account credential expired | Identify owner, vault version, dependencies, rotate via secure channel |
| Workload federation/token service fails | Check issuer, trust, metadata, and pre-designed fallbacks |
| CI/CD needs emergency production fix | Use proper service role/JIT, bound environment, no global admin |
| Service principal compromised | Isolate/revoke secrets/roles and investigate spawned grants |
| Technical owner departed | Transfer owner and review rights; never delete live prod workloads with dependencies |
| Workload decommissioned | Revoke grants, trusts, tokens/keys, and disable identity after verifying zero dependencies |

### 15.1. SOP for Emergency Workload Permissions

1. Confirm **application and owner**, not merely who ran the command.
2. Confirm incident, dependencies, and desired entitlements by environment/resource.
3. Use managed identities/workload federation or short-lived credentials where platform-supported.
4. If forced to create a temporary secret, store in vault with owner, expiry, scope, distribution, and rotation plan; **never put secrets in source, CI logs, or chat**.
5. Apply narrow roles, monitor jobs/traffic, and bound retries; never use personal admin tokens as production secrets.
6. Upon restoration, strip temporary grants, revoke old credentials, verify normal-duty scope, and complete audits.

**Never equate credential rotation with permission revocation.** New keys may carry overly broad admin policies; always reconcile RBAC/ABAC and trusts.

## 16. Common Operational Mistakes and Prevention

| Anti-Pattern | Consequence | Improved Control |
|---|---|---|
| Standing admin "just in case" | Increases compromise blast radius and excess rights | JIT/PAM, narrow roles, approval, and TTL |
| Shared break-glass password in chat | Zero actor attribution, secret sprawl | Vault/dual control where applicable, credential discipline |
| Requester self-approves own privileges | Lacks SoD, raises abuse risk | Independent approvers, pre-approved emergency policies |
| Using Leaver/Suspended accounts for emergencies | Violates lifecycle, hard to audit | Check authoritative JML prior to activation |
| Disabling MFA/audits/SSO signature checks | Opens attack surface beyond incident scope | Diagnose exact dependency, use formal emergency paths |
| TTL expires while sessions/tokens live on | Privileges survive post-incident | Revoke sessions/tokens, resource-side verification |
| Manual role removal overwritten by SCIM | Temporary access becomes standing privilege | Fix desired state/source, reconciliation, version guard |
| Never testing break-glass pre-incident | Unusable or unlogged during real crisis | Controlled periodic exercises, failback tests |
| Incident closes while emergency credentials linger | Unmanaged residual access | Expiry enforcement, post-reviews, rotation, and metrics |
| Using tenant-wide admin just to read logs | Over-exposes data and actions | Granular roles, resource-scoped ABAC |
| Deleting break-glass for lacking HR row | Breaks recovery during IdP outage | Owned PAM/Security exception registry |
| Restoring old rights for Mover/Leaver | Out-of-policy re-grants, SoD conflicts | Latest lifecycle, approvals, source version guard |

## 17. State Model and Handling Failed Retries/Revocations

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: Invalid
    REQUESTED --> APPROVED: Verified & approved
    APPROVED --> ACTIVE: Granted & verified
    ACTIVE --> EXPIRING: Nearing expiry / task done
    ACTIVE --> REVOKE_REQUIRED: Compromised / JML changed
    EXPIRING --> EXTENSION_REVIEW: Extension requested
    EXTENSION_REVIEW --> ACTIVE: Extension approved
    EXTENSION_REVIEW --> REVOKE_REQUIRED: Extension denied
    EXPIRING --> REVOKE_REQUIRED: TTL ended
    REVOKE_REQUIRED --> REVOKED_APPLIED: Revoke API succeeded
    REVOKE_REQUIRED --> EXCEPTION_OPEN: Timeout / target error
    REVOKED_APPLIED --> REVOKED_VERIFIED: Actual & effective access accurate
    REVOKED_APPLIED --> EXCEPTION_OPEN: Residual session / grant
    EXCEPTION_OPEN --> REVOKE_REQUIRED: Remediate & safe retry
    REVOKED_VERIFIED --> REVIEW_COMPLETED: Audit / post-review
    REVIEW_COMPLETED --> [*]
    DENIED --> [*]
~~~

### 17.1. Revocation Error Matrix

| Error | Investigation | Action |
|---|---|---|
| `401/403` | Broken PAM/connector credentials or scopes | Owner fixes least-privilege scope; no arbitrary admin widening |
| `404` | Target/grant ID absent or already removed | Read back actual state; avoid deleting wrong objects |
| `409/412` | Conflict/version changed | Read version/ETag if supported, recompute diff |
| `429` | Rate limit | Honor `Retry-After`, bounded jittered retry/backoff |
| `5xx/timeout` | Unclear whether applied | `UNKNOWN`, read back before retrying |
| `2xx yet grant persists` | Cache, async job, inherited role, or local grant | Reconcile target; never close early |
| TTL unenforced at target | Tokens/sessions/roles persist | Revoke explicitly and monitor until verified |

**Retries are safe only with idempotency and version checks.** Stale grant events must never execute after a revocation command when the requester became Leaver/Suspended or the incident ended. For active high-risk emergency privileges where revocation temporarily errors, open a **security exception** with containment and escalation rather than infinite retries.

## 18. Runbook Pseudocode: Granting, Monitoring, and Revoking Emergency Access

This conceptual example models a **control flow**, not production admin code. Live systems must implement dedicated IAM policies, authorization, concurrency, auditing, and API limits.

~~~text
request_emergency_access(request):
    assert request.incident_id and request.target_id
    actor = resolve_immutable_subject_id(request.requester)
    lifecycle = read_authoritative_lifecycle(actor)

    if not identity_proofing_passed(actor) or lifecycle.is_ineligible:
        reject_and_escalate(request)
        return

    if not emergency_trigger_verified(request.incident_id):
        route_to_standard_access_workflow(request)
        return

    desired = calculate_minimum_emergency_entitlement(
        request.action, request.resource, policy, approvals
    )
    if violates_sod_or_security_hold(actor, desired):
        reject_and_escalate(request)
        return

    if not independent_approval_valid(request, desired):
        use_only_documented_emergency_approval_fallback_or_deny()
        return

    grant = grant_idempotently(
        actor, desired, expires_at=approved_expiry(request)
    )
    verify_effective_access_is_within_scope(grant)
    start_audit_and_monitoring(grant, request.incident_id)
    schedule_revocation_or_expiry_check(grant)

close_emergency_access(grant):
    latest = read_authoritative_lifecycle(grant.actor)
    stop_privileged_sessions_when_supported(grant)
    revoke_grants_and_credentials(grant)
    actual = read_target_state(grant.target, grant.actor)

    if actual.still_allows_emergency_actions:
        open_security_exception_with_owner_and_deadline(grant)
        apply_authorized_containment()
        return

    verify_normal_access_matches_current_policy(latest)
    review_session_and_change_audit(grant)
    record_verified_revocation_and_close(grant)
~~~

**Implementation invariants:** each activation binds `incident_id`, `request_id`, `subject_id`, `target_id`, `grant_id`, `policy_version`, timestamps, and approvals. Concurrent execution must guard against races among **expiry**, **extensions**, **Leavers**, and **grant retries**. Check latest lifecycle and expiry before every re-grant.

### 18.1. Why Must Expiration Be Enforced at Two Layers?

A JIT policy may expire in PAM while **application sessions** survive or access tokens retaining old privileges remain accepted by resource servers. Ideally, systems bound both grant and session lifetimes and support target-side revocation/denial. Where instant revocation is unsupported, policy must log the **risk window**, monitoring, and fallback containment.

## 19. Audit, Telemetry, and Tracking Metrics

### 19.1. Minimum Audit Record

~~~yaml
emergency_access_record_id: EMG-EXAMPLE-084
incident_ref: INC-2026-081
request_id: EMG-REQ-084
actor_subject_id: person-1042
actor_lifecycle_state: ACTIVE
owner_ref: payments-application-owner
target_system: production-payments
resource_scope: namespace/payments
emergency_type: JIT_PAM
requested_action: restart-payment-worker
approved_role: namespace-deployment-operator
policy_version: iam-policy-v18
approval_refs:
  - ic-approval-084
  - owner-approval-084
authentication_evidence_ref: auth-event-084
activated_at: "2026-11-23T10:00:00+07:00"
approved_expiry_at: "2026-11-23T10:30:00+07:00"
session_audit_ref: pam-session-084
operation_evidence_ref: deploy-event-084
revocation:
  requested_at: "2026-11-23T10:18:00+07:00"
  grant_revoked: VERIFIED
  privileged_session_closed: VERIFIED
  credentials_reviewed: VERIFIED
  effective_access: NORMAL_POLICY_ONLY
after_review_ref: security-review-084
exceptions: []
status: REVIEW_COMPLETED
~~~

**This is mock data** with no real credentials. Production records retain IDs/references, verification outcomes, timestamps, and owners; never record raw passwords, MFA codes, secrets, access tokens, private keys, or session cookies.

### 19.2. Meaningful Operational Metrics

| Metric | Meaning |
|---|---|
| **Emergency activation count** | Activations by system, role, team, and trigger |
| **Time to authorized activation** | Latency from valid request to accurate privilege grant |
| **Scope overrun / unauthorized action** | Out-of-scope actions, policy violations, or security alerts |
| **Time to verified revocation** | From task/TTL end until effective access aligns with policy |
| **Overdue emergency grants** | Expired rights still active or unverified |
| **Break-glass usage rate** | Break-glass frequency, triggers, and post-reviews |
| **Emergency credential rotation completion** | Credential rotation/revocation completion post-checkout/incident |
| **JML stale privilege count** | Residual emergency rights of Movers/Leavers |
| **Unreviewed emergency sessions** | Sessions awaiting owner/Security post-review |
| **Failover exercise success** | Periodic test pass rate for activation + revocation |
| **Regrant recurrence** | Emergency rights re-granted by stale connectors/events |
| **Exception age** | Age of unresolved exceptions, segmented by risk |

Metrics must separate **requested**, **approved**, **granted**, **API-revoked**, and **verified**. A PAM dashboard reporting "0 active grants" without inspecting app sessions misses residual access.

### 19.3. Evidence Required for Case Closure

1. Incident and emergency rationale confirmed; requester, targets, actions, and duration clear.
2. Valid approvals or policy-permitted emergency fallback paths documented with evidence.
3. Authentication/identity proofing and JML state checked at activation time.
4. Granted permissions scoped accurately, with logs of actions and any exceptions.
5. Grants, sessions, tokens/credentials revoked or managed as time-bound exceptions.
6. **Actual state** and **effective access** on all relevant targets match current policy.
7. Break-glass credentials/local paths locked, rotated, or returned to protected custody per rules.
8. Security/PAM/owner post-review completed; root causes and improvements updated.

## 20. Practice Scenarios

### Scenario A — IdP Down, Need to Restore Admin Access

The IdP fails to issue new logins; PAM depends on the same IdP, blocking on-call from admin consoles. A critical payment service stops processing transactions.

**Approach:** open an incident, confirm outage and on-call role, verify an independent tested break-glass path, approve/attest via fallback rules, execute exact recovery steps, and keep logs. Afterward, revoke/re-evaluate sessions and credentials, verify IdP/SSO/SCIM recovery, and confirm zero residual emergency access. Never disable MFA or signature validation tenant-wide.

### Scenario B — Need to Read Logs yet Requester Demands Global Admin

A responder needs to read error logs in one namespace yet asks for cluster-wide admin because that role already exists.

**Approach:** evaluate the exact task, pick a namespace log-reader or narrow role; if unsupported, owner/Security assess a short-lived monitored PAM option. Never grant standing Global Admin merely for lack of a granular role catalog.

### Scenario C — JIT Expired yet API Token Keeps Admin Scope

PAM privilege TTL expires and the dashboard shows expired, yet a service API still honors an admin token issued earlier.

**Approach:** do not mark `REVOKED_VERIFIED`. Locate issuer/resource server, revoke the token/session or enforce deny policies where supported, verify admin actions fail, diagnose why session TTL decoupled from grant TTL, and fix the design.

### Scenario D — Employee Switched Roles yet Retains JIT Admin

A former SRE moved to Finance. Their SRE PAM eligibility was never removed and they request JIT to fix production.

**Approach:** reject using old role eligibility; check latest Mover event, strip eligibility, and inspect live grants/sessions. If genuinely needed for the incident, issue fresh task- and SoD-compliant approvals with narrow scope/expiry; never lean on standing eligibility from a past job.

### Scenario E — Urgent Leaver While SCIM Fails

HR confirms Terminated; a key SaaS stays active, SCIM API returns 503, and the departed user holds a PAT.

**Approach:** an authorized responder uses SaaS admin controls to disable the account, revoke the PAT/sessions, and block local rights, recording evidence. Track the connector exception and reconcile upon recovery; never report fully offboarded while unverified access paths remain.

### Scenario F — Break-Glass Used Without an Incident

SIEM alerts on a weekend break-glass login with no incident record; the user claims "just testing."

**Approach:** SOC/PAM verify account, actor, session, actions, and intent; treat as out-of-process usage until clarified, restricting/rotating credentials by risk and auditing. If a legitimate drill missed ticketing, fix drill protocols; never dismiss alerts just because it is an emergency account.

### Scenario G — Service Principal Given Overly Broad Temporary Access

A CI/CD pipeline needed to deploy one app, yet due to permission errors received full cloud project admin and kept it post-deploy.

**Approach:** locate owners and dependencies, design an environment/resource-scoped service role, migrate the workload, revoke admin grants and temporary secrets, verify normal job runs and cloud audits. Never substitute personal admin tokens.

### Scenario H — Approver Unreachable During Incident

An incident requires changing an app policy while standard approvers cannot access SSO. The requester offers to approve on their own account.

**Approach:** use predefined fallback decision channels (IC/Security/on-call approver, logging evidence and post-reviews). If no authorized option exists, escalate or fail closed per policy; never self-approve or mint unaudited admin access.

### Scenario I — Emergency Role Re-Granted After Removal

IAM removes an emergency role inside the app while a sync job keeps the user in a source group; minutes later the role reappears.

**Approach:** investigate desired state, event IDs/versions, group mappings, and connector retries. Fix the source, block re-grants, run idempotent reconciliation, and verify target/session access is gone rather than looping manual app removals.

## 21. On-Call Shift Runbook Checklist

| Stage | Verification Criteria |
|---|---|
| **Trigger** | Incident/request genuinely urgent with ID and severity/impact? |
| **Identity** | Requester verified, Active, no security holds? |
| **Scope** | Actions/resources/environments/duration minimized? |
| **Approval** | Owner, IC, Security/PAM per policy, zero self-approval? |
| **Authentication** | Suitable MFA/fallback used without disabling broad controls? |
| **Activation** | Grant applied to exact target, actual/effective access in scope? |
| **Session** | Logs/monitoring, expiry, in-session actions and edits captured? |
| **JML** | Newer Mover/Leaver events protected from stale grant retries? |
| **Revoke** | Roles/grants, sessions/tokens/credentials, and local paths addressed? |
| **Verify** | Privileged actions denied; normal permissions match policy? |
| **Evidence** | Request, approvals, actor, before/after, timestamps, reviews complete? |
| **Exception** | Unrevoked rights have owners, mitigations, and deadlines? |
| **Review** | Break-glass/JIT post-reviewed; policies and lessons updated? |

## 22. Summary

**Emergency access is not unconditional admin authority.** It is a **pre-designed exception with accountable owners, explicit duration, minimal scope, operational controls, and verified revocation**. In IAM operations, well-prepared break-glass/JIT/PAM enables responding to IdP outages, production failures, and urgent blocks without breaking Zero Trust or least privilege.

Crucially, recovery must close the permission lifecycle: **Joiners** never bypass verification, **Movers** never carry over old privileges, **Leavers** never retain sessions/tokens or local access, **service accounts** maintain owners and safe credentials, and **IdP/SSO/SCIM/RBAC/ABAC** reconcile back to desired state post-incident. Emergency access truly ends only when **effective access across target systems conforms to policy with auditable evidence**.
