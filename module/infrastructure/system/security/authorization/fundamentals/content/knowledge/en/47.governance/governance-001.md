# Authorization policy owner: Defining and operating authorization policy ownership

## 1. What is an authorization policy owner?

In the **Governance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an **authorization policy owner** is the **designated individual or role accountable for the purpose, scope, risk level, suitability, and lifecycle of an authorization policy**. This person does not necessarily write code directly, operate the Policy Decision Point (PDP), assign roles to individual users, or deploy policies to production; however, they must hold organizational authority to confirm that the policy serves the right business need and is governed according to process.

A policy typically expresses a decision:

~~~text
Subject + Action + Resource + Context
                  |
                  v
       Authorization policy (RBAC / ABAC / ACL)
                  |
                  v
           PDP: PERMIT / DENY / ...
                  |
                  v
         PEP: enforce scope & obligations
~~~

**The policy owner answers the question:** *Who is accountable for explaining and approving the business intent of PERMIT/DENY decisions, subject/tenant scope, contextual conditions, exceptions, and risk level when the policy changes?*

For example, a reporting SaaS system has a rule allowing the `FinanceExporter` role to export reports in department `D1` provided step-up authentication has been completed. An engineer may implement the rule in TypeScript or policy-as-code, but the **Finance Data Owner** must confirm why that role is allowed to export, what data is permitted in the file, who is affected, and when the permission must be reviewed. **Security Governance** checks guardrails and separation of duties; **Platform/SRE** is responsible for deploying the exact approved version; **Audit** records evidence. Without a policy owner, a change made "for usability" could expand `report:export` across the entire tenant with no one truly accountable.

**Do not confuse a policy owner with the owner of a resource.** The owner of the **report-access** policy may be the Data Governance Lead; the owner of report `R17` may be Alice; the infrastructure administrator may be Platform Operations. These three roles do not automatically share the same permissions.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish between **policy owner**, policy author, reviewer, approver, operator, risk owner, and resource/data owner.
2. Design a **RACI** matrix, authority boundaries, and **separation of duties (SoD)** so policy changes do not become self-granting of permissions.
3. Bind a policy owner to business scope, tenant, resource/action, and mandatory platform guardrails.
4. Build a **policy inventory/owner registry**, transfer conditions, review cycles, and orphan policy handling.
5. Govern the full **propose → impact analysis → approval → publish → monitor → review → retire** lifecycle.
6. Define audit evidence, testing criteria, exception/risk acceptance, and KPIs/KRIs to measure governance effectiveness.
7. Practice illustrative YAML/SQL/TypeScript for ownership metadata, publish gates, and access tests.

## 2. Why does authorization need an accountable owner?

A system may have a solid PDP, complete RBAC/ABAC, and auditing yet still lose control if **no one is assigned authority to explain or review policy changes**.

| Scenario | Without a clear policy owner | With an owner and governance |
| --- | --- | --- |
| Adding export permission to the Viewer role | PR is merged because API tests pass | Owner analyzes data impact and requires appropriate permissions |
| A DENY policy locks out a tenant | No one knows whether to roll back or relax the permission | Owner coordinates incident response, checks revisions, and follows rollback procedure |
| Engineering changes an ABAC condition | Missing attributes are treated as public | Owner verifies semantics/data sources and the UNKNOWN case |
| A tenant wants to override a platform deny | Operators add arbitrary exceptions | Owner approves only within delegated scope; platform guardrails remain immutable |
| Old role is no longer used | Broad Permits linger for years | Owner reviews periodically and deprecates/removes with evidence |
| Project owner leaves the company | No one takes responsibility for the policy | Registry alerts on absent owner; successor and transfer workflow exist |
| Audit discovers excessive permissions | Unclear who accepted the risk | Someone is accountable for remediation and approving exceptions within authority |

**Governance does not mean every minor change must wait for a large committee.** It is how you **place accountability on the person with authority**, classify risk to choose proportionate controls, and retain evidence.

### Two failure modes to watch

**Over-permission:** Permissions are granted more broadly than intended. For example, the `Analyst` role receives `report:export` or `TenantAdmin` grants `GlobalOwner`.

**Under-permission:** A policy accidentally DENYs a valid operation, causing an outage or forcing staff to find workarounds. The owner must balance **least privilege** with business correctness/availability, not merely maximize the number of DENYs.

A good owner does not just ask "did the tests pass?" but asks "what business decision is being protected, who could be affected, and what evidence proves the change is right?".

## 3. Commonly confused terms

| Role | Primary responsibility | Does not inherently have permission to |
| --- | --- | --- |
| **Policy owner** | Accountable for meaning, scope, risk level, and review of the policy | Write/deploy/modify policies bypassing gates |
| **Policy author/maintainer** | Author rules, modify policy-as-code, write unit tests, maintain docs | Self-approve content they authored |
| **Business/data owner** | Decide usage needs and business/data classification | Grant platform-wide admin policies |
| **Resource owner** | Accountable for a specific object; may grant ACLs if policy permits | Modify mandatory rules or cross tenant boundaries |
| **Technical service owner** | Accountable for PDP/PEP systems, availability, and releases | Unilaterally expand business permissions |
| **Security reviewer** | Assess threat model, least privilege, SoD, and guardrails | Assume business owner accountability |
| **Policy approver** | Make approval decisions within delegated authority and quorum | Decide outside delegated scope |
| **Policy deployer/operator** | Deploy approved artifacts and roll back per procedure | Alter content after approval and publish |
| **Risk owner** | Authorized to accept residual risk under the risk framework | Create unauthorized control exceptions |
| **Tenant administrator** | Administer roles/grants within an assigned tenant | Override platform tenant-isolation guardrails |
| **Auditor** | Examine evidence and control effectiveness | Modify logs or approve changes themselves |
| **PDP** | Machine/engine that renders authorization decisions | Act as the business-accountable party |
| **PEP** | Layer that blocks or enforces authorization results | Decide policy intent on behalf of the owner |

In small organizations, one person may hold multiple management roles; however, **conflicting actions** must be separated when risk requires it. The *same team* may be assigned to maintain code and hold business accountability, but permission-expanding policy changes must not default to **self-author → self-approve → self-deploy**.

### Ownership is distinct from authority

- **Ownership metadata:** Who is accountable and must be notified/review.
- **Approval authority:** Who is **authorized to approve** a specific category of change.
- **Execution permission:** Who is allowed to invoke API actions such as `policy:update` or `policy:publish`.
- **Risk acceptance:** Who is authorized to accept an exception after risk assessment.

**An `ownerId` field does not automatically grant `policy:publish`.** The system must map the owner in a trusted registry to verified grants/authority; self-approval and high-risk policies may still remain prohibited.

## 4. Which decisions is a policy owner accountable for?

A policy owner's minimum scope includes:

1. **Policy purpose:** Why the rule exists; what business process, data, or risk it protects.
2. **Targets/tenants:** Which platform, tenants, applications, environments, and resource types the policy applies to.
3. **Subjects and actions:** Which roles, groups, subject attributes, service principals, and actions are permitted or denied.
4. **Conditions and obligations:** ABAC classification, state, time, device posture, step-up, approval, audit, and data scope.
5. **Attribute source quality:** Which authority provides roles, owner/ACL, department, tenant membership, and clearance; how `UNKNOWN` is handled.
6. **Risk classification:** Impact of permission expansion, admin operations, sensitive data, and cross-tenant exposure potential.
7. **Versions and compatibility:** Active policy revision, change history, rollback plan, and business impact.
8. **Testing:** Positive/negative cases, tenant/object/action boundary tests, data filtering, and fail-closed behavior on errors.
9. **Review cycle:** When re-certification is required, who provides evidence, and retirement conditions.
10. **Incident response:** Who analyzes a policy causing a vulnerability or outage and decides on recovery per approved procedures.

An owner **cannot** arbitrarily assert "this rule is needed" if it breaks a **mandatory guardrail**. For example, the policy owner of tenant A cannot allow tenant A users to read tenant B objects merely because "customer support needs it" without a platform-controlled cross-tenant authorization mechanism.

### Policy intent vs. implementation

**Policy intent** (business):

> FinanceExporter may export reports belonging to the current tenant, within assigned departments, when ACL permits and step-up authentication is valid. Do not export `restricted`-classified data without the corresponding approval.

**Policy implementation** (technical):

~~~text
PERMIT report:export
IF subject.role includes FinanceExporter
AND subject.tenantId = resource.tenantId
AND aclAllows(subject, resource, report:export)
AND resource.department in subject.allowedDepartments
AND stepUpProof is valid for this operation
AND restrictedApprovalRequirement is satisfied
ELSE DENY / INDETERMINATE per semantics
~~~

The owner is accountable for **approving the intent and expected cases**; the policy author is responsible for expressing it accurately; the security reviewer and test gates verify privilege-escalation paths.

## 5. RACI: Who does what in the policy lifecycle?

RACI is a tool for describing roles:

- **R — Responsible:** The person performing the work.
- **A — Accountable:** The person holding final accountability and decision authority within the work's scope.
- **C — Consulted:** Subject-matter experts consulted before a decision.
- **I — Informed:** Stakeholders who must be notified.

An example assignment for the **report-export** policy:

| Activity | Business policy owner | Policy engineering | Security governance | Platform/SRE | Audit/Risk |
| --- | --- | --- | --- | --- | --- |
| Define intent and permitted data | **A/R** | C | C | I | C |
| Author policy-as-code and unit tests | A | **R** | C | C | I |
| Analyze semantic diff / risk | **A** | R | **R** | C | C |
| Approve routine policy change | **A** | I | C | I | I |
| Approve high-risk exception | R/C | C | R | I | **A** per authority |
| Deploy approved artifact | I | C | I | **A/R** | I |
| Monitor and handle deployment errors | C | R | C | **A/R** | I |
| Periodic review and retirement | **A/R** | R | C | C | C |
| Independent audit | C | I | C | I | **A/R** |

This is a **reference template**, not a mandatory authority chart. The organization must designate **one clear A per decision**, avoiding situations where two people each assume the other approved. An activity may have multiple Rs/Cs, but for high-risk approvals, **quorum** may require multiple independent approvers and must be expressed via a separate approval policy rather than blurring RACI.

### Separation of duties examples

~~~text
PolicyAuthor != RequiredIndependentApprover
CandidatePublisher != CandidateAuthor if policy is high risk
IncidentRiskAcceptor has separate permissions from Publish
TenantPolicyOwner is not PlatformGuardrailOwner
Auditor does not modify/approve evidence they audit
~~~

**Separate by real human identity when required**, not just by different usernames or service accounts. One person using two accounts—author and approver—still constitutes self-approval if the organization prohibits self-approval.

## 6. Ownership models by policy domain and risk level

Do not assume every policy belongs solely to the "Security team." Different policy categories have different business owners.

| Policy domain | Potentially suitable owner | Authority and guardrails |
| --- | --- | --- |
| Report read/export | Business data owner or reporting product owner | Row/field scope, classification, and export approval |
| Billing/invoice | Finance process owner | Payment SoD, invoice state, tenant |
| User role grants | Identity/governance owner | Grantable roles, privilege escalation, SoD |
| Tenant isolation | Platform security owner | Mandatory cross-tenant deny, extremely narrow exceptions |
| Resource ACL sharing | Feature/data policy owner | Resource owner may only grant within delegated limits |
| API/service-to-service | Service/security owner | Workload identity, audience, delegation, least privilege |
| High-risk admin | Security governance/risk owner | Step-up, approval, audit, and time-of-use controls |
| Emergency/break-glass | Security operations + risk authority | TTL, scope, custody, audit, and post-action review |
| Storage/cloud access | Infrastructure security owner | IAM/bucket/key policy; does not replace object-level app authz |
| Audit access | Compliance/security governance owner | Tenant-scoped audit read, retention, tamper resistance |

### Domain-level owner and rule-level owner?

There may be a **policy family owner** (accountable for the entire domain) and a **policy rule steward** (responsible for a group of rules). However, the registry must show a clear chain of accountability; when a new rule is added to a family, it must not become an "orphan" because the rule owner was left blank.

### Separating business policy from platform guardrails

Example:

~~~text
Platform policy:
  DENY access to another tenant without scoped platform authority

Tenant A policy:
  PERMIT Analyst read a report if granted object ACL
  PERMIT FinanceExporter export only allowed departments with step-up

Effective result:
  Tenant-local PERMIT cannot override platform mandatory DENY
~~~

A tenant owner may propose business conditions inside tenant A, **but cannot modify or bypass tenant-isolation rules**. When cross-tenant support is required, the platform owner/security owner must evaluate a separate grant/action with audit, TTL, and approval.

## 7. Policy inventory structure

A policy owner cannot govern assets they **do not know exist**. A **policy inventory** should serve as a trustworthy governance data source binding every active policy to its accountable owner.

### Fields to store

| Information group | Suggested fields | Rationale |
| --- | --- | --- |
| Identification | `policyId`, `familyId`, `description`, `status` | Avoid confusing policies with similar names |
| Ownership | `ownerPrincipalId`/`ownerTeamId`, `ownerScope`, `backupOwner` | Establish accountability and backup |
| Business | `businessPurpose`, `dataCategory`, `policyIntent` | Avoid rules without rationale |
| Scope | `product`, `service`, `environment`, `tenantScope`, `resourceTypes` | Prevent owners from overreaching beyond scope |
| Permissions | `actions`, `subjectCategories`, `applicablePolicyDomain` | Know blast radius |
| Technical | `artifactDigest`, `revision`, `PDP/PEP deployment targets` | Trace the actual deployed version |
| Attributes | `attributeSources`, `requiredConsistency`, `unknownHandling` | Control PIP/ABAC |
| Controls | `riskTier`, `mandatoryGuardrails`, `obligations` | Proportionate review |
| Lifecycle | `createdAt`, `lastReviewedAt`, `nextReviewAt`, `successor` | Prevent stale ownership |
| Evidence | `approvalRefs`, `testEvidence`, `deploymentRefs`, `auditRefs` | Prove process compliance |
| Exceptions | `exceptionRefs`, `expiry`, `acceptedResidualRisk` | Prevent indefinite exceptions |

An inventory **should not contain raw tokens, session secrets, or customer data**. Governance metadata can be sensitive and should be access-controlled, audited, and versioned separately.

### Illustrative YAML example

~~~yaml
policyId: reports/report-export
menuContext: governance-example
policyFamily: reports
businessPurpose: Restricted report export for approved finance users
scope:
  service: reporting-api
  environment: production
  tenantMode: tenant-scoped
  resources: [report, export-job]
  actions: [report:export, export:download]
owner:
  accountableTeamId: finance-data-governance
  primaryPrincipalId: user-owner-17
  backupPrincipalId: user-owner-18
  ownerAuthorityScope: report-export-business-rules
security:
  riskTier: HIGH
  mandatoryGuardrails:
    - cross-tenant-default-deny
    - deny-on-indeterminate
    - export-step-up
  attributeSources:
    - trusted-role-store
    - report-acl-store
    - report-classification-store
policyArtifact:
  revision: 12
  digest: sha256:illustrative-digest
review:
  lastReviewedAt: 2026-11-01T00:00:00Z
  nextReviewAt: 2027-02-01T00:00:00Z
  evidenceRef: review-2026-11
state: ACTIVE
~~~

**This is an illustrative data structure**, not a built-in configuration format of any specific policy engine. The **owner** field must be updated via a protected governance API/registry; a policy author must not be allowed to edit `primaryPrincipalId` in a candidate and treat themselves as a valid approver.

## 8. Authority sources for owners and trust boundaries

Ownership metadata is **authorization-relevant data**: if the system uses the owner to select approvers, anyone who can alter the owner can indirectly alter publish permissions.

~~~mermaid
flowchart TD
    A[Author proposes policy revision] --> B[Candidate artifact and diff]
    B --> C[Governance service: trusted owner registry]
    C --> D[Resolve active owner + approval authority]
    D --> E[Risk/SoD/quorum evaluation]
    E --> F{Valid independent approvals for this digest?}
    F -- No --> G[BLOCK / record reason]
    F -- Yes --> H[Publish gate / version CAS]
    H --> I[Activation and PDP/PEP rollout]
    I --> J[Audit, review, monitoring]
~~~

### Sources of truth that should be separated

- **Policy candidate:** The rule content proposed by the author. This is data requiring review, **not the authority determining its own owner**.
- **Owner registry:** The assigned identity/unit, scope, and status; modified only via dedicated governance permissions.
- **Identity directory:** Verifies principal/team membership, employment status, and delegation.
- **Approval authority:** Defines who may approve this category of change, how many approvers are required, and SoD constraints.
- **Artifact store:** Immutable policy artifact signed/identified by digest so approvals bind to exact content.
- **Runtime binding:** The actual active revision; may differ from candidate or desired version during rollout.

### Client-submitted fields that must not be trusted

~~~json
{
  "policyId": "platform/tenant-guardrail",
  "candidateRevision": 18,
  "requestedBy": "alice",
  "ownerId": "alice",
  "approved": true,
  "riskTier": "LOW"
}
~~~

Anyone authorized to propose a policy must not be able to choose `ownerId`, `riskTier`, and `approved` to downgrade review requirements. The backend must retrieve the authoritative owner and risk classification, recompute approval conditions, and evaluate each step against the real session identity.

**Secure design:** `policy:edit`, `governance:assign-owner`, `policy:approve`, `policy:publish`, and `risk:accept-exception` are independent actions with their own scopes. Do not assume "someone permitted to edit a policy" is automatically permitted to change its owner.

## 9. Policy lifecycle and owner control points

Authorization policies evolve alongside business requirements, data models, service accounts, tenant structures, and operational systems. The owner must oversee **the entire lifecycle**, not just initial approval.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT: New policy intent
    DRAFT --> REVIEW_REQUESTED: Proposed immutable candidate
    REVIEW_REQUESTED --> CHANGES_REQUESTED: Missing evidence / risk
    CHANGES_REQUESTED --> DRAFT: Revise
    REVIEW_REQUESTED --> APPROVED: Valid owner + independent approvals
    APPROVED --> STAGED: CI/tests + deployment readiness
    STAGED --> ACTIVE: Authorized publish/activate
    ACTIVE --> UNDER_REVIEW: Review due or risk trigger
    UNDER_REVIEW --> ACTIVE: Re-certified
    UNDER_REVIEW --> SUPERSEDED: Replace with new approved revision
    ACTIVE --> SUSPENDED: Incident containment
    SUSPENDED --> ACTIVE: Authorized restore
    SUPERSEDED --> RETIRED: No active binding/dependency
    RETIRED --> [*]
~~~

**This model describes a policy family/revision conceptually.** A `SUPERSEDED` revision may remain immutable for audit/rollback; this does not mean the system may automatically reactivate it without review. Actual state transitions must be explicitly documented and enforced by APIs.

### Decisions the owner must provide at each gate

| Stage | Minimum required evidence |
| --- | --- |
| Propose | Business purpose, actor/action/resource/tenant scope, owner, and affected parties |
| Analyze | Semantic diff, risk tier, ABAC source/freshness, negative cases |
| Review | Owner attestation, risk-based security review, affected service owner consultation |
| Approve | Authority, quorum, SoD, scope, candidate digest, test evidence |
| Publish | Exact approved artifact, baseRevision/version check, environment, and rollback plan |
| Operate | Actual PDP/PEP version, deny/permit anomalies, policy violation alerts, audit |
| Re-certify | Is the policy still needed? Do rules match current data? Are exceptions/owners overdue? |
| Retire | Confirm no remaining binding/job/cache dependencies, revoke grants, retain audit |

**The owner approves business intent and risk acceptability within authority; publishing is a separate action.** A policy signed off by the owner that fails CI/SoD/publish gates must still not be automatically deployed.

### Initial publish vs. subsequent revisions

A new policy must lock down **scope and ownership** at onboarding. A new revision must be compared against the **active policy at its base version** to detect privilege expansion. Do not "reset" review history by renaming `policyId` and treating it as a brand-new policy if its actual semantics replace an existing rule.

## 10. Initial owner assignment: Who can assume accountability?

Three questions must be answered:

1. **Who understands the data/business process and policy impact?** This person is suitable as business owner.
2. **Who holds organizational authority over that scope?** For example, the Finance Data Lead governs tenant A finance, not the entire platform.
3. **Who will sustain accountability over time?** A backup/successor and a mechanism to verify the owner remains active are required.

### Policy owner onboarding process

1. The proposer supplies policy intent, resource/action scope, data classification, and expected risk tier.
2. The governance service resolves the owner domain from a **trusted configuration registry**; it does not rely on a self-declared `ownerId` in the candidate.
3. Verify the assigned owner is active, belongs to the appropriate org unit, and has no prohibited conflict of interest.
4. The owner accepts the assignment and receives documentation of responsibilities, review schedule, consultation groups, and escalation paths.
5. Security governance approves the ownership model for high-risk/guardrail policies.
6. Record assignment revision, approver, `effectiveFrom`, scope, rationale, and audit.
7. A new policy can enter review/publish gates only when ownership status satisfies requirements.

### Individual vs. team accountability

Assigning an owner to a **team** prevents loss of accountability when an individual leaves the company. However, having only `ownerTeamId` without an **active named representative** can send approvals into an unclaimed queue. A strong model typically includes:

~~~text
Accountable business team
  ├── Primary human steward
  ├── Backup human steward
  ├── Independent approver pool
  └── Escalation authority
~~~

Identity and approval must be verified at action time; the structure above does not mean primary/backup stewards can substitute for every approval type when doing so violates SoD.

### Policy owner vs. resource owner

For a policy allowing a **resource owner to share a document**, the policy owner defines the sharing boundaries: internal to the tenant, within what duration and classification; the **resource owner** may grant access to a specific document within those bounds. The resource owner cannot write a rule allowing public sharing of all restricted documents.

## 11. Changing owners: Transferring ownership is not editing a free-form field

Ownership transfers occur during reorganizations, team handoffs, employee departures, or policy splits/merges. If an uncontrolled `PATCH ownerId` is allowed, someone permitted to edit metadata could **change the owner to themselves** to self-approve changes.

### Controlled transfer model

~~~mermaid
sequenceDiagram
    participant R as Requester
    participant G as Governance registry
    participant O as Current owner
    participant N as Proposed owner
    participant S as Independent authority

    R->>G: Propose transfer with policyId, target, reason
    G->>G: Check requester's transfer permission
    G->>O: Notify / request acknowledgment as required
    G->>N: Verify eligibility + acceptance
    G->>S: Additional approval for risk/scope
    S-->>G: Signed approval for transfer revision
    G->>G: CAS ownershipRevision, commit audit
    G-->>R: Transfer accepted, effective owner changed
~~~

### Conditions to verify

- **Source authority:** The requester holds `governance:transfer-owner` for the exact policy scope.
- **Target eligibility:** The proposed owner belongs to an authorized unit, is active, and understands the policy/risk.
- **Independent control:** A high-risk transfer cannot have all steps self-approved by the current owner or new owner if SoD requires independence.
- **Revision binding:** Approval binds to policy ID, old owner, new owner, scope, `ownershipRevision`, and expiry.
- **Atomic update:** Prevent two concurrent transfers from owner A from overwriting each other; use CAS/transactions.
- **In-flight approvals:** Are approvals from the old owner still valid after transfer? The rule **must be explicit**; typically pending reviews must be re-evaluated.
- **Evidence:** Audit actor, old/new owner, approvers, reason, timestamp, transfer ID, and outcome.

### Edge cases

**Owner is no longer employed:** Do not require the departed owner to confirm if they have lost access; use an emergency transfer via substitute authority (manager, governance team) with audit and independent review.

**Team merge:** A policy family may change owners, but platform/tenant scope must not automatically expand. If policy intent changes, review semantics as a policy change.

**Owner transfers to a secondary account:** If it is the same human or a team outside scope, block it under separation-of-duties policy.

**Owner listed inside a candidate artifact:** Editing a policy file does not change the active governance owner; only the transfer workflow in the registry has that authority.

## 12. Separation of duties: An owner must not become a privilege-escalation vector

If a permission-expanding policy can be self-authored, self-approved, and self-published, it becomes an **authorization bypass** path.

### Combinations requiring protection

| Combination | Risk | Control |
| --- | --- | --- |
| Author + sole approver | Author legitimizes privilege expansion | Independent approval by human identity |
| Owner + risk acceptor | Owner accepts residual risk beyond authority | Separate risk authority for high-risk |
| Owner + owner registry admin | Self-transfers ownership to alter approval path | Transfer workflow with independence |
| Owner + service deployer | Approves and deploys content with a different digest | Immutable artifact + publish gate |
| Tenant owner + platform policy editor | Tenant breaks tenant-isolation guardrails | Registry permissions, guardrail authority |
| Auditor + audit writer/deleter | Evidence is altered or self-verified | Append-only/protected logs and independent review |
| Role-grant requester + approver | Self-elevates to Tenant/Global Admin | Role-grant SoD, step-up, and grantable-role matrix |

**SoD does not mean separating every operation in absolute terms.** For **low-risk, non-privilege-expanding** changes, an organization may allow an authorized owner group to approve under simpler rules. For **data permission expansion, superuser, cross-tenant, policy engine, approval policy, or audit controls**, stronger quorum/independent review is required.

### Checking self-approval via real human identity

~~~text
requesterAccount = alice-author
approverAccount  = alice-reviewer
humanIdentity(requesterAccount) = same Alice

=> Self-approval if policy requires human independence.
~~~

Do not merely compare user ID strings. Practical rules may check administrative groups, management chains, service account delegation, or appropriate conflict-of-interest indicators, while protecting privacy and avoiding deriving authority from untrusted data.

### Quorum by risk tier

Example:

| Change risk tier | Illustrative minimum approval | Cases to block |
| --- | --- | --- |
| LOW | Owner or delegated owner within scope | Missing owner / invalid artifact |
| MEDIUM | Policy owner + technical reviewer | Author acting as both roles when prohibited |
| HIGH | Business owner + independent security approver | Insufficient distinct approvers |
| CRITICAL | Business owner + security/risk authority + platform owner | Weakening platform guardrail, bypassing dual control |

This table is an **illustrative risk-based approval design**. The organization determines risk tier thresholds and definitions; authority must be clear when an owner is absent, quorum is not met, or an emergency occurs.

## 13. Policy change request: What evidence must the owner receive?

A policy change request needs more than a code diff. A form can be concise, but it must include enough **facts for a meaningful decision**:

~~~yaml
changeId: pc-204
policyId: reports/report-export
baseRevision: 12
candidateRevision: 13
candidateDigest: sha256:illustrative-candidate
requestedBy: engineer-42
businessJustification: Add D2 export for approved finance reviewers
scope:
  service: reporting-api
  environment: production
  tenantMode: tenant-scoped
  actions: [report:export]
  resourceClassification: restricted
semanticDiff:
  changedDecisions: 120
  newlyPermitted: 80
  newlyDenied: 40
  scopeExpanded: true
riskAssessment:
  declaredTier: HIGH
  requiredReviewers: [business-owner, security-approver]
evidence:
  policyTestSuite: authz-tests-run-915
  crossTenantNegativeTest: PASS
  rowFieldScopeTest: PASS
  stepUpTest: PASS
  rollbackPlanRef: rb-204
status: REVIEW_REQUESTED
~~~

**This is an illustrative record**, not self-proving data. The governance gateway must **recompute the risk tier from authoritative policy**, verify CI evidence/artifact digests, and verify semantic diff results. A candidate author must not be able to set `HIGH` to `LOW` or edit `changedDecisions=0` to skip security review.

### Owner checklist when reviewing a policy PR

1. Is there a concrete **business justification**, or just "the frontend needs this button to work"?
2. Which subjects gain **new PERMITs**, which roles lose permissions, and which resources/tenants change?
3. Does it broaden **actions** (view → export/share/delete/grant), **data scope** (D1 → all), or drop **obligations** (removing step-up/audit)?
4. Do new ABAC conditions use **trusted** attribute sources? Do `UNKNOWN`/timeouts fail closed?
5. Do tenant-local rules touch platform guardrails?
6. Does it cause PDP/PEP/query layers to diverge on policy versions/filters?
7. Is there evidence of **negative tests** covering export/bulk/job/search paths as well?
8. If it causes an outage, is there a safe rollback target, versioning, and monitoring?
9. Is approval bound to the **exact digest + scope + environment + test evidence**?
10. Does it remain within the reviewer's authority? If not, escalate to the appropriate owner/risk authority.

### Do not turn policy approval into rubber-stamping

An "LGTM" approval on a PR containing broad role-mapping changes does not prove the owner reviewed the **impact on effective permissions**. For policies affecting data access, display a **before/after** table, scope/obligation diffs, and newly granted permissions in a format understandable to the business owner.

## 14. Semantic diff and change risk modeling

Changing a policy is not just changing text. A single line of JSON or DSL can affect thousands of decisions.

### Comparing decisions before and after

| Old policy | New policy | Signal | What the owner must evaluate |
| --- | --- | --- | --- |
| DENY | PERMIT | **Privilege expansion** | Is the new permission justified and in scope? |
| PERMIT | DENY | Restriction | Does it block real risk or break business workflows? |
| PERMIT D1 | PERMIT D1+D2 | **Data scope expansion** | Could D2 data be exposed? |
| PERMIT + STEP_UP | PERMIT without STEP_UP | **Obligation removal** | Is removing high-risk control permitted? |
| DENY tenant B | PERMIT tenant B | **Cross-tenant expansion** | Is it prohibited by guardrails or backed by a valid exception? |
| INDETERMINATE | PERMIT | Potential fail-open | Was an attribute check lost? |
| PERMIT | PERMIT with different reason/policy | Needs review | Did audit/scope/expiry change? |

**The same PERMIT decision does not guarantee the same privileges.** Row/field scope, resource versions, expiry, mandatory audit, step-up, and data classification can all change. Semantic diffs should evaluate the **effective outcome**, not just PERMIT/DENY.

### Impact-based risk

Factors to consider:

- **Sensitivity:** Public, internal, restricted, regulated data.
- **Blast radius:** One user/object, one tenant, all tenants/platform.
- **Action severity:** Read vs. export, delete, grant role, policy management.
- **Exploitation path:** Direct API, worker, cloud credential, cross-account, signed URL.
- **Control changes:** Removing MFA, approval, SoD, audit, rate limiting, or freshness.
- **Reversibility:** Exposure of downloaded data **cannot be undone** by rolling back.

**Do not let the author decide `riskTier` when there is an incentive to lower gates.** The author may provide an initial assessment, but the final tier is determined by trusted rules/authority; any override requires justification and an appropriately authorized approver.

### Test oracles must not be generated from the current implementation

If a previous policy had a flaw, "golden tests running as before" merely preserve the bug. Owners must rely on **security invariants and approved business intent**—especially default deny, tenant isolation, object ACLs, and least privilege—and require regression tests for new bugs.

## 15. Approvals must bind to immutable artifacts and sufficient context

An approval is not an abstract, timeless "I agree with this policy." It must bind to a specific object:

~~~text
ApprovalBinding:
  policyId
  candidateRevision
  candidateDigest
  baseRevision
  environment
  tenant/resource/action scope
  riskTier and mandatory obligations
  testEvidenceDigest / CI run reference
  approvalAuthorityRevision
  ownershipRevision
  approver identity + independence
  issuedAt and expiresAt
~~~

### Why is a candidate digest needed?

Suppose the owner approves the rule:

~~~text
PERMIT report:export for FinanceExporter on own tenant and D1.
~~~

After approval, the author edits the content to:

~~~text
PERMIT report:export for any authenticated user on all tenants.
~~~

If the publish gate only checks `approvalStatus=APPROVED` and matching `policyId`, dangerous content could be deployed. Requirements:

1. The canonical artifact/digest is computed in a trusted builder from **the exact content the engine uses**.
2. Approval binds to the exact digest and revision, not a mutable branch name.
3. Any change to content/target/scope or mandatory test evidence **invalidates prior approvals**.
4. The publisher re-fetches the artifact and compares digests; checks current owner/authority revision and version CAS.
5. Maintain an audit trail of approval, artifact, rollout, and outcome.

**A digest does not replace authentication.** The signer of an approval must have verified identity, authority/scope, and SoD, and digest canonicalization must reflect the actual semantics of the compiled policy.

### Ownership changes while approval is pending

If a candidate is approved by owner A and ownership later transfers to owner B, the publish gate must follow the **policy's `ownershipRevision`**: it may require re-approval, escalation, or acceptance under defined transfer rules. Do not blindly honor old approvals forever just because a signature exists. The safer path for high-risk changes is **invalidate/revalidate** whenever the ownership revision changes.

## 16. Periodic review policy, recertification, and owner attestation

An active policy must not be forgotten after initial publication. Roles, user groups, attribute sources, tenant contracts, PEP services, and regulations can change without a single line of the policy changing.

### Questions a review must answer

- **Ongoing need:** Does this policy still serve a current function or is it stale?
- **Owner validity:** Are owner/backup still active, holding proper authority, and is a successor defined?
- **Effective permissions:** Which roles currently hold the permission; are there anomalous Permits or unused grants?
- **Data classification:** Have resource sensitivity or data residency constraints changed?
- **Tenant boundaries:** Have tenant sharing, platform support, delegation, or cross-tenant exceptions been added?
- **ABAC sources:** Are attribute providers still trusted, with correct version/freshness/UNKNOWN semantics?
- **PEP coverage:** Do APIs, GraphQL, list/search, exports, background workers, and repositories enforce identically?
- **Obligations:** Are step-up, approval, SoD, and audit operating properly?
- **Incident history:** Were there bypasses, false DENYs, missed audits, or revocation lag?
- **Exceptions:** Are any exceptions nearing expiry or risk acceptances due for re-review?
- **Lifecycle:** Can the rule be retired/simplified or permissions reduced?

### Trigger-driven review and periodic review

Reviews should not rely solely on a calendar:

| Trigger | Owner action |
| --- | --- |
| `nextReviewAt` reached | Re-certify intent, owner, permissions, and evidence |
| Product/tenant model change | Review scope and platform/tenant ownership |
| Classification or ABAC source change | Reassess data/attribute trust |
| Policy engine / combining algorithm change | Review semantics and negative tests |
| Owner/backup leaves or changes teams | Transfer ownership per workflow |
| Incident or security finding | Root-cause review, prioritize update/exception |
| IDP/session/caching strategy change | Review token revocation and effective access |
| Policy diff broadly expands permissions | On-demand high-risk review before publish |

**An overdue review does not automatically mean deleting a policy serving production**, as that could cause an outage. Use alert states, remediation deadlines, owner escalation, and risk-based restriction/disablement options approved in the governance policy.

### Example attestation record

~~~json
{
  "reviewId": "pr-2026-11-204",
  "policyId": "reports/report-export",
  "activeRevision": 12,
  "policyDigest": "sha256:illustrative-active",
  "ownerPrincipalId": "user-owner-17",
  "ownershipRevision": 5,
  "reviewedAt": "2026-11-28T10:00:00Z",
  "reviewOutcome": "RETAIN_WITH_RESTRICTIONS",
  "findings": [
    "Remove unused export grant for legacy worker",
    "Retest D1-only export filtering"
  ],
  "actionOwnerTeamId": "reporting-platform",
  "nextReviewAt": "2027-02-01T00:00:00Z",
  "evidenceRef": "audit-review-204"
}
~~~

**Attestation is not just ticking a "reviewed" box.** It must identify the reviewed policy/version, decision, findings, follow-up actions, responsible party, and traceable evidence. Do not allow an owner to flip the outcome to `PASSED` while mandatory findings remain unresolved.

## 17. Exceptions and risk acceptance: What may an owner accept?

In practice, exceptions arise: a legacy service account needs export during migration, a support engineer needs time-bounded read access, or a policy rollout bug blocks a critical workflow.

**The policy owner may propose and justify an exception, but does not necessarily have authority to accept every risk.** Especially for data leakage, cross-tenant access, privilege escalation, or disabling mandatory audit, an appropriately leveled independent **risk authority** is required.

### Exceptions vs. permanent policy changes

| Attribute | Normal policy | Exception |
| --- | --- | --- |
| Purpose | General business rule | Specific need with justification |
| Scope | Role/resource/action domain | Very narrow subject/tenant/action/resource |
| Duration | May be long-lived, periodically reviewed | Usually short-term, mandatory expiry |
| Process | Change review/publish | Risk approval and compensating controls |
| Testing | Regression across the domain | Negative tests outside exception scope |
| Termination | Supersede/retire | Auto-expire or early revocation |

### Example exception record

~~~yaml
exceptionId: ex-44
policyId: reports/report-export
requestedBy: migration-operator-7
requestedSubject: svc-legacy-export
scope:
  tenantId: tenant-a
  action: report:export
  resourceIds: [R17]
  dataScope: [D1]
reason: Time-bounded migration verification
requestedExpiry: 2026-11-29T12:00:00Z
compensatingControls:
  - independent-approval
  - operation-audit
  - isolated-service-identity
riskDecision:
  authorityRef: risk-committee-high
  outcome: PENDING
ownerReviewRef: owner-review-44
~~~

**No exception may inherently violate a platform guardrail** merely because an owner and risk reviewer agree. If a mandatory constraint must change, platform authority and a dedicated guardrail-change process with threat modeling and testing must be executed separately.

### Cases requiring immediate DENY

- Exception lacks a clear owner/subject/tenant/resource/action scope.
- Requested permission is a **platform-wide wildcard** when the reason involves one resource.
- No appropriately leveled acceptor of residual risk.
- Missing expiry or expiry exceeds policy limits.
- Approval is not bound to the exception content or is self-signed by the requester when prohibited.
- Exception could bypass SoD, encryption, or mandatory audit without an authorized mechanism.

**A policy owner does not automatically have authority to grant themselves an exception.** If they are also the user of the exception permission, examine conflict of interest and require independent approval.

## 18. Orphan policy: When no valid owner remains

An **orphan policy** is a policy whose ownership can no longer be verified: the owner account is disabled, the team disbanded, no one holds accountability, or the registry mapping is broken. The policy may still be running in production and granting broad permissions.

### States to distinguish

~~~text
OWNER_HEALTHY
  -> OWNER_AT_RISK       (backup missing, review overdue)
  -> OWNER_UNAVAILABLE   (primary inactive)
  -> OWNER_ORPHANED      (no authorized accountable owner)
  -> OWNER_TRANSFERRED   (authorized successor accepted)
~~~

Not every expired review is an orphan; **orphan means no active, authorized, accountable owner is available**, requiring dedicated escalation.

### Orphan owner runbook

1. **Detect** via directory sync, policy inventory reconciliation, review alerts, and ownership-change events.
2. **Assess the active policy**: what permissions it grants, which tenants, risk level, and whether critical business flows depend on it.
3. **Freeze privilege-expanding changes** or high-risk publishes while no valid owner exists; do not let authors self-designate approvers.
4. **Assign an interim owner** through a separate governance authority, with TTL, scope, and audit.
5. **Transfer ownership** to a verified successor; re-review pending candidates.
6. **Re-certify the policy** and resolve outstanding grants/exceptions; return owner status to healthy.
7. **Consider retiring/restricting** if the policy no longer has a valid purpose, avoiding hasty deletion that causes outages.

### Why not automatically DENY everything immediately?

If an orphan policy governs login, billing, or mandatory exports, deleting it immediately can cause an outage. Response should be risk-based: **block expansion/changes first**, reduce blast radius or suspend when warranted, and choose an approved business recovery plan.

**Having no owner does not permit skipping approval for a "quick fix."** An escalation/temporary stewardship path with specific authority is required, not a fallback allow.

## 19. Governance in a multi-tenant model

A SaaS platform may have platform policies and tenant-customizable policies. You must define **which tenant may change what**.

### Accountability tiers

| Tier | Owner | May decide | May not unilaterally decide |
| --- | --- | --- | --- |
| Platform security guardrail | Platform security owner | Mandatory deny, cross-tenant, admin boundaries | Drop controls outside authority |
| Product/domain policy | Product/business owner | Action semantics, role model, data scope | Open global permissions violating guardrails |
| Tenant-local policy | Tenant policy administrator/owner | Local role/action grants within tenant | Cross tenants, alter platform rules |
| Resource ACL | Resource owner/steward per rules | Share specific objects within limits | Change rules governing ACL behavior |
| Emergency delegated authority | Incident/security authority | Preapproved containment | Grant unbounded access to all data |

### Example: Tenant A owner proposes a grant

~~~text
requester: TenantPolicyOwner(A)
candidate:
  PERMIT tenant-A:Analyst report:read
  IF report.tenantId = A AND report.departmentId in analyst.allowedDepartments

platform mandatory:
  DENY if subject has no authority in resource.tenantId

owner decision:
  Tenant owner is authorized to approve internally if within scope.
  Platform guardrail is still evaluated.
~~~

If a tenant A policy says **PERMIT ANY report**, the system must not trust the owner merely because they are marked "tenant administrator." Rules must be compiled/evaluated with proper namespaces and guardrails; a misconfigured combining algorithm in a policy engine could let a tenant-local PERMIT beat a platform DENY.

### Tenant isolation in the owner registry

- All **owner assignments and review records** have an explicit tenant scope or platform scope.
- Tenant A cannot view or edit tenant B's policy owner registry without specific platform permissions.
- Do not take `tenantId` from the request body as authority; cross-check the principal and the **scope bound to the owner**.
- Changing tenant A's owner does not affect tenant B's assignments even if they share a policy family name.
- Shared policies have a **platform owner** and obligations to notify/consult affected tenants.
- If delegated admins exist, grants must bind to tenant, action, policy family, expiry, and SoD.

### Cross-tenant support

A support engineer authorized to assist tenant A **does not automatically gain permission** to change owners or edit policies for tenant B. Impersonation/delegation must verify the real actor, tenant, duration, purpose, and approval, and audit both the actor and the effective subject.

## 20. Owners and object/resource-level grants

A policy may allow a resource's owner to grant ACLs, but **the object's owner source** must be verified from the business database, not taken from the request.

Example object:

~~~json
{
  "documentId": "DOC-17",
  "tenantId": "tenant-a",
  "ownerId": "alice",
  "classification": "restricted",
  "aclRevision": 9,
  "status": "active"
}
~~~

Suppose Alice is permitted `document:share` internally within tenant A, but is not permitted to create anonymous public access to a `restricted` document:

~~~text
subject = Alice
action  = document:share
resource.ownerId = Alice
resource.tenantId = A
recipient.tenantId = B

=> DENY if platform policy prohibits cross-tenant sharing
   even though resource owner = Alice.
~~~

The **policy owner** of document sharing defines the conditions. **Resource owner** Alice may perform sharing only when policy allows. The approver for changing the `document:share` rule **is not necessarily Alice**.

### Owner privileges must not imply every action

- An owner may read/update but not delete under legal hold.
- An owner may share within the tenant but not via public link.
- An owner may transfer resource ownership if workflow/approval permits, but cannot change the governance policy owner.
- An owner in one tenant cannot add principals from another tenant without a cross-tenant grant.
- An object's owner cannot downgrade classification from `restricted` to `public` to bypass controls.

### Avoiding owner field name confusion

~~~text
policy_ownership.ownerPrincipalId  -> who is accountable for the policy
documents.ownerPrincipalId         -> who owns the document
~~~

Application PDP conditions must reference the right entity; prevent **PATCH /policies/.../owner** from being confused with **PATCH /documents/.../owner** due to identical field names.

## 21. Data design for ownership governance and audit

A clean data model separates **policy version**, **owner assignment**, and **approval** so changing a policy revision does not lose the history of who was accountable.

### Illustrative SQL schema

~~~sql
CREATE TABLE authorization_policy (
  policy_id            TEXT PRIMARY KEY,
  policy_family        TEXT NOT NULL,
  business_purpose     TEXT NOT NULL,
  policy_scope_json    JSONB NOT NULL,
  risk_tier            TEXT NOT NULL,
  lifecycle_state      TEXT NOT NULL,
  active_revision      BIGINT,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE policy_owner_assignment (
  policy_id            TEXT NOT NULL REFERENCES authorization_policy(policy_id),
  ownership_revision   BIGINT NOT NULL,
  accountable_team_id  TEXT NOT NULL,
  primary_principal_id TEXT NOT NULL,
  backup_principal_id  TEXT,
  scope_json           JSONB NOT NULL,
  assigned_by          TEXT NOT NULL,
  assigned_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  effective_from       TIMESTAMPTZ NOT NULL,
  effective_until      TIMESTAMPTZ,
  status               TEXT NOT NULL,
  PRIMARY KEY (policy_id, ownership_revision)
);

CREATE TABLE policy_revision (
  policy_id            TEXT NOT NULL REFERENCES authorization_policy(policy_id),
  revision             BIGINT NOT NULL,
  base_revision        BIGINT,
  artifact_digest      TEXT NOT NULL,
  artifact_ref         TEXT NOT NULL,
  author_principal_id  TEXT NOT NULL,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (policy_id, revision)
);

CREATE TABLE policy_approval_event (
  event_id             TEXT PRIMARY KEY,
  policy_id            TEXT NOT NULL,
  candidate_revision   BIGINT NOT NULL,
  candidate_digest     TEXT NOT NULL,
  ownership_revision   BIGINT NOT NULL,
  approval_context_ref TEXT NOT NULL,
  actor_principal_id   TEXT NOT NULL,
  decision             TEXT NOT NULL,
  event_time           TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (policy_id, candidate_revision)
    REFERENCES policy_revision(policy_id, revision)
);

CREATE TABLE governance_audit_outbox (
  event_id             TEXT PRIMARY KEY,
  policy_id            TEXT NOT NULL,
  event_type           TEXT NOT NULL,
  actor_principal_id   TEXT NOT NULL,
  subject_ref          TEXT NOT NULL,
  payload_json         JSONB NOT NULL,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

**This is an illustrative PostgreSQL-style SQL schema**, not a production migration: it needs indexes, check constraints, retention, encryption, Row-Level Security or tenant-aware access, canonical JSON schemas, transaction policies, and infrastructure-specific data protection. In particular:

- Only **one ACTIVE owner assignment** exists per policy/scope at a time under this model. If storing time intervals, guard against overlaps and handle concurrency.
- Approval events should be **append-only**; do not mutate old `APPROVED` rows to change the approver or digest.
- Audit events must capture the real actor, event type, old/new ownership, and outcome.
- Never treat JSONB received directly from an API as trusted; validate schemas and scopes.
- Changing owner/revision requires CAS and audit recorded in the **same transaction** where infrastructure permits; otherwise, use a durable outbox/idempotency.
- In event-sourced systems, an event log can serve as the source of truth with materialized views, provided a consistency contract exists.

### Consistency between owner assignment and publish

If the approval gate reads `ownershipRevision=5` and an admin transfers ownership to revision `6` before publish, the approval may no longer be valid. **The publish gate must check the active owner revision at decision and commit time**; high-risk policies may require re-approval.

Do not derive the owner from a candidate artifact or rely on a long-lived cached owner when review rules require fresh state. Revision/epoch numbers help detect stale ownership.

## 22. APIs and permissions for the policy owner registry

A governance service may expose the following actions:

| API/action | Permitted subject | Core conditions |
| --- | --- | --- |
| `governance:read-owner` | Caller authorized for service/tenant scope | Do not leak contacts/metadata of other tenants |
| `governance:propose-owner` | Authorized product owner/manager | Target owner active, valid scope |
| `governance:approve-transfer` | Governance/independent approver | SoD, old/new binding, and risk tier |
| `governance:commit-transfer` | Registry service identity | Approved digest/revision + CAS |
| `policy:propose` | Scoped policy author | Cannot directly edit active policy |
| `policy:review` | Scoped owner/reviewer | Immutable candidate, authority/SoD |
| `policy:approve` | Authorized approver | Digest, baseRevision, owner revision, and quorum |
| `policy:publish` | Trusted deployer | Mandatory publish gate, version CAS |
| `policy:rollback` | Operator following runbook | Approved target, environment, audit |
| `governance:accept-exception` | Risk authority | Short-lived exception, scope, and mitigation |
| `governance:attest-review` | Authorized owner/reviewer | Review exact version, no fabricated evidence |

### Security invariants for APIs

1. **Never trust caller-supplied `ownerId`/`approved`/`riskTier`** to determine authority.
2. **Tenant isolation:** Every action must check tenant scope and policy domain.
3. **No self-approval:** When quorum requires independence, the author cannot self-sign; count real human identities per policy.
4. **No arbitrary publish:** Commit only the exact approved digest with passing CI.
5. **No direct active mutation:** Changing policy content creates a new revision, never an untracked live edit.
6. **Audit persistence:** Owner changes, approvals, publishes, rejections, and rollbacks emit events with real outcomes.
7. **Fail closed:** If the owner registry, identity directory, or approval store is unavailable, do not default to allowing publish.
8. **Least privilege:** Registry readers cannot change owners; candidate authors cannot publish.

### An invalid transfer request

~~~json
{
  "policyId": "platform/tenant-isolation",
  "newOwnerPrincipalId": "alice",
  "tenantId": "tenant-a",
  "approved": true,
  "reason": "Need to debug"
}
~~~

If Alice only holds `TenantAdmin` for tenant A, the backend must deny this: **this policy belongs to the platform**, not tenant A; client-declared `approved=true` creates no authority. Even a platform editor must follow the transfer policy to avoid self-granting control over mandatory guardrails.

## 23. TypeScript: Authorizing approval against the owner registry

The code below is **TypeScript pseudocode** illustrating permission, authority, candidate digest, and SoD checks. It assumes the registry and identity authority have a **trusted source of truth** supporting consistent snapshots/versions and auditing. It cannot run standalone without the underlying interfaces.

~~~typescript
type TrustedActor = {
  principalId: string;
  humanIdentityId: string;
  activeTenantId: string | null;
  verifiedSessionId: string;
};

type PolicyCandidate = {
  policyId: string;
  revision: number;
  baseRevision: number | null;
  immutableDigest: string;
  authorPrincipalId: string;
  authorHumanIdentityId: string;
  policyDomain: "PLATFORM" | "TENANT";
  tenantId: string | null;
  affectedActions: readonly string[];
};

type OwnerAssignment = {
  policyId: string;
  ownershipRevision: number;
  ownerTeamId: string;
  primaryPrincipalId: string;
  backupPrincipalId: string | null;
  scope: {
    policyDomain: "PLATFORM" | "TENANT";
    tenantId: string | null;
  };
  status: "ACTIVE" | "UNAVAILABLE" | "ORPHANED";
};

type ApprovalDecision =
  | { kind: "GRANTED"; approvalEventId: string }
  | { kind: "DENIED"; reasonCode: string }
  | { kind: "INDETERMINATE"; reasonCode: string };

async function approvePolicyCandidate(
  actor: TrustedActor,
  policyId: string,
  revision: number,
  expectedCandidateDigest: string
): Promise<ApprovalDecision> {
  // 1. Load immutable candidate and ACTIVE owner from trusted sources;
  // never accept owner/risk from the request body.
  const [candidate, owner, approvalRules] = await Promise.all([
    policyArtifactStore.getImmutableCandidate(policyId, revision),
    ownerRegistry.getCurrentAssignment(policyId),
    governanceAuthority.getApplicableApprovalRules(policyId)
  ]);

  if (!candidate || !owner || !approvalRules) {
    return { kind: "INDETERMINATE",
             reasonCode: "GOVERNANCE_CONTEXT_UNAVAILABLE" };
  }
  if (owner.status !== "ACTIVE") {
    return { kind: "DENIED", reasonCode: "NO_ACTIVE_OWNER" };
  }
  if (candidate.immutableDigest !== expectedCandidateDigest) {
    return { kind: "DENIED", reasonCode: "ARTIFACT_DIGEST_MISMATCH" };
  }
  if (owner.scope.policyDomain !== candidate.policyDomain ||
      owner.scope.tenantId !== candidate.tenantId) {
    return { kind: "DENIED", reasonCode: "OWNER_SCOPE_MISMATCH" };
  }

  // 2. Verify approver identity, tenant, and permission.
  const authority = await governanceAuthority.evaluate({
    subject: actor,
    action: "policy:approve",
    resource: { policyId, candidate, owner },
    context: {
      ownershipRevision: owner.ownershipRevision,
      approvalRuleVersion: approvalRules.version
    }
  });
  if (authority.kind !== "PERMIT") {
    return authority.kind === "INDETERMINATE"
      ? { kind: "INDETERMINATE", reasonCode: "AUTHORITY_UNAVAILABLE" }
      : { kind: "DENIED", reasonCode: "APPROVER_NOT_AUTHORIZED" };
  }

  // 3. SoD checks human identity, not just account IDs.
  if (approvalRules.requiresIndependentHuman &&
      candidate.authorHumanIdentityId === actor.humanIdentityId) {
    return { kind: "DENIED", reasonCode: "SELF_APPROVAL_FORBIDDEN" };
  }

  // 4. Record approval within a consistency context
  // bound to artifact, owner, authority rules, and review evidence.
  const evidence = await ciEvidence.verifyForDigest(
    candidate.immutableDigest
  );
  if (evidence.status !== "PASS") {
    return { kind: "INDETERMINATE",
             reasonCode: "EVIDENCE_NOT_VERIFIED" };
  }
  return approvalStore.recordIfCurrent({
    policyId,
    candidateRevision: revision,
    candidateDigest: candidate.immutableDigest,
    expectedOwnershipRevision: owner.ownershipRevision,
    approvalRuleVersion: approvalRules.version,
    actorPrincipalId: actor.principalId,
    actorHumanIdentityId: actor.humanIdentityId,
    evidenceDigest: evidence.digest
  });
}
~~~

### Technical limitations of the example

- **`Promise.all`** does not guarantee all sources share the same snapshot. After loading, `recordIfCurrent` must verify `ownershipRevision`, `candidateDigest`, and `approvalRuleVersion` before committing; if distributed sources lack sufficient consistency, use serialization/version fences or fail closed.
- `ApprovalRuleVersion` must come from an independent governance authority; never trust a candidate rule attempting to lower its own quorum.
- `recordIfCurrent` must handle concurrent approvals, duplicate events, and idempotency; one person clicking twice must not count as two independent approvers.
- Security reviewer, owner, and risk approver may be distinct roles; one approval event does not mean quorum is met.
- For high-risk actions, **step-up** authentication for the approver and approval expiry may be required.
- When CI evidence is unavailable or mismatches the digest, never record `GRANTED`; distinguish `PASS`/`FAIL`/`UNKNOWN`.
- If a user holds scoped platform delegation, verify that delegation rather than comparing `tenantId` alone.
- An approval record does not directly activate a policy; the **publish gate** checks all conditions at deployment time.

## 24. TypeScript: Publish gate not relying on an APPROVED flag

To promote a revision to an active policy, the system must **re-verify all conditions at publish time**. An approval may have expired, ownership may have transferred, evidence may have changed, the active policy may have advanced, or `baseRevision` may no longer match.

### Publish control pseudocode

~~~typescript
type PublishRequest = {
  policyId: string;
  candidateRevision: number;
  expectedBaseRevision: number;
  targetEnvironment: "staging" | "production";
  operationId: string;
};

async function publishPolicy(
  deployer: TrustedActor,
  request: PublishRequest
): Promise<{ newRevision: number }> {
  // Check deployer permission from a separate source,
  // not from ownerId inside the candidate.
  const actorPermission = await governanceAuthority.evaluate({
    subject: deployer,
    action: "policy:publish",
    resource: {
      policyId: request.policyId,
      environment: request.targetEnvironment
    },
    context: { operationId: request.operationId }
  });
  if (actorPermission.kind !== "PERMIT") throw forbidden();

  // Conceptual transaction in the governance store.
  // If artifacts/CI live in external systems, use version/digest proofs
  // and verify consistency before writing the active binding.
  return governanceDatabase.transaction(async tx => {
    const current = await tx.policyBindings.loadForUpdate(
      request.policyId, request.targetEnvironment
    );
    const candidate = await tx.policyRevisions.getImmutable(
      request.policyId, request.candidateRevision
    );
    const owner = await tx.policyOwners.getCurrentVerified(
      request.policyId
    );
    const rules = await tx.approvalRules.getCurrent(
      request.policyId, request.targetEnvironment
    );
    if (!current || !candidate || !owner || !rules) {
      throw authorizationUnavailable();
    }
    if (current.revision !== request.expectedBaseRevision ||
        candidate.baseRevision !== current.revision) {
      throw versionConflict();
    }
    if (owner.status !== "ACTIVE") throw forbidden();

    const artifact = await artifactRegistry.getByDigest(
      candidate.immutableDigest
    );
    if (!artifact || !artifact.matchesPolicyId(request.policyId)) {
      throw forbidden();
    }

    // Check semantic impact, security guardrails,
    // test evidence, and approval quorum for exact digest/scope.
    const evidence = await ciEvidence.getVerifiedForDigest(
      candidate.immutableDigest,
      request.targetEnvironment
    );
    const reviews = await tx.approvals.findValidForCandidate({
      policyId: request.policyId,
      candidateRevision: candidate.revision,
      candidateDigest: candidate.immutableDigest,
      ownershipRevision: owner.ownershipRevision,
      approvalRuleVersion: rules.version,
      environment: request.targetEnvironment
    });
    if (!evidence || evidence.status !== "PASS" ||
        !approvalQuorum.isSatisfied({
          reviews, rules, candidate, owner, deployer
        })) {
      throw forbidden();
    }

    const guardrails = await trustedPolicyChecks.evaluate({
      candidateDigest: candidate.immutableDigest,
      environment: request.targetEnvironment,
      affectedScope: candidate.scope
    });
    if (guardrails.kind !== "PASS") throw forbidden();

    // Commit exactly one version; block concurrent publishes.
    const updated = await tx.policyBindings.compareAndSwap({
      policyId: request.policyId,
      environment: request.targetEnvironment,
      expectedRevision: current.revision,
      nextRevision: candidate.revision,
      candidateDigest: candidate.immutableDigest
    });
    if (!updated) throw versionConflict();
    await tx.auditOutbox.insertUnique({
      operationId: request.operationId,
      eventType: "POLICY_BINDING_COMMITTED",
      actorId: deployer.principalId,
      policyId: request.policyId,
      ownershipRevision: owner.ownershipRevision,
      oldRevision: current.revision,
      newRevision: candidate.revision,
      candidateDigest: candidate.immutableDigest
    });
    return { newRevision: candidate.revision };
  });
}
~~~

### Limitations to acknowledge

1. **The code is pseudocode**: `artifactRegistry`, CI evidence, and policy checks may reside outside the database transaction. A local transaction **does not guarantee cross-service atomicity**. Pre-verify immutable evidence, use version fences, recheck near commit, and use a durable outbox with rollout state.
2. Recording **binding committed** does not mean every PDP/PEP has loaded the revision. Runtime rollout must monitor desired/observed versions, canary, cache invalidation, and deployment errors.
3. If approvals expire or the owner revision changed, re-evaluate. Approvals below quorum **must never** be treated as valid.
4. If `trustedPolicyChecks` or the owner registry is unavailable, high-risk publishes must **fail closed** or use an approved separate emergency path; never skip checks by default.
5. `BaseRevision`/`candidateDigest` must bind to **environment and tenant scope** so a staging approval cannot be reused in production.
6. An owner may also be the deployer only when SoD/risk policy permits; never infer it from ownership.
7. A rollback is also a policy activation and requires its own guardrails/authority; never allow unrestricted activation of arbitrary old revisions.

### Handling publish errors

If publishing is blocked, return an appropriate governance **`reasonCode`** to authorized callers—such as `OWNER_ORPHANED`, `OWNERSHIP_REVISION_CHANGED`, `APPROVAL_DIGEST_MISMATCH`, `QUORUM_NOT_MET`, or `BASE_REVISION_CONFLICT`. Do not expose the full policy graph, sensitive approver lists, or customer data to unauthorized callers.

## 25. Audit evidence: Owners must be able to prove their decisions

Governance works when an auditor or incident responder can answer: **who was accountable, who proposed, who reviewed, who approved, which artifact was published, which version ran, and which permissions changed?**

### Reference event taxonomy

~~~text
POLICY_OWNER_ASSIGNED
POLICY_OWNER_TRANSFER_REQUESTED
POLICY_OWNER_TRANSFER_APPROVED / REJECTED
POLICY_OWNER_TRANSFER_COMMITTED
POLICY_REVIEW_REQUESTED
POLICY_REVIEW_APPROVED / CHANGES_REQUIRED
POLICY_APPROVAL_GRANTED / REVOKED / EXPIRED
POLICY_CHANGE_REJECTED
POLICY_PUBLISH_REQUESTED
POLICY_BINDING_COMMITTED
POLICY_ROLLOUT_COMPLETED / FAILED
POLICY_EXCEPTION_REQUESTED / ACCEPTED / EXPIRED
POLICY_RECERTIFICATION_COMPLETED / OVERDUE
POLICY_ORPHAN_DETECTED / RESOLVED
POLICY_RETIRED
~~~

Not every product needs these exact names. What matters is **distinguishing approval, binding, rollout, and actual effect**; a `POLICY_APPROVAL_GRANTED` event does not mean the policy is active.

### Example audit event

~~~json
{
  "eventId": "gov-evt-214",
  "eventType": "POLICY_APPROVAL_GRANTED",
  "policyId": "reports/report-export",
  "candidateRevision": 13,
  "candidateDigest": "sha256:illustrative-candidate",
  "ownershipRevision": 5,
  "actorPrincipalId": "security-reviewer-2",
  "actorHumanIdentityRef": "human-approval-2",
  "actingRole": "IndependentSecurityApprover",
  "tenantScope": "tenant-a",
  "environment": "production",
  "riskTier": "HIGH",
  "approvalRuleVersion": "approval-v4",
  "testEvidenceRef": "ci-915",
  "decision": "GRANTED",
  "occurredAt": "2026-11-28T11:00:00Z",
  "operationId": "change-pc-204"
}
~~~

### Audit attributes requiring care

- **Real actor** and effective subject/delegation when impersonation is supported.
- **Policy ID, owner revision, candidate digest, base revision**, environment, and scope.
- **Separate decision and outcome**: approved, committed, activated, failed.
- **Durability:** Audit events must be stored via a protected source with appropriate append-only or tamper-evident controls.
- **Privacy:** Never log raw tokens, OTPs, customer data, full sensitive membership lists, or policy secrets.
- **Change traceability:** Include reason, ticket/incident, and risk acceptance reference, not just a timestamp.
- **Retention:** Defined by organizational/regulatory requirements; do not hardcode a single value across all documents.

### Audit is not an authorization enforcement tool

An event stating "Owner Alice approved" does not prove Alice holds authority now; **the approval gate must verify authority when recording the decision**. Audit stores evidence of it; it does not replace runtime permissions.

### What if auditing fails?

For governance actions where policy requires **durable audit**, ownership changes or publishes must not be considered complete if durable evidence cannot be recorded. Use a **transactional outbox** in the same commit as the registry/binding, or another protocol guaranteeing consistency. If asynchronous, enforce ack/retry/idempotency and backlog monitoring.

## 26. Operating during owner absence, conflicts, or incidents

Governance must handle **availability** without creating an "if the owner does not respond, auto-approve" path.

### Real-world scenarios

| Scenario | Correct action |
| --- | --- |
| Owner on leave | Use authorized backup/delegation with matching scope and TTL |
| Owner account disabled | Escalate to governance, consider interim owner, never use old account |
| Owner wants to approve a change they authored | Enforce SoD, use independent approver when required |
| Tenant owner proposes changing platform guardrail | Route to platform security authority; never auto-accept |
| Active security incident | Narrowly scoped emergency/containment path with audit |
| PDP/policy governance store outage | Do not self-grant publish permissions; prioritize fail-closed/recovery |
| New policy locks out approvers | Out-of-band recovery with verified revision/digest |
| Owner and risk reviewer disagree | Escalate to designated authority; document residual risk |
| Product decommissioned | Retire policy after checking dependencies, grants, and audit |

### Emergency rollback vs. emergency owner assignment

**Emergency rollback** restores an appropriate policy version per incident procedure without changing long-term accountability. **Interim ownership assignment** is a separate governance change with scope/expiry that does not automatically grant the designee permission to publish all rules.

### Incident workflow

~~~mermaid
flowchart TD
    A[Authorization outage or security finding] --> B[Identify active policy and accountable owner]
    B --> C{Owner reachable and authorized?}
    C -- Yes --> D[Coordinate risk review + containment]
    C -- No --> E[Independent governance escalation]
    E --> F[Scoped interim steward or emergency runbook]
    D --> G[Propose targeted mitigation / rollback]
    F --> G
    G --> H[Verify artifact, SoD, guardrails, audit]
    H --> I[Controlled activation + health checks]
    I --> J[Revoke emergency grants + postmortem]
    J --> K[Update registry, tests, owner review]
~~~

An incident requires **tracing the active revision**, not just the candidate in Git. If a tenant's PEP uses an older revision due to caching, the owner must coordinate with Platform to verify actual decisions and rollback/revocation conditions.

### When a policy must be suspended

A policy causing a vulnerability can be suspended rather than waiting for the owner's periodic review. However, suspending a policy may disrupt payments, record access, or report processing. `policy:suspend` requires authorization, impact assessment, and audit; fallback semantics must enforce **default deny** or a replacement policy, never an implicit broad Permit.

## 27. Measuring governance effectiveness with KPIs and KRIs

**KPIs** reflect operational effectiveness; **KRIs** reflect control risk. These metrics do not conclusively prove a system is secure, but they help detect drifting ownership/processes.

| Metric | Formula or measurement | Interpretation |
| --- | --- | --- |
| **Owner coverage** | Active policies with verified owner / total active policies | Ratio of policies with accountable owners |
| **Backup coverage** | High-risk policies with valid backup / total high-risk policies | Resilience during owner absence |
| **Review compliance** | Reviews completed on time / reviews due | Recertification quality |
| **Orphan exposure age** | Duration active policies remain with orphaned owners | Prolonged ownership risk |
| **High-risk approval compliance** | High-risk publishes with valid quorum/evidence / total high-risk publishes | Review gate effectiveness |
| **Exception overdue rate** | Unresolved expired exceptions / total active exceptions | Exception backlog |
| **Privilege-expansion escape** | Gate-bypassing privilege expansions detected post-deploy | Control failure indicator |
| **Rollout version drift** | PDP/PEP instances running non-desired revision beyond SLA | Deployment control gap |
| **Owner transfer lag** | Time from request to active assignment | Handoff responsiveness |
| **Policy incident recurrence** | Repeat incidents with same root cause post-fix | Regression/governance quality |
| **Audit evidence completeness** | Events with full actor/digest/owner/scope/outcome / required events | Auditability |
| **Review finding closure** | Findings resolved within SLA / total due findings | Whether review outcomes are executed |

### Avoiding "green KPIs" that miss the goal

**100% owner coverage** is meaningless if every policy is assigned to one team that does not understand the data. **100% review compliance** is insufficient if owners click approve automatically. **Rising DENY counts** do not prove better security, as they may reflect an outage.

Combine quantitative metrics with qualitative checks:

- Sample high-risk policies to verify owners can explain intent and effective permissions.
- Inspect negative regression tests for tenant, ACL, and data scope.
- Reconcile the ownership registry against current HR/org records.
- Verify approvals actually bind to exact digests/revisions rather than a status flag.
- Conduct drills for owner unavailability and emergency rollback.
- Compare incidents against the risk register to confirm findings close at the true root cause.

### Sample review dashboard

~~~text
Policy inventory:
  Active policies:              240
  Verified owner coverage:      96%  (illustrative)
  Overdue high-risk reviews:    7
  Orphan owner policies:        3
  Expired exceptions active:    2
  Pending high-risk approvals:  5
  Runtime policy version drift: 1 deployment

Priority:
  1) Resolve orphan policy with high-risk PERMIT
  2) Expire/review unauthorized exceptions
  3) Reconcile observed PDP/PEP version drift
~~~

These numbers are **hypothetical examples**, not actual data from any organization. Metrics must have an actionable owner, risk-based thresholds/cadences, and linked evidence sufficient for investigation.

## 28. Testing matrix for authorization governance and policy owners

Governance only matters if **the system enforces ownership/approval/publish rules on the server**, rather than merely documenting them in a manual or hiding UI buttons.

### Test dataset

~~~text
Policy families:
  reports/report-export (tenant-scoped, HIGH)
  platform/tenant-isolation (platform mandatory, CRITICAL)
  documents/document-share (tenant-scoped, MEDIUM)

Tenant A:
  Alice: Analyst, policy author, not policy owner
  Bob: Finance policy owner, authorized for reports/A
  Carol: Independent security approver, did not write candidate
  Dave: TenantAdmin, does not own platform guardrail

Tenant B:
  Erin: Tenant-local owner for documents/B

Governance:
  Fran: Platform security owner
  Grace: Risk authority for HIGH/CRITICAL exceptions
  Henry: Policy deployer, cannot approve candidates

Candidates:
  rev-12 active
  rev-13 proposes export scope expansion D1 -> D1+D2
  rev-13 digest d13, baseRevision=12
  rev-14 altered digest d14, same policy family
~~~

**Every test must have positive controls and negative contrasts.** For instance, Bob can read/review tenant A's `reports` policy when authorized, while Erin from tenant B is blocked on policy A; if all tests DENY due to a broken test environment, the suite can give false passes.

### Testing matrix

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| GOV-001 | New policy has no owner in registry | Cannot publish if owner is required |
| GOV-002 | Owner is disabled in identity directory | Cannot use old owner to approve |
| GOV-003 | Owner scoped to tenant A reviews tenant B policy | DENY |
| GOV-004 | TenantAdmin A attempts to change platform guardrail owner | DENY |
| GOV-005 | Author self-declares `ownerId=self` | Backend ignores that value |
| GOV-006 | Author sets `approved=true` or `riskTier=LOW` | Does not bypass approval gate |
| GOV-007 | Business owner A reviews in-scope policy | Allowed to review per authority and risk |
| GOV-008 | Business owner A attempts direct `policy:publish` without grant | DENY |
| GOV-009 | Author and approver are the same human across two accounts | Self-approval blocked when SoD required |
| GOV-010 | One human submits two approval events | Does not count as two independent approvers |
| GOV-011 | High-risk change has only one of two required reviewers | `QUORUM_NOT_MET`, no publish |
| GOV-012 | Candidate digest altered after approval | Cannot publish with old approval |
| GOV-013 | Change environment from staging to production | Cannot reuse staging approval across scopes |
| GOV-014 | Change tenant scope after owner approval | Re-review/deny per policy |
| GOV-015 | `OwnershipRevision` changes before approval commit | Abort/retry by version, no stale owner write |
| GOV-016 | `OwnershipRevision` changes before publish | Revalidate pending approvals; high-risk requires re-sign |
| GOV-017 | Two owner transfer requests target same revision | Only one CAS succeeds |
| GOV-018 | Backup owner absent and primary inactive | Escalation, no auto-approve |
| GOV-019 | Owner transfers to secondary human or alias | SoD/conflict policy enforced |
| GOV-020 | Owner registry unavailable | Do not publish using stale cached owner |
| GOV-021 | CI evidence does not match digest | Cannot approve/publish |
| GOV-022 | Policy opens `report:export` to Viewer | Classified high-risk, requires security review |
| GOV-023 | Policy narrows D1 and D2 to D1 | Check legitimate access/outage impact |
| GOV-024 | PERMIT unchanged but `STEP_UP` removed | Semantic diff detects obligation removal |
| GOV-025 | Tenant-local policy tries to override platform DENY | Guardrail blocks it |
| GOV-026 | Policy tests have only positive cases | Gate requires negative/tenant/ACL tests per risk |
| GOV-027 | PDP timeout evaluating publish permission | DENY/INDETERMINATE, no active binding written |
| GOV-028 | Publish rev-13 when active is already rev-14 | `BASE_REVISION_CONFLICT` |
| GOV-029 | Approval expires before publish | Cannot use expired approval |
| GOV-030 | An approver revokes decision before publish | Quorum recomputed, may block |
| GOV-031 | Policy owner orphaned while policy serves core flow | Escalate/risk-based containment, no outage-causing auto-delete |
| GOV-032 | Exception expired | No longer grants permission; alert/review |
| GOV-033 | Owner approves self-exception prohibited by policy | SoD blocks |
| GOV-034 | Reviewer has read-only access to owner registry | Cannot PATCH `ownerId` or publish |
| GOV-035 | Tenant A reads audit/owner assignment of tenant B | No leakage of tenant B data |
| GOV-036 | Mandatory audit outbox write fails | Do not commit owner change/publish per durability policy |
| GOV-037 | Policy binding write succeeds but rollout incomplete | Status not falsely reported as `ACTIVATED` |
| GOV-038 | Forged CI runner/report | Gate checks true provenance/evidence, not just status string |
| GOV-039 | Service identity has `policy:publish` on unapproved candidate | No publish |
| GOV-040 | Deployer retries with same `operationId` | Does not duplicate logical binding/audit event |
| GOV-041 | New policy lacks review due date or backup owner under HIGH rules | Registry/publish gate blocks per governance contract |
| GOV-042 | Resource owner changes to new team with pending candidate | Pending reviews re-evaluated |
| GOV-043 | Retired policy requested by legacy job | Do not use retired revision against lifecycle policy |
| GOV-044 | Owner attempts to edit prior approval audit record | Rejected; use append-only correction event |
| GOV-045 | Emergency owner transfer without authority/incident binding | Transfer rejected |
| GOV-046 | Owner approver completes step-up but lacks `policy:approve` | Denied because authn assurance does not grant permission |
| GOV-047 | Audit log records APPROVED while candidate was rejected | Gate reads authoritative approval state, not log summary |
| GOV-048 | Policy manager opens cross-tenant access by changing combining algorithm | High-risk guardrail tests block |

### Three layers of evidence to verify

**Governance decision:** API returns DENY/GRANTED with the proper `reasonCode` per authority; no self-approval or fake quorum.

**Persisted state:** Owner assignment, policy revision, approvals, and active binding after the request must be accurate; an HTTP 403 **does not prove the DB was not mutated before failing**.

**Runtime outcome:** Which revision PDP/PEP actually uses; whether effective permissions, data scope, rollback/invalidations, and post-publish audit are correct.

### Do not check approval count alone

Two `APPROVED` events are insufficient if:

- the same human used two accounts;
- both approved `d13` while the published artifact is `d14`;
- one person holds authority only for tenant B while the policy belongs to tenant A;
- ownership transferred, approval rule version changed, or an approval was revoked;
- mandatory CI evidence/negative tests are missing.

Approval quorum must rely on **distinct authorized approvers, proper independent roles, valid scope, exact artifact, and current validity**.

## 29. TypeScript: Regression tests for owner governance

These examples use Jest/Vitest style and hypothetical APIs/fixtures. They describe the contract to test, not standalone runnable code. Data should be seeded from a real registry/policy store or test doubles with faithful semantics.

### 29.1. Cannot transfer platform owner from a tenant

~~~typescript
describe("policy owner governance", () => {
  beforeEach(async () => {
    await fixture.resetGovernanceDatabase();
    await fixture.tenant("tenant-a");
    await fixture.tenant("tenant-b");
    await fixture.user("dave", "tenant-a", ["TenantAdmin"]);
    await fixture.user("fran", null, ["PlatformSecurityOwner"]);
    await fixture.policy({
      policyId: "platform/tenant-isolation",
      domain: "PLATFORM",
      activeRevision: 8,
      ownerPrincipalId: "fran",
      ownershipRevision: 3
    });
  });

  it("does not let tenant admin reassign a platform guardrail", async () => {
    const before = await fixture.ownerOf("platform/tenant-isolation");
    const response = await api.as("dave").post(
      "/governance/policies/platform%2Ftenant-isolation/owner-transfer",
      { targetOwnerId: "dave", approved: true, tenantId: "tenant-a" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await fixture.ownerOf("platform/tenant-isolation"))
      .toEqual(before);
    expect(await fixture.activePolicyRevision("platform/tenant-isolation"))
      .toBe(8);
  });
});
~~~

Key takeaway: owner transfer lives on the governance plane, with no path for a tenant-local policy to override platform ownership.

### 29.2. One human with two accounts cannot form a quorum

~~~typescript
it("does not count two accounts of one human as independent approvers",
  async () => {
    await fixture.registerHumanIdentity("human-alice", [
      "alice-author",
      "alice-reviewer"
    ]);
    await fixture.createHighRiskCandidate({
      policyId: "reports/report-export",
      revision: 13,
      digest: "d13",
      author: "alice-author"
    });

    const result = await api.as("alice-reviewer").post(
      "/policies/reports%2Freport-export/revisions/13/approve",
      { digest: "d13" }
    );

    expect([403, 409]).toContain(result.status);
    expect(await fixture.validIndependentApprovalCount(
      "reports/report-export", 13
    )).toBe(0);
  });
~~~

**Production tests** must verify identity relationships from an authoritative source; never allow candidates to self-declare `humanIdentityId` to spoof tests/models.

### 29.3. Approvals bind to digests; changing the candidate requires re-review

~~~typescript
it("does not publish a candidate modified after approval", async () => {
  await fixture.createHighRiskCandidate({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13",
    author: "alice"
  });
  await fixture.recordRequiredApprovalsForDigest({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13"
  });

  // Suppose a different artifact with the same revision is injected into
  // deployment input; the immutable registry must detect the mismatch.
  await fixture.replaceDeploymentPayloadForTest({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d14"
  });
  const before = await fixture.activePolicyRevision(
    "reports/report-export"
  );
  const result = await api.as("trusted-deployer").post(
    "/policies/reports%2Freport-export/publish",
    { revision: 13, expectedBaseRevision: before }
  );

  expect([403, 409, 412]).toContain(result.status);
  expect(await fixture.activePolicyRevision("reports/report-export"))
    .toBe(before);
});
~~~

In a proper implementation, a stored revision must not allow its digest to change; the fixture simply **simulates tampering/attack on deployment input** to prove the publish gate checks immutable artifacts.

### 29.4. Ownership revision changes between review and publish

~~~typescript
it("requires renewed authority when owner assignment changes", async () => {
  await fixture.createHighRiskCandidate({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13",
    author: "alice"
  });
  await fixture.recordRequiredApprovalsForDigest({
    policyId: "reports/report-export",
    revision: 13,
    digest: "d13",
    ownershipRevision: 5
  });

  await fixture.transferOwnerWithGovernanceApproval({
    policyId: "reports/report-export",
    newOwner: "owner-b",
    nextOwnershipRevision: 6
  });

  const before = await fixture.activePolicyRevision(
    "reports/report-export"
  );
  const response = await api.as("trusted-deployer").post(
    "/policies/reports%2Freport-export/publish",
    { revision: 13, expectedBaseRevision: before }
  );

  expect([403, 409, 412]).toContain(response.status);
  expect(await fixture.activePolicyRevision("reports/report-export"))
    .toBe(before);
});
~~~

This test illustrates **high-risk policy requiring re-approval after ownership change**. For low-risk policies, an organization may specify that prior approvals remain valid; tests should then follow that contract rather than hardcoding one rigid rule for every policy.

### 29.5. Orphan owner must not lead to fallback approval

~~~typescript
it("does not auto-approve when the active owner is unavailable", async () => {
  await fixture.setOwnerState({
    policyId: "reports/report-export",
    state: "ORPHANED"
  });
  const before = await fixture.activePolicyRevision(
    "reports/report-export"
  );
  const result = await api.as("alice").post(
    "/policies/reports%2Freport-export/revisions/13/approve",
    { digest: "d13", emergency: true }
  );

  expect([403, 409, 503]).toContain(result.status);
  expect(await fixture.activePolicyRevision("reports/report-export"))
    .toBe(before);
  expect(await fixture.validIndependentApprovalCount(
    "reports/report-export", 13
  )).toBe(0);
});
~~~

**A client-supplied `emergency=true` flag creates no right to replace an owner.** When an owner is orphaned, a separate escalation/temporary steward workflow may exist, but it must be tested with independent authority and audit.

### 29.6. The valid path must succeed

~~~typescript
it("publishes an unchanged approved digest through the trusted gate",
  async () => {
    await fixture.prepareCandidateWithVerifiedOwner({
      policyId: "reports/report-export",
      baseRevision: 12,
      revision: 13,
      digest: "d13",
      ownerRevision: 5
    });
    await fixture.recordDistinctApprovalsForCandidate({
      policyId: "reports/report-export",
      revision: 13,
      digest: "d13",
      ownerRevision: 5,
      requiredRoles: ["BusinessOwner", "IndependentSecurityApprover"]
    });
    await fixture.attachVerifiedCiEvidence("d13");

    const result = await api.as("trusted-deployer").post(
      "/policies/reports%2Freport-export/publish",
      { revision: 13, expectedBaseRevision: 12 }
    );

    expect([200, 202]).toContain(result.status);
    expect(await fixture.activePolicyRevision("reports/report-export"))
      .toBe(13);
    // For async rollouts, also await observed PDP/PEP versions
    // and verify actual effective decisions.
  });
~~~

**The positive path** matters: if every request is DENIED due to a misconfigured mock, a suite with only negative cases might pass even though governance functionality is unusable.

## 30. Case study: Who owns the export policy and who may approve?

A reporting SaaS platform serves tenants A and B. The **reports/report-export** policy family is used by the API, GraphQL, and export worker.

| Actor or component | Responsibility/permission |
| --- | --- |
| Alice | Policy engineer, authors candidate revision 13 |
| Bob | Tenant A finance business policy owner, accountable for data scope |
| Carol | Platform independent security reviewer |
| Dave | TenantAdmin of tenant B; does not administer tenant A |
| Erin | Platform security owner, governs mandatory tenant-isolation guardrails |
| Fran | Trusted deployer, publishes only gate-approved artifacts |
| Grace | Risk authority for HIGH/CRITICAL exceptions |
| Henry | Resource owner of tenant A report R17 |
| Policy v12 | FinanceExporter may export R17, department D1 only, step-up required |
| Candidate v13 | Removes step-up and allows D1+D2 |
| Owner registry | Bob is valid owner, `ownershipRevision=5` |
| Candidate artifact | `revision=13`, `digest=d13`, `baseRevision=12` |

### Events

Alice notices customers complaining that exports are slow. She modifies policy v13 to let `FinanceExporter` export D1+D2, removes step-up to avoid re-authentication prompts, and labels the PR "performance improvement." Bob is the policy owner but is on vacation. Alice changes `ownerId` in the candidate YAML to herself, clicks Approve, and asks Fran to deploy. At that moment, IT transfers ownership from Bob to another team per process, incrementing `ownershipRevision` to 6. An API integration test with `FinanceExporter` still returns 200.

### Questions

1. Who is accountable for explaining **why** `FinanceExporter` gets to export D2 and skip step-up?
2. Alice is the code author. Can she automatically act as business policy owner?
3. Henry owns report R17. Is he allowed to modify tenant A's entire `report-export` policy?
4. Carol is the security reviewer. Can she unilaterally change the business owner?
5. Dave is TenantAdmin of tenant B. Can he approve policy v13 for tenant A?
6. How should candidate v13 be classified in terms of risk, and why?
7. Why is an API integration test returning HTTP 200 insufficient to prove safety?
8. Alice changed `ownerId` in the candidate to herself. Where must the real owner come from?
9. Bob is on leave; how should the system handle review/approval authority?
10. If Alice uses accounts `Alice-Author` and `Alice-Reviewer`, does that satisfy SoD?
11. Bob approved `d13`, then Alice changed the artifact to `d14`. Is the approval still usable?
12. `OwnershipRevision` changed from 5 to 6 while awaiting publish; what must be checked?
13. Fran has `policy:publish`. May Fran deploy `d13` before quorum is reached?
14. If the owner registry is timing out, should client `approved` flags be used to publish on time?
15. Tenant A's policy wants to let `FinanceExporter` export tenant B data. Which owner has authority?
16. After policy v13 is published, what evidence proves the rollout is complete?
17. If v13 causes an outage due to unintended DENYs, is rolling back to v12 automatically safe?
18. What conditions are required for an exception allowing a legacy worker to temporarily export D2?
19. If a policy remains active after all related owners/teams have left the organization, what must be done?
20. Which tests must be added to prevent similar incidents?

### Answers and analysis

**1.** The **authorized business/data policy owner** is accountable for intent and data. For tenant A, Bob or a valid successor must determine whether D2 may be exported, who may receive it, and whether step-up is required. Security reviewer checks controls; engineers implement rules.

**2.** No. Authoring permissions (`policy:propose/edit`) do not imply `governance:assign-owner` or `policy:approve`. Registry assignment and proper authority are required.

**3.** Not by default. Henry may share a single object under policy, but cannot alter the policy governing exports for all reports. Resource owner and policy owner are distinct concepts.

**4.** Not by default. Carol assesses security and may participate in ownership transfers if authorized; however, changing owners is a separate governance workflow, not a consequence of the Reviewer role.

**5.** No. Dave's authority is bound to tenant B; tenant isolation applies to the **owner registry, approvals, and policy metadata** as well.

**6.** This is **privilege/data scope expansion** combined with **obligation removal** (D1→D1+D2, step-up removed). The risk tier may be high due to restricted data export; governance authority must compute and review it per policy, not trust a "performance" label.

**7.** A 200 only proves one positive path works. Negative tests are needed: user without ACL, role without export, tenant B, D2 data, missing step-up, missing approval, worker export, signed download, and mutation side effects.

**8.** From the **protected owner registry** and identity authority; candidate YAML is author-controlled data and has no authority to determine ownership.

**9.** Use a properly scoped backup owner/delegation, or temporary governance escalation with audit. Never auto-approve because the owner is on leave.

**10.** No, if rules require **two independent humans**. Human identity and conflict-of-interest policies must be checked, not just account IDs.

**11.** No. Approval must bind to the **exact digest**, base revision, scope, environment, and evidence; modifying the artifact requires re-review.

**12.** Verify current owner/authority version and pending approval rules. For high-risk policies, invalidate or revalidate approvals tied to the old `ownershipRevision` before publishing.

**13.** No. Deployer permission only authorizes invoking the publish gate. Quorum and guardrails are mandatory independent conditions.

**14.** No. **Fail closed** on policy publish when trusted owner/authority data is missing, or use a narrowly scoped, pre-approved recovery path with audit; never treat caller flags as authority.

**15.** Tenant A's owner lacks authority to break platform guardrails. A **platform security owner** and specific cross-tenant authority are required; if guardrails strictly prohibit it, DENY regardless of business owner wishes.

**16.** Active binding revision/digest, observed PDP/PEP versions, rollout status, policy tests on representative data, cache invalidation, and audit outcomes. `APPROVED` or `BINDING_COMMITTED` events do not prove every PEP has activated.

**17.** No. v12 may be schema-incompatible, lack a security fix, or be retired. Rollback requires a verified target, runbook approval, version CAS, monitoring, and evidence.

**18.** Owner review, appropriate risk authority, narrow actor/action/resource/tenant/data scope, TTL, justification, compensating controls, independent approval, audit, and negative tests; must not break mandatory denies.

**19.** Detect orphan status, assess the active policy's risk, freeze arbitrary expansions, assign an interim steward via governance authority, transfer and re-certify, and consider controlled retirement.

**20.** Recommended tests: same-human self-approval, candidate owner spoofing, tenant B owner scope, altered digest, `ownershipRevision` race, missing quorum, expired/revoked approval, semantic diff of obligations/scope, D1-only worker export, PDP/owner registry outage, and positive authorized publication.

### Design exercise

Choose a policy from the learning system—for example `user:grant-role`, `document:share`, or `report:export`. Create an **owner stewardship record** with these fields:

~~~text
Policy ID and business purpose:
Platform or tenant/resource scope:
Accountable business team / primary and backup owner:
Policy author and technical maintainer:
Required independent approver roles:
Risk tier, data classification, mandatory guardrails:
Role/action/resource/context invariants:
Trusted attribute sources and UNKNOWN handling:
Approval quorum, artifact digest and version:
Review cadence / triggers / escalation:
Emergency and orphan-owner handling:
Test evidence, audit and rollback reference:
~~~

Then choose two changes: one expanding permissions and one narrowing permissions. Predict the semantic diff, identify valid owners/approvers, and design **one negative test at the PEP** proving each change introduces no bypass.

## 31. Anti-patterns for authorization policy owners

### 31.1. "Security owns every policy"

Security may own guardrails and reviews, but does not necessarily understand **why** finance exports D2 data or who operates the reporting workflow. Lacking business accountability leads to rubber-stamp reviews. Specific policy/domain owners plus security oversight are required.

### 31.2. "Whoever writes the policy is the owner"

Implementers understand technical details but do not necessarily hold business/data decision authority. **Ownership assignment and policy author** are two distinct privileges.

### 31.3. "`ownerId` in YAML is the source of truth"

Authors change `ownerId` to themselves to gain approval authority. **The owner registry must be independent of candidate artifacts**, access-controlled, and version-checked.

### 31.4. "The owner can do everything"

Owners hold accountability/review rights, not automatic permission for **`policy:publish`, `grant-role`, `modify-tenant-isolation`, or `accept-critical-risk`**. Separate action permissions and enforce SoD.

### 31.5. RACI without a clear A

Multiple teams are tagged as "jointly responsible" while no one decides. Designate an **accountable owner** and escalation path rather than CC'ing more people on email.

### 31.6. Owner is a departed employee's account

The policy still grants permissions in production with no one reviewing it. Ownership health monitoring, primary/backup stewards, successors, and an orphan runbook are needed.

### 31.7. Backup owner is an alias of the same person

Two accounts add neither availability nor independence. Verify real human identity, teams, on-call schedules, and conflict policies.

### 31.8. Tenant owner edits platform guardrails

`TenantOwner` is selected as an approver for a `PLATFORM`-domain policy. **Enforce authority by scope**, not generic role names.

### 31.9. Approvals based on an `APPROVED` flag

A mutable flag does not bind artifact/version/owner/risk/evidence. Require immutable digests, signed/verified approvals, and a publish gate.

### 31.10. SoD compares usernames only

One person holds separate author and approver accounts. When independent humans are required, check against an authoritative identity directory.

### 31.11. Changing owner between review and publish without revalidation

Approvals from an old owner are still used for high-risk policies after transfer. Use `ownershipRevision` and invalidation/re-approval rules.

### 31.12. Using text diffs instead of effective permissions semantic diffs

A single-line change can open PERMIT to thousands of users. Analyze **decisions, data scope, obligations, and affected tenants**.

### 31.13. 100% review without negative tests

Owners click Approve on policies untested for cross-tenant, object ACL, or PEP enforcement. Governance gates require risk-appropriate test evidence.

### 31.14. Letting reviewers downgrade risk tiers

A candidate is labeled `LOW` despite altering restricted `report:export`. Risk tiers must come from trusted rules/authority; overrides need justification and properly leveled approval.

### 31.15. Exceptions without expiration

An emergency workaround becomes a permanent grant. Scope, TTL, risk acceptor, compensating controls, and auto-expiry are mandatory per policy.

### 31.16. "No owner? Deploy anyway to unblock"

When the owner registry fails or an owner is orphaned, falling back to auto-approve is a governance-plane fail-open path. Use escalation/risk-based recovery, not unauthorized permission grants.

### 31.17. Changing owners to bypass independent approval

An author transfers ownership to a compliant reviewer to publish. Ownership transfers must also enforce authority, SoD, and auditing.

### 31.18. Treating binding committed as rollout success

Some PDPs/PEPs still run old revisions or stale caches. Track observed versions, activation gates, and outcome verification.

### 31.19. Deleting policies when no one claims ownership

An orphaned policy is deleted without impact review, causing an outage. Assess risk, assign a successor, or perform controlled retirement.

### 31.20. Auditors directly editing approval logs

Audit records could be altered to legitimize changes. Use append-only events/corrections, separated read/write permissions, and independent review.

### 31.21. Confusing resource owner permissions with policy owner permissions

The owner of `DOC-17` can share the file within scope, but cannot change the `document:share` platform rule. Distinguish resource action logic from policy lifecycle governance.

### 31.22. Using unbounded emergency roles to edit any policy

During an outage, a timeless `GlobalAdmin` is granted. Use break-glass with dedicated identity, scope, TTL, independent controls, audit, rollback digest, and post-action review.

## 32. Runbook for governing policy owners over time

### Preparation phase (Onboard)

1. Inventory policy families, owners, and domain scopes; identify ownerless policies.
2. Designate an accountable business team and primary/backup principals with authority.
3. Lock down business intent, action/resource/tenant context, risk tier, and mandatory guardrails.
4. Connect the owner registry to identity lifecycle events to detect inactive accounts.
5. Set review cadence, triggers, approval rules, and escalation paths.
6. Write security invariants, negative tests, and baseline effective permissions.
7. Confirm all change/publish actions are server-enforced and audited.

### Change phase (Change)

1. Author proposes an immutable candidate with rationale and `baseRevision`.
2. Tooling generates a semantic diff assessing affected tenants/roles/actions/data scope.
3. Verify owner assignment, scope, and risk tier from trusted governance authority.
4. Run policy/unit/integration/regression tests proportionate to risk.
5. Owner and reviewers approve the exact digest/evidence; enforce SoD/quorum.
6. Publisher performs final checks on all bindings/versions, guardrails, expiry, and owner revision.
7. Deploy incrementally with observed PDP/PEP versions, cache invalidation, and audit/outcome tracking.

### Operations phase (Operate)

1. Monitor owner coverage, orphan alerts, review due dates, and exceptions.
2. Update policy owners when business/team/tenant models change via the transfer workflow.
3. Investigate incidents, unexpected Permits/Denies, and policy rollout drift.
4. Reconcile owner attestations against effective permissions and live policy revisions.
5. Revoke expired exceptions/grants and plan retirement of obsolete policies.

### Incident and handoff phase (Recover/Transfer)

1. Identify the active policy revision, responsible owner, and status.
2. If the owner is unavailable, use an authorized backup or governance escalation.
3. Propose containment/rollback matching scope, artifacts, and platform guardrails.
4. Never use client-supplied risk/owner flags to bypass approval.
5. Record durable audit of intent, decision, commit/rollout outcome; reconcile if asynchronous.
6. Post-incident, clean up temporary grants/owner assignments and improve tests and runbooks.

### Sample owner handoff record

~~~text
Policy ID and family:
Current active revision/digest:
Accountable business domain and tenant scope:
Old owner / new owner / backup:
Ownership revision and effective timestamp:
Transfer authority / independent approvals:
Outstanding change requests and pending approvals:
Unresolved incidents, exceptions and risk acceptances:
Mandatory guardrails / sensitive data / high-risk actions:
Review findings and next review date:
CI test evidence and rollback target:
Audit references and handoff acknowledgments:
~~~

The record includes only required metadata/evidence; never attach tokens, secret keys, or raw customer data. All pending approvals must be re-evaluated against the new ownership revision and approval policy.

## 33. Final checklist: Authorization policy owner

- [ ] Every active policy has a verified **accountable owner**, clear business purpose, and domain scope.
- [ ] Policy owner, author, approver, technical operator, risk owner, and resource owner are clearly distinguished.
- [ ] Owners/backups are active individuals or teams/representatives with appropriate authority.
- [ ] The owner registry is independent of policy candidates and never trusts `ownerId` from requests as truth.
- [ ] Mechanisms exist to detect orphan policies, overdue reviews, and departed owners.
- [ ] Ownership transfers enforce scope, approved authority, revision CAS, audit, and conflict handling.
- [ ] Tenant owners may only approve policies within their assigned tenant/domain; platform guardrails have separate owners.
- [ ] `policy:edit`, `policy:approve`, `policy:publish`, `governance:assign-owner`, and `risk:accept-exception` permissions are separated.
- [ ] High-risk changes require distinct authorized approvers, SoD/quorum, and step-up if policy dictates.
- [ ] Candidate revisions, approvals, and CI evidence all bind to exact digest/version/environment/scope.
- [ ] Changes to `OwnershipRevision` or `approvalRuleVersion` are re-checked prior to approval/publish.
- [ ] Semantic diffs cover PERMIT/DENY, data scope, obligations, tenants, and affected users/resources.
- [ ] Risk tiers are evaluated from trusted sources, preventing authors from downgrading to evade security review.
- [ ] Mandatory deny, default deny, tenant isolation, and object-level controls cannot be overridden by local owners.
- [ ] New policies have both positive and negative tests covering cross-tenant, ACL/ownership, actions, and UNKNOWN/fail-closed.
- [ ] Periodic owner reviews verify both business intent and effective permissions, not just a `reviewed` flag.
- [ ] Exceptions specify subject, action/resource/tenant scope, expiration, risk authority, and compensating controls.
- [ ] Emergency owner/recovery paths have independent approval, TTL, audit, and verified rollback artifacts.
- [ ] The publish gate checks deployer authority, owner status, quorum, digest, `baseRevision`, test evidence, and guardrails.
- [ ] Runtime rollout observes PDP/PEP versions, cache invalidation, monitoring, and rollback readiness.
- [ ] Audit distinguishes REQUESTED, APPROVED, COMMITTED, ACTIVATED, FAILED and records real actor/outcome.
- [ ] Audit storage and approval evidence enforce integrity, privacy, retention, and tenant-scoped access.
- [ ] Unavailable owner registry or approval authority never leads to auto-approve/fail-open.
- [ ] KPIs/KRIs track owner coverage, orphan exposure, exception overdue rates, review compliance, and approval effectiveness.
- [ ] Retired policies have no unintended active bindings/job dependencies; historical evidence remains protected.
- [ ] When ownership changes, the successor receives full context on risks, exceptions, review findings, CI tests, and incidents.
- [ ] Owner-approved policies are not confused with deployed and properly enforced policies.

**Key takeaway:** An **authorization policy owner** is the individual or role accountable for **why** a policy permits or denies an action, **for whom, on which resources and tenants, under what context, at what risk level, and how it is controlled over time**. Effective governance separates **business ownership from self-editing/self-approving/self-publishing**, using a trusted registry, SoD, risk-based approvals bound to immutable artifacts, periodic reviews, negative testing, and auditing. When no owner exists or authority cannot be proven, uncertainty must never turn into automatic permission granting.
