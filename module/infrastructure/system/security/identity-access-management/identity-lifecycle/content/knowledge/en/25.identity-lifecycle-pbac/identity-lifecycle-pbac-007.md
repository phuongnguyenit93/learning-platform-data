# Policy Conflict in PBAC: Detecting, Resolving, and Controlling IAM Policy Conflicts

> **Chapter: PBAC (Policy-Based Access Control).** A **policy conflict** is a situation where two or more rules/policies affecting the same access request yield incompatible outcomes, conditions, or obligations. For example, one policy allows Finance employees to read reports, while another forbids all access for departed users. If the system picks Permit solely because the Finance role remains, that is a dangerous failure in **IAM Identity Lifecycle management**. This lesson focuses on identifying conflicts, establishing precedence and policy combining semantics, applying **Joiner–Mover–Leaver**, and verifying actual permissions across IdP, SSO, SCIM, and applications.

## Learning objectives

After this lesson, you will be able to:

1. Explain **policy conflict** in PBAC and distinguish policy conflicts from overlap, redundancy, policy gaps, and conflicting source data.
2. Model a request consisting of **subject, action, resource, and context**, identify simultaneously applicable policies, and determine **Permit/Deny** effects.
3. Understand **deny-overrides**, **permit-overrides**, **first-applicable**, **only-one-applicable**, hard guards, and the limitations of each approach.
4. Handle **NotApplicable, Indeterminate**, missing attributes, broken policies, stale caches, and Policy Decision Point (PDP) outages cautiously.
5. Analyze conflicts caused by **Joiner–Mover–Leaver**, **RBAC/ABAC** permissions, SSO/MFA conditions, SCIM groups, and multiple governance sources.
6. Build workflows for reviewing, resolving, regression-testing, releasing versioned policies, and storing audit evidence.
7. Avoid confusing a **PDP deciding Deny** with a **PEP actually blocking access**, thereby curbing residual access.

## 1. Opening problem: two policies are both valid yet yield different results

Suppose employee Lan belongs to Finance and previously held permission to view revenue reports. The system has:

- **Policy P1 — Role grant:** Permit `report.read` if the subject has the `FinanceReader` role.
- **Policy P2 — Lifecycle restriction:** Deny business actions if the subject is `TERMINATED`.
- **Policy P3 — Tenant isolation:** Deny if the subject and report do not belong to the same valid tenant.

At 08:00, Lan is still ACTIVE, holds `FinanceReader`, and belongs to the right tenant; P1 Permits, while P2/P3 do not apply. At 17:00, a **Leaver** event takes effect, yet the `FinanceReader` role remains inside a previously issued access token. If the application evaluates only P1 without enforcing P2, Lan can still read reports.

| Time | Issued role/claim | Lifecycle status | Desired outcome |
| --- | --- | --- | --- |
| 08:00, before Leaver | FinanceReader | ACTIVE | Permit if all other conditions hold. |
| 17:01, after Leaver | FinanceReader still in old JWT | TERMINATED | Deny per post-departure access policy. |
| 17:02, IdP locked yet app keeps cookie | App-local role still exists | TERMINATED | Deny in the app; not only at the IdP. |
| 17:03, PDP cannot read lifecycle state | FinanceReader still present | UNKNOWN | Never auto-Permit when required condition is unverified. |

**Core principle:** conflicts must be resolved via **approved policy semantics**, not by arbitrary API execution order, group return order, or whichever rule happens to run first.

## 2. What is a policy conflict and how does it differ from neighboring issues?

**Policy conflict** is incompatibility among rules affecting the same request space. It can be **Permit and Deny applying together**, two mutually exclusive enforcement obligations, or two rules imposing contradictory operational requirements.

However, not every policy overlap is a bug.

| Phenomenon | Example | Necessarily a bug? |
| --- | --- | --- |
| **Permit/Deny conflict** | Role policy Permits, Leaver policy Denies on the same action/resource. | Requires transparent combining; becomes a bug if outcome violates security requirements. |
| **Overlap** | Two policies both Permit reading reports for the same valid group. | Not necessarily; may be intentional. |
| **Redundancy** | Two rules share identical conditions and outcomes, adding no difference. | Can hurt maintainability, though not necessarily wrong grants. |
| **Shadowing** | A broad rule runs first and hides a narrower rule. | Dangerous if a mandatory narrower rule is skipped. |
| **Policy gap** | No rule applies to a new export API. | Needs default deny; do not mislabel as a conflict. |
| **Attribute conflict** | HR says `department=FINANCE`, app says `SUPPORT`. | Source data dispute; can flip policy decisions. |
| **Provisioning drift** | IAM desires deny, yet SaaS retains Admin group. | Observed access diverges from desired; not necessarily a conflict between two rules. |
| **Enforcement gap** | PDP returns Deny, yet endpoint still writes data. | PEP enforcement bug, even if policies are completely right. |
| **Exception conflict** | Temporary exception allows export, yet hard guard bans held data. | Must clarify whether the exception may override that guard. |

Therefore, when reporting a bug, identify the **exact layer at fault**: policy definition, attribute data, combining algorithm, synchronization, or enforcement point.

### How is a request represented?

Rules genuinely conflict only if they are **simultaneously relevant** to a possible request:

~~~text
request = {
    subject:  identity/role/department/lifecycle,
    action:   report.read,
    resource: report-id, tenant, classification,
    context:  time, session assurance, device, environment
}
~~~

If P1 applies only to **report.read** and P2 only to **report.export**, the two policies do not contradict on the same action. If P1 applies to tenant A and P2 only to tenant B, check for actual intersection before reporting a conflict.

## 3. Where does PBAC place policies in an IAM architecture?

**Policy-Based Access Control (PBAC)** structures authorization decisions through policies that can be governed, combined, deployed, and audited. A PBAC policy can use **roles (RBAC)**, **attributes (ABAC)**, resource relationships, time, or risk conditions. PBAC is a way to govern and evaluate policies, not necessarily a standalone protocol or single product.

| Component | Role regarding conflicts |
| --- | --- |
| **PAP — Policy Administration Point** | Manages policies, owners, priorities, versions, approvals, and pre-deployment testing. |
| **PDP — Policy Decision Point** | Evaluates applicable rules and combining algorithms to reach a decision. |
| **PIP — Policy Information Point** | Supplies trusted attributes like lifecycle, roles, tenant, approvals, and resource metadata. |
| **PEP — Policy Enforcement Point** | Enforces outcomes at the API, service, data, or resource boundary. |
| **IAM/IGA** | Determines desired access, grants/revokes entitlements, reconciles, and tracks authoritative principals. |
| **IdP/SSO** | Authenticates users, maintains sessions, or issues authN results; does not decide all resource permissions. |
| **SCIM/connectors** | Sync Users and Groups at targets; do not automatically enforce all business policies. |

~~~mermaid
sequenceDiagram
    actor U as Subject / client
    participant PEP as API / PEP
    participant PDP as Policy Decision Point
    participant PIP as IAM attributes / PIP
    participant PAP as Policy Administration
    participant DB as Resource Store
    PAP-->>PDP: Policy set + combining rules + version
    U->>PEP: subject, action, resource request
    PEP->>DB: Read trusted resource metadata
    DB-->>PEP: tenant, owner, classification
    PEP->>PDP: Authorization request
    PDP->>PIP: Lifecycle, roles, approval, assurance
    PIP-->>PDP: Attributes + sourceVersion + freshness
    PDP->>PDP: Match rules, combine effects, obligations
    PDP-->>PEP: Final decision + reason + policy version
    alt Permit and enforcement conditions met
        PEP->>DB: Execute exact action on resource
        PEP-->>U: Valid response
    else Deny / insufficient Permit basis
        PEP-->>U: Do not execute protected operation
    end
~~~

**Important:** a Deny decision can be completely right yet ineffective if an API, batch job, or service executes operations without passing through the PEP. When investigating a policy conflict, verify both the decision **and** the enforcement outcome.

## 4. Evaluation outcomes and their meanings

Many policy engines support states such as:

| Outcome | Interpretation | What the PEP must do |
| --- | --- | --- |
| **Permit** | A rule or policy set verified allow conditions. | Allow **only when** the decision remains valid and mandatory obligations are satisfied. |
| **Deny** | A rule or policy set returned a deny effect. | Block the action. |
| **NotApplicable** | No rule in evaluation scope applies. | Never auto-grant; fall back to default deny or an approved fallback policy. |
| **Indeterminate** | Cannot evaluate reliably due to error, missing data, type mismatch, or undetermined state. | Never convert to Permit; error/deny per risk policy. |

Terms like **NotApplicable** and **Indeterminate** come from policy models like XACML; not every platform exposes those exact four values. A library returning only a boolean should still **distinguish internal causes** to detect and handle conflicts.

### Explicit deny is not the same as default deny

- **Explicit Deny:** an applicable rule actively forbids, e.g., Deny if `lifecycle=TERMINATED`.
- **Default deny:** no qualifying Permit exists; the system refuses because access wasn't granted.
- **Indeterminate:** whether Permit or Deny holds is unknown due to evaluation error; preserve error signals rather than silently treating it as a clean default deny.

At the enforcement layer, all three cases may **block executing the action**. At the policy analysis layer, they represent distinct root causes.

### Checking obligations and advice

A Permit decision can come with **obligations** like mandatory audit logging, filtering returned data, or requiring a time-bounded session. If the system cannot fulfill a mandatory obligation, **never skip it and proceed**.

A conflict can even happen when two rules both return Permit yet impose **incompatible obligations**. For instance, policy A requires exporting data read-only while policy B requires allowing direct edits within the same action. Obligations must be designed clearly at enforcement time, not by counting Permits alone.

## 5. Policy combining algorithms

When multiple policies return differing outcomes, the system needs a **combining algorithm**. Algorithm selection must fit business risk and intent; no single default combining rule is safe for every policy type.

### Deny-overrides

Concept: **Deny from an applicable rule takes precedence over Permit**, according to engine semantics. This is often suitable for hard guards such as Leaver, tenant isolation, and SoD.

~~~text
Rule A: Permit report.read when role = FinanceReader
Rule B: Deny report.read when lifecycle = TERMINATED

Request: role=FinanceReader, lifecycle=TERMINATED
Combining: deny-overrides
Final: Deny
~~~

Caveat: how **Indeterminate** is handled across deny-overrides variants in standards like XACML is **more intricate** than “if Deny then Deny, else Permit”. When implementing, follow the engine's exact semantics and test thoroughly, including evaluation errors.

### Permit-overrides

Concept: **a Permit can take precedence** when multiple rules apply under the corresponding algorithm.

This strategy can fit problems aggregating **independent permission grants**, yet is dangerous when mixing broad allow policies with hard Denies for Leaver or tenants.

~~~text
P1: Permit all FinanceReaders to read reports
P2: Deny TERMINATED users from reading reports

If permit-overrides is chosen improperly:
    A TERMINATED user still holding FinanceReader could receive Permit
~~~

Never use permit-overrides across a policy set containing mandatory security constraints if it could neutralize those constraints.

### First-applicable

The engine picks the **first applicable** rule in defined order:

~~~text
1) Permit if role = FinanceReader
2) Deny if lifecycle = TERMINATED
~~~

For a Leaver user still holding the role, rule 1 can shadow rule 2. Changing rule order flips outcomes. Consequently, **rule ordering is part of the policy itself** and must be reviewed and tested like code.

### Only-one-applicable

Concept: expects **only one policy to apply** within the designed scope. Multiple matching policies can be treated as a conflict/indeterminate situation per engine semantics.

This fits when policy domains must be **mutually exclusive**, and does not fit when intentionally combining RBAC, ABAC, and lifecycle conditions simultaneously.

### Layered protection combining

An easy-to-explain design:

~~~text
LAYER 1: Mandatory guards
    - Lifecycle ACTIVE?
    - Valid tenant relationship between subject and resource?
    - SoD violation or legal hold?
    - Authentication assurance satisfied?
    - Required data sufficiently trusted?

    If any guard fails -> no Permit.

LAYER 2: Business entitlements
    - Role, entitlement, group, approvedProject
    - Resource owner, action, scope, expiration

    If entitlements and conditions hold -> Permit.
    Otherwise -> Deny.
~~~

This is a **conceptual design**, not mandatory PBAC semantics. It can be implemented via rule sets, PDP libraries, policy namespaces, or an explicit combined policy. The benefit is preventing a role Permit from accidentally bypassing mandatory guards.

### Guide for selecting combining methods

| Policy set characteristic | Design suggestion | Risks to test |
| --- | --- | --- |
| Has hard Denies for Leaver/tenant/SoD. | Deny-overrides or explicit hard guards. | Other Permits must not bypass guards. |
| Independent grant sources without same-layer hard guards. | Permit-overrides may be considered within a narrow scope. | Do not let broad policies leak into sensitive domains. |
| Strictly ordered business rules. | First-applicable with versioned ordering and tests. | Broad rule shadows narrow rule; reordering alters access. |
| At most one policy per domain. | Only-one-applicable when engine supports it. | Unexpected overlap triggers decision errors. |
| Multiple independent control layers. | Mandatory guards evaluated prior to business grants. | Guards missing on secondary endpoints/batch/async paths. |

## 6. Taxonomy of conflicts to detect

### 6.1. Direct Permit/Deny conflict

One rule permits an action while another denies **the exact same subject/action/resource/context**. For example, `FinanceReader` Permits, yet data under a legal hold Denies export.

### 6.2. Conflict from overlapping policy scopes

Policy A Permits **all documents in tenant B**; policy B Denies **RESTRICTED** documents. Their intersection is RESTRICTED documents in tenant B. Finding this intersection matters more than spotting two policies with opposite Permit/Deny keywords.

### 6.3. Ordering and shadowing conflict

A general rule runs before a specific rule under first-applicable. Example:

~~~text
Rule 1: Permit API.* for Department=IT
Rule 2: Deny API.admin.delete without JIT approval
~~~

If Rule 1 stops Rule 2 from being evaluated, IT accounts can execute admin deletions contrary to policy.

### 6.4. Conflict from same-named attributes across sources

HRIS records `department=FINANCE`; an old IdP token carries `SUPPORT`. If the PIP picks inconsistently by timestamp or source, identical requests produce different outcomes.

This is an **attribute conflict**. You need **field ownership, source precedence, `effectiveAt`, and freshness rules**, rather than picking whichever value “grants more access”.

### 6.5. Conflict between business roles and ABAC conditions

The `SupportAgent` role allows `ticket.read`, yet the ticket belongs to a project the user is not assigned to. RBAC Permits by role while ABAC Denies by project/resource relationship.

The fix is stating roles clearly as **necessary but insufficient conditions**, or selecting combining semantics matching policy intent.

### 6.6. Conflict across provisioning sources

IGA revokes an entitlement, yet an app admin manually re-assigns the role, or an IdP group synced to SaaS still contains an old user. A **desired vs. observed access** conflict can appear even when the central PDP has no contradictory rules.

Separate **policy source ownership** bugs from **provisioning drift**.

### 6.7. Conflict from stale sessions, tokens, or caches

The PDP evaluates `lifecycle=TERMINATED` and Denies, yet the API only checks an old JWT carrying `scope=report.read` and lets it pass. This is an **enforcement/data freshness conflict** in a distributed system; address it at Resource Servers and token/session controls.

### 6.8. Conflict between obligations and legal requirements

One policy allows publishing data with an Editor role, while another mandates **data retention/legal hold** prohibiting deletion. Never arbitrarily convert a business approval into an exception overriding legal holds.

If a genuine exception is needed, an authorized policy owner must approve it, scoped to action/resource/time, with clear auditing.

## 7. Authoritative data and attribute precedence

Resolving conflicts requires **right-sourced data**, not just **rule-combining algorithms**.

| Attribute | Common authoritative sources | Usage in PBAC |
| --- | --- | --- |
| Employment status, `startAt`, `endAt` | HRIS or contract source. | Determine effective Joiner/Leaver state. |
| Department, `jobCode`, manager | HR / authorized org directory. | Birthright/role conditions and Mover evaluation. |
| Identity ID, account correlation | IAM registry. | Link the same person across IdP, SaaS, and tenants. |
| Business roles, entitlement approvals | IGA, resource owner, or approved workflow. | Grounds for functional and scoped Permits. |
| Authentication method/assurance | Trusted IdP/session validation. | Step-up/MFA for sensitive actions. |
| Resource tenant, owner, classification | Resource-owning system. | Tenant isolation, object-level ABAC. |
| Workload identity, environment, owner | Workload platform / service registry. | Policies for service principals. |
| Policy version, exception owner | PAP / policy registry. | Identify which policies are currently in force. |

### Never use email as the sole matching key

One person may have distinct HR `employeeId`, IAM `identityId`, IdP `subject`, and SCIM User IDs. When evaluating policies:

~~~text
HR person       = HRIS:EMP-2041
IAM identity    = ID-2041
IdP subject     = issuer-A / sub-77
SaaS SCIM user  = tenant-b / scim-user-190
~~~

Verified correlation is essential because emails/usernames can change, collide, or be recycled. If a mapping is uncertain, never pull roles from User A and apply them to User B's session.

### Source selection rule is not “newest always wins”

An IdP claim with a fresher timestamp than an HR projection still may not be authoritative for `department`. Conversely, accurate HR data emitted after business effective time requires reconciliation handling.

Consider **authority**, **sourceVersion**, **effectiveAt**, **observedAt**, data scope, and **risk-based freshness requirements**. If conflict persists, route to **DATA_CONFLICT/REVIEW** rather than picking the broader-access source.

## 8. Designing conflict detection before production release

Check for policy conflicts at design/CI stages rather than waiting until users receive wrong permissions.

### Step 1 — Normalize the request model

Normalize subject, action, resource, and context:

~~~text
subject:
    identityId, lifecycleStatus, roles, tenantId, approvedProjects
action:
    invoice.read / invoice.approve / invoice.export
resource:
    invoiceId, tenantId, createdBy, classification, status
context:
    authenticatedSession, assurance, requestedAt, environment
~~~

Define **data types** and semantics for every field. For example, `tenantId` is an exact identifier, not a display label; authentication assurance checks against profiles, not necessarily ordinal integers.

### Step 2 — List concurrently applicable rules

Example:

| Rule | Target | Condition | Effect |
| --- | --- | --- | --- |
| P-ROLE | `invoice.approve` | `role=FinanceApprover` | Permit |
| P-TENANT | `invoice.*` | `subject.tenantId != resource.tenantId` | Deny |
| P-SOD | `invoice.approve` | `subject.identityId == invoice.createdBy` | Deny |
| P-JML | `business.*` | `lifecycleStatus=TERMINATED` | Deny |
| P-MFA | `invoice.approve` | assurance fails policy | Deny |

Find **overlapping target and condition domains**. A request where `FinanceApprover` self-approves an invoice matches both P-ROLE and P-SOD; that is an **intentional conflict**, safeguarded by proper policy combining.

### Step 3 — Classify: intentional conflict or unintended?

- **Expected conflict:** RBAC Permits yet SoD Denies; desired outcome is Deny.
- **Unexpected conflict:** two admin teams own policies on the same API with contradictory grants and no precedence defined.
- **Policy gap:** no policy exists for `invoice.export`; must default deny.
- **Attribute ambiguity:** manager/tenant/resource owner cannot be determined; must block and investigate.

Do not delete Deny rules just to silence conflict alerts. **Many conflicts reflect defense-in-depth** and should be verified rather than removed.

### Step 4 — Define resolution semantics

Specify at the **PAP**:

1. Which policy layer or policy set applies.
2. Which combining algorithm is authoritative.
3. Which hard guards cannot be overridden.
4. Which exceptions are permitted, who approves, scope, and expiration.
5. Behavior if attributes are missing or PDP/PIP fails.
6. How policy versions propagate to all PEPs/PDPs.

### Step 5 — Write tests for intersecting domains

Never test rules only in isolation. Create requests **simultaneously satisfying conditions of at least two rules** to prove the combined outcome is right.

For example, test `role=FinanceApprover`, `lifecycle=TERMINATED`, valid tenant, valid invoice: expected **Deny**. Testing only with ACTIVE users misses combining bugs.

## 9. Mental tools: conflict matrices and policy graphs

A matrix helps surface relationships:

| Rule A / Rule B | Role Permit | Leaver Deny | Tenant Deny | SoD Deny | MFA guard |
| --- | --- | --- | --- | --- | --- |
| **Role Permit** | Possible overlap/redundancy | Intentional conflict | Intentional conflict | Intentional conflict | Define assurance requirement |
| **Leaver Deny** | Ensure Deny wins | Possible redundant guard | Concurrent Deny | Concurrent Deny | Concurrent Deny |
| **Tenant Deny** | Tenant protection | Concurrent Deny | Possible overlap | Concurrent Deny | Concurrent Deny |
| **SoD Deny** | Block self-approval | Concurrent Deny | Concurrent Deny | Possible overlap | Concurrent Deny |

A matrix only prompts **questions**; it does not prove every pair of rules actually intersects. To confirm a conflict, evaluate targets and conditions over the **feasible request space**.

### Illustrative dependency graph

~~~mermaid
flowchart TD
    R["Request<br/>subject/action/resource/context"] --> G["Mandatory guard set<br/>Lifecycle, Tenant, SoD, Assurance"]
    G --> Q{"All required guards pass<br/>and data sufficiently trusted?"}
    Q -->|No| D["No Permit<br/>Deny or handle error"]
    Q -->|Yes| P["Business policies<br/>RBAC, ABAC, grants, exceptions"]
    P --> C["Policy combining<br/>per approved rules"]
    C --> F{"Final decision?"}
    F -->|Permit| E["PEP checks obligations<br/>and enforces exact scope"]
    F -->|No Permit| D
    E --> V["Audit and verify outcome"]
    D --> V
~~~

The layered design in the diagram is one architectural option for clarity; engines may combine policies using other structures. What stays constant is that **mandatory conditions must never be bypassed**.

## 10. Joiner: conflict between pre-provisioning and activation date

**Scenario:** A new employee has an IdP User and SaaS account created ahead of their start date to prepare hardware. A SCIM Group granting document read rights was synced. One policy Permits via the Employee role; a lifecycle policy Denies business access prior to the start date.

### Why is there a conflict?

- Provisioning says **account/group exists**.
- Business role policy says **Employee is permitted**.
- Lifecycle policy says **PENDING_ACTIVATION cannot use business apps yet**.

If the app relies solely on token Groups or local roles, it may Permit early.

### Desired design

~~~text
PERMIT onboarding.registerMfa WHEN
    subject.lifecycleStatus == PENDING_ACTIVATION
    AND identityBindingVerified
    AND onboardingWindowApproved

PERMIT business.report.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND currentTime >= subject.startAt
    AND subject.hasApprovedPermission("report.read")
    AND resourceConditionsHold
~~~

**Separate onboarding scope from business scope**, avoiding an overly broad Deny that breaks valid onboarding or an onboarding Permit that accidentally exposes business resources.

### Verification

Attempt login and access real resources while the User is pending activation. Checking only IAM `PENDING` status or Group membership is insufficient. Key proof is that **the app's PEP denies business access before `effectiveAt`**.

## 11. Mover: conflict among old roles, new roles, and changing attributes

**Scenario:** Lan transfers from Support to Finance. IAM recomputed permissions, yet the old IdP token still carries `SupportAdmin`, the SaaS Group wasn't removed yet, and the new `FinanceReader` role has already been granted.

| Source/condition | State after Mover | Risk |
| --- | --- | --- |
| HR/IAM lifecycle | `department=FINANCE`, ACTIVE | Desired basis as of effective date. |
| Old IdP session/token | `department=SUPPORT`, `role=SupportAdmin` | Stale claims may keep yielding Permit. |
| SaaS SCIM Groups | Both `SupportAdmin` and `FinanceReader` | Accumulated rights; potential SoD violation. |
| New policy | No longer `SupportAdmin` | Must deny Support-only operations. |
| Resource local role | Manually assigned Admin | Outside SCIM control unless integrated. |

### Handling workflow

1. Compute **new desired access** from HR, approvals, and policies.
2. Identify which policies rely on old attributes, which sources lag, and acceptable lag bounds.
3. Revoke invalid roles/Groups and update attributes via IdP/SCIM or PDP sources.
4. Control stale caches and sessions/tokens when risking continued Permit past expiry.
5. Check SoD before granting sensitive Finance roles.
6. Verify effective permissions in applications, not just provisioning success messages.

**Mover does not always require killing every session** if the system performs sufficiently fresh authorization lookups. Still, old roles must never linger beyond policy limits.

### Example conflict that must not be resolved by unioning all rights

~~~text
oldRoles = { SupportAdmin }
newRoles = { FinanceReader }

WRONG: effectiveRoles = union(oldRoles, newRoles)

RIGHT GOAL:
    effectiveRoles = currentlyApprovedRolesAt(effectiveAt)
    + still-valid exceptions with separate owner/approval
~~~

Some permissions legitimately persist across Mover; those must have **explicit justification and expiration**, not remain simply because a connector forgot to remove them.

## 12. Leaver: hard Deny must beat residual permissions

**Scenario:** HR emits a Leaver event effective at 17:00. The IdP blocks new logins, yet the user still has:

- `FinanceReader` role inside an unexpired JWT access token.
- A cookie session in CRM.
- A native app refresh token.
- A developer tool Personal Access Token (PAT).
- Group/role rights managed directly inside a SaaS app.

Common **policy conflict**: a role policy Permits in one system while the IAM lifecycle policy Denies. In reality, the cause may be that the app **never receives or enforces the Deny**.

~~~mermaid
sequenceDiagram
    participant HR as HR / authoritative source
    participant IAM as IAM/IGA
    participant AS as IdP/Authorization Server
    participant APP as SaaS / API PEP
    participant V as Verification
    HR->>IAM: Leaver + effectiveAt + sourceVersion
    IAM->>AS: Disable login, revoke where supported
    IAM->>APP: SCIM/API disable, remove entitlements
    IAM->>APP: Session/token revocation event (if supported)
    APP->>APP: Apply lifecycle guard / new policy
    V->>AS: Test login/token refresh in test scope
    V->>APP: Probe resource with old session/token
    AS-->>V: Actual result
    APP-->>V: Actual result
    V-->>IAM: Verified / residual / unknown per target
~~~

### Two things never to infer

1. **SCIM `active=false`** does not mean all app-local sessions, PATs, and access tokens are immediately blocked.
2. **Revoking a refresh token** does not mean already-issued self-contained JWT access tokens are immediately rejected by Resource Servers doing offline signature/expiry checks alone.

If policy demands immediate revocation, enforce it at **the point of use**; if only TTL or eventual consistency is supported, measure and govern the **residual access window** rather than falsely marking `VERIFIED`.

### Out-of-order JML event conflicts

~~~text
sourceVersion=81: JOINER -> grant Employee
sourceVersion=82: MOVER  -> grant FinanceReader, revoke Support
sourceVersion=83: LEAVER -> revoke all employee access

Delivery order:
    v83 arrives and is applied
    v81 retries after network timeout

EXPECTED:
    v81 must not re-grant Employee or create a new Permit path
~~~

**`sourceVersion`/`effectiveAt` serve as guardrails** so stale provisioning jobs never overwrite a Leaver outcome. Depending on the source, versions may not be globally monotonic; systems must define ordering and event relationships reliably within **source/identity scope**.

## 13. SSO, IdP, SCIM, and policy conflicts

IAM components may hold **different permission snapshots**:

| Layer | Typical data | Why conflicts arise? |
| --- | --- | --- |
| HR/IGA | Employment status, business roles, approvals, `effectiveAt`. | Business source changes while targets lag. |
| IdP/SSO | Subject, groups, authN context, token claims. | Tokens/SSO sessions issued before Mover/Leaver. |
| SCIM | `User.active`, `Group.members`, account mappings. | Provisioning hasn't converged or target holds local rights. |
| PDP/PIP | Policies and attributes read at evaluation time. | Caches, missing sources, mixed policy versions. |
| Apps/APIs | Local roles, app sessions, resource owner, tenant. | Local policies or direct roles Permit contrary to desired state. |
| PAM/JIT | Privileged grants and access windows. | Old sessions continue running after JIT window ends. |

### OIDC and SAML do not resolve policy conflicts on their own

An OIDC ID token or SAML Assertion authenticates identity per protocol; **it does not prove all entitlement attributes are current**. An OAuth access token can carry scopes, yet APIs must still verify audience, token type, current rights, and resource policies.

A validly signed claim `groups=[FinanceReader]` can still be **stale data**. The fix lies in authoritative source policies, token/cache lifetimes, invalidation/revocation mechanisms, and evaluation at the point of use—not skipping signatures or trusting arbitrary claims.

### SCIM Groups are one entitlement delivery channel

SCIM `Group.members` can help a SaaS app assign roles, yet **Group IDs, local User IDs, and role mappings** live in the target's namespace. If IAM removes the User from a Group while the app has a direct role grant, access may still Permit. Reconciliation must cover **effective permissions**, not just Group lists.

## 14. Conflicts among tenant isolation, SoD, and privileged groups

### Tenant isolation is an independent guard

Suppose a user holds the `GlobalReader` role from an IdP group yet is authorized only for tenant B. One policy Permits `GlobalReader` to read any report, while a tenant policy Denies access to tenant A.

If RBAC Permit takes precedence carelessly, a broad role breaks tenant isolation.

~~~text
PERMIT report.read if subject.role == GlobalReader
DENY   report.read if subject.tenantId != report.tenantId

EXPECTED:
    a valid role never bypasses the tenant guard,
    unless an explicit, separately approved and enforced cross-tenant policy applies.
~~~

Retrieve **`report.tenantId` from the server-side resource store**; never trust a client-supplied `tenantId` parameter.

### Separation of Duties (SoD)

**SoD** prevents one person from controlling all high-risk steps, such as creating and approving the same invoice.

~~~text
PERMIT invoice.approve if subject.role == FinanceApprover
DENY   invoice.approve if invoice.createdByIdentityId == subject.identityId
~~~

In this policy set, the expected outcome when the invoice creator requests approval is **Deny**. Combining rules and PEPs must protect SoD even when the user holds `FinanceApprover`.

### Privileged access and PAM/JIT

An admin policy may allow operations when a user holds the `Operator` role; another policy requires:

- Privileged access is **approved** and inside the JIT window.
- Session meets **MFA/step-up** per policy.
- Resource matches the granted environment and tenant.
- Production change policies are not violated.

**Holding the `Operator` role does not automatically Permit `production.restart`.** Privileged conditions must be combined accurately and tested for cases holding the role without JIT approval.

## 15. Exceptions, break-glass, and precedence

Organizations sometimes use **exceptions** for urgent work, yet exceptions must not become shortcuts nullifying hard guards.

### What should an exception contain?

| Attribute | Example |
| --- | --- |
| Subject | A specific identity or defined group of subjects. |
| Action | `report.export`, not a wildcard for all operations. |
| Resource | A specific project/tenant/document set. |
| Owner/approver | Accountable person and authorized approval level. |
| Reason | Documented business/incident justification. |
| StartAt/EndAt | Effective start and expiration times. |
| Required assurance | Step-up/MFA, PAM session when needed. |
| Non-overridable guards | Leaver, tenant boundary, SoD, or legal constraints per policy. |
| Audit reference | Ticket, approval, correlation ID. |

### Break-glass when policy systems fail

**Break-glass** is a pre-engineered rescue mechanism with narrow scope, strong authentication, auditing, and post-event review. It is not:

~~~text
if PDP unavailable:
    return PERMIT_ALL
~~~

A safer pattern:

~~~text
if PDP unavailable:
    block protected action
    if specifically pre-approved breakGlassPolicy applies:
        use dedicated restricted workflow
        enforce strong authentication, scope, expiry, independent audit
~~~

Balance availability needs against system risk. A **false deny** can disrupt operations, yet the answer is not turning off all controls upon error.

### Exceptions must not revive old grants

Once Leaver takes effect, an expired exception or one owned by an old account must never automatically carry forward on rehire. **Rehire must compute rights and exceptions from the new job**, rather than reactivating all historical grants.

## 16. Conflicts due to caching, propagation, and eventual consistency

In distributed systems, the same policy version may reach multiple PDPs/PEPs asynchronously. Likewise, claims or attributes from IdP, SCIM, and resource databases may update on different schedules.

### States to distinguish

| State | Meaning | Action |
| --- | --- | --- |
| **POLICY_CONFLICT** | Rules/conditions yield conflicting outcomes on the same request. | Check combining, precedence, and policy intent. |
| **ATTRIBUTE_CONFLICT** | Two sources disagree on the same attribute. | Check field ownership, source version, `effectiveAt`. |
| **POLICY_VERSION_MISMATCH** | PEPs/PDPs do not share the required policy version. | Sync verifiably; constrain high-risk actions. |
| **PROVISIONING_DRIFT** | Target retains Groups/roles outside desired state. | SCIM/API reconciliation and readback. |
| **SESSION_TOKEN_STALE** | Old session/token still carries pre-change rights. | Revocation/invalidation or policy lookup per risk. |
| **UNVERIFIABLE** | Unable to read/verify effective access. | Do not mark VERIFIED; assign owner/case. |
| **ENFORCEMENT_GAP** | PEP fails to block operation despite final Deny decision. | Prioritize fixing enforcement point and check side effects. |

These state names are an **illustrative operational taxonomy**, not a standard PBAC enum.

### Never reuse old cached Permits to work around timeouts

A Permit computed before Mover/Leaver may no longer be valid. If the PDP loses connectivity at 17:01, the application must not grant access using a 16:00 Permit if doing so crosses the resource's **freshness/revocation boundary**.

Common controls include:

1. Action-appropriate policy decision TTLs.
2. Cache keys covering subject, action, resource, tenant, and decision-relevant contexts.
3. Invalidation on lifecycle, grant, resource owner, classification, or policy changes.
4. Binding `policyVersion`/`sourceVersion` and bounding attribute age.
5. Pre-approved behavior when sources are unavailable, avoiding privilege escalation.
6. Effective-access readback after high-risk JML events.

### Time-of-check to time-of-use flaws

**TOCTOU (time-of-check to time-of-use)** happens when a resource changes owner/tenant after a PDP Permit yet before the write commits. For sensitive actions, keep authorization and updates consistent via appropriate transactions or conditional writes.

## 17. End-to-end policy conflict resolution workflow

~~~mermaid
flowchart TD
    A["Detect conflict<br/>CI test / runtime / audit / JML drift"] --> B["Freeze context<br/>subject, action, resource, time"]
    B --> C["Collect policy IDs/versions<br/>rules, combining, guards, owners"]
    C --> D["Collect attributes and sources<br/>sourceVersion, effectiveAt, freshness"]
    D --> E{"Mappings and data<br/>trusted?"}
    E -->|No| X["DATA_CONFLICT/INDETERMINATE<br/>no grant, review"]
    E -->|Yes| F["Identify applicable rules<br/>and intersecting domains"]
    F --> G{"Intentional conflict?"}
    G -->|Yes| H["Verify precedence & hard guards"]
    G -->|No| J["Policy owner fixes rule/target/<br/>combining/exception"]
    J --> H
    H --> K["Unit + contract + JML regression tests"]
    K --> L{"Both decision<br/>and enforcement pass?"}
    L -->|No| J
    L -->|Yes| M["Approve + deploy policy version"]
    M --> N["Read back PEP/PDP and observed access"]
    N --> O{"Converged within limits?"}
    O -->|Yes| P["VERIFIED + audit"]
    O -->|No| Q["PARTIAL_FAILURE<br/>owner, retry, compensation"]
~~~

### Ownership roles during resolution

| Stakeholder | Responsibility |
| --- | --- |
| **Resource owner** | Defines protected actions/resources and required business permissions. |
| **IAM/IGA owner** | Defines lifecycle sources, roles, approvals, desired access, and mappings. |
| **Security policy owner** | Protects hard guards, SoD, tenant isolation, and privilege boundaries. |
| **Application owner** | Ensures PEPs enforce properly across APIs, background jobs, and resource stores. |
| **IdP/SCIM connector owner** | Manages User/Group synchronization and related token/session controls. |
| **Audit/Compliance** | Verifies evidence, exceptions, and regulatory accountability. |

Never allow one team to unilaterally delete a mandatory Deny just because a user ticket says “cannot access”.

## 18. Pseudocode for conflict detection and safe evaluation

### Evaluating a policy set

~~~text
evaluateAccess(request):
    subject = resolveTrustedSubject(request.authn)
    resource = loadTrustedResource(request.resourceId)
    if subject unresolved or resource unresolved:
        return NO_ACCESS_WITH_ERROR

    attributes = resolvePolicyInputs(
        subject, resource, request.context,
        trustedSourcesAndFreshnessRules
    )
    if attributes incomplete or untrusted:
        audit("ATTRIBUTE_INDETERMINATE")
        return NO_ACCESS_WITH_ERROR

    lifecycle = attributes.currentLifecycle
    if lifecycle disallows request.action:
        audit("LIFECYCLE_GUARD_DENY")
        return DENY

    if tenantBoundaryDisallows(subject, resource):
        return DENY
    if mandatorySoDOrAssuranceGuardFails(request, attributes):
        return DENY

    applicable = matchApprovedPolicies(
        request, attributes, currentPolicyVersion
    )
    conflicts = analyzeOverlappingEffectsAndObligations(applicable)
    recordConflictDiagnosticsWithoutSecrets(conflicts)

    decision = combineAccordingToApprovedSemantics(applicable)
    if decision != PERMIT:
        return NO_ACCESS
    if mandatoryObligationsCannotBeEnforced(decision):
        return NO_ACCESS

    return PERMIT_FOR_EXACT_ACTION_AND_RESOURCE
~~~

**Pseudocode is not a standard XACML/Cedar/Rego or vendor implementation.** Handling of Indeterminate, obligation types, and combining algorithms must follow the engine in use. In production, running full conflict diagnostics **on every request** is rarely necessary; most static/overlap analysis runs in CI, while runtime focuses on evaluating approved policies and observing decisions.

### Conflict detector on policy proposals

~~~text
onPolicyProposal(candidatePolicy):
    impacted = findPotentiallyOverlappingPolicies(candidatePolicy)
    witnesses = generateRepresentativeRequests(
        candidatePolicy, impacted,
        lifecycleStates = [PENDING, ACTIVE, SUSPENDED, TERMINATED],
        tenants = representativeCrossTenantCases,
        actions = representativeBusinessAndAdminActions
    )

    for request in witnesses:
        before = evaluateWithCurrentPolicySet(request)
        after = evaluateWithCandidatePolicySet(request)
        if after violates mandatorySecurityInvariants:
            blockReleaseAndOpenReview(request, before, after)
        else if policyEffectsConflictOrChangeUnexpectedly:
            requireOwnerReview(request, before, after)

    publishOnlyAfterApprovalAndRegressionPass()
~~~

In complex policy systems, **finding every intersection** purely by sample tests can be hard or infeasible. Combine structural analysis, symbolic/constraint reasoning where suitable, and representative tests; state coverage limits honestly instead of claiming total absence of conflicts.

## 19. Policy conflict test matrix

Testing must verify both **final decisions** and **actual PEP behavior**, including cases where two rules apply simultaneously and cases with uncertain data.

| ID | Scenario | Expected |
| --- | --- | --- |
| PBAC-C01 | Role Permit and Leaver Deny both apply. | Deny wins per approved hard guard/combining. |
| PBAC-C02 | FinanceReader Permits, yet resource belongs to another tenant. | Deny; zero data leakage. |
| PBAC-C03 | FinanceApprover Permits, yet user self-approves invoice. | Deny per SoD. |
| PBAC-C04 | Read Permitted, yet action is export. | Do not Permit export without separate grant. |
| PBAC-C05 | No rule applies. | Default deny. |
| PBAC-C06 | PIP fails, lifecycle unreadable. | Indeterminate/no access; never auto-Permit. |
| PBAC-C07 | Two policies Permit yet obligations conflict. | Never drop obligations; block/review per policy. |
| PBAC-C08 | First-applicable places broad rule ahead of hard Deny. | Test catches and rejects risky change. |
| PBAC-C09 | Candidate policy switches to permit-overrides. | Must not let hard guards be bypassed. |
| PBAC-C10 | Joiner has account/Group before activation time. | No premature business access. |
| PBAC-C11 | Mover removes `SupportAdmin`, old token retains claim. | Support privileges blocked past allowed window. |
| PBAC-C12 | Mover adds new role without approval/SoD. | Deny unapproved new privilege. |
| PBAC-C13 | Leaver holds unexpired app cookie/PAT. | No unauthorized access; measure residual paths. |
| PBAC-C14 | Stale Joiner retry arrives after Leaver. | Never re-grant entitlements or Permit paths. |
| PBAC-C15 | IdP `department` claim differs from HR source. | Flag attribute conflict; never pick broader Permit. |
| PBAC-C16 | Old policy version active in one application. | Detect version mismatch and contain impact. |
| PBAC-C17 | API PEP fails to enforce central Deny rule. | Test FAILS if unauthorized operation succeeds. |
| PBAC-C18 | Resource changes owner mid-update. | No TOCTOU bypass. |
| PBAC-C19 | Unexpired exception matches resource/action/owner. | Permit if no mandatory guard violated. |
| PBAC-C20 | Expired exception or Leaver user. | Deny; never auto-reactivate. |
| PBAC-C21 | Staging service account calls production. | Deny by workload identity/environment. |
| PBAC-C22 | Admin role present without required JIT/phishing-resistant MFA. | No Permit for privileged action. |
| PBAC-C23 | Batch API includes one cross-tenant resource. | Per-object authorization not skipped. |
| PBAC-C24 | PDP times out, break-glass unapproved. | Action not executed. |

### Given–When–Then

~~~gherkin
Feature: PBAC conflict resolution protects identity lifecycle

  Scenario: Leaver denial overrides a stale role grant
    Given a FinanceReader identity has an old valid app session
    And an authoritative Leaver event is effective
    And the role policy would otherwise permit report.read
    When the user requests a protected report
    Then the final access decision is Deny
    And the PEP does not return protected report data

  Scenario: SoD denial wins over finance approval role
    Given a user has FinanceApprover
    And the invoice was created by that user
    When the user requests invoice.approve
    Then the effective decision is Deny
    And the invoice status remains unchanged

  Scenario: Missing tenant data cannot become a permit
    Given the Resource PIP cannot verify resource tenant
    When a user requests a confidential resource
    Then no protected action is performed
    And the evaluation failure is audited distinctly
~~~

### Verifying real side effects

An HTTP 403 status does not prove an operation was blocked **before side effects occurred**. For update/delete/approve, read back resource state. For export/read, confirm no sensitive data leaked. For tokens/sessions, test actual access paths in authorized test environments.

## 20. Auditing, explainability, and conflict metrics

### What should a decision record contain?

| Attribute | Purpose |
| --- | --- |
| Decision ID, correlation ID | Link request across PDP, PEP, and IAM events. |
| Identity/subject, issuer, tenant | Prevent mistaking users or namespaces. |
| Action/resource reference | Identify exact decision scope. |
| Policy IDs, versions, combining algorithm | Explain why Permit/Deny was chosen. |
| Applicable rule IDs/effects | Trace concurrently matching Permit and Deny rules. |
| Attribute sources, versions, freshness | Detect conflicting/stale source data. |
| JML event, `effectiveAt`, `sourceVersion` | Prove timely processing. |
| Final decision, reason code | Distinguish intentional conflict, errors, and default deny. |
| Enforcement outcome, `verifiedAt` | Prove the PEP actually blocked/allowed accurately. |
| Exception/approval/owner | Audit time-bounded exception privileges. |

Internal audit JSON example:

~~~json
{
  "eventType": "PBAC_POLICY_CONFLICT_EVALUATED",
  "decisionId": "dec-pbac-3301",
  "identityId": "ID-LAN-2041",
  "action": "report.read",
  "resourceRef": "REPORT-105",
  "policyVersion": "pbac-v18",
  "applicablePolicies": [
    { "id": "finance-reader-grant", "effect": "Permit" },
    { "id": "leaver-hard-guard", "effect": "Deny" }
  ],
  "combiningSemantics": "deny-overrides",
  "lifecycleState": "TERMINATED",
  "sourceVersion": 83,
  "finalDecision": "Deny",
  "enforcement": "BLOCKED_VERIFIED",
  "evaluatedAt": "2026-12-01T17:01:00+07:00",
  "correlationId": "leaver-2041-v83"
}
~~~

This is an **illustrative schema**, not a PBAC/XACML/OIDC/SCIM standard. Never log passwords, session cookies, full ID/access/refresh tokens, MFA seeds, private keys, or unnecessary sensitive data. Restrict log access and set appropriate retention policies.

### Operational metrics

| Metric | What to evaluate |
| --- | --- |
| **Permit/Deny conflict count** | Intentional vs. unintended conflicts by action/resource. |
| **High-risk conflict rate** | Ratio of conflicts involving Leaver, SoD, tenant, or admin rights. |
| **Indeterminate rate** | Extent of missing or failing attribute/policy sources. |
| **Policy version drift** | How many PDPs/PEPs still run outdated policies. |
| **Attribute conflict incidents** | Frequency of HR/IdP/app disagreeing on equivalent fields. |
| **Unauthorized Permit incidents** | Requests that should Deny yet succeed in the application. |
| **Unexpected Deny incidents** | New policies blocking legitimate users or business flows. |
| **Residual access after Leaver** | Sessions/tokens/roles still usable past termination time. |
| **Exception expiry violations** | Exception privileges remaining active past `EndAt`. |
| **Mean time to resolve conflict** | Delay from detection to verified remediation. |
| **Conflict regression coverage** | Proportion of overlapping domains covered by automated tests. |

Never set **zero conflicts** as the sole target: a hard Deny firing alongside a business Permit may reflect sound defensive design. The goal is **no uncontrolled conflicts leading to faulty decisions or enforcement**.

## 21. Governing policy changes to prevent new conflicts

Every policy change can impact multiple teams, tenants, and applications. Treat policies as artifacts with **owners, versions, reviews, and rollbacks**.

### Recommended change workflow

1. **Identify policy:** name, purpose, action/resource scope, owner, and data sources.
2. **Define expected outcomes:** clarify Permit criteria, Deny criteria, and mandatory guards.
3. **Compare with active policies:** detect overlaps, shadowing, data-ownership conflicts, and widened permissions.
4. **Run conflict tests:** inactive Joiner, Mover role removal, Leaver stale tokens, cross-tenant, SoD, and PDP outages.
5. **Review exceptions and precedence:** never introduce wildcard Permits or permit-overrides that weaken hard guards.
6. **Approve by authorized owners:** Resource owner, IAM, and Security by risk level.
7. **Deploy with versioning:** verify policy versions across PDPs/PEPs/related apps.
8. **Observe post-release:** monitor Permit/Deny distribution, Indeterminate errors, and real access.
9. **Controlled rollback:** avoid inadvertently restoring older policies that permitted access barred by recent JML changes.
10. **Periodic reconciliation:** detect drift from SCIM, local roles, tokens/sessions, and lingering exceptions.

### When must a release be halted?

Block deployment when tests show **a Leaver user receiving Permit**, **cross-tenant access**, **SoD bypass**, **admin actions lacking approval/assurance**, or **PEPs executing actions after Deny**. Cases with insufficient data or unverifiable paths must be explicitly risk-classified with owners, never reported as false PASSes.

## 22. Practical scenarios

### Scenario A — Contradictory policies post-Leaver

**Context:** `FinanceReader` Permits `report.read`. Leaver policy Denies all business reads. The application still sees `FinanceReader` inside an old JWT.

**Question:** What else is needed beyond configuring `deny-overrides`?

**Hint:** Verify the API/PEP enforces the lifecycle guard, tokens/sessions are controlled, roles/Groups are removed via SCIM, and actual access is blocked within SLA bounds. Accurate rule order in a central PDP achieves nothing if the app skips calling the PDP.

### Scenario B — Permit-overrides breaks SoD

**Context:** An engineer picks `permit-overrides` to cut “insufficient permission” tickets. An employee is both `FinanceApprover` and invoice creator, yet the system returns Permit.

**Question:** Where is the bug?

**Hint:** Combining semantics are incompatible with a hard SoD Deny. Redesign the policy set/mandatory guards, add intersecting tests, and require Security review.

### Scenario C — Mover retains both old and new Groups

**Context:** Lan moves from Support to Finance. IdP Group `FinanceReader` was added, yet SaaS Group `SupportAdmin` wasn't removed because a connector timed out.

**Question:** Is this a rule conflict or provisioning drift?

**Hint:** Primarily **provisioning drift** between desired and observed state; it can produce unauthorized Permits. Perform target readback, strip old permissions, check caches/tokens, and retry idempotently with `sourceVersion`.

### Scenario D — Conflicting source attributes

**Context:** HR confirms `department=FINANCE` effective 09:00. An IdP token issued at 08:00 still says `department=SUPPORT`; the API relies solely on token claims.

**Question:** Which attribute should win?

**Hint:** Apply policy-defined field ownership and freshness; never default to whichever value grants broader access. You may need to query live IAM/PIP, invalidate caches/tokens, or deny sensitive actions when data is insufficient.

### Scenario E — First-applicable shadows a hard guard

**Context:** An initial rule Permitting `department=IT` sits ahead of a rule Denying `production.delete` without JIT approval.

**Question:** What effect does rule ordering have?

**Hint:** Under `first-applicable`, order alters outcomes. Avoid letting critical guards be shadowed; test the combination of IT department plus missing approval, and version rule ordering.

### Scenario F — Break-glass during PDP outage

**Context:** Production incident: PDP times out. Someone proposes allowing all admin APIs whenever the PDP is unresponsive.

**Question:** What is the safe alternative?

**Hint:** Never use Permit All. Build a narrow break-glass workflow with pre-approved identities, strong authentication, expiration, minimal required actions, and independent auditing.

### Scenario G — Right policy, yet HTTP 403 arrives too late

**Context:** An API deletes a document first, then checks the PEP and returns 403.

**Question:** Can the policy conflict test be marked PASS?

**Hint:** No. Enforcement failed. Enforce checks before side effects, handle transactions/TOCTOU, and verify datastore state in tests.

### Scenario H — Rehire reuses an old exception

**Context:** An employee left and is later rehired into a different role. An export exception approved during their previous tenure still sits in the policy store.

**Question:** Should the exception reactivate automatically?

**Hint:** No. Recompute approvals, roles, resources, and expirations for the new role; historical grants never automatically become current authorization.

## 23. Self-check questions

**1. Is a policy conflict always a design flaw requiring deleting one of the rules?**

No. A role-based Permit and a Leaver/SoD hard Deny can **intentionally** apply together as protective layers. What matters is proper combining and enforcement.

**2. Does overlap between two Permit rules necessarily cause a conflict?**

No. It may be benign redundancy or intentional overlap; examine targets, conditions, and obligations.

**3. How does NotApplicable differ from Indeterminate?**

NotApplicable means no rule applies; Indeterminate means reliable evaluation failed due to missing data/errors. Neither should ever automatically convert to Permit.

**4. When is `deny-overrides` usually appropriate?**

When a policy set must protect hard Denies such as Leaver, SoD, and tenant isolation; still verify exact engine semantics for error states.

**5. Why can `first-applicable` be dangerous?**

A broad Permit running earlier can shadow a specific Deny; reordering rules alters permissions.

**6. If HR and IdP supply conflicting `department` values, should the newer timestamp win?**

Not automatically. Rely on field ownership, `sourceVersion`, `effectiveAt`, freshness, and trusted mappings.

**7. Once SCIM removes a Group after Mover, will every API automatically Deny old rights immediately?**

Not by default. Apps may have local roles, caches, or stale tokens; check effective access and convergence latency.

**8. A Leaver is blocked from new IdP logins yet keeps an app session. Is a central Deny policy enough?**

Not if the app PEP fails to check or doesn't receive revocation events. Verify actual execution paths and live sessions/tokens.

**9. What must be governed on a policy exception?**

Subject, action, resource, scope, owner/approval, expiration, non-overridable guards, and audit evidence.

**10. Can stale Permit caches be used indefinitely when the PDP loses connectivity?**

No. Enforce TTLs, versioning, invalidation, risk-based fail-closed rules, and dedicated approved break-glass paths.

**11. Why must tests inspect the database after receiving a 403 response?**

Because the API might have caused side effects prior to refusing; policies only matter when the PEP blocks the real action.

**12. When a new policy accidentally blocks legitimate users, should you remove all Denies for a quick fix?**

No. Classify false denies, inspect source data/rules/combining, apply narrow fixes, and run regressions to avoid opening unintended privileges.

## Key takeaways

- **Policy conflicts in PBAC** arise when rules affecting the same request yield incompatible effects or obligations; distinguish **overlap, redundancy, policy gaps, attribute conflicts, and provisioning drift**.
- **Permit/Deny, NotApplicable, and Indeterminate** must be interpreted properly; **default deny** and error controls prevent granting access without grounds.
- **Deny-overrides, permit-overrides, first-applicable, only-one-applicable, and hard guards** carry distinct semantics; pick according to policy intent and test thoroughly rather than applying mechanically.
- **Joiners** may be pre-provisioned without early business access; **Movers** must lose old rights and gain approved new ones; **Leavers** must be blocked despite lingering tokens/sessions.
- **IdP/SSO, SCIM, RBAC/ABAC, PAM, PDP/PIP, and PEP** own different duties. A Deny decision protects the system only when applications enforce it at the resource.
- **Authoritative attribute sources, `sourceVersion`/`effectiveAt`, cache freshness, and policy versions** resolve conflicts accurately and prevent stale events from re-granting permissions.
- **Intersecting-domain testing, auditing, effective-access readback, exception governance, and residual access measurement** support evidence-based conflict resolution and curb residual access across the entire identity lifecycle.
