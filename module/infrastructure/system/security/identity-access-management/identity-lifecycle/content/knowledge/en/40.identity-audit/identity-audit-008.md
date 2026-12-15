# Revocation Evidence – Proof of Access Revocation in IAM Identity Audits

## Learning Objectives

After this lesson, learners will be able to:

- Explain what **revocation evidence** is, and why a revoke command or succeeding HTTP response does not prove access was blocked.
- Distinguish **revocation decision, request, execution, observed state, effective permissions, and verification evidence** in the Joiner–Mover–Leaver chain.
- Identify appropriate evidence for **accounts, groups/roles/entitlements, sessions/cookies, OAuth access/refresh tokens, credentials, privileged access, service accounts, and workload identities**.
- Design an evidence model with **identityId, relationshipId, actor, source authority, resource, target, tenant, effectiveAt, correlation/causation, policy version, timestamps, outcome, and evidence references**.
- Select methods for **target readback, PEP/PDP checks, controlled access probes, session termination verification, API audit correlation**, and explain their confidence limits.
- Apply **IdP/SSO/OIDC/SAML, SCIM, RBAC/ABAC/PBAC, PAM/JIT, HRIS, service identities, and reconciliation** to collect, protect, and verify evidence.
- Handle **late events, unexpired tokens, caches/replication, race conditions, targets lacking APIs, partial failures, and residual access** with transparent statuses.
- Apply **tamper-evident auditing, chain of custody, data minimization, retention, SoD**, and Java/SQL examples to ensure evidence is audit-ready.
- Build **negative tests, KPIs, post-revocation verification workflows, and closure dossiers** for every access revocation scenario.

## 1. What Is Revocation Evidence?

**Revocation evidence** is the collection of traceable records enabling an organization to **prove that an access revocation request was decided with proper authority, transmitted to the right systems, processed, and verified for outcome**, within the **declared scope, timeframe, and assurance level**.

For example: HRIS reports an employee terminated at 18:00; IGA emits access removal commands; IdP returns "User disabled"; SCIM returns HTTP success; yet the person still has an ERP session and unexpired API tokens. In that case **evidence of the request and partial execution exists**, yet **there is insufficient evidence that access was blocked at all targets**.

This lesson belongs to the **Identity audit** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. Its content aligns with **Joiner–Mover–Leaver lifecycle governance from identity proofing, account creation, access provisioning, role changes, to revocation**, utilizing **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

### 1.1. Three Questions That Must Never Be Equated

1. **Is there a valid revocation decision?** Who/which source requested it, why, effective when, on which permissions?
2. **Did target systems change state?** How were accounts, groups, roles, sessions, grants, keys, and policies updated?
3. **Is the access still actually usable?** At APIs, SaaS, databases, hosts, or open sessions, are actions DENIED within what scope?

An answer at Layer 1 **does not replace** evidence at Layers 2 or 3.

### 1.2. "Proving No Remaining Access" Must State Limitations

In distributed systems, **it is rarely easy to prove absolutely that no access path exists anywhere at all times**. A test of one token on one API only proves the result under **one tested condition**, not that every token/device/target is blocked.

A good dossier must state **which targets were in scope, which states were observed, what the test covered, evidence sources, and unverified exceptions**, avoiding unsupported absolute claims.

## 2. What Needs Revoking? Not Just the User Account

| Subject | Example | Evidence to Seek |
| --- | --- | --- |
| **Human identity eligibility** | Employment relationship ended | HRIS effective event, identity registry state |
| **IdP account** | Corporate SSO account disabled | Native IdP readback and authentication outcome |
| **Target account** | ERP/CRM account inactive | SCIM/target API readback, local account status |
| **Group/role/entitlement** | SalesAdmin or FinanceApprover removed | Target role list, group expansion, current policy |
| **Application session** | SaaS web cookie still signed in | Local session termination, protected test |
| **IdP/SSO session** | OIDC OP or SAML IdP session | OP/IdP session status, RP logout outcome |
| **OAuth refresh grant** | Native app cannot request new tokens | Grant/family revocation, token endpoint test per policy |
| **OAuth access token** | Old JWT/opaque token no longer accepted | Introspection/denylist/PEP deny or TTL bound |
| **Credential** | Passwords, API keys, certs, client secrets | Issuer/key inventory, rotation/revocation, denied use |
| **PAM/JIT elevation** | Temporary cloud admin revoked | Activation state and target privileged actions |
| **SSH/RDP/VPN/DB session** | Open connections terminated | Session inventory, terminate outcome, target verification |
| **Delegated capability** | Token/job acting on user's behalf | Delegation/grant state, consumer policy |
| **Workload/robot principal** | OAuth client, ERP bot, K8s/cloud trust | Principal disabled, trust/key/role removed, API readback |
| **Network exception** | Temporary tunnel/ACL opened during emergency | Firewall/network config readback and path check |

**Not every system supports every type of revocation.** An evidence dossier must rely on each platform's **actual capabilities** and distinguish "NOT_SUPPORTED" from "VERIFIED".

### 2.1. Removing Roles and Closing Sessions Are Two Layers

Someone stripped of `payment.approve` yet keeping a browser session may still **stay logged in** to read reports. That may be valid after a Mover. Conversely, completing logout while keeping an admin role assigned allows regaining access on next sign-in.

Thus we must know whether the goal is **revoking account, revoking entitlement, revoking session, revoking credential, or a combination**.

## 3. Evidence Chain from Trigger to Outcome

~~~mermaid
flowchart TD
    SRC["Authoritative trigger: HRIS / security / owner"] --> DEC["Revocation decision + scope + policy"]
    DEC --> CMD["Command issued / queued"]
    CMD --> CONN["IdP / SCIM / PAM / cloud connector"]
    CONN --> ACK["Delivery / API acknowledgment"]
    ACK --> OBS["Target state readback"]
    OBS --> EFF["Effective access verification at PEP"]
    EFF --> Q{"Scope and assurance satisfied?"}
    Q -->|"Yes"| CLOSE["Verified closure + audit evidence"]
    Q -->|"Partial / Unknown"| EX["Exception, owner, mitigation, retry"]
    EX --> OBS
    CMD --> AUD["Immutable/tamper-evident audit references"]
    ACK --> AUD
    OBS --> AUD
    EFF --> AUD
~~~

### 3.1. Six Milestones to Identify

| Milestone | Example Event | Evidence Proven |
| --- | --- | --- |
| **DECIDED** | Resource owner decides revoke | Authority, scope, and timestamp |
| **REQUESTED** | IGA creates revocation task | Request recorded and tracked |
| **SENT/ACKNOWLEDGED** | SCIM PATCH receives 2xx | Connector/target received or processed per API contract |
| **APPLIED** | Target reports role removed | Change at target's control plane |
| **OBSERVED** | Readback shows role absent | Current snapshot of entitlement/account |
| **VERIFIED_DENIED** | PEP denies previously permitted operation | Effect at defined test/inspection path |

Separate **executionOutcome** from **verificationOutcome**. A target may have applied changes yet lack a direct testing method; the dossier must state that limit clearly.

### 3.2. An HTTP 200 Does Not Tell the Whole Story

`HTTP 200` from a token revocation endpoint, `HTTP 204` from SCIM PATCH, or a "Done" ticket carries **API-dependent semantics**. Never infer "200 = zero remaining access" without reading the contract and inspecting target state.

### 3.3. PARTIAL Status Is Not a Formatting Error

A workflow has 8 targets; 7 are verified while the VPN is offline, so it reports **PARTIAL/UNKNOWN** with owner, severity, and handling plan. Never elevate overall status to `COMPLETE` merely because a majority succeeded.

## 4. Differences Between Evidence, Assertions, and Claims

An **assertion/claim** may be a statement made by a system; **evidence** must include source, scope, and checks enabling others to judge how well it supports a conclusion.

Example:

~~~text
Assertion:
  "CRM permissions for person-1042 have been revoked."

Evidence A:
  IGA holds a CRM role revoke command.

Evidence B:
  CRM admin API returns role list without SalesAdmin.

Evidence C:
  CRM PEP denies SalesDiscountApprove using the tested session/identity
  under approved test conditions.

Conclusion:
  CRM SalesAdmin was removed within the tested scope.
  Must note uncovered sessions, tokens, tenants, and other paths,
  if any.
~~~

### 4.1. Evidence Hierarchy Is Purpose-Driven, Not Absolute

| Evidence Type | Strongest For Claiming | Does Not Prove on Its Own |
| --- | --- | --- |
| **Approval artifact** | Authorized decision | Target removed it |
| **IAM command log** | Request dispatched | Target applied it |
| **Connector API acknowledgment** | Call accepted/processed per contract | Sessions/tokens ceased working |
| **Target account/role readback** | Resource state at read time | All sessions and indirect access |
| **Issuer grant/credential state** | Token issuance or key state | Old JWTs blocked by all APIs |
| **PEP enforcement log** | Specific request PERMIT/DENY | All other access paths |
| **Controlled access probe** | Outcome of defined probe | All untested tokens/devices |
| **Independent reconciliation** | Multi-source desired/observed comparison | Absolute integrity of every source |
| **Tamper-evident evidence chain** | Signs of edit/deletion post-collection | Activity omitted right at the source |

### 4.2. A Probe Getting 401 Might Not Mean Revoked

HTTP 401 can stem from **wrong token audience, expiration, invalid signature, or unreachable API via that route**. To assert revocation worked, verify **before/after conditions, denial reason, target availability, and cause of change**.

## 5. Scope and Identifier Keys of a Revocation Dossier

One person may have multiple **employment relationships**, accounts, tenants, devices, OAuth clients, and related service identities.

### 5.1. Identifiers to Keep Separate

- **identityId:** HR/partner identity recognized by the identity registry.
- **relationshipId:** employment/contract/org-unit basis for access.
- **issuer + subject (`iss` + `sub`):** user identifier at OIDC/IdP.
- **targetAccountId:** actual account in CRM, ERP, directory, or SaaS.
- **principalId:** service/robot/workload identity for non-human subjects.
- **sessionRef/grantRef:** safe reference to session/authorization grant.
- **resourceId/entitlementId:** specific permission, role, action, or resource.
- **tenantId/environment:** granting boundary.
- **deviceRef/clientId:** related machine or application.

Never use **email, displayName, or username** as unique keys because they can change or be reused.

### 5.2. Distinguishing Actor, Subject, Owner, and Verifier

Example:

~~~text
Subject:             person-1042, relationship employment-A
Revocation initiator: IAM workflow from HRIS event
Approver:            security/owner per policy
Executor:            SCIM connector service principal
Target:              finance-saas
Verifier:            reconciliation worker / PEP audit
Resource owner:      finance-security-team
~~~

These roles **can be different identities**. Never attribute all events to the revoked employee.

### 5.3. Access Under Multiple Relationships

Someone leaves tenant-a while keeping a valid contract with tenant-b. You must prove **access based on relationship-a** was revoked. Do not conclude "all identity access ended" when policy only required revoking one scope.

If a compromise incident impacts the whole identity, scope can be expanded with proper authority and documented decisions.

## 6. Minimum Evidence Model

An **evidence package** should allow auditors to reconstruct the process without opening secrets or guessing from a UI screenshot.

| Group | Recommended Fields | Meaning |
| --- | --- | --- |
| **Context** | `revocationId`, `reasonCode`, `sourceEventRef` | Why the workflow ran |
| **Subject** | `identityId`, `relationshipId`, `principalType` | Who/what is affected |
| **Scope** | `targetSystemId`, `tenantId`, `resourceId`, `entitlementId` | What must be revoked |
| **Authority** | `initiatedBy`, `approvedBy`, `policyRevision` | Authority and decision |
| **Time** | `occurredAt`, `effectiveAt`, `requestedAt`, `appliedAt`, `observedAt`, `verifiedAt` | When each milestone occurred |
| **Execution** | `connectorRef`, `operationRef`, `targetAck`, `targetOutcome` | Call/target handling |
| **Verification** | `method`, `verifierRef`, `result`, `testedScope` | Execution evidence |
| **Provenance** | `evidenceRef`, `sourceSystem`, `schemaVersion`, `captureMethod` | Source and collection method |
| **Integrity** | `digestRef`, `signatureRef`, `retentionPolicyRef` | Anti-tampering and retention |
| **Exception** | `gapReason`, `owner`, `severity`, `remediationDueAt` | Unverified items |
| **Lineage** | `correlationId`, `causationId`, `sourceVersion` | Event chain linkage |

Not every event needs every field. For example, an API DENY result might omit approval; link safely to the **decision record**.

### 6.1. Illustrative JSON Package

~~~json
{
  "revocationId": "rev-20261123-8842",
  "reasonCode": "LEAVER",
  "sourceEventRef": "hris-terminate-1881",
  "subject": {
    "principalType": "HUMAN",
    "identityId": "person-1042",
    "relationshipId": "employment-A-1042",
    "tenantId": "tenant-a"
  },
  "scope": {
    "targetSystemId": "finance-saas",
    "targetAccountRef": "saas-account-722",
    "entitlementId": "FinanceApprover",
    "mode": "REMOVE_ENTITLEMENT"
  },
  "decision": {
    "policyRevision": "jml-offboarding-v7",
    "authorizedInitiatorRef": "iam-lifecycle-processor"
  },
  "times": {
    "effectiveAt": "2026-11-23T18:00:00+07:00",
    "requestedAt": "2026-11-23T18:00:02+07:00",
    "appliedAt": "2026-11-23T18:00:05+07:00",
    "verifiedAt": "2026-11-23T18:00:09+07:00"
  },
  "execution": {
    "connectorOperationRef": "scim-op-913",
    "targetAckStatus": "SUCCESS"
  },
  "verification": {
    "result": "VERIFIED_DENIED",
    "method": "ROLE_READBACK_AND_SAFE_AUTHZ_PROBE",
    "scopeCovered": ["FinanceApprover", "finance-saas/tenant-a"],
    "evidenceRefs": ["evidence-readback-81", "evidence-pep-18"]
  },
  "integrity": {
    "manifestRef": "manifest-8842",
    "retentionPolicyRef": "iam-audit-prod"
  }
}
~~~

This is an **educational template**, not a standard schema. Fields `VERIFIED_DENIED` and `SUCCESS` should only be populated given **real evidence**; example data does not prove a live system processed anything.

### 6.2. Do Not Put Secret Evidence on the Message Bus

`evidenceRef` points to a protected vault/store; never embed **passwords, raw access/refresh tokens, session cookies, private keys, recovery codes, verification ID photos, or sensitive business data** into broad payloads/logs.

## 7. Time: Effective Milestones and Evidence Collection Milestones

A revocation chain can involve multiple clocks.

| Field | Meaning | Example |
| --- | --- | --- |
| **sourceOccurredAt** | HRIS/security record created/updated | 17:20 |
| **effectiveAt** | When access must be revoked | 18:00 |
| **requestedAt** | IAM emits request | 18:00:01 |
| **sentAt** | Connector calls target API | 18:00:02 |
| **acknowledgedAt** | Target responds | 18:00:04 |
| **appliedAt** | Target confirms local state | 18:00:05 |
| **observedAt** | Readback captures state | 18:00:07 |
| **verifiedAt** | Effective check recorded | 18:00:09 |
| **ingestedAt** | Audit/SIEM receives record | 18:00:11 |

### 7.1. Risk of Misusing `ingestedAt`

A Leaver takes effect at 18:00 yet the event arrives at 18:12. Never replace effectiveAt with 18:12 to hide 12 minutes of exposure. The dossier must record **event lateness** and actions during 18:00–18:12 per risk level.

### 7.2. Clocks and Precision

- Use timestamps with explicit timezones, preferring UTC normalization for analysis.
- Record timestamp sources and known clock skew.
- Do not rely solely on timestamps to handle out-of-order events; use **versions/sequences** where available.
- If a target only reports state at readback time, **do not infer the exact second access expired**.
- Distinguish when **the check ran** from when **the result was stored in the audit**.

### 7.3. True Latency Measurements

~~~text
Effective-to-request lag      = requestedAt - effectiveAt
Request-to-apply latency      = appliedAt - requestedAt
Apply-to-verify latency       = verifiedAt - appliedAt
Effective-to-denial latency   = firstVerifiedDeniedAt - effectiveAt
~~~

When a trustworthy timestamp is missing, the corresponding metric is **UNKNOWN/UNMEASURABLE**, never zeroed out for performance reporting.

## 8. Evidence Quality, Reliability, and Limitations

An evidence dossier does not merely ask **whether a record exists**, but evaluates **completeness, accuracy, freshness, consistency, trustworthiness, and reproducibility**.

### 8.1. Quality Criteria

- **Authenticity:** was the producer authenticated and authorized to report on this target?
- **Integrity:** was the record unlawfully altered/deleted after storage?
- **Completeness:** do all mandatory targets/accounts/roles/sessions have outcomes?
- **Timeliness:** when was evidence collected; does it meet deadlines/snapshot freshness?
- **Scope correctness:** right identity/relationship/tenant/client/resource?
- **Semantic correctness:** was `ACKNOWLEDGED` misrepresented as `VERIFIED`?
- **Independence:** was the outcome confirmed independently of the executor when warranted by risk?
- **Reproducibility:** can state be re-read or safely re-tested?
- **Privacy/confidentiality:** does evidence leak PII/secrets?
- **Retention/accessibility:** is evidence preserved and retrievable with right access during audits?

### 8.2. Suggested Internal Assurance Levels

| Level | Available Evidence | Stateable Conclusion |
| --- | --- | --- |
| **E0 – REQUEST_ONLY** | Decision and command | Requested, target unknown |
| **E1 – TARGET_ACK** | API response/connector acknowledgment | Target responded per contract |
| **E2 – OBSERVED_REMOVAL** | Account/role/credential readback | Target state changed in snapshot |
| **E3 – EFFECTIVE_DENIAL_TESTED** | Controlled PEP/target verification | Access DENIED within tested scope |
| **E4 – MULTI_SOURCE_RECONCILED** | Independent review + target coverage + exceptions | Control scope reconciled with higher assurance |

Labels **E0–E4 are illustrative categories for this lesson**, not industry standards or "absolute proof". E3 may be unsuitable if testing introduces risk; E2 + native logs and policy coverage can be acceptable evidence in specific cases.

### 8.3. Strong Evidence in the Wrong Scope Is Still Insufficient

An API probe showing `invoice.read` DENIED does not prove `invoice.approve`, database admin, or sessions in another tenant expired. **Verification scope** must match **declared revocation scope**.

## 9. Sources of Truth and Cross-System Evidence Matrix

No single data source always describes every permission completely.

| Source | Strong At Proving | Limitations |
| --- | --- | --- |
| **HRIS** | Employment relationship, effective JML | Does not observe target sessions |
| **Identity registry** | Stable identity mapping, relationship state | May lag if sources fall out of sync |
| **IGA/approval** | Desired access, decisions, and policies | Does not prove target applied |
| **IdP/Directory** | Account/credential/group state and managed sessions | Independent SaaS local sessions/API keys |
| **SCIM connector** | Provisioning requests/responses per capability | No default session termination |
| **SaaS native admin API** | Target account/role state | PEP caches, active sessions may differ |
| **API gateway/resource PEP** | Request-level authorization decisions | Misses other bypass paths |
| **PAM/VPN/OS/DB** | Active privileged sessions and termination | May miss newly created keys |
| **Cloud IAM** | Principals, roles, trust policies | Issued tokens may still work |
| **Vault/PKI** | Credential issuance/rotation/revocation | Unknown copies already extracted |
| **Audit/SIEM** | Event sequences, anomalies, correlation | Missing logs do not prove zero activity |
| **Reconciliation** | Desired vs. observed/effective drift | Depends on source coverage and freshness |

### 9.1. Specify Authority per Field

`employmentStatus` comes from HRIS; `targetRoleAssignments` from SaaS native API; `privilegedSessionActive` from PAM/host; `effectivePermission` from PEP. **Never let a SIEM dashboard become the sole source of truth** for all states.

### 9.2. Monitoring Missing Data Is Part of Auditing

When a target API returns 503 or a log pipeline breaks, status is **UNKNOWN**, never "no activity seen = no remaining access". Event capture health and ingestion completeness must be monitored independently.

## 10. Revocation Decisions and Approvals: Proof of Authority

Revocation can be triggered by:

- Effective HRIS Leaver/contract end.
- Mover changing role eligibility.
- Access recertification with REVOKE decision.
- Resource owner withdrawing an entitlement.
- Security incident suspecting credential/session compromise.
- PAM JIT expiry or break-glass cleanup.
- Workload/robot retirement.
- SoD, policy, tenant, or risk score violations.

### 10.1. What Must Be Stored?

- **Trigger reference** from an authoritative source.
- Affected **subject/relationship**.
- **Resource/role/session scope** and basis per permission.
- **Decision maker** or automation policy authorized to decide that scope.
- **Policy version, SoD/risk findings, effectiveAt**.
- **Approval/cancellation/escalation** when required by policy.
- **Correlation ID** linking commands and target outcomes.

### 10.2. Not Every Revocation Needs Manager Approval

When HRIS reports an authoritative Leaver, the system can **automatically lock access** per policy; never wait for someone to click approval while high-risk permissions linger. Special decisions like **deferring revocation or keeping exceptions** may require separate approvals/SoD.

### 10.3. KEEP/REVOKE Decision Differs from Applied

During access recertification, a reviewer selecting REVOKE is **decision evidence**, not proof the role was removed. Target evidence and reconciliation are required before closing remediation.

### 10.4. Every Exception Must Be Time-Bound

If access must stay for a post-Mover transition period, exceptions need **owner, justification, role/scope, expiry, compensating controls, and review date**; never write an indefinite "business need" comment.

## 11. SCIM and SaaS Accounts: Three Verification Layers

SCIM can provision/deprovision users/groups via API where supported. **SCIM is not a tool to terminate every session or revoke every token across all SaaS apps.**

### 11.1. Deactivation Example

~~~text
Step A – Command:
  SCIM PATCH /Users/{targetId}: active=false

Step B – Response:
  Target returns success per contract

Step C – Management readback:
  GET /Users/{targetId} returns active=false

Step D – Authorization verification:
  Old local sessions/tokens blocked?
  Target roles still present?
  API keys still usable?
~~~

With only A and B, evidence is mainly **command/ack**. With C, **target management state** is proven. To declare "zero remaining effective access", test D or explicitly disclose platform mechanism limits.

### 11.2. Limits of SCIM Responses

- APIs may return success for **asynchronous** changes.
- `active=false` does not necessarily remove all group roles immediately.
- SaaS apps hold native local accounts outside provisioning connectors.
- OAuth clients, user-generated API keys, or mobile sessions have separate lifecycles.
- SCIM does not manage all **workload/service principals** or X.509 certificates.
- Targets lacking API support may rely on alternative operational evidence accepted by risk.

### 11.3. Minimum Evidence

| Milestone | Evidence | Evaluation |
| --- | --- | --- |
| Command | Operation ID, target ID, authorized scope | Requested |
| API result | HTTP status + sanitized response code | Acknowledged |
| Target state | Account active/group list at trusted timestamp | Observed |
| Effective check | Safe API/PEP deny, token status, or policy evidence | Verified within scope |
| Exception | Unhandled sessions/tokens, owner/SLA | Partial/Unknown |

Never log access tokens used to call SCIM or user records containing unnecessary PII.

## 12. IdP/SSO and Evidence of Blocking Sign-In

An IdP can disable an identity, revoke SSO sessions, or revoke credentials, yet a Relying Party/SaaS retains its own **local session**.

### 12.1. Distinguish Three Targets to Prove

1. **New sign-in blocked:** user cannot establish new authentication at the IdP per policy.
2. **Existing OP session revoked:** old IdP session is no longer valid.
3. **Relying party/local session terminated:** app deleted/rejected old sessions.

These do not automatically imply one another.

### 12.2. OIDC Logout

- **RP-Initiated Logout:** RP asks OP to end session if supported.
- **Front-channel Logout:** relies on browser/redirect/iframe/cookie behavior.
- **Back-channel Logout:** OP sends logout notification to RP; RP must verify and invalidate local session.
- **OAuth grant revocation:** access/refresh tokens must be handled separately per issuer/target.

**Sending a logout event does not mean every RP processed it.** Evidence needs issuer/subject/session mappings, RP outcomes, and session states.

### 12.3. SAML SLO

SAML Service Providers may support Single Logout under specific bindings/profiles. If an SP is offline or unsupported, **IdP logout does not prove the SP session closed**. Per-application capability matrices must state this clearly.

### 12.4. Do Not Test Only "New Login Denied"

An existing browser with a valid session cookie can continue reading data without calling the IdP. Verification must cover **existing session paths**, not only new logins.

## 13. OAuth Access/Refresh Tokens and Revocation Evidence

**OAuth 2.0 Token Revocation (RFC 7009)** supports token revocation requests. **Token Introspection (RFC 7662)** checks active token status/metadata when supported.

### 13.1. Refresh Tokens and Access Tokens Differ

- Revoking **refresh tokens/grants** typically stops obtaining new access tokens.
- **Already-issued JWT access tokens** may remain valid until `exp` if resource servers validate offline without checking revocation state.
- **Opaque tokens** can be checked via introspection, yet PEP caching creates lag windows.
- **Client credential rotation** does not automatically cause all already-issued access tokens to be rejected.

### 13.2. Example Evidence Chain

~~~text
18:00  Security revokes refresh-token family R.
18:00  Issuer confirms grant disabled.
18:01  New refresh attempt with R denied.
18:02  Old access JWT A (exp 18:15) still PERMITs at API.
18:03  PEP revocation epoch updated.
18:04  Same JWT A denied for resource action in tested scope.

Conclusions:
  - Refresh grant revocation: verified at issuer.
  - Access token effective denial: verified at API from 18:04
    for the tested action/environment.
  - Exposure window 18:00–18:04 requires review if relevant.
~~~

### 13.3. Never Call Token Revocation HTTP 200 "All Tokens Gone"

RFC 7009 semantics avoid leaking token existence; a success response **is not evidence the issuer found the right token or all resource servers invalidated tokens**. Confirm grant/token coverage and enforcement mechanisms.

### 13.4. JWT Revocation-Aware PEP

Mechanisms reducing residual windows include:

- `jti` denylists with TTL and trusted event propagation.
- Session/grant revocation epochs or entitlement versions.
- Resource-side current lifecycle/security-state checks.
- Short-lived access tokens with acceptable lifetimes.
- Sender-constrained tokens in supported profiles to hinder replay elsewhere.
- Token introspection/central authorization for high-risk actions.

Measure the **actual window**, including caches/replication, rather than writing "revoke JWT = success".

## 14. Cookies, Browser Sessions, and Session Termination Evidence

For application sessions backed by Redis/DB, an `invalidate(sessionId)` call can end local state. However:

- Deleting cookies client-side does not block stolen cookie copies if server state remains unrevoked.
- Deleting a session on one node fails if another replica still caches it.
- Another tab/browser or device holds a separate session ID.
- API tokens can operate independently of browser sessions.
- Requests/streams started pre-revoke may continue depending on implementation.

### 14.1. Verification Chain

~~~text
Revocation requested for sessionRef S
  -> Application session store marks S invalid
  -> Replicas/cache receive invalidation
  -> Authorized safe probe using S is DENIED
  -> No new session created while identity security-blocked
  -> Outcome recorded with tested scope and timestamp
~~~

### 14.2. Never Log Raw Session IDs

Session IDs/cookies are typically **bearer credentials**. Evidence packages may keep **non-authenticating references or safe fingerprints**, keeping raw test credentials only in controlled test environments if genuinely needed; never put them in general logs.

### 14.3. Evidence for Single-Session Logout vs. All Devices

An app may revoke only the **current session**. To declare "all sessions", you need an **inventory** of scoped sessions/grants and per-client/device/target outcomes, or explicit issuer guarantees with proper verification.

## 15. RBAC, ABAC, PBAC, and Current Effective Access

Permissions can stem from **direct assignments, group memberships, nested groups, dynamic policies, resource ACLs, cloud roles, or delegated grants**.

### 15.1. Avoid Concluding from One Role Table

Example:

~~~text
Desired:
  person-1042 no longer holds FinanceApprover.

Observed direct grants:
  FinanceApprover removed.

Observed group-derived grants:
  Group FinanceManagers still contains person-1042.

Effective:
  PEP still PERMITs invoice.approve via group.
~~~

A readback inspecting only direct grants **does not prove access was revoked** if group-derived paths remain.

### 15.2. Verification Methods

- Read target **effective entitlements** if supported by APIs.
- Analyze **group/role expansion**, inherited permissions, and explicit denies.
- Inspect **ABAC attributes** (department, tenant, employment status, classification, device, time).
- Check whether the PEP loaded the new policy version or holds stale caches.
- Verify specific actions/resources via policy evaluation/PEP audits or safe probes.
- Check delegated/impersonation/access proxy paths.

### 15.3. PDP DENY Does Not Mean PEP Blocked It

The PDP may return DENY while the app ignores the result or has bypass routes. **Evidence must separate policy decisions from enforcement outcomes**; verify the target action did not run, not just a PDP log.

### 15.4. SoD and Residual Access Post-Mover

Someone moving Sales → Finance might receive the Finance role before SalesAdmin is removed, creating an SoD conflict. Mover evidence must prove **old access vanished on time, new access was properly approved, and no policy-violating overlap occurred**.

## 16. PAM/JIT and Privileged Revocation Evidence

For privileged access, an event "JIT elevation expired" or "PAM checkout closed" does not guarantee **active sessions and created permissions** were removed.

### 16.1. Layers to Check

| Subject | Required Evidence | Potential Residual Paths |
| --- | --- | --- |
| **PAM activation** | Elevation/grant state, expiry, revoke outcome | Active shell still running |
| **SSH/RDP** | Session terminate/logoff, host session inventory | Background processes, port forwarding |
| **Database admin** | DB role revoke and active connections | Connection pools/open transactions |
| **Cloud admin** | Role assignments/temporary credentials | Issued access tokens/API keys |
| **Emergency/break-glass** | Incident authorization, usage, cleanup | Credentials/factors and exceptions persist |
| **Network tunnel** | VPN/firewall/ACL state | Temporary network openings unclosed |
| **Created credentials** | Key/cert/client inventory diff | New backdoor/service principals |

### 16.2. Never Treat Session Closed as All Changes Undone

Someone created a new cloud access key during a PAM session. Upon session termination, **the new key can remain valid**. Sweep `role.grant`, credential creation, trust changes, scheduled tasks, and network exceptions, not just video/session-end events.

### 16.3. JIT Expiry Does Not Roll Back Committed Operations

Revoking privileges does not undo a completed database transaction. **Business compensation, change reviews, and forensic evidence** are needed separately for actions taken prior to expiry.

### 16.4. Break-Glass Requires Independent Post-Use Review

Emergency accounts may bypass IdP/PAM during core outages, yet require **custody logs/native audits, incident references, session/credential resecuring, temporary grant sweeps, and independent post-use reviews**. When SIEM is unavailable, sync evidence post-recovery and record `PARTIAL` if gaps exist.

## 17. Service Accounts, Robots, and Workloads: Non-Human Identity Revocation Evidence

**Non-human identities** include OAuth clients, cloud managed identities, Kubernetes ServiceAccounts, SPIFFE/SPIRE workloads, bots/RPA, CI/CD pipelines, or database service accounts. They have lifecycles independent of HR personnel.

| Type | Objects to Remove | Evidence |
| --- | --- | --- |
| **OAuth client** | Client secrets/private keys, registration, grants | Issuer state, failed token issuance, API enforcement |
| **Cloud workload identity** | Principal, roles, federated trust bindings | Cloud IAM readback, API decisions |
| **Kubernetes ServiceAccount** | ServiceAccount/RBAC, external identity trusts | K8s API readback and cloud role/grant readback |
| **SPIFFE/SPIRE** | Registrations/trust, SVID issuance | Registry/CA state and peer-auth checks |
| **Robot/RPA** | ERP account, vault permissions, active jobs | Orchestrator job state, target account/roles, sessions |
| **DB service account** | DB roles/logins/credentials, active connections | DB role/session inventory |
| **CI/CD principal** | Repository/environment trust, cloud roles | CI identity + external IAM readback |
| **Legacy API key** | Keys across multiple targets | Target inventory and valid/denied-use evidence |

### 17.1. Owner Leaver Differs from Service Retirement

Technical owner leaves while `billing-sync-prod` continues serving business operations. Evidence must separate:

- **Human Leaver:** former owner loses vault, CI/CD, cloud trust, and OAuth client registration rights.
- **Ownership transfer:** new person/team accountable for operations and credential rotation.
- **Credential custody:** secrets the former owner could view/mint are assessed and handled per risk.
- **Workload legitimacy:** principal retains valid purpose, targets, and entitlements.
- **Future retirement:** plan to revoke principal/trust/roles/credentials when service need genuinely ends.

Never delete production services solely because an owner departed, nor keep an **orphaned privileged principal** unowned.

### 17.2. Old Tokens and Disabled Clients

When an OAuth client is disabled, prior access JWTs may still be accepted by APIs until `exp` without current-state checks. `client.disabled` proves only registration/new-token issuance status at the issuer in scope; concluding APIs reject tokens requires **resource enforcement evidence**.

### 17.3. Stopping a Robot Job Is Not Revoking Its Account

Robot stops scheduling on the orchestrator yet its ERP password remains valid. Retirement evidence must cover **job disabled, secrets/grants revoked, session termination, target user inactive, role readback, and alternate access cleanup**.

## 18. Joiner: Evidence When Cancelling Identities and Early Grants

**Joiner** normally covers granting access, yet immediate revocation is sometimes required: candidate declines offer, preboarding halts, wrong account provisioned, or approval withdrawn.

### 18.1. Scenario

~~~text
12/01 08:00: employee scheduled to start.
11/25 14:00: HRIS creates PENDING_START.
11/26 09:00: IGA creates preboarding account.
11/27 10:00: HRIS emits StartCancelled.
11/27 10:05: IdP disables preboarding account.
11/27 10:06: Preboarding SaaS still holds default group.
~~~

### 18.2. Required Records

1. **StartCancelled event** from HRIS with relationship ID and timestamp.
2. Inventory of provisioned **preboarding accounts, groups, sessions, and temporary credentials**.
3. Commands and target outcomes across IdP/SCIM/applications.
4. Account/role readback and appropriate session/grant verification.
5. Verification that **pending jobs** do not re-create accounts or permissions post-cancel.
6. Owned exceptions for unverified targets, retaining audits per retention policy.

### 18.3. "No Early Permissions Granted" Is a Time-Range Claim

Not seeing production roles in one snapshot **does not prove the role never existed**. Entitlement history, policy gate checks, event timelines, and sufficiently covered logs are required to draw a sound conclusion.

### 18.4. Rehire Must Not Reopen Old Tokens

When someone returns, identityId may remain stable yet represent a **new relationship**. Old evidence stays intact, and new access requires new basis/approvals; never restore past sessions or roles merely due to matching usernames.

## 19. Mover: Evidence of Removing Old Access and Avoiding Privilege Creep

**Mover** can change department, manager, project, tenant, or responsibilities. Some permissions must be revoked, some kept, and new ones may require approval.

### 19.1. Sales → Finance Example

~~~text
Before:
  SalesAdmin = granted via role Sales
  CorporateMail = baseline entitlement
  FinanceReader = absent

After Mover effective:
  SalesAdmin must be removed
  CorporateMail remains
  FinanceReader only after resource approval
~~~

### 19.2. Evidence Chain

- HRIS/IGA Mover event with **relationship/source version/effectiveAt**.
- **Before/after** desired entitlement diff, role sources, and SoD results.
- Decisions to revoke `SalesAdmin`, keep common rights, and require new approval.
- Target role/group readback, including **inherited/group-derived permissions**.
- Whether old JWTs/sessions or delegated grants retain Sales access.
- FinanceReader provisioning result (if valid) and target verification.
- Evidence of no **SoD conflicts from temporarily holding both old and new rights**.
- Reconciliation and residual remediation if needed.

### 19.3. Not Every Remaining Permission Is Drift

An entitlement might come from both a **departmental role and a project approval**. When Mover removes the departmental source, if the project approval stays valid, the role may remain. Inspect **grant provenance**, rather than blindly removing any surviving role.

### 19.4. Stale JWT Role Claims

IdP removed the Sales group yet a pre-Mover JWT retains old claims. Evidence must measure **PEP behavior/cache window**; group removal timestamp alone does not prove APIs are DENYING.

### 19.5. Cross-Tenant Mover

Evidence is needed per tenant and relationship. An email existing in tenant-a and tenant-b does not mean revoking in A handled permissions in B.

## 20. Leaver: Comprehensive Access Termination Dossier

Leaver is a multi-target problem with clear effective timestamps and SLAs.

~~~mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS
    participant IAM as IGA / Revocation coordinator
    participant IDP as IdP
    participant SaaS as SaaS / SCIM
    participant PAM as PAM / VPN
    participant REC as Evidence / Reconciliation
    HR->>IAM: RelationshipEnded with effectiveAt
    IAM->>IAM: Validate authority and identity version
    IAM->>REC: Store decision and required no-access scope
    par IdP
        IAM->>IDP: Disable login and revoke sessions/grants
        IDP-->>REC: Ack + readback
    and SaaS
        IAM->>SaaS: Deactivate / remove entitlements
        SaaS-->>REC: Ack + readback
    and Privileged
        IAM->>PAM: Revoke JIT and terminate sessions
        PAM-->>REC: Target outcomes
    end
    REC->>REC: Compare desired, observed and effective state
    REC-->>IAM: VERIFIED / PARTIAL / UNKNOWN
~~~

### 20.1. Execution Paths to Check

- Block **new sign-ins** at IdP and targets.
- Block **new sessions/grants** post-effectiveAt.
- Revoke roles/entitlements across SaaS, directories, cloud, and local systems.
- Terminate privileged PAM/VPN/SSH/DB sessions per capability.
- Block access tokens or bound residual token windows at the PEP.
- Sweep delegated access, devices, and previously linked robot/service credentials.
- Reconcile target accounts and exceptions.

Independent commands can run safely in parallel, yet **the evidence chain must still record each individual outcome**.

### 20.2. When Events Arrive Late

If HRIS Leaver takes effect at 18:00 yet IAM receives it at 18:12:

- Preserve `effectiveAt` and `ingestedAt` without overwriting.
- Sweep **PEP PERMITs, token issuance, session creation, and role changes** during the lag window.
- Record the earliest detected denial across sensitive systems.
- Open exceptions/incidents if post-effective-time access is unacceptable.
- Never compute zero latency starting from when IAM learned of the event.

### 20.3. Partial Must Never Be Painted Green

~~~text
HRIS relationship: ENDED
IdP account: DISABLED
Refresh grants: REVOKED
Finance SaaS account: DISABLED
Finance SaaS existing session: UNKNOWN
PAM session: TERMINATED
Cloud API key: RESIDUAL

Overall: PARTIAL / HIGH-RISK EXCEPTION
~~~

If SaaS lacks a session termination API, record **NOT_SUPPORTED**, compensating controls, owner, expiry, and conclusion limits. Never write `ALL_ACCESS_REVOKED`.

## 21. Access Recertification: From Reviewer Decision to Target Verification

A recertification campaign outputs **KEEP, REVOKE, ESCALATE** decisions for assigned entitlements.

~~~text
ReviewItemAssigned
  -> Reviewer decision REVOKE
  -> Decision stored with approval, scope and policy
  -> Remediation command issued
  -> Target role removed
  -> Target observed entitlement absent
  -> Effective access check when warranted
  -> Review item closed or exception documented
~~~

### 21.1. Reviewer Authority Evidence

If a reviewer became Mover/Leaver, record **assignment/reassignment/delegation**, reviewer role at decision time, policy version, and authority. Never attribute actual decisions to a prior reviewer.

### 21.2. KEEP Decisions Do Not Override Security Policies

A reviewer KEEPing an entitlement does not legitimize SoD conflicts or out-of-item permissions. Policy evaluation and resource owner authorization are still required.

### 21.3. Backlog Evidence

If a REVOKE decision exists yet SCIM failed to remove the role for days, that is a **remediation backlog**. Evidence requires owner, SLA, target status, retries, and risk, not just a "Done" ticket.

## 22. Methods for Verifying Access Was Revoked

Not every system permits an **active probe** using old credentials/sessions. Select methods based on risk and authorization.

### 22.1. Target Readback

Read **accounts, groups, roles, keys, sessions, and trust bindings** via approved native APIs.

**Strength:** observes real state without executing sensitive transactions.

**Limitation:** inherited roles, local sessions, issued access tokens, and PEP caches may not be reflected in admin APIs.

### 22.2. Policy Simulation / What-If

Use official tools to query whether principal/action/resource would be PERMITTED under active policy. Causes no business side effects, yet **may differ from runtime enforcement** if gateways/PEPs/apps hold extra logic or caches.

### 22.3. Safe Authorization Probe

A **controlled probe** using authorized test fixtures/sessions and read-only/non-destructive endpoints to verify outcomes.

- Test only with **proper authority and safe data**, never arbitrarily replaying stolen tokens or departed users' real credentials.
- Pick resources/actions representing the revoked access and known-good test conditions.
- Record audience, client, tenant, timestamp, expected denial reason, and policy/PEP reference.
- Distinguish **401 invalid token, 403 policy deny, 404 masking, non-existent resource, and network timeout**.
- Never run real destructive actions merely to prove access is gone.
- When active probes are impossible, record **assurance limitations** and rely on readback/native audits per accepted policy.

### 22.4. Native Enforcement Logs

PEP/audit logs prove how **specific requests** were handled. Seeing no PERMIT requests post-revoke does not itself prove **PERMIT is impossible**.

### 22.5. Session Inventory

For PAM/VPN/SSH/RDP/DB, inspect **active connections, processes, and session termination results**, while still sweeping credentials issued for other sessions separately.

### 22.6. Comparing Methods

| Method | Supported Claim | Limitations |
| --- | --- | --- |
| Target readback | Account/role/key changed per snapshot | Active tokens/sessions uncertain |
| Issuer grant status | Cannot mint new tokens via revoked grant | Old JWTs may still PERMIT |
| PDP evaluation | Policy returns DENY in checked scope | Enforcing PEP may differ |
| Safe PEP probe | Tested path DENIED | Does not cover all paths |
| Native audit | Real action blocked or session ended | Does not prove all timestamps |
| Independent reconciliation | Desired/observed/effective match per sources | Depends on freshness and scope |
| Hash/integrity manifest | Stored artifacts unchanged per check mechanism | Does not prove capture completeness |

## 23. Scope Coverage and Limits of Negative Proof

A `VERIFIED_DENIED` dossier must specify **principal, target, tenant, client/session/token, action/resource, path, time, method, verifier, and coverage**.

### 23.1. One DENY Does Not Suffice for All Access

API `invoice.read` returning 403 does not prove `payment.approve`, database admin, cloud console, tenant-b, or another session/refresh family lost access.

### 23.2. 404 Is Not Necessarily DENY

Many APIs return 404 to **mask resource existence**. If tests hit a non-existent resource, 404 can appear even while the token still holds access. Target PEP reasons or known-existing synthetic fixtures are required.

### 23.3. Indirect Grant Evidence

Direct role removed yet inherited/group-derived grants persist. Readbacks should cover **effective permissions**, or compute access via group closure, ABAC attributes, policy versions, and ACLs.

### 23.4. Do Not Turn Tests into Incidents

Testing data deletion, fund transfers, or policy changes in production requires **simulators, dry-runs, synthetic environments, or authorized native evidence**, never running real dangerous commands.

### 23.5. Access Denied in a Snapshot Is Not a Perpetual Guarantee

An admin can re-grant a role after the dossier closes. Evidence remains valid **for the tested time and conditions**, requiring monitoring and recertification to catch regrants.

## 24. Partial Failure, Eventual Consistency, and Race Conditions

IAM often spans brokers, IdPs, SaaS, gateways, regions, and caches. **A command accepted at the control plane does not take immediate effect at the data plane.**

### 24.1. Failure Modes and Corresponding Evidence

| Failure Mode | Symptom | Handling/Evidence |
| --- | --- | --- |
| **SCIM timeout** | Unknown if target processed | UNKNOWN, idempotent retry + readback |
| **Event delayed** | Leaver arrives post-effectiveAt | Record lateness, review exposure window |
| **Duplicate command** | Revoke request sent multiple times | Stable event/command IDs and outcome correlation |
| **Out-of-order event** | Mover arrives after Leaver | Monotonic relationship/source version |
| **Stale JWT** | PEP still PERMITs | Denylist/epoch/TTL, record residual window |
| **Cross-region lag** | Region A denies, B still permits | Check per-region coverage, cache invalidation |
| **Session recreation** | Async login creates new session post-revoke | Block new issuance via lifecycle guard |
| **Unsupported API** | SaaS lacks session termination | NOT_SUPPORTED + compensating controls |
| **Audit outage** | Missing native/SIEM logs for a period | Evidence gap, source recovery |
| **Wrong identity link** | Wrongly revokes or misses target account | Mapping conflict and remediation |
| **Manual regrant** | Admin re-assigns role post-removal | Alert, authority review |
| **Alternate key** | Password rotated yet another API key remains | Credential inventory and target verification |

### 24.2. New-Session Creation Race

~~~text
18:00  Leaver revocation begins
18:01  Coordinator lists sessions S1, S2
18:02  Pending login task creates session S3
18:03  Coordinator deletes S1 and S2
18:04  S3 still permits access
~~~

Evidence of "deleted all sessions in 18:01 snapshot" **does not prove** zero sessions exist at 18:04. **Block new logins/token issuance** using current lifecycle/security epochs and inspect new sessions post-revocation.

### 24.3. Never Guess Exact Enforcement Time from Two Timestamps

If `APPLIED at 18:00:05` and probe at 18:00:09 returns DENY, you can prove **DENY was observed at 18:00:09**. You do not necessarily know the exact second the PEP began blocking without finer-grained audits.

### 24.4. Retries Must Not Resurrect Access

An old Joiner event might arrive late post-Leaver. All **grants** need current-state, version, and policy guards, not just ID deduplication. When stale actions appear, audit and block re-granting.

## 25. Architecture for Collecting Revocation Evidence

~~~mermaid
flowchart LR
    HR["HRIS / Identity registry"] --> GOV["IGA / revocation policy"]
    SEC["Security / Access review"] --> GOV
    GOV --> OUT["Durable revocation outbox"]
    OUT --> DIS["Authorized connectors / service identities"]
    DIS --> IDP["IdP / directory / issuer"]
    DIS --> TGT["SCIM / SaaS / cloud / PAM"]
    IDP --> NAT["Native logs / readback"]
    TGT --> NAT
    NAT --> VER["Independent verifier"]
    GOV --> VER
    VER --> STATE["Desired vs observed vs effective"]
    STATE --> EVD["Protected evidence store + manifest"]
    STATE --> EX["Exception + SOC/remediation"]
    EX --> VER
~~~

### 25.1. Separating Executor and Verifier

- **Trigger source:** HRIS/security/resource owner authorized to emit business events.
- **Coordinator:** establishes identity, scope, policy, effectiveAt, and commands.
- **Connector executor:** acts only on authorized targets and roles.
- **Evidence collector:** reads native state/audits without default rights to re-grant access.
- **Verifier:** evaluates coverage, consistency, effective outcomes, and exceptions.
- **Auditor:** views role-appropriate evidence without silently editing stored records.

Separating **executor** and **verifier** mitigates the risk of "actors self-reporting they deleted their own permissions", especially for high privileges.

### 25.2. SIEM Should Not Be the Sole Source

SIEM may receive logs late or lose segments on collector errors. Retain **native source references, readback API evidence, collector health, offsets, and gap alerts** per risk. Never use "no PERMIT seen in SIEM" as proof of zero remaining access.

### 25.3. Causal Traceability

~~~text
HRIS event / access review decision
  -> revocationId
  -> connector command ID
  -> target operation ID
  -> target native audit or readback
  -> verifier result ID
  -> evidence manifest ID
  -> exception/closure ID
~~~

`correlationId` groups a workflow, while `causationId` identifies the command or event triggering the next step. Neither proves access changed on its own, yet lets auditors **trace back to sources**.

### 25.4. Evidence Store Outages

When the evidence store is unavailable, use **durable buffering** or protected write paths if architecture permits. Never process sensitive revocations and mark VERIFIED if outcomes were totally lost. Upon recovery, verify ingestion completeness and record gaps.

## 26. Transactional Outbox, Idempotency, and Versioning

An IGA service updates desired state and must send commands to targets. If DB commits yet broker publish fails, workflows can lose revocation requests. **Transactional outbox** is a pattern worth considering.

~~~text
Local DB transaction:
  desired entitlement -> REVOKE_PENDING
  outbox append command with stable commandId
Commit

Dispatcher:
  deliver with controlled retry

Target:
  apply role/account/session change or report error

Verifier:
  read back target; test effective access where appropriate
  persist evidence and exception state
~~~

### 26.1. What Does Outbox Solve?

Outbox synchronizes **state changes and message emission intent within a local transaction**. It does **not** turn SCIM/SaaS/IdP APIs into a distributed transaction or guarantee exactly-once external side effects.

### 26.2. Idempotency in Revocation

A timed-out SCIM PATCH might have already applied. Safe retries require **command IDs, target IDs, desired final state, scope, and state readback**. Never re-create a role to "reset the account to pre-revoke state" just because a response was ambiguous.

### 26.3. Version Guards

~~~text
v41: ACTIVE, role Sales
v42: MOVER to Finance
v43: LEAVER effective

Delayed v42 grant:
  must not re-enable access after v43
~~~

Every **new grant** command must check current authoritative state. Revoke commands must also verify tenant/relationship and prevent old events from harming newly rehired relationships.

### 26.4. Broker ACK Is Not Proof of Target Deletion

An outbox event acknowledged by the broker proves **delivery progress**, not `APPLIED` or `VERIFIED_DENIED`. Closure requires target-source results or approved verification methods.

## 27. Integrity, Provenance, and Chain of Custody

Audit evidence must **detect unauthorized modification/deletion** and trace cleanly to target sources.

### 27.1. Protective Layers

- **Structured audit events:** source, schema, timestamp, correlation, result.
- **Authenticated transport:** TLS/mTLS, tokens/signatures per design.
- **Least privilege:** admins authorized to revoke lack permissions to delete logs.
- **Tamper-evident/append-only storage:** versioning and integrity manifests.
- **Source capture:** store native source/event references, normalized records, and provenance.
- **Monitoring:** collector heartbeats, delivery gaps, outbox backlogs, retention policy edits.
- **Cryptographic safeguards:** checksums, digital signatures, or hash chains per risk.
- **Access audits:** who viewed/exported/redacted evidence.
- **Independent reviews:** reconcile IAM events against actual target states.

### 27.2. Hashes Do Not Prove Completeness

A hash confirms the current artifact matches what was recorded at a point in time. Yet if **an API action was never logged**, the hash chain remains valid. **Sequence gap checks, native activity readbacks, heartbeats, monitoring, and independent sources** are needed.

### 27.3. Chain of Custody

When evidence enters stringent investigations or audits, record:

1. Artifact originating source.
2. Collecting actor/system and granted permissions.
3. Capture timestamp and scope.
4. Original format/schema, all transformations or redactions.
5. Integrity digest/signature and trust key reference.
6. Storage location, encryption, access controls, and retention.
7. Required access/transfer history.
8. Reviewer, conclusion, and supporting evidence refs.

Store only **references to controlled artifacts**, never embedding raw tokens or sensitive HR documents in every event.

### 27.4. During SIEM Outages

Collect native IdP/SaaS/PAM logs post-recovery and append a protected incident journal. Yet if an unrecoverable logging gap occurred, record **EVIDENCE_GAP / PARTIAL** instead of reconstructing events as if directly observed.

### 27.5. Valid Signatures Do Not Guarantee Truthful Events

If a producer's credentials are compromised, an attacker can emit validly signed yet false events. Pair authentication with **authority, semantic validation, source states, and reconciliation**.

## 28. Privacy, Retention, and Evidence Sharing Limits

Revocation evidence can hold **employment statuses, identity info, sensitive roles, device/network metadata, session refs, and action audits**.

### 28.1. Data Minimization

Keep only fields genuinely needed to prove **decision, scope, target outcome, and verification**. Exclude from routine logs:

- Passwords, OTPs, TOTP seeds, passkeys/private keys.
- Raw OAuth access/refresh tokens, session cookies, reusable assertions.
- ID documents, biometric images, or unneeded HR case details.
- Invoice contents/customer data where resource references suffice.
- Key material, secret values, or recovery codes.

### 28.2. Role-Based Evidence Access

| Viewer | Should View |
| --- | --- |
| **IAM operator** | Workflow status, sanitized target outcomes |
| **Security responder** | Incident-required evidence per permissions |
| **Resource owner** | Permissions/resources within assigned tenants |
| **Auditor** | Decisions, outcomes, integrity manifests, exceptions |
| **Privacy/legal** | Retention, redaction, and legal hold where applicable |
| **General developer** | Metrics/synthetic data, no PII by default |

### 28.3. Do Not Treat Pseudonyms as Anonymous

`person-1042` links back to an individual in the identity registry. Token fingerprints can be linkable. They remain data needing protection by purpose and access controls.

### 28.4. Policy-Driven Retention

There is no single day count across all jurisdictions and evidence types. Follow **purpose, classification, policy, applicable legal obligations, legal hold, and deletion workflows**.

### 28.5. Redaction Preserves Provenance

When sharing PII-redacted copies, label them **redacted copy**, keep originals in authorized stores while within retention, and log who redacted, when, and why when process requires.

## 29. Reconciliation: Desired, Observed, and Effective State

**Reconciliation** links IAM commands with actual account, permission, and session states.

### 29.1. Three Data Layers

~~~text
DESIRED:
  person-1042 has no SalesAdmin per employment-A.
  No privileged sessions after effectiveAt.

OBSERVED:
  Direct SalesAdmin grant absent in CRM.
  Group-derived SalesAdmin still present.
  VPN session ACTIVE.
  Legacy client key still enabled.

EFFECTIVE:
  Sales API still PERMITs approval via inherited role.
  VPN still provides access.
  Client key can still mint tokens.
~~~

### 29.2. Drift Codes

| Code | Meaning | Verification Source |
| --- | --- | --- |
| **EXTRA_ENTITLEMENT** | Role exceeds desired | Target effective permissions |
| **STALE_SESSION** | Session remains post-revoke | Session store/PEP |
| **TOKEN_RESIDUAL** | JWT/opaque token still PERMITs | API enforcement |
| **CREDENTIAL_RESIDUAL** | Key/secret still valid | Issuer/vault/target inventory |
| **PRIVILEGED_RESIDUAL** | PAM/cloud admin remains | PAM, cloud grants, targets |
| **ORPHAN_ACCOUNT** | Account lacks owner/relationship | Registry + targets |
| **DELEGATION_RESIDUAL** | Token acting for old user remains | Grant/actor readback |
| **NETWORK_PATH_RESIDUAL** | Tunnel, ACL, or VPN still open | Network/host audits |
| **TARGET_UNAVAILABLE** | Cannot retrieve observed state | Exceptions, retries |
| **EVIDENCE_GAP** | Missing source/assurance | Provenance and gap records |
| **VERSION_CONFLICT** | Snapshot timestamp mismatch | Source versions/timestamps |
| **WRONG_SCOPE** | Revoked in wrong tenant | Identity-link verification |

### 29.3. Reconciliation Must Not Auto-Grant Roles to "Fix Drift"

If a permission is missing at a target, verify **approval/authority/SoD/current lifecycle** before re-granting. Never auto-grant wildcard admin to make dashboards green.

### 29.4. `UNKNOWN` Is Not `NO_ACCESS`

A connector failing to read roles due to network errors **does not prove roles are absent**. Mark `UNKNOWN` with owner, deadline, and risk mitigation.

### 29.5. Regrants Post-Closure

If an admin re-grants access after a dossier became VERIFIED, historical evidence remains accurate **for the tested time and scope**, yet monitoring must emit new events detecting unauthorized regrants.

## 30. Closure Conditions for a Revocation Dossier

A closure policy must have **measurable definitions**.

~~~text
IF
  authoritative trigger and scope verified
  AND required target outcomes recorded
  AND current identity / relationship state checked
  AND target roles/accounts/sessions/credentials removed
  AND effective-denial requirements satisfied in covered scope
  AND exceptions and limitations explicitly tracked
  AND audit integrity / retention requirements satisfied
THEN
  CLOSED_VERIFIED for covered scope
ELSE
  PARTIAL / UNKNOWN / EXCEPTION with accountable owner
~~~

### 30.1. Avoid Requiring Dangerous Probes

If a target forbids active probes, dossiers can close at an appropriate assurance tier based on **native readbacks + policy/PEP contracts + target evidence**, while **clearly disclosing the lack of direct effective-use tests**.

### 30.2. Per-Target Closure

One revocation has multiple target outcomes, each with its own verdict. Overall status is VERIFIED only when all **mandatory** targets/scopes pass; never drop unfinished targets from the denominator.

### 30.3. Accepting Exceptions Differs from Proving Zero Access

`EXCEPTION_ACCEPTED` carries risk acceptance/compensating controls, not `VERIFIED_DENIED`. Record reviewer, scope, expiry, owner, and resolution plan.

### 30.4. Sessions and Keys Can Outlive Grants

Closure checks must evaluate **issued access tokens, active sessions, alternate keys, delegated grants, and role inheritance** per threat model, not just current group lists.

## 31. Java: Evidence Modeling with Immutable Records

A Java IAM system can define **RevocationEvidence** as strongly typed data linking decisions, targets, and outcomes. The example below illustrates design, **not a complete ready-to-build library**.

~~~java
// Educational model: package/imports omitted.
enum RevocationStage {
    DECIDED, REQUESTED, SENT, ACKNOWLEDGED,
    APPLIED, OBSERVED, VERIFIED_DENIED,
    PARTIAL, UNKNOWN, FAILED, NOT_SUPPORTED
}

record SubjectScope(
    String identityId,
    String relationshipId,
    String principalType,
    String tenantId,
    String targetSystemId,
    String targetAccountRef,
    String entitlementRef
) {}

record EvidenceReference(
    String evidenceId,
    String sourceSystem,
    String captureMethod,
    String digestReference,
    Instant capturedAt
) {}

record RevocationEvidence(
    String revocationId,
    String sourceEventRef,
    String reasonCode,
    SubjectScope scope,
    String authorizedInitiatorRef,
    String policyVersion,
    Instant effectiveAt,
    Instant recordedAt,
    RevocationStage stage,
    String verificationMethod,
    String verifiedByRef,
    List<EvidenceReference> evidenceRefs,
    String exceptionRef
) {}
~~~

### 31.1. DTOs Do Not Enforce Authority

Records can hold self-asserted actors or `stage=VERIFIED_DENIED` lacking evidence. Require **authenticated sources, schema/semantic validation, authority checks, state guards, and audits**.

### 31.2. State Transitions Must Be Guarded

For example, block transitioning:

- REQUESTED → VERIFIED_DENIED without valid target outcomes/verification.
- UNKNOWN → VERIFIED_DENIED merely because retries were queued.
- FAILED → APPLIED merely because a support ticket reads "resolved" without reading the target.
- VERIFIED_DENIED on **one target** to VERIFIED for **the entire identity** without coverage.

### 31.3. Never Store Secrets in evidenceRef

`digestReference` or `evidenceId` is never a raw token, password, or private key. Real artifacts reside in a **secured evidence store** with separate ACLs/retention.

## 32. Java/Spring: Coordinator Persisting Commands and Outbox

A coordinator can persist decisions and commands in one transaction, then hand off work to connectors.

~~~java
// PSEUDOCODE: types/repositories are illustrative.
@Service
class RevocationCoordinator {

    private final IdentityRegistry identities;
    private final RevocationRepository revocations;
    private final CommandOutbox outbox;
    private final AuthorityPolicy authority;

    @Transactional
    public String requestRevocation(
            VerifiedLifecycleEvent event,
            AuthenticatedActor caller) {

        authority.requireCanRevoke(caller, event);

        IdentityRecord identity = identities.current(
            event.identityId(), event.relationshipId());

        if (!identity.matchesTenant(event.tenantId())) {
            throw new IllegalArgumentException("Wrong tenant");
        }

        if (event.sourceVersion() < identity.sourceVersion()) {
            throw new IllegalStateException("Stale lifecycle event");
        }

        RevocationJob job = revocations.createIdempotently(
            event.id(),
            identity.id(),
            event.scope(),
            event.effectiveAt()
        );

        for (TargetScope target : job.targetsToRevoke()) {
            outbox.appendRevokeCommand(
                job.id(), target.id(), job.sourceVersion());
        }

        return job.id();
    }
}
~~~

### 32.1. What Needs Completing in Production?

- Distinguish **current state/relationship** and future-dated effectiveAt events.
- Block new grants/logins per policy on Leavers/security blocks.
- Unique constraints preventing duplicate jobs from duplicate events.
- Target command authorization, tenant-scoped connector identities.
- Source version checks that do not mistakenly skip late events needing exposure handling.
- Transactional outbox, retries, and poison-message handling.
- Never return `COMPLETE` merely because `requestRevocation` succeeded.

### 32.2. Target Evidence Does Not Exist Yet

After the transaction commits, the coordinator only holds **REQUESTED / COMMAND_QUEUED**. Reaching VERIFIED requires running independent collectors and verifiers.

## 33. Java: Verifier Reconciling Target State and Evidence

~~~java
// PSEUDOCODE: API, stores, and result types defined by the system.
@Service
class RevocationVerifier {

    private final TargetStateReader targetReader;
    private final AuthorizationPolicyEvaluator evaluator;
    private final EvidenceStore evidenceStore;
    private final ExceptionRegistry exceptions;

    public VerificationResult verify(RevocationJob job, TargetScope target) {
        TargetSnapshot snapshot = targetReader.readCurrent(target);

        if (snapshot.isUnavailable() || snapshot.isStale()) {
            exceptions.openOrUpdate(
                job.id(), target.id(), "TARGET_STATE_UNKNOWN"
            );
            return VerificationResult.unknown();
        }

        if (snapshot.hasTargetedEntitlement()) {
            exceptions.openOrUpdate(
                job.id(), target.id(), "RESIDUAL_ENTITLEMENT"
            );
            return VerificationResult.partial();
        }

        // Policy evaluation can strengthen but may not replace
        // runtime enforcement evidence for higher-risk targets.
        PolicyResult policyResult =
            evaluator.evaluateExpectedDeny(job.scope(), snapshot);

        if (!policyResult.isDeny()) {
            return VerificationResult.partial();
        }

        EvidenceReference ref = evidenceStore.persistValidated(
            job.id(), target.id(), snapshot, policyResult
        );

        return VerificationResult.observedRemoved(
            ref, "READBACK_PLUS_POLICY_CHECK"
        );
    }
}
~~~

**Important:** `observedRemoved` in the example reflects **permission absent in readback and policy returning DENY**. It **is not equivalent to `VERIFIED_DENIED` at runtime PEP**. Concluding that requires native PEP evidence or an approved access probe, paired with defined scope/coverage.

### 33.1. Common Mistakes

- Verifier reads the target **before commands apply**, falsely recording permanent failure.
- Readback returns stale cache without recording snapshot freshness.
- Reading direct grants only, missing nested groups/ABAC.
- Testing resource using admin permissions and getting PERMIT even after user revocation.
- Treating `401` caused by network/API failure as revoked.
- Using a synthetic principal mismatching the revoked credential.
- Saving raw tokens in test harness logs.
- Recording `VERIFIED` from policy simulation alone without disclosing limits.

### 33.2. Evidence Is an Object, Not Just a Boolean

A minimal result needs **method, expected vs. actual, source/authority, test scope, capturedAt, verifier identity, target version, and evidence reference**. A Boolean `revoked=true` lacking provenance is hard to defend in audits.

## 34. SQL Checking Revocation Dossier Completeness

Examples use **PostgreSQL-style SQL** on normalized tables with appropriate access permissions:

- `revocation_target(revocation_id, target_id, required, effective_at)` – targets needing revocation per scope.
- `revocation_evidence(revocation_id, target_id, evidence_type, result, verified_at, evidence_ref)` – persisted verification outcomes.
- `observed_entitlement(identity_id, tenant_id, target_id, entitlement_id, snapshot_at)` – target state.
- `desired_entitlement(identity_id, tenant_id, target_id, entitlement_id, snapshot_at)` – policy-valid permissions.

Table/column names are **illustrative**, not a product schema.

### 34.1. Finding Required Targets Missing Verification

~~~sql
SELECT
    t.revocation_id,
    t.target_id,
    t.effective_at,
    MAX(e.verified_at) AS last_verified_at
FROM revocation_target AS t
LEFT JOIN revocation_evidence AS e
    ON e.revocation_id = t.revocation_id
   AND e.target_id = t.target_id
   AND e.result = 'VERIFIED_DENIED'
WHERE t.required = TRUE
GROUP BY
    t.revocation_id,
    t.target_id,
    t.effective_at
HAVING COUNT(e.evidence_ref) = 0;
~~~

**Limitation:** this query only finds missing `VERIFIED_DENIED` records; it does not prove existing records are reliable or have sufficient test coverage. Production must consider **scope, evidence freshness, method, source integrity, and exceptions**.

### 34.2. Detecting Observed Access Exceeding Desired

~~~sql
SELECT
    o.identity_id,
    o.tenant_id,
    o.target_id,
    o.entitlement_id,
    o.snapshot_at
FROM observed_entitlement AS o
LEFT JOIN desired_entitlement AS d
    ON d.identity_id = o.identity_id
   AND d.tenant_id = o.tenant_id
   AND d.target_id = o.target_id
   AND d.entitlement_id = o.entitlement_id
WHERE d.identity_id IS NULL;
~~~

This is an **EXTRA_ENTITLEMENT** reconciliation pattern. Production must handle **snapshot versions, time-bound validity, multiple relationships, nested groups, ABAC, deny policies, target account mappings, and propagation windows**. Never blindly revoke all returned rows before risk/authority checks.

### 34.3. Calculating Time from effectiveAt to verifiedAt

~~~sql
SELECT
    t.revocation_id,
    t.target_id,
    EXTRACT(
        EPOCH FROM (MIN(e.verified_at) - t.effective_at)
    ) AS effective_to_verified_seconds
FROM revocation_target AS t
JOIN revocation_evidence AS e
    ON e.revocation_id = t.revocation_id
   AND e.target_id = t.target_id
   AND e.result = 'VERIFIED_DENIED'
WHERE t.required = TRUE
  AND e.verified_at IS NOT NULL
GROUP BY
    t.revocation_id,
    t.target_id,
    t.effective_at;
~~~

Time until first **verified observation** differs from when access actually ceased working without continuous auditing. Never treat targets lacking `verifiedAt` as 0 seconds; they are **unmeasured**, and must be reported in coverage/UNKNOWN.

### 34.4. Do Not Let BI Dashboards Decide Revocations

Analytics tables may lag and hold unverified data. IGA executing grants/revocations must rely on **authoritative identity states, approvals/policies, and target connectors**; SQL helps **detect drift or missing evidence**, never auto-granting permissions merely because a query returned MISSING.

## 35. Case Study A: Leaver with SCIM 200 Yet Active ERP Session

### 35.1. Context

An enterprise uses HRIS, IdP SSO, ERP SaaS, an API gateway, and VPN. A contractor's contract ends at **18:00**, holding a web ERP session and unexpired API access token.

### 35.2. Event Sequence

~~~text
17:30  HRIS records termination with effectiveAt 18:00
18:00  IAM computes no access for employment-A
18:00  IdP blocks new login
18:01  SCIM PATCH active=false -> 200
18:02  SaaS readback active=false
18:03  Existing browser session still PERMITS invoice.read
18:04  Reconciliation emits RESIDUAL_SESSION
18:05  SaaS session termination initiated
18:07  ERP PEP DENIES tested invoice.read
18:09  VPN connection termination verified
~~~

### 35.3. Valid Evidence Package

| Milestone | Evidence |
| --- | --- |
| HR event | RelationshipId, effectiveAt, source version |
| IAM decision | Policy `Leaver`, target scopes, command IDs |
| IdP | Account disable and session/grant results |
| SCIM | Operation ID, HTTP outcome, and native state |
| Residual detected | ERP PERMIT after effectiveAt, audit reference |
| Remediation | SaaS session termination command |
| Verification | ERP DENY test at 18:07 and scope |
| VPN | Connection termination readback |
| Closure | Target coverage, exposure window review, exceptions |

### 35.4. Accurate Conclusion

Cannot write "revocation completed at 18:01" just because SCIM succeeded. Evidence proves ERP remained accessible at 18:03; **at least the residual exposure window must be evaluated**. You can state ERP was observed DENYING in the 18:07 test, with limitations regarding other sessions/paths.

### 35.5. Lesson Learned

Important evidence is sometimes an **unexpected PERMIT result**, not just a string of success responses. Never delete failed events to polish reports.

## 36. Case Study B: Mover and JWT Retaining Old Roles

### 36.1. Context

Employee A transfers Sales → Finance at 09:15. A JWT access token issued at 09:00 contains `SalesAdmin`, expiring at 10:00. IdP updates the group at 09:16.

### 36.2. Control Plane and Data Plane Diverge

~~~text
09:15 HRIS Mover effective.
09:16 IGA removes SalesAdmin from group.
09:17 CRM API accepts old JWT SalesAdmin.
09:19 PEP current-entitlement check deployed/updated.
09:20 CRM API denies sales.discount.approve with old JWT.
~~~

### 36.3. Evidence to Preserve

- Mover event, policy mapping, and approval scope.
- Group removal readback at IdP.
- Token issuer/audience/scopes/exp **as safe metadata**, never logging raw JWTs.
- PEP PERMIT at 09:17 proving the risk window.
- PEP DENY at 09:20 and policy version.
- Evidence that Finance entitlements were granted only post-approval without SoD violations.

### 36.4. Lesson Learned

`RoleRemoved` does not prove `EffectiveAccessDenied` when token claims or caches are stale. Completion time must rely on **observable enforcement**, not just commit metadata.

## 37. Case Study C: Emergency Admin, PAM, and Residual Access

### 37.1. Context

An SSO outage led ops to use a **break-glass account** to recover cloud admin access. Post-incident, the PAM session closed yet a temporary admin role and a new API key remained.

### 37.2. Post-Use Review Dossier

~~~text
Incident ID: INC-1041
Emergency access authorization: APPROVED
Emergency account login: OBSERVED
PAM/session recording: CLOSED
Temporary cloud role: STILL ACTIVE
New API key: STILL VALID
Credential custody: RESECURE PENDING
Overall closure: PARTIAL / PRIVILEGED_RESIDUAL
~~~

### 37.3. Proper Remediation Evidence

- Native cloud IAM readback for roles and keys.
- Commands revoking roles/API keys; post-revoke issuance/usage checks per capability.
- Session/token/network path cleanup.
- Evidence custody and independent reviewer.
- Credential/factor resecuring with readiness retest for recovery accounts.
- Close only when risk is remediated or exceptions are approved, time-bound, and monitored.

### 37.4. Lesson Learned

**A closed session recording does not prove zero admin capabilities were created during the session.** Revocation evidence must sweep **created permissions** during privileged windows.

## 38. Negative Test Matrix for Revocation Evidence

| Test | Scenario | Expectation |
| --- | --- | --- |
| **1. Request-only** | IAM command exists, target hasn't responded | REQUESTED, not VERIFIED |
| **2. SCIM 200 only** | No readback yet | ACKNOWLEDGED |
| **3. SaaS local session** | Account inactive, cookie still PERMITs | RESIDUAL_SESSION |
| **4. JWT old role** | IdP group removed yet API PERMITs | TOKEN/ENTITLEMENT_RESIDUAL |
| **5. Wrong audience** | Probe 401 due to wrong audience | Do not treat as revoke verified |
| **6. Wrong resource** | 404 because resource doesn't exist | Do not treat as AuthZ deny verified |
| **7. API unavailable** | Probe times out | UNKNOWN |
| **8. Readback stale** | Pre-revocation snapshot | Do not use as fresh conclusion |
| **9. Nested group** | Direct role gone, inherited persists | EXTRA_ENTITLEMENT |
| **10. Cross-tenant** | Revoked tenant-a, tenant-b remains | Scope-accurate conclusion |
| **11. Multi-relationship** | Contract A ended, B remains | Do not wrongly delete B |
| **12. Joiner canceled** | Pending job replays grant | Current-state guard blocks |
| **13. Mover after Leaver** | Event v10 arrives after v11 | Do not re-enable |
| **14. Token refresh family** | Old refresh token reused | Reuse detection per issuer |
| **15. Secret rotated** | Alternate key still active | CREDENTIAL_RESIDUAL |
| **16. Service owner Leaver** | Worker still needs to run | Revoke human rights, transfer owner |
| **17. Robot retired** | Scheduler off, ERP account enabled | ORPHAN/RESIDUAL |
| **18. PAM session closed** | Background process holds admin | PRIVILEGED_RESIDUAL |
| **19. Emergency key** | New cloud API key lingers post-incident | Do not close cleanup |
| **20. SSH tunnel** | JIT expired yet tunnel remains | NETWORK_PATH_RESIDUAL |
| **21. WebSocket** | Session revoked, stream keeps sending | Close/revalidate, flag gap |
| **22. Two regions** | Region A DENYs, B PERMITs | PARTIAL, measure propagation |
| **23. Session recreate race** | Async task creates S-new post-revoke | Block creation/current-state |
| **24. Target NOT_SUPPORTED** | No terminate API available | Exception and controls, not VERIFIED |
| **25. Forged audit** | Executor self-declares target denied | Source validation / independent review |
| **26. Tampered artifact** | Evidence file altered | Integrity verification fails |
| **27. Missing audit gap** | SIEM outage, no native logs | EVIDENCE_GAP |
| **28. Raw token in log** | Collector prints Bearer token | Privacy/security test fails |
| **29. Duplicate command** | Retry after timeout | Idempotent, readback |
| **30. Manual regrant** | Admin re-adds role post-closure | New event, alert/review |
| **31. Wrong principal** | Tested with admin verifier instead of user | Do not conclude user denial |
| **32. Wrong device** | Revoked mobile grant only | Do not claim all devices revoked |
| **33. Deferred effectiveAt** | Leaver hasn't reached hour yet | Do not apply early unless policy permits |
| **34. HR event late** | EffectiveAt passed 12 minutes ago | Exposure analysis |
| **35. Source conflict** | Account mapping uncertain | Stop/review, do not revoke blindly |
| **36. PDP DENY** | App still executes action | ENFORCEMENT_GAP |
| **37. Policy simulator only** | No PEP runtime result yet | OBSERVED/POLICY_CHECK scope, do not overclaim |
| **38. Audit log absent** | No PERMIT requests seen | Do not treat as proof of zero access |
| **39. Exception accepted** | SaaS session expires after long TTL | Accepted risk, not VERIFIED |
| **40. Replay after close** | Historical grant command re-executed | Version/policy guard and alert |

### 38.1. End-to-End Testing

~~~text
Authoritative decision
  -> Revocation scope/actor/policy validated
  -> Commands persisted and dispatched
  -> Target reports and native readback collected
  -> Sessions, tokens, credentials and inherited roles checked
  -> Effective denial assessed in required scope
  -> Independent verification and exception review
  -> Evidence manifest stored with integrity and retention
  -> Closure only within declared assurance/coverage
~~~

A test confirming only that **the command was sent or returned HTTP success** is insufficient to prove access is blocked at the resource.

## 39. KPIs Measuring Revocation Evidence Quality

| KPI | Meaning | Avoid Misinterpreting |
| --- | --- | --- |
| **Required-target evidence coverage** | Share of required targets with valid outcome | Do not drop UNKNOWN from denominator |
| **Revocation-to-effective-denial latency** | From effective time to observed DENY | Do not use command ACK as deny time |
| **Request-to-apply latency** | Connector/target processing time | Differs from data-plane denial |
| **Residual privilege count** | Roles/sessions/keys remaining post-revoke | Do not count only inactive accounts |
| **High-risk residual age** | How long dangerous access persisted | Never close ownerless exceptions |
| **Evidence integrity verification rate** | Artifacts passing integrity checks | Hashes do not measure capture completeness |
| **Independent review coverage** | High-risk dossiers independently checked | Executor self-confirming |
| **Unknown/unsupported targets** | Targets unverifiable/unsupported | Do not report 100% success |
| **Stale token acceptance rate** | JWT/opaque tokens still PERMITting post-revoke | Segment by TTL/cache |
| **Effective-time event lag** | HRIS/security event arrival delay | Do not confuse ingestedAt with effectiveAt |
| **Post-revoke session recreation** | New sessions appearing despite blocked subject | Check races/new issuance |
| **Audit provenance completeness** | Has source, actor, target, verifier, scope | Excludes secrets |
| **Target snapshot freshness** | Readback fresh enough relative to revoke | Stale snapshots prove nothing |
| **Exception remediation SLA** | Time to resolve missing parts | Exception accepted differs from verified |
| **Service identity orphan coverage** | Workloads/robots unowned or retired | Do not omit non-human accounts |
| **Cross-region consistency** | All in-scope PEPs/regions DENY alike | Testing just one gateway |
| **Manual regrant after revoke** | Access re-granted without authority | Must detect post-closure |
| **Evidence collection pipeline health** | Heartbeats, backlogs, DLQs, ingestion gaps | No logs does not mean no activity |

### 39.1. Segment Metrics by Risk

A 99% rate can hide 1% active **global admin accounts**. Segment by **risk tier, tenant, human/non-human, target system, role privilege, and verification method assurance**.

### 39.2. No Universal SLA

Time targets depend on criticality, technology, and policy. **Measure with observed data** and openly list targets lacking capability, never fabricating real-time promises.

## 40. Checklist for Building a Revocation Evidence Dossier

| Check Question | Required Evidence |
| --- | --- |
| Identified exact revocation reason, source authority? | HRIS/security/review event |
| Correct identityId, relationshipId, and principalType? | Identity registry mapping |
| Exact tenant/environment/targets? | Scope contract |
| Actor, subject, approver, and executor separated? | Decision audit |
| EffectiveAt and separate timestamps present? | Event timeline |
| Policy/approval/SoD versions recorded? | Decision artifact |
| Complete target list and sources of truth? | Target inventory |
| Command IDs, source event IDs, correlation? | Outbox/connector logs |
| Idempotency and stale-event protections ensured? | Version/replay tests |
| SCIM status read back? | Native target evidence |
| IdP disable checked against existing RP sessions? | Session/SSO capabilities |
| Refresh grants and still-live access JWTs checked? | Issuer/PEP evidence |
| Access via nested groups/ABAC evaluated? | Effective permission readback |
| PAM/JIT/SSH/VPN sessions terminated? | Native session evidence |
| Extra keys/tokens created during privileged sessions checked? | Credential inventory diff |
| Robot/service principal retirement evidenced? | Owner/credential/role lifecycle |
| Owner Mover/Leaver removed personal vault/CI/CD rights? | Human JML readback |
| Safe DENY tests or alternative verification used? | Verification method/scope |
| Probes distinguish 401/403/404/network error? | Probe design |
| Multiple regions/caches checked when needed? | Propagation tests |
| Re-granted permissions post-revoke monitored? | Regrant events/alerts |
| Separated REQUESTED, APPLIED, OBSERVED, VERIFIED? | State machine |
| Tracked UNKNOWN/PARTIAL/NOT_SUPPORTED statuses? | Exception register |
| Owners, deadlines, and compensating controls for gaps? | Remediation workflow |
| Evidence collector independent of executor for high risk? | SoD design |
| Native source refs and integrity manifest present? | Evidence package |
| Audits protected from editing/deletion by grantors? | Storage ACLs/integrity |
| Log pipeline monitored for dropped events? | Heartbeat/sequence monitoring |
| Minimized PII and zero raw secrets/tokens stored? | Privacy audit |
| Appropriate retention, legal hold, and export controls? | Governance |
| Assurance/coverage/limitations disclosed at closure? | Review/closure artifact |
| Does STEP 4 only write the article without self-running specialized QA? | Module content creation process |

## 41. Common Misconceptions

1. **"Revoke command sent means access is gone."** Unknown if target applied.
2. **"SCIM returned 200 so all SaaS sessions closed."** Check sessions/tokens separately.
3. **"IdP disabled means old JWTs cannot work."** Offline tokens may remain unexpired.
4. **"Direct role removed means zero remaining access."** Group-inherited/ABAC permissions may persist.
5. **"PDP DENY guarantees business actions won't run."** PEP could be bypassed.
6. **"One 401 proves the session was revoked."** Could be wrong token or other error.
7. **"404 proves no permissions."** Resource might not exist.
8. **"No PERMIT logs seen means PERMIT is impossible."** Could be zero requests or a logging gap.
9. **"One probe DENIED proves all access paths blocked."** Scope must be explicit.
10. **"Hash proves no events were missed."** Hashes only support integrity of present artifacts.
11. **"Unreachable target counts as no access."** Status is UNKNOWN.
12. **"Exception accepted equals revoked verified."** Different assurance levels.
13. **"Logout suffices for privileged sessions."** Shells/SSH/tunnels may remain.
14. **"Stopping a bot means ERP account expired."** Principal/credentials remain.
15. **"Owner Leaver means delete all services."** Valid workloads may need to continue while human rights are removed.
16. **"Every Mover must revoke all sessions."** Depends on roles, risk, and scope.
17. **"Email is the unique revocation key."** Stable identity/relationship/tenant required.
18. **"Audit data is always truthful if signed."** Producer may be wrong or compromised.
19. **"The more PII and tokens in evidence, the better."** Increases security risk.
20. **"Policy updated means all PEPs updated."** Caches/regions can lag.
21. **"Command retries are bugs."** At-least-once delivery needs idempotency.
22. **"Later-arriving event is always newer."** Can be stale/out-of-order.
23. **"Access review REVOKE equals target role removed."** Requires remediation/readback.
24. **"Verified evidence holds forever."** Subsequent regrants change state.
25. **"Executor evidence suffices in all cases."** High privileges need independent verification when policy requires.
26. **"Every system must run active probes."** Probes can be unsafe/unauthorized; alternatives exist.
27. **"Measuring latency from HR event receipt suffices."** Effective time may be earlier.
28. **"100% targets sent commands equals 100% verified."** Two different KPIs.
29. **"Deleting a role rolls back all committed actions."** Business compensation is a separate problem.
30. **"Closed dossiers need no monitoring."** Still need regrant and drift detection.

## 42. Self-Assessment Questions

1. How does revocation evidence differ from a revocation request and a technical audit log?
2. Name at least six milestones from revocation decision to VERIFIED_DENIED.
3. Why does SCIM HTTP 200 not prove local sessions were closed?
4. Why can disabling IdP still leave usable JWT access tokens?
5. Distinguish refresh grant revocation from access-token effective denial.
6. A Mover retains a Finance role via a project approval: is that residual access?
7. Why distinguish `identityId` from `relationshipId`?
8. How do actor, subject, resource owner, executor, and verifier differ?
9. Which fields does an evidence package need for auditors to reconstruct decisions?
10. How do `effectiveAt`, `appliedAt`, and `verifiedAt` differ?
11. How do you measure exposure windows when HRIS emits a Leaver event late?
12. Does a 401 probe from a wrong-audience token prove successful revocation?
13. When can a 404 not serve as AuthZ deny evidence?
14. Why does one DENY probe not cover all sessions and tenants?
15. Distinguish target management readback from policy simulation.
16. When is a safe PEP probe needed and when should it be avoided?
17. What status must a SaaS lacking session termination APIs report?
18. Why must target UNKNOWN never be treated as NO_ACCESS?
19. What is the role of an independent verifier in high-privilege revocations?
20. A PAM session closed yet a newly created cloud API key still works: what step remains?
21. Why does stopping an RPA job not prove the robot account was revoked?
22. When a service owner leaves yet the workload must keep running, what evidence must be collected?
23. List three mechanisms handling stale JWTs and each one's limitations.
24. Why is a source version guard vital when a Mover event arrives after a Leaver?
25. What does a transactional outbox help with? Does it guarantee the SCIM target applied it?
26. What do hashes/digests guarantee and not guarantee regarding completeness?
27. What minimum information must a chain of custody record?
28. Why keep raw tokens and sensitive PII out of audit events?
29. How must reconciliation compare desired, observed, and effective states?
30. Design a query/report finding required targets missing verification.
31. How does effective-to-denial latency differ from request-to-apply latency?
32. Why check group-derived permissions after a direct role was removed?
33. An admin re-grants a role post-closure: was past evidence wrong or is it a new event?
34. Create a minimal checklist to close a Leaver dossier spanning IdP, ERP, VPN, and OAuth clients.
35. Write an honest audit conclusion when 7/8 targets are VERIFIED yet the remaining target is UNKNOWN.

## 43. Key Takeaways

**Revocation evidence** is **evidence with explicit provenance, scope, timestamps, and outcomes** verifying that a permission, account, session, credential, or access path was revoked per a valid decision. Distinguish **DECIDED → REQUESTED → ACKNOWLEDGED → APPLIED → OBSERVED → VERIFIED_DENIED** and record **PARTIAL, UNKNOWN, NOT_SUPPORTED, EXCEPTION** statuses as well. **No single HTTP response, event, screenshot, or probe proves all access across all systems is gone** without defining scope, sources, and assurance levels.

Within **Joiner–Mover–Leaver** lifecycle governance, **HRIS/identity registries** establish access basis and effectiveAt; **IGA/owner approvals** produce decisions; **IdP/SSO, SCIM/APIs, RBAC/ABAC/PBAC, PAM/JIT, and workload identity systems** execute changes; **resource PEPs, target readbacks, audits, and reconciliation** verify effectiveness. Sound designs feature **accurate identity/relationship mapping, event/command lineage, anti-stale/replay protection, evidence and PII safeguards, checks on inherited roles/tokens/sessions, risk-based independent reviews, SLAs for residual access, and honest closure regarding coverage**. The goal is not merely reporting "revoked" but being able to **explain, re-verify, and precisely bound what has been proven**.
