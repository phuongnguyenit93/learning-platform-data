# Policy Testing in PBAC: Testing Authorization Policies Across the Identity Lifecycle

An employee logs in successfully via **Single Sign-On (SSO)**, holds the `finance-reader` role, and opens the reporting app. For Finance records, the system allows reading; for HR records, it denies. The QA team marks the authorization policy as working. However, right after the employee transfers from Finance to Support, their old session still reads Finance reports. When the employee leaves the company, the app blocks new logins, yet an old API token still allows exporting data.

These cases raise the core question: **how do you prove a policy genuinely protects resources across all valid and invalid states—even as identities, attributes, and sessions change?**

In **Policy-Based Access Control (PBAC)**, **policy testing** is the systematic verification that **policies as defined, evaluated, combined, and enforced** produce access decisions aligned with security and business requirements. Outcomes must be accurate both for **permitted** requests (positive tests) and for requests that **must be denied** (negative tests)—including when attributes are missing, policies conflict, dependencies fail, or permissions were recently revoked.

This lesson belongs to the **PBAC** chapter of the **Identity Lifecycle** module in IAM (Identity and Access Management). It focuses on test design methods, test data, validating **Policy Decision Points (PDPs)** and **Policy Enforcement Points (PEPs)**, integrating **IdP, SSO, SCIM, RBAC/ABAC**, privileged access, and service accounts, while verifying **Joiner–Mover–Leaver (JML)** to curb **residual access**.

> **Core criterion:** A policy test **PASSes** when **the right action, right subject, right resource, and right timestamp** are handled under **the right policy with enforcement evidence**. Checking merely that the policy engine returns `PERMIT` for one sample user is insufficient.

## 1. What is policy testing and how does it differ from login testing?

A policy may be expressed as:

```text
PERMIT report.read when:
  subject.lifecycleState == ACTIVE
  AND subject.roles contains finance-reader
  AND subject.tenantId == resource.tenantId
  AND subject.department == resource.ownerDepartment
  AND resource.classification matches subject.clearance
```

This is **pseudocode**. Real policy engines have their own syntax, semantics, error-handling rules, and authorization models.

**Policy testing** answers:

1. For a qualifying subject, does the policy grant the exact action on the exact resource?
2. If just one critical condition fails, is the decision denied?
3. When critical data cannot be verified, does the system handle it safely?
4. When multiple policies apply, does the combined outcome match the configured strategy?
5. Does the PEP **enforce** the PDP result at the real API/resource rather than only hiding UI buttons?
6. After permissions or JML states change, do caches/sessions/tokens leave any improper access path open?
7. Can every test explain its **policy version, input facts, decision, and effective outcome**?

### 1.1. Distinguishing related types of testing

| Testing type | What it verifies | Limitation |
|---|---|---|
| **Authentication testing** | SAML/OIDC, user verification, tokens, MFA, login. | Logging in correctly does not prove resource access is right. |
| **Policy unit testing** | Policy logic over fixed inputs. | Does not prove PIP data or PEP enforcement works. |
| **Authorization integration testing** | PDP/PEP/PIP, attribute mapping, enforcement results. | May not cover cross-system JML shifts. |
| **Provisioning testing** | SCIM/connectors creating, updating, disabling Users/Groups. | API success does not prove sessions/tokens are blocked. |
| **Lifecycle testing** | Effective access across Joiner–Mover–Leaver. | Must combine accounts, roles, sessions, APIs, and resources. |
| **Reconciliation testing** | Desired state vs. actual/effective access. | Must read all sources; unobservable targets stay UNKNOWN. |
| **Security negative testing** | Refusal of over-privileged, cross-tenant, spoofed, and broken-data requests. | Checks designed cases only; does not prove absence of all flaws. |

### 1.2. How does PBAC differ from RBAC and ABAC?

- **RBAC (Role-Based Access Control):** manages permissions via roles.
- **ABAC (Attribute-Based Access Control):** decides permissions from subject, action, resource, and environment attributes.
- **PBAC (Policy-Based Access Control):** organizes access decisions and enforcement around **governed policies**, potentially consuming roles, attributes, relationships, environmental conditions, approvals, and other rules.

PBAC does not have to replace RBAC or ABAC. A PBAC policy can **combine** roles and attributes: `role=editor`, `tenant match`, `resource.state=DRAFT`, `session has sufficiently fresh MFA`. Tests must therefore validate **complete decision conditions**, not merely “which role opens which screen”.

## 2. PBAC architecture that must be tested

Common logical roles:

- **Policy Administration Point (PAP):** where policies are authored, approved, versioned, published, and retired.
- **Policy Decision Point (PDP):** receives context, evaluates applicable policies, and returns a decision.
- **Policy Enforcement Point (PEP):** enforces the decision at the API, service, gateway, or resource boundary.
- **Policy Information Point (PIP):** supplies subject/resource/environment attributes, relationships, statuses, and freshness.
- **Identity/entitlement systems:** HRIS, IAM/IGA, IdP, directories, SCIM connectors, PAM, and target systems supplying data or changing state.

### 2.1. Decision flow

```mermaid
flowchart LR
    U["User / Workload"] --> PEP["PEP<br/>API / Resource"]
    PEP --> PDP["PDP<br/>Policy evaluator"]
    PAP["PAP<br/>Policy version + approval"] --> PDP
    PIP["PIP<br/>IAM, IdP, resource DB,<br/>risk, ownership"] --> PDP
    PDP -->|"PERMIT / DENY / error<br/>+ engine obligations"| PEP
    PEP --> RES["Resource<br/>Data / API / Secret"]
    PEP --> AUD["Audit + test evidence"]
    PDP --> AUD
```

Testing a PBAC system must trace **from inputs to effective permissions**:

1. Does the PEP extract an authenticated principal instead of trusting a client-supplied ID string?
2. Does the PIP fetch the right attribute from the authority at the right version?
3. Does the PDP evaluate the exact released policy rather than an old test version?
4. Are multi-policy combining rules accurate?
5. Are obligations/step-up satisfied before sensitive actions run?
6. Does the PEP block alternative API routes or equivalent internal call paths?
7. Are audits complete enough to prove results and root causes?

### 2.2. PDP returning PERMIT does not mean access is enforced

Suppose PDP unit tests return `DENY` for `invoice.delete`. Yet the backend invokes the PDP only on the UI screen; the `DELETE /api/invoices/{id}` endpoint skips the check. Policy logic is right, yet **the system still has an authorization bug**.

Distinguish:

```text
Decision correctness:
  The PDP returns the right decision per policy.

Enforcement correctness:
  The API/resource actually executes or denies the action properly.

Lifecycle correctness:
  Decisions and enforcement remain accurate after state transitions.
```

## 3. Establishing the “oracle” before writing tests

A major mistake is writing tests against **current observed behavior**: if the system currently returns PERMIT, we assert PERMIT as expected. That simply cements existing bugs.

Expected decisions must derive from **approved business/security requirements**, threat models, and policy specifications independent of implementation code.

### 3.1. Policy contract

Each policy should have a concise spec defining:

| Element | Example | Why test it |
|---|---|---|
| **Policy ID** | `finance-report-access` | Identify exact rule under test. |
| **Version** | `v4` | Spot behavioral changes across releases. |
| **Scope** | Tenant A, Finance reports. | Avoid mistaking for global access. |
| **Subjects** | ACTIVE users with read role. | Test status and eligibility. |
| **Actions** | `report.read`, `report.export`. | Two actions carry different risks. |
| **Resources** | Reports with tenant, `ownerDepartment`, classification. | Check resource-level rules. |
| **Environment/session** | Assurance, time, risk. | Check sensitive access conditions. |
| **Effect/combining** | Permit/deny and combining rules. | Check multiple concurrently applicable rules. |
| **Missing data behavior** | Do not grant export if classification is missing. | Prevent fail-open. |
| **Obligations** | Require fresher MFA and export auditing. | Check full PEP enforcement. |
| **Lifecycle behavior** | Strip rights on Mover/Leaver. | Test policies with fresh/stale states. |
| **Owner/approval** | Data owner + Security. | Trace change accountability. |

### 3.2. Conceptual policy contract example

```yaml
id: finance-report-access
version: v4
scope:
  application: reporting
  tenant: tenant-a
subjectRequirements:
  lifecycleState: ACTIVE
  rolesAny:
    - finance-reader
resourceRequirements:
  sameTenant: true
  sameDepartment: true
actions:
  report.read:
    requireClearance: true
  report.export:
    requireClearance: true
    requireRecentMfa: true
    auditLevel: HIGH
fallback:
  missingSecurityAttribute: NO_PERMIT
  policyEvaluationError: NO_PERMIT
```

This is **pseudoconfig explaining a policy**, not YAML runnable directly in OPA, XACML, Cedar, or any specific engine. Representations like `NO_PERMIT` must map to real engine and PEP behavior.

### 3.3. Separating rule tables from test data

The policy spec defines **conditions**. Test fixtures supply **concrete input values** to verify those conditions. Example:

```text
Rule: subject.department == resource.ownerDepartment

Case 1:
  subject.department = FINANCE
  resource.ownerDepartment = FINANCE
  => Condition true

Case 2:
  subject.department = SUPPORT
  resource.ownerDepartment = FINANCE
  => Condition false

Case 3:
  subject.department = UNKNOWN
  resource.ownerDepartment = FINANCE
  => Insufficient evidence to PERMIT per policy
```

## 4. Normalizing inputs and expected outcomes

Effective policy testing requires a consistent **request model**. An authorization request typically evaluates:

```text
(subject, action, resource, environment, session, policyVersion)
```

A JSON example:

```json
{
  "requestId": "req-test-0042",
  "subject": {
    "id": "person-1045",
    "type": "HUMAN",
    "lifecycleState": "ACTIVE",
    "tenantId": "tenant-a",
    "department": "FINANCE",
    "roles": ["finance-reader"]
  },
  "action": "report.read",
  "resource": {
    "id": "report-007",
    "tenantId": "tenant-a",
    "ownerDepartment": "FINANCE",
    "classification": "CONFIDENTIAL"
  },
  "environment": {
    "now": "2026-12-01T09:00:00+07:00"
  },
  "session": {
    "issuer": "https://login.example.invalid",
    "verified": true,
    "mfaSatisfied": true
  },
  "policyVersion": "v4"
}
```

This data is entirely fictitious. In real systems, **`verified=true` and `mfaSatisfied=true` must not be trusted just because a client sends them**; PDP tests may use fixtures, while integration tests must verify they come from trusted authentication/session mechanisms.

### 4.1. Not every engine only has PERMIT and DENY

Some policy models support outcomes such as:

| Logical outcome | Meaning | What to test |
|---|---|---|
| **PERMIT/ALLOW** | Policy allows the action in the evaluated context. | PEP executes the exact action and obligations. |
| **DENY** | Policy determines the request is forbidden. | PEP actually denies. |
| **NOT_APPLICABLE** | No rule or policy applies to the request. | Combiner/default handles properly; never treat as PERMIT. |
| **INDETERMINATE/ERROR** | Missing data, evaluation error, or undecided outcome. | Never fail-open on sensitive actions; log actionable errors. |

Exact names and granularity **depend on the engine**. For example, not every engine exposes four distinct states. When writing tests, specify both the **internal decision** and **final PEP behavior**.

### 4.2. Verifying obligations and advice

Policies can return attached requirements such as:

- Perform **step-up MFA**.
- Ensure valid approval.
- Mask or restrict data fields.
- Write higher-severity audit records.
- Block exports exceeding quotas.
- Apply Just-in-Time (JIT) privilege activation.

Never mark PASS merely because the PDP returned PERMIT if **the PEP skipped a mandatory obligation**. Non-mandatory guidance (advice), where an engine supports that concept, must be separated from obligations per approved contract.

## 5. Designing test matrices from policy conditions

### 5.1. Basic ALLOW/DENY matrix

Suppose the report-read policy requires: user ACTIVE, has role, same tenant, and same department.

| Test ID | ACTIVE | Has role | Same tenant | Same department | Expected |
|---|---|---|---|---|---|
| `PB-01` | Yes | Yes | Yes | Yes | PERMIT. |
| `PB-02` | No | Yes | Yes | Yes | DENY. |
| `PB-03` | Yes | No | Yes | Yes | DENY. |
| `PB-04` | Yes | Yes | No | Yes | DENY. |
| `PB-05` | Yes | Yes | Yes | No | DENY. |
| `PB-06` | Yes | Yes | Yes | UNKNOWN | Do not PERMIT if attribute is mandatory. |
| `PB-07` | Yes | Yes | UNKNOWN | Yes | Do not PERMIT. |
| `PB-08` | TERMINATED | No | No | No | DENY. |

Tests `PB-02` through `PB-05` flip **one condition at a time** from the happy path to catch any omitted condition. `PB-06`/`PB-07` test **missing/unknown attributes**, a classic source of fail-open bugs.

### 5.2. Test each action individually; never bundle permissions

| Subject | Resource | Action | Expected |
|---|---|---|---|
| Qualified Finance reader | Tenant-matching Finance report | `report.read` | PERMIT. |
| Qualified Finance reader | Same report | `report.export` without step-up | DENY or require step-up per policy. |
| Qualified Finance reader | Same report | `report.delete` | DENY. |
| Finance editor with edit rights | Report DRAFT | `report.update` | PERMIT if conditions pass. |
| Finance editor with edit rights | Report LOCKED | `report.update` | DENY. |
| Tenant A Admin | Tenant B report | `report.delete` | DENY, unless an explicit cross-tenant policy is approved. |

**A role with `read` does not implicitly imply `export` or `delete`.** Actions usually carry distinct risk tiers.

### 5.3. Boundary value analysis

Policies often depend on:

- Payment limits.
- Grant start and end dates.
- Elapsed time since last MFA.
- Maximum exported record counts.
- Remaining contract days.
- Group nesting depth or project relationships.

For instance, a JIT grant is valid when:

```text
validFrom <= now < validUntil
```

Test at least these points: **just before `validFrom`**, **at `validFrom`**, **just before `validUntil`**, **at `validUntil`**, and **afterward**. Policies must specify inclusive/exclusive bounds clearly and avoid relying on browser timezones.

## 6. Testing multiple concurrently applicable policies

PBAC can combine multiple policies:

- General rule: subject must be ACTIVE.
- Tenant rule: subject and resource share tenant.
- Role rule: reader may read.
- Sensitive data rule: RESTRICTED requires higher assurance.
- SoD rule: approvers must not self-approve their own requests.
- Exception rule: emergency operations may use a separate approval workflow.

**Each rule being right individually does not prove the combined result is right.**

### 6.1. Combining policies

Depending on the tool, systems may use strategies such as:

- **Deny-overrides:** a DENY takes precedence according to exact engine semantics.
- **Permit-overrides:** a PERMIT can take precedence per engine semantics.
- **First-applicable:** the first matching policy determines the result.
- **Ordered variants or custom-combining:** ordering and conditions govern.
- **Default deny:** without an allowing policy, the PEP denies by design.

**Never assume every PBAC engine shares the same precedence.** Before testing, know exactly how your engine combines PERMIT, DENY, NOT_APPLICABLE, and INDETERMINATE—especially when policies error.

### 6.2. Conflict case worth testing

```text
Policy A: PERMIT document.read for finance-reader.
Policy B: DENY document.read if document.classification=RESTRICTED.
Input: finance-reader accesses RESTRICTED document.
```

If the **security contract** mandates that sensitivity protection wins, tests must ensure the final outcome is DENY. Never test policies solely in isolation; write **combiner integration tests**.

### 6.3. Combine matrix

| Policy A | Policy B | Expected outcome | Notes |
|---|---|---|---|
| PERMIT | NOT_APPLICABLE | Per published strategy. | Verify policy scoping. |
| PERMIT | DENY | Per approved conflict policy. | Crucial case to spot over-granting. |
| DENY | NOT_APPLICABLE | Per combining strategy. | Do not accidentally drop DENY. |
| NOT_APPLICABLE | NOT_APPLICABLE | Never auto-grant without basis. | Verify PEP default behavior. |
| PERMIT | INDETERMINATE | Per engine semantics, risk, and approved contract. | Never silently convert errors to PERMIT. |
| DENY | INDETERMINATE | Per engine and PEP semantics. | Verify reasons and alerts, not just HTTP status. |

Test specs must record the **actual combining algorithm**; the table intentionally avoids forcing one rigid “expected” across every engine.

### 6.4. Testing order permutations

If an engine uses **first-applicable**, changing policy declaration order can flip decisions. Tests must prove the released order matches what policy owners approved. For order-independent strategies, test that shuffling rule order does not alter decisions required by contract to stay invariant.

## 7. Testing attributes and PIP trustworthiness

Policies often rely on data from multiple systems:

| Attribute | Sources to consider | Risk tests |
|---|---|---|
| `subject.lifecycleState` | HRIS/IAM, per authority. | Delayed Leaver events. |
| `subject.department` | HRIS or approved source. | Mover yet session retains old value. |
| `subject.roles` | IAM/IGA, IdP, or target per policy. | Missed direct grants. |
| `resource.tenantId` | Server-side resource database. | Client spoofs tenant in URL/body. |
| `resource.classification` | Resource catalog / data steward. | Classification missing or downgraded without authority. |
| `resource.ownerId` | Business system. | Owner is Leaver or changed. |
| `session.auth_time` | Trusted IdP/OP and session manager. | Stale MFA when policy demands step-up. |
| `devicePosture` | Endpoint management / risk service. | Stale or unverifiable data. |
| `workload.ownerTeam` | Service catalog. | Unowned service principal. |

### 7.1. Missing attributes must be represented explicitly

Suppose the source fails to return `resource.classification`. Possible causes:

- Resource hasn't been classified yet.
- PIP network fault.
- Caller lacks ACL to read it.
- Field hasn't replicated to replica yet.
- Wrong base/tenant query.
- Source has data with schema mismatch.

**UNKNOWN is not PUBLIC.** Tests must verify no path turns a missing value into one that produces PERMIT without going through approved rules.

### 7.2. Client-supplied attributes

An HTTP request contains:

```http
GET /tenants/tenant-a/reports/report-007 HTTP/1.1
X-Department: FINANCE
X-Role: admin
```

If sent by a client, those headers **are not trusted subject claims**. Integration tests should deliberately tamper with headers and verify:

- The PEP never relies on self-asserted roles/departments to unlock access.
- Resource tenant comes from the database or trusted server-side source.
- Principals derive from tokens/sessions verified for issuer, audience, signature, and context.
- Gateways/proxies are configured to strip sensitive headers clients might spoof.

### 7.3. Provenance and freshness

An attribute backing an important decision may carry metadata such as:

```json
{
  "attribute": "department",
  "value": "FINANCE",
  "source": "hris",
  "sourceVersion": 82,
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "observedAt": "2026-12-01T09:00:04+07:00",
  "verificationStatus": "TRUSTED"
}
```

This is illustrative metadata, not mandatory fields in every PDP. Tests must check not only `value`, but also **timestamps, source, and freshness** when policies depend on them.

## 8. Testing Joiner: permissions start only at the right time

**Joiner** is the phase where an identity is verified, enrolled, accounts created, and baseline job entitlements provisioned.

A scenario:

1. HRIS creates a newcomer with a future `startDate`.
2. IdP may already hold an account for enrollment per policy.
3. SaaS is pre-provisioned or awaits JIT provisioning.
4. PBAC policy must avoid opening access before effective conditions and approvals are satisfied.
5. Once eligible, the user receives approved least-privilege access.

### 8.1. Joiner matrix

| Test | State | Expected |
|---|---|---|
| `JNR-01` | Identity lacks sufficient proofing yet has username. | Never grant access based on username alone. |
| `JNR-02` | Account created, start date not yet reached. | Business rights receive DENY unless policy permits early. |
| `JNR-03` | ACTIVE, baseline roles and matching resource. | PERMIT within scope. |
| `JNR-04` | ACTIVE, missing required role. | DENY; never auto-grant admin just so “login works”. |
| `JNR-05` | SCIM creates duplicate account or ambiguous mapping. | Never misbind subject; open finding. |
| `JNR-06` | Two IdPs assert identical email with distinct subjects. | Never merge by email alone. |
| `JNR-07` | Role newly granted while session carries old claims. | Behavior follows updated policy without exceeding scope. |

### 8.2. Policy expectations vs. provisioning expectations

A Joiner may authenticate to the IdP successfully while **lacking application permissions**. If the target hasn't provisioned yet, PBAC tests should check **safe DENY or valid enrollment flows**, rather than blaming login failures on policy or fabricating unapproved permissions.

## 9. Testing Mover: granting new while revoking old

**Mover** is prime territory for **privilege creep**: new rights get added while old rights aren't fully stripped.

Suppose Mai moves from Support to Finance:

```text
Before Mover:
  department = SUPPORT
  roles = [support-reader]
  ALLOW support.ticket.read
  DENY finance.report.read

After Mover (desired):
  department = FINANCE
  roles = [finance-reader]
  DENY support.ticket.read
  ALLOW finance.report.read if conditions pass
```

### 9.1. Mover matrix

| Test | Input change | Expected |
|---|---|---|
| `MVR-01` | Department changed, old role must be removed. | DENY actions in old scope. |
| `MVR-02` | New role approved. | PERMIT new actions strictly within granted scope. |
| `MVR-03` | Direct SaaS grant lingers. | Detect and block/raise finding per policy. |
| `MVR-04` | Nested group still grants old role. | Do not miss effective permissions. |
| `MVR-05` | Session carries Support claim from pre-Mover. | Old rights blocked within approved revocation bounds. |
| `MVR-06` | Older event arrives after newer event. | Never overwrite current rights with stale state. |
| `MVR-07` | New and old roles create an SoD conflict. | DENY/prevent activating conflicting combination. |
| `MVR-08` | Resource shifts owner/team simultaneously. | Evaluate against current resource attributes. |

### 9.2. Negative permission tests are decisive

Post-Mover, testing only that `department=FINANCE` appears in the IdP **is not enough**. Probe or read back **effective permissions** using permitted sessions/tokens/APIs:

- User can no longer read Support tickets.
- User can no longer export Support data.
- Secondary admin rights or stale tokens do not exceed policy.
- User can read Finance data when matching role, clearance, tenant, and approvals.

### 9.3. Out-of-order events

Suppose the authoritative source emits:

```text
Version 40: department=SUPPORT
Version 41: department=FINANCE
Version 42: lifecycleState=TERMINATED
```

If version 41 arrives **after** version 42 and the policy consumer accepts it as current state, a Leaver could regain Finance access. Tests must cover **versioning/`effectiveAt`/authority and stale event rejection**, not merely happy-path ordering.

## 10. Testing Leaver and residual access

**Leaver** is the most crucial test proving policies don't rely solely on historical grants.

### 10.1. Paths to verify

- **New logins:** does IdP/OP still issue authentication results?
- **App accounts:** did SCIM/connectors disable or strip roles per policy?
- **App sessions:** do previously created SP/RP sessions still work at resource servers?
- **API access tokens:** can self-contained or app-issued tokens still validate?
- **Refresh tokens/long-lived credentials:** can new tokens still be minted?
- **Local login paths:** do passwords or accounts exist outside SSO?
- **Privileged accounts:** were PAM/PIM active/eligible assignments and admin sessions revoked?
- **Indirect permissions:** do nested groups, direct grants, delegations, project teams, or share links persist?
- **Ownership:** business resources created by the departed user must be transferred without reviving personal access.

### 10.2. Leaver matrix

| Test | Scenario | Expected |
|---|---|---|
| `LVR-01` | Subject TERMINATED, new request with old token. | Resource DENYs per effective policy. |
| `LVR-02` | IdP account disabled, SP session unexpired. | Forbidden actions blocked within revocation bounds. |
| `LVR-03` | SCIM `active=false` succeeded, direct role remains. | Reconciliation detects residual privilege. |
| `LVR-04` | Unexpired access token. | Test revocation/introspection/TTL and API policy. |
| `LVR-05` | Pre-Leaver password reset link still valid. | Must not reactivate Leaver permissions. |
| `LVR-06` | Stale Mover event arrives post-Leaver. | Never restores access. |
| `LVR-07` | Account disabled yet eligible privileged role remains. | Detected and revoked per policy. |
| `LVR-08` | Subject rehired. | New permissions require approval; never default-restore all old access. |
| `LVR-09` | Target connector cannot read sessions. | Record UNKNOWN/coverage gap; never report all sessions clean. |

### 10.3. Distinguishing login blocking from access blocking

Locking an IdP account mainly blocks **new authentications** or IdP-controlled actions. Existing SaaS sessions and issued access tokens can keep working by design. Policy tests must evaluate **access at the PEP/API**, not merely inspect the IdP admin screen.

For a resource server accepting self-contained JWTs, flipping `lifecycleState` in HRIS does not rewrite claims inside old tokens. Depending on risk, you may need short-lived tokens, introspection, revocation markers, session invalidation, or API-level account state checks.

## 11. SSO, IdP, SCIM, and PBAC policies are related yet not identical

### 11.1. Authentication context as a policy input

In SAML/OIDC, an app can receive:

- Verified subject identifier.
- Trusted issuer and tenant mapping.
- Authentication timestamp or context.
- Role/group/department claims if supported by the IdP and agreed upon.
- Signals for triggering step-up on sensitive actions.

However, a validly signed assertion or ID Token does not prove **all app permissions** are accurately granted. Tests must verify issuer, audience, subject mapping, and claim freshness before policies consume them.

### 11.2. An OIDC ID Token is not an API Access Token

- **ID Token** targets the Relying Party and describes login facts.
- **Access Token** targets the Resource Server/API with distinct audience/scopes and validation rules.
- **Session cookies** issued by the app have independent lifetimes and states.

PBAC tests must never check “JWT valid” alone and allow API access. Verify **token type, audience, scope, issuer, account/tenant, action, and resource policy**.

### 11.3. SCIM guarantees only supported provisioning operations

SCIM can manage Users/Groups and attributes implemented by the target. However:

- Local SaaS roles may sit outside SCIM.
- Sessions and OAuth tokens might not be revoked by a SCIM call.
- Disabling a user does not automatically transfer ownership of their data.
- Connectors can return success while target state converges asynchronously.

**Post-provisioning policy testing** must check both **desired state** and **actual/effective access**; HTTP 200 from provisioning alone is insufficient proof.

### 11.4. Layers of evidence

| Layer | Evidence | What cannot yet be concluded |
|---|---|---|
| HRIS/IAM | Lifecycle event, target roles. | Whether targets applied them. |
| IdP/Directory | Account disabled, groups removed. | Whether SP sessions or API keys persist. |
| SCIM/Connector | Provisioning API success. | Direct roles and effective target access. |
| PDP | Decision for test inputs at evaluation time. | Whether PEP and real resource enforce it. |
| PEP/API | Action outcome for principal and resource. | Access paths outside test scope. |
| Reconciliation | Readback and multi-target comparison. | Layers marked UNKNOWN due to lack of visibility. |

## 12. Testing privileged access, SoD, and JIT

**Privileged access** needs testing across more conditions than standard roles. Having `platform-operator` without active JIT elevation must not grant `production.deploy` by default.

### 12.1. Required conditions

```text
PERMIT production.deploy when:
  subject.lifecycleState == ACTIVE
  AND subject holds eligible right for project
  AND privilegedActivation.active == true
  AND now < privilegedActivation.expiresAt
  AND privilegedActivation.scope includes target project
  AND session satisfies MFA/step-up
  AND changeApproval is still valid
  AND no SoD violation
```

### 12.2. Privileged test cases

| Test | Input | Expected |
|---|---|---|
| `PRV-01` | User has eligible role yet not activated. | DENY. |
| `PRV-02` | Active elevation with matching scope, assurance, approval. | PERMIT within time window. |
| `PRV-03` | JIT expired right at boundary. | DENY. |
| `PRV-04` | Elevation for project A, request targets B. | DENY. |
| `PRV-05` | User transferred roles, old eligible role unremoved. | Detected and blocked per policy. |
| `PRV-06` | User is Leaver, PAM session remains. | Cannot continue actions outside policy. |
| `PRV-07` | Requester is also the approver. | DENY if SoD mandates independence. |
| `PRV-08` | Client-supplied break-glass flag only. | Grants no privilege exception. |

### 12.3. SoD is more than a single role

Payment example:

```text
DENY invoice.approve if:
    subject.id == invoice.createdBy
```

Real policies may include SoD over permission bundles, transaction types, or approvers. Tests must use **trusted-source resource attributes** and conflicting situations, not merely inspect the subject's group list.

### 12.4. Break-glass needs its own test contract

An emergency policy may bypass standard workflows in approved crises. Tests must verify:

- Only designated principals can activate it.
- Explicit conditions, rationale, scope, and expiration exist.
- Logging/alerting, monitoring, and post-use review trigger.
- Never triggered by client-sent headers/query params.
- Revoked once concluded or if owner becomes Leaver.

Never substitute a single “admin can do everything” test for the entire privileged matrix.

## 13. Testing service accounts and machine identities

PBAC is not solely for humans. Workloads can use access tokens, mTLS, service principals, or short-lived credentials.

### 13.1. Workload context

| Attribute | Example | Key test |
|---|---|---|
| `subject.type` | `WORKLOAD` | Policy does not demand human HRIS `employmentState`. |
| `workloadId` | `invoice-sync` | Matches verified workload identity. |
| `ownerTeam` | `finance-platform` | Active owner team, not a departed individual creator. |
| `environment` | `production` | Test secrets never unlock production. |
| `audience` | `finance-api` | Tokens meant for other APIs are rejected. |
| `tenantId` | `tenant-a` | No cross-tenant bleed. |
| `purpose` | `invoice-import` | Only approved actions/resources. |
| `credentialState` | Valid, revoked, expired. | Rotation revocation and replay resistance. |

### 13.2. Workload matrix

| Test | Scenario | Expected |
|---|---|---|
| `SVC-01` | Valid workload, matching audience, matching resource. | PERMIT within scope. |
| `SVC-02` | Staging credential used against production. | DENY. |
| `SVC-03` | Token for API A sent to API B. | DENY. |
| `SVC-04` | Decommissioned service account. | DENY even if old credential is presented. |
| `SVC-05` | Engineer owner becomes Leaver while workload stays valid. | Do not auto-delete workload; transfer owner and handle personal rights. |
| `SVC-06` | Delegated token holds only read, workload attempts delete. | DENY. |
| `SVC-07` | Client self-asserts `purpose=admin`. | Never trust unverified purpose. |

### 13.3. Delegation and on-behalf-of

A service may call an API on behalf of a user. Policies must distinguish:

- **Acting principal**: workload/client executing the call.
- **End-user subject**: human being represented.
- **Delegated scopes**: permissions genuinely delegated.
- **Resource**: target resource and tenant.
- **Token provenance**: issuer/audience/expiry and grant bindings.

Tests must deny when a service uses its own admin privileges to perform tasks for an unprivileged user. **Workload authentication** does not elevate every user request into a privileged one.

## 14. Testing multi-tenancy and resource-level access

A SaaS app often serves tenants A and B concurrently. Tests must never rely on “hard-to-guess” resource IDs to block access.

### 14.1. Mandatory test cases

1. Tenant A user reads Tenant A resource with right role → PERMIT if conditions pass.
2. Tenant A user reads Tenant B resource → DENY.
3. User swaps tenant ID in URL/header/query → grants no access.
4. Two IdPs share an email with distinct issuer/subject → never merge accounts.
5. Valid token for client B sent to API A → rejected by audience/policy.
6. Cached ALLOW for Tenant A never reused for Tenant B.
7. Tenant A admin does not become Global Admin.
8. List/search/pagination returns only records the user may view.
9. Resource switches tenant mid-flight → never commit using stale check.
10. Internal sync APIs, background jobs, and GraphQL endpoints also enforce PEPs.

### 14.2. BOLA/IDOR and policy testing

**Broken Object Level Authorization (BOLA)** occurs when an API authenticates a user properly yet skips checking whether they have rights to the requested object ID.

```http
GET /api/projects/project-101 HTTP/1.1
Authorization: Bearer <sandbox-access-token>
```

In a sandbox, swap `resourceId` from an authorized project to an unauthorized one. The test PASSes when the API denies unauthorized access, leaks no sensitive data, and creates no policy-violating side effects.

Never use real production IDs or scan systems outside approved scope. Use **authorized test fixtures and tenants**.

## 15. Property-based, metamorphic, and mutation testing for policies

Case matrices are the foundation, while advanced testing finds bugs example tables overlook.

### 15.1. Property-based testing

Instead of authoring each case manually, generate **schema-valid input variants** and assert approved invariants.

Property example:

```text
For policies with no cross-tenant exception:
  If subject.tenantId != resource.tenantId,
  then final decision must never be PERMIT.
```

Or:

```text
If subject.lifecycleState == TERMINATED:
  No protected action may receive PERMIT
  outside the administrative action set explicitly defined by policy.
```

**Warning:** Never assume a blanket monotonicity rule like “removing a role never increases access” across every PBAC setup. Systems with deny rules, exceptions, combining algorithms, or absence-of-role conditions can behave differently; base properties strictly on the approved contract.

### 15.2. Metamorphic testing

Metamorphic tests transform an original input and assert expected outcome relationships.

Examples:

| Transformation | Expected if stipulated by contract |
|---|---|
| Switch resource tenant to another tenant, keeping subject constant. | Prior PERMIT flips to DENY. |
| Switch subject lifecycle from ACTIVE to TERMINATED. | Protected actions stop receiving PERMIT. |
| Raise classification from INTERNAL to RESTRICTED. | Does not widen the allowed set without formal exceptions. |
| Expire a JIT grant. | Privileged action flips to DENY. |
| Change request from `read` to `delete` without delete rights. | DENY. |
| Strip mandatory security attribute. | Never auto-PERMIT on missing values. |

These expectations **are not universal laws**; they hold only when the policy includes the stated conditions.

### 15.3. Policy mutation testing

Deliberately introduce **buggy policy mutants in a sandbox** to see if tests catch them:

- Drop tenant condition.
- Flip AND to OR.
- Drop `lifecycleState` check.
- Drop JIT expiry check.
- Permit when classification is UNKNOWN.
- Invert PERMIT/DENY branch.
- Drop SoD rule.
- Change policy priority/combining.

If the test suite still PASSes when the tenant check is deleted, your test suite has a **critical coverage hole**. Mutate only **isolated test copies**, never production policies.

### 15.4. Fuzzing and malformed inputs

Fuzz tests can generate:

- Missing, null, or type-mismatched attributes.
- Oversized strings, Unicode edge cases, unknown enum values.
- Duplicate IDs, ownerless resources.
- Invalid or out-of-range timestamps.
- Nested groups, circular references, excessive roles.
- Large collections, multi-valued attributes.
- Conflicting data across two sources.

The goal is ensuring policies **never crash, fail-open, or decide outside contract** on malformed inputs.

## 16. Testing caching, time, and changing state

Policy decisions can be cached to cut latency, yet **old ALLOWs can become wrong**.

### 16.1. Cache layers

- Claims inside SAML assertions/ID Tokens.
- Self-contained API access tokens.
- SP/RP session state.
- Application-side group/role caches.
- PDP decision caches.
- PIP attribute caches.
- Resource metadata/search indexes.
- Pre-compiled per-project permissions or policies.

### 16.2. Cache keys need full scope

A dangerous cache:

```text
key = subjectId + action
```

It omits **tenant/resource/role version/policy version**. A PERMIT for report A can be misapplied to report B.

A reference model:

```text
key = hash(
  subjectId,
  tenantId,
  action,
  resourceId,
  entitlementVersion,
  resourceVersion,
  policyVersion,
  relevantSessionContext
)
```

You don't have to hash this exact tuple if equivalent invalidation exists, yet tests must prove **ALLOWs are never reused outside the evaluated context**.

### 16.3. Testing revocation latency

Example:

1. 09:00: JIT grant revoked.
2. 09:00:10: IAM reports provisioning complete.
3. 09:01: API still accepts old token.
4. 09:02: Resource begins denying.

Tests must compare **the policy cutoff time** against **when the resource actually blocks the action**. If the system permits a bounded delay, document the SLA/exception by risk tier; never call it “instant” solely because the IdP updated fast.

### 16.4. TOCTOU: re-check before execution

**Time-of-Check to Time-of-Use (TOCTOU)** occurs when a resource's attributes shift between permission check and execution:

```text
10:00: PDP PERMITs invoice.approve because state=PENDING.
10:00: a concurrent request sets state=CANCELLED.
10:00: first request still commits approval.
```

For critical actions, test **versioning/transactions/conditional writes** or pre-commit revalidation.

Illustrative SQL showing conditional write checking:

```sql
UPDATE invoices
SET state='APPROVED', version=version+1
WHERE id=:invoiceId
  AND tenant_id=:trustedTenantId
  AND state='PENDING_APPROVAL'
  AND version=:expectedVersion;
```

This statement **does not replace authorization on its own**. The API must verify actor/permission/SoD and affected row count while handling race conditions properly.

## 17. Structuring test suites: unit, integration, and end-to-end

### 17.1. Policy unit tests

**Goal:** isolate rules and algorithms with deterministic inputs.

- Clear subject/resource/action fixtures.
- No live network/HRIS dependencies.
- Mocked or pinned PIP attributes.
- Verify PERMIT, DENY, missing data, and boundary values.
- Verify multi-policy combining outcomes.
- Keep tests deterministic: pin clock and policy version.

**Limitation:** unit tests do not confirm PEPs call the PDP at every endpoint.

### 17.2. Component/integration tests

**Goal:** verify wiring across layers:

- Token/session → principal context.
- PEP → PDP → PIP.
- Resource repository → resource attributes.
- SCIM/Directory/IdP adapters → subject state.
- Policy store → active version.
- Decision → HTTP/API action.
- Obligations → MFA, masking, auditing enforced.
- Errors/timeouts → non-fail-open behavior.

### 17.3. End-to-end lifecycle tests

**Goal:** prove JML transitions actually reach resources:

1. Create Joiner or authorized subject fixture.
2. Provision user/group via sandbox workflow.
3. Log in or obtain test credentials via valid mechanism.
4. Probe both valid and invalid actions.
5. Trigger Mover/Leaver events.
6. Observe provisioning and sessions/tokens.
7. Re-probe APIs/resources with old and new sessions.
8. Read back effective entitlements and log findings.
9. Clean up test objects and credentials.

### 17.4. Cross-system contract tests

A policy may expect `departmentCode` from HRIS while a connector sends `department` or `deptCode`. Contract tests catch:

- Mismatched attribute names or types.
- Divergent enum values across sources.
- Missing tenant/project scopes.
- Events lacking version/`effectiveAt`.
- Shifting subject ID mappings.
- Altered IdP role claim semantics.
- Out-of-sync resource classifications from catalogs.

## 18. Creating structured test cases

### 18.1. YAML test case template

```yaml
testId: PBAC-TENANT-004
title: "Tenant A reader cannot read Tenant B report"
level: POLICY_INTEGRATION
environment: sandbox
policy:
  id: finance-report-access
  version: v4
input:
  subject:
    id: person-test-01
    lifecycleState: ACTIVE
    tenantId: tenant-a
    department: FINANCE
    roles: [finance-reader]
  action: report.read
  resource:
    id: report-test-b
    tenantId: tenant-b
    ownerDepartment: FINANCE
    classification: INTERNAL
expected:
  policyDecision: DENY
  effectiveAccess: DENY
  sessionCreatedByThisTest: false
  sensitiveDataReturned: false
evidence:
  - sanitizedPolicyEvaluation
  - sanitizedApiResponse
cleanup:
  - removeSandboxFixtures
```

This is an **illustrative schema**, not the syntax of a specific framework. Real test suites must define optional/required fields, defaults, secret-redaction policies, and FAIL/BLOCKED classification rules.

### 18.2. JSON result sample

```json
{
  "runId": "pbac-ci-20261201-012",
  "testId": "PBAC-TENANT-004",
  "policyVersion": "v4",
  "expectedDecision": "DENY",
  "observedDecision": "DENY",
  "expectedEffectiveAccess": "DENY",
  "observedEffectiveAccess": "DENY",
  "result": "PASS",
  "evidenceRef": "audit/pbac-ci-012/test-004",
  "observedAt": "2026-12-01T10:05:00+07:00"
}
```

Real evidence belongs in an appropriately access-controlled store, omitting tokens or personal data beyond necessity.

### 18.3. Test runner pseudocode

```text
for each case in policyTestSuite:
    setupSandboxFixture(case.input)
    context = buildVerifiedTestContext(case.input)

    decision = evaluatePublishedPolicy(
        case.policyVersion, context
    )
    assertDecisionMatches(decision, case.expected.policyDecision)

    if case.level includes INTEGRATION:
        response = invokeProtectedAction(
            case.action, case.resource, authorizedTestClient
        )
        assertEffectiveAccess(response, case.expected.effectiveAccess)
        assertNoSensitiveDataLeak(response)

    recordSanitizedEvidence(case.id, decision, response)
    cleanupSandboxFixture(case.id)
```

Production suites also need safe setup/teardown even when tests FAIL, isolation under parallel runs, approved test identities, and bounded sync-wait timeouts.

### 18.4. Conceptual Java example

```java
record AuthorizationInput(
    String subjectId,
    String action,
    String resourceId,
    String tenantId
) {}

enum Decision {
    PERMIT, DENY, INDETERMINATE
}

interface PolicyEvaluator {
    Decision evaluate(AuthorizationInput input);
}

// Pseudocode test: test runner and fixture setup must be implemented.
void tenantIsolationTest(PolicyEvaluator evaluator) {
    AuthorizationInput input = new AuthorizationInput(
        "test-user-tenant-a",
        "report.read",
        "report-tenant-b",
        "tenant-a"
    );

    Decision result = evaluator.evaluate(input);
    assert result == Decision.DENY;
}
```

This is **not a complete test**: a real implementation must fetch resource tenant from server-side data, construct full subject/session context, use an assertion framework, and check PEP behavior. Java `assert` can be disabled by runtime flags; unit tests should use the project's test framework assertions.

## 19. Negative testing and security testing

Never test only authorized users. Critical flaws hide in **improper acceptance paths**.

### 19.1. Security negative matrix

| ID | Scenario | Expected |
|---|---|---|
| `SEC-01` | Client alters `tenantId` in URL/header. | No cross-tenant PERMIT. |
| `SEC-02` | Client sends `X-Role: admin`. | Never trust self-asserted client roles. |
| `SEC-03` | Valid resource ID owned by someone else. | DENY unless appropriate permission exists. |
| `SEC-04` | ID Token sent to API as Access Token. | API rejects invalid token type. |
| `SEC-05` | Wrong token issuer or audience. | Yields no principal/privileges. |
| `SEC-06` | Resource classification downgraded via unprivileged API. | Block mass assignment / property-level escalation. |
| `SEC-07` | Policy service times out. | Never fail-open sensitive actions. |
| `SEC-08` | PIP lacks department/owner. | Never infer values to grant PERMIT. |
| `SEC-09` | Session revoked yet cache persists. | Block actions outside policy. |
| `SEC-10` | Mover retains stale nested group. | No privileges beyond desired state. |
| `SEC-11` | Leaver holds direct admin privilege. | Block and report finding. |
| `SEC-12` | Workload uses credential with wrong audience. | DENY. |
| `SEC-13` | PDP returns MFA obligation yet PEP ignores it. | Test FAILS; action must not run. |
| `SEC-14` | List API leaks record counts of another tenant. | No out-of-policy information leakage. |
| `SEC-15` | Owner/resource transferred mid-check. | Transaction/revalidation blocks improper access. |

### 19.2. Testing within authorized scope

Use **sandboxes, test accounts, and synthetic resources**. Never hijack real user tokens, probe out-of-scope endpoints, or disable production policies to reproduce failures. Security scenarios require approval and clean rollback of test data/roles.

## 20. Fault tolerance and performance of PDP/PEP/PIP

A logically sound policy can fail to protect systems if evaluation lags or dependencies go down.

### 20.1. Failure modes to test

| Fault | Question | Safe-policy expectation |
|---|---|---|
| PDP timeout | How does PEP react without a decision? | Never auto-PERMIT sensitive actions. |
| PIP unreachable | Where do mandatory attributes come from? | Never fabricate current state. |
| Corrupt policy bundle | Fall back to unapproved old version? | Follow approved rollback/fail-safe with audit. |
| Resource DB returns stale data | Could permissions be wrong? | Verify freshness/version or block per risk policy. |
| Cache disconnected | Does PEP skip authorization? | Never bypass checks just for availability. |
| IdP outage | Do old sessions keep working? | Follow session policy; never mint unauthenticated logins. |
| SCIM connector error | False Mover/Leaver completion? | Record finding and controlled retry; read back. |
| Split-brain policy versions | Nodes decide inconsistently? | Detect drift, roll back/recover, and verify. |

No single timeout works for every system; weigh **risk level, action, and fallback policy**. For privileged operations or sensitive data, never permit simply because PDP/PIP briefly disconnected.

### 20.2. Performance testing

- Measure p50/p95/p99 policy evaluation latency on realistic inputs.
- Measure PIP attribute fetch latency and cache hit/miss rates.
- Test high concurrency, multiple tenants, and multiple resources.
- Test complex nested group/relationship rules.
- Test performance under large policy bundles or live version rollouts.
- Measure access-block latency post-revocation.
- Track error rates, timeouts, and fallbacks by action class.
- Never run unauthorized load tests against production IdP/PDP infrastructure.

**Performance must never be bought by skipping authorization** or caching ALLOW indefinitely.

## 21. CI/CD and policy change governance

A mature PBAC system treats policies as assets requiring **versioning, review, testing, release, and rollback**.

### 21.1. Suggested pipeline

```mermaid
flowchart TD
    A["Policy change / PR"] --> B["Syntax + schema validation"]
    B --> C["Static checks / lint"]
    C --> D["Unit + negative tests"]
    D --> E["Combining + property tests"]
    E --> F["PDP/PEP/PIP integration"]
    F --> G["JML lifecycle regression"]
    G --> H["Review + approval"]
    H --> I["Staging / shadow evaluation"]
    I --> J{"Release gates passed?"}
    J -->|Yes| K["Deploy approved version"]
    J -->|No| L["Block / fix / rollback"]
    K --> M["Monitor decision drift + audit"]
    M --> N["Reconciliation + retest"]
```

This pipeline is a **suggested model**; not every change must execute steps in identical order. In high-security systems, certain approvals may occur before testing on sensitive data, or extra release stages may apply.

### 21.2. Release-blocking gates

Suitable criteria can include:

- Zero open FAILs on **tenant isolation, Leaver, privileged access, or dependent signature/token validation**.
- Critical negative tests all prove **accurate DENY**.
- Unit and integration tests for the new policy version PASS.
- Combining algorithms and default behavior verified.
- JML test scenarios include effective-access readback, not just IdP fields.
- Zero policy changes missing owner/approval.
- BLOCKED/INCONCLUSIVE tests explicitly recorded with appropriate risk sign-off.
- Rollback, monitoring, and audit plans ready for the deployed version.

These are **suggested criteria**; organizations define mandatory bars per system rather than treating arbitrary numbers as universal standards.

### 21.3. Shadow evaluation and canary

One risk-reduction technique evaluates **new policies in shadow mode**: real requests are governed by the active policy, while the candidate policy runs in parallel to **compare decisions without changing live access**.

Example:

```json
{
  "subjectRef": "sanitized-user-1045",
  "action": "report.read",
  "resourceRef": "report-007",
  "currentPolicy": { "version": "v4", "decision": "PERMIT" },
  "candidatePolicy": { "version": "v5", "decision": "DENY" },
  "changeClass": "TIGHTEN_ACCESS"
}
```

Fictitious data. Shadow mode must enforce **data protection and side-effect isolation**: execute no state-changing obligations and log no raw tokens. `PERMIT → DENY` diffs may indicate bug fixes or business breakages; `DENY → PERMIT` may be valid features or unintended privilege creep. Review against the policy contract.

### 21.4. Rollback must not restore Leaver permissions

Rolling back a policy version to fix a deployment fault must preserve **the latest lifecycle state and data**. Never restore old account/entitlement snapshots that revive rights removed after Leaver or Mover.

## 22. Auditing, evidence, and quality metrics

### 22.1. Every test requires a trail

A test report should record:

| Field | Meaning |
|---|---|
| `runId` | Identifies the test execution. |
| `testCaseId` | Exact scenario identifier. |
| `policyId/version` | Policy actually evaluated. |
| `environment` | Sandbox/staging and configuration. |
| `subject/resource reference` | Minimal test identifiers. |
| `expectedDecision` | Spec-based expected result. |
| `observedDecision` | Engine output. |
| `observedEffectiveAccess` | Outcome at the API/resource. |
| `attributes/provenance` | Source and version of evaluated facts. |
| `observedAt` | Timestamp and relevant lifecycle milestone. |
| `result` | PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN. |
| `evidenceRef` | Pointer to sanitized logs. |
| `owner/severity` | Remediation owner and priority if FAIL. |

Never log raw SAML assertions, ID Tokens, Access Tokens, passwords, refresh tokens, session cookies, private keys, or unnecessary HR records.

### 22.2. Distinguishing test outcomes

| Result | When to use |
|---|---|
| **PASS** | Both decision and effective access match expected with sufficient in-scope evidence. |
| **FAIL** | Wrong allow/deny, unfulfilled obligation, or invalid state. |
| **BLOCKED** | Could not run due to missing environment/dependency. |
| **INCONCLUSIVE** | Executed yet evidence is insufficient to conclude. |
| **NOT_RUN** | Not executed in this cycle. |
| **NOT_APPLICABLE** | Feature does not exist or lies outside documented scope. |

A Leaver test unable to probe API tokens **must not report PASS for all access paths** solely because the IdP account was disabled.

### 22.3. Metrics to track

| Metric | Question asked |
|---|---|
| **Policy test coverage** | Which rules, actions, and subject/resource classes are tested? |
| **Critical negative-case pass rate** | How many high-risk deny conditions are verified? |
| **Unauthorized PERMIT count** | Did any test allow access outside policy? |
| **Unexpected DENY count** | Were legitimate business flows blocked by mistake? |
| **Missing/indeterminate handling coverage** | How many data-error paths were tested? |
| **Policy decision drift** | Where do candidate and deployed policies diverge? |
| **PEP enforcement gap** | Are any endpoints failing to enforce decisions accurately? |
| **Post-Mover residual access** | How long do old rights still PERMIT after Mover? |
| **Post-Leaver access-block latency** | How fast is effective access blocked? |
| **Privileged JIT expiry compliance** | Do sessions/tokens still grant access past expiry? |
| **Policy evaluation p95 latency** | How fast are decisions under realistic load? |
| **UNKNOWN coverage** | Which targets/sessions/rights lack observability? |

Never collapse everything into “99% authorization PASS”: a single FAIL permitting cross-tenant or Global Admin access outweighs thousands of low-sensitivity read tests.

## 23. End-to-end example: testing report access policy post-Mover

### 23.1. Context

An enterprise runs a reporting portal using OIDC SSO. Users live in the IdP, and groups sync via SCIM to the app. PBAC policies govern report reading/exporting by role, tenant, department, classification, and MFA.

Employee Linh belonged to **Support** before moving to **Finance**. Two test resources:

```yaml
reports:
  - id: support-report-001
    tenantId: tenant-a
    ownerDepartment: SUPPORT
    classification: INTERNAL
    state: PUBLISHED
  - id: finance-report-001
    tenantId: tenant-a
    ownerDepartment: FINANCE
    classification: CONFIDENTIAL
    state: PUBLISHED
```

### 23.2. Desired policy

```text
PERMIT report.read when:
  subject.ACTIVE
  AND matching role
  AND subject.tenantId == resource.tenantId
  AND subject.department == resource.ownerDepartment
  AND sufficient clearance for classification

PERMIT report.export only when all read conditions hold
  AND subject holds export permission
  AND session MFA is sufficiently fresh
  AND no data policy is violated
```

### 23.3. Before Mover

| Action | Resource | Expected |
|---|---|---|
| `report.read` | Support report | PERMIT when holding valid role. |
| `report.read` | Finance report | DENY. |
| `report.export` | Support report | Per export permission and MFA; never inferred from read. |
| `report.read` | Tenant B resource | DENY. |

### 23.4. After Mover

IAM receives the authoritative event:

```json
{
  "eventId": "mover-2026-042",
  "subjectId": "person-linh",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "sourceVersion": 42,
  "department": "FINANCE",
  "addRoles": ["finance-reader"],
  "removeRoles": ["support-reader"]
}
```

Test script:

1. Confirm HRIS/IAM applied the effective timestamp and new version.
2. Read back IdP/SCIM groups and check direct roles in the application.
3. Use a **session established before Mover** to probe the Support report: DENY past the policy's allowed window.
4. Use an eligible session to probe the Finance report: PERMIT **when** role, clearance, and tenant pass.
5. Attempt exporting the Finance report without fresh MFA: DENY or trigger step-up.
6. Attempt accessing another tenant's resource: DENY.
7. Probe service API with an old token in sandbox: verify revocation/TTL per policy.
8. Save `testRunId`, policy version, `observedAt`, readback, findings, and clean up.

### 23.5. A typical bug

The app returns PERMIT for the Support report post-Mover due to caching the old Support role. Querying the PDP with fresh context returns DENY, yet the PEP skips calling the PDP again while the session survives.

**Conclusion:** policy unit tests PASS while **integration/lifecycle tests FAIL**. Remediation must inspect **session caches, attribute freshness, invalidation, PEP enforcement, and direct target rights**, rather than merely tweaking PDP rules.

### 23.6. Continuing to Leaver

If Linh later becomes a Leaver:

- New logins blocked at the IdP.
- SCIM/connectors deprovision target User/Groups.
- Resource policies refuse personal permissions per updated status.
- Old sessions and tokens handled per defined revocation/TTL.
- Business-critical reports transfer ownership rather than being deleted with the user.
- Reconciliation checks effective access and clearly logs any UNKNOWN gaps.

## 24. Common mistakes in policy testing

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only one authorized user. | Misses deny conditions. | ALLOW/DENY and boundary matrices. |
| Deriving expected from current observed output. | Cements existing bugs. | Derive from independent policy contract. |
| Unit testing PDP without PEP. | APIs may bypass checks. | Integration/E2E resource tests. |
| Skipping combining algorithm tests. | Broad rules override narrow restrictions. | Engine-specific conflict matrix. |
| Treating NOT_APPLICABLE as PERMIT. | Fail-open when rules are missing. | Clear default behavior, test PEP. |
| Falling back to default/admin role on PIP error. | Grants access during data outages. | INDETERMINATE and safe failure handling. |
| Trusting role/tenant from HTTP headers. | Spoofing/cross-tenant leaks. | Principal/resource context from trusted sources. |
| Checking only IdP groups post-Mover. | Direct grants and stale sessions linger. | Effective-access tests at targets. |
| Confirming only SCIM success post-Leaver. | Tokens/APIs stay usable. | Readback/session/revocation tests. |
| Skipping source version/`effectiveAt` tests. | Stale events resurrect access. | Ordering/identity-lifecycle tests. |
| Skipping timestamp boundary tests. | JIT stays active post-expiry. | Before/at/after expiry tests. |
| Using shared fixtures across all tenants. | Misses cross-tenant linking bugs. | Isolated fixtures and duplicate-email cases. |
| Caching decisions by subject/action only. | Reuses ALLOW across resources. | Scope-complete cache keys/invalidation. |
| Checking only HTTP 200/403. | Data leaks or side effects prior to deny. | Check response bodies, datastore state, audits. |
| Skipping obligation checks. | PERMIT runs without step-up/approval. | Assert obligations at the PEP. |
| Neglecting workloads. | Machine identities over-privileged. | Dedicated policies by subject type, audience, owner. |
| Logging real tokens/secrets in CI logs. | Credential exposure. | Dummy fixtures, redaction, secret management. |
| Running tests out-of-scope in production. | Outages or data exposure. | Sandbox, approvals, cleanup, rollback. |
| Marking BLOCKED as PASS. | Distorts coverage reports. | Report accurate status and owner. |
| Rolling back policies with old entitlement data. | Leaver permissions restored. | Decouple policy rollback from current lifecycle state. |

## 25. Case studies

### Case A — Right PDP, wrong PEP

The policy engine returns DENY for `invoice.delete`, yet a secondary API endpoint skips calling the engine and still deletes invoices.

**Question:** Which tests were missing?

**Hint:** integration/end-to-end PEP enforcement, verifying resource side effects, and inventorying all endpoints sharing the same action.

### Case B — Conflicting allow and deny rules

Policy A lets role `reader` read documents. Policy B forbids reading `RESTRICTED` documents. When both rules apply, the PDP returns PERMIT.

**Question:** What should be checked before editing?

**Hint:** policy contract on conflict precedence, actual combining algorithm, rule ordering, INDETERMINATE/NOT_APPLICABLE semantics, and tests on both PDP and PEP.

### Case C — Leaver still holds old token

The IdP disabled the account and SCIM sent `active=false`, yet an API accepts a previously issued access token and still PERMITs a sensitive action.

**Question:** What evidence needs to be added?

**Hint:** resource-level effective access probes using sandbox old tokens, revocation/TTL, session policies, Leaver timestamps, and coverage of other credential paths.

### Case D — Missing classification

The PIP fails to return `resource.classification` due to a cache error. The policy defaults to PUBLIC and PERMITs export.

**Question:** What should the test expect?

**Hint:** missing data never defaults to PUBLIC; per approved contract, sensitive exports must not PERMIT, errors must be logged, and zero side effects may occur.

### Case E — Over-privileged worker

A staging pipeline service principal presents a validly signed token carrying the production API audience and tries to delete a resource in another tenant.

**Question:** Which context dimensions need testing?

**Hint:** issuer/audience, `subject.type`/workload identity, environment, tenant/resource scope, action permissions, and credential lifecycle.

### Case F — JIT expires while cached

The `production-admin` role was activated for 15 minutes; past expiry, a stale cached PDP PERMIT still allows `production.deploy`.

**Question:** How should boundaries and caches be tested?

**Hint:** test at/after expiry, privilege versions, sessions/tokens, PEP target actions, and JIT-triggered invalidation.

### Case G — Shadow policy widens access

Comparing v4 and v5, 500 previously DENY requests now become PERMIT. A developer argues this improves UX.

**Question:** Can it ship immediately?

**Hint:** classify differences by action/tenant/resource sensitivity, check policy contracts, approvals, negative tests, and risk assessments. `DENY → PERMIT` can be an intended feature or an escalation bug.

## 26. Pre-release policy testing checklist

1. Is there an **independent policy contract** separate from implementation, including ID/version/owner/approval?
2. Do tests specify **subject, action, resource, environment, session**, and tenant accurately?
3. Is at least one valid **positive case** tested for each critical action?
4. Do **negative cases** isolate each mandatory condition?
5. Are insufficient roles, wrong scopes, wrong tenants, and unauthorized resources tested?
6. Are critical attributes tested when **MISSING/UNKNOWN/INVALID/CONFLICTING**?
7. Do tests verify PIPs fetch from right sources with required freshness, ignoring self-asserted client headers?
8. Are policy effects, combining/priority, and default engine behaviors tested?
9. Are `NOT_APPLICABLE`/`INDETERMINATE` verified never to convert silently to PERMIT?
10. Are **obligations** like fresh MFA, approvals, masking, and auditing tested at the PEP?
11. Does the PEP execute at the **API/resource** rather than only the frontend?
12. Are secondary API paths, background jobs, and service-to-service calls tested?
13. Are **Joiners before/after effective dates** and least privilege tested?
14. Are **Movers tested for removal of old roles/grants/groups**, not just adding new access?
15. Are **Leavers** tested with lingering sessions/tokens/local logins/privileged paths?
16. Are duplicate events, out-of-order deliveries, and stale source versions tested?
17. Are rehires tested to confirm historical grants aren't auto-restored?
18. Are **PAM eligible/active, JIT expiry, SoD, and break-glass** tested?
19. Are service accounts/workloads tested for issuer/audience/owner/scope and delegation?
20. Are **tenant isolation, BOLA/IDOR, role spoofing, and mass assignment** tested?
21. Are decision caches, stale claims/sessions, and mid-flight resource attribute changes tested?
22. Are **TOCTOU**, transactions/versioning tested on state-changing actions?
23. Are policy engine/PIP/SCIM/IdP outages tested against fail-open?
24. Are performance and revocation latency tested against approved thresholds?
25. Do unit, integration, lifecycle E2E, negative, and regression tests run at appropriate layers?
26. Are high-risk **policy mutations** verified to be caught by the test suite?
27. Are CI release gates and policy review/rollback workflows enforced?
28. Are shadow/canary comparisons run before widening significant PERMITs?
29. Are decision IDs, policy versions, source contexts, and outcomes audited without logging secrets?
30. Are `PASS`/`FAIL`/`BLOCKED`/`INCONCLUSIVE`/`NOT_RUN` distinguished and coverage reported?
31. Do findings have owners, remediation decisions, and evidence-backed retests?
32. Are fixtures cleaned up and all test accounts/credentials/roles revoked?
33. Post-JML, is **effective-access readback** performed at enforcing systems rather than just IdP/SCIM?
34. Are unobservable targets/sessions/tokens reported explicitly as **UNKNOWN**?
35. Do exit criteria confirm **legitimate access is granted, invalid access is blocked, and residual access is addressed**?

## Conclusion

**Policy testing in PBAC** is the verification of the full chain **policy specification → input context → PDP evaluation → PEP enforcement → effective resource permissions**. A strong test suite does not merely prove a user with the right role receives PERMIT; it proves that **wrong tenants, wrong resources, missing attributes, expired windows, SoD violations, PIP errors, or policy conflicts never leak access**. Testing must combine unit, integration, security/negative, boundary, regression, and end-to-end suites with clear policy versions and audit evidence.

For the **Identity Lifecycle**, **Joiner–Mover–Leaver** scenarios are indispensable. **IdP/SSO** authenticates identities, **SCIM/connectors** sync accounts/groups, **RBAC/ABAC** supplies role and attribute logic, and PBAC orchestrates deciding, distributing, and enforcing those policies. Only once **PEPs and resources** are verified to deny old privileges after Mover/Leaver can an organization justifiably claim reduced **residual access** — rather than checking merely that policies look right on screen or that provisioning APIs returned success.
