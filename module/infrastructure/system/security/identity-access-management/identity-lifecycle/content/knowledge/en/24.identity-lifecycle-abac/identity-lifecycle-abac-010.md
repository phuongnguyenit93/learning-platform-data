# Reviewing ABAC in IAM Identity Lifecycle Management

**ABAC review (Attribute-Based Access Control review)** is the systematic evaluation of whether attribute-based access policies remain **aligned with business purpose, accurate in data sources, right-sized in resource scope, and properly enforced at the current time**. Unlike reviewing a static role list, an ABAC review must inspect combinations of **subject – action – resource – environment**, how attributes change, active policies, and **effective access** inside applications.

This lesson belongs to the **ABAC** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The module centers on identity lifecycle management under **Joiner–Mover–Leaver (JML)**, from identity verification, account creation, provisioning, review, and role changes to revocation. ABAC review ties into **HRIS/IGA, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of preventing **residual access**.

**Opening Scenario:** Employee Hoa transfers from Sales to Finance. HR updated `department=Finance`; IdP and SCIM removed the Sales group as well. However, the CRM application still holds `department=Sales` in cache, a document holds a direct ACL granting Hoa access, and an unexpired access token carries the old claim. If an administrator checks only the policy “only Sales staff may read Sales data” and marks it compliant, old access can continue working. A proper **ABAC review** must uncover those access paths and prove the outcome after remediation.

## 1. What Is ABAC and What Is Reviewed?

**ABAC** makes decisions from verified attributes of:

- **Subject:** user, service account, or workload; e.g., subjectId, relationship state, department, clearance, tenant, and current assignment.
- **Action:** read, create, update, delete, approve, export, grantRole, rotateSecret, or a specific business operation.
- **Resource:** requested target; e.g., owner, tenantId, project, classification, invoice status, or data label.
- **Environment/context:** time, session assurance level, managed device, production environment, access purpose, or risk conditions.

Conceptually:

\[
\operatorname{Decision} = \operatorname{EvaluatePolicy}(S,A,R,E,P)
\]

where P is the active policy-set version. An ALLOW decision holds only when **all mandatory conditions** in the policy pass and no DENY rule takes precedence under the chosen decision-combining model.

### Four Core Review Questions

1. **Are policies still appropriate?** Do rules reflect current business needs, risk levels, SoD, and regulatory requirements?
2. **Are attributes trustworthy?** Who owns them, who updates them, are they fresh enough, tenant-accurate, uneditable by users, and non-missing?
3. **Is enforcement accurate?** Even if PDP evaluates right, do all PEPs/APIs invoke and obey the decision? Do caches, tokens, or other ACLs bypass it?
4. **Is effective access right post-JML?** Do Joiners have only approved rights, Movers lose old rights, and Leavers retain zero valid access paths?

**ABAC review does not mean rewriting every policy** or checking only configuration syntax. Outcomes must include governance decisions, technical evidence, and remediations with owners and deadlines.

## 2. ABAC Review vs. RBAC Review and Login Audits

| Activity | Target Under Review | Example Question | Limitation If Done Alone |
| --- | --- | --- | --- |
| **RBAC role review** | Roles, memberships, role-based entitlements. | Does Hoa still belong to Sales-Reader? | Misses tenant, classification, resource state, and caching conditions. |
| **ABAC policy review** | Rules, attributes, data sources, decisions, enforcement points. | Does Hoa still satisfy conditions to read Sales data across all APIs? | Can miss independent grants unless effective access is checked. |
| **Access certification / attestation** | Owners confirm permitted access or conditions. | Does the data owner agree people in this project group may read the data? | Sign-off does not prove access was technically revoked. |
| **Authentication audit** | Who signed in, via which method and session. | Did IdP enforce MFA properly? | Strong authN does not automatically grant business permissions. |
| **Deprovisioning verification** | Revocation outcomes at targets, tokens/sessions, and APIs. | Post-Leaver, do APIs still accept old rights? | Does not replace periodic evaluation of policy quality. |

In hybrid systems, **RBAC and ABAC complement each other**. For instance, `FINANCE_READER` permits requesting `invoice.read`, while ABAC restricts invoices to matching tenant, classification, and effective dates. Reviewing only roles without ABAC conditions—or vice versa—leaves gaps.

## 3. Scope, Subjects, and Boundaries of a Review Cycle

Each review cycle needs an **approved scope**:

| Scope | Examples | Minimum Evidence |
| --- | --- | --- |
| **Applications/APIs** | CRM, Finance API, Data Lake, vault, CI/CD. | Inventory of PEPs, APIs/actions, and sensitive resources. |
| **Policies** | Policy IDs, versions, rule combining, default decisions. | Versioned source, owner, approval, and deploy records. |
| **Subject attributes** | employmentStatus, department, tenant, clearance, project assignment. | Authoritative source, mapping, freshness, and mutability. |
| **Resource attributes** | tenantId, data classification, owner, legal hold, workflow state. | Resource inventory, data owner, tag/attribute quality. |
| **Context** | auth_time, authentication assurance, device posture, time windows. | Trusted context source, SLA, and missing-data handling. |
| **Additional grants** | RBAC groups, nested groups, direct ACLs, delegated grants, share links. | List of grant sources and effective-access probes. |
| **Lifecycle** | Joiner, Mover, Leaver, contractor expiry, service identity owner change. | Events, effectiveAt, desired state, target states. |
| **Integrated systems** | IdP/SSO, SCIM, HRIS, IGA, token service, SaaS local roles. | Subject mappings, readbacks, and propagation metrics. |

A review can target **all sensitive permissions** or a **risk-based representative sample**. If sampling, explicitly document unreviewed scope and never claim “all permissions are secure.”

### Accountable Roles

- **Business/data owner:** confirms business need, data scope, SoD, and business exceptions.
- **Policy owner / IAM governance:** manages policies, standards, and recertification decisions.
- **Attribute steward:** accountable for attribute quality, freshness, and provenance.
- **Application/API owner:** proves PEPs enforce policies with no bypass paths.
- **Security reviewer:** challenges assumptions, checks sensitive permissions, and handles exceptions.
- **Audit/compliance:** verifies evidence; should not act as sole approver of business need.

Do not let one person create a grant, certify their own grant, and clear discrepancy evidence where separation of duties applies.

## 4. ABAC Architecture and Evidence Collection Points

~~~mermaid
flowchart LR
    HR["HRIS / Sponsor<br/>JML Lifecycle"] --> IGA["IAM / IGA<br/>Desired state, approvals"]
    IGA --> DIR["IdP / Directory / SCIM"]
    DIR --> PIP["PIP: trusted subject attributes"]
    RES["Resource metadata / Data catalog"] --> PIP
    CTX["Session / Device / Time context"] --> PIP
    PAP["PAP: policy owner<br/>Versioned policies"] --> PDP["PDP: evaluate ABAC"]
    PIP --> PDP
    USER["User / Workload"] --> PEP["PEP: API / Gateway / Service"]
    PEP -->|"Authorization request"| PDP
    PDP -->|"ALLOW, DENY, obligations"| PEP
    PEP --> DATA["Protected resource"]
    PEP --> AUD["Audit / SIEM"]
    PDP --> AUD
    IGA --> AUD
~~~

| Component | Function | What Must Be Reviewed |
| --- | --- | --- |
| **PAP – Policy Administration Point** | Manages and publishes policies. | Versioning, approval, rollback, least privilege, owner, and change history? |
| **PIP – Policy Information Point** | Supplies attributes from trusted sources. | Provenance, right subject/tenant, TTL, staleness and missing handling? |
| **PDP – Policy Decision Point** | Evaluates requests against policies. | Logic, conflicts, precedence, default deny, policy version, decision reasons. |
| **PEP – Policy Enforcement Point** | Applies decisions to real access. | Every endpoint/job checked? Zero side effects on DENY? |
| **HRIS/IGA/IdP/SCIM** | Manages identity sources, approvals, provisioning. | Desired/actual synced? Stale or duplicate events? |
| **Audit** | Records decisions and review evidence. | Correlation ID, actor, policy version, minimal info without leaking secrets? |

**An accurate PDP is insufficient if the PEP forgets to call it.** An app may run a sound policy engine while a background export endpoint omits permission checks when generating files. Reviews must inspect both **policy evaluation** and **execution paths**.

## 5. Inventorying and Classifying Policies for Review

Before inspecting policies, assemble a **policy inventory**:

- **Policy ID / version / target environment**: stable identifier, deployment target, and running version.
- **Business purpose**: rationale for allowing, data types, and protected resources.
- **Owner and reviewer**: accountable business, security, and technical contacts.
- **Action/resource scope**: read, export, approve, delete, admin..., tenant, project, classification.
- **Attribute dependencies**: which attributes, from which systems, and freshness needs.
- **Combining rules**: how allow/deny combine when multiple rules match.
- **Default behavior**: missing rule, missing attribute, PIP/PDP error, or timeout handling.
- **Related entitlements**: roles/groups, ACLs, and other grants that can add permissions.
- **Activation/expiry**: effective date, priority, exception lifetime.
- **Test/evidence references**: positive/negative test suites and latest review outcomes.

### Risks of an Incomplete Policy Inventory

| Symptom | Consequence |
| --- | --- |
| Gateway policy differs from in-service policy. | Some endpoints allow more broadly or deny wrongly. |
| Staging policy deployed to production. | Test rules can bypass real controls. |
| Old policy left in engine. | Legacy rights can re-activate via combining rules. |
| Unclear rule owner. | Nobody confirms business need or resolves exceptions. |
| Reviewing only new policies, ignoring ACLs/direct grants. | Misses effective access from alternate paths. |

Policy reviews should include **comparing approved policies against actually deployed policies** (configuration drift), rather than reading only files in Git.

## 6. Reviewing Attribute Trustworthiness and Lifecycle

In ABAC, a decision is only as trustworthy as its input attributes. A well-crafted policy relying on a user-editable profile department can grant unauthorized access.

### Attribute Checklist

| Attribute | Design-Preferred Source | Questions to Check |
| --- | --- | --- |
| **subjectId** | Identity registry/IdP with stable ID. | Reused, duplicated, or mis-linked on email change/rehire? |
| **employmentStatus** | Authorized HRIS/contract registry. | Are Leavers recorded immediately with clear effective time and revision? |
| **department** | HRIS or approved organizational source. | On Mover department change, when do IdP, PIP, and APIs update? |
| **tenantId** | Trusted account mapping and tenant source. | Can headers/query parameters override it? |
| **clearance** | Classification/clearance approval process. | Expiration, approver, and revocation conditions present? |
| **projectAssignment** | Project/sponsor system with owner. | Does project completion automatically end the relation? |
| **resource.classification** | Trusted data owner / data catalog. | Are defaults safe and blocked from user-initiated downgrades? |
| **resource.owner** | Business backend or ownership workflow. | Are owner transfers and post-transfer ACLs verified? |
| **resource.tenantId** | Resource's database/backend. | Fetched from real record rather than client request? |
| **deviceCompliant** | Trusted MDM/UEM or posture check. | Does signal carry suitable timestamp, source, and TTL? |
| **authenticationAge** | Trusted IdP/session service. | Uses true `auth_time` rather than token re-issuance `iat`? |
| **requestTime** | Trusted server/PEP clock. | Units, timezone, and clock skew handled consistently? |

### Metadata Model for an Attribute

~~~yaml
attributeName: employmentStatus
subjectType: WORKFORCE_USER
authoritativeSource: HRIS
valueSet: [PRE_HIRE, ACTIVE, SUSPENDED, LEAVER]
ownerTeam: workforce-identity
propagationTargets: [IGA, workforce-idp, finance-pip]
trustRequirement: SERVER_VERIFIED
freshnessSlaSeconds: 120
onMissingOrStale: DENY_SENSITIVE_ACTIONS
audit:
  recordSourceRevision: true
  recordEffectiveAt: true
~~~

This is an **illustrative YAML model**, not a directly usable product config. The 120-second value is a policy example requiring validation against real risk, not a universal SLA across organizations.

### Data Defects to Detect

1. **Stale attribute:** roles/departments in tokens, sessions, or PIP lagging behind HRIS.
2. **Missing attribute:** policy lacks resource classification, tenant, or owner yet defaults to allow.
3. **Conflicting attributes:** HRIS says Leaver while SaaS user remains active.
4. **Untrusted override:** client self-sends `department=Finance` or `X-Tenant=other-tenant`.
5. **Incorrect mapping:** email changed yet API links account to wrong person or tenant.
6. **Over-broad enum:** `ANY` or `PUBLIC` mistakenly applied to sensitive resources.
7. **Ownerless data:** attribute lacks steward, expiration, or anyone verifying it.

**A review outcome cannot just be “attribute has a value.”** It must answer **who supplied the value, how fresh it is, which subject it binds to, and whether it is accurate at the decision point**.

## 7. Evaluating Effective Access Rather Than Policy Conditions Alone

**Effective access** is real-world access after combining all grant and deny mechanisms in an application. In hybrid systems, a subject can receive permissions via multiple paths:

- **RBAC** business roles, including nested groups.
- **ABAC** rules on department, tenant, clearance, and classification.
- **ReBAC** owner/member relationships.
- **Direct ACLs**, delegated access, temporary shares, or directly shared documents.
- Sessions, cached roles, or tokens issued prior to permission changes.
- Local SaaS users/accounts and standalone API keys bypassing SSO.
- Service account/workload management permissions potentially using separate credentials.

Evaluating effective access requires pulling data from **enforcement points**, not just reading policies in source control:

~~~text
Review input:
  current HRIS status + IGA desired entitlements
  policy version active at target PEP/PDP
  trusted subject/resource/context attributes
  RBAC roles, nested groups, ACL and delegated grants
  live session, token and workload routes (where relevant)

Review output:
  expected action-resource decision from approved business policy
  observed effective decision at each required enforcement point
  differences with owner, severity, remediation and evidence
~~~

**Note:** effective access is not always the simple union of grants. Policies may include **explicit DENY, deny-overrides, permit-overrides, first-applicable, SoD**, or other precedence rules. Use the exact **combining semantics** of the policy engine and actual application behavior.

### Hard-to-Spot Residual Access Cases

| Symptom | Why Preliminary Reviews Miss It | Evidence Needed |
| --- | --- | --- |
| Finance group removed, direct ACL remains. | Checked only IdP memberships. | ACL readback and API probe. |
| Department transferred, JWT retains old department claim. | Attributes changed yet token has not expired. | Test API with old session per SLA. |
| SaaS role lost, personal API token remains. | SCIM does not necessarily manage PATs. | Token inventory, revoke, and effective access. |
| Leaver subject still has valid share link. | Links do not depend on user's new login. | Capability/link lifecycle and resource permissions. |
| Policy returns DENY, batch endpoint skips PDP. | Ran only policy unit tests. | PEP integration tests and side-effect audit. |
| ABAC allows by location yet geolocation is stale/spoofed. | Weak or untrusted context source. | Check source/timestamp and missing-signal policy. |

**A review passes** when evidence shows all in-scope access paths enforce approved policies. If a target is unobservable, mark **UNVERIFIED/COVERAGE_GAP** rather than turning missing evidence into PASS.

## 8. Lifecycle-Driven ABAC Review Process

A repeatable and auditable process:

~~~mermaid
flowchart TD
    A["Trigger: schedule, JML, policy change, or incident"] --> B["Lock scope, owner, policy baseline, and SLA"]
    B --> C["Inventory PEP/PDP, rules, attributes, and sources"]
    C --> D["Fetch desired state from HRIS/IGA and business owner"]
    D --> E["Compute expected decision + effective-access snapshot"]
    E --> F["Run positive/negative tests, readback, and reconciliation"]
    F --> G{"Drift / risk / coverage gap?"}
    G -->|No| H["Reviewers certify with evidence"]
    G -->|Yes| I["Classify, revoke/fix policy/attribute, exception"]
    I --> F
    H --> J["Store evidence, expiration, and ongoing monitoring"]
~~~

### Step 1 – Trigger and Risk Scoping

Reviews can run on schedule or be triggered by events: HR changes, data ownership changes, token exposure, policy edits, new SaaS integrations, or privilege-escalation alerts. Classify **resources, actions, users, and blast radius**.

### Step 2 – Freeze Verification Baseline

Record **policy version, target environment, PEP list, attribute sources, and snapshot timestamp**. If systems change mid-review, use versioning/correlation so data from incompatible timestamps is not compared.

### Step 3 – Fetch Desired State from Authoritative Sources

Pull JML state from HRIS, approvals/roles/SoD from IGA, and business rules from data owners. An ACTIVE IdP account does not mean Finance permissions exist; conversely, removing an IdP group does not prove all SaaS grants disappeared.

### Step 4 – Build Expected Decision Matrix

List subject groups, actions, resource types, and boundary conditions. Know which requests **must be allowed**, which **must be denied**, and which rules explain each outcome.

### Step 5 – Collect Actual State and Check Attribute Sources

Read running policy versions, PIP/attribute freshness, mappings, direct ACLs, groups, roles, sessions/tokens, and technical accounts. Keep **timestamps and provenance** so a stale cache is never mistaken for current state.

### Step 6 – Test at PDP and PEP

Run **policy unit tests** across condition combinations; then run controlled **API/effective-access probes** to verify enforcement. Negative tests need positive controls to distinguish policy DENY from network errors or nonexistent test fixtures.

### Step 7 – Classify Discrepancies

Separate:

- **Policy defect:** overly broad rule, wrong precedence, missing SoD.
- **Attribute defect:** stale/wrong mapping/lacking trusted source.
- **Enforcement defect:** PEP bypass, local ACL, missing resource-level check.
- **Lifecycle defect:** Mover/Leaver not yet propagated to tokens/sessions and target apps.
- **Coverage gap:** unable to read or test a mandatory access path.
- **False deny:** legitimate user blocked due to faulty policy/attributes.

### Step 8 – Remediate by Risk Tier

If a Leaver account or unauthorized admin right is active, prioritize **blocking dangerous access** via approved mechanisms, then fix sources/policies/connectors. Lower-risk bugs can follow change workflows while still assigning owners, deadlines, and compensating controls.

### Step 9 – Re-Verify and Certify

Business owners confirm ongoing need for grants; application/security teams verify target PEPs are accurate. **APPLIED** (config updated) differs from **VERIFIED** (effective access proven changed).

### Step 10 – Close Loop and Monitor Drift

Store policy versions, attribute provenance, reviewer decisions, probe results, revocation times, exceptions, and retention-compliant evidence. Set up monitoring to detect post-review drift.

## 9. Review Frequency and Critical Triggers

No fixed schedule suits every organization. Select cadence **by risk, churn, business impact, and compliance needs**.

| Risk/Volatility | Examples | Illustrative Scheduling |
| --- | --- | --- |
| **Very high** | Global admin, sensitive data export rights, payment approval policies. | Continuous/event-driven checks, frequent independent reviews. |
| **High** | Tenant isolation, cloud production, service-principal privileges. | Review on policy change, owner change, JML, and short intervals. |
| **Medium** | Internal report reading and time-bound project permissions. | Periodic review aligned to work cycles and anomalies. |
| **Low** | Internal public-information reading. | Review after policy/app changes and general program cadence. |

**Cadence is an organizational policy choice**, not an ABAC default. Certain triggers demand **immediate SLA handling** rather than waiting for periodic cycles:

- Leaver or suspended user holding sensitive rights.
- Mover creating a **Separation of Duties** conflict.
- HR/IGA attributes detected out of sync with PIP.
- Schema, data classification, or resource ownership changes.
- Changes to policy combining rules, default decisions, or PDP platform.
- Exposed tokens, residual API keys, or PEP bypass discovered.
- Onboarding/offboarding partners, contractor accounts, or service account owners.
- Directory restore or failover incidents risking restoration of old states.

## 10. Example ABAC Policy and Review Criteria

Suppose the Finance system allows ACTIVE Finance employees with the Reader role to read APPROVED invoices of the current tenant. Invoices classified RESTRICTED require commensurate clearance.

~~~yaml
policyId: finance-invoice-read
version: 7
owner: finance-data-owner
effect: PERMIT_IF_ALL
subject:
  employmentStatus: ACTIVE
  department: FINANCE
  requiredRole: FINANCE_INVOICE_READER
action: invoice.read
resource:
  tenantMatchesSubject: true
  statusIn: [APPROVED, PAID]
  classificationNotAboveSubjectClearance: true
context:
  trustedAuthentication: true
fallback: DENY
~~~

**This is a conceptual config**, not a standard format ready to load directly into OPA, XACML, or a specific IAM service. Attributes come from trusted sources; roles in rules must never be client-asserted.

### Questions When Reading the Policy

1. Where does **`employmentStatus == ACTIVE`** come from, and does it update right at Leaver time?
2. If the subject lacks department, does it **DENY** or accidentally skip the condition?
3. Does the backend read invoice tenant from the database or client URL?
4. Does clearance have a **clear hierarchy model** matching classification labels?
5. Do exception rights, ACLs, or nested groups grant broader access than this policy?
6. If an export API uses the same dataset, does it enforce commensurate rules?
7. If requests come from workloads lacking employmentStatus, is there a separate, strict, approved workload policy?
8. If multiple policies match, could combining rules accidentally choose PERMIT before a mandatory DENY?
9. Is session assurance sufficient for the specific action, and is that signal trustworthy?
10. If the PIP goes down, does it block sensitive access or let it through?

### Do Not Confuse Policy Conditions with Enforced State

A PDP unit test suite may evaluate this rule cleanly while the API still permits access because a controller branch skips the PEP. Require **integration tests and side-effect checks**, e.g., denied requests return no data and generate no export files.

## 11. Sample Decision Matrix for ABAC Review

| Subject/Condition | Resource/Action | Expected | Reason |
| --- | --- | --- | --- |
| ACTIVE Finance Reader, tenant A, sufficient clearance. | Read APPROVED invoice tenant A. | **ALLOW** | Meets all conditions. |
| ACTIVE Sales Reader, tenant A. | Read APPROVED invoice tenant A. | **DENY** | Department/role mismatch. |
| ACTIVE Finance Reader, tenant A. | Read tenant B invoice. | **DENY** | Tenant isolation. |
| ACTIVE Finance Reader, low clearance. | Read RESTRICTED invoice above clearance. | **DENY** | Classification rule. |
| ACTIVE Finance Reader. | Read DRAFT invoice when policy allows only APPROVED/PAID. | **DENY** | Resource state. |
| Finance Reader, unknown department. | Read tenant A invoice. | **DENY** | Mandatory attribute missing. |
| Finance Reader yet HRIS=LEAVER. | Read tenant A invoice with old token. | **DENY** per SLA | Lifecycle gate. |
| Finance Reader, insufficiently authenticated session. | Read resource requiring valid authentication. | **DENY/reauthenticate** | Context unmet. |
| Finance Approver who created the invoice. | Approve own invoice. | **DENY** | SoD independent of read rights. |
| Finance Reader has group role yet old direct grant violates policy. | Read another tenant's invoice via secondary API. | **DENY** | No ACL bypass allowed. |
| Sync workload matching scope/tenant. | Call read API per workload policy. | **ALLOW** if conditions hold | Workload policy separate from user policy. |
| Sync workload lacking approval role. | Approve payment. | **DENY** | Blocks machine privilege escalation. |

A decision table serves as an **independent test oracle per approved policy**. Expected results must never be generated by the very function under test, since both could share the same bug.

## 12. Joiner–Mover–Leaver Controls During ABAC Reviews

### Joiner: Grant Access Only Upon Eligibility

Before start date, accounts may be pre-created in the IdP or SCIM targets for readiness. Yet a policy requiring **employmentStatus=ACTIVE** must block business access if effective date has not arrived, identity proofing is incomplete, or required approvals are absent.

Review steps:

1. Check **stable subject IDs** linking HRIS, IdP, IGA, and app accounts.
2. Compare effectiveAt against account activation time and PIP attributes.
3. Verify department, tenant, clearance, and project assignments come from approved sources.
4. Prove pre-effective requests are denied while valid post-effective requests are allowed in scope.
5. Prevent users from self-editing attributes or using tokens from other systems to unlock rights.

### Mover: Old Permissions Must Lose Effect

When transferring from Sales to Finance, department-based policies can switch automatically **if every PEP reads fresh attributes**. However, old access can persist from:

- JWTs/sessions carrying old department or roles.
- Group memberships lagging between HRIS, IdP, and SaaS.
- Earlier direct ACLs or shares.
- Delegations from a former manager.
- Project memberships, temporary overrides, or secondary accounts.
- Sales team vault/CI/CD/service-principal permissions.

**Mover reviews need both negative and positive tests**: users lose non-policy Sales access while retaining newly approved Finance rights. If two functions conflict under SoD, verify revoke/grant ordering leaves no dangerous overlap window.

### Leaver: Strong Authentication Still Must Not Permit Access

A Leaver may retain an SSO session, OAuth token, or local SaaS account created prior to departure. A valid MFA login from yesterday **does not turn employmentStatus=LEAVER into ACTIVE**.

Reviews must:

1. Verify source Leaver event, subjectId, effectiveAt, and revision.
2. Disable IdP account/login and handle sessions/refresh tokens per policy.
3. Reconcile SCIM Users/Groups and target-app permissions.
4. Check RS/APIs reject old tokens per architecture and revocation SLA.
5. Inspect direct ACLs, service account ownership, vaults, and personal API keys.
6. Mark **VERIFIED** only when mandatory targets have revocation proof.

### Rehire or Contract End

Rehires may retain old emails yet must not re-inherit all historical rights. Require trusted proofing/identity linking, compute desired state for the new relationship, check account mappings, and enforce grant expirations. Contractors reaching contract end must be handled as explicit lifecycle events with clear effective timestamps rather than waiting for quarterly reviews.

## 13. Access Certification Reviews and Approver Accountability

In **access certification**, data owners or managers inspect actual granted permissions, understand why they exist, and decide **KEEP, REVOKE, CHANGE, INVESTIGATE**.

| Decision | When Used | Technical Follow-Up |
| --- | --- | --- |
| **KEEP** | Access need remains valid, matches policy. | Record justification, owner, and next review date. |
| **REVOKE** | No longer needed, relationship ended, or violates policy. | Revoke at source and target; readback/verify DENY. |
| **CHANGE** | Need to narrow action, tenant, resource, expiry, or condition. | Update policy/attribute/grant, regression test, and verify. |
| **INVESTIGATE** | Missing data, conflicting mapping, or unclear owner. | Escalate, temporarily protect high-risk resources, gather evidence. |
| **EXCEPTION** | Temporarily allow deviation from baseline for valid need and separate approval. | Restrict scope, TTL, compensating controls, auto-expire, and recheck. |

### Presenting ABAC Clearly to Approvers

Do not show managers a huge JSON policy and ask them to click “Approve.” Present **business impact**:

~~~text
Subject: person-4821
Current department: Finance (source HRIS)
Policy: finance-invoice-read v7
Effective capability:
  - READ APPROVED invoices of tenant-vn
  - CANNOT EXPORT aggregates
  - CANNOT APPROVE if requester
Attribute validity: HR revision 204; verified within approved SLA
Business justification: Monthly cost analysis work
Owner decision: KEEP until role review date
Evidence: policy simulation + API readback/probe refs
~~~

This is a reviewer summary, not full proof; PEP test evidence is still required. Approvers should not be burdened with verifying JWT signatures or low-level details, yet must confirm **business purpose and needed scope**.

## 14. Reviewing ABAC Across IdP/SSO, SCIM, and Authorization Systems

ABAC policies often pull attributes from multiple places. Every data transfer step risks distorting **semantics, freshness, subject mapping**, or tenant boundaries.

| Technology/Source | Role in IAM | What ABAC Review Must Verify |
| --- | --- | --- |
| **HRIS** | Source of HR info, job title, effective dates. | Right person, current status, revision, and change timestamps. |
| **IGA** | Approvals, desired entitlements, access certification. | Business rules, SoD, owners, and post-JML permissions. |
| **IdP/directory** | Identities and attributes, groups, account status. | Accurate mapping, no user-self-asserted sensitive attributes. |
| **SSO/OIDC/SAML** | Conveys authentication results and sometimes attributes. | Verified claims/assertions, provenance, and freshness per contract. |
| **SCIM** | Provisions/deprovisions Users/Groups in SaaS. | Readback target accounts, active status, groups/roles; do not assume HTTP success ends access. |
| **OAuth AS** | Issues tokens per client/grant/scope. | Are issued tokens and refresh grants still valid for current permission state? |
| **Resource Server** | Enforces API and object access decisions. | Real PEP blocks out-of-policy access, including stale JWTs. |
| **SaaS local ACL/role** | Direct grants alongside IdP. | Inventory grants and local sessions not fully governed by SCIM/SSO. |

### Token Claims Are Not Automatically Fresh Attributes

The IdP may issue a JWT carrying `department=Sales` at login. After a Mover, this token can remain valid in signature and expiration. If an API uses that stale claim for attributes, it can allow access against current policy.

Risk- and capability-aligned countermeasures:

- Cap access token TTLs to acceptable residual windows.
- Check **current entitlements** or subject status in the backend for sensitive tasks.
- Use introspection, token versions, revocation lists, or invalidation policies where supported.
- Proactively revoke refresh tokens/grants on Mover/Leaver, and address **already-issued access tokens** separately.
- Periodically test APIs using sessions/tokens created **prior to** permission changes, not only new tokens.

**Never trust `department`, `clearance`, or `tenantId` sent by the browser in body/header** even if they match token values. Backends must rely on verified claims or attributes queried from trusted sources with appropriate freshness.

### SCIM User Inactive Does Not Mean All Sessions Died

SCIM can set `User.active=false` or alter Group memberships, yet **is not a session-management protocol**. Applications may continue accepting local sessions, personal access tokens, or API keys. A review that checks only that SCIM PATCH succeeded without testing **effective access** must remain partially unverified.

## 15. Reviewing ABAC for Service Accounts and Workloads

Non-human identities can carry different attributes from employees: **workload name, namespace, environment, project, deployment identity, owner team, attested platform, audience, certificate identity**. Do not force all workloads through human department-based policies.

Example workload policy:

~~~yaml
policyId: reporting-workload-read
version: 3
principalType: WORKLOAD
subject:
  workloadId: report-generator
  environment: production
  ownerTeam: finance-platform
action: invoice.summary.read
resource:
  tenant: tenant-vn
  classificationAtMost: INTERNAL
context:
  trustedWorkloadIdentity: true
  tokenAudience: reporting-api
fallback: DENY
~~~

This is pseudoconfiguration, not a specific platform's policy format. `ownerTeam` must be governed metadata, not a client-asserted claim.

### Workload Review Checklist

1. **Does the workload still exist?** Is a retired job/service principal or role still active?
2. **Who owns it?** Are valid technical and business owners assigned? If an owner Mover/Leavered, was ownership handed over?
3. **Are attributes verifiable?** Are environment, namespace, repository, certificate, and issuer bound by trusted sources?
4. **Least-privilege scope?** Does the service read only needed resources without arbitrary admin rights?
5. **Credentials:** are long-lived secrets, expiring keys/certificates, or rotation/revocation capabilities tracked?
6. **Cross-environment:** could staging tokens be accepted by production via loose audience/trust?
7. **Delegation:** in what scope can the service act on behalf of users, who may request it, and is confused deputy prevented?
8. **Auditing:** do logs separate human actors from executing workload principals?

**Do not delete a critical service account just because its former owner left.** Transfer ownership, revoke the departing person's admin permissions, review secrets they knew, and confirm the workload remains authorized for business operations.

### Special Risk Testing

Suppose `invoice-sync` may read only internal invoices of tenant VN. Tests must confirm it **cannot approve payments, access other tenants, edit policies, or read another workload's secrets**, even with a valid, authenticated client-credentials token.

## 16. Reviewing SoD, Delegated Access, and ABAC Exceptions

**Separation of Duties (SoD)** requires separating conflicting actions, e.g., a payment creator cannot self-approve that payment. In ABAC, SoD conditions can rely on **requester `subjectId`** and **`resource.requesterId`**, not roles alone.

~~~text
ALLOW payment.approve WHEN
  subject.active == true
  AND subject.hasRole("PAYMENT_APPROVER")
  AND subject.tenant == payment.tenant
  AND payment.status == "PENDING_APPROVAL"
  AND subject.id != payment.requesterId
  AND authentication.isRecentEnough == true
ELSE DENY
~~~

Reviews must inspect both policies and actual permissions if a user holds two conflicting roles or resource ownership changed.

### Time-Bounded Exceptions

A handover exception might let a post-Mover employee read a specific set of legacy documents briefly. For a review to pass, an exception requires:

| Exception Attribute | Criterion |
| --- | --- |
| Business reason | State concrete work need, not just “needs access.” |
| Owner and approver | Authorized approver, no self-granting/self-approving. |
| Subject/resource/action | Minimal resource and action scope. |
| Tenant/classification | Must not open cross-tenant or violate classification rules. |
| Validity | startAt, expiresAt, timezone, and auto-expiry mechanism. |
| Compensating controls | MFA/step-up, monitoring, export blocks as needed, audit. |
| Revocation proof | Evidence post-expiry that zero effective permission remains. |

**EXCEPTION_APPROVED is not equivalent to “all permissions revoked.”** Reports must distinguish temporarily excepted rights from actually terminated rights. Exceptions lacking expiry or owners must be remediated by risk rather than maintained indefinitely.

### Break-Glass Access

Emergency access is a special case: it may bypass select normal conditions under approved policy, yet still demands **user identification, time limits, reason logging, monitoring, post-use approval where appropriate, and revocation**. Never design break-glass as an uncontrolled global PERMIT rule.

## 17. Checking Policy Engine Semantics and Fail-Open Bugs

ABAC can run on different engines: custom rules, OPA/Rego, XACML-style PDPs, or cloud IAM services. Reviews must understand the **decision semantics** of the engine in use.

Key questions:

- If no rule matches, does the engine return **DENY**, NOT_APPLICABLE, or something else? What fallback does the PEP apply?
- If Policy A PERMITS and Policy B DENIES, which **combining** rule decides the result?
- If department/tenant/classification is missing, are comparisons fail-safe?
- If PIP loses connectivity, is **INDETERMINATE** returned, and does PEP handle it differently from a regular DENY?
- If a new policy deploys to one region while another holds the old version, how long does divergence last?
- If caches hold old ALLOWs, do TTLs, invalidation, and revocation meet SLAs?
- Do import, bulk, export, async, and admin code branches re-check ABAC?
- Do sensitive write policies check system time or workflow state at **commit** time?

### Never Turn Errors into Permissions

| Input/Infrastructure Error | Outcome to Expect | Risk If Misimplemented |
| --- | --- | --- |
| PIP lacks tenantId. | DENY or fail-safe per policy. | Cross-tenant access because empty tenant acts as wildcard. |
| PDP timeout. | Block sensitive action / controlled technical error. | Default PERMIT so system “keeps running.” |
| Resource classification unset. | Disallow sensitive data processing until defined. | Defaults to PUBLIC despite data being RESTRICTED. |
| Session assurance no longer fresh. | Step-up or DENY. | Checks only past MFA enrollment, ignores `auth_time`. |
| User LEAVER while token claims ACTIVE. | Current status/TTL/revocation decides. | Continues access via stale claim. |
| Two policies conflict. | Apply approved combining rule and audit. | Broad PERMIT rule beats critical DENY rule. |

**Deny by default** is a key design principle, yet HTTP status codes and internal states must adhere to contracts. A PDP fault is not a legitimate “policy DENY”; log the true cause so operations can fix it without exposing sensitive details to users.

## 18. Propagation, Caching, and ABAC Revocation Latency

ABAC inputs can change across multiple systems asynchronously:

~~~mermaid
sequenceDiagram
    participant HR as HRIS
    participant IGA as IAM / IGA
    participant IDP as IdP / Token service
    participant PIP as Attribute service
    participant API as PEP / Resource Server
    HR->>IGA: Mover/Leaver event + effectiveAt + revision
    IGA->>IDP: Disable / role update / token policy
    IGA->>PIP: Attribute update
    PIP-->>IGA: Applied version
    IGA->>API: Invalidate policy/authorization cache if supported
    API->>PIP: Fresh attribute query when required
    API-->>IGA: Access decision evidence
~~~

A single readback from the PIP does not prove **all API instances** refreshed their caches. Reviews should measure:

\[
\operatorname{RevocationLatency} =
t_{\mathrm{last\ required\ verified\ DENY}} - t_{\mathrm{effectiveAt}}
\]

where the end timestamp is when **all mandatory PEPs** have been proven to deny the old permission within the defined scope—not when a connector returned HTTP 200.

### Testing the Propagation Window

1. Set up initial state and verify the principal has access.
2. Create sessions/tokens before the change and record metadata safely.
3. Trigger Mover/Leaver with explicit `effectiveAt` and revision.
4. Record when HRIS/IGA, IdP, SCIM, PIP, and API instances apply the update.
5. Run non-destructive read probes at critical PEPs/regions per test plan.
6. Test both new tokens and pre-event tokens.
7. Report **FAIL** if ALLOW occurs beyond the SLA window; report **UNVERIFIED** if untestable.

Avoid using HTTP 503 from API downtime as proof permissions were revoked. Use a **positive control** confirming the service is healthy and returns the right reason code.

### Preventing Stale Events from Overwriting Newer State

All JML attribute sync flows must check **event revision, current HR state, idempotency key, and effective timestamp**. If an old Mover arrives after a Leaver, connectors or PIPs must never revert `employmentStatus` to ACTIVE or re-create roles. Test out-of-order arrivals and retries to prove it.

## 19. Review Records, Decisions, and Audit Evidence

A review record must show **who reviewed, which policy was reviewed, based on which data, for which rights, and how far conclusions were verified**.

~~~yaml
reviewCaseId: abac-review-2026-0142
scope:
  application: finance-api
  environment: production
  policyId: finance-invoice-read
  policyVersion: 7
  subjects: [person-4821, person-3910]
  actions: [invoice.read, invoice.export]
trigger:
  type: MOVER_EVENT
  sourceRef: hris-event-204
  effectiveAt: "2026-11-23T09:00:00Z"
attributeEvidence:
  sourceSystem: HRIS
  sourceRevision: 204
  freshnessCheck: PASSED
policyVerification:
  unitTestStatus: PASSED
  apiProbeStatus: PARTIAL
targetVerification:
  - target: finance-api-primary
    result: PASSED
    evidenceRef: authz-probe-133
  - target: finance-export-worker
    result: PENDING
    evidenceRef: null
reviewDecision: INVESTIGATE
overallStatus: VERIFICATION_IN_PROGRESS
ownerTeam: identity-governance
~~~

This is an **illustrative schema**, not a mandatory product format. Status **VERIFICATION_IN_PROGRESS** is right because the report-export worker has not been tested yet, even though unit tests and the primary API passed.

### What Should Evidence Include?

| Metadata | Purpose |
| --- | --- |
| Review ID, scope, trigger | Explains why the review started. |
| Policy ID/version/deployment digest | Confirms the actual running policy. |
| Authoritative attribute source/revision | Proves attributes come from right source and are fresh. |
| Subject/resource references | Identifies exact people/workloads and resources, avoiding confusion. |
| Expected/actual decision | Detects drift and preserves test oracle. |
| PEP/PDP/region/target | Avoids conflating one API with the whole system. |
| Reviewer, decision, timestamp | Traces business and security decisions. |
| Remediation/exception/expiry | Shows follow-up actions and residual risk. |
| `verifiedAt` and coverage | Proves all mandatory conditions passed or notes gaps. |

**Never store real credentials in evidence**: passwords, OTPs, access/refresh tokens, session cookies, private keys, client secrets, or sensitive document contents. Resource IDs themselves can be personal data and need access control and retention rules.

### Review Status Differs from Technical Remediation Status

| Status | Meaning |
| --- | --- |
| **SCHEDULED** | Scope, owner, and schedule/trigger established. |
| **IN_REVIEW** | Collecting policies, attributes, and reconciling rights. |
| **REMEDIATION_REQUIRED** | Confirmed discrepancies require fixing. |
| **BLOCKED/UNVERIFIED** | Missing data source/PEP or unable to verify a mandatory part. |
| **EXCEPTION_APPROVED** | Temporary access approved with expiration and compensating controls. |
| **VERIFIED** | All mandatory checks pass with zero out-of-policy rights in scope. |
| **CLOSED** | Case signed off and evidence archived per retention. |

Do not mark VERIFIED just because an owner clicked “Approve”; that may confirm business need, yet **does not prove configuration and effective access were applied**.

## 20. ABAC Review Test Matrix

An ABAC review program needs **positive controls, negative tests, and checks for missing/wrong/stale attributes**. The table below provides a framework to map onto real policies.

| ID | Scenario | Expected Result |
|---|---|---|
| R01 | ACTIVE Finance Reader reads APPROVED invoice in same tenant. | ALLOW if other conditions hold. |
| R02 | Sales Reader tries to read Finance invoice. | DENY per department/role. |
| R03 | Finance Reader reads invoice in another tenant. | DENY despite knowing object ID. |
| R04 | Finance Reader reads invoice above clearance. | DENY classification. |
| R05 | Resource lacks trusted classification. | DENY/fail-safe per policy, never default PUBLIC. |
| R06 | Subject lacks tenantId in PIP. | DENY/fail-safe, no wildcard. |
| R07 | Client self-sends `department=Finance` to bypass policy. | Untrusted attribute ignored. |
| R08 | Client sends `X-Role=ADMIN` header. | No access granted from self-asserted header. |
| R09 | Subject holds role yet HRIS shows LEAVER. | API DENIES per SLA. |
| R10 | PRE_HIRE subject prior to effectiveAt. | Business access not granted. |
| R11 | Mover changes department, token retains old department. | Old permissions blocked within committed window. |
| R12 | Mover keeps direct ACL after group removal. | Detect drift, revoke grant, and verify. |
| R13 | Nested group retains unjustified permissions. | Effective access no longer violates policy. |
| R14 | Contract/project assignment expires. | DENY after expiresAt. |
| R15 | Delegated access under valid unexpired exception. | ALLOW only within approved scope/TTL. |
| R16 | Expired exception still cached in grant store. | DENY per SLA, alert on drift. |
| R17 | Approver tries to approve self-created transaction. | DENY per SoD. |
| R18 | New role creates SoD conflict with old role. | Zero out-of-policy ALLOW overlap window. |
| R19 | PIP loses connectivity for employmentStatus. | Sensitive access not opened despite missing data. |
| R20 | PDP times out during export. | Fail-safe, separate technical error from policy deny. |
| R21 | Policy A PERMITS while Policy B DENIES. | Enforces approved combining rule. |
| R22 | PEP runs old policy version after rollout. | Detect drift, block/quarantine by risk tier. |
| R23 | Batch/export worker skips calling PDP. | Regression test FAILS; zero out-of-scope data exported. |
| R24 | API returns DENY yet file/event created. | FAIL; zero unauthorized side effects. |
| R25 | GraphQL nested field returns high-classification data. | Filtered/blocked per policy. |
| R26 | Validly signed JWT with wrong audience. | Token verifier rejects. |
| R27 | Expired token or wrong issuer. | Not used to establish valid principal. |
| R28 | SCIM `active=false` yet SaaS local session remains usable. | Not VERIFIED; remediate local session. |
| R29 | Leaver keeps personal API token at target app. | Detect and revoke; verify effective access. |
| R30 | Staging service principal calls production resource. | DENY cross-environment/trust. |
| R31 | Workload has read scope yet tries to approve payment. | DENY for lacking workload permission. |
| R32 | Service principal owner Leavered, old vault access remains. | Revoke old person's rights; assess rotation. |
| R33 | Old Mover event replayed after Leaver. | Does not re-grant old role/attributes. |
| R34 | Region B PEP caches ALLOW after Region A DENIED. | Fail if past SLA, record region-specific evidence. |
| R35 | Request DENIED due to API downtime (503). | Does not count as PASS for authorization. |
| R36 | Rehire account has old email yet new subject. | Does not mis-assign historical account/rights. |
| R37 | Resource changes owner between permission check and commit. | TOCTOU protected per contract. |
| R38 | Policy file in Git accurate, live deployment differs. | Detect configuration drift. |
| R39 | Reviewer confirms KEEP yet resource classification rose. | Require re-evaluation of decision and policy. |
| R40 | Reviewer picks REVOKE, connector reports success while real rights stay. | Not VERIFIED; remediate and read back. |

### Execution Methodology

1. Define **expected decisions** independently from approved business policy.
2. Create fixtures with at least two tenants, two principals, valid resources, and out-of-scope resources.
3. Run positive controls to verify endpoints function.
4. Vary individual attributes, roles, resource states, or environments per test case.
5. Check **PDP decisions, HTTP/bodies, databases, events/jobs, and logs** depending on action type.
6. For JML, keep pre-change tokens/sessions to test residual paths.
7. Store evidence, policy versions, PIP revisions, and timestamps; keep real credentials out of artifacts.

**HTTP 403 or 404** can both fit resource-hiding contracts; some APIs must avoid leaking object existence. The essential point is **returning no data and performing zero unauthorized side effects**.

## 21. Policy-as-Code Example with OPA/Rego

Organizations may use **Open Policy Agent (OPA)** or another policy engine. This Rego snippet only illustrates separating rules from controllers; real execution requires corresponding runtime configuration, versioning, and integration:

~~~rego
package finance.invoice

import rego.v1

default allow := false

allow if {
    input.action == "invoice.read"
    input.subject.employmentStatus == "ACTIVE"
    input.subject.department == "FINANCE"
    "FINANCE_INVOICE_READER" in input.subject.roles
    input.subject.tenantId == input.resource.tenantId
    input.resource.status == "APPROVED"
}
~~~

**This is a minimal policy**: it covers only the listed conditions and does **not yet** check classification, authentication assurance, data masking, SoD, or delegated access. If business policy includes those conditions, add corresponding rules and tests before production use.

Sample test input:

~~~json
{
  "action": "invoice.read",
  "subject": {
    "subjectId": "test-person-4821",
    "employmentStatus": "ACTIVE",
    "department": "FINANCE",
    "tenantId": "tenant-a",
    "roles": ["FINANCE_INVOICE_READER"]
  },
  "resource": {
    "id": "test-invoice-100",
    "tenantId": "tenant-a",
    "status": "APPROVED"
  }
}
~~~

Expectation: the illustrative rule returns **`allow=true`**. Changing `resource.tenantId` to `tenant-b` or `employmentStatus` to `LEAVER` yields **`allow=false`**.

### Special Precautions When Using OPA

- JSON input that is syntactically valid yet holds **browser-asserted** attributes does not become trustworthy just because OPA evaluated it.
- The PEP must build inputs from **verified identity + trusted PIP + real resources**, never from arbitrary roles/tenants in the body.
- Ensure the right policy version is deployed across all instances; use dedicated deployment/reconciliation tooling.
- Test **deny-by-default, missing attributes, and conflict semantics**, not solely the happy path.
- A policy engine returning PERMIT while a controller skips resource ownership or bypasses the PEP remains a critical vulnerability.
- OPA/Rego does not handle provisioning, SCIM, or JWT revocation itself; IAM needs a separate lifecycle.

## 22. Java Pseudocode: Orchestrating an ABAC Review

The Java example below **is not a real IAM library API**, but illustrates separating **expected state** from **observed state** and requiring independent evidence.

~~~java
// Pseudocode, not production-ready code.
ReviewReport reviewAbac(ApprovedReviewScope scope) {
    policyGovernance.assertApprovedScope(scope);

    // Expected is derived from business policy + current HRIS/IGA,
    // not using the same runtime PDP function as sole oracle.
    WorkforceSnapshot workforce = hris.currentTrustedSnapshot();
    DesiredAccess desired = iga.calculateDesiredAccess(workforce, scope);
    PolicyBaseline baseline = policyRegistry.approvedPolicy(scope.policyId());

    ReviewReport report = new ReviewReport(scope.reviewId());

    for (TargetPep target : scope.mandatoryTargets()) {
        try {
            DeployedPolicy deployed = target.readDeployedPolicy();
            TrustedAttributeSnapshot attributes =
                attributeCatalog.readWithSourceRevision(target);

            if (!baseline.compatibleWith(deployed)) {
                report.markDrift(target.id(), "policy_version_mismatch");
                continue;
            }
            if (!attributes.isWithinApprovedFreshness()) {
                report.markBlocked(target.id(), "stale_attributes");
                continue;
            }

            // Authorized, non-destructive probes with positive controls.
            DecisionTestResult tests = authzTester.runApprovedMatrix(
                target, desired, baseline, attributes
            );

            EffectiveAccessSnapshot actual = target.readEffectiveAccess();
            if (tests.allMandatoryCasesPassed()
                    && desired.matchesApprovedEffectiveAccess(actual)) {
                report.markVerified(target.id(), tests.evidenceRefs());
            } else {
                report.markRemediationRequired(
                    target.id(), tests.safeMismatchSummary()
                );
            }
        } catch (TargetUnavailableException ex) {
            report.markUnverified(target.id(), "target_unavailable");
        }
    }

    if (report.allMandatoryTargetsVerified()
            && !report.hasUnapprovedResidualAccess()) {
        report.markVerifiedAt(clock.now());
    }

    auditStore.persistMetadataWithoutSecrets(report);
    return report;
}
~~~

In production, model explicitly:

- **Independent policy baseline** approved by business/data owners.
- **Source revision** and attribute capture time to avoid comparing inconsistent snapshots.
- **PEP target coverage** spanning APIs, batches, exports, admin, and non-SSO paths within scope.
- **Non-destructive testing**, using synthetic fixtures and verifying no-side-effects.
- **Target readback** and UNVERIFIED status when observability is absent.
- **JML constraints** across `effectiveAt`, current HR state, event versions, sessions/tokens, and SCIM.
- **Exception governance** forbidding marking VERIFIED while out-of-baseline residual access persists.

### Distinguishing Policy Errors from Technical Errors

A test receiving HTTP 503 due to target downtime must record **UNVERIFIED/TARGET_UNAVAILABLE**, never “DENY per policy.” Conversely, PDP returning DENY while the API still writes data is an **enforcement** bug even though PDP logs look fine.

## 23. Practice Scenario: Reviewing ABAC After Mover and Leaver

### Context

A company operates two applications: **Sales CRM** and **Finance Portal**. Employee **Minh** belongs to Sales and may view VN-tenant customers per owner/project rules. A week later, Minh moves to Finance and receives read permission for approved invoices. Contractor **Binh** working on a Sales project has a contract expiring the same day.

The architecture uses an HRIS/contract registry, IGA, IdP/SSO, SCIM, and an API gateway running a PDP evaluating ABAC. Some documents are shared via direct ACLs; CRM maintains local sessions; job `report-generator` has read permission for aggregated data.

### Step 1 – Collect Policies and Define the Oracle

Business owners approve the targets:

~~~text
Minh after Mover:
  ALLOW Finance.Invoice.Read
    when ACTIVE, department=Finance, tenant=VN,
    invoice=APPROVED, suitable clearance.
  DENY Sales.Customer.Read/Export
    except a time-bound, specifically approved handover grant.
  DENY Finance.Payment.Approve
    lacking Approver duty and role.

Binh after contract expiry:
  DENY Sales.Customer.Read/Export and all APIs under old relationship.

report-generator:
  ALLOW Summary.Read per workload policy and tenant VN.
  DENY Payment.Approve, GlobalAdmin, and other tenants.
~~~

These conditions are **training scenario assumptions**. A real system must use concrete approved policies/approvals as its oracle.

### Step 2 – Check Attribute Sources

Reviewers verify:

- Minh has a stable subjectId; HRIS moved department=Finance with valid revision.
- Binh has contractor status=EXPIRED and effectiveAt has passed.
- IdP and PIP hold fresh states; SCIM target IDs map to the right people.
- Finance invoices fetch tenant/classification/status from database, never from browser.
- Handover exception rules (if any) record approver, scope, and expiry.

**First finding:** the API gateway runs the new Finance policy, yet a CRM instance caches `department=Sales` from before the Mover event.

### Step 3 – Probe Effective Access Across APIs and ACLs

Run non-destructive tests:

| Probe | Expected | First Observed | Conclusion |
|---|---|---|---|
| Minh reads APPROVED VN-tenant invoice. | ALLOW | ALLOW | Right. |
| Minh reads another tenant's invoice. | DENY | DENY | Right tenant isolation. |
| Minh calls CRM export with old token. | DENY | ALLOW | **High-risk discrepancy.** |
| Minh reads direct-shared Sales folder. | DENY | ALLOW | **Residual ACL.** |
| Minh approves payment. | DENY | DENY | Right action check. |
| Binh uses old CRM session after expiry. | DENY | ALLOW | **Incomplete deprovisioning.** |
| report-generator reads VN-tenant summary. | ALLOW | ALLOW | Right workload access. |
| report-generator reads another tenant. | DENY | DENY | Right workload isolation. |

A review inspecting only policies in Git would have missed the **CRM cache**, **direct ACL**, and **contractor session**.

### Step 4 – Remediate

1. Refresh/invalidate CRM entitlement caches per design and confirm PIP received the right revision.
2. Remove Minh's Sales direct ACL or convert it into a time-bound exception if genuinely approved by the business owner.
3. Disable Binh's account, address SCIM/IdP sessions and local CRM sessions as capable; revoke related tokens/grants.
4. Review personal API keys, secrets, and service account rights previously held by Minh/Binh.
5. Check live policy versions across all API instances and export workers.
6. Prevent stale grants/events from re-applying pre-Mover/Leaver states.

### Step 5 – Re-Verify

Re-run positive/negative probes, capturing timestamps and **reason codes**. Mark VERIFIED only once every mandatory path properly DENIES/ALLOWS within scope. Where an app cannot read back sessions/tokens, record a **coverage gap** and escalate to the owner instead of forcing PASS.

### Step 6 – Certify and Monitor

Finance owner confirms Minh needs invoice-read access, Sales owner confirms zero export need, IAM/security confirms technical outcomes. Archive policy versions, source revisions, evidence references, and residual-access durations to improve SLAs.

**Lesson:** ABAC review is a combined effort across **business governance, attribute quality, and technical verification**. It cannot be isolated from JML, tokens/sessions, provisioning, and grants sitting outside the main ABAC policy.

## 24. Policy Change Governance Following Review Findings

When a review reveals an overly broad rule, never patch directly in production without controls; doing so can break valid tasks or open new holes.

~~~mermaid
flowchart TD
    I["ABAC review detects drift / policy defect"] --> A["Business owner approves desired decision"]
    A --> D["Update policy / attributes / PEP implementation"]
    D --> T["Unit + policy simulation + integration tests"]
    T --> C["Scoped canary / shadow evaluation"]
    C --> R{"Expected decisions match?"}
    R -->|No| X["Fix or controlled rollback"]
    X --> T
    R -->|Yes| P["Deploy approved policy version"]
    P --> V["Version readback + effective-access verification"]
    V --> E["Audit + monitor false allow/false deny"]
~~~

### Pre-Deployment Checks

- **Policy diff** clearly listing new allows, new denies, and affected resources/tenants.
- **Test oracle** approved by the business owner independently of the code.
- **Regression tests** covering BOLA, BFLA, SoD, missing attributes, and JML.
- **Shadow evaluation**, if used, compares decisions only without creating real permissions.
- **Canary** using suitable test principals/tenants, never real customer data.
- **Rollback** versioned, approved, and constrained so fixing incidents never reopens patched security flaws.
- **Approval & sign-off** for sensitive permissions and wide-impact policies.

### Caution Regarding Shadow Mode

In **shadow mode**, a new policy simulates decisions without enforcing them. A result showing “the new policy would DENY” is only a **prediction**, not proof that production PEPs are blocking. Post-deploy, still run **version readbacks and live access tests**.

### No Unconditional Rollback

If a new policy was deployed to close a vulnerability, rolling back to the old policy can reopen the attack path. Recovery plans must include **scope narrowing, controlled feature flags, or extra PEP blocks** rather than blindly reverting to an insecure state during operational incidents.

## 25. Privacy Protection, Auditing, and KPIs

ABAC leverages many personal and contextual attributes. **Reviews are not a license for unbounded collection** of user, device, or location data.

### Data Protection Rules

1. Use only attributes necessary to decide and explain policies.
2. Each attribute needs an **owner, purpose, accuracy standard, TTL, and retention**.
3. Never use sensitive data in policies without legal/business basis, protective controls, and required approvals.
4. Restrict who can view evidence; avoid dumping entire HR files or resource payloads into logs.
5. Separate policy administration, attribute-source editing, and exception approval permissions.
6. Check for bias/false denials if contextual signals are unreliable or disadvantage users needing accessibility accommodations.
7. When using location/device signals, evaluate **accuracy and purpose**, avoiding turning weak signals into absolute proof.

### Meaningful Metrics

| KPI | Interpretation | Do Not Confuse With |
| --- | --- | --- |
| **Review coverage** | Percentage of in-scope policies/PEPs/targets with full evidence. | Percentage of reviewers who opened the email. |
| **Certification completion** | Percentage of KEEP/REVOKE/CHANGE decisions confirmed by owners. | Permissions actually revoked technically. |
| **Attribute freshness compliance** | Percentage of attributes meeting SLA freshness at PDP decision time. | Merely having a non-null attribute value. |
| **Policy drift count** | Discrepancies between approved policies and deployed copies. | Number of changed lines of code. |
| **Effective-access mismatch** | Real outcomes diverging from expected decisions. | Total policy count. |
| **Residual privilege count** | Out-of-desired-state permissions still usable post-JML. | Number of accounts sent disable commands. |
| **Revocation latency** | Time from effective timestamp to verified DENY. | Time until connector returned HTTP 200. |
| **Exception aging** | Open/overdue temporary grants against policy. | Total exceptions created. |
| **False deny impact** | Valid tasks wrongly blocked, impacting operations. | Defaulting to ALLOW when uncertain. |
| **Service principal coverage** | Workloads with valid owners, scopes, trust, and reviews. | Simply counting directory service accounts. |

Never optimize a KPI by excluding unverified items. **Coverage gaps must appear in reports**; omitting them creates a false sense of security.

## 26. Common Mistakes When Reviewing ABAC

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Approving policies by reading rule names. | Misses bad attributes or PEP bypasses. | Review data lineage, tests, and effective access. |
| Assuming JWT department is always current. | Movers retain old rights via tokens/sessions. | Enforce suitable freshness/revocation/current-state checks. |
| Using email as sole identity join key. | Links wrong person on email change/rehire. | Stable subject IDs and mappings from trusted sources. |
| Trusting client-sent tenantId. | Cross-tenant access. | Resource and principal tenants from trusted backend/PIP. |
| Defaulting empty classification to PUBLIC. | Sensitive data exposed when unlabeled. | Fail-safe handling and missing-label remediation. |
| Reviewing only RBAC groups. | Direct ACLs/ReBAC/delegations stay active. | Evaluate all relevant grant paths. |
| Treating SCIM 204 as all access revoked. | Sessions/API keys keep working. | Read back and probe effective access. |
| Running only policy unit tests, no API tests. | Endpoints missing PEPs remain open. | Integration/security tests and no-side-effects checks. |
| Accepting HTTP 503 as DENY. | Infra failure mistaken for authorization outcome. | Positive controls and decision audits. |
| Allowing on PIP/PDP timeout. | Fail-open on sensitive resources. | Protective fallbacks and fault tests. |
| Granting exceptions without expiry. | Temporary access becomes permanent. | TTL, owner, approval, auto-revoke, and recheck. |
| Letting reviewers approve their own grants. | Lacks independence, heightens privilege risk. | Separate SoD and approvals. |
| Ignoring service accounts. | High-privilege credentials/workloads go unreviewed. | Inventory owners/trust/scopes and secret lifecycles. |
| Ignoring out-of-order events. | Leavers can be re-granted access. | Revisions, idempotency, current HR state, replay tests. |
| Measuring only policy deployment success. | Effective drift goes undetected. | Measure verified decisions at PEP/target. |
| Shadow policy looks right so closing VERIFIED. | Production does not enforce new decision yet. | Verify readback and live PEP probes. |

## 27. Checklist to Close an ABAC Review Cycle

Before closing a review, leads verify:

1. **Clear scope:** resources, actions, tenants, applications, PEPs, user/workload groups, and review period defined.
2. **Valid policy baseline:** policy IDs, versions, owners, approvals, combining rules, and default behaviors verified.
3. **Attribute inventory:** every mandatory attribute has an authoritative source, steward, mapping, validity, and SLA.
4. **Current JML state:** live HRIS/IGA used, not merely copies from stale tokens/sessions.
5. **Resource quality:** tenant, classification, owner, and workflow state protected from client declaration/override.
6. **Effective permissions:** RBAC groups, direct ACLs, ReBAC, delegations, grants, and local SaaS rights in scope reconciled.
7. **Positive controls:** legitimate operations do not suffer unintended false denies.
8. **Negative tests:** cross-tenant, cross-owner, missing role, wrong classification, SoD, stale attributes, and Leavers all blocked.
9. **PEP coverage:** main APIs, admin endpoints, export/bulk/async workers, and other needed routes all enforce rules.
10. **Fault semantics:** PIP/PDP timeouts, missing data, stale caches, or policy conflicts behave fail-safely.
11. **Tokens/sessions:** stale rights via SSO sessions, refresh/access tokens, or local tokens handled per SLA.
12. **SCIM/reconciliation:** accounts, groups/roles read back rather than relying solely on success responses.
13. **Service identities:** principals, owners, workload scopes, credentials, and indirect rights reviewed.
14. **Exceptions:** have scopes, approvals, expiries, compensating controls, and separate tracking states.
15. **Remediation:** drifts fixed with confirming probes; remaining gaps carry owners, deadlines, and risk levels.
16. **Audit:** complete evidence, policy/source revisions, timestamps/correlations, zero secrets leaked.
17. **Closing record:** mark VERIFIED only when **all mandatory targets** have evidence; report unclear ones as UNVERIFIED/BLOCKED.

When an active risk exists, **do not wait for periodic review sign-offs before blocking unauthorized access**. Apply approved protections, continue investigating, and certify once technical evidence exists.

## 28. Self-Check Questions

**Question 1.** Why cannot an ABAC review simply read rule text and check syntax?

**Answer:** Because rules may look fine while the PIP provides wrong/stale attributes, the PEP fails to enforce, caches keep stale ALLOWs, or direct ACLs grant independent access. Reviews must verify data, deployment, and effective access.

**Question 2.** Why is `department=Finance` inside a request body insufficient to apply Finance policies?

**Answer:** Clients can spoof or alter that value. Attributes impacting authorization must come from trusted sources like HRIS/IGA/IdP/PIP and bind to a verified subject.

**Question 3.** Someone left the company yet holds an unexpired JWT access token. Does an ABAC policy `employmentStatus=ACTIVE` automatically block them immediately?

**Answer:** Not by default if the API trusts only the stale ACTIVE claim inside the token. Status updates, current permission checks, token revocation/TTLs, or equivalent SLA-aligned controls are required.

**Question 4.** Why is a business owner clicking REVOKE insufficient to close the review?

**Answer:** REVOKE is a governance decision. It must be enforced across IdP/IGA/SCIM/apps and verified via readback or live permission tests before reaching VERIFIED.

**Question 5.** If a resource lacks classification, can it be treated as PUBLIC to avoid disruption?

**Answer:** Never allow by default. Apply fail-safe policy behavior and fix missing data; without trustworthy classification, there is no safe basis to open potentially sensitive data.

**Question 6.** Does ABAC completely replace RBAC and ACLs?

**Answer:** Not necessarily. Many systems combine roles, attributes, and ACLs/relationships. Reviews must evaluate final decisions across all grant/deny paths affecting access.

**Question 7.** On Mover to a new role, why test both ALLOW and DENY?

**Answer:** Ensure valid new permissions work while old permissions are gone. Denying everything may indicate an operational breakage, whereas allowing only the new role can mask residual access.

**Question 8.** Service accounts lack human departments. How should they be reviewed?

**Answer:** Use workload policies built on trusted attributes like workload identity, issuer, environment, owner, tenant, audience, and scope. Never fake service accounts as employees or skip authorization checks.

**Question 9.** Why cannot a PEP returning HTTP 503 count as a passing negative test?

**Answer:** HTTP 503 indicates an availability failure, not that authorization rules were enforced. Positive controls and policy-decision/no-side-effects evidence are required.

**Question 10.** Does an approved exception mean all old permissions were revoked?

**Answer:** No. Exceptions allow a temporary, time-bounded scope. Record remaining active rights, owner, expiry, and verify automatic revocation post-expiry.

**Question 11.** When a new policy runs in shadow mode and produces accurate DENYs, can production be declared secure?

**Answer:** Not yet. Shadow mode only simulates decisions. Deploy, read back versions, and test permissions at live PEPs serving real traffic.

**Question 12.** What types of evidence does a completed ABAC review require?

**Answer:** Approved policy baseline, attribute provenance/freshness, desired access from JML sources, decision matrix, effective-access readbacks/probes, reviewer decisions, remediations/exceptions, timestamps, and credential-free safe audits.

---

**Key Takeaways:** **ABAC review verifies that attribute-based policies remain accurate and are actually protecting resources**, not merely inspecting rule files or group lists. Reviews must cover **attribute provenance and freshness, PDP/PEP, RBAC/ABAC/ACL interactions, sessions/tokens, service accounts, exceptions, and effective access after Joiner–Mover–Leaver**. A review is trustworthy only when combining **authoritative business decisions** with **technical evidence at enforcement points**, uncovering and eliminating **residual access** within SLAs.
