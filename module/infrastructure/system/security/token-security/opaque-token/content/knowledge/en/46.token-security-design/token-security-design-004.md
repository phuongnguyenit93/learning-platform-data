# Designing Scopes

**Chapter:** Token Security Design  
**Lesson:** Designing Scopes  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Scope defines **the set of permissions an access token is allowed to represent** when calling a Resource Server (RS). With opaque access tokens, the Authorization Server (AS) holds token state and the RS queries introspection to retrieve the granted scopes and metadata. Designing scopes is therefore an end-to-end authorization design decision spanning OAuth Client registration, consent, and token issuance through introspection, API-level enforcement, auditing, and revocation.

A good scope must describe permissions clearly, stably, and narrowly; be grantable accurately by client, user, tenant, audience, and grant type; and be enforced consistently by the RS. Overly broad scopes expand the blast radius if a token is exposed. Overly granular or numerous scopes make the system hard to provision and operate, and easily lead to ambiguous aggregate permissions.

**Lesson objectives:** learn how to derive scopes from business/API operations, name and group scopes, compute effective permissions during token issuance, distinguish scopes from audiences/roles/claims/object-level policies, implement enforcement at the RS, and test cases of missing permissions, privilege escalation, wrong tenant/resource, or revoked tokens.

> **Core principle:** Scope is **the boundary of delegated permissions for an access token**. It does not replace audience, user/client authentication, tenant isolation, per-resource ownership checks, or business policies. A token may only be used when it has **the right issuer/trust domain, right audience, active status, valid lifetime, required scopes, and satisfies remaining policies**.

## 1. What problem does scope solve?

An API may provide many operations:

- Read orders.
- Create orders.
- Cancel orders.
- View payment details.
- Initiate payment.
- Issue refunds.
- Administer users.

If the RS only verifies that a token exists, it still does not know what the Client is allowed to do. Scopes allow the AS to issue a set of permissions that the RS can check when handling a request.

For example, a token has:

```json
{
  "active": true,
  "scope": "orders.read orders.cancel",
  "aud": ["api://orders"],
  "client_id": "support-portal",
  "sub": "user-482",
  "exp": 1796472000
}
```

This token can be used for reading and canceling orders in resource `api://orders`, provided other conditions also pass. It does not grant permission to create orders, issue refunds, or access the payments API.

### Scope creates a permission boundary at the API/resource level

Scopes usually express permissions at the **action + resource/domain** level, such as `orders.read` or `payments.refund`. This helps differentiate permissions by the functionality the Client needs, rather than granting a blanket permission for the entire API.

Scope alone does not prove:

- The current user owns a specific order.
- The order belongs to the current tenant.
- The user is still a support agent.
- The payment is refundable according to business state.
- The Client is calling the right API/audience.
- The token is still active after AS revocation.

These checks belong to other authorization layers.

## 2. Distinguishing scope, audience, role, claim, and object policy

These concepts are often lumped into a single permissions list, resulting in wrong privilege grants.

| Component | Answers the question | Example |
|---|---|---|
| **Issuer / AS** | Who issued and is responsible for the token? | `https://id.example.com` |
| **Audience / resource** | Which API/resource was the token issued to call? | `api://orders` |
| **Scope** | Which group of operations is the token allowed to perform? | `orders.read` |
| **Role** | Which business role does the user hold in the system? | `support-agent` |
| **Claim** | Which attributes/context does the AS provide? | `sub`, `client_id`, `tenant_id` |
| **Object-level policy** | Does the subject have permission on this specific record? | User can only read orders of their tenant |
| **Sender constraint** | Is the token bound to the caller's key/certificate? | DPoP or mTLS confirmation |

A valid request can be expressed as:

\[
Allow =
Active
\land IssuerTrusted
\land AudienceMatches
\land ScopeGranted
\land TenantMatches
\land ObjectPolicyAllows
\land SenderProofValid
\]

Not every system has all conditions, but it must be determined which conditions apply to each API.

### Example

A user has the role `support-agent`, yet the access token is only granted `orders.read`. The user can read visible orders, but cannot cancel an order merely because their role is named support-agent. If business rules allow cancellation, the AS must grant `orders.cancel` per consent/policy and the RS still verifies order state/ownership.

## 3. Derive scopes from the API contract, not from role names

Start from actual API operations. For each endpoint, determine:

1. The resource/domain the endpoint operates on.
2. The business-meaningful action.
3. The impact if the permission is abused.
4. The caller type: user-facing client, service-to-service, or background worker.
5. Resource/audience and tenant context.
6. Additional conditions such as ownership, approval, and transaction state.

### Example API-to-scope matrix

| API operation | Required scope | Additional checks |
|---|---|---|
| `GET /v1/orders` | `orders.read` | Filter by tenant and user visibility. |
| `GET /v1/orders/{id}` | `orders.read` | Verify order belongs to allowed tenant/subject. |
| `POST /v1/orders` | `orders.create` | Validate customer, quota, and business rules. |
| `POST /v1/orders/{id}/cancel` | `orders.cancel` | Order is still in a cancellable state. |
| `GET /v1/payments/{id}` | `payments.read` | Verify permission to view order's payment. |
| `POST /v1/payments` | `payments.initiate` | Idempotency, amount limits, fraud policy. |
| `POST /v1/payments/{id}/refund` | `payments.refund` | Refund limit, approval, settlement state. |
| `GET /v1/admin/users` | `admin.users.read` | Admin tenant boundary and audit. |
| `PATCH /v1/admin/users/{id}` | `admin.users.update` | Step-up auth/approval if needed. |

An endpoint may require multiple conditions. For example, refund may require `payments.refund` **and** an approval claim/policy, amount limit, merchant ownership, and valid payment status.

### Avoid lumping all operations into read/write

`orders.write` might encompass create, update, cancel, import, and delete. If actions carry different risk levels, lumping them together forces Clients to receive overly broad permissions. Use dedicated scopes for sensitive actions like `orders.cancel`, `payments.refund`, and `users.disable`.

Composite scopes should only exist when there is a stable business concept with a documented owner and semantics. Do not create `admin` or `full_access` merely to reduce the number of scopes.

## 4. Scope naming conventions

An intuitive convention typically follows the form:

```text
<resource>.<action>

orders.read
orders.create
orders.cancel
payments.read
payments.initiate
payments.refund
inventory.adjust
admin.users.read
admin.users.update
```

Scope names should:

- Use lowercase consistently.
- Put the resource/domain first to make scope obvious.
- Use specific actions with clear business meaning.
- Keep names stable across API versions if semantics do not change.
- Avoid vague names like `write`, `manage`, `all`, `root`, `super`.
- Never embed user IDs, order IDs, emails, tenant IDs, or dynamic data in scopes.

OAuth 2.0 represents scopes as a space-delimited string of scope-tokens. Scope-tokens have restricted syntax per RFC 6749 and **scope values are case-sensitive**. A lowercase convention avoids having two similar names treated as different permissions.

### Dots, colons, or hyphens?

OAuth does not force a system to use dots. `orders.read`, `orders:read`, or `orders-read` can all be valid scope names if they follow ABNF. What matters is choosing one convention, staying consistent, and not letting delimiters change semantics. Examples in this lesson use dots to express resource/action.

### Scopes are not URLs

Avoid using raw endpoint URLs as scopes like `GET:/v1/orders`. API routes can change and versioning can shift, while business permissions remain unchanged. Scopes should describe stable capabilities; the RS maps those capabilities to one or more endpoints.

## 5. Choosing granularity: neither too broad nor too fine

There are three common levels:

| Level | Example | Assessment |
|---|---|---|
| Too broad | `api.access`, `orders.manage`, `admin` | Hard to know actual permissions; large blast radius. |
| Just right | `orders.read`, `orders.cancel`, `payments.refund` | Tied to business capability and controllable. |
| Too fine | `orders.read.field.customerEmail`, `orders.cancel.order-123` | Inflates scope count, hard for consent/registration, unsuitable for object policy. |

### Selection rules

- Split scopes when actions differ in risk, owner, or approval.
- Split scopes when Client A needs one capability without needing another.
- Endpoints can share a scope if they belong to the same capability and risk level.
- Do not create per-record scopes; use object-level authorization.
- Do not create scopes for every column/field unless it is genuinely an independent data boundary.
- Review scope count and governance complexity before creating a new taxonomy.

### Granularity check question

If a Client only needs to read orders yet the taxonomy forces granting `orders.manage`, the scope is too broad. If reading an order requires issuing a distinct scope per `order_id`, the scope is too fine. The right scope usually sits in the middle: meaningful capabilities, while ownership/record filtering is checked at the RS.

## 6. Scope is the maximum delegated permission, not standalone entitlement

A useful mental model:

\[
EffectivePermissions =
GrantedScopes
\cap ClientAllowedScopes
\cap SubjectEntitlements
\cap TenantPolicy
\cap ResourcePolicy
\]

This is a conceptual model; implementations may evaluate each policy at the AS, RS, or both.

### For authorization code / user-delegated tokens

Effective permissions are bounded by:

- Which scopes the Client registration is allowed to request.
- Which scopes the user consented to or policy permits.
- Whether the user still holds the corresponding entitlement/role.
- Tenant/resource policy.
- Which scopes the AS actually decides to grant.

### For client credentials / machine tokens

There is no user resource owner behind the grant. Scopes must be restricted by service identity, client registration, workload purpose, tenant, and resource. Do not fabricate `sub` as a user just to make authorization easier.

For example: `invoice-exporter` only needs `invoices.read` and `reports.export`, not `users.read` or `payments.refund`.

### Permissions must not be expanded at the RS

If a token only has `orders.read`, the RS must not infer `orders.cancel` from a role or Client name. Roles may serve as inputs to AS policy during token issuance; post-issuance, the RS must enforce token scopes alongside defined additional policies.

## 7. Requested scope and granted scope

An OAuth Client can send desired scopes in an authorization/token request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=orders.read%20orders.cancel
```

The AS must validate the scope request against client registration, grant type, subject/consent, audience/resource, and policy.

### Requested does not equal granted

| Case | AS behavior |
|---|---|
| All requested scopes are valid and permitted. | May grant the exact requested set. |
| Scope is unsupported/not permitted. | May return `invalid_scope` per contract. |
| Policy only allows a smaller subset. | Only grant the permitted subset and express granted scopes per OAuth response rules. |
| No scope sent. | Apply published default scope/policy; do not grant all by default. |
| User consent rejects partially/completely. | Do not grant unconsented or policy-disallowed permissions. |

Per RFC 6749, if the granted scope matches the requested scope, the token response may omit the `scope` field; if different, the AS must return the actual granted scope. Clients must not assume requested scope is granted scope.

### Example

Client requests:

```text
orders.read orders.cancel payments.refund
```

AS policy only permits:

```text
orders.read orders.cancel
```

The RS must enforce the **actual granted scope** in introspection/token metadata. `payments.refund` is not granted simply because the Client requested it.

## 8. Default scope when Client omits scope

Scope omission must be explicitly defined in AS policy. Options include:

- Using a small default set per Client/grant.
- Requiring the Client to send explicit scopes.
- Applying default scopes per resource/audience.
- Rejecting requests if the flow/policy requires explicit scopes.

**Never use “no scope sent = all scopes”.** This is an over-privileging path easily missed in reviews.

Default scopes should be:

1. Minimal enough for common use cases.
2. Free of sensitive operations like refund/delete/admin without clear justification.
3. Audited as a policy decision.
4. Tested per Client/grant.
5. Reviewed when Client registration or product capabilities change.

## 9. Scope by each OAuth grant

Do not use an identical scope list for every grant type.

| Grant | Scope decisions to note |
|---|---|
| Authorization Code + PKCE | User consent, client allowed scopes, subject entitlements, audience/resource. |
| Client Credentials | Client/workload identity, service purpose, tenant/resource; no user consent. |
| Refresh Token | Must not exceed originally granted permissions; narrower scope if AS supports downscoping. |
| Token Exchange | Bounded by subject token, actor, target audience/resource, and delegation policy. |
| Device Authorization | User consent and Client/device flow limits. |
| CIBA / backchannel flows | Consent/authorization context and deployment client policy. |

Only enable grant types supported by use cases and AS implementation. Do not use password grant for new designs.

### Refresh tokens are not a mechanism to escalate scope

Refresh requests must not be used to request scopes exceeding the original authorization. Per RFC 6749, refresh token scopes cannot exceed the original scope; Clients can request smaller scopes when supported by the AS. If more permissions are needed, perform the appropriate authorization/consent flow.

## 10. Scope and audience must go together

Scope answers “what can be done”; audience/resource answers “where can it be done”. A token with `orders.read` whose audience is only `api://billing` is not automatically valid at `api://orders`.

### Illustrative matrix

| Audience | Scope | Outcome |
|---|---|---|
| `api://orders` | `orders.read` | Can read orders if other policies pass. |
| `api://orders` | `payments.refund` | No permission for order read; deny. |
| `api://payments` | `payments.refund` | Can refund if policies/approvals pass. |
| `api://billing` | `orders.read` | Wrong audience for Orders API; deny. |
| Missing/unverifiable audience when required by API | `orders.read` | Deny per contract; do not guess resource. |

Some ASs return `aud` in the introspection response, while other deployments have different contracts. The RS must know trusted issuers/endpoints and AS audience semantics. Do not infer audience from scope names alone.

### One token, multiple audiences

If a token is issued for multiple resources, each RS must verify its own audience. Consider issuing separate tokens per resource when reducing blast radius and separating trust boundaries matter more than convenience.

## 11. Scope does not replace tenant isolation

Do not create thousands of scopes like:

```text
tenant-001.orders.read
tenant-002.orders.read
tenant-003.orders.read
```

Tenant is a data and policy context/partition. Scope typically describes capability, such as `orders.read`; tenant context is determined from trusted issuer/claim/session/workload context and checked at the RS.

### Multi-tenant rules

- Tenant context must come from a trusted identity/policy layer.
- Do not trust Client-sent `X-Tenant-ID` without verifying access rights.
- Cache/introspection contexts must be namespaced by issuer/tenant/RS if needed.
- Database queries must filter by tenant from server-side context.
- Tenant A's token must not be usable in tenant B even if the scope string is identical.
- Scope `admin.users.read` does not mean system-wide admin; define tenant boundaries and admin realms.

### Example

Token:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["api://orders"],
  "tenant_id": "tenant-001",
  "sub": "user-482"
}
```

The RS checks `orders.read`, audience, and trusted tenant context. When querying orders, it must apply `tenant_id=tenant-001` and check ownership/visibility. Do not use scope strings as tenant boundaries.

## 12. Scope and resource ownership

Scope is a coarse-grained permission. A token with `orders.read` does not mean the subject can read every order in the database.

For example:

- `orders.read` allows invoking the read-order function.
- Tenant policy restricts the set of orders belonging to the tenant.
- Object policy determines whether the user can read a specific order.
- Data policy may mask sensitive fields.

Do not embed individual order IDs in scopes. Instead, the RS checks object ownership/relationships using trusted data.

### Preventing BOLA/IDOR

Every endpoint accepting an object identifier must check permissions on that object after verifying scope. Changing `/orders/123` to `/orders/124` must not open access simply because the token has `orders.read`.

## 13. Scope and role: where does mapping happen?

Roles usually describe a user's position/responsibility group in an organization; scopes describe capabilities granted to a token/client when calling a resource. Roles can be used as inputs to AS policy:

```text
user role + client registration + consent + tenant policy
                         |
                         v
                 AS granted scopes
                         |
                         v
                  access token
                         |
                         v
                RS checks scopes
                         |
                         v
          object / business authorization
```

### Do not map roles one-to-one blindly

`support-agent` is not necessarily always granted `orders.cancel`; permissions can depend on tenant, region, case assignment, approval, or user training. Do not let the RS guess scopes from role names.

### Role changes after token issuance

If roles/entitlements change, AS and RS need a policy on how quickly changes take effect:

- Revoke related tokens/grants/sessions.
- Use appropriate introspection freshness.
- Emit invalidation events if available.
- Check caches at AS/RS/Gateway.
- Define a revoke-to-deny SLA.

Opaque tokens do not make every role change take effect instantaneously if caches or policies are not updated.

## 14. Designing scopes for user-delegated access

With authorization code, the AS can combine:

- Client allowed scopes.
- User consent or pre-approved consent.
- Subject entitlements.
- Organization/tenant policy.
- Requested resource/audience.
- Risk/step-up requirements.

Example of a user logging into the support portal:

```text
Client requested:
    orders.read orders.cancel payments.refund

User consent / organization policy:
    orders.read orders.cancel

AS granted:
    orders.read orders.cancel
```

The RS only sees granted scopes. Do not infer `payments.refund` from a role or requested parameter. If refund requires step-up, the AS/policy must verify that condition before granting the scope; the RS can additionally check assurance/authentication context.

## 15. Designing scopes for machine-to-machine

Client Credentials is suitable when a workload calls an API using its own identity. Scopes must describe the workload's duties:

| Workload | Reasonable scopes | Unnecessary scopes |
|---|---|---|
| `invoice-exporter` | `invoices.read reports.export` | `payments.refund users.disable` |
| `shipment-worker` | `shipments.read shipments.update` | `admin.users.read` |
| `billing-reconciler` | `payments.read invoices.read` | `payments.initiate` if not initiating transactions |
| `support-bff` (user delegated) | Per user/client consent | Do not use client credentials to impersonate a user. |

### Workload identity

Client ID is the workload's identity; client secret/private key/mTLS certificate authenticates the workload to the AS. Access token scope limits the workload's API permissions. Do not grant a shared `service.admin` token to every microservice.

### Separate read and write

Reporting workloads usually only need read/export. If only reading data, do not grant write just because it is the same service. If a worker's duty is updating status, grant that exact action and restrict audience/resource.

## 16. Scope downscoping and delegation

An intermediary service should not forward all permissions of an incoming token if downstream only needs a subset.

Example:

```text
Incoming token:
    aud = api://platform
    scope = orders.read orders.cancel payments.read payments.refund

Downstream service needs:
    aud = api://orders
    scope = orders.read

Delegated/downscoped token:
    aud = api://orders
    scope = orders.read
```

### Downscoping principles

- Target audience/resource must be clearly specified.
- Output scope is an allowed subset from the subject token/actor/client policy.
- Do not increase scopes just because the intermediary holds a stronger credential.
- Attach actor/delegation context if the flow needs to distinguish user and service.
- Output token has an appropriate lifetime, usually short per risk.
- Audit who created the token, from which subject token/client, and for which resource.

OAuth Token Exchange (RFC 8693) can support delegation/impersonation depending on AS implementation. Do not assume every AS supports it; check specific policies and semantics.

## 17. Defining a scope catalog with owners

A scope catalog needs to be governed like an API contract:

| Field | Content |
|---|---|
| Scope name | Canonical name, e.g. `orders.cancel`. |
| Description | Exact capability and what is excluded. |
| Resource owner | Responsible team/domain. |
| Audience/resource | API that can enforce the scope. |
| Allowed grant types | Authorization Code, Client Credentials, Token Exchange… |
| Eligible clients | Which clients/workloads may request it. |
| Consent behavior | User consent, admin consent, or pre-approved. |
| Risk classification | Low/medium/high/critical per policy. |
| Additional policy | Approval, step-up, tenant, ownership, rate limits. |
| Deprecation/version | Migration window and replacement scope. |
| Audit events | Request, grant, denial, use/revocation per policy. |

### Descriptions must avoid ambiguity

Good:

```text
orders.cancel:
    Allows cancellation of an order only when the order is
    in a cancellable state and belongs to the caller's tenant.
    Does not grant refund or cross-tenant access.
```

Not good:

```text
orders.manage:
    Full order access.
```

Descriptions do not replace enforcement, but help client owners, security reviewers, and API teams understand the semantics accurately.

## 18. Policy at the Authorization Server

The AS must decide whether requested scopes can be granted. A policy review should verify:

1. Does client registration allow that scope?
2. Is the current grant type permitted to use that scope?
3. Are resource/audience compatible?
4. Has the user consented or does policy allow pre-approval?
5. Does the user/workload hold the corresponding entitlement?
6. Has the tenant enabled that capability?
7. Does the scope require step-up/approval?
8. Are there deny/restriction policies by risk, device, network, or client state?
9. Are there limits on scope count/maximum token lifetime?
10. Are requested/granted/denied reasons fully audited?

### Pseudocode for scope granting decisions

```text
requested = parseScopeParameter(request.scope)

if requested contains duplicate or malformed values:
    reject invalid_request

if requested contains unsupported scope:
    reject invalid_scope

allowed = client.allowedScopes
          intersect grantType.allowedScopes
          intersect subjectOrWorkload.entitlements
          intersect tenant.enabledScopes
          intersect resource.allowedScopes

granted = requested intersect allowed

if policy requires exact requested set and granted != requested:
    reject according to AS contract

if granted is empty and protected access requires explicit scope:
    reject according to AS contract

issue token with granted scopes only
audit requested, granted, denied, client, subject, tenant and resource
```

This is a policy model; OAuth error mapping and partial-grant behavior must be consistently defined in the AS contract.

## 19. Introspection response and how RS reads scopes

Per RFC 7662, an introspection response may return `scope` as a space-delimited scope string. The RS must parse it into an exact set of values, never using substring matching.

Example:

```json
{
  "active": true,
  "scope": "orders.read orders.cancel",
  "client_id": "support-portal",
  "sub": "user-482",
  "aud": ["api://orders"],
  "exp": 1796472000,
  "iss": "https://id.example.com"
}
```

### Exact parsing

- Split by whitespace per protocol, normalize into a set.
- Compare scopes by exact, case-sensitive value.
- Do not use `contains("orders.read")` on the string because it can falsely match other names.
- Missing/empty scope does not mean default permissions are granted.
- If `active` is not Boolean `true`, do not authenticate the request.
- If the response lacks required fields per AS contract (e.g. mandatory audience), fail closed.

### Substring bug example

If code checks `scopeString.contains("orders.read")`, a name like `legacy.orders.read.all` could be misinterpreted. Parse into a set and check `grantedScopes.contains("orders.read")`.

## 20. Resource Server scope enforcement

Scopes only matter when the RS maps scopes into authorization decisions at endpoints/methods. With Spring Security opaque-token support, scopes are mapped to authorities of the form `SCOPE_<scope>` by default.

### Method security example

```java
@RestController
@RequestMapping("/v1/orders")
class OrderController {

    @GetMapping
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    List<OrderView> listOrders() {
        return orderService.listVisibleOrders(currentTenant());
    }

    @PostMapping("/{id}/cancel")
    @PreAuthorize("hasAuthority('SCOPE_orders.cancel')")
    void cancel(@PathVariable String id) {
        orderService.cancelIfAllowed(id, currentTenant(), currentSubject());
    }
}
```

Method authorization checks scope; `listVisibleOrders` and `cancelIfAllowed` must still enforce tenant/ownership/business policies.

### Resource Server configuration example

```java
@Configuration
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

The public health endpoint in the example must only return appropriate status without exposing metadata or sensitive operational details. Introspection URI and RS client credentials are configured separately via a secret manager/secure config.

### Distinguishing 401 and 403

- Missing, inactive, expired token, or unverifiable introspection: authentication failure; usually mapped to 401 or a dependency error per contract.
- Active token lacking scope: authenticated principal lacks sufficient authority; usually returns 403.
- Token has scope but object/tenant policy denies: 403 or privacy-preserving response per API contract.

Do not turn an AS outage into “missing scope”; preserve distinct error semantics.

## 21. Endpoint policy matrix

An authorization table helps review scope coverage:

| Route | Required scope | Audience | Tenant/object check | High-risk control |
|---|---|---|---|---|
| `GET /orders` | `orders.read` | `api://orders` | Tenant + visibility filter | Rate limit |
| `GET /orders/{id}` | `orders.read` | `api://orders` | Order ownership | Audit read if sensitive |
| `POST /orders` | `orders.create` | `api://orders` | Customer/tenant | Idempotency |
| `POST /orders/{id}/cancel` | `orders.cancel` | `api://orders` | Cancellable state | Audit action |
| `GET /payments/{id}` | `payments.read` | `api://payments` | Merchant/order ownership | Data minimization |
| `POST /payments` | `payments.initiate` | `api://payments` | Merchant/account | Fraud/amount controls |
| `POST /payments/{id}/refund` | `payments.refund` | `api://payments` | Payment ownership/state | Step-up/approval |
| `PATCH /admin/users/{id}` | `admin.users.update` | `api://admin` | Admin tenant/realm | Strong auth + audit |

### Coverage review

Every protected route must have:

- A clear required scope.
- Expected audience/resource.
- Tenant/object-level check.
- Error response when scope is missing.
- Positive and negative tests.
- Policy owner.

Routes without a required scope must be explicitly evaluated: public, authenticated-only, or misconfiguration bug. Do not let “authenticated” implicitly mean “authorized”.

## 22. Scope evolution and backward compatibility

Scopes are contracts between the AS, Clients, and RSs. Changing the semantics of an existing scope can widen permissions for every token/Client currently using it.

### Adding a scope

1. Identify the new capability and owner.
2. Add to scope catalog/AS policy.
3. Grant request rights to appropriate Clients/grants.
4. Add RS enforcement and negative tests.
5. Issue the scope only when consent/entitlements match.
6. Monitor usage/audits before broadening rollout.

### Changing semantics

Do not silently change `orders.read` from “read orders within tenant” to “read all orders system-wide”. If semantics change significantly, create a new scope or versioned policy, migrate Clients, and retire the old scope on a schedule.

### Deprecating a scope

- Stop new grants first, if needed.
- Identify Clients/tokens still using the scope.
- Notify owners and migration window.
- Revoke/expire old tokens per risk.
- Remove old enforcement once usage hits 0 and tests are updated.

### Scope aliases/bundles

If the AS has bundles like `orders.manage` mapping to multiple scopes, define expansion in one place and audit canonical granted permissions. Avoid letting each RS expand aliases differently. Bundles must not silently escalate permissions compared to the catalog.

## 23. Token lifetime and scope risk

Sensitive scopes may require shorter token lifetimes or extra checks. For example, `payments.refund` and `admin.users.update` may require:

- Short access token lifetime.
- Step-up authentication/assurance context.
- Approval workflow or dual control.
- Sender-constrained tokens (mTLS/DPoP) where appropriate.
- Mandatory audit and anomaly detection.
- Rate/amount limits.
- Stricter revoke-to-deny freshness.

Scopes do not carry all risk controls on their own. The AS and RS must coordinate policies; do not grant refund authority merely because the token has a short lifetime.

## 24. Scope and token introspection cache

If the RS caches introspection results, a cache entry may retain old scopes after:

- Token is revoked.
- Client scope permissions are modified.
- User role/entitlement is revoked.
- Tenant capability is disabled.
- Scope semantics/policy version changes.

### Requirements

- Cache TTL does not exceed token expiry and revoke freshness policy.
- Invalidation when token/grant/client/tenant policy changes if supported by the system.
- Cache keys separate issuer, RS caller, tenant, audience/resource, and token fingerprint when needed.
- Cached metadata does not replace per-request authorization/object checks.
- Do not stale-serve sensitive scopes when AS is unavailable if policy has not approved it.

Scopes cached alongside introspection metadata must be treated as a **time-bounded authorization decision**, not an immutable configuration.

## 25. Threat model when designing scopes

| Threat | How it occurs | Controls |
|---|---|---|
| **Over-scoping** | Client requests/receives `admin` or `*.write`. | Least privilege, client allowlist, exact grants. |
| **Scope escalation** | Client alters request/refresh to add scopes. | AS validates allowed scopes, consent, and grant bounds. |
| **Confused deputy** | Intermediary service uses strong credential to call on user's behalf. | Downscoping, audience restriction, actor/delegation context. |
| **Audience confusion** | Valid scope but token sent to wrong API. | Exact audience/resource validation. |
| **Tenant crossover** | Shared scope used with forged tenant header. | Trusted tenant context, server-side data filters. |
| **Role drift** | Role changes yet old token/cache keeps permissions. | Revoke/invalidation/freshness policy. |
| **Scope parsing bug** | Wrong substring/case normalization. | Parse exact case-sensitive set; negative tests. |
| **Default-scope escalation** | Scope parameter omitted yet AS grants all. | Minimal documented defaults or explicit scope requirement. |
| **Refresh escalation** | Refresh request adds new scope. | Bind refresh grant to original grant; reauthorize for elevation. |
| **Token theft/replay** | Token exposed and used within lifetime. | Short lifetime, revoke, sender constraint, monitoring. |
| **Stale authorization** | Introspection cache holds scope after revocation. | TTL cap, invalidation, revoke-to-deny tests. |
| **Privilege alias drift** | Bundle expanded without Client review. | Versioned catalog, owner, and audit. |

## 26. Anti-patterns in designing scopes

| Anti-pattern | Why dangerous | Fix |
|---|---|---|
| Single `api.access` scope for the whole API. | Does not distinguish read/write/admin. | Capability scopes by domain/action. |
| Single `admin` scope for all admin endpoints. | Large blast radius. | Split `admin.users.read`, `admin.users.update`, etc. |
| Using role names directly as scopes. | Roles change organizationally, do not reflect capability/resource. | Roles are AS policy inputs; token holds granted capabilities. |
| Scope contains tenant ID or object ID. | Taxonomy explodes and scope is not an object ACL. | Separate tenant/object context + policy. |
| Omitting scope means grant all. | Implicit scope escalation. | Minimal default or explicit scope. |
| RS trusts requested scope. | Client could request ungranted permissions. | Enforce granted scope from trusted introspection. |
| Substring matching on scopes. | Can falsely match another scope. | Parse exact set, case-sensitive. |
| Every grant uses the same scope allowlist. | Machine and user grants have different risks. | Policy by grant/client/subject/resource. |
| Lumping refund/cancel/delete into write. | Sensitive actions are not separated. | Separate capabilities with different risks. |
| Scope replaces audience. | Token used at wrong resource. | Check audience independently. |
| Scope replaces ownership. | User reads another's object. | Object-level authorization. |
| Bundle scope without owner/semantics. | Expansion differs between AS/RS. | Canonical catalog, central expansion, audit. |
| Silently expanding old scope meaning. | Old tokens may gain new permissions. | New scope/versioned policy + migration. |
| Granting broad scope to fix 403. | Over-privileging beyond need. | Fix exact client/consent/registration/policy. |

## 27. Testing scopes end-to-end

A test plan must cover AS issuance, introspection, and RS enforcement.

| ID | Scenario | Expectation |
|---|---|---|
| **S01** | Token has `orders.read`, calls GET orders. | Allowed if audience/tenant/object policy passes. |
| **S02** | Token only has `orders.read`, calls cancel. | 403. |
| **S03** | Token has `orders.cancel`, calls refund. | 403. |
| **S04** | Token has right scope but wrong audience. | Deny. |
| **S05** | Token active but scope field missing for protected API. | Deny. |
| **S06** | Token inactive, even if scope is sufficient. | Authentication failure. |
| **S07** | Client requests disallowed scope. | AS returns invalid_scope or contract-defined deny. |
| **S08** | Requested scope broader than granted scope. | RS enforces only granted scope. |
| **S09** | Scope capitalized differently from canonical. | Exact case-sensitive behavior; no auto-normalization to grant. |
| **S10** | `orders.read.extra` when API requires `orders.read`. | Does not match via substring. |
| **S11** | No scope sent. | Minimal default or explicit rejection per policy. |
| **S12** | Client Credentials requests user-only scope. | AS rejects. |
| **S13** | Refresh request asks for larger scope than original grant. | AS does not elevate scope. |
| **S14** | Tenant A token used in tenant B context. | Deny. |
| **S15** | Token has scope but does not own order. | Object policy denies. |
| **S16** | User role revoked after issuance. | Revoke/invalidation/freshness policy applied. |
| **S17** | `payments.refund` needs step-up but assurance missing. | Deny. |
| **S18** | Delegated token downscoped to Orders API. | Only `orders.read`, right audience. |
| **S19** | Scope bundle expansion changes. | Clear version/policy migration and audit. |
| **S20** | Introspection cache retains scope after revocation. | Token denied within revoke freshness SLA. |
| **S21** | AS 503/timeout. | No new authority/principal created; fail closed. |
| **S22** | RS caller lacks introspection permission. | AS 401/403 classified separately; not reported as missing scope. |
| **S23** | New API route lacks scope mapping. | Detected by test/config review before release. |
| **S24** | Token scope has whitespace/duplicate values. | Parser normalizes safely, exact set semantics. |

### Test matrix by layer

- **AS unit tests:** scope parser, allowlist, default scope, grant-type policy, consent, downscoping.
- **AS integration tests:** token issuance/refresh/token exchange, granted scope response, introspection metadata.
- **RS unit tests:** exact scope mapping, audience and tenant checks, method authorization.
- **RS integration tests:** real filter chain with synthetic introspection responses.
- **Security tests:** over-scope, cross-tenant, confused deputy, stale cache, revoked token.
- **Contract tests:** canonical scope names, error semantics, metadata, and deprecation compatibility.

## 28. Example scope request and token review

### Request

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=invoices.read%20reports.export
```

### Illustrative token response

```json
{
  "access_token": "<opaque-token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "invoices.read reports.export"
}
```

### Illustrative introspection

```json
{
  "active": true,
  "scope": "invoices.read reports.export",
  "client_id": "invoice-exporter",
  "aud": ["api://reporting"],
  "exp": 1796472000
}
```

RS `api://reporting` only permits export if the route requires `reports.export`, the token is active with valid exp, tenant/resource policy passes, and workload identity is correct. Scope `invoices.read` does not grant permission to call the Payments API.

Token, client, subject, expiry, and host values in the example are simulated.

## 29. Checklist for designing scopes for a new API

### Capability

- [ ] Do scopes describe specific resources/actions?
- [ ] Are operations with different risks/approvals separated?
- [ ] No vague `all`, `admin`, `manage`, or `write`?
- [ ] No unnecessary per-user, per-tenant-ID, per-record-ID, or per-field scopes?

### AS grant policy

- [ ] Does client registration allowlist scopes?
- [ ] Is the grant type allowed to use the scopes?
- [ ] Are user consent/subject entitlements or workload policies checked?
- [ ] Are requested and granted scopes distinguished?
- [ ] Are default scopes minimal and audited?
- [ ] Do refresh/token exchange avoid escalating permissions past the grant/subject token?

### Resource boundaries

- [ ] Is audience/resource verified independently?
- [ ] Does tenant context come from a trusted source?
- [ ] Are object ownership/business policies still checked?
- [ ] Do delegation/downscoping have clear target audience and actor?

### RS enforcement

- [ ] Do endpoints/methods have clear required scopes?
- [ ] Are scopes parsed exact/case-sensitive?
- [ ] Does missing scope return deny?
- [ ] Are inactive/expired tokens and AS dependency errors classified separately?
- [ ] Do caches not retain scopes past freshness/revocation policies?
- [ ] Are DPoP/mTLS proofs verified separately if applicable?

### Lifecycle

- [ ] Does the scope catalog have owners, descriptions, risks, and allowed clients?
- [ ] Is there a process for adding/deprecating/changing semantics?
- [ ] Are requested/granted/denied and scope usage audited?
- [ ] Are there positive/negative/tenant/refresh/revocation tests?

## 30. Review questions

**1. What question does scope answer?**  
Scope describes the set of capabilities an access token is granted to call a resource, e.g., `orders.read`.

**2. How does scope differ from audience?**  
Scope states what can be done; audience states which API/resource the token is for. Both must be checked independently.

**3. Does scope replace role?**  
No. Roles can serve as inputs to AS policy; granted scopes are capabilities delegated to the token. The RS still applies additional policies.

**4. Why is `orders.read` insufficient to read every order?**  
Because scope is only a coarse-grained permission; tenant, ownership, visibility, and object policies still constrain individual records.

**5. Does requested scope equal granted scope?**  
No. The AS checks client, grant, subject/consent, tenant/resource policy, and determines the actual granted set.

**6. When a Client omits scope, what should the AS do?**  
Apply a published minimal default scope or require explicit scopes per policy; never grant all by default.

**7. How do Client Credentials scopes differ from user-delegated scopes?**  
Client Credentials represent a workload/client with no user resource owner; permissions must rely on client/workload registration and policy.

**8. Can a refresh token escalate scopes?**  
Not beyond the initial grant permissions. Elevating permissions requires performing the appropriate authorization/consent flow.

**9. Why not put tenant IDs inside scopes?**  
Scopes represent stable capabilities; tenant is a security/data context that must be verified separately and applied to queries/object policies.

**10. Why is substring matching on scopes dangerous?**  
Similar names can match erroneously; scopes must be parsed as an exact, case-sensitive set.

**11. Why should an intermediary service downscope a token?**  
So downstream only receives necessary capabilities and audience, reducing blast radius and preventing confused deputy.

**12. When scope semantics change, why are versioning/migration needed?**  
Old tokens and old Clients may keep using the same scope name; silently changing meaning can unintentionally widen permissions.

**Core takeaway:** Design scopes by starting from API capabilities and business risk, then grant the **smallest set of permissions** matching the Client, grant, subject/workload, tenant, and resource. The AS decides granted scopes; introspection conveys that decision to the RS; the RS checks exact scopes alongside audience, expiry, tenant, and object policies. Scope is not a role, not an audience, and not a per-record ACL. A clear taxonomy with owners, least privilege, and thorough negative tests keeps opaque tokens both operable and bounded in blast radius when credentials are exposed.

## 31. Official references

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 3.3 (Access Token Scope)](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP API Security Top 10 — Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/)
