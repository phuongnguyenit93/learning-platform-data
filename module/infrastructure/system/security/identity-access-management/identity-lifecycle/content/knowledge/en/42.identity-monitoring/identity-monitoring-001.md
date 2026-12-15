# Identity Monitoring in IAM: Tracking Identities, Lifecycle, and Effective Access

**Identity monitoring** is the continuous activity of **collecting, correlating, analyzing, alerting on, and verifying** events related to identities, accounts, authentication, permissions, sessions, credentials, and lifecycle states. The goal is to detect **invalid identities, anomalous activity, misprovisioned permissions, residual access, and blind spots in policy enforcement** — before they persist and turn into serious incidents.

For example, HR reports a Leaver employee at 17:00; the IdP reports that the account has been disabled, yet an API still accepts a previously issued JWT and a local account has not been revoked. A proper monitoring system does not stop at `account.disabled=true`: it connects **Leaver event → revocation request → role/account state → session/token → PERMIT/DENY decision at the target**, detects gaps, and orchestrates verification.

This lesson belongs to the **Identity monitoring** chapter, topic **Identity monitoring**, of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. Its content aligns with **Joiner–Mover–Leaver (JML)** identity lifecycle management: from proofing, account creation, and permission provisioning to review, adjustment, and revocation when duties change. The lesson connects **IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM, non-human identities, auditing, and residual access reduction**.

**Principle:** **A successful login does not prove permissions were granted properly; a successful revoke command does not prove every target has blocked access; seeing no logs does not prove there is no activity.** Monitoring must distinguish **source events, desired state, observed state, effective permissions, latency, and evidence quality**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define identity monitoring and distinguish **logging, identity audit, access review, SIEM, UEBA, and IAM governance**.
2. Identify telemetry for **person/workload, account, role, grant, authentication, session, token, credential, owner, and lifecycle state**.
3. Correlate HR/VMS, IdP, directory, SCIM, application, API, PAM/PIM, and cloud sources using **canonical IDs and correlation IDs**.
4. Design detection for delayed provisioning or excess permissions in **Joiner–Mover–Leaver**, anchored to effective timestamps and target readback.
5. Detect **orphan/duplicate accounts, excessive privilege, unauthorized grants, residual access, and regrants**.
6. Monitor **service/workload/CI/CD/Kubernetes/OAuth client** accounts using a model distinct from human accounts.
7. Understand monitoring limitations across **RBAC/ABAC/PBAC, IdP/SSO, sessions, and tokens**.
8. Design alerts, triage, incident response, and collector quality monitoring.
9. Measure **coverage, freshness, detection delay, revoke propagation, and verified closure**.
10. Use diagrams, data models, pseudocode, scenarios, and checklists to implement controls.

## 2. How Does Identity Monitoring Differ from Related Activities?

| Activity | Primary Question | Output |
|---|---|---|
| **IAM/IGA** | Which permissions is a subject allowed to have and why? | Policy, desired entitlements, workflow |
| **Identity monitoring** | Which identities/permissions are changing, drifting, or unverifiable? | Alerts, drift, owner gaps, telemetry |
| **Authentication logging** | Who authenticated when, with what factor, and with what result? | IdP/SSO/MFA events |
| **SIEM/security analytics** | Do aggregated events indicate signs of intrusion? | Correlation, case, incident |
| **UEBA** | To what extent does behavior deviate from baseline? | Risk/anomaly signal, requiring triage |
| **Access review/recertification** | Are permissions still approved by the business owner? | KEEP/REVOKE/MODIFY |
| **Identity audit** | Can we prove controls operated properly? | Snapshot, decision, remediation/readback |
| **Incident response** | When risk is seen, who verifies and intervenes? | Containment, recovery, evidence |

Monitoring often generates signals for **event-driven reviews**, detects policy drift, or opens incidents. A **REVOKE** decision after review must in turn be tracked by monitoring until **effective permissions at the target are verified**.

### 2.1. More Logs Do Not Guarantee Good Observability

Millions of login log lines do not help analysis if they lack **canonical subject, account, target, resource, action, policy version, and trustworthy timestamps**. Telemetry must be selected based on **control questions**, not by measuring success solely by ingested log volume.

## 3. Six Object Layers to Monitor

| Layer | Objects | Example Signals | Risk if Missed |
|---|---|---|---|
| **Identity lifecycle** | Person, contractor, workload, engagement, owner | Joiner/Mover/Leaver, owner changed | Identities without valid basis continue accessing |
| **Account lifecycle** | IdP, app-local, directory, DB, cloud account | Created/enabled/disabled/deleted | Orphan accounts, local bypass |
| **Authentication** | Login, SSO, MFA, recovery, federation | MFA reset, risky login | Account takeover |
| **Authorization** | Role, group, ACL, policy, JIT eligibility | Role granted/revoked, policy changed | Excessive permissions, privilege creep |
| **Session/credential** | Cookie, token, PAT, key, cert, privileged session | Token issued, session open, key rotated | Residual access after revoke |
| **Governance/evidence** | Owner, review, exception, SoD, readback | Review overdue, exception expired | Unowned or unaddressed risks |

A single subject can have multiple accounts, credentials, and grants. **Do not collapse everything into a single `userStatus` field** and infer the system is safe.

## 4. Identity, Account, Actor, Session, and Entitlement

~~~text
Canonical subject: P-2048 (employee)
  ├─ Engagement ENG-A, status ACTIVE
  ├─ IdP account IDP-2048
  │    ├─ SSO session SES-103
  │    └─ OAuth grant/token family GR-7
  ├─ CRM account CRM-88
  │    └─ Direct ACL customer.export@tenant-A
  └─ Cloud admin persona CLOUD-2048
       └─ PIM eligible project.admin

Non-human subject: workload:nightly-reconcile
  ├─ Service principal SP-91
  ├─ CI/CD or scheduler run RUN-12
  └─ Data API permission invoice.read@tenant-B
~~~

These concepts should be distinguished:

- **Actor:** The human or automation performing an operation.
- **Subject:** The identity being authenticated/authorized by the system.
- **Account:** The entity at the IdP/target.
- **Session/token:** The context or artifact proving access.
- **Grant/entitlement:** The basis permitting an action on a resource.
- **Owner:** The person/team responsible for governing the subject/account.
- **Desired state:** Permissions allowed to exist by policy/JML.
- **Effective access:** Actions actually accepted by the PEP/Resource Server.

An **ACTIVE** person can hold an unauthorized local account; an IdP account can be **DISABLED** while an old JWT remains valid; a role can be removed from a group while a direct ACL still returns PERMIT. Every layer must be checked.

## 5. Identity Monitoring Reference Architecture

~~~mermaid
flowchart TD
    HR["HR/VMS<br/>JML + engagement"] --> COL["Collectors + normalization<br/>Source, event time, IDs"]
    IDP["IdP/SSO/MFA/OAuth<br/>Auth + tokens"] --> COL
    DIR["Directory/SCIM<br/>Accounts + groups"] --> COL
    IAM["IAM/IGA/PAM/PIM<br/>Grants + reviews"] --> COL
    API["Cloud/App/DB/Resource Server<br/>Audit + PERMIT/DENY"] --> COL
    WL["Service catalog/CI-CD/K8s<br/>Workload + owner"] --> COL
    COL --> BUS["Event pipeline<br/>Dedup, provenance, integrity"]
    BUS --> GRAPH["Identity correlation<br/>Subject–account–grant–target"]
    GRAPH --> ST["Desired / Observed / Effective<br/>State + freshness"]
    ST --> DET["Detections<br/>JML drift, anomalies, risk"]
    DET --> TRI["IAM Ops / SOC / Risk owner<br/>Triage + decisions"]
    TRI --> ACT["Approved remediation<br/>Revoke, rotate, reassign"]
    ACT --> TARGET["Target enforcement<br/>PEP / identity provider"]
    TARGET --> VERIFY["Readback + safe test<br/>Close or exception"]
    VERIFY --> ST
    BUS --> HEALTH["Collector health<br/>Coverage + gaps + delay"]
    HEALTH --> TRI
~~~

This is a **logical model**; existing systems can be orchestrated together without deploying each block as a separate product.

### 5.1. Event-Driven and State Reconciliation Complement Each Other

- **Event-driven:** Reacts early when HR emits Leaver, MFA reset, PIM activation, or role grant.
- **Periodic reconciliation:** Reads back targets at appropriate intervals to detect missed events, local accounts outside IAM, or self-regranting roles.

Relying solely on events can **miss out-of-pipeline changes**; relying solely on periodic scans can **detect too late**.

## 6. Telemetry Sources and Their Limitations

| Source | Useful Data | Limitations |
|---|---|---|
| **HR/VMS** | Person/engagement, status, effectiveAt, sponsor | Does not prove applications revoked access |
| **IdP/SSO** | Login, MFA, sessions, group claims, grants | Does not cover all app-local accounts |
| **Directory LDAP/AD** | Accounts, nested groups, replication, auth | Does not know all direct app ACLs |
| **SCIM connector** | Create/update/disable/group PATCH, response | Does not revoke JWTs/PATs by default |
| **IAM/IGA** | Requested/approved/desired rights, review | Desired does not automatically mean effective |
| **PAM/PIM** | Checkout, JIT, eligible/active grant, session | Target sessions can outlive the broker |
| **Cloud IAM/audit** | Service principal, role bindings, API actions | Requires actor/owner mapping |
| **Application/API** | Account, resource/action, PERMIT/DENY | May lack direct admin paths |
| **Database** | User, role, session, DDL, audit | Shared accounts reduce attribution |
| **Vault/PKI** | Credential access, cert expiry/rotation | Must not log plaintext secrets |
| **CI/CD/K8s** | Repo, workflow/run, workload, namespace | Job actor differs from target subject |
| **Service catalog** | Owner, purpose, lifecycle/dependency | Can go stale without reconciliation |
| **SIEM/case system** | Incident, alert triage, response | An alert is not proof of attack |

### 6.1. Source of Truth by Subject Type

HR/VMS can be authoritative for **humans and engagements**; the service catalog/deployment registry is authoritative for **workloads**, while the **target** is the trusted source for enforced permissions there. Login timestamps cannot replace HR contracts, and a `svc-` naming prefix cannot prove an account is non-human.

### 6.2. Monitoring Health Is Security Data

If a connector sends no events for 30 minutes, the true state is **telemetry degraded/unknown**, not "zero violations." Last seen, collection lag, drop count, and pipeline outages must be tracked.

## 7. Correlatable and Auditable Event Model

Fields that should be defined consistently:

| Field | Meaning |
|---|---|
| `eventId` / `eventType` | Unique event and action type |
| `sourceSystem` / `schemaVersion` | Source and data version |
| `sourceEventTime` / `observedAt` | When it occurred and when the collector received it |
| `canonicalSubjectId` | Correlated person/workload |
| `sourceAccountId` | Account at IdP/target |
| `actorId` / `actorKind` | Who/which job performed it; differs from subject if delegated |
| `resourceId` / `tenantId` | Scope of affected object |
| `action` / `decision` | Action and PERMIT/DENY/CHANGE |
| `grantSourceRef` | Role, group, direct ACL, or policy |
| `changeId` / `incidentId` | Change/incident basis if any |
| `correlationId` | Links from workflow to target |
| `policyVersion` | Rule applied |
| `result` / `verificationStatus` | Outcome and verification level |

### 7.1. Illustrative JSON Event

~~~json
{
  "schemaVersion": "identity-event-v1",
  "eventId": "EVT-2026-4102",
  "eventType": "ENTITLEMENT_REMOVAL_OBSERVED",
  "sourceSystem": "crm-authorization-api",
  "sourceEventTime": "2026-12-05T17:02:00+07:00",
  "observedAt": "2026-12-05T17:02:05+07:00",
  "canonicalSubjectId": "P-2048",
  "sourceAccountId": "CRM-USER-8821",
  "actor": {"kind": "WORKLOAD", "id": "iam-provisioner"},
  "resource": {
    "applicationId": "crm-production",
    "tenantId": "tenant-A",
    "action": "customer.export"
  },
  "grantSourceRef": "direct-acl-399",
  "changeId": "JML-MOVER-221",
  "correlationId": "CORR-8821",
  "policyVersion": "access-policy-v4",
  "result": "REMOVED_FROM_ASSIGNMENT",
  "verificationStatus": "PENDING_EFFECTIVE_ACCESS_CHECK"
}
~~~

**Simulated data, not a standard schema.** An assignment removal event does not guarantee that all tokens/sessions or other grant sources have lost effect.

### 7.2. Protect Events at the Source

Do not record **passwords, OTPs, access/refresh tokens, session cookies, or private keys** in logs. Use protected token/session references, typed and privacy-classified schemas, and access controls over who can query them.

## 8. Correlation: Connecting Actor, Subject, Account, and Target

A person can log in via SSO, use a separate admin persona, open a PAM session under a shared target account, and trigger a CI/CD job using a service principal. Reading only per-system usernames makes it very difficult to explain **who changed what permissions and on what basis**.

~~~text
Human actor P-2048
  -> SSO session SES-103
  -> Approved change CHG-901
  -> CI/CD run RUN-700
  -> Workload principal SP-DEPLOY-PROD
  -> Cloud API request REQ-88
  -> Role policy change policy-123
  -> Audit event EVT-2026-5200
~~~

Use **stable IDs** and mappings with `validFrom/validTo`. Emails can change, IPs are NAT/VPN'd, hostnames are reused; do not use them as unique identity keys. When mapping is missing, retain **UNKNOWN_ACTOR/LOW_CONFIDENCE** instead of guessing a specific person.

### 8.1. Scheduled Automation Does Not Always Have a Human Actor

If a job runs on a scheduler, logs must record **job/run ID, trigger/policy version, and technical owner**. Do not fabricate the "operator" as whoever wrote the code a year ago if they did not initiate that request.

## 9. Joiner Monitoring: Provisioning Accounts/Permissions with Proper Basis

**Joiner** requires identity verification, account creation, and permission provisioning based on engagement/role. Monitoring should track:

- Is an account created before the start date limited to **onboarding access only**, or has it entered production?
- Are first login and token issuance before `effectiveAt` permitted by policy?
- Do baseline roles/birthright grants match the role catalog and approvals?
- Does a Joiner assigned a privileged role have valid authority and SoD?
- Are there duplicate accounts due to rehire, aliases, or identity correlation errors?
- Are MFA enrollment/credential issuance bound to the right owner and trust?
- Did SCIM provisioning to the app complete with target readback?
- If HR cancels onboarding: were pre-created accounts/credentials revoked?

**Early account creation is not automatically a violation** if the onboarding purpose is approved. Monitor **actual business access** at policy time, not merely account existence.

## 10. Mover Monitoring: New Permissions Must Not Mask Old Permissions

Mover involves changing role, department, location, project, or engagement. The characteristic risk is **privilege accumulation**: new permissions are added while old permissions remain.

~~~text
T0: P-2048 belongs to Sales / Project-A
    assigned: crm.export@tenant-A

T1: HR emits Mover to Finance / Project-B
    desired: invoice.read@B
    undesired: crm.export@A

T2: IAM adds Finance role
T3: SCIM removes Sales group
T4: CRM direct ACL still grants crm.export@A
T5: API customer.export@A still returns PERMIT

Conclusion: Mover has not reached effective desired state.
~~~

Monitoring must connect **Mover effectiveAt → desired entitlement delta → provisioning tasks → target roles/ACL → token/session → API decision**. Also check PIM eligibility, human CI/CD/vault permissions previously held, and regrants from sync/IaC.

### 10.1. Multiple Engagements

A contractor has projects A and B; A ends while B remains ACTIVE. Block **A's permissions** accurately and keep B valid if policy permits. Do not apply a global `accountDisabled` if only one engagement was terminated.

## 11. Leaver Monitoring: Revocation Timing and Residual Access

Leaver requires tracking **the time from the HR/VMS effective event until the Resource Server/target no longer allows actions lacking valid basis**.

~~~mermaid
sequenceDiagram
    autonumber
    participant HR as HR / VMS
    participant IAM as IAM / IGA
    participant IDP as IdP / SSO
    participant TAR as App / SCIM / Target
    participant MON as Identity monitoring
    participant VER as Verification / Risk owner
    HR->>IAM: Leaver + effectiveAt
    IAM->>IDP: Disable / revoke sessions
    IAM->>TAR: Revoke grants + local access
    HR-->>MON: Authoritative lifecycle event
    IDP-->>MON: Account/session outcome
    TAR-->>MON: Target change + API events
    MON->>MON: Compare desired/observed/effective
    MON-->>VER: Overdue, residual or unknown
    VER->>TAR: Safe readback / authorization check
    TAR-->>VER: DENY / PERMIT / UNKNOWN
    VER-->>MON: Verified result / exception
~~~

### 11.1. Which Paths to Check?

- IdP/SSO sessions and app-local accounts.
- SCIM groups, nested grants, direct ACLs, cloud roles.
- Access/refresh tokens, PATs, API keys, SSH keys/certificates.
- PAM/PIM eligible/active privileged roles and target sessions.
- Database/VPN connections, external guest access.
- Credentials the Leaver previously knew or could retrieve from vault.
- Permissions from other still-valid engagements.

For example, HR effectiveAt 17:00, IdP disable 17:01, SCIM update 17:03, API negative test DENY at 17:06. **There is only evidence of DENY at 17:06 within the tested scope**; one cannot assert access was blocked at exactly 17:00.

### 11.2. Unknown Differs from Denied

If the target times out or the collector fails, `verification=UNKNOWN`; this requires a risk owner, mitigation, and retry. **A network failure is not an authorization DENY**.

## 12. Contractors, Guests, and Federated Identities

Partner accounts may authenticate successfully at an external IdP even though their engagement at the tenant has expired. Monitoring must track:

- Is the sponsor/engagement still ACTIVE?
- Are external issuer/subject mappings accurate and is trust approved?
- Did local app roles/guest memberships expire at the right milestone?
- Do group/federation mappings automatically grant broader scope than intended?
- Do target sessions/tokens still allow access after engagement end?
- Were two engagements mistakenly revoked together?
- Were guests created without a sponsor?

**A successful SSO login does not prove the engagement at the target resource is still valid.** Identity and resource authorization must be verified independently.

## 13. Monitoring Non-Human Identities and Service Accounts

**Non-human identities (NHI)** include service accounts, OAuth clients, cloud service principals, managed identities, Kubernetes ServiceAccounts, bots, CI/CD, and recovery jobs.

| Type | Signals Worth Tracking | Finding |
|---|---|---|
| **Service principal** | Owner, grants, secret/key, API actions | Ownerless, excessive role |
| **OAuth client** | Token issuance, allowed scope/audience | Client exceeds grant |
| **Managed identity** | Runtime binding, cloud IAM role | Role remains after workload retirement |
| **CI/CD** | Repo/workflow/run, release, deploy actor | Staging modifies production |
| **Kubernetes ServiceAccount** | Namespace, RoleBinding, pod identity | Unnecessary Cluster-admin |
| **DB service user** | Permission, credential, session | Residual DBA role |
| **Bot/RPA** | Automation owner, runtime, app actions | Using human password for bot |
| **Backup/recovery** | Recovery purpose, DR drills, secret | Unowned privileged identity |
| **Certificate/mTLS** | Issuer/trust, expiry, rotation | Unmanaged cert/key |

### 13.1. Owner JML Differs from Workload Lifecycle

When the owning engineer undergoes Mover/Leaver, **do not automatically delete production workloads**. Monitoring must require **owner transfer**, remove the human's permissions to vault/CI/cloud, assess previously known credentials, rotate based on risk, and verify the workload account still has purpose/least privilege. When the service truly retires, revoke the principal, roles, keys/tokens, direct ACLs, and perform readback.

### 13.2. Last Used Is Not Enough

A recovery account may be rarely used yet legitimate; a service principal used daily may still hold an unnecessary `cloud.owner` role. **Purpose, dependency, owner, and effective scope** are required.

## 14. Monitoring IdP/SSO Login and Authentication

Signals:

- Login success/failure by subject/account/app/client/time.
- Multiple failures followed by one success.
- Login after Leaver/suspend or from an admin account outside policy.
- Authentication context weaker than required for sensitive operations.
- New device/session and anomalous risk indicators.
- Federation assertions from mismatched issuer/audience.
- SSO session persisting after security revoke if policy requires blocking.
- Admin/direct login outside mandatory PAM/bastion.
- Login near MFA reset or anomalous password recovery.

**Do not treat IP geolocation as absolute truth.** VPNs, proxies, NAT, and mobile carriers can cause false "impossible travel." Alerts require triage using trusted context and actual activity.

## 15. Monitoring MFA, Account Recovery, and Assurance

Especially monitor:

1. Adding/removing authenticators for privileged accounts.
2. MFA reset after a helpdesk request lacking proofing/approval.
3. Changing recovery method followed by opening an anomalous new session.
4. Downgrading to a weaker factor than risk policy requires.
5. Repeated MFA prompt failures, anomalous against baseline.
6. Step-up prior to policy changes or sensitive exports.
7. Password/credential changes accompanied by multiple token issuances.
8. Emergency bypass/fallback activated without valid basis.

**An MFA reset does not automatically prove compromise**: a user changing phones may be legitimate. Examine actor, identity verification workflow, timestamps, case ID, policy, and subsequent actions. Never log OTPs, recovery codes, or private keys.

## 16. Monitoring Directory/SCIM Provisioning

| Event | Questions to Track |
|---|---|
| SCIM create/update | Does the target account map to the right canonical subject? |
| SCIM `active=false` | Are local sessions/tokens still accepted? |
| Group removal | Do direct ACLs/nested roles still grant permissions? |
| Directory replication delay | Do DCs/replicas still see old permissions? |
| IdP disable | Do RP/app local sessions remain? |
| Connector retry/timeouts | Duplicate operations or partial apply? |
| Directory privilege group change | Is there approval and are effective permissions right? |
| Federation trust config change | Are issuer/certificate/metadata approved? |

**HTTP 200/202** reflects the endpoint contract, not a guarantee that all API keys/sessions/direct ACLs were revoked. If directory/IaC automatically regrants a removed role, find the **source-of-truth** causing the regrant instead of removing it in an infinite loop.

## 17. Monitoring RBAC/ABAC/PBAC and Effective Permissions

**RBAC** grants by role, **ABAC** uses attributes, and **PBAC** relies on policy and context. Monitoring must observe:

- **Identity drift:** Incorrect or unknown subject–account mapping.
- **Role drift:** Role/group outside catalog/approval.
- **Attribute drift:** Stale department/tenant/status in cache.
- **Policy drift:** Allow/Deny rules changed outside change management.
- **Direct grant drift:** App-local ACLs absent from IGA.
- **Session drift:** Tokens/connections still holding old permissions.
- **Ownership drift:** Roles/service accounts without an owner.
- **Regrant drift:** IaC/controllers recreating revoked permissions.

~~~text
Desired:   P-2048 does not have customer.export@tenant-A
Assigned:  IdP group Sales was removed
Target:    CRM direct ACL still grants customer.export@tenant-A
Effective: API returns PERMIT for the corresponding action
Detection: RESIDUAL_EFFECTIVE_ACCESS
~~~

**Do not compare role names alone**; the Resource Server also evaluates resource, action, tenant, trusted attributes, deny rules, and tokens/sessions.


## 18. Monitoring Privileges with PAM/PIM and Break-Glass

Privileges can allow creating identities, changing roles, viewing secrets, modifying production, or disabling auditing. Therefore, beyond logins, monitor **standing, eligible, and active privileges**, including:

1. New admin grants, especially via direct assignment.
2. PIM **eligible** roles not yet activated but capable of being activated.
3. JIT activation, purpose, approval, TTL, and target.
4. PAM checkout, actor–shared account mapping, session start/end.
5. Target actions: changing IAM policies, federation trust, MFA, keys, audit.
6. Credentials or local accounts created during an admin session.
7. Privileged sessions persisting after role activation expiry.
8. Direct access bypassing mandatory brokers per policy.
9. Emergency/break-glass without an incident or post-use review.
10. Logging/recording unexpectedly disabled while a privileged session is active.

### 18.1. JIT Expiry Does Not Automatically Block Target Sessions

~~~text
20:00  PIM grants database.admin role until 20:30
20:10  PAM opens DB session
20:30  PIM reports activation expired
20:45  DB session still allows ALTER ROLE
21:00  DB session finally closes

Monitoring finding:
  PRIVILEGED_SESSION_SURVIVED_GRANT_EXPIRY
~~~

You must determine the target's ability to **kill sessions, re-evaluate authorization, and revoke credentials**. Do not conclude permissions are gone solely because the PIM dashboard shows an expiry timestamp.

### 18.2. Emergency Monitoring When PAM/IdP/SIEM Fails

Break-glass paths must sometimes be independent of the failing component. Pre-designed **fallback logging, actor attribution where feasible, native target audit, out-of-band notification channels, and post-use reviews** are needed. Failed monitoring must never turn into an unrestricted `PERMIT_ALL` rule.

## 19. Sessions, Tokens, and Credentials: Different Clocks

A subject may have **IdP SSO sessions, application session cookies, OAuth access/refresh tokens, mobile sessions, PAT/API keys, cloud CLI credentials, SSH certs, or database connections**. These artifacts have different TTL/revocation semantics.

| Event | What Monitoring Must Check |
|---|---|
| IdP user disabled | Do local apps and Resource Servers still accept requests? |
| Logout of one app | Do IdP/SSO and other apps still have sessions? |
| Refresh-token family revoked | Do already-issued JWT access tokens last until `exp`? |
| Client secret rotated | Are old client credentials and tokens still used? |
| PIM grant expired | Does the target privileged session still return PERMIT? |
| Service principal retired | Do cloud IAM roles, API keys, certs, ACLs remain? |
| MFA reset | Do sessions require re-auth/revocation per policy? |
| Idle timeout | Are background requests erroneously extending human sessions? |

### 19.1. A Valid JWT Can Still Violate Authorization

An access token with a valid signature, issuer, audience, and expiry does not prove a request **is permitted on a specific tenant/resource**. APIs must check the appropriate policies, and monitoring should capture **auth decision events** when proving permissions.

### 19.2. Session End Differs from Grant End

A PAM session may close, yet a role/PAT continues enabling another permission. A revoked role may still linger in a token/session cache. **Termination state must be defined per scope**, not by a single record.

## 20. Monitoring Governance: Ownership, Approval, and Review

Identity monitoring is not only intrusion detection; it also detects **unaccountable permissions**.

| Signal | Handling Direction |
|---|---|
| Human account without engagement | Check JML/target/owner mapping |
| Service principal without owner | Locate service/deployment and assign technical owner |
| High-risk role granted without approval | Investigate grant source and risk |
| Overdue access review | Escalate reviewer/resource owner |
| Reviewer self-KEEPs privileged role violating SoD | Independent review/exception |
| REVOKE decision but API still PERMITs | Remediation and effective access verification |
| Approved exception past expiry | Risk escalation, no auto-close |
| Automation regrants permissions | Fix provisioning source-of-truth |
| Owner Mover still holds vault/CI admin | Remove human administrative entitlements |
| Role catalog lacks semantics | Enrich entitlement dictionary before review |

### 20.1. Distinguish Every Step

~~~text
REVIEW_PENDING
  -> DECISION_RECORDED
  -> REMEDIATION_REQUESTED
  -> TARGET_CHANGE_OBSERVED
  -> EFFECTIVE_ACCESS_VERIFIED
or
  -> EXCEPTION_OPEN / ESCALATED
~~~

**An item with `review=COMPLETE` does not equate to `access=VERIFIED_REVOKED`**. Monitoring must track separate states alongside an audit trail.

## 21. Anomaly Detection Must Be Context-Aware

A rule may detect:

- Impossible travel between two logins.
- Password spraying or multiple failures then success.
- Out-of-hours privilege elevation.
- Admin account unexpectedly creating a new key.
- Sudden spike in workload API traffic.
- MFA reset followed by sensitive data access.
- New service principal receiving cloud owner role.
- Login via direct path disallowed by policy.

However:

- IPs via VPN/NAT/mobile carrier can distort geolocation.
- Legitimate batch jobs can spike API calls at month-end.
- Emergency response can occur at 02:00.
- A rarely used account can be a mandatory recovery identity.
- Account lockouts can result from misconfigured clients.

**A signal is not a conclusion of attack.** Triage requires **identity, grant, risk, workload, incident/change, baseline, and target actions**, then classifying as benign, authorized exception, control failure, suspected compromise, or confirmed incident per procedure.

## 22. Prioritized Alert Cases

| Detection Group | Example Condition | Responsible Entity |
|---|---|---|
| **JML_TIME_VIOLATION** | Login or API PERMIT after Leaver effectiveAt | IAM + App owner + SOC |
| **MOVER_RESIDUAL_ACCESS** | Old action still PERMIT after role change | IAM + Resource owner |
| **ORPHAN_ACCOUNT** | Account lacks mapping/owner within required scope | Identity governance |
| **UNAPPROVED_PRIVILEGE_GRANT** | Admin role elevated outside workflow | Security + PAM/target owner |
| **REGRANT_AFTER_REVOKE** | Permission reappears after verified revoke | Provisioning/IaC owner |
| **MFA_RECOVERY_RISK** | MFA reset mismatches approval or pairs with odd login | IdP/security |
| **FEDERATION_TRUST_CHANGE** | Issuer/certificate/mapping modified outside change | IAM platform + security |
| **CREDENTIAL_EXPOSURE** | Secret/token appears in logs | Incident response |
| **PRIVILEGED_SESSION_OVERTIME** | Target session still takes actions after JIT expiry | PAM/target owner |
| **WORKLOAD_OWNER_MISSING** | High-privilege service principal lacks owner | Service/platform owner |
| **POLICY_DRIFT** | PDP/PEP policy deviates from baseline | App/security owner |
| **MONITORING_GAP** | Collector loses logs while high privileges are active | Observability/incident |
| **REVIEW_REMEDIATION_OVERDUE** | REVOKE has not reached target state past SLA | IAM governance + target owner |
| **SUSPICIOUS_TOKEN_REUSE** | Already-USED refresh token re-presented | Authorization Server/security |
| **UNEXPECTED_SERVICE_IDENTITY_USE** | Job uses principal outside permitted environment | Cloud/CI owner |

### 22.1. Rules Need Versions and Basis

An alert should store **ruleId, ruleVersion, detection time, source events, account/target, evidence confidence, current JML state, and owner**. Not just an unexplained `suspicious=true` string.

## 23. Time Correlation: Sequence of Behavior Matters

An individual event may be valid; a sequence of events may indicate an incident:

~~~mermaid
sequenceDiagram
    autonumber
    participant HR as HR / VMS
    participant IDP as IdP / MFA
    participant IAM as IAM / IGA
    participant API as Resource Server
    participant MON as Identity monitoring
    participant SOC as SOC / IAM Ops

    HR-->>MON: Mover P-2048 effective 09:00
    IDP-->>MON: MFA factor reset 09:05
    IAM-->>MON: Admin role granted 09:06
    IDP-->>MON: New session 09:07
    API-->>MON: Bulk export permitted 09:08
    MON->>MON: Correlate subject + grant + resource + time
    MON-->>SOC: High-priority risk signal + evidence
    SOC->>IAM: Verify approval, status, ownership
    SOC->>API: Check action/resource context and containment need
    SOC-->>MON: Triage decision and case outcome
~~~

The sequence above **does not automatically prove an attack**. It could be a valid incident/recovery or a policy violation. However, connecting **MFA change → privilege grant → session → bulk action** provides far better triage basis than four independent alerts.

### 23.1. Late or Out-of-Order Events

If cloud audit arrives 3 minutes late, `ingestedAt` order differs from `sourceEventTime`. The correlation engine must design for **time windows, allowed lateness, deduplication, and source clock skew**; never automatically turn an earlier-arriving request into an earlier-occurring action.

## 24. Event-Driven Detection and Periodic Reconciliation

| Approach | Best For | Limitations |
|---|---|---|
| **Streaming events** | Leaver/privileged grant, login risk, token reuse, emergency | Loses events if collector/queue fails |
| **Scheduled target inventory** | Orphan accounts, direct ACLs, stale roles, credential inventory | Delayed detection between scans |
| **State diff** | Desired vs observed roles/accounts/grants | Needs consistent mapping and as-of |
| **Effective permission checks** | Proving target PERMIT/DENY for specific actions | Covers only tested scope |
| **Access review signals** | Business necessity, owner certification | Periodic decisions can become stale |
| **Threat intelligence/risk signals** | Account compromise context | Has false positives, varies by source |

### 24.1. Monitoring Direct Out-of-Workflow Permissions

An operator can assign permissions directly at the target without going through IGA, so **IGA workflow logs see no request**. Periodic target inventory and native audit must detect **unmanaged grants** and identify the actor, approval, and remediator.

### 24.2. Reconciliation Must Handle Inherited Permissions

A role granted via nested groups or policy conditions might not appear as a direct assignment. **Grant provenance/lineage** must be modeled so effective permissions are not missed and shared multi-system groups are not deleted erroneously.

## 25. Freshness, Eventual Consistency, and Convergence Time

Monitoring must distinguish:

- `sourceEventTime`: When the source claims the event occurred.
- `observedAt`: When the collector recorded it.
- `processedAt`: When correlation/detection completed.
- `desiredEffectiveAt`: When policy required permissions to change.
- `targetAppliedAt`: When the target confirmed applying the change.
- `verifiedAt`: When readback/permission-check occurred.
- `lastHeartbeatAt`: When the collector source was last active.

A Leaver effectiveAt 17:00 where the target DENYs at 17:06 may violate a policy with an immediate cutoff. **Report actual latency and measurement scope**, rather than substituting the 17:01 revoke command timestamp.

### 25.1. Set Expectations by Risk

Production admin resources may require faster response than low-sensitivity apps. There is no universal SLO number for every organization. **Allowed latency, time sources, cache freshness, connector retries, and canary/negative tests** must be defined by policy.

### 25.2. As-Of Mismatch

Comparing a role snapshot at 08:00 with directory state at 10:00 and HR state at 12:00 can produce false drift. Store **asOf/observedAt + staleness** per source and only conclude when data covers the required timeframe.

## 26. Telemetry Quality and Continuity

Pipeline failure modes:

- Collector stops sending events yet the dashboard stays green.
- Connector reads 80% of targets while 20% return permission errors.
- Duplicate delivery generates multiple alerts.
- Log schema change breaks actor/subject mapping.
- Timezone/clock skew scrambles event order.
- Event backlog creates false SLA breaches or late detections.
- Storage retention deletes data before the audit window.
- A critical source drops without alerting.
- Logs capture raw tokens or unintended sensitive data.
- SIEM/central collector breaks right during emergency access.

### 26.1. Separate Health Signals from Security Detections

| Health Metric | Usage |
|---|---|
| **Source last seen** | Detect silent sources |
| **Ingest/processing lag** | Know when events arrive late |
| **Event drop/dead-letter count** | Identify lost records |
| **Schema validation failure** | Handle unparseable events |
| **Source API permission failures** | Detect collector permission loss |
| **Inventory coverage** | Identify systems/accounts outside scope |
| **Time sync skew** | Protect timeline accuracy |
| **Correlation unmatched rate** | Identify accounts unmapped to canonical subjects |
| **Log integrity failure** | Detect altered artifacts |
| **Recovery/replay success** | Measure recovery after outage |

**A `MONITORING_GAP` alert can be high priority** if it is the sole source observing a privileged target actively being accessed.

## 27. Alert Lifecycle: From Detection to Verified Closure

~~~mermaid
flowchart TD
    A["Event / State mismatch"] --> B["Detection<br/>Rule + evidence + confidence"]
    B --> C["Dedup / correlation<br/>Risk + entity + time window"]
    C --> D["Route to IAM Ops / SOC / owner"]
    D --> E{"Triage outcome?"}
    E -->|Benign / false positive| F["Document reason<br/>Tune rule if needed"]
    E -->|Authorized exception| G["Validate approval, TTL<br/>Monitor expiration"]
    E -->|Policy violation / compromise| H["Contain + investigate<br/>Authorized action"]
    H --> I["Revoke / rotate / correct target"]
    I --> J["Readback / safe negative test"]
    J --> K{"Effective state verified?"}
    K -->|Yes| L["Close with evidence"]
    K -->|No / Unknown| M["Exception + owner + deadline"]
    M --> I
    F --> N["Audit outcome + learning"]
    G --> N
    L --> N
~~~

### 27.1. Event ACK Differs from Resolved

- **ALERT_CREATED:** Rule detected.
- **ACKNOWLEDGED:** On-call person received it.
- **TRIAGED:** Verified/investigated basis.
- **ACTION_REQUESTED:** Remediation command issued.
- **TARGET_CHANGED:** Target reported update.
- **VERIFIED_CLOSED:** Permissions/conditions in scope meet policy.
- **EXCEPTION_OPEN:** Insufficient evidence or unresolved.

**ACK in 2 minutes does not prove permissions were removed in 2 minutes.**

## 28. Priority Levels and Risk-Based Routing

| Illustrative Level | Example | Handling Direction |
|---|---|---|
| **Informational** | Joiner account created per workflow | Correlation/audit, do not disturb |
| **Attention** | Account mapping missing owner, atypical login | IAM owner checks in workflow |
| **High** | Admin role granted without approval, Leaver target unverified | IAM/SOC/target owner triage |
| **Critical** | Leaver still PERMITted for production admin action, suspected privileged session hijack | Incident response per policy |
| **Monitoring degraded** | Log/collector down on critical privileged target | Fallback + owner restores monitoring |

### 28.1. Severity Is Not Decided by Event Name Alone

`ROLE_GRANTED` can be valid under JIT approval; `MFA_RESET` can be valid because a user changed phones. Risk must evaluate **resource sensitivity, actor authority, request scope, timing, incident/change context, subject status, and intervention capability**.

### 28.2. Separate Triage Permissions from Intervention Permissions

A SOC analyst might see an alert without having permission to kill a database session. Processes must define **who can revoke accounts/tokens, who stops workloads, who approves availability impact, and who performs post-review**.

## 29. Structured Detection Policy Example (YAML)

~~~yaml
# Control intent model only, not a standard SIEM configuration.
policyId: identity-monitoring-v1
owner: iam-security-governance
sources:
  required:
    - hr-vms-lifecycle
    - idp-authentication
    - directory-groups
    - target-authorization
  health:
    alertWhenSourceSilent: POLICY_DEFINED
    monitorSchemaErrors: true
    monitorIngestLag: true
identity:
  canonicalCorrelationRequired: true
  unknownOwnerCreatesFinding: true
  sourceTrustRequired: true
lifecycle:
  joiner:
    checkAccessBeforeEffectiveAt: true
    detectUnexpectedBirthrightPrivilege: true
  mover:
    compareOldNewDesiredGrants: true
    checkResidualAccess: true
  leaver:
    requireTargetVerification: true
    doNotWaitForReviewCampaign: true
  nonHuman:
    requireOwnerAndPurpose: true
    checkRetiredWorkloadResidualGrants: true
detections:
  - unapproved-privileged-grant
  - account-active-after-leaver
  - mover-residual-access
  - orphan-identity
  - suspicious-mfa-recovery
  - regrant-after-revoke
  - privileged-session-after-jit-expiry
  - monitoring-gap
response:
  requireRiskBasedTriage: true
  prohibitAutoCloseOnUnknownTarget: true
  storeEvidenceReferencesNotSecrets: true
  exceptionsNeedOwnerAndExpiry: true
~~~

**Do not apply thresholds/symptoms mechanically.** Policies must be configured with trusted data sources and supported capabilities. A field `requireTargetVerification=true` does not magically provide a permission-check API if the target lacks that capability.

## 30. JML Drift Evaluation Pseudocode

~~~python
# Pseudocode for learning, not a production IAM engine.
def assess_identity_state(subject_id, event, sources):
    subject = sources.canonical_identity(subject_id)
    if subject is None:
        return {"state": "UNKNOWN_IDENTITY", "requiresTriage": True}

    authoritative = sources.lifecycle_state(subject_id)
    target = sources.target_state(subject_id, event.target_id)

    if authoritative is None or target is None:
        return {
            "state": "UNKNOWN_INCOMPLETE_TELEMETRY",
            "requiresTriage": True
        }

    observations = []

    if authoritative.is_leaver_effective(event.observed_at):
        if target.account_enabled:
            observations.append("ACCOUNT_ACTIVE_AFTER_LEAVER")
        if target.recent_authorization_permit:
            observations.append("EFFECTIVE_ACCESS_AFTER_LEAVER")

    if authoritative.has_mover_effective(event.observed_at):
        stale = target.effective_grants - authoritative.desired_grants
        if stale:
            observations.append("MOVER_RESIDUAL_GRANT")

    if not target.owner_is_known:
        observations.append("OWNER_UNKNOWN")

    if not sources.telemetry_is_fresh(event.target_id):
        observations.append("MONITORING_FRESHNESS_GAP")

    # These results are only signals for triage.
    # Do not delete accounts or conclude compromise here.
    return {
        "signals": observations,
        "requiresTriage": bool(observations),
        "verificationRequired": True
    }
~~~

### 30.1. Assumptions to Clarify

- `sources` must return **authoritative** data, never trusting self-declared client JSON.
- Date/time must be normalized to UTC/offset, accounting for clock skew and as-of.
- `effective_grants` is an idealized concept; in practice, multiple sources, deny policies, tokens/sessions, and ACLs must be handled.
- Humans may have multiple engagements; do not compare all permissions against a single department field.
- Lack of a record from a target does not guarantee the account/permission is gone.
- The rule engine requires dedup, idempotency, concurrency, policy versions, and escalation.
- **Do not execute production revocations automatically from this pseudocode**.

## 31. Monitoring Effective Access and Safe Verification

A finding like `ACCOUNT_ACTIVE_AFTER_LEAVER` can be confirmed by target account readback; however, **that is insufficient to prove whether a specific action is still permitted**. Conversely, an API PERMIT after access has expired provides stronger evidence of residual access within that scope.

### 31.1. Verification States

| Status | Meaning |
|---|---|
| **VERIFIED_DENIED** | Target denied the action within the tested scope |
| **VERIFIED_ALLOWED** | Target still accepts the action in scope |
| **UNKNOWN** | Inconclusive due to source/target error or lack of check permissions |
| **PARTIALLY_VERIFIED** | Some paths verified, others remain unknown |
| **NOT_APPLICABLE** | No suitable check exists, with a clear reason |

**Do not run destructive commands on production** just to verify permissions. Use authorization-check APIs, read-only permissions queries, test environments, or approved safe negative tests, with expected/observed decisions and timestamps.

### 31.2. Verifying at One Point Is Not Forever

A permission denied at 17:05 can still be **regranted by IaC/directory sync at 02:00**. Therefore, monitoring for regrants and source-of-truth drift is necessary; evidence must always include timestamp and scope.

## 32. Alert and Triage Event Example

~~~json
{
  "alertId": "ALERT-2026-2201",
  "ruleId": "MOVER_RESIDUAL_ACCESS",
  "ruleVersion": "v3",
  "detectedAt": "2026-12-08T10:10:00+07:00",
  "subjectRef": "P-2048",
  "subjectKind": "EMPLOYEE",
  "sourceLifecycleEventRef": "MOVER-ENG-288",
  "target": {
    "applicationId": "crm-production",
    "tenantId": "tenant-A",
    "action": "customer.export"
  },
  "evidence": {
    "desiredStateRef": "IAM-DESIRED-11",
    "assignedGrantRef": "CRM-DIRECT-399",
    "authorizationDecisionRef": "CRM-REQ-781",
    "observedDecision": "PERMIT",
    "sourceFreshness": "CURRENT_AT_OBSERVED_TIME"
  },
  "classification": "CONTROL_GAP_REQUIRES_TRIAGE",
  "riskTier": "HIGH",
  "ownerRef": "crm-resource-owner",
  "incidentRef": null,
  "status": "OPEN",
  "verificationStatus": "PENDING_REMEDIATION"
}
~~~

IDs, timestamps, and statuses are **simulated**. `PERMIT` in the event is evidence for that request at that time, not for every endpoint. Do not store tokens, passwords, or customer data to generate alerts.

## 33. Integrity, Provenance, and Privacy

Identity monitoring processes sensitive data about people and permissions. Required controls:

- **Data minimization:** Collect only required fields, avoiding payloads with PII/secrets.
- **Role-based access to telemetry:** IAM ops, SOC, and auditors view only their scope.
- **Encryption:** In transit and at rest, with separate key management.
- **Audit pipeline changes:** Who modified rules/collectors/retention and when.
- **Versioning/provenance:** Event source, schema, policy version, collection method.
- **Tamper resistance:** Restrict target admins from deleting audits related to themselves.
- **Integrity checking:** Hash/signature/append-only where appropriate, without claiming absolute immutability.
- **Time consistency:** UTC/offset and monitoring clock skew.
- **Controlled retention:** Based on actual obligations; avoid indefinite storage.
- **Data access history:** Who searched/exported/shared logs and evidence.
- **Fallback and recovery:** If central SIEM fails, use native audit/buffer/alternate channels and record gaps.
- **De-identification for trends:** Aggregate/pseudonymous analytics when identifying specific individuals is unnecessary.

### 33.1. Do Not Equate Hashing with Source Trustworthiness

A CSV missing 20% of entitlements still has a valid SHA-256 hash. Hashing protects **post-collection integrity**, not population completeness or mapping accuracy.

### 33.2. Do Not Use "Monitoring" to Retain Credentials

Do not log raw access/refresh tokens, usable session IDs, API keys, OTPs, private keys, or authentication secret contents. Reference/correlation IDs suffice in most cases.

## 34. Monitoring Coverage, Freshness, and Detection Quality

Valuable metrics:

| Metric | What It Measures | Pitfall |
|---|---|---|
| **Source coverage** | Which targets/IdPs/DBs/clouds have telemetry | Incomplete inventory denominator |
| **Identity correlation coverage** | Accounts mapped to canonical subject/owner | Unknown does not mean non-existent |
| **Source event freshness** | Lag between event time and observation | Delayed collectors slow detection |
| **Lifecycle-to-target latency** | From JML effectiveAt to target desired state | Connector ACK is not effective deny |
| **Verified revocation latency** | From required block time to proven DENY | Requires right scope/time |
| **Residual access count/age** | Out-of-policy permissions still remaining | Direct ACLs/tokens missed |
| **Unauthorized privileged grants** | Admin grants lacking approval | Valid exceptions must be classified |
| **Orphan identity count** | Accounts/workloads missing owner | Do not auto-delete recovery accounts |
| **Regrant-after-revoke count** | Removed permissions returning | Requires fixing IaC/source |
| **Alert precision** | Triaged alerts that are actionable | Labeling bias, missing events |
| **Time-to-triage** | From alert to preliminary decision | ACK is not remediation |
| **Time-to-verified-closure** | Alert to correct target permission state | Must separate exceptions |
| **Monitoring gap duration** | Intervals missing telemetry | No event ≠ no action |
| **Schema/error rate** | Malformed or dropped events | Can silently drop detections |
| **Privileged monitoring coverage** | Standing/eligible/active paths observed | PAM recording alone is insufficient |
| **NHI owner/credential coverage** | Service principals with owner/credential status | Naming prefixes alone are insufficient |
| **Exception aging** | Unresolved risks against deadlines | Approved exception is not fixed |

### 34.1. SLIs/SLOs Need Proper Denominators

~~~text
JML Verified Closure Rate =
  count(JML items with target readback PASS in scope)
  / count(JML items requiring verification per policy)

Identity Correlation Coverage =
  count(target accounts with canonical subject/owner mapping)
  / count(target accounts in inventory scope)

Telemetry Freshness =
  observedAt - sourceEventTime
  (must annotate clock skew and source latency)

Residual Access Age =
  time from desired revoke effectiveAt
  until target achieves verified denied
~~~

**A 100% rate only has meaning within the measured scope and timeframe**. Do not exclude ownerless accounts or apps with broken connectors from the denominator without disclosing it.


## 35. Runbook: From an Identity Alert to Verified Closure

When a rule detects **permissions still returning PERMIT after Leaver**, the response sequence should include:

1. **Receive and validate alert:** Check rule, version, source events, event IDs, timestamp, account/subject mapping.
2. **Classify severity:** Based on resource, permission level, impact, and JML requirements; not just alert name.
3. **Verify authoritative state:** HR/VMS effectiveAt, owner, engagement, and valid exceptions.
4. **Identify effective paths:** IdP, app-local roles, direct ACLs, PAM/PIM, tokens/sessions, API/DB/VPN.
5. **Check related events:** Logins, MFA resets, key issuance, privilege grants, last access.
6. **Decide containment:** Authorized personnel evaluate revoke/disable/terminate session, avoiding disruption of valid out-of-scope operations.
7. **Execute remediation:** Fix the proper source-of-truth and target grants; use audited workflows.
8. **Target readback:** Safe permission check/negative test for the specific action/resource/tenant.
9. **Compare latency:** `requiredEffectiveAt` vs `verifiedAt`; document gaps and telemetry issues.
10. **Evaluate regrants:** Check whether sync/IaC/controllers re-provision the permission.
11. **Close or retain exception:** `VERIFIED_CLOSED` only with evidence; if UNKNOWN/PERMIT, assign owner/risk/deadline.
12. **Improve controls:** Fix rules, mappings, connectors, runbooks, and training based on root cause.

**If it is a severe security incident**, the runbook must coordinate with SOC/incident lead, preserve evidence, and prioritize risk mitigation per policy; do not turn audit workflows into an excuse to delay containment.

### 35.1. Maintain the Distinction Between Action and Evidence

~~~text
Alert created
  -> Owner acknowledged
  -> Investigation completed
  -> Revoke requested
  -> Target updated
  -> Effective access verified
  -> Monitoring closed

Each milestone has its own actor/time/source/reference.
~~~

Do not record `closedAt` using the `revokeRequestedAt` timestamp.

## 36. Reconciling Identity Drift with Queries (Illustrative SQL)

Assume the analytics system has tables:

~~~text
desired_access(subject_id, target_id, entitlement_id,
               desired_state, effective_at, policy_version)
observed_access(subject_id, target_id, entitlement_id,
                observed_state, observed_at, source_ref)
identity_state(subject_id, lifecycle_state, state_effective_at)
~~~

A read-only query finding **permissions with desired state REVOKED while the target still observes ASSIGNED**:

~~~sql
-- Illustrative. Adjust schema, time validity, and grant lineage.
SELECT
    d.subject_id,
    d.target_id,
    d.entitlement_id,
    d.effective_at AS revoke_required_at,
    o.observed_at,
    o.source_ref,
    i.lifecycle_state
FROM desired_access AS d
JOIN observed_access AS o
  ON o.subject_id = d.subject_id
 AND o.target_id = d.target_id
 AND o.entitlement_id = d.entitlement_id
LEFT JOIN identity_state AS i
  ON i.subject_id = d.subject_id
WHERE d.desired_state = 'REVOKED'
  AND o.observed_state = 'ASSIGNED'
  AND o.observed_at >= d.effective_at;
~~~

**Limitations:** Results only show **assigned-state drift** per the captured data and timestamps. It does not prove an action actually returns PERMIT; it does not cleanly handle multiple grants for one permission, event history, policy denies, or stale observed snapshots. Real implementations must select **the latest state per authoritative source/as-of, grant lineage, account mappings, ABAC, and tokens/sessions**. Do not use this query to auto-revoke production.

### 36.1. Classifying Mismatches

- **Expected propagation window:** Change is converging within approved limits.
- **Unexpected overrun:** Exceeded policy deadline.
- **Source-of-truth conflict:** IAM and target each claim differing authority.
- **Mapping error:** Same subject ID mapped to the wrong account.
- **Direct grant:** Target role did not originate from the catalog.
- **Token/session persistence:** Assignment removed but effective access remains.
- **Monitoring incomplete:** Insufficient evidence to conclude.

## 37. Test Matrix for Identity Monitoring

| Test | Expected Result |
|---|---|
| Leaver effectiveAt before JWT `exp` | Detect/verify residual access per policy |
| Mover removes group but direct ACL remains | Detect old permission still remains |
| Joiner has production permissions before effectiveAt | Classify with/without onboarding exception |
| Non-human principal owner Leaver | Review ownership, secret access, do not auto-delete workload |
| Local app account without IdP mapping | Orphan/unknown subject finding |
| Admin role assigned outside workflow | Alert actor/target/approval mismatch |
| PIM eligible not yet active | Still inventoried and reviewed |
| PIM activation expired, DB session remains | Privileged session alert at target |
| SCIM 202 but app has not applied | Do not mark verified success |
| API PERMIT after role revoke | Residual access finding, safety escalation |
| IdP MFA reset during approved incident | Triage recognized exception, no auto-compromise |
| Service principal API burst during batch job | Baseline + context reduces false positives |
| Unknown actor in shared PAM account | Preserve attribution uncertainty and require enrichment |
| CI/CD staging uses production role | Detect cross-environment workload privilege |
| Leaver has two engagements, only A ended | Block A without automatically removing B |
| Directory IaC regrants revoked permission | Detect REGRANT_AFTER_REVOKE |
| Token reuse after two concurrent refreshes | Alert but triage race vs theft |
| Directory replica lag | Record freshness, do not conclude missing data |
| Collector stops for 30 minutes | MONITORING_GAP and fallback notification |
| Source event delivered twice | Dedup by ID/version, do not trigger multiple remediations |
| Source event arrives late | Use sourceEventTime and observedAt separately |
| Collector schema changes | Dead-letter/parse error alert, not silent |
| Log contains raw token | Security/privacy control failure |
| Leaver reviewer self-KEEPs admin | Invalid reviewer authority finding |
| Ownerless account holds high-risk permission | Ownership/risk escalation |
| Permission test on wrong tenant | Must not mark verified for the right scope |
| API target times out during check | UNKNOWN, not treated as DENY |
| Dashboard reports 100% while app is outside inventory | Coverage metric discloses limitations |
| Revoked role reappears | Monitoring detects and traces source |
| Break-glass during SIEM failure | Fallback/incident evidence and log gap recorded |

### 37.1. Positive and Negative Control Tests

- **Positive control:** A valid action on an in-scope resource returns PERMIT when policy allows.
- **Negative control:** Actions/resources no longer permitted return DENY per effective permissions.
- **Collector failure control:** When a source drops, the system reports UNKNOWN/GAP rather than pretending there is no activity.
- **Replay/dedup control:** Re-delivered events do not cause IAM to repeatedly run revocations and cause outages.

Do not use destructive actions like deleting real data to prove authorization; use **safe permission checks** or approved test environments.

## 38. Practice Scenarios

### 38.1. Scenario A — Leaver Employee Still Accesses API

**Context:** HR ends an engagement at 17:00, IdP disables on time, but a mobile app still holds a JWT access token until 17:45. The Resource Server only checks signature/`exp` and continues allowing data reads after 17:00.

**Issue:** Account lifecycle updated, but **effective API authorization has not met the policy cutoff**.

**Handling:** Check JML event/effectiveAt, token validation method, cached roles, and target logs. Evaluate appropriate revocation/status enforcement or token TTL/PEP; revoke grants/sessions, verify permission DENY with safe tests, and record propagation latency.

**Lesson:** **Identity monitoring must see permissions at the Resource Server, not just IdP status**.

### 38.2. Scenario B — Mover Has Permissions for Two Departments

**Context:** A user transfers Sales → Finance; IAM grants the Finance group, but the app still retains a local Sales export ACL. The IGA dashboard reports Mover complete.

**Handling:** Compare desired/assigned/effective; trace the grant source, remove the ungrounded ACL, check tokens/sessions, and negative-test the old export permission. Preserve valid Finance access at the same time.

**Lesson:** **Provisioning new permissions does not replace deprovisioning old permissions**.

### 38.3. Scenario C — Two Employee Records Point to the Same Local Account

**Context:** A rehire creates a new person ID. A broken directory link maps both canonical identities to one target account; monitoring assumes the account still belongs to the ACTIVE person.

**Handling:** Use authoritative identity resolution, alias history, engagement, target account ID, and source timestamps. Do not auto-merge by email alone; hold as `IDENTITY_MAPPING_CONFLICT` and check permissions before deciding.

**Lesson:** **Faulty correlation can mask Leavers, create false attribution, and break someone else's access**.

### 38.4. Scenario D — MFA Reset Followed by Admin Role Assignment

**Context:** Helpdesk resets MFA for an operator at 09:05; one minute later the account receives a cloud-admin role, followed by a credential metadata export. All individual events appear successful.

**Handling:** Connect the event timeline, verify proofing/approval, the executing actor, privileged policy, token issuance, and target actions. If compromised, trigger incident response and authorized containment; if valid, document basis and refine monitoring.

**Lesson:** **A sequence of events carries higher risk than individual events in isolation**.

### 38.5. Scenario E — Ownerless Workload Needed for DR

**Context:** Service principal `svc-recovery` holds high privileges, used once per quarter for disaster recovery testing. The old owner resigned; the dashboard flags it `unused` due to no recent last-login.

**Handling:** Locate the service catalog/runbook, dependencies, DR tests, new owner, and credential rotation. Scope permissions per the runbook, monitor activations, and verify the service remains validly usable. Do not auto-delete merely because it is rarely used.

**Lesson:** **NHI lifecycle monitoring relies on owner/purpose/dependency, not activity levels alone**.

### 38.6. Scenario F — SCIM Succeeds but Local Account Remains

**Context:** The connector sends `active=false` and receives 200. The app still allows logins using a local password without querying the IdP.

**Handling:** Verify the SCIM contract, app-local account status, authentication paths, and target logs. Block out-of-policy local paths, check sessions/tokens and readback, and document the control-plane vs data-plane discrepancy.

**Lesson:** **SCIM success does not prove all access paths are blocked**.

### 38.7. Scenario G — Overnight Regrant

**Context:** IGA revoked the `project-admin` group and a permission test returned DENY, but a batch sync at 02:00 re-assigned the group from an outdated configuration file.

**Handling:** Use event correlation from `REVOKE` to `ROLE_GRANTED`, identify the automation actor and IaC/source rule. Fix the provisioning source, revoke again, and monitor for recurrence.

**Lesson:** **Verified revoke only holds at the point tested; permissions can reappear if the source is not fixed**.

### 38.8. Scenario H — PIM Expires but DB Session Remains Admin

**Context:** PIM admin role expires at 20:30. The PAM connection closes at 20:40, yet a direct database session can still alter schemas at 20:45.

**Handling:** Check target sessions, revoke grants and credentials, implement session termination/recheck at the DB, audit actions, and verify denial.

**Lesson:** **Privilege activation, broker session, and target session are separate lifecycles**.

### 38.9. Scenario I — "Impossible Travel" Caused by VPN

**Context:** The same person logs in from IPs appearing to be in two countries within 5 minutes. They are connected via corporate VPN and a mobile network.

**Handling:** Check device identity, VPN egress, auth assurance, session lineage, and app resource actions. Do not conclude compromise or lock the account without context evaluation; escalate if stronger signals exist.

**Lesson:** **IP location is a risk signal, not identity truth**.

### 38.10. Scenario J — Collector Lost Yet Dashboard Stays Green

**Context:** The SIEM collector for cloud admin audit stops working after the collector's access token expires. The dashboard shows zero alerts because there are "no suspicious events."

**Handling:** Monitor heartbeats, event ingestion rates, API permission errors, dead letters, and known test events. Use alternate/native audit or protected buffers where possible, restore the pipeline, flag missing evidence, and audit actions during the gap.

**Lesson:** **Absence of telemetry is not proof of safety**.

### 38.11. Scenario K — CI/CD Privilege Escalation via Workflow

**Context:** A developer lacks cloud-admin but has permission to edit a CI/CD workflow that uses a powerful production service principal. They add a step modifying IAM policies and the pipeline executes it.

**Handling:** Correlate human change actor, commit, CI run, workload principal, cloud API event, and target policy. Check branch protection/approvals, least-privilege CI roles, and workload federation subject bindings; if out of policy, handle as an incident and revoke permissions.

**Lesson:** **Workload identities can transitively grant privileges to anyone who can modify the automation**.

### 38.12. Scenario L — Complete Review Lacking Permission Evidence

**Context:** A quarterly access review reports 100% decisions, with every reviewer clicking KEEP/REVOKE. However, 15% of app-local accounts are missing from inventory, and 10 REVOKE items lack target readback.

**Handling:** Separate `decision completion` from `population coverage` and `verified remediation`, disclose exclusions/unknowns, import app-local grants, assign remediation/readback owners, and escalate risk.

**Lesson:** **A review completion dashboard does not replace effective permission monitoring**.

## 39. Operational Dashboards and Reporting for Teams

A dashboard should serve specific decisions:

| Team | Information Needed | Decision |
|---|---|---|
| **IAM Ops** | Provisioning failures, JML latency, orphan accounts | Fix mappings/connectors |
| **SOC/Incident** | Risky auth, unusual privilege, token reuse, high-impact actions | Triage/contain per policy |
| **App/Resource owner** | Target grants, ABAC/policy drift, residual access | Remove permissions or fix PEP |
| **HR/VMS governance** | Engagement effectiveAt and source-mismatch events | Fix identity/engagement data |
| **PAM/PIM team** | Standing/eligible/active roles, session overtime | Revoke/terminate/review |
| **Service owners** | NHI owners, credentials/expiry, workload access | Transfer/rotate/decommission |
| **Audit/Risk** | Coverage, exceptions, verified closure, evidence gaps | Assess control effectiveness |

### 39.1. Do Not Expose All PII on Shared Screens

Summary screens can show **counts, latency distributions, and service/risk tiers**, with controlled drill-down to specific subjects. People without need-to-know do not need to view colleagues' full login histories or secret path lists.

### 39.2. Report Coverage Transparently

If monitoring 80/100 applications, do not report "100% user lifecycle monitored" based on those 80 applications. State **scope coverage**, out-of-scope applications, unobserved privileges, and onboarding plans.

## 40. Resilience of Identity Monitoring

Identity monitoring can fail precisely when:

- IdP/SSO suffers a widespread outage.
- Target APIs or directories stop responding.
- The SIEM pipeline is congested.
- A network segment loses connectivity.
- Log agent/certificates expire.
- Cloud audit delivery is delayed.
- The secret store experiences an incident.
- Emergency access must run outside standard management paths.

A resilient architecture must:

1. Maintain an **inventory of telemetry sources** and critical dependencies.
2. Monitor the health of collectors, queues, auth credentials, and target APIs.
3. Maintain **protected local buffers/native audits** where possible.
4. Have **alternative paging/out-of-band channels** when primary alerting fails.
5. Preserve **time/correlation metadata** for safe replay after recovery.
6. Deduplicate events on resend; never trigger remediations twice automatically.
7. Establish operational authority when IAM/SIEM itself is unavailable.
8. Flag **monitoring gaps** in audit reports.
9. Review privileged actions that occurred during the gap.
10. Drill outages and verify fallback plans are genuinely independent of the failed component.

**Do not use `monitoringDown → ALLOW_ALL` as a default mechanism.** Emergency paths require policy, scope, time bounds, actor attribution, and post-use review.

## 41. Common Mistakes in Identity Monitoring

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Watching only successful/failed logins | Misses grants, tokens, local accounts | Observe full identity/authorization lifecycle |
| Using email as canonical ID | Renames/reuse corrupt mappings | Stable subject/account IDs + history |
| Trusting `SCIM success` as full revoke | App-local sessions/ACLs remain | Target readback/RS checks |
| Checking groups only, ignoring direct ACLs | Permissions persist via other sources | Grant lineage + target inventory |
| Checking PIM active only, ignoring eligible | Activation capability still exists | Review eligible/standing/JIT |
| Keeping raw tokens in logs | Credential leakage | References, redaction, access control |
| Ignoring collector silence | Undetected blind spots | Health SLIs, heartbeats, gap alerts |
| Auto-blocking every anomaly | False positives, potential outages | Risk triage + authorized action |
| Concluding hacker from a new IP | VPN/NAT/mobile distort location | Correlate device, JML, actions |
| Trusting `review=100%` as safe | Target effective access is unknown | Separate decisions/remediation/verification |
| Removing NHI on owner Leaver | Can break production workloads | Transfer owner, assess credentials |
| Keeping orphan NHI indefinitely | Privileged shadow access | Owner/risk review and decommission |
| Revoking the same permission every night | Source automatically regrants | Fix IaC/directory mapping |
| Using one timestamp for every step | Hides delay/consistency | Source/observed/applied/verified times |
| Ignoring multiple engagements | Revokes valid permissions erroneously | Scope by engagement/resource |
| Not measuring time-to-verify | ACK is mistaken for remediation | Target-deny evidence |
| Comparing snapshots with different `asOf` | False mismatches | Track source freshness |
| Hashing files and assuming complete population | Integrity ≠ completeness | Census/source reconciliation |
| Rules without owners | Alerts drift unaddressed | Routing, escalation, on-call |
| Marking UNKNOWN as DENY | Hides residual access | Explicit pending verification |

## 42. Self-Check Questions

**Question 1.** How does identity monitoring differ from access review?

**Hint:** Monitoring continuously detects states/events/risks; review makes business decisions on permissions; both must connect to remediation and verification.

**Question 2.** Why does a disabled account at the IdP not guarantee the API has rejected all access tokens?

**Hint:** Self-contained JWTs, app-local sessions, and token caches have separate lifecycles; the Resource Server must enforce per policy.

**Question 3.** How does a human actor differ from a workload subject?

**Hint:** A human can trigger a CI/CD job; the cloud API sees the service principal, requiring job/actor/change correlation.

**Question 4.** A Mover received a new role, but the old direct ACL was not removed; what must monitoring report?

**Hint:** Privilege accumulation and effective access drift; check target actions and grant sources.

**Question 5.** Why does Leaver need `effectiveAt` rather than just knowing when the event was received?

**Hint:** The policy milestone determines when permissions had to end, enabling latency/violation measurement.

**Question 6.** Can account compromise be concluded solely from IP location?

**Hint:** No; IP is a signal, requiring device/assurance/session, VPN, and target action context.

**Question 7.** Should a service principal whose owner is Leaver be automatically deleted?

**Hint:** Not automatically; transfer ownership, check dependencies, remove human permissions, and rotate credentials based on risk.

**Question 8.** Does a PIM eligible but inactive role need inventory/review?

**Hint:** Yes, because the capability to activate the privilege still exists.

**Question 9.** Why can monitoring not rely solely on SCIM PATCH responses?

**Hint:** It does not cover app-local ACLs, tokens, sessions, asynchronous application, and effective enforcement.

**Question 10.** If a source sends no events for 30 minutes, what is the safe conclusion?

**Hint:** Telemetry gap/unknown, not absence of activity.

**Question 11.** Does one API permission-check returning DENY prove all targets have revoked access?

**Hint:** It only proves the tested scope/action/resource/context/time.

**Question 12.** Why is `grantSourceRef` needed?

**Hint:** To locate the role/group/direct ACL/policy actually granting permission and fix regranting sources.

**Question 13.** How does Alert ACK differ from VERIFIED_CLOSED?

**Hint:** ACK only means someone received it; verified closure requires policy/target state evidence.

**Question 14.** Why combine event streaming and reconciliation?

**Hint:** Streaming is fast but can lose events; reconciliation catches out-of-workflow drift but has latency.

**Question 15.** A failed credential collector leaves the dashboard without alerts; does this prove no dangerous logins occurred?

**Hint:** No; this is a monitoring health failure.

**Question 16.** Can a recovery workload with no recent logins be a redundant account?

**Hint:** Possibly, but purpose, owner, DR dependencies, and security scope must be checked before deciding.

**Question 17.** Does token/credential rotation automatically revoke admin roles at the target?

**Hint:** No; authentication, token lifetime, and authorization grants are distinct layers.

**Question 18.** Why measure `verifiedRevocationLatency` instead of just the time a group removal command was sent?

**Hint:** Users can retain access via caches/tokens/direct ACLs after the connector ACK.

## 43. Identity Monitoring Implementation Checklist

- [ ] **Scope:** Listed HR/VMS, IdP/SSO, directory, SCIM, IAM/IGA, PAM/PIM, apps, cloud, DB, and workloads?
- [ ] **Canonical identity:** Person/workload IDs and account mappings have authoritative sources?
- [ ] **Actor attribution:** Accurately records human/job actors and target accounts?
- [ ] **Lifecycle:** Joiner/Mover/Leaver events include effectiveAt and engagement scope?
- [ ] **Joiner:** Detects business access before start date if no exception exists?
- [ ] **Mover:** Compares before/after desired entitlements, checks old permissions and direct ACLs?
- [ ] **Leaver:** Does not wait for access reviews/timeouts if policy requires prompt revocation?
- [ ] **Contractor/guest:** Sponsor, trust issuer, multiple engagements, and tenant mappings?
- [ ] **NHI:** Service principals, OAuth clients, CI/CD, K8s have owner/purpose/credential references?
- [ ] **Credential:** Key/secret/certificate issuance, rotation, exposure have telemetry?
- [ ] **Authentication:** Logins, MFA enrollment/reset, SSO/federation, recovery monitored?
- [ ] **Privilege:** Standing/JIT/eligible rights, PAM sessions, direct admin paths?
- [ ] **Authorization:** Roles/groups/direct ACLs, ABAC policies, and action/resource decisions?
- [ ] **Session/token:** IdP logout, app sessions, JWTs, refresh grants, PAT/API keys distinguished?
- [ ] **Population/coverage:** Target inventory and out-of-IGA subjects covered?
- [ ] **Correlation:** Event/source/canonical IDs, grant provenance, job/run/request IDs?
- [ ] **Time:** Uses UTC/offset, sourceEventTime, observedAt, appliedAt, verifiedAt?
- [ ] **Freshness:** Measures ingest lag, source last seen, and snapshot freshness?
- [ ] **Rule quality:** Rules have version, owner, tests, scope, risk, and false-positive analysis?
- [ ] **Alert lifecycle:** Has triage/routing, escalation, authorized remediation, and evidence?
- [ ] **Monitoring health:** Collector silence, schema errors, API permissions, dead-letter, and replay?
- [ ] **Residual access:** Scoped target permission-checks, not just connector success?
- [ ] **Readback:** Denied/Allowed/Unknown/PartiallyVerified distinguished?
- [ ] **Regrant:** Detects directory sync/IaC/controllers regranting access?
- [ ] **SoD:** Checks self-approval/privileged roles and reviewer authority?
- [ ] **Governance:** Overdue reviews, expired exceptions, ownerless accounts handled?
- [ ] **Privacy:** No logging of raw tokens/OTPs/passwords, access control on telemetry?
- [ ] **Integrity:** Has provenance, versioning, tamper protection per threat model?
- [ ] **Outage/fallback:** Has native log fallback and alerting when IAM/SIEM fails?
- [ ] **Metrics:** Measures coverage, JML-to-target latency, verified revocation, false positives?
- [ ] **Tests:** Has scenarios for Leaver JWT, Mover ACL, PAM session, collector outage, regrant?
- [ ] **Exceptions:** Every out-of-policy UNKNOWN/PERMIT has owner, risk, deadline, and mitigation?
- [ ] **Audit:** Can reconstruct decisions/alerts/remediation and target evidence?
- [ ] **Outcome:** Can monitoring answer **who/what has effective access to where, when, why, and whether it was blocked per policy**?

## 44. Conclusion

**Identity monitoring** is a critical control for maintaining alignment among **identities, accounts, permissions, sessions/credentials, and actual system state**. It does not merely collect login logs; it tracks **HR/VMS engagements, IdP/SSO/MFA, directories, SCIM, RBAC/ABAC/PBAC, PAM/PIM, service principals/workloads, API authorization, owners, reviews, and evidence**.

A solid design combines **event-driven signals** with **periodic reconciliation**, identifies actors/subjects/targets reliably, detects **drift and residual access**, protects telemetry availability/integrity, and enforces **accountable alert triage**. The absence of events, a role deleted in IGA, or a closed ticket does not prove a control was effective.

In **Joiner–Mover–Leaver**, new hires must receive permissions at the right time, role changers must lose old permissions, and leavers must be blocked by the policy cutoff. For **non-human identities**, workload ownership, credentials, and lifecycles must be tracked separately from their creators. **Residual access is only considered resolved when actions at the target are no longer permitted within the required scope with trustworthy evidence**, or unverified portions are recorded as exceptions with owners/risks/remediation paths.

**A trustworthy identity monitoring system does not merely detect that "something is anomalous," but connects every signal to an identity source, permission basis, accountable owner, remediation action, and proof that the final access state conforms to policy.**
