# Audit Evidence in Identity Audits and IAM Identity Lifecycle

## 1. What Is Audit Evidence and Why Is It Important?

**Audit evidence** in **Identity audit** is the set of records, events, source data, decision logs, and verification results that can be used to **evaluate whether identity and access controls have been designed, operated, and enforced as expected**. Rather than asking only "what did the system log?", auditing also asks **whose identity was created, who was granted access, on what basis, who approved it, when the access took effect, when it must be revoked, and what evidence proves effective access was blocked**.

For example, when employee Ha transfers from Sales to Finance, **HRIS** records a Mover event, **IGA** computes old permissions to remove and new permissions to grant, an authorized approver approves the request, a connector calls **SCIM/API**, the target responds, and the system reconciles effective permissions. A single line `SCIM PATCH succeeded` proves only a tiny part of that chain. Good audit evidence connects **HRIS event → identity ID → approval/policy → entitlement change → target observed access → audit conclusion**.

This content belongs to the **Identity audit** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module: managing the identity lifecycle per **Joiner–Mover–Leaver (JML)** from verification, account creation, and access provisioning to review, role changes, and revocation. Evidence must cover **IdP, SSO, SCIM, RBAC/ABAC, service/workload identities, privileged access, auditing, and reducing residual access**.

After this lesson, learners will be able to:
- Define **control objectives** and corresponding evidence sets, avoiding "collecting lots of logs without answering the question".
- Design **evidence lineage** and event schemas for JML, authentication/authorization, access requests, reviews, and deprovisioning.
- Distinguish **request trails, decisions, connector actions, observed access, and actual effective access**.
- Verify **completeness, source trustworthiness, timeliness, reviewer/approver authority, SoD, integrity, and evidence freshness**.
- Build audit packages with access controls, retention, redaction, reconciliation, and failure-case testing.

> **Core idea:** audit evidence is not a count of screenshots or a "100% Complete" dashboard. It is a **chain of independent facts at the appropriate level, traceable and re-verifiable**, sufficient to support an accurate conclusion on a specific control within a **clearly stated scope and timeframe**.

## 2. Distinguishing Audit Evidence, Audit Log, Attestation, and Report

| Concept | IAM Example | What It Can Prove | Limitations |
| --- | --- | --- | --- |
| **Audit event** | `ROLE_GRANT_REQUESTED` at 10:02 | A system recorded an event per its semantics | Self-reported event does not prove target changed access |
| **Audit trail** | Chain request → approve → provision → verify | Linked progression of a workflow | May miss external systems/out-of-band branches |
| **Source record** | HRIS employment status/version | Lifecycle basis from an authoritative source | Does not prove all SaaS accounts were disabled |
| **Attestation** | Manager confirms access is still needed | Accountable decision by an assigned person | Does not prove role was actually revoked/remains right-scoped |
| **Execution evidence** | Connector operation ID, response | Action was sent/target reported a result | HTTP 2xx does not ensure effective access changed |
| **Observation/readback** | Target API returns absent membership | State reported by target at observation time | Direct grants, tokens, or replica lag may remain |
| **Runtime evidence** | API denies action after revocation | Execution access blocked within test scope | One endpoint does not represent all access paths |
| **Audit report** | Rate of Leavers revoked within SLA | Summary results for management/auditors | Wrong denominator or unclear exclusions skew results |
| **Evidence package** | Manifest + records + references + integrity metadata | Supports re-verifying a control, population, and conclusion | Quality depends on sources, observability, and completeness |

**An audit log is not automatically the complete truth.** Application logs can be disabled, altered, or lost; some changes occur directly on the target, bypassing IAM. Thus, the system requires **source provenance, log access controls, reconciliation**, and for high risk, **independent observations from the target/control plane**.

**Do not declare no unauthorized behavior occurred merely because no logs were found.** Accurate phrasing is typically: "Not observed within the inspected sources and timeframe; the following limitations apply."

## 3. Control Objectives: What Questions Must Evidence Answer?

Auditing starts from the **control objective**, not from a list of logging tools.

| Control Objective | Question to Answer | Suggested Minimum Evidence |
| --- | --- | --- |
| **Identity uniqueness/correlation** | Which accounts belong to a person/workload; are IDs confused? | Identity registry, account mappings, source references |
| **Joiner authorization** | Were accounts/access created for the right person, date, and policy? | HRIS/contract event, proofing status, request/approval, target readback |
| **Mover least privilege** | Were obsolete permissions removed when roles changed? | Mover event, before/after entitlement diff, revoke evidence |
| **Leaver timeliness** | Were accounts and permissions blocked on time upon departure? | EffectiveAt, disable/revoke operations, sessions, runtime verification |
| **Access request approval** | Did approvers have authority and lack conflicts? | Owner catalog, SoD checks, policy version, decision actor/time |
| **Access review/recertification** | Is existing access evaluated by suitable people and remediated? | Review items, reviewer authority, decisions, target reconciliation |
| **Authentication security** | Were sessions/tokens issued to the right principal and assurance level? | IdP logs, auth method/context, lifecycle gates, session metadata |
| **Authorization enforcement** | Is an actor blocked when lacking action/resource rights? | Policy/binding versions, PEP decisions, negative tests |
| **Privileged access** | Do admin/JIT/break-glass rights have approval, expiry, and post-review? | PAM eligibility/activation/sessions, SoD, recordings metadata |
| **Service identity ownership** | Do machine accounts have owners, roles, trust, rotation, and offboarding? | Service registry, PKI/cloud grants, credential metadata, target readback |
| **Evidence integrity** | Can records be altered/deleted, miss sources, or change post-export? | Access controls, signatures/hashes as appropriate, versions/chain of custody |
| **Population completeness** | Were all required accounts/roles/tenants covered? | Scope manifest, multi-source inventories, reconciliation gaps |

A control may apply to an **audit period** or an **immediate event**. For example, event-driven Leaver has its own SLA; quarterly access recertification has different cutoffs and deadlines. Do not apply one default timeframe to every organization: **internal policy, risk level, and applicable requirements** must govern.

## 4. The IAM Evidence Chain from Source to Effective Access

```mermaid
flowchart TD
    HR["HRIS / Contract / Service registry"] --> ID["Canonical identity / JML event"]
    ID --> GOV["IGA: policy + role eligibility + SoD"]
    OWN["Role / App / Data / Service owners"] --> GOV
    GOV --> DEC["Access request, approval, review decision"]
    DEC --> ORCH["Provision / deprovision operation ledger"]
    ORCH --> TARGET["IdP / SCIM / SaaS / AD / Cloud / PAM"]
    TARGET --> READ["Observed account / group / role / sessions"]
    READ --> ENF["Runtime authorization / effective access"]
    ID --> LINK["Evidence correlation + provenance"]
    DEC --> LINK
    ORCH --> LINK
    ENF --> LINK
    LINK --> PACK["Evidence manifest + audit package"]
    PACK --> CTRL{"Control satisfied?"}
    CTRL -->|Yes, scoped| PASS["VERIFIED"]
    CTRL -->|Gap or risk| GAP["PARTIAL / UNKNOWN / FINDING"]
```

There are **three links** that must be complete:

1. **Subject:** HRIS/contract/service source → stable `identityId` → `accountId`/`principalId` on each target.
2. **Authority:** request → policy/role catalog → owner/approver/reviewer with authority → timestamped decision.
3. **Execution:** decision → operation/connector → target state → Permit/Deny condition at the enforcement point.

If one link breaks, evidence may be attributed to the wrong subject. For example, a screenshot showing absence from group A is **insufficient** to prove a revocation decision for account B succeeded.

### There Is No "Single Source of Truth" for the Entire Chain

HRIS is authoritative for employee status, yet **is not the source confirming cloud entitlements**. IGA holds desired state, while target APIs/control planes reflect observed state; the PEP determines effective access based on policies and runtime conditions. Evidence must record accurately **who holds authority for which type of truth**.

## 5. Defining Scope and Population Before Collection

A conclusion of "100% of accounts reviewed" is only meaningful when **population** is completely defined.

A **scope manifest** typically records:

- `auditPeriodStart`, `auditPeriodEnd`, cutoff, and timezone; subjects who are ACTIVE, Movers, Leavers, or expired guests.
- Catalog of in-scope systems/tenants/projects/subscriptions/applications, owners, and risk tiers.
- Identity types: employee, contractor, guest, admin/privileged, service account, workload, machine, bot.
- Permission sources: groups/nested groups, RBAC roles, ABAC policies, direct grants, resource policies, PAM eligible/active, SaaS local entitlements.
- Collection times and methods: snapshots, event streams, source versions, API pagination, and cursor/consistency limits.
- Exclusions: **rationale, approving actor, expiry, and implications**, not merely `out-of-scope`.
- Policy reference documents: default permissions, role catalog, SoD, exceptions, and Leaver SLAs.
- Denominators: total identities, total target accounts, total entitlement assignments, total events to inspect per specific definitions.

### Completeness Is Not Row Count Loaded

Suppose IGA pulls 4,000 group memberships from the IdP and reports `4000/4000` reviewed. Yet the SaaS has 140 **direct grants** and 20 **local accounts** absent from IGA. That ratio **does not prove completeness of application access**, because it measures only **one source's** population.

To detect missing data, compare:
- HRIS identities vs. IdP/target accounts and guest registries.
- IGA desired entitlements vs. target observed permissions.
- PAM inventory vs. cloud standing admin/direct resource policies.
- HRIS Leaver list vs. still-active accounts/sessions.
- Service registry Retired workloads vs. issuers/trust/credentials still issuing.

**Do not sample from an already-incomplete population and claim full-environment control assurance.** Prior to detailed sampling, verify **population definitions and extraction coverage**.

## 6. Identity Correlation: Proving Right Person, Right Account

In IAM, one person may have multiple accounts; emails, usernames, or DNs can change, be reused, and collide across tenants. Audit evidence should use **stable identifiers supplied by trusted sources**.

```text
Canonical identityId: person-1042
  |-- HRIS person key: hr-884
  |-- IdP subject: (issuer=https://idp.example.test, sub=u-1042)
  |-- SaaS SCIM User.id: saas-user-781
  |-- SaaS externalId: person-1042-from-iga
  |-- AD object identity: provider-stable-object-id
  |-- PAM admin account: adm-1042
  |-- Local CRM account: crm-991
```

Values are **illustrative**. SCIM `externalId` is typically a correlation ID from the client; resource `id` is assigned by the service provider. Do not assume all SaaS apps manage identifiers identically.

Situations requiring dedicated correlation evidence:
- Mover changes last name/email, while logical identity remains the same subject.
- A user has a standard account and a privileged account.
- Guest from an external IdP accessing resources in another tenant.
- Contractor converts to employee or is rehired.
- Service changes cloud principal, namespace, or repo while retaining logical service ID.
- Two accounts share a display name across different tenants/periods.

If mapping is **ambiguous**, set `IDENTITY_CORRELATION_UNRESOLVED`. Do not attach permissions of the nearest-named account to another person; this skews conclusions and causes wrongful revocations.

## 7. Selecting Authoritative Sources and Recording Provenance

**Provenance** answers "where did this fact come from, which system/actor supplied it, at what time, and under which version?".

| Data Type | Commonly Authoritative Source | Evidence to Retain |
| --- | --- | --- |
| Employment relationship, manager, effective date | HRIS / HR workflow | Event ID, lifecycle generation, effectiveAt, sourceVersion |
| Contract, sponsor, guest expiry | Contract/partner registry | Contract ref, sponsor, expiry, source state |
| Workload/service owner | Governed service catalog/CMDB | Service ID, owner and backup, deployment status |
| Identity proofing/enrollment | Proofing system/IdP | Outcome, assurance/status, method ref; avoid unnecessary PII scans |
| Account/credential | IdP/directory/target system | Provider ID, authentication status, credential type metadata |
| Role/SoD policy | IGA policy/role catalog | Role definition version, policy ID, constraints |
| Approval | Access workflow/IGA | Request, actor, decision, scope, timestamp |
| Grant/revoke execution | Connector/target API | Operation ID, provider response, target ID |
| Runtime session/token | IdP/AS/RP/PAM/PEP | Session metadata, token ID/reference, grant/expiry status |
| Effective authorization | Resource server/PEP/data policy engine | Action/resource/tenant, policy result, observedAt |

Data may be **valid at the source system yet stale at the consumer**. For instance, the HRIS manager changed, while the reviewer routing cache still points to the old manager. Record **`sourceObservedAt`, `effectiveAt`, `ingestedAt`, and `sourceVersion`** where feasible to distinguish events from sync lag.

**Do not use client-asserted data as proof of ownership**, such as `tenantId` in an API body or an unverified email. Critical fields must be bound to verified issuers/sources.

## 8. Joiner: Evidence of Identification, Approval, and Initial Provisioning

When someone joins, audit evidence must prove **right subject, right source, right effective date, and right required access**.

| Joiner Step | Control Objective | Evidence |
| --- | --- | --- |
| Relationship verification | New hire has valid relationship and accurate start date | HRIS/contract event and source version |
| Identity proofing | Identity verified at appropriate level | Proofing outcome, operator/process ref, avoid storing excessive ID docs |
| Enrollment | Authenticator/MFA registered securely | Enrollment event, method/assurance metadata |
| Account creation | No duplicate/wrong principals created | Identity↔target account mapping, provider ID |
| Birthright role | Default role matches job/tenant | Policy/rule version, effective date, entitlement |
| Elevated access request | Extra access has right-scoped approval | Request ID, approver, business reason, SoD |
| Provisioning | Target actually provisioned account/role | Connector operation, target readback |
| First login | Account used on right date/by right identity | IdP/SSO auth event, account status, session metadata |
| Baseline reconciliation | No excess or orphan grants | Desired vs. observed entitlement report |

**Birthright access may be auto-provisioned** per approved policy without manual approval tickets for each Joiner; evidence must point to the **rule/version and policy approval authority**, not invent an individual approver.

### Cancelled Joiner

If HRIS cancels onboarding, an already-issued invitation, password reset link, pending account grant, or trial service principal **must not continue granting access**. The audit trail must link the cancellation event to cleanup tasks, revocations, and readback, especially if the account was created before the start date.

## 9. Mover: Proving Old Access Was Removed, Not Just New Access Granted

Mover changes job, team, legal entity, project, manager, or tenant. Critical evidence is the **before/after diff by identity and entitlement provenance**.

```text
Source: HRIS MOVER event hr-mover-1042-v42
Before:
  SALES_ANALYST
  CRM_EXPORT (direct grant)
  EMPLOYEE_BASIC

Desired after Mover:
  FINANCE_REPORT_READER (tenant=VN)
  EMPLOYEE_BASIC

Diff:
  REVOKE SALES_ANALYST
  REVOKE CRM_EXPORT
  GRANT  FINANCE_REPORT_READER
  KEEP   EMPLOYEE_BASIC

Observed after remediation:
  SALES_ANALYST absent
  CRM_EXPORT absent
  FINANCE_REPORT_READER present
  EMPLOYEE_BASIC present
```

`toRevoke`, `toGrant`, and `toKeep` operations should attach **event ID, policy version, role owner, approval, operation ID, and readback time**. A report stating "Finance role granted" **does not prove Sales export was revoked**.

### Manager/Reviewer Change Mid-Campaign

If manager A certified access at snapshot date, yet the employee moved to manager B before decision time, the audit must preserve **authority at the time the reviewer decided** and reassignment policy. Do not overwrite A's history to make it look like B approved; do not accept decisions from reviewers lacking authority under policy.

### Mover and SoD

An employee moving from payment creation to approval may temporarily hold both conflicting roles. Inspecting only new roles while ignoring old ones hides **toxic entitlement combinations**. Evidence must include SoD detection, remediation actions, and actual permission state at evaluation time.

## 10. Leaver: Evidence of Blocking Accounts, Sessions, and Effective Access

When HRIS or the contract registry confirms a **Leaver**, deprovisioning must occur within the organization's SLA; access reviews must not serve as an excuse to delay.

| Layer | Required Evidence | Checks Not to Skip |
| --- | --- | --- |
| HRIS/contract | Identity, effectiveAt, event version, termination state | Late/duplicate events, schedule changes |
| IdP account | Disable/login-block status at IdP | Do RP sessions remain? |
| SCIM/directory | User `active=false` or disabled status, group removals | Direct grants or differing provider behavior |
| SaaS local accounts | Deactivate/delete per policy and target readback | Local admin/guest accounts outside SSO |
| RBAC/ABAC | Role/group assignments, deny policies | Cached entitlements/JWT claims |
| Sessions/tokens | IdP/RP sessions, refresh tokens, access token TTL | Self-contained tokens live until `exp` if unblocked |
| PAM | Privileged eligible/active assignments, session termination | Do cloud direct grants remain? |
| Service ownership | Ownership of service identities managed by departing person | Avoid wrongly deleting valid production workloads |
| Runtime/target | API/PEP no longer Permits in scope | Connector HTTP 2xx alone is insufficient |
| Audit closure | Remediation verified/partial, owner, and deadline | Do not declare complete while access paths persist |

**`DISABLED_AT_IDP` differs from `ALL_ACCESS_REVOKED`.** An account locked at the IdP may still leave residual SaaS sessions, PATs, SSH keys, local app accounts, or self-contained tokens.

### Rehire and Identity Generation

If a former employee returns under the same email, the system may link historical identity yet must manage a **new lifecycle generation/relationship** under current policy. An old Joiner event or pre-Leaver KEEP decision **must not automatically restore old sessions/roles**. Evidence must distinguish which accounts/credentials belong to which cycle.

## 11. Identity Proofing, MFA, and Authentication Evidence

**Authentication evidence** confirms under what conditions a principal performed login/token issuance; it need not include authentication secrets.

A sound event may contain:
- `identityId`, provider account/subject, and issuer.
- `authenticationEventId`, timestamp, and source.
- Result `SUCCESS`/`FAILURE` with classified reason code.
- Authentication method metadata (passkey, password, certificate), assurance/step-up when verified.
- MFA challenge outcome or `acr/amr/auth_time` per OIDC contract if present.
- Client/app/tenant/device risk context aligned with data minimization.
- Session record reference/IdP `sid` when present, without storing raw cookies.
- Pre-login policy checks: account active, contract/Leaver, risk/trust level.

**Do not put passwords, OTPs, private keys, session cookies, or raw tokens in audit logs.** To prove enrollment, store **outcomes and process references**, without copying identity documents or authenticator secrets.

### A Login SUCCESS Does Not Prove Resource Authorization

A user logging in via SSO successfully does not automatically hold the `finance-admin` role. **Authorization evidence** at the API/PDP/PEP is required. Conversely, even with a properly granted role, if authentication is risky or the account is Leaver, requests must be blocked per policy.

## 12. OIDC/OAuth/SAML and Evidence of Sessions and Tokens

These protocols are related yet **do not substitute for one another**:

| Component | Collectible Evidence | Should Not Infer |
| --- | --- | --- |
| **OIDC authentication** | Issuer, `sub`, client ID, auth time/assurance, validated login transaction | ID token is an access token usable for any API |
| **OAuth authorization** | Client, scopes, audience, grant, token IDs/references, expiry | Single scope permits actions on all tenants |
| **OIDC RP session** | Local session record ID, user binding, TTL, revoke status | IdP logout always logs out RP immediately |
| **SAML assertion** | Issuer, NameID mapping, Audience, Recipient, assertion ID, validation outcome | Assertion is the SP's session cookie |
| **SAML SP session** | Internal session ID, subject, created/revoked times | SAML SLO is always supported by every SP |
| **Refresh-token rotation** | Grant/session ref, token family/reuse detection metadata | Deleting cookies revoked the refresh token |
| **JWT access token** | `iss`, `aud`, `exp`, `jti`/safe reference | Removing role in IdP automatically invalidates signed tokens |
| **PAM session** | Activation/session ID, owner, start/end, reason | User web logout stops cloud sessions |

### Session Termination and Token Revocation

If an access review requires removing a user's admin role, the audit should record **access removed at target**, **privileged sessions that may persist**, and **token-limiting controls**. A self-contained JWT may be accepted by the resource server until `exp` if not introspected or re-checked. Evidence must state **actual system semantics and limits**, not promise unsupported instant revocation.

### Token Evidence Is Not a Copy of the Token

Store `tokenId`, `jti`/key ID, or correlation references per issuer capability, **not bearer values**. If tokens lack safe traceable identifiers, issuance/observability design needs improvement; do not put hashes of low-entropy secrets into general reports.

## 13. SCIM, LDAP/Directory, and Account Provisioning Evidence

**SCIM** typically supports User/Group provisioning between IAM and service providers; **LDAP/AD** supports directory identities, memberships, and administrative attributes. Neither constitutes the entire SaaS permission model.

Provisioning audit evidence should include:

1. Identity/account mapping: `identityId` → `providerUserId` and namespace/tenant.
2. Originating event/approval, rule/policy version, effective date.
3. Request: target ID, action `CREATE/UPDATE/DISABLE/GROUP_REMOVE`, operation ID; sensitive payloads masked.
4. Response: status, target response reference, retry/timeout state.
5. Readback: provider resource version/`meta.version` or readable state; timestamp.
6. Effective access: roles, local grants, nested groups, app permissions when observable.
7. Error/reconciliation: partial failures, conflicts, orphan accounts, and SLA.
8. Audit actor: connector identity, connector permissions, and approval provenance.

### Example Difference Between Command and Outcome

```text
Decision: REVOKE access to CRM_EXPORT
Connector: SCIM Group members remove -> HTTP 204
SCIM readback: user absent from Group
SaaS local direct role: CRM_EXPORT remains assigned
Effective API authorization: export still Permit

Correct result:
  Group remediation = VERIFIED
  Full effective access revocation = NOT VERIFIED / PARTIAL
```

**Do not treat HTTP `200/204` as absolute proof.** Some providers sync asynchronously; some permissions are assigned directly inside the application. Furthermore, **SCIM does not define a universal standard API to revoke all access tokens, refresh tokens, or RP sessions**.

## 14. RBAC, ABAC, PBAC, and Evidence of Authorization Decisions

**RBAC** manages access via roles, **ABAC** via attributes and context, and **PBAC** via policies and decision enforcement mechanisms. An authorization audit item should specify **subject–action–resource–context–policy–effect**.

| Field | Example | Why Needed |
| --- | --- | --- |
| `actorIdentityId` | `person-1042` | Identify the subject |
| `targetAccountId` | `crm-user-781` | Bind exact account at target |
| `action` | `customer:export` | Action performed |
| `resourceId` / `tenantId` | `customer-set-vn` | Scope of access |
| `policyId` / `policyVersion` | `customer-access-v9` | Rule at decision time |
| `roleAssignmentsVersion` | `iga-role-v42` | Distinguish stale entitlements |
| `decision` | `PERMIT`/`DENY` | PDP result |
| `enforcementOutcome` | `EXECUTED`/`BLOCKED` | Whether PEP enforced the decision |
| `environment` | Network/device/assurance if needed | Relevant ABAC conditions |
| `observedAt` | UTC timestamp | Evaluation timestamp |

**An audit event `PERMIT` does not prove access was valid** if the granting rule was overly broad or resource tenant mapping was wrong. Compare policies against **control objectives** and authorization sources. Conversely, a `DENY` on one endpoint does not prove the resource has no alternative access path.

### Object-Level Authorization

A reviewer authorized to view items in tenant A must not read tenant B items merely by changing `reviewItemId` in the URL. Audits must verify that the API/PEP validates **actor, object owner, tenant, action, and reviewer assignment**, not just that the frontend hid a button.

## 15. Access Request, Approval, and SoD Evidence

A valid grant typically requires a **justified request**, appropriate owner approval, SoD checks, and provisioning. Roles must be separated:

| Role | Question | Evidence |
| --- | --- | --- |
| Requester | Who requested access and why? | Request ID, business justification |
| Beneficiary | Who receives access? | Stable identity/account IDs |
| Manager/sponsor | Is business need still valid? | Approval/relationship source at signing time |
| Role owner | Are role/eligibility appropriate? | Role catalog version, owner authority |
| Data/application owner | Is resource scope appropriate? | Resource ownership and approval |
| SoD/control owner | Are there conflicts or exceptions? | SoD rules, findings, decisions |
| Provisioning operator/connector | How was access granted/removed? | Operation IDs and target results |
| Auditor | Is evidence sufficient/accurate? | Independent review notes, without self-granting access |

**Separation of Duties (SoD)** must verify **requester ≠ approver per policy**, self-approval, granting elevated access, and whether the same actor can alter/delete audits. One person holding `user-1042` and `admin-1042` remains **one logical identity**; comparing differing usernames is insufficient to allow self-review.

### Exceptions Are Not Permanent Approvals

An SoD/risk exception may be accepted under policy, but evidence must contain **exception ID, authorized approver, reason, scope, compensating controls, expiry, and remediation**. Without an expiration/owner, access drift can persist indefinitely.

## 16. Access Review, Recertification, and Reviewer Evidence

In an **access review**, an authorized person evaluates **already-existing** access, distinct from an access request prior to granting.

A review evidence item should contain:
- `campaignId`, `reviewItemId`, snapshot/cutoff, and entitlement/resource scope.
- Beneficiary identity ID, account ID, grant source, and risk tier.
- `assignedReviewerId` and `effectiveReviewerId`, role/data/app owner authority source.
- Self-review/SoD check; delegation, backups, and reassignment history.
- Decision `KEEP/REVOKE/MODIFY/ESCALATE/EXCEPTION`, reason code, and timestamp.
- Multi-stage/quorum conditions, conflicts between manager and data owner if any.
- Decision validity per **authority at decision time**.
- Remediation operation, target readback, residual access, and final status.

**`REVIEW_DECIDED` differs from `REMEDIATION_VERIFIED`.** When a reviewer clicks REVOKE yet the connector has not removed a direct grant or the API still Permits, the audit must record **PARTIAL**, not close as remediated.

### Avoiding Rubber Stamping

"1,000 items KEEPed in one minute" can be a review-quality risk signal; speed alone does not prove wrongdoing, but warrants **risk-based sampling, reason/owner checks, and evidence of sensitive access**. A "100% review completion" dashboard does not itself prove access is accurate.

## 17. PAM, Privileged Sessions, and Break-Glass Audits

Privileged access carries a large blast radius, so evidence must distinguish:

- **Eligible privileged assignment:** can the identity activate an elevated role?
- **Active/standing assignment:** when is the role active and on what scope?
- **PAM activation/session:** actor, approver, ticket/reason, start/end, step-up/MFA, session ID.
- **Direct cloud/SaaS grants:** are admin permissions granted outside PAM discovered?
- **Privileged operation:** which sensitive actions occurred and which resources were affected?
- **Session/credential termination:** post-Leaver/incident, is access still usable?
- **Break-glass:** who holds custody, emergency conditions, usage, and post-review.

An admin role removed from **eligible assignments** while an **active privileged session** remains open can create **residual access**. Evidence must show whether the platform terminates sessions or denies actions upon role changes, or merely waits for TTL.

### Session Recordings Are Not a License to View All Data

PAM session recordings can contain production data and sensitive information. Audit packages should store **session references, metadata, and targeted verification**, with separate viewing/retention permissions; do not expose recordings broadly to everyone with an auditor role.

## 18. Service, Machine, and Non-Human Identities (NHI)

**Service accounts, API clients, bots, CI/CD workloads, cloud principals, and machine certificates** do not have an HRIS manager in the personnel sense. They require a **service registry, owner/backup owner, purpose, and independent lifecycle**.

| Control Objective | Recommended Evidence |
| --- | --- |
| Identity has accountability | `serviceId`, owner, backup, environment, and service catalog version |
| Principal matches workload | Federation issuer/subject/audience, Kubernetes SA, cloud principal binding |
| Least privilege | Roles/permissions/action–resource–scope, risk, approval |
| Credential lifecycle | Secret/certificate metadata, issuer, `notAfter`, rotation/revocation references |
| SoD/privilege chain | Permission to impersonate/assume/grant roles, service→service trusts |
| Service Mover | Changed repo, namespace, environment, API, and computed `toKeep/toGrant/toRevoke` |
| Service retirement | Removed principals/trusts/roles/secrets/tokens, observed/runtime denial |
| Human owner Leaver | Transferred owner, reviewed secret custody, avoided wrongly deleting valid workloads |
| Detection/incident | Unowned/orphan NHIs, unused keys, exposed secrets, and remediation |

**An API key may have been issued for a service yet carry a former engineer's name.** When the engineer becomes a Leaver, do not simply disable the user and assume the integration is safe; migrate to a dedicated service principal or rotate/revoke personal credentials used in automation.

### Machine Certificates

TLS/mTLS certificate renewals must record **issuer/serial/fingerprint, SAN/URI, validity window, key rotation, deployment targets, and handshake verification**. `Certificate issued` does not automatically prove every Pod/load balancer is serving the new credential; and **renewing a certificate does not automatically revoke an RBAC role**.

## 19. Event Model: A Structured IAM Audit Record

An event serving audit purposes should not be free-form text like `user changed`. It needs identifiers, source, subject, action, scope, outcome, and correlation capability.

**Purely illustrative** JSON example, not a mandatory schema for SCIM, OpenTelemetry, or a vendor:

```json
{
  "eventId": "evt-iga-57291",
  "eventType": "IAM_ENTITLEMENT_REVOKE_VERIFIED",
  "schemaVersion": "1.0",
  "eventTime": "2026-11-23T03:15:30Z",
  "ingestedAt": "2026-11-23T03:15:32Z",
  "source": {
    "systemId": "finance-saas",
    "eventProducer": "iga-target-observer",
    "sourceRevision": "rev-104"
  },
  "correlation": {
    "traceId": "trace-5a61",
    "lifecycleEventId": "hr-mover-1042-v42",
    "accessRequestId": "req-180",
    "operationId": "op-revoke-991",
    "auditControlId": "JML_MOVER_REMOVE_OLD_ACCESS"
  },
  "actor": {
    "type": "SERVICE",
    "principalId": "iga-connector-prod"
  },
  "subject": {
    "identityId": "person-1042",
    "accountId": "saas-user-781",
    "lifecycleGeneration": 4
  },
  "target": {
    "systemId": "finance-saas",
    "tenantId": "tenant-vn",
    "entitlementId": "CRM_EXPORT",
    "grantSource": "DIRECT"
  },
  "action": "REVOKE",
  "desiredState": "ABSENT",
  "observedState": "ABSENT",
  "verification": {
    "method": "TARGET_READBACK",
    "observedAt": "2026-11-23T03:15:29Z",
    "scope": "DIRECT_ENTITLEMENT"
  },
  "outcome": "VERIFIED",
  "policyVersion": "iam-mover-v8",
  "dataClassification": "INTERNAL",
  "rawCredentialRecorded": false
}
```

**Do not include raw access tokens, session cookies, client secrets, private keys, OTPs, or passwords** in events. The illustrative identifiers above are not real secrets; in implementation, classify metadata as well since entitlement/tenant names can expose sensitive structure.

### Separating Actor, Beneficiary, and Evidence-Producing System

`actor` in the example is the **executing connector**, not the **employee whose access was revoked** and not the **approver**. Evidence should link these relationships separately so it never erroneously states "person-1042 removed their own access".

## 20. Correlation IDs, Causality, and Multi-System State

In an IAM workflow, a single task may traverse HRIS, queues, IGA, IdP, SCIM connectors, SaaS APIs, and an audit archive; each place has its own event ID.

```text
HRIS:  lifecycleEventId = hr-mover-1042-v42
IGA:   changePlanId     = change-208
IGA:   accessRequestId  = req-180
Queue: messageId        = msg-874
SCIM:  operationId      = op-revoke-991
Target: providerEventId = saas-event-550
Audit: evidenceBundleId = evb-2026q4-person1042
```

A good system stores **correlation mappings** and **time windows**; do not force one timestamp or request ID across every service.

### Independent States That Should Be Stored

| Layer | Example State | Must Not Be Interpreted As |
| --- | --- | --- |
| Approval | `APPROVED` | Target already holds the role |
| Provisioning request | `SUBMITTED` | Target processed it |
| Connector | `HTTP_204_RECEIVED` | Role actually gone across all grant paths |
| Target readback | `GROUP_MEMBERSHIP_ABSENT` | Direct grants/sessions disappeared |
| Runtime policy | `DENIED_ON_CHECKED_ACTION` | Every endpoint Denies |
| Evidence package | `COMPLETE_WITH_LIMITATIONS` | Zero remaining risk |

**Do not use "last arriving event wins"** for security decisions. An old Grant message can arrive after a Leaver Revoke due to out-of-order queues; **source version/lifecycle generation, idempotency, and fencing** are needed to prevent re-granting.

## 21. Time: Event Time, Effective Time, and Observed Time

IAM auditing involves at least seven distinct timestamps:

| Timestamp | Explanation |
| --- | --- |
| **`effectiveAt`** | When the HR/policy state takes business effect |
| **`eventTime`** | When the system generated the event |
| **`ingestedAt`** | When the pipeline received and recorded the event |
| **`observedAt`** | When the target was actually read/inspected |
| **`decidedAt`** | When the approver/reviewer made the decision |
| **`executedAt`** | When the connector or target executed the operation |
| **`verifiedAt`** | When policy verification criteria were satisfied |

For example, a Leaver takes effect at 17:00, yet the source event is received at 17:02, RP sessions are revoked at 17:04, and API Deny is verified at 17:06. Recording only `ticket closed at 17:03` skews timeliness reporting.

### Clock Skew and Ordering

Time synchronization is important yet **does not guarantee absolute ordering across all clocks**. When events arrive late or two regions experience clock drift, use **source sequences, versions, lifecycle generations, and causal relationships** to determine business order. In the audit package, specify timezones or use UTC consistently and document clock limitations.

## 22. Desired, Declared, Observed, and Effective Access

A frequent cause of flawed audit conclusions is treating desired configuration or attestations as actual permissions.

| State | Example | How to Gather Evidence |
| --- | --- | --- |
| **Desired** | IGA states person-1042 no longer has `CRM_EXPORT` | Versioned policy/role calculation |
| **Declared** | IaC/ticket sends command to remove grant | Approved change/config record |
| **Requested** | Connector calls target revoke | Request ID/HTTP status |
| **Observed** | SaaS API no longer shows direct entitlement | Target readback with timestamp |
| **Effective** | Export API from that principal returns Deny | PEP/authorization query or safe negative test |
| **Residual** | An old JWT still Permits until TTL | Token/session window, PEP checks, and exceptions |

A **readback** from a group endpoint may PASS while **effective access** remains via a directly granting resource policy. Audits need awareness of the **permission graph** and target observability. When runtime testing on production cannot avoid side effects, use **read-only effective-access queries, sandboxes, validated policy simulations**, or record control limitations.

**Completeness is a property of the proven scope**, not an absolute guarantee that no access exists outside scope.

## 23. Checking Evidence Quality: Sufficient, Accurate, Relevant, and Timely

An evidence bundle can be evaluated across these criteria:

| Criterion | Verification Question | Outcome When Missing |
| --- | --- | --- |
| **Relevance** | Does the record prove the exact control/action under review? | `NOT_RELEVANT` |
| **Completeness** | Right population, all stages/targets in scope? | `EVIDENCE_GAP` |
| **Accuracy** | Are identity/account/resource mappings accurate? | `CORRELATION_UNRESOLVED` |
| **Authenticity/provenance** | Are source/actor/issuer trusted and versioned? | `UNTRUSTED_SOURCE` |
| **Timeliness/freshness** | Is evidence from the right effective/decision time? | `STALE_EVIDENCE` |
| **Integrity** | Does the artifact remain intact relative to its protected version? | `INTEGRITY_FAILURE` |
| **Authorization** | Did the decision-maker have authority in scope? | `INVALID_APPROVAL` |
| **Independence** | Were SoD/reviewer conflicts bypassed? | `CONTROL_EXCEPTION_REQUIRED` |
| **Reproducibility** | Can sources/sampling/filters and outcomes be retraced? | `REPRODUCIBILITY_GAP` |
| **Privacy/security** | Were secrets/PII exposed beyond objective? | `SECURITY_FINDING` |

Not every control requires runtime negative tests, hash chains, or multiple reviewers. Yet **criteria must be defined upfront**, tied to risk tier and enforcement method, so conclusions are never arbitrarily elevated from `PARTIAL` to `VERIFIED`.

### Negative Evidence

"Did not observe active accounts" is only valuable when we know **the right system, right account ID, right timeframe, and right API were queried without system errors**. A query returning 0 rows due to collector permission errors or pagination limits is not proof of absent access.

## 24. Tamper Evidence: Hashes, Signatures, and Tamper-Resistant Storage

**Integrity** means modifications to evidence after recording can be detected or restricted. Mechanisms include:

| Mechanism | Where Useful | Limitations |
| --- | --- | --- |
| **SHA-256 digest** | Compares artifact bytes against protected digest | Hash of an incomplete file is still valid |
| **Digital signature** | Verifies signer source and bytes under trusted keys/chain | Does not prove signer had business decision authority |
| **Append-only/WORM storage** | Restricts altering/deleting records per config | Does not guarantee source event wasn't wrong |
| **Hash chaining** | Detects tampering/deletions within chain if anchor is trusted | If attacker alters both chain and anchor, detection isn't guaranteed |
| **Signed timestamp** | Supports verifying time per timestamp authority | Does not replace business effective time |
| **Independent archive/copy** | Reduces risk of target operator altering logs simultaneously | Requires access control and consistency management |
| **Write/read audit log** | Tracks who exported/altered/deleted evidence | The log itself also needs protection |

**Integrity ≠ completeness ≠ correctness.** A snapshot missing 100 accounts that is properly hashed and signed remains an **incomplete** snapshot.

### Canonicalization and Key Rollover

When signing JSON, define **byte representation/canonicalization** since field ordering, encoding, and newlines alter digests. Store `hashAlgorithm`, `canonicalizationVersion`, key/certificate ID, and how verifiers retrieve the right trust key. **Do not include private signing keys in audit bundles.**

### Separation of Duties for Audit Infrastructure

An actor authorized to grant admin rights should not simultaneously be able to arbitrarily edit/delete all evidence of those admin grants. Use append-only write permissions, separate key management, access reviews, and policy-driven backups/retention.

## 25. Pipeline for Collecting and Protecting Evidence

An evidence system can aggregate from multiple sources while protecting secrets:

```mermaid
flowchart LR
    HR["HRIS / Contracts / Registry"] --> ING["Authenticated ingestion"]
    IAM["IdP / IGA / Workflow / PAM"] --> ING
    T["Targets: SaaS / Cloud / Directory"] --> ING
    ING --> VAL["Schema validation + dedupe + source checks"]
    VAL --> RED["Redaction / minimization"]
    RED --> HOT["Immutable/controlled raw references"]
    RED --> NORM["Normalized event ledger"]
    HOT --> MAN["Evidence manifest + references"]
    NORM --> COR["Correlation + reconciliation"]
    COR --> MAN
    MAN --> AUD["Authorized auditor portal / export"]
    COR --> ALERT["Findings and SLA tracking"]
```

Principles:

1. **Authenticated sources:** collectors use least-privilege workload identities; verify issuer/system IDs per connector.
2. **Schema versioning:** distinguish event versions; do not parse ambiguous text messages.
3. **Deduplication:** event IDs and operation IDs prevent double-counting under at-least-once queues.
4. **Early redaction:** filter secrets before generating secondary logs/traces; sensitive raw artifacts go to separate controlled stores when needed.
5. **Least privilege:** auditors view only their assigned scope; producers cannot read/alter the whole archive.
6. **Retention and integrity:** per data classification, applicable requirements, and legal hold capability.
7. **Lineage:** preserve original event references, source versions, and transformation provenance.
8. **Error channel:** malformed/unparseable events route to `EVIDENCE_GAP`, never silently dropped.
9. **Observability:** monitor collector health, source lag, and missing partitions.
10. **Reconciliation:** independent target inventories detect out-of-band changes bypassing IGA.

**Dumping all raw logs into a SIEM does not equal a complete audit program.** SIEM is useful for security events, yet JML audits also require **policies, HR events, approvals, target states, and effective-time evidence**.

## 26. Privacy, Data Minimization, and Audit Security

Audit evidence can contain personal data, org structures, admin permissions, contract documents, or sensitive resources. Balance **verifiability and data minimization**.

| Data | Recommended Handling |
| --- | --- |
| Passwords/OTPs/access tokens/private keys | **Exclude from evidence exports**; record references/auth events |
| ID documents/biometric photos | Store proofing results/refs when appropriate, avoid copying originals by default |
| Emails/usernames | Export only if necessary; prefer stable identity IDs and pseudonymization where appropriate |
| IPs/devices/user-agents | Collect only per risk/incident goals, protect access and retention |
| Admin roles/entitlements | Classify as sensitive; reviewers/auditors view within scope |
| PAM sessions/recordings | Metadata/references and controlled viewing procedures |
| SoD/exception reasons | May hold HR/financial details; restrict access |
| Security incident evidence | Dedicated investigation store, chain of custody, legal hold when appropriate |
| Secret manager paths | Metadata can leak architecture; restrict per threat model |

**Do not set a fixed rule like "always retain 7 years" for every system** without basis in policy/applicable obligations. Retention depends on jurisdiction, contracts, data types, audit objectives, and legal obligations. Upon expiration, delete/anonymize per policy unless under valid legal hold.

### Auditors Are Not Automatically Entitled to Read Every Secret

An `AUDITOR` role may inspect **events, policies, metadata, and redacted evidence**, not automatically raw secrets or production data. Accessing evidence packages requires **object-level authorization**, MFA/step-up when appropriate, and auditing of read/export actions themselves.

## 27. Evidence Retention, Archival, and Legal Hold

An audit trail is valuable when retrievable **for the required period**, yet should not become an indefinite "shadow identity database".

Retention management must answer:
- **Which sources:** HR/IGA/IdP/SCIM/PAM logs, policy snapshots, readbacks, incident records.
- **Which data:** PII, privileged events, general operational events, secret references.
- **Why retain:** audit, operational, incident, contractual/legal obligations.
- **How long:** duration by data classification and applicable regulations, approved.
- **Who can read/export:** auditors, security, owners with role-based scoping.
- **How protected:** encryption, access logging, immutable storage/backups where appropriate.
- **Legal hold:** mechanism to suspend deletion for records relevant to a valid demand.
- **Disposal:** verifiable deletion/anonymization, avoiding stale copies lingering unnecessarily in exports/backups.

**Retention of summaries may differ from raw payloads.** **Attestation results/references** can be kept longer than sensitive detailed logs if policy allows and traceability remains sufficient.

## 28. Access Control for Evidence: Who Can View, Edit, Export?

An evidence platform needs clear role separation:

| Role | Appropriate Permissions | Restrictions |
| --- | --- | --- |
| **Event producer** | Write authenticated events to stream/scope | Cannot arbitrarily alter/delete stored events |
| **Evidence collector** | Read scoped sources, write raw references | Does not hold admin across all targets |
| **Evidence normalizer** | Produce normalized events with lineage | Cannot alter raw source content |
| **IGA operator** | Monitor remediation/provisioning | Cannot edit signed approval history |
| **Access reviewer** | View/decide assigned review items | Cannot access all employees/tenants |
| **Auditor** | Read/export scoped evidence | Cannot self-grant entitlements or access raw secrets |
| **Security incident handler** | Open investigation vault per incident authorization | Cannot use privilege for routine access |
| **Evidence retention admin** | Operate archive/hold per policy | Deletions require SoD and independent logs |

**Object-level authorization** is crucial: someone knowing `evidenceBundleId` must not download another tenant's bundle without permission. Do not enforce permissions merely by hiding UI buttons; enforce on the backend.

### Evidence of the Auditing Activity Itself

The audit platform must also **log access/export/change/retention operations**, without logging raw access tokens. For sensitive actions like deletion, enforce **dual control or approvals** when policy requires.

## 29. Audit Sampling and Reproducibility

Audits often sample by **risk, period, and population**, yet sampling methods must be clear enough to reproduce.

Example population:
- 800 Joiners in the quarter, including 30 privileged accounts.
- 110 Movers in sensitive groups.
- 125 Leavers, of whom 12 held local SaaS accounts.
- 48 service identities marked Retired.
- 60 active or recently expired SoD exceptions.

A sampling method may prioritize **100% of privileged Leavers** or high-risk groups depending on the control, plus statistical/non-statistical samples per the auditor's plan. **There is no universal sample size**; state rationale, sampling method, seed/filters if needed, selected counts, and exclusions.

### A Sample Record Should Contain

1. `sampleId` and population/cut-off version.
2. Selection criteria, risk tier, and record locator.
3. Control objective and expected evidence.
4. Evidence references, source/snapshot versions.
5. Test steps, observation time, and outcomes.
6. Auditor/reviewer, date, exception/finding reference.
7. Independent check or quality review when required by policy.
8. Limitations: which sources were unreachable or incompletely measured.

**Sampling only from IGA-known grants** can miss direct grants outside IGA. Population validation must precede sample selection if concluding on the entire environment.

## 30. Post-Audit Verification and Continuous Reconciliation

Auditing should not happen only when a report export is requested. **Continuous reconciliation** detects permission changes after tasks close.

Example:
- Review decides REVOKE, target readback PASSes at 10:00.
- An old GitOps controller re-applies the role manifest at 10:05.
- Without drift monitoring, the report stays "VERIFIED" even though access returned.

An effective mechanism:
1. Compute **desired entitlements** from current policy/JML sources.
2. Read **observed entitlements** from targets/IdP/PAM/cloud.
3. Analyze direct grants, group inheritance, trust, and resource-side policies.
4. Detect drift, orphan identities, stale roles, and unapproved permissions.
5. Open findings with owners, risk, due dates, and operation IDs.
6. Revoke/modify per authority/SoD, read back, and run runtime tests as appropriate.
7. Track permissions **reappearing** after remediation.
8. Feed findings back into access reviews, role cleanup, and onboarding improvements.

**Do not delete roles arbitrarily just because they differ from desired state** if valid exceptions or unassessed production dependencies exist. Reconciliation must recognize **policy exceptions and grant provenance**, not simply subtract role ID strings.

## 31. Evidence Package: Organizing Dossiers for Auditors

A structured **evidence bundle** helps auditors understand **scope, sources, relationships, and limitations** without piecing together scattered logs.

```text
Evidence bundle
  |-- manifest (control, period, systems, population definition)
  |-- source records (HRIS/contract/service registry refs)
  |-- identity-account mappings and versions
  |-- policy and SoD versions / owners
  |-- request, approval, reviewer assignments/decisions
  |-- connector operation ledger
  |-- target observed and effective access checks
  |-- exception/finding/remediation references
  |-- quality checks and limitations
  |-- integrity/access/retention metadata
```

### Illustrative Manifest JSON

```json
{
  "evidenceBundleId": "evb-jml-2026q4-1042",
  "auditControlId": "LEAVER_ACCESS_TERMINATION",
  "auditPeriod": {
    "start": "2026-10-01T00:00:00Z",
    "end": "2026-12-31T23:59:59Z"
  },
  "subject": {
    "identityId": "person-1042",
    "lifecycleGeneration": 4
  },
  "scope": {
    "targets": ["idp-prod", "finance-saas", "pam-prod"],
    "tenantId": "tenant-vn"
  },
  "sourceReferences": [
    {
      "type": "HRIS_LEAVER",
      "eventId": "hr-leaver-1042-v47",
      "effectiveAt": "2026-11-23T09:00:00Z"
    }
  ],
  "decisionReferences": ["decision-593"],
  "operationReferences": ["op-disable-901", "op-revoke-902"],
  "observationReferences": ["target-snapshot-551", "runtime-check-674"],
  "verification": {
    "decisionCompleted": true,
    "deprovisioningVerified": false,
    "status": "PARTIAL",
    "openFindingId": "finding-2026-151"
  },
  "integrity": {
    "hashAlgorithm": "SHA-256",
    "digest": "DIGEST_CALCULATED_BY_EXPORT_PIPELINE",
    "canonicalization": "documented-v1"
  },
  "containsRawSecrets": false
}
```

`digest` here is an **illustrative placeholder**, not a valid hash. In real implementations, compute digests over **predefined artifact bytes/canonical representations**, protect the digest value, and verify during export workflows.

**Do not obscure a `PARTIAL` status** when exporting audit packages. Record owners/findings and verification limits so recipients accurately understand residual risk.

## 32. Pseudocode for Validating a Bundle Against a Control Objective

```text
validateIdentityAuditEvidence(bundle, control):
    require bundle.controlId == control.id
    require bundle.scopeAndPeriodAreDocumented()
    require populationManifest.isCompleteForControl(control)
    require sourcesAreTrustedAndVersioned(bundle)
    require identityAccountCorrelation.isUnambiguous(bundle.subject)

    for evidence in bundle.references:
        if not verifyAccessAndIntegrityAsRequired(evidence):
            return EVIDENCE_INTEGRITY_OR_SOURCE_GAP
        if evidence.observedAt not in acceptableControlWindow(control):
            return STALE_OR_OUT_OF_SCOPE_EVIDENCE

    if control.requiresApproval():
        if not approverAuthority.wasValidAtDecisionTime(bundle):
            return INVALID_APPROVAL
        if control.requiresSoD() and not sodEvaluation.isSatisfied(bundle):
            return UNRESOLVED_SOD_FINDING

    if control.isJoiner():
        require accountCreationMatchesApprovedStartAndRoles(bundle)
    if control.isMover():
        require oldEntitlementsReconciledToDesiredState(bundle)
    if control.isLeaver():
        require disabledAccountsAndTokensHandledPerSLA(bundle)

    if bundle.hasRevocationDecisions():
        if not operations.areCorrelatedToTargets(bundle):
            return EXECUTION_EVIDENCE_GAP
        if operations.hasUnknownOrPartialOutcomes(bundle):
            return PARTIAL
        if not targetReadbackMatchesDesiredState(bundle):
            return RESIDUAL_ACCESS
        if control.requiresRuntimeNegativeTests():
            if not authorizedTestsSupportExpectedDeny(bundle):
                return RESIDUAL_ACCESS_OR_EVIDENCE_GAP

    if bundle.openExceptionsWithoutApprovedRiskTreatment():
        return FINDING_REQUIRED

    return VERIFIED_WITH_DOCUMENTED_SCOPE_AND_LIMITATIONS
```

This is **pseudocode**, not a ready-made API. In real systems, not every control requires every check; the model must **version control requirements** and handle sources lacking readback transparently.

### Note on Authority at Historical Time

If an approver is now a Leaver, **do not automatically invalidate valid decisions made before they departed**. `wasValidAtDecisionTime` must rely on authority history by effective date/version. Conversely, if they lacked authority at signing time, that is an issue even if the UI allowed clicking Approve then.

## 33. Illustrative SQL Audit Queries and Limitations

In a system with a normalized ledger, auditors can find Leavers **lacking access-revocation evidence**. The SQL examples below assume an **internal schema**, not standard DDL/SQL for all IAM products.

```sql
SELECT
    l.identity_id,
    l.lifecycle_event_id,
    l.effective_at,
    l.source_version,
    a.target_system_id,
    a.account_id,
    a.observed_active,
    a.observed_at
FROM leaver_events AS l
JOIN target_account_observations AS a
  ON a.identity_id = l.identity_id
WHERE l.effective_at <= :audit_cutoff
  AND a.observed_at >= l.effective_at
  AND a.observed_at <= :audit_cutoff
  AND a.observed_active = TRUE;
```

**Query caveat:** one identity may have **multiple observations** before/after disable time. The SQL above finds *any active observation in the window*; it **does not automatically prove the account remained active at the audit cutoff**. To prove **latest state**, select the **latest trusted record per target/account at or before cutoff** and verify sufficient freshness; also inspect roles/sessions/tokens not covered by `observed_active`.

When a source has not sent post-Leaver observations, do not return "zero rows means PASS". A separate **missing observations** query is needed, marking `UNKNOWN/EVIDENCE_GAP`.

### Query to Find Targets Missing Observations

```sql
SELECT l.identity_id, l.lifecycle_event_id, t.target_system_id
FROM leaver_events AS l
CROSS JOIN required_targets_for_control AS t
LEFT JOIN target_account_observations AS a
  ON a.identity_id = l.identity_id
 AND a.target_system_id = t.target_system_id
 AND a.observed_at >= l.effective_at
WHERE l.effective_at <= :audit_cutoff
  AND a.account_id IS NULL;
```

This second query is also illustrative: in practice, **required targets must be determined per the identity's account inventory and scope**, rather than unconditionally cross-joining all targets to everyone. That avoids false missing reports while not omitting apps excluded from the manifest.

## 34. Timeliness and Audit Evidence Quality KPIs

| KPI | Must Explain Denominator/Measurement |
| --- | --- |
| **Identity correlation coverage** | Share of accounts accurately linked to identity/owner |
| **Population extraction coverage** | Share of in-scope targets/entitlements collected |
| **Joiner provisioning timeliness** | From effective start to provisioned/verified access |
| **Mover stale entitlement count** | Old access remaining post-role-change and SLA |
| **Leaver effective revocation latency** | From effectiveAt to target/API Deny per control |
| **Approval evidence coverage** | Share of elevated grants with valid approver authority and SoD |
| **Access review decision completion** | Share of review items with valid decisions |
| **Review remediation verified** | Share of REVOKE/MODIFY checked by readback/runtime |
| **Direct-grant drift rate** | Grants outside IGA/approved policy detected |
| **Privileged orphan sessions** | PAM/cloud sessions or credentials remaining post-revocation |
| **NHI ownerless count** | Service/machine principals lacking owner/backup |
| **Audit evidence freshness** | Latency across event→ingest→observation→export |
| **Integrity validation rate** | Artifacts passing source/digest/signature checks per policy |
| **Open evidence gap backlog** | Items missing mapping, source, approval, or readback |
| **Evidence export time** | Time to build controlled packages without leaking secrets |
| **Repeat finding rate** | Policy/provisioning/correlation failures recurring across periods |

**A 100% reviewer decision rate does not equal 100% excess access revoked.** Reports should separate **control design**, **operational performance**, **remediation verification**, and **open risk**, segmented by privileged/high-risk where needed.

An overall dashboard can track **SLAs**, yet partial residual access must be raised as findings with **owners, due dates, compensating controls, and recheck methods**, rather than buried in averages.

## 35. Common Mistakes in Identity Audit Evidence

**1. "Having logs means having evidence."** Logs lacking control context, identity mappings, or effective access may not support conclusions.

**2. "IdP disabled means all SaaS sessions were revoked."** RP sessions, refresh tokens, and JWT/PAM sessions have independent lifecycles.

**3. "SCIM returning 204 means access is blocked."** Direct grants, resource policies, and tokens may persist.

**4. "A snapshot with a valid hash has a complete population."** Hashing protects bytes, not source completeness.

**5. "Email suffices as a user ID."** Emails change/collide/get reused; stable IDs must be correlated.

**6. "Current manager signs in place of former manager in audit history."** Authority must match decision time, without altering history.

**7. "If access was requested, it had approval."** Requester, approver, reviewer, and connector actor play different roles.

**8. "SoD only needs to compare two usernames."** One identity can own multiple accounts, and conflicts can arise via inherited access.

**9. "Ticket close time is access revocation time."** Target observations and runtime policy evidence are required.

**10. "No anomalous logs found means no anomalous access."** Logging coverage/retention has limits.

**11. "Auditors get to read every secret to verify."** Evidence should use metadata/references and least privilege.

**12. "One summary dashboard replaces per-target verification."** Scope, sampling, and independent sources are needed where appropriate.

**13. "Service identities need no auditing since they aren't employees."** Service keys, cloud principals, and federation trusts carry large blast radii.

**14. "Owner Leaver means deleting every workload they ever created."** Human ownership transfer differs from service retirement.

**15. "Once VERIFIED, access cannot return."** GitOps/controllers/direct grants can re-provision; reconciliation is needed.

**16. "Audit reports don't need exceptions/limitations."** Overbroad conclusions when `PARTIAL/UNKNOWN` persist violate auditing principles.

**17. "A query returning 0 rows means all accounts are clean."** It must be proven the source query ran properly, with sufficient permissions and complete population.

**18. "Putting raw tokens in audit evidence for easy tracing."** Creates new exposure and compromises audit store safety.

## 36. Identity Audit Evidence Test Matrix

Use sandboxes/synthetic data and **read-only or authorized** checks. Never disable real accounts or attempt unauthorized real-data access just to generate audit logs.

| ID | Scenario | Required Result |
| --- | --- | --- |
| IA-01 | Joiner has HRIS event and valid start date | Source and validity evidence linked to account |
| IA-02 | Joiner not yet at start date yet account active | Detect violation per policy |
| IA-03 | Identity proofing lacks source/assurance reference | Evidence gap, do not fake proofing PASS |
| IA-04 | Two accounts share email across tenants | Do not wrongly merge into one identity |
| IA-05 | User changes email after Mover | Correlation holds via stable IDs |
| IA-06 | Local account absent from IdP inventory | Population reconciliation detects it |
| IA-07 | SaaS direct grant outside IGA | Detected or stated as limitation |
| IA-08 | Mover receives new access while old remains | Report residual/privilege creep |
| IA-09 | Late HRIS Mover event arrives after newer Leaver | Version/generation blocks re-grant |
| IA-10 | Reviewer changes manager mid-campaign | Authority verified at decision time |
| IA-11 | Reviewer self-approves via another admin account | SoD/identity correlation catches conflict |
| IA-12 | SoD exception expired | Finding and remediation/escalation |
| IA-13 | Leaver disabled at IdP yet RP session remains | Do not mark fully revoked |
| IA-14 | Leaver retains PAT/SSH key/local SaaS admin | Account/credential evidence detects it |
| IA-15 | Self-contained JWT still valid | Residual window and runtime policy clear |
| IA-16 | SCIM Group remove PASSes, direct grant remains | Remediation PARTIAL |
| IA-17 | Connector times out after execution | Readback resolves, do not guess result |
| IA-18 | Target replica returns old role post-commit | Consistency window recorded |
| IA-19 | Rehire with same email, different generation | Old roles/sessions not restored |
| IA-20 | Guest sponsor expired yet home IdP still logs in | Resource organization blocks local access |
| IA-21 | Service account owner is Leaver | Transfer owner, do not auto-delete prod service |
| IA-22 | Retired workload retains federation trust | Audit finding and remove trust/credentials |
| IA-23 | PAM eligible removed yet active session remains | Privileged residual risk detected |
| IA-24 | Break-glass used in emergency | Approval/justification/post-use audit per policy |
| IA-25 | Role catalog permissions expand without binding change | Impact review detects new blast radius |
| IA-26 | A target lacks a readback API | Evidence gap not treated as PASS |
| IA-27 | Collector misses a tenant due to pagination | Completeness test FAILs |
| IA-28 | Event emitted twice | Dedupe/idempotency does not double-count grants |
| IA-29 | Event has skewed timestamp or missing timezone | Time-quality check flags it |
| IA-30 | Evidence bundle modified by one byte post-export | Hash/signature validation detects it |
| IA-31 | Hash valid yet snapshot missing population | Completeness still FAILs |
| IA-32 | Audit actor and beneficiary wrongly given same ID | Actor/source mapping validation |
| IA-33 | Out-of-scope user calls API to read other tenant evidence | Backend Denies, no PII leaked |
| IA-34 | Raw access token present in audit logs | Redaction/data security test FAILs |
| IA-35 | Auditor samples from population missing direct grants | Population control detects limitation |
| IA-36 | GitOps re-grants recently revoked entitlement | Continuous reconciliation creates finding |
| IA-37 | SQL returns zero rows due to extraction failure | Do not conclude "no findings" |
| IA-38 | Reviewer clicks REVOKE yet connector hasn't run | Decision complete, remediation incomplete |
| IA-39 | No authentication logs due to expired retention | Do not infer "no misuse"; record limitation |
| IA-40 | Evidence export is `PARTIAL` yet dashboard says `COMPLETE` | Mismatch detected and fixed |
| IA-41 | Client token with wrong audience used to call API | PEP Denies, sourced authz test |
| IA-42 | Policy/owner changes mid-audit | Versions and historical authority preserved |

**Test results should distinguish `PASS`, `FAIL`, `SKIPPED_UNSUPPORTED`, `EVIDENCE_GAP`, or `BLOCKED_ENVIRONMENT`.** Never turn "unobservable" into PASS. Cover at least three layers: **population/source**, **decision/workflow**, and **target/effective-access verification**.

## 37. End-to-End Scenario: An Employee Transfers Roles Then Leaves

An enterprise operates **HRIS, an OIDC/SSO IdP, IGA, CRM, Finance SaaS, PAM, and several service accounts**. Employee **Ha** has `identityId=person-1042`, a local CRM account, IdP/RP sessions, and a `SALES_EXPORTER` role directly assigned in CRM.

### Phase A — Joiner Evidence

HRIS verified start date and manager. IGA recorded birthright grants and Sales role approvals per catalog; SCIM created the application User. Audit stored **HRIS event ID, policy version, identity mapping, target account ID, approvals, and target readback**. The IdP authentication event after the effective date proved Ha logged in validly; it **does not replace evidence that roles were granted properly**.

### Phase B — Mover to Finance

On Nov 23, HRIS emits `MOVER` version 42; desired state removes `SALES_EXPORTER` and grants `FINANCE_REPORT_READER` in tenant VN. IGA generates a change plan, the new manager confirms business need, the Finance owner checks scope, and the SoD engine evaluates payment permissions.

In the audit, events link via `lifecycleEventId` and operation IDs; early-period snapshots still show `SALES_EXPORTER`, yet that is a **snapshot prior to the change**, not evidence that the permission remains valid.

### Phase C — SCIM Succeeds While Direct Grant Remains

The connector removes a CRM Group via SCIM and receives `HTTP 204`. Target readback discovers `SALES_EXPORTER` is still assigned via a **local direct grant**. The CRM export API still Permits. The system records:
- `GROUP_REMOVAL_VERIFIED`;
- `DIRECT_GRANT_REMEDIATION_REQUIRED`;
- `EFFECTIVE_ACCESS_NOT_REVOKED`.

The application owner remediates the direct grant via a separate API. Only when CRM API/PEP Denies within verified scope does the item transition to `REMEDIATION_VERIFIED`. The audit retains earlier failure states to show the remediation journey.

### Phase D — Reviewer Authority and SoD

A former Sales reviewer became Mover/Leaver before signing off. IGA must check **authority at decision time** and reassign when needed. If a user's admin account self-approves their own entitlement, SoD controls must detect it via **canonical identity ID**, not just username. Invalidated decisions are marked `INVALIDATED` with a reason, without erasing traces.

### Phase E — Leaver and Residual Tokens

Ha leaves. HRIS emits `LEAVER` version 47 with effectiveAt. IdP disables the account, RP sessions/refresh tokens are handled per integration; SCIM removes User/Groups, PAM removes roles/sessions. A previously issued JWT may still be accepted by APIs if resource servers verify only signature and `exp`. The audit documents the **residual access window** and blocking measures, avoiding claiming "immediate" without evidence.

### Phase F — Reconciliation and Audit Package

The evidence bundle fully records: HRIS lifecycle versions, role catalog version, approvals/SoD, SCIM/CRM/PAM operation IDs, readbacks, runtime checks, open exceptions, and integrity metadata. One region lacking target observation is marked `EVIDENCE_GAP` with owner/SLA, never hidden when exporting to auditors.

If Ha is rehired, the identity registry can retain historical linkage yet assign a **new lifecycle generation**; old sessions/grants are not auto-restored. Meanwhile, a service account previously managed by Ha requires **owner transfer and credential review**, rather than shutting down a production workload unrelated to Ha's personal access.

**Scenario conclusion:** good audit evidence demonstrates **source → decision → execution → observation → conclusion**, and openly discloses **where evidence is insufficient for a complete conclusion**.

## 38. Checklist for Building Audit Evidence in Identity Audits

1. **Control objective:** are audit questions and PASS/FAIL criteria clearly defined per policy?
2. **Scope:** do period, target systems, tenants, identity types, entitlement sources, and exclusions have an approved manifest?
3. **Population completeness:** are HRIS/IGA/IdP/targets/PAM/service registries reconciled to spot local/direct grants?
4. **Identity correlation:** are canonical IDs accurately bound to provider account IDs, without relying on email alone?
5. **Source provenance:** does every record have producer, source version, effective/observed times, and clear authority?
6. **Joiner:** is there evidence of proofing, account creation, effective date, policy/approvals, and readbacks?
7. **Mover:** were both `toGrant` and `toRevoke`, SoD, and remaining old permissions checked?
8. **Leaver:** is there evidence blocking IdP, SCIM, SaaS, PAM, sessions/tokens, and runtime?
9. **Rehire:** is there lifecycle generation so old sessions/roles are not re-granted?
10. **Guest:** are sponsor/contract and receiving-tenant resource owner recorded with valid authority?
11. **Service/NHI:** do machine identities have owners, trust, roles, certificates/credentials, and offboarding evidence?
12. **Authentication:** do IdP/SSO/MFA logs include actor, assurance, time, without storing secrets?
13. **OAuth/OIDC/SAML:** are ID tokens, access tokens, RP sessions, and token revocation semantics distinguished?
14. **RBAC/ABAC/PBAC:** are policy versions, action/resource/tenant, and PEP effects properly verified?
15. **Access request:** are requester/approver/beneficiary/connector actors separated with clear correlation IDs?
16. **SoD:** are self-review, impersonation rights, and toxic role combinations tested/exceptioned?
17. **Review/recertification:** do reviewer authority, decisions, multi-stage/quorum, and remediation have separate evidence?
18. **PAM:** are eligible/active/sessions, break-glass, and direct privileged grants inspected?
19. **SCIM/Directory:** are API responses, readbacks, and effective access at the application separated?
20. **Desired/observed:** is effective access reconciled against policy, including nested/direct/resource-policy grants?
21. **Session residuals:** are JWT TTLs, refresh tokens, and RP/IdP/PAM sessions handled on Mover/Leaver?
22. **Time:** do event/effective/ingest/observed/verified timestamps include timezones, source versions, and clock assumptions?
23. **Integrity:** do artifacts have sources, versions, tamper-evidence when needed, without confusing hashes with completeness?
24. **Log security:** are collectors authenticated, sources least-privileged, secrets redacted pre-ingest, and access audited?
25. **Privacy:** are raw passwords, tokens, private keys, and excess PII omitted; do retention/legal hold have policies?
26. **Object-level access:** do auditors/reviewers view only granted bundles/tenants, enforced by the backend?
27. **Sampling:** are populations, cutoffs, risk-based samples, and excluded records reproducible?
28. **Negative evidence:** do "no access found" results prove queries ran on the right source/scope/timing?
29. **Failures:** do timeouts, queue retries, duplicate/out-of-order events, and missing readback APIs have clear statuses?
30. **Findings:** do `PARTIAL`/`UNKNOWN` items have owners, risk, due dates, and compensating controls, never misclosed?
31. **Continuous reconciliation:** are manual grants or GitOps re-granting revoked permissions detected?
32. **Audit package:** are manifest, linked source/policy/decision/operation/observations, and limitations present?
33. **Metrics:** are review completion separated from verified remediation and Leaver effective revocation latency?
34. **Testing:** are population, control authority, target/runtime, and privacy/integrity all tested?
35. **Closure:** is `VERIFIED` concluded only for proven scope, without extrapolating beyond observations?

**Audit evidence is the foundation that turns an IAM claim into a verifiable conclusion.** When evidence links **identities and Joiner–Mover–Leaver events**, granting/decision authority, **IdP/SSO/SCIM/RBAC/ABAC/PAM** configurations, statuses of **service/workload identities**, plus readbacks and runtime authorization, organizations can distinguish **"requested/approved/command dispatched"** from **"access is actually accurate or blocked"**. Protecting integrity, completeness, timeliness, privacy, and reproducibility of records reduces **residual access**, improves reconciliation effectiveness, and builds a more trustworthy Identity Audit program.
