# Identity Detection in IAM: Detecting Risks Around Identities and Access Permissions

> **Chapter:** Identity monitoring  
> **Lesson:** Identity detection  
> **Module:** SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE  
> **Context:** **Joiner–Mover–Leaver (JML)** identity lifecycle management from verification, account creation, and permission provisioning to review and revocation when roles change. The lesson connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

## 1. What Is Identity Detection?

A Leaver employee's account is marked disabled in the IdP, yet an API key still works in a SaaS application. An ownerless service principal receives a production admin role. Or an employee holding low privileges is suddenly added to a privileged group without a valid access request.

These examples may produce zero **failed logins**. Watching only the IdP sign-in screen lets security teams miss them entirely. Systems must detect **risky changes, permissions, and behaviors attached to identities** across multiple systems.

**Identity detection** within **Identity monitoring** is the process of **collecting signals, cross-referencing identity and permission context, detecting states/behaviors inconsistent with expected controls, and producing evidence for verification and response**.

The concept here primarily concerns **identity threat detection and control detection**, not **identity proofing** (verifying who a person is during registration). It relates to **Identity Threat Detection and Response (ITDR)** without equating by default to any single ITDR product.

### 1.1. What Questions Does Identity Detection Answer?

- Which principal generated the event: human, guest, service account, workload, or API client?
- Does that principal have a valid **basis for existence, owner, lifecycle status, and entitlements**?
- Is the event a login, grant, role elevation, group update, credential issuance, token use, or resource access?
- What is **anomalous** or **violates active controls**?
- Which authority produced the evidence, and is it trustworthy?
- Does the risk impact resources, tenants, privileged actions, or data?
- Does it warrant triage, step-up, revocation, containment, reconciliation, or an audit finding?
- Post-response, has the target **truly blocked the permission path**, or merely acknowledged a command?

### 1.2. Distinguishing "Detection" from "Confirming Intrusion"

Detecting a residual role may establish a **control deficiency**, yet does not prove an attacker exploited the role. Conversely, an unfamiliar login may simply be a VPN. Systems must express conclusions clearly:

| Conclusion Level | Example | Next Step |
|---|---|---|
| **Observation** | A `group.add` event lacks a request link | Verify correlation/context |
| **Anomaly** | A principal logs in from an unfamiliar device | Enrich, triage per risk |
| **Policy violation** | Leaver user permitted to log in after cutoff | Contain and verify targets |
| **Suspected compromise** | MFA fatigue + new session + privileged actions | Priority investigation, consider policy-driven block |
| **Confirmed compromise** | Evidence of account takeover and unauthorized actions | Scoped incident response |
| **Control finding** | SCIM workflow misses direct grants | CAPA, owner, retest |

**Identity detection generates signals and evidence; labeling compromise requires separate assessment, typically confirmed by SOC/incident teams.**

### 1.3. Learning Objectives

After this lesson, the reader will be able to:

1. Define detection targets and scopes for human and non-human identities.
2. Build telemetry sources across HRIS/IdP/SSO/SCIM/PAM/cloud/APIs sufficient to connect identity–credential–session–grant–resource.
3. Distinguish policy-based rules, anomalies, graph analytics, sequence detection, and posture findings.
4. Detect deviations in Joiner–Mover–Leaver, privileged access, credentials/trusts, and residual access.
5. Design data standards, correlation, versioning, exclusions, and evidence confidence.
6. Write detection logic that is testable, explainable, and version-governed.
7. Handle false positives, telemetry gaps, containment, and target verification.
8. Measure coverage, detection effectiveness, and response quality without equating alert counts to safety.

## 2. Boundaries with Related IAM Activities

Identity detection sits across multiple IAM functions. Those systems supply **expected state** and **observed state** for comparison.

| Activity | Primary Duty | What Identity Detection Adds |
|---|---|---|
| **Identity proofing** | Verify identity at enrollment | Monitor anomalous enrollments, identity duplication |
| **Authentication** | Authenticate principals | Detect login/MFA/session risks |
| **Authorization** | Decide permitted actions/resources | Detect privilege escalation, stale policies, cross-tenant access |
| **Provisioning** | Create accounts and grant rights | Detect wrong, premature, or unapproved provisioning |
| **Deprovisioning** | Revoke accounts/grants/sessions | Detect permissions still usable after cutoff |
| **Identity governance / IGA** | Owners, approvals, access requests/reviews | Detect orphans, SoD conflicts, invalid reviewers |
| **Identity Security Posture** | Assess configuration, inventory, permission paths | Detect exposure/standing privileges even without active attacks |
| **Identity logging** | Store actions, states, and evidence | Correlate logs into conclusions/risk signals |
| **SIEM / UEBA** | Multi-source and behavioral analysis | Add identity graphs, JML, effective entitlements |
| **ITDR** | Detect and assist responding to identity threats | Use identity detections as triage/response inputs |
| **Incident response** | Contain, eradicate, and recover incidents | Verify indicators and execute controlled actions |

### 2.1. Detection Does Not Replace Authorization

A detector spotting an out-of-policy API call and raising an alert **does not ensure the API blocked the call**. Resource servers/policy enforcement points must still enforce authorization. Monitoring is an observation and detection layer, never an excuse for fail-open behavior.

### 2.2. Detection Does Not Replace Recertification

Access reviews confirm business need periodically via owners; detection catches new grants or residual access between cycles. Spotting a "long-unused" permission does not automatically prove it is unneeded; evaluate owners, dependencies, and policies.

### 2.3. Posture vs Active-Threat Detection

An unreviewed service principal holding a standing admin role is a **posture risk** even with zero suspicious token issuances. Conversely, a token used from a runtime outside the trust boundary is an **active threat signal**. Both may carry high severity, yet their evidence and responses differ.

## 3. Objects to Map in Detection

An identity links to many technical objects. Storing only an email or a single IdP User ID is insufficient.

| Object | Example | Relevance to Detection |
|---|---|---|
| **Business identity** | employee-1042, partner-64 | JML status, owner, sponsor |
| **Target account** | SaaS user, database login | Is the account still active? |
| **Principal / subject** | Cloud service principal, federated subject | Who actually authenticated? |
| **Credential** | Password verifier, API key, certificate, passkey reference | Created, leaked, rotated, or misused? |
| **Session** | IdP session, RP session, PAM privileged session | Still valid post-revoke? |
| **OAuth token/grant** | Access/refresh tokens, client grants, consents | Issuer/audience/scope/lifetime/trust |
| **Role/entitlement** | finance.approve, cloud.roles.admin | Granted and still needed? |
| **Group/attribute** | IdP group, department, tenant, classification | RBAC/ABAC mapping and freshness |
| **Resource** | Finance report, production database | Which actions are dangerous? |
| **Owner/sponsor** | Technical team, project manager, partner sponsor | Who approves/revokes? |
| **Workload** | CI job, Kubernetes ServiceAccount, integration connector | Which runtime may use the credential? |
| **Approval/exception** | Access request, JIT activation, time-bound exception | Is the behavior substantiated? |

### 3.1. Distinguish Identity from Account

A departing employee is a **business identity**. That person may hold five target accounts and two RP sessions; disabling the IdP account does not prove all access paths are blocked.

### 3.2. Non-Human Principals Do Not Always Have HRIS Records

A service principal may have owners in a service catalog, deployment inventory, and vendor contracts. Detection must identify appropriate lifecycle sources rather than flagging missing HRIS employeeIds as errors on workloads.

### 3.3. Permissions Can Have Multiple Grant Paths

An account may receive `report.read` via group A, direct ACL B, or an organization-inherited role. Detection must inspect **effective access**. Removing A successfully while B stays valid is not a failure if the goal was revoking A only; it is a failure if policy requires eliminating all read paths to that resource.

### 3.4. Three Timestamps to Separate

- **Business effectiveAt:** when Joiner/Mover/Leaver takes effect.
- **Observation time:** when telemetry/target reports the state.
- **Enforcement time:** when the target actually starts blocking/granting, sometimes measurable only as an interval.

Never assign API response or SIEM ingestion times as permission enforcement times without evidence.

## 4. Identity Graph: Modeling Identity–Permission–Resource Links

An **identity graph** describes nodes and relationships among principals, accounts, roles, credentials, sessions, resources, and approvals.

~~~mermaid
flowchart LR
    HR[HRIS Identity] -->|mapsTo| IDP[IdP Account]
    IDP -->|federatesAs| SAAS[SaaS Account]
    IDP -->|memberOf| GR[Finance Group]
    GR -->|mapsTo| ROLE[Report Export Role]
    ROLE -->|permits| REP[Sensitive Report]
    SAAS -->|directGrant| ROLE
    SAAS -->|hasSession| SESS[RP Session]
    HR -->|status| JML[JML State]
    OWNER[Business Owner] -->|approves| ROLE
    NHI[Workload Principal] -->|usesTrust| STS[Token Issuer]
    STS -->|issues| TOKEN[Access Token]
    TOKEN -->|accesses| REP
~~~

This graph is a conceptual model. Edges like `mapsTo`, `memberOf`, `hasGrant`, and `issues` must be **reconciled from trusted sources**, never guessed from matching names.

### 4.1. Identity Resolution

An external account with subject **sub** under issuer A is not automatically the same as another account sharing an email under issuer B. Use namespaces like:

~~~text
humanIdentityKey = HRIS_SOURCE + immutableEmployeeId
federatedKey     = issuer + subject
targetAccountKey = targetSystem + tenant + stableTargetAccountId
workloadKey      = trustIssuer + subject + audience + environment
~~~

Depending on the provider, keys may also need organization, cloud account, workload namespace, or token-binding profiles. Email/display names serve only as secondary lookup attributes.

### 4.2. Graph-Based Detections

Examples:

- Leaver user has a `hasActiveSession` edge to a critical application.
- Service principal lacks a `hasOwner` edge yet holds a `hasAdminRole` edge.
- One actor holds `canApprove` and `canGrant` for the same request violating SoD.
- External guest holds a `canAccess` edge to out-of-tenant resources.
- Role gains an indirect path via group nesting missed by deprovisioning plans.
- Workload identity is trusted by two environments violating policy.

### 4.3. Graphs Are Point-in-Time Snapshots, Not Eternal Truth

Relationships change when employees Move, groups update, consents expire, or role policies change. Graphs need timestamps, sourceVersions, and **as-of queries** to avoid misexplaining last month's sign-in using today's permissions.

### 4.4. Over-Linking Risks

Merging two principals on matching usernames can trigger false alerts or leak data across tenants. Identity resolution needs confidence scores and mapping evidence; when unsure, emit UNKNOWN and request reconciliation rather than auto-merging.

## 5. Normalizing Telemetry: Beyond Login Logs

An Identity detection program requires events from the **identity control plane**, **authentication plane**, and **data plane**.

| Source | Typical Events | Information Provided |
|---|---|---|
| **HRIS/contract** | Joiner, Mover, Leaver, sponsor changes | Desired identity lifecycle |
| **IdP/directory** | User status, group changes, credential resets | Authentication identity and account state |
| **SSO/OIDC/SAML** | Auth requests/results, token issuance, RP logins | Trust and session boundaries |
| **MFA** | Enrollments, resets, challenge/deny/approve | Assurance and recovery risk |
| **SCIM** | User PATCH, group memberships, errors, readbacks | Provision/deprovision state |
| **IGA/access requests** | Requests, approvals, expirations, recertification | Business authorization context |
| **PAM/PIM** | Admin activations, privileged sessions | Elevated access states |
| **Cloud IAM** | Role bindings, trust updates, principal creation | Privilege/control-plane changes |
| **Application/API** | Resource PERMIT/DENY, local role changes | Data-plane effective access |
| **Token issuer / vault** | Token/key/cert creation, rotation, revocation | Credential/trust lifecycles |
| **CI/CD/runtime** | Job identity, deployments, namespaces, regions | Expected workload behavior |
| **Inventory/CMDB** | System criticality, owners, target capabilities | Risk context, accountability |
| **SIEM/case system** | Alert dispositions, incidents, findings | Feedback, audit history |

### 5.1. Which Fields Should a Normalized Event Carry?

~~~text
eventId, eventType, schemaVersion
eventTime, ingestedAt, observedAt
producerId, sourceSystem, sourceTrustLevel
tenantId, principalType, principalId, issuer
targetSystemId, targetAccountId, resourceId
operation, outcome, normalizedErrorCode
authMethod, tokenGrantType, sessionRef
roleId, entitlementId, grantSource, policyVersion
lifecycleStatus, lifecycleVersion, effectiveAt
requestId, correlationId, causationId
approvalRef, actorRef, riskTier, evidenceRef
~~~

Not every event carries every field; apply schemas per event type and mark missing fields accurately as **UNKNOWN or NOT_APPLICABLE**. Never turn a missing MFA record into `MFA_BYPASSED` without sufficient evidence.

### 5.2. Data Provenance and Trust

Event producers must be authenticated. Clients can spoof IPs/usernames; servers must use trusted proxy chains and verified account mappings. Detection rules must never allow a self-declared HTTP header for principalId or department to dictate role entitlements.

### 5.3. Sensitive Data and Secret Redaction

Never put passwords, OTPs, API secrets, raw access/refresh tokens, private keys, raw session cookies, or full PII into event streams. When correlating tokens/sessions, store server-generated opaque references with restricted access.

### 5.4. Event Time vs Ingestion Time

An IAM event emitted at 09:00 may arrive in SIEM at 09:03. Correlation should use verified eventTimes, handling clock skew and message delays. Never drop alerts because events arrive late, nor treat ingestion timestamps as business effectiveAt.

### 5.5. Coverage and Telemetry Gaps

A target emitting no local role events is a **blind spot**, not proof of "zero direct grants." Build health checks, inventory reconciliation, ingest lag monitoring, dead-letter handling, and evidence limitations.

## 6. End-to-End Identity Detection Architecture

~~~mermaid
flowchart TD
    SOURCES[HRIS / IdP / SCIM / PAM / Cloud / SaaS / Vault] --> INGEST[Trusted Event Ingestion]
    INGEST --> NORMAL[Validate / Normalize / Deduplicate]
    NORMAL --> HIST[Audit Event Store]
    NORMAL --> JOIN[Identity Resolution + Time Context]
    CATALOG[Identity Graph / Owner / Grants / JML] --> JOIN
    POLICY[Approved Policies + Exceptions] --> DETECT[Rules / Correlation / Anomaly Models]
    JOIN --> DETECT
    DETECT --> RISK[Signal Confidence + Business Impact]
    RISK --> CASE[Case / SIEM / ITDR / Alert]
    CASE --> TRIAGE[Analyst or Approved Automation]
    TRIAGE --> ACT[Contain / Revoke / Step-up / Fix Control]
    ACT --> VERIFY[Target Readback / Resource Deny]
    VERIFY --> AUDIT[Evidence + Outcome + Feedback]
    HIST --> AUDIT
    AUDIT --> TUNE[Detection QA / Tuning / Regression]
    TUNE --> DETECT
~~~

### 6.1. Collection and Normalization

Retain raw source references alongside normalized versions, validate schemas, authenticate producers, and deduplicate by `eventId` or appropriate source identifiers. Never mistake retry attempts for independent events that inflate counts.

### 6.2. Enrichment by Effective State

When evaluating a login at time T, if the employee changed teams on day T+1, do not use T+1's department to judge permissions at T. Identity graphs, JML statuses, and role assignments must support **temporal/as-of joins**.

### 6.3. Detection and Risk Prioritization

Policy-based rules identify violations even when behavior was never observed before. Anomaly models uncover undefined novel patterns, requiring explainability, versioning, and confidence. Risk assessment weighs asset scope, entitlements, and exploitability.

### 6.4. Triage and Response

Detection raising an alert does not mean access is blocked. SOC/ITDR or approved automation must verify, choose responses, and store evidence. For elevated privileges, containment may take precedence before root-cause analysis finishes.

### 6.5. Target Verification

A SCIM PATCH or IdP disable ACK does not prove RP sessions, API keys, or direct grants are blocked. Target readback, token/session state, or resource-deny evidence is needed across in-scope access paths.

## 7. Identity Detection Use Case Catalog

Organize use cases by **risk and control** rather than vendor log schemas alone.

| Use Case | Detection Signal | What Must Be Verified |
|---|---|---|
| **Unauthorized Joiner access** | Account holds rights before effectiveAt | Preboarding policy, enabled vs created account |
| **Stale Mover grant** | Old role active post-role change | Effective grants, approved overlaps |
| **Leaver residual access** | Successful auth/API PERMIT post-cutoff | SourceVersion, target sessions/tokens |
| **Orphan human account** | Target account unmapped to active identity | Service/shared account exception? |
| **Orphan service principal** | Holds roles/credentials without owner | Service inventory, dependencies |
| **Privileged grant without approval** | Admin role added lacking access request | Emergency/JIT approvals |
| **SoD conflict** | User holds conflicting approve and execute rights | Policy version, scope |
| **MFA factor changed** | Unusual enrollment/recovery/reset | Verified owner, approval |
| **Dormant account activated** | Long-unused principal authenticates | Rehire, migration, compromise |
| **Password spray / MFA fatigue** | Auth failure bursts, prompt floods | Client/proxy errors, user context |
| **New OAuth consent** | App granted sensitive scopes | Authorized app/client and user intent |
| **Token trust anomaly** | Odd issuer/subject/audience or runtime | STS/trust bindings |
| **Over-privileged workload** | NHI holds standing admin exceeding purpose | Deployment need, permitted resources |
| **Credential after retirement** | Old key/token continues in use | Rotation window, target observed |
| **Cross-tenant permission** | Resource PERMIT in out-of-policy tenant | Trust/role isolation |
| **Review remediation gap** | REVOKE decision yet target grant active | Readback and ticket status |
| **Identity log gap** | HRIS event lacks IAM workflow | Source-to-sink reconciliation |
| **Suspicious delegation** | New role assumption/impersonation | Authorized actor, SoD, audit |
| **Secondary grant creation** | User creates API keys/links/roles pre-Leaver | Lifecycle scope, token/grant inventory |
| **Mass privilege/group change** | Many admins/users altered at once | Approved campaign, connector compromise |

### 7.1. Prioritize Use Cases by Criticality

An organization may prioritize critical Leaver access, privileged grants, and service credentials ahead of minor anomalies. Do not enable dozens of rules merely to generate alerts without owners, evidence sources, and responses.

### 7.2. Detections Must State Expected vs Observed

Each use case should define:

~~~text
Expected:
  Per policy/JML/approval, what must hold true?

Observed:
  What state evidence comes from targets/logs?

Gap:
  Which condition violates policy or poses risk?

Confidence:
  Are source/timestamp/mapping trustworthy?

Action:
  Who verifies, what containment is safe, when is closure met?
~~~

### 7.3. Scope Is Decisive

If a Mover leaves Finance yet legitimately keeps `baseline.view`, detectors should not flag every Finance read as a violation. Know actions, resources, direct vs inherited grants, and exceptions.

## 8. Detection Types and Trade-Offs

### 8.1. Policy-Based / Deterministic Detection

Clear rules such as **"Leaver with status=TERMINATED yet target account verified ACTIVE past approved cutoff."** Easy to explain and audit; quality depends on authoritative data, cutoffs, capabilities, and role mappings.

### 8.2. Threshold and Sequence Detection

For instance, an account seeing multiple failed MFA prompts in a window followed by a privileged login and credential reset. Define windows, event ordering, correlation keys, and deduplication. Bursts alone do not prove compromise.

### 8.3. Statistical / Behavioral Anomalies

Compares principals against history/peer groups across devices, times, apps, and actions. Prone to false positives during Joiner cold starts, approved travel, on-call, and workload deployments. Models need drift detection and feedback.

### 8.4. Graph/Path Analytics

Finds new paths to production-admin, orphan accounts holding grants to sensitive data, or SoD paths. Accuracy depends on inventory and resolving nested groups, direct ACLs, and cross-system grants.

### 8.5. Reconciliation-Based Detection

Computes desired state from HRIS/IGA and observed state from targets, comparing per identity/account/grant. Effective at catching missed deprovisioning, silent drift, or sync failures. Never use connector command success in place of readback.

### 8.6. Rule Signatures vs Unseen Attacks

Rules capture known patterns well; anomalies surface undescribed deviations. Yet both can miss actors using valid credentials, hijacked sessions, or low-profile activity. Combine multiple sources and defense-in-depth.

### 8.7. Hard Policy Checks Must Never Be Erased by Scores

If a Leaver user achieves successful privileged access after cutoff, points for "familiar device" must not downgrade the event to safe when policy forbids it. Verified policy violations require priority handling independent of anomaly scores.

## 9. Detecting Joiner–Mover–Leaver Drift

**JML** supplies stronger expected states than "something looks odd." Detections should pull events and cutoffs from approved business sources, cross-checking target account/grant states and actual access behavior.

### 9.1. Joiner: Early Account Does Not Mean Early Access Rights

An employee may have an account created before start date to finish paperwork or enroll devices. What requires monitoring is **production or data access effective prior to policy cutoff**.

~~~text
HRIS startAt:            2026-12-01T02:00:00Z
Identity accountCreated: 2026-11-27T09:00:00Z
IdP accountEnabled:      2026-12-01T02:00:00Z
SaaS roleGranted:        2026-11-29T10:00:00Z
SaaS resourceAccess:     PERMIT at 2026-11-29T10:05:00Z

If policy permits SaaS usage only from startAt:
    Anomaly to investigate = permissions and access before cutoff
    Not merely early accountCreated
~~~

Verify timezones, grant paths, identity mappings, and preboarding exceptions. If policy allows restricted onboarding access pre-start, detectors must distinguish permitted resources from production resources.

### 9.2. Mover: Adding New Permissions Without Removing Old Ones

A workflow may provision new Operations rights while forgetting Finance rights. Detections compare:

- **Before:** old permissions/groups/roles and resource scopes.
- **Desired after Mover:** rights to keep, add, and revoke.
- **Observed after Mover:** effective grants at IdP and targets.
- **Cutoff:** when old permissions lose justification.
- **Overlaps:** is there approved temporary retention?

A simplistic rule "all Finance access post-Mover is dangerous" creates false positives on valid baseline viewers. Detect **specific unremoved grants** or **resource actions violating effective policy**.

### 9.3. Leaver: Distinguish Login Attempts from Actual Access

| Post-EffectiveAt Signal | What Can Be Concluded | Cannot Yet Conclude |
|---|---|---|
| IdP denied login | IdP blocked that specific request | All RP sessions ended |
| IdP successful login | Violation indicator if identity/cutoff accurate | Login actor is definitely an attacker |
| SaaS account active | Account has not reached expected state | Data exfiltration occurred |
| SCIM revoke HTTP 204 | Connector received positive response | Direct grants/tokens all gone |
| RP session still active | Session path requires review | Every endpoint returns PERMIT |
| API PERMIT with old token | Access remains at that endpoint | Entire application remains open |
| Role absent via readback | Specific grant is absent | All other grants are absent |

### 9.4. Residual Access Detection Must Track Desired vs Observed State

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IAM as JML Orchestrator
    participant IDP as IdP
    participant SaaS as Target SaaS
    participant DET as Identity Detection
    HR->>IAM: Leaver effectiveAt + sourceVersion
    IAM->>IDP: Disable principal
    IAM->>SaaS: Revoke account/grants
    IDP-->>DET: Authentication/disable evidence
    SaaS-->>DET: Target account and role readback
    IAM-->>DET: Desired state and operation results
    DET->>DET: Compare per access path, cutoff and version
    DET-->>IAM: PARTIAL / residual grant alert if rights remain
~~~

**Never turn sending a command into proof of effective revocation.** Declaring verified requires target readback or enforcement evidence per access path and policy.

### 9.5. Out-of-Order Mover After Leaver

A Mover event version 108 may arrive late after Leaver version 109. If an old sync job re-adds a group, detection must flag **grant recreated after revoke** and trigger reconciliation. Enforce `sourceVersion/lifecycleVersion` plus `effectiveAt`; never trust message bus order.

### 9.6. Guest, Contractor, and Partner Lifecycles

Contractors/guests often carry sponsor/contract `effectiveAt` rather than HRIS employee termination. Detections must map authorities, sponsors, entitlement expiries, guest invites, and local sessions. **Lack of an HRIS employeeId does not automatically make a guest identity invalid.**

### 9.7. Cross-System Closure

A Leaver workflow spanning 12 targets with 11 verified and 1 retaining production-admin must be treated as PARTIAL. Detections should alert on the critical target, owner, overdue duration, and containment rather than masking risk behind "91.7% complete."

## 10. Authorization Detection: RBAC, ABAC, SoD, and Privilege Drift

Authentication answers "who authenticated"; authorization answers "what can the principal do on which resource." Many identity risks live in the second half.

### 10.1. Role and Entitlement Signals

- Admin roles added without valid `approvalRef`.
- Standing privileges persisting outside JIT/PAM activation windows.
- Role definitions unexpectedly gaining sensitive permissions.
- Group nesting causing multiple principals to inherit new rights.
- Direct ACLs surviving despite IdP group removal.
- ABAC policies relying on stale departments/tenants/classifications.
- Principals holding two conflicting roles under SoD.
- Guests permitted resources outside tenant/sponsor scopes.
- Roles or share links created immediately before Leaver.

### 10.2. Graph/Path Analysis Is Required for Inherited Rights

~~~text
employee-1042
    memberOf: finance-analysts
    memberOf: emergency-admins (temporary)
finance-analysts -> report.view
emergency-admins -> finance.production.delete

If emergency-admins expires:
  Remove group membership; verify delete permission is gone
  Do not assume only one grant source provides delete
~~~

Rules must inspect effective entitlement graphs and policies, not merely `group.add` events.

### 10.3. Distinguishing Valid Role Changes from Erroneous Privilege Escalation

A JIT admin activation inside an approved window can be normal yet still requires auditing. Never treat every privileged grant as compromise. Verify:

1. Request/approval authority and exact resource.
2. Could the requester self-approve?
3. Do roles/grants have time bounds and scopes?
4. Does the subject have valid active/JML status?
5. Did the operation originate from a trusted execution context?
6. Did the grant actually expire at the target after TTL?

### 10.4. SoD Has Scope and Semantics

Someone both creating payments and self-approving them may violate Segregation of Duties. Yet do not conclude violations from two role names alone if policy permits dual-hatting in test environments or under exceptional approvals. Inspect resources, environments, transactions, and effective policy versions.

### 10.5. ABAC and Attribute Sources

A `department=Finance` claim may come from a stale IdP post-Mover. If an RP caches old roles and permits exports, detection should raise an **authorization freshness gap**. Never trust browser-supplied departments; rely on trusted sources and effective timestamps.

### 10.6. Detecting Rights Granted via Alternate Paths

When role A is revoked yet equivalent access remains via group B, evaluate against expected state:

- If the goal was only removing **grant A**, A's revocation may be VERIFIED.
- If the goal was removing **all export rights**, B is a residual path.
- If B is a baseline viewer without export rights, do not over-revoke B just to quiet alerts.

## 11. Authentication, SSO, and Session-Centered Detection

Identity detection leverages login anomalies yet must extend beyond logins.

### 11.1. Typically Useful Authentication Signals

- Password sprays or credential stuffing across multiple principals.
- New devices/browsers paired with MFA denial bursts.
- Logins to admin apps deviating from baselines.
- Legacy protocols used to bypass expected controls.
- MFA factors enrolled/reset right before privileged actions.
- Guest sign-ins from unauthorized issuers/tenants.
- Dormant account logins after prolonged inactivity.
- Successful logins after account disable/Leaver cutoff.

Never treat an unfamiliar IP as compromise proof; VPNs, SASE egress, and mobile carriers distort geolocation.

### 11.2. IdP Sessions and RP Sessions Are Two Layers

A user logs into the IdP and an ERP app creates a local session. Disabling the user at the IdP does not automatically terminate local ERP sessions; SSO logout depends on front/back-channel capabilities and RP implementation.

Detection must distinguish **authentication events**, **RP session creation/use**, **token issuance**, and **resource authorization**.

### 11.3. OAuth and OIDC Have Multiple Token Types

| Artifact | Function | Detection Concern |
|---|---|---|
| **ID token** | Proves authentication to OIDC client | Issuer/sub/audience/nonce profile |
| **Access token** | Accesses resources per audience/scope/policy | Post-revoke use, wrong resource |
| **Refresh token** | Mints new access tokens per grant | Reuse/issuance after disabled if policy requires |
| **Client credential** | Authenticates client/workload to AS | Secret misuse, wrong runtime trust |
| **RP cookie/session** | Maintains app-local session | Long-lived stale sessions/roles |
| **OAuth consent/grant** | Authorizes client within scopes | New sensitive grants, approvals, retention |

A backend token refresh is not necessarily a **new interactive login**. Never run human impossible-travel detectors across all OAuth token issuances.

### 11.4. Step-Up MFA Does Not Automatically Grant Authorization

MFA raises identity assurance; it does not grant `finance.approve` or `cloud-admin`. Post-step-up, resource servers still verify roles/ABAC/resource policies. Detections can flag missing step-up on sensitive actions where policy demands it, requiring correlation between actions and exact auth sessions.

### 11.5. Session Fixation and Token Replay

A custom RP callback retaining an anonymous session ID post-login risks session fixation; catching this generally requires session lifecycle tests or instrumentation rather than IP logs alone. Token replay reusing stolen bearer tokens is a separate signal group; avoid collapsing every token anomaly into a login anomaly.

### 11.6. Account Recovery and MFA Resets

Attackers often target recovery paths instead of primary passwords. Detectors should watch factor removals/replacements, recovery approvals, credential issuances, new devices, session reauthentications, and privileged actions tied to the same principal/time window.

### 11.7. Guard Against Inferring Safety from Empty Logs

Seeing no successful logins after Leaver does not prove the user lost all access. Old access tokens or local API keys can still trigger API PERMITs without generating sign-in events.

## 12. Non-Human Identity Detection: Workloads, Services, Integrations

**Non-human identities (NHI)** include service principals, API clients, managed identities, workloads, robots, and integration accounts. They generally lack human-like behavior.

### 12.1. Appropriate NHI Baselines

| Attribute | Expected Example | What to Cross-Check |
|---|---|---|
| Runtime | `order-sync` worker in production | Cloud account, namespace, deployment |
| Trust issuer | Approved OIDC issuer | Issuer/certificate chain |
| Subject | Allowed repo/branch/service account | Federation trust conditions |
| Audience | Specific API target | Resource/token profile |
| Actions | `orders.read`, `invoices.create` | RBAC/ABAC least privilege |
| Schedule | Scheduled batch | Approved emergency reruns |
| Credential | Managed identity or vault key | Rotation/last-used/owner |
| Tenant | Single contracted tenant | Cross-tenant access |
| Lifecycle | ACTIVE until service retirement | Issuance/access post-endAt |

### 12.2. High-Priority NHI Use Cases

- Service principal with empty owner yet holding admin roles.
- Stale secrets or old key versions still used post-rotation.
- Client credentials grants originating from invalid runtimes.
- Workload federation accepting broader subjects/branches than policy permits.
- Production service sharing secrets with dev/staging.
- API scopes expanding without business approval.
- Token issuance after service retirement.
- Integration connectors using SCIM admin credentials against odd targets.
- Service identities minting secondary keys/principals before revocation.

### 12.3. Cloud Locations Are Not Human Physical Locations

Workloads shifting across cloud regions during deployment migrations emit tokens from new IPs. Never apply human "impossible travel" detectors to NHI. Use identity/trust/runtime/expected resources and approved deployment events.

### 12.4. Workload Federation Requires Inspecting Trust Claims

When CI jobs switch branches or repos, trust policies govern token issuance. Detections verify trusted issuers, subjects, audiences, environments, repo ownership, and cloud role bindings. Never trust unsigned/unverified claims.

### 12.5. Owner Leaver Differs from Service Leaver

An engineer owning a backup service departing does not mean valid jobs must be shut down. Steps:
- Revoke human permissions to vaults, CI, cloud roles, and admin portals.
- Assign new owner and reviewer.
- Check whether secrets were exported/downloaded.
- Rotate/revoke credentials if risk warrants.
- Do not delete service accounts while business dependencies remain active.
- When the **service formally retires**, revoke trusts/roles/credentials and verify.

### 12.6. SCIM Connectors Are High-Privilege NHIs

SCIM connectors can create/disable Users and add/remove Groups. Connector anomalies should correlate token issuances, source HRIS requests, target operations, approvals, and affected principals, alerting on mass changes lacking valid source events.

## 13. Detections for Recertification, Owners, and Policy Expiries

Some deviations need no attack events to surface.

### 13.1. Access Reviews Missing Inventory Coverage

A campaign can achieve 100% reviewer decisions while missing 30% of local roles and service accounts. **Coverage** detectors must compare review snapshots against versioned/tenant/source inventories, not merely count decisions.

### 13.2. Unexecuted REVOKE Decisions

When a reviewer selects REVOKE, that is a **desired change**. If the target keeps the grant, that is a **remediation gap**. Detections require operation IDs, target readbacks, pending/partial states, and SLOs. Never treat clicking REVOKE as proof of effective revocation.

### 13.3. Orphan Ownership

Departed owners, expired partner sponsors, or groups lacking valid reviewers leave rights unsupervised. Detectors should flag missing ownership and route to authoritative stewards; never assign owners randomly.

### 13.4. Time-Bound Entitlements and Exceptions

JIT/temporary grants staying ACTIVE past `expiresAt` are risky use cases. Approved exceptions require scopes, approvers, compensating controls, owners, expiries, and review dates. Exceptions do not turn residual access into "revoked."

### 13.5. SoD in Approvals

An actor requesting, approving, and executing their own grant can violate separation policies. Inspect actual roles/actions/resources/actors and valid exceptions rather than relying on matching displayNames.

## 14. Risk Scoring and Prioritization in Identity Detection

Detecting multiple signals does not mean all share equal urgency. Some scenarios warrant **hard policy violations**, while others need correlation and probabilistic confidence.

### 14.1. Three Separate Dimensions

1. **Signal/anomaly strength:** degree of deviation from expected baselines.
2. **Evidence confidence:** trustworthiness of sources, mappings, and completeness.
3. **Business impact:** effective rights, resource sensitivity, tenant scope, and blast radius.

For example, a new geo IP yields high anomaly scores yet low confidence; an unapproved production-admin grant carries high confidence and massive impact even when logged in from a familiar device.

### 14.2. Illustrative Rule-Based Scoring Model

~~~text
New device + unusual app              +15
MFA denial burst                      +20
Sensitive privileged resource         +25
Credible new OAuth consent anomaly    +20
Trusted known managed runtime         -10

Score = clamp(0, 100, weighted features)

Independent hard policy violation:
  Verified Leaver principal PERMITted after cutoff
  or admin role grant violating explicit deny/approval policy
~~~

Weights are **illustrative only**. Production requires calibrating against data, historical cases, and risk policies. Never let a "trusted IP" feature cancel out hard policy violations.

### 14.3. Non-Independent Signals

MFA push bursts and multiple failed auths may share one root cause; unfamiliar country and impossible travel both derive from one IP geo. Summing dependent features without checks inflates scores. Apply correlation/dedup and confidence.

### 14.4. Priority Mapping

| Hypothetical Risk Level | Illustrative Condition | Handling Direction |
|---|---|---|
| **Informational** | Single telemetry data gap | Create data-quality task |
| **Low** | Joiner new app login with approval | Audit, monitor |
| **Medium** | New device plus one other auth signal | Step-up or analyst review |
| **High** | Privileged role grant lacking authorization evidence | Prioritize investigation/containment per policy |
| **Critical** | Verified compromise or high-impact usable access violating controls | Urgent incident response per runbook |

This is not a universal severity scheme; security teams must define criteria and escalation paths per function.

### 14.5. Low Confidence Never Defaults to Safe

If target role inventory is incomplete, do not infer no admins exist. Emit DATA_GAP or UNKNOWN; critical environments may require fail-safe access policies independent of monitoring.

## 15. Sequence Detection: Catching Event Chains That Create Risky Access

A sequence of identity events can pose higher risk than isolated events.

### 15.1. Sequence Potentially Reflecting Account Takeover

~~~text
T1: multiple failed sign-ins or MFA denials
T2: successful login with new context
T3: MFA method / recovery settings changed
T4: new OAuth app consent or API key created
T5: privileged resource access / export
~~~

This is an **investigative scenario**, not certainty that one attacker executed every step. Verify auth request/session/actor correlation, source provenance, approvals, and user confirmation.

### 15.2. Sequence Potentially Reflecting Privilege Persistence

~~~text
T1: principal receives JIT admin in change window
T2: creates new service principal / long-lived credential
T3: JIT grant expires
T4: secondary service principal still holds standing privileged role
~~~

Detection must inspect **secondary grants** spawned from elevated sessions. Revoking a user's JIT role does not automatically delete created principals/keys.

### 15.3. Sequence Potentially Reflecting Sync Drift

~~~text
T1: HRIS Leaver version 109
T2: IAM revokes finance group
T3: SaaS readback shows group absent
T4: stale retry Mover version 108 re-adds group
T5: SaaS resource request PERMITs
~~~

Detectors check version ordering and **re-grant after revoke**, not just one-time state checks.

### 15.4. Correlation Cannot Rely on Email Alone

Event chains must link by `issuer+principalId+tenant` wherever possible alongside trusted session/client refs. One IP can cover many people behind NAT; one username can exist across two tenants.

### 15.5. Event Lateness and Temporal Windows

App audit events can ingest later than IdP events. Use `eventTime`/`sourceVersion`, padded windows, and case updates as evidence arrives. Never mistake arrival order for causality.

## 16. Threat Modeling: Identity Attack Paths and Detection Gaps

In threat modeling, a risk path typically runs **entry point → identity/credential → granted path → resource action → impact**.

### 16.1. Permission-Based Attack Path Example (Not UI-Based)

~~~text
Credential exposed
    -> Client authenticates to token issuer
    -> Service principal holds broad roles
    -> Access token with matching audience issued
    -> Resource server PERMITs sensitive action
    -> Data may be exported/modified
~~~

Detection points cover out-of-runtime credential use, untrusted token issuance, privilege scope, data-plane anomalies, and resource action audits.

### 16.2. Common Blind Spots

| Blind Spot | Cause | Remedy |
|---|---|---|
| IdP login logs only | Misses RP sessions/local API keys | Collect target authz/token logs |
| SCIM logs only | Misses direct SaaS ACLs | Target inventory + readback |
| Humans only | Misses service principals | NHI registry/trust telemetry |
| Role names only | Misses nested grants and ABAC | Effective entitlement graphs |
| Failed logins only | Misses stolen valid credentials | Successful auth + resource events |
| Current state only | Loses historical drift | Temporal snapshots/versioning |
| Command result only | Mistakes ACK for enforcement | Target verification |
| IP geo only | Many false positives | Device/runtime context and confidence |
| Missing approved exceptions | Misflags JIT/migrations | Time-bound approved exception registry |
| Dropped SIEM events | Falsely sees zero anomalies | Heartbeat/source-to-sink reconciliation |

### 16.3. Never Infer "No Alerts" Means Safe

Zero alerts can mean no attack occurred, signals were too weak, data was missing, rules were disabled, or pipelines broke. Document coverage, detection assumptions, and residual risk.

### 16.4. Detective Controls Differ from Preventive Controls

Blocking Leaver access via server-side authorization is **preventive**. Alerting after access was PERMITted is **detective**. Organizations need both, never relying on SOC detections indefinitely to compensate for missing revocations.

## 17. Designing Event Schemas and Detection Cases

A credible detection must trace clearly from **source events**, **IAM context**, and **rules**, through to **conclusions and actions**. Separate events, detection signals, and cases.

### 17.1. Normalized Identity Event — Illustrative JSON

~~~json
{
  "eventId": "id-event-2841",
  "schemaVersion": "1.0",
  "eventType": "ROLE_GRANT",
  "eventTime": "2026-11-23T09:00:04Z",
  "ingestedAt": "2026-11-23T09:00:06Z",
  "producer": {
    "system": "cloud-iam",
    "tenantId": "tenant-a",
    "trustLevel": "VERIFIED"
  },
  "actor": {
    "principalId": "svc-iam-connector-prod",
    "principalType": "SERVICE"
  },
  "subject": {
    "principalId": "employee-1042",
    "principalType": "HUMAN",
    "identitySource": "hris",
    "lifecycleVersion": 108,
    "lifecycleStatus": "ACTIVE"
  },
  "target": {
    "systemId": "cloud-prod",
    "tenantId": "tenant-a",
    "resourceId": "project-finance-prod",
    "entitlementId": "cloud-role-admin"
  },
  "operation": {
    "action": "GRANT_ROLE",
    "outcome": "SUCCESS",
    "approvalRef": null,
    "policyVersion": "privilege-policy-v4"
  },
  "correlation": {
    "requestId": "iam-operation-229",
    "workflowId": "jml-change-1042-11",
    "causationId": "source-event-108"
  }
}
~~~

All IDs are simulated. **`approvalRef=null` in an event does not prove absence of approval**: check the authoritative request registry for matching tenant, role, and timestamp. If the registry times out, status must be UNKNOWN, not unapproved.

### 17.2. Evidenced Detection Alert

~~~json
{
  "detectionId": "identity-det-2841",
  "type": "PRIVILEGED_GRANT_WITHOUT_VALID_APPROVAL",
  "detectorVersion": "2.3.0",
  "policyVersion": "privilege-policy-v4",
  "subjectRef": "employee-1042",
  "actorRef": "svc-iam-connector-prod",
  "tenantId": "tenant-a",
  "targetRef": "cloud-prod/project-finance-prod",
  "risk": {
    "severity": "HIGH",
    "signalConfidence": "HIGH",
    "businessImpact": "HIGH",
    "status": "PENDING_VALIDATION"
  },
  "evidenceRefs": [
    "id-event-2841",
    "approval-lookup-2841",
    "role-readback-2841"
  ],
  "observations": {
    "rolePresent": true,
    "approvalState": "NOT_FOUND_IN_AUTHORITATIVE_REGISTRY"
  },
  "response": {
    "recommended": "PRIVILEGE_REVIEW_AND_CONTAINMENT",
    "owner": "cloud-iam-oncall"
  },
  "createdAt": "2026-11-23T09:00:15Z"
}
~~~

This example is a custom sample event, not a standard SIEM/ITDR format. Pending status still requires analysts to check evidence, approval sources, and exceptions.

### 17.3. Cases Require Evidence and Limitations

An investigation case should include: detector version, event IDs, provenance, identity/tenant mappings, effective roles, JML sourceVersion, approval/exception checks, target observed state, response, owner, evidenceRef, outcome, and coverage limitations. Never store raw bearer tokens, passwords, OTPs, private keys, or full HRIS records.

### 17.4. EventId Is Not CaseId

One event can raise multiple signals, and multiple events can group into one case; each response carries its own operationId/attemptId. Separate identifiers to avoid double counting and preserve retry audit trails.

## 18. Detection-as-Code: Illustrative YAML Rule

Rules require **owner, version, required sources, scope, test cases, response, and rollback**. The configuration below is an instructional dummy schema.

~~~yaml
identityDetection:
  ruleId: IAM-LEAVER-RESIDUAL-ACCESS
  version: "1.0"
  ownerTeam: identity-security
  purpose: "Detect access paths remaining open after Leaver cutoff"
  scope:
    principalTypes: [HUMAN, CONTRACTOR, GUEST]
    targetRiskTiers: [CRITICAL, HIGH]
  requiredSources:
    - authoritative-lifecycle
    - target-account-inventory
    - resource-authorization-events
  joinKeys:
    - tenantId
    - immutablePrincipalId
    - targetSystemId
  timeSemantics:
    compareAgainst: effectiveAt
    requireSourceVersion: true
    allowLateEvents: true
  conditions:
    all:
      - authoritativeStatus: LEAVER
      - targetEventAfterEffectiveAt: true
      - targetAccessOutcome: PERMIT
      - policyProhibitsAccess: true
  dataQuality:
    missingIdentityMapping: NEEDS_ENRICHMENT
    missingTargetEvidence: UNKNOWN
    neverTreatTimeoutAsAbsent: true
  response:
    severity: HIGH
    action: CREATE_CASE_AND_REVIEW_CONTAINMENT
    verification: TARGET_ACCESS_PATH_READBACK
  exceptions:
    mustBeApproved: true
    mustHaveExpiry: true
    mustHaveOwner: true
  audit:
    includeRuleVersion: true
    redactSecrets: true
~~~

### 18.1. Why Does the Rule Not Check IdP Login Only?

An API PERMIT via an RP session/old access token can occur without a new interactive sign-in. The rule watches **resource authorization post-cutoff**, joining identity/source state and policy.

### 18.2. Time-Bound Exceptions

Valid exceptions require approvals, resource/action scopes, owners, and expiries. Never allow a blanket exception like "ignore employee-1042 forever" to suppress all future detections.

### 18.3. Report-Only vs Enforce Deployments

For new rules carrying false-positive risks, run report-only on data fixtures and authorized datasets before enabling auto-containment. Require tests, monitoring, approved policies, kill switches, and escalation paths; never use uncalibrated thresholds to block production globally.

### 18.4. Minimum Regression Cases

Test: Leaver+API PERMIT, Leaver+DENY, Joiner pre-start permitted/denied per scope, Mover with valid old grant, approved exceptions, missing mappings, target readback timeouts, and late stale-version events.

## 19. Pseudocode: Processing an Identity Detection Event

### 19.1. Pipeline Logic

~~~text
function evaluateIdentityEvent(raw):
    e = trustedIngestion.validateNormalize(raw)

    if e INVALID:
        quarantineWithReason(raw.reference)
        return DATA_QUALITY_CASE

    if durableDedup.wasSeen(e.producer, e.eventId):
        return DUPLICATE_HANDLED

    subject = identityResolver.resolve(
        e.identitySource, e.issuer,
        e.tenantId, e.immutablePrincipalId
    )

    if subject UNRESOLVED:
        emitMappingGap(e)
        return NEEDS_ENRICHMENT

    graph = temporalIdentityGraph.loadAsOf(
        subject, e.eventTime, e.sourceVersion
    )
    policy = approvedPolicyRegistry.effectiveAt(e.eventTime)
    exceptions = exceptionRegistry.validFor(
        subject, e.targetResource, e.action, e.eventTime
    )

    signals = evaluateRulesAndSequences(
        e, graph, policy, exceptions
    )
    confidence = evidenceConfidence(e, graph)
    impact = effectiveAccessImpact(e, graph)

    decision = riskPolicy.evaluate(signals, confidence, impact)

    audit.appendDecision(
        eventRef=e.reference,
        detectorVersion=policy.version,
        signals=signals,
        outcome=decision,
        redactSecrets=true
    )

    if decision needsReview:
        createOrUpdateCase(subject, e, decision)

    if decision requiresApprovedContainment:
        executeAndVerifyAtTarget(e, decision)

    return decision
~~~

Pseudocode does not guarantee exactly-once execution, transactional atomicity with SaaS, or policy correctness. Production needs durable events, retry/idempotency, concurrency guards, outboxes, and observability.

### 19.2. UNKNOWN Is Not LOW

Target readback timeouts or unresolved identity mappings prove only **insufficient data**, not that grants are gone or accounts are safe. Detection needs data-quality alerts and asset-risk escalation.

### 19.3. Guarding Against Out-of-Order Events

Never let Mover v108 arriving after Leaver v109 resurrect roles. Use `sourceVersion`, `effectiveAt`, current desired state, and rehire/identity-incarnation rules.

### 19.4. Response Outcomes Require Readback

Detector sends revoke and target ACKs do not mean permissions are gone. Record operation requests, responses, observed role/token/session states, and resource authorization results within tested scope.

## 20. Java: Simple Model Separating SIGNAL and POLICY_VIOLATION

This Java snippet simulates **how decisions are represented**, not a complete authentication/token/authorization system.

~~~java
import java.time.Instant;
import java.util.Objects;

enum AccountState { ACTIVE, LEAVER, UNKNOWN }
enum AccessOutcome { PERMIT, DENY, UNKNOWN }
enum FindingKind {
    VERIFIED_POLICY_VIOLATION, SIGNAL, INSUFFICIENT_DATA, NONE
}

record IdentityObservation(
        String principalId,
        String tenantId,
        Instant eventTime,
        Instant lifecycleEffectiveAt,
        AccountState accountState,
        AccessOutcome accessOutcome,
        boolean sensitiveResource,
        boolean unusualDevice
) {}

record DetectionResult(
        FindingKind kind,
        int illustrativeScore,
        String reason
) {}

final class IdentityDetectionPolicy {

    static DetectionResult evaluate(IdentityObservation o) {
        Objects.requireNonNull(o, "observation");
        Objects.requireNonNull(o.principalId(), "principalId");
        Objects.requireNonNull(o.tenantId(), "tenantId");
        Objects.requireNonNull(o.eventTime(), "eventTime");

        if (o.accountState() == AccountState.UNKNOWN
                || o.accessOutcome() == AccessOutcome.UNKNOWN) {
            return new DetectionResult(
                    FindingKind.INSUFFICIENT_DATA, 0, "Context incomplete");
        }

        boolean leaverAfterCutoff =
                o.accountState() == AccountState.LEAVER
                && o.lifecycleEffectiveAt() != null
                && !o.eventTime().isBefore(o.lifecycleEffectiveAt());

        if (leaverAfterCutoff
                && o.accessOutcome() == AccessOutcome.PERMIT) {
            // Requires independently verified identity mapping and policy scope.
            return new DetectionResult(
                    FindingKind.VERIFIED_POLICY_VIOLATION,
                    100, "Permitted access after Leaver cutoff");
        }

        int score = 0; // Illustrative, not calibrated.
        if (o.unusualDevice()) score += 15;
        if (o.sensitiveResource()) score += 25;

        if (score > 0) {
            return new DetectionResult(
                    FindingKind.SIGNAL, score, "Review supporting evidence");
        }
        return new DetectionResult(FindingKind.NONE, 0, "No sample signal");
    }
}
~~~

### 20.1. Conditions Outside the Code

Input flags must come from trustworthy event/identity contexts; policies must verify access post-cutoff is truly disallowed, handle approved exceptions, identity lifecycle versions, and target mappings. `LEAVER` status does not automatically ban every request if specific policy exceptions exist.

### 20.2. Why Can UNKNOWN Never Be Treated as Safe?

If cloud-admin rights cannot be queried, one cannot conclude no role exists. The code returns `INSUFFICIENT_DATA` to force evidence checks. Production systems can assign confidence and track `DATA_GAP` separately from risk scores.

### 20.3. What Should Unit Tests Cover?

ACTIVE+PERMIT, LEAVER+DENY, LEAVER+PERMIT post-cutoff, LEAVER pre-cutoff, UNKNOWN identity, UNKNOWN outcome, missing effectiveAt, sensitive resources, and cross-tenant mappings. Containment tests belong in separate sandboxed/mocked target modules rather than disabling real production users without approval.

## 21. PostgreSQL: Querying Identity Detection Candidates

These SQL queries use **hypothetical read models**; organizations must adapt to actual event schemas, temporal joins, target capabilities, authorization, and retention. Query outputs are **candidates**, not incidents by themselves.

### 21.1. Privileged Grant Lacking approvalRef in Logs

~~~sql
SELECT
    g.tenant_id,
    g.subject_principal_id,
    g.target_system_id,
    g.entitlement_id,
    g.event_time,
    g.correlation_id
FROM normalized_identity_events AS g
WHERE g.event_type = 'ROLE_GRANT'
  AND g.outcome = 'SUCCESS'
  AND g.is_privileged = TRUE
  AND g.event_time >= :windowStart
  AND g.event_time < :windowEnd
  AND g.tenant_id = :authorizedTenantId
  AND g.approval_ref IS NULL;
~~~

A missing `approvalRef` in logs does not prove approval is absent; verify the authoritative approval registry and check for correlation/ingestion errors.

### 21.2. API PERMIT After Leaver Cutoff

Assuming `lifecycle_intervals` stores history with non-null `valid_from`/`valid_until` and accurately resolved principals/tenants:

~~~sql
SELECT
    a.tenant_id,
    a.principal_id,
    a.target_system_id,
    a.resource_id,
    a.action,
    a.event_time,
    l.effective_at,
    a.correlation_id
FROM normalized_access_events AS a
JOIN lifecycle_intervals AS l
  ON a.principal_id = l.principal_id
 AND a.tenant_id = l.tenant_id
 AND a.event_time >= l.valid_from
 AND a.event_time < l.valid_until
WHERE l.lifecycle_state = 'LEAVER'
  AND a.event_time >= l.effective_at
  AND a.outcome = 'PERMIT'
  AND a.event_time >= :windowStart
  AND a.event_time < :windowEnd
  AND a.tenant_id = :authorizedTenantId;
~~~

If intervals are open-ended, handle NULLs. Queries must also handle rehires/new identity incarnations, approved exceptions, resource policies, and mapping confidence before concluding violations.

### 21.3. Ownerless Service Principal Retaining Grants

~~~sql
SELECT
    p.tenant_id,
    p.principal_id,
    p.environment,
    p.last_review_at,
    COUNT(g.entitlement_id) AS active_grants
FROM service_principals AS p
JOIN active_entitlement_grants AS g
  ON g.principal_id = p.principal_id
 AND g.tenant_id = p.tenant_id
WHERE p.owner_team_id IS NULL
  AND p.status = 'ACTIVE'
  AND p.tenant_id = :authorizedTenantId
GROUP BY
    p.tenant_id, p.principal_id,
    p.environment, p.last_review_at
HAVING COUNT(g.entitlement_id) > 0;
~~~

Check the service catalog/change records before labeling orphan: it could be an owner-field sync bug.

### 21.4. Detecting Regrants After Revocation

~~~sql
SELECT
    g.tenant_id, g.principal_id, g.entitlement_id,
    g.event_time AS grant_time, prior.latest_revoke_time
FROM normalized_role_events AS g
JOIN LATERAL (
    SELECT MAX(r.event_time) AS latest_revoke_time
    FROM normalized_role_events AS r
    WHERE r.tenant_id = g.tenant_id
      AND r.principal_id = g.principal_id
      AND r.entitlement_id = g.entitlement_id
      AND r.event_type = 'ROLE_REVOKE'
      AND r.outcome = 'SUCCESS'
      AND r.event_time < g.event_time
) AS prior ON prior.latest_revoke_time IS NOT NULL
WHERE g.event_type = 'ROLE_GRANT'
  AND g.outcome = 'SUCCESS'
  AND g.tenant_id = :authorizedTenantId
  AND g.event_time >= :windowStart
  AND g.event_time < :windowEnd;
~~~

Not every regrant is unauthorized: a valid new access request may exist. Check `sourceVersion`, current JML desired state, grant scope, approvals, and target readback.

### 21.5. Review REVOKE Yet Target Remains ACTIVE

~~~sql
SELECT
    r.review_item_id,
    r.principal_id,
    r.target_system_id,
    r.entitlement_id,
    r.decided_at,
    g.observed_at,
    g.grant_status
FROM access_review_decisions AS r
JOIN observed_entitlement_states AS g
  ON g.tenant_id = r.tenant_id
 AND g.principal_id = r.principal_id
 AND g.target_system_id = r.target_system_id
 AND g.entitlement_id = r.entitlement_id
WHERE r.decision = 'REVOKE'
  AND g.grant_status = 'ACTIVE'
  AND g.observed_at >= r.decided_at
  AND r.tenant_id = :authorizedTenantId;
~~~

Factor in remediation SLAs, exceptions, and target freshness. Clicking a decision at 09:00 does not imply immediate revocation if policy sets a different cutoff.

### 21.6. Query Data Must Be Protected

Tenant filters must originate from backend-authorized scopes rather than arbitrary client-supplied query parameters. Protect exports and logs to prevent leaking principals/entitlements. Use `COUNT(DISTINCT operationId)` separately from `COUNT(attemptId)` when counting retries.

## 22. Triage Playbook: From Alert to Verification

### 22.1. Step 1 — Inspect Event and Source

- Rule/detector version, event type, and exact condition?
- Producer authenticated, timestamps/correlations trustworthy?
- Is outcome SUCCESS, DENY, PENDING, ACK, or UNKNOWN?
- Duplicates, retries, message delays, or missing telemetry?
- Which principals are actor and subject, and which tenant/issuer?

### 22.2. Step 2 — Inspect Identity Context

- Human, guest, contractor, integration, or workload?
- Current/as-of JML status, effectiveAt, and lifecycleVersion?
- Valid, active owner/sponsor?
- Recent Mover/rehire/migration/secret rotation?
- Which entitlement, and effective on which resource?

### 22.3. Step 3 — Cross-Check Approvals and Policy

- Which policy version was active at event time?
- Do access requests, PAM JIT, or exceptions/consents carry authority?
- Did permission arrive via direct grant, group, ABAC, or ACL?
- Does a second path keep access open post-revoke?
- Was the resource action truly PERMITted?

### 22.4. Step 4 — Inspect Sequences and Resources

- Any login anomalies, MFA resets, consents, API key issuances, or role escalations?
- Any resource exports, privileged actions, or secondary grants?
- Where were tokens/sessions issued and used?
- Do events share trusted session/auth request IDs, or merely a coincidental IP?
- Does similar behavior occur across multiple principals or applications?

### 22.5. Step 5 — Classify Outcomes

| Disposition | Meaning | Action |
|---|---|---|
| **BENIGN_EXPECTED** | Grounded, evidenced behavior | Record triage outcome, scoped tuning |
| **AUTHORIZED_EXCEPTION** | Active valid exception | Monitor expiry/risk |
| **CONTROL_DEFICIENCY** | Proven control gap | CAPA and audit finding if appropriate |
| **SUSPICIOUS_UNCONFIRMED** | Strong signal, insufficient proof to conclude | Risk-based step-up/containment |
| **CONFIRMED_COMPROMISE** | Evidence of takeover | Incident response |
| **DATA_INSUFFICIENT** | Insufficient mapping/evidence | Enrichment and source health task |
| **DETECTOR_DEFECT** | Faulty rule/schema causing bad alerts | Fix rule, regression tests |

### 22.6. Never Demand Passwords/OTPs in Triage

Verify users via trusted organizational channels; never ask them to read passwords, OTPs, backup codes, or approve MFA pushes simply to prove account ownership.

### 22.7. Never Delete Evidence When Closing Alerts

Record caseId, detectionId, reviewer, actor, timestamps, reason, evidenceRefs, owner, response, and verification. BENIGN does not mean raw source events should be deleted from approved retention.

## 23. Access-Path-Accurate Containment and Response

Detections must lead to risk-reducing controls, not merely tickets.

### 23.1. Potentially Appropriate Actions

1. Require reauthentication/step-up.
2. Block new logins at the IdP if justified.
3. Invalidate IdP/RP/PAM sessions per capabilities.
4. Rotate/revoke compromised passwords, client secrets, certificates, API keys, or refresh tokens.
5. Remove out-of-policy direct grants, groups/roles, or JIT activations.
6. Disable service principals/STS trusts for retired or compromised workloads.
7. Deny resource APIs via policy enforcement points.
8. Investigate delegated grants, OAuth consents, and secondary credentials.
9. Open incidents or audit findings with root causes/owners.
10. Execute target readback, verify effective access, and update statuses.

### 23.2. Separate Commands from Outcomes

~~~text
DETECTION_RAISED
RESPONSE_APPROVED
REVOKE_COMMAND_SENT
TARGET_ACKNOWLEDGED
TARGET_READBACK_OBSERVED
ACCESS_PATH_VERIFIED_REVOKED
CASE_CLOSED
~~~

Timeouts or 5xx on readback mean UNKNOWN/PARTIAL. HTTP 204 does not prove tokens/sessions/grants across all targets were blocked.

### 23.3. Token Revocation Limitations

Self-contained bearer tokens can remain accepted until expiry if resource servers lack online status/denylist checks. Determine actual provider behavior, residual windows, and compensating controls rather than assuming IdP disable cuts off all access instantly.

### 23.4. Auto-Containment Must Be Operationally Safe

False positives hitting SCIM connectors, emergency admins, or CI runners can cause outages. Automation needs narrow scopes, owners, approvals, circuit breakers, kill switches, audits, and valid restoration paths. For proven severe compromises, rapid containment still follows runbooks.

### 23.5. JML-Accurate Recovery

When reopening accounts, check current desired entitlements and statuses. Never restore all old roles, especially expired grants or unneeded rights.

### 23.6. Verification Closes the Loop

Ensure target state and resource access outcomes satisfy requirements within scope, exceptions are governed, and owners and evidence are clear. Never close as "Done" just because a request finished while access paths remain open.

## 24. Governance, Audit Integrity, and Privacy of Identity Detection

Identity telemetry reveals HR rights, apps, sensitive assets, and high-level changes. Monitoring itself must be protected from abuse.

### 24.1. Component Separation of Privileges

| Component | Should Do | Should Not Do |
|---|---|---|
| Collector | Read right audit sources | Hold default IAM super-admin |
| Detection engine | Read context, open cases | Freely modify all permissions |
| Response executor | Revoke per scoped approval | Hold unrestricted permissions |
| SOC analyst | View in-scope cases | Bulk-export secrets/PII |
| Rule owner | Update rules via change control | Delete audit history |
| Auditor | View evidence/decision trails | Hold production credentials |

### 24.2. Tamper-Evident, Never Claiming Tamper-Proof

Append-only event histories, immutable storage, hashes/signatures, or external replication help detect tampering. Yet if one actor controls both data and signing keys, risk remains; enforce trust separation, access logs, and key custody.

### 24.3. Data Minimization

Never place passwords, OTPs, raw access/refresh tokens, private keys, session cookies, or unnecessary HRIS details into SIEM/case notes. Use immutable surrogate IDs and separately access-controlled `evidenceRef`s.

### 24.4. Tenant Isolation

An actor in tenant A must never read tenant B's cases and rights merely by knowing a case ID. Enforce at APIs, queries, evidence stores, and exports; frontend filters are strictly UI aids.

### 24.5. Retention and Purpose Limitation

Retention follows laws/policies, data classifications, incident evidence, and privacy; there is no universal number. Never use late-night sign-ins, new devices, or work locations to judge productivity or sensitive personal traits outside security objectives.

### 24.6. Rule Changes Are Monitored Events

Rules, allowlists, suppressions, scoring thresholds, and response actions require versions/owners/reviews/tests/rollbacks. Disabling a critical detector or adding suppressions outside change windows is itself an identity security signal.

## 25. Case Study 1: Leaver Disabled at IdP Yet SaaS Still PERMITs

### 25.1. Simulated Context

An enterprise uses HRIS, IdP, Finance SaaS, and an IAM orchestrator with a SCIM connector. Employee U departs at 17:00 Vietnam time; policy mandates cutting all Finance SaaS access by cutoff, not just blocking new sign-ins.

**Business source:** HRIS confirmed Leaver with immutable subjectId, effectiveAt, and sourceVersion.  
**Desired:** IdP disabled; Finance SaaS account/grants/sessions can no longer access out of policy.  
**Risk:** `finance.report.export` is a sensitive action.

### 25.2. Timeline and Observations

| Time (UTC+07:00) | Event | Meaning |
|---|---|---|
| 17:00:00 | HRIS Leaver effectiveAt | Permissions must expire per policy |
| 17:00:02 | IAM sends IdP disable | Command dispatched |
| 17:00:03 | IdP reports disabled | Blocks part of auth paths |
| 17:00:05 | SCIM PATCH User.active=false at SaaS, HTTP 204 | Does not prove sessions/tokens ended |
| 17:00:08 | Target readback account.active=false | Account state matches |
| 17:01:00 | RP session still active | Must assess session access |
| 17:02:00 | Resource API PERMIT `finance.report.export` | **Evidenced residual access** |
| 17:02:10 | Detection opens high-risk case | Correlated source–target–resource |
| 17:03:00 | App owner revokes local session/role | Remediation initiated |
| 17:04:00 | Resource API DENYs same scoped action | Evidence for the access path |
| 17:05:00 | Reconciliation across all scoped access paths | Can evaluate closure per policy |

All data is illustrative. One DENY on an endpoint does not prove **all** other permissions ended.

### 25.3. What Did the Detection Pipeline Do?

1. Linked HRIS subjectId with IdP and Finance targetAccountId.
2. Received Leaver effectiveAt/sourceVersion.
3. Received SCIM ACK and target account state.
4. Captured Finance API audit PERMIT from the surviving app/session.
5. Verified action/resource/tenant fell within post-cutoff prohibited scope.
6. Created a **CONFIRMED_POLICY_VIOLATION** case per active controls, without jumping to "an attacker exported data."
7. Proposed containment and alerted the app owner.
8. Recorded revoke outcomes + target readbacks/evidence.
9. Evaluated whether to raise an **audit finding on deprovisioning gaps**.

### 25.4. Possible Root Causes

- Provider keeps local sessions alive after SCIM disable.
- Direct SaaS role exists outside SCIM role mappings.
- Orchestrator treated HTTP 204 as full verification.
- Token resource server skips checking updated entitlements.
- App lacks central session revocation integration.
- SIEM lacked data-plane logs, previously hiding residual access.

Do not conclude a single root cause from the PERMIT line alone; inspect provider capabilities and session/resource logs.

### 25.5. What If the Login IP Was Not Unusual?

The use case remains critical: access continued past cutoff even from a familiar IP with zero MFA anomalies. That is why **Identity detection must be broader than Login anomaly**.

### 25.6. Avoid Losing Business Data

Deprovisioning accounts does not mean deleting invoices or reports. Data retention/owner handovers are separate workflows that may trigger detections if files stay externally shared out of policy without deleting valid business records.

## 26. Case Study 2: Orphan Service Principal Still Holding Production-Admin

### 26.1. Context

An integration worker uses a service principal reading orders from SaaS A and writing invoices to SaaS B. The integration creator became a Leaver. The service still supports business operations, yet the registry lacks an owner, credentials have not rotated, and roles were elevated to admin under an old change ticket.

### 26.2. Signals and Decisions

~~~text
Identity type: SERVICE
Workload status: ACTIVE
Technical owner: UNKNOWN
Business owner: Finance Operations
Source entitlement: orders.read
Target entitlement: invoices.create, iam.roles.admin
Expected target actions: invoices.create
Credential last rotation: outside approved window
Recent token issuance: from non-baseline runtime
~~~

No single signal proves compromise; yet the combination of **orphan ownership + excessive privilege + unusual runtime** merits priority triage.

### 26.3. Investigation Steps

1. Verify principal ID, issuer/audience, and target tenant.
2. Check service catalog/change tickets and actual owning team.
3. Verify whether admin roles have business need or approved JIT.
4. Inspect workload trust conditions, CI/job subjects, runtimes, and resource actions.
5. Identify who can still read/rotate secrets in vault.
6. Distinguish tokens from valid deployment migrations vs credential leakage.
7. Record actual effective grants, last-used, and risk window.
8. Decide to narrow rights to approved desired state rather than blindly deleting the job.

### 26.4. Potential Corrective Actions

- Assign new technical owner, keep business owner, set review date.
- Revoke Leaver employee's human admin/vault permissions.
- Remove `iam.roles.admin` if unjustified while preserving needed `invoices.create`.
- Rotate/revoke old credentials, testing overlap/cutover.
- Constrain trust to exact runtime/repository/namespace.
- Add resource-level RBAC/ABAC and event correlation.
- Verify old keys fail and admin roles are gone.
- Update registry, audits/monitoring, and retirement plans.

### 26.5. Risk of Auto-Disabling Every Orphan

Shutting down a production service without understanding dependencies can halt invoicing. Identity detection supplies **evidence and prioritization**, whereas containment decisions weigh business impact, risk, and policies. If severe compromise is proven, immediate isolation may still follow incident runbooks.

## 27. KPIs, SLIs/SLOs, and Quality of Identity Detection

A strong program measures **coverage, detection effectiveness, response speed, and residual access reduction**, not raw alert counts alone.

| KPI/SLI | Question | Note |
|---|---|---|
| Source telemetry coverage | How many systems/protocols send events? | Do not count sources while ignoring quality |
| Identity mapping coverage | How many principals have trusted mappings? | Never merge by email |
| Effective-grant coverage | How many roles/ACLs have inventory/readback? | Direct local grants are frequently missed |
| JML-to-target reconciliation lag | How long until events match observed target state? | ACK differs from verified |
| High-risk residual access | How many dangerous rights remain open post-cutoff? | Outranks raw alert count |
| Verified detection cases | Share of cases with evidence/triage dispositions | Not synonymous with TP rate |
| Precision | TP/(TP+FP) on reliably labeled sets | Requires ground truth and cohorts |
| Recall | TP/(TP+FN) | Cannot be computed from alerted cases alone |
| False positive rate | FP/(FP+TN) | Depends on benign population definitions |
| Mean time to detect | Event to detection | Clock/source delays |
| Mean time to triage | Alert to disposition | Not root-cause fix |
| Mean time to contain | Signal to verified containment | Not all grants revoked yet |
| Repeat identity findings | Recurring control gaps | Track scope and criteria versions |
| Suppression/exception age | How long do blind spots persist? | Approvals and expiries |
| Rule health | Rules disabled/edited improperly? | Detection infrastructure integrity |
| Critical NHI without owner | Orphan privileged workloads | Registry and owner quality |
| Audit evidence completeness | Do cases have provenance and verification? | Quality over quantity |

### 27.1. Precision and Recall Require Labeled Data

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
~~~

With only triaged alerts, FN is hard to know. Use incident retrospectives, authorized red-team simulations, and safe synthetic cases to sharpen evaluations rather than claiming "99% recall" without ground truth.

### 27.2. Time-to-ACK, Time-to-Readback, and Time-to-Enforce Differ

~~~text
Business cutoff -> Detection
Detection -> Response command
Command -> Target ACK
ACK -> Target readback
Readback -> Final verified case closure
~~~

Access may be blocked before readback; **time-to-verified** does not always equal actual enforcement time. Knowing 09:00 was still PERMIT and 09:05 was DENY bounds enforcement within that observation interval.

### 27.3. Group Metrics by Severity and Identity Type

Do not let a thousand viewer alerts drown out two production-admin violations. Break down by privileged/human/NHI/guest, target risk tier, Leaver/Mover, and high-impact resources.

### 27.4. Data Gaps Need Dedicated KPIs

A week with zero alerts because SIEM dropped data is not a good program. Monitor source heartbeats, ingest lag, dropped events, schema validation failures, unknown mappings, and disabled rules.

### 27.5. Do Not Optimize Dashboards by Shrinking Scope

Fewer alerts may reflect fixed false positives or quietly dropping non-human principals from monitoring. Check audit universes, target inventories, and methods/versions when comparing periods.

## 28. Identity Detection Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Joiner account CREATED before startDate, still DISABLED | Not automatically a violation |
| Joiner PERMITted in production before allowed effectiveAt | Scoped policy candidate |
| Mover granted valid Operations role | No automatic alert |
| Mover keeps Finance privileged grant past cutoff | Residual-role alert |
| Stale Mover event arrives after Leaver | Does not resurrect desired state |
| Leaver IdP login DENIED | Do not conclude successful compromise |
| Leaver SaaS local login SUCCEEDS post-cutoff | High priority, verify mapping |
| Leaver old access token gets API PERMIT | Residual data-plane access |
| Leaver SCIM PATCH 204 | ACK only, not auto-verified |
| Leaver target readback times out | UNKNOWN, not PASS |
| Rehire with new identity incarnation | Must not wrongly merge with past Leaver |
| Guest sponsor/contract expired | Inspect guest source/target sessions |
| Admin role added within approved JIT window | Check proof, do not mislabel compromise |
| Admin role added missing approval field | Query registry before concluding |
| Actor self-requests/approves violating SoD policy | Evidenced detection violation |
| Direct grant outside IdP groups | Identity graph detects |
| Nested group grants indirect rights | Analyze effective access |
| Stale ABAC department post-Mover | Freshness/authorization signal |
| Sensitive new OAuth consent | Check actor, scopes, and owner |
| MFA reset before privileged login | Correlate event chain |
| RP session survives IdP disable | Monitor session/resource paths |
| Old token unexpired while AS revoked refresh | Distinguish token lifecycles |
| Ownerless service principal | Review catalog and risk |
| Service token from new runtime with approved migration | Context reduces false positives |
| Workload issuer/subject outside trust | High-risk trust violation |
| Dev principal holds production-admin | Cross-environment alert |
| Old credential usable past rotation cutoff | Credential residual alert |
| Retired service still requests new tokens | Post-retirement anomaly |
| SCIM connector alters hundreds of groups without HRIS event | Mass-change case |
| Review REVOKE decision yet grant stays active | Remediation detection past SLO |
| One resource PERMITs post-revoke | Do not assume every resource is open |
| One endpoint DENYs | Do not assume all permissions are gone |
| Unexpired approved exception within scope | Adjust severity/handling |
| Expired exception while permission remains | Alert/escalation |
| Identical email across two issuers | Never merge principals |
| Untrusted source X-Forwarded-For | Never use as authoritative IP |
| Log missing principal mapping | NEEDS_ENRICHMENT, not safe |
| Log source outage | Source health alert |
| Duplicate retry events | Do not multiply findings |
| Out-of-order events | Temporal correlation/version guards |
| Critical rule disabled outside change window | Detection governance alert |
| Case contains raw session token | Data-protection test failure |
| Analyst reclassifies false positive | Documented evidence, scoped suppression |
| Auto-block break-glass during outage | Test safeguards and escalation |
| Automated revoke ACKs while target stays active | Case PARTIAL, not VERIFIED |
| Tenant A reads Tenant B's case | Authorization DENY |
| Historical report as-of T | Do not let future events distort past context |

### 28.1. Two-Layer Testing

- **Logic layer:** Does the rule detect accurately on normalized data?
- **End-to-end layer:** Do source events flow cleanly through ingestion, identity resolution, detection, cases, responses, and target verification?

A logically perfect rule is useless when IdP/SaaS log sources drop.

### 28.2. Crucial Negative Cases

Test legitimate tricky behaviors too: approved travel, new devices, JIT admins, Movers with overlap, service deployment migrations, and data-plane actions with valid baseline grants.

### 28.3. Never Run Destructive Tests in Production

Use test accounts, synthetic records, controlled replay fixtures, and sandboxed/mocked targets. Never try minting unauthorized privileged keys or breaking real users' sessions to evaluate detections.

## 29. Common Misconceptions in Identity Detection

**"Identity detection is just watching failed logins."** No. Major risks live in role grants, sessions, API keys, workloads, direct ACLs, and account lifecycles.

**"Anomalies prove an attacker."** Anomalies are indicators needing verification; compromise requires corroborating evidence.

**"IdP disabled means every app blocks access."** RP sessions, local logins, and access tokens behave independently; target verification is required.

**"SCIM HTTP 204 means deprovisioning is complete."** ACK responses do not automatically strip direct roles, local sessions, or API keys.

**"No logins after Leaver means no access remains."** Old access tokens/sessions can still produce resource PERMITs.

**"Once one role is removed, the user has zero access."** Access can arrive via another group, inherited role, or direct ACL; inspect effective access.

**"Identical role names mean identical permissions."** Permission mappings and resource scopes vary across systems/tenants/versions.

**"One email maps to one unique identity."** Emails change, collide, or get recycled; immutable source/issuer/tenant mappings are required.

**"100% access review completion means all permissions are valid."** Review coverage and remediation verification differ from KEEP/REVOKE clicks.

**"Using MFA means tokens/sessions cannot be hijacked."** MFA does not prevent all session theft, replay, or recovery abuse.

**"One API 403 proves the entire target is safe."** It only proves that specific endpoint and request condition were rejected.

**"Short-lived tokens eliminate standing risk on service principals."** As long as workload trust and roles remain, fresh tokens can be minted.

**"Service accounts must match human work hours and locations."** Use runtime/issuer/subject/audience/deployment context for NHIs.

**"When an owner leaves, disable every workload they created."** Respect service business lifecycles and hand over ownership; revoke human permissions separately.

**"Missing owner field definitely means the service lacks an owner."** It may be an inventory sync gap; verify first.

**"Missing approvalRef in an event means no approval exists."** Query the authoritative registry across time/tenant and check for errors.

**"A high risk score definitely means compromise."** Scores depend on models, data quality, and confidence; triage first.

**"A trusted network can waive any policy violation."** Trusted networks do not override expired grants or verified Leaver access.

**"More auto-blocking is always safer."** False positives can cut off SCIM connectors or break-glass, causing outages.

**"Raising thresholds to lower alerts is optimal."** It can cut false positives at the cost of false negatives; measure quality/coverage.

**"Zero alerts means good identity posture."** Telemetry could be down, detectors disabled, or asset inventory missing.

**"Once a reviewer clicks Done, the finding is fixed."** Verify target state, evidence, and root cause.

**"One single rule detects all identity threats."** Policy checks, statistical signals, graphs, temporal reconciliation, and responses are all needed.

**"More detail including raw tokens helps investigations."** Raw credentials in logs create fresh exposure risk; use metadata and safe references.

**"Turning a Leaver back to ACTIVE via a late event is normal."** Enforce versioning and rehire/incarnation policies to block stale Mover regrants.

## 30. Practice Scenarios with Guided Analysis

### Exercise A — Mover Employee Retains Finance Role

Employee U moves to Operations, receives Operations viewer, yet Finance approver remains active past cutoff.

**Question:** Is this a login anomaly or entitlement anomaly? What evidence is needed?

**Guided analysis:** Primarily **stale authorization/privilege accumulation**. Gather HRIS effectiveAt, desired grants, exception approvals, target role readback, effective access, and session caches. Action: revoke the old role and fix the Mover workflow.

### Exercise B — Old API Token Used After Leaver

IdP user disabled with zero new sign-ins, yet data plane logs an API PERMIT using a token minted pre-Leaver.

**Guided analysis:** Surviving token/session path rather than a new interactive login. Check token issuer/audience/resource, policy cutoff, and provider revocation; contain and read back the access path, and log a deprovisioning finding.

### Exercise C — Service Principal Mints Tokens from New Region

A workload migrated cloud regions under a change ticket; token issuance originates from a new egress IP.

**Guided analysis:** Check approved deployments, trusted issuer/subject/audience, and runtime inventory; never treat two cloud regions as human impossible travel. Still verify role scope and trust.

### Exercise D — Group Removed Yet Direct ACL Still Allows Read

SCIM removes the Finance group; resource API still permits `report.read` via a direct ACL assigned to that person.

**Guided analysis:** If the goal was only removing the group, group revocation may be verified; if policy mandates zero `report.read`, the direct ACL is a residual path. Detections must anchor on desired state, not isolated API outcomes.

### Exercise E — Admin Role Added by Automation Without approvalRef

Connector logs `ROLE_GRANT` with `approvalRef=null`, yet the access request system holds a valid approval under another ID.

**Guided analysis:** Correlate/map via operationId, principal, role, resource, and timestamps. Likely a telemetry gap. Never conclude malicious grant prior to checking authorities and exceptions.

### Exercise F — Reviewer Marks 100% KEEP Yet Orphan Privileges Exist

A campaign hits 100% decisions, yet 20 service principals sit outside inventory and three owners are Leavers.

**Guided analysis:** This is a review **coverage/ownership finding**, not proof all granted roles are valid. Fix inventory, reassign owners, and retest.

### Exercise G — Late-Arriving Leaver Event

HRIS emits Leaver effectiveAt 17:00, IAM receives at 17:08, and an app records API PERMIT at 17:03.

**Guided analysis:** Residual access relative to cutoff; separate source lag, IAM processing lag, and target enforcement lag. Never shift `effectiveAt` to ingestion time to polish reports.

### Exercise H — New Detector Emits Zero Alerts

Since deployment, the dashboard shows zero anomalous privileged grants, yet the cloud IAM collector stopped sending events.

**Guided analysis:** Monitor source heartbeats, pipeline lag, and safe synthetic events; never conclude posture is safe.

### Exercise I — Privileged Grant Reappears After Revoke

IAM removed an admin role and readback showed absent. Minutes later, the role returned due to a retry of an older provisioning event.

**Guided analysis:** Regrant-after-revoke detection checking `sourceVersion`/causation, target readback, and event ordering. Fix the orchestrator and open a remediation case without deleting failed-attempt logs.

### Exercise J — Analyst Adds Permanent Allowlist

An admin travels for work and triggers a geo anomaly; the analyst allowlists all future logins for that admin indefinitely.

**Guided analysis:** Over-broad suppression blinds future detections. Suppress only the specific use case/scope/timeframe with approval while keeping MFA, privilege change, and token usage monitoring active.

### Exercise K — Break-Glass Used Legitimately

During an outage, an emergency account activates under an incident reference. Rule "first privileged login in 90 days" fires Critical.

**Guided analysis:** Alert accurately reflects rarity while activity is approved. Triage against PAM/incident evidence; avoid auto-disabling break-glass without safeguards while auditing actions and enforcing post-incident revocation.

### Exercise L — Same Email Alias Across Two Tenants

Two people share matching email aliases across distinct IdP issuers/tenants. SIEM merges events and alerts impossible travel.

**Guided analysis:** Broken identity resolution. Key by issuer+subject+tenant/target IDs, preserve mapping provenance, inspect affected alerts, and add regression tests.

## 31. Identity Detection Design and Operations Checklist

1. **Purpose:** which threats/controls does the program detect, with owners and scopes?
2. **Universe:** are humans, guests, contractors, and service identities covered?
3. **Sources:** are HRIS, IdP, SSO/RP, SCIM, IGA, PAM, cloud, SaaS, and API logs complete?
4. **Producer trust:** are events, hooks, and token metadata authenticated?
5. **Schema:** are principal, tenant, eventTime, action/outcome, and policyVersion clear?
6. **Mapping:** immutable subject/issuer/target namespaces rather than email alone?
7. **Identity graph:** are accounts–roles–credentials–sessions–resources adequately linked?
8. **Temporal:** are as-of mappings, effectiveAt, and lifecycleVersions preserved?
9. **Dedup:** are eventId/operationId/attemptId protected from double counting?
10. **Data quality:** is UNKNOWN distinct from SAFE and NOT_APPLICABLE?
11. **Coverage:** are source-to-sink reconciliation/heartbeats/ingest lag monitored?
12. **Asset risk:** are critical resources/entitlements classified?
13. **Joiner:** is access granted before cutoff detected per policy?
14. **Mover:** are old permissions, ABAC attributes, and role caches reviewed?
15. **Leaver:** does IdP disablement trigger checking target residual access?
16. **Guests:** are contract/sponsor lifecycles handled?
17. **RBAC:** are groups, nested roles, and direct grants evaluated as effective rights?
18. **ABAC:** are attribute provenance, freshness, and resource context checked?
19. **SoD:** are request/approve/execute conflicts detected per policy?
20. **Privileged:** do standing admins, JIT, PAM, and break-glass have dedicated rules?
21. **SSO:** are IdP sessions distinguished from RP application sessions?
22. **OAuth:** are access/refresh/ID tokens and client consents separated?
23. **MFA:** are recovery, factor changes, and step-up correlated?
24. **Login anomaly:** do password sprays, devices, and geo track confidence/context?
25. **NHI:** are registries/owners, runtimes, issuers/subjects/audiences, and trusts audited?
26. **Credentials:** are creation, rotation, old-key use, and retirement tracked?
27. **Workload lifecycle:** is service retirement kept separate from human owner Leaver?
28. **SCIM connectors:** do privileged operations require source events/owners?
29. **Access reviews:** is campaign coverage separated from decision/remediation states?
30. **Exceptions:** are approvals, owners, scopes, expiries, and controls governed?
31. **Detection types:** do policy, anomaly, graph, sequence, and reconciliation play clear roles?
32. **Scoring:** are confidence, feature dependencies, and impact separated?
33. **Hard violations:** prevented from erasure by low scores or trusted IPs?
34. **Rule versions:** do rules have owners, releases, tests, rollbacks, and change monitoring?
35. **Correlation:** do events join via trusted session/request/actor IDs?
36. **Late events:** do sourceVersions and out-of-order guards block regrants?
37. **Triage:** do analysts have cases, dispositions, and evidence references?
38. **User verification:** strictly avoiding requesting passwords, OTPs, or MFA approvals?
39. **Response:** is containment approved, scoped, and reversible?
40. **Target readback:** ensuring ACK never substitutes for verified effective access?
41. **Residual windows:** are access tokens and local sessions accounted for separately?
42. **False positives:** are approved travel, migrations, and on-call accommodated?
43. **False negatives:** do incident retrospectives surface missed detections?
44. **NHI safeguards:** avoiding auto-disabling production jobs without understanding dependencies?
45. **Data minimization:** zero logging of secrets, tokens, and unnecessary PII?
46. **Tenant isolation:** do APIs/cases/evidence/exports enforce server-side authorization?
47. **Audit integrity:** append-only storage, privileged change monitoring, and retention controls?
48. **Metrics:** precision/recall computed strictly on reliably labeled cohorts?
49. **SLOs:** are detection, triage, containment, and verification SLOs defined?
50. **Coverage reporting:** never using 0 alerts as proof of safety?
51. **Testing:** are positive, negative, partial failure, and concurrency cases tested?
52. **Incident path:** does confirmed compromise escalate rapidly?
53. **CAPA:** do repeated control gaps get root causes, owners, and retests?
54. **Governance:** are docs, policy reviews, and exception expiries maintained?

## 32. Summary

**Identity detection** in the **Identity monitoring** chapter is the practice of **detecting anomalous or out-of-policy states, permissions, and behaviors across the entire identity graph**, going well beyond tracking failed logins.

It must combine:

- **Lifecycle sources of truth:** HRIS, contracts, service registries, Joiner–Mover–Leaver, effectiveAt.
- **Identity graph:** human/NHI principals, accounts, credentials, sessions/tokens, roles, resources, owners.
- **Multi-layer telemetry:** IdP/SSO/OIDC/SAML, SCIM/IGA/PAM, cloud IAM, SaaS, and resource access.
- **Right detection methods:** policy violations, behavioral anomalies, sequences, privilege paths, target reconciliation.
- **Grounded evaluation:** identity mappings, source provenance, confidence, business impact, approved exceptions.
- **Safe responses:** triage, step-up, scoped revocation, containment, and target verification.
- **Audit/learning loop:** outcomes, root causes, false positives, telemetry gaps, tests, rule versions, privacy controls.

For **Joiner–Mover–Leaver** IAM, the ultimate goal is ensuring rights are **granted on time, adjusted accurately in scope, and genuinely revoked when basis ends**. IdP disable, SCIM ACK, or closing an alert ticket cannot prove all access stopped. Always compare **desired state against observed effective access**, inspecting accounts/sessions/tokens, service principals, and direct grant paths.

**Takeaway:** **Valuable detection lies not in the volume of alerts generated, but in accurately pinpointing affected identities–permissions–resources, supplying reliable evidence, triggering proportional actions, and verifying that risk and residual access actually decreased.**
