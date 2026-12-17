# Separating Token Validation from Business Authorization

A Resource Server (RS) must answer two independent questions when receiving a request to an OAuth 2.0–protected API: **is the access token valid and issued for this API**, and **is the principal in the token's context permitted to perform the action on the specific resource**. The first question belongs to credential/token validation; the second belongs to authorization. Conflating these two steps makes systems prone to over-granting permissions, skipping ownership checks, or mistaking a validly signed token for permission to access all data.

OAuth 2.0 provides access tokens so clients can access resources within granted permissions. OpenID Connect (OIDC) adds user authentication for clients via ID tokens. A valid access token does not necessarily prove an interactive user login occurred: a token may represent a user or a workload/client itself, depending on the grant and policy. The RS must verify tokens against the proper profile, and then enforce business policies on every request, action, and resource.

This lesson covers general OAuth 2.0/OIDC security applicable to web servers, SPAs, native apps, API gateways, microservices, and workloads, independent of Java, Spring, or any specific framework.

## 1. Three Concepts to Keep Separate

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Access token validation | Is the credential trustworthy, still valid, and intended for this RS? | Valid signature, right `iss`, right `aud`, token not expired. |
| Principal identification in the request | Which subject/client and permission context does the token represent? | `(iss, sub)`, `client_id`, scope, trusted tenant claim. |
| Business authorization | Is this principal permitted to perform this action on this resource in the current context? | A user can view invoices in their own tenant, but cannot approve an invoice they created themselves. |

Token validation is a prerequisite for trusting data inside the token. It is not the final decision on whether a user may read, edit, delete, or approve every resource. Conversely, a business policy can never turn an invalidly signed or wrong-audience access token into a valid credential.

### 1.1. An Access Token Does Not Equal a User Login

OAuth 2.0 is an authorization protocol. With the Authorization Code Flow, an access token may carry a permission context tied to a user; with Client Credentials, an access token represents a client/workload with no end user logged in. Therefore, the RS must not assume that every request carrying an access token is executed by an interactive human user.

An OIDC ID token is an assertion about a user authentication result meant for an OIDC client (Relying Party). Resource Server APIs should not accept ID tokens in place of access tokens. If business logic requires authentication strength, authentication timestamp, or MFA method, use claims/profiles defined and trusted for that purpose—never infer them merely from the presence of a Bearer token.

### 1.2. General Processing Flow

```mermaid
flowchart TD
    A[Client sends request + access token] --> B[Extract credential]
    B --> C{Format and method valid?}
    C -- No --> X[Reject token validation]
    C -- Yes --> D[Verify token: issuer, signature, audience, lifetime, status]
    D --> E{Token accepted?}
    E -- No --> X
    E -- Yes --> F[Construct principal and authorization context]
    F --> G[Check coarse scopes/permissions]
    G --> H[Load resource and business context]
    H --> I[Evaluate ownership, tenant, and policy]
    I --> J{Permitted?}
    J -- No --> Y[Deny per policy]
    J -- Yes --> K[Execute action and write appropriate audit]
```

These steps can be distributed across gateways, middleware, and services. However, the service ultimately responsible for its data and actions must ensure policies cannot be bypassed via alternative access paths.

## 2. Step One: Validating the Access Token

The RS must construct a principal only after the token has passed all mandatory checks. How verification works depends on the token format and the AS profile agreed upon.

### 2.1. If the Access Token Is a JWT

Checks typically include:

- **Signature:** verify with public keys fetched from the trusted issuer's JWKS/metadata; permit only configured algorithms, and never unconditionally trust an algorithm self-declared by the token.
- **Issuer (`iss`):** must match the configured, trusted issuer exactly.
- **Audience (`aud`):** must include the identifier of the API/resource server handling the request.
- **Lifetime (`exp`, `nbf`, `iat`):** validate expiration, not-before, and time bounds per profile; apply only small, controlled clock skew.
- **Token profile/type:** accept only the exact access token type expected by the API; never confuse ID tokens, logout tokens, or JWT assertions with access tokens.
- **Scopes and claims:** validate data types, issuer provenance, and agreed semantics; never trust arbitrary claims solely because they appear in a JWT.
- **Sender constraint:** if the token is DPoP- or mTLS-bound, verify the corresponding proof/certificate rather than treating it as an ordinary bearer token.
- **Status:** if the architecture requires checking revoked tokens/grants, use introspection, a denylist, or a published status mechanism.

Never merely decode the payload and trust claims. A JWT can be read without knowing the signing key; integrity and origin are only confirmed after verifying the signature and required claims.

### 2.2. If the Access Token Is Opaque

Opaque tokens do not expose claims for local RS verification. The RS typically uses token introspection or a status verification mechanism provided by the AS. During introspection, the RS must verify that the response comes from the trusted AS and inspect applicable fields such as `active`, `iss`, `aud`, `scope`, `client_id`, `sub`, and lifetime if returned.

Never send an opaque token to an arbitrary endpoint to "see if it works." The introspection endpoint is a sensitive interface requiring RS authentication, TLS, permission boundaries, and log controls. Never allow end clients to call introspection using RS credentials.

### 2.3. Stop at Validation When a Token Is Invalid

If the signature is invalid, issuer is untrusted, audience is wrong, token is expired, or token status is unacceptable, the RS must not proceed to use claims from the token for business permission decisions. Normally the RS returns `401` and an appropriate Bearer challenge. Never try to "compensate" by looking up a user by email, username, or ID in the request.

## 3. Step Two: Constructing Principal and Authorization Context

After verifying the token, the RS creates an internal representation for the subject/client. The principal needs a stable identifier and clear provenance.

For OIDC/OAuth user tokens, the external identifier is commonly the `(iss, sub)` pair. Never use `sub` alone globally because two issuers can assign the same subject string to different individuals. For workload/client tokens, the principal can derive from issuer and client/workload identity per the deployed profile; never assume `sub` is always an end user.

The authorization context may contain:

- Issuer and principal type (user, service/workload, or client).
- Verified subject/client identifier.
- Client ID, audience/resource, and granted scopes.
- Tenant or organization context if that claim originates from a trusted source with clear semantics.
- Authentication level (`acr`), authentication time (`auth_time`), or authentication method if needed by business logic and supported by the OP.
- Token/session identifier or sender-constraint state where needed for auditing/controls.

Do not dump the entire token payload into a business object for any module to read arbitrarily. Map only required claims, validate source and data types, and avoid storing raw tokens in sessions, logs, or audit records.

### 3.1. Never Trust Client-Supplied Data Over Verified Claims

Headers such as `X-User-Id`, `X-Tenant-Id`, `X-Role`, or `X-Authenticated-User` can be spoofed by clients if requests reach services directly without a trusted gateway overwriting and protecting them. Never treat these values as identity or permissions simply because the header names sound internal.

If a gateway passes principals to backends via internal headers, ensure:

- Backends accept requests only from the gateway over an authenticated channel (e.g., network policy and mTLS).
- The gateway strips any identically named client-sent headers before adding verified values.
- Backends have no public path bypassing the gateway, or still verify tokens independently.
- Headers follow an explicit schema/source, resist spoofing, and are tested across proxies.

## 4. Scope Is API-Level Granted Permission, Not the Entire Business Rulebook

Scopes usually describe permissions granted to a client in an API context, for example:

- `invoices.read`: may request reading invoices.
- `invoices.write`: may request creating/updating invoices.
- `invoices.approve`: may request approving invoices.

Scope is an important authorization boundary, and the RS must enforce it when endpoints require it. However, scopes are usually coarse-grained: they indicate the kinds of actions a client may request, not necessarily which specific resources belong to the principal.

For example, a token with `invoices.read` does not mean the user may read every invoice across every tenant. The RS still must verify whether the user belongs to the tenant, has a relationship with the invoice, or holds administrative rights over that resource.

### 4.1. Distinguishing Scope, Role, and Policy

| Component | Level | Example | Who Evaluates? |
| --- | --- | --- | --- |
| Scope | Permissions granted to client/API | `invoices.read` | RS checks token and endpoint requirement. |
| Role | Functional group/standing in business domain | `finance-approver`, `tenant-admin` | Application/authorization service from trusted role source. |
| Attribute | Properties of subject, resource, or environment | `department=finance`, `amount=5000`, `region=VN` | Policy evaluator. |
| Relationship | Relation between subject and resource | Invoice creator, project-owning group member | Policy evaluator or relationship system. |
| Business policy | Decision rules combining multiple conditions | An approver cannot approve a transaction they created themselves | Service/policy engine. |

Role claims in access tokens can be useful when the issuer is trusted, audience matches, and role lifecycles are managed. Yet roles can become stale or overly broad. Never read role names from request parameters, unprotected cookies, or client-supplied metadata.

### 4.2. Permissions Cannot Be Elevated by Modifying Requests

Clients cannot inject scopes, roles, or tenants into a request body to bypass token limits. For instance, the following payload is not proof of permission:

```json
{
  "invoice_id": "INV-2048",
  "tenant_id": "tenant-admin",
  "role": "finance-approver",
  "action": "approve"
}
```

Client-sent `tenant_id`, `role`, or `action` fields may describe what is requested, but the RS must retrieve identity, membership, and permissions from trusted sources and decide independently. If an API allows clients to specify a target tenant or object, the service must verify that the principal has permission within that scope.

## 5. Authorization by Resource and Action

Business decisions should center on the triad:

1. **Subject:** which user or workload is requesting?
2. **Action:** which operation is being attempted?
3. **Resource:** which object is being acted upon?

Policies can incorporate environmental conditions and business state. Example:

```text
ALLOW invoice.approve IF
    principal.type == "user"
    AND principal has scope "invoices.approve"
    AND principal is member of invoice.tenant
    AND principal has role "finance-approver"
    AND principal.id != invoice.created_by
    AND invoice.status == "PENDING_APPROVAL"
    AND invoice.amount <= principal.approval_limit
ELSE DENY
```

This is an illustrative policy. Claim names, role sources, and amount rules must be defined by the business domain. The core point is that scope is just one condition; ownership, tenant, status, and limits must also be evaluated.

### 5.1. Server-Side Per-Object Permission Checks

Never rely on the client hiding buttons, filtering lists, or omitting IDs. Attackers can alter URLs, path parameters, queries, JSON bodies, or invoke the API directly. Every request must enforce permissions on the requested resource.

Example endpoint:

```http
GET /v1/tenants/tenant-A/invoices/INV-2048
Authorization: Bearer ACCESS_TOKEN
```

The RS must verify the token first, then verify that the principal is authorized to access `tenant-A` and invoice `INV-2048`. Never trust a tenant ID merely because it sits in the URL or matches an unverified claim.

### 5.2. Preventing Resource Exposure via IDOR/BOLA

Insecure Direct Object Reference (IDOR) and Broken Object Level Authorization (BOLA) occur when an API accepts a client-supplied object ID without checking whether the principal has permissions on that object.

Incorrect example:

```text
GET /api/invoices/{invoiceId}
load invoice by invoiceId
return invoice
```

Logically sound example:

```text
principal = verifyAccessToken(request)
invoice = loadInvoice(invoiceId)

if not policy.canRead(principal, invoice):
    deny()

return permittedInvoiceFields(invoice)
```

If concealing object existence is required, the service can return `404` instead of `403` per threat model. Whichever status code is chosen, the permission check must run before returning data.

## 6. Business Authorization Models

No single model fits every API. Systems can combine RBAC, ABAC, and ReBAC.

### 6.1. RBAC — Role-Based Access Control

RBAC assigns permissions by role, such as `invoice-reader`, `invoice-editor`, or `finance-approver`.

Strengths:

- Easy to explain and administer when organizational roles are relatively stable.
- Straightforward to map job duties to permissions.
- Pairs well with scopes for API-level gating and roles for business-level gating.

Limitations:

- Roles can proliferate or create role explosion.
- Roles do not naturally express relationships to specific resource instances.
- Role changes may not immediately reflect in already-issued tokens.

### 6.2. ABAC — Attribute-Based Access Control

ABAC evaluates attributes of the subject, resource, action, and environment. For example, finance staff may approve invoices only under their approval limit, during business hours, and within their assigned region.

Strengths:

- Expresses granular and flexible conditions.
- Useful for multi-tenancy, limits, data residency, and business states.

Limitations:

- Requires accurate attribute sources with appropriate freshness.
- Policies can become hard to reason about without testing/audit tooling.
- Must explicitly handle missing, mistyped, or stale attributes.

### 6.3. ReBAC — Relationship-Based Access Control

ReBAC decides based on relationships between subjects and resources. For example, a user is an owner, editor, or member of a project, or a caseworker belongs to a group assigned to a record.

Strengths:

- Well suited for collaborative apps, document sharing, projects, and hierarchical organizations.
- Expresses access via relationships without creating per-object roles.

Limitations:

- Requires a consistent relationship model and update pipeline.
- May involve multi-hop traversals or relationship caching; requires managing freshness and revocation.

### 6.4. Combining Models

An invoice-approval request might simultaneously require:

- Scope `invoices.approve` in the access token.
- Role `finance-approver` in the internal authorization system.
- Membership relationship with the tenant owning the invoice.
- Attribute `approval_limit` greater than or equal to the invoice amount.
- Invoice status equal to `PENDING_APPROVAL`.
- Separation-of-duties condition: the creator cannot self-approve.

There is no need to cram every business policy into the access token. The token should carry an appropriately scoped permission context; the RS or policy service evaluates current business data.

## 7. Policy Enforcement and Policy Decision Architecture

In multi-service systems, enforcement and decision logic can be separated:

- **Policy Enforcement Point (PEP):** intercepts requests and requires a policy decision before executing an action.
- **Policy Decision Point (PDP):** evaluates policies and returns `allow`/`deny` along with reason/decision codes.
- **Policy Information Point (PIP):** supplies attributes/relationships needed for evaluation, such as membership, owner, and resource state.
- **Policy Administration Point (PAP):** manages, reviews, and publishes policies.

This model can be implemented with an in-service library, a standalone policy engine, or a centralized authorization service. No specific product is mandated.

```mermaid
flowchart LR
    C[Client + Access Token] --> PEP[PEP at API/Service]
    PEP --> V[Token Validator]
    V -->|Valid principal| PDP[PDP / Policy Evaluator]
    PIP[PIP: user, tenant, owner, resource state] --> PDP
    PAP[PAP: policies and rules] --> PDP
    PDP -->|Allow| PEP
    PDP -->|Deny| PEP
    PEP -->|Allow| R[Execute business logic]
    PEP -->|Deny| E[Deny request]
```

The PEP must fail closed: if it cannot verify the token or cannot obtain a mandatory policy decision, never allow the request by default. Low-risk operations might define explicit availability exceptions, but any exception must be designed, approved, and tested—never default to `allow` when a PDP times out.

### 7.1. Policies Must Be Versioned and Audited

When policies change, you need to know which version governed a request. Audits can record:

- Normalized principal reference (never raw tokens).
- Action, resource type/ID, and tenant as needed.
- Policy version or rule ID.
- Allow/deny decision and non-sensitive reason code.
- Timestamp, correlation ID, and decision data source.

Never dump full personal data or tokens into audit logs solely for investigative convenience. Restrict who can read audit logs and set retention per purpose.

## 8. Claim Freshness and Business State

Claims in an access token are a snapshot at the moment the AS issued the token. If a user is removed from a tenant or loses a role after issuance, old claims can persist until token expiration or blocking via a status mechanism.

Decide which attributes tolerate lag and which must be read from live sources:

| Data | Can It Live in the Token? | When Must Live Sources Be Checked? |
| --- | --- | --- |
| `(iss, sub)` or workload identity | Usually present/mapped from the token. | On issuer changes, account linking, or identity lifecycle events. |
| Granted scopes | Usually in token or introspection. | When grant revocation must take effect faster than token lifetime. |
| Organizational roles | Possible if issuer manages roles and lag is acceptable. | When permissions are sensitive or require immediate revocation. |
| Tenant membership | Possible in token if tenant context is stable. | When membership changes often or affects sensitive data. |
| Resource ownership | Generally read from current resource data. | On every object access or sensitive action. |
| Invoice/transaction status | Should not rely on stale token snapshots. | At the moment the business action executes. |
| Approval limit | Can come from policy source; include in token only if freshness lag is acceptable. | Prior to approval actions if limit updates must take effect rapidly. |

### 8.1. Caching Must Not Nullify Permission Revocation

Caching policies or memberships improves performance but prolongs stale permissions. Set TTLs according to risk, support event-driven invalidation on changes, and re-verify before sensitive operations. For administrative rights, financial transactions, or sensitive data, use live sources or synchronization mechanisms with clear latency guarantees.

### 8.2. Missing Attributes Must Follow Deny-by-Default

If a policy requires `tenant_id`, `owner_id`, or `approval_limit` and the data source does not return it, the service must not assume a safe default. Missing mandatory attributes, wrong data types, or an unreachable PDP must result in denial or a controlled error state—never automatic allowance.

## 9. Practical Example: Multi-Tenant Invoices API

A financial application exposes endpoints:

- `GET /v1/invoices/{id}`: view an invoice.
- `PATCH /v1/invoices/{id}`: update details before submitting for approval.
- `POST /v1/invoices/{id}/approve`: approve an invoice.

An access token may contain:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-481",
  "aud": ["invoice-api"],
  "scope": "invoices.read invoices.approve",
  "client_id": "finance-portal",
  "exp": 1796400000
}
```

This token provides issuer, subject, audience, client, and scope. It does not by itself prove that user-481 is a member of the tenant owning invoice `INV-2048`, nor that the invoice is in an approvable state.

| Request | Token Validation | Business Check | Illustrative Result |
| --- | --- | --- | --- |
| View an invoice in principal's tenant | Valid, has `invoices.read` | Principal is an authorized member/owner. | Allow. |
| View an invoice in another tenant | Valid, has `invoices.read` | No relationship to tenant/object. | Deny (`403` or `404` per policy). |
| Update invoice when token lacks `invoices.write` | Valid | Insufficient scope. | Deny; typically `403`/`insufficient_scope`. |
| Approve an invoice created by principal themselves | Valid, has `invoices.approve` | Violates separation of duties. | Deny. |
| Approve an already-paid invoice | Valid, has scope | Resource status does not permit transition. | Deny per policy/business rules. |
| Approve invoice in right tenant, with right role, within limit, pending approval | Valid, has scope | All policy conditions pass. | Allow. |

### 9.1. Verification Order to Prevent Data Leakage

A safe sequence:

1. Validate the token and construct the principal.
2. Check endpoint-level scope/action.
3. Load the resource by ID without returning data to the client yet.
4. Check tenant, ownership, relationships, and status.
5. If denied, return an error per resource-concealment policy.
6. If allowed, return only the fields the principal is permitted to view.

Never serialize the full object and filter fields on the client. Field-level authorization must also be enforced server-side.

## 10. Workload-to-Workload Example

With Client Credentials, the principal might be `billing-exporter` rather than a human user. The RS must still separate token verification from policy:

- Token has a valid signature, right `iss`, and `aud` is `billing-api`.
- `client_id`/workload identity is `billing-exporter`.
- Scope includes `invoices.export`.
- Policy permits the workload to export invoices only for tenants assigned to the job.
- The workload cannot access administrative APIs or out-of-scope tenant data.

Do not treat the `invoices.export` scope as blanket access to all data. Policies may constrain by workload, tenant, job schedule, data classification, and network identity. Likewise, never invent a fake user to represent a workload when the system supports explicit service identification.

## 11. Authorization Across Gateways and Microservices

An API gateway can verify tokens early, block bad tokens, and enforce route-level scopes. However, gateways generally lack enough context to evaluate all business relationships, such as a user's rights on a specific invoice or an order's state.

A common pattern:

- The gateway checks issuer/audience/signature/expiration and enforces coarse route policies.
- The gateway passes the verified principal over a protected internal channel or forwards the access token.
- The resource-owning service re-verifies the token or trusts a gateway identity assertion across a tightly engineered trust boundary.
- The service evaluates tenant, owner, relationships, status, and business policies right where the data lives.
- Other services must not bypass policy simply because a request came from an internal service.

### 11.1. Do Not Turn the Gateway into a Blind Trust Point

If a service trusts principal headers from a gateway, guarantee that requests cannot reach the service directly from the Internet or untrusted networks. Client-sent spoofed headers must be stripped; gateway-to-service connections must be authenticated and authorized. If another service can call directly, it must carry its own workload identity/token and explicit policy.

### 11.2. Enforce Checks at the Data-Owning Service

The data-owning service normally knows the resource owner, tenant, state, and relationships. Placing the final decision there avoids relying on a gateway that sees only paths/scopes without business context. If using a centralized PDP, the service must still call the PDP with verified principal/resource/action inputs and fail closed on timeouts.

## 12. Allow/Deny Decisions and HTTP Responses

Separating token validation from business authorization also clarifies HTTP status selection:

| Situation | Common Response | Explanation |
| --- | --- | --- |
| No accepted access token | `401` with `WWW-Authenticate` | Client has not supplied a valid credential. |
| Token has bad signature, wrong issuer, wrong audience, or is expired | `401`/`invalid_token` | Token is not accepted for the API. |
| Token is valid but lacks required scope | `403`/`insufficient_scope` where appropriate | Client needs permissions granted via authorization. |
| Scope suffices but principal lacks object permission | `403` or `404` per policy | Denied by business/ownership policy. |
| Policy service unavailable when decision is mandatory | Deny or controlled service error | Never allow automatically when permissions cannot be determined. |
| Malformed request or invalid input data | `400`/`422` per API contract | Neither a token error nor a permission error. |

Do not use `401` for all business errors. If a token is valid yet the user is not allowed to approve, return `403` or a concealment response by design; do not force re-login because re-logging in will not change the policy.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Verifying only signature and allowing all APIs | Valid tokens are misused beyond permissions or across audiences. | Check issuer, audience, expiration, token profile, and policy. |
| Assuming access tokens always represent users | Workload tokens are treated like user sessions or vice versa. | Distinguish user, client, and workload principals by grant/profile. |
| Accepting ID tokens at a Resource Server | Conflating OIDC login with API access authorization. | Accept only access tokens issued for the RS. |
| Using `sub` alone as a global key | Two issuers can emit colliding subjects. | Use `(iss, sub)` or an appropriate workload identifier. |
| Treating scope as the entire policy | Skipping tenant, owner, relationships, and resource status. | Use scopes as coarse permissions, then evaluate per-object policies. |
| Trusting client-sent roles/tenants | Clients can self-elevate or switch tenants. | Extract attributes from trusted tokens/sources and verify membership. |
| Hiding buttons only in the UI | APIs remain directly callable. | Enforce server-side permissions on every request/object. |
| Loading and returning objects immediately by ID | IDOR/BOLA and cross-tenant data leakage. | Check owner/tenant/relationship before returning data. |
| Using stale claims as live state | Revoked privileges remain active per token snapshot. | Define freshness policies, TTLs, and live state sources for sensitive rights. |
| Defaulting to allow when PDP fails | Policy outage creates an authorization bypass. | Fail closed or use strictly controlled, approved exceptions. |
| Gateway checks scope while service skips policy | Object-level authorization is bypassed at the service. | Data-owning service enforces final policy. |
| Trusting `X-User-Id` headers from any source | Spoofed principals. | Enforce trust boundaries, strip client headers, and verify source. |
| Logging full tokens/payloads | Exposes credentials and personal data. | Log principal references, policy IDs, and correlation IDs; redact tokens. |

## 14. Testing Token Validation and Authorization Separately

Tests must demonstrate that the two layers can fail independently. Use mock tokens and test data in test environments.

| # | Token | Business Context | Expected Outcome |
| --- | --- | --- | --- |
| 1 | Bad signature | Any resource | Reject at token validation; do not invoke policy as a valid principal. |
| 2 | Untrusted issuer | Any resource | Reject token. |
| 3 | Audience not intended for API | Any resource | Reject token even with a valid signature. |
| 4 | Expired token | Any resource | Reject token. |
| 5 | Valid access token, scope `invoices.read` | Invoice in principal's tenant | Allow read if other policies pass. |
| 6 | Valid access token, scope `invoices.read` | Invoice in another tenant | Deny object-level authorization. |
| 7 | Valid access token lacking `invoices.approve` | Invoice pending approval | Deny due to insufficient scope. |
| 8 | Sufficient scope and matching role | Principal created the invoice | Deny per separation of duties. |
| 9 | Sufficient scope and role | Already-paid invoice | Deny per business status. |
| 10 | Valid Client Credentials token | Workload calls an unassigned tenant | Deny per workload policy. |
| 11 | Client-spoofed `X-Tenant-Id` header | Token belongs to another tenant | Spoofed header does not alter verified principal/tenant. |
| 12 | PDP timeout | Sensitive action requiring policy | Fail closed or controlled error; never default to allow. |
| 13 | Revoked role while stale token snapshot remains unexpired | Administrative action | Behave per published freshness/revocation policy; never use stale privileges past bounds. |
| 14 | User guesses another user's object ID | Read/update/delete endpoint | No access to object; no data leaked. |
| 15 | Gateway validates token successfully | Service called directly from untrusted source | Service rejects spoofed principal headers and does not bypass validation/trust boundaries. |

### 14.1. Permission Matrix Testing

For each action/resource, build a matrix across principal, scope, role, tenant, relationship, and state. Include missing attributes, wrong types, stale caches, and policy version changes. Testing deny paths is just as critical as testing allow paths; common bugs hide in an overlooked condition.

## 15. Implementation Checklist

**Token validation**

- [ ] Define accepted access token profiles and trusted issuers.
- [ ] Validate signature/active status, `iss`, `aud`, lifetime, and token type.
- [ ] Never accept ID tokens in place of access tokens.
- [ ] Validate sender constraints if using DPoP/mTLS.
- [ ] Never use token claims before verification completes.

**Principal and authorization context**

- [ ] Distinguish user principals from client/workload principals.
- [ ] Use `(iss, sub)` for OIDC user identity; never use `sub` alone globally.
- [ ] Establish trusted sources for client ID, tenant, role, membership, and authentication level.
- [ ] Strip or verify client-sent identity headers.
- [ ] Map only necessary claims; never log or store raw tokens.

**Business authorization**

- [ ] Treat scopes as coarse API permissions, not the entire policy.
- [ ] Check subject-action-resource on every request.
- [ ] Enforce tenant, ownership, relationship, status, and limits when required by business logic.
- [ ] Prevent IDOR/BOLA and enforce field-level access server-side.
- [ ] Apply deny-by-default when attributes are missing or no policy decision is available.
- [ ] Maintain policy versioning, decision auditing, and change review processes.

**Lifecycle and architecture**

- [ ] Set freshness objectives for roles, tenant membership, and resource state.
- [ ] Configure policy caches with risk-appropriate TTLs/invalidation.
- [ ] Ensure gateways do not replace object-level policies at data-owning services.
- [ ] Enforce distinct workload identities and policies for service-to-service calls.
- [ ] Test allow/deny paths, tenant boundaries, object ID tampering, stale claims, and PDP outages.
- [ ] Standardize HTTP responses: token errors distinct from business authorization errors.

Separating token validation from business authorization keeps two boundaries intact: only valid credentials can establish a principal, and only active policies determine what that principal may do on which resources. Fully validate the access token first, treat scope as an API-level permission bound, and then verify tenant, ownership, relationships, state, and business conditions server-side whenever accessing or modifying a resource.
