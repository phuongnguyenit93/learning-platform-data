# Do Not Confuse Authentication with Authorization

> **Chapter:** Authorization boundary  
> **Scope:** The **SECURITY_AUTHENTICATION_FUNDAMENTALS** module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson clarifies the boundary between identity authentication and access authorization, how the two steps exchange context, and design flaws that cause a valid identity to receive overly broad permissions.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish authentication (AuthN) and authorization (AuthZ) by goal, inputs, outputs, and responsibilities of each step.
2. Explain why signing in successfully does not imply permission to read or modify every resource.
3. Distinguish principal, subject, actor, client, resource, action, and authorization context.
4. Model permissions using RBAC, ABAC, ReBAC, and combined models.
5. Distinguish identity claims, authentication context, OAuth scopes, and application business permissions.
6. Design deny-by-default, least privilege, tenant isolation, and object-level authorization.
7. Identify IDOR/BOLA, privilege escalation, confused deputy, and time-of-check-to-time-of-use bugs.
8. Implement enforcement at the API/service layer with Java/Spring and test both allowed and denied access.

## 2. Authentication and authorization answer two different questions

**Authentication (AuthN)** answers: *Under which identity is the request being made, and is the authentication evidence valid?*

**Authorization (AuthZ)** answers: *Is that identity or workload permitted to perform a specific action on a specific resource in the current context?*

For example, An signs in to a banking system using a valid passkey. Authentication verifies the assertion and establishes An's principal. An then requests to view account A-104. Authorization checks whether An has permission to read A-104, whether the account belongs to a tenant/customer An is allowed to access, and whether business state permits the operation.

A valid login session only indicates that the system verified a principal under an authentication context. It does not automatically grant access to every account, record, API, or operation.

| Aspect | Authentication (AuthN) | Authorization (AuthZ) |
|---|---|---|
| Question | Who are you / which workload is calling? | What are you allowed to do on which resource? |
| Inputs | Credential, proof, issuer, session, authentication context | Principal, action, resource, tenant, policy, context |
| Processing | Verify password, passkey, certificate, token, or assertion | Evaluate policy, ownership, role, attributes, relationships |
| Output | Verified principal and assurance/context level | Allow, deny, or constrained decision |
| Failure | Unable to verify identity or proof | Valid identity but insufficient permissions |
| Example | Valid WebAuthn assertion | User may read only invoices belonging to their organization |

~~~mermaid
flowchart TD
    R["Incoming request"] --> N["Authentication: verify credential / token"]
    N --> A{"Principal authenticated?"}
    A -->|"No"| X["401 / authentication challenge"]
    A -->|"Yes"| P["Build principal and auth context"]
    P --> Z["Authorization: evaluate action + resource + policy"]
    Z --> D{"Access allowed?"}
    D -->|"No"| F["403 / deny"]
    D -->|"Yes"| E["Execute permitted operation"]
~~~

HTTP statuses 401 and 403 typically represent two distinct failure types: 401 relates to missing or invalid credentials for the endpoint's authentication scheme; 403 indicates the request was understood/authenticated yet is not permitted. Exact usage also depends on the protocol and whether the server wishes to disclose a resource's existence.

## 3. Why this boundary matters

If a system collapses AuthN and AuthZ into a single logged-in flag, every user who signs in successfully can accidentally receive the same set of permissions. This is a severe flaw in multi-user applications, multi-tenant platforms, and systems holding private resources.

Common consequences:

- User A reads or modifies User B's data by changing an ID in the URL.
- Employees of one tenant access resources belonging to another tenant.
- A token issued for one API is accepted at another API.
- Users with the USER role call admin endpoints due to missing service-layer checks.
- MFA authentication is mistaken for administrative authority.
- A service is overly trusted and acts on behalf of users beyond delegated scope.

Good AuthN establishes the right principal. Good AuthZ constrains that principal to the right action, resource, tenant, and moment.

## 4. Components of an authorization decision

An access decision typically requires at least:

- **Subject/principal:** authenticated user, workload, or service.
- **Actor:** party actually sending the request or executing the action. Under delegation, the actor can differ from the represented subject.
- **Action:** concrete operation such as invoice:read, user:disable, transfer:approve.
- **Resource:** target object, such as an invoice, account, project, or tenant.
- **Context:** time, assurance, session, network, transaction state, or environment.
- **Policy:** rule deciding allow/deny and additional constraints.

For example:

~~~text
subject = user-104
actor = user-104
action = invoice:read
resource = invoice-778
tenant = tenant-9
context:
  authentication_assurance = MFA
  session_active = true
  request_time = server_time
policy:
  subject belongs to tenant-9
  subject has invoice:read permission
  invoice-778 belongs to tenant-9
decision = ALLOW
~~~

Never take subject, tenant, or role from the request body and treat it as truth. Principals must come from a verified security context; resources and relationships must be read from authoritative data sources.

## 5. Principal, subject, actor, and client

These terms are often conflated:

| Component | Meaning | Example |
|---|---|---|
| **Principal** | Identity attached to the request by the security framework | User user-104 |
| **Subject** | Entity evaluated or represented by policy | User or service account |
| **Actor** | Party directly performing the action | Admin A operating on behalf of user B |
| **Client** | Application requesting a token or sending a request | billing-web, mobile-app |
| **Workload identity** | Identity of a service/process | invoice-worker |
| **Resource owner** | Subject owning or controlling a resource | Tenant or account owner |

In OAuth delegation flows, an access token may represent both the client and the delegated subject. The system must know who the actor is, who the subject is, which client is calling, and which permissions are delegated. Never collapse everything into a single userId.

## 6. Authentication context influences authorization without replacing it

Authentication context may include:

- Verified issuer and subject.
- Authentication time (auth_time) and token issuance time (iat).
- Authentication methods (amr) and assurance level (acr) if clearly defined by the issuer.
- Session ID/version and revocation status.
- Client, audience, and token scope.
- Step-up grant bound to action/resource.

Applications may require higher assurance for certain operations, such as adding an authenticator, changing a recovery email, or transferring high-value funds. However, a successful passkey/MFA check only satisfies authentication conditions; authorization is still needed for the specific account, beneficiary, amount, and action.

For example: a user having MFA does not mean the user is allowed to delete someone else's account. Nor should acr or amr be interpreted arbitrarily; they must follow the issuer's contract and semantics.

## 7. Common authorization models

### 7.1. Discretionary Access Control (DAC)

Resource owners can decide who may access their resources. For example, a document creator shares it with selected colleagues.

Its advantage is flexibility; the risk is uncontrolled permission sprawl if sharing and inheritance are not governed.

### 7.2. Mandatory Access Control (MAC)

Access is governed by centrally enforced labels and clearances. For example, a document is labeled Confidential, and only principals with appropriate clearance may read it.

This model fits strict data-classification environments; labels and clearances must be managed by a trusted authority.

### 7.3. Role-Based Access Control (RBAC)

Permissions are attached to roles; users are assigned roles according to job responsibilities.

For example:

- INVOICE_VIEWER: read invoices.
- INVOICE_EDITOR: create/update invoices.
- BILLING_ADMIN: administer billing configuration.

RBAC is straightforward to manage when responsibilities are stable. However, simple roles can be overly broad if not bound to tenants, resource ownership, and context.

### 7.4. Attribute-Based Access Control (ABAC)

Decisions rely on attributes of the subject, resource, action, and environment.

For example:

~~~text
ALLOW invoice:read WHEN
  subject.department == resource.department
  AND subject.tenant_id == resource.tenant_id
  AND resource.classification <= subject.clearance
  AND environment.time within business_hours
~~~

ABAC is flexible, yet complex policies must be tested, versioned, and explainable. Attributes must have clear provenance and freshness.

### 7.5. Relationship-Based Access Control (ReBAC)

Permissions are derived from relationships between subjects and resources.

For example:

- User is the owner of a project.
- User is a member of the team owning a document.
- User is delegated account management permissions.
- Manager oversees an employee via a reporting relationship.

ReBAC works well for systems with complex sharing, groups, and organizational hierarchies. Avoid cyclic relationships or unintended permission inheritance.

### Combining models

Real-world applications commonly combine them:

- RBAC to define functional capabilities by role.
- ABAC to constrain by tenant, status, and assurance.
- ReBAC to establish ownership, membership, and delegation.

For example, a role grants invoice:read, but only when the invoice belongs to the user's tenant and the user has an appropriate relationship with the customer/project.

## 8. OAuth scopes are not the entirety of application authorization

OAuth scopes describe the boundaries a client is allowed to request or exercise with a token under the authorization server/resource server contract. Scopes might be invoices.read or profile.

Yet scopes are usually insufficient to decide access to a concrete object:

- A token with invoices.read does not mean the user can read every invoice.
- APIs still must verify tenant and ownership.
- Client identity does not replace subject/actor semantics.
- Scopes do not necessarily represent every business permission in the application.
- Resource servers must verify audience, issuer, token type, expiry, and scope per profile.

A sound policy may require all of:

1. Token carries scope invoices.read.
2. Subject is authenticated and active.
3. Invoice belongs to a permitted tenant.
4. Subject holds an appropriate relationship or role.
5. Resource is not locked by business state.

Do not treat client-submitted JWT roles claims as trustworthy. Use claims only after verifying the token and confirming the issuer has clear authority to issue those claims.

## 9. Successful authentication does not imply resource ownership

A common flaw occurs when an endpoint takes a resource ID from the URL and checks only that the user is signed in:

~~~http
GET /api/invoices/778
Authorization: Bearer <access-token>
~~~

If the server verifies only that the token is valid and then queries invoice ID 778, a user can change the ID to 779 and read someone else's invoice. This is an Insecure Direct Object Reference (IDOR), commonly called Broken Object Level Authorization (BOLA) in API security.

Controls:

- Extract principal from the verified token/session.
- Query resources strictly within the tenant/ownership scope permitted to the principal.
- Check the specific action, not just the endpoint.
- Never rely on hard-to-guess UUIDs as authorization.
- Use queries with tenant/owner predicates where appropriate.
- Test by swapping IDs to objects belonging to other users/tenants.

Hard-to-guess identifiers can slow enumeration but never replace authorization.

## 10. Tenant isolation

In multi-tenant SaaS, principals often belong to one or more tenants. Each request must determine tenant context from a trusted source and verify that the resource actually belongs to that tenant.

Avoid:

- Trusting client-sent tenantId without checking membership.
- Running a repository query by resource ID without a tenant constraint.
- Taking a role from tenant A and applying it to tenant B.
- Using cache keys lacking a tenant dimension.
- Treating a tenant from a header unverified by the gateway as authoritative.

Scoped query example:

~~~sql
SELECT id, status, total
FROM invoice
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

authorized_tenant_id must be determined server-side from principal and policy. If the query returns no record, the application may return 404 to avoid disclosing object existence; this choice must remain consistent with the API contract.

## 11. Deny by default and least privilege

**Deny by default** means that without an explicit policy permitting access, the request is denied. Never infer permission merely because an endpoint has no declared rule.

**Least privilege** means principals receive only the minimum permissions required, for the required duration and scope.

Practices:

- Endpoints require authentication by default.
- Every action/resource has an explicit policy.
- Roles and scopes are no broader than needed.
- Admin privileges are separated from ordinary user privileges.
- Privileged accounts require step-up and session freshness.
- Temporary privileges carry expiration and audits.
- Permissions are revoked when users change groups/offboard.
- Workload identities have dedicated scopes/audiences.

Never create a SUPER_USER role for convenience and reuse it across every service. If break-glass access is needed, it requires its own workflow, duration, approval, and monitoring.

## 12. Privilege escalation

Privilege escalation occurs when a principal gains higher permissions than approved.

### Vertical privilege escalation

An ordinary user accesses administrative functions or executes privileged actions.

Examples: changing request field role=user to role=admin, calling an internal endpoint lacking method-level authorization, or exploiting flawed claim mapping.

### Horizontal privilege escalation

A user with the same privilege level accesses another user's data.

Example: An reads Binh's profile by changing userId in the URL.

### Common root causes

- Trusting roles/tenants from clients.
- Enforcing permissions in the UI but not in the API.
- Protecting controllers while forgetting services or background jobs.
- Overly broad role inheritance or group mappings.
- Outdated JWT claims not updated after permission revocation.
- Authorization caches lacking tenant/principal/policy versions.
- Overly broad service accounts used in place of users.

Controls must cover every invocation path: HTTP, message queues, scheduled jobs, admin consoles, and service-to-service calls.

## 13. Confused deputy and delegation

**Confused deputy** occurs when a broadly privileged service is persuaded by a client to use the service's own privileges to access resources the client is not permitted to access.

Example: a document service holds a service credential able to read all tenants. The API accepts tenantId from a user and uses the service credential to download a file without verifying whether the user holds membership in that tenant.

Controls:

- Check subject permissions before the service uses workload privileges.
- Distinguish actor, subject, and client.
- Propagate authenticated and bounded delegation context.
- Never trust X-User-Id or similar headers from internet clients.
- Scope service identities by resource/audience.
- Audit both the acting service and the represented subject.

### Delegation

An administrator may be delegated authority to manage another user's account. Policy must specify:

- Who grants delegation (grantor).
- Who receives delegation (delegate/actor).
- Which subjects or resources are in scope.
- Which actions are permitted.
- Duration and revocation conditions.
- Whether sub-delegation is allowed.

Never infer delegation authority simply because one user knows another's ID or holds a generic role.

## 14. Token claims and access permissions

Tokens may carry:

- iss: issuer.
- sub: subject.
- aud: audience.
- exp, iat, nbf: lifetime.
- scope or scp: scopes per profile.
- roles/groups: roles/groups if defined by the issuer.
- tenant or organization context.
- acr, amr, auth_time: OIDC authentication context when supported.

Resource servers must:

1. Verify signature with an appropriate key and trust configuration.
2. Check issuer, audience, lifetime, and token profile.
3. Determine principal/subject and client/actor per contract.
4. Read scope/role claims only when the issuer is trusted to issue them.
5. Check account/session state when freshness or revocation checks are required.
6. Evaluate object/tenant authorization in the application.

Never use aud as a substitute for authorization. Audience tells which resource a token was issued for; it does not assert that the subject has rights to every object in that resource.

## 15. Policy decision and policy enforcement

Architectures can separate:

- **Policy Decision Point (PDP):** evaluates policies and returns allow/deny/obligations.
- **Policy Enforcement Point (PEP):** blocks or allows requests based on decisions.
- **Policy Information Point (PIP):** provides attributes/relationships from directories, databases, or services.
- **Policy Administration Point (PAP):** manages policies and versions.

~~~mermaid
flowchart LR
    REQ["Request + authenticated principal"] --> PEP["Policy Enforcement Point"]
    PEP --> PDP["Policy Decision Point"]
    PDP <-->|"Subject / role / attributes"| PIP["Policy Information Point"]
    PDP <-->|"Ownership / membership"| REL["Relationship store"]
    PAP["Policy Administration Point"] --> PDP
    PDP --> DEC["Allow / Deny / Obligations"]
    DEC --> PEP
    PEP --> RES["Resource operation"]
    PDP --> AUD["Decision audit"]
~~~

A policy decision should include:

- Identified principal/actor and client.
- Action/resource/tenant.
- Decision and reason code.
- Policy version.
- Obligations such as masking, approval, or auditing.
- Validity duration or caching guidance.

Never let the PDP return allow based on missing or stale attributes without explicit rules. If the policy service fails, sensitive actions generally must fail closed or use an approved fallback; never default to allow.

## 16. Authorization must be enforced at the point of execution

The UI can hide a Delete button, yet an attacker can still call the API directly. A gateway can validate a token, yet services must still check resource ownership and business rules.

Defense in depth:

- Gateway: validate tokens, issuer/audience, coarse-grained scopes.
- Controller: check action-level permissions and request contracts.
- Service: check ownership, tenant, relationships, and business state.
- Repository/query: restrict data by principal/tenant where appropriate.
- Database: row-level security/constraints as defense in depth if supported by the architecture.

Never place all authorization in the frontend. Never assume the gateway checked every business condition.

## 17. Java/Spring Security: separating AuthN and AuthZ

Spring Security can verify authentication through a filter chain and apply authorization at request or method levels. For example:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoices.read")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth.jwt())
        .build();
}
~~~

This configuration authenticates bearer JWTs and applies coarse-grained authorization. `hasRole("ADMIN")` typically checks authorities prefixed with `ROLE_`; `hasAuthority` matches the authority string exactly. Mapping claims to authorities must be explicitly configured per issuer.

### Object-level authorization in services

~~~java
@Service
class InvoiceService {
    private final InvoiceRepository invoices;
    private final InvoicePolicy policy;

    InvoiceService(
            InvoiceRepository invoices,
            InvoicePolicy policy) {
        this.invoices = invoices;
        this.policy = policy;
    }

    InvoiceView read(
            AuthenticatedPrincipal principal,
            UUID invoiceId) {

        Invoice invoice = invoices.findById(invoiceId)
            .orElseThrow(InvoiceNotFoundException::new);

        policy.require(
            principal,
            "invoice:read",
            invoice
        );

        return InvoiceView.from(invoice);
    }
}
~~~

This is a skeletal example. In multi-tenant systems, it is often better to query directly by both invoiceId and the verified tenant to reduce the chance of loading out-of-scope objects. Policies still must check membership/ownership when permissions go beyond tenant equality.

### Method security

~~~java
@PreAuthorize("hasAuthority('invoice:read')")
public InvoiceView readInvoice(UUID invoiceId) {
    // Object-level checks still belong in the service/domain policy.
}
~~~

Method annotations can protect operations at a coarse-grained level. They do not prove the caller owns invoiceId. Object-level authorization still belongs in the service/domain layer.

## 18. TOCTOU and authorization freshness

**Time-of-check-to-time-of-use (TOCTOU)** happens when policy is evaluated at one point, yet the resource or permission changes before the operation actually commits.

For example:

1. Service checks that An is the owner of account A.
2. Ownership is revoked or the account moves to another tenant.
3. Another transaction proceeds to transfer money based on the stale check.

For sensitive actions:

- Place authorization checks close to commit time.
- Use transactions/locking or version checks when consistency is critical.
- Check resource state and account/session versions.
- Bound policy cache lifetimes.
- Invalidate caches when roles, memberships, or ownership change.
- Never reuse an old allow decision for a different action.

Not every request needs to lock all data. Choose consistency aligned with business impact and threat model.

## 19. Authorization in background jobs and service-to-service calls

Requests do not always originate directly from browsers. Message queues, schedulers, webhooks, and workers also require authorization.

For example:

- Workers processing invoice events must establish the service principal and event tenant.
- Scheduled jobs may run with system privileges yet only within a defined scope.
- Webhook providers authenticated by signature still need verification that the event belongs to the current merchant/account.
- Admin jobs must record actor, approver, and reason.

Do not treat message queues as absolute trust boundaries. Messages can be replayed, misrouted across tenants, or emitted by compromised producers. Verify producer, event identity, schema, tenant, and business authorization.

## 20. Common authorization mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating sign-in as having all permissions | Any user accesses out-of-scope features | Separate AuthN and AuthZ |
| Hiding buttons only in the UI | Direct API calls still succeed | Enforce at server/service |
| Checking roles without checking objects | IDOR/BOLA | Object-level ownership/relationship checks |
| Trusting tenantId from request | Cross-tenant access | Derive tenant server-side from principal/policy |
| Trusting unverified role claims | Privilege escalation | Verify tokens and issuer claim mappings |
| Treating scope as access to all objects | Reading other users' data | Combine scope with tenant/ownership |
| Service skips policy because gateway allowed | Business rules bypassed | Enforce permissions in domain/service |
| Overly broad workload credentials | Confused deputy and lateral movement | Minimal audience/scope and explicit delegation |
| Caching allow decisions too long | Revoked permissions stay active | TTL/versioning/invalidation |
| Ignoring TOCTOU | Actions commit after revocation | Recheck/version/transaction boundaries |
| Reusing admin roles across environments | Cross-environment privilege | Separate roles, clients, and environments |
| Background jobs trusting message tenants | Cross-tenant processing | Verify producer and tenant/resource binding |
| Hiding failures by returning empty data | Hard to detect policy bypasses | Clear decisions, auditing, and consistent responses |

## 21. Authentication and authorization boundary test matrix

| Test | Expected result |
|---|---|
| No credentials to protected endpoint | Authentication challenge/401 per contract |
| JWT with wrong signature/issuer/audience/expiry | Authentication rejects |
| Valid token missing required scope | Authorization denies |
| Valid signed-in user reads another user's object | Deny/404 per policy |
| User has role but resource belongs to another tenant | Deny |
| Client sends tenant ID differing from principal's tenant | Does not alter authorization context |
| User has MFA without admin role | Cannot access admin endpoint |
| Role claim from untrusted issuer | Not mapped to authority |
| Valid OAuth scope but wrong object ownership | Deny |
| User offboarded while JWT still unexpired | Policy/session version/introspection blocks within SLA |
| Membership revoked while request in flight | Sensitive actions recheck/version policy |
| Delegation expired | Actor can no longer execute delegated action |
| Valid service credential yet subject lacks rights | Deny |
| Webhook with valid signature for another tenant's event | Deny or quarantine |
| Background job passes out-of-scope resource ID | Deny and audit |
| Policy service unavailable for sensitive action | Fail closed/approved fallback |
| Stale authorization cache after revocation | Cache invalidation/version check blocks |
| User changes object ID in URL | Cannot access other objects |
| Admin break-glass expires | Privileges revoked |
| Deny decision | Produces no side effects and logs appropriate reason code |

Test both positive and negative cases. For each action, test valid/invalid principals, valid/invalid tenants, valid/invalid roles, differing object owners, tokens missing scopes, and account state changes.

## 22. Analysis scenarios

### Scenario A: signed-in user reads someone else's invoice

An signs in successfully. API GET /api/invoices/778 checks only for a valid JWT and returns data by ID.

**Analysis:** AuthN works, yet AuthZ lacks an object-level check. Tenant, ownership, or relationships must be verified at the service/query layer.

### Scenario B: MFA used as an admin permission

An application allows any user with amr=mfa to call admin endpoints.

**Analysis:** amr describes authentication methods per issuer semantics, not roles. Separate roles/permissions are needed, with assurance/freshness optionally serving as supplementary conditions.

### Scenario C: broad scope yet object belongs to another tenant

An access token carries invoices.read, while the submitted invoice ID belongs to another tenant.

**Analysis:** Scopes permit only the API operation category per contract. The resource server must still check tenant and object ownership.

### Scenario D: service uses its own rights in place of user

A document service has permission to read every file. A user requests a file download by submitting another tenant ID; the service uses its workload token to read without checking user membership.

**Analysis:** Confused deputy. Verify user/subject before exercising workload privileges, bound delegation context, and audit actor/subject.

### Scenario E: permissions revoked yet cache still allows

An admin removes a user's membership. Another node holds a stale authorization cache and continues allowing data edits.

**Analysis:** Version policies/relationships, set appropriate cache TTLs, and propagate invalidations/events. For critical actions, verify state close to commit time.

## 23. Design and operational process

Before releasing an authorization policy, establish:

1. From which sources are principal/subject/actor/client derived?
2. Which authentication context is required for the action: assurance, auth_time, session, or sender binding?
3. From which authoritative sources are resource and tenant determined?
4. Which actions are distinguished; are read/write/delete/admin permissions separated?
5. Does the policy use RBAC, ABAC, ReBAC, or a combination?
6. Under which issuer contract are OAuth scopes and role claims mapped?
7. Where are object-level ownership and tenant isolation enforced?
8. Are deny-by-default and least privilege in place?
9. Does delegation specify actor, subject, scope, resource, and expiry?
10. Could a workload/service identity become a confused deputy?
11. Does the policy cache have versioning, TTL, and invalidation on revocation?
12. At which transaction/commit boundary is TOCTOU handled?
13. Do background jobs, webhooks, and queue consumers enforce authorization?
14. Do deny/allow decisions produce audits, reason codes, and policy versions?
15. Are IDOR/BOLA, cross-tenant access, privilege escalation, and stale permissions tested?

## 24. Key takeaways

- **Authentication verifies identity; authorization decides permissions.** The two steps are related yet cannot substitute for each other.
- **Signing in successfully does not grant read access to every resource.** Every action needs an appropriate policy.
- **Principal, subject, actor, and client can differ.** Especially in delegation and service-to-service calls.
- **RBAC, ABAC, and ReBAC address different permission dimensions.** Practical applications typically combine them.
- **OAuth scopes do not replace object-level authorization.** Resource servers still check tenant, ownership, and business state.
- **Deny by default and least privilege are foundational.** Without an explicit allow rule, deny.
- **Checks at the UI or gateway alone are insufficient.** Enforce at the service/domain and where side effects occur.
- **IDOR/BOLA is fundamentally an AuthZ flaw.** Hard-to-guess UUIDs do not replace ownership checks.
- **Delegation must bind actor, subject, resource, action, and expiry.** Otherwise, services become confused deputies.
- **Permissions can change between check and commit.** Use appropriate versioning, transactions, and cache invalidation.

Authentication tells you under which identity and evidence level a request is made. Authorization decides what that identity may do, on which resource, and under which conditions. Keeping this boundary clear prevents a valid login from turning into unrestricted access.
