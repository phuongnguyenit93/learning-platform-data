# Constraining Actions, Resources, and Access Context

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **API Authorization** chapter. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect for authentication, and understand authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses across web, mobile, and service applications.

This is protocol-level security knowledge applicable across platforms. The content does not depend on Java, Spring, or Spring Security.

A valid access token only indicates that the token was issued under an authorization grant and may carry information about the client, subject, audience, scope, or permissions. That is not sufficient to conclude that every action on every resource is allowed. Every API request needs to be evaluated against at least four components:

- **Subject**: which user or workload is making the request?
- **Action**: what does the subject want to do?
- **Resource**: which specific object is the action targeting?
- **Context**: under what conditions does the request occur and does it satisfy the current policy?

For example, the `invoice.read` scope may allow a client to call the invoice-reading API group, but it does not mean a user can read invoices belonging to another tenant. The API must still check permissions on the specific invoice, the subject's relationship to the tenant, and business conditions.

After this lesson, learners will be able to:

- Distinguish token validation from per-request authorization decisions.
- Model access decisions by subject, action, resource, and context.
- Combine scopes, roles, attributes, and resource relationships in a controlled manner.
- Design object-level and tenant-level permission checks to prevent IDOR/BOLA.
- Apply default-deny, context checks, step-up authentication, and auditing.
- Avoid authorization flaws caused by over-trusting claims, incorrect caching, or checking at the wrong layer.

## Token Validation Is Not the Final Permission Decision

A resource server/API needs to validate an access token before using its claims. Depending on the token type, validation may include checking signature or introspection, issuer, audience, expiration, status, and profile conditions. Only then does the API use the verified information as input to its authorization policy.

The two steps answer different questions:

| Step | Question | Example |
|---|---|---|
| Authentication/token validation | Is the token valid, issued by a trusted issuer, and intended for this API? | Valid signature, right `iss`, `aud` contains `billing-api`, token not expired. |
| Authorization | Is the subject allowed to perform this specific action on this specific resource in the current context? | User has `invoice.read` permission and the invoice belongs to a tenant they can access. |

Authorization must not be skipped simply because a token is valid. Conversely, policies should not be evaluated on unverified claims: an attacker can forge a payload with `role=admin`, `tenant_id=...`, or `scope=...` if the API only decodes a JWT without verifying it.

### Access Tokens Are Input, Not the Entire Policy

An access token may contain or reference:

- `iss`: Authorization Server that issued the token.
- `aud`: intended resource server receiving the token.
- `sub`: principal represented by the token, depending on grant/profile.
- `client_id` or client-identifying claim: application requesting permissions.
- `scope`: granted permission scope.
- `roles`, `groups`, or custom claims: policy attributes if defined by the issuer and profile.
- `exp`, `nbf`, `iat`, `jti`: token timestamps and identifier.

The API must understand the semantics of each claim according to its contract with the issuer. Do not infer that `sub` is always an End-User; in the Client Credentials Grant, the token typically represents a client/service principal. Do not treat `client_id` as a user identity. Do not use an ID Token to call an API in place of an access token.

### Audience and Scope Must Be Checked at the Right API

A token with a valid signature that was issued for a different API must not be accepted. For instance, `aud=reporting-api` is not grounds to access `payments-api`. An API must check its own audience.

Scope typically expresses permissions at the API-group or functional level. An API may check `invoice.read`, yet still needs to verify whether the caller is allowed to read invoice `INV-2048`. Broad scopes do not replace object-level or tenant-level checks.

## Decision Model: Subject, Action, Resource, Context

An authorization decision can be modeled as follows:

```text
Decision = Policy(
    subject,
    action,
    resource,
    context
)
```

| Component | Question to determine | Example data |
|---|---|---|
| Subject | Who is requesting? | Internal user ID, service principal, client ID, verified tenant membership. |
| Action | What action is requested? | `invoice.read`, `invoice.approve`, `user.delete`. |
| Resource | Which specific object is affected? | Invoice ID, project ID, account ID, record ID. |
| Context | What conditions apply right now? | Tenant, resource state, time, risk level, assurance, network/device signals. |

The policy returns a decision such as `allow` or `deny`, possibly accompanied by reasons, obligations, or additional requirements. The default should be deny if the policy does not explicitly define an allowed case.

### Subject

The subject must be determined from a verified token and trusted identity data. With an OIDC user token, the RP/resource server can map `(iss, sub)` to an internal account ID. With machine-to-machine calls, the subject may be a service account or workload identity.

Do not take the subject from a `user_id` sent by the client in the request body and trust that it represents the logged-in user. The client can modify that value. The API should derive the principal from the verified security context and compare it against resource ownership/relationships.

### Action

Actions should describe business intent rather than relying solely on the HTTP method. `GET` may read sensitive data; `POST` may create, approve, or execute a payment. Two endpoints both using `POST` can carry different risks and permissions.

Example actions:

- `invoice.read`: view an invoice.
- `invoice.update_draft`: modify an unissued invoice.
- `invoice.approve`: approve an invoice.
- `payment.execute`: execute a payment.
- `user.disable`: disable an account.

Separating actions helps policies accurately reflect business rules and avoids granting broad permissions merely because multiple endpoints share the same HTTP verb.

### Resource

The resource is the specific object acted upon. Beyond checking permission to call an endpoint, the API must check permission on the resource identified in the path, query, or body.

For example, a principal authorized to read invoices in tenant `north` must not read invoice `INV-2048` belonging to tenant `south`, even if both endpoint and scope are valid.

### Context

Context contains data that can alter the decision at request time:

- Current tenant/organization and active membership.
- Resource state: draft, approved, locked, deleted.
- Timestamp, business window, or approval deadline.
- Authentication assurance level, if required by the action.
- Risk signals such as new device, anomalous location, or network zone.
- Status of account, session, grant, or suspended permissions.

Context must come from trusted sources with appropriate freshness. Do not trust headers like `X-Tenant-ID`, `X-Role`, or `X-Device-Trusted` set by the caller unless the gateway/API authenticates and binds those values.

## PEP, PDP, and Where Policy Is Enforced

A common architecture separates the enforcement point from the decision point:

- **Policy Enforcement Point (PEP)**: component that intercepts requests and enforces allow/deny outcomes. The PEP can reside in an API gateway, middleware, or directly within a service.
- **Policy Decision Point (PDP)**: component that evaluates policies based on subject, action, resource, and context.
- **Policy Administration Point (PAP)**: place where policies are managed, approved, and updated.
- **Policy Information Point (PIP)**: source providing attributes/relationships needed for decisions, such as tenant membership or resource state.

```mermaid
flowchart LR
    C[Client] --> G[API Gateway / PEP]
    G --> V[Validate access token]
    V -->|Valid token| PEP[PEP at API]
    V -->|Invalid| X[401 Unauthorized]
    PEP --> PDP[PDP / Policy engine]
    PDP <-->|Attributes and relationships| PIP[PIP: directory, tenant, resource state]
    PAP[PAP: policy administration] --> PDP
    PDP -->|Deny| D[403 Forbidden]
    PDP -->|Allow| S[Execute business action]
    S --> A[Audit event]
    D --> A
```

A gateway can reject invalid tokens, missing coarse scopes, or malformed requests. However, the service owning the data usually still needs to check permissions on the specific object because the gateway may lack up-to-date resource state, tenant details, or business relationships.

Do not place authorization solely in the frontend. Hiding buttons or routes only improves UX; callers can invoke APIs directly. The final decision must be enforced server-side / by the resource owner.

## Combining Scope, Roles, ABAC, and ReBAC

No single model fits every API. Many systems combine approaches:

### Scope-Based Authorization

Scopes are typically issued by the Authorization Server to the client and limit the API/action groups a token can request. For instance, `invoice.read` allows invoking invoice-reading functions.

The advantage is that scopes can be checked quickly and are tied to the authorization grant. The limitation is that scopes are usually too coarse to express permissions on individual invoices, tenants, or business states.

### Role-Based Access Control (RBAC)

RBAC assigns roles to principals and maps roles to permitted actions. For example, `finance-approver` may be allowed to approve invoices within an organizational domain.

Roles need explicit scoping: a system-wide role differs from a role within a tenant/project. Do not use a generic `admin=true` claim across all resource servers if its meaning and scope are not strictly defined.

### Attribute-Based Access Control (ABAC)

ABAC decides based on attributes of the subject, resource, action, and environment. For example:

- Subject belongs to the finance department.
- Resource has `tenant_id=north` and status `pending`.
- Action is `invoice.approve`.
- Context indicates the transaction is within the approval limit granted to the principal.

ABAC fits well when policies depend on multiple attributes and dynamic conditions. Ensure attributes come from trusted sources, update promptly, and have clear schemas/semantics.

### Relationship-Based Access Control (ReBAC)

ReBAC relies on relationships between subject and resource—for example, the user is the owner, member, reviewer, or delegate of a project. Someone can read a document because they are a member of the project containing that document.

ReBAC is useful for collaborative systems, multi-tier organizations, and resource sharing. Check current relationships and avoid using overly stale relationship caches after membership revocation.

### Combining Multiple Layers

A decision can require all conditions together:

```text
ALLOW only if:
  token is valid
  AND token audience includes this API
  AND token scope permits invoice.approve
  AND subject has finance-approver role in resource tenant
  AND subject is related to the invoice's tenant
  AND invoice.status == "pending"
  AND transaction amount is within subject approval limit
  AND required authentication assurance is satisfied
```

Combined conditions prevent situations where a token holds a scope while the subject lacks business authority over the specific resource.

## Tenant Constraints and Object-Level Access

In multi-tenant applications, every query and operation must be constrained to tenants the principal is authorized to access. Do not rely on a client-supplied tenant ID as the sole basis.

Example request:

```http
GET /tenants/north/invoices/INV-2048 HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

The API must:

1. Validate the token and extract the principal from the verified token.
2. Determine authorized tenants from server-side memberships/relationships.
3. Load the invoice by both `tenant_id` and `invoice_id`; do not look up by ID alone if IDs might be guessed or belong to other tenants.
4. Check the `invoice.read` action per role/relationship/policy.
5. Return data only when all conditions pass.

Conceptual query example:

```sql
SELECT *
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id IN (:tenants_authorized_for_subject);
```

This is a modeling example, not a query replacing a policy engine. Queries should be designed to enforce tenant constraints directly at the data access layer where appropriate, reducing the risk of code forgetting checks after loading an object.

### IDOR/BOLA

Insecure Direct Object Reference (IDOR) or Broken Object Level Authorization (BOLA) occurs when an API allows a caller to access an object simply by knowing or guessing its ID. Having a valid token or matching endpoint scope does not prevent this flaw.

Example:

- Alice holds a token with `invoice.read`.
- Alice changes `invoice_id` from her own invoice to Bob's ID.
- The API checks only the scope and returns Bob's invoice.

The vulnerability lies in missing subject-resource relationship checks. The API must verify ownership, tenant membership, or sharing permissions on each individual object.

## Access Context and Step-Up Authentication

Context can include risk signals, but signals must be evaluated at their actual trust level:

| Context signal | Can be used to | Should not be used to |
|---|---|---|
| Network/IP zone | Add conditions or detect anomalies | Prove user identity with certainty; IPs can change or be shared. |
| Device posture | Increase/decrease risk level if backed by trusted attestation | Trust headers sent directly by browser/client. |
| Authentication freshness | Require re-authentication for sensitive actions | Infer MFA solely from a recent login timestamp. |
| Verified `acr`/`amr` per OIDC policy | Evaluate authentication level/method asserted by the OP | Assume provider-specific values share identical semantics. |
| Resource state | Prevent invalid-state actions, e.g., approving a paid invoice | Rely on stale cached state without re-checking at commit time. |
| Risk score | Trigger step-up, restrictions, or review | Use an unexplained score as the sole decision across all scenarios. |

For high-risk actions such as fund transfers, changing recovery methods, or granting admin roles, policies may require a short `max_age`, an appropriate `acr`, transaction confirmation, or secondary approval. Freshness and assurance are distinct properties: a recent authentication is not necessarily a strong authentication.

If a policy requires step-up, the API can return a contract-defined error/response so the client initiates a new OIDC authorization request with the required assurance parameters. After the user completes it, the RP must validate the new ID Token and bind the result to the exact pending transaction/action. Do not proceed merely because a client sends a self-asserted `mfa=true` claim.

## Default-Deny and Result Handling

Authorization should default to deny when:

- No trusted subject can be identified.
- The action is not described by policy.
- The resource does not exist or is outside the principal's scope.
- Attributes/relationships needed for a decision are missing.
- The PDP/PIP is unavailable and policy requires fail-closed.
- Context fails conditions or policies conflict.

Do not convert PDP errors into allow to preserve availability. If a business case requires fail-open, it must be separately approved, restricted in resources/actions, and backed by compensating controls. For personal, financial, or administrative data, fail-closed is usually the safer choice.

### HTTP 401 and 403

| Status | Common meaning | Client behavior |
|---|---|---|
| `401 Unauthorized` | Missing or invalid credentials/token per the API's authentication scheme | May need to sign in or obtain a new token; do not retry indefinitely with the same invalid token. |
| `403 Forbidden` | Request is authenticated but disallowed by policy | Do not repeat the same request as if the token expired; display access denied or appropriate guidance. |
| `404 Not Found` | Resource does not exist; some APIs use this to avoid disclosing existence to unauthorized callers | Must be consistent per policy and avoid unintended information leakage. |

An API may use 404 instead of 403 in some object-level cases to curb enumeration, but must design this consistently so clients and operations do not misinterpret responses.

## Consistency, Caching, and Permission Revocation

Authorization decisions can depend on fast-changing data: a user removed from a tenant, a role revoked, a resource transitioning state, or a consent/grant withdrawn. If policies or memberships are cached too long, revoked permissions may continue to be honored.

Cache design should consider:

- Cache keys must include subject, action, resource, and context attributes affecting policy.
- TTLs should reflect acceptable revocation latency.
- Changes to roles, memberships, or resource ACLs need appropriate invalidation/events.
- Never reuse an allow decision for resource A on resource B merely because subject and action match.
- For sensitive operations, re-check permissions close to commit time.

### TOCTOU

Time-of-check to time-of-use (TOCTOU) occurs when a policy is checked at one moment but state changes before the action completes. For example, a user still holds approval permission when the API checks, but membership is revoked before the database transaction writes.

For critical actions, bind permission checks to the commit operation using transactions, version checks, conditional updates, or appropriate consistency mechanisms. Not every system needs distributed locks; the level of assurance should match the impact of a stale decision.

## Auditing and Decision Explainability

Log enough audit detail to answer who did what, on which resource, under what conditions, and why it was allowed/denied. A useful audit event may include:

- Verified internal principal or service identity.
- Issuer/client reference and token ID (`jti`) if appropriate, without storing the raw token.
- Sanitized action and resource identifier.
- Tenant/organization context.
- Policy/rule version or decision ID.
- Allow/deny outcome and appropriate reason code.
- Timestamp, correlation ID, and request origin.

Do not log access tokens, refresh tokens, client secrets, or unnecessary sensitive data. Logs must be tamper-protected and readable only by authorized personnel.

## End-to-End Example

A multi-tenant invoicing platform allows finance staff to approve invoices belonging to their tenant, but only when the invoice is in pending status and the amount is within their approval limit.

1. The client sends a request to the API with an access token.
2. The API validates the token, issuer, audience, expiration, and `invoice.approve` scope.
3. The API extracts the subject from the verified token and maps it to an internal account.
4. The API loads the invoice by `invoice_id` and a tenant determined from trusted membership, never trusting a client-selected tenant ID.
5. The PDP evaluates whether the subject holds the `finance-approver` role in that tenant, has an appropriate relationship to the invoice, and whether `invoice.approve` is permitted.
6. The PIP supplies invoice status, approval limit, and current context.
7. If the invoice is `pending`, the amount is within limit, and all other conditions pass, the PDP returns allow. If the invoice is already `approved`, the amount exceeds the limit, or the subject belongs to another tenant, the PDP returns deny.
8. The API executes the update inside a transaction and checks status/version to prevent TOCTOU, then writes an audit event.

In this example, scope only indicates the client/token may request the approval function. Actual authority over the specific invoice still depends on role, tenant, relationship, status, and limit.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Checking only token validity | Token holder can perform actions beyond business permissions | Separate token validation from authorization decisions. |
| Treating scope as permission on all objects | BOLA/IDOR, reading or modifying another tenant's data | Check subject-resource relationships and tenants on each object. |
| Trusting client-supplied `user_id`, `tenant_id`, or roles | Callers can spoof subjects/contexts | Derive principal from verified tokens and attributes from trusted server-side sources. |
| Authorizing only in the frontend/API gateway | Direct requests to services can bypass controls | Enforce PEP at the resource owner/service; treat gateway as an additional layer. |
| Using global roles for multi-tenant data | Role in tenant A accidentally takes effect in tenant B | Bind roles to tenants/resources and check current memberships. |
| Caching allow results too long | Revoked permissions continue to be accepted | TTLs, invalidation/events, and re-checking before commit for sensitive actions. |
| Failing open on PDP errors | Policy engine outage allows all requests | Default-deny/fail-closed for sensitive resources; define clear operational procedures. |
| Ignoring resource state | Permits out-of-sequence business operations | Include resource state in policy and check consistently at commit. |
| Skipping decision audits | Difficult to investigate unauthorized access and prove compliance | Log principal/action/resource/context/decision ID without logging tokens. |

## Key Takeaways

- Authorization decisions should evaluate subject, action, resource, and context; a valid token is merely an input to the decision.
- APIs must validate access token, issuer, and audience before using claims; never decode and trust payloads blindly.
- Scopes restrict API/action groups, but do not replace object-level, tenant, ownership, or relationship checks.
- Combine RBAC, ABAC, and ReBAC as needed; attributes/relationships must come from trusted sources and be sufficiently fresh.
- Enforce policies at the server/resource owner with PEP/PDP; the frontend only supports UX.
- Default to deny when data is missing or policy is indeterminate; do not fail open arbitrarily on PDP/PIP errors.
- Bind caches to subject/action/resource/context and re-check permissions close to commit time to mitigate TOCTOU.
- For sensitive actions, combine freshness, assurance (`acr`/`amr`), and business conditions; recent authentication alone does not prove authorization.
- Log explainable audit decisions without storing raw tokens or credentials.