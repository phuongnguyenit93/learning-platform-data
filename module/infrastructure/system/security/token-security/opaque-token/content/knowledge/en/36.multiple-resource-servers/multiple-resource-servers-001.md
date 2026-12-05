# Multi-API Architecture

An enterprise application rarely has only a single API. A commerce system may separate **Orders API**, **Payments API**, **Inventory API**, and **Profile API** into services deployed, scaled, and governed differently. The same user may operate across all four, yet **an access token accepted at Orders does not automatically mean it is accepted at Payments**. If the APIs use **opaque access tokens**, each Resource Server (RS) needs to know which **Authorization Server (AS)** has authority to verify the token, which **audience** the token is intended for, what **scopes** it has, whether it is still valid or revoked, and whether the caller has permissions for the specific resource.

The lesson **“Multi-API Architecture”** belongs to the chapter **“Multiple Resource Servers”** of the module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The module's objective is to understand opaque access tokens in OAuth 2.0, compare them with JWTs, verify them using token introspection, and manage scopes, audiences, expiration, revocation, caching, and fault tolerance to design secure token authentication. This lesson presents the **overall architecture and trust contract** when multiple APIs use one or more ASs, especially **resource identification, access token separation, per-RS introspection, service-to-service delegation, confused deputy prevention, and multi-cluster operations**.

> **Foundational principle:** An RS must only accept an access token when **there is a trustworthy verification result**, the token **is intended for that RS itself**, the token has the **right permissions**, and the request passes **object/tenant controls**. `active:true` from the AS **does not replace** these checks. Never use an Orders bearer token as the default credential for Payments just because both APIs share the same Authorization Server.

**Example scope:** Spring Boot 3.x, Spring Security 6.5+, Java 17, and Servlet Resource Server; WebFlux/Spring Security 7.x have their own APIs and contexts, so check the deployed version. The `*.example.test` endpoints, IDs, and tokens in this lesson are **illustrative data**. Specific audience/scope/TTL/HTTP status policies can be customized by an organization, provided they comply with relevant OAuth2/RFC constraints.

## 1. What patterns does “Multi-API” take?

Do not confuse **multiple HTTP routes** with **multiple independent Resource Servers**.

| Pattern | Example | Verification boundary needed |
|---|---|---|
| **One RS, multiple routes** | `orders.example.test/api/orders` and `/api/returns` in the same service | The same authentication filter chain may suffice; routes still have different scope/object policies |
| **Multiple RSs sharing an AS** | Orders, Payments, Inventory sharing `auth.example.test` | Each RS needs its own audience and introspection caller permissions |
| **One API gateway, multiple RSs** | Gateway receives requests and routes to multiple backends | Gateway verification **does not by default replace** backend authentication/authorization |
| **Multiple ASs/issuers** | Customers and staff belong to two different IdPs | Each token must be bound to the right issuer/trust configuration |
| **One RS serving multiple tenants** | Orders API shares infrastructure with tenant-isolated data | Tenant binding + object-level authorization alongside audience |
| **Service-to-service chain** | Client → Orders → Payments → Inventory | Delegation/token exchange; do not automatically relay Bearer AT |
| **Multiple regions/clusters** | Orders in VN and SG, Payments in EU | Consistency, revocation, clock, cache, and AS availability |

**The number of containers is not the number of Resource Servers.** Five replicas of Orders may represent the same resource identifier/policy; conversely, a monolith with multiple separated security modules may model multiple logical resources if the AS/RS contract requires it.

## 2. Reference architecture: one AS, multiple APIs

```mermaid
flowchart LR
    U[Người dùng / OAuth Client]
    AS[Authorization Server]
    G[API Gateway]
    O[Orders Resource Server]
    P[Payments Resource Server]
    I[Inventory Resource Server]
    T[(Token and Grant Store)]
    OD[(Orders DB)]
    PD[(Payments DB)]
    ID[(Inventory DB)]
    U -->|Authorization flow / token request| AS
    AS --> T
    U -->|AT_orders| G
    G --> O
    U -->|AT_payments| G
    G --> P
    U -->|AT_inventory| G
    G --> I
    O -->|Introspection with orders-rs credential| AS
    P -->|Introspection with payments-rs credential| AS
    I -->|Introspection with inventory-rs credential| AS
    O --> OD
    P --> PD
    I --> ID
```

**The arrows `AT_orders`, `AT_payments`, and `AT_inventory` are distinct opaque access tokens illustrated to represent audience-bound tokens.** An OAuth client can request tokens per resource according to AS policy; not every authorization server/flow supports the same set of parameters by default.

### 2.1. Four roles and trust boundaries

- **OAuth Client:** the web/mobile/service application authorized to request and present an AT; it is not an RS.
- **Authorization Server:** authenticates/authorizes clients/grants, issues and manages tokens, and provides introspection/revocation.
- **Resource Server:** protects data/actions, validates tokens, and makes local authorization decisions.
- **API Gateway:** terminates TLS/routes/rate-limits and may authenticate; **it does not automatically become the source of truth for all scopes/audiences/tenants**.

**Do not give the RS's introspection client secret to browser/mobile OAuth clients.** The client carries the access token to call the API; the RS uses **its own credential** to ask the AS about that access token.

## 3. Designing identifiers for each API

Before configuring code, agree on the **resource identifier** and **audience**. RFC 8707 defines the `resource` parameter that an OAuth client can use when requesting a token; this parameter takes an **absolute URI**, contains no fragment, and should generally represent the most specific API base URI appropriate for the policy.

Example contract:

| API | Resource indicator (RFC 8707) | Audience in introspection (example) | Scope |
|---|---|---|---|
| Orders | `https://api.example.test/orders` | `https://api.example.test/orders` | `orders:read`, `orders:write` |
| Payments | `https://api.example.test/payments` | `https://api.example.test/payments` | `payments:read`, `payments:charge`, `payments:refund` |
| Inventory | `https://api.example.test/inventory` | `https://api.example.test/inventory` | `inventory:read`, `inventory:reserve` |
| Profile | `https://api.example.test/profile` | `https://api.example.test/profile` | `profile:read`, `profile:update` |

**`resource` and `aud` do not have to be verbatim identical:** RFC 8707 allows the AS to map a resource URI to a different abstract/general identifier. What is mandatory in practice is that the **AS–RS have explicitly agreed on the mapping**, and the RS checks the **exact assigned audience**, rather than deriving a mapping on its own from the request URL prefix.

### 3.1. Stable identifier conventions

Choose an identifier that:

1. Is meaningful for the **resource**, not representing the OAuth client.
2. Is stable across pod/instance/IP/blue-green deployments.
3. Is sufficiently distinct across permission domains, such as Orders and Payments.
4. Is known to the AS and constrained at token issuance.
5. Has a version/migration plan if the URI or owning service needs to change.
6. Has a tenant-specific resource URI policy if cross-tenant risk requires it.

**Do not use internal DNS names that can change per pod** as the audience unless there is an agreed mapping mechanism. `aud` is a security identifier, not merely a display route string.

### 3.2. Each API can have multiple routes but one audience

```text
Resource audience: https://api.example.test/orders

GET    /orders/v1/orders/123       requires orders:read
POST   /orders/v1/orders           requires orders:write
POST   /orders/v1/orders/123/cancel
                                  requires orders:cancel
```

Audience identifies **which API** may receive the AT; scope identifies **which actions** the token is permitted to perform. Object authorization determines **which order** the caller is allowed to operate on.

## 4. RFC 8707: client requests a token for a target resource

With a token endpoint supporting Resource Indicators, a client can send:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT-CREDENTIAL-FOR-TOKEN-ENDPOINT>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Fapi.example.test%2Forders&scope=orders%3Aread
```

The AS only issues a token if the **client/grant/policy** allows the resource and scope. Requesting a `resource` parameter **does not force the AS to issue a token for an arbitrary URI**.

### 4.1. User-facing authorization code flow

In the Authorization Code flow, the client can specify `resource` when starting authorization (if supported by the AS), and when exchanging the authorization code for a token according to RFC 8707/AS rules. If there is a refresh token, requesting a new token for another resource is also bound to the **approved grant/policy**; do not use a refresh token to expand permissions beyond the original scope.

### 4.2. `invalid_target` is not `invalid_token`

RFC 8707 specifies `invalid_target` for requested resource(s) that are missing/malformed/unknown or an unacceptable resource–scope combination. This is an error **when requesting a token**, different from:

- `invalid_token`: the RS rejects the presented bearer access token.
- `insufficient_scope`: the AT is verified but lacks permission to access the endpoint.
- `active:false`: the AS does not confirm the token is active during introspection.

### 4.3. Requesting multiple `resource` values

RFC 8707 allows multiple `resource` values in a token request, but **encourages a single resource when possible**. Allowing the AS to issue multi-audience tokens increases trust coupling between RSs and the risk of one RS using the token to call another RS.

```http
POST /oauth2/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&resource=https%3A%2F%2Fapi.example.test%2Forders&resource=https%3A%2F%2Fapi.example.test%2Fpayments
```

The request snippet above illustrates repeated parameters; not every AS allows this, and the AS may reject it by policy. **Do not design a default of “one token for all APIs” simply because the RFC allows specifying multiple resources.**

## 5. Two main choices: separate token per API or multi-audience token?

### 5.1. Separate token per audience — usually preferred

```text
AT_O:
  aud = https://api.example.test/orders
  scope = orders:read

AT_P:
  aud = https://api.example.test/payments
  scope = payments:charge

AT_I:
  aud = https://api.example.test/inventory
  scope = inventory:read
```

With each token:

- The AS manages specific grants, TTLs, clients, and revocation policies.
- Each RS receives only its own audience.
- A token leaked at Orders **does not automatically work at Payments**.
- Payments scopes/permissions do not appear at Orders unless the AS contract has a clear reason.
- Telemetry/revocation can be cleanly separated per resource.

### 5.2. One token with multiple audiences — only with a strong justification

```text
AT_SHARED:
  aud = [
    https://api.example.test/orders,
    https://api.example.test/payments
  ]
  scope = orders:read payments:charge
```

If the token is a **bearer** token, **any RS holding the AT_SHARED string** can present it to the other RS (unless there is a sender constraint or additional controls). RFC 8707 explicitly warns that resources can use multi-audience tokens against one another, which requires a **high level of trust between the parties**.

| Criterion | Separate token per API | Multi-audience token |
|---|---|---|
| Blast radius when AT leaks | Usually limited to the API with the matching audience | Can expand across multiple APIs |
| Least privilege | Easy to separate scopes | Requires tight policy to avoid accumulating excessive permissions |
| Client token management | Multiple corresponding ATs/grants | Fewer ATs |
| Cross-service delegation | Needs proper token exchange/service token | Easy to relay, but risks confused deputy |
| Revocation | Can target individual ATs/resources | Revoking shared AT affects all audiences |
| Cache/RS policy | Clearly separated by audience | Must handle multi-audience consistently |
| Default recommendation | **Suitable for most systems with separate security boundaries** | Only for RSs **genuinely in the same trust domain** |

**Do not use “fewer tokens” as a sufficient reason to accept multi-audience tokens.** The cost of storing/issuing ATs is a technical factor; the risk of replay against higher-privilege APIs is a security factor.

## 6. Opaque tokens do not let the RS read the audience from the token string itself

A typical opaque AT might look like:

```text
Authorization: Bearer DUMMY_RANDOM_OPAQUE_AT_FOR_ORDERS
```

This is a **credential**, not JSON/JWT claims. The RS must use **trusted introspection** or backing-store validation managed by the AS.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=DUMMY_RANDOM_OPAQUE_AT_FOR_ORDERS&token_type_hint=access_token
```

The AS might return:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "token_type": "Bearer",
  "exp": 1893456000
}
```

**`active:true` is not enough**: Orders still needs to check `aud` and `scope`; after that it must check that `order-123` belongs to the authorized customer/tenant. The timestamps and IDs above are illustrative only.

### 6.1. The AS may return `active:false` per RS

Under RFC 7662, an RS that authenticates to the introspection endpoint but **is not authorized to introspect that specific token** must receive `200 {"active":false}`. The AS may also restrict metadata/`scope` returned for each protected resource.

| Introspection caller | Token sent | Illustrative AS response |
|---|---|---|
| `orders-rs` | `AT_O` | `active:true`, Orders scopes, Orders audience |
| `payments-rs` | `AT_O` | `active:false` if the AS forbids Payments from knowing about Orders tokens |
| `payments-rs` | `AT_P` | `active:true`, Payments scopes, Payments audience |
| `orders-rs` | `AT_P` | `active:false` if the AS forbids Orders from knowing about Payments tokens |

**This is an implementable AS policy**, not something every AS returns `active:false` for by default when the audience mismatches. If the AS returns `active:true` with `aud=payments` to the Orders caller, **Orders must still reject the mismatched audience on its own**.

### 6.2. AS introspection 401 differs from `active:false`

HTTP `401` from AS introspection usually indicates the **RS caller credential** was rejected; it does not mean the user's access token has expired. HTTP `429`/timeout/5xx means the AS failed to provide a fresh trustworthy result, and must not be converted into `active:false` or `active:true`.

## 7. Shared scope names do not mean shared permissions

Across multiple APIs, scopes should be namespaced or follow a clear naming convention to avoid confusion:

```text
orders:read
orders:write
orders:cancel

payments:read
payments:charge
payments:refund

inventory:read
inventory:reserve
```

Do not use generic scope names like `read` or `admin` across multiple trust domains unless there is a unified meaning and explicit AS audience restrictions. Also, there is no implicit relationship `orders:write` ⇒ `orders:read`, or `payments:read-all` ⇒ `payments:read`.

### 7.1. Authorization = audience + scope + object/tenant permission

```text
allow(request) =
    token_verified_active
    AND token_audience_contains(this_resource_identifier)
    AND token_scope_satisfies(route_policy)
    AND caller_authorized_for_target_object
    AND sender_binding_satisfied_if_required
```

**Logical order matters:** scopes received from the AS are only trustworthy after successful introspection; object authorization must rely on the verified subject/tenant and business data.

### 7.2. A role in Orders is not a role in Payments

Do not automatically map `ROLE_ADMIN` from Orders into Payments. If the AS issues custom `permissions`, scope/resource binding and a separate allowlist mapping per RS are required. Identical permission names in two domains do not grant cross-domain access.

## 8. Each RS needs its own identity and introspection permissions

A shared AS can configure:

| RS identity / client credentials | Allowed to introspect | Metadata that should be visible |
|---|---|---|
| `orders-rs` | Access tokens for Orders per AS policy | `sub`, `orders:*` scopes, `aud`, `exp`, and required tenant |
| `payments-rs` | Access tokens for Payments | `sub`/`client_id`, payment scopes, `aud`, `exp`, `cnf` if used |
| `inventory-rs` | Access tokens for Inventory | Inventory scopes/`aud`/expiration |

### 8.1. Why not share one introspection secret across all APIs?

- A compromised RS could use the shared secret to query broader metadata than intended.
- Difficult to rotate individually when one RS has an incident; changing a shared secret can break authentication for all APIs.
- Audits cannot distinguish which service performed introspection.
- Per-caller rate limiting cannot isolate a spamming RS.
- The AS cannot easily enforce least privilege per resource.

**Separating introspection caller credentials is a defensive measure.** If an organization currently uses a shared technical client for legacy reasons, there must be a migration plan, additional mTLS/client identity, a minimal metadata policy, and safe revocation/rotation capability.

### 8.2. Introspection caller is not the same as the OAuth user

In the request from Orders to the AS:

```text
HTTP Basic client_id = orders-rs
form token           = user's AT_O
```

**`orders-rs` is the service performing introspection**, whereas the user/client associated with `AT_O` is in the verified metadata. Do not treat the RS caller's `client_id` as the user identity in business APIs. The AS checks both caller identity **and** permission to query that token.

## 9. Sequence diagram: client calls two APIs with two access tokens

```mermaid
sequenceDiagram
    autonumber
    participant U as OAuth Client
    participant AS as Authorization Server
    participant O as Orders API
    participant P as Payments API
    U->>AS: Xin AT cho resource Orders + orders:read
    AS-->>U: opaque AT_O
    U->>AS: Xin AT cho resource Payments + payments:read
    AS-->>U: opaque AT_P
    U->>O: GET /orders/123, Bearer AT_O
    O->>AS: introspect AT_O (orders-rs credential)
    AS-->>O: active=true, aud=orders, scope=orders:read
    O->>O: Kiểm tra aud, scope, owner/tenant
    O-->>U: Order summary
    U->>P: GET /payments/987, Bearer AT_P
    P->>AS: introspect AT_P (payments-rs credential)
    AS-->>P: active=true, aud=payments, scope=payments:read
    P->>P: Kiểm tra aud, scope, owner/tenant
    P-->>U: Payment summary
```

**Do not assume the AS always issues a brand-new access token for every token request**: RFCs/profiles may have token reuse mechanisms, grant-specific policies, and caching. The illustrative diagram assumes the AS has issued **two distinct audience-bound ATs** to separate resources.

### 9.1. Negative scenario: using AT_O at Payments

```mermaid
sequenceDiagram
    participant U as Client
    participant P as Payments Resource Server
    participant AS as Authorization Server
    U->>P: POST /payments/charge + Bearer AT_O
    P->>AS: introspect AT_O (payments-rs credential)
    alt AS hạn chế token theo caller
        AS-->>P: active=false
    else AS trả metadata token active
        AS-->>P: active=true, aud=orders, scope=orders:read
    end
    P->>P: Không có token hợp lệ cho audience Payments
    P-->>U: Reject (không charge)
```

The AS and RS may **reject at different layers**, but the security outcome must be the same: **do not execute the charge**. Do not use `client_id=storefront-web` or `sub=customer-123` in place of audience validation.

## 10. Should a shared Gateway verify tokens on behalf of all APIs?

A common architecture:

```mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G -->|/orders| O[Orders RS]
    G -->|/payments| P[Payments RS]
    G -->|/inventory| I[Inventory RS]
    G -.->|optional introspection| AS[Authorization Server]
    O -.->|own validation| AS
    P -.->|own validation| AS
    I -.->|own validation| AS
```

### 10.1. Pattern A: verification at each RS (auditable default model)

- The Gateway performs TLS termination, routing, HTTP rate limiting, and WAF.
- Each RS receives the access token and calls the AS/introspection or verified cache in its own right context.
- Each RS checks its own audience/scope/object policy.
- A misconfiguration at the Gateway does not automatically cause backends to accept arbitrary requests.

**Tradeoff:** Introspection may be duplicated when a request traverses multiple layers; caching/coordination is needed while preserving trust boundaries.

### 10.2. Pattern B: Gateway as a centralized enforcement point

The Gateway verifies the token and forwards a **verified identity context** to the backend. This pattern can be valid when:

1. Backends **only accept traffic from the trusted Gateway** (mTLS, network policy, identity-aware proxy).
2. The Gateway enforces a policy **for the specific target resource**, rather than validating a generic audience once for all routes.
3. Claims/identity from the Gateway to the backend are **integrity-protected** against spoofing/replay.
4. The backend still enforces **object/tenant and business action authorization**.
5. Backends **cannot be called directly** or have an independent way to verify the token/context if bypassed.
6. The Gateway does not let clients send forged headers like `X-User-Id`/`X-Scope` and trust them as verified claims.

**Do not use an `X-Authenticated-User: customer-123` header as the sole security mechanism if clients can set this header themselves.** The Gateway must strip/overwrite client-supplied headers, and the backend must ensure the source is an authenticated gateway. Consider signed/short-lived assertions or service-authenticated contexts according to the threat model.

### 10.3. Pattern C: both Gateway and RS verify

Two layers of audience/scope checking can increase defense in depth but increase AS calls. If the Gateway validates a token for Orders and the RS also introspects the same token:

- Latency and AS load may increase.
- The Gateway's cache does not automatically provide valid results for Payments.
- You must define **what each layer protects** and measure remote-call amplification.
- All layers must agree on clock/exp/revocation SLOs.

**Do not retain raw bearer tokens in gateway logs or traces.** The Gateway is a point capable of seeing tokens for all APIs, so the concentration risk for data/credentials is very high.

## 11. Orders calling Payments: do not automatically forward `Authorization`

This is a scenario prone to **confused deputy**. The client calls Orders with `AT_O`; Orders needs to execute a payment through Payments.

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant O as Orders API
    participant AS as Authorization Server
    participant P as Payments API
    U->>O: POST /orders, Bearer AT_O
    O->>AS: introspect AT_O as orders-rs
    AS-->>O: active=true, aud=orders, scope=orders:write
    O->>O: Validate cart/tenant/owner
    Note over O: Cần gọi Payments, không relay AT_O
    O->>AS: Xin credential/token cho Payments theo policy
    AS-->>O: AT_P_for_orders, aud=payments
    O->>P: POST /payments, Bearer AT_P_for_orders
    P->>AS: introspect AT_P_for_orders as payments-rs
    AS-->>P: active=true, aud=payments, scope=payments:charge
    P->>P: Authorization + idempotency / fraud policy
    P-->>O: Payment result
    O-->>U: Order confirmation
```

**`AT_P_for_orders` must be issued by the AS through a supported flow with an appropriate policy.** Orders is not allowed to arbitrarily call the token endpoint to ask for `payments:charge`. In service-to-service environments, the AS may issue a token via `client_credentials` for a service account; if genuinely acting **on behalf of the user**, a delegation/token exchange mechanism with consent/actor semantics under a supported profile is needed.

### 11.1. Why not forward AT_O?

If `AT_O` has the Orders audience, Payments must reject it. If Payments still accepts it, there is usually one of these flaws:

- Payments **does not validate audience**.
- The AS issues overly broad multi-audience tokens.
- The Gateway/RS accepts the token because `sub`/client ID is valid even though the resource is wrong.
- The backend trusts identity headers from an untrusted service.

**Forwarding a bearer token is not delegation.** A service holding an access token can replay the credential; it does not inherently have authorization to perform sensitive actions at another service.

### 11.2. A separate service token or an on-behalf-of token?

| Scenario | Design approach |
|---|---|
| Orders calls Inventory to check stock on behalf of the service itself | Use a `client_credentials` token with `aud=inventory` and `inventory:read` |
| Orders calls Payments to charge with user-related authorization | Use an AS-permitted grant/delegation or token exchange binding actor/subject/resource/consent |
| Scheduled reconciliation running without a user request | Workload identity/service credential; do not borrow an old user access token |
| Payments callback to Orders | Use a separate sender-authenticated callback/service identity; do not recycle client ATs |

Do not replace the user identity with Orders' `client_id` to “impersonate the user” if the payment policy requires user consent, MFA/step-up, or transaction approval.

## 12. RFC 8693: Token Exchange for downstream APIs

**OAuth 2.0 Token Exchange (RFC 8693)** defines the `urn:ietf:params:oauth:grant-type:token-exchange` grant type so a client can present a **subject token** and request another token suited to the target resource/audience and AS policy. This is a common option for **on-behalf-of/delegation** in multi-API architectures.

### 12.1. Illustrative request

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS-SERVICE-CLIENT-CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&
subject_token=<OPAQUE_AT_O>&
subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
resource=https%3A%2F%2Fapi.example.test%2Fpayments&
scope=payments%3Acharge&
requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
```

**Line breaks in the form body are for readability; the actual HTTP request must be properly encoded**. The example assumes the AS supports token exchange and the Orders client is permitted to request a delegated token. The AS may reject with `invalid_target`, `invalid_scope`, or other OAuth errors according to policy.

### 12.2. Token exchange does not mean “re-issuing full permissions”

The AS must verify:

- The subject token is still valid and permitted for exchange.
- The Orders workload/caller is allowed to request the Payments resource.
- The requested scope/actor/subject is valid under the delegation policy.
- Grant, user consent, transaction context, and risk controls as required.
- Target Payments audience and short TTL, plus sender binding if needed.
- Do not carry Orders scopes over to Payments merely because names look similar.

**Token exchange does not guarantee every AS implements the same delegation semantics.** RFC 8693 is a framework; an explicit contract is needed for `act` (actor), `sub` (subject), permission narrowing, downstream caching, and auditing. Do not assume an `act` claim is always returned by opaque introspection; AS-profile extensions may be required.

### 12.3. AS returns a delegated token

```json
{
  "access_token": "DUMMY_OPAQUE_AT_FOR_PAYMENTS",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "payments:charge"
}
```

In this example the token is **opaque** and Payments discovers its permissions via introspection. Do not treat `issued_token_type` as proof of audience; **Payments must still validate `aud` from a verified source**.

## 13. Audience must be checked at the RS itself

This is the most important invariant in a multi-API model.

```text
Orders resource identifier   = https://api.example.test/orders
Payments resource identifier = https://api.example.test/payments

AT_P:
    active = true
    aud = https://api.example.test/payments
    scope = payments:charge

Orders receives AT_P:
    active = true
    aud != Orders
    => REJECT
```

### 13.1. Do not use `scope` in place of `aud`

A token with `scope=orders:read` but `aud=payments` **must not be considered valid at Orders**. The AS might use generic scopes or non-namespaced scope names; audience is an **independent boundary**.

### 13.2. Do not compare audience by substring

Wrong:

```java
String.valueOf(principal.getAttribute("aud")).contains("orders");
```

This function can mistake `https://attacker.example.test/orders-copy` or `orders-backup` for Orders. You must use **exact canonical identifier match** or membership check against the collection returned by the AS per contract.

### 13.3. Do not infer from `Host`/`X-Forwarded-Host`

In gateway architectures, the HTTP request `Host` can be rewritten, and `X-Forwarded-Host` can be self-asserted by an attacker if the proxy does not strip it. **Audience policy must not be constructed from untrusted request input**. Configure a fixed expected audience per logical resource or select from a hardcoded registry bound to the protected route.

## 14. Spring Security: Orders Resource Server checks audience

With **Spring Boot 3.x / Spring Security 6.5+**, each RS can run as a separate Spring Boot application and configure its own introspection client identity.

### 14.1. `application.yml` for Orders

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}

app:
  security:
    expected-audience: https://api.example.test/orders
```

**Do not commit real secrets** and do not share `ORDERS_INTROSPECTION_CLIENT_SECRET` with Payments/Inventory. The AS must restrict introspection caller identity/permissions, not merely verify a valid secret.

### 14.2. `OpaqueTokenIntrospector` Decorator

```java
package com.example.orders.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceBoundOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceBoundOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Trusted introspection MUST execute before any success is returned.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Object audiences = verified.getAttribute("aud");
        boolean allowed = expectedAudience.equals(audiences)
            || (audiences instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!allowed) {
            // Không ghi raw bearer token hoặc metadata nhạy cảm vào lỗi.
            throw new BadOpaqueTokenException("invalid_token");
        }
        return verified;
    }
}
```

**Why delegate first?** `aud` is only trustworthy after the AS has verified the token. **If a token has `active:false`, the delegate must not return a principal**; the decorator must not catch and swallow the exception.

### 14.3. Registering the introspector in Orders

```java
package com.example.orders.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OrdersIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector introspectorForOrders(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(uri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new AudienceBoundOpaqueTokenIntrospector(
            delegate, expectedAudience);
    }
}
```

In Spring Boot, a custom `OpaqueTokenIntrospector` bean can replace the auto-configured bean. You must **construct a verified delegate yourself**; do not return a `DefaultOAuth2AuthenticatedPrincipal` from raw input. The `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` builder is available starting in Spring Security 6.5; if using 6.0–6.4, use the API appropriate for that version. Do not mix Spring Security JARs/BOMs when upgrading.

### 14.4. SecurityFilterChain for Orders

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurity {

    @Bean
    SecurityFilterChain ordersSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**The audience guard runs inside the introspector; scope policy runs in route authorization.** `OAuth2AuthenticatedPrincipal` and `BearerTokenAuthentication` do not by themselves guarantee the user is allowed to read a **specific order**: the service/domain layer must still check `ownerId`, `tenantId`, order status, and business permissions.

**HTTP design note:** The example does not define CSRF/CORS/session policies. A pure stateless Bearer API that does not use cookie-based authentication can use `SessionCreationPolicy.STATELESS` and a reviewed CSRF policy; do not blindly disable CSRF when the application still has cookie/session/browser-authenticated flows.

## 15. Payments and Inventory use similar configuration, without sharing beans

For independently deployed Spring Boot applications, keep the same `AudienceBoundOpaqueTokenIntrospector` class (a reviewed reusable library) but inject **separate configuration**:

| Field | Orders RS | Payments RS | Inventory RS |
|---|---|---|---|
| `expectedAudience` | `https://api.example.test/orders` | `https://api.example.test/payments` | `https://api.example.test/inventory` |
| `client-id` | `orders-rs` | `payments-rs` | `inventory-rs` |
| `client-secret` | Orders secret | Payments secret | Inventory secret |
| `scope prefix` | `orders:*` | `payments:*` | `inventory:*` |
| Example sensitivity | Read/write orders | Charges/refunds | Stock reservations |

**Using a common class does not mean sharing one bean or one secret across all three applications.** Configuration values must be injected by separate deployment/secret managers.

### 15.1. A monolith containing multiple logical APIs

If **one Spring Boot process** serves `/orders/**` and `/payments/**` with **different audiences/credentials**, do not configure a single global introspector accepting all audiences. Use **multiple `SecurityFilterChain`s with `securityMatcher` and `@Order`**, each chain having its own introspector/expected audience.

```java
package com.example.gatewayapi.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class LogicalResourcesSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain ordersChain(
            HttpSecurity http,
            @Qualifier("ordersIntrospector")
            OpaqueTokenIntrospector ordersIntrospector) throws Exception {
        return http
            .securityMatcher("/orders/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasAuthority("SCOPE_orders:read"))
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque ->
                    opaque.introspector(ordersIntrospector)))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain paymentsChain(
            HttpSecurity http,
            @Qualifier("paymentsIntrospector")
            OpaqueTokenIntrospector paymentsIntrospector) throws Exception {
        return http
            .securityMatcher("/payments/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasAuthority("SCOPE_payments:read"))
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque ->
                    opaque.introspector(paymentsIntrospector)))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

**This is an example of filter chain layout, not a final policy system.** You must provide **two named beans** `ordersIntrospector` and `paymentsIntrospector` (each containing its own verified delegate, expected audience, and introspection credential) matching the `@Qualifier`s above; without them, the application cannot start. The two blanket `hasAuthority(...)` rules are only to illustrate audience separation: in production, map each HTTP method/route to the proper scopes and enforce object permissions.

**Do not declare both the standalone Orders security chain from section 14 and the multi-chain from section 15 in the same Spring context**; they are alternative topologies.

## 16. Where is issuer validation needed when there are multiple ASs?

`aud` answers “which resource the token is for”; `iss` answers “which authority issued the token” when metadata/profile provides it. In a multi-AS system, do not accept tokens from any endpoint specified by the client.

```text
Trusted AS A = https://auth.customer.example.test
Trusted AS B = https://auth.staff.example.test

Orders RS supports both only if explicitly configured.
Token from unknown AS C => REJECT.
```

An opaque token does not have a trusted `iss` header for the RS to route on before verification. **Do not decode raw tokens to pick an endpoint**. Trustworthy strategies:

1. Use **infrastructure-authenticated and tightly locked resource/tenant routing** to select the AS.
2. Have a trusted **AS broker/central introspection endpoint** responsible for routing and verifying token origin.
3. If you must try multiple trusted ASs, explicitly bound endpoints/quotas/attempts and avoid arbitrarily probing tokens across many issuers (privacy, DoS, confused issuer); verify issuer/source metadata after verification.

### 16.1. Do not accept `iss` solely from an untrusted HTTP header

Wrong:

```text
POST /orders/123
Authorization: Bearer AT1
X-Issuer: https://some-host-attacker.example
RS introspects at X-Issuer
```

This is an SSRF and token disclosure risk: the RS could send the **raw bearer access token** to an attacker-owned URL. Only call allowlisted AS URLs from trusted configuration/registries.

## 17. Multiple tenants on the same API: audience and tenant must work together

An RS may serve multiple organizations:

```text
Orders API:
  /tenants/blue/orders/123
  /tenants/red/orders/456

Token:
  aud       = https://api.example.test/orders
  sub       = customer-123
  tenant_id = blue
  scope     = orders:read
```

**A token with the right Orders audience is not necessarily allowed to read tenant Red data.** There are two common binding styles:

1. **Shared audience + tenant claim/authorization:** `aud=orders`, token metadata carries `tenant_id`/grant, and business policy protects the object.
2. **Per-tenant/resource audience:** `aud=https://api.example.test/tenants/blue/orders` if the AS/RS designed tenant-specific resource indicators.

RFC 8707 notes that for resources containing tenant data, a sufficiently specific resource URI can help prevent tokens from being used for the wrong tenant. However, **merely adding the tenant to the audience does not replace object permission checks**. Which approach to choose depends on the multi-tenant threat model, tenant count, URI stability, and AS policy.

### 17.1. Tenant from the token must come from a trusted source

Do not accept:

```text
X-Tenant-Id: red
Authorization: Bearer AT_blue
=> cho truy cập Red vì header ghi red
```

If the client sends a tenant ID in a URL/header to select data, the RS must match it against the **AS-verified tenant membership/grant** and object policy; never take a client-supplied value in place of the verified tenant.

### 17.2. Subject collisions across ASs/tenants

Two systems may both have `sub=123` representing two different people. Auditing/authorization should identify subjects by **issuer + tenant + subject**, per contract; do not maintain a global cache keyed solely by `sub`.

### 17.3. Switching tenants does not mean keeping the same token

A user switches from tenant Blue to Red in the UI. The client cannot take `AT_blue` and merely change `X-Tenant`; it needs the corresponding token/grant or an AS policy allowing tenant Red, along with RS checks. If the AS supports token exchange or a new token for the tenant, scope and audience must be re-established.

## 18. Introspection cache must not be blindly shared across RSs

Opaque introspection allows an RS to cache responses for a limited time to reduce latency and AS load, but caching creates a **revocation window** and **cross-resource confusion** risks.

### 18.1. Anti-pattern when using shared Redis

```text
Redis shared key = SHA256(raw_access_token)

Orders introspects AT1:
  AS (orders-rs caller) -> active=true, scope=orders:read, aud=orders
  Redis[hash(AT1)] = principal_orders

Payments receives AT1:
  Redis[hash(AT1)] -> principal_orders
  BAD: payment code checks only authenticated=true
```

**Two compounding mistakes:**

- The cache does not bind **caller/issuer/resource/policy context**.
- Payments fails to check its own audience and scopes.

### 18.2. Context-aware cache key

```text
verified_cache_namespace =
  trusted_AS_id
  + introspection_caller_id
  + expected_resource_audience
  + tenant/policy_version_when_required
  + HMAC_k("opaque-introspection:v1:" || raw_token)
```

This is a **conceptual diagram**, not a literal Redis key format. The HMAC key must be managed separately with domain separation and rotation; never store raw bearer tokens as Redis keys or in logs. If the AS returns different metadata per caller, the **introspection caller identity must also be part of the cache context**.

### 18.3. What can be cached?

| Item | Condition |
|---|---|
| **Verified introspection result** | Active verified by the AS, exp/audience/policy valid, proper TTL |
| **Mapped principal/authorities** | Only when bound to issuer/resource/policy version and keeping minimal data |
| **Negative `active:false`** | Very short TTL if policy permits; avoid rejecting newly issued tokens due to replica lag |
| **Raw access token** | Do not store as keys/logs; if required in protected memory, bound lifetime and access permissions |
| **Intact OAuth Authentication object** | Should not be persisted long-term as it may contain credentials and PII |
| **DPoP proof or mTLS certificate validation verdict** | Do not treat cached token metadata as a valid proof for a new request |

### 18.4. TTL must not exceed expiration

```text
positive_ttl = min(configured_ttl, max(0, token_exp - now))
```

For example, if the token has 2 seconds left and the cache policy is 10 seconds → **cache for at most 2 seconds**. RFC 7662 explicitly states that when the response includes `exp`, **do not cache beyond `exp`**. For tokens without `exp`, do not cache indefinitely by default; consider requiring the AS to provide expiration per RS contract or configure a very short TTL by policy.

### 18.5. Scope/audience may differ per RS caller

Under RFC 7662, the AS can restrict metadata per RS—for example, Orders sees only `orders:read` and Payments sees only `payments:charge` if a token is multi-audience. A shared cache returning full metadata to all RSs can expose unnecessary permissions/data. **Do not cache and forward all claims of a token system-wide**, even when the token is active.

## 19. Revocation in a multi-API system

The AS can revoke:

- **A specific access token**.
- **A refresh token/grant family** per policy.
- **All grants for a client/user**.
- **An entire session/device or security epoch** during an incident.
- **An RS introspection caller credential** when the service secret itself is compromised.

Do not confuse **revoking a bearer token** with **revoking introspection caller permissions**. If the `payments-rs` secret is leaked, the AS needs to rotate/revoke that secret without necessarily logging out all Orders users.

### 19.1. Which APIs does single-token revocation affect?

```text
AT_O revoked -> Orders phải chặn AT_O sau freshness bound
AT_P vẫn active -> Payments có thể tiếp tục nếu AS policy không revoke grant chung
```

If a multi-audience `AT_SHARED` is used, revoking it can affect **all** resources that accept that token; clients will need new tokens per grant/policy. Designing separate tokens reduces the blast radius when handling incidents.

### 19.2. Revoke-to-denial windows differ across RSs

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant O as Orders Cache
    participant P as Payments Cache
    participant I as Inventory Cache
    Note over AS: t0: revoke shared AT
    AS-->>O: Cache invalidation/event nếu có
    AS-->>P: Cache invalidation/event nếu có
    AS-->>I: Cache invalidation/event nếu có
    Note over O: TTL Orders = 3s
    Note over P: TTL Payments = 0s
    Note over I: TTL Inventory = 10s
    O->>AS: Introspect sau TTL / invalidation
    AS-->>O: active=false
    P->>AS: Introspect request tiếp
    AS-->>P: active=false
    I->>AS: Introspect sau TTL / invalidation
    AS-->>I: active=false
```

This is an **illustrative scenario**: different TTLs cause RSs to deny at different times if there is no invalidation. You must define a **revocation-to-denial SLO per API and for the whole system**.

### 19.3. Do not “serve stale” during an AS outage

A cached `active:true` past its TTL does not become valid merely because the AS returns 503/timeout. When verification from a trusted source is unavailable, **fail closed**. For high-privilege Payments, you may reduce positive TTL and require token state checks close to the action time, accepting the latency/availability tradeoff.

## 20. Different regions/clusters: consistency and AS outages

RSs often run multi-region for availability, while the token/grant store may experience replica lag or eventual consistency:

```text
AS region A: revoke AT1 at t0
AS region B: chưa nhận revocation tại t0 + delta
Orders RS region B: introspect qua AS-B
AS-B có thể tạm trả active=true nếu replication lag
```

**There is no universal formula guaranteeing instant revocation if state replication is not strong enough**. The security design must specify:

1. Source-of-truth for token/grant status.
2. Consistency model of the token store and indexes/caches.
3. Multi-region propagation budget.
4. Positive cache TTL for each RS.
5. Failover and requirements not to resurrect revoked tokens when restoring backups.
6. End-to-end revocation-to-denial SLO.

### 20.1. Preventing token resurrection after restore

If an older Redis snapshot still holds an `ACTIVE` state while a revocation just occurred, failover/restore can make previously blocked tokens reappear. Use durable revocation records/epochs/tombstones and a reconciliation plan per the threat model. Do not treat “Redis is running” as proof of the latest security state.

### 20.2. Does an AS outage affect all APIs or just one?

A shared AS is a **shared dependency**; an outage can prevent Orders, Payments, and Inventory from verifying new tokens. However, not every API necessarily suffers the same impact:

| API | Example cache policy | Outcome when AS loses connectivity |
|---|---|---|
| Orders | Short positive cache | Unexpired cache hits can still be served; misses fail closed |
| Payments | No cache or ultra-short TTL | Most requests need the AS, fail closed |
| Inventory read | Very short cache if policy allows | Unexpired cache hits continue, misses are rejected |
| Public catalog without Bearer | Does not use introspection | Can continue operating if other dependencies are healthy |

Do not claim `opaque token` “cannot scale” or `JWT` “is always better”: each model has tradeoffs in state consistency, privacy, revocation, and availability. Design according to SLOs and API sensitivity.

## 21. Remote-call resilience when multiple RSs call one AS

The issue is not only **each RS retrying properly**; multiple RSs retrying simultaneously can create a **centralized retry storm**.

```mermaid
flowchart TD
    O[Orders pods] --> L[AS Introspection]
    P[Payments pods] --> L
    I[Inventory pods] --> L
    L --> T[(Token Store)]
    L --> E{AS overloaded?}
    E -->|429/5xx| R[RS retry budgets, jitter, fail closed]
    E -->|Healthy| V[Verified metadata]
```

### 21.1. Layered defenses

| Layer | Mechanism | Goal |
|---|---|---|
| Gateway/Ingress | Rate limits, WAF, token length limits | Block token spraying/abuse before the AS |
| RS egress | Token bucket, concurrency bulkhead, bounded queue | Prevent the RS from exhausting threads/sockets |
| RS introspection client | Timeouts/deadlines, retry budget, jitter, circuit breaker | Reduce retry amplification |
| AS ingress | Per-introspection-caller quota, global limits | Prevent one RS from monopolizing the AS |
| Token store | Read quotas, TTL/indexes, replica consistency | Avoid hot keys and state corruption |
| Cache/single-flight | Coalesce same token/context, short TTL | Reduce duplicate calls while bounding revoke window |

### 21.2. Do not conflate `active:false` with AS HTTP 429

| AS result | Meaning | RS behavior |
|---|---|---|
| `200 active=true` | Token accepted by AS | Check aud/scope/object |
| `200 active=false` | Token inactive / RS not authorized to know token | Auth failure, do not create principal |
| `401` at introspection endpoint | RS caller credential wrong/revoked | Alert integration, do not treat user AT as invalid |
| `429` | AS/caller exceeded rate quota | Dependency busy, do not issue principal |
| `500/503/timeout` | No fresh verified result | Fail closed, bounded retry if policy permits |
| Bad JSON / TLS failure | No trustworthy result | Fail closed |

**HTTP 429 at the AS is not identical to HTTP 429 for the public API client**: the AS may rate-limit by the shared `payments-rs` service credential rather than per user. The RS may return a dependency error per contract (e.g., 503); actual status codes require Spring Security filter-layer error handling configuration.

### 21.3. Per-RS quota fairness

An illustrative capacity allocation model:

```text
AS total safe limit        = 1,000 introspections/s
Orders RS reserved quota   = 350/s
Payments RS reserved quota = 350/s
Inventory RS reserved      = 150/s
Shared spare budget        = 150/s
```

Do not treat these as standard numbers. When adding replicas, **total cluster quota must not be multiplied arbitrarily by pod count**. The AS should have per-caller/global limiters as a last line of defense, and each RS should have egress admission control to protect itself.

### 21.4. `Retry-After` does not grant authorization

The AS returning `429 Retry-After: 2` does not mean the token will become active in 2 seconds. If only 100 ms remain in the deadline, do not block the thread waiting 2 seconds; return an appropriate service error. If retrying within budget, every **HTTP attempt** must consume quota, use backoff+jitter, and never create a principal when verification fails.

## 22. Sender-constrained tokens: preventing cross-use when a token leaks

For opaque ATs using **Bearer** (RFC 6750), anyone possessing the token string can replay it unless other bindings exist. Audience-scoped tokens reduce cross-resource risk but do not stop replay **within the same audience**.

### 22.1. DPoP (RFC 9449)

The AS/RS can use DPoP-bound ATs. Introspection metadata can contain `cnf.jkt` — the thumbprint of the public key.

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:write",
  "cnf": {
    "jkt": "<JWK-THUMBPRINT>"
  }
}
```

**The RS must still validate the current request's proof**: signature/key binding, `htm`, `htu`, `iat`, `jti`/replay defense, `ath`, and nonce where applicable. Spring Security's `opaqueToken()` configuration alone **does not provide end-to-end DPoP protection**. Never downgrade a DPoP token to bearer when the proof is missing.

### 22.2. mTLS certificate-bound AT (RFC 8705)

A token can bind `cnf["x5t#S256"]` to a certificate; the RS must verify the client certificate/connection identity and thumbprint. If the Gateway terminates TLS, a **trustworthy certificate forwarding context** per the architecture is required; do not trust an `X-Client-Cert` header set arbitrarily by Internet clients.

### 22.3. Audience and sender binding are two independent layers

```text
allow =
  token.active
  AND token.aud includes this RS
  AND token.scope permits operation
  AND proof/certificate matches cnf when constrained
  AND object/tenant policy permits
```

A multi-audience token with DPoP reduces risk when only the token string is exposed, but **does not turn multi-audience into least privilege**. If the private key/actor is compromised or the RSs share credentials, permission boundaries and auditing are still needed.

## 23. Privacy: each RS should only know what it needs

Opaque tokens help avoid embedding directly readable claims inside credentials presented to APIs. However, **introspection responses can still contain personal data**:

```json
{
  "active": true,
  "sub": "customer-123",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456000,
  "tenant_id": "blue"
}
```

The AS should support **minimizing metadata per RS caller**. Orders does not need payment-card identifiers/permissions; Inventory does not necessarily need customer email; Payments does not need full Orders history. Never return all of `OAuth2AuthenticatedPrincipal#getAttributes()` from a controller or log it.

### 23.1. Do not turn shared introspection into a “metadata oracle”

If `orders-rs` can introspect any AT and receive full user details across the entire system, a compromise at Orders could leak data even if the attacker never accesses Payments directly. The AS must:

- Authenticate the caller.
- Authorize the caller to introspect the corresponding token/resource.
- Limit response claims.
- Rate-limit and audit by RS identity.
- Return `active:false` for tokens the caller is not permitted to know about under RFC 7662.

### 23.2. Telemetry must not contain raw Bearer tokens

Do not log:

```text
Authorization: Bearer <RAW_AT>
token=<RAW_AT>
client_secret=<RS_SECRET>
full_principal_attributes={...}
```

Log **event code, RS ID, issuer alias, audience alias, request ID, decision category, and latency**, and do not use tokens/subjects/emails as high-cardinality metric labels. If token correlation is needed, use an internal secret HMAC fingerprint with retention/access controls, never the raw token as a key.

## 24. Error-handling principles when multiple APIs share a dependency

An RS calling introspection must distinguish two failure categories:

- **Token verdict:** the AS processes the request successfully and concludes `active:false`; or the RS rejects audience/scope by policy.
- **Dependency failure:** the RS cannot obtain a trustworthy verification result due to AS 401 caller credential, 429 quota, 5xx, timeout, TLS, or malformed response.

### 24.1. Error matrix by layer

| Layer | Error | Interpretation | Safe outcome |
|---|---|---|---|
| Bearer filter | Missing AT on private route | Unauthenticated | 401/challenge per policy |
| Bearer filter | Malformed AT | No valid bearer token | 401 with appropriate header |
| AS introspection | `200 active:false` | Token rejected by AS / caller not authorized to know | Do not create principal |
| AS introspection | `401` | RS caller unauthenticated/unauthorized | Integration error, fail closed |
| AS introspection | `429` | RS caller/AS exceeded quota | Dependency busy, fail closed |
| AS introspection | `503`/timeout | No verdict received | Fail closed |
| AS introspection | Invalid JSON | Claims untrustworthy | Fail closed |
| RS audience guard | Token active but wrong `aud` | Token used against wrong API | Reject authentication/policy |
| RS route scope | Token active with right aud, missing scope | Insufficient permissions | Typically 403 |
| Domain authorization | Token active with right aud/scope, wrong tenant/order | No object permission | 403/404 per disclosure policy |
| Sender proof | Token bound but proof/cert mismatch | Possession not proven | Reject |
| Backend network | Direct call bypassing gateway | Lacks trusted context | Reject/deny route |

**Do not collapse all error types into `BadOpaqueTokenException("invalid_token")` in a custom HTTP client.** AS 401/429/503 carry different operational meaning than `active:false`. However, the **HTTP response returned to the client** must be designed and tested at the **security filter layer**: exception translation differs across Spring versions, so do not assume 503 is always returned automatically when a dependency is busy.

### 24.2. One RS's failure must not break another RS's boundary

If `payments-rs`'s introspection credential expires, only Payments should lose verification capability. Do not fall back to using `orders-rs`'s credential to fetch Payments metadata because “Orders still works,” unless the AS explicitly designed a specific, audited, least-privilege failover identity/authority. The goal is to **isolate blast radius**, not keep all APIs running with a superuser credential.

## 25. Unit tests for the audience-bound introspector

Separating **audience check logic** from HTTP transport enables fast, deterministic testing. You can construct a fake `OpaqueTokenIntrospector` in a **unit test** to simulate verified metadata.

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceBoundOpaqueTokenIntrospectorTest {

    private static final String ORDERS =
        "https://api.example.test/orders";
    private static final String PAYMENTS =
        "https://api.example.test/payments";

    @Test
    void acceptsOrdersTokenForOrdersAudience() {
        OAuth2AuthenticatedPrincipal verified = principal(
            List.of(ORDERS), "orders:read");
        OpaqueTokenIntrospector fakeVerified = token -> verified;

        var guard = new AudienceBoundOpaqueTokenIntrospector(
            fakeVerified, ORDERS);

        var result = guard.introspect("FAKE_AT_FOR_UNIT_TEST_ONLY");
        assertEquals("customer-123", result.getName());
    }

    @Test
    void rejectsPaymentsTokenAtOrdersEvenIfActive() {
        OAuth2AuthenticatedPrincipal verified = principal(
            List.of(PAYMENTS), "orders:read");
        OpaqueTokenIntrospector fakeVerified = token -> verified;

        var guard = new AudienceBoundOpaqueTokenIntrospector(
            fakeVerified, ORDERS);

        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_PAYMENTS_AT"));
    }

    @Test
    void rejectsMissingAudience() {
        OpaqueTokenIntrospector fakeVerified = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "customer-123",
                Map.of("sub", "customer-123"),
                List.of());

        var guard = new AudienceBoundOpaqueTokenIntrospector(
            fakeVerified, ORDERS);

        assertThrows(BadOpaqueTokenException.class,
            () -> guard.introspect("FAKE_MISSING_AUD"));
    }

    private static OAuth2AuthenticatedPrincipal principal(
            List<String> audience, String scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "customer-123",
            Map.of(
                "sub", "customer-123",
                "aud", audience,
                "scope", List.of(scope)),
            List.of(new SimpleGrantedAuthority("SCOPE_" + scope)));
    }
}
```

**This is a unit test of the decorator**, not proof that RFC 7662 executed. `fakeVerified` creates a fake principal **for testing only**; production must strictly use a trusted AS introspector. Notably, `rejectsPaymentsTokenAtOrdersEvenIfActive` intentionally places `SCOPE_orders:read` on a principal with `aud=payments` to prove **a valid scope does not rescue a wrong audience**.

### 25.1. Additional audience cases to test

```text
aud = "https://api.example.test/orders"    => ACCEPT
aud = ["https://api.example.test/orders"]  => ACCEPT
aud = ["https://api.example.test/orders",
       "https://api.example.test/payments"] => Policy-specific; can ACCEPT
aud = "https://api.example.test/orders-v2" => REJECT
aud = "https://api.example.test/payments"  => REJECT
aud = null / absent                       => REJECT
aud = 123 / object                        => REJECT
```

**A token containing both Orders and Payments in `aud` can pass the `expectedAudience` check at both RSs if the AS issued a multi-audience token**. This test illustrates exact audience-matching semantics; it **does not claim multi-audience tokens should always be issued**.

### 25.2. Testing exception propagation

```java
@Test
void preservesDelegateAuthenticationFailure() {
    OpaqueTokenIntrospector fakeRejected = token -> {
        throw new BadOpaqueTokenException("invalid_token");
    };
    var guard = new AudienceBoundOpaqueTokenIntrospector(
        fakeRejected, "https://api.example.test/orders");

    assertThrows(BadOpaqueTokenException.class,
        () -> guard.introspect("FAKE_REVOKED_AT"));
}
```

This test snippet can be placed in the JUnit class above; the imports are already present. The goal is **never turning an AS validation exception into an authenticated principal**.

## 26. Controller and scope tests: `MockMvc opaqueToken()`

`spring-security-test` provides the `opaqueToken()` request post-processor to inject a test Authentication into an MVC request. It is suitable for testing **route/method authorization**:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersRouteTest {

    @Autowired MockMvc mvc;

    @Test
    void readEndpointAllowsOrdersReadAuthority() throws Exception {
        mvc.perform(get("/api/orders/123").with(
            opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
          .andExpect(status().isOk());
    }

    @Test
    void readEndpointDeniesMissingScope() throws Exception {
        mvc.perform(get("/api/orders/123").with(
            opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_inventory:read"))))
          .andExpect(status().isForbidden());
    }
}
```

**Precondition:** There is a `GET /api/orders/123` controller/fixture and test data allowing access to the object. Real applications also enforce owner/tenant authorization; if the fixture returns a different status based on business logic, adjust the assertion accordingly.

**Important limitation:** `opaqueToken()` builds an authenticated principal inside MockMvc and can **bypass HTTP introspection and the custom audience guard**. Therefore:

- This test **does not prove** the AS returned `active:true`.
- It does not prove Orders is using the `orders-rs` secret.
- It does not prove Payments tokens are rejected by the audience decorator.
- It does not prove status handling when AS returns 429/timeout.

**Separate HTTP integration tests are required** with real Bearer headers and an AS stub to verify those behaviors.

## 27. Multi-API HTTP integration test with an AS stub

To prove the real topology, run **Orders RS and Payments RS test apps** (or two independent filter chains in one test app) and a **mock AS introspection endpoint**. Keep the following components real:

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test Client
    participant O as Orders RS
    participant P as Payments RS
    participant A as Mock AS /introspect
    T->>O: Bearer FAKE_AT_O
    O->>A: POST token=FAKE_AT_O as orders-rs
    A-->>O: active=true, aud=orders, scope=orders:read
    O-->>T: Allowed by scope/object fixture
    T->>P: Bearer FAKE_AT_O
    P->>A: POST token=FAKE_AT_O as payments-rs
    A-->>P: active=true, aud=orders, scope=orders:read
    P-->>T: Rejected: wrong audience
    T->>P: Bearer FAKE_AT_P
    P->>A: POST token=FAKE_AT_P as payments-rs
    A-->>P: active=true, aud=payments, scope=payments:read
    P-->>T: Allowed if scope/object fixture permits
```

### 27.1. Orders positive test

Mock AS returns:

```json
{
  "active": true,
  "sub": "customer-123",
  "client_id": "storefront-web",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000
}
```

Assertions:

1. Orders receives exactly one HTTP `Authorization: Bearer FAKE_AT_O`.
2. `orders-rs` calls the AS over properly configured TLS/test transport.
3. The form body contains `token=FAKE_AT_O`, and AS caller authentication uses **Orders' own credential**.
4. Orders verifies the audience and `SCOPE_orders:read`.
5. The business fixture checks order owner/tenant, not just scope.
6. No raw tokens/secrets appear in logs or responses.

### 27.2. Negative test: Payments receives AT_O

The Mock AS may return `active:false` when `payments-rs` queries `AT_O`, or return `active:true`/`aud=orders`. Test both:

- **AS policy check:** `active:false` → no principal created.
- **RS defense in depth:** `active:true`, `aud=orders` → Payments' audience guard rejects it.

Ensure the Payments controller **does not execute the transaction**. Do not “fix” this failure by adding `orders:read` to the payments whitelist.

### 27.3. AS client credentials test

The stub verifies:

```text
Orders introspection caller = orders-rs / secret-orders-test
Payments introspection caller = payments-rs / secret-payments-test
Inventory introspection caller = inventory-rs / secret-inventory-test
```

If Payments is misconfigured with the Orders secret, the AS stub must reject per policy. Do not build a stub that “accepts any Basic credential” and then conclude RS identity separation is secure.

### 27.4. AS failure has no fallback credential

The Mock AS returns HTTP `401` when Payments uses the wrong introspection secret: **do not** automatically switch to the `orders-rs` secret or reuse an old principal. Log `AS_CALLER_AUTH_FAILED`, fail closed, handle the outward error per contract, and alert operations.

### 27.5. Revoking one API token does not take down the whole system

If the AS revokes `AT_O` while `AT_P` remains active by policy:

- Orders rejects `AT_O` after TTL/invalidation.
- Payments can continue allowing valid `AT_P` requests.
- Do not automatically log out/revoke `AT_P` unless the AS revokes the related **grant family/session**.

Conversely, when revoking a **shared grant**, the AS may mark multiple ATs inactive; test that scenario as well.

## 28. Testing service-to-service and token exchange

For the Client → Orders → Payments flow:

| Step | Input | Expected result |
|---|---|---|
| Client calls Orders | `AT_O` aud Orders | Orders introspects and checks `orders:write` |
| Orders tries to relay AT_O to Payments | `AT_O` aud Orders | Payments rejects |
| Orders requests delegated token | RFC 8693 request targeting Payments | AS validates source grant, caller, target, scope |
| AS rejects exchange | Insufficient grant/consent | Orders does not mint `AT_P` itself |
| AS issues `AT_P` | Aud Payments, narrowed scope | Payments introspects, checks scope/subject/actor |
| Token exchange returns out-of-policy multi-aud | Aud includes another resource | RS/token-broker policy rejects or requires AS fix |
| Right token, wrong tenant | Subject tenant lacks order access | Business layer rejects |
| User AT expired before exchange | `AT_O` inactive | AS does not issue delegated token |
| Delegated token expired | `exp` in the past | Payments rejects; never extended at RS |
| Service secret leaked | Orders client compromise | Revoke/rotate service credential, investigate issued tokens |

**Do not assume token exchange is supported by all ASs or automatically shares identical “on-behalf-of” semantics.** The AS contract must clearly specify permission preservation/narrowing, `sub`/`act` mapping, consent target, actor identity, and audit trail.

### 28.1. Token exchange and idempotency are two different concerns

A payment API may receive a valid delegated token while the client retries `POST /payments/charge` twice. OAuth authentication **does not guarantee transaction idempotency**. Payments still needs idempotency keys, transaction state, fraud/risk controls, and auditing to prevent duplicate charges. Do not re-call token exchange to “fix” a duplicated transaction.

## 29. Testing the gateway and direct access paths

Tests must prove **the gateway cannot be bypassed**:

```text
Public gateway -> Orders  : allowed via mTLS/policy
Untrusted host -> Orders  : blocked by network policy and/or RS auth
Public gateway -> Payments: allowed via policy
Orders -> Payments       : must use appropriate service/delegated token
User -> Internal RS      : blocked unless explicitly exposed
```

### 29.1. Header spoofing

Send a forged request:

```http
GET /orders/123 HTTP/1.1
X-Authenticated-User: admin
X-Tenant-ID: red
X-Scope: payments:refund
```

**If the API grants access solely because of these headers, the authentication boundary is broken.** Identity headers may only be used if written by an authenticated Gateway over a protected transport to the backend, with rules stripping client-supplied values and preventing direct backend bypass.

### 29.2. Path/route confusion

Test `/orders`, `/orders/`, `/orders%2f...`, case-sensitivity, route rewriting, and forwarded prefixes to ensure requests **do not match the wrong security chain**. With multiple `SecurityFilterChain`s, omitting a catch-all deny policy can leave a path outside any chain. Verify matcher order with integration tests, not just code review.

### 29.3. Do not accept tokens based on service mesh identity alone

mTLS between microservices can prove the caller workload, but **does not by itself delegate business authorization on behalf of a user**. If Payments requires user consent or transaction-specific permission, a valid grant/delegation is required; service mesh identity is an additional layer, not a replacement for OAuth token policy.

## 30. Token store and introspection policy when multiple RSs share an AS

The AS needs a data model sufficient to decide **whether a token is still active for this caller/resource**. Below is a **conceptual schema**, not a mandatory OAuth 2.0 schema:

```json
{
  "token_key_hmac": "INTERNAL_HMAC_FINGERPRINT",
  "token_type": "access_token",
  "grant_id": "grant-123",
  "client_id": "storefront-web",
  "subject_id": "customer-123",
  "issuer_id": "trusted-as",
  "audiences": ["https://api.example.test/orders"],
  "scopes": ["orders:read"],
  "tenant_id": "blue",
  "issued_at_epoch_seconds": 1893451200,
  "expires_at_epoch_seconds": 1893456000,
  "state": "ACTIVE",
  "security_epoch": 42
}
```

**Do not store raw bearer ATs unnecessarily**; look up using an HMAC fingerprint with managed keys and domain separation, handling conditional writes/token expiration/revocation per datastore policy. Fields like `security_epoch`, `tenant_id`, and `grant_id` are **extensions/application design**, not required RFC 7662 fields.

### 30.1. AS introspection policy

```text
introspect(raw_access_token, authenticated_rs_caller):

    require rs_caller is trusted and allowed to use introspection
    apply caller/global rate and concurrency limits

    record = lookup_access_token_with_secure_key(raw_access_token)

    if no_record:
        return {"active": false}
    if record.type != "access_token":
        return {"active": false}
    if record.state != "ACTIVE":
        return {"active": false}
    if now >= record.expires_at:
        return {"active": false}
    if grant/client/account policy is disabled or revoked:
        return {"active": false}
    if not rs_caller.allowed_for(record.audiences, token):
        return {"active": false}

    return minimum_metadata_allowed_for_this_rs_caller(
        active=true,
        aud=resource_audiences_allowed_by_policy,
        scope=scopes_visible_to_caller,
        sub=subject_if_needed,
        exp=record.expires_at,
        other_required_claims=...
    )
```

The pseudocode describes **one AS policy model**; RFC 7662 does not mandate that an AS perform all these validation fields in the exact same order. The key requirement is **never returning active status or inappropriate claims to an unauthorized RS caller**. The returned data must be sufficient for the RS to enforce the agreed policy.

### 30.2. Indexes and revocation must support each token group

| Need | Suggested index/state | Risk |
|---|---|---|
| Revoke a single AT | `token_key_hmac → state` | Replication delay/restore resurrection |
| Revoke grant | `grant_id → grant_version/status` | Old tokens remain active if grant state isn't checked |
| Disable client | `client_id → status/epoch` | Previously issued ATs stay alive if AS doesn't apply policy |
| Disable subject/user | `subject_id → security_epoch` | Disconnect between user state and AT verification |
| Revoke RS caller secret | `rs_client_id → credential status` | Only affects introspection availability for this RS |
| Resource-policy update | `audience/policy_version` | RS caches stale metadata with old scopes/permissions |

Each RS does not need direct read access to the token store. The default design should have the AS expose a **controlled introspection interface**; direct datastore read access by RSs expands blast radius and complicates auditing.

### 30.3. Refresh tokens are not access tokens for APIs

Orders/Payments RSs **must not accept refresh tokens** in place of Bearer access tokens. Refresh tokens are only for the token endpoint under client/grant policies; AS introspection/RS must classify token type/profile. Sharing one token store for access and refresh records does not mean the same Bearer credential can call every endpoint.

### 30.4. ID tokens are not access tokens

In OpenID Connect, an **ID token** lets the client verify the user authentication outcome; it is not a token for general RSs to accept instead of an OAuth access token. Do not accept a token just because it has `sub`/`email` or looks like a JWT. Each RS must receive the proper **access token profile** issued by the AS for that resource.

## 31. Observability: monitoring each RS and the overall system accurately

In a multi-API model, simply measuring total `401`s across the cluster makes it hard to identify which API is failing. Telemetry needs **RS identity + resource + AS/issuer alias + error class** without leaking tokens.

### 31.1. Suggested metrics

| Metric | Meaning |
|---|---|
| `introspection_http_attempts_total{rs,issuer,region}` | Actual calls to the AS per RS |
| `introspection_latency_p95_p99{rs,issuer}` | Authentication latency |
| `introspection_active_false_total{rs}` | Tokens confirmed inactive by AS / RS not permitted to query |
| `introspection_as_caller_401_total{rs}` | Credential errors specific to each RS |
| `introspection_as_429_total{rs}` | Per-caller AS quota hits |
| `introspection_transport_error_total{rs}` | Timeouts/TLS/network errors |
| `authentication_success_total{rs}` | Verified principals accepted by provider |
| `audience_mismatch_total{rs}` | Token used against wrong API |
| `scope_denied_total{rs,route}` | Right audience but insufficient permissions |
| `tenant_object_denied_total{rs,route}` | Missing object permission |
| `cache_positive_hit_ratio{rs}` | Introspection cache hit efficiency |
| `revocation_to_denial_seconds{rs}` | Real revocation freshness per RS |
| `token_exchange_denied_total{caller,target}` | AS blocked out-of-policy delegated tokens |
| `unknown_issuer_rejected_total{rs}` | Token or issuer outside allowlist |
| `sender_proof_failure_total{rs}` | DPoP/mTLS binding errors when applied |

**These are suggested metric names**, not automatically generated by Spring/Micrometer. Labels must come from a **low-cardinality allowlist** such as API name, issuer alias, and route template. Do not put raw ATs, `sub`, unbounded tenant IDs, emails, or token fingerprints in Prometheus labels.

### 31.2. Safe event logging

```json
{
  "request_id": "req-123",
  "resource_server": "payments-api",
  "trusted_issuer_alias": "primary-as",
  "route_template": "/api/payments/:id",
  "authn_decision": "deny",
  "reason_code": "WRONG_AUDIENCE",
  "http_status": 401
}
```

**HTTP status and reason code are examples per application contract**, not a guarantee that Spring defaults to returning 401 for every audience mismatch. Logs must contain no tokens, introspection client secrets, full principal attributes, or payment data.

### 31.3. Defining measurable SLOs

- **Authentication success SLO:** percentage of requests with valid ATs processed within target latency when the AS is healthy.
- **Revocation-to-denial SLO:** time from AS revocation until all RSs reject the AT.
- **AS caller isolation SLO:** a secret failure at Payments does not cause Orders to fail for the same reason.
- **Audience isolation invariant:** an AT with only the Orders audience is **never** admitted by Payments.
- **AS protection:** retries/total attempts do not exceed the global budget when one RS suffers token spraying.
- **PII/secret zero-leak objective:** zero raw ATs/RTs/AS client secrets in logs/APM/traces.

SLOs must have owners, metrics, and verification tests. Do not write “instant revocation” if the system uses positive caching and has multi-region lag.

## 32. Runbook: one API reports mass 401s

### 32.1. Symptoms

Payments reports a spike in `401`s while Orders still works. Some customers say “on the same account, Orders loads fine but Payments calls fail.”

**Do not immediately assume the AS is down or the user's token was logged out.** Investigation order:

1. Check whether requests hitting Payments carry a Bearer token **intended for Payments or an Orders AT** (verify via safe test metadata/IDs, never log raw tokens).
2. Check `audience_mismatch_total{rs=payments}` and scope denials.
3. Check the AS introspection HTTP response status: `200 active:false`, `401` caller auth, `429`, or `5xx`.
4. If the AS returns 401, verify the Payments introspection client secret/rotation/permissions in the secret manager **without printing the secret**.
5. If the AS returns `active:true` with `aud=orders`, check client/request routing or the token acquisition profile.
6. If scopes are insufficient, compare the **requested resource and scope** when the client obtained the token; do not auto-grant extra scopes.
7. If introspection succeeds but the controller still returns 403/404, investigate tenant/owner/object policy.
8. Check gateway header rewriting, multiple `SecurityFilterChain` matcher ordering, and direct backend access.
9. Check per-RS/caller/policy cache, TTL, and AS replica lag.
10. Run regression tests with `AT_O` at Payments and `AT_P` at Payments before modifying production config.

### 32.2. Mitigations

- If clients are sending tokens to the wrong API: fix token acquisition/routing; **do not disable the audience guard** to resolve 401s.
- If the Payments secret is wrong: restore/rotate **Payments' own credential**, do not use Orders' secret.
- If the AS is overloaded: reduce retries, enable bounded quotas/circuit breakers, stay fail closed.
- If cache/replication fails: do not extend stale caches for sensitive actions; reduce TTL or invalidate per policy.
- If caused by a multi-chain rollout: roll back the affected service/chains and test the deny-all fallback.
- If a token leak is detected: revoke ATs/grants, audit access, and review sender-bound controls and key management.

### 32.3. Dangerous actions to avoid

```text
BAD:
  Disable audience check for Payments.
  Set every API to accept all scopes.
  Share an introspection superuser secret across all RS.
  Trust user-supplied X-Tenant-ID / X-User-Id.
  Retry failed introspection infinitely.
  Accept stale active=true because AS is unavailable.
  Forward all user Bearer tokens to all downstream services.
```

These shortcuts often make errors “disappear” temporarily while destroying least privilege.

## 33. Migration roadmap from one API to multiple Resource Servers

A system may start with a monolith `api.example.test` and one AT `aud=api`, then split out Payments and Inventory. Do not split deployments only to let all APIs keep accepting a shared-audience token forever.

### 33.1. Phase 1 — Trust boundary inventory

- List API routes, owners, data sensitivity, and action permissions.
- List active token issuers/grants/clients, current audiences, and scope mappings.
- Inventory where APIs self-introspect, which gateways/sidecars perform authn, and which services forward ATs.
- Measure current AS capacity, cache TTL, and revocation SLO.
- Inventory client SDK/mobile versions that may need token acquisition updates.

### 33.2. Phase 2 — Design resource identifiers and AS policy

```text
Before:
  audience = https://api.example.test
  scopes = read write admin

After:
  Orders   audience = https://api.example.test/orders
  Payments audience = https://api.example.test/payments
  Inventory audience = https://api.example.test/inventory
```

Separate scopes by domain. Register resource indicators/mappings at the AS; configure separate introspection caller credentials and AS policies that avoid leaking cross-resource metadata.

### 33.3. Phase 3 — Server enforcement before client cutover

1. Prepare the AS to issue audience-bound ATs via current flows/RFC 8707 support.
2. Deploy RSs with **explicit audience validation** and cross-resource tests.
3. Roll out error telemetry and safe rollout flags.
4. If a transition period accepting the legacy shared audience is needed, **bound its duration, client allowlist, scopes, and routes**, with metrics, audit, and an expiry date; do not keep “temporary” compatibility forever.
5. Establish downstream service tokens/token exchange to replace Bearer relay.

### 33.4. Phase 4 — Update clients and gateway

Clients request `AT_O`/`AT_P`/`AT_I` with the right resources/scopes, store and select tokens by target API, and never grab just any unexpired AT to attach to every `fetch()`. Gateway routing must not spoof audiences via forged headers. Test on legacy mobile/browsers and batch services, not only the new UI happy path.

### 33.5. Phase 5 — Cutover and retire the old audience

- Monitor the rate of requests still using legacy `aud=api` per client/version without logging tokens.
- Set a compatibility deadline and notify client owners.
- Block the legacy audience at Payments first if actions are sensitive, following a risk-reduction plan.
- Revoke/expire legacy ATs per AS policy and ensure refresh grants do not automatically issue overly broad audiences.
- Remove old security exceptions, shared introspection secrets, and legacy cache key schemes.
- Re-run integration security tests after cutover.

## 34. Comparing deployment options to choose an architecture

| Option | Pros | Risks/costs | When to consider |
|---|---|---|---|
| **One AS + separate AT per RS** | Centralized token policy, clear audience isolation, easy per-resource revocation | Shared AS availability dependency, more tokens per client | **Good default for microservices within the same organization** |
| One AS + multi-audience AT | Clients hold fewer ATs, simpler short flows | Cross-resource replay, overly broad permissions, compromise blast radius | Only within a tight trust domain with risk review |
| Multiple separate ASs | Isolates infrastructure/tenants/business units | Issuer routing, metadata contract, trust config, complexity | Multi-org/regulatory boundaries |
| API Gateway verifies and sends verified context | Centralized enforcement, reduces duplicate introspection | Gateway becomes a trust chokepoint; backend spoof/bypass risk | When mTLS/network isolation and signed context are present |
| Each RS introspects independently | Defense in depth, self-enforces aud/scope | More AS calls, latency/cache consistency | When backends have many routes and distinct boundaries |
| Service mesh identity + OAuth token | Verifies both workload and user/resource grant | Two policy layers, complex binding | Zero-trust service-to-service requirements |
| Opaque introspection | Server-side revocation/metadata, avoids client-readable claims | Remote AS dependency, caching tradeoffs | When AS-driven token state is needed |
| JWT access token self-validation | Local verification, fewer AS RTTs | Revocation/state changes require extra design | When scale/latency dominate and token profile fits |

**There is no “absolute right” option**, but there are invariants to preserve across every topology: trusted issuer, correct audience, right scope, object/tenant authorization, expiration/revocation policy, sender constraints when needed, and fail closed without trustworthy verification.

## 35. End-to-end test matrix for multiple APIs

As an organization grows from one to multiple Resource Servers, **the critical attack paths do not lie inside each API in isolation, but in how a token/context is misused between two APIs**. Therefore, the test plan must include positive, negative, and fault-injection cases **across pairs of APIs**.

| Test case | Input / actor | Expected result |
|---|---|---|
| Orders receives valid AT_O | `aud=orders`, `scope=orders:read` | Passes authentication, then checks owner/tenant |
| Orders receives AT_P | `aud=payments` | Reject even if token is `active:true` |
| Payments receives AT_O | `aud=orders` | Reject, do not charge |
| Inventory receives AT_P | `aud=payments` | Reject |
| Payments receives valid AT_P | `aud=payments`, `scope=payments:read` | Passes matching authentication/scope |
| Payments AT_P missing `payments:charge` | POST charge | 403/insufficient-scope per policy |
| Orders AT_O missing `orders:write` | POST order | 403 |
| AT_O has `payments:charge` scope but Orders aud | Payments API | Reject; scope does not replace audience |
| AT_P has `orders:read` scope but Payments aud | Orders API | Reject; scope does not replace audience |
| Multi-audience AT, valid Orders audience | Aud includes Orders + Payments | Orders audience guard matches; proceed to scope/object and multi-aud policy |
| Multi-audience AT, valid Payments audience | Aud includes Orders + Payments | Payments may match if AS allows, must test trust policy |
| Multi-audience AT leaked | Attacker tries both RSs | Measure blast radius; consider sender constraints/separate tokens |
| Missing `aud` | `active:true` | Reject at RS requiring audience |
| Malformed `aud` type | Object/number/null | Reject, do not coerce to String to match |
| Similar-looking `aud` | `orders-copy` or different URL | Reject on exact match |
| Multi-element `aud` collection | With/without current resource | Exact membership; no substring |
| Unauthorized `resource` for client | Token request to AS | AS rejects per RFC8707/profile |
| Invalid `resource` | URI with fragment/non-absolute | AS rejects per contract |
| Client requests wrong `resource` but valid scope | `payments:charge` + Orders resource | AS does not issue against policy |
| Client requests multi-resource against AS policy | Two `resource` parameters | AS may reject |
| User switches tenant Blue → Red | Reuses AT_Blue | Cannot access Red via header alone |
| Token has tenant Blue, order belongs to Red | Valid `orders:read` | Object authorization denies |
| Two issuers have same `sub` | `sub=123` in A and B | Do not merge identities/caches |
| No user `sub` in service token | `client_credentials` workload | Do not fabricate fake user identity |
| Orders introspection with orders-rs secret | Correct AS caller | AS returns metadata per Orders policy |
| Payments uses orders-rs secret | AS caller mismatch | AS rejects/alerts on misconfiguration |
| Orders introspects Payments token | Resource-filtered AS policy | May return `active:false` or RS audience guard rejects |
| AS introspection HTTP 401 | Wrong RS credential | Integration error, do not conclude user AT is revoked |
| AS introspection HTTP 429 | Overload/caller quota | Fail closed, do not issue principal |
| AS introspection timeout | No valid cache entry | Fail closed |
| AS introspection `active:false` | Inactive token | Do not create Authentication |
| AS returns `active:true` but wrong aud | Cross-resource token | RS rejects |
| AS returns `active:true` but wrong issuer/profile | Untrusted source | RS rejects |
| ID token sent to RS | OIDC ID token, not AT | Reject |
| Refresh token sent to RS | RT instead of AT | Reject |
| Revoked AT | AS revoked it | RS rejects within freshness bound |
| Revoke AT_O while AT_P stays active | Two separate tokens | Orders denies, Payments does not auto-deny AT_P if grant not revoked |
| Revoke grant family | Tokens under same grant affected | Both RSs apply AS grant policy |
| Orders AT cache read at Payments | Shared Redis lacking context | Integration test must detect and reject |
| Cached principal past `exp` | Expired token | Do not accept |
| Cached principal past TTL on AS timeout | Stale `active:true` | Do not serve stale |
| AS returns different scopes per caller | Orders/Payments | Do not leak Payments scopes at Orders |
| Multi-region revoke propagation | Replica lag | Measure SLO, do not claim instant |
| Restore old token-state backup | Revoked AT reappears ACTIVE | Test reconcile/tombstone/epoch |
| Orders forwards Bearer token to Payments | Downstream AT_O | Payments rejects |
| Orders requests delegated AT_P per policy | RFC8693 Token Exchange | AS issues narrow AT_P, Payments verifies |
| Orders requests unauthorized `payments:refund` | Token exchange request | AS rejects |
| AS token exchange unavailable | Service-to-service flow | Do not self-mint AT_P |
| AS token exchange returns wrong audience | AS/mapping bug | Payments rejects |
| Service token lacks user subject | `client_credentials` | Workload permissions only, do not fake user consent |
| Gateway routes Orders but token is Payments | Route header differs from `aud` | Reject |
| Direct backend bypasses gateway | Untrusted source | mTLS/network/RS policy blocks |
| Spoofed `X-User-Id` | Client-supplied header | Does not become authenticated principal |
| Spoofed `X-Tenant-ID` | Tenant differs from metadata | Reject |
| Spoofed `X-Forwarded-Host` | Attacker-supplied proxy header | Does not affect expected audience |
| Unmatched route matcher | `/orders%2f...` | Fallback deny; do not bypass chain |
| Multiple `SecurityFilterChain`s | Orders and Payments in same process | Selects right chain/introspector |
| Bean ambiguity | Two introspectors of same type | `@Qualifier`/explicit binding present |
| Client-specified AS URL | `X-Issuer: attacker` | Never send raw AT to untrusted host |
| Trusted AS issuer but wrong client audience | Multi-AS | Reject cross-issuer/resource confusion |
| Cold cache start | Deploying many RS replicas | Does not exceed AS global quota |
| Token spray | Many random ATs | Does not create unlimited keys/AS traffic |
| AS retry storm | 429, 5xx | Bounded retry/jitter, no fail-open |
| DPoP-bound AT without proof | Only token string present | Reject, do not downgrade |
| DPoP proof replay | Duplicate `jti` | Reject per proof replay policy |
| mTLS-bound AT with wrong certificate | `cnf` mismatch | Reject |
| Anonymous public route | No Bearer | Do not introspect unnecessarily |
| Invalid Bearer on public chain | Intentionally sent token | Designed and tested behavior, never silently opens protected routes |
| Logging | Request with fake raw AT sentinel | Does not log token/RS secret |
| Metrics | Many distinct token IDs | Does not create high-cardinality token labels |

### 35.1. Must test across API pairs, not just each API in isolation

```text
Token issued for Orders:
    Orders    => ACCEPT only with valid scope/object
    Payments  => REJECT
    Inventory => REJECT

Token issued for Payments:
    Orders    => REJECT
    Payments  => ACCEPT only with valid scope/object
    Inventory => REJECT

Token issued for Inventory:
    Orders    => REJECT
    Payments  => REJECT
    Inventory => ACCEPT only with valid scope/object
```

A **multi-audience** token needs its own matrix per policy; do not mix it into the assumption that “each AT is for one RS only.”

### 35.2. Is an HTTP test returning 401/403 enough?

No. Also assert:

- The backend controller **does not perform mutations** when the token is for the wrong resource.
- The AS introspection stub **sees the right RS caller credentials**.
- The introspection response body has the right scope/aud/exp fields.
- The audience guard **was invoked**; not bypassed by another security chain.
- Error mapping does not misclassify AS 401/429 as an invalid user token.
- Raw tokens/client secrets are not logged.
- Business object policy still runs when `aud` and `scope` are valid.

## 36. Common misconceptions when scaling to multiple RSs

**“One Authorization Server means every API trusts the same token.”** False. Sharing an AS does not remove audience restrictions and least privilege.

**“`active:true` means the token works with every resource on that AS.”** False. The AS may confirm the token is active, but the RS must still validate the right `aud`.

**“`scope=orders:read` automatically proves `aud=orders`.”** False. Scope and audience serve different functions.

**“Splitting each API into a separate deployment automatically creates separate audiences.”** No. Audience must be designed into token issuance/introspection/RS policy.

**“Providing the `resource` parameter forces the AS to issue a token for that URI.”** False. The AS enforces client/grant/resource policies and may reject it.

**“`resource` must equal the exact `aud` string in every AS.”** No. RFC 8707 allows mapping a resource indicator to a different identifier.

**“RFC 8707 forbids requesting multiple resources.”** No. Multiple resources can be requested, though a single resource is encouraged when feasible.

**“Multi-audience tokens are only dangerous once expired.”** False. While still valid, any RS holding the bearer token can try using it at another RS sharing that audience.

**“Having the API Gateway check audience once is enough.”** Insufficient if backends can be bypassed, context can be spoofed, or the Gateway checks the wrong resource.

**“An `X-Authenticated-User` header from a client means successful authentication.”** False without a trusted proxy/gateway source and anti-spoofing protections.

**“All RSs can share the same introspection client-secret for convenience.”** It may run in legacy setups, but increases blast radius and weakens independent rate-limiting/auditing/rotation.

**“HTTP 401 from AS introspection means the user's token was revoked.”** Not necessarily; it usually means the RS caller failed authentication.

**“The AS returning `active:false` to Payments means `AT_O` does not exist.”** No. Under RFC 7662, the AS may return inactive if the caller is not permitted to know about that token.

**“If the AS doesn't block cross-audience tokens, the RS can accept them.”** False. The RS must have its own audience guard.

**“The OAuth client's `client_id` is the API's `aud`.”** False. Client identity and resource identifier are distinct.

**“A valid user subject is enough for a Payments charge.”** False. Aud, scope, consent, risk, object, and transaction policies also apply.

**“A `ROLE_ADMIN` in Orders equals a Payments admin role.”** Not by default; roles belong to specific security domains.

**“A token changes audience by editing a claim or header.”** No. The client needs a token legitimately issued by the AS for the new resource.

**“Forwarding the raw Bearer `AT_O` into Payments is delegation.”** No. Token exchange/delegated grants must be issued by AS policy.

**“Token exchange always lets you request more permissions than the subject token.”** No. The AS must enforce authorization and delegation policies, typically narrowing permissions.

**“RFC 8693 support is built-in by default in every Spring Boot AS.”** No. It depends on the AS and version/implementation; verify actual capabilities.

**“Having mTLS between services eliminates the need for token scopes.”** No if the business action requires OAuth user/resource authorization.

**“Opaque tokens automatically become invalid across all RSs the moment the AS revokes them.”** Not guaranteed: cache TTLs/replication lag can create stale windows.

**“A shared Redis cache only needs the token hash, not issuer/audience.”** False. Introspection results can differ by RS caller/resource and policy.

**“An expired `active:true` cache entry can be used when the AS returns 503.”** No. That is fail-open with stale data.

**“Caching Payments tokens in Orders saves calls.”** Only with an explicit trust/context contract, and generally principals should not be shared cross-RS.

**“The client can set `X-Issuer` to let the RS pick an AS.”** No. Token disclosure/SSRF risk if not allowlisted.

**“An ID token has `sub`, so it can be used as an access token.”** False. OIDC ID tokens are for clients and do not replace audience-bound access tokens.

**“A refresh token received at Orders will have the right scopes and lifetime.”** False. RTs are not meant to be presented at resource APIs.

**“If `aud` matches, the user can read every object.”** False. Tenant/owner/domain policies still apply.

**“When the UI switches tenants, just change the URL/header.”** No unless the token/grant was issued for the new tenant.

**“A multi-audience token with DPoP is definitely as safe as separate tokens.”** No. Sender constraints do not replace least privilege; compromised keys/callers still pose risks.

**“Testing `opaqueToken()` alone is enough to confirm AS introspection works.”** No. That helper skips the AS HTTP call and may bypass the custom audience guard.

**“A failure at one RS can be hotfixed by borrowing another RS's secret.”** Dangerous. It breaks least privilege and auditing.

**“Every 403 is caused by a missing scope.”** No. It can come from object/tenant/anonymous-only policies or access-denied handlers.

**“All introspection claims should be forwarded to every downstream service.”** No. Minimize PII and pass only appropriate tokens/assertions and protected contexts as needed.

**“One AS is a single point of failure, so we must switch to JWTs.”** Not necessarily. You can design HA, quotas, risk-accepted cache TTLs, token exchange, and regional consistency; each choice has tradeoffs.

## 37. Deployment checklist for multiple Resource Servers

1. **Distinguish logical RSs from deployment replicas** before assigning resource identifiers.
2. Identify **owners and data/action domains** for Orders, Payments, Inventory, and Profile.
3. Register resource indicators/audience mappings at the AS per RFC 8707 if supported.
4. **Prefer separate ATs per audience**, issuing multi-audience tokens only with a documented trust/risk rationale.
5. Define **scope namespaces** per API and use proper ALL-of/ANY-of models.
6. Never infer audience from scopes, client ID, HTTP Host, or `X-Forwarded-Host`.
7. Each RS must validate **`active`, audience, scope, exp, and domain authorization** per contract.
8. **Identify subjects within an issuer/tenant namespace**; never merge `sub` across IdPs.
9. Configure each RS with its **own introspection caller identity and secret** whenever possible.
10. The AS must enforce RS caller authentication and authorization on every introspection request.
11. Limit metadata returned to each RS under least privilege/privacy.
12. Never let an RS call a client-specified AS endpoint or send raw ATs to untrusted issuers.
13. **Use a verified `OpaqueTokenIntrospector` delegate** before custom audience/mapping logic.
14. Register the right `OpaqueTokenIntrospector` bean for each Spring Boot RS.
15. For multiple logical APIs in one process, use explicit `@Order`/`securityMatcher`/`@Qualifier`.
16. Always include a **fallback deny-all security chain** for paths outside protected matchers.
17. Test that request path rewrites/encoded slashes/forwarded headers cannot bypass chains.
18. The Gateway must never trust client-supplied `X-User`/`X-Tenant` headers.
19. Backends must use mTLS/network isolation or token/authenticated assertion verification when the gateway performs auth.
20. **Do not relay user ATs cross-resource**; use service tokens or AS-approved token exchange/delegation.
21. If using RFC 8693, verify AS support and the `sub`/`act`/aud/scope/consent contract.
22. **Do not use `client_credentials` tokens to forge user consent** for high-privilege APIs.
23. Every API still requires object/tenant authorization after scopes.
24. Distinguish user ATs, service ATs, refresh tokens, and OIDC ID tokens.
25. Use TLS/secret managers and rotate introspection credentials independently.
26. Enforce rate limits and concurrency guards at RS egress and AS ingress per caller.
27. Retry 429/5xx with deadlines, budgets, and jitter; never blindly retry `active:false`/AS caller 401s.
28. Never fail-open when the AS/Redis/cache cannot provide trustworthy token state.
29. Introspection caching must bind **issuer/resource/caller/policy** and TTL must not exceed `exp`.
30. Define per-RS revocation-to-denial SLOs and test multi-region replication lag.
31. Never resurrect revoked tokens from old snapshots during token/grant store failover.
32. Sender-constrained tokens must verify DPoP proof/mTLS certificate on every request.
33. Never serialize full `Authentication`, raw ATs, or introspection metadata into logs/responses.
34. Emit metrics per RS/issuer/resource using low-cardinality labels.
35. Test **`AT_O` at Payments**, **`AT_P` at Orders**, and missing/wrong-audience tokens.
36. Test proper 401/403/429/5xx/timeout handling for introspection and filter-layer errors.
37. Unit test the audience decorator, but **HTTP integration tests** must use an AS stub with real Bearer headers.
38. Test that each RS uses the right **introspection caller secret and AS policy**.
39. Test direct backend access, gateway header spoofing, and route matcher canonicalization.
40. Test token exchange for valid/invalid targets, scopes, user consent, actor, and expiration.
41. Test tenant switching, cross-tenant object access, and subject collisions across issuers.
42. Load test AS cold caches, token spraying, autoscaling, and retry storms.
43. Maintain runbooks for per-RS credential failures, token audience mismatches, and AS outages.
44. During migrations, enforce a **finite compatibility window** for legacy broad-audience ATs.
45. Remove legacy shared secrets, permissive scopes, and cross-resource bearer relays after cutover.
46. Periodically review audience/scope/AS client permissions by service ownership.

## 38. Conclusion

A **multi-API architecture** with opaque access tokens is not merely placing an API Gateway in front of microservices. It is an architecture of multiple **security boundaries**: **the Authorization Server issues tokens with specific resources/audiences**, each **Resource Server verifies tokens with the AS using its own identity**, checks **`aud` and `scope` for the specific API**, and then enforces **object/tenant permissions**. A token active at Orders does not automatically become a valid credential at Payments.

For applications sharing an AS, **giving each API its own audience and scopes** is usually the easiest choice to preserve least privilege. RFC 8707 provides a way for clients to specify the target resource; RFC 7662 enables the AS to verify tokens and **restrict introspection metadata per RS caller**. When Orders needs to call Payments, use an **AS-permitted service identity/delegated token** — RFC 8693 token exchange is an option if supported by the AS — instead of forwarding the client's Bearer token. Gateways, service mesh/mTLS, DPoP, caching, and rate limiting are all **supporting layers**, never reasons to skip audience and object authorization.

The design must also withstand **leaked tokens, revocation, AS outages, stale caches, multi-region lag, and simultaneous RS retries** without failing open. Proof of success is not merely “all APIs return 200 with a valid token,” but that **wrong-API tokens are rejected, wrong permissions are rejected, downstream calls do not relay unauthorized credentials, AS callers follow least privilege, and revoke-to-denial latency is measurable**.

## 39. References

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client/AS/RS roles, grants, and scopes.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer token presentation and `invalid_token`/`insufficient_scope` errors.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional claims, introspection caller authorization, metadata differences across protected resources, caching.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): `resource` parameter, `invalid_target`, audience restriction, warning on multi-audience tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): subject token, resource/audience, issued token, actor/delegation patterns.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint and grant considerations.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): key binding, proof validation, replay protections.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, sender-constrained tokens, and threat models.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): default introspection, `OpaqueTokenIntrospector`, custom principal/authority mapping.
- [Spring Security 6.5 — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html): route/matcher authorization.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract returning `OAuth2AuthenticatedPrincipal`.
- [Spring Security — Reactive Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux/`ReactiveOpaqueTokenIntrospector`.
