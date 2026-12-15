# Third-Party Audit: Auditing Third-Party Identities and Access

## 1. What is third-party audit in IAM?

**Third-party audit** is the activity of collecting, reconciling, and evaluating evidence regarding the identities, accounts, and access rights of **non-internal personnel** principals: contractors, supplier employees, partners, outsourcing firms, consultants, and machine-to-machine integrations. Its goal is to prove permissions were granted to the **right person, for the right purpose, within the right scope, for the right duration**, monitored, and revoked when the collaboration ends.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, third-party audits must align closely with **Joiner–Mover–Leaver (JML)**: verifying individuals introduced by partners; provisioning accounts via IdP/SSO or federation; assigning permissions via RBAC/ABAC; updating upon contract, role, or sponsor changes; and deprovisioning via SCIM/APIs when contracts expire. Unlike full-time staff, HRIS data may **not cover** external identities. Thus, each identity needs a verified origin and an explicit internal sponsor/owner.

**Distinction:** third-party identity audits are not synonymous with full vendor compliance audits (financial, legal, infrastructure security). This scope focuses on accounts, authentication, authorization, entitlements, sessions/credentials, lifecycle events, and IAM operational evidence. Its findings can feed into broader vendor risk assessments.

## 2. Specific risks of external identities

| Risk | Manifestation | Evidence to inspect |
|---|---|---|
| No authoritative identity source | People who left a vendor stay in SSO groups | Sponsor records, verification sources, and current status |
| Expired rights unrevoked | Contractor still accesses repo past end date | Contract end date, effective grants, and API tests |
| Over-reliance on partner IdP | Partner disables user yet app keeps old session | Federation logs, session/token policies, access tests |
| Shared accounts | Multiple people share one vendor account | Identity mappings, sign-in logs, control contracts |
| Out-of-scope permissioning | Partner reads another tenant's or project's data | RBAC/ABAC policies, PEP decisions, and access tests |
| Sponsor resigns | Vendor account loses internal owner | Sponsor inventory and reassignment workflow |
| Directly granted permissions | Local app roles absent from IAM | Application entitlement exports and reconciliation |
| Residual machine credentials | Integration API keys lack owner/expiry | Secret inventory, rotation/revocation evidence |
| Insufficient logs | Cannot prove who approved or revoked | Correlation IDs, immutable audit trails, and completeness |

Audits must evaluate **effective permissions in applications**, not merely the status of a user object in an IdP. For instance, an IdP may show an account inactive while a local SaaS account or personal access token continues working.

## 3. Defining scope, criteria, and accountable parties

Define scope before sampling: vendors, applications, data systems, tenants, environments, account types, and timeframes. For units holding high privileges such as infrastructure administration or sensitive data handling, prioritize full coverage over random sampling.

| Role | Audit responsibility |
|---|---|
| Business sponsor | Confirm access need and contract status |
| Vendor/partner manager | Verify partner contacts, durations, and change-notification workflows |
| IAM Operations | Supply inventory, provisioning/deprovisioning records, reconciliation |
| Application owner | Confirm permissions and test at target applications |
| Security / IAM Governance | Set policies, assess SoD, privileges, and exceptions |
| Internal auditor | Evaluate evidence independently, log findings, and track remediation |
| Third-party IdP administrator | Provide federation/origin evidence per agreement |

One individual may wear multiple hats in small organizations, yet **self-approval rights** and conflicts of interest must be governed by policy. Never treat a vendor self-attesting "all accounts are valid" as sole evidence.

Core audit questions:

1. From which source was the external identity created, and does it have a valid sponsor and expiry?
2. Who approved permissions, which policies applied, and are there exceptions?
3. What data or operations can the identity access in each application?
4. When sponsors, roles, or contracts changed, which permissions were updated?
5. Upon termination, how long elapsed from effective date until **zero permissions actually remained**?
6. Are there machine accounts, credentials, tokens, or local grants outside governance scope?
7. Is there sufficient trail to substantiate conclusions and assign drift remediation?

## 4. Architecture of data flows to audit

~~~mermaid
flowchart TD
    V[Vendor / Partner identity source] --> F[External IdP / Federation]
    B[Business sponsor / Contract system] --> I[IAM Governance / Lifecycle]
    F --> I
    I --> P[RBAC / ABAC / SoD policy]
    P --> A[Approval & expiry]
    A --> D[Local IdP / Directory]
    D --> S[SSO session and claims]
    A --> C[SCIM / API provisioning]
    C --> T[Application / SaaS / Repository]
    S --> T
    T --> R[Readback effective access]
    R --> L[Audit / Reconciliation]
    I --> L
    L --> X{Approved desired state?}
    X -->|Yes| Q[Evidence and certification]
    X -->|No| E[Finding / Remediation / Retest]
~~~

Diagrams vary by real model: some systems use **B2B federation** without local accounts, some applications keep "shadow accounts," while legacy systems support only manual workflows. Audits must document access paths **bypassing central SSO**.

Three concepts to separate:

- **Desired state:** identities and entitlements valid under active contracts, sponsors, policies, and approvals.
- **Reported state:** outcomes self-reported by IAM/SCIM/connector workflows.
- **Observed state:** actual accounts, groups, direct grants, tokens/sessions, and access capabilities at targets.

Report PASS only if observed state converges to desired state within the approved deadline.

## 5. Auditing source data, identifiers, and contracts

Fields to inventory:

~~~yaml
externalIdentity:
  immutableId: ext-person-041
  organizationId: vendor-acme
  identityType: CONTRACTOR
  sponsorId: internal-sponsor-017
  source: partner-registry
  verifiedAt: "2026-12-01T03:00:00Z"
  contractStartAt: "2026-12-01T00:00:00Z"
  contractEndAt: "2027-02-28T17:00:00Z"
  status: ACTIVE
  approvedAccess:
    - project.alpha.read
  allowedTenant: sandbox-partner
~~~

This is synthetic data and an illustrative schema. In real systems, verify `immutableId` or stable linking keys rather than relying solely on email. A partner employee changing emails, switching companies, or being rehired must never automatically inherit another identifier's rights.

Source checklist:

1. Does every identity have an active accountable owner/sponsor?
2. Do contracts, projects, and `contractEndAt` have trustworthy sources and update timestamps?
3. Is there a partner notification process when users resign or change roles?
4. Were expired accounts suspended or deprovisioned within SLA?
5. Do vendor statuses match application rights?
6. Do approved exceptions carry justification, scope, approver, and expiry?
7. Are there duplicate records, orphans, or accounts lacking a verifiable human principal?

Accounts lacking a sponsor should be classified **UNKNOWN/ORPHANED** and escalated, never assumed valid solely due to recent logins.

## 6. Auditing Joiner–Mover–Leaver for third parties

### Joiner: verification and provisioning

When a partner requests adding a newcomer to a project, audits need trails of **verified identity**, sponsor, unexpired contract, permission approval, account provisioning, and readback. Check that ineligible users or logins prior to `effectiveAt` cannot exercise access early. Admin privileges, sensitive data rights, or multi-tenant access require independent approval per policy.

### Mover: changing projects, sponsors, or scope

Vendor Movers may not appear in HRIS, so partner/contract registries must push events. Example: a contractor shifts from `project-alpha` to `project-beta`: beta rights are granted upon approval, while alpha rights must be stripped if no longer needed. Check inherited permissions via nested groups, local roles, and shared ACLs. If temporary handover is needed, exceptions require expiries and accountable owners.

### Leaver: contract end or emergency termination

At `contractEndAt` or upon valid termination notice, interactive access must be blocked and entitlements revoked at targets. Check SSO, sessions, access/refresh tokens, local accounts, PATs, API keys, and VPN per scope. Never assume partner IdP user disablement instantaneously expires all app sessions: self-contained JWTs remain accepted until `exp` if resource servers verify only signatures. Reconcile deadlines, revocation mechanisms, and API test results.

### Contract renewal or re-engagement

Never automatically re-open all historical permissions when a contractor returns. Require re-verifying status, sponsor, effective dates, and fresh entitlements under current approvals. Old records may be linked via stable identifiers if policy allows, yet **old permissions never automatically come back to life**.

## 7. Auditing federation, SSO, and authentication

For B2B SAML/OIDC, inspect:

| Control point | Audit content |
|---|---|
| Trust relationship | IdP/issuer, audience, redirect/ACS, certificates, and key trusts remain valid |
| Subject mapping | `NameID`/`sub` points to right external identity, no email-based user merging |
| Authentication assurance | MFA or assurance claims match sensitivity level |
| Conditional access | Device, location, risk policies if present are not bypassed |
| Session lifecycle | Timeouts, refreshes, logouts, and revocations follow policy |
| Disabled identity | Expired users cannot open new sessions, even via local paths |
| Failure mode | When partner IdP or PIP fails, applications fail safely per policy |

**Operational testing** should check valid assertions/tokens, expired tokens, wrong issuers/audiences, and sessions issued prior to termination events. Many applications trust partner IdPs for authentication while managing permissions locally; measure AuthN and AuthZ separately.

Where a partner shares one common account across multiple staff, the service-receiving organization typically cannot attribute actions individually. Log a finding, check identity-management contract clauses, and pursue individual accounts or separate workload authentication.

## 8. Auditing RBAC/ABAC, tenant boundaries, and SoD

Test permissions along the quadruple **subject–action–resource–context**. For example, a vendor may view Project Alpha data yet cannot export all customer records or access another customer's tenant.

| Subject | Action | Resource | Expectation |
|---|---|---|---|
| Active Vendor Alpha | `document.read` | Project Alpha | ALLOW |
| Active Vendor Alpha | `document.read` | Project Beta | DENY |
| Active Vendor Alpha | `customer.export.all` | CRM | DENY |
| Expired Vendor Alpha | `document.read` | Project Alpha | DENY |
| Approved partner support | `ticket.read` | Assigned ticket | ALLOW |
| Vendor without admin approval | `iam.role.admin` | IAM console | DENY |

**RBAC** indicates which roles hold which permissions; **ABAC** restricts by organization, project, tenant, contract status, data classification, or environment. When required attributes are missing or stale, failure behavior must follow policy; avoid fail-open on sensitive resources.

Check SoD where a contractor could both create and approve transactions prohibited by workflow. Special privileges need independent approval, rationale, expiry, and auditing. Do not inspect group memberships alone: permissions through nested groups, direct ACLs, or local roles can yield unintended effective entitlements.

## 9. Auditing SCIM provisioning and application synchronization

SCIM 2.0 generally supports creating users, updating attributes, memberships, and `active=false`; yet apps handle sessions and direct roles differently. For every change, reconcile **request, response, readback, and actual authorization**.

Illustrative deactivation example:

~~~http
PATCH /scim/v2/Users/vendor-user-041
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
~~~

Audit scenarios requiring attention:

1. Duplicate `externalId` or email: avoid creating two identities or revoking the wrong person.
2. Timeout after app processed request: look up before retrying to avoid duplicate grants/accounts.
3. `429` or `5xx`: bounded retry/backoff; alert if breaching SLA.
4. Out-of-order events: older Mover must not restore permissions after a newer Leaver.
5. `404` on revoke: verify mappings and actual state rather than assuming revoked.
6. Connector updates IdP groups yet misses local roles: reconciliation must catch it.
7. One target fails: surface partial failures and owner-assigned remediation.

An `active=false` event must be read back, yet logins and API calls must still be tested before concluding access ceased.

## 10. Auditing service accounts and third-party-managed integrations

Vendors may operate bots, data-sync agents, webhooks, or service principals. They do not log in interactively with MFA like employees, instead using certificates, workload federation, OAuth client credentials, or API keys.

Verify:

- Each machine identity has a **technical owner**, **business sponsor**, consuming system, and approved purpose.
- Token/API scopes are minimal, tenant/project-bounded, and never use one shared admin key across integrations.
- Credentials live in a secret manager; policy-aligned expiry/rotation, access auditing, and revocation exist.
- On contract end, integrations disconnect or transfer controllably; old keys stop working.
- If a sponsor switches roles or hits Leaver, the predecessor's secret admin rights are stripped while valid bots are not arbitrarily deleted.
- OAuth consents, app grants, and delegated permissions are inventoried: revoking a user account does not automatically revoke all application grants.

For credentials previously known to a vendor, stripping vault access does not invalidate old keys; audits must seek rotation/revocation evidence and test old credentials in authorized environments.

## 11. Designing audit evidence templates

A record should distinguish **request**, **decision**, and **effective outcome**:

~~~json
{
  "auditId": "tp-audit-2026-001",
  "correlationId": "corr-offboard-041",
  "sourceEventId": "contract-end-041-v7",
  "externalIdentityId": "ext-person-041",
  "organizationId": "vendor-acme",
  "sponsorId": "internal-sponsor-017",
  "target": "partner-document-portal",
  "action": "ENTITLEMENT_REVOKE",
  "entitlement": "project.alpha.read",
  "policyVersion": "third-party-policy-v3",
  "decision": "REVOKE",
  "executionStatus": "SUCCEEDED",
  "observedAccess": "DENY",
  "observedAt": "2027-02-28T17:00:12Z"
}
~~~

Sample is illustrative. Evidence should cover approval decisions, source status, ticket/change IDs, IdP/SCIM logs, target groups/roles, API probes, timestamps, SLAs, remediation, and independent verification outcomes. Maintain correlation IDs across connectors to pinpoint whether drift arose in source, policy, provisioning, or enforcement.

Never store passwords, OTPs, refresh/access tokens, private keys, or sensitive data payloads in audit trails. Access to evidence requires separation; retention windows and personal data must obey applicable policies and obligations.

## 12. Auditing access reviews and detecting residual access

Vendor access review campaigns must inventory identities and entitlements from all target systems, including local accounts, nested groups, API keys, and service principals. Reviewers must be authorized sponsors/application owners, never the account users themselves by default.

~~~text
approved = policy.calculate(currentContractState, roles, exceptions)
observed = inventory.effectiveGrants(idp, applications, localACLs)

unexpected = observed - approved
missing = approved.required - observed
orphaned = actualExternalAccounts - validSponsoredExternalAccounts
~~~

Decisions are typically `KEEP`, `REVOKE`, `ESCALATE`. For `KEEP`, confirm contract and sponsor remain valid. For `REVOKE`, reconcile actual blocking within SLA rather than just closed tickets. For `ESCALATE`, assign owner, reason, and deadline.

Never declare "100% reviewed" if connectors return incomplete data; mark coverage `UNKNOWN/INCOMPLETE` and open a finding. Recently unused rights signal review need yet are not sole proof permitting automated removal.

## 13. Third-party audit test case matrix

| ID | Case | Expectation |
|---|---|---|
| TP01 | Verified new contractor with sponsor | Permissions granted only per approval and effective date |
| TP02 | Contractor missing sponsor | Privileges withheld, verification request created |
| TP03 | Vendor changes email | No identity confusion or duplicate permissioning |
| TP04 | Partner changes project | Old rights removed, new rights match policy |
| TP05 | Contract expires | Zero interactive permissions beyond SLA |
| TP06 | Partner IdP disables user | Old app sessions/tokens handled per policy |
| TP07 | Local role lingers after SCIM deactivate | Reconciliation catches residual access |
| TP08 | Nested group retains permissions | Effective entitlements are not missed |
| TP09 | Vendor probes another tenant by resource ID | DENY, zero data leaked |
| TP10 | Unapproved admin permission | DENY and audit |
| TP11 | Sponsor hits Leaver | Invalid owner flagged, reassigned/escalated |
| TP12 | SCIM timeout, retry | Zero duplicates, accurate readback |
| TP13 | Stale Mover event arrives after Leaver | Does not resurrect permissions |
| TP14 | Ownerless service account or overdue secret | Finding opened with remediation |
| TP15 | OAuth app grant survives contract end | Detected and handled within exact scope |
| TP16 | Insufficient audit log or contains tokens | Fails PASS criteria; fix pipeline |

Each test case logs `caseId`, policy source, identity/target, expected, observed, effective timestamp, deadline, evidence, status, and remediation. ALLOW/DENY outcomes should be verified through real APIs/PEPs in sandbox when possible; inspecting IAM data alone is insufficient.

## 14. Process for executing a third-party audit

### Step 1 — Select scope and policy baseline

Define vendor/partner list, apps, permission types, audit window, SLAs, and accountabilities. List exceptions, contracts, and federation models. For sensitive rights, test 100% of in-scope accounts when feasible.

### Step 2 — Collect inventory and check data quality

Pull identities from appropriate registries/HRIS, sponsors, IdP, SCIM, apps, groups, ACLs, service accounts, tokens/app grants. Verify pagination completeness, data freshness, ID mappings, and accounts lacking verifiable principals. Log missing sources as findings instead of assuming zero permissions.

### Step 3 — Test control design

Examine authorization policies, MFA/federation checks, manager/sponsor approvals, expiries, SoD, revocability, and security responsibilities. Compare contractual/procedural docs against actual logic enforced by the organization.

### Step 4 — Test operational effectiveness

Sample across Joiner, Mover, Leaver, privileged, expired, and machine identities; inspect approval evidence, source events, sync timestamps, target permissions, and sessions. Run negative tests in sandbox such as cross-tenant access or using revoked credentials.

### Step 5 — Classify discrepancies

Assess impact, permission reach, affected data, and days of residual access. Prioritize per policy; for live dangerous permissions, escalate containment via authorized workflows. Never push unapproved production changes.

### Step 6 — Remediation and independent verification

Open tickets with owner, action, deadline, readback evidence, and API tests. Verify fixes do not disrupt valid permissions on other accounts. Close findings only upon evidence, never just when owners report "fixed."

## 15. Third-party audit report template

~~~markdown
# Third-party IAM Audit Report

Audit ID / period:
Scope: vendors, applications, environments:
Policy version / source of truth:
Audit owner / application owners:
Sampling method and scope exclusions:

| Finding ID | Identity / Vendor | Target | Expected | Observed | Risk | Owner | Due | Evidence |
|---|---|---|---|---|---|---|---|---|
| TP-F01 | ext-person-041 / vendor-acme | CRM | Inactive | Active | High | IAM Ops | ... | ... |
| TP-F02 | test-bot-12 / partner | CI/CD | Current owner | Missing | Medium | App Owner | ... | ... |

Coverage gaps and assumptions:
Joiner–Mover–Leaver results:
Federation/SSO and token findings:
Direct grants and service principal findings:
Remediation verification:
Residual risk accepted by:
Final audit conclusion:
~~~

A sound report distinguishes **design deficiency** (policies or architecture missing controls) from **operating deficiency** (controls exist yet fail to run properly), citing evidence sources per conclusion. If data is insufficient, document audit limitations instead of declaring the system safe.

## 16. Post-audit tracking metrics

| Metric | Interpretation | Note |
|---|---|---|
| External identity coverage | Vendor accounts linked to valid sponsors/contracts | Do not measure from IdP alone if local accounts exist |
| Expired access count | Expired permissions still active | Categorize privileges and sensitive data |
| Third-party revocation latency | Time from expiration until PEP blocks | Measure per target and SLA |
| Review completion | Vendor permissions confirmed by eligible reviewers | Does not replace verified revocation |
| Orphan machine identities | Service principals lacking owners | Attach remediation and due dates |
| Audit evidence completeness | Rate of changes carrying full approval, action, and readback | Missing data must stay visible |
| Residual access findings | Invalid permissions still usable | Never close solely because SCIM returned 200 |

Measurements should segment by vendor, resource sensitivity, and application. Avoid high-cardinality person IDs/emails as metric labels; handle per-user investigation via controlled audit event searches.

## 17. Practical exercise

Simulate a contractor `ext-person-041` from `vendor-acme` allowed to read Project Alpha documents through contract end. Then the contractor moves to Project Beta and the contract expires; the system comprises a partner IdP, local IdP, SCIM-integrated document app, a CRM with local roles, and a CI/CD-integrated service principal.

1. Build an identity and entitlement inventory tied to sponsor, contract, and expiration date.
2. Design Joiner, Mover, and Leaver tests, including direct grants and nested groups.
3. Test federation, SSO/MFA, sessions, and tokens when the partner IdP disables the user.
4. Inject a SCIM timeout after the application processed the request, then test idempotency and readback.
5. Plant a leftover local CRM role; demonstrate reconciliation catches it and the API returns DENY after remediation.
6. Simulate sponsor resignation and an ownerless service account; log findings with remediation owners.
7. Probe another tenant's resources and unapproved admin rights; must return DENY.
8. Produce a report containing at least three findings, evidence, severity, remediation, deadline, and post-fix verification.

**Conclusion:** Third-party identity audits are trustworthy only when the organization knows **who is accessing, who sponsors them, what grounds and duration back the permissions, how target systems enforce them, and that permissions are genuinely revoked when relationships end**. That is how JML, IdP/SSO, SCIM, RBAC/ABAC, service account management, and auditing curtail residual access across organizational boundaries.
