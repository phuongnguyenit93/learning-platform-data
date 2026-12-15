# Security Approval in Approval Workflows and IAM Identity Lifecycle Management

## 1. What Is Security Approval?

**Security approval** is the step of **assessing and deciding from an information security perspective** on an access request, especially when the requested permissions can pose significant risk to data, systems, privileged accounts, or Separation of Duties principles. This step sits within the **approval workflow** of Identity and Access Management (IAM) and is typically carried out by the **Security team**, an authorized security risk delegate, or an approved **policy engine** configured to evaluate a defined set of conditions automatically.

For example, Minh is an operations engineer who needs **`production.database.admin`** privileges for 45 minutes to resolve an incident. Their manager confirms this is an assigned task; the application owner identifies the database and required operations. **Security approval** additionally evaluates: Is Minh eligible to request elevated privileges, have the account and session undergone strong authentication, are there any SoD conflicts, does the scope exceed the need, and are time limits and monitoring/revocation mechanisms sufficient?

**Security approval is not just a final Approve button.** It is a reasoned decision bound to **the beneficiary, resource, action, scope, purpose, duration, conditions, and policy version**. The decision is only part of the process: afterward, the system must **provision the permissions at the target and reconcile effective enforcement**.

This lesson belongs to the **Approval workflow** chapter of the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module, centered on the **Joiner–Mover–Leaver (JML)** lifecycle. The module covers identity verification, account creation, granting and reviewing access, and revoking permissions upon relationship changes; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and preventing **residual access**.

### Learning Objectives

After this lesson, learners should be able to:

1. Distinguish **Security approval** from manager, resource owner, and application owner approvals.
2. Know **when Security approval is required**, when automated policy may be applied, and when to deny.
3. Model inputs, conditions, and assessment outcomes by risk.
4. Design approval flows ensuring **least privilege, SoD, MFA, time-bound/JIT access, and traceability**.
5. Handle modified requests, absent approvers, conflicting approvals, timeouts, and late-arriving JML events.
6. Integrate decisions with **IAM/IGA, IdP/SSO, SCIM, PAM/PIM, RBAC/ABAC/PBAC**, and resource servers.
7. Audit, test, and verify that **`approved`** is not equated with **`access active`** or **`revoked`**.

## 2. Where Does Security Approval Sit in an Approval Workflow?

An access request may pass through multiple decisions, each serving a distinct purpose:

| Stage | Core question | Accountable person/system |
|---|---|---|
| **Request validation** | Are the target subject and requested permission data-valid? | IAM/IGA, access request service |
| **Manager approval** | Does the need align with job duties and employment relationship? | Verified manager |
| **Resource owner approval** | Is access allowed to this specific data/resource? | Data owner, application/resource owner |
| **Security approval** | Are risk, privilege, SoD, MFA, scope, limits, and controls acceptable? | Security approver or authorized automated policy |
| **Compliance/legal review** | Are there specialized legal or compliance conditions? | Authorized department where applicable |
| **Fulfillment** | Did the connector assign the right permissions at the target? | IAM provisioning, PAM/PIM, SCIM/API |
| **Verification** | Does actual access match policy without excess or missing rights? | Reconciliation, application owner, monitoring |

**Security approval does not replace a manager's confirmation of business need or a data owner's authority.** Security may demand narrowing scope or adding controls, but should not independently declare that a user needs access to data not yet authorized by the business owner.

Likewise, managers or application admins must not be permitted to bypass **mandatory security guardrails** simply because business approval was granted.

### Illustrative Process

~~~mermaid
flowchart TD
    R[Access request created] --> V{Identity, scope, catalog valid?}
    V -->|No| REJ[Reject or request additional info]
    V -->|Yes| B[Manager / Resource owner review]
    B --> A{Business need approved?}
    A -->|No| REJ
    A -->|Yes| T{Security risk / policy}
    T -->|Low risk, rules sufficient| AUTO[Security policy auto-decision]
    T -->|Sensitive / exception| SEC[Security review]
    AUTO --> D{Security decision}
    SEC --> D
    D -->|DENY| REJ
    D -->|CONDITIONAL| COND[Check conditions before granting]
    COND --> F[Provisioning / PAM / SCIM]
    D -->|APPROVE| F
    F --> RB[Target readback]
    RB --> MATCH{Actual access matches?}
    MATCH -->|No| INC[Partial / remediation / escalation]
    MATCH -->|Yes| DONE[Verified access]
    DONE --> REV[Expiry / Mover / Leaver / Review]
    REV --> OFF[Revoke + verify revoked]
~~~

This diagram presents **one possible flow organization**, not a mandatory process for every enterprise. Some request types may require Security evaluation before business approval or in parallel, depending on risk and defined policies.

## 3. Security Approval Differs from Security Authentication and Authorization

All three activities relate to security, yet answer different questions:

- **Authentication:** Is the subject controlling the session/credential verified at the required assurance level?
- **Security approval:** Is **granting or activating** the requested permission approved under security conditions?
- **Runtime authorization:** At the moment an action occurs, does the user hold **active permission** for that specific resource and context?

For example, Lan signs in successfully via SSO and MFA. Security has approved that Lan may request **`report.export`** within a project. However, the API must still verify whether Lan holds an **active grant**, matching dataset, tenant, duration, data sensitivity, and export limits.

**An approval does not become an authentication token**, and **a valid access token does not prove a privileged request received Security approval**. Applications must link entitlement/grant sources to valid decisions and evaluate policy at access time.

## 4. When Is Security Approval Required?

Not every request requires a Security staff member to click Approve. Processes should define **risk-based routing** to allocate resources effectively and avoid unnecessary queue delays.

| Request category | Example | Typically suitable handling |
|---|---|---|
| **Low-risk baseline access** | Reading team internal wiki | May auto-approve via controlled policy |
| **Scoped business data** | Reading department reports | Manager/resource owner per policy |
| **Sensitive data / bulk export** | HR payroll export, customer bulk export | Security review or enhanced guardrails |
| **Identity administration** | `user.assignRole`, `federation.config.change` | Security review, SoD, time limit, and audit |
| **Production/cloud/database privilege** | Cluster admin, privileged SQL | PAM/PIM/JIT, appropriate approval |
| **Cross-tenant or cross-region access** | Accessing multi-customer data | Dedicated Security and owner review |
| **SoD-conflicting permissions** | Both creating vendors and approving payments | Usually DENY or require independent control solutions |
| **Policy exception** | Bypassing a standard rule briefly | Security exception review with compensating controls |
| **Privileged contractor/partner** | Contractor administering prod environment | Check sponsor, contract, MFA, and duration |
| **Privileged non-human identity** | CI/CD pipeline deploying to production | Workload owner + Security policy |
| **Break-glass** | Emergency system rescue during IdP/PAM failure | Pre-approved emergency process, post-event monitoring |

Examples are **reference classifications**; official approval tiers must be defined by the organization based on **data, risk, products, accountability, and applicable obligations**. Never assume all read permissions are low risk: reading secret keys or sensitive personal data can be critical.

### Do Not Equate "Requires Security Approval" with "Always Manual Review"

With clear policies already reviewed by security owners and reliable input data, an **automatic security decision** step can be valid. Record the exact **policy ID, version, conditions, and basis**—never spoof a human clicking Approve.

## 5. Participating Parties and Responsibility Boundaries

| Actor | Responsibility | Risk if permissions confused |
|---|---|---|
| **Requester** | Creates request, states justification and scope | Self-expanding scope via form |
| **Beneficiary** | Person/workload receiving access | Confused with requester on proxy requests |
| **Manager** | Confirms job duties | Cannot necessarily decide on sensitive data |
| **Resource/Data owner** | Permits access to owned resources | Must not bypass hard security guardrails |
| **Security approver** | Evaluates risk, SoD, conditions, exceptions | Must not grant roles outside workflow |
| **Risk/Compliance owner** | Approves risk exceptions within authority if needed | Does not automatically substitute for Security approver |
| **IAM/IGA administrator** | Designs catalog, policy, and fulfillment | Must not approve own requests outside rules |
| **PAM/PIM administrator** | Configures eligible/active privileged access | Must separate operational accounts from independent decisions when required |
| **Approver delegate** | Approves on behalf within delegated scope and duration | Must not exceed original authority or self-approve |
| **Auditor** | Verifies evidence and reviews effectiveness | Must not edit history to legitimize grants |

### Requester and Beneficiary Differ

For example, a manager submits a request granting access to a new hire. **`requesterId` is the manager**; **`beneficiaryId` is the employee**. Eligibility, grant history, and lifecycle checks must apply to the **beneficiary**; **`canRequestFor`** checks must apply to the **requester**. Security approval must clearly display both to prevent **impersonation** or mis-provisioning.

## 6. Input Data Required Prior to Assessment

A Security approval request should not merely say "requesting admin access." Important fields:

| Field | Purpose | Source/check |
|---|---|---|
| **requestId / version** | Binds decision to exact request version | Server-generated and managed |
| **requesterId** | Initiator | Verified session/account |
| **beneficiaryId** | Person/workload receiving access | IAM identity mapping |
| **relationshipId** | Underlying HR/contract relationship | HRIS/contract source |
| **targetSystem / tenantId** | Target and tenant boundary | Catalog and target registry |
| **catalogItem / entitlement** | Requested permission type | Governed catalog |
| **action / resourceScope** | What actions, on which objects | Least-privilege policy |
| **requestedFrom / requestedUntil** | Validity window | Server time, max TTL |
| **justification / purposeRef** | Business reason, linked ticket | Business owner verified |
| **dataClassification** | Sensitivity of involved data | Data owner/catalog |
| **currentGrants** | Existing access, including direct/inherited | IAM/target readback |
| **authenticationAssurance** | Whether session meets assurance level | Verified IdP/session |
| **approvalsSoFar** | Already approved business steps | Integrity-protected approval service |
| **policyVersion** | Policy version used for evaluation | PAP/IGA |
| **riskFindings** | SoD, toxic combinations, scope, trust | Security policy engine |

**Never ask the requester to paste passwords, access tokens, private keys, or recovery codes** for "Security verification." Credentials must be managed via separate channels; approval records should contain only necessary metadata.

## 7. Example Payload of a Request Requiring Security Approval

~~~json
{
  "requestId": "ar-20261123-0085",
  "requestVersion": 3,
  "requesterId": "person-2046",
  "beneficiaryId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "catalogItemId": "production-db-operator",
  "target": {
    "systemId": "db-payments",
    "tenantId": "org-vn",
    "environment": "production",
    "resourceId": "cluster-payments-primary"
  },
  "requestedActions": [
    "database.schema.inspect",
    "database.maintenance.execute"
  ],
  "requestedFrom": "2026-11-23T10:00:00+07:00",
  "requestedUntil": "2026-11-23T10:45:00+07:00",
  "purposeRef": "INC-2026-1427",
  "justification": "Inspect and remediate confirmed schema error",
  "approvalStatus": "PENDING_SECURITY_REVIEW",
  "businessApprovalRef": "approval-business-714",
  "riskTier": "HIGH",
  "correlationId": "corr-c6f2"
}
~~~

This is an **internal illustrative schema**, not a universal standard of OAuth, SCIM, or any IGA product. The system must verify **`requestVersion`**, beneficiary identifier, resource scope, and duration from trusted sources. **`riskTier` must not be accepted from the client as final**; it must be calculated or verified by policy.

### Why Does Versioning Matter?

Security approves version **v3** with restricted maintenance permissions. If the requester edits it to version **v4** adding **`database.superuser`** post-approval, **the old approval no longer covers the new request**. Approvals must be regenerated or re-evaluated per definitions of security-relevant changes.

## 8. Security Risk Assessment Checklist

A Security reviewer should evaluate systematically rather than merely reading the justification text:

1. **Identity trust:** Does the beneficiary have the right identity ID without duplication/spoofing?
2. **Lifecycle state:** Is the employment relationship currently active, not Leaver/suspended?
3. **Business justification:** Does the work genuinely require the access, with a trustworthy ticket/owner?
4. **Requested action:** Are exact operations requested, or an unnecessarily broad role?
5. **Resource scope:** Right system, tenant, project, environment, and data?
6. **Privilege level:** Does it include admin rights, bulk export, secret read, or IAM modifications?
7. **Existing access:** Does the user already hold equivalent rights, or does new access cause accumulation?
8. **Separation of Duties:** Does the new permission create a toxic combination or self-approval?
9. **Authentication:** Do MFA/step-up levels meet risk-based assurance?
10. **Endpoint/session risk:** Are device, session, token, and access channel trustworthy?
11. **Duration:** Is it short enough, aligned with the change window, within contract limits?
12. **Monitoring:** Are auditing, action logging, and alerts appropriately enabled?
13. **Revocation:** Will expiry or Leaver actually revoke it in the target application?
14. **Recovery:** Can the operations destroy data or permissions? Are rollbacks/backups in place?
15. **Data handling:** Do exports/downloads enforce masking, watermarking, or volume limits?
16. **Policy exceptions:** Does it bypass a mandatory guardrail? Who holds exception authority?
17. **Residual access:** Could nested groups, local accounts, API keys, or old tokens retain access?
18. **Coverage:** Are unobservable access paths documented as exceptions?

**A reasonable justification is insufficient to waive mandatory security requirements.** Conversely, a low-risk request satisfying all policies can be expedited without forcing a human reviewer to read every ticket manually.

## 9. Risk-Based Evaluation Without Relying Solely on Scores

Many organizations use a **risk score** to determine approval routes. Scores help prioritize, yet **must not override mandatory deny conditions**.

Sample evaluation dimensions:

| Dimension | Lower impact | Higher impact |
|---|---|---|
| **Action** | Read public config | Grant admin rights, delete data |
| **Resource** | Isolated test environment | Production, identity provider |
| **Data** | Public data | Sensitive data, secrets |
| **Scope** | Single owned object | Multi-tenant or system-wide |
| **Duration** | Single short session | Standing privileges |
| **Beneficiary** | Employee with verified assignment | Unowned account or expired relationship |
| **Credential** | Bound short-lived credential | Uncontrolled shared password/token |
| **Observability** | Logs/PEP have coverage | Cannot record who did what |

### Guardrails Outrank Arithmetic Averaging

A request where a **departed Leaver asks for global admin** must never turn "acceptable" simply because other factors scored low. Similarly, a forbidden SoD conflict must not receive Permit from an averaging formula.

Guiding model:

~~~text
if identity.lifecycleState invalid:
    DENY
if beneficiary not entitled to request:
    DENY
if SoD hard constraint violated:
    DENY
if target scope cannot be verified:
    DENY

risk = evaluateRisk(action, resource, data, duration, identity, controls)

if risk is low and predefinedPolicySatisfied:
    POLICY_APPROVE
else if risk is within security review mandate:
    REQUIRE_SECURITY_REVIEW
else:
    ESCALATE_OR_DENY according to approved risk policy
~~~

This is **pseudocode**, not a pre-configured engine. **Scores, thresholds, and risk-acceptance authorities must be defined by the organization**, tested, and periodically reviewed.

## 10. Least Privilege Is the Central Condition

**Least privilege** requires granted permissions to be no broader than actual need across **action, resource, time, and context**.

| Actual need | Overly broad request | What Security should consider |
|---|---|---|
| View service A logs | Cloud global admin | `logs.read` on service A |
| Restart payments service | Kubernetes `cluster-admin` | `service.restart` or namespace-scoped operation |
| Read report data | DB superuser | `SELECT` on approved views/datasets |
| Approve team expenses | Finance super-admin | `invoice.approve` within limits and SoD |
| Export data for incident | Full data lake export | Allowed dataset/columns/rows, masking |
| Deploy application | Admin across all environments | JIT deploy scoped to exact service and environment |
| Manage staff groups | Directory domain admin | Scoped group membership management |

**Security approval may require scope reduction**: from full subscription to project, permanent admin to JIT, or arbitrary edit rights to a brokered command set.

If the target system **cannot enforce narrow scope**, writing scope limits in approval text is not a security control. In that case, require **compensating controls or deny**, rather than approving and assuming safety.

## 11. RBAC, ABAC, PBAC, and Security Approval

### RBAC

**Role-Based Access Control** maps roles to permissions. Security reviews must understand the **effective permissions** of a role, not merely role names like **`READ_ONLY_ADMIN`**. A role might inherit broad permissions or hold obscure direct grants.

### ABAC

**Attribute-Based Access Control** constrains access by department, tenant, data classification, resource owner, and time. Security must verify that these attributes come from **trusted sources** and update upon Mover/Leaver.

### PBAC

**Policy-Based Access Control** turns these conditions into testable rules. Security approval can be automated if policies are pre-reviewed, yet **automating decisions** does not eliminate ownership and audit responsibilities.

### ReBAC

Where access follows project/owner relationships, relationships define scope. Security must verify **when relationships took effect, who can create relationships, and how they revoke when a project or contract ends**.

### Multi-Layer Decision Flow

~~~mermaid
flowchart TD
    Q[Request: subject/action/resource/context] --> ID{Identity and JML valid?}
    ID -->|No| DENY[DENY]
    ID -->|Yes| RBAC{Role / entitlement appropriate?}
    RBAC -->|No| DENY
    RBAC -->|Yes| SCOPE{Tenant / scope / ABAC right?}
    SCOPE -->|No| DENY
    SCOPE -->|Yes| SOD{SoD and guardrails met?}
    SOD -->|No| DENY
    SOD -->|Yes| MFA{Assurance and duration met?}
    MFA -->|No| FIX[Step-up / narrow / re-examine]
    MFA -->|Yes| REVIEW[Security decision + conditions]
~~~

This diagram evaluates **granting conditions**; it does not replace **runtime authorization checking every action** at the resource server post-grant.

## 12. Separation of Duties: Avoiding Self-Approval

**Separation of Duties (SoD)** protects against one person initiating, approving, and executing risky actions when the organization requires independence.

### Cases to Check

- Requester claims to be the **Security approver** for their own request.
- Application admin submits a request, grants the role themselves, and self-certifies fulfillment.
- User with vendor-creation rights requests payment-approval rights for that same vendor.
- Invoice creator requests a role allowing **self-approval** of invoices.
- User already holding a privileged role via nested groups requests a conflicting role.
- Approver receives delegation from someone no longer ACTIVE or whose delegation expired.

### Static and Dynamic SoD

| Type | Content | Example |
|---|---|---|
| **Static SoD** | Forbids holding conflicting permissions/roles simultaneously | `vendor.create` and `vendor.payment.approve` in the same scope |
| **Dynamic SoD** | Forbids conflicting actions on the same object/context | Cannot approve an invoice created by oneself |
| **Workflow SoD** | Separates requester, approver, provisioner, and verifier where needed | Cannot self-certify the entire admin grant chain |

Security approval should compute **effective permissions** across role hierarchies, nested groups, and direct grants. Prohibiting only two **role names** can miss a third role containing both permissions.

### SoD Is Not the Only Reason to Require Multiple Signatures

Two people clicking Approve does not guarantee independence if they share an account or both rely on faulty policy. Control **approver identity, approval authority, conflict of interest, delegation, and audit**.

## 13. Identity Checks, MFA, and Assurance Levels

Security approval may require **strong authentication** conditions when granting sensitive access:

- Verify requester/beneficiary via IdP and trusted account mappings.
- Check **`lifecycleState`, `relationshipId`, `effectiveAt`** against authoritative sources.
- Require **MFA/step-up** close to privilege activation time when needed.
- Prefer **phishing-resistant MFA** for privileged activities per appropriate policy.
- Inspect **device posture/session risk** from verified sources rather than trusting self-asserted User-Agents.
- Bind approval and grant to the **exact subject**; prohibit credential sharing.

**MFA proves a property of the session, not business need.** Manager approval proves need, not MFA. A Security-approved request also does not mean all future sessions automatically meet required assurance.

### When the Approver Makes the Decision

The **Security approver** themselves must also be authenticated and authorized. For high-risk approvals, step-up authentication when deciding or signing approvals may be required, along with tamper protection on request content post-signature.

## 14. Sequential, Parallel, and Quorum Approval Flows

Depending on policy, approval steps may be:

- **Sequential:** Manager → Resource owner → Security.
- **Parallel:** Manager and Security receive the request independently, then outcomes are aggregated.
- **Conditional:** invoke Security only when action/risk/SoD exceeds thresholds.
- **Quorum:** some decisions require multiple authorized people to agree.
- **Delegated:** valid delegate approves while primary approver is absent.
- **Policy-driven:** a category of requests auto-approves under controlled rules.

### Which Model Is Better?

| Model | Strength | Risk |
|---|---|---|
| **Sequential** | Sees full rationale from prior steps | Latency due to queued dependencies |
| **Parallel** | Reduces wait time | Requires conflict and request-version management |
| **Conditional Security** | Focuses effort on high risk | If risk classification is wrong, requests bypass review |
| **Quorum** | Increases independence for special privileges | Slower; must verify each member |
| **Auto-decision** | Speed, consistency | Depends on policy and data quality |

### Combining Decisions

A policy may require **Manager Permit AND ResourceOwner Permit AND Security Permit**. If Security returns a mandatory **Deny**, agreement from other parties does not grant override power. If Security requires **additional information**, the workflow must not be treated as Approved.

**Quorum does not mean any arbitrary set of people clicking Agree.** Verify exact **functional group, independence, authority, and count requirements**.

## 15. Security Approval Outcomes to Distinguish

A decision must carry unambiguous semantics:

| Decision | Meaning | Next action |
|---|---|---|
| **APPROVED** | Mandatory conditions met; allowed to proceed to fulfillment | Revalidate before granting |
| **APPROVED_WITH_CONDITIONS** | Approved only if specific obligations/limits are enforced | Verify conditions before activation |
| **DENIED** | Disallowed per policy or risk | Do not provision; record reason code |
| **MORE_INFO_REQUIRED** | Missing data or unclear purpose | Supply info and re-evaluate |
| **ESCALATED** | Beyond this Security reviewer tier's authority | Route to proper risk owner/process |
| **EXPIRED** | Decision no longer valid past deadline | Require fresh evaluation |
| **CANCELED / SUPERSEDED** | Request altered or cancelled | Do not grant based on old approval |
| **POLICY_APPROVED** | Authorized policy automatically approved | Record policy version and rationale |

Some products use different status names; this is a **proposed model**, not a standard OAuth/SCIM status set.

### APPROVED_WITH_CONDITIONS Is Not an Optional Note

For example, Security approves provided:
- only **`DB_MAINTENANCE`** is granted instead of **`DB_SUPERUSER`**;
- limited to **45 minutes**;
- **phishing-resistant MFA** is required;
- sensitive commands are audited;
- customer data export is blocked.

**Fulfillment must enforce these conditions**, or the request must return to assessment if the target cannot enforce them. Never turn a conditional decision into **unbounded full admin** just because a connector lacks granular support.

## 16. What Must a Security Decision Record Contain?

Illustrative example:

~~~json
{
  "decisionId": "sec-approval-20261123-028",
  "requestId": "ar-20261123-0085",
  "requestVersion": 3,
  "decision": "APPROVED_WITH_CONDITIONS",
  "approver": {
    "identityId": "security-713",
    "approvalAuthority": "PRIVILEGED_ACCESS_REVIEWER"
  },
  "evaluatedSubjectId": "person-2046",
  "targetSystem": "db-payments",
  "approvedScope": {
    "tenantId": "org-vn",
    "resourceId": "cluster-payments-primary",
    "actions": [
      "database.schema.inspect",
      "database.maintenance.execute"
    ]
  },
  "approvedFrom": "2026-11-23T10:00:00+07:00",
  "approvedUntil": "2026-11-23T10:45:00+07:00",
  "conditions": [
    "STRONG_MFA_BEFORE_ACTIVATION",
    "PAM_SESSION_AUDIT",
    "NO_BULK_EXPORT",
    "REVOKE_AFTER_EXPIRY"
  ],
  "riskTier": "HIGH",
  "reasonCode": "TIME_BOUND_MAINTENANCE_ACCEPTED",
  "policyVersion": "privileged-access-v7",
  "decidedAt": "2026-11-23T09:44:00+07:00",
  "decisionExpiresAt": "2026-11-23T10:00:00+07:00",
  "correlationId": "corr-c6f2"
}
~~~

Illustrative data, not an API standard. **`approvedUntil`** describes the permitted grant duration; **`decisionExpiresAt`** is the deadline to start fulfillment using that decision. They need not be identical.

### Fields That Must Be Bound

**A decision applies strictly to the exact request version, beneficiary, scope, and timeframe evaluated.** If those fields change materially, the workflow must invalidate the old approval and re-evaluate.

## 17. State Machine of Security Approval

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Evaluating: Check eligibility, risk, SoD
    Evaluating --> MoreInfo: Need additional data
    MoreInfo --> Evaluating: Request version updated
    Evaluating --> Approved: Conditions met
    Evaluating --> Conditional: Approved with guardrails
    Evaluating --> Denied: Policy failed
    Evaluating --> Escalated: Beyond authority
    Escalated --> Evaluating: Authorized reviewer picks up
    Approved --> Superseded: Request changed materially
    Conditional --> Superseded: Conditions or scope changed
    Approved --> Expired: Decision expired
    Conditional --> Expired: Decision expired
    Approved --> FulfillmentReady: Revalidation passed
    Conditional --> FulfillmentReady: Obligations verified
    FulfillmentReady --> [*]
    Denied --> [*]
    Expired --> [*]
    Superseded --> [*]
~~~

This is **the state machine of the approval decision itself**, excluding the post-grant entitlement lifecycle. A **`FulfillmentReady`** decision does not mean the application has received the permission; provisioning jobs, target readbacks, and runtime enforcement must still occur.

### Preventing State Tampering

Disallow transitions such as **`DENIED → FULFILLED`** without fresh evaluation, or **`SUPERSEDED → APPROVED`** via stale job retries. Each transition must carry proper **actor, version, timestamp, idempotency key, and audit**.

## 18. Rechecking Right Before Fulfillment

A dangerous flaw: Security approves at 09:00; at 09:15 the employee changes roles or becomes a Leaver; at 09:30 a worker reads the stale `APPROVED` status and grants admin privileges.

**JML conditions must be rechecked at provisioning/activation time**, not solely when the approver clicked Approve.

### Pre-Grant Check Flow

~~~text
function canFulfillApprovedRequest(request, decision):
    require decision.requestId == request.id
    require decision.requestVersion == request.version
    require decision.beneficiaryId == request.beneficiaryId
    require decision.scopeCovers(request.approvedScope)
    require decision.isValidAt(serverTime)

    identity = loadTrustedIdentity(request.beneficiaryId)
    relationship = loadAuthoritativeRelationship(request.relationshipId)

    if not relationship.isActiveFor(request.activationWindow):
        return DENY

    if identity.isTerminatedOrSuspended():
        return DENY

    if currentSourceVersionSupersedes(request.sourceVersion):
        return REEVALUATE

    if not requiredBusinessApprovalsAreValid(request):
        return DENY

    if not currentSecurityGuardsAllow(request, identity):
        return DENY

    if not allMandatoryConditionsAreEnforceable(decision.conditions):
        return DENY_OR_ESCALATE

    return PERMIT_FULFILLMENT
~~~

This is **pseudocode**. For **future-effective Joiners**, **preparing accounts** before start date may be permitted while actions remain unactivated. Processes must distinguish **prepared, provisioned, active, and usable**, rather than treating all early actions as universally wrong.

### Never Use an Old Approval to Override Leaver

A request Approved under an earlier valid version carries no authority against a **newer JML source**. Require **source version/fencing** to prevent old jobs from reopening revoked entitlements.

## 19. Security Approval in the Joiner Lifecycle

When a new person joins, systems typically auto-grant **birthright access** based on job function and pre-approved policy. Additional Security approval is needed for **sensitive permissions beyond baseline**, not necessarily every account.

### Sample Sequence

1. HRIS/contract source confirms **`personId`, `relationshipId`, and `effectiveAt`**.
2. Identity proofing and enrollment bind the right subject to accounts/authenticators.
3. IAM computes **baseline roles** per RBAC/ABAC.
4. If special access is needed, an authorized person submits an **Access request**.
5. Manager confirms duties; Security checks **least privilege, SoD, MFA, scope, and TTL**.
6. SCIM/API connector or PAM provisions access **at the permitted time**.
7. Resource server verifies action/tenant/permission.
8. Reconciliation proves no missing or excess permissions.

### Joiner Mistake

Cloning all roles of a predecessor can recreate **privilege creep** accumulated over years. Security approval should inspect **actual effective permissions**, not just template roles or job titles.

### Accounts Existing Before Start Date

Permitting identity and account preparation does not mean pre-granting usable **`production-admin`** access. If policy requires waiting for `effectiveAt`, block actions until that timestamp.

## 20. Security Approval in the Mover Lifecycle

**Mover** involves changing function, department, contract, project, tenant, or reporting line. The primary risk is **privilege accumulation**: granting new permissions without removing old ones.

### Sample Scenario

Lan transfers from Sales Operations to Finance Analysis.

| Permission | Before Mover | Desired after Mover | What to review |
|---|---|---|---|
| CRM Sales Reader | Yes | Revoke | Old groups/roles |
| CRM Customer Export | Yes via exception | Revoke immediately when basis ends | Tokens, sessions, and JIT grants |
| Finance Report Reader | No | Grant | Policy may auto-approve |
| Finance Invoice Approver | No | Grant only if approved | SoD, scope, limits |
| IAM Admin | No | No | Prevent over-broad privileges |

### What Must Security Check?

- **Before/after** permission sets, including direct grants, nested groups, and role hierarchies.
- SoD between unremoved old permissions and newly requested permissions.
- Whether pending requests still match the **new job/relationship version**.
- Whether SSO tokens/claims still contain old roles allowing unwanted actions.
- Whether target systems removed old entitlements via SCIM/API and reconciled.

**Security approval for a new role does not imply consent to keep old roles.** A complete Mover requires both **new grants and revocation of obsolete access**.

## 21. Security Approval in the Leaver Lifecycle

When employment ends, **Leaver should not require a manual Security approval round to revoke access** when policy mandates immediate revocation. Cutting access is an obligation triggered by authoritative sources and must execute promptly.

### Key Principles

1. **Do not grant new access** or execute pending requests from old approvals for a departed Leaver.
2. **Cancel/suspend** approvals and requests lacking basis.
3. **Revoke entitlements** tied to the terminated relationship in target systems.
4. **Disable IdP/SSO** and handle sessions per policy.
5. **Revoke privileged grants, JIT/PAM sessions, API keys, SSH keys, OAuth refresh/access tokens** or block them at resource servers.
6. Check **local accounts** and direct grants bypassing IGA/IdP.
7. Record **readback, revoke latency, owner, and exceptions** if residual access remains.

### Failure Example to Avoid

- 16:00: HRIS emits effective Leaver.
- 16:01: IdP disables account.
- 16:05: Queue continues executing a Security-approved request from 15:00.
- 16:06: Connector assigns admin rights in SaaS because it skipped checking current lifecycle.

This is **stale approval / stale fulfillment**. The fix is checking the JML source right before modifying access, fencing out old workflow versions, handling revocation race conditions, and reconciling at the target.

### One Person with Multiple Relationships

An individual may be both an employee and hold an independent contract. Ending one relationship must remove basis for permissions bound to **that `relationshipId`**, without wrongly deleting or keeping permissions of the other relationship. Security approval must examine **access by relationship and purpose**, not email alone.

## 22. Rejoiner: Old Approvals Do Not Automatically Reactivate

When someone returns to the organization, IAM may preserve historical identity IDs to correlate data per policy, yet **authorization must rely on the new employment relationship**.

- Never reuse **old approvals, old grants, or old tickets** to reopen access.
- Verify new job function, contract, tenant, manager, and resource scope.
- Verify account linkage to avoid reused-email collisions.
- Enrollment/MFA and devices must meet current requirements.
- Require fresh Security review when special privileges are needed.
- Reconcile so local admin accounts or direct permissions from prior tenure do not linger.

**Same person does not mean same entitlement.** Approval is a decision bound to **context and time**, not a permanent privilege following an individual forever.

## 23. Security Approval for JIT/PAM/PIM

**Just-in-time access (JIT)** restricts special privileges to specific tasks and timeframes. **PAM/PIM** can support eligibility, activation, session brokering, approval, and revocation.

### Decision Tiers

| Tier | Meaning | What must NOT be inferred |
|---|---|---|
| **Eligible approval** | User is eligible to **request activation** of role | That role is currently active |
| **Activation approval** | Specific activation request approved | That target provisioned and session/token synced |
| **Active grant** | Permission granted and unexpired | That all actions are validly usable |
| **Expired/revoked grant** | Permission lacks basis to execute | That every target/session automatically blocked it |

### What Security Should Review

- Can **standing privileges be reduced** via JIT?
- Can **actions/resources** be restricted instead of granting an entire admin role?
- Are MFA levels and **risk-based approvals** appropriate?
- Maximum duration and **early revocation capability** upon Mover/Leaver?
- Is session recording/command auditing required and properly protected?
- Can temporary tokens/credentials outlive the grant?
- Is there **readback and deny-test** evidence after expiration?

A **30-minute** JIT request is not automatically safe if it grants **`global-admin`**. Combine **narrow scope, just-enough-administration, credential protection, and enforcement**.

## 24. Security Approval for Contractors, Partners, and Guests

Organizations may maintain relationships not fully managed in employee HRIS:

| Condition | Assessment question |
|---|---|
| **Sponsor** | Who internally is accountable for the partner? |
| **Contract validity** | Until when is the contract/relationship valid? |
| **Identity proofing** | Were the partner individual/entity verified? |
| **Federation trust** | Does the external IdP meet required assurance? |
| **Resource scope** | Which apps/datasets may the partner access? |
| **MFA/device controls** | Are enhanced controls required by data/risk? |
| **Duration** | Does access duration exceed the contract? |
| **Delegation** | Is the sponsor allowed to request on behalf and approve? |
| **Revocation** | When sponsor/contract ends, who receives termination events? |

**Never assume an internal employee's manager approval suffices to grant admin access to third parties.** Require resource owners and controls tailored to external relationships.

If a sponsor becomes a Leaver, guest/contractor access must undergo **owner re-review**, preventing external accounts from operating ownerless.

## 25. Security Approval for Service Accounts and Workloads

**Service accounts, bots, CI/CD pipelines, and device identities** cannot be processed identically to employees because they usually lack hire/termination dates in HRIS.

### Required Data

- Verified **workload/client ID** and registry entry.
- **Owner team** and business approver.
- Permitted **actions, API audience, and resources**.
- Unambiguous **environment/tenant**.
- **Credential mechanism**: workload federation, managed identity, certificate, secret manager.
- **Duration and review cadence** aligned with workload lifecycle.
- **Secret/token revocation capability** if workload retires or owner changes.
- **Actual usage observability** and unused-scope detection.

### Example

A pipeline needs **`deployment.deploy`** on `service-payments` production. Security review mandates **no shared user passwords**, verifiable workload identity, restricted deployment permissions, and protection of the artifact/approval chain.

**Never lend an employee's SSO account to a bot** simply for easier approval workflows. Conversely, when a human owner leaves, never blindly delete a valid production workload: transfer ownership, review permissions and secrets known to the former owner, and plan rotation.

## 26. Break-Glass and Security Approval in Emergencies

**Break-glass** is an emergency access path **pre-designed, pre-approved, and tested** for severe incidents when standard flows cannot respond.

### Differences from Normal Security Approval

| Criterion | Normal process | Break-glass |
|---|---|---|
| **Assessment** | May require security reviewer prior to grant | May use pre-approved substitute emergency controls |
| **Timing** | Per approved need | Fast activation during verified emergency |
| **Permissions** | Least privilege per request | Still minimized as tightly as possible |
| **Audit** | Logs request/decision/provision | Immediate alerts and post-use review |
| **Credentials** | Standard IAM/PAM channels | Protected fallback mechanism |
| **Revocation** | At expiry or JML change | Immediately when emergency ends, thoroughly verified |
| **Testing** | Workflow integration tests | Periodic resilience testing when dependencies fail |

### Must Not Be Abused

- An **`URGENT`** label in a form does not automatically qualify as break-glass.
- Emergency accounts must not become **permanent backdoors**.
- If IdP/PAM fails, break-glass mechanisms should not depend entirely on the failing component itself.
- Using an emergency exception requires **cause, actor, resource scope, alerts, time limit, and post-incident review**.

**Security approval of break-glass typically occurs upfront at the policy/mechanism level**, while each invocation must be fully logged and reviewed according to risk.

## 27. Connecting Approvals with IdP, SSO, OAuth, and SCIM

### IdP/SSO

IdP and SSO handle **authentication/federation**. They may pass groups, claims, or session state, yet **Security approval does not itself become an SSO session**.

### OAuth/OIDC

- **OIDC ID token** lets the relying party confirm the authentication event.
- **OAuth access token** is for the resource server/API.
- **Refresh token** may allow obtaining new access tokens per policy.

An approval for export access may lead to group or claim updates, yet APIs must still validate **audience, scope, resource permissions, subject status, and validity conditions**. Old tokens can retain revoked roles if resource servers lack freshness checks.

### SCIM Provisioning

SCIM 2.0 creates/updates/disables **Users/Groups** in target applications. Security approval can authorize connectors to update memberships/entitlements, yet:

- **Approval is not a SCIM User or Group.**
- **SCIM `Group.members`** can modify membership if the vendor supports it.
- **`User.groups`** in the core schema is typically read-only.
- **SCIM `active=false`** does not guarantee all sessions/API keys immediately deactivate.
- Some roles/licenses require **dedicated APIs** and cannot be granted via SCIM alone.

### Connected Layers

~~~mermaid
flowchart LR
    HR[HRIS / Contract registry] --> IGA[IAM / IGA]
    REQ[Access request] --> IGA
    IGA --> SEC[Security approval + Policy]
    SEC --> PROV[SCIM / App API / PAM]
    PROV --> APP[Target application]
    IGA --> IDP[IdP / SSO / MFA]
    IDP --> APP
    APP --> AUTHZ[PEP: RBAC / ABAC / PBAC]
    APP --> OBS[Readback / Audit]
    OBS --> IGA
~~~

**Approved ≠ provisioned ≠ API permits properly ≠ revoked when rights end.** Each layer requires separate evidence and accountability.

## 28. Operational Failures: Timeouts, Retries, Concurrency, and Stale Approvals

### Timeout After Granting Access

Connector calls the API to add a role, the app applies it, yet the response is lost. The workflow must neither retry blindly nor declare total failure. **Read back** target state, prevent duplicate grants, and verify exact beneficiary/resource.

### Request Edited While Pending Approval

If Security reviewed **v3** requesting `report.read` and the requester edits to **v4** requesting `report.export`, the decision on v3 must be **superseded/invalidated** per policy; re-evaluate the altered scope.

### Two Reviewers Issue Conflicting Decisions

One reviewer `APPROVED`, another `DENIED`. The workflow must apply the **defined combining rule**; never let "last decision wins" apply if policy mandates unanimous consent or Deny precedence.

### Mover/Leaver Occurs While Pending

Require **authoritative source version** and revalidation right before fulfillment. A stale job must never **reopen entitlements** after the beneficiary changed roles or departed.

### Protected Retries

- Request ID and version bind to each decision.
- Connectors use operation/correlation IDs and **idempotency** where possible.
- Readback on ambiguous outcomes.
- Backoff and retry caps on 429/5xx.
- Never drop **`ETag`/`If-Match`** preconditions to force overwrites.
- If unconfirmable, transition to **`PARTIAL`/`FAILED`** with an owner and deadline.
- Never grant overly broad privileges as a "workaround" for a narrow request failure.

## 29. Threat Model: How Security Approvals Can Be Bypassed

| Risk | Consequence | Defense |
|---|---|---|
| **Self-approval** | Requester self-approves privileges | Role separation, identity/SoD checks |
| **Approver impersonation** | Attacker approves posing as Security | Strong auth, approver RBAC, auditing |
| **Approval replay** | Reusing decision for another request | Bind `requestId`/version/scope/subject/time |
| **Scope escalation after approval** | Changing read to admin post-approval | Immutable snapshot and re-approval |
| **Approval fatigue** | Reviewers bulk-click without inspecting | Risk grouping, clear permission UI, alerts, periodic reviews |
| **Fake ticket or justification** | Obtaining admin via fabricated incident | Verify ticket source/authoritative owner |
| **Toxic role combination** | Bypassing SoD via multiple roles/nested groups | Evaluate effective permissions and scope |
| **Wrong identity mapping** | Granting access to wrong account | Immutable identity + target ID verification |
| **Cross-tenant provisioning** | Assigning rights in another tenant | Enforce tenant ID in catalog, policy, and target |
| **Stale approval after Leaver** | Opening access for departed person | Revalidate JML right before granting |
| **Expired exception reused** | Sustaining non-compliant access | Decision expiry and re-review |
| **Connector credential compromise** | Unauthorized role grants via API | Least privilege, vault, monitoring, rotation |
| **Unenforced conditions** | "Approved with MFA" yet role stays always on | Bind conditions to PEP/PAM and readback |
| **Token/session residual access** | Access continues post-revocation | Session/token policies and target authorization |
| **Incomplete evidence** | Cannot prove who approved/granted | Decision/action/revocation traceability |

### Security Approval Is Also an Attack Surface

Approver accounts, workflow engines, approver lists, and decision APIs are **privileged assets**. Enforce strict authorization, review approval permissions, restrict service tokens, audit, and protect history from tampering. Never allow users to specify **`securityApproverId`** outside the authorized set and accept it by default.

## 30. Audit Trail: Decisions Must Be Explainable

A sound Security approval record should answer:

> Who requested access for whom, what permission on which resource, which conditions Security evaluated, what the conclusion was, which policy version applied, and whether access was actually granted/revoked as decided?

### Useful Events

1. **`RequestSubmitted`** – requester, beneficiary, scope, purpose, version.
2. **`RiskEvaluationCompleted`** – policy/risk findings, no secrets.
3. **`SecurityReviewAssigned`** – authorized approver.
4. **`SecurityDecisionRecorded`** – decision, actor, conditions, and reason.
5. **`DecisionSuperseded`/`Expired`** – old version no longer valid.
6. **`FulfillmentAuthorized`** – sources and conditions revalidated.
7. **`ProvisioningDispatched`/`Acknowledged`** – connector/target operations.
8. **`GrantObserved`** – target account/group/role state.
9. **`PrivilegedActionObserved`** – actual executed actions when required.
10. **`GrantExpired`/`Revoked`** – event, actor, and timestamp.
11. **`RevocationObserved`** – evidence access is no longer active.
12. **`ReconciliationFindingClosed`** – root cause and resolver.

### Illustrative Audit Event

~~~json
{
  "eventId": "audit-sec-20261123-087",
  "correlationId": "corr-c6f2",
  "requestId": "ar-20261123-0085",
  "requestVersion": 3,
  "beneficiaryId": "person-2046",
  "eventType": "SecurityDecisionRecorded",
  "decision": "APPROVED_WITH_CONDITIONS",
  "actorId": "security-713",
  "decisionId": "sec-approval-20261123-028",
  "policyVersion": "privileged-access-v7",
  "reasonCode": "TIME_BOUND_MAINTENANCE_ACCEPTED",
  "decisionTime": "2026-11-23T09:44:00+07:00",
  "scopeFingerprint": "scope-7d91",
  "evidenceRef": "review-privileged-284"
}
~~~

This is **illustrative JSON**, not a standard IAM format. Fingerprints and references are not cryptographic signatures unless the implementation explicitly constructs them as such.

**Logs must never contain passwords, bearer tokens, refresh tokens, private keys, recovery codes, or full sensitive personal data.** Control access, retention periods, and tamper protection for audit records.

## 31. Metrics for Evaluating Security Approval Effectiveness

| Metric | Meaning | Inference to avoid |
|---|---|---|
| **Security review volume** | Requests needing review by type and risk | More reviews do not automatically mean safer |
| **High-risk request rate** | Ratio of privileged/sensitive-data requests | Depends on measurement scope |
| **Auto-decision coverage** | How many requests fit automated policy | High rate proves nothing if policy is flawed |
| **Security decision lead time** | From ready-for-review to decision | Fast does not mean high quality |
| **Request rework rate** | Requests missing data or invalid scope | Helps improve the catalog |
| **Denial/conditional rate** | Percentage denied or approved with conditions | Never optimize solely by increasing Deny |
| **SoD conflicts prevented** | Conflicts detected/blocked | Does not reflect uncovered conflicts |
| **Stale approval blocked** | Old requests blocked after JML/version change | Must verify none slip through |
| **Conditions enforcement rate** | Grants enforcing Security limits | Requires readback and PEP evidence |
| **Approved-to-verified time** | From decision until target matches desired state | Separate from decision latency |
| **Expired approval use attempts** | Attempts to use expired decisions | Detects replays/bugs |
| **Leaver revoke latency** | From `effectiveAt` to loss of actual access | Measures residual access |
| **Unowned approver routes** | Catalog items missing Security approver or owner | Risk of stalled workflows |
| **Audit coverage** | Request–decision–grant–revoke chain captured | Must disclose out-of-scope apps |

### Different SLAs

A **wiki read** request does not need the same process as **database admin during an incident**. Tailor SLAs by permission type and risk tier. Yet for **Leaver or emergency revocation**, priority is **blocking actual access**, not waiting for routine review cycles.

## 32. Testing Security Approval Workflows

Do not test only the case where all approvers click Approve.

| Test case | Condition | Expected result |
|---|---|---|
| Valid baseline | Low risk, policy criteria met | Appropriate auto-decision |
| Privileged request | High risk, business approvals complete | Routed to Security review |
| Missing business need | Lacking required owner/ticket | More info or Deny |
| Unauthorized approver | Arbitrary user clicks Approve | No valid decision recorded |
| Self-approval | Requester equals Security reviewer under forbidden rule | Deny/escalate |
| Cross-tenant | Request for resource in another tenant | Deny |
| Broad scope | Requests global admin when read suffices | Narrow scope or Deny |
| SoD conflict | New role conflicts with effective permissions | Deny/exception control |
| Missing MFA | Insufficient assurance at activation | Step-up or do not grant |
| Request edited | Version 3 changes to 4 post-approval | v3 approval invalid for v4 |
| Approval expired | Fulfillment arrives late | Re-evaluate; do not blindly grant |
| Mover before fulfillment | Old role no longer eligible | Cancel/re-evaluate |
| Leaver before fulfillment | Relationship expired | Do not grant; remediate partial grants |
| Connector timeout | Target assigned role, response lost | Readback, prevent duplicates |
| Unenforceable conditions | Target cannot enforce time limit or MFA | Do not escalate to broad access |
| Revocation with lingering session | Group removed, yet session/token still permits | Partial and remediation |
| Reviewer Leaver | Routed reviewer departed | Reassign by authority; no spoofing |
| Approver disagreement | One Permit, one Deny | Combine per policy, not last-writer-wins |
| Break-glass | Standard flow unavailable | Only via controlled fallback path |
| Service account without owner | Bot requests cloud admin without sponsor | Deny/More info per policy |

### Testing Layers

1. **Policy unit tests:** risk, SoD, approval authority, expiry.
2. **Workflow state tests:** versioning, cancel, supersede, reassign, expiration.
3. **Integration tests:** IdP, HRIS/JML, IAM, PAM, SCIM/API, and targets.
4. **Concurrency/race tests:** approvals racing against revocation or Leaver.
5. **Adversarial tests:** post-approval subject/scope tampering, approval replay, IDOR.
6. **Failure injection:** timeouts, 429, 5xx, missing attributes, PDP unavailable.
7. **Runtime verification:** permissions sufficiently narrow and denied accurately after expiry.
8. **Audit tests:** complete evidence without secret leaks.

**Testing that approval flows succeed is insufficient without testing that the backend actually denies unauthorized actions.**

## 33. Runbook: Security Approval Stalled or Producing Drift

### Case A — Review Waiting Past Deadline

1. Verify request is still needed, beneficiary is ACTIVE, and timeframe has not passed.
2. Verify Security approver group, delegations, and current authority.
3. Check what extra info Security needs from business/resource owners.
4. Escalate per procedure; never assign the requester as approver.
5. If requester underwent Mover/Leaver or work was cancelled, invalidate stale request.
6. Record decision and full rationale.

### Case B — Security Approved, Yet Application Lacks Access

1. Verify the decision matches exact **`requestId`/version/subject/scope**.
2. Check MFA, JIT TTL, SoD, and business approval conditions.
3. Check connector mapping, tenant, and API credentials.
4. Read back result after timeouts; avoid blind duplicate POST/PATCH calls.
5. Check target role/group/entitlement directly, not just broker status.
6. If 403 persists, inspect action/object-level ABAC, SSO sessions, and caches.
7. Never grant broad Admin rights to mask a narrow entitlement error.

### Case C — Permissions Granted Exceeding Security-Approved Scope

1. Prioritize **narrowing/blocking wrong permissions** by risk.
2. Compare decision snapshot against actual target grants.
3. Identify catalog mapping errors, connector bugs, manual overrides, or request tampering.
4. Check other subjects similarly affected.
5. Reconcile tokens/sessions and direct grants.
6. Open an incident, preserve evidence, and fix policy/automation before re-granting.

### Case D — Leaver Retains Access Despite Workflow Closure

1. Check HRIS source, `effectiveAt`, `relationshipId`, and event version.
2. Check whether old approvals/requests still have executable queued jobs.
3. Check IAM, SCIM, PAM, local accounts, and cloud roles.
4. Check sessions, JWT/access tokens, refresh tokens, and API keys.
5. Block actions at PEP/RS where possible; remediate non-SSO credentials.
6. Close only when **observed access** complies with policy, or document unresolved exceptions with owner and SLA.

## 34. End-to-End Scenario: Security Approval Across JML

Suppose **Minh** works on the payments operations team. The company uses an MFA-enabled IdP, IGA, PAM/JIT, SCIM, and RBAC/ABAC-enforcing APIs.

### Phase A — Joiner

HRIS emits Joiner with `identityId`, `relationshipId`, and `effectiveAt`. IAM prepares the IdP account, MFA enrollment, and baseline **`logs.read`**. Minh is marked **eligible** to request maintenance access while on-call, without standing production-admin privileges.

### Phase B — Privileged Access Request

A production incident occurs. Minh requests **`database.maintenance.execute`** on **`cluster-payments-primary`** for 45 minutes, linked to a verified incident. Manager confirms duty; application owner identifies needed operations.

Security inspects current grants, SoD, observability, and duration. Reviewer decides **`APPROVED_WITH_CONDITIONS`**: deny global DB superuser, require strong MFA and PAM session audit, expiring at 10:45.

### Phase C — Fulfillment

PAM broker rechecks the decision and JML state, enabling the narrow role. Target confirms active role. Minh runs a maintenance command; PEP and audit record actor, action, resource, and outcome. When the incident closes early, the broker revokes the grant and verifies actual permissions dropped.

### Phase D — Mover

Minh transfers out of operations into Analytics. IAM revokes `production-maintenance` eligibility and any active grants; assigns report-reading rights per new role. An unfulfilled maintenance request must be **cancelled or re-evaluated**, never granted merely because it had Security approval when Minh was in Ops.

### Phase E — Leaver

Later, Minh leaves the company. HRIS emits Leaver, IdP blocks sign-in, IGA/SCIM deprovisions accounts/groups, and PAM revokes privileged sessions. Security and IAM inspect independent API keys, SSH keys, and local accounts. If a previously issued access token can still call an API, block at the resource server or proper revocation path; the workflow is not complete until resolved.

### Phase F — Rejoiner

Minh returns under a new relationship. Historical identity may be linked per policy, yet **old approvals must not reactivate production permissions**. New requests must be evaluated against current duties, owners, SoD, and conditions.

### Key Lesson

**Security approval controls the risk of access-granting decisions; it does not replace the full access lifecycle.** In Joiner–Mover–Leaver, what must be proven is that **access was granted for valid purpose, scope, and timing, and blocked once the basis ended**—not merely having an approval signature in a ticket.

## 35. Secure Security Approval Design Checklist

1. **Definition:** Is Security approval distinguished from business, manager, and resource owner approvals?
2. **Scope:** Is there a clear catalog of permissions needing Security review, auto-approval, and escalation?
3. **Requester/beneficiary:** Are requester and beneficiary stored separately via trusted IDs?
4. **JML:** Are `relationshipId`/`effectiveAt` and authoritative sources checked before review and fulfillment?
5. **Catalog:** Do requested items have owners, actions, targets, tenant/resource scopes, and technical mappings?
6. **Least privilege:** Are roles/scopes/times reduced to the exact task?
7. **Risk:** Are data sensitivity, environment, privilege, duration, and observability evaluated?
8. **Hard guardrails:** Are SoD, Leaver, cross-tenant, or untrusted sources protected from being outweighed by other scores?
9. **MFA/step-up:** Is appropriate assurance enforced for requesters and approvers where required?
10. **Approver authority:** Do Security reviewers hold valid rights without violating SoD via self-approval?
11. **Parallel/quorum:** Are combining rules and Deny/conflict handling unambiguous?
12. **Decision outcomes:** Are `APPROVED`, `CONDITIONAL`, `DENIED`, `MORE_INFO`, `ESCALATED`, and `EXPIRED` clearly separated?
13. **Conditions:** Are `approved-with-conditions` rules actually enforced by target/PEP/PAM?
14. **Binding:** Are decisions bound to exact `requestId`/version/subject/action/scope/time?
15. **Stale approvals:** Do edited requests, Movers, Leavers, or expired decisions trigger re-evaluation?
16. **JIT/PAM:** Can time-bound eligible/active grants replace standing admins?
17. **IdP/SSO:** Is authentication decoupled from granting and enforcing access?
18. **OAuth/SCIM:** Are token claims, groups, local app sessions, and direct grants handled properly?
19. **Fulfillment:** Do connectors track operations, timeouts, retries, and target readbacks?
20. **Leaver:** Is revocation free from waiting on re-approval when policy mandates immediate cutoff?
21. **Rejoiner:** Do decisions/grants from prior relationships stay disabled instead of auto-reviving?
22. **Non-human:** Do workloads have dedicated registries, owners, purposes, credentials, and reviews?
23. **External access:** Are sponsors, contract expirations, and federation trust controlled?
24. **Break-glass:** Is there a pre-approved emergency path with auditing and post-review?
25. **Audit:** Are decisions, policy versions, reasons, actors, evidence, and outcomes logged without secrets?
26. **Testing:** Are self-approval, replay, scope tampering, SoD, stale approval, and failure cases tested?
27. **Metrics:** Are lead time, conditional enforcement, approved-to-verified time, and revoke latency measured?
28. **Reconciliation:** Has target allow/deny behavior been verified with coverage clearly disclosed?
29. **Ownership:** Do exceptions/partial fulfillments have owners, deadlines, and escalations?
30. **Lifecycle closure:** Do cases close only when both decisions and actual permissions comply with current policy?

### Takeaways

**Security approval is the security risk assessment step in an approval workflow before granting or activating access.** It must evaluate **identity, employment relationship, action, resource scope, least privilege, SoD, MFA, duration, monitoring, and revocability**, distinguishing business decisions from Security decisions. An **`APPROVED`** outcome permits proceeding to fulfillment only; **`APPROVED_WITH_CONDITIONS`** demands full guardrail enforcement. In **Joiner–Mover–Leaver**, approvals must be **bound to exact request versions and current identity state**, never reused post-Mover/Leaver. **IdP/SSO, SCIM, PAM/JIT, RBAC/ABAC, token/session handling, and reconciliation** work together so access is accurately granted and **no residual access remains** once the basis ends.
