# Per-Tenant Clients

> **Chapter:** Multi-Tenancy  
> **Lesson:** Per-Tenant Clients  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Distinguish **OAuth Client**, **tenant**, **user**, **Authorization Server**, and **Resource Server**; understand when to register **one Client per tenant** versus a **shared Client across multiple tenants**. Design how the AS issues opaque access tokens with the right tenant/audience/scope boundaries, how the RS verifies via **introspection**, prevent confused deputy and cross-tenant access, manage client credentials/rotation, and isolate caches/quotas/observability by trust context. Practice Spring Security with an **OpaqueTokenIntrospector decorator** and domain-layer tenant checks, testing Client Credentials, Authorization Code + PKCE, revoked tokens, and AS unavailability paths.

## 1. The “per-tenant Client” problem in OAuth 2.0

A SaaS platform can serve multiple organizations sharing the same software:

~~~text
Tenant A: Công ty Alpha
Tenant B: Công ty Beta
Tenant C: Công ty Gamma

Shared SaaS:
  Authorization Server (AS)
  Resource Server orders-api
  Resource Server reports-api
~~~

Each tenant owns separate data, users, permissions, and configurations. OAuth 2.0 also has the concept of **Client**: an application or workload requesting access tokens to call protected resources.

The design question is:

> Should each tenant have a **separate OAuth Client registration**, or should multiple tenants share one Client? And how does the Resource Server ensure a token from Client/tenant A cannot be used to access tenant B's data?

Dangerous example:

~~~text
Token T:
  active = true
  client_id = partner-sync
  scope = orders:read

Request:
  GET /tenants/beta/orders/987

Sai:
  active=true AND scope=orders:read -> cho phép

Đúng:
  AS trusted + token hợp lệ + audience đúng
  AND verified tenant context cho phép beta
  AND scope phù hợp
  AND order 987 thật sự thuộc beta
  AND caller có quyền đối với order đó
~~~

**Core focus of this lesson:** “Per-tenant Client” is a model for **registering applications and applying policies by tenant context**; it does not mean OAuth 2.0 automatically treats client_id as tenant_id.

### 1.1. Why do opaque access tokens make this problem more interesting?

An opaque token may just be an unguessable string:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

The Resource Server (RS) usually does not decode it locally into claims like a self-verifying JWT; the RS calls the AS **Token Introspection Endpoint** per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) to receive status and metadata. The AS may return **client_id**, **sub**, **scope**, **aud**, **exp**, **iss**, or a **custom tenant_id** under an AS–RS contract.

However, **active=true is not enough** to accept a token for every tenant. The RS must still determine: which **resource**, which **Client**, which **tenant**, which **operation permissions**, and which **data object** the token was issued for.

### 1.2. Four design goals

1. **Isolation:** Tenant A cannot read/modify tenant B's data unless explicitly authorized.
2. **Least privilege:** Clients/Access tokens only hold necessary scopes, audiences, and tenant grants.
3. **Operability:** Onboarding, credential rotation, revocation, AS outages, and tenant offboarding follow clear workflows.
4. **Scalability:** Thousands of tenants/clients do not cause introspection, caches, secrets, or metrics to spiral out of control.

## 2. Separating five easily confused identities

| Concept | Answers the question | Example |
|---|---|---|
| **Tenant** | Which organization or space owns the data/permissions? | alpha, beta |
| **OAuth Client** | Which application/workload is registered with the AS? | alpha-sync-app |
| **End user / Subject** | Which user or principal is represented? | user-42 |
| **Authorization Server** | Who issues and verifies tokens/grants? | auth.example.vn |
| **Resource Server** | Which API receives and enforces the token? | orders-api |

Do not equate:

~~~text
tenant_id != client_id
client_id != sub
sub != tenant_id
issuer != tenant_id
scope != tenant authorization
~~~

### 2.1. One tenant can have multiple Clients

~~~text
Tenant Alpha
  alpha-web-client
  alpha-mobile-client
  alpha-batch-sync
  alpha-reporting-worker
~~~

All relate to Alpha, yet have different grant types, credentials, audiences, and scopes.

### 2.2. One Client can serve multiple tenants

A SaaS web application can be registered once:

~~~text
client_id = common-saas-web
authorized users from:
  Alpha
  Beta
  Gamma
~~~

The Client ID states **this is the application common-saas-web**; it does not state whether the session/request belongs to Alpha or Beta. Additional tenant context from an AS/RS-trusted source and domain authorization are required.

### 2.3. A user can belong to multiple tenants

~~~text
sub=user-42
membership:
  Alpha: ORDER_EDITOR
  Beta:  REPORT_VIEWER
~~~

Looking at sub alone does not determine which tenant an operation is allowed in. User-42 does not have Alpha's EDIT permission in Beta.

### 2.4. The issuer can be shared or separate

Two ASs may issue tokens with the same sub/client_id string. Identity and namespacing must follow **trusted issuer + subject/client ID**, never merging identifiers from different sources.

### 2.5. Scope only indicates the permission type in the token

**orders:read** is an OAuth scope; it does not grant reading all orders across all tenants. You must check the token's tenant grant and per-order permissions.

## 3. Model A — registering a separate OAuth Client per tenant

The AS maintains a specific client registration for each tenant:

~~~text
AS auth.example.vn
  client_id = alpha-sync
    owner_tenant = alpha
    allowed_grants = client_credentials
    allowed_audiences = orders-api
    allowed_scopes = orders:read

  client_id = beta-sync
    owner_tenant = beta
    allowed_grants = client_credentials
    allowed_audiences = orders-api
    allowed_scopes = orders:read orders:write
~~~

An access token issued to **alpha-sync** must be restricted to Alpha right at the AS and enforced by the RS.

### 3.1. Benefits

- Separates Client credentials and authorization grants per tenant.
- Rotate/revoke Client Alpha without forcing Beta to change credentials.
- Clear ownership for rate limiting, quotas, auditing, consent, and incident response.
- The AS can attach tenant_id from the **trusted client registration** into token metadata.
- Separate mTLS or private-key authentication can be required per tenant.

### 3.2. Costs

- Number of registrations and secrets/certificates scales with tenant count.
- Onboarding and key rotation must be automated.
- The registry/AS policy must prevent client sprawl and duplicate registrations.
- Lifecycle management is needed when a tenant is suspended, transferred, or offboarded.
- If poorly designed, each tenant can consume excessive connection pools/cache entries and explode metrics cardinality.

### 3.3. Critical invariant

**A Client's owner_tenant must be determined by an authoritative AS/management system**, never taken from a Client-asserted HTTP header at token issuance.

For example: alpha-sync must not be able to send **tenant_id=beta** and receive an access token for Beta.

### 3.4. Suitable systems

Typically fits **partner integrations, service-to-service workloads, sensitive data, tenant-specific secrets/certificates**, or when each tenant wants independent access configuration.

### 3.5. Per-tenant Client does not replace object authorization

Even with an alpha-sync token having the right audience and scope, endpoint **GET /tenants/alpha/orders/123** still needs to verify that order 123 truly belongs to Alpha and the Client is permitted to access that order type per business policy.

## 4. Model B — OAuth Client shared across multiple tenants

One Client is registered at the AS for the shared application:

~~~text
client_id = saas-web
allowed_grants = authorization_code
PKCE = required for public/browser profile
redirect_uris = allowlisted

Users:
  user-42 has Alpha and Beta memberships
  user-99 has Gamma membership
~~~

When a user logs in and picks a tenant, the Client can request an access token for a **specific tenant context** per AS policy.

### 4.1. Benefits

- Fewer Client registrations/credentials.
- Simpler for a web application shared across many tenants.
- Tenant selection can happen post-login without creating a new Client.
- Easier to manage redirect URIs, consent UI, and the shared application.

### 4.2. Risks

- client_id does not distinguish tenants.
- A callback/session/membership bug can cause cross-tenant token use.
- Cannot revoke a single tenant solely by revoking the shared Client registration.
- Tenant switching and token caching must avoid reusing the old tenant's credentials/authorities.
- Identical scopes may map to different business permissions across tenants.

### 4.3. Conditions to allow tenant switching

If a user has access to Alpha/Beta, switching tenants must pass through a **trusted policy**:

~~~text
User selects tenant Beta
  -> Verify current identity/memberOf(Beta)
  -> AS issues or exchanges token scoped to Beta
  -> RS receives verified tenant context = Beta
  -> Domain service checks Beta resources
~~~

Never treat URL **/tenants/beta** or header **X-Tenant-ID: beta** as proof that the user holds Beta membership.

### 4.4. Client credentials do not inherently support tenant switching

With client_credentials, the Client is typically a machine/workload principal. To allow one Client access across multiple tenants, the AS needs an explicit policy specifying which tenants the Client may act for and which tenant a given token targets.

Never assume any Client with **orders:read** can freely pick tenant_id in the request.

## 5. Model C — separate AS or realm per tenant

Another option: each tenant has its own AS/realm or issuer, for example:

~~~text
Alpha issuer: https://auth.alpha.example.vn
Beta issuer:  https://auth.beta.example.vn

Client IDs:
  alpha service client in Alpha issuer
  beta service client in Beta issuer
~~~

### 5.1. Benefits

Separates identity sources/grants/configurations and sometimes supports compliance, federation, or independent tenant administration requirements.

### 5.2. Operational cost

- Per-issuer discovery/metadata and trust anchors.
- Multiple introspection endpoints and client credentials/certificates.
- Safe multi-AS routing for opaque tokens.
- Managing outages and per-AS quotas.
- Multiple key/cache namespaces and rotation events.

### 5.3. Do not select the introspection URI from an unverified token

An opaque token may contain no readable issuer. Specifically, never use:

~~~http
X-Issuer: https://attacker.example
X-Introspection-URI: https://attacker.example/introspect
~~~

to select an AS and trust the response. That creates **SSRF**, token leakage, and acceptance of metadata from a fake AS.

### 5.4. Issuer ID accompanies client_id

**client_id=sync** in the Alpha issuer is not necessarily the same Client as **client_id=sync** in the Beta issuer. The registry key typically needs the form:

~~~text
(trusted_issuer_id, client_id) -> tenant ownership/policy
~~~

Never use a standalone client_id string as a global identity key across a multi-AS system.

### 5.5. Multi-AS is not implicitly multi-tenant

One AS can serve multiple tenants, and one tenant can federate multiple identity providers. You need clear contracts between **issuer**, **identity provider**, **tenant membership**, **Client registration**, and **token issuer**.

## 6. Comparing the three models to make a decision

| Criterion | Separate Client / tenant | Shared Client | Separate AS/realm / tenant |
|---|---|---|---|
| Client credential isolation | Good when issued separately | Shared or app-profile based | Can be strong, per issuer |
| Tenant switching in web app | May need Client/session routing | More convenient | Can be complex |
| Onboarding many tenants | Creates many Clients | Few registrations | Heavy AS/realm provisioning |
| Revoking one tenant integration | Relatively direct | Requires tenant grant revocation | Separable by issuer |
| Per-tenant Client policy | Clear | Needs policy outside client_id | Per AS/realm |
| Supporting one user in multiple tenants | Possible but needs extra mapping | Usually a good fit | Needs federation/mapping |
| Blast radius of Client secret leak | Scoped to issued client/tenant | Can be broader | Depends on AS separation |
| Registry/cache partitioning | Per client+tenant | Per token+verified tenant | Also includes issuer |
| Best suited for | B2B partners, batch sync | Shared SaaS UI | High tenant control/compliance |

**There is no single standard model.** Choose based on threat model, ownership, OAuth Client type, UX, compliance, tenant count, and AS/RS operational capacity.

## 7. Client Credentials flow for per-tenant Clients

Example: **alpha-sync** is registered at the AS and granted access only to Alpha.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Alpha sync workload
    participant A as Authorization Server
    participant R as orders-api
    participant D as Orders Database

    W->>A: OAuth token endpoint: client_credentials
    A->>A: Authenticate alpha-sync
    A->>A: Client registry owner=alpha; scope/aud limits
    A-->>W: Opaque access token
    W->>R: GET /tenants/alpha/orders/123 + Bearer
    R->>A: HTTPS introspection + RS caller auth
    A-->>R: active, client_id, tenant_id, aud, exp, scope
    R->>R: Verify verified tenant/client mapping, aud/exp/scope
    R->>D: Lookup order by id AND tenant=alpha
    D-->>R: Only Alpha order if exists
    R-->>W: Authorized response / deny
~~~

### 7.1. Illustrative token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <ALPHA_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

In production, use Client authentication supported by the AS and protected over TLS; confidential workloads can use private_key_jwt or mTLS instead of shared secrets.

### 7.2. The AS must verify registration

The AS verifies that alpha-sync is genuinely a registered Client, permitted the client_credentials grant, authorized for orders:read, targeting orders-api per contract, and has **tenant ownership alpha**.

### 7.3. Hypothetical introspection response

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300,
  "tenant_id": "alpha"
}
~~~

**tenant_id is custom introspection metadata**, not a mandatory RFC 7662 field. **client_id, aud, and exp** must also not be assumed to always appear in every response; the RS must agree on a profile/contract and reject when missing if its policy requires them.

### 7.4. Client-only does not require a user sub

Tokens under client_credentials represent a workload; **sub** may be absent or a workload subject per AS profile. Do not synthesize an end-user from client_id and do not apply user-ownership policies if the API is designed for machine actors.

### 7.5. Wrong-tenant request

~~~http
GET /tenants/beta/orders/123 HTTP/1.1
Authorization: Bearer <ALPHA_OPAQUE_TOKEN>
~~~

The RS must reject because a tenant alpha token must not be used to operate on beta, even when the AS returns active=true and scope=orders:read.

### 7.6. The token endpoint must not let Clients override the tenant

If the Client sends tenant_id=beta in the form without permission to switch tenants, the AS must reject or refrain from issuing a Beta token. Never stamp tenant_id=beta into a verified token merely because the request parameter says beta.

## 8. Authorization Code + PKCE flow with a Shared Client

For user-facing applications, one Client can serve multiple tenants, while each token must bind to a **verified tenant**.

### 8.1. Conceptual path

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as Shared SaaS Client
    participant A as Authorization Server
    participant R as Resource Server

    U->>C: Chọn tenant Beta
    C->>A: Authorization request + PKCE/state
    A->>A: Authenticate user and verify Beta membership
    A-->>C: Authorization code
    C->>A: Token request + code verifier
    A-->>C: Opaque access token scoped to Beta
    C->>R: Bearer token for Beta resource
    R->>A: Introspect token
    A-->>R: active, sub, client_id, aud, scope, tenant_id=beta
    R->>R: Verify token and Beta resource authorization
~~~

### 8.2. What does PKCE solve?

PKCE (RFC 7636) binds the authorization code to the Client that initiated the flow, mitigating code interception; it **does not by itself prove the user has permissions in Beta**. Tenant membership/consent/authorization is an additional policy enforced by the AS and Resource API.

### 8.3. State and tenant session

The Client must bind state, redirect/session, and tenant selection to the corresponding auth flow; never let a callback for user/tenant A apply to session B. With OIDC, check additional OIDC requirements such as nonce depending on flow; ID tokens **do not replace access tokens** at the Resource API.

### 8.4. Tenant switching in the browser

When a user switches Alpha → Beta, the application must update the appropriate **tenant-bound credential/context**. Never keep the Alpha access token and merely change the path to /tenants/beta.

### 8.5. Who defines the tenant claim?

tenant_id is not a universal OAuth claim. You can use a custom claim from the AS, or have the RS look up membership using the trusted identity + target tenant and policy version. Either way, never trust tenant selection in the frontend as authorization proof.

### 8.6. Scope is insufficient across all tenants

A user with orders:write in Alpha but only orders:read in Beta needs token grants/policies reflecting that difference. Never share one cached PERM_ORDER_WRITE by subject when the user switches tenants.

## 9. What role does the Authorization Server play for tenant Clients?

The AS must be the trusted authority for **issuing tokens/grants** and returning status/metadata scoped to the caller.

### 9.1. Client registration policy

An AS-managed registration entry might include:

~~~yaml
# Schema minh họa, không phải metadata chuẩn của RFC 7591.
clients:
  - client_id: alpha-sync
    tenant_id: alpha
    allowed_grants: [client_credentials]
    allowed_audiences: [orders-api]
    allowed_scopes: [orders:read]
    token_ttl_seconds: 600
    credential_ref: secret-manager://alpha-sync
~~~

This is **internal policy-as-code**, not built-in Spring Security configuration or mandatory OAuth metadata.

### 9.2. Issue tokens by policy, not by Client claim

The AS must verify the Client is permitted to request the corresponding audience/scopes/tenant. If Client alpha-sync requests **orders:delete-all** or tenant beta, the request must not succeed by default.

### 9.3. Token introspection scoped by caller

RS orders-api uses its credential to query the AS. The AS may restrict visible metadata/status based on caller authorization; an active=true introspection response for one caller must not be implicitly shared with another caller/resource.

### 9.4. Tenant suspension/revocation

When a tenant is suspended, you may need to revoke or mark inactive **the tenant's tokens/grants** and block Client credentials at the token endpoint. Simply deleting Client metadata in one service does not ensure all existing access tokens become inactive immediately; AS propagation/invalidation and bounded cache budgets are required.

### 9.5. Issuer and signing keys do not determine the tenant

With opaque tokens, the RS typically has no JWT signature to verify locally, yet the issuer/trust boundary still matters: the RS must never treat a fake AS's response as authoritative; metadata containing tenant_id is only trusted when received from a verified AS/source.

## 10. What does the Resource Server check before granting tenant access?

A policy at orders-api could be:

~~~text
1. Extract exact opaque access token
2. Call trusted introspector / use verified cache within hard TTL
3. Require active access token under AS–RS contract
4. Require correct resource audience (orders-api)
5. Require exp valid and token profile valid
6. Derive trusted tenant context from verified registration/claim
7. Require scope/permission for API operation
8. Compare requested resource tenant with trusted tenant
9. Verify database object belongs to expected tenant
10. Verify per-object ownership/role/data classification
11. Enforce sender proof if token is sender-constrained
12. Audit safe decision, without raw credentials
~~~

### 10.1. active=true does not mean cross-tenant access

The AS can return active=true for Alpha's token. That is not proof the token may be used against /tenants/beta.

### 10.2. The URL tenant is only the target

The value **/tenants/beta** says the caller is requesting a Beta resource, not that the caller has Beta permissions. Always compare against the trusted tenant grant/membership.

### 10.3. The database tenant is the source attribute

If the URL says alpha while row order 987 actually belongs to beta, the system must reject / refrain from returning the beta row. Queries should bind **tenant_id** directly at the data access boundary rather than loading the row and hoping the controller always compares it.

### 10.4. Role differs from tenant

**ROLE_TENANT_ADMIN** is a permission within a specific tenant, not automatically valid across all tenants. A principal holding this role still needs the role's tenant scope verified.

### 10.5. Right tenant is still not enough

An Alpha employee may only be permitted to view orders they manage. Domain policies (ownership/delegation/data classification) must still be enforced even when the token has the right scope/audience/tenant.

## 11. Introspection contract for per-tenant Clients

RFC 7662 defines the endpoint for the AS to provide token status. A multi-tenant profile must explicitly settle **which claims are returned, what they mean, and who issues them**.

### 11.1. Illustrative response from a trusted AS

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "service-alpha-sync",
  "iss": "https://auth.example.vn",
  "exp": 1893489300,
  "tenant_id": "alpha",
  "token_use": "access_token"
}
~~~

Where:

| Field | Role in policy | Notes |
|---|---|---|
| active | Token is active per AS/caller | Core RFC 7662 field |
| client_id | OAuth Client the token is bound to | May be optional; require per RS contract |
| scope | Granted OAuth operation scope | Not automatically permission on every object |
| aud | Resource API receiving the token | Not guaranteed present in every response |
| sub | Subject per AS profile | Can be a workload or end user |
| iss | Issuer metadata | Trust only after trusted introspection |
| exp | Expiration epoch seconds | May be converted by Spring to Instant |
| tenant_id | **Custom tenant context** | Not an RFC 7662 mandatory standard |
| token_use | **Custom token class marker** | Use only if the AS has a clear contract |

### 11.2. Tenant ID must be a canonical value

The contract needs to define:

- Case sensitivity: does **Alpha** differ from **alpha**?
- Is Tenant ID an immutable ID or a mutable slug?
- If a tenant is renamed, do old tokens remain valid?
- Is there an external/internal tenant ID mapping?
- Who is authoritative for creating/locking canonical tenant IDs?
- How are tenant merges/splits and soft-deletes handled?

Use an **immutable internal tenant ID** in security metadata instead of a mutable display name or domain without mapping.

### 11.3. Do not let the Client alter custom claims

If the AS accepts tenant_id in a token request, it must be treated solely as a **request**; the AS must verify the Client has a grant on that tenant. Never pass Client-sent values straight into introspection metadata without authorization.

### 11.4. Missing metadata must have a policy

If the RS requires **client_id, tenant_id, aud, exp**, missing any field must be handled fail-closed per contract. Never infer that a missing tenant_id means "default tenant" or "all tenants".

### 11.5. Do not assume role claims are standardized

Custom fields such as **tenant_roles** may be issued by the AS/canonical permission service; the RS must validate exact schema, tenant binding, and role freshness. OAuth has no default rule making "ROLE_ADMIN" apply across every tenant.

## 12. Mapping client_id → tenant: choosing the authoritative source

With **per-tenant Clients**, there can be a trusted registry:

~~~yaml
# Registry nội bộ, do AS/tenant administration bảo đảm.
clients:
  alpha-sync:
    tenant_id: alpha
    allowed_resource: orders-api
    allowed_scopes: [orders:read]
  beta-sync:
    tenant_id: beta
    allowed_resource: orders-api
    allowed_scopes: [orders:read, orders:write]
~~~

At the RS, the registry can be read from a configuration service or trusted snapshot. **Never use a registry sent by the Client in the request.**

### 12.1. Two-sided verification principle

A strong policy for the **per-tenant Client** model:

~~~text
verified_client_id = "alpha-sync"
registry[verified_client_id].tenant = "alpha"
verified_token_tenant_id = "alpha"
expected_resource_audience = "orders-api"

Require:
  AS token valid
  AND registry client registration trusted
  AND token tenant matches registry owner
  AND audience matches
  AND expiration valid
~~~

Do not merely trust client_id and grant full Alpha privileges if token metadata/AS grants do not bind the tenant.

### 12.2. Registry scoped by issuer in multi-AS

~~~text
(trusted_issuer_id, verified_client_id) -> client registration
~~~

Only use client_id alone as a map key if **a single trusted issuer** is used and the client_id namespace is guaranteed unique within that issuer.

### 12.3. Stale registry

When a Client changes owner, is offboarded, or is suspended, a stale registry cache could still permit old tokens. Use **registry versioning**, invalidation, token revocation, and a risk-appropriate bounded TTL.

### 12.4. Do not infer tenant from a client_id prefix

Wrong:

~~~java
String tenant = clientId.split("-")[0];
~~~

Splitting "alpha" out of "alpha-sync" is merely a naming convention, with no security guarantee. If a Client is named "beta-evil" or the naming convention changes, prefix-based tenant inference can grant wrong permissions. Use a trusted explicit registry.

### 12.5. The shared Client case

If **saas-web** serves Alpha and Beta, a mapping:

~~~text
saas-web -> alpha
~~~

is generally wrong. You must use a verified tenant grant in the token or a trusted user membership/context check. The **per-tenant Client decorator** in the code section is strictly for profiles where **each Client belongs to exactly one tenant**.

## 13. Tenant-aware authorization must not rely on spoofable trust headers

A request contains:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <OPAQUE_TOKEN>
X-Tenant-ID: beta
X-Client-ID: beta-sync
X-User-Role: ROLE_ADMIN
~~~

Values from the path, headers, and query are **requested context**, not proof of AS authorization.

### 13.1. Identifying the target tenant

The RS can use:

- Path: **/tenants/{tenantId}/orders/{orderId}**.
- Hostname: **beta.api.example.vn**.
- A route behind a trusted reverse proxy.
- An internal header **signed/authenticated by the Gateway** (if using a specific delegation architecture).

However, in every case this only selects **the target object or tenant to access**. It must then be compared against **verified actor tenant permissions**.

### 13.2. Header spoofing

Never treat **X-Tenant-ID** sent by an Internet Client as a verified claim. If a Gateway supplies trusted identity headers to the backend, it must:

- Strip/overwrite all matching headers sent by external Clients.
- Ensure the backend only accepts traffic over a trusted authenticated channel.
- Define signatures/mTLS or transport integrity.
- Block direct backend access.
- Forward the proper issuer, audience, tenant, scopes, and proof context.

### 13.3. Tenant host routing alone is still insufficient

When HTTP Host is **beta.api.example.vn**, a user could still call Beta using an Alpha token. Host identifies the target, not caller membership in Beta.

### 13.4. Cross-tenant resource IDs

Do not allow an order with a global ID, such as /orders/987, to be read merely because the user has scope orders:read. Query by **trusted tenant and object ID**, and then enforce object policies.

### 13.5. Do not use a global ROLE_TENANT_ADMIN

A user holding the tenant-admin role in Alpha is not automatically an admin in Beta. If using global role names in Spring Security, the policy must include verified tenant context in every decision.

## 14. Defenses against confused deputy and token confusion

A **confused deputy** occurs when a broadly privileged service is tricked into exercising its own authority rather than permissions appropriate for the caller/tenant.

### 14.1. Example

~~~text
Alpha Client -> orders-api with valid Alpha token.
orders-api has database access to both Alpha and Beta.
Request path points to Beta order.
orders-api uses its broad DB credentials without tenant filter.
Result: returns Beta order to Alpha.
~~~

The flaw lies in **Resource Server/domain authorization**, even though AS introspection worked completely properly.

### 14.2. Blocking conditions

~~~text
Verified token audience includes orders-api
AND verified tenant grant permits Alpha
AND target order.tenant_id = Alpha
AND operation within token scope
AND actor authorized for order
~~~

### 14.3. Audience confusion

A token with **aud=payments-api** is invalid for orders-api merely because it shares the same AS and active=true. Audience must be enforced per contract, or the AS must reliably guarantee and be tested for caller-only active introspection semantics.

### 14.4. Token class confusion

Do not accept **refresh tokens** or **ID tokens** at a Resource API in place of access tokens. **token_type_hint=access_token** in an introspection request is only a hint, not proof of token class. The AS/RS token profile must ensure the right credential type.

### 14.5. Client identity confusion

User-42 authorized via **saas-web** does not mean partner Client **alpha-sync** has user-42's permissions. Base decisions on **grant/actor type** and verified attributes; do not mix user and machine identities.

### 14.6. Cross-region Tenant ID confusion

If tenant IDs are only unique within a region or issuer, use a namespaced canonical key:

~~~text
(trusted_tenant_namespace, tenant_id)
~~~

Do not assume tenant_id "123" at AS-A is the same as "123" at AS-B.

## 15. Spring Security: wrapper verifying Client–tenant binding

This example is specifically for the **model where one OAuth Client belongs to exactly one tenant** with tokens and introspection metadata issued by the AS. The wrapper **checks only verified claims**, takes no tenant from HTTP headers/URLs, and **never synthesizes new ROLE_ authorities**.

### 15.1. Java class

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantClientOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Map<String, String> trustedTenantByClientId;
    private final String requiredAudience;
    private final Clock clock;

    public TenantClientOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            Map<String, String> trustedTenantByClientId,
            String requiredAudience,
            Clock clock) {

        this.delegate = Objects.requireNonNull(delegate);
        this.trustedTenantByClientId = Map.copyOf(
                Objects.requireNonNull(trustedTenantByClientId));
        this.requiredAudience = Objects.requireNonNull(requiredAudience);
        this.clock = Objects.requireNonNull(clock);

        if (requiredAudience.isBlank()
                || this.trustedTenantByClientId.isEmpty()) {
            throw new IllegalArgumentException(
                "Invalid trusted client-to-tenant configuration");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Must be a trusted AS/introspection implementation.
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(rawToken);

        // RFC 7662 client_id is optional generally;
        // required here by the AS-RS application contract.
        Object rawClientId = verified.getAttribute("client_id");
        if (!(rawClientId instanceof String clientId)
                || clientId.isBlank()) {
            throw new BadOpaqueTokenException(
                "Required verified client_id missing");
        }

        String registeredTenant = trustedTenantByClientId.get(clientId);
        if (registeredTenant == null) {
            throw new BadOpaqueTokenException(
                "Client not registered for this resource");
        }

        // tenant_id is a custom AS-issued claim in this profile.
        Object rawTenantId = verified.getAttribute("tenant_id");
        if (!(rawTenantId instanceof String tenantId)
                || !registeredTenant.equals(tenantId)) {
            throw new BadOpaqueTokenException(
                "Client-to-tenant binding mismatch");
        }

        if (!hasAudience(verified.getAttribute("aud"),
                requiredAudience)) {
            throw new BadOpaqueTokenException(
                "Token issued for another resource");
        }

        Instant exp = readExpiration(verified.getAttribute("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException(
                "Missing or expired access token");
        }

        // Keep the delegate principal and original scope authorities.
        return verified;
    }

    private static boolean hasAudience(Object raw, String expected) {
        if (raw instanceof String value) {
            return expected.equals(value);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(expected::equals);
        }
        return false;
    }

    private static Instant readExpiration(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        try {
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException invalid) {
            return null;
        }
        return null;
    }
}
~~~

### 15.2. Ordering is critical

1. **delegate.introspect(rawToken)** verifies the token via the AS or a verified cache within the freshness budget.
2. Read claims only from **verified.getAttributes()**.
3. Check that client_id exists in the trusted registry.
4. Check that token tenant_id matches the Client's owner tenant.
5. Check audience and expiration.
6. Return the trusted principal intact; do not auto-assign admin roles.
7. Endpoints/domain services must still compare the token tenant against the **target tenant and database row tenant**.

### 15.3. This is a strict profile policy, not default OAuth

RFC 7662 **does not require tenant_id**. The code also requires client_id, aud, and exp under a custom AS–RS contract. For a shared Client serving multiple tenants or an AS returning only active without metadata, do not use this class unchanged; design a different policy/contract.

### 15.4. Claim conversion and versions

In Spring, **exp** may already be converted to an **Instant**; AS JSON per RFC uses Unix epoch seconds. The sample supports Instant/Long/Integer; do not guess String epochs, floating point, or milliseconds. Production must normalize schemas against the real AS/mapper and test negative types.

### 15.5. Do not check requested tenant in the sample introspector

The **OpaqueTokenIntrospector.introspect(String)** interface does not receive the HTTP path. Using RequestContext/ThreadLocal to pass the tenant from a header into the introspector can cause races, cross-request leaks, or bypasses. **Enforcing target tenant policy in the Resource Server authorization/domain layer** is a cleaner boundary.

### 15.6. Issuer trust in the example

The clientId → tenant map applies when the **delegate is configured against exactly one trusted AS** with unique client IDs. With multiple ASs, use a registry keyed by **(issuerId, clientId)**, select the delegate safely, and scope caches by issuer. Do not use a single string map that accidentally mixes two ASs.

### 15.7. Do not alter scope authorities

The wrapper adds no roles; authorities from the delegate are kept intact. Spring Resource Server typically maps scopes to **SCOPE_** authorities. PERM_/ROLE_ permissions should only be added via a reviewed trusted policy, never inferred from client_id/tenant strings.

## 16. Spring Boot configuration and registering the wrapper

An example using modern Spring Security; verify against your actual version/BOM before copying.

### 16.1. Bean construction

~~~java
package example.orders.security;

import java.time.Clock;
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class TenantClientSecurityConfig {

    @Bean
    Clock authorizationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector tenantAwareIntrospector(
            IntrospectionSettings settings,
            Clock authorizationClock) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.rsCallerId())
                .clientSecret(settings.rsCallerSecret())
                .build();

        Map<String, String> registry = Map.of(
            "alpha-sync", "alpha",
            "beta-sync", "beta"
        );

        return new TenantClientOpaqueTokenIntrospector(
            standard,
            registry,
            "orders-api",
            authorizationClock
        );
    }
}
~~~

**IntrospectionSettings** is a project-defined record/config bean (URI, RS caller id, and secret); it is not a Spring built-in class. Hardcoding the registry is for illustration only; production loads it from a trusted AS/tenant admin registry with versioning and invalidation.

### 16.2. SpringOpaqueTokenIntrospector builder

The builder **withIntrospectionUri(...).clientId(...).clientSecret(...).build()** exists in certain recent Spring Security lines. Older versions have different constructors/HTTP client configurations. Do not treat this as a universal signature for all Spring 5/6/7; check Javadocs and your dependency BOM.

### 16.3. SecurityFilterChain

~~~java
@Bean
SecurityFilterChain ordersChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
~~~

Imports for this configuration belong to the appropriate Spring Security, Spring Web, and Spring Context packages. The **path matcher example** must be tested for nested segments, other methods, and URL normalization under the actual matcher; do not assume this rule covers all routes/verbs.

### 16.4. One final bean is best when possible

If you create multiple **OpaqueTokenIntrospector beans** of the same type and Spring cannot resolve which to choose, your policy might not be used. Export a single final bean or select explicitly via qualifier/DSL, with an integration test confirming wrong-tenant tokens are rejected.

### 16.5. Do not grant permissions inferred from bean config names

The registry only identifies the client owner. Granting permissions may require trusted AS scopes/role contracts and separate tenant RBAC policies. Never add ROLE_TENANT_ADMIN just because the registry says tenant alpha.

### 16.6. Do not put client secrets in educational configs

In production, load the RS introspection caller secret from a secret manager, protect it with TLS, rotate per policy, and never log it. The **tenant's OAuth Client** secret should not reside in the RS owner-checking registry—the AS manages Client credentials, while the RS receives only verified metadata.

## 17. Checking tenant at the data layer: avoiding BOLA/IDOR

**Broken Object Level Authorization (BOLA)** is a primary risk in multi-tenant APIs. After a token passes AS introspection, an API can still return the wrong object if the query is not tenant-scoped.

### 17.1. Wrong: querying only by order ID

~~~java
Order order = orderRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);
return order;
~~~

If orderId is global and an Alpha caller knows Beta's ID, the code can return Beta's row.

### 17.2. Better: querying by verified tenant and ID

~~~java
// Pseudocode trong domain service đã có authenticated principal.
String verifiedTenantId =
    (String) principal.getAttribute("tenant_id");

if (!verifiedTenantId.equals(requestedTenantId)) {
    throw new AccessDeniedException("Wrong tenant");
}

Order order = orderRepository
    .findByIdAndTenantId(orderId, verifiedTenantId)
    .orElseThrow(NotFoundException::new);

// Với user delegation, kiểm tiếp per-order ownership/permissions.
authorizationPolicy.requireCanRead(actor, order);

return order;
~~~

Types **OrderRepository, NotFoundException, authorizationPolicy, and actor** are app-defined; the snippet is a **domain policy pattern**, not a standalone runnable Spring Boot application.

### 17.3. Defense in depth at the database

You can include tenant_id in all unique/business keys, use row-level security tied to a trusted DB session tenant, or enforce mandatory query filters. However, session/context pooling must reset cleanly; a ThreadLocal tenant context leaking to another request can cause cross-tenant access.

### 17.4. Do not treat “right tenant” as sufficient

Within Alpha, some users may only be allowed to view assigned orders. Policies must check user/customer relationships, tenant role, record ownership, classification, and action type.

### 17.5. Hiding object existence

An API may return 404 instead of 403 for objects belonging to another tenant to avoid enumeration, depending on policy. Regardless of status, never return records or sensitive details from another tenant.

## 18. Distinguishing Client-only authorization from delegated user authorization

Two access tokens can share the same audience and scope yet have different actor semantics.

### 18.1. Client Credentials

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Workload alpha-sync has read permission under **client policy**. Having no end-user sub does not make the token invalid if the profile permits machine actors.

### 18.2. Delegated user token

~~~json
{
  "active": true,
  "client_id": "saas-web",
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Here the Client is saas-web, subject is user-42, and tenant is alpha. The RS must verify **user membership / per-user permissions** in addition to Client eligibility.

### 18.3. Same client_id does not mean same authority

Two tokens issued to saas-web for Alpha/Beta can have:

~~~text
Token A:
  tenant=alpha, scope=orders:write
Token B:
  tenant=beta, scope=orders:read
~~~

Do not cache permissions solely by **client_id** and reuse them across all tokens for saas-web.

### 18.4. Actor and authorized party

A Client-only token represents a workload; a delegated token represents a user via a Client; token exchange may carry actor/subject delegation metadata. Identify the AS token profile rather than inferring a user from the Client name.

### 18.5. Roles bound to a specific tenant

**user-42** with ROLE_ORDER_EDITOR in Alpha cannot modify Beta orders if their Beta role is only REPORT_VIEWER. Policies must evaluate **actor + tenant + resource + action**, not just a global hasRole.

## 19. Scope, audience, and tenant: three independent dimensions

Three dimensions must be combined:

| Dimension | Example | Decision |
|---|---|---|
| Scope | orders:read | Is the read operation requested/permitted? |
| Audience | orders-api | Is the token intended for this API? |
| Tenant | alpha | Is operating inside organization Alpha allowed? |

A token:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "tenant_id": "alpha"
}
~~~

does **not** automatically permit:

~~~http
GET /tenants/beta/orders/987
~~~

### 19.1. Requested resource under RFC 8707

RFC 8707 allows the Client to specify the target resource when requesting a token (if supported by the AS) to reduce the risk of tokens being misused across audiences. A **resource indicator does not decide the tenant by itself**; the AS still needs a separate tenant policy.

### 19.2. Scope names may be arbitrary strings

**orders:write** does not inherently include **orders:cancel**, **orders:delete-all**, or all permissions in a tenant. Interpretation depends on the API/AS contract and domain policy.

### 19.3. Tenant inside the scope name?

An AS may choose scopes like **tenant:alpha:orders:read**, but this is a **custom scheme**, not mandated by OAuth. You must normalize namespaces, avoid wildcard/prefix matching, and still check object tenant.

### 19.4. Do not infer permissions via String.startsWith

Wrong:

~~~java
if (scope.startsWith("tenant:")) {
    // allow any tenant request
}
~~~

Each permission must be matched exactly against the tenant/resource/action approved by the AS/RS.

### 19.5. Consistent authorization across all endpoints

A GET endpoint might be protected by SCOPE_orders:read while an export endpoint uses a generic **ROLE_ADMIN**. Review all methods/HTTP rules to ensure there is no cross-tenant bypass through less-used routes.

## 20. Per-tenant Client onboarding: a controlled workflow

In the **one OAuth Client per tenant** model, creating a Client grants system access capability. It must not be treated as an unrestricted self-service form.

### 20.1. Typical steps

~~~mermaid
flowchart TD
    A["Tenant admin yêu cầu tích hợp"] --> B["Xác minh tenant ownership và yêu cầu kinh doanh"]
    B --> C["Duyệt grant type, scopes, resource audience"]
    C --> D["Provision Client registration trong AS"]
    D --> E["Tạo secret/certificate hoặc public key registration"]
    E --> F["Gắn Client với canonical tenant ID"]
    F --> G["Smoke test token issuance + introspection"]
    G --> H["RS verify tenant/resource/scope"]
    H --> I["Bật tích hợp và audit provisioning"]
~~~

### 20.2. Who is permitted to create a Client?

- A tenant admin authorized to create integrations per policy.
- The control plane must verify the creator truly belongs to the corresponding tenant.
- Sensitive scopes require separate approval.
- Never accept a request to create a Client for another tenant solely from a path/request body.

### 20.3. Limiting grants at registration

~~~yaml
# Internal policy illustration, not a standard OAuth registration schema.
tenant_id: alpha
client_profile: confidential_machine
allowed_grant_types:
  - client_credentials
allowed_resources:
  - orders-api
allowed_scopes:
  - orders:read
max_token_ttl_seconds: 600
credential_kind: private_key_jwt
status: active
~~~

If tenant Alpha requests orders:delete-all, the control plane does not grant it by default just because the owner tenant is Alpha. Security review based on impact is required.

### 20.4. Registry idempotency

Onboarding retries or webhook redeliveries should not create unbounded Client registrations. Use request IDs/idempotency keys and an immutable mapping between integration instance, tenant, and registration.

### 20.5. Do not re-expose secrets indefinitely

For Client secrets, workflows typically display/issue the initial secret over a secure channel and manage rotation. Never let the UI/API read back plaintext secrets later; store them in a secret manager or secure credential store.

### 20.6. Active does not mean access to every route

A successfully created Client is only eligible to **request tokens under approved grants**; the Client must still obtain a token, and the RS must still verify metadata/authorization.

## 21. Managing separate credentials per tenant

A primary benefit of Client-per-tenant is avoiding a single credential shared across many tenants with a large blast radius.

### 21.1. Client authentication methods

| Method | Model | Notes |
|---|---|---|
| Client secret (Basic/post) | Confidential Client | Secret must be stored securely, rotated, and never logged |
| private_key_jwt (RFC 7523/JWT client assertion profile) | Confidential Client | Protect private key; verify audience/assertion replay/exp at AS |
| mTLS Client Authentication (RFC 8705) | Confidential Client | Cert lifecycle, mutual TLS, SAN/identity, and rotation |
| Public Client + PKCE | Browser/native app | Never assume long-term secrets can be kept; never misuse client_credentials |

**Do not** declare one method universally appropriate for every Client. Client type, deployment environment, AS support, and threat model decide.

### 21.2. Secret per tenant, scope per Client

If Alpha and Beta have separate Clients, a leaked Alpha secret should not allow an attacker to obtain Beta tokens. This holds only if the AS has not configured shared global admin Clients/credentials or policies allowing Alpha to request cross-tenant grants.

### 21.3. Rotation does not automatically expire old tokens

Changing a Client secret blocks obtaining new tokens with the old secret. However, **already issued access tokens** can remain active until exp or AS revocation. Incident response must account for revoking tokens/grants, invalidation, and cache TTLs.

### 21.4. Two distinct credential lifecycles

~~~text
Tenant OAuth Client credential:
  alpha-sync -> AS token endpoint.

Resource Server introspection caller credential:
  orders-api -> AS introspection endpoint.
~~~

Do not confuse the two secrets. The RS does not need to know alpha-sync's secret; the RS only needs the AS to return verified client_id/tenant metadata per contract.

### 21.5. Logging and secret hygiene

Never log:

- Authorization: Bearer raw tokens.
- Client secrets, certificate private keys, private_key_jwt assertions.
- RS introspection Basic auth.
- AS token endpoint request bodies containing secrets.
- Full introspection attributes if they contain personal data or sensitive permissions.

### 21.6. Offboarding alongside secret rotation

Do not just delete the secret and allow positive access-token caches to keep accepting requests indefinitely. Establish clear tenant/client revocation and freshness budgets.

## 22. Tenant lifecycle: suspend, delete, merge, migrate

A tenant Client can change state after tokens and grants have already been issued.

### 22.1. Illustrative state machines

~~~text
Tenant:
  pending -> active -> suspended -> decommissioned

Client:
  pending_review -> active -> disabled/revoked -> deleted
~~~

The two state machines do not have to be identical; policy must specify **whether the Client can still obtain new access tokens** and **whether existing tokens remain active** in each tenant state.

### 22.2. Immediate tenant suspension

A request to suspend Alpha may require:

1. AS stops issuing new access tokens to Alpha clients.
2. AS revokes/marks inactive relevant access tokens and refresh token grants per profile.
3. RS clears/invalidates cached positive introspection entries or reduces revoke lag.
4. Domain authorization denies all data access for the suspended tenant.
5. Background jobs/retries stop running.
6. Audit all actions.

**Simply marking tenant.status=suspended in the UI** does not guarantee all tokens have lost validity.

### 22.3. Migrating a tenant between issuers

If Alpha moves from AS-A to AS-B, decide:

- Are old tokens still valid during the transition window?
- Does the RS temporarily trust both issuers for Alpha?
- Do Client IDs conflict across the two issuers?
- How are cache namespaces and credential routing handled?
- How to prevent issuing conflicting permissions in parallel?
- When are old issuer grants revoked?

Never use the same client_id to implicitly merge identities across two issuers.

### 22.4. Tenant merge and split

If Alpha/Beta merge into AB, Alpha's old tokens **do not automatically become AB tokens**. The same applies to tenant splits. Migration policies, new token issuance, or explicit AS-verified grants are required.

### 22.5. Reusing Tenant IDs

Do not reuse a deleted tenant ID for another organization: stale tokens, caches, audit events, or foreign keys may point to the wrong owner. Use immutable IDs and appropriate tombstones/retention.

### 22.6. Bounded caches and revocation propagation

When a tenant is suspended, cached positive principals may still remain valid for the chosen TTL. For high-risk actions, combine event invalidation, tenant-status checks, or very short TTLs instead of accepting staleness by default.

## 23. Introspection caching in a per-tenant Client system

Caching verified introspection reduces AS latency, but risks **using wrong-tenant metadata** if keys/TTLs are improper.

### 23.1. Do not cache by client_id

Wrong:

~~~text
cache_key = "client:" + client_id
~~~

A shared Client saas-web can be issued:

~~~text
Token T1: client_id=saas-web, tenant=alpha, scope=orders:write
Token T2: client_id=saas-web, tenant=beta, scope=orders:read
~~~

Caching by client_id allows T2 to borrow T1's Alpha write permission—a **cross-tenant privilege escalation**.

### 23.2. Cache keys using HMAC fingerprint and context

A conceptual recommended structure:

~~~text
fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

key = encode_unambiguously(
    trusted_as_id,
    introspection_caller_id,
    expected_resource_audience,
    token_policy_version,
    tenant_binding_policy_version,
    fingerprint
)
~~~

Keep a separate, securely managed HMAC secret. Never put raw tokens or the HMAC secret in Redis keys, logs, or metrics. **encode_unambiguously** describes the serialization approach, not a specific Java API.

### 23.3. Is tenant needed in the cache key?

If **verified token state depends only on token + trusted AS/caller/audience/policy**, the tenant can live inside the AS-verified cached attributes. If the introspection result or policy actually depends on the requested tenant context, the key must partition by **trusted normalized tenant context** or refrain from caching across contexts.

Never use an unverified **X-Tenant-ID** as an unbounded cache key namespace; an attacker could cause memory DoS and ruin cache hit ratios.

### 23.4. TTL based on expiration and revocation

~~~text
positive_cache_ttl = max(0, min(
    max_policy_ttl,
    exp - now - safety_margin,
    revocation_lag_budget
))
~~~

Caches must not outlive the token. If the AS does not return exp and the RS requires exp, reject it; under a different contract, design a separate TTL with security review rather than arbitrarily adding +24 hours.

### 23.5. Hot token stampede and multi-tenancy

An Alpha batch Client may reuse one token T across hundreds of requests. When the cache entry's TTL expires, concurrent requests can cause a **cache stampede**. Use per-key single-flight (Caffeine atomic get) and Bulkheads for AS calls; never share principals from Token Alpha with Token Beta.

### 23.6. Cache policy versioning

When a Client changes tenant owner or permissions, a cached principal may still carry stale info. Use versioning/invalidation or recheck the trusted policy source. Never let a v2 policy deployment keep using caches mapped under v1 indefinitely.

### 23.7. DPoP/mTLS cache hits

If a token is sender-bound, caching introspection metadata does not waive checking the certificate or DPoP proof of **new requests**. Anti-replay proofs need separate state and per-request validation.

## 24. Remote call resilience and tenant noisy neighbors

Every opaque access token cache miss can trigger an AS introspection network call. A tenant sending excessive unique tokens can saturate connection pools/threads, impacting other tenants.

### 24.1. Scenario

~~~text
Tenant Alpha traffic:
  50,000 random tokens / minute -> cache misses

Tenant Beta traffic:
  normal customers with valid tokens

Shared orders-api:
  AS connection pool saturated by Alpha-associated requests
  Beta authentication latency increases
~~~

Before a token is verified, **requests can spoof the tenant**, so per-tenant limits based on arbitrary headers are not enough to stop attacks.

### 24.2. Protective layers

| Mechanism | Role |
|---|---|
| Global Bulkhead | Limits total concurrent introspection calls |
| Per-trusted-AS Bulkhead | Isolates outages per AS |
| Trusted-client/tenant quota | Limits noisy neighbors once identity is established |
| Ingress IP/source rate limiter | Throttles random token floods before introspection |
| HTTP timeout | Prevents holding permits/threads indefinitely |
| Circuit Breaker | Isolates AS unavailability; distinct from inactive tokens |
| Verified positive cache | Reduces repeated calls/hot tokens |
| Per-key single-flight | Prevents cache stampedes on the same token |
| AS-side rate/concurrency limit | Protects the token-issuing system |

### 24.3. A local bulkhead is not a global quota

If each RS instance allows 20 concurrent calls across 30 replicas, the AS could receive up to 600 concurrent calls. You must calculate cluster capacity/AS caller quotas and autoscaling together.

### 24.4. Failures must not become authenticated principals

If the AS times out or the Bulkhead is full:

~~~text
No fresh verification
AND no valid cached state
=> validation unavailable
=> do not create authenticated principal
~~~

Do not treat a timeout as a definitely inactive token, yet never treat it as valid merely to boost availability.

### 24.5. Avoid falling back to another tenant

Anti-pattern:

~~~java
catch (Exception asUnavailable) {
    return lastPrincipalCachedForTenant("alpha");
}
~~~

This could return **another token/actor's principal** for the current request. That is a severe authentication bypass.

### 24.6. Bounded fairness

Per-tenant admission queues are only safe when tenant identity is sufficiently trusted and the registry has bounded cardinality. An attacker must not be able to spawn infinite semaphores using fake X-Tenant-IDs.

## 25. DPoP and mTLS in the Client-per-tenant model

A Client-per-tenant has its own credentials, yet a **stolen Bearer access token can still be replayed** until exp/revocation without sender binding.

### 25.1. Client authentication differs from access-token sender binding

- Client mTLS/private_key_jwt authenticates the Client when calling the **token endpoint**.
- **mTLS-bound access tokens** or **DPoP-bound access tokens** bind the token to the key/certificate used when calling the Resource API.

Strong Client authentication **does not automatically** make access tokens sender-constrained.

### 25.2. DPoP-bound tokens

An introspection response may return:

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "tenant_id": "alpha",
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

The RS must verify the DPoP proof per RFC 9449: signature, key thumbprint, htm, htu, ath, iat, jti/nonce, replay, and method/resource context.

### 25.3. mTLS-bound tokens

If metadata contains **cnf.x5t#S256**, the RS must match the actual certificate presented on the authenticated TLS connection. Reading cnf metadata from a cached principal **does not prove** the new caller holds the private key.

### 25.4. Do not downgrade schemes

If a token requires a DPoP/mTLS proof and the request carries only a Bearer header or lacks proof, never drop the binding to proceed with authorization. Default opaque Bearer resource server configs do not guarantee full DPoP profile compliance.

### 25.5. Tenant-specific keys

Giving Client Alpha its own key/certificate limits credential blast radius; however, rotation, key loss handling, AS registration controls, and revocation of compromised tokens are still needed.

### 25.6. Using one key across multiple tenants?

If the same Client/key serves multiple tenants, a key compromise can affect every tenant authorized for that Client. Weigh blast radius against per-tenant credential management cost.

## 26. Delegation and downstream services: avoid forwarding tokens with wrong audience/tenant

A SaaS may span multiple microservices:

~~~text
orders-api -> inventory-api -> billing-api
~~~

Client Alpha holds a token for **orders-api**; that token is not implicitly valid for inventory-api or billing-api.

### 26.1. Token audience boundaries

~~~text
AT-1: aud=orders-api, tenant=alpha, scope=orders:read
AT-2: aud=inventory-api, tenant=alpha, scope=inventory:read
~~~

Do not reuse AT-1 at inventory-api when the audience differs. Request a token for the exact target resource or use token exchange if supported by the AS.

### 26.2. Token exchange (RFC 8693)

An AS can support exchanging tokens to issue a downstream access token with constrained audience/scope/tenant, without escalating beyond what the actor/grant is allowed.

~~~text
orders-api receives user/Client token for Alpha
  -> AS token exchange with policy
  -> inventory access token for Alpha, least privileges
  -> inventory-api introspects and checks Alpha
~~~

### 26.3. Do not blindly copy X-Tenant-ID into downstream permissions

If orders-api sends **X-Tenant-ID: alpha** to inventory-api, that value is only safe as a trusted propagated context over an authenticated channel tied to a valid authorization token/actor. A header spoofable by the Client alone is insufficient.

### 26.4. Cross-tenant admin operations

An internal support tool may have special responsibilities across multiple tenants. Explicit high-risk roles, step-up, approval/auditing, or clear delegated impersonation policies are required; **never use an unrestricted shared Client ROLE_SUPERADMIN** as a shortcut.

### 26.5. Sub and actor preservation

If token exchange alters actor semantics, downstream policies must distinguish the end-user sub, calling service, and authorized actor. Never lose the audit trail of “who did what for which tenant”.

## 27. Rate limiting and quotas by tenant and Client

Client-per-tenant enables per-registration quotas, yet an API still needs protection before requests are verified.

### 27.1. Two quota layers

1. **Pre-auth quota:** by trusted ingress identity/network/IP/connection and bounded token parsing; blocks random-token flooding.
2. **Post-auth quota:** by verified issuer+Client+tenant, token scopes, and business plan; ensures fairness across tenants.

Never treat untrusted X-Client-ID or X-Tenant-ID as post-auth identity.

### 27.2. Policy example

~~~yaml
# Example local business policy, not OAuth standard config.
quotas:
  alpha-sync:
    trusted_tenant: alpha
    api_requests_per_minute: 1200
    max_concurrent_exports: 2
  beta-sync:
    trusted_tenant: beta
    api_requests_per_minute: 600
    max_concurrent_exports: 1
global:
  introspection_concurrent_limit_per_rs: 24
~~~

Numbers are illustrative only. An invalid token does not become Alpha's Client merely because the HTTP request claims alpha-sync.

### 27.3. Quota does not mean scope

A Client with ample quota cannot access an endpoint requiring a scope outside its token. **Throttling** governs capacity; **authorization** governs permitted operations.

### 27.4. Fairness by AS

If Alpha belongs to AS-A and Beta to AS-B, an AS-A outage should not exhaust all connection threads for AS-B. Consider per-AS Bulkheads with a global cap.

### 27.5. Metric labels must not contain arbitrary tenants

Tenant count can be huge. Do not create labels by raw tenant_id on every time series; use aggregates, controlled top-N, or logs/audits with proper retention/RBAC.

## 28. Observability: auditing per-tenant Clients without leaking secrets

Security/audit events must answer:

- Which Clients are registered to which tenants?
- Who approved grants/scopes/audiences?
- Which tokens were used for which tenants and resources?
- Which requests were blocked due to client–tenant mismatch?
- Are there credential leaks, unusual token issuances, or revocation events?
- Is AS introspection timing out or are caches stale?

### 28.1. Illustrative event schema

~~~json
{
  "event": "tenant_resource_authorization",
  "request_id": "req-725e",
  "service": "orders-api",
  "trusted_as_id": "primary-as",
  "verified_client_id": "alpha-sync",
  "verified_tenant_id": "alpha",
  "requested_tenant_id": "beta",
  "required_scope": "orders:read",
  "result": "denied_cross_tenant",
  "policy_version": "orders-v4"
}
~~~

This is an **illustrative audit event**. Tenant/client IDs and user references can also be sensitive metadata under company policy; log only necessary fields and protect read access/retention. Never log raw tokens, client secrets, full AS responses, or DPoP proofs.

### 28.2. Low-cardinality metrics

| Metric | Suggestion |
|---|---|
| tenant_authz_denied_total | Group by enum reason/route, never raw token |
| client_tenant_mismatch_total | By trusted AS/service |
| introspection_latency_ms | Per trusted AS |
| introspection_unavailable_total | Timeout/5xx/caller-auth error |
| token_wrong_audience_total | Wrong resource |
| client_registration_status_total | Active/suspended/revoked counts |
| credential_rotation_age_days | By group, without leaking secrets |
| token_cache_hit_ratio | Per service/AS aggregate |
| stale_policy_version_rejection_total | Policy drift |
| cross_tenant_access_attempt_total | Count only; audit details under RBAC |

### 28.3. Selectively log both allows and denies

For exports, admin changes, client registration, grant updates, revocations, and tenant deletions, audits should capture actor/action/target/outcome/timestamp. Do not log full request bodies containing private data just for troubleshooting.

### 28.4. Distinguish invalid tokens from AS unavailability

AS active=false signals an invalid credential; an AS timeout does not prove a token is definitely inactive. Both failure classes must have separate counters/runbooks, yet neither **creates a principal** without a valid unexpired verified cache.

### 28.5. Investigating cross-tenant incidents

Audit trails should carry immutable actor/tenant references and policy decision IDs. If wrong-tenant access is detected, revoke related tokens/grants, invalidate caches, investigate resource queries, and update test coverage.

## 29. Unit tests: verifying exact client–tenant binding

The custom **TenantClientOpaqueTokenIntrospector** in section 15 has a simple contract: return a principal only after delegate verification passes and Client–tenant/audience/exp metadata match.

### 29.1. Fixed Clock and principal helper

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class TenantClientOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    private static OAuth2AuthenticatedPrincipal principal(
            Object clientId, Object tenantId, Object audience,
            Object expiration) {

        Map<String, Object> metadata = new HashMap<>();

        if (clientId != null) {
            metadata.put("client_id", clientId);
        }
        if (tenantId != null) {
            metadata.put("tenant_id", tenantId);
        }
        if (audience != null) {
            metadata.put("aud", audience);
        }
        if (expiration != null) {
            metadata.put("exp", expiration);
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            "service-alpha-sync",
            metadata,
            List.of(
                new SimpleGrantedAuthority("SCOPE_orders:read")
            )
        );
    }

    private static TenantClientOpaqueTokenIntrospector wrap(
            OpaqueTokenIntrospector delegate) {

        return new TenantClientOpaqueTokenIntrospector(
            delegate,
            Map.of(
                "alpha-sync", "alpha",
                "beta-sync", "beta"
            ),
            "orders-api",
            CLOCK
        );
    }

    @Test
    void acceptsTrustedAlphaClientWithAlphaToken() {
        OAuth2AuthenticatedPrincipal verified = principal(
            "alpha-sync",
            "alpha",
            List.of("orders-api"),
            Instant.parse("2030-01-01T00:05:00Z")
        );

        OpaqueTokenIntrospector delegate = token -> verified;

        OAuth2AuthenticatedPrincipal actual =
            wrap(delegate).introspect("TEST_ALPHA_TOKEN");

        assertSame(verified, actual);
        assertEquals("alpha", actual.getAttribute("tenant_id"));
    }

    @Test
    void rejectsAlphaClientClaimingBetaTenant() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "alpha-sync",
            "beta",
            List.of("orders-api"),
            Instant.parse("2030-01-01T00:05:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_WRONG_TENANT"));
    }

    @Test
    void rejectsUnknownClient() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "unknown-client",
            "alpha",
            "orders-api",
            Instant.parse("2030-01-01T00:05:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_UNKNOWN"));
    }

    @Test
    void rejectsWrongAudience() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "alpha-sync",
            "alpha",
            List.of("payments-api"),
            Instant.parse("2030-01-01T00:05:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_OTHER_API"));
    }

    @Test
    void rejectsAtExpirationBoundary() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "alpha-sync",
            "alpha",
            "orders-api",
            Instant.parse("2030-01-01T00:00:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_EXPIRED"));
    }

    @Test
    void propagatesDelegateInactiveTokenFailure() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("inactive");
        };

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_INACTIVE"));
    }
}
~~~

### 29.2. Scope of unit tests

This uses a **fake OpaqueTokenIntrospector in tests** to isolate mapping logic; it does not call the AS, verify TLS, or prove that the Spring FilterChain uses the right bean.

### 29.3. Missing tests to add

- client_id missing, empty, or Number type.
- tenant_id missing, wrong case, wrong type.
- aud missing, valid String, valid Collection, malformed type.
- exp missing, Instant, Long/Integer epoch seconds, wrong-typed String, now=exp.
- Delegate returns a principal with SCOPE_orders:read and app does not synthesize write/admin.
- Client registration changes tenant under a new policy version.
- Multiple ASs sharing client_id with different owners.
- Shared Client token rejected under **per-tenant Client policy** rather than forcing a bad mapping.
- No raw token in exceptions/logs.

### 29.4. Tests cannot infer AS-authorized Clients from names alone

Unit tests can easily fabricate a principal with client_id=alpha-sync; only AS integration proves real Client credentials were authenticated and the token issuer genuinely issued that metadata.

## 30. MockMvc and Spring integration: do not only mock the principal

Spring Security Test can inject a principal into SecurityContext:

~~~java
mvc.perform(
    get("/tenants/alpha/orders/123")
      .with(opaqueToken().authorities(
          new SimpleGrantedAuthority("SCOPE_orders:read")
      ))
).andExpect(status().isOk());
~~~

This example assumes the controller/service and fixtures allow reading the order. **The opaqueToken() helper does not call the AS or the custom TenantClientOpaqueTokenIntrospector by default.**

### 30.1. Testing the raw Authorization header

~~~java
mvc.perform(
    get("/tenants/alpha/orders/123")
      .header(
          HttpHeaders.AUTHORIZATION,
          "Bearer TEST_ONLY_ALPHA_TOKEN"
      )
);
~~~

With a **real SecurityFilterChain**, a test delegate bean or AS stub can verify:

1. Bearer token is extracted properly.
2. Spring uses **TenantClientOpaqueTokenIntrospector**.
3. The delegate is invoked with the exact token.
4. Client/tenant/audience/exp policies are enforced.
5. The Spring principal retains SCOPE_orders:read.
6. Domain queries fetch only Alpha's orders.
7. An Alpha token calling tenant Beta is denied.

### 30.2. Testing different routes

- GET /tenants/alpha/orders/123 with Alpha token → passes only if object authorization passes.
- GET /tenants/beta/orders/123 with Alpha token → denied, despite having the same scope.
- POST /tenants/alpha/orders with orders:read-only token → 403.
- GET endpoint with token having aud=payments-api → rejected.
- GET endpoint with token client_id absent from registry → rejected.
- Other unmatched endpoints → still require explicit authz policy.
- Request without Authorization → never inherits principal from a prior request.

### 30.3. Do not assume @ControllerAdvice handles all errors

Errors from BearerTokenAuthenticationFilter may be handled by Spring's AuthenticationEntryPoint before reaching controllers. If you want HTTP 503 for AS unavailability, verify the **exact SecurityFilterChain + exception mapping** on the actual version.

### 30.4. Method security

If using:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

you must enable **@EnableMethodSecurity** in the proper place. However, scope expressions only protect the read action; **tenant/object ownership** still requires query/domain policy.

### 30.5. Database integration

Seed fixtures with identical order ID patterns across two tenants (or distinct global IDs) and assert queries return only rows belonging to the authenticated tenant. Do not check controller status alone; verify returned data and side effects.

### 30.6. Do not ship test security beans to production

A fake introspector always returning ROLE_ADMIN or tenant alpha is an **authentication bypass** if accidentally deployed. Enforce profile separation, build/runtime validation, and security tests blocking test-only configs.

## 31. AS integration, revocation, and chaos tests

In-JVM unit tests do not prove the AS truly enforces Client registrations and metadata.

### 31.1. Testing token issuance by grant

With a staging AS:

- alpha-sync with valid credentials → obtains token with approved scopes.
- alpha-sync with wrong credentials → AS rejects.
- alpha-sync requests scope beyond registration → rejected/restricted per AS contract.
- alpha-sync requests tenant beta → does not receive a beta-bound token without a grant.
- beta-sync has owner beta and corresponding scopes.
- shared saas-web using Authorization Code + PKCE: Alpha user cannot obtain Beta token without membership.
- Redirect URIs and PKCE policy are enforced.

### 31.2. Introspection HTTP fixtures

| AS response | What the RS must do |
|---|---|
| active=true, alpha-sync, tenant alpha, aud orders-api, valid exp | May create principal per policy |
| active=false | Do not create authenticated principal |
| active=true with unknown client_id | Reject under per-tenant Client profile |
| active=true, alpha-sync with tenant beta | Reject |
| active=true, aud payments-api | Reject |
| active=true, expired exp | Reject |
| active=true missing required tenant_id | Reject |
| malformed JSON/types | Do not trust metadata |
| AS 401/403 for RS introspection caller | Integration identity/credential error |
| AS 429/500 | Infrastructure failure; fail closed |
| HTTP timeout/wrong TLS cert | Do not create principal |
| Token revoked mid-cache TTL | Observe lag/invalidation budget |

### 31.3. Testing suspended tenants

1. AS issues Alpha token T in staging.
2. RS caches verified T with a short TTL.
3. Suspend Alpha and revoke T via control plane.
4. Verify AS returns inactive or tenant-status policy denies.
5. Check RS does not exceed freshness/invalidation budget.
6. After reinstatement, revoked tokens do not come back active unless allowed by AS policy.

### 31.4. Rotation incident

Simulate a leaked alpha-sync secret. Rotate credentials, disable the old secret, revoke relevant grants, and verify alpha-sync can no longer obtain new tokens with the old secret. Beta-sync continues functioning.

### 31.5. Multi-AS issuer collision

AS-A and AS-B both have client_id=sync. Verify registry/cache/authorization use the **trusted issuer namespace**, never mapping both to the same tenant.

### 31.6. AS outage and random-token flood

Simulate an AS timeout combined with fake token traffic. Expect bounded AS calls, no fallback principals, metrics separating invalid/unavailable, public health routes still serving per policy, and zero protected-route bypasses.

## 32. Case study 1: Alpha token accessing a Beta order

### 32.1. Scenario

Client alpha-sync holds an access token:

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

An attacker knows a Beta order ID and calls:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_ACCESS_TOKEN>
~~~

### 32.2. The AS does not necessarily reject introspection

The AS may return active=true because Alpha's token is valid, even though **the RS's request** targets Beta. An RFC 7662 response does not inherently contain the URL/resource row the caller intends to read; the RS must enforce tenant/object authorization.

### 32.3. First line of defense

The decorator verifies that alpha-sync's registry owner is alpha, token tenant_id is alpha, audience is orders-api, and exp is valid. It verifies the token per profile, **not yet granting Beta access**.

### 32.4. Second line of defense

The domain layer compares **verifiedTenantId=alpha** with **requestedTenantId=beta** and denies. Even if the endpoint has no tenant path, the repository still queries scoped to tenant Alpha.

### 32.5. Third line of defense

Even a request to /tenants/alpha/orders/987 must verify order 987 truly belongs to Alpha and the actor is authorized to read that object.

### 32.6. Conclusion

**A valid token is an authentication condition, not a license to read every object.** Putting all authorization responsibility on introspection active=true is a mistake.

## 33. Case study 2: Shared Client and user switching tenants

### 33.1. Context

User-42 uses saas-web and holds:

~~~text
Alpha: ORDER_EDITOR
Beta:  REPORT_VIEWER
~~~

The user is in Alpha, and the app caches Token A with orders:write. Later the user switches the UI to Beta.

### 33.2. Bug

The frontend only changes the tenant selection to Beta while still sending Alpha's Token A, or the API caches authorization by **sub=user-42** and retains orders:write for Beta.

### 33.3. Correct boundaries

- The Client verifies user membership and runs the AS-approved tenant switching flow.
- The AS issues/exchanges Token B properly scoped for Beta with restricted scopes.
- The RS introspects Token B, checking tenant_id Beta and corresponding scopes.
- Database queries/role checks in Beta do not use Alpha's cached roles.
- Token A still has no permission in Beta simply because saas-web is a shared Client.

### 33.4. Required tests

- Alpha Token A used on Beta path is denied.
- Beta Token B reads reports when role/ownership allow.
- Beta Token B lacks orders:write.
- Switching back to Alpha does not use Token B as an Alpha credential.
- Cache keys use token fingerprint+context, not sub/client_id.

### 33.5. Conclusion

**A Shared Client does not share a single privilege set across all tenants.** User/session/tenant/grant and token credentials must be bound properly when switching context.

## 34. Case study 3: leaked Client secret and tenant offboarding

### 34.1. Context

Integration alpha-sync has its Client secret leaked. An attacker can attempt to obtain new Alpha tokens with the Client's granted scopes.

### 34.2. Risks

- New tokens can be issued until the secret is disabled.
- Previously issued tokens may remain active after rotation.
- RS positive introspection caches have revocation lag.
- A secret shared across multiple tenants has a larger blast radius.

### 34.3. Appropriate response

1. Detect and confirm the affected client_id, trusted issuer, and tenant.
2. Disable/revoke the compromised Client credential.
3. Provision a new credential/certificate over a secure channel.
4. Revoke relevant tokens/grants if supported by the AS.
5. Invalidate RS positive caches or ensure tight TTL/budgets.
6. Review issued scopes/audiences within the incident window.
7. Audit accesses and cross-tenant attempts; never log raw tokens.
8. Verify Beta's Client is unaffected.
9. Update policies/rate limits and perform a postmortem.

### 34.4. Notes on tenant offboarding

If Alpha is deleted, never reuse the tenant ID and never leave existing Client registrations/refresh grants alive forever. Apply appropriate retention/audit policies alongside the data deletion process.

### 34.5. Conclusion

**Credential rotation, token revocation, and RS cache invalidation are three distinct actions**; all three must be coordinated when immediate blocking is needed.

## 35. Anti-patterns when managing OAuth Clients per tenant

| Anti-pattern | Consequence | Control measure |
|---|---|---|
| Treating client_id as tenant_id | Shared Client accesses wrong tenant | Explicit tenant binding from AS/policy |
| Inferring tenant from client_id prefix | Naming collisions, spoofing | Trusted registration registry |
| Letting Client self-declare tenant_id when requesting tokens | Cross-tenant issuance | AS checks tenant grant |
| Trusting X-Tenant-ID as identity | Header spoofing | Verified token context + compare target |
| Trusting HTTP Host as tenant permission | Cross-tenant host routing | Host is target, not authorization |
| Checking only active=true | Token used with wrong aud/scope/tenant | Full token + domain checks |
| Skipping audience | Cross-resource token reuse | Enforce aud/resource |
| Using refresh token as access token | Token-type confusion | AS–RS access-token profile |
| Using ID token at Resource API | Confusing authentication with authorization | OAuth access token |
| Treating Client Credentials token as user | Wrong ownership/roles | Actor profile by grant |
| Shared Client having global ROLE_ADMIN | Large blast radius | Tenant-scoped policies/roles |
| Using ROLE_TENANT_ADMIN while omitting tenant | Alpha admin becomes Beta admin | Role and tenant context |
| Scope orders:read automatically reads all orders | BOLA/IDOR | Tenant-filtered queries + object authz |
| Querying orders only by ID | Returns wrong tenant row | Query by id AND verified tenant |
| Alpha token calls /tenants/beta and gets processed | Cross-tenant access | Compare verified vs requested tenant |
| Clients A/B with same name across two ASs merged | Wrong identity/registration | Issuer+client compound key |
| Selecting introspection URI from Client header | SSRF, token leakage | Trusted AS routing |
| Trusting metadata from AS HTTP without TLS | Forged claims | HTTPS/TLS + caller authentication |
| Caching principal by sub | Another token's scope/tenant borrowed | Per-token HMAC key + context |
| Caching by shared client_id | Alpha/Beta tenants mixed | Per-token/tenant policy |
| Cache key is raw Bearer token | Credential leak | HMAC-SHA256 fingerprint |
| Indefinite positive caching | Revoke/exp ineffective | Bounded TTL+invalidation |
| Cache missing policy version | Old permissions persist after change | Version/evict/recheck |
| AS timeout → return fallback principal | Authentication bypass | Fail closed |
| Using stale cache indefinitely during AS outage | Revoked tokens still accepted | Hard TTL and freshness budget |
| Rotating Client secret without revoking tokens | Leaked tokens remain active | Credential+token lifecycle |
| Offboarding tenant while keeping Client grants | Old integrations still access | AS revoke + RS policy |
| Reusing old Tenant ID | Stale tokens/caches bind to another owner | Immutable IDs/tombstones |
| DPoP cache hit skipping proof check | Key binding bypass | Per-request sender proof |
| Treating Client mTLS auth as AT binding | Stolen token still replayable | Certificate-bound AT if needed |
| Multi-AS sharing credentials/connection pools | Noisy neighbor/identity confusion | Per-AS isolation and trust |
| Rate limiting by untrusted tenant header | Easy bypass/registry DoS | Pre-auth quotas + post-auth identity |
| Returning 401 invalid_token for every error | Masks AS outage, causes refresh storm | Error taxonomy/HTTP mapping |
| Testing only with MockMvc opaqueToken() | Bypasses introspector filter | Raw-header/integration tests |
| Not enabling method security despite @PreAuthorize | Routes lack checks | @EnableMethodSecurity/tests |
| Using ThreadLocal tenant without cleanup | Cross-request tenant bleed | Context lifecycle/explicit parameters |
| Logging raw tokens/Client secrets | Credential leak | Structured safe audit |
| Testing only Alpha happy path | Beta/unknown/multi-AS bugs slip through | Negative multi-tenant test matrix |

### 35.1. Four security review questions

Before deploying a Client-per-tenant integration to production, answer:

1. **Client identity:** Who verifies which tenant a Client belongs to?
2. **Token validity:** Which AS verifies the token, and how are audience/scope/expiration checked?
3. **Resource authorization:** Which tenant actually owns the resource, and is the actor permitted on the record?
4. **Lifecycle:** When a tenant/Client is revoked, how soon do caches and downstream services stop accepting permissions?

### 35.2. The biggest danger is not only fake tokens

Many cross-tenant access incidents happen with **completely valid tokens**, where a service applies scopes to the wrong tenant's resources. Therefore data-level authorization must be checked separately; do not expect introspection alone to solve everything.

## 36. Comprehensive test matrix: Per-Tenant Clients

| Scenario | Required outcome |
|---|---|
| Alpha Client valid credentials, valid allowed grant | AS may issue Alpha token per policy |
| Alpha Client wrong secret/certificate | Token endpoint rejects |
| Alpha Client requests tenant Beta without grant | AS does not issue Beta-bound token |
| Alpha Client requests scope beyond allowlist | AS rejects/caps scope per contract |
| Alpha Client requests disallowed resource | AS rejects/caps audience |
| Beta Client requests Beta token with valid scope | May succeed |
| Suspended Client requests token | Reject |
| Revoked Client credential reused | Reject |
| Credential rotated, old token unexpired | Follows revocation policy; does not auto-expire |
| Client-only token without user sub | Not treated as invalid when machine profile allows |
| User-only endpoint receives machine token | Reject per actor profile |
| Shared saas-web Alpha user accessing Alpha | Passes only if AS grant and domain pass |
| Shared saas-web Alpha user accessing Beta without membership | Reject |
| User belongs to Alpha/Beta with different roles | No cross-tenant role/scope borrowing |
| Tenant switching still sending old tenant token | Deny |
| Same client_id multiple tokens different scopes | Independent caching/authorization |
| Same sub multiple tokens different tenants | Never merge principals/permissions |
| Multi-AS same client_id different tenants | Separate issuer+client namespaces |
| Client-supplied AS URI | Never used |
| AS introspection active=false | No authenticated principal |
| AS active=true with unknown client_id | Reject per per-tenant registry policy |
| AS active=true, Alpha Client + tenant Beta | Reject |
| AS active=true, valid Client/tenant but aud=payments-api | Reject |
| AS active=true, exp=now | Reject |
| AS response missing tenant_id when required | Reject |
| AS response missing client_id when required | Reject |
| AS response wrong-typed aud/exp | Reject |
| Token class is refresh/ID token | Not usable in place of access token |
| Alpha token calls /tenants/beta | Domain deny |
| Alpha token calls /tenants/alpha but row belongs to Beta | Query/filter deny |
| Alpha token right tenant/scope but disallowed order | Object-level deny |
| Alpha token orders:read-only attempts POST write | 403/deny |
| Alpha admin role calls Beta | Does not apply Alpha privileges in Beta |
| Domain query missing tenant filter | Security test detects |
| Row-level security context leaks to next request | Test fails |
| AS timeout | Fail closed unless unexpired verified cache exists |
| AS 401 for RS introspection caller | Integration error; do not create principal |
| AS HTTP 500/429 | Validation unavailable, bounded retry |
| AS wrong TLS certificate | Do not trust response |
| Cache key by sub/client_id | Test detects scope/tenant confusion |
| Cache key by HMAC token+context | Does not leak raw token |
| Cache entry past exp | Reject |
| Cache entry post-revocation | Lag within budget or invalidated |
| Cache entry post-tenant suspension | Deny per policy timeframe |
| Cache policy version changed | Invalidate/revalidate |
| DPoP proof invalid/expired/jti replay | Reject |
| mTLS cert fails binding match | Reject |
| Same token different resource audience | No improper cache reuse |
| Client Alpha sends random-token flood | Global/AS rate/bulkhead control |
| Beta traffic during AS-A outage | Unaffected by AS-B beyond budget |
| Scaling replicas | Aggregate AS quota controlled |
| MockMvc opaqueToken() | Only tests mocked principal/authz |
| MockMvc raw Authorization header | Filter invokes custom introspector |
| Production bean mistakenly uses standard introspector | Integration test detects |
| Error log contains raw token or secret | Security test fails |
| Offboarding Client Alpha | Grants/revocation/audits synchronized |
| Tenant Alpha merge/split/migration | Old tokens do not auto-grant new tenant |

### 36.1. Three testing layers

~~~text
UNIT:
  Client-to-tenant registry validation
  Audience/exp/schema checks
  Wrong tenant/client/profile negative cases
  Domain tenant compare and object-level policy

SPRING INTEGRATION:
  Real SecurityFilterChain + raw Authorization header
  Custom introspector bean really invoked
  Scope/method rules + tenant-filtered repositories
  HTTP failure handling and no cross-request context bleed

AS + INFRA + CHAOS:
  Real or staging token endpoint/introspection
  Client registration and credential rotation
  Issuer namespace, revocation/cache propagation
  TLS/AS outage, token flood, multi-replica quotas
~~~

### 36.2. Do not use production credentials in tests

Use synthetic tokens or a low-privilege staging AS. Never copy production Client secrets, raw access tokens, refresh tokens, or private keys into test fixtures/CI logs.

## 37. Production checklist for Client-per-tenant

### 37.1. Tenant and OAuth Client model

- [ ] Clearly chosen per-tenant Client, shared Client, or multi-AS/realm.
- [ ] Canonical, immutable Tenant ID, namespaced when needed.
- [ ] Client ID is not treated as Tenant ID by default.
- [ ] One tenant can have multiple Clients with different scopes.
- [ ] Shared Clients have explicit tenant switching policies.
- [ ] Users belonging to multiple tenants do not mix roles/grants.
- [ ] Client Credentials and delegated user token profiles are separated.
- [ ] Client owner mapping has a trusted registry/source-of-truth.
- [ ] Multi-AS registry keys include issuer and client ID.
- [ ] AS URI/tenant routing does not rely on untrusted request URLs.

### 37.2. Token issuance and validation

- [ ] AS authenticates Client/token grant before issuing opaque tokens.
- [ ] AS issues tenant grants matching registration/membership only.
- [ ] Scopes and audiences are restricted by policy.
- [ ] RS delegates introspection to a trusted AS over TLS.
- [ ] RS introspection caller credentials are protected and rotated.
- [ ] active, client_id, tenant_id, aud, exp/token class have clear contracts.
- [ ] Missing required metadata fails closed.
- [ ] Self-asserted tenant/role claims from HTTP headers/queries/paths are never trusted.
- [ ] Tokens for other resources cannot be used at orders-api.
- [ ] Access tokens are not confused with ID/refresh tokens.
- [ ] Authenticated principals are never created during AS unavailability without verified state.

### 37.3. Authorization at the Resource Server

- [ ] HTTP/method rules check exact SCOPE_ authorities.
- [ ] Target tenant is compared against verified tenant grant.
- [ ] Database queries bind tenant_id with the object key.
- [ ] Domain ownership/relationships are checked separately.
- [ ] Admin roles do not automatically apply cross-tenant.
- [ ] Export/batch/admin endpoints have sensitivity-appropriate policies.
- [ ] API Gateway headers cannot be spoofed by external Clients.
- [ ] No direct-backend bypass around trusted boundaries.
- [ ] Tenant context does not leak via ThreadLocal/sessions/caches.
- [ ] Sender-constrained tokens enforce per-request proof validation.

### 37.4. Lifecycle, caching, and resilience

- [ ] Onboarding/grants require approval and auditing.
- [ ] Per-tenant credentials are protected with a rotation schedule.
- [ ] Old tokens/grants are handled explicitly when secrets rotate.
- [ ] Tenant/client suspend/revoke propagation has an SLO.
- [ ] Offboarding does not leave registrations/grants active indefinitely.
- [ ] Tenant IDs are never reused for new owners.
- [ ] Positive introspection caches key by token fingerprint + trust context.
- [ ] Cache TTL never exceeds exp and revocation budget.
- [ ] Tenant/policy changes trigger invalidation/versioning.
- [ ] Never cache principals by sub or shared client_id.
- [ ] No stale caches beyond hard security TTL during AS outages.
- [ ] Bulkheads/rate limiters protect the AS from noisy neighbors.
- [ ] AS cluster quotas account for all RS replicas.
- [ ] DPoP/mTLS proofs are not bypassed on cache hits.

### 37.5. Tests, monitoring, and incident response

- [ ] Unit tests for Alpha client + Beta tenant mismatch.
- [ ] Tests for shared Client switching tenants and role limits.
- [ ] Tests for multi-AS client_id collisions.
- [ ] Tests for missing/expired/wrong audience/token class.
- [ ] Tests for real SecurityFilterChain and domain queries.
- [ ] Tests for revoke/suspend/rotation and cache propagation.
- [ ] Tests for AS timeouts, TLS errors, and inactive tokens.
- [ ] Tests for unique-token floods and per-AS isolation.
- [ ] Monitoring for tenant mismatches/denied outcomes.
- [ ] Logging/auditing free of raw credentials.
- [ ] Runbooks exist for credential compromise and tenant offboarding.
- [ ] Javadocs/Spring Security BOM checked against the deployed version.

## 38. Self-check questions and exercises

### 38.1. Conceptual questions

1. How does a Tenant differ from an OAuth Client?
2. Can one tenant have multiple Clients?
3. Can one Client serve multiple tenants?
4. Why isn't client_id tenant_id by default?
5. When is a per-tenant Client advantageous over a shared Client?
6. When should you consider a per-tenant AS/realm?
7. Why does multi-AS require namespacing client_id and sub by issuer?
8. How must an RS verify an opaque token per RFC 7662?
9. Does active=true guarantee a token works in every tenant?
10. Are client_id, scope, aud, exp, iss, and tenant_id standardized to the same level?
11. Is tenant_id in introspection mandatory per RFC 7662?
12. Which source is trustworthy for a client_id→tenant registry?
13. Why must tenant not be inferred from a client_id prefix?
14. What role does header X-Tenant-ID play, and what does it not prove?
15. How does the tenant in a URL differ from a verified tenant grant?
16. Why does a domain query by orderId alone risk BOLA?
17. How does querying by orderId and tenantId help?
18. Does Alpha's ROLE_TENANT_ADMIN apply to Beta?
19. Does a Client Credentials token necessarily represent an end-user?
20. Where must a Shared Client using Authorization Code+PKCE check membership?
21. Why doesn't PKCE replace tenant authorization?
22. When a user switches Alpha→Beta, can the Alpha token be kept?
23. Do token audience and tenant grant replace one another?
24. Why doesn't rotating a Client secret revoke existing access tokens?
25. Which layers must be updated when suspending a tenant?
26. Which bugs can caching by sub/client_id lead to?
27. How does cache TTL relative to exp differ from revocation lag?
28. Does an AS timeout make a token inactive? May a principal be granted?
29. What is wrong with per-tenant quotas based on unverified headers?
30. How does DPoP/mTLS sender binding differ from Client authentication?
31. How does token exchange support downstream audience restriction?
32. Which test proves Spring actually calls the custom introspector?
33. Why doesn't MockMvc opaqueToken() test real HTTP introspection?
34. Which fields should be audited during a cross-tenant token misuse incident?
35. Do tenant merges/splits automatically make old tokens apply to the new tenant?
36. Which measures prevent issuer/client namespace collisions?

### 38.2. Exercise: choosing a Client model

A SaaS has:

- 2,000 customer organizations.
- Each organization runs 1–5 batch integration workloads.
- One shared web application for users belonging to multiple organizations.
- Orders and Reports APIs with separate audiences.
- Business requirement to suspend each tenant independently.

Propose a Client model for **batch workloads** and the **web app**. Analyze credential isolation, onboarding cost, tenant switching, OAuth grants, AS issuance policies, aud/scope, revocation, and RS caching.

**Hint:** You can use per-tenant confidential Clients for batch integrations and a shared Client for web user flows; both paths must prove trusted tenant grants, and do not treat this as the only option.

### 38.3. Exercise: finding cross-tenant vulnerabilities

~~~java
@GetMapping("/tenants/{tenant}/orders/{orderId}")
Order read(@PathVariable String tenant,
           @PathVariable long orderId,
           Authentication auth) {

    if (auth.getAuthorities().stream().anyMatch(
            a -> a.getAuthority().equals("SCOPE_orders:read"))) {
        return repository.findById(orderId).orElseThrow();
    }
    throw new AccessDeniedException("No scope");
}
~~~

Identify:

- No comparison of trusted token tenant against requested tenant.
- No check of row tenant.
- No check of actor ownership.
- No domain-level Client/tenant binding policy applied.
- Relies solely on scope to access any order.

Rewrite the query using **verified tenant context + order ID** and add an actor-based authorization policy.

### 38.4. Exercise: Client compromise

alpha-sync's secret is leaked at 10:00; token TTL is 15 minutes; RS introspection cache is 30 seconds. Trace the timeline:

1. When is the old secret blocked from obtaining new tokens?
2. Which existing tokens must be revoked?
3. How long can the cache still pass revoked tokens, and under what conditions?
4. Are separate tenant-status checks needed for exports/admin?
5. Does Beta's integration need to be impacted?

Do not answer “rotating the secret is enough”; distinguish the three lifecycles: **Client credential, access token, verified cache**.

### 38.5. Exercise: designing a test matrix

Create Alpha/Beta/Unknown fixtures, including:

~~~text
client alpha-sync:
  tenant alpha, scope orders:read

client beta-sync:
  tenant beta, scope orders:read orders:write

shared saas-web user-42:
  token A tenant alpha, scope orders:write
  token B tenant beta, scope reports:read
~~~

Run tests for Client/tenant mismatch, wrong audience, inactive, exp, missing metadata, wrong row tenant, missing role, AS outage, and cache isolation.

**Takeaway:** **An OAuth Client is not a tenant**, and **an opaque access token with active=true does not automatically grant access to every tenant**. In the Client-per-tenant model, the AS must issue grants and tokens per trusted Client registration/tenant owner; the RS uses introspection to verify client_id, custom tenant_id, audience, expiration, and scope, then checks **requested tenant and database object tenant** at the domain layer. With shared Clients, Client ID alone cannot distinguish tenants; verified user membership/token tenant grants are required. Tenant switching, secret rotation, revocation, caching, and multi-AS need separate policies. **Never trust header/URL tenants as permission proof, never cache principals by client_id/sub, and never synthesize fallback principals when the AS is unavailable.**

## Official documentation and references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth Clients, authorization grants, access tokens, and Client Credentials.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, client_id, scope, aud, exp, iss, sub, and caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credentials and protected resource errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding code to the Client that initiated the flow.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591): registration metadata/protocol; per-tenant policy is custom design.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT Client assertion profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target audience/resource restrictions.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated/act-as downstream tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS authentication and access-token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof validation and replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Spring introspection and authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): custom introspector contract.
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): standard HTTP introspection.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @EnableMethodSecurity and @PreAuthorize.
- [Spring Security — MockMvc OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization (BOLA) and access control.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege, object-level checks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): protecting secrets and metadata in logs.

**Version and scope note:** The Java/Spring Security examples describe a system using introspection with a **trusted AS**, where **client_id, tenant_id, aud, and exp** are required under the **RS's own contract**; this does not claim RFC 7662 mandates all such fields. Spring Security builders, claim conversions, error handling, and bean auto-configuration vary by version/BOM; check Javadocs, run unit/integration/AS tests, and review multi-tenant data authorization before production. This is a knowledge article written in **STEP 4**; specialized Content QA and cross-lesson synchronization belong to STEP 6 and are outside this scope.
