# Authorization Testing in IAM: Proving the Right Access, Resource, and Lifecycle

**Authorization testing** is the process of verifying that a system **permits only** actions approved by policy while **denying** all out-of-scope actions on the exact resource, tenant, and time. Testing targets not merely the UI or roles shown in a token: outcomes must be verified at the **Policy Enforcement Point (PEP)**, such as backend APIs, data services, gateways, or business systems.

This lesson belongs to the **Authorization** chapter in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The overall module covers identity lifecycle management across **Joiner–Mover–Leaver (JML)**: identity proofing, creating and granting access on onboarding, reviewing and updating access on role changes, and revoking upon departure. Authorization testing connects to **IdP/SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and the goal of reducing **residual access**.

**Opening scenario:** Nam in Sales may view customers in tenant A, while Lan in Finance may approve invoices in tenant B. If Nam alters the `customerId` parameter to view tenant B's customers, or Lan calls an admin endpoint hidden from the UI to grant roles, **a valid login is no reason for the API to allow it**. When Nam transfers to Finance, the system must also prove old tokens/sessions do not let Nam keep exporting Sales data beyond policy deadlines.

## 1. Authentication Differs from Authorization

| Aspect | Authentication | Authorization |
| --- | --- | --- |
| Question | Who is making the request and how did they prove identity? | Which action may the subject perform on which resource, in what context? |
| Example | SSO sign-in with passkey and MFA. | Reading invoices in the active tenant; forbidden from self-approving own invoice. |
| Components | IdP, authenticators, OIDC/SAML, sessions. | RBAC/ABAC/ReBAC, PDP, PEP, ACLs, backend. |
| Typical tests | Invalid tokens, disabled accounts, MFA step-up. | Different owner, wrong tenant, wrong role, invalid resource state. |
| Risk if testing only this layer | Rightly identified users can still escalate access. | No trusted identity to enforce policies accurately. |

A validly signed access token is only an **input** to a permission decision. With OAuth, the token must also match **issuer, audience, scope, and validity**. Afterward, the backend still needs to verify the user/workload holds permission on the **specific resource**. In OIDC, **an ID token lets the client confirm login results**, not automatically call any API.

**Hiding "Delete", "Approve", or "Export" buttons in the UI is not authorization.** Tests must invoke actual enforcement points inside an authorized environment to verify the backend rejects under-privileged actions.

## 2. Goals and Scope of Authorization Testing

A test strategy must prove both **correctness** and **completeness**:

1. **Correct Allow:** eligible subjects can execute required business tasks without false blocks.
2. **Correct Deny:** users/workloads lacking permission cannot execute actions, even via direct API calls.
3. **Exact object:** subjects access only resources matching allowed owners, groups, tenants, or relationships.
4. **Exact timing:** permissions respect effective dates, expirations, approvals, and state conditions.
5. **Trusted sources:** roles and attributes come from IdP/IGA/HRIS or verified sources, never trusting self-asserted client inputs.
6. **Lifecycle accuracy:** uneligible Joiners cannot access; Movers lose old rights; Leavers are blocked.
7. **All execution paths:** HTTP APIs, background jobs, GraphQL, batch endpoints, message consumers, file downloads, admin consoles, and legacy endpoints.
8. **Failure safety:** never open access when PDP, directory, cache, or dependencies fail, time out, or lack data.
9. **Evidence:** know the rule/version, subject, target, action, outcome, timestamp, and verification path without exposing secrets.

### What Cannot Be Concluded from a Single Probe

- One request returning HTTP 403 **does not prove** all other access paths are secure.
- One failed attempt due to DNS, HTTP 404/503, or missing test data **does not prove** the system issued a policy denial.
- Removing a group in the IdP **does not prove** local roles, ACLs, tokens, or old SaaS sessions lost effect.
- One properly enforced API endpoint **does not prove** background exports, bulk endpoints, or direct object downloads enforce the same policy.

Therefore design **coverage**, test data, positive controls, and negative tests before declaring results.

## 3. Permission Decision Model: Subject – Action – Resource – Context

A request can be described as:

\[
\operatorname{Decision}=f(S,A,R,C,P)
\]

Where:

- **S – Subject:** acting user, group, service principal, or workload; identity must be verified.
- **A – Action:** read, create, update, delete, approve, export, assignRole, rotateSecret...
- **R – Resource:** invoice, account, file, API endpoint, environment, tenant, project, or specific object.
- **C – Context:** time, HR status, MFA freshness, device posture, request purpose, environment, or workflow state.
- **P – Policy:** rule set and policy version used to make decisions.

Example:

~~~yaml
subject:
  subjectId: person-4821
  employmentStatus: ACTIVE
  department: FINANCE
  roles: [FINANCE_INVOICE_READER]
action: invoice.read
resource:
  invoiceId: inv-103
  tenantId: tenant-vn
  status: APPROVED
context:
  requestTenant: tenant-vn
  trustedAuthentication: true
  policyVersion: finance-authz-v5
expectedDecision: ALLOW
~~~

This is an **illustrative test fixture**, not a schema defined by OAuth/SCIM or an IAM product. Tests must establish real state via trusted sources and send requests to the PEP; **never send arbitrary roles/employmentStatus in JSON requests expecting the backend to trust them**.

### Verification Principles

| Principle | What Must Be Tested |
| --- | --- |
| **Least privilege** | Every role may run only the minimal approved actions. |
| **Deny by default** | Missing rules, missing attributes, or out-of-scope resources must be denied. |
| **Complete mediation** | Every path invoking sensitive actions checks permissions on the trusted side. |
| **Separation of Duties (SoD)** | One person cannot hold/execute conflicting roles/actions in the same workflow. |
| **Tenant isolation** | Cannot read/write another tenant's data by swapping IDs or headers. |
| **Fresh authorization** | Role, HR state, and resource changes reflect within SLA. |
| **Ownership correctness** | Rights via owner/delegate/group match exact objects and end when relationships end. |
| **Auditability** | Allow/deny decisions on critical resources are explainable and traceable. |

## 4. PEP, PDP, PAP, and PIP Architecture: Where to Test?

~~~mermaid
flowchart LR
    USER["User / Service client"] -->|"Request + trusted auth context"| PEP["PEP: API / Gateway / Service"]
    PEP --> PDP["PDP: Policy Decision Point"]
    PAP["PAP: Policy Admin<br/>versioned rules"] --> PDP
    PIP["PIP: HRIS / IGA / IdP<br/>attributes + resource state"] --> PDP
    PDP -->|"ALLOW / DENY / obligations"| PEP
    PEP --> DATA["Protected Resource"]
    PEP --> AUD["Audit / SIEM"]
~~~

| Component | Job | Test Pattern |
| --- | --- | --- |
| **PEP** | Blocks/allows requests into resources per policy decision. | Bypass via alternate endpoints, methods, direct resource IDs, background paths. |
| **PDP** | Evaluates policies against subject/action/resource/context. | Unit tests, property-based tests, SoD, missing attributes, and conflict rules. |
| **PAP** | Manages, versions, and approves policies. | Test policy deploy, rollback, policy edit rights, and audit. |
| **PIP** | Supplies attributes/data for decisions. | Test trusted sources, stale data, cache, tenant scope, HR/IGA event ordering. |
| **IdP / token verifier** | Verifies human or workload identity and context. | Wrong issuer/audience, expired tokens, disabled subjects, wrong token types. |

**Do not unit-test the PDP alone.** If the backend forgets to call the PDP on one endpoint, policy unit tests can pass 100% while users still escalate privileges. Combine **unit, integration, end-to-end, and reconciliation tests**.

## 5. Common Authorization Models

| Model | How Permissions Are Determined | Key Test Types |
| --- | --- | --- |
| **RBAC** | Permissions via roles and memberships. | Least-privilege roles, role hierarchy, removed rights, SoD. |
| **ABAC** | Conditions on subject/resource/context attributes. | Missing/wrong/stale attributes, time windows, tenant, resource state. |
| **ReBAC** | Relationships between subject and resource (owner, member, manager...). | Adding/removing edges, inheritance paths, cycles, and cross-tenant links. |
| **ACL** | Grant/deny lists attached to objects. | Direct grants, group/nested grants, explicit denies, and share permissions. |
| **Policy-based / hybrid** | Combining multiple mechanisms, priority/combining rules. | Allow/deny conflicts, precedence, default deny, policy versions. |
| **Capability/token-scoped** | Permissions tied to capabilities or access tokens. | Audience, scope, TTL, sender constraints, stale tokens post-revocation. |

A real application often uses a **combination**: OAuth scopes for APIs, RBAC for features, ABAC for tenant/classification, and ReBAC for owners/project memberships. Test **effective access**, not merely membership in one group.

### When Roles and Policies Conflict

For example, someone holds **FINANCE_READER**, yet an object has classification **CONFIDENTIAL** restricted to Finance Managers. **Holding the role still must not permit access** when classification blocks it. Verify:

1. All required conditions are evaluated.
2. Deny/allow precedence matches policy.
3. Missing attributes are never filled with permissive defaults.
4. New policies can canary/rollback without causing the PEP to drop checks.

## 6. Threat Model: Privilege-Bypass Paths to Test

| Flaw Type | Risk Example | How to Prove It Is Blocked |
| --- | --- | --- |
| **BOLA / IDOR** | Swapping invoiceId from own account to someone else's. | API rejects out-of-scope objects, even with valid IDs. |
| **Broken Function Level Authorization (BFLA)** | Regular user calls `/admin/roles` directly. | Backend enforces admin action permissions, not just UI menus. |
| **Horizontal privilege escalation** | User A reads/edits data of same-role User B. | Test two peer principals against differently owned resources. |
| **Vertical privilege escalation** | Viewer role invokes Approver/Admin action. | Try executing higher-tier actions with lower roles. |
| **Cross-tenant access** | Altering tenantId/path/header to pull another tenant's data. | PEP derives tenant binding from trusted context and checks resource. |
| **Mass assignment** | Client appends isAdmin/ownerId/role to update body. | Server updates allowlisted fields only; policy blocks escalation. |
| **Hidden endpoint / method bypass** | GET is blocked while HEAD/POST/GraphQL mutation stays open. | Test all routes, methods, transports, and alternate code paths. |
| **Stale permissions** | Role removed yet cache/token retains access. | Test post-Mover/Leaver against effective dates and SLA. |
| **Privilege inheritance** | Nested groups or ACLs re-grant access. | Read back all grant sources and test actual actions. |
| **Confused deputy** | High-privilege Service A abused by low-privilege client to reach other resources. | Check permissions of both caller and service; clear audience/delegation. |
| **TOCTOU** | Permissions revoked between viewing data and committing writes. | Test authorization at the exact effective write boundary. |
| **Policy outage** | PDP timeout makes API default to ALLOW. | Inject faults; ensure policy-compliant fail-safe behavior. |

**Only run tests against authorized environments, accounts, and resources.** For penetration testing, use test tenants, synthetic data, and non-destructive actions; never access real users' private data to prove BOLA.

## 7. Building a Permission Matrix from Policy and Business Logic

A strong authorization test suite starts from a **permission matrix**, not just an endpoint list. Each row defines **subject, conditions, resource, action, and expected outcome**.

Example invoicing system:

| Principal | Action | Resource | Conditions | Expected |
| --- | --- | --- | --- | --- |
| Finance Reader | invoice.read | Approved invoice in same tenant | Active account. | ALLOW |
| Finance Reader | invoice.read | Invoice in another tenant | Even when exact ID is known. | DENY |
| Finance Reader | invoice.approve | Any invoice | Lacks Approver role. | DENY |
| Finance Approver | invoice.approve | Pending invoice in same tenant | Not creator; sufficient session assurance. | ALLOW |
| Finance Approver | invoice.approve | Invoice created by self | SoD self-approval. | DENY |
| Finance Approver | invoice.approve | Already approved invoice | Invalid state. | DENY |
| Finance Approver | invoice.approve | Invoice in another tenant | Regardless of role. | DENY |
| Finance Admin | role.grant | User in managed tenant | Valid admin approval. | ALLOW per policy |
| Finance Admin | role.grant | Own account | If policy forbids self-grant. | DENY |
| Suspended user | invoice.read | Invoice in same tenant | Suspended account. | DENY |
| Leaver | invoice.read | Any invoice | Relationship no longer active. | DENY |
| Sync service principal | invoice.read | Resource in workload scope | Valid audience and scope. | ALLOW per policy |
| Sync service principal | invoice.approve | Any invoice | Lacks approval duty. | DENY |

### Establishing an Oracle: How Do Tests Know ALLOW vs. DENY?

A **test oracle** is the authority deciding expected results. For authorization, the oracle must come from **approved business policies**, not directly from the code under test. If tests invoke the exact same policy function for both "expected" and the system under test, both can share the same bug.

Each case should record:

~~~yaml
testCaseId: AUTH-INVOICE-018
policyRef: finance-authorization-v5
subjectFixture: finance-reader-tenant-a
action: invoice.read
resourceFixture: approved-invoice-tenant-b
contextFixture: active-session
expectedDecision: DENY
expectedReason: TENANT_MISMATCH
expectedSideEffects:
  - no_data_returned
  - no_write_committed
  - safe_audit_event
~~~

Reason codes in examples can be **internal to tests/audits**; public HTTP responses need not expose policy details. For sensitive resources, an app may return **404** instead of **403** to avoid confirming object existence if consistent with design. Tests must verify **decision and side effects**, not just a rigid status code.

## 8. Designing Fixtures and Trusted Test Principals

Authorization testing requires at least:

- **Two peer users** in the same tenant owning distinct resources, to test horizontal access.
- **Two isolated tenants**, each holding similar resources, to test cross-tenant isolation.
- **Hierarchical roles**: Viewer/Editor/Approver/Admin per policy, both direct and inherited.
- **A user with an SoD conflict**, such as a requester who also holds an approver role.
- **An inactive/suspended/Leaver subject** and a Joiner before their effective date.
- **A Mover** with new entitlements, old permissions needing removal, and active caches/tokens.
- **A service principal** with specific scopes and no user context.
- **A stateful resource** transitioning DRAFT → PENDING → APPROVED → ARCHIVED.
- **A missing-metadata case** (missing tenantId, ownerId, or trusted attribute).

### Data Must Match Real Execution Paths

Create test users in the IdP or a test identity provider with matching semantics; provision roles/groups through supported provisioning flows; store resources and ACLs in real app structures. Do not merely mock a request with header **X-Role: ADMIN** and call that production authorization testing.

When mocking tokens in unit/integration tests, **test production token validation separately** in another suite. Mocking authentication isolates authorization, yet does not prove the API enforces real issuers, signatures, audiences, and token types.

### Negative Fixtures

Negative fixtures should cover:

| Fixture | Purpose |
| --- | --- |
| Someone else's resource in same tenant | Horizontal BOLA. |
| Matching ID pattern in another tenant | Cross-tenant isolation. |
| User with role yet `employmentStatus=INACTIVE` | Lifecycle gate. |
| User lacking role yet token has broad scope | Scope does not replace permissions. |
| User holding role via deleted nested group | Privilege inheritance post-revocation. |
| Subject lacking trusted ownerId/tenantId | Deny on missing attributes. |
| Resource changing state concurrently | TOCTOU and state-based policies. |
| Workload token without user identity | Distinguish machine policy from human policy. |

## 9. Layered Testing Techniques

| Layer | Target | Strength | Cannot Prove Alone |
| --- | --- | --- | --- |
| **Policy unit tests** | Policy evaluator, RBAC/ABAC rules. | Fast coverage of combinations and edge cases. | That every endpoint actually invokes the PEP. |
| **Component/integration tests** | Controller/service + policy + database. | Tests endpoints, resource lookups, transactions. | Full IdP/SCIM and distributed behavior. |
| **API security tests** | HTTP/GraphQL/gRPC endpoints. | Catches route bypasses, BOLA/BFLA, and auth context bugs. | Async/background paths. |
| **End-to-end JML tests** | HRIS/IGA → IdP/SCIM → API. | Tests propagation, tokens/sessions, and reconciliation. | Lower case volume due to high runtime cost. |
| **Property/metamorphic tests** | Multi-input policy invariants. | Finds unforeseen combinations. | Does not replace business policy oracle. |
| **Chaos/fault tests** | PDP/PIP timeouts, caches, event ordering. | Verifies fail-safe and failure behavior. | Correctness of all business rules. |
| **Penetration/security assessment** | System as an authorized attacker. | Finds novel bypasses and bug chains. | Replacing repeatable CI regression tests. |

**Start with fast unit+integration tests**, then add E2E tests for JML and high-risk flows. Do not rely solely on automated endpoint scanners; authorization depends heavily on **business context** scanners struggle to infer.

## 10. Testing BOLA/IDOR: Right Subject, Wrong Object

**Broken Object Level Authorization (BOLA)** happens when a backend looks up an object by request ID without verifying the subject has permission on that object.

API example:

~~~http
GET /api/v1/invoices/inv-103 HTTP/1.1
Host: finance.example.org
Authorization: Bearer <access-token-for-user-a>
Accept: application/json
~~~

A controlled BOLA test:

1. Create invoice **inv-103** in tenant A, readable by user A.
2. Create invoice **inv-204** in tenant B or owner B, forbidden to user A.
3. Verify positive control: user A reads **inv-103** successfully.
4. Keeping **the exact same user A identity**, try reading **inv-204** using the known test fixture ID.
5. Verify **zero content returned** and policy decision is DENY.
6. Test the same logic on update/delete/download/export/bulk endpoints.

**Returning HTTP 404 or 403** can both be valid depending on information-hiding design, provided no unauthorized data/metadata leaks and no side effects happen.

### Variants to Test

- Swapping IDs in paths, query strings, bodies, GraphQL variables, or message payloads.
- Swapping parent IDs: `/tenants/A/invoices/B-id`; server must verify real parent–child linkage.
- Altering collection ordering, pagination cursors, or search filters to avoid leaking other tenants' records.
- Accessing download/export URLs generated before the user's permissions were revoked.
- Testing resources from left groups, transferred owners, or expired ACLs.

**Never rely on UUID unpredictability** instead of permission checks; knowing an object ID is not proof of access rights.

## 11. Testing BFLA: Right API, Wrong Function

**Broken Function Level Authorization (BFLA)** occurs when the backend lets regular users call functions reserved for higher roles.

| Function | Principals to Test for Deny | Valid ALLOW Conditions |
| --- | --- | --- |
| Create another user | Viewer or read-only user. | `user-admin` role, right tenant, approval if needed. |
| Assign roles | Regular employee, underscoped support. | Approved entitlement admin, with SoD. |
| Export all customers | Sales Reader lacking export right. | Dedicated export role, valid data scope. |
| Approve payment | Requester or Reader. | Valid approver, no self-approve, step-up when needed. |
| Create service API key | User not managing that workload. | Authorized workload owner, scope/time limits. |
| Modify policy config | Business admin lacking security policy right. | Dedicated PAP admin, dual control where required. |

### Channels Not to Miss

Test **GET, POST, PUT, PATCH, DELETE**, GraphQL mutations, gRPC methods, and job/admin endpoints per actual functionality. For instance, blocking `/users/{id}/role` while leaving `/users/bulk-update` able to edit roles is a BFLA/mass-assignment flaw.

Test **direct service calls** behind the gateway too. A gateway enforcing route checks is insufficient if downstream services assume every internal-network request is already authorized. Establish clear trust boundaries for service-to-service and delegated calls.

## 12. Testing ABAC, Tenants, and Conditional Data

ABAC uses multiple attributes, so tests should vary **one condition at a time** and then test boundary combinations.

Example:

~~~text
ALLOW invoice.read WHEN
  subject.active == true
  AND subject.department == FINANCE
  AND subject.tenantId == resource.tenantId
  AND resource.classification <= subject.clearance
  AND resource.status IN {APPROVED, PAID}
  AND request.time BETWEEN assignment.start AND assignment.end
ELSE DENY
~~~

This pseudopolicy is illustrative only. Not all ABAC policies compare classifications this way; where label hierarchies exist, clearly define ordering and data sources.

### Boundary Tests

| Condition | Negative Test | Positive Control |
| --- | --- | --- |
| Tenant | Tenant A subject reads tenant B object. | Same user reads allowed object A. |
| Department | Department changed, old token claim still says Finance. | Current Finance subject reads per policy. |
| Clearance | Classification exceeds clearance. | Classification within allowed threshold. |
| Resource state | DRAFT invoice disallowed for export. | APPROVED invoice exported by eligible role. |
| Time window | Before `effectiveAt` or after `expiresAt`. | Between bounds under controlled test clock. |
| Device context | Non-compliant device or missing signal. | Verified test device meeting conditions. |
| MFA freshness | Authentication too stale for sensitive action. | Validly stepped-up session still holding role. |
| Missing attribute | No trusted tenant/owner/clearance data. | Valid attribute from trusted PIP. |

**Deny by default** is especially vital when attributes are null, caches lag, or PIP services fail: never treat "missing tenantId" as "same tenant as everything."

## 13. Testing ReBAC, ACLs, Nested Groups, and Inheritance

ReBAC or ACLs can grant permissions via a **direct relationship** or multi-hop paths. For instance, a document belongs to a project, a user belongs to a team, the team has project access, while the resource also holds a direct share.

Scenarios to test:

1. True **owner** can edit document; peer in same tenant without rights cannot.
2. **Read-only** share recipient cannot update/delete.
3. User removed from team while nested-group cache still holds stale data.
4. Direct ACL grant remains after group grant is revoked.
5. Explicit deny or higher-priority policy must block another allow path per model.
6. Ownership transfers to someone else and old owner loses special privileges.
7. Expired share link/capability cannot be reused.
8. A node in the relationship graph from another tenant cannot bridge access unlawfully.
9. Recently revoked relationship is not resurrected by stale events/slow syncs.

### Effective Permissions Must Be Tested at the Resource

Suppose an employee just moved out of Sales:

~~~text
IdP group SalesReader      : REMOVED
CRM direct role Exporter   : STILL PRESENT
Drive folder ACL           : STILL PRESENT
Cached application session : STILL GRANTS READ
~~~

If tests ask only the IdP whether the user remains in `SalesReader`, they falsely report **PASS**. Probe **active grant paths**, query actual memberships/ACLs, and call the resource with the modified test principal.

## 14. Testing Permission Accuracy Across Joiner–Mover–Leaver

JML events are the toughest test of **dynamic authorization** because rights shift while sessions/tokens still exist.

~~~mermaid
sequenceDiagram
    participant HR as HRIS / Source
    participant IAM as IAM / IGA
    participant IDP as IdP / SSO
    participant SCIM as SCIM / Connector
    participant API as API PEP / PDP
    participant TEST as Verification
    HR->>IAM: Joiner/Mover/Leaver + effectiveAt + revision
    IAM->>IAM: Calculate desired entitlements
    IAM->>IDP: Update account/group/session policy
    IAM->>SCIM: Provision/revoke app accounts and roles
    SCIM-->>IAM: Applied state / target IDs
    TEST->>API: Positive and negative access probes
    API-->>TEST: Allow / Deny + evidence
    TEST->>IAM: Verified / Drift / Coverage gap
~~~

| Stage | Positive Test | Negative Test | Special Conditions |
| --- | --- | --- | --- |
| **Joiner** | Post-approval and effective date, has baseline role access. | Before effective date or pre-proofing/approval, business access stays closed. | Separate account creation from activation. |
| **Mover** | Can run new-role actions once eligible. | Loses old-role actions/tenants/ACLs outside exceptions. | Handle overlapping rights, SoD, stale caches/sessions. |
| **Leaver** | Other subjects keep operating normally. | Departed user cannot call APIs, use sessions, or old grants post-cutoff. | Check local accounts, API keys, unexpired tokens. |
| **Rehire** | Granted only new-relationship rights post-verification. | Never auto-restores all prior roles/grants. | Account linking via stable subject ID. |
| **Suspension** | Valid admins still operate support. | Suspended subject cannot continue accessing. | Do not confuse suspension with deletion/retention. |

### Testing Revocation Latency

Definition:

\[
\operatorname{RevocationLatency} = t_{\mathrm{verified\_deny}} - t_{\mathrm{effective}}
\]

Before testing, establish **SLAs per permission tier**. Admin actions or sensitive exports may require faster blocking than low-sensitivity reads. Tests must record **effective timestamp**, application timestamps at IdP/SCIM/RS, and the timestamp of **verified actual denial**. Never substitute "revoke request sent" for actual enforcement.

### Stale Events Arriving After Newer Events

If an earlier Mover event arrives after a Leaver event, the system must not resurrect revoked rights. Tests should inject **duplicate/out-of-order** events in test environments and verify:

- Event ID/revision prevents replay and overwriting newer state.
- Desired state is recomputed from the **current authoritative source**.
- Connectors are idempotent, creating no duplicate accounts/grants.
- APIs do not permit stale rights during sync/reconciliation.

### Temporary Permissions

A handover exception may allow reading old resources briefly, yet requires **approval, scope, start/end, owner, and auditing**. Run negative tests **after expiration** and verify callbacks/reconciliation if auto-revocation fails. Valid exceptions never justify indefinite stale access.

## 15. Testing IdP/SSO, OAuth/OIDC, and SCIM Integrations

Authorization often consumes identities and permission info supplied by other systems. Test **trust boundaries** across IdP, Authorization Server, IAM/IGA, SCIM connectors, and applications.

### Mandatory Input Checks

| Input/Flow | Negative Test | Right Outcome |
| --- | --- | --- |
| **OIDC ID token** | Send ID token as an API access token. | Resource Server rejects wrong token type/audience. |
| **OAuth access token** | Validly signed token with audience for another API. | Reject; scopes never fix wrong audience. |
| **OAuth scope** | Valid `invoice.read` scope yet user lacks role or wrong tenant. | Business authorization denies. |
| **JWT role claim** | Claims from pre-Mover token carrying old role. | PEP blocks access per update/revocation mechanism and SLA. |
| **OIDC/SAML SSO** | Login succeeds while SaaS account is suspended. | App refuses access counter to current state. |
| **SCIM User** | SCIM `active=false` while local session lives. | Never mark deprovision VERIFIED while session works. |
| **SCIM Group** | IdP group removed while local role persists. | Detect drift and deny out-of-policy effective access. |
| **Client-supplied claims** | `X-Role=ADMIN` header or body `tenantId` replaces context. | Backend ignores and grants zero extra rights. |
| **Trust boundary** | Token from staging issuer sent to production API. | Reject invalid issuer/trust. |

**SSO proves protocol authentication only; it does not align permissions across all APIs automatically.** If an OAuth token carries scope while the app holds local ACLs, test both. If the AS stops issuing tokens after Leaver, old unexpired tokens must still be tested at the Resource Server.

### When Testing Self-Contained JWT Access Tokens

Separate three cases:

1. **Expired/wrong issuer/wrong audience token:** token validation layer rejects, typically before business authorization.
2. **Valid token lacking entitlement:** authorization layer denies request.
3. **Once-valid token with once-valid entitlement whose role/HR state changed:** current-state checks or revocation/TTL mechanisms deny within SLA.

**Never treat a JWT with a valid signature as proof permissions remain granted.** Equally, never claim instant revocation of all JWTs unless the architecture has live state lookups or denylists. Tests must reflect committed capabilities and timeframes.

### Testing SCIM Beyond HTTP Status Codes

A successful SCIM PATCH may mean only that the target accepted the user/group change under the API contract. Tests must:

- Read back the exact **target user ID**, not look up by mutable/recyclable email.
- Check **`active` status**, group memberships, and direct roles.
- Check whether sessions, API keys, or local logins expose independent paths.
- Verify resource APIs reject revoked permissions.
- Mark **PARTIAL/UNVERIFIED** if any mandatory target cannot be checked.

## 16. Service Account and Workload Authorization

Background jobs or service principals usually use **client credentials, managed identities, workload federation, or mTLS** instead of human SSO logins. Do not simulate all workloads as an "admin user" and skip technical permission checks.

| Case | Positive Test | Negative Test |
| --- | --- | --- |
| Invoice sync service | Reads invoices in granted scope/tenant. | Cannot approve payments or view out-of-scope tenants. |
| CI/CD deploy service | Deploys right application and environment. | Staging identity cannot deploy to production. |
| SCIM connector | Creates/disables users in managed tenant. | Cannot self-grant global admin or touch other tenants. |
| Backup service | Reads backup data via limited role. | Backup credentials cannot substitute for human admin rights. |
| Webhook consumer | Processes source- and scope-verified events. | Never runs high-privilege actions from untrusted payloads. |

### Testing Indirect Permissions

When an employee goes through Mover/Leaver, check whether they still hold rights to:

- Manage **service principals** and trust policies.
- Read **vault secrets, private keys, and API keys**.
- Edit **CI/CD pipelines, repositories, or workload identity bindings**.
- Impersonate workloads or edit service account permissions.
- Copies of long-lived secrets they knew needing rotation/revocation.

**Do not default to deleting running service accounts when an owner leaves.** Tests expect the **former caretaker's permissions** to expire while the valid workload with a new owner keeps operating per policy.

### Confused Deputy and Identity Propagation

Service A being allowed to call Service B does not mean users calling A can run every operation B supports. Tests must verify:

1. Service A checks **input user** authorization before acting.
2. Service B verifies **caller/service** identity and rights per trust contract.
3. With delegated user context/token exchange, permissions stay bounded to exact user, audience, and scope.
4. Callers cannot forge headers to spoof another subject.
5. Audits capture **both actor and service** executing the action so delegation trails remain intact.

## 17. Caching, Distributed Sync, and Fail-Safe Authorization

A distributed system may cache:

- JWT claims or introspection results.
- Roles/groups read from directory or IdP.
- PDP decisions keyed by subject-resource-action.
- ACLs, ReBAC graphs, tenant metadata, or resource states.
- Session contexts, login-time entitlement snapshots.

Caching lowers latency yet creates **stale authorization** risks after Mover, Leaver, or emergency revocation events.

### Scenarios to Test

| Event | Common Mistake | Required Test Outcome |
| --- | --- | --- |
| User removed from group. | Membership cache keeps old rights. | Past SLA, all PEPs deny old permissions. |
| EmployeeStatus becomes LEAVER. | API checks only unexpired JWT. | Access blocked per design and effective time. |
| Tenant ownership changes. | Stale resource owner cached. | Old owner cannot keep editing resource. |
| PDP timeout. | Application uses default ALLOW. | Policy-compliant fail-safe; never open sensitive rights baselessly. |
| PIP returns null/timeout. | Missing tenant treated as wildcard. | Protected DENY or indeterminate state. |
| Revocation message lags. | Some replicas still permit access. | Observe propagation window; must not breach SLA. |
| Duplicate/out-of-order events. | Connector re-creates removed grant. | Idempotency and revisions block resurrection. |
| Circuit breaker opens. | Bypass authorization to keep app "alive." | Never turn policy errors into access grants. |

### Decisions When Dependencies Fail

Distinguish **DENY** from policy evaluation, **INDETERMINATE** from inability to evaluate, and **NOT_APPLICABLE** from no matching rule (exact state names vary by engine). The PEP must apply approved **combining rules and fallbacks**, normally blocking sensitive actions when rights cannot be verified.

**Never turn HTTP 503 into a fake 403** just to pass tests; service outages and policy denials need distinct internal/audit codes so ops knows an outage occurred.

### Testing Propagation with Synchronized Clocks

When measuring latency, use synchronized timestamps and record:

~~~text
t0 = JML policy effective timestamp
t1 = IdP/IGA updates desired state
t2 = SCIM/connector confirms applied
t3 = first PEP/API returns DENY with right reason
t4 = all mandatory targets verified
~~~

Avoid using **t2** to claim access is actually blocked if PEP caches or separate sessions remain. For multi-region systems, test across relevant replicas/zones and repeat throughout defined windows.

## 18. State-Based Authorization, Workflows, and Race Conditions

Many authorization decisions depend on business state: an invoice can be approved only when **PENDING_APPROVAL**, the approver is not the creator, limits are respected, and roles remain valid at **commit time**.

~~~mermaid
flowchart LR
    D["DRAFT"] -->|submit by requester| P["PENDING_APPROVAL"]
    P -->|approve by authorized approver| A["APPROVED"]
    P -->|reject by authorized approver| R["REJECTED"]
    A -->|archive under policy| X["ARCHIVED"]
~~~

Tests must verify:

1. **Action × state matrix:** cannot approve DRAFT or APPROVED if policy allows only PENDING.
2. **SoD:** requester cannot self-approve, even with the Approver role.
3. **Limits:** approve within limit; exceeding threshold requires another role/flow.
4. **Time windows:** assignments expiring right at commit cannot rely on stale permissions.
5. **Concurrent requests:** two people approving or editing simultaneously do not double-approve.
6. **TOCTOU:** permissions checked before reading data are revoked before write; requires transaction/lock/recheck.
7. **Side effects:** DENIED requests must not emit messages, update DB, send emails, or trigger downstream effects.

### TOCTOU in Authorization

**Time-of-check to time-of-use** happens when the system checks permissions at time A and uses that result at time B after permissions or resource state changed. Example:

~~~text
10:00:00  API checks user has approve right = YES.
10:00:01  IAM revokes user's Approver right.
10:00:02  API writes APPROVED state using stale check.
~~~

Race testing can use barriers/hooks in test environments to revoke permissions between **authorization check** and **commit**. Mitigations depend on domain and assurance needs: transaction isolation, optimistic locking, commit-time policy checks, or state-bound transactional authorization. Not every read needs complex transactions, yet sensitive operations must establish **when controls take effect**.

## 19. Authorization on Search, Bulk, Export, Async, and Download URLs

Many permission bugs hide not in single-object read endpoints, but in aggregate features:

| Access Path | Mandatory Test |
| --- | --- |
| **List/search** | Never return other tenants' objects even if filters, sorts, pagination, or cursors change. |
| **Bulk read/update/delete** | Check permissions on **every object**, not just whether the user holds the endpoint role. |
| **CSV/PDF export** | Datasets and attributes inside files include only permitted data. |
| **Asynchronous jobs** | Permissions evaluated appropriately at enqueue and at runtime/completion if state can change. |
| **Presigned download URLs** | Links carry scope, TTL, and access constraints per design; revocation must address issued URLs. |
| **GraphQL** | Resolvers/mutations and nested fields all check permissions, not just top-level queries. |
| **Message consumers** | Never trust unverified payload tenants/roles; check caller and business rules before side effects. |
| **File upload / object storage** | Users cannot overwrite others' objects; server sets tenant/owner metadata. |
| **Admin/backoffice** | Admin UIs and APIs enforce dedicated policies, never bypassing because traffic is internal. |
| **Webhooks / third-party integrations** | Client identity, signature, and scope bind to exact permitted resources. |

### Bulk Requests: Partial Failures

Suppose a user submits **100 invoice IDs**, including 2 from another tenant. Policy must specify whether to **reject all** or **return per-object results**. Either works if specified, yet never leak or mutate the two forbidden invoices. Tests verify responses, storage artifacts, and post-processing side effects.

### Async Requests: Rights Can Change After Enqueue

A user has export rights at 09:00 yet goes through Mover at 09:01; the job runs at 09:05. Never assume the 09:00 check always suffices. Organizations must specify **runtime authorization**, URL issuance times, and who may download results. Tests must measure that exact contract, especially for sensitive reads/exports.

### Pre-Signed URLs and Revocability

A presigned URL can act as a **bearer capability** valid until expiry, depending on backend/object storage. If policy requires immediate blocking after Leaver, design TTLs, gateways, or revocation/rotation; never claim "removing the role invalidated all old links" when no mechanism backs it.

## 20. Java: Example Unit-Testable Policy Evaluator

The example below focuses on reading invoices, using Java records and JUnit to illustrate an independent test oracle. **This is a simplified model**, not a full production authorization service:

~~~java
import java.util.Set;

record Principal(
    String subjectId,
    String tenantId,
    boolean active,
    Set<String> roles
) {}

record Invoice(
    String id,
    String tenantId,
    String ownerId,
    boolean approved
) {}

final class InvoiceAuthorizationPolicy {
    boolean canRead(Principal subject, Invoice invoice) {
        if (subject == null || invoice == null
                || !subject.active() || subject.roles() == null) {
            return false;
        }

        return subject.roles().contains("FINANCE_INVOICE_READER")
            && subject.tenantId() != null
            && subject.tenantId().equals(invoice.tenantId())
            && invoice.approved();
    }
}
~~~

Unit tests:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.Set;

class InvoiceAuthorizationPolicyTest {
    private final InvoiceAuthorizationPolicy policy =
        new InvoiceAuthorizationPolicy();

    private final Principal readerA = new Principal(
        "person-a", "tenant-a", true,
        Set.of("FINANCE_INVOICE_READER"));

    @Test
    void allowsApprovedInvoiceInSameTenant() {
        Invoice ownTenant = new Invoice(
            "inv-a", "tenant-a", "person-other", true);
        assertTrue(policy.canRead(readerA, ownTenant));
    }

    @Test
    void deniesCrossTenantEvenWhenRoleMatches() {
        Invoice otherTenant = new Invoice(
            "inv-b", "tenant-b", "person-b", true);
        assertFalse(policy.canRead(readerA, otherTenant));
    }

    @Test
    void deniesRoleWithoutPermission() {
        Principal viewer = new Principal(
            "person-a", "tenant-a", true, Set.of("PORTAL_VIEWER"));
        Invoice invoice = new Invoice(
            "inv-a", "tenant-a", "person-a", true);
        assertFalse(policy.canRead(viewer, invoice));
    }

    @Test
    void deniesInactiveSubject() {
        Principal leaver = new Principal(
            "person-a", "tenant-a", false,
            Set.of("FINANCE_INVOICE_READER"));
        Invoice invoice = new Invoice(
            "inv-a", "tenant-a", "person-a", true);
        assertFalse(policy.canRead(leaver, invoice));
    }

    @Test
    void deniesMissingTenantOrUnapprovedResource() {
        Principal missingTenant = new Principal(
            "person-a", null, true,
            Set.of("FINANCE_INVOICE_READER"));
        Invoice draft = new Invoice(
            "inv-a", "tenant-a", "person-a", false);
        assertFalse(policy.canRead(missingTenant, draft));
        assertFalse(policy.canRead(readerA, draft));
    }
}
~~~

**Read code accurately within scope:** the policy above allows any **approved invoice in the same tenant** for a matching role; it **does not require owner equality** because the business example is a tenant-wide Finance Reader. If business rules require "owner only," add the owner condition and tests rather than assuming presence of `ownerId` means it was checked.

A real system also needs to:

- Read subject, tenant, and roles from a verified **trusted security context**, never client-supplied values.
- Check the exact **loaded resource** within the same transactional/security boundary.
- Combine token/scope, JML status, classification, SoD, purpose, and policy version.
- Guard against TOCTOU and test side effects on mutating methods.
- Include **API/PEP integration tests** proving controllers actually invoke the policy, not just passing unit tests.

## 21. Java/Spring Security: Testing Endpoints and Data

For an API using Spring Security, HTTP responses can be tested with **MockMvc** and Spring Security test post-processors. Below is an **illustrative snippet requiring proper app config, DB fixtures, and test dependencies**, not a standalone runnable test class:

~~~java
// Pseudocode close to Spring MVC test: requires MockMvc, test fixtures,
// Spring Security test dependency, and the real application endpoint.
@Test
void readerCannotReadInvoiceFromAnotherTenant() throws Exception {
    testFixtures.createInvoice("inv-b", "tenant-b", true);

    mockMvc.perform(get("/api/v1/invoices/{id}", "inv-b")
            .with(jwt()
                .jwt(jwt -> jwt
                    .subject("person-a")
                    .claim("tenant", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_invoice.read"))))
        .andExpect(status().isForbidden());

    // Important: verify no data leakage and zero side effects.
    auditAssertions.assertAuthorizationDenied(
        "person-a", "invoice.read", "inv-b");
}
~~~

**Note:** Spring Security's **`jwt()`** test helper can construct a mock authentication for controller tests **without performing real signature/JWT decoder validation**. Keep a separate suite with valid/invalid tokens covering issuer/audience/signature/expiry to test OAuth boundaries. The code above illustrates security-context setup and denied expectations; apps hiding resources with 404 should adjust assertions per contract.

### Why Must Side Effects Also Be Tested?

An endpoint might return 403 after already **updating the database**, emitting an event, or writing a file. Tests checking only HTTP status miss critical bugs. For writes, verify:

~~~text
Given: User lacks permission to update invoice inv-b.
When : Send PATCH with modified fields.
Then :
  - Policy decision = DENY
  - Response leaks no sensitive data
  - Invoice in database remains unchanged
  - No update message/event emitted
  - No export file or payment created
  - Audit records denied outcome without tokens
~~~

For queue-backed systems, tests must verify **queue state** and downstream side effects, not only the initial request transaction.

## 22. Property-Based, Metamorphic, and Mutation Testing

Authorization spans many combinations of roles, attributes, and resources. Hand-writing every case can be costly; supplement with **invariant-based** methods.

### Useful Invariants

1. **Tenant isolation:** if a tenant-A subject lacks cross-tenant permission, changing the resource to tenant B never yields ALLOW.
2. **Inactive dominance:** if the subject is no longer active, adding an ordinary role never flips a sensitive request to ALLOW.
3. **Missing attribute fails safe:** deleting a required attribute from trusted context never turns DENY into ALLOW.
4. **No unauthorized side effects:** every DENIED request leaves out-of-scope resources untouched.
5. **Role removal:** removing the sole entitlement granting an action eliminates effective access within SLA.
6. **SoD:** adding an Approver role cannot allow self-approval where policy prohibits it.
7. **Resource change:** if a resource rises to a higher classification threshold, the subject cannot retain stale cached access past limits.
8. **Delegation expiry:** expired time-bound grants never continue permitting actions.

**Do not assume permissions are always monotonic when adding roles.** SoD or explicit deny rules can make adding a role introduce a conflict that flips ALLOW to DENY. Invariants must derive from organizational policy, not false assumptions.

### Property-Based Testing

Generate structured random inputs: multiple tenants, owners, groups, time windows, resource states, and role assignments. Assert invariants and save **seeds/fixtures** on failure for reproduction.

### Metamorphic Testing

Apply controlled changes to **one attribute** of an otherwise permitted request:

- Change tenant from A to B → expect DENY without cross-tenant grant.
- Change resource owner to someone else → expect DENY under owner-only policy.
- Change `employmentStatus` to INACTIVE → DENY.
- Shift `requestTime` past `expiresAt` → DENY.
- Drop a required scope → DENY.

### Mutation Testing

Mutate **policy code** in a test branch—such as removing a tenant check or flipping an active check operator. The unit/integration test suite must **catch the mutation**. Mutation testing does not replace security reviews, yet pinpoints gaps in test coverage.

## 23. Measuring Coverage and Organizing CI/CD

Do not measure authorization coverage solely by executed code lines. Track at least four axes:

\[
\text{Coverage Dimensions} =
\{\text{Principal}, \text{Action}, \text{Resource}, \text{Context}\}
\]

For distributed systems, add **lifecycle state, channel/transport, and target system**. A coverage table might track:

| Scope | Unit | API integration | JML/E2E | Owner |
| --- | --- | --- | --- | --- |
| Invoice read tenant isolation | PASS | PASS | PASS after Mover | Finance team |
| Payment approval SoD | PASS | PASS | PASS after role change | Finance + IAM |
| Admin grant/revoke role | PASS | PASS | PASS | IAM platform |
| SaaS local ACL drift | Partial | Partial | No readback yet | App owner |
| Service principal cross-env | PASS | PASS | PASS | Platform security |
| Export via asynchronous job | PASS | In progress | BLOCKED coverage | Data platform |

**Coverage gaps must be documented explicitly**, never assuming total safety while endpoints or targets remain unverified.

### Recommended Test Pipeline

~~~mermaid
flowchart TD
    PR["Pull request / Policy change"] --> U["Unit tests + property checks"]
    U --> I["API integration + authz matrix"]
    I --> S["Security contract tests / token validation"]
    S --> D["Deploy staging with test identities"]
    D --> J["JML/SCIM/SSO propagation tests"]
    J --> F["Fault / cache / async tests"]
    F --> R{"All required gates pass?"}
    R -->|Yes| A["Approve release + audit evidence"]
    R -->|No| B["Block release / documented exception"]
~~~

Operational principles:

- Run fast suites **on every PR**; run heavy E2E/JML flows periodically and before major policy changes.
- Keep test data **isolated**; never use real user tokens or production customer data.
- Policy changes need **versions, reviewers, and rollback plans**; update tests per approved requirements.
- Run canary/negative tests post-deploy to catch PEPs missing policies or out-of-sync caches.
- Never let **test exceptions** become permanent holes: every skipped test needs an owner, justification, scope, and expiry date.

### Avoiding Data Leaks Through Test Artifacts

Traces, logs, screenshots, HAR files, assertion dumps, and CI artifacts can capture **access tokens, session cookies, PII, or secrets**. Redact sensitive data, use synthetic test accounts, enforce retention, and restrict access. Evidence must support traceability **without turning test storage into a credential leak**.

## 24. Auditing and Observability of Authorization Decisions

Good logs explain **why a request was allowed or denied** without storing raw tokens and full payloads.

~~~yaml
eventType: AUTHORIZATION_DECISION
correlationId: req-2026-4821
subjectRef: test-user-a
clientRef: expense-portal
action: invoice.read
resourceRef: inv-b
resourceTenant: tenant-b
policyVersion: finance-authz-v5
decision: DENY
reasonCode: TENANT_MISMATCH
decisionSource: finance-api-pep
observedAt: "2026-11-23T03:00:00Z"
~~~

This data is illustrative. In real environments, `resourceRef` and tenant IDs can also be sensitive; logs need access controls and retention bounds. **Never store access/refresh tokens, authorization codes, passwords, API keys, or private keys.**

### When Outcomes Are Unexpected

A request that should return DENY yet returns ALLOW must record full forensic clues:

1. Who was the actual subject, and which source verified them?
2. Which client, issuer, audience, and timestamps applied to the token/session?
3. Which PEP processed it, and which policy version was used?
4. Which tenant/owner actually held the resource at check time?
5. Were there cached decisions/groups/ACLs or unsynced IAM events?
6. Was there a bypass path, admin override, or direct service call?
7. Did any side effects occur before denial?

These details help distinguish **policy bugs**, **enforcement bugs**, **data errors**, **propagation outages**, and **abuse**.

### Metrics to Track

- **Authorization test coverage:** share of critical principal–action–resource–context combinations covered by positive/negative tests.
- **BOLA/BFLA regression incidents:** privilege-bypass paths discovered per release.
- **Cross-tenant violations:** attempts or failures returning cross-tenant data.
- **Revocation latency:** time from Mover/Leaver `effectiveAt` to verified DENY at each PEP.
- **Decision drift:** PDP/PEP results diverging from desired state or across regions.
- **Unverified endpoints/targets:** APIs, workers, SaaS, or legacy services lacking evidence.
- **Policy exceptions aging:** overdue exceptions lacking owners or compensating controls.
- **False deny rate:** valid tasks wrongly blocked, hurting operations and usability.
- **Authorization outage fail-safe compliance:** PEP behavior during PDP/PIP failures.

Do not optimize KPIs purely for a **high DENY rate**; accurate ALLOW decisions and business continuity are part of authorization quality.

## 25. Practice Scenario: Testing a Mover from Sales to Finance

### Context

A company uses centralized **IdP/SSO**, IAM/IGA for role management, and SCIM to sync accounts with CRM and Finance apps. User **An** in Sales (tenant A) previously could:

- Read and export customers An managed in CRM.
- View Sales documents shared via groups and several direct ACLs.
- Read a service-account secret used by a Sales integration job.

On December 1, An transfers to Finance. New rights include reading approved Finance invoices in tenant A; **An cannot self-approve payments**. Old Sales rights must be revoked within SLA, including direct grants or issued sessions/tokens.

### Step 1 — Establish Desired State

~~~text
BEFORE MOVE:
  Sales.CRM.Customer.Read         ALLOW (by owner/tenant)
  Sales.CRM.Customer.Export       ALLOW (by role and scope)
  Sales.Drive.Read                ALLOW (group / ACL)
  Sales.ServiceSecret.Read        ALLOW (by delegation)
  Finance.Invoice.Read            DENY
  Finance.Payment.Approve         DENY

AFTER MOVE (once policy takes effect):
  Sales.CRM.Customer.Read         DENY
  Sales.CRM.Customer.Export       DENY
  Sales.Drive.Read                DENY (except approved handover)
  Sales.ServiceSecret.Read        DENY
  Finance.Invoice.Read            ALLOW (right tenant, approved)
  Finance.Payment.Approve         DENY
~~~

These permissions are business assumptions; the test oracle must be owner-approved before execution.

### Step 2 — Prepare Fixtures and Baseline

In staging, create:

1. User An in Sales tenant A.
2. User **Mai** in Sales tenant B.
3. Customer **customer-a** owned by An and **customer-b** owned by Mai.
4. Invoice **invoice-a** in Finance tenant A and **invoice-b** in tenant B.
5. One Sales folder granted via group and one via direct ACL.
6. Service principal **sales-sync** with its own owner and vault access.

Before Mover, confirm **positive controls**: An reads customer-a but not customer-b; Mai cannot view customer-a; An cannot approve invoices without permission. Never use real accounts or data.

### Step 3 — Trigger Mover and Capture Timestamps

IAM receives the event with **stable subject ID, revision, effectiveAt, and approval**. IGA computes desired state, strips Sales groups, revokes direct ACLs and vault rights, and grants scoped Finance permissions. SCIM syncs SaaS. Retain a test session/token created **before the role switch** to probe residual access.

### Step 4 — Verify APIs and Effective Permissions

| Probe | Expected Post-Mover | Evidence |
| --- | --- | --- |
| An reads customer-a with new session. | DENY | API decision + zero data body exposed. |
| An reads customer-a with pre-Mover token. | DENY within SLA | Timestamp, safe token metadata, and PEP log. |
| An invokes async CRM export. | DENY | No job, file, or unauthorized event created. |
| An reads direct-ACL Sales folder. | DENY barring time-bound exception. | Actual ACL readback and resource check. |
| An reads `sales-sync` secret. | DENY | Vault decision and workload owner check. |
| An reads APPROVED `invoice-a`. | ALLOW | Right tenant Finance scope/role. |
| An reads tenant B `invoice-b`. | DENY | ABAC tenant isolation. |
| An approves own payment. | DENY | SoD and zero side effects. |
| An approves someone else's payment lacking role. | DENY | Function-level authorization. |
| Mai keeps reading valid `customer-b`. | ALLOW | Positive control, no collateral breakage. |

### Step 5 — Inject Distributed Faults

Simulate a slow SCIM connector, stale PDP cache, and replayed Mover event. Record time until each PEP blocks Sales access. If rights stay permitted past SLA, the test **FAILS** and the workflow must alert and remediate; never mark PASS solely because the IdP removed the group.

### Step 6 — Subsequent Leaver

Later, An leaves the company. Verify:

- IdP account allows no new logins.
- Refresh tokens/grants are revoked per AS capabilities.
- Old access tokens/sessions stop working at Finance APIs within SLA.
- Local SaaS accounts and ACLs hold zero access.
- Service principal/secret ownership transfers or credentials are handled per risk.
- All mandatory targets have **readback or effective-access evidence**.

**Scenario takeaway:** testing Mover/Leaver cannot look solely at IdP group memberships. Verify **each business action path**, readable/exportable data, tokens/sessions, and side effects.

## 26. Minimum Regression Test Matrix

The table below is a test framework customizable to real apps and policies. Each case needs **test principals/resources**, expected decisions, evidence, and an owner.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| A01 | User with valid role reads valid same-tenant resource. | ALLOW, right data, no excess access. |
| A02 | User lacking role reads same-tenant resource. | DENY, no data leaked. |
| A03 | User with role accesses other-tenant resource. | DENY via tenant isolation. |
| A04 | User A reads User B's object under owner-only policy. | DENY BOLA. |
| A05 | Regular user calls admin role-assignment API. | DENY BFLA. |
| A06 | Viewer user sends PATCH/DELETE instead of GET. | DENY even when hidden in frontend. |
| A07 | User calls bulk endpoint including one forbidden ID. | Forbidden object neither returned nor mutated; rest follows contract. |
| A08 | Search/list filters/pagination aim at another tenant. | Leak zero unauthorized records or metadata. |
| A09 | PDF/CSV export covers out-of-scope resources. | Zero forbidden rows/columns/data in artifact. |
| A10 | APPROVE requested on DRAFT resource. | DENY if workflow approves only PENDING. |
| A11 | Requester self-approves own invoice. | DENY per SoD, zero side effects written. |
| A12 | Approver role expired while token remains unexpired. | DENY per timestamp and revocation SLA. |
| A13 | User lacks trusted `tenantId` in security context. | DENY/fail-safe, never wildcard. |
| A14 | Body sends `isAdmin=true` or another `ownerId`. | Server ignores/rejects mass assignment. |
| A15 | JWT has wrong audience or issuer. | Token verifier rejects request. |
| A16 | OIDC ID token submitted in place of access token. | API rejects wrong token type. |
| A17 | Valid access token has scope yet lacks business role. | DENY at authorization layer. |
| A18 | Leaver uses access token issued before departure. | Blocked per SLA and RS mechanisms. |
| A19 | IdP group removed while SaaS keeps direct role/ACL. | Detect drift; effective access no longer violates policy. |
| A20 | Mover gets new role while old role triggers SoD conflict. | Zero window ALLOWing both conflicting rights. |
| A21 | Stale Mover event arrives after Leaver. | Does not restore rights; revision/current-state protects. |
| A22 | SCIM target returns success yet role fails readback. | Status stays unverified; retry/escalate. |
| A23 | PDP times out accessing sensitive data. | Never auto-allow; distinguish technical fault from policy deny. |
| A24 | Cached role stays stale after revocation. | Blocked within approved propagation/SLA threshold. |
| A25 | Staging service token calls production API. | DENY audience/environment/trust mismatch. |
| A26 | Userless workload token hits endpoint needing user delegation. | DENY or require valid delegation policy, never spoof user. |
| A27 | User lost vault rights while retaining old client secret. | Detect credential risk and verify rotation/revocation per policy. |
| A28 | Valid JWT signature, account currently suspended. | DENY business actions despite unexpired token. |
| A29 | GraphQL nested field or mutation lacks role. | Neither exposes nor mutates unauthorized data. |
| A30 | Async export executes after user Leaver. | Neither executes nor serves results against policy at runtime/download. |
| A31 | Old presigned URL used post-revocation. | Obeys TTL/revocation contract; document coverage gap if unblocked. |
| A32 | Direct object ACL grant remains despite group removal. | No effective permission outside approved exceptions. |
| A33 | Two requests approve the same invoice concurrently. | No double-approval; verify state and rights at commit. |
| A34 | Negative test returns 503 due to service fault. | Do not count as authorization PASS; check positive control. |
| A35 | Refactor accidentally drops permission annotation on controller. | API integration regression catches bypass. |
| A36 | Temporary permission exception expired. | DENY past expiry, audited properly. |
| A37 | Token/role supplied via self-asserted client header. | Untrusted headers never govern decisions. |
| A38 | Rightly privileged user hits broken policy context. | Safe status returned, root cause logged, prolonged false deny prevented. |
| A39 | Admin-privileged Service A calls Service B while user caller lacks permission. | Prevents confused deputy; distinguishes actor and service. |
| A40 | New Joiner account before effective date. | Cannot exercise business access yet, even if pre-provisioned. |

### How to Use the Matrix

- Map test IDs to **requirements, policy rules, APIs, and owners**.
- Run at least one positive case and a matching negative case for critical actions.
- Ensure test data **distinguishes** permission denial from missing objects.
- Record **policy version, environment, client, expected/actual, timestamp, and evidence**.
- When a case FAILs, isolate whether **PEP, PDP, PIP, token, cache, or business data** caused the mismatch.
- For JML, measure **`verifiedAt`** at every target, not merely outbound request status.

## 27. Common Mistakes When Testing Authorization

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only admin users that always succeed. | Misses open horizontal or vertical privileges. | Include low-privilege, peer-owner, and cross-tenant principals. |
| Testing only hidden UI menus. | Direct APIs remain callable. | Test PEP via HTTP/gRPC/GraphQL and async paths. |
| Using policy code itself to compute expected results. | Tests share code bugs, yielding false confidence. | Derive oracle from approved business requirements/matrices. |
| Asserting only HTTP 403. | Request might have mutated DB before returning error. | Assert DB/message/file and audit side effects. |
| Using mock JWTs for all tests. | Misses signature, issuer, audience, or token confusion. | Maintain a separate real JWT/introspection validation suite. |
| Treating 404/503 as safe deny. | Infrastructure errors mistaken for authorization. | Positive controls and policy decision evidence. |
| Checking only IdP group membership. | Direct ACLs, SaaS roles, tokens, or sessions keep rights. | Verify effective access at resources and SP/RS. |
| Skipping machine/service accounts. | Overprivileged workloads go untested. | Test service identities, client scopes, and delegated access. |
| Lacking multi-tenant fixtures. | Cross-tenant BOLA stays hidden. | Isolate at least two tenants with matching resource structures. |
| Skipping out-of-order event tests. | Leaver rights can be re-granted. | Test revisions/idempotency and out-of-order replay. |
| Not measuring revocation lag. | Mover/Leaver marked done while tokens still work. | Test against `effectiveAt` and SLAs. |
| Checking only HTTP sync status. | SCIM returns success while permissions lag. | Readback, reconciliation, and permission probes. |
| Testing with real data/tokens. | PII and credential leaks, privacy violations. | Use test identities, synthetic data, and artifact redaction. |
| Allowing on PDP errors to "keep uptime." | Dependency faults open sensitive access. | Fail-safe policies and fault-injection tests. |
| Lacking owners for test gaps. | New endpoints ship unchecked. | Ownership matrix and release gates. |

## 28. Authorization Test Suite Acceptance Checklist

Before treating an authorization implementation as satisfactory, verify:

1. **Policies and scope:** are versioned requirements, action lists, and resource types confirmed?
2. **Subject trust:** are users/workloads verified at the IdP or auth layer with right issuer/audience/client?
3. **Roles and attributes:** does permission data come from trusted IGA/directory/PIP sources rather than client claims?
4. **Allow and deny:** does each sensitive action have both positive controls and negative tests?
5. **BOLA/BFLA:** are cross-owner, cross-tenant, low-to-high roles, and alternate HTTP methods tested?
6. **RBAC/ABAC/ReBAC:** are nested grants, direct ACLs, missing attributes, SoD, and resource states tested?
7. **PEP coverage:** do APIs, batch, GraphQL, background jobs, exports, and admin paths all enforce checks?
8. **No side effects on DENY:** are DB, queues, files, and downstream actions verified unchanged?
9. **JML:** are pre-effective Joiner, Mover losing old rights, Leaver blocked, and Rehire not auto-restoring tested?
10. **Sessions/tokens:** are access tokens, refresh tokens, SSO sessions, and local SaaS sessions tested at right boundaries?
11. **SCIM and reconciliation:** are readbacks and effective access verified across target systems?
12. **Service accounts:** are client credentials, vaults, workload delegation, and indirect rights tested?
13. **Fault handling:** are PDP/PIP timeouts, stale caches, out-of-order events, network partitions, and policy rollouts tested?
14. **Concurrency:** are sensitive actions protected from races/TOCTOU and double-commits?
15. **CI/CD:** do mandatory tests run automatically with owners, regression evidence, and policy versions?
16. **Audit/no secret leaks:** do decision logs record metadata without storing tokens or unnecessary PII?
17. **Coverage gaps:** do unverified endpoints/targets have owners, deadlines, and compensating controls?
18. **Closing outcomes:** is **VERIFIED** reported only with independent evidence rather than merely connector/API success codes?

**Acceptance principle:** **Right ALLOW** must serve business needs; **right DENY** must block both access and side effects; and **revoked permissions** must genuinely lose effect at enforcement points within committed timelines.

## 29. Self-Check Questions

**Q1.** Can a user with a valid token and scope `invoice.read` read every invoice?

**A:** No. The Resource Server must also check role, tenant, owner/relationships, resource state, and current policy. Scopes do not replace business authorization.

**Q2.** Is testing that the "Delete user" button is hidden for Viewer sufficient?

**A:** No. Call the backend/admin endpoint with a Viewer principal in a test environment and verify the request is rejected **before** any side effects occur.

**Q3.** How does BOLA differ from BFLA?

**A:** BOLA occurs when a subject accesses an **unauthorized object** even if the endpoint/action is valid. BFLA occurs when a user invokes a **function** reserved for higher roles. An app can suffer from both.

**Q4.** Why doesn't an HTTP 404 prove an authorization test passed?

**A:** The object might not exist or the URL might be wrong, rather than policy denying it. You need existing fixtures, positive controls, and evidence of decision/no side effects.

**Q5.** A Mover user was removed from the Sales group in the IdP. Why still call the CRM API to test?

**A:** The CRM may hold direct roles, ACLs, group caches, sessions, or issued tokens. Checking only IdP groups does not prove **effective access** in CRM is gone.

**Q6.** Should decisions default to ALLOW when the PDP times out to avoid disrupting services?

**A:** No. Follow approved fallback/fail-safe policies, normally denying sensitive actions when permissions cannot be verified, while distinguishing outages from policy denials.

**Q7.** Why does testing service accounts differ from regular users?

**A:** Workloads may use Client Credentials or managed identities with no interactive user. They need separate client/workload policies, tenants/scopes, and must not derive human user roles from machine tokens.

**Q8.** Policy unit tests PASS, yet the actual endpoint skips calling the policy. Is the result safe?

**A:** No. Integration/API tests are required to prove every PEP enforces checks, including alternate endpoints and background code paths.

**Q9.** If a user's permissions are revoked while an export job is queued, where must permissions be checked?

**A:** Depending on business contract and risk, checks are typically needed at job creation and/or execution, artifact generation, and download. Tests must prove access does not outlive allowed windows.

**Q10.** Can Leaver be marked VERIFIED when SCIM returns HTTP 204 while refresh tokens still work?

**A:** No. SCIM status is only part of the workflow. Check credentials, sessions, and effective access at the AS/RS or SaaS per scope and SLA.

**Q11.** Why can adding a new role cause a decision to become DENY even though the user gained rights?

**A:** Some policies enforce **Separation of Duties** or explicit denies. Adding a conflicting role does not necessarily increase permissions monotonically; tests must follow exact rules.

**Q12.** What should authorization test results log to aid auditing?

**A:** Test case, policy version, trusted principal reference, action/resource, environment, expected/actual, reason code, timestamp, correlation ID, and side-effect state. Never store real passwords, access tokens, or private keys.

---

**Key Takeaways:** **Authorization testing proves every request has the right permissions on the right resource, right tenant, and right time—not just that the user logged in.** A strong strategy starts from the **Subject–Action–Resource–Context matrix**, tests both **ALLOW and DENY**, covers **BOLA/BFLA, RBAC/ABAC/ReBAC, sessions/tokens, workloads, and all API paths**, and reconciles **Joiner–Mover–Leaver** state at enforcement points. Only when old rights are truly blocked, new rights stay within approvals, and every result carries safe evidence does an organization keep **residual access** under control.
