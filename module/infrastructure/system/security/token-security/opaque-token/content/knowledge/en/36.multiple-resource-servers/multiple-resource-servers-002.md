# Participating Resource Servers

## Learning Objectives

After completing the lesson **“Participating Resource Servers”** in the chapter **“Multiple Resource Servers”** of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, you will be able to:

- Accurately identify the **Authorization Server (AS)**, **OAuth Client**, **Resource Server (RS)**, API Gateway, Backend-for-Frontend (BFF), and microservices within a multi-API architecture.
- Distinguish the **Resource Server role** when a service **receives an access token** from the **OAuth Client role** when that same service **calls a downstream API**.
- List each participating RS, the **resources/APIs it protects**, identifiers/resource indicators, **audiences**, **scopes**, data permissions, and trust boundaries.
- Understand tokens issued by the AS for **a single RS**, **multiple RSs**, or exchanged via **OAuth 2.0 Token Exchange**; analyze benefits, limitations, and replay/cross-resource substitution risks.
- Describe how each RS verifies opaque access tokens via **RFC 7662 introspection**, and why `active:true` does not replace audience/scope/object authorization.
- Design **introspection caller credentials**, separate RS identities, issuers, tenants, caches, revocation, and SLOs across multiple RSs.
- Understand the role of gateways/meshes in centralized authentication, downstream delegation, and preventing backend bypass/forged identity headers.
- Apply Spring Security Resource Server to `orders-api`, `payments-api`, and other services with separate audience/scope policies.
- Build flow diagrams, responsibility tables, test matrices, and an onboarding checklist for a new RS.
- Recognize anti-patterns such as **“same AS means any token works everywhere”**, forwarding Bearer tokens with the wrong audience, sharing caches across callers, and failing open when the AS is unavailable.

> **Scope:** This lesson examines **OAuth 2.0 opaque access tokens**, typically verified by RSs via **RFC 7662 Token Introspection**, and how to manage **scopes, audiences, lifetimes, revocation, caching, and fault tolerance** in a multi-Resource-Server architecture. The APIs, endpoints, and tokens below are simulated only. RFC 7662 does not require every AS to return `aud`; requiring audience is a **policy between the AS and RS**. Spring Security configurations are examples for the Servlet stack; verify against your deployed version and AS contract.

## 1. What does “Participating Resource Servers” mean?

A **Resource Server** in OAuth 2.0 is a server hosting or serving **protected resources** and handling requests bearing an **access token** presented by a Client. It must decide whether a request is allowed to access the requested resource based on evidence from the AS and its own policies.

In a monolith, there may be a single RS serving multiple routes. In a distributed system, an OAuth Client may call multiple APIs:

- `orders-api`: read, create, and cancel orders.
- `payments-api`: check transaction status and create refunds.
- `inventory-api`: check and reserve inventory.
- `shipping-api`: create shipping orders.
- `profile-api`: read profile information.

**Each API can be a separate Resource Server** if it receives and verifies access tokens to protect its own resources. However, **a microservice is not automatically an RS just because it exists**. For instance, `email-worker` only consumes messages from a message queue and does not expose an OAuth-protected HTTP resource in this flow; it needs a different authentication/authorization model for message consumers.

### 1.1. Sample component list

| Component | Contextual OAuth role | Responsibility |
|---|---|---|
| **Authorization Server** | AS | Authenticates/authorizes per OAuth, issues access tokens, manages state and introspection. |
| **shopping-web** | OAuth Client | Requests access tokens with appropriate grants/resources and calls APIs. |
| **mobile-app** | Public OAuth Client | Uses Authorization Code + PKCE (per profile), does not hold confidential secrets like a backend. |
| **orders-api** | **Resource Server** | Protects orders, scopes `orders:read`, `orders:write`. |
| **payments-api** | **Resource Server** | Protects payments, scopes `payments:read`, `payments:refund`. |
| **inventory-api** | **Resource Server** | Protects inventory management, scopes `inventory:read`, `inventory:reserve`. |
| **api-gateway** | Edge proxy; *may* perform token validation/enforcement | Routes requests and may verify tokens; does not automatically replace all backend authorization. |
| **orders-api calling inventory-api** | orders-api is simultaneously an **OAuth Client** | Acquires/forwards a token **accepted by inventory-api** per the trust contract. |
| **message broker** | Not by default an OAuth RS in HTTP flows | Authenticates producers/consumers and topic permissions with its own policies. |

### 1.2. Questions to decide whether a service is an RS

For each component, ask:

1. Does the service **expose protected resources** to Clients or other services?
2. Do requests to the service present an **OAuth access token**?
3. Does the service **verify the token or trusted authorization evidence**?
4. Does the service have its own **audience, scope, subject/client, tenant, and object policies**?
5. If the service only accepts trusted identity context from a gateway, **who verified the token and protected the integrity of that context?**

If a backend solely trusts proxy headers in a protected pre-authentication architecture, name that pattern accurately; **do not assume it performs RFC 7662 introspection itself**.

### 1.3. Business names differ from security identifiers

`orders-api` is a human-readable service name. In AS registrations and resource indicators, URIs like these may be used:

~~~text
https://api.example.test/orders
https://api.example.test/payments
https://api.example.test/inventory
~~~

The audience value can be a URI or an identifier agreed in the AS–RS contract. **There is no mandatory rule that audience must always equal the service name or always equal the hostname**. What matters is an identifier that is **stable, unambiguous, issued by the AS, and matched exactly by the RS**.

## 2. Overview architecture with multiple Resource Servers

Suppose a retail system uses one AS and three main RSs.

~~~mermaid
flowchart LR
    U["Người dùng"] --> W["shopping-web OAuth Client"]
    W -->|"Authorization Code + PKCE"| AS["Authorization Server"]
    AS -->|"Opaque access token"| W
    W -->|"Bearer token O"| G["API Gateway"]
    G --> O["orders-api RS"]
    G --> P["payments-api RS"]
    G --> I["inventory-api RS"]
    O -->|"RFC 7662 introspection"| AS
    P -->|"RFC 7662 introspection"| AS
    I -->|"RFC 7662 introspection"| AS
    O --> DB1[("Orders DB")]
    P --> DB2[("Payments DB")]
    I --> DB3[("Inventory DB")]
~~~

The arrows `G → P` and `G → I` represent **routes that may exist**, not that token O is permitted to call all three. Each route/RS accepts only tokens permitted by contract.

### 2.1. There is no default “verify once, use for all APIs”

A Bearer token issued by the AS can be:

- Intended only for `orders-api`.
- Intended only for `payments-api`.
- Issued for **multiple audiences**, if the AS and each RS mutually accept that design.
- **Exchanged (token exchange)** when `orders-api` needs to call `inventory-api`.
- Narrowly scoped per service with an appropriate subject/client identity.

**A shared AS is a shared trust authority, not shared access permission.** Audience/scope identifies the target and action; domain authorization determines permissions on each object.

### 2.2. When the AS uses centralized token storage

The AS may store opaque handles in a database/token store:

~~~text
opaque_token_digest -> {
    issuer: auth-prod,
    client_id: shopping-web,
    subject: user-42,
    audience: ["orders-api"],
    scopes: ["orders:read"],
    issued_at: ...,
    expires_at: ...,
    revoked_at: null
}
~~~

The data above is a **logical model**; it does not claim the RFC mandates a database schema. The RS does not read the token store directly if the architecture uses introspection; the RS calls the AS per **RFC 7662** to receive metadata the AS permits exposing to the caller.

### 2.3. Separating control plane and data plane

- **Control plane:** AS Client registration, resource identifier definitions, scope catalog, token policies, issuance/revocation, introspection client authorization.
- **Data plane:** gateway and RS request execution, token/proof verification, scope and object authorization enforcement.
- **Operations/security plane:** TLS, certificate/secret rotation, caching, telemetry, incident response, revocation SLOs.

Confusing these three planes causes bugs: for example, trying to cut latency by **disabling checks at the RS**, or letting the gateway add an unprotected `X-Role: admin`.

## 3. Resource Server, Authorization Server, and OAuth Client

### 3.1. The AS issues tokens; it is not automatically the Resource Server for every API

The Authorization Server provides OAuth endpoints such as the token endpoint, introspection, and revocation. It may simultaneously expose its own APIs and act as an RS in another context, but **being the AS does not mean the AS is `orders-api` or `payments-api`**.

For opaque tokens:

~~~text
Client --> AS: xin access token
AS --> Client: opaque token
Client --> orders-api: Authorization: Bearer <token>
orders-api --> AS: POST introspection
AS --> orders-api: active/scope/aud/exp...
orders-api: quyết định route và quyền order
~~~

### 3.2. One service can hold two roles at the same time

`orders-api` is an **RS** when receiving requests from `shopping-web`. Yet when `orders-api` calls `inventory-api`, it is an **OAuth Client of `inventory-api`**.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as shopping-web
    participant O as orders-api RS & OAuth Client
    participant AS as Authorization Server
    participant I as inventory-api RS

    W->>O: Bearer tokenO (aud=orders-api)
    O->>AS: Introspect tokenO với orders-rs credential
    AS-->>O: active=true, aud=orders-api, scope=orders:read
    O->>O: Kiểm tra route + subject + order quyền
    O->>AS: Xin/đổi tokenI cho inventory-api theo policy
    AS-->>O: tokenI (aud=inventory-api, scope=inventory:read)
    O->>I: Bearer tokenI
    I->>AS: Introspect tokenI với inventory-rs credential
    AS-->>I: active=true, aud=inventory-api, scope=inventory:read
    I->>I: Kiểm tra resource/object policy
    I-->>O: Kết quả tồn kho có quyền truy cập
    O-->>W: Đơn hàng + trạng thái nghiệp vụ
~~~

**Important:** The step `O → AS request/exchange tokenI` is not automatic behavior of OAuth/Spring Security. It requires an **AS-supported grant or token exchange and appropriate Client registration**. Simply forwarding `tokenO` to `inventory-api` when `aud=orders-api` must result in rejection by `inventory-api`.

### 3.3. Client ID is not the Resource Server audience

Identifiers are normally distinct:

| Identifier | Example | Meaning |
|---|---|---|
| OAuth Client ID | `shopping-web` | Who requested the token. |
| RS caller client ID | `orders-rs` | Who is authorized to call the introspection endpoint. |
| Audience | `orders-api` | The API/resource for which the token was issued. |
| Subject | `user-42` | The subject referenced by the token per the grant. |
| Scope | `orders:read` | Action permissions granted in the token. |
| Issuer | `https://auth.example.test` | Trusted source AS per registration. |
| Tenant | `tenant-a` | Customer partitioning context per application. |

Do not confuse `client_id=shopping-web` with proof that a token is intended for `orders-api`; do not confuse `orders-rs` with the Client that requested the access token.

## 4. Participating Resource Server catalog: assets to manage

A multi-RS design should maintain a **resource inventory** before writing code.

### 4.1. Example inventory

| RS | Resource identifier understood by AS | Expected audience (example) | Key scopes | Data sensitivity |
|---|---|---|---|---|
| **orders-api** | `https://api.example.test/orders` | `orders-api` | `orders:read`, `orders:write`, `orders:cancel` | Orders, shipping addresses. |
| **payments-api** | `https://api.example.test/payments` | `payments-api` | `payments:read`, `payments:charge`, `payments:refund` | Payments, transactions. |
| **inventory-api** | `https://api.example.test/inventory` | `inventory-api` | `inventory:read`, `inventory:reserve` | Stock levels, stock reservations. |
| **shipping-api** | `https://api.example.test/shipping` | `shipping-api` | `shipping:read`, `shipping:create` | Shipments, addresses. |
| **profile-api** | `https://api.example.test/profile` | `profile-api` | `profile:read`, `profile:update` | Personal profiles. |

These URIs and scopes are illustrative, **not a real registry**. When implementing, you must specify:

- Owner and data classification of the RS.
- AS issuer/tenant/environment trusted by the RS.
- Accepted token format: opaque introspection or another profile.
- Expected audience/resource indicator and allowed scopes.
- How the RS authenticates when introspecting: `client_secret_basic`, mTLS, `private_key_jwt`, etc.
- Token lifetime/clock skew/cache TTL/revocation policy.
- Clients allowed tokens and grant types for that RS.
- Network path gateway ↔ RS and possibility of direct backend access.
- Rate limits, error contract, SLOs, and incident owner.

### 4.2. Why is an inventory needed?

Without an inventory, a new API might:

- Only add an overly generic `scope=read` and accidentally accept tokens from another API.
- Unintentionally share a confidential introspection credential across multiple RSs.
- Use `authenticated()` without checking `aud`.
- Share positive introspection caches across RSs with different caller policies.
- Point to staging AS or the wrong environment's issuer.
- Trust `X-User` from the gateway without checking for header spoofing.

The inventory is a **security contract** and the foundation for testing, observability, and onboarding.

### 4.3. Separating resource identifier from operational URLs

An RS may have multiple hostnames/replicas:

~~~text
Public route:
  https://api.example.test/orders

Internal service:
  http://orders-api.svc.cluster.local

Expected audience:
  orders-api
~~~

The same protected resource may run across many instances and have different internal URLs. **Do not infer audience from untrusted `Host` or `X-Forwarded-Host` headers**. Audience should come from policy configuration/AS registration, not from Client-controlled values.

## 5. Audience: the boundary between Resource Servers

### 5.1. Why is active not enough?

A token may be confirmed active by the AS yet intended for a different RS:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 1893492600
}
~~~

**`orders-api` must reject** the token above even if it carries `orders:read`. This is **cross-resource token substitution**: a token valid in state but invalid for the resource being called.

### 5.2. Audience format in introspection

Depending on the metadata agreed with the AS, `aud` may be represented as:

~~~json
{"aud": "orders-api"}
~~~

or:

~~~json
{"aud": ["orders-api"]}
~~~

A multi-audience response might be:

~~~json
{"aud": ["orders-api", "inventory-api"]}
~~~

**RFC 7662 does not require `aud` to be present in every response.** If the application requires audience to prevent token substitution and the AS does not provide it, you must arrange for the AS to return this field or have **equivalent trustworthy resource-binding evidence**. Never default `active:true` to mean audience “all APIs.”

### 5.3. Exact match validation

Correct logic:

~~~text
expectedAudience = serverPolicy.requiredAudience

if aud is String:
    accepted = aud == expectedAudience
else if aud is List of Strings:
    accepted = expectedAudience in aud
else:
    accepted = false

if not accepted:
    reject token for this Resource Server
~~~

This is pseudocode. Implementation must validate data types, malformed lists, and ensure issuer/AS trust. **Do not use string `contains`**: `orders-api-staging` contains `orders-api` but is not the same audience.

### 5.4. Scope does not replace audience

Suppose a token has `scope=orders:read`, but `aud=payments-api`. It is still **not** a token for `orders-api`. Conversely, `aud=orders-api` with only `payments:read` is likewise insufficient to read orders.

Rule:

~~~text
allow =
    active
    AND trustedIssuerAndTokenType
    AND audienceMatchesThisRS
    AND requiredScopeGranted
    AND subjectClientTenantObjectPolicyAllows
    AND senderConstraintSatisfiedIfRequired
~~~

### 5.5. Cross-environment and multi-tenant audience

Staging tokens must not automatically work in production because:

- They may use a **different issuer**.
- They may share the same audience name without sharing a trust boundary.
- They may have identical `client_id` or tenant labels.
- They might be returned active by an AS in the wrong environment if the RS misconfigures its issuer.

Policies should bind **trusted issuer + expected audience + environment/tenant context**. Never read an arbitrary issuer from the request, the opaque token string, or a Client-sent `X-Issuer`.

## 6. Resource Indicators (RFC 8707): Which API does the Client request a token for?

**RFC 8707 — Resource Indicators for OAuth 2.0** introduces the `resource` parameter so a Client can specify the protected resource it wants to access. The AS uses this signal per policy when issuing access tokens.

### 6.1. Example requesting a token for orders-api

An illustrative token endpoint request (assuming the Client already holds a valid authorization/grant):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<CODE_GIA_LAP>&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

**Note:** These are only the **key fields extracted** to explain `resource`. A real Authorization Code + PKCE flow also includes mandatory parameters such as `code_verifier` when using PKCE; do not use the abbreviated request above as a complete production template.

The AS may issue an **opaque token O** for the orders resource per its registry. The RS later introspects it to receive the AS-determined audience:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

`resource` in the request and `aud` in the response **do not have to be the identical string**; the AS defines the mapping from resource indicator to token audience. **The RS checks audience per contract**, rather than blindly copying `resource` from the Client.

### 6.2. Can multiple resources be requested?

RFC 8707 allows specifying resource indicators and the AS may process the request according to policy. If an access token is issued for **multiple resources**, all involved RSs must have an explicit policy accepting it.

Risks of multi-audience tokens:

- A token leaked at one API can be reused at the other APIs in the audience set.
- Permission scope/lifetime is often harder to keep narrow.
- Token leakage at gateways, logs, or one service yields a larger blast radius.
- Scopes are easily confused with the specific resource origin.

**Prefer narrowly scoped single-audience tokens** when feasible. Multi-audience is a design decision, not an automatic feature on every AS.

### 6.3. Access tokens cannot be reused broadly at will

If a Client originally requested a token for `orders-api`, then wants to call `payments-api`, it must not simply “change the API URL” and keep sending the orders token. It needs to **request a new token for the right resource** via an appropriate grant, or use token exchange/delegation if supported by the AS.

### 6.4. Token endpoint and introspection endpoint are distinct

- **Token endpoint:** Client requests an access token per grant.
- **Introspection endpoint:** RS queries the status of an issued token.
- **Revocation endpoint:** Client/authorized caller asks the AS to revoke a token per policy.

Do not use RFC 7662 introspection to “request a new audience.” It is not designed to turn an orders token into a payments token.

## 7. Scopes and permissions of each RS

Scopes express **granted permissions** that an API may use during authorization. Scope names should generally be clear per domain to avoid confusion.

### 7.1. Illustrative scope catalog

| Resource Server | Scope | Meaning |
|---|---|---|
| `orders-api` | `orders:read` | Read permitted order information. |
| `orders-api` | `orders:cancel` | Request order cancellation when state and subject allow. |
| `payments-api` | `payments:read` | View permitted payment status. |
| `payments-api` | `payments:refund` | Request a refund within business policy. |
| `inventory-api` | `inventory:read` | Read permitted stock levels. |
| `inventory-api` | `inventory:reserve` | Reserve stock per permitted warehouse/permission. |
| `profile-api` | `profile:update` | Update the permitted subject's profile. |

This is an example catalog, not standard OAuth scopes. The AS determines granted scopes based on Client registration, consent, grant, resource, and policy.

### 7.2. Route-level scope does not replace object policy

A token with `orders:read` still **does not** allow `user-42` to read `order-123` belonging to `user-99`/`tenant-b` if data permissions forbid it.

A complete check typically operates at two layers:

1. Spring Security route: `hasAuthority("SCOPE_orders:read")`.
2. Domain service: checks **subject, tenant, order owner, order status, and operation**.

Do not treat `orders:read` as permission to read data across all tenants.

### 7.3. Identical scope names across two RSs easily cause confusion

If both `orders-api` and `payments-api` use a generic scope `read`, a flawed policy checking only `SCOPE_read` can confuse permission origins. The **audience check** must remain the primary boundary; using domain-specific namespaces like `orders:read` reduces misconfiguration and aids auditing.

### 7.4. Overly broad scopes

A token having:

~~~text
aud = ["orders-api", "payments-api", "inventory-api"]
scope = "orders:read payments:refund inventory:reserve"
~~~

creates a large attack surface. If a Client only needs to read an order, granting `refund`/`reserve` expands the blast radius upon token compromise. Apply **least privilege**, appropriate TTLs, and require separate audiences/permissions for sensitive operations.

## 8. Do not forward Bearer tokens with the wrong audience

Suppose `shopping-web` calls `orders-api` with Token O:

~~~text
Token O:
    active=true
    aud=["orders-api"]
    scope="orders:read"
~~~

`orders-api` needs to call `inventory-api` to check stock. Two incorrect approaches:

~~~http
GET /api/inventory/sku-1 HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <TOKEN_O_DANH_CHO_ORDERS>
~~~

or:

~~~text
inventory-api:
    cùng AS và token active=true -> allow
~~~

**`inventory-api` must reject**, because Token O lacks the `inventory-api` audience.

### 8.1. Three valid strategies to distinguish

| Strategy | Condition | Security notes |
|---|---|---|
| **Request another token for inventory** | `orders-api` has an appropriate OAuth Client registration/grant. | Token I has narrow audience/scopes/expiry. |
| **RFC 8693 Token Exchange** | AS supports and permits exchange/delegation. | Binds subject/actor, requested resource, scope, and audience. |
| **Forward a token already valid for inventory** | The original token was already issued by the AS for inventory (possibly multi-audience) and policy allows it. | Never infer audience; blast radius and propagation must be evaluated. |

There is no universal rule that every service-to-service call must use token exchange. The design depends on **user delegation**, workload identity, AS capabilities, and actor-tracking requirements.

### 8.2. Confused deputy risk

A Client lacking permission to call `payments-api` could exploit `orders-api` — a higher-privilege service — to make `orders-api` perform an unauthorized payments operation.

Mitigations:

- `orders-api` checks the **caller's permission** for the action before calling downstream.
- The downstream token contains only permissions needed for the specific request.
- Enforce actor/subject/delegation semantics when acting on-behalf-of.
- `payments-api` verifies the token has the right **payments** audience and scope, then applies business policy.
- Never expose a generic `POST /proxy` endpoint that calls arbitrary downstreams with a powerful service credential.

### 8.3. Caller identity and user identity are not the same

When `orders-api` calls `inventory-api`, it may be necessary to distinguish:

~~~text
subject = user-42          // Người dùng mà request đang phục vụ.
actor = orders-api         // Dịch vụ thực hiện cuộc gọi downstream.
client = orders-service    // OAuth Client xin token.
aud = inventory-api
scope = inventory:read
~~~

The exact representation of `subject`/`actor` depends on the token profile and AS contract. **Do not arbitrarily place `user-42` in an `X-User` header and treat it as proof of delegated authorization**.

## 9. Resource Server acting as OAuth Client: downstream calls

When `orders-api` receives a request from `shopping-web`, it is a **Resource Server**. When `orders-api` needs to call `inventory-api`, it simultaneously acts as an **OAuth Client** of `inventory-api`. These two roles use **two distinct token contexts and policies**.

### 9.1. The original token does not automatically work downstream

~~~text
shopping-web -> orders-api:
  Token O: aud=["orders-api"], scope="orders:read"

orders-api -> inventory-api:
  Token I: aud=["inventory-api"], scope="inventory:read"
~~~

If `orders-api` forwards Token O as a Bearer token to `inventory-api` when that token only has the `orders-api` audience, `inventory-api` **must reject it**. Sharing the same Authorization Server and the same user does not alter the audience.

### 9.2. Three ways to obtain downstream credentials

| Method | Condition | Required safeguards |
|---|---|---|
| Request a new token via Client Credentials | `orders-service` is registered at the AS as a confidential Client allowed to call inventory. | Token represents the workload, does not automatically carry user permissions; narrow scope/aud. |
| Token Exchange per RFC 8693 | AS supports the grant and permits subject/actor delegation. | Constrain resource/scope and subject/actor policy, audit. |
| Forward a multi-audience token | Token was already issued by the AS for both orders and inventory, and both RSs allow it. | Larger blast radius; replay and permissions must be assessed. |

There is no rule that every service-to-service call must use token exchange. The choice depends on **on-behalf-of user** requirements, workload permissions, and AS capabilities.

### 9.3. Example of Token Exchange with a dedicated resource

When the AS supports RFC 8693 and RFC 8707, an illustrative HTTP request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_SERVICE_OAUTH_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<TOKEN_O>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&requested_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fapi.example.test%2Finventory&scope=inventory%3Aread
~~~

Fields to understand:

- **subject_token:** Token representing the subject/authorization presented to the AS.
- **subject_token_type:** Type of the input token.
- **requested_token_type:** Type of the requested token.
- **resource:** Desired protected resource.
- **scope:** Requested permissions; the AS is not obligated to grant permissions beyond policy.
- **Client authentication:** `orders-service` must be authorized to perform the exchange.

The AS may respond:

~~~json
{
  "access_token": "<OPAQUE_TOKEN_I>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 180,
  "scope": "inventory:read"
}
~~~

When `inventory-api` introspects token I, the metadata may carry the `inventory-api` audience, subject, and client/actor per the AS contract. **Do not assume every AS supports RFC 8693 out of the box or uses identical actor metadata.** The 180-second lifetime is illustrative only.

### 9.4. Confused deputy

Suppose a Client only has permission to read orders, yet tricks `orders-api` into requesting a refund at `payments-api` using a **high-privilege service token**. If `orders-api` fails to check the caller's authorization for that action, it can become a **confused deputy**.

Defense in depth:

1. `orders-api` verifies the subject/client is authorized to request the action.
2. The downstream token contains only the required resource/scope.
3. The AS validates delegation/actor policy.
4. `payments-api` validates its own audience and scope.
5. `payments-api` continues checking permissions on the payment object, tenant, and transaction state.
6. No arbitrary proxy endpoint allows calling any backend with a powerful credential.

### 9.5. Revoking the original token and exchanged tokens

Revoking Token O **does not automatically** revoke every exchanged Token I. Parent–child token revocation relationships depend on grant/session linkage and AS policy. If the product requires invalidating all downstream permissions upon logout, you must design and test **revoke propagation**.

## 10. Each Resource Server has its own introspection context

### 10.1. Same RFC 7662 endpoint, different caller identities

`orders-api` calls the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<TOKEN_O>&token_type_hint=access_token
~~~

`payments-api` calls the AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <PAYMENTS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<TOKEN_P>&token_type_hint=access_token
~~~

**These credentials authenticate the Resource Server when querying introspection**, distinct from the Client credential that requested the token. Depending on AS registration, deployments may use Basic, mTLS, or another method.

### 10.2. The AS may return metadata based on caller permissions

For example, Token O has audience `orders-api`. `orders-rs` is authorized by the AS to introspect it:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

`payments-rs` may receive `active:false` or different metadata depending on AS caller authorization. **Do not assume all introspection callers receive identical responses**. If the AS returns `active:true` to `payments-rs` with audience `orders-api` only, `payments-api` must still reject it.

### 10.3. AS introspection caller authorization

Separate identities bring clear benefits:

| RS caller | Illustrative introspection permissions | Operations |
|---|---|---|
| `orders-rs` | Metadata for tokens permitted with `orders-api`. | Separate credential/rotation. |
| `payments-rs` | Metadata suited to `payments-api`, potentially stricter policy. | Separation of duties and audit. |
| `inventory-rs` | Metadata for tokens intended for inventory. | Separate rate limits and caller identity. |

AS filtering by audience/caller is **a specific design choice**, not supported by every AS out of the box. **The RS must always independently enforce expected audience, route scopes, and object permissions** per contract.

### 10.4. Three outcome groups to distinguish

| HTTP/Introspection outcome | Meaning |
|---|---|
| HTTP 200, Boolean `active:true` | Token confirmed active by AS for this caller; continue checking RS policies. |
| HTTP 200, Boolean `active:false` | Token inactive per AS/caller; reject. |
| HTTP 401/403 caller, 429/5xx, timeout, or malformed JSON | **Cannot verify** fresh state; fail closed. |

An AS HTTP 401 caused by an invalid `orders-rs` credential **does not prove** the user's Token O was revoked. Do not convert every dependency error into `invalid_token` and trigger a refresh storm.

### 10.5. Do not confuse Client ID, subject, and RS caller

~~~text
client_id=shopping-web      // OAuth Client đã xin token.
sub=user-42                 // Subject theo grant.
aud=orders-api              // Protected resource mục tiêu.
caller_id=orders-rs          // Identity dùng để introspect token.
issuer=auth-production       // AS nguồn tin cậy.
~~~

In a multi-RS system, keeping these identifiers distinct prevents **identity confusion** bugs. Never use `client_id` in place of audience or assign `ROLE_ADMIN` from a user-facing subject string.

## 11. Introspection cache and revocation with multiple participating RSs

### 11.1. Each RS may see token state at different times

When the AS issues a token for multiple audiences and RSs cache introspection metadata, each RS may have **different data freshness**.

~~~text
10:00:00  orders-api introspect Token M -> active=true; cache 30s.
10:00:04  inventory-api introspect Token M -> active=true; cache 20s.
10:00:10  AS revoke Token M.
10:00:25  inventory-api cần introspect lại -> active=false.
10:00:30  orders-api cần introspect lại -> active=false.
~~~

The timeline is illustrative only; AS replica lag, invalidation events, in-flight requests, and network issues can alter delays. **Revocation at the AS does not mean every RS stops accepting the token in the exact same millisecond.**

### 11.2. TTL is bounded by token expiration

\[
TTL_{effective}=\max(0,\min(TTL_{approved},exp-now))
\]

If `exp` is absent (RFC 7662 makes metadata optional), positive caching still requires a finite TTL by policy. Cache hits must still check:

- Trusted issuer and matching **RS caller**.
- Expected audience of this RS.
- Scope for the current route.
- Token type/expiry/sender binding when required.
- Current subject/tenant/object access.

Never extend cached `active:true` past `exp` or past TTL just because the AS is down.

### 11.3. Cache namespace by trust boundary

A conceptual cache key:

~~~text
namespace = {
    trustedIssuerId,
    resourceServerId,
    introspectionCallerId,
    tenantContext,
    tokenTypePolicy,
    validationPolicyVersion
}

key = HMAC_SHA256(cacheSecret, encode(namespace, rawOpaqueToken))
value = {trustedMetadata, checkedAt, expiresAt}
~~~

The AS can return **different metadata per caller**, so do not use an `orders-rs` entry to authorize requests at `payments-rs` if caller policies differ. The HMAC secret must be managed securely, and raw tokens must never appear in keys visible in logs/APM/metric labels.

### 11.4. Negative cache

A valid `active:false` result may be cached briefly per AS policy. However:

- Never store HTTP 401 caller, 429/5xx, timeouts, or TLS errors as `active:false`.
- An overly long negative TTL can reject newly issued tokens when an AS replica lags.
- Negative entries also require a caller/issuer/tenant namespace.

### 11.5. Revoking the original token and exchanged tokens

~~~text
Token O (aud=orders-api)
    |
    +-- AS exchange --> Token I (aud=inventory-api)
~~~

If Token O is revoked, whether Token I is automatically revoked depends on **AS grant linkage and token exchange policy**. Never assume automatically. For on-behalf-of flows, determine:

1. Is Token I bound to O's grant/user session?
2. On logout/revocation, which tokens does the AS mark inactive?
3. Do invalidation events reach the right RS caches?
4. If the AS is unavailable, how do RSs handle cache misses?
5. What is the measured SLO from revoke commit until **all necessary RSs** reject the token?

### 11.6. AS outage in a multi-RS system

| Condition | `orders-api` | `payments-api` | `inventory-api` |
|---|---|---|---|
| AS down, Token O only for orders, orders cache still within TTL | Can use cached metadata and check policies. | Still rejects wrong aud; does not use orders cache. | Still rejects wrong aud. |
| AS down, brand-new unintrospected token | Fail closed. | Fail closed. | Fail closed. |
| AS down, cache expired | Fail closed. | Fail closed. | Fail closed. |
| AS caller credential for `payments-rs` revoked | Does not automatically affect orders token state. | Cannot introspect; fails closed without valid unexpired evidence. | Does not infer token inactive. |

**Do not reroute requests to another RS simply because that RS holds a token cache**. Availability and resource authorization are two separate concerns.

## 12. API Gateway, Service Mesh, and backends: who authenticates?

### 12.1. The Gateway can be a shared enforcement point

A gateway can introspect tokens before routing:

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer access token"| G["Gateway: optional token validation"]
    G --> O["orders-api"]
    G --> P["payments-api"]
    G --> I["inventory-api"]
    G -->|"RFC 7662"| AS["Authorization Server"]
~~~

Two common architectures exist:

| Architecture | How does the backend verify? | Risks |
|---|---|---|
| **Each RS validates Bearer** | Backend receives the token and self-introspects/validates against expected aud. | Extra HTTP calls, but explicit trust boundaries. |
| **Gateway pre-authentication** | Gateway validates and forwards a **trusted internal assertion** to the backend. | Forged headers, stale claims, gateway bypass if the channel is unprotected. |

There is no mandatory rule that a gateway must be an RS or that RSs must re-introspect behind a gateway. The decision must be **explicitly documented**, with verified trust boundaries, audience checks, and backend authorization.

### 12.2. Client-sent `X-User` and `X-Scope` are untrusted

~~~http
GET /api/payments/789 HTTP/1.1
Host: api.example.test
X-User: admin
X-Scope: payments:refund
X-Audience: payments-api
~~~

An attacker can send these headers. If the backend trusts them directly, an authentication bypass occurs. A pre-authentication architecture requires:

- Stripping identity headers from inbound Clients at trusted ingress.
- Creating assertions only after the gateway has verified the token and policies.
- Ensuring integrity via mTLS, signed assertions, or an authenticated channel.
- Blocking direct backend access that bypasses the trusted path.
- Binding assertions to the right audience/backend, lifetime, and subject/actor.
- Domain services still checking object/tenant permissions.

### 12.3. Workload mTLS alone is not user delegation

A service mesh can verify `orders-service` via mTLS. That proves workload/network identity, **not that `user-42` is authorized to issue a refund**.

A downstream request may need both:

~~~text
Workload identity: orders-service (mTLS)
OAuth token: sub=user-42, aud=payments-api, scope=payments:read
Domain policy: user-42 được xem payment-789?
~~~

Do not replace OAuth audience/scope checks with calls from a “trusted internal network.”

### 12.4. Multiple Authorization headers

If a gateway appends an Authorization header while the Client already sent Bearer, HTTP stacks may handle duplicate headers differently:

~~~http
Authorization: Bearer <TOKEN_O>
Authorization: Basic <PROXY_CREDENTIAL>
~~~

There must be **one clear header contract**, detecting and rejecting ambiguity before layers parse headers differently. Do not arbitrarily pick “the last Bearer header” or strip schemes and try introspecting all of them.

### 12.5. Direct backend bypass

An internal URL such as `http://orders-api.svc.cluster.local` can bypass the gateway. If the backend does not authenticate itself and trusts unprotected headers, this is a severe entry point.

Network policies, service identity, and authentication checks (or trusted assertion validation) are needed for direct paths. Test from an environment capable of calling the backend without going through the gateway to ensure permissions cannot be spoofed.

## 13. Resource Server registrations and governance workflows

A new RS is not just a new route in the API Gateway. It is **a security asset** requiring an owner, AS policy, credentials, and tests.

### 13.1. Registration checklist with the Authorization Server

1. Identify the RS and resource URI per RFC 8707 if supported by the AS.
2. Define expected audience and how the AS emits `aud` in introspection metadata.
3. Define the scope catalog per endpoint/action.
4. Identify OAuth Clients permitted to request tokens for the RS; grant types/consent.
5. Register introspection caller credentials for the RS.
6. Restrict which token types/resources the caller can introspect per AS capability.
7. Define token lifetimes, revocation semantics, and sender binding (DPoP/mTLS) if applicable.
8. Separate issuers/tenants/environments; never use staging secrets in production.
9. Decide cache TTL/negative cache/invalidation and security SLOs.
10. Build acceptance tests using Token O from another RS and tokens belonging to this RS.

### 13.2. Client–Resource permission matrix

| OAuth Client | `orders-api` | `payments-api` | `inventory-api` |
|---|---|---|---|
| `shopping-web` | `orders:read`, corresponding user permissions. | Not by default; only when granted by AS per flow/consent. | Not by default. |
| `mobile-app` | `orders:read` if granted by AS. | `payments:read` if granted by AS. | Not by default. |
| `orders-service` workload | May call its own APIs per separate contract. | Not automatically granted `payments:refund`. | `inventory:read` per Client Credentials/exchange policy. |
| `finance-worker` | Not by default. | `payments:read`/refund per least privilege and business rules. | Not by default. |

The table is a **design example**, not a real ACL. The AS should not allow all Clients to request every resource/scope simply because they share a tenant.

### 13.3. Separating production and staging

A production RS must accept only the **trusted production AS issuer** and configured expected audiences. Even if the staging AS returns `active:true` for a staging token, the production RS must not treat that result as valid evidence if issuer/tenant trust forbids it.

With opaque tokens, **never guess the issuer from the shape of the token string**. Select the trusted AS based on server config, route, or trusted tenant context, not a self-asserted `X-Issuer`.

### 13.4. Ownership map

- **Identity/AS team:** resource registration, Client grants, token issuance/revocation, introspection endpoint/caller policies.
- **RS/API team:** expected audience, scope/route/object rules, caching, and error handling.
- **Gateway/platform:** routing, mTLS, header hygiene, backend reachability, and observability.
- **Security:** threat model, incident response, token/secret leakage, and revocation SLOs.
- **SRE:** AS high availability, retry/breaker capacity, and regional failure recovery.

Each RS needs a clear owner to respond to audience mismatches, introspection caller 401s, or stale caches.

## 14. Spring Security Resource Server: per-API configuration

### 14.1. Two applications, two expected audiences

A Spring Boot Servlet project can configure **`orders-api`**:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
security:
  expected-audience: orders-api
~~~

The **`payments-api`** application:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: payments-rs
          client-secret: ${PAYMENTS_RS_INTROSPECTION_SECRET}
security:
  expected-audience: payments-api
~~~

Same AS URI, yet **different introspection callers**. `security.expected-audience` is a **custom property**: Spring Boot **does not automatically enforce** audience validation simply because the property exists. Secrets must be injected from a secret manager; never store plaintext in repositories, traces, or images.

### 14.2. `AudienceCheckingIntrospector` shared across RSs

You can use an `OpaqueTokenIntrospector` decorator to enforce issuer/audience policy after the standard implementation verifies the opaque token.

~~~java
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException(
                "Expected resource server audience is required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(token);

        Object aud = principal.getAttribute("aud");
        boolean accepted = false;

        if (aud instanceof String) {
            accepted = expectedAudience.equals(aud);
        } else if (aud instanceof Collection<?>) {
            Collection<?> values = (Collection<?>) aud;
            accepted = !values.isEmpty()
                && values.stream().allMatch(String.class::isInstance)
                && values.contains(expectedAudience);
        }

        if (!accepted) {
            throw new BadOpaqueTokenException(
                "Token audience is not accepted by this resource server");
        }
        return principal;
    }
}
~~~

**Key points:**

- The decorator only reads `aud` from a **principal created by a trusted introspector**, never from Client headers.
- Perform **exact string** matching, not `contains` on an audience string.
- Missing/wrongly typed audiences are rejected per the illustrative policy.
- In production, also verify issuer/AS trust, token type, expiry, sender-binding profile, scopes, and tenant context.
- Each application injects its expected audience from its own **server-side config**.
- `BadOpaqueTokenException` must travel through the proper authentication failure path; test 401 responses per version.

### 14.3. Avoiding bean dependency cycles

A common wiring mistake is:

~~~java
// ANTIPATTERN: Bean kiểu này dễ tự inject chính nó.
@Bean
OpaqueTokenIntrospector introspector(OpaqueTokenIntrospector delegate) {
    return new AudienceCheckingIntrospector(delegate, "orders-api");
}
~~~

If Spring only sees the single `OpaqueTokenIntrospector` bean currently being created, the configuration can cause a **circular dependency** or bean ambiguity.

Principled safe wiring pattern:

~~~text
trustedDelegate = framework-provided RFC7662 introspector
                configured with URI + RS caller credentials

audienceChecked = new AudienceCheckingIntrospector(
    trustedDelegate, expectedAudience)

SecurityFilterChain uses audienceChecked.
~~~

Build the delegate using the implementation/constructor/builder **appropriate for your Spring Security version**. Use `@Qualifier` when there are multiple introspector beans; **do not rely on inferred bean names**. Do not make another raw HTTP `RestClient` call just to check audience when a decorator meets the requirement.

### 14.4. `SecurityFilterChain` for `orders-api`

**Position in the pipeline:** In Spring Security Servlet Resource Server, `BearerTokenAuthenticationFilter` collaborates with `BearerTokenResolver` to extract the credential from `Authorization: Bearer ...`; `OpaqueTokenIntrospector` then verifies the opaque token via the AS. RSs may use the same filter/framework type, yet must have **separate expected audiences, scopes, caller credentials, and domain policies**. The filter accepting a Bearer header alone cannot prove the token belongs to `orders-api`; the audience check is still mandatory.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain ordersApi(
        HttpSecurity http,
        OpaqueTokenIntrospector audienceChecked) throws Exception {

    http
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .httpBasic(AbstractHttpConfigurer::disable)
        .formLogin(AbstractHttpConfigurer::disable)
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                .hasAuthority("SCOPE_orders:cancel")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque ->
                opaque.introspector(audienceChecked)));

    return http.build();
}
~~~

This is an **illustrative configuration for the `orders-api` application**, not something to copy into `payments-api` with only URLs changed. `payments-api` must have **its own scopes, policy, audience, and credentials**.

Note that `csrf.disable()` is suitable only for pure Bearer APIs **that do not rely on browser-sent cookies/sessions**. BFF/hybrid apps require their own CSRF threat model.

### 14.5. `SecurityFilterChain` for `payments-api` by its own domain

Illustrative policy table:

| Route | Required authority | Domain authorization |
|---|---|---|
| `GET /api/payments/{id}` | `SCOPE_payments:read` | Subject/client is permitted to view the payment ID. |
| `POST /api/payments/{id}/refund` | `SCOPE_payments:refund` | Refund permissions, transaction state, limits, and audit. |
| `GET /api/orders/{id}` on `payments-api` | Not part of this API | `denyAll` or route does not exist. |

**Do not let `payments-api` use `SCOPE_orders:read` instead of `SCOPE_payments:read`**, or use `anyRequest().authenticated()` to leave routes without policies.

### 14.6. Outbound client of `orders-api` is not inbound RS config

When `orders-api` calls `inventory-api`, it needs an OAuth Client registration and an HTTP client supporting token acquisition/exchange if permitted by the AS. **Never use the RS introspection secret as a downstream Bearer access token**. The RS secret only authenticates `orders-rs` when calling AS introspection.

### 14.7. Servlet and Reactive

The code here illustrates Servlet `OpaqueTokenIntrospector`. With Spring WebFlux, use `ReactiveOpaqueTokenIntrospector` and the corresponding reactive security configuration. Never run blocking introspection on the Reactor event loop; resilience/timeouts/caching are still needed, though implemented differently.

## 15. Multi-RS architectural scenarios

### 15.1. One Client calling two independent APIs

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shopping-web
    participant AS as Authorization Server
    participant O as orders-api RS
    participant P as payments-api RS

    C->>AS: Xin access token cho orders resource
    AS-->>C: Token O (aud orders-api)
    C->>O: Bearer Token O
    O->>AS: Introspect với orders-rs credential
    AS-->>O: active=true aud orders-api
    O-->>C: Order data (sau policy)

    C->>AS: Xin access token cho payments resource
    AS-->>C: Token P (aud payments-api)
    C->>P: Bearer Token P
    P->>AS: Introspect với payments-rs credential
    AS-->>P: active=true aud payments-api
    P-->>C: Payment data (sau policy)
~~~

The AS can use resource indicators/scopes to issue narrow tokens. Even for the same subject, Token O and Token P can have different lifetimes, scopes, and revocation states.

### 15.2. Client sends Token P to `orders-api`

Request:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <TOKEN_P_DANH_CHO_PAYMENTS>
~~~

The AS may return `active:true` because Token P is not expired. `orders-api` must reject it because `aud=payments-api`. If the implementation only checks active and `authenticated()`, this is cross-resource substitution.

### 15.3. Payment action calls `inventory-api`

A refund workflow may require updating inventory. When `payments-api` calls `inventory-api`, it needs an **inventory-audience token** per service-client/delegation policy. `inventory-api` does not accept Token P merely because the request originated from `payments-api`.

### 15.4. Accessing APIs with a multi-audience token

The AS may issue:

~~~json
{
  "active": true,
  "aud": ["orders-api", "inventory-api"],
  "scope": "orders:read inventory:read",
  "sub": "user-42"
}
~~~

Two RSs may accept the same token if policy allows. However, the organization must weigh:

- A token leaked at one service can be replayed at the other service.
- Scopes must be constrained per resource.
- Token expiry and revocation impact multiple RSs.
- Caches/introspection callers must never be mixed.
- Logging/telemetry in any service can expose credentials across multiple APIs.

### 15.5. API Gateway authenticates and backend drops object permissions

If the gateway verifies Token O and sets `X-User=user-42`, the backend must still check that the **order ID belongs to `user-42`**. If the backend blindly trusts unsigned headers on a direct access path, an attacker can spoof the subject.

### 15.6. AS token store failure

One RS has cached metadata still within TTL, while another RS hits a cache miss. The RS with a cache hit may continue within approved constraints; the RS with a cache miss must **fail closed**. Never ask the gateway to reuse an old principal from another RS to grant access when the AS is down.

## 16. Multi-Resource-Server test matrix

The matrix below lists **security conditions to prove**, without assuming all errors are handled out of the box by unconfigured Spring Security.

| ID | Scenario | Expected outcome |
|---|---|---|
| **M01** | Token O active, `aud=orders-api`, `scope=orders:read` to orders. | Passes token/aud/scope, subject to object policy. |
| **M02** | Token O to `payments-api`. | Payments rejects wrong audience. |
| **M03** | Token P active, `aud=payments-api` to `orders-api`. | Orders rejects. |
| **M04** | Token O `active:false`. | RS rejects token. |
| **M05** | Token O active, missing `aud` in AS response. | Reject if audience is a required contract. |
| **M06** | `aud=orders-api-staging` to production orders. | No prefix-matching. |
| **M07** | `aud=["orders-api","inventory-api"]`. | Each RS accepts only if AS/RS policy permits, with separate scopes. |
| **M08** | `aud` as integer/object. | Reject metadata violating the contract. |
| **M09** | Token has scope `orders:read` but `aud` payments. | Orders still rejects. |
| **M10** | Token has right `aud` orders but scope `payments:read`. | Does not grant `orders:read`. |
| **M11** | Token has right `aud`, scope `orders:read:any`. | No substring-match for `orders:read`. |
| **M12** | Token has right `aud`/scope but object belongs to another tenant. | Domain policy denies 403/404. |
| **M13** | Token expired even though AS cache was previously active. | RS rejects after exp. |
| **M14** | Token revoked while RS positive cache is within TTL. | Measure revocation SLO/invalidation; do not extend past TTL. |
| **M15** | AS down and cache miss. | Fail closed, no fake principal. |
| **M16** | AS down and cached token already expired. | Fail closed, no default stale-if-error. |
| **M17** | AS HTTP 401 wrong caller credential. | Dependency error; do not automatically assume user token is inactive. |
| **M18** | AS HTTP 429/500/503. | Bounded retry if appropriate, fail closed. |
| **M19** | AS returns `active:"true"` string. | Reject schema, do not coerce to Boolean true. |
| **M20** | Client requests `resource=orders` but token `aud=payments`. | RS checks AS metadata, does not trust requested resource. |
| **M21** | Client requests unregistered `payments:refund` scope. | AS does not grant beyond grant/resource policy. |
| **M22** | Client sends Token O to inventory without inventory `aud`. | Inventory rejects. |
| **M23** | Orders uses Client Credentials to get inventory Token I. | Inventory accepts only if aud/scope/workload policy is right. |
| **M24** | Token Exchange from Token O to Token I per policy. | AS validates subject/actor, resource, scope; inventory validates Token I. |
| **M25** | AS does not support RFC 8693. | Do not assume grant exists; design another flow. |
| **M26** | Token Exchange requests higher scope than allowed. | AS denies per policy. |
| **M27** | User lacks permission while `orders-service` holds a strong token. | Prevent confused deputy. |
| **M28** | Revoke Token O while Token I remains active per AS policy. | Enforce/test descendant revocation contract; do not assume automatically. |
| **M29** | Refresh token sent to inventory as Bearer API token. | Rejected. |
| **M30** | Orders uses RS introspection credential as downstream Bearer. | Rejected; credentials serve different purposes. |
| **M31** | `orders-rs` tries to introspect Token P. | Do not assume active for orders; enforce caller policy and aud check. |
| **M32** | `payments-rs` cache uses `orders-rs` metadata. | Prevent cross-caller cache contamination. |
| **M33** | Staging issuer token arrives at production. | Reject per issuer/environment policy. |
| **M34** | Client sends `X-Issuer` to pick AS. | Never use untrusted URL/issuer. |
| **M35** | Client sends `X-Audience` set to `orders-api`. | Does not override expected audience. |
| **M36** | Client sends `X-User=admin` through gateway. | Strip/spoof protection; backend never trusts self-asserted headers. |
| **M37** | Backend called directly bypassing gateway. | No authentication/policy bypass. |
| **M38** | Gateway validates token while backend drops object policy. | Test detects unauthorized object access. |
| **M39** | Service mesh mTLS without delegated user token. | Does not automatically grant user-specific permissions. |
| **M40** | DPoP-bound token sent without proof. | Reject per sender-binding profile. |
| **M41** | mTLS-bound token used with wrong certificate. | Reject binding. |
| **M42** | Multi-audience token leaked in orders logs. | Incident assesses replay risk across all RS audiences. |
| **M43** | AS revokes Token M across 2 RS caches at different times. | Measure max revocation propagation lag. |
| **M44** | One RS changes policy version while old cache remains. | Revalidate/invalidate per policy. |
| **M45** | RS secret rotated on only one pod. | Pod failing introspection fails closed; classify AS caller 401. |
| **M46** | Gateway adds a second Authorization header. | Reject ambiguous header handling. |
| **M47** | An RS points to the AS token endpoint by mistake. | Reject schema differing from introspection. |
| **M48** | Public health route when AS is down. | Public policy works; protected routes still deny without evidence. |
| **M49** | Service updates scope catalog before AS issues it. | Do not automatically map new scope into permission. |
| **M50** | New RS added while old tokens lack new audience. | New RS rejects; never auto-accepts just for sharing the AS. |
| **M51** | JWT access token sent to opaque-only RS. | Handle per token contract; never pick decoder by counting dots. |
| **M52** | Opaque token case lowercased by proxy. | Token is altered; regression test catches it. |
| **M53** | Introspection cache key exposes raw token in metrics. | Redaction/security test catches it. |
| **M54** | Resource identifier has multiple URLs/aliases. | Clear AS–RS mapping; never infer audience from forged Host. |
| **M55** | Multi-audience token has `payments:refund` and `orders:read` scopes. | Each RS enforces audience+scope+domain; assess blast radius. |
| **M56** | `orders-service` calls inventory with user-delegated token lacking actor policy. | AS/RS rejects if delegation contract requires actor. |
| **M57** | AS fails over to replica that hasn't received revocation. | Consistency test measures lag and rejects exceeding SLO. |
| **M58** | HTTP Basic caller secret of `payments-rs` leaked. | Rotate/revoke caller credential, review AS logs and related tokens. |
| **M59** | MockMvc `opaqueToken()` passes while AS URI is wrong. | Separate AS-stub HTTP integration test catches it. |
| **M60** | Spring Security decorator bean not wired into filter chain. | Integration test detects wrong-audience token passing through. |

## 17. End-to-end testing of Resource Servers

### 17.1. Four test layers

| Layer | What it proves | What it does not prove |
|---|---|---|
| **Unit policy** | Audience exact match, scope mapping, token type, tenant/object policy. | Real HTTP AS and gateway. |
| **AS stub / introspector integration** | RFC 7662 POST, RS caller credentials, active/false/errors/schema. | Whether routes and filter chain use the right introspector. |
| **Spring Security filter integration** | Bearer extraction, audience decorator, 401/403, no Basic bypass. | How the production reverse proxy parses headers. |
| **Multi-service staging e2e** | Client → gateway → orders → inventory and Token O/I. | Does not replace security threat model/production monitoring. |

A test where `orders-api` returns 200 **does not prove** `payments-api` will reject orders tokens.

### 17.2. AS stub supporting multiple RS callers

~~~text
Token O: active=true, aud=["orders-api"], scope="orders:read"
Token P: active=true, aud=["payments-api"], scope="payments:read"
Token I: active=true, aud=["inventory-api"], scope="inventory:read"
Token X: active=false

Introspection caller identities:
  orders-rs, payments-rs, inventory-rs
~~~

The test AS stub should distinguish RS caller credentials and include a response variant with `active:true` but **wrong audience**, proving each RS has an audience validator independent of the AS.

### 17.3. Critical scenarios

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Test client
    participant O as orders-api
    participant P as payments-api
    participant I as inventory-api
    participant AS as AS stub

    T->>O: Bearer Token O
    O->>AS: Introspect Token O as orders-rs
    AS-->>O: active=true aud=orders-api
    O-->>T: Order response nếu domain policy đạt

    T->>P: Bearer Token O
    P->>AS: Introspect Token O as payments-rs
    AS-->>P: active=true aud=orders-api (test variant)
    P-->>T: Reject wrong audience

    T->>I: Bearer Token I
    I->>AS: Introspect Token I as inventory-rs
    AS-->>I: active=true aud=inventory-api
    I-->>T: Inventory response nếu domain policy đạt
~~~

**The AS is not required to return the same metadata to every caller**; the test intentionally returns `active:true` to verify the RS does not rely on token status alone.

### 17.4. MockMvc helper is not an HTTP introspection test

In Spring Security Test, the `opaqueToken()` helper can create a mock Authentication:

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

The helper is useful for checking route policies, but may **neither extract the Bearer header nor call the AS over HTTP**. A real integration test sending `Authorization: Bearer <TEST_TOKEN>` through the filter chain with an AS stub is required to prove the introspection caller, audience decorator, and HTTP exception handling work.

### 17.5. Token Exchange integration tests

Success scenario:

1. Token O is only for `orders-api`; `inventory-api` rejects Token O.
2. `orders-service` has a Client registration permitted by the AS for exchange.
3. The AS issues Token I for `inventory-api`, scope `inventory:read`.
4. `inventory-api` introspects Token I and checks warehouse/tenant policy.
5. Token I is not returned to the frontend or written to logs.
6. Token O is revoked: test descendant token revocation per AS contract.

Failure scenario: exchange is rejected by the AS due to disallowed scope/resource, or the AS does not support RFC 8693. **Never fall back to forwarding Token O** just to “keep things working.”

### 17.6. Multi-audience tests

If Token M has audiences orders + inventory:

- `orders-api` accepts only if `orders:read` is sufficient.
- `inventory-api` accepts only if `inventory:read` is sufficient.
- `payments-api` rejects due to wrong audience.
- Each RS still checks object/tenant permissions.
- After revocation, measure propagation lag across **all RSs accepting Token M**.
- `orders-rs` cache must never be automatically shared as proof for `inventory-rs`.

### 17.7. Error handling tests

| State | Expected |
|---|---|
| No Bearer on protected route | Typically 401 Bearer challenge. |
| Basic sent to Bearer-only route | Do not treat Basic as Bearer; 401 if Basic disabled. |
| Malformed Bearer | Grant no access; handled by parser/entry point. |
| AS returns `active:false` | 401 `invalid_token`. |
| Active token with right audience, missing scope | 403 `insufficient_scope`. |
| AS HTTP 401 caller, 429/5xx, timeout | Fail closed; do not conclude token inactive; possibly 503 per API contract. |

### 17.8. Important assertions

Do not assert only the final status; verify how many POSTs the AS stub received, caller Basic/mTLS identity, token form parameter, absence of domain service calls on denial, exact audience matching, cache TTL, revoke lag, and zero credential leaks in traces.

## 18. Case study: `shopping-web` calling `orders-api` and `payments-api`

### 18.1. Context

The website displays orders and payment status. `orders-api` requires `aud=orders-api`, `orders:read`; `payments-api` requires `aud=payments-api`, `payments:read`.

### 18.2. Correct flow

~~~text
shopping-web:
  Xin Token O cho orders-api.
  Xin Token P cho payments-api.

GET /api/orders/123:
  Authorization: Bearer TokenO

GET /api/payments/789:
  Authorization: Bearer TokenP
~~~

Both RSs introspect with separate caller identities, check the right aud/scope, and enforce domain object policies.

### 18.3. Interceptor bug reusing the last token

A frontend HTTP interceptor stores the most recently issued token in a global variable and attaches Token P to **every API**:

~~~text
Shared accessToken variable now holds Token P.

GET /api/orders/123:
    Authorization: Bearer TokenP
~~~

If `orders-api` only checks `active:true`, the wrong-audience token may be accepted. With a proper validator, `orders-api` rejects it. The frontend must manage tokens **by resource/issuer/subject context**, never sending the same Bearer credential to every hostname.

### 18.4. Conclusion

**Same user and same AS are not reasons to reuse tokens across RSs.** Audience, scope, expiry, token type, and resource policy are still evaluated separately.

## 19. Case study: `orders-service` calling `inventory-api` on behalf of the user

### 19.1. Input

`user-42` calls `orders-api` to view Order 123 along with stock status. Frontend's Token O:

~~~text
active=true
aud=["orders-api"]
scope="orders:read"
sub="user-42"
~~~

`orders-api` has verified Token O and permission on Order 123. It needs to call `inventory-api`, which requires `aud=inventory-api`, `inventory:read`.

### 19.2. Safe flow

1. `orders-api` introspects Token O using `orders-rs` credentials.
2. `orders-api` verifies orders audience, `orders:read` scope, and user/tenant/order policy.
3. `orders-service` requests Token I via AS-permitted Client Credentials or Token Exchange.
4. The AS issues Token I with the inventory audience and required permission scope.
5. `orders-service` sends Token I over a protected channel to `inventory-api`.
6. `inventory-api` introspects Token I using `inventory-rs` credentials.
7. `inventory-api` verifies audience/scope, sender proof if required, and warehouse/SKU permissions.
8. `inventory-api` returns the required data; `orders-api` does not return Token I to the frontend.

### 19.3. Confused deputy bug

`orders-service` has `inventory:reserve` permission because it runs another workflow. If a user only has permission to read orders yet the API lets them trigger reserve through `orders-service` without checking the action, the user can indirectly abuse the service's permissions.

Prevent this with policy at **`orders-api` before the outbound call** and **`inventory-api` after the inbound call**, while narrowing downstream tokens.

### 19.4. Missing actor identity

A Client Credentials service token represents the `orders-service` workload, not `user-42` automatically. If `inventory-api` needs user-scoped permissions, a trustworthy delegation/on-behalf-of contract is needed. **Never just send `X-User: user-42` and treat it as proof**.

### 19.5. Revoke propagation

When a user's permissions are revoked, check domain authorization in `orders-api`; if Token I was exchanged, know how the AS links parent–child revocation. If Token I outlives user permissions without AS invalidation, extra policies are needed to block stale delegated rights.

## 20. Case study: onboarding `returns-api` as a new Resource Server

### 20.1. Resource registration

A team adds `returns-api` to manage return requests.

| Field | Sample value |
|---|---|
| RS identity | `returns-api` |
| Resource indicator | `https://api.example.test/returns` |
| Expected audience | `returns-api` |
| Scope | `returns:read`, `returns:create`, `returns:approve` |
| Introspection caller | `returns-rs`, separate credential |
| Trusted AS | Registered production issuer |
| Object authorization | Tenant, order owner, return eligibility, approver permissions |
| Downstream calls | Request/exchange tokens with proper orders/payments audience if needed |
| Cache/revocation | TTL, invalidation, security SLO by sensitivity |
| Owners | Returns API, Identity, SRE, Security |

### 20.2. Common mistakes when copying configs

- Copying `orders-api` YAML while leaving `expected-audience=orders-api`.
- Sharing the `orders-rs` caller secret without approval.
- Confusing `SCOPE_orders:read` with `SCOPE_returns:read`.
- Sharing an introspection cache namespace.
- Routing returns via the gateway while the backend lacks verification on direct calls.
- Using `anyRequest().authenticated()` without per-action policies.
- Calling `payments-api` with a `returns-api` token having the wrong audience.
- Failing to register the returns resource at the AS while the RS blindly accepts any token from the same issuer.

### 20.3. Tests that must PASS before go-live

1. Returns token with right audience/scope and permitted object access succeeds.
2. `orders-api` token is rejected by `returns-api` even if `active:true`.
3. `payments-api` token is rejected by `returns-api`.
4. `returns:read` does not automatically allow `returns:approve`.
5. A user in another tenant cannot view/modify the return object.
6. Wrong AS caller `returns-rs` credential fails closed without creating a fake principal.
7. Expired, revoked, and stale-cached tokens are rejected within SLO.
8. AS outages on cache miss/expiry are handled safely.
9. Gateway + direct backend access cannot be bypassed via spoofed identities.
10. Outbound orders/payments tokens are issued for the right downstream audience.
11. Raw tokens/RS secrets/personal metadata are never logged.
12. Secret rotation/region failover and deployment rollbacks do not relax policies.

### 20.4. Acceptance criteria

**`returns-api` is a new RS only when it has an AS contract, audience policy, scope catalog, domain permissions, introspection caller credentials, integration tests, and clear ownership**. A health endpoint returning 200 does not prove resource protection is correct.

## 21. Incident runbook when a multi-RS system has authorization failures

### 21.1. Diagnosis from symptoms

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| `orders-api` mistakenly accepts `payments-api` Token P | Missing audience validator, overly broad shared scopes. | Check active/aud/scope and bean/filter chain. |
| Token O sent to `inventory-api` returns 401 | Wrong token audience, missing exchange, or AS policy. | Check resource indicator and downstream token issuance. |
| AS returns `active:false` only for `payments-rs` | Different caller authorization or token not intended for payments. | Compare introspection caller, issuer/aud policy; do not guess revoked. |
| `payments-rs` gets HTTP 401 from AS after deploy | Old/mismatched RS caller credential registration. | Compare secret versions across pods/regions. |
| Revoked token still accepted by one RS | Stale RS cache, AS replica lag/invalidation failure. | Measure revocation lag per RS. |
| Backend returns 200 on direct call | Gateway bypass, spoofed trusted identity headers. | Check service mesh/network/auth context. |
| Token has scope yet API returns 403 | Wrong scope mapper/policy or object access denied. | Check route authority and domain logic. |
| AS outage causes widespread 503s while one API stays 200 | API has trusted cache or public route; could also be fail open. | Verify cache TTL/exp/policy; never assume 200 is healthy. |
| Token O logged in orders and replayed at inventory | Multi-audience token or broken audience validation. | Inspect audiences, revoke token, audit logs. |
| Client refreshes infinitely when one RS has AS caller errors | Dependency failure translated to `invalid_token`. | Fix error mapping and Client retry budget. |

### 21.2. 14-step procedure

1. **Isolate:** which RS, which route/method, which environment/tenant/region.
2. **Identify token type/issuer** per trusted AS config, without printing raw tokens.
3. **Check the right AS introspection endpoint** and RS caller identity.
4. **Distinguish** `active:false`, wrong audience, missing scope, AS HTTP 401 caller, and network errors.
5. **Compare the RS's expected audience** against AS-verified metadata.
6. **Check resource indicators** used by the Client when requesting tokens.
7. **Check downstream tokens** if the error happens between two services.
8. **Check token exchange** grant/actor/scope if used by the system.
9. **Inspect actual `SecurityFilterChain`/beans** and matcher ordering.
10. **Check gateway/mesh** header integrity, mTLS, and direct backend access.
11. **Inspect caches** by issuer/caller/tenant/policy, TTL, and exp.
12. **Check revocation propagation** across AS replicas and multiple RS instances.
13. **Canary with test tokens:** right audience, wrong audience, missing scope, inactive, and AS outage.
14. **Postmortem and remediation:** owner, regression tests, credential exposure, telemetry redaction, and SLOs.

### 21.3. If an opaque token leaks

- At which RS did the token leak? What audiences does the token carry?
- How long is the token still active/TTL? Could it be replayed at another RS?
- Can the AS revoke the token in time?
- Do RS caches still hold positive entries? What is the invalidation SLO?
- Which logs, traces, APM, queues, and backups hold copies?
- Was the RS caller secret also exposed alongside the raw token in introspection logs?
- Do separate caller credentials need rotation?
- Is there evidence of wrong-audience acceptance or only replay capability at the valid audience?

Never paste raw tokens into incident tickets/chats; use correlation IDs and access-controlled evidence.

### 21.4. Do not “quick-fix” by relaxing audience

If an inventory token is rejected by `orders-api` due to wrong audience, **never disable the audience check** or switch to `anyRequest().permitAll()` just to get HTTP 200. The proper fix is having the Client request a token for orders, or having the AS update resource indicators/issuance policy after security review.

### 21.5. Multi-region incidents

When the AS fails over to another region, ensure:

- Same issuer and token state authority, or approved federation.
- Revocation events/replica consistency meet SLO.
- RS caller credentials exist in that region.
- Never probe issuer A tokens against issuer B arbitrarily.
- TLS/hostname verification and egress allowlists remain intact.
- Never suddenly accept staging tokens in production.

## 22. Design checklist for a multi-Resource-Server system

### 22.1. Identification and inventory

- [ ] A centralized list of all RSs that actually receive OAuth access tokens is maintained.
- [ ] Each RS has an owner, API routes, resource classification, and threat model.
- [ ] Resource identifiers/resource indicators are explicitly registered at the AS if RFC 8707 is supported.
- [ ] Expected audience is explicitly defined per RS, never inferred from Client headers.
- [ ] Same issuer does not automatically mean tokens can be shared across all RSs.
- [ ] Scope catalog is organized by domain/action, avoiding overly generic `read` or `admin`.
- [ ] OAuth Client IDs, RS introspection caller identities, and user subjects are kept distinct.
- [ ] AS production/staging/tenant trust boundaries are separated.

### 22.2. Token issuance, audience, and scope

- [ ] The AS only issues tokens for resources/scopes the Client is permitted to obtain.
- [ ] Narrow-audience tokens are preferred where possible to reduce blast radius.
- [ ] Multi-audience tokens require an explicit security review decision.
- [ ] Every RS checks Boolean `active` strictly per RFC 7662.
- [ ] Token audience must exact-match expected audience or have equivalent trustworthy binding.
- [ ] Missing/malformed audience is never interpreted as “all resources.”
- [ ] Scopes are mapped exactly per route, never substring-matched.
- [ ] Token type, `exp`, `nbf`, and issuer are handled per AS contract.
- [ ] DPoP/mTLS sender proofs are validated whenever tokens are constrained.
- [ ] Subject/client/tenant/object authorization is enforced at the domain layer.
- [ ] Refresh tokens are not accepted as API access tokens.

### 22.3. Service-to-service and delegation

- [ ] When an RS calls downstream, it is clearly identified as an OAuth Client on the new hop.
- [ ] Downstream tokens have the downstream RS's audience, never automatically forwarding wrong-audience inbound tokens.
- [ ] When using Client Credentials, workload tokens do not automatically carry user permissions.
- [ ] When using Token Exchange, the AS genuinely supports RFC 8693 and Client registration/grant policies.
- [ ] Subject/actor/delegation semantics are confirmed per AS profile.
- [ ] Requested scope/resource does not exceed subject/Client permissions.
- [ ] Confused deputy is prevented by checking permissions before and after downstream calls.
- [ ] Revocation between original tokens and token-exchange descendants has clear contracts/tests.
- [ ] Outbound tokens are never returned to the frontend or written to HTTP logs.

### 22.4. Introspection and caller authentication

- [ ] The RFC 7662 endpoint is a trusted URI with HTTPS and TLS/hostname validation.
- [ ] Introspection URI is never chosen from `X-Issuer`, `X-Introspection-URL`, or opaque token strings.
- [ ] Each RS has a least-privilege introspection caller registration/credential if supported by the AS.
- [ ] RS caller credentials are protected by a secret manager/mTLS keys and rotated independently.
- [ ] HTTP 200 `active:false` is distinguished from AS HTTP 401 caller, 429/5xx, and timeouts.
- [ ] When AS is unverifiable and cache misses/expires, the RS **fails closed**.
- [ ] HTTP 401 `invalid_token` is distinguished from 403 `insufficient_scope` and dependency errors per API contract.
- [ ] Raw tokens or caller secrets are never sent to unauthorized AS issuers.
- [ ] Full introspection responses containing PII are never logged.

### 22.5. Gateway, mesh, and backend

- [ ] It is clearly decided whether the gateway validates Bearer tokens or each backend self-validates.
- [ ] If gateway pre-auth is used, downstream context is integrity-protected and audience-bound.
- [ ] Client-supplied `X-User`, `X-Scope`, and `X-Audience` headers are stripped at ingress.
- [ ] Backends cannot be called directly to bypass the trusted gateway.
- [ ] Service mesh mTLS is distinguished from OAuth user delegation.
- [ ] Duplicate Authorization headers have a consistent reject/parse policy.
- [ ] No other `SecurityFilterChain` accidentally accepts Basic/session auth on Bearer-only routes.
- [ ] Gateway token caching does not push revoke SLOs past approved bounds.

### 22.6. Cache, expiry, and revocation

- [ ] Positive cache holds only metadata from trusted AS introspection.
- [ ] TTL is finite and never exceeds token `exp`.
- [ ] Cache keys do not expose raw Bearer tokens; use HMAC/context namespaces where appropriate.
- [ ] Cache isolation by issuer, RS caller, tenant, and policy version.
- [ ] Cache hits still enforce audience/scope/object authorization.
- [ ] Negative cache stores only valid `active:false` results under a separate TTL.
- [ ] AS timeouts/HTTP 401 caller errors are never stored as negative cache entries.
- [ ] Expired cached active entries are never used when the AS is down.
- [ ] Revoke propagation SLO is measured across AS replicas and all relevant RS caches.
- [ ] If using token exchange, lineage/revoke semantics are tested rather than assumed.

### 22.7. Resilience and security operations

- [ ] Introspection HTTP calls have connect/read/overall deadlines and pool limits.
- [ ] Retries have bounded attempts/backoff/jitter; never retry `active:false`.
- [ ] Circuit breakers do not trip on legitimate inactive tokens.
- [ ] Bulkhead/single-flight does not mix metadata across tokens/callers.
- [ ] AS HA/failover preserves issuer, caller policies, and token-store consistency.
- [ ] Monitoring distinguishes inactive tokens, dependency errors, wrong audience, and insufficient scope.
- [ ] Raw tokens, RS secrets, user emails, or subjects are never used as metric labels.
- [ ] Runbooks exist for AS caller credential rotation, AS outages, and token leaks.
- [ ] Incidents are assessed across all RSs in the leaked token's audience.

### 22.8. Acceptance tests

- [ ] Token O → orders PASS per policy, Token O → payments DENY.
- [ ] Token P → payments PASS per policy, Token P → orders DENY.
- [ ] Token I → inventory PASS per policy.
- [ ] Token O is not accepted by inventory if lacking the inventory audience.
- [ ] Multi-audience tokens are tested individually per resource and scope.
- [ ] Revoked/expired tokens or wrong-tenant/object requests are rejected.
- [ ] AS 401 caller/timeout/5xx does not create a fake principal.
- [ ] AS stub verifies each RS caller credential and endpoint.
- [ ] MockMvc policy tests and HTTP integration tests are separated cleanly.
- [ ] Direct backend/gateway spoofing tests all PASS.
- [ ] DPoP/mTLS proofs are tested when required by the profile.
- [ ] Cache/revocation/secret rotation and AS HA are tested with fault injection.
- [ ] No credentials appear in traces, logs, exceptions, or test reports.

## 23. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| “One Authorization Server means one Resource Server.” | One AS can issue tokens for many independent RSs. |
| “Every microservice is an OAuth RS.” | Only services enforcing OAuth-protected resources play the RS role in this flow. |
| “The API Gateway is automatically an RS.” | The gateway may validate tokens, only route, or do pre-auth; the architecture must be defined. |
| “`orders-api` is always only an RS.” | When `orders-api` calls inventory, it is also an OAuth Client on the downstream hop. |
| “Same AS means any token can call any API.” | Shared AS trust does not replace each RS's audience/scope. |
| “AS `active:true` is enough to permit any request.” | The RS must still verify aud/scope/expiry/sender binding/object. |
| “Scope `orders:read` proves the token is for `orders-api`.” | Scope is action permission; audience is the target resource. |
| “Missing `aud` means the token works for all RSs.” | Missing audience must be rejected unless equivalent trustworthy resource-binding evidence exists. |
| “Audience must exactly equal the public hostname.” | Audience is an identifier per the AS–RS contract; it can differ from the hostname. |
| “Resource indicator and `aud` are always the same string.” | AS mapping may differ; the RS validates the `aud` emitted by the AS. |
| “RFC 8707 is supported by every AS.” | Both Client and AS must support it; never assume. |
| “Each OAuth Client can only request tokens for one RS for life.” | Clients can request tokens for resources permitted by AS policy. |
| “A multi-audience token is always better than multiple narrow tokens.” | Multi-audience increases replay blast radius and cache/policy risks. |
| “When an RS calls downstream, just forward the current token.” | The inbound token may lack the downstream audience. |
| “Token Exchange exists in every AS.” | RFC 8693 is a protocol; the AS must implement it and permit the grant. |
| “Exchange automatically grants every requested scope.” | The AS must enforce subject/actor/Client/resource permissions. |
| “Revoking Token O automatically revokes every Token I.” | Token lineage/revocation semantics depend on AS policy. |
| “Client Credentials represents the current user.” | It normally represents a workload/Client; user delegation is a different contract. |
| “Client ID, RS caller ID, and audience are the same.” | Three identifiers with distinct purposes. |
| “The AS returns identical metadata to all introspection callers.” | The AS may restrict per caller; never blindly share caches. |
| “AS HTTP 401 caller proves the user's token is inactive.” | It is an RS authentication error with the AS, not a token state verdict. |
| “If the RS cache has `active:true`, no permission checks are needed.” | Cache TTL, exp, audience, and domain policies still apply. |
| “One RS with a cache can vouch for a token to another RS.” | Caches must be bound to caller/issuer/RS resource context. |
| “Revocation at the AS takes effect instantly on all RSs.” | Replica/RS caches and in-flight requests create propagation lag. |
| “Once the gateway authenticates the user, the backend can trust any `X-User`.” | Client-sent headers are easily spoofed; a trusted assertion/channel is needed. |
| “Service mesh mTLS replaces OAuth audience/scope.” | mTLS workload identity is not delegated user authorization. |
| “Opaque tokens cannot be decoded, so logs don't need protection.” | Exposed opaque Bearer tokens can still be replayed. |
| “A JWT has three dots, so the RS should auto-pick a JWT decoder.” | Token validation mode follows the AS–RS contract, not string shape inference. |
| “If the API returns 200, the policy is right.” | It could return 200 by skipping audience/object checks; regression tests are needed. |
| “Putting `returns-api` behind the gateway makes it an RS.” | It requires AS registration, caller credentials, audiences, scopes, and authorization tests. |
| “Enabling `permitAll` when the AS is down improves resilience.” | That is a fail-open security bypass. |
| “MockMvc `opaqueToken()` tests HTTP introspection.” | That helper can inject a mock principal; separate AS-stub integration tests are needed. |
| “You can probe every AS with a token when the issuer is unknown.” | Cross-issuer probing can leak tokens and break trust boundaries. |

## 24. Self-check questions

1. In a system with `shopping-web`, AS, gateway, `orders-api`, and `payments-api`, which components are the OAuth Client, AS, and RS?
2. Is a microservice that only processes messages from a queue automatically an OAuth Resource Server?
3. Why does sharing the same Authorization Server not mean every token works for every API?
4. Why does each RS need an inventory covering owner, audience, scopes, token policy, and introspection caller?
5. How do `client_id`, `sub`, `aud`, `scope`, issuer, and RS caller identity differ?
6. Token O has `active=true`, `aud=orders-api`; what must `payments-api` do?
7. If Token O has scope `payments:read` but `aud=orders-api`, may `payments-api` accept it?
8. How does exact audience matching differ from substring matching?
9. When the AS does not return `aud`, how should an RS handle it if audience is a mandatory condition?
10. What does an RFC 8707 resource indicator help the Client specify?
11. Must the resource URI and audience string be completely identical?
12. Under what contracts can a Client request tokens for two resources?
13. When is a multi-audience token appropriate, and what is its blast-radius risk?
14. Why do scope names like `orders:read` and `payments:read` reduce confusion?
15. Is scope `orders:read` enough for a user to view an order belonging to another tenant?
16. When `orders-api` calls `inventory-api`, what additional OAuth role does `orders-api` assume?
17. Why should `orders-api` not forward Token O if `inventory-api` is not in the audience?
18. Name three downstream token-issuance strategies and the conditions for each.
19. What are the main fields of RFC 8693 Token Exchange?
20. Why should you not assume every AS supports Token Exchange?
21. Do `subject_token` and the token issued after exchange share the same audience?
22. Distinguish a workload Client Credentials token from a delegated user token.
23. How can a confused deputy occur in the orders → payments flow?
24. What checks are needed upstream and downstream to prevent a confused deputy?
25. Why should you not trust `X-Actor` or `X-User` sent by the Client?
26. Does revoking the original token guarantee that token-exchange descendants are revoked?
27. Why does the `orders-rs` introspection credential differ from `shopping-web`'s OAuth Client credential?
28. Can the AS return `active:false` to one caller yet `active:true` to another? What depends on AS policy?
29. If the AS returns `active:true` to `payments-rs` for a token with `aud=orders-api`, what must `payments-api` do?
30. Why should `orders-rs` metadata not be cached to authorize requests at `payments-rs`?
31. How must the positive cache TTL be bounded by `exp`?
32. When the AS revokes a token while multiple RS caches are still valid, how should the end-to-end revocation SLO be measured?
33. If the AS returns HTTP 401 due to a wrong RS secret, should all Clients be forced to refresh tokens?
34. The AS times out while an RS has an unexpired cache entry: which requests can be served and which cannot?
35. If the AS is down and the cache misses, why can the RS not fall back to `permitAll`?
36. A gateway verifies tokens and forwards a trusted identity context; what protections are needed for the backend?
37. How can direct backend access bypass gateway protections?
38. Does service mesh mTLS automatically grant the user scope `payments:refund`?
39. Why are duplicate Authorization headers between proxy and backend a risk?
40. At which step of the Bearer pipeline does Spring Security `OpaqueTokenIntrospector` participate?
41. Why does declaring a custom `security.expected-audience` property not mean Spring automatically enforces `aud`?
42. How should `AudienceCheckingIntrospector` perform exact matching for String and List?
43. Why does declaring an `OpaqueTokenIntrospector` bean by injecting the same type risk a circular dependency?
44. For a payments API, why might a plain `authenticated()` route rule be insufficient?
45. How do MockMvc `opaqueToken()` and AS-stub integration tests prove different things?
46. Design a test scenario proving Token O is rejected by `payments-api` even when `active=true`.
47. For a multi-audience token, propose tests for scopes and revocation across each RS.
48. When onboarding a new RS `returns-api`, which registrations and regression tests are mandatory?
49. If a raw multi-audience token leaks in `orders-api` logs, which RSs must the response team inspect?
50. Design a minimal Client–Resource–Scope matrix for a multi-API system ensuring least privilege.

**Key takeaway:** In OAuth 2.0, **one Authorization Server can issue opaque access tokens for multiple Resource Servers**. Participating RSs are **independent resources/APIs** with separate audiences, scopes, data, permissions, introspection caller identities, and cache/revocation policies. An **active** token is not automatically usable at every RS; each API must verify the **right audience, scope, expiry, sender binding, and subject/tenant/object permissions**. When an RS calls downstream, it is simultaneously an **OAuth Client** and must use an appropriate downstream token via an approved grant, token exchange, or multi-audience policy — **never arbitrarily forwarding a wrong-audience token**. Gateways, meshes, caching, and AS HA are supporting operational/security layers, not replacements for each RS's authorization boundary.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Boot Reference — Security/OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
