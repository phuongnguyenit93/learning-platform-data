# Policy Language in PBAC and IAM Identity Lifecycle Management

## 1. What is a policy language?

A **policy language** is a way of expressing **authorization decision rules** in a structured form clear enough for human administrators, enforcement systems, and testing tools to interpret consistently. In **Policy-Based Access Control (PBAC)**, a policy describes **who may perform which action on which resource, under what conditions**, rather than scattering hundreds of ad-hoc permission checks across individual applications.

For example, instead of merely stating that anyone with the **FINANCE_APPROVER** role can approve invoices, a policy can simultaneously require:

- The identity is still **ACTIVE** and has a valid employment relationship.
- The user holds the **invoice.approve** business permission in the right tenant.
- The invoice is in the **SUBMITTED** state and was not created by the requester themselves.
- The amount does not exceed the approved **approval limit**.
- The session satisfies **MFA/step-up** for sensitive operations.
- The delegated authority has not expired and does not violate **Separation of Duties (SoD)**.

These are **policy semantics**, not a token type, an account, or a role. A policy language provides **syntax**, **data types**, **evaluation semantics**, **combining rules**, and sometimes **metadata/audit** capabilities to enforce controls consistently.

This lesson belongs to the **PBAC** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The overall goal of the module is managing identities across **Joiner–Mover–Leaver (JML)**, from verification, account creation, and entitlement granting to review and revocation upon role changes; connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**.

### Learning objectives

After this lesson, learners can:

1. Distinguish **policy language**, **policy engine**, **role**, **permission**, **OAuth scope**, and **authorization decision**.
2. Define requests as **subject–action–resource–context** with explicit data types.
3. Understand **Permit/Deny** effects, safe defaults, missing-data handling, and policy conflicts.
4. Read and write **illustrative policies**, including a **Rego** example.
5. Distinguish approaches such as **Rego/OPA**, **Cedar**, **XACML**, and internal DSLs without confusing their syntaxes.
6. Integrate **PEP, PDP, PIP, PAP**, token/session controls, and API permissions.
7. Manage the **policy lifecycle**: authoring, review, versioning, testing, rollout, rollback, and auditing.
8. Apply policies to **Joiner, Mover, Leaver** events, service accounts, and time-bounded permissions.

## 2. How does PBAC differ from RBAC, ABAC, and ReBAC?

An IAM system can use multiple authorization models simultaneously:

| Model | Focus | Example | Limitation |
|---|---|---|---|
| **RBAC** | Permissions by role | FINANCE_READER can read reports | Roles alone cannot describe every context |
| **ABAC** | Permissions by subject, resource, context attributes | Only read reports matching tenant and allowed classification | Requires trusted, up-to-date attributes |
| **ReBAC** | Permissions by relationship | Project owner/member/reviewer | Must govern relationship graphs and inheritance |
| **PBAC** | Decisions based on evaluable policies | Combine role, tenant, SoD, MFA, expiration | Must design language, engine, and enforcement properly |

**PBAC is not necessarily a model that excludes RBAC/ABAC/ReBAC.** In many designs, PBAC is the **policy-expression orchestration layer** that takes roles, attributes, and relationships as inputs. There is no single PBAC definition or single PBAC language applicable to every product.

For example: RBAC grants the **REPORT_READER** role, ABAC restricts **department=Finance**, and ReBAC requires membership in **project-alpha**; a PBAC policy combines these conditions to produce a **Permit/Deny** decision for the **report.read** action.

### Policy vs. UI configuration

Hiding an “Export” button in the frontend is presentation behavior. **Protected policies** must run on the server or a trusted enforcement point, because users can call HTTP APIs, GraphQL, message consumers, or background tasks directly.

## 3. Input model: subject, action, resource, and context

Fundamental representation:

\[
Decision = Evaluate(Policies,\ Subject,\ Action,\ Resource,\ Context)
\]

| Component | Question | Illustrative data |
|---|---|---|
| **Subject** | Which human or workload is requesting? | identityId, lifecycleState, roles, tenantId |
| **Action** | Which operation is desired? | invoice.approve, report.export |
| **Resource** | On which specific object? | invoiceId, ownerId, classification, state |
| **Context** | Under what conditions? | requestTime, authenticationAssurance, deviceTrust |
| **Policy** | Which rules apply? | Only same-tenant approver, no self-approval |
| **Decision** | Can it be executed? | Permit, Deny, or other internal values |

An illustrative authorization check request structure:

~~~json
{
  "subject": {
    "identityId": "person-2046",
    "tenantId": "org-vn",
    "lifecycleState": "ACTIVE",
    "roles": ["FINANCE_APPROVER"],
    "approvalLimitMinor": 100000000
  },
  "action": "invoice.approve",
  "resource": {
    "invoiceId": "INV-873",
    "tenantId": "org-vn",
    "createdBy": "person-7812",
    "state": "SUBMITTED",
    "amountMinor": 8500000
  },
  "context": {
    "strongAuthentication": true,
    "requestTime": "2026-11-23T09:00:00+07:00"
  }
}
~~~

This is an **illustrative internal schema**, not a mandatory PBAC standard structure. In particular, **roles, tenantId, lifecycleState, createdBy, and strongAuthentication must not be trusted just because the client sends them in JSON**. The PEP or backend must populate them from verified tokens/sessions, resource stores, and authoritative sources.

### Actions carry business semantics

**invoice.approve** is not synonymous with HTTP **POST**. One POST might represent **invoice.submit**, **invoice.reject**, **user.assignRole**, or **payment.execute**, each requiring different permissions and conditions.

## 4. What components does a policy language need?

A solid language typically includes these elements:

| Component | Role | Design questions |
|---|---|---|
| **Syntax** | How rules, expressions, and declarations are written | JSON, DSL, Rego, or XML? |
| **Data model** | Input data types and structures | String, boolean, list, timestamp, entity? |
| **Policy target** | Scope where a rule applies | App, action, resource type, tenant |
| **Condition** | Logical conditions | Role, owner, SoD, MFA, time bounds |
| **Effect** | Rule outcome | Permit/Deny or corresponding engine outcome |
| **Combining algorithm** | How multiple rules are combined | Deny-overrides, first-applicable, or other |
| **Default behavior** | What happens when no rule matches? | Deny by default at the enforcement point |
| **Obligation/advice** | Additional processing requirements or recommendations | Audit, step-up, tagging results |
| **Version/metadata** | Change traceability | Policy ID, owner, version, effective window |
| **Evaluation semantics** | Exact meaning of rules at runtime | Missing field, error, unknown, time, priority |

**Readable syntax is not enough if semantics are ambiguous.** For example, “Permit if no Deny rule matches” is completely different from “Permit only with valid Permit evidence and no conflicting Deny”. Every engine must transparently define how it handles **missing attributes, lookup failures, conflicts**, and **default access**.

## 5. Syntax and semantics: two distinct layers

Consider the business statement:

> An active employee in Finance may read reports belonging to their own tenant when the report does not exceed their allowed classification level.

A pseudocode representation:

~~~text
rule FinanceReportReader:
    effect: PERMIT
    when:
        subject.lifecycleState == ACTIVE
        and subject.department == Finance
        and action == report.read
        and resource.tenantId == subject.tenantId
        and resource.classificationLevel <= subject.clearanceLevel
~~~

This is an **illustrative DSL**, not configuration that runs directly in OPA, Cedar, or XACML.

Designers still need to answer:

- Is **ACTIVE** supplied by HRIS/IGA or by the frontend?
- Does **classificationLevel** have a formal numeric ordering, or is it just labels like PUBLIC/SECRET?
- If **clearanceLevel** is missing, does the rule return Deny, NotApplicable, or an error?
- If two other rules also match—one Permit and one Deny—what is the final decision?
- Who validates the **token, tenant, resource attributes, and expiration**?
- Does the decision stay valid if identity status or roles change after it is computed?
- Must the system apply **data masking, auditing, or step-up** before returning data?

**A policy language must have a semantic contract**, not merely a SQL-like conditional expression.

## 6. Policy evaluation outcomes

Not every engine uses the same result types. In **XACML**, values like **Permit, Deny, NotApplicable, Indeterminate** have standardized semantics. Another engine might return only a boolean or a custom result set.

| Conceptual outcome | Meaning | Safe handling at PEP |
|---|---|---|
| **Permit** | Permit conditions have been proven | Execute only after checking obligations and business state |
| **Deny** | A rule or condition forbids | Do not execute the action |
| **NotApplicable** | No policy/rule matches | Never convert into Permit automatically |
| **Indeterminate** | Cannot evaluate reliably due to error/missing data | Do not grant access; log error signals and handle per policy |
| **RequireStepUp** | Extended system outcome requiring stronger authentication | Do not execute immediately; allow only after completing the proper flow |

**RequireStepUp is not a core decision in every policy language.** It may be modeled as a custom response, an obligation, or an intermediate application state.

For sensitive actions, practical guidance is **fail closed / deny by default** when grounds to permit are insufficient. However, error display and operational recovery modes must be designed separately to avoid creating uncontrolled denial-of-service conditions.

## 7. Policy conflicts and decision combining

Suppose there are two policies:

- **Rule A – Permit:** the FINANCE_APPROVER role may approve invoices in the Finance unit.
- **Rule B – Deny:** nobody may self-approve an invoice they created themselves.

If Lan holds the approver role and is the invoice creator, both rules may match. You must know the **precedence rule** before concluding.

### Common combining approaches

| Combining method | Idea | When to be careful |
|---|---|---|
| **Deny-overrides** | If an applicable Deny exists, Deny takes precedence per engine semantics | Must distinguish true Deny from error/not-applicable |
| **Permit-overrides** | Permit can take precedence when rules apply per engine semantics | Unsuitable if mandatory Deny guardrails could be bypassed |
| **First-applicable** | Picks the first matching rule in order | Rule ordering becomes a security factor |
| **Only-one-applicable** | Requires at most one policy to apply | Must control overlaps and errors when multiple match |
| **Boolean allow rules + default false** | Permit if at least one allow rule is true, otherwise Deny | Must design explicit deny guardrails so another allow cannot bypass them |

Algorithm names appear in systems like XACML, but **handling of Indeterminate and NotApplicable depends on each algorithm's definition** and cannot be summarized as “Deny always wins” across all engines.

### Safe rules for SoD

SoD (Separation of Duties) should not be modeled as a secondary allow rule. It is typically a **mandatory constraint**: when someone is the invoice creator, self-approval must be blocked regardless of holding the right role.

~~~text
requiredGuards:
    identity.isActive
    resource.tenantId == identity.tenantId
    not resource.createdBy == identity.id
    resource.state == SUBMITTED

businessGrant:
    identity.hasRole(FINANCE_APPROVER)
    resource.amount <= identity.approvalLimit

decision:
    PERMIT only if all requiredGuards and businessGrant
~~~

This example is illustrative logic; actual policy conditions must bind to verified transaction data and timestamps.

## 8. Policy language families: Rego, Cedar, XACML, and custom DSLs

There is no single mandatory PBAC language for every system.

| Language/approach | Model style | Strengths | Considerations |
|---|---|---|---|
| **Rego – Open Policy Agent (OPA)** | Declarative language over structured data | Flexible rules, policy-as-code, testing, broad integration | Must define entrypoints, input schema, defaults, and deny logic |
| **Cedar** | Policy language centered on principal, action, resource, and context | Well-suited for entity-based authorization, schema-validated policies | Cedar evaluation semantics, not Rego; requires managing entities/relationships |
| **XACML** | Standardized policy model/language with rules, policy sets, combining algorithms | Expressive structured policies, outcomes, and obligations | XML/implementation complexity, engine support |
| **Internal DSL** | Organization-designed syntax | Close to domain terminology | Easily lacks clear rules on errors, types, conflicts, versions, and test tooling |
| **Cloud/SaaS permission config** | Product-specific policy language | Deep integration with platform resources | Different syntax and semantics; hard to assume equivalence |

**Snippets from one language cannot be pasted straight into another.** When migrating policy engines, test **decision equivalence** across allow, deny, and missing-data cases.

## 9. Rego example in Open Policy Agent (OPA)

An illustrative Rego policy for **invoice.approve**. This example uses **Rego v1** compatible syntax and assumes the input has been enriched by the PEP with trusted data.

~~~rego
package iam.invoice

import rego.v1

default allow := false

allow if {
    input.subject.lifecycle_state == "ACTIVE"
    input.action == "invoice.approve"
    input.subject.tenant_id == input.resource.tenant_id
    "FINANCE_APPROVER" in input.subject.roles
    input.resource.state == "SUBMITTED"
    input.subject.id != input.resource.created_by
    input.resource.amount_minor <= input.subject.approval_limit_minor
    input.context.strong_authentication == true
}
~~~

### Explanation

- **package iam.invoice:** the policy namespace.
- **default allow := false:** returns false if no valid allow rule matches.
- **input.subject.lifecycle_state:** active identity condition.
- **input.action:** applies only to one specific action, not other POSTs.
- **tenant_id:** checks that the resource shares the same tenant.
- **FINANCE_APPROVER in roles:** RBAC acts as one input factor.
- **created_by differs from subject.id:** SoD constraint preventing self-approval.
- **amount_minor:** currency modeled in minor units to avoid floating-point drift on limits.
- **strong_authentication:** session signal verified by the IdP/PEP, not a client-asserted flag.

### Additions needed for real deployment

This example is **not yet a complete authorization system**:

1. **Input schema** and data sources must be verified, especially `lifecycleState` and `roles`.
2. **Concurrent permission changes** require caching and consistency strategies.
3. If multiple rules are allowed, a clear **hard deny** and policy-combination strategy is required.
4. The PEP must validate tokens/sessions and enforce decisions on the exact action/resource.
5. A permit result does not change invoice state by itself; the service must check **business state** within an appropriate transaction.
6. Policy version, reason codes, and correlation IDs must be recorded through protected logging.

### A test input

~~~json
{
  "subject": {
    "id": "person-2046",
    "tenant_id": "org-vn",
    "lifecycle_state": "ACTIVE",
    "roles": ["FINANCE_APPROVER"],
    "approval_limit_minor": 100000000
  },
  "action": "invoice.approve",
  "resource": {
    "tenant_id": "org-vn",
    "created_by": "person-7812",
    "state": "SUBMITTED",
    "amount_minor": 8500000
  },
  "context": {
    "strong_authentication": true
  }
}
~~~

With this input, the illustrative Rego policy returns **allow=true**. Changing **created_by** to **person-2046** yields **false**. This is logical evaluation on hypothetical data; it does not mean the invoice approval has been executed.

## 10. Cedar: principal, action, resource, and entity relationships

Another approach is **Cedar**, designed for decisions based on **principal – action – resource – context**, supporting schema validation and entity relationships.

### Key concepts

- **Principal:** the subject requesting the action.
- **Action:** the governed operation.
- **Resource:** the resource to protect.
- **Context:** request context data.
- **Permit / Forbid:** the two policy effect types.
- **Entity relationship:** membership or relational data needed for evaluation.

In Cedar's decision model, **an applicable forbid policy blocks access even when a permit matches**; without a valid permit, access is denied by default. This must be implemented with **proper entity data and schema**, not merely referencing field names without validating data.

### Semantic example

A permit policy may express: “principals in the **DocumentEditors** group may edit documents belonging to authorized projects”. Another forbid policy blocks **document.edit** if the document has **legalHold=true**. Access is permitted only when a permit condition holds and no forbid applies.

**Do not assume a Rego expression converts into Cedar simply by swapping keywords.** Entity definitions, actions, attributes, missing-value handling, and validation tooling all differ.

## 11. XACML: rules, policy sets, and combining algorithms

**XACML (eXtensible Access Control Markup Language)** describes policy structures using components such as:

- **Rule:** condition and Permit/Deny effect.
- **Policy:** set of rules with a combining algorithm.
- **PolicySet:** collection of policies or nested policy sets.
- **Target:** matching conditions placing a policy/rule in evaluation scope.
- **Condition:** additional logical expression.
- **Combining Algorithm:** how multiple outcomes are aggregated.
- **Obligations/Advice:** data attached to a decision for the PEP to handle per semantics.

A notable feature is that XACML defines result states such as **Permit, Deny, NotApplicable, Indeterminate**. Remember that **Indeterminate** can carry detailed error/context semantics per algorithm, so mechanically flattening policies into boolean true/false can lose security semantics.

### When is XACML knowledge useful?

- The organization operates an entitlement/policy engine supporting XACML.
- Access conditions require multiple policies, outcomes, and obligations.
- Integrating PEP/PDP requires understanding **policy combining** and **unknown/error states**.

Not every IAM system needs to deploy XACML. Choose a language based on requirements, assurance level, toolchain quality, and operational capability.

## 12. Attributes and data types must be trustworthy

**Even a sound policy yields wrong decisions if inputs are inaccurate.** A useful policy language must therefore be paired with **schemas for subject, resource, action, and context**.

### Attribute sources

| Attribute | Authoritative source | Pitfalls to guard against |
|---|---|---|
| **identityId/personId** | Verified HRIS/IAM/IdP mapping | Wrong linking from recycled emails |
| **lifecycleState** | HRIS + IAM/IGA per active relationship | Leaver effective yet cache still ACTIVE |
| **roles/group** | IGA/IdP and target via provisioning | Stale unremoved rights, nested groups |
| **tenantId** | Session/trust config and resource DB | Client self-sending a different tenantId |
| **resource.ownerId** | Trusted application DB | Self-asserted client owner |
| **classification** | Controlled data catalog or owner | Classification altered by user |
| **time/expiry** | Server clock and policy | Untrusted client clock |
| **MFA assurance** | Verified IdP/AS, bound session | Untrusted claim or stale session |
| **deviceTrust** | MDM/EDR/device posture assessment | Self-asserted User-Agent |
| **delegation** | Approved, time-bounded delegation registry | Forged or expired delegation |

### Types and comparison operators

- **Boolean:** explicitly defined ACTIVE or true/false; never treat the string "false" as boolean false.
- **Time:** use timezone-aware timestamps and unified standards; check **effectiveFrom/effectiveUntil** boundaries.
- **Money:** use minor units or exact decimals, never arbitrary floats for approval limits.
- **Classification:** map to a **formal hierarchy**; never compare strings like "SECRET" and "PUBLIC" alphabetically.
- **List/set:** distinguish contains-one, contains-all, and set comparisons.
- **Identifier:** use stable IDs scoped by namespace/tenant; never use display names as security keys.

**Missing attributes must have defined behavior.** For sensitive actions, lacking evidence of role, owner, tenant, or MFA is normally grounds to **not Permit** and report the corresponding reason.

## 13. Obligations, advice, and post-Permit execution conditions

Some policy designs can return **obligations** or **advice** alongside decisions.

For instance, a policy permits report export **only on condition that**:

- A watermark with the exporter's ID is applied.
- A high-severity audit event is recorded.
- Row counts are capped or sensitive fields are masked.
- Step-up authentication is completed before releasing data.
- A download expiration limit is applied.

An **illustrative internal** policy response:

~~~json
{
  "decision": "PERMIT",
  "policyId": "finance-export-v4",
  "obligations": [
    {"type": "AUDIT_HIGH"},
    {"type": "MASK_FIELDS", "fields": ["taxId", "bankAccount"]},
    {"type": "WATERMARK_EXPORT"}
  ],
  "reasonCodes": ["ROLE_OK", "TENANT_OK", "MFA_OK"]
}
~~~

This is **not a universal standard response of PBAC/OPA/Cedar**; how obligations are represented depends on the engine and integration contract.

**The PEP must not execute the full action while ignoring mandatory obligations.** If it cannot mask fields or verify step-up as required, it must deny/defer the action rather than treating a bare PERMIT as sufficient.

Note: **advice** is typically advisory rather than mandatory like an **obligation**; never conflate them in implementation.

## 14. Policy engine architecture: PEP, PDP, PIP, and PAP

Common components used in PBAC:

- **Policy Enforcement Point (PEP):** intercepts requests, builds decision requests, and enforces outcomes.
- **Policy Decision Point (PDP):** evaluates policies against input data.
- **Policy Information Point (PIP):** supplies authoritative attributes/relationships.
- **Policy Administration Point (PAP):** governs policies, reviews, approvals, and releases.

~~~mermaid
flowchart LR
    C[Client / API caller] --> PEP[PEP: API, service, gateway]
    PEP --> PDP[PDP: policy evaluation]
    PDP --> PIP[PIP: identity, resource, context]
    PIP --> HR[HRIS / IAM / IdP]
    PIP --> DB[Application resource store]
    PAP[PAP: policy review + release] --> PDP
    PDP -->|Decision + metadata| PEP
    PEP --> ACT[Business action if permitted]
    PEP --> AUDIT[Audit / correlation]
~~~

### Trust requirements

1. **PEPs must cover every entrypoint**: REST, GraphQL, gRPC, background consumers, and admin APIs.
2. **PDPs must not trust client inputs** without verification.
3. **PIPs must return grounded attributes** and handle stale/unavailable data.
4. **PAPs must control who can edit policies**; modifying policies is a privileged action.
5. **PEP↔PDP and PIP channels** need authentication, protection, and least privilege when distributed.
6. **Applications must still check business state** within transaction boundaries to avoid race conditions and TOCTOU.
7. **Audit logs record decisions and execution separately**, without exposing tokens/passwords/secrets.

**A gateway checking scopes is insufficient if the backend can be called directly** or if policies require object-level permissions unknown to the gateway.

## 15. Policy-as-code: from prose to a tested release

**Policy-as-code** manages policies as versioned artifacts with review, testing, and deployment workflows. Policy languages enable this, though policy-as-code itself still requires governance.

### Suggested metadata structure

~~~yaml
policyId: finance.invoice.approve
version: 6
ownerTeam: Finance-Security
resourceType: Invoice
action: invoice.approve
riskTier: HIGH
effectiveFrom: 2026-12-01T00:00:00Z
default: DENY
mandatoryChecks:
  - identity-active
  - tenant-match
  - assigned-approver-role
  - separation-of-duties
  - workflow-state
  - approval-limit
  - strong-authentication
reviewRequired: true
~~~

This is **illustrative organization-defined YAML metadata**, not directly executable policy in every engine or a standard schema of Cedar/XACML/OPA.

### Benefits

- **Traceability:** know which change produced which permission.
- **Peer review:** business owners, IAM, and security review together.
- **Automated tests:** run Permit/Deny and regression cases.
- **Controlled rollout:** roll out by application/tenant or shadow mode.
- **Reproducibility:** replay decisions against the policy version and data at the time.
- **Emergency rollback:** revert to a prior policy via authorized workflow without re-granting permissions ended by JML.

**Permission to change policies must be restricted and audited** as a special administrative privilege. A tiny change to an expression or priority can open access across the entire organization.

## 16. Testing policy language: don't test only the Permit branch

For critical policies, test **negative cases**, missing data, policy ordering, and permissions changing over time.

| Test case | Conditions | Expected outcome |
|---|---|---|
| Valid approver | Correct role, same tenant, SUBMITTED, no self-approval, strong MFA | Permit |
| Missing role | Lacks FINANCE_APPROVER | Deny |
| Cross-tenant | Invoice in tenant B, user in tenant A | Deny |
| Self-approval | `createdBy` matches `identityId` | Deny |
| Leaver account | `lifecycleState=TERMINATED` | Deny |
| Old role post-Mover | Previously held role, now revoked | Deny |
| Insufficient MFA | Session only has weaker auth method than required | Deny or step-up before Permit |
| Invoice APPROVED | No longer SUBMITTED | Deny / rejected by business validation |
| Exceeds limit | `amount` greater than approval limit | Deny |
| Missing tenant | No trusted resource tenant | Do not Permit |
| PIP timeout | Unable to read current roles/relationships | Do not Permit by default |
| Policy conflict | One allow and one hard deny apply | Follow approved combining semantics, no guardrail bypass |
| User sends self-asserted role | Client payload contains SUPER_ADMIN absent in IdP/IGA | Does not affect decision |
| Wrong token audience | Access token not intended for this API | Request does not reach PDP as valid session |
| Expired JIT grant | `effectiveUntil` has passed | Deny |
| Unowned service account | Workload lost valid sponsor | Policy prevents broad self-grant |
| Bulk export | User allowed to read one record attempts tenant-wide export | Deny if lacking scope permission |
| New action without policy | Newly deployed `action=invoice.refund` | Deny by default |

### Testing levels

1. **Policy unit tests:** fixed inputs, clear expected decisions.
2. **Type/schema tests:** missing/mismatched attribute types, timestamps, IDs.
3. **Conflict tests:** overlapping allow/deny, role hierarchy, hard guardrails.
4. **Property-based tests:** invariants like “nobody self-approves”, “no cross-tenant access”.
5. **Mutation tests:** alter operators, drop conditions, verify whether tests catch over-granting.
6. **Integration tests:** PEP loads true subject/resource, policy invoked on every route.
7. **JML tests:** pre-effective Joiner, Mover stripping rights, Leaver blocking, Rejoiner not reviving old rights.
8. **Shadow tests:** evaluate new policy without affecting live requests, compare decisions, and investigate diffs.
9. **Audit tests:** policy version and reason codes logged without leaking sensitive data.

**A policy can pass every happy-path test and still harbor severe authorization bugs.** Deny cases and data-failure cases are the core of safety controls.

## 17. Releasing policies: versioning, canary, shadow, and rollback

Policy changes can affect many accounts simultaneously. The release pipeline should include these stages:

~~~mermaid
flowchart TD
    D[Draft policy] --> REV[Review: owner + IAM + Security]
    REV --> TEST[Unit / conflict / JML tests]
    TEST --> SHADOW[Shadow evaluation]
    SHADOW --> CANARY[Canary by tenant/app]
    CANARY --> ROLL[Monitored rollout]
    ROLL --> REC[Reconciliation + audit]
    REC --> ACTIVE[Policy active]
    TEST -->|Fail| D
    SHADOW -->|Dangerous drift| D
    CANARY -->|Dangerous drift| RB[Controlled rollback]
    RB --> D
~~~

### Operational rules

- Keep **policy ID and version** immutable in audits.
- Assess impact on **effective permissions**, not just source-code diffs.
- If changing attribute structures, deploy compatible **PIP/schemas** before dependent policies.
- Maintain **Permit/Deny/Error metrics per action**, PDP latency, and sudden permit-growth alerts.
- Test rollback in controlled environments; never treat rollback as permission to ignore newer **Leaver** events.
- For sensitive changes, require independent approval and time-bounded/monitored **emergency policies**.
- Obsolete policies must be **retired** to prevent duplicate permitting rules from lingering.

**Policy versioning does not replace JML source versioning.** A re-deployed older rule must still evaluate against **the latest accepted identity state**, never reviving revoked roles or relationships.

## 18. Performance, caching, and stale data

A PDP can run **embedded in a service**, as a **sidecar**, or as a **centralized service**. Each choice impacts latency, consistency, and availability.

| Design | Advantages | Risks to manage |
|---|---|---|
| **Embedded policy engine** | Fast local decisions, minimal network overhead | Policy/data distribution and version drift |
| **Sidecar PDP** | Decouples policy logic from app code | Config loading, health, version consistency |
| **Central PDP** | Centralized management, clean architectural audit | Latency, network dependency, bottleneck |
| **Decision cache** | Reduces PDP/PIP load | Permit persisting after role/relationship ends |
| **Materialized attributes** | Cuts runtime HRIS/IGA queries | Update lag after Mover/Leaver |

### Cache keys must be complete

Never cache **Permit** by user ID alone if the decision depends on **action, resource, tenant, role version, device state, time, or classification**. Cache keys/TTLs missing components can wrongly reuse results across other resources.

### When Leaver takes effect

If a user is disabled at the IdP while a PEP relies on a cached **lifecycleState=ACTIVE**, a sensitive action may be permitted contrary to policy. Mitigations include:

- Invalidating caches on **lifecycle events/versions**.
- Shorter TTLs for high-risk actions.
- Near-real-time state lookups at enforcement points.
- Temporary blocks at the gateway/RS for emergencies.
- Reconciling with **controlled live requests or actual target state**.

**Merely logging “revocation event sent” does not prove every cache has stopped accepting old permissions.**

## 19. Policy language in the Joiner lifecycle

When someone joins, sources and conditions evolve across multiple milestones:

1. **HRIS/contract authority** creates `personId`, `relationshipId`, and `effectiveAt`.
2. **Identity proofing** verifies the subject to the required assurance level.
3. **Enrollment** binds an authenticator/password/passkey to the account.
4. **IAM/IGA** computes business roles, entitlements, and scopes per policy.
5. **SCIM/API** provisions accounts/groups to target systems.
6. **IdP/SSO** authenticates the user once effective conditions hold.
7. **PEP/PDP** checks policies before each action.
8. **Reconciliation** confirms actual accounts, roles, and permissions match desired state.

### Joiner policy example

~~~text
permit(action) only if
    identity.status == ACTIVE
    and relationship.effectiveFrom <= serverTime
    and (relationship.effectiveUntil is absent
         or serverTime < relationship.effectiveUntil)
    and identity.enrollmentCompleted
    and policyAllows(identity.role, action, resource, context)
~~~

**A user whose account was created before their start date does not automatically gain access to production data.** Policies can check timestamps and business conditions, though if HRIS or target SCIM state is out of sync, reconciliation is still required.

### Avoid granting roles from unverified info

Roles should not be decided from a user-editable **department** field in a profile. Data must come from approved HRIS/IGA sources, ensuring the relationship is active and separating identity-proofing sources from authorization sources.

## 20. Policy language in the Mover lifecycle

**Mover** can change department, manager, project, role, tenant, clearance, or MFA requirements. A policy language helps **recompute permissions for the current context** rather than just adding new groups.

Example: Lan transfers from Sales to Finance:

| Component | Before Mover | Desired after Mover |
|---|---|---|
| Department | Sales | Finance |
| Role | SALES_READER | FINANCE_ANALYST |
| Permission | customer.read | invoice.read |
| Export | customer.export if previously approved | Revoke if no longer part of duties |
| Approval | No invoice.approve | Only with approval and SoD |
| MFA | Standard level | May require step-up for sensitive tasks |

### Common mistake

SCIM adds the **FINANCE_ANALYST** group but forgets to remove **SALES_EXPORT**. If policy only checks current group membership without checking source state, `customer.export` may remain effective.

### Remediation approach

- Compute the **new desired state** and the before/after permission delta.
- Revoke **groups, direct grants, role hierarchies, and temporary permissions** no longer allowed.
- Update PIP/caches/tokens holding stale claims; enforce session step-up when policy requires.
- Verify **actual authorization decisions** for old and new actions.
- If residual permissions remain, open a finding with an owner, SLA deadline, and compensating controls.
- Prevent old Mover jobs from **re-granting permissions** after a newer Leaver event.

**A policy permitting Finance does not automatically revoke Sales permissions in legacy applications** if those apps do not use the PDP or still keep local entitlements. PBAC must coordinate with provisioning and reconciliation.

## 21. Policy language in Leaver and residual access

**Leaver** is the most critical test of policy: disabling the IdP account is insufficient if **sessions, tokens, API keys, local accounts, permission caches, or connectors** continue allowing requests.

### Layered defense chain

| Layer | Action | Limitation |
|---|---|---|
| **JML source** | Verify Leaver, effectiveAt, relationship | HR source may update late |
| **IdP/SSO** | Block new logins, handle sessions | SP sessions may persist independently |
| **PDP/PIP** | Lifecycle guard DENY when relationship ends | Requires fresh data and PEP actually calling PDP |
| **Policy cache** | Invalidate / bound TTL | Old Permit cache entries may stay technically valid |
| **SCIM/API** | Deactivate user/group/role at target | `active=false` does not revoke all tokens |
| **Access token** | Block via revocation/introspection/lifecycle | JWTs keep valid signature and `exp` unless RS checks further |
| **Local credentials** | Revoke API keys, SSH keys, standalone creds | Outside SSO |
| **Audit** | Log requests/decisions/execution and block outcomes | Logs incomplete if app is unintegrated |
| **Reconciliation** | Compare desired vs. observed and probe critical actions | Must disclose unobserved scope |

### Illustrative guardrail

~~~text
hardDeny if
    relationship.status == TERMINATED
    and request.action is not an explicitly authorized retentionOperation

permit only if
    identity.currentRelationships authorize request.action
    and session.isValid
    and resourcePolicyAllows
~~~

These are **illustrative semantics**, not standard policy syntax. One person may hold **multiple concurrent valid relationships**; a Leaver event on one contract must not necessarily delete access tied to another relationship. Policies must identify **relationshipId and entitlement basis**, rather than cutting or retaining blindly by email.

### Proving access is cut

Do not just measure disable events; verify APIs no longer allow **report.export, invoice.approve, user.assignRole**, or sensitive actions within the expired account's scope. If an access path remains, keep the workflow in **PARTIAL/OPEN** with an owner, deadline, and mitigations.

## 22. Policy language for service accounts, workloads, and devices

**Non-human identities** do not share an employee's HR lifecycle. A batch service account or CI/CD bot needs **its own authoritative source**:

- Workload/application registry and technical owner.
- Tenant, environment, service identity, and purpose.
- Scopes/actions granted as needed.
- Credentials managed via vault, certificates, managed identities, or workload federation.
- Expiration dates, reviews, and decommissioning workflows.
- Ownership handoff when the individual managing the workload leaves.

### Workload policy example

~~~text
permit if
    subject.type == WORKLOAD
    and subject.workloadId in approvedRegistry
    and subject.ownerTeam is active
    and action == "artifact.upload"
    and resource.bucket == "ci-artifacts-prod"
    and context.environment == "production"
    and subject.credential is trusted
~~~

A workload can be valid without having a `personId` in HRIS. **Never attach bot permissions to an employee's role or share their SSO password.** Conversely, if a technical owner becomes a Leaver, **transfer ownership and review secrets/permissions**, rather than blindly deleting production workloads.

### Separating machine-to-machine from human users

OAuth **client credentials** typically represent a client/workload, not a human clicking Approve. Actions requiring human accountability like **payment.approve** may require human authenticators and actors per SoD; bots should not execute them simply because a token holds broad scopes.

## 23. SoD, JIT, and time-bounded permissions in policy language

### Separation of Duties

SoD prevents one person from executing conflicting steps. For invoices:

- The creator must not **self-approve** that invoice.
- An account administrator must not self-certify permissions they granted if policy forbids it.
- Someone creating a deployment may not be allowed to self-release to production, depending on workflow.

Policies must evaluate **effective permissions and action history on the resource**, not merely role lists. With role inheritance or multi-role users, an explicit hard-deny condition may still be required.

### Just-in-Time privilege

Privileged permissions such as **production.deploy** or **user.assignRole** can be granted temporarily by:

| Condition | Example |
|---|---|
| **Subject** | iam-2046 |
| **Action** | production.deploy |
| **Resource scope** | service-payments, prod |
| **Approver** | Independent authority |
| **Time window** | 09:00–10:00 in canonical timezone |
| **Strong authentication** | Phishing-resistant MFA prior to action |
| **Justification** | Change request with owner |
| **Revocation** | Expiration or higher-priority JML event |

**An expired grant must be enforced as expired by the PEP/RS**, even if the target app's role/group has not been removed yet. Conversely, a policy deny should not become an excuse to skip cleaning up target entitlements.

### Break-glass policy

Emergency permissions may have specifically defined exceptions, but require an **owner, justification, minimal scope, expiration, MFA/compensating controls, monitoring, and post-incident review**. Do not create an indefinite Permit-all and call it break-glass.

## 24. Threat modeling for policy language

| Flaw or attack vector | Consequence | Prevention |
|---|---|---|
| **Default Permit** when no rule matches | New users or unfamiliar actions permitted | Deny by default |
| **Missing tenant guard** | Cross-customer access | Every object-level request checks trusted tenant |
| **Self-asserted client role** | Self-granting admin | Subject attributes from verified IdP/IGA |
| **Undefined policy conflict** | Hard deny overridden by another allow | Explicit combining semantics, conflict tests |
| **Null/missing input treated as valid** | Missing owner/MFA still yields Permit | Schema validation, fail closed |
| **Lexicographical classification comparison** | SECRET ranked incorrectly | Formal numeric/enum hierarchy |
| **PIP reading stale data** | Mover/Leaver retains access | Invalidation, versioning, reconciliation |
| **Token scope treated as full authorization** | Access to others' records | RBAC/ABAC/ReBAC at resource |
| **PEP only at gateway** | Backend/consumer called directly | Enforcement across every path |
| **Policy injection** | User input executed as policy | Separate policy code from input data; never eval untrusted strings |
| **Policy tampering** | Attacker alters rules to widen access | PAP controls, signed/approved releases, audit |
| **TOCTOU** | Resource changes state after check | Transactions/locking or re-check at commit |
| **Role explosion** | Confusing, overlapping permissions | Business roles + ABAC + governance |
| **Ignoring obligations** | Allows export before masking | PEP fulfills obligations or blocks action |
| **Cache key missing resource/action** | Permit reused across objects | Context-complete cache keys, TTL/invalidation |
| **Rollback re-grants old access** | Leaver re-enabled | Policy rollback does not roll back lifecycle |
| **Happy-path-only policy tests** | Deny flaws undetected | Negative, mutation, SoD, and JML tests |

### Engine-specific risks

A policy language may support functions, imports, or external data lookups. **Never let untrusted data dictate module paths, executable code, or trusted URL sources.** Bound evaluation CPU/memory/time to avoid overly expensive rules. Review policies with the same rigor as security code reviews.

## 25. Auditing, decision explainability, and privacy

When an incident occurs, the organization needs to answer:

> Which subject requested which action, on which resource, under which policy version, based on which data, and did the operation actually happen?

### Illustrative audit record

~~~json
{
  "eventId": "authz-20261123-0261",
  "correlationId": "req-441d",
  "identityId": "person-2046",
  "relationshipId": "employment-2046-v1",
  "action": "invoice.approve",
  "resource": {
    "type": "Invoice",
    "id": "INV-873",
    "tenantId": "org-vn"
  },
  "policyId": "finance.invoice.approve",
  "policyVersion": 6,
  "decision": "DENY",
  "reasonCode": "SELF_APPROVAL_FORBIDDEN",
  "decisionAt": "2026-11-23T09:16:00+07:00",
  "execution": "NOT_EXECUTED"
}
~~~

This is an **illustrative audit schema**, not a mandatory engine standard. Systems should record auditable metadata without logging **passwords, raw tokens, private keys, biometrics, or full sensitive HR profiles**.

### Decision and execution are two distinct states

- **PDP Permit:** the policy's allow conditions held for the given inputs.
- **PEP execution failed:** the business operation may still fail.
- **PDP Deny:** the action must cause no business side effects.
- **PDP error/indeterminate:** must log the error, not pretend it was Permit.
- **Obligation failed:** never mark the action successful when mandatory obligations remain unfulfilled.

### Metrics to track

| Metric | Meaning |
|---|---|
| **Policy decision coverage** | Ratio of APIs/actions/resources invoking policy properly |
| **Unexpected Permit** | Decisions granting access contrary to desired state |
| **Denied action rate** | Denials by reason and application |
| **Indeterminate/error rate** | Missing data, PIP/PDP errors, schema mismatches |
| **Decision latency** | Policy evaluation performance |
| **Policy version drift** | Services/sidecars running older versions |
| **Unowned policies** | Policies lacking an accountable owner |
| **JML revocation latency** | Delay before blocking actions post-Mover/Leaver |
| **Stale attribute findings** | Roles/tenants/lifecycles no longer accurate |
| **SoD violations prevented** | Conflicting requests blocked |
| **JIT expiry compliance** | Temporary privileges expiring and stopping execution properly |
| **Reconciliation coverage** | Ratio of target permissions/actions verifiable |

**Do not infer safety from few Denies.** The PEP might not be wired to the API, or logging may be incomplete. Test proactively and measure **coverage**.

## 26. End-to-end scenario: Policy language across Joiner–Mover–Leaver

Suppose **Lan** joins the company in Sales, later transfers to Finance, and eventually leaves. The organization uses IdP SSO, SCIM provisioning, a reporting API, and a policy-language-based PDP.

### Phase A — Joiner

HRIS emits a Joiner event with an identity ID and effective date. IAM verifies proofing/enrollment, and the IdP registers Lan's security key and enforces MFA. SCIM creates the account in the reporting app and adds the **SALES_READER** group.

The **report.read** policy requires an active account, the SALES_READER role, matching tenant, and valid classification. Lan can view Sales reports in her unit, but cannot view Finance reports even if she guesses a valid resource ID.

### Phase B — Temporary grant

Lan is approved to export specific Sales reports for 7 days. Instead of creating a permanent role, IAM issues a **report.export** grant with explicit scope and expiration. The PDP permits only while the grant is active, the session satisfies MFA, and classification/volume limits hold. The PEP applies watermarking and mandatory auditing.

### Phase C — Mover

Lan transfers to Finance. IAM revokes Sales roles, grants **FINANCE_ANALYST**, and updates the department attribute. SCIM syncs target permissions. An old SSO token still holds the Sales claim, yet the API policy evaluates current roles/relationships and blocks Sales **report.export**. If a PIP holds an unupdated cache, operations must invalidate or temporarily block based on risk.

### Phase D — Approval rights

Lan receives the Finance Approver role after approval. The **invoice.approve** policy checks limits, tenant, SUBMITTED state, and SoD. When Lan tries to approve an invoice she created herself, the PDP returns Deny regardless of her role and strong MFA.

### Phase E — Leaver

HRIS terminates the relationship effectively. The IdP disables the account, IAM sends SCIM `active=false`, and revokes sessions/tokens and app permissions. API policies use a lifecycle guard, so an unexpired JWT is still denied if the PEP/PIP holds current state as required. Operations also inspects local accounts, API keys, and unintegrated apps; unverified targets must stay **PARTIAL/OPEN**.

### Phase F — Rejoiner

If Lan returns in another role, the historical identity may be linked per policy, but **policy only Permits based on the newly verified relationship**. Never automatically reinstate old export grants, approver roles, or prior sessions.

### Scenario conclusion

A policy language makes access rules clearer, testable, and more consistent, yet **does not automatically ensure fresh input data, full PEP path coverage, or real SCIM revocation**. A complete IAM flow requires **policy, identity lifecycle, provisioning, session/token controls, and reconciliation**.

## 27. Checklist when designing a policy language for PBAC

1. **Scope:** which actions/resources does the policy govern and who is the business owner?
2. **Model:** are subject–action–resource–context separated with durable IDs?
3. **Semantics:** are outcomes, defaults, missing data, and PDP/PIP errors defined?
4. **Conflicts:** are Permit/Deny combining rules explicit so hard denies cannot be bypassed?
5. **RBAC/ABAC/ReBAC:** do policies draw roles, attributes, and relationships from trusted sources?
6. **SoD:** are self-approval and conflicting permissions blocked at the effective-permission level?
7. **Schema:** are timestamp, classification, money, and enum types defined consistently?
8. **Trusted input:** are lifecycle, role, tenant, MFA assurance, and resource owner never blindly taken from clients?
9. **PEP coverage:** do all API/GraphQL/gRPC/batch/admin paths have enforcement?
10. **PDP/PIP security:** are internal channels, data, timeouts, and latency controlled?
11. **Obligations:** are mandatory masking, audit, or step-up enforced by the PEP or rejected?
12. **Policy-as-code:** do policies have versioning, owners, reviews, CI tests, and release logs?
13. **Regression:** are Permit, Deny, NotApplicable/Indeterminate, or equivalent engine states tested?
14. **Negative tests:** are cross-tenant, missing fields, wrong tokens, SoD, new actions, and race conditions tested?
15. **Cache:** do keys, TTLs, invalidation, and versions account for role/JML changes?
16. **Joiner:** do pre-provisioned accounts before start dates avoid getting early access?
17. **Mover:** are policies recomputed for new roles, with old permissions and stale tokens/caches handled?
18. **Leaver:** are access tokens/sessions/local accounts blocked outside the policy engine?
19. **Non-human:** do workloads/devices have dedicated owners, policies, and credential lifecycles?
20. **Privileged access:** are temporary grants, step-up/JIT, approvals, and SoD appropriate?
21. **Role explosion:** are attribute/resource bindings used instead of creating roles for every combination?
22. **Migration:** are shadow/canary/rollback in place without restoring JML-revoked rights?
23. **Audit:** are policy version, decision, execution, and reason codes logged without secrets?
24. **Reconciliation:** has actual target access been verified, with coverage limitations clearly noted?

### Key takeaways

**A policy language is used to express and evaluate authorization rules in PBAC**, clarifying **subject, action, resource, context, conditions, outcomes, conflicts, and enforcement obligations**. Rego/OPA, Cedar, XACML, and internal DSLs have **distinct syntaxes, data types, and semantics**, so select one based on requirements rather than treating them as drop-in replacements. A safe policy must **deny by default, rely on trusted attributes, enforce at PEPs and specific resources, and be versioned/tested/audited like security code**. Across **Joiner–Mover–Leaver**, policies must be evaluated against **current** identity and permission state, coordinating **IdP/SSO, SCIM, RBAC/ABAC, session/token revocation, and reconciliation** to prevent **residual access** in target systems.
