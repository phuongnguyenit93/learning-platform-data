# Policy Enforcement – Enforcing Authorization Policies in the IAM Lifecycle

## Learning Objectives

After this lesson, learners can:

- Explain what **policy enforcement** in Authorization is, and how it differs from **authentication**, **policy decision**, **role assignment**, and provisioning.
- Distinguish **Policy Enforcement Point (PEP)**, **Policy Decision Point (PDP)**, **Policy Information Point (PIP)**, and **Policy Administration Point (PAP)**.
- Design **deny by default, least privilege, complete mediation**, and backend permission checks for every action and resource.
- Enforce **RBAC/ABAC**, object-level permissions, ownership relationships, tenant isolation, and additional conditions such as step-up or approval.
- Coordinate **IdP, SSO, OAuth/OIDC, SCIM, Joiner–Mover–Leaver (JML)**, and service account governance to prevent residual access.
- Handle **policy caches, stale attributes, old tokens, TOCTOU, PDP failures, cross-service authorization**, and policy conflicts.
- Apply design patterns in **Java/Spring Security**, data query filtering, negative testing, auditing, and reconciliation.

## 1. What Is Policy Enforcement?

**Policy enforcement** is the process by which a trusted component **applies an authorization decision to an actual access request**: permitting, denying, or requiring mandatory conditions to be met before the action executes.

The central question is: **Is this subject allowed to perform this specific action on this specific resource in the current context; and does the system truly block it when conditions are not satisfied?**

Examples:

- A FinanceReader employee may only view invoices of the approved tenant and business unit.
- A Support employee who moved to Finance must not continue reading customer data through an old session.
- Someone eligible to request admin privileges still needs approval and step-up before execution.
- A deployment service account may only operate on approved production projects.
- A contractor whose contract has ended must be blocked at the API even if the browser still holds a session.

**Distinguishing two steps:** *policy decision* answers PERMIT or DENY; *policy enforcement* guarantees the resource is accessed only when the decision and its conditions are actually enforced.

A policy can look right on paper and the PDP can return DENY properly, yet the API ignores the result and still returns data. That is an **enforcement failure**, not a policy-authoring failure.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, policy enforcement connects identity verification, accounts, approved permissions, and **Joiner–Mover–Leaver** changes to real operations. It coordinates with **IdP/SSO, SCIM, RBAC/ABAC, service identity governance, auditing, and reconciliation** to reduce **residual access**.

### 1.1. Distinguishing Functions

| Function | Primary Question | Example |
| --- | --- | --- |
| **Identity proofing** | Is this truly the claimed subject? | Matching records to the real employee |
| **Authentication** | Who is signing in? | IdP validating passkey/MFA |
| **Authorization policy** | What do the rules allow? | FinanceReader only views Finance invoices |
| **Policy decision** | Is this specific request allowed? | PDP returns DENY for invoice-412 |
| **Policy enforcement** | Is the operation actually blocked/restricted? | Backend refuses to return invoice-412 |
| **Provisioning** | Were accounts, groups, and roles created/revoked? | SCIM removing old role |
| **Reconciliation** | Does actual access match desired access? | Detecting leftover group membership |
| **Audit** | Is there evidence of decisions and outcomes? | Decision log, execution status |

**Hiding a button in the frontend is not full enforcement.** If the endpoint still allows direct calls, users can bypass the UI.

## 2. Authorization Request Model

A decision typically requires these components:

~~~text
AuthorizationRequest =
  subject + action + resource + environment/context
~~~

| Component | Examples | Trusted Source |
| --- | --- | --- |
| **Subject** | identityId, subject type, roles, employment status | Verified session/token, HRIS/IGA |
| **Action** | invoice.read, invoice.approve, role.grant | Backend definition |
| **Resource** | invoiceId, owner, classification, tenantId | Database, resource catalog |
| **Environment** | time, device, authentication assurance | Risk service, trusted session |
| **Relationship** | owner, delegatedTo, managerOf | Governed relationship store |
| **Policy context** | policyVersion, approval, expiry, security block | PAP/IGA and policy store |

Example internal request:

~~~json
{
  "subject": {
    "identityId": "person-1042",
    "lifecycleStatus": "ACTIVE",
    "approvedRoles": ["FinanceReader"],
    "department": "Finance",
    "tenantId": "tenant-a"
  },
  "action": "invoice.read",
  "resource": {
    "id": "inv-412",
    "ownerDepartment": "Finance",
    "tenantId": "tenant-a"
  },
  "environment": {
    "authenticated": true,
    "assuranceSatisfied": true
  }
}
~~~

**Illustrative data, not a standard schema.** Never let a client populate the entire subject and resource payload and treat those as verified attributes. The backend must construct the request from authoritative sources.

### 2.1. Example Policy

~~~text
PERMIT invoice.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.hasApprovedRole("FinanceReader")
    AND subject.tenantId == resource.tenantId
    AND subject.department == resource.ownerDepartment
    AND environment.assuranceSatisfied
ELSE DENY
~~~

This is engine-independent pseudocode. Correct results also depend on **attribute semantics, freshness, role mapping, relationships, and evaluation timing**.

## 3. PEP, PDP, PIP, and PAP

An authorization architecture can separate responsibilities as follows:

| Component | Job | Example |
| --- | --- | --- |
| **Policy Administration Point (PAP)** | Create, edit, review, version, and distribute policies | Policy as Code governance, approval workflow |
| **Policy Decision Point (PDP)** | Evaluate requests against policies and attributes | Policy engine or authorization service |
| **Policy Information Point (PIP)** | Supply attributes/relationships needed for decisions | Identity registry, HRIS, resource DB, risk engine |
| **Policy Enforcement Point (PEP)** | Enforce decisions along the access path | API middleware, service method, DB policy |
| **Policy Store** | Store and distribute policy versions | Versioned repository |
| **Audit/Monitoring** | Track requests, decisions, enforcement, and errors | SIEM, event store, dashboard |

### 3.1. Decision and Enforcement Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User / API Client
    participant PEP as PEP: Backend
    participant PIP as PIP: Trusted Attributes
    participant PDP as PDP: Policy Engine
    participant DB as Resource Store
    participant AUD as Audit

    U->>PEP: Request action + resource
    PEP->>PEP: Authenticate and resolve principal
    PEP->>PIP: Load JML, roles, owner, tenant
    PIP-->>PEP: Sourced and fresh data
    PEP->>PDP: Evaluate(subject, action, resource, context)
    PDP-->>PEP: Decision + constraints / obligations
    alt PERMIT and conditions satisfied
        PEP->>DB: Execute scoped action
        DB-->>PEP: Result
    else DENY / insufficient evidence
        PEP-->>U: Reject safely
    end
    PEP->>AUD: Decision and execution outcome
~~~

The PDP may call the PIP directly or be embedded inside the application. Regardless of layout, **the PEP must sit on every path capable of affecting the resource** and must not be bypassable via secondary APIs.

### 3.2. Centralized PDP vs. Embedded PDP

A **centralized PDP** helps share rules, governance, and consistent auditing. In return, it depends on the network and must handle latency and outages.

An **embedded PDP** evaluates directly inside the service using distributed policy bundles. It can reduce latency, yet must manage **policy versions, bundle integrity, caches, rollouts, and whether every instance is updated**.

Neither option automatically guarantees policies are correct. Design must account for data sensitivity, resilience, latency, and change-distribution paths.

## 4. Foundational Enforcement Principles

### 4.1. Deny by Default

When there is no explicit allow rule or a required condition is missing, the PEP must act safely.

~~~text
Explicit DENY          -> BLOCK
No matching PERMIT     -> BLOCK
Missing critical facts -> INDETERMINATE -> handle safely
Authentication invalid -> do not establish authenticated principal
~~~

**INDETERMINATE does not mean PERMIT.** It indicates the engine could not reach a trustworthy decision, e.g., due to a PIP error. Privileged actions should usually **fail closed**, aside from dedicated exception mechanisms designed by the organization.

### 4.2. Least Privilege

Enforce only the necessary permissions and scope. FinanceReader does not automatically gain approve, delete, export-all, or grant-FinanceAdmin capabilities.

### 4.3. Complete Mediation

Every path executing the same business operation must have enforcement:

- HTTP REST, GraphQL, gRPC, and admin endpoints.
- Bulk APIs, export/import, and file download URLs.
- Background jobs, queue consumers, schedulers, and webhooks.
- Database access, object storage, and caches/search indices.
- Service-to-service calls, cloud control planes, and service accounts.

If the UI blocks data export while a queue worker accepts jobs submitted directly by clients, enforcement is incomplete.

### 4.4. Do Not Trust the Client

The client may propose an action and resource ID; **roles, tenant, approvals, JML status, and authentication assurance** must come from verified sources. A self-asserted header claiming the sender is an admin is not proof of authority.

### 4.5. Separation of Duties and Traceability

Rights to edit policies, approve changes, execute actions, and view/delete logs should be properly separated. Every sensitive request needs evidence of who requested it, which policy decided, the decision, and the actual outcome.

## 5. Decisions, Obligations, Advice, and Enforcement

A PDP may return:

~~~json
{
  "decisionId": "authz-9918",
  "decision": "PERMIT",
  "policyVersion": "finance-read-v8",
  "constraints": {
    "tenantId": "tenant-a",
    "department": "Finance",
    "maxRows": 100
  },
  "obligations": ["AUDIT_ACCESS"]
}
~~~

This is an **illustrative response**, not a universal standard schema. The PEP must ensure the query cannot retrieve another tenant's data, limits output to 100 rows, and writes the required audit record.

If the PEP ignores **maxRows** and returns thousands of rows, **the decision was right, yet enforcement failed**.

Concepts:

- **Decision:** PERMIT/DENY; some engines support NOT_APPLICABLE or INDETERMINATE.
- **Obligation:** mandatory condition/action attached to a decision, e.g., logging, filtering data, or step-up before execution.
- **Advice:** optional information or guidance under the contract.
- **Constraint:** bounds on permitted access, e.g., tenant, time, or record count.

Depending on the engine, values like **STEP_UP_REQUIRED** or **APPROVAL_REQUIRED** may be workflow-specific states rather than universal values across all policy languages. **Until conditions are satisfied, the action must not run.**

## 6. Multi-Layer Enforcement

| Layer | Typical PEP | Strengths | Limitations |
| --- | --- | --- | --- |
| **Frontend** | Hide buttons/menus | Clear UX | Does not protect APIs directly |
| **API Gateway** | Token, route/scope checks | Rejects bad requests early | Often lacks per-object ownership data |
| **Service Backend** | Authorization middleware, domain methods | Knows action, resource, tenant | Must cover all business paths |
| **Database** | Row-Level Security, query filters, grants | Defense in depth for data | Does not replace full application business policies |
| **Object Storage** | Object/bucket policies, signed URLs | Enforces at storage layer | Issued URLs have their own expiry and lifecycle |
| **Job Worker** | Reauthorize at execution time | Blocks jobs running after Mover/Leaver | Requires passing proper actor/delegation context |
| **Cloud IAM** | Resource policies, roles, conditions | Enforcement at control plane | May lack HRIS approval context |
| **Service Mesh** | Workload identity, mTLS, route policies | Filters service-to-service traffic | Does not natively know individual invoice permissions |

**Defense in depth** does not mean any layer can unilaterally PERMIT past another layer. Clearly define where final decisions happen and how layers combine DENY outcomes.

## 7. IdP, SSO, and Tokens as Authorization Inputs

**Authentication establishes who is accessing; authorization decides what they may do.**

In OIDC/SSO:

- The IdP authenticates and may issue an ID token to the RP application.
- The application verifies the ID token and establishes its own session.
- The client may obtain an **access token** to call a Resource Server.
- The API validates the token's issuer, audience, expiration, and scopes/claims per token type.
- The PEP evaluates **effective permissions** based on action, resource, and JML status.

**An ID token is not an API access token.** Nor does a valid access token **mean the user has permission on every object**.

### 7.1. What the API PEP Must Check

- Token/session is verified by a trusted source, not forged by the client.
- Correct issuer/audience, expiration, and signature or introspection as appropriate.
- Principal maps to the right identity/account/tenant.
- Scope/authority suffices for the **action category**.
- Current roles, approvals, relationships, resource ownership, and **active employment status** still permit it.
- For high-risk operations, assurance/freshness and step-up meet policy.

A token may have been issued before a user became a Leaver or Mover. Therefore **valid token cryptography does not prove current permissions remain valid**.

### 7.2. Step-Up as an Execution Condition

A request to grant admin privileges may require phishing-resistant authentication performed recently and bound to the role/resource being granted. After step-up, the backend must **recheck role and JML status** before committing; strong authentication does not grant unapproved privileges.

## 8. RBAC: Roles Do Not Replace Object Checks

**Role-Based Access Control (RBAC)** defines the permissions of a role.

| Illustrative Role | Permissions | Must Not Be Implied |
| --- | --- | --- |
| FinanceReader | invoice.read within approved scope | invoice.approve, invoice.delete |
| FinanceApprover | invoice.approve within limits | role.grant |
| SupportAgent | case.read, case.update per assignment | payroll.read |
| IAMReviewer | access.review | self-grant admin |
| WorkloadDeployer | deployment.execute on specific project | tenant-wide cloud admin |

A **FinanceReader** role indicates which action type may be allowed, yet still requires checking **which tenant, department, and data scope** the invoice belongs to.

### 8.1. Stale Roles and Inherited Roles

Roles can be assigned directly in SaaS, via IdP groups, or inherited through nested groups. On Mover, a group may be removed while a token or local role still persists. The PEP needs an authoritative entitlement source rather than trusting a stale role claim.

### 8.2. Conflicting Policies

If FinanceReader allows reading an invoice while a security block denies all access for an account under investigation, the result must follow the **defined combining rule**. Never assume the first PERMIT rule found always wins.

## 9. ABAC: Attributes and Point-in-Time Conditions

**Attribute-Based Access Control (ABAC)** decides permissions from subject, action, resource, and environment attributes.

~~~text
PERMIT invoice.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.approvedRole == FinanceReader
    AND subject.tenantId == resource.tenantId
    AND subject.department == resource.ownerDepartment
    AND resource.classification <= subject.clearance
    AND context.riskLevel != HIGH
ELSE DENY
~~~

This is pseudocode. Classification/clearance levels must have a **defined hierarchy**, not rely on alphabetical string comparisons.

### 9.1. Authoritative Attribute Sources

| Attribute | Common Source | Risk When Wrong |
| --- | --- | --- |
| Employment status, effectiveAt | HRIS/contract source | Leaver gets PERMIT |
| Approved role, exception expiry | IGA/approval store | Expired permissions persist |
| Tenant, owner, classification | Resource DB/catalog | Cross-tenant data exposure |
| Assurance, auth_time | Verified IdP/session | Fake step-up |
| Risk/device state | Approved risk engine | Untrusted signals |
| Delegation | Delegation/relationship registry | Ended delegation reused |

**The PIP must have clear data ownership.** A user editing their own department in a profile must not make the policy believe they transferred to Finance.

### 9.2. Missing Data

If the PIP cannot read lifecycle status, a PEP enforcing payment approval must not assume ACTIVE. It should record **INDETERMINATE**, ensure safe fail-closed behavior, and assign an owner to fix the error.

## 10. Object-Level Authorization and Relationships

A customer support representative may view **tickets assigned to them**, but must not view every ticket in the organization.

~~~text
subject = person-1042
role = SupportAgent
action = ticket.read

ticket-A.assignedAgent = person-1042 -> PERMIT
ticket-B.assignedAgent = person-2091 -> DENY
~~~

This is **object-level authorization**. More complex policies may use relationships (Relationship-Based Access Control – ReBAC): owner, member, manager, delegatedTo.

### 10.1. BOLA/IDOR

Example endpoints:

~~~text
GET /api/invoices/412
GET /api/invoices/413
~~~

If the backend only requires being signed in and returns invoices by ID, changing 412 to 413 can expose another person's data. That is a **Broken Object Level Authorization (BOLA)** vulnerability.

Do not treat hard-to-guess IDs, URLs shown only to the owner, or hidden UI links as authorization controls. **The backend must verify every object and action.**

### 10.2. Time-Bound Delegated Permissions

Delegated access may carry an expiration date, scope, and delegator. The PEP must verify **the approval is still valid and the relationship still exists**, rather than honoring delegations from ended projects.

## 11. Multi-Tenant Enforcement and Data Filtering

**Tenant isolation** is an independent condition from roles. A FinanceReader in tenant-A must not read tenant-B data.

A client might send:

~~~json
{
  "tenantId": "tenant-b",
  "invoiceId": "inv-412"
}
~~~

The backend must not treat this tenantId as proof the user belongs to tenant-b. Tenant context must come from the **verified principal/session and membership**, then be compared against the resource's owning tenant.

### 11.1. Resource-Scoping SQL

~~~sql
SELECT
    id,
    tenant_id,
    owner_department,
    amount
FROM invoices
WHERE id = :invoiceId
  AND tenant_id = :authorizedTenantId
  AND owner_department = :authorizedDepartment;
~~~

This SQL targets a hypothetical table. Parameters `authorizedTenantId` and `authorizedDepartment` **must be computed by the backend from trusted sources**, never copied from the request body.

### 11.2. Row-Level Security

Some databases support **Row-Level Security (RLS)** to block out-of-scope rows directly in the database. This is **defense in depth**, not a replacement for all policies.

Check that:

- Session/connection pools set and clear tenant context accurately on every request/transaction.
- Service/DB roles capable of bypassing RLS are tightly restricted.
- Background jobs and migrations have appropriate policies.
- Cached data, search indices, and file/object storage are also protected.
- Business approvals, SoD, and step-up are still enforced at the application layer.

A pooled connection reused with the previous user's tenant context can cause severe data leaks.

## 12. Java/Spring Security: Enforcement at HTTP and Method Levels

The following examples illustrate design patterns; production implementations require proper framework configuration, JWT validation, authority mapping, and transactions.

### 12.1. HTTP Authorization

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/api/admin/**").hasAuthority("ADMIN_ACCESS")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> {}));
        return http.build();
    }
}
~~~

This is an **illustrative skeleton**, not a complete production configuration. You must properly configure trusted issuers, audiences, JWT validators, authority mappings, CSRF/sessions per client type, and error handling.

**Authenticated does not mean permitted to read every object.**

### 12.2. Method-Level Enforcement

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InvoiceService {
    private final InvoiceRepository invoices;

    InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @PreAuthorize("@invoiceAuthorization.canRead(authentication, #invoiceId)")
    @Transactional(readOnly = true)
    public InvoiceDto readInvoice(String invoiceId) {
        // The repository also enforces trusted tenant/resource scope.
        return invoices.findAuthorizedInvoice(invoiceId);
    }
}
~~~

This snippet assumes a securely implemented `invoiceAuthorization` bean and repository. In practice:

- Method security must be enabled and not bypassed via alternative call paths.
- The checker must load **resource ownership, tenant, lifecycle status, and entitlements** from trusted sources.
- Never return broad datasets and ask the frontend to filter them.
- If a resource changes owner after the check, use transactions/conditional queries or recheck.
- Directly enforce checks on create/update/delete methods, not only reads.

### 12.3. Pseudocode for Domain-Layer Permission Handling

~~~java
Decision authorize(Actor actor, Action action) {
    Identity current = identityStore.loadCurrent(actor.identityId());
    Resource resource = resourceStore.loadTrusted(action.resourceId());

    if (!current.isActive()) {
        return Decision.deny("LIFECYCLE_NOT_ACTIVE");
    }

    Decision decision = policyEngine.evaluate(
        current, action.type(), resource, trustedContext()
    );

    if (!decision.isPermit() || !obligationsSatisfied(decision)) {
        return Decision.deny("POLICY_NOT_SATISFIED");
    }

    return decision;
}
~~~

This is **pseudocode**, not built-in library classes. Race conditions between decision and commit must be guarded against, and evaluation must avoid client-supplied resource fields.

## 13. Policy as Code and Policy Lifecycle Management

**Policy as Code** enables versioning, reviewing, testing, rolling out, and auditing authorization rules rather than making unrecorded manual edits.

A typical workflow includes:

1. Resource owner describes permission requirements and data to protect.
2. Security/IAM defines attribute sources, conditions, and deny behavior.
3. Policies are reviewed, checked for SoD, and covered by negative tests.
4. CI/CD or PAP distributes approved policies to PDPs.
5. Instances report the active `policyVersion`.
6. Monitoring tracks effectiveness, drift, and rollout errors.
7. Any rollback must be approved and must not accidentally restore overly broad permissions.

Illustrative configuration structure (**not OPA/Rego, Cedar, or XACML syntax**):

~~~yaml
policyId: finance-invoice-read
version: 8
effect: permit
subject:
  lifecycleStatus: ACTIVE
  approvedRole: FinanceReader
action: invoice.read
resource:
  tenant: same-as-subject
  department: same-as-subject
conditions:
  requiredAuthenticationSatisfied: true
obligations:
  - audit-access
defaultEffect: deny
~~~

### 13.1. Policy Distribution and Conflicts

If one service still runs a broader policy v7 while other instances run v8, two equivalent requests can receive different outcomes.

Manage:

- Signed or integrity-verified policy bundles where needed.
- Versions, effective timestamps, and rollout status.
- Policy combining rules (whether explicit deny takes precedence, how tenant rules resolve).
- Alerts for stale instances.
- Approved rollbacks instead of defaulting to PERMIT on errors.

### 13.2. Approved Policies Still Require Proper Enforcement

A well-versioned and well-tested policy can still be bypassed if a service skips the PEP or applies a decision from another tenant. Therefore, test **PDP correctness** and **PEP coverage** separately.

## 14. Caching Policies, Permissions, and Attributes

Caching reduces latency when the PEP calls the PDP/PIP, yet introduces the risk of **stale decisions being reused after a Mover, Leaver, or security event**.

| Cached Item | Example | Risk |
| --- | --- | --- |
| **Role/entitlement** | FinanceReader read from IdP 15 minutes ago | Role removed, yet session retains access |
| **Employment status** | ACTIVE fetched from HRIS earlier | Leaver effective, yet PEP unaware |
| **Resource attribute** | Old invoice owner or tenant | Permission applied after ownership transfer |
| **Policy bundle** | Service A uses v7, service B uses v8 | Identical requests yield differing decisions |
| **Decision PERMIT** | Allowed reading invoice-412 | Reused for a different invoice |
| **Access token/session** | Token carries pre-Mover Support role | API continues honoring stale claim |

### 14.1. Cache Keys and Freshness

If decision caching is used, the cache key must capture relevant decision inputs: **subject, action, resource, tenant, policy version, attributes, and required data versions**.

Never share one PERMIT across two different resources merely because the role matches. Never share tenant-A decisions with tenant-B.

Depending on risk:

- Define **TTLs** and freshness bounds for roles/attributes/policies.
- Implement **invalidation** when JML, approvals, roles, or security blocks change.
- For sensitive actions, check permissions directly or use freshest data.
- Attach versions to decisions and alert when instances lag behind new policies.
- If required data cannot be verified, **never infer PERMIT**.

### 14.2. Replication and Non-Instantaneous Synchronization

Changes may traverse HRIS → IGA → directory → IdP → SCIM → application → session. Every hop adds latency. **Successful directory replication does not mean authorization has converged**, because tokens or local roles may still be stale.

A log showing **a revoke command was sent** does not prove the final PEP already returns DENY. Measure **effectiveAt**, **requestedAt**, **appliedAt**, **observedAt**, and **verifiedAt** where possible, separating source layers from enforcement layers.

## 15. When the PDP or PIP Fails

Some systems call a PDP over the network, or rely on a PIP reading employment status, risk scores, and resource owners. When those become unavailable, the PEP needs an **intentional fail-safe strategy**.

~~~mermaid
flowchart TD
    A["PEP receives request"] --> B["Verify principal and context"]
    B --> C{"Do PDP/PIP have sufficiently trusted data?"}
    C -->|"No"| D["INDETERMINATE / ERROR"]
    D --> E{"Approved safe fallback exists?"}
    E -->|"No"| F["DENY/BLOCK + alert"]
    E -->|"Yes"| G["Apply scope/TTL-limited fallback, audit"]
    C -->|"Yes"| H["PDP evaluates"]
    H --> I{"Outcome"}
    I -->|"DENY"| F
    I -->|"PERMIT"| J{"Obligations and context satisfied?"}
    J -->|"No"| F
    J -->|"Yes"| K["PEP executes within exact scope"]
~~~

**Fail closed** is critical when granting admin roles, approving payments, or accessing sensitive data. At the same time, enterprises need emergency incident handling:

- Approved and signed/verified **fallback policy bundles** may be used.
- Low-risk read access may continue within a bounded window when policy permits.
- **Break-glass** access may be used with dedicated authentication, owner, expiry, scope, and post-incident review.
- Never add a branch saying **"if PDP times out, allow everything."**

### 15.1. A Circuit Breaker Is Not a Policy

Circuit breakers prevent overload when a PDP fails, yet behavior when the circuit opens **must still obey security policy**. System resilience must never become permission bypass.

### 15.2. UNKNOWN Data

If a source cannot return employment status, the accurate conclusion is **insufficient data**. Never assume a user is ACTIVE merely because no Leaver event appears in cache.

## 16. Time-of-Check to Time-of-Use (TOCTOU)

**Time-of-check to time-of-use (TOCTOU)** is the gap between checking permissions and using that result. Resources or roles can change within that window.

~~~text
10:00:00  FinanceApprover requests approval for invoice-412
10:00:01  PDP returns PERMIT
10:00:03  Approval is revoked or invoice changes owner
10:00:06  Backend writes APPROVED status
~~~

If the application relies on the stale decision without checking current state, the operation can execute after permissions were lost.

### 16.1. Mitigations

- Place enforcement **as close to execution** as possible.
- Use transactions or conditional updates tied to owner/tenant/version where appropriate.
- Recheck roles, approvals, policies, or resources before **commit** on sensitive actions.
- Bind decisions to **resourceVersion, policyVersion, and identityVersion** if supported by the architecture.
- Never honor an old decision indefinitely.
- Design idempotency so retries do not execute actions twice.

Illustrative SQL showing conditional restriction:

~~~sql
UPDATE invoices
SET approval_status = 'APPROVED'
WHERE id = :invoiceId
  AND tenant_id = :authorizedTenantId
  AND approval_status = 'PENDING'
  AND version = :expectedVersion;
~~~

The update condition mitigates race conditions on **invoice state**, yet **does not replace** checking the actor, approval, SoD, and current policy. Controls must combine across the transaction and risk model.

## 17. Policy Enforcement Across Microservices

A user request may traverse a gateway, Invoice Service, a queue, and a Report Worker.

~~~mermaid
flowchart LR
    User["User / OAuth Client"] --> GW["API Gateway: coarse PEP"]
    GW --> S1["Invoice Service: domain PEP"]
    S1 --> PDP["Authorization Service"]
    S1 --> Queue["Async Queue"]
    Queue --> S2["Report Worker: recheck"]
    S2 --> DB["Data Store / query filter"]
    S1 --> AUD["Audit"]
    S2 --> AUD
~~~

### 17.1. Gateways Do Not Know All Business Permissions

Gateways typically validate bearer tokens, audiences, scopes, or routes. They may not know which tenant owns invoice-412, who created it, or whether approval exists. **Domain services or data layers require appropriate PEPs.**

### 17.2. Propagating Identity and Delegated Authority

When service A calls service B, at least two identities must be distinguished:

1. **User principal** – the human or originating subject who initiated the request.
2. **Workload principal** – authenticated service A calling service B.

There may also be **delegated authority** specifying how far service A is allowed to act on behalf of the user.

Never trust user-supplied headers like `X-User-Id` from untrusted networks. Use audience-scoped channels/tokens, workload authentication (e.g., managed identity/mTLS), and explicitly designed authority-propagation mechanisms.

### 17.3. Confused Deputy

Report Service has read access to the entire database for operations. If a user simply submits an invoiceId and the service uses its own elevated rights without verifying **the initiator is allowed to read that invoice**, the user can exploit the service to perform unauthorized actions.

This is a form of **confused deputy**. Verify the **principal, purpose, delegated scope, and resource**.

### 17.4. Background Jobs

An export request is approved at 10:00; the worker runs at 11:00, after the user becomes a Leaver. Per policy, the worker must **recheck permissions at runtime** and when delivering results rather than blindly trusting the old decision.

The same applies to webhooks, scheduled jobs, signed download URLs, and asynchronous commands.

## 18. Joiner: Granting Permissions Only When Eligible

In the **Joiner lifecycle**:

1. HRIS/contract source confirms the new hire, relationship, workerType, and **effectiveAt**.
2. Identity proofing establishes the right subject; the identity registry creates a persistent ID.
3. IdP provisions the account and authenticators per policy.
4. IGA computes desired entitlements, checking approvals and SoD.
5. SCIM/API provisions accounts/roles in applications.
6. The PEP **permits actions only once rights are valid**, even if accounts are created early.
7. Reconciliation reads back actual accounts and permissions.

### 18.1. Preboarding

Accounts may be created before the start date without opening sensitive data permissions. If the PEP checks only account existence, the user could access data prematurely.

~~~text
PERMIT workforce.read WHEN
  identity.proofingComplete
  AND relationship.status == ACTIVE
  AND now >= relationship.effectiveAt
  AND subject.hasApprovedEntitlement("WORKFORCE_READ")
ELSE DENY
~~~

This is pseudocode. A legitimate preboarding portal may have a **separately restricted** scope before effectiveAt. Never use preboarding rights to access production systems.

### 18.2. Joiner Cancellation (No-Show)

When a candidate declines or fails to start, IAM must deactivate accounts, revoke prepared groups/accounts, and handle late-arriving events. The PEP must check current status; **an already-created account is no longer proof of access**.

## 19. Mover: Blocking Old Permissions After Role Changes

**Mover** changes roles, departments, projects, units, managers, or areas of responsibility. Employment status may remain ACTIVE, yet prior permissions are no longer appropriate.

| System | Prior Permission | Desired After Mover | Required Enforcement |
| --- | --- | --- | --- |
| CRM | SupportCustomerRead | ABSENT | Block reading Support data |
| ERP | None | InvoiceRead | Permit once eligible |
| Analytics | SupportDashboard | FinanceDashboard | Block old scope, enforce new scope |
| Cloud IAM | SupportOpsRole | ABSENT | Block privileged operations |
| VPN | BasicVPN | BasicVPN | Continue checking lifecycle |
| Session | Old Support claims | New claims/session | Re-evaluate or revoke per risk |

### 19.1. Provisioning and Enforcement Must Coordinate

IGA requests role removal, yet SCIM/API or directory replication can lag. The application PEP should restrict old roles per current policy if it has fresh-source lookup or invalidation mechanisms. However, **the PEP does not replace deprovisioning**: old roles/credentials still must be revoked and reconciled.

### 19.2. Preventing Privilege Creep

Adding new roles without removing old ones causes users to accumulate permissions over multiple Moves. Compute **desired access**, compare with **observed access**, revoke `EXTRA_ACCESS`, and verify effective permissions at targets.

### 19.3. Step-Up Does Not Restore Permissions

Someone using a passkey and completing step-up must still receive DENY if the Support role has expired. **Assurance and authorization are two independent conditions.**

## 20. Leaver: Blocking Residual Access Paths

**Leaver** requires blocking access when an employment/contract relationship ends, while handling accounts, entitlements, sessions, tokens, and related principals.

- **HRIS/contract source** determines the termination time and which relationship is affected.
- **IdP** blocks new sign-ins and handles sessions/credentials per policy.
- **SCIM/API** deprovisions accounts/roles across SaaS and other systems.
- **API/backend PEP** checks current status so old sessions/tokens cannot bypass Leaver.
- **Cloud/VPN** removes independent keys, certificates, roles, or access paths where present.
- **Reconciliation** verifies target reality and tracks owner-assigned exceptions.

### 20.1. Illustrative Timeline

~~~text
18:00  HRIS: relationship TERMINATED
18:01  IdP disables account
18:02  SaaS-A SCIM deactivation succeeds
18:03  SaaS-B API errors; local session remains
18:04  SaaS-B backend reads current permission state -> DENY
18:09  SaaS-B deprovisioning finishes, session handled
18:10  IAM reconciles every required system
~~~

Timestamps are **hypothetical data**, not a universal SLA. If SaaS-B continues returning PERMIT because it checked only yesterday's cookie/role cache, offboarding is not yet safe.

### 20.2. Multiple Employment Relationships

A person ends a contract with legal entity A while remaining a valid employee of legal entity B. Policies must check **which relationship grants access to the specific resource**, rather than blocking all permissions of the identity when only one relationship ends.

### 20.3. Token and Session Risks

An unexpired JWT may carry stale roles. When near-instant blocking is required, design **short-lived tokens, revocation/introspection, session invalidation, or current-state lookups** according to system capabilities. Never claim all tokens are revoked instantly if APIs do not support it.

## 21. Service Accounts and Workload Principals

**Service accounts, bots, CI/CD pipelines, and workload identities** require separate policies. They lack human employment status.

| Condition | Example | Purpose |
| --- | --- | --- |
| **Principal** | deploy-job-prod | Identify service/job |
| **Owner** | platform-team | Assign accountable party |
| **Purpose** | release deployment | Prevent reuse for other tasks |
| **Environment** | production | Separate dev/prod |
| **Audience** | deployment-api | Prevent credential misuse across APIs |
| **Scope** | deployment.create | Avoid global cloud admin |
| **Expiry** | short-lived credential | Shrink abuse window |
| **Approval** | release approval | Control dangerous operations |
| **Lifecycle** | active / decommissioned | Revoke upon workload retirement |

### 21.1. Highly Privileged Workloads Must Not Act Arbitrarily for Users

If a user sends a command to a deployment service, the PEP must check:

- Whether the user is allowed to request the action.
- Whether the service is allowed to execute on the resource.
- Whether the release scope and version are approved.
- Whether SoD, approvals, and validity windows remain active.

Never use a service principal's high privileges to bypass user authorization.

### 21.2. Owner Mover/Leaver

When a workload's caretaker moves roles or leaves, **remove the departing person's admin permissions, hand over ownership, and review credentials/trust and workload permissions**. Never delete a running production service merely because its former owner became a Leaver.

## 22. Approval, SoD, JIT, and Exceptions

Some permissions are granted only with **business approval**, **Segregation of Duties (SoD)**, or **Just-in-Time (JIT) privilege**.

### 22.1. Approval Rule Example

~~~text
PERMIT payment.approve WHEN
  subject.hasApprovedRole("PaymentApprover")
  AND approval.validFor(payment.id)
  AND approval.expiresAt > now
  AND subject.identityId != payment.createdBy
  AND payment.amount <= approval.maxAmount
  AND authentication.freshStrongProof
ELSE DENY
~~~

This pseudocode shows a role alone is insufficient. An approval for payment-A must not apply to payment-B; the transaction creator cannot self-approve where SoD prohibits it.

### 22.2. JIT/PAM

A valid admin activation flow typically requires:

1. Checking eligibility and approved role.
2. Sufficient step-up performed close to the action.
3. Policy-compliant approval or break-glass mechanism.
4. Narrow entitlement grant with an expiration timestamp.
5. PEP blocking actions once expiry passes.
6. IAM revoking the role and reconciliation verifying removal.

**An expired JIT permission must result in DENY even if the role-removal connector is lagging.**

### 22.3. Exceptions Are Not Permanent Bypasses

Break-glass requires scope, time limits, an owner, protected credentials, logging, and post-incident review. Never write a rule saying "if the PDP is down, anyone is allowed admin access."

## 23. Auditing: Proving Decisions and Impact

A useful authorization log answers:

- **Who** or which workload made the request?
- What were the **action/resource/tenant**?
- Which **attribute sources and policy version** were used?
- Did the PDP return PERMIT, DENY, or INDETERMINATE?
- **Did the PEP block/execute within the proper scope?**
- Were obligations satisfied?
- Were there cache, PDP/PIP, token, or JML errors?

### 23.1. Sample Record

~~~json
{
  "correlationId": "req-20261123-1241",
  "decisionId": "authz-7721",
  "identityId": "person-1042",
  "principalType": "HUMAN",
  "clientId": "finance-portal",
  "action": "invoice.read",
  "resourceRef": "inv-412",
  "tenantRef": "tenant-a",
  "policyId": "finance-invoice-read",
  "policyVersion": 8,
  "decision": "DENY",
  "reasonCode": "RESOURCE_TENANT_MISMATCH",
  "enforcementResult": "BLOCKED",
  "evaluatedAt": "2026-11-23T10:00:00+07:00"
}
~~~

This is **illustrative JSON**, not a universal standard schema.

### 23.2. Three Distinct Outcomes

~~~text
Authentication: SUCCEEDED
Authorization: DENY
Enforcement: BLOCKED
~~~

And:

~~~text
Authentication: SUCCEEDED
Authorization: PERMIT
Enforcement: FAILED (database unavailable)
~~~

**The PDP returning PERMIT does not mean the transaction succeeded.** Conversely, a successful DENY means the action was prevented, not a system failure requiring permissions to be opened up.

Never write passwords, OTPs, private keys, full access/refresh tokens, session cookies, or unnecessary sensitive data into audit logs. Use safe references and appropriate retention.

## 24. Common Enforcement Vulnerabilities

| Vulnerability | Example | Defense |
| --- | --- | --- |
| **Missing PEP** | Delete endpoint skips policy check | Test every execution path |
| **Frontend-only control** | Button hidden while API allows | Enforce at backend |
| **BOLA/IDOR** | Changing ID to read another resource | Object-level authorization |
| **Broken Function Level Authorization** | Reader calls Admin API | Per-action permissions |
| **Mass assignment** | Client modifies role, owner, or status | Allowlist updatable fields |
| **Tenant spoofing** | Client asserts another tenantId | Trusted tenant context |
| **Confused deputy** | Privileged service acts unlawfully for user | Verify user + workload and delegated scope |
| **Stale group/role** | Post-Mover old token retains rights | Appropriate invalidation/recheck/revocation |
| **PDP fail-open** | PDP timeout defaults to PERMIT | Fail-safe, dedicated exceptions |
| **TOCTOU** | Role revoked before DB commit | Conditional updates/transactions |
| **Policy conflict** | Allow rule overrides security deny | Explicit combining rules |
| **Incorrect decision cache** | Tenant-A PERMIT reused for tenant-B | Full context/version cache keys |
| **Unsafe impersonation** | Support admin impersonates user unaudited | Authoritative delegation |
| **Async bypass** | Export job runs after Leaver | Reauthorize on execution/delivery |
| **Service excessive privilege** | Wildcard cloud role | Least privilege and owner lifecycle |

### 24.1. Mandatory Negative Tests

A system tested only for successful PERMITs struggles to catch bypasses. Test:

- Valid role but **wrong tenant**.
- Valid tenant but **no resource ownership**.
- Expired or revoked approvals.
- User sending `role=ADMIN` in request payloads.
- Mover/Leaver holding old tokens or sessions.
- Unavailable PDP/PIP.
- Stale policy and attribute caches.
- Concurrent requests when resource ownership changes.
- Background jobs executing after identity deactivation.
- Valid workload principal when the initiating user lacks permission.

## 25. Safe Policy Testing and Deployment

### 25.1. Test Matrix

| Subject/Context | Action | Resource | Expected |
| --- | --- | --- | --- |
| ACTIVE FinanceReader tenant-A | invoice.read | Finance invoice tenant-A | PERMIT if conditions met |
| ACTIVE FinanceReader tenant-A | invoice.read | Invoice tenant-B | DENY |
| ACTIVE FinanceReader tenant-A | invoice.approve | Invoice tenant-A | DENY |
| FinanceApprover without approval | invoice.approve | Invoice tenant-A | DENY |
| FinanceApprover who created invoice | invoice.approve | Same invoice | DENY per SoD |
| FinanceApprover with stale auth | invoice.approve | Invoice tenant-A | Block, require step-up |
| Mover leaving Finance, token has old role | invoice.read | Finance invoice | DENY |
| Leaver with active session | invoice.read | Any invoice | DENY |
| Workload lacking scope | invoice.export | Invoice tenant-A | DENY |
| PIP fails lifecycle status | invoice.approve | Invoice tenant-A | INDETERMINATE and block |

Expected results reflect the **illustrative policy**; each organization must incorporate its own exceptions, scopes, data classifications, and real-world cases.

### 25.2. End-to-End Tests

Tests must prove:

- PDP decides accurately, and the PEP **prevents side effects** on DENY.
- No REST, gRPC, queue, or admin API path bypasses checks.
- Policy versions/attributes apply consistently across instances.
- JML events trigger invalidation or rechecking.
- Audits distinguish policy decisions from business outcomes.
- Fail-safe behavior works during PDP/PIP timeouts or network partitions.
- Tenant/owner rights are enforced directly on the resource.
- Break-glass is bounded and audited.

### 25.3. Shadow Evaluation and Rollout

A new policy can run in **shadow mode** to compare expected outcomes against the active policy, though shadow results **must not grant real access**.

Rollouts should include approval, testing, canarying, version tracking, monitoring, and a controlled rollback plan. Rolling back to an older, broader policy can **reopen privileges**, so it must undergo security review first.

## 26. Operational Metrics

| Metric | Purpose |
| --- | --- |
| **Policy evaluation latency** | Track PDP latency |
| **Enforcement coverage** | How many APIs/domain operations have verified PEPs |
| **Decision distribution** | PERMIT/DENY by action/resource and risk |
| **Indeterminate rate** | Detect PIP/PDP errors |
| **Fail-open incidents** | Detect operations executing without valid decisions |
| **Stale policy/attribute age** | Track old data causing residual permissions |
| **BOLA/tenant isolation findings** | Measure object/tenant-level flaws |
| **SoD violation count** | Monitor separation-of-duties violations |
| **JIT expiry compliance** | Temporary privileges expire per policy |
| **Leaver denial latency** | Time from effectiveAt until PEP blocks per policy |
| **Audit completeness** | Coverage of actor, action, resource, decision, and outcome |
| **Service identity policy coverage** | Workloads have valid owners, expiries, and scopes |

**High SSO login success rates or PDP PERMIT counts do not prove authorization is secure.** Reconcile actual states and verify PEPs have no bypasses.

## 27. End-to-End Scenario: Multi-Tenant Finance Portal

Suppose an enterprise runs a Finance Portal with OIDC SSO login and invoice data across multiple tenants.

### 27.1. Joiner

**An** is hired into Finance with `effectiveAt` 2026-12-01. HRIS confirms the record, IdP creates the account, and IGA approves FinanceReader via SCIM.

- Before effectiveAt, An only has preboarding scope if policy permits.
- After effectiveAt, the backend checks FinanceReader, tenant, and department before returning invoices.
- Reconciliation verifies correct permissions and absence of FinanceAdmin.

### 27.2. Mover

On 2027-01-10, An transfers to Operations. IGA computes the new desired state and removes FinanceReader; an old token still holds Finance claims.

An calls the invoice-read API, yet the backend PEP checks current status/roles and returns **DENY**. IAM continues revoking groups/roles, handling sessions, and reconciling old rights. **Valid authentication does not keep Finance permissions valid after a Mover event.**

### 27.3. Leaver

An leaves the company. The IdP blocks new logins, yet a local Finance Portal session has not expired. The PEP checks current lifecycle status and returns DENY. Pending export jobs are re-evaluated per policy; tokens/sessions and SaaS accounts are revoked, and reconciliation verifies closure.

### 27.4. PDP Failure During Payment Approval

The Finance Portal cannot reach the PDP while a user attempts to approve a payment. The system **does not auto-PERMIT because the user completed MFA**, instead blocking or invoking an approved exception workflow. Audit logs record the error and the owner resolves it.

## 28. Policy Enforcement Design Checklist

| Question | Evidence |
| --- | --- |
| Are authentication, authorization decision, and enforcement clearly separated? | OP/RP/PEP/PDP design |
| Does the PEP protect every endpoint, job, and service? | Inventory, integration tests |
| Is deny-by-default enforced? | Negative tests |
| Is the principal taken from verified tokens/sessions? | Issuer/audience/signature/identity link |
| Are actions checked against specific permissions? | Role–permission mapping |
| Are resource, owner, and tenant checked? | Object-level tests and query scoping |
| Do PIP attributes come from authoritative sources? | HRIS/IGA/resource ownership |
| Are policy conflicts and obligations defined? | Policy combining rules |
| Are approvals, SoD, and JIT checked? | Records with expiry and scope |
| Does Mover block old roles/tokens? | Current-state tests, invalidation |
| Does a Leaver with an active session receive DENY? | Session tests and deprovision workflow |
| Are SCIM/APIs used in their proper roles? | Provisioning and reconciliation |
| Is TOCTOU handled? | Transaction/version checks |
| Do DB and object storage provide defense in depth? | RLS/query filtering, object policies |
| Do microservices verify both user and workload authority? | Delegation and mTLS/tokens |
| Do async jobs recheck permissions when needed? | Job authorization tests |
| Are PDP/PIP outages handled safely? | Fallback/runbooks and fault tests |
| Do caches have proper TTLs, keys, and invalidation? | Policy/identity/resource versions |
| Are multi-instance policy rollouts monitored? | Version telemetry and drift |
| Do logs separate decision from execution? | Correlation ID, action, result |
| Are tokens/secrets excluded from audits? | Redaction, read access, and retention |
| Do workloads have owners and least privilege? | Service identity inventory |
| Are BOLA, tenant spoofing, and mass assignment tested? | Negative test matrix |
| Are there KPIs for enforcement coverage and residual access? | Dashboards and owners |

## 29. Common Misconceptions

1. **"Having an Admin rule is enough."** Without a PEP at the endpoint, the rule can be bypassed.
2. **"Successful OIDC/SSO login means allowed."** Authentication does not decide business permissions.
3. **"Hiding a button blocks access."** The backend still needs checks.
4. **"Gateway checked scope, so the service doesn't need to check invoice owner."** Gateways usually lack object context.
5. **"PDP PERMIT means the backend can ignore constraints."** The PEP must enforce all conditions.
6. **"If the token hasn't expired, the role is definitely still valid."** Mover/Leaver can revoke rights before token expiration.
7. **"If the PDP fails, default to allow."** Fail-safe behavior and controlled exceptions are required.
8. **"Same role means access across all tenants."** Tenant isolation is an independent condition.
9. **"Object IDs are hard to guess, so permission checks aren't needed."** IDs are not authorization evidence.
10. **"SoD is just comparing two roles."** It also involves actor, creator, and transaction-level conditions.
11. **"SCIM deactivation terminates all tokens/sessions."** SCIM scope differs from session management.
12. **"One cached PERMIT works for all resources."** Decisions depend on context and versions.
13. **"A high-privilege service can act arbitrarily for any user."** Both user and workload authority are needed.
14. **"Step-up fixes erroneously granted permissions."** Strong authentication does not validate unapproved entitlements.
15. **"Leaver only requires disabling the IdP."** APIs, SaaS, tokens, and local sessions require separate handling.
16. **"A PERMIT log means the transaction succeeded."** Decision differs from execution outcome.

## 30. Self-Assessment Questions

1. How does policy enforcement differ from policy decision? Give an example where the PDP is right but the PEP is wrong.
2. What responsibilities do PEP, PDP, PIP, and PAP have, and how does data flow among them?
3. Why are deny by default and complete mediation more important than merely hiding buttons?
4. Why is a valid access token not enough to read invoice-412?
5. How must RBAC FinanceReader combine with ABAC tenant and department conditions?
6. How does BOLA differ from lacking permission on an Admin API?
7. When a client sends a forged tenantId, what should the backend do?
8. The PDP returns PERMIT with maxRows and an audit obligation. What must the PEP do?
9. If the PIP fails to return employment status, why should ACTIVE not be assumed?
10. How can caching keep the Support role effective after a Mover event?
11. Explain TOCTOU when a role is revoked between PDP decision and DB commit.
12. Why must an export worker recheck permissions at runtime?
13. How does a user principal differ from a workload principal in service-to-service calls?
14. A Leaver still holds a session while the IdP is disabled: how should the PEP behave?
15. Does successful step-up allow skipping approval and SoD checks?
16. Why do service accounts need separate owners and policies?
17. Write a negative test preventing cross-tenant reads.
18. How do you monitor policy rollouts across all service instances?
19. What must audit logs record to distinguish DENY from a post-PERMIT DB error?
20. Name three KPIs that evaluate real enforcement rather than merely counting rules or logins.

## 31. Key Takeaways

**Policy enforcement** turns **authorization decisions into actual system behavior**. An IAM system must not merely check roles, but verify the **exact subject, action, resource, tenant, attributes, timing, approvals, and context**. A trustworthy **PEP** blocks or executes according to the **PDP**, relying on **PIP** attributes and policies governed by the **PAP**.

In **Joiner–Mover–Leaver**, **IdP/SSO** handles authentication, **SCIM/APIs** manage accounts, **RBAC/ABAC** define entitlements, and the **PEP in the backend/API/data plane** ensures permissions are enforced properly at time of use. To reduce **residual access**, apply **deny by default, per-object/tenant checks, anti-bypass controls, stale cache/session handling, workload principal protection, JML rechecks, auditing, and reconciliation**. **A PERMIT decision or a successful deprovisioning command does not by itself prove every access path is safe**; final proof is legitimate operations executing within scope and unauthorized operations actually being blocked.
