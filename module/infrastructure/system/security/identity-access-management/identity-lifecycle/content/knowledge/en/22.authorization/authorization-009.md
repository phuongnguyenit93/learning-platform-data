# Authorization Failure: Identifying, Handling, and Preventing Permission Errors in IAM Identity Lifecycles

## 1. What Is an Authorization Failure?

In **Identity and Access Management (IAM)**, *authorization* is the process of deciding whether a **subject** is permitted to perform an **action** on a **resource** within a specific **context**. **Authorization failure** is an umbrella term for situations involving unsatisfactory authorization decisions or enforcement. The term must be clarified before acting, because not every case is a security vulnerability.

For example, employee An signs in successfully via Single Sign-On (SSO), yet an API returns HTTP 403 when An tries to view a report outside organizational scope. If An truly lacks permission to read that report, this is a **legitimate denial**. If An holds valid approved access yet the system still denies, that is a **provisioning/sync or policy-evaluation bug**. More seriously, if the API lets An read another organization's report merely because An logged in successfully, that is an **unauthorized allow** risking data exposure.

### Three Cases to Distinguish

| Case | Expected | Actual | Assessment |
| --- | --- | --- | --- |
| **Legitimate denial** | DENY | DENY | Authorization controls are working per policy |
| **False denial** | ALLOW | DENY | Functional or provisioning defect, risking work disruption |
| **Unauthorized allow** | DENY | ALLOW | Security violation risking privilege escalation or data exposure |
| **Unverified decision** | Undetermined | UNKNOWN/ERROR | Must not treat ALLOW or DENY as proven |

Moreover, HTTP 403 can be the **outcome of a functioning protective control**, not evidence the system was compromised. Meanwhile, failing to reach the policy engine is a **technical error in deciding access**, requiring safe fallback policies.

In the **Joiner–Mover–Leaver (JML)** model, authorization failures appear when newcomers lack provisioned access, role-changers retain old rights, or departed staff retain residual access paths. This lesson connects **HRIS, IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and account reconciliation** to handle all three discrepancy types.

## 2. Distinguishing Authentication, Authorization, and Provisioning

A person may authenticate successfully yet lack permission for the requested operation. Conversely, permission tables may record a valid entitlement while the user has not yet met authentication requirements.

| Concept | Primary Question | Typically Involved Components | Example |
| --- | --- | --- | --- |
| **Authentication (AuthN)** | Who is the subject and how did they prove it? | Identity Provider (IdP), authenticators, MFA, SSO | An logs in with a passkey |
| **Authorization (AuthZ)** | What is the subject allowed to do on which resource? | Policy engine, API, RBAC, ABAC, ACL | An may read Atlas reports, not delete them |
| **Provisioning** | Were accounts/groups/rights created or updated at targets? | IAM/IGA, SCIM, admin APIs | Creating An's account in the analytics app |
| **Reconciliation** | Does actual state match desired permissions? | IAM, connectors, target apps, audit | Discovering an admin role still active post-Mover |

**Strong MFA does not create permissions.** An employee authenticating with a security key still cannot view HR records without approval. **Successful SCIM Create does not mean entitlements were granted**, and **SCIM deactivate does not guarantee tokens/sessions have expired**.

### Why Does This Distinction Matter During Incident Triage?

If login fails because the account is locked, the AuthN team inspects IdP status. If login succeeds yet the API returns 403 due to a missing role, the IAM/IGA team or resource owner checks entitlement sources. If the user holds the right role yet the API still denies due to tenant mismatch, inspect **resource context** rather than hastily granting a broader role.

**Never fix a 403 error by automatically granting admin privileges**; that can turn a functional defect into a privilege incident.

## 3. Authorization Decision and Enforcement Model

A typical access request must establish:

1. **Subject:** which employee, partner, workload, or OAuth client is acting?
2. **Action:** READ, WRITE, DELETE, APPROVE, ADMIN, or specialized operation?
3. **Resource:** which report, repository, invoice, HR record, or API object?
4. **Context:** tenant, organization, project, time, employment status, authentication level, device posture, and environment?
5. **Policy/entitlement:** which roles, grants, scopes, approvals, and conditions are active?

Logical model:

~~~text
ALLOW if and only if:
    identity_or_client_is_valid
    AND authentication_meets_requirement
    AND access_token_is_valid_for_this_resource_server
    AND required_scope_is_granted_when_applicable
    AND subject_has_current_role_or_entitlement
    AND resource_is_within_authorized_scope
    AND contextual_policy_conditions_are_satisfied
    AND no_higher_priority_deny_applies

OTHERWISE:
    DENY or return verification error per policy
~~~

This is a conceptual model, not a rigid expression for every application. For instance, systems not using OAuth skip OAuth scope checks, yet still must authenticate the subject and verify exact resource permissions.

### Components in a Policy Architecture

| Component | Role | Risk When Misbehaving |
| --- | --- | --- |
| **Policy Administration Point (PAP)** | Policy management/update workflow | Wrong rules, missing approvals, or uncontrolled edits |
| **Policy Decision Point (PDP)** | Evaluates requests and returns ALLOW/DENY | Missing attributes, stale policies |
| **Policy Enforcement Point (PEP)** | Enforces decisions at API/gateway/service | Fails to block requests despite PDP DENY |
| **Policy Information Point (PIP)** | Supplies attributes/relationships for decisions | Stale HR status, organization, or entitlements |
| **IAM/IGA** | Governs permission sources, approvals, lifecycle | Wrong target permissions or unrevoked access |
| **Resource owner** | Confirms who needs access to resources | Over-scoped approvals or skipped reviews |

The PEP must enforce along the **actual access path**. If the frontend hides a DELETE button while the API still accepts DELETE from a read-only account, that is an **enforcement failure** even if the UI looks right.

## 4. Request Flow with Authorization Checks

~~~mermaid
sequenceDiagram
    actor U as User
    participant App as Application
    participant IdP as IdP / Authorization Server
    participant API as API / PEP
    participant PDP as PDP / Policy Service
    participant Data as Entitlement & resource sources
    U->>App: Sign in or use existing session
    App->>IdP: SSO/OIDC when authentication needed
    IdP-->>App: Protocol-compliant assertion / token
    U->>App: Request to view report
    App->>API: Request with valid credential
    API->>API: Verify token, issuer, audience, expiry
    API->>PDP: Subject, action, resource, context
    PDP->>Data: Fetch roles, tenant, ownership, current state
    Data-->>PDP: Authoritative attributes and entitlements
    PDP-->>API: ALLOW / DENY / evaluation error
    alt Permitted
        API-->>App: Return permitted resource
    else Denied or unable to verify
        API-->>App: Appropriate error, no sensitive data returned
    end
~~~

In practice, the PDP can sit inside the application and the PIP can be a cache or database. Do not treat the diagram as requiring separate microservices. What is mandatory is that **decisions are verified, enforced consistently, and traceable**.

## 5. HTTP 401, 403, and 404: Reading Responses Accurately

**Not every authorization failure returns 403**, and not every 403 is a code bug.

| Status | Typical Meaning | Example | Investigation Path |
| --- | --- | --- | --- |
| **401 Unauthorized** | Missing or invalid authentication info for resource | Expired access token, bad signature, omitted token | Check AuthN/token/issuer/audience and issuance |
| **403 Forbidden** | Server understands request yet disallows access | Missing scope, role, tenant, entitlement, or policy deny | Check policy and effective permissions |
| **404 Not Found** | Resource not found or intentional hiding of resource existence | Nonexistent report ID; system hides cross-tenant report | Check resource ownership, avoid data leaks |
| **400 Bad Request** | Malformed request | Missing ID or invalid parameter format | Fix request; never escalate privileges |
| **409 Conflict** | Resource state conflict | Business operation hits version conflict | Handle transaction/business constraints |
| **429 Too Many Requests** | Rate limiting | Excessive API calls | Tune backoff and rate-limiting policies |
| **5xx** | Server/dependency error | Unreachable PDP, system error | Monitor and handle safely; never flip to ALLOW |

The HTTP name **401 Unauthorized** can mislead: it usually denotes **authentication**. **403 Forbidden** aligns closer with **authorization denial**. APIs may return **404** to avoid disclosing unauthorized resources, yet must still perform backend permission checks.

### OAuth Bearer Token: Insufficient Scope

For APIs using OAuth 2.0 Bearer tokens, a valid token lacking required scope can return **403** with **insufficient_scope** per RFC 6750:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports", error="insufficient_scope", scope="reports:read"
~~~

Avoid returning internal details like secret admin group names, others' role lists, or HR records in error messages. Show users just enough to know where to request access, keeping diagnostic details in access-controlled logs.

## 6. Four Main Root-Cause Categories of Authorization Failure

Failures can be grouped by where discrepancy arises:

| Category | Example | Verification Method |
| --- | --- | --- |
| **Entitlement drift** | IAM approved a role yet the app lacks it; or old rights not deleted | Compare expected vs. observed in IdP/apps |
| **Policy error** | Overly broad allow rule, skipped deny condition | Test policies with allow/deny suites |
| **Enforcement error** | API lacks object-level check, admin route skips middleware | Test APIs and backend call paths |
| **Context/identity error** | Wrong tenant, mislinked identity correlation, wrong-audience token, or stale claims | Verify stable IDs, attribute sources, and freshness |

Many incidents combine multiple causes. For example, an app has **wrong role mapping** and the **API skips tenant checks**, letting a member of group A access data in B.

A log entry stating only `access_denied` cannot explain root cause. Record **policy version, target resource, action, subject, safe denial reason, and correlation ID**.

## 7. RBAC: Role Errors and Excess Privileges

**Role-Based Access Control (RBAC)** structures permissions around roles. Roles may be granted via IdP groups, IAM/IGA configs, or application stores. A role is **not necessarily equivalent** across all systems.

Example:

| Subject | Approved Role | Action | Expected |
| --- | --- | --- | --- |
| An | ReportReader | READ report in An's project | ALLOW |
| An | ReportReader | DELETE report | DENY |
| Binh | ReportEditor | UPDATE report in right project | ALLOW per extra conditions |
| Binh | ReportEditor | READ another project's report | DENY |
| System Admin | SystemAdmin | Modify config within assigned scope | ALLOW when privileged policy satisfied |

Typical RBAC errors:

- Wrong role assigned due to inaccurate SCIM/IdP **group mapping**.
- Overly broad roles like `admin` used hastily to resolve "missing permission" tickets.
- Nested roles or **inheritance** creating unintended privileges.
- Old roles not revoked on Mover, causing **privilege accumulation**.
- Applications trusting **roles from client requests** instead of authoritative sources.
- Roles checked in the UI yet **unenforced at the API**.

**A role has meaning only when resource and scope are established.** `ProjectAdmin` on project Atlas does not automatically administer project Nova or another tenant.

## 8. ABAC: Incorrect, Stale, or Missing Attributes

**Attribute-Based Access Control (ABAC)** decides access from subject, resource, action, and context attributes. Each field needs an **authoritative source**.

| Attribute | Suggested Source | Risk |
| --- | --- | --- |
| employmentStatus | HRIS/sponsor source | Leaver still treated as ACTIVE |
| organizationId | Trusted organization membership source | Accessing wrong legal entity/tenant data |
| projectAssignment | Authoritative project system | Mover keeps old project rights |
| resourceClassification | Resource catalog/data owner | Exposing sensitive data against policy |
| approvalUntil | IGA/approval workflow | Temporary access never expires |
| authenticationAssurance | IdP/verifier per trust contract | Permitting privileged actions without MFA |
| deviceTrust | Trusted device management platform | Relying on self-asserted or expired signals |

**A missing attribute does not imply a safe default value.** If an API cannot determine the request's `organizationId`, never invent a default organization or allow cross-tenant access. When policy sources are unavailable, systems must follow approved failure rules prioritizing protection of sensitive resources.

### Example ABAC Condition

~~~text
ALLOW report READ IF:
    identity.employmentStatus == ACTIVE
    AND identity.organizationId == report.organizationId
    AND report.projectId IN identity.approvedProjects
    AND identity.hasRole("Analyst", report.projectId)
    AND report.classification <= identity.clearance
    AND currentTime < identity.assignmentExpiry
    AND noExplicitDenyApplies
OTHERWISE DENY
~~~

Notation above is illustrative. Never use alphabetical string ordering for classification labels unless the system defines an **explicit data hierarchy**. Attributes must update on **Joiner/Mover/Leaver** and support cache invalidation when rights must change quickly.

## 9. ACLs and Subject-Resource Relationships

Beyond RBAC/ABAC, many apps use **Access Control Lists (ACLs)**, ownership, or **Relationship-Based Access Control (ReBAC)**.

Example: a document may be shared directly with An even if An is outside the project group. When An changes teams, removing group membership does not necessarily remove the **direct ACL**. Evaluating authorization solely from IdP groups can miss residual access.

Cases to inspect:

- **Owner:** does the owner have rights to modify, share, or transfer ownership?
- **Direct share:** are directly shared accounts time-bound and justified?
- **Inherited access:** which rights inherit from folders, parent groups, or organizations?
- **Group nesting:** do nested groups grant unexpected additional rights?
- **Delegated access:** can delegates act only within exact scope and duration?
- **Cross-tenant sharing:** are external users approved by the resource-owning organization?

**Reading group lists is insufficient to conclude effective permissions** when apps support other grant paths. Reconcile the exact ACL/ownership mechanisms the application enforces.

## 10. Object-Level and Function-Level Authorization

Two easily overlooked check layers:

1. **Function-level authorization:** may the subject invoke that function/endpoint? For example, regular staff may not call role-management APIs.
2. **Object-level authorization:** may the subject perform that action **on that specific object**? For example, an Analyst may read only reports in projects they belong to.

A common bug is an API checking "is logged in" and then fetching objects by ID without comparing against caller permissions. This is addressed under **IDOR (Insecure Direct Object Reference)** or **Broken Object Level Authorization (BOLA)**.

Example valid API call:

~~~http
GET /api/organizations/org-a/reports/42 HTTP/1.1
Host: reports.example.invalid
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
~~~

**org-a** and **42** supplied by the client are merely **requested resource identifiers**, not proof of access. The API must confirm report 42 genuinely belongs to org-a and the subject has a valid access relationship to it. Swapping IDs in the URL must never manufacture permissions.

### Illustrative Decision Matrix

| Identity | Function | Object | Expected Outcome |
| --- | --- | --- | --- |
| Analyst A | READ report | Report in project A | ALLOW if eligible |
| Analyst A | READ report | Report in project B | DENY |
| Analyst A | DELETE report | Report in project A | DENY if lacking delete rights |
| ProjectAdmin A | UPDATE access | Project A only | ALLOW if having admin rights and step-up |
| ProjectAdmin A | UPDATE access | Project B | DENY |
| Leaver identity | READ report | Any report tied solely to ended employment | DENY |

Organizations should test **both allowed and denied scenarios**, rather than testing APIs only with admin accounts.

## 11. Multi-Tenant Isolation: Cross-Organization Authorization Errors

In multi-organization systems, **tenant isolation** is a critical authorization boundary. One user may belong to multiple organizations, yet memberships and roles typically differ per organization.

For instance, An is an Analyst in **org-a**, while Binh is an Analyst in **org-b**. Even if An's token has `reports:read`, that **does not grant access** to org-b reports. The API must:

1. Validate token issuer and audience.
2. Derive stable subject from trusted sources, never from body-claimed `userId`.
3. Determine the resource's true owning tenant on the backend.
4. Check membership/role/entitlement **within that exact tenant**.
5. Apply resource attributes and extra ABAC conditions.
6. Return DENY/404 as appropriate if any condition fails.

**Never treat headers like `X-Tenant-Id` or query parameters as proof of authorization.** They may select a requested context, yet must be cross-checked against verified identity and permissions.

If a user belongs to both A and B, never let an admin role in A apply by default in B. Even a **properly scoped grant** must stay bounded to its tenant/resource.

## 12. OAuth 2.0, OIDC, Scopes, and Authorization Failures

**OAuth 2.0** enables clients to obtain tokens bounded by grant, audience/resource, and scope per authorization server capabilities. **OpenID Connect (OIDC)** supports user authentication and delivering identity results to apps.

For a resource server receiving access tokens, key checks include:

| Check | Reason |
| --- | --- |
| Trusted issuer | Token issued by an approved source |
| Signature or introspection | Proof of valid token per chosen model |
| Audience/resource binding | Token genuinely intended for this API |
| Expiry/not-before where applicable | Token within valid window |
| Scope | Token carries the API capability requested |
| Subject/client identity | Identifies caller and grant type |
| Role/entitlement/tenant | Has permissions on the specific resource |
| Revocation/freshness | Token, grant, or rights not revoked |

**ID tokens must not replace API access tokens.** `openid` and profile scopes like `profile`/`email` do not grant business data access. An access token with `reports:read` also does not prove the user can read every report.

A token issued yesterday may carry old roles after Mover. If the API verifies only JWT signature and `exp` offline, that token remains valid until expiration. For early revocation, use **token introspection, denylists, security epochs, policy rechecks, or appropriate TTLs** depending on architecture.

## 13. SSO, MFA, and Step-Up Authentication Requirements

**SSO** lets users reuse IdP login across multiple apps. **MFA** raises confidence the subject controls the identity. Yet passing SSO/MFA does not automatically grant resource permissions.

Some sensitive actions also require **step-up authentication**:

| Action | Illustrative Auth Condition | Authorization Still Required |
| --- | --- | --- |
| View routine dashboard | Valid SSO session | Role/tenant/project |
| Export sensitive data | MFA within policy freshness window | Export permission and data classification |
| Change others' permissions | Phishing-resistant method where required | Admin role, resource scope, approval |
| Grant cloud production rights | Elevated auth and sufficiently fresh session | Privileged account, resource scope, SoD |

In OIDC, claims like `acr`, `amr`, and `auth_time` can assist evaluating **assurance level and freshness**, provided the IdP and app agree on semantics. **Do not blindly assume any `acr` string proves WebAuthn or required MFA.**

If an action needs step-up and the session falls short, the app must **deny or initiate the step-up protocol flow**, then verify the result. Never silently relax requirements or inflate entitlements to bypass errors.

## 14. Approved vs. Actual Permissions: Expected vs. Observed

In identity lifecycle management, distinguish:

- **Expected access:** permissions computed by IAM/IGA from HRIS, roles, assignments, owner approvals, and current policies.
- **Observed access:** accounts, groups, roles, ACLs, sessions, and entitlements actually present in target systems.
- **Effective access:** decisions enforced by the API/resource server for subject, action, resource, and context at evaluation time.

Example:

| Item | Expected | Observed | Consequence |
| --- | --- | --- | --- |
| New hire has Atlas group read | ALLOW READ Atlas | Lacks role in SaaS | False denial, disrupted onboarding |
| Employee transfers to Nova | DENY Atlas | Direct Atlas ACL remains | Unauthorized allow, residual access |
| Leaver has no access | DENY all rights from ended job | IdP disabled yet PAT works | Unauthorized allow via independent path |
| Admin has right role | ALLOW scoped admin | API reads only stale claims, skips freshness check | Can cause false allow or false deny |

**Provisioning success does not equal verified effective access.** SCIM may sync Users/Groups while app-local permissions or tokens still diverge from expected. Reconcile from authoritative sources and enforcement points.

## 15. Authorization Failures in the Joiner Lifecycle

**Joiner** typically covers identity verification, account creation, authenticator enrollment, provisioning, and acceptance checks. Typical failures:

1. **Missing account:** target system has not created the user, leaving the newcomer locked out.
2. **Missing entitlement:** user has an account yet lacks mandatory groups/roles.
3. **Overprivileged default:** default groups accidentally grant `admin` or excess data access.
4. **Wrong identity link:** an old account is mistakenly linked to the newcomer due to a matching email.
5. **Premature access:** account created before start date is already active or granted sensitive rights.
6. **Insufficient assurance:** app permits privileged operations even when MFA is not enrolled per policy.

### Acceptance Flow

~~~text
Joiner access verification:
    validate authoritative employment and start date
    verify person -> identity -> account mapping
    verify required applications exist at targets
    verify expected roles and entitlements
    test permitted action on approved test resource
    test denied action outside role / tenant scope
    verify authentication policy when required
    record evidence and unresolved exceptions
~~~

**Both allow and deny testing** are essential. Testing only whether a new hire can log in can miss an accidentally granted admin role. If mandatory rights are missing, never fix it using a broader privileged group.

## 16. Authorization Failures in the Mover Lifecycle

**Mover** occurs when staff switch roles, departments, projects, or organizations. Proper Mover handling combines **granting new access and revoking old access**, accounting for effective times and handover exceptions.

Example: Lan transfers from Project Atlas to Nova:

| Permission | Before Mover | Desired After Mover | Risk If Only Adding Rights |
| --- | --- | --- | --- |
| READ Atlas | ALLOW | DENY | Lan keeps reading old project data |
| WRITE Atlas | Per prior role | DENY | Unauthorized editing rights persist |
| READ Nova | DENY | ALLOW | Lan cannot work if unprovisioned |
| ADMIN Nova | DENY | DENY unless approved | Faulty role auto-mapping escalates access |

Sources of drift:

- HR/assignment events arrive late or are processed out of order.
- IdP updated groups while SaaS retains local roles.
- Direct ACLs, shares, or nested groups remain unrevoked.
- JWT access tokens retain old role claims until expiry.
- Handover permission exceptions lack expiration.

**Never treat adding Nova access successfully as Mover completion** while Atlas stays accessible. Compare full **expected vs. observed** and effective permissions.

## 17. Authorization Failures in the Leaver Lifecycle

**Leaver** marks when employment or sponsorship expires. Authorization failures are especially dangerous when access persists past revocation:

- **IdP disabled while app has local accounts** remaining active.
- **SCIM `active=false`** without terminating sessions/PATs.
- **Refresh tokens** continue issuing access tokens if grants remain unrevoked.
- **JWT access tokens** remain valid by signature/exp because APIs skip revocation checks.
- **Direct ACLs, ownership, or shared credentials** left unrevoked.
- **Service accounts** have secrets known by the departing user with untransferred ownership.

Required flow:

1. Verify the Leaver event from an **authoritative source** and cut-off time.
2. Link exact identities, accounts, tenants, clients, and related employment records.
3. Block issuance of new credentials/sessions.
4. Revoke rights across IdP, SCIM, apps, tokens/sessions, and local credentials per real capabilities.
5. Read back status at target systems and verify zero access remains on in-scope resources.
6. Keep status as **PARTIAL/BLOCKED** if a mandatory system remains unverified.

If a user still holds a valid contract with organization B, ending contract A does not always justify disabling the shared identity entirely. **Recompute permissions based on active relationships** to revoke A without breaking valid access to B.

## 18. Account Reconciliation and Policy Freshness

In reality, data across HRIS, IdP, IGA, and apps **does not update simultaneously**. This creates windows causing both false denials and unauthorized allows.

| Drift | Potential Cause | Control |
| --- | --- | --- |
| HR updated role, yet token retains old role | JWT issued before Mover | Policy recheck / token epoch or appropriate TTL |
| IAM approved, yet SCIM has not updated group | Connector timeout or queue lag | Idempotent retries, target readback |
| PDP uses stale entitlement cache | Cache invalidation missed | Risk-based TTL, event-driven invalidation |
| IdP linked wrong accounts | Email recycled | Identity correlation via trusted IDs |
| App has direct rights outside groups | Local ACL/owner assignment | App-level reconciliation, not just IdP groups |
| Old HR event overwrites new event | Unversioned async processing | Source version and effective timestamp |

**Source of truth is typically per-attribute.** HRIS is authoritative for employment; project systems may govern assignments; IAM/IGA manages approvals; apps reflect actual accounts/ACLs. Never blindly pick the record with the newest `updatedAt` across all sources while ignoring authority and effective dates.

When seeing a 403, determine **which snapshot timestamp the policy evaluated against**, not just "does the user have the role?". When a Leaver still has access, identify **the exact active permission path** and whether lag breached SLAs.

## 19. Fail-Closed, Deny-by-Default, and Handling PDP Unavailability

**Deny-by-default** means granting no access without an allowing rule. **Fail-closed** means not converting errors into ALLOW when mandatory security conditions cannot be verified.

Example:

~~~text
decision = policyEngine.evaluate(subject, action, resource, context)

if decision == ALLOW:
    enforceAllowWithObligations()
else if decision == DENY:
    enforceDeny()
else if decision == ERROR or decision == INDETERMINATE:
    doNotGrantAccess()
    alertAndRecordOperationalFailure()
~~~

A PDP connectivity failure can be surfaced to clients as **503 Service Unavailable** instead of pretending policy returned DENY (403), depending on the contract. What matters is **never returning protected resources without a valid decision**.

Systems requiring offline operation or high availability may use **signed/controlled policy caches with bounded lifetimes** for certain operations. Yet impact on recently revoked permissions must be weighed carefully, especially for sensitive APIs. Never turn "PDP down → allow all" into a fallback.

### Explicit Deny and Conflicts

When multiple policies apply simultaneously, define **precedence** and combining logic: deny-overrides, permit-overrides, or approved domain rules. During **urgent privilege revocation**, policies must prevent another role from silently overriding deny if deny priority is intended.

## 20. Authorization Errors in Java/Spring Security: Where to Enforce?

In Java applications using **Spring Security**, **scopes/authorities** can be checked on methods or requests alongside **object-level permissions** in the service/policy layer. **Illustrative** example assuming configured OAuth2 Resource Server and method security:

~~~java
@Service
public class ReportService {
    private final ReportRepository reports;
    private final ReportAccessPolicy accessPolicy;

    public ReportService(
            ReportRepository reports,
            ReportAccessPolicy accessPolicy) {
        this.reports = reports;
        this.accessPolicy = accessPolicy;
    }

    @PreAuthorize("hasAuthority('SCOPE_reports:read')")
    public ReportDto readReport(UUID reportId, Authentication auth) {
        Report report = reports.findById(reportId)
                .orElseThrow(ReportNotFoundException::new);

        // Verify permission on the exact backend-loaded object.
        if (!accessPolicy.canRead(auth, report)) {
            throw new AccessDeniedException("Access denied");
        }

        return ReportDto.from(report);
    }
}
~~~

Important caveats:

- `@EnableMethodSecurity` and Resource Server authentication must be configured properly; this snippet is not a standalone app.
- Authority naming like `SCOPE_reports:read` depends on Spring Security's **JWT/scope mapping**; not all issuers emit identical claims or prefixes.
- `accessPolicy.canRead` must verify **subject, tenant, owner, entitlements, employment status, and real conditions** from trusted sources; never trust client-asserted tenant.
- Methods can be invoked via non-HTTP paths; placing checks at the **service/policy layer** helps avoid omissions across background jobs or internal APIs.
- **Spring method security can rely on proxies**; watch out for self-invocation and internal calls bypassing interceptors. Sensitive operations must enforce non-bypassable boundary checks.
- `ReportNotFoundException` and `AccessDeniedException` should map to appropriate responses without leaking internal data.

### Anti-Pattern to Avoid

~~~java
// INSECURE if checking only authentication:
public ReportDto readReport(UUID reportId, Authentication auth) {
    if (auth == null || !auth.isAuthenticated()) {
        throw new AccessDeniedException("Login required");
    }
    return ReportDto.from(reports.findById(reportId).orElseThrow());
}
~~~

The code above **does not check whether the caller has permission on `reportId`**. A valid login session is insufficient to decide access to reports across projects or tenants. These snippets are pedagogical; real policy layers must be designed and tested against the application's resource model.

## 21. Testing Authorization: Catching Both False Denies and False Allows

An authorization test suite must cover both **positive** and **negative** cases:

| Case | Subject / Situation | Expected |
| --- | --- | --- |
| T01 | Analyst A reads project A report | ALLOW |
| T02 | Analyst A reads project B report | DENY |
| T03 | Analyst A DELETEs project A report | DENY if only read-permitted |
| T04 | ProjectAdmin A alters project B permissions | DENY |
| T05 | Validly signed token with wrong audience | Must not authenticate for this API |
| T06 | Valid token missing required scope | DENY/insufficient_scope |
| T07 | Tenant parameter tampered in request | Does not alter verified permissions |
| T08 | Mover lost Atlas role, yet old token remains | DENY Atlas per SLA/policy |
| T09 | Leaver has unexpired local session/PAT | Block per Leaver requirements |
| T10 | PDP timeout | Never ALLOW on error; appropriate ops alert |
| T11 | Account has direct ACL outside role | Decision accounts for all valid paths |
| T12 | Workload client A uses token on API B | DENY when audience/scope mismatches |
| T13 | User has read access yet lacks step-up | DENY or STEP_UP_REQUIRED |
| T14 | User belongs to two tenants with different roles | Independent decisions per tenant |

**Do not run tests using only admin accounts.** Use test resources and varied subject groups. Verify unauthorized users cannot read/export data via alternate routes like mobile APIs, batch endpoints, or pre-generated file URLs.

### Policy Tests as a Decision Table

~~~text
assertAllow(analystA, READ, reportA)
assertDeny(analystA, READ, reportB)
assertDeny(analystA, DELETE, reportA)
assertDeny(projectAdminA, UPDATE_ACL, projectB)
assertDeny(leaverIdentity, READ, reportA)
assertNoAllowWhenPolicyUnavailable()
~~~

Unit tests alone only prove policy logic over mocked inputs. Add **integration tests at the PEP/resource server**, because enforcement bugs can leave policies right while requests bypass checks.

## 22. Auditing, Telemetry, and Privacy

To investigate an authorization failure, logs should link **authentication → policy decision → enforcement → resource request → lifecycle event**.

**Illustrative** JSON example, not a mandatory schema:

~~~json
{
  "eventId": "authz-event-2026-091",
  "correlationId": "req-40182",
  "identityRef": "iam-id-482",
  "clientRef": "reports-web",
  "resourceRef": "org-a/report-42",
  "action": "READ",
  "expectedTenant": "org-a",
  "observedTenant": "org-a",
  "policyVersion": "authz-v17",
  "entitlementVersion": 42,
  "authenticationState": "VALID",
  "tokenAudienceCheck": "PASSED",
  "scopeCheck": "PASSED",
  "resourceOwnershipCheck": "FAILED",
  "decision": "DENY",
  "enforcement": "BLOCKED",
  "occurredAt": "2026-11-23T09:30:00+07:00"
}
~~~

Logs should distinguish **decisions** from the PDP versus **enforcement** at the PEP. If the PDP returned DENY while the API returned data, that is a critical enforcement bug needing detection.

Never put **access tokens, refresh tokens, cookies, client secrets, passwords, OTP seeds, or sensitive profile data** into logs. Store reference IDs, token identifiers, or managed hashes instead. Because authorization logs reveal org structures, resources, and roles, apply **read access controls, minimization, and retention limits**.

Important fields:

- Subject/client/issuer/account reference and identity correlation outcome.
- Action, resource type, resource ID, tenant, and requested scope.
- Policy ID/version, entitlement/attribute source, and freshness.
- Authentication/assurance and scope checks where relevant.
- Decision, safe denial reason, response status, and enforcement outcome.
- Request timestamp, correlation ID, service/node, and dependency health.
- HR Joiner/Mover/Leaver event or special approval driving the decision.

## 23. Monitoring Authorization Failure Metrics

| Metric | Goal |
| --- | --- |
| **Unexpected deny rate** | Detect eligible users blocked from doing their job |
| **Unauthorized allow findings** | Track critical discrepancies found via tests/audits |
| **Policy evaluation errors** | Count PDP error/indeterminate events, especially on sensitive actions |
| **Cross-tenant access denials** | Monitor wrong-tenant requests, separating app bugs from suspicious behavior |
| **Missing entitlement after Joiner** | Measure provisioning gaps |
| **Stale entitlement after Mover** | Detect unrevoked old permissions |
| **Residual access after Leaver** | Detect accounts, tokens, sessions, ACLs still usable |
| **Time to verified remediation** | Time from detection until target readback and verification |
| **Authorization coverage** | Share of endpoints/operations with PEPs and policy tests |
| **Unverified target ratio** | Targets unable to prove effective permissions due to connector limits |

**Many 403s are not always a bad sign**: the system may be accurately denying invalid requests. Conversely, **zero 403s** does not prove safety if APIs skip authorization.

KPIs should be segmented by **application, tenant, sensitivity tier, and identity type**. A clean overall rate can mask an unprotected administrative endpoint.

## 24. Incident Response When Unauthorized Access Is Found

An **unauthorized allow** must be treated as a potential data-impacting security issue; priority depends on resource, scope, and concrete evidence.

~~~mermaid
flowchart TD
    A["Detect authorization anomaly"] --> B["Identify subject, action, resource, tenant"]
    B --> C{"False deny or unauthorized allow?"}
    C -->|"False deny"| D["Check entitlement source, policy, provisioning"]
    D --> E["Fix data/logic per approval, read back"]
    C -->|"Unauthorized allow"| F["Block invalid access path per procedure"]
    F --> G["Investigate API, PEP/PDP, tokens, sessions, ACLs"]
    G --> H["Fix policy/enforcement and residual permissions"]
    H --> I["Test allow/deny, reconcile all related targets"]
    E --> I
    I --> J{"Verification evidence passes?"}
    J -->|"No"| K["Keep case open with owner and deadline"]
    K --> I
    J -->|"Yes"| L["Audit, close case, and apply preventive lessons"]
~~~

### Priority Steps

1. **Confirm scope:** which tokens, accounts, endpoints, resources, tenants, and timeframes are affected.
2. **Stop ongoing impact:** revoke invalid rights, disable access paths, or isolate per risk-authorized procedures.
3. **Preserve evidence:** collect request logs, policy versions, HR state, grants/roles/ACLs, and access traces within privacy bounds.
4. **Find root cause:** faulty mapping, missing object-level checks, stale JWTs, leftover ACLs, identity bugs, or overly broad policy.
5. **Remediate:** fix enforcement, policy, or source data—not merely renaming roles or hiding UI buttons.
6. **Regression test:** include allow, deny, cross-tenant, stale session/token, and secondary API paths.
7. **Reconcile:** verify all mandatory systems apply fixes and related credentials/resources are protected.
8. **Report and improve:** document impact, fixes, and owners; strengthen policy tests, alerts, and JML workflows.

When evidence is incomplete, **never assert with certainty that no data was accessed**. Investigation status must reflect the limits of available logs and data.

## 25. Practice Scenario: Project Transfer Yet API Keeps Old Permissions

**Context:** In an enterprise, employee Hoa uses IdP SSO and accesses a reporting app with a JWT access token. Hoa transfers from project **Atlas** to **Nova** at 09:00 on November 23. HRIS and the project-assignment system confirmed the change; IAM computes desired permissions:

- Hoa can **READ Nova reports**.
- Hoa can no longer **READ Atlas reports**.
- Hoa cannot **DELETE** reports in either project.

At 09:05, the account can still open Atlas reports despite the IdP group switching to Nova.

### Analyzing Sources of Discrepancy

| Component | Observed State | What to Check |
| --- | --- | --- |
| HRIS/assignment | Switched to Nova | Version and effective timestamp |
| IAM/IGA | Expected access updated | Were revoke/grant commands emitted? |
| IdP | Atlas group removed | Does the held token retain old role/project claims? |
| SaaS | May retain Atlas ACL | Read back account and direct grants |
| Reports API | Still ALLOWs Atlas | Does the API check current entitlements or only old claims? |

**One possible cause** is that the API reads `projects=["Atlas"]` from a pre-Mover token without checking current entitlement status. Another cause is an independent Atlas ACL in the app. Verify the actual root cause rather than guessing from a success response.

### Remediation Steps

1. Confirm the account/token belongs to Hoa and the right tenant with no ID collision.
2. Assess risk and **block Atlas access** at the enforcement point, not merely hiding links.
3. Inspect and revoke related **direct ACLs, inherited groups, grants/tokens/sessions** per policy.
4. Update or fix the PDP/PEP to verify effective project permissions at request time where required.
5. Test: **READ Nova = ALLOW**, **READ Atlas = DENY**, **DELETE Atlas/Nova = DENY**.
6. Read back target systems, recording when old rights ceased and who is accountable.

### Self-Check Questions

**Q1:** Does Hoa logging in with MFA provide enough basis to read Atlas?

**A:** No. MFA proves authentication, not project-scoped permissions after a Mover event.

**Q2:** Does a token with `reports:read` mean Hoa can read reports across all organizations?

**A:** No. The API must still verify audience, tenant, project membership, and entitlements.

**Q3:** The IdP group removed Atlas access; why might the API still ALLOW?

**A:** Potentially due to unexpired stale token/claims, uninvalidated policy cache, direct ACLs, or broken enforcement; check actual state.

**Q4:** Is the API returning 403 for DELETE an authorization failure or correct behavior?

**A:** If Hoa lacks DELETE permission, that is a legitimate denial and must remain intact.

**Q5:** If the PDP times out, can the API default to ALLOW to avoid disruption?

**A:** No. Apply fail-closed handling and approved fallback policies, especially for sensitive resources.

## 26. Service Accounts and Authorization Failures

**Service accounts** and **workload identities** may use client credentials, certificates, managed identities, or workload federation rather than human interactive login. They also require resource-scoped authorization.

| Scenario | Risk | Control |
| --- | --- | --- |
| One OAuth client has admin scope across entire API | Large blast radius if machine token leaks | Minimal scope, audience/resource binding, and reviews |
| Test workload calls production API | Cross-environment exposure | Separate identities, clients, roles, and endpoints |
| Bot receives permissions via overly broad shared group | Privilege accumulation | Dedicated per-workload roles and owners |
| Personal PAT used in CI/CD | Depends on a Mover/Leaver human account | Migrate to workload identity, revoke personal PATs |
| Workload owner left company | Nobody reviews grants/secrets | Transfer owner, evaluate and rotate/revoke credentials |
| Decommissioned service still has active account | Residual access | Deprovision workload, tokens, and entitlements |

**Do not force bots to use human MFA pushes** on every API call. Workloads need machine verification and permissions scoped by **serviceId, owner team, environment, resource, and expiry**; the API then enforces decisions just as it does for human subjects.

A departing employee may have owned a valid production bot. Never auto-delete the bot if it still has active duties; **transfer ownership and revoke personal privileges**, while evaluating secrets that person could have known.

## 27. Authorization Failure Control Checklist

| Question | What to Verify |
| --- | --- |
| Is the subject properly authenticated? | Issuer, subject, MFA/SSO when required, session state |
| Are authentication and authorization separated? | Login does not imply resource access |
| Does policy define subject/action/resource/context? | Decision matrix with positive and negative cases |
| Does the PEP check every API path? | Not frontend-only hiding; not skipped on internal calls |
| Does RBAC enforce right roles and scopes? | No overly broad default/admin groups or unintended inheritance |
| Does ABAC use trusted, fresh attributes? | HR/assignment/tenant/owner per authority matrix |
| Is object-level authorization checked? | Blocks IDOR/BOLA and checks specific resources |
| Is tenant/organization isolated? | Token scopes and headers do not self-assert tenant rights |
| Are OAuth tokens and scopes validated properly? | Issuer, audience, signature/introspection, exp, scope, revocation |
| Are 401/403/404/5xx distinguished sensibly? | Error contracts leak no secrets; separate denial from system faults |
| Does PDP failure fail closed? | No allow on timeout; controlled fallback policies |
| Does Joiner check missing/excess rights? | Expected vs. observed, actual target permissions |
| Does Mover revoke old permissions? | Groups, ACLs, JWTs/sessions, and old entitlements |
| Does Leaver cover all residual paths? | IdP, SCIM, local logins, tokens/sessions, PATs, API keys |
| Do workloads have env-scoped rights and owners? | Client scopes, resource isolation, secret lifecycles |
| Are deny precedence and exceptions governed? | SoD, emergency roles, approvals, and expirations |
| Are decisions and enforcement audited separately? | Policy version, correlation ID, target, ALLOW/DENY, readback |
| Are there regression tests for past flaws? | Cross-tenant, IDOR/BOLA, function-level, stale tokens, and fail-closed |

## 28. Summary

An **Authorization failure** is more than a **403 Forbidden** message. Distinguish **policy-compliant denial**, **false denial of eligible users**, **unauthorized allow**, and **unverifiable decision errors**. Among these, unauthorized allow is a severe security risk typically stemming from wrong roles/entitlements, stale attributes, missing object-level checks, broken tenant isolation, or unenforced PEP policies.

Across the **Joiner–Mover–Leaver** lifecycle, **HRIS/sponsorship sources** supply personnel basis; **IAM/IGA** computes target permissions; **IdP/SSO/MFA** authenticates identities; **SCIM/API provisioning** updates accounts and groups; **OAuth scopes** bound token capabilities; and **RBAC/ABAC, ACLs, and resource servers** decide effective access by subject, action, resource, and context. Service accounts carry separate permission and credential lifecycles. A secure system must **deny by default, fail closed when unable to verify, enforce authorization on the backend**, reconcile accurately against target systems, and keep audit evidence to detect and eliminate **residual access**.
