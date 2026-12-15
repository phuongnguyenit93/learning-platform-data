# Scopes per Service Action

In a microservices system, one service frequently calls another to complete a workflow: `order-service` creates orders, `inventory-service` reserves stock, `payment-service` collects payments, and `notification-service` sends messages. If every call used the same access token carrying privileges like `admin` or `service:*`, any compromised service could request actions unrelated to its role. **Scopes per service action** restrict the permissions a token may request based on the **target service** and the **permitted action**.

This lesson belongs to the **Service to service** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Applying it properly requires understanding trust models and secure token lifecycles; distinguishing JWTs, opaque tokens, access tokens, and refresh tokens; OAuth 2.0/OIDC authentication and authorization mechanisms; as well as validating claims, scopes, audiences, storage, revocation, and mitigating token theft or replay risks.

After completing this lesson, you will be able to:

- Design small, well-defined scope sets for individual resource server actions.
- Distinguish **service identity**, **audience**, **scope**, **role**, **data-level permissions**, and **delegation on behalf of a user**.
- Specify which scopes may be granted via `client_credentials` and which require user context.
- Map HTTP method + route + business action to the minimal scope a downstream service must verify.
- Handle overly broad scopes, wrong-audience tokens, multi-hop service calls, and expired or revoked tokens.
- Test least-privilege policies with both positive and negative cases.

## 1. Why Bind Scopes to Service Actions?

Consider three calls occurring within one transaction:

```mermaid
sequenceDiagram
    autonumber
    participant O as order-service
    participant I as inventory-service
    participant P as payment-service
    participant N as notification-service
    O->>I: POST /reservations (inventory:reserve)
    I-->>O: Reservation ID
    O->>P: POST /charges (payments:charge)
    P-->>O: Charge ID
    O->>N: POST /messages (notifications:send)
    N-->>O: Accepted
```

Actions carry different levels of impact:

| Action | Receiving Service | Illustrative Risk Level | Illustrative Scope |
|---|---|---|---|
| View inventory | `inventory-service` | Read-only stock data | `inventory:read` |
| Reserve stock quantity | `inventory-service` | Modifies sellable availability | `inventory:reserve` |
| Adjust stock count | `inventory-service` | Modifies accounting stock levels | `inventory:adjust` |
| Create payment charge | `payment-service` | Financial impact | `payments:charge` |
| Issue refund | `payment-service` | Reverse financial impact | `payments:refund` |
| Send notification | `notification-service` | Data disclosure or spam | `notifications:send` |

An access token carrying only `inventory:reserve` cannot automatically be used for `payments:refund`. These scopes are **system-defined naming conventions**, not a built-in OAuth 2.0 action catalog. The Authorization Server (AS) and resource servers must agree on their meaning, issuance permissions, and validation rules.

The goal is not merely inventing many scope strings: each scope needs **sufficiently narrow semantics**, clear trust boundaries, appropriate subject assignment, and real enforcement paths at the resource server. A very specifically named scope that goes unchecked in the backend provides zero protection.

## 2. Five Concepts That Must Be Kept Separate

| Concept | Question It Answers | Example | Who Decides? |
|---|---|---|---|
| **Caller identity** | Who/what is calling? | OAuth client `order-worker` | AS authenticates client; API receives verified identity |
| **Audience (`aud`)** | Which resource server may the token be presented to? | `inventory-api` | AS issues; resource server verifies |
| **Scope** | Which granted permission scopes does the token carry? | `inventory:reserve` | AS grants; resource server enforces |
| **Role/permission** | What is the subject's organizational or internal role/permission? | `stock-operator` | Permission management system; not synonymous with scope |
| **Resource-level authorization** | May the subject act on this specific object? | Allowed to reserve in warehouse A, not warehouse B | Backend owning the data and policy |

**Audience is not scope.** A token with `scope=inventory:reserve` yet `aud=payments-api` must not be accepted by `inventory-api` simply because the scope looks right. Every resource server must verify the token is actually intended for it.

**Scope is not role.** `warehouse-manager` might be an organizational role; `inventory:adjust` is an access token permission scope. Never automatically infer “having role X means every token for X receives scope Y”. Translating roles into token scopes must go through an explicit issuance policy.

**Scope is insufficient for record-level authorization.** Even if `order-service` holds `inventory:reserve`, it may not be allowed to reserve stock in another tenant's warehouse, exceed allowed quantities, or reserve for a nonexistent order. Tenant, object, and business-rule checks must occur inside `inventory-service`.

**Service identity is not end-user identity.** An `order-worker` token obtained via `client_credentials` proves the application/client was authenticated and authorized by the AS; it does not implicitly prove an end user approved a charge or refund. Operations acting on behalf of a user require an appropriate delegation flow and backend user-context validation when policy demands it.

## 3. Naming Scopes by Action

A readable convention is:

```text
<resource-domain>:<action>

inventory:read
inventory:reserve
inventory:release
inventory:adjust
payments:charge
payments:refund
notifications:send
```

The `domain:action` convention is illustrative only; OAuth 2.0 treats scopes as a set of strings defined by the AS/resource server. You can use `inventory.reservation.create` or another structure as long as it is applied consistently across the system.

Guiding principles:

1. **Clear, checkable actions:** distinguish read, create, modify, and cancel; separate sensitive financial actions such as `charge` vs. `refund`.
2. **Avoid blanket scopes:** avoid `admin`, `*`, `inventory:*`, or a single shared `write` scope across all APIs. Only create composite permissions after defining explicit issuance policies and risk assessments.
3. **Never multiply scopes per record:** `inventory:reserve:order-123` causes scope names to grow unboundedly and become unmanageable; check `order-123` via backend resource authorization or resource-bound permissions in specialized designs.
4. **Identify sensitive attributes:** two APIs both called `read` where one exports full customer data may require separate scopes.
5. **Maintain stability:** renaming scopes can break deployed tokens/clients; plan compatibility and policy transitions.
6. **Document permissions:** record who receives each scope, which routes/actions require it, its audience, side effects, and approval policy.

### Minimal Policy Table

| Calling Client/Service | Receiving Resource Server | Action | Required Scope | Additional Conditions |
|---|---|---|---|---|
| `order-service` | `inventory-api` | Reserve stock | `inventory:reserve` | Order exists; valid tenant, warehouse, and quantity |
| `order-service` | `inventory-api` | Release reservation | `inventory:release` | May only release corresponding reservation |
| `order-service` | `payments-api` | Create charge | `payments:charge` | Valid order, amount, duplicate-charge prevention |
| `refund-worker` | `payments-api` | Issue refund | `payments:refund` | Approval rules, limits, and idempotency |
| `notification-service` | `profile-api` | Look up contact info | `profiles:contact:read` | Permitted fields/tenants only |
| `order-service` | `notification-api` | Send notification | `notifications:send` | Permitted templates and recipients |

Two clients holding the same `payments:charge` scope can still face different restrictions on merchant, amount, environment, or merchant account. Scope provides one permission layer, **not a complete list of every condition needed to execute business logic**.

## 4. Issuing Service Tokens via OAuth 2.0 Client Credentials

For services calling APIs under a machine identity, the OAuth 2.0 **Client Credentials** flow is typically appropriate. Suppose `order-service` is registered at the AS with client ID `order-worker`, a secure client authentication method, and permission to request the `inventory:reserve` scope on `inventory-api`.

```mermaid
sequenceDiagram
    autonumber
    participant O as order-service
    participant A as Authorization Server
    participant I as inventory-api
    O->>A: Token request (client_credentials + requested scope)
    Note over A: Authenticate client, check granted permissions
    A-->>O: Access token T for inventory-api
    O->>I: POST /reservations + Bearer T
    Note over I: Verify T, audience, scope, data conditions
    I-->>O: 201 Created or 401/403
```

Illustrative `application/x-www-form-urlencoded` token request (client authentication is handled separately per AS configuration):

```http
POST /oauth2/token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Areserve
```

Real requests **must authenticate the client** with the AS using its registered method, such as `private_key_jwt` or mTLS; if using a client secret, store it in a secret manager and use TLS. The HTTP snippet omits client authentication to avoid displaying secret material. Parameters specifying audience/resource depend on the AS and supported extensions; **putting `scope` alone in the token request does not guarantee the token carries the right audience**.

Illustrative JWT access token payload issued by the AS:

```json
{
  "iss": "https://id.example.com",
  "sub": "service-order-worker",
  "client_id": "order-worker",
  "aud": ["inventory-api"],
  "scope": "inventory:reserve",
  "exp": 1795510800,
  "iat": 1795507200,
  "jti": "token-order-inventory-73"
}
```

In this example, `sub` is an identifier chosen by the AS; **do not assume** every AS always sets `sub=client_id`. Illustrative data has no real validity unless properly signed and verified. Gateways/backends must never merely Base64URL-decode the payload and consider it authenticated.

The AS should constrain scopes granted to the client at registration and policy time; **client-requested scopes do not mean the AS granted them**. In the token response, the `scope` field or issued token metadata must be checked per the AS profile when granted scopes differ from requested scopes. Calling services must handle cases where requested permissions are denied.

### One Service Calling Multiple Resource Servers

`order-service` may need to call both `inventory-api` and `payments-api`, yet must not share a single access token just because both calls originate from one service. A prudent design requests tokens tailored to **each audience**:

```text
order-service
  |
  +-- T_inventory: aud=inventory-api, scope=inventory:reserve
  |           -> inventory-api
  |
  +-- T_payments: aud=payments-api, scope=payments:charge
              -> payments-api
```

How resource-specific tokens are issued varies by AS. Systems can use separate registrations/credentials, resource/audience parameters supported by the AS, or authorized token exchange where appropriate. The goal is that each API receives a token intended specifically for it with only the necessary permissions.

## 5. Verifying Scopes at the Resource Server

Tokens only protect APIs when the resource server enforces the right policy per action. Suppose `inventory-api` receives a request:

```http
POST /reservations HTTP/1.1
Host: inventory.internal
Authorization: Bearer <access-token>
Content-Type: application/json

{"orderId":"ord-123","sku":"sku-7","quantity":2}
```

A sound verification flow:

1. Read a single valid `Authorization: Bearer ...` header; handle duplicate/malformed headers consistently.
2. Verify **issuer**, signature, and permitted algorithms if the token is a JWT; or call **introspection** at a trusted AS if it is an opaque token.
3. Verify `aud` contains `inventory-api`; verify `exp`, `nbf`, token purpose/type, and revocation status per policy.
4. Check for the **exact** `inventory:reserve` scope in the normalized, verified scope set.
5. Check whether the service/client identity `order-worker` is permitted for this action if policy requires a caller allowlist.
6. Validate order, SKU, tenant, quantity, and business constraints; prevent duplicate execution on state-mutating requests.
7. Create the reservation only when all conditions pass.

### Distinguishing Three Rejection Categories

| Situation | Typical Outcome | Interpretation |
|---|---|---|
| Missing token, wrong issuer/audience, expired, unverifiable | **401 Unauthorized** | Resource server has not accepted authentication proof |
| Valid token lacking `inventory:reserve` | **403 Forbidden** | Authenticated identity lacks sufficient permissions |
| Valid token with scope but wrong tenant/owner or exceeds business limit | **403** or appropriate business error code | Resource authorization/conditions not satisfied |

For Bearer authentication, responses may include `WWW-Authenticate: Bearer` with limited error details per OAuth 2.0 (RFC 6750); never include access tokens, keys, or internal details in error messages.

### Exact Membership Checks

In JWT access tokens following RFC 9068, `scope` is typically a **space-delimited string**, for example:

```json
{
  "scope": "inventory:read inventory:reserve"
}
```

If a system uses an array `scp` claim or other claims, that is a custom convention/profile; the resource server must know the exact format emitted by the AS and have a trustworthy mapping.

Avoid checks such as:

```text
if "reserve" in rawScopeString:
    allow()
```

That condition can match unrelated scopes such as `inventory:reserve:preview` or any string containing `reserve`. Parse scopes according to the AS-defined syntax and check for **exact element membership** in the set:

```text
required = "inventory:reserve"
granted  = {"inventory:read", "inventory:reserve"}
allow = required in granted
```

Scopes are granted permissions, **never** read from client-supplied request bodies/queries/headers. Do not accept `X-Scope: inventory:reserve` or `?scope=inventory:reserve` as authorization proof.

## 6. Mapping HTTP Endpoints to Service Actions

The resource server needs a policy stating which scope each route/action requires. Example:

| HTTP Method + Endpoint | Service Action | Minimum Scope |
|---|---|---|
| `GET /stocks/{sku}` | Read inventory | `inventory:read` |
| `POST /reservations` | Reserve stock | `inventory:reserve` |
| `DELETE /reservations/{id}` | Release reservation | `inventory:release` |
| `PATCH /stocks/{sku}` | Adjust inventory | `inventory:adjust` |
| `POST /charges` | Collect payment | `payments:charge` |
| `POST /refunds` | Refund payment | `payments:refund` |

**HTTP method is a signal, not the entire policy.** `POST /orders/{id}/cancel` can require different permissions than `POST /orders`; `GET /export` can expose far more sensitive data than `GET /summary`. An API may execute internal actions that do not map 1:1 to route names; the backend must validate the actual business action.

Path-based policies must account for path normalization, percent-encoding, route precedence, and special endpoints. If a filter applies `inventory:read` to all `/inventory/**` paths, a write request could slip through with a read-only scope.

### Illustrative Policy Configuration

```yaml
resourceServers:
  inventory-api:
    trustedIssuer: https://id.example.com
    expectedAudience: inventory-api
    endpointPolicies:
      - method: GET
        path: /stocks/**
        requiredScopes: [inventory:read]
      - method: POST
        path: /reservations
        requiredScopes: [inventory:reserve]
        allowedClients: [order-worker]
      - method: DELETE
        path: /reservations/**
        requiredScopes: [inventory:release]
        allowedClients: [order-worker]
      - method: PATCH
        path: /stocks/**
        requiredScopes: [inventory:adjust]
        allowedClients: [stock-admin-worker]

  payments-api:
    trustedIssuer: https://id.example.com
    expectedAudience: payments-api
    endpointPolicies:
      - method: POST
        path: /charges
        requiredScopes: [payments:charge]
        allowedClients: [order-worker]
      - method: POST
        path: /refunds
        requiredScopes: [payments:refund]
        allowedClients: [refund-worker]
```

This is an **illustrative** schema, not a default configuration for Spring Security, Kong, Envoy, or another product. `allowedClients` conditions are valid only after extracting verified client identity from a trusted token or AS context. Checking scope, audience, and caller identity at the gateway can offload work, yet the resource server must still protect its resources according to the system trust model.

## 7. Java Example with Spring Security Resource Server

Spring Security can map verified `scope`/`scp` claims to authorities formatted as `SCOPE_<scope>` per the configured converter. With OAuth 2.0 Resource Server, endpoints can require the matching authority.

Spring Boot/Spring Security example using **Servlet SecurityFilterChain**:

```java
@Configuration
@EnableWebSecurity
public class InventorySecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/stocks/**")
                    .hasAuthority("SCOPE_inventory:read")
                .requestMatchers(HttpMethod.POST, "/reservations")
                    .hasAuthority("SCOPE_inventory:reserve")
                .requestMatchers(HttpMethod.DELETE, "/reservations/**")
                    .hasAuthority("SCOPE_inventory:release")
                .requestMatchers(HttpMethod.PATCH, "/stocks/**")
                    .hasAuthority("SCOPE_inventory:adjust")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

This example only shows **scope mapping per endpoint**. A real application must add appropriate dependencies and imports; configure `JwtDecoder` with a trusted issuer, key set/signatures, and an **audience validator matching `inventory-api`**, CSRF policy suited to machine-to-machine APIs, and any needed public endpoints. `oauth2ResourceServer().jwt()` must not be assumed to automatically enforce all audience/caller/tenant policies of the system.

Example business check in the service layer (Java pseudocode):

```java
public Reservation reserve(AuthenticatedService caller, ReserveCommand cmd) {
    // Filter layer already validated the token and inventory:reserve scope.
    requireAllowedClient(caller.clientId(), "order-worker");
    requireTenantAccess(caller, cmd.tenantId());
    requireValidOrder(cmd.orderId(), cmd.tenantId());
    requireAvailableStock(cmd.sku(), cmd.quantity());
    return reservations.createIdempotently(cmd);
}
```

These are not built-in Spring APIs. The `require...` methods are application-implemented policy points that must rely on **verified caller identity**, never taking `clientId` or `tenantId` arbitrarily declared by the client. When multiple scopes are required, distinguish **AND** vs. **OR** explicitly; never use `hasAnyAuthority` when an action demands both permissions simultaneously.

## 8. Multi-Hop Service-to-Service and On-Behalf-Of

A business flow might look like:

```text
frontend -> api-gateway -> order-service -> inventory-service -> payment-service
```

Two cases have distinct meanings:

**Service calling under its own identity.** `order-service` uses `client_credentials` to obtain a token for `inventory-api` with `inventory:reserve`. The resource server records the action as performed by `order-worker`. If business logic needs to know which user initiated the order, the user identifier must come from a verified authorization context, not merely a self-declared header value.

**Service calling on behalf of a user.** `order-service` receives a user token from the gateway and needs to call `payment-service`. The inbound token may be intended for `order-api`, not `payments-api`. In a system supporting **OAuth 2.0 Token Exchange (RFC 8693)** or a suitable delegation mechanism, the service can ask the AS to issue a new token targeting `payments-api` with the needed scope and authorized subject/actor context.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as order-service
    participant A as Authorization Server
    participant P as payments-api
    C->>O: Access token intended for order-api
    O->>A: Exchange token per authorization policy
    A-->>O: T2: aud=payments-api, scope=payments:charge
    O->>P: POST /charges + Bearer T2
    Note over P: Verify issuer, audience, scope, actor/user policy
    P-->>O: Result or denial
```

**Never forward `order-api`'s token verbatim to `payments-api` and ask the backend to skip `aud` validation.** Token relay is appropriate only when the token was actually issued for the target service and sender-constraint mechanisms are supported on the receiving hop.

If using an internal identity-context propagation mechanism (such as internal headers), the backend must trust only authenticated gateways/services over protected connections with verifiable context provenance; all client-supplied headers of the same name must be stripped/overwritten. Scopes from a user token do not automatically grant machine permissions to a service, and client-credentials scopes do not turn an operation into a user-consented action.

## 9. Principle of Least Privilege in the Token Lifecycle

### 9.1. Requesting Minimal Permissions

Services should request only the scope needed for the task, for example:

```text
T_inventory: aud=inventory-api
             scope=inventory:reserve

T_payment:   aud=payments-api
             scope=payments:charge
```

Do not issue a single token to `order-service` containing every scope in the system just to reduce AS calls. Tokens carrying broad scopes and multiple audiences widen the impact of a single leak across multiple resource servers.

Even if the AS issues a token carrying multiple scopes for the same resource server, the backend must still check the exact scope per action. If a client was granted only `inventory:reserve`, it cannot add `inventory:adjust` to the token by editing the JWT payload: the signature will fail, and a client self-signed token is not treated as coming from the trusted AS.

### 9.2. Access Token Lifetime, Refresh, and Revocation

- **Access tokens** have lifetimes set by the AS. JWTs are typically validated via `exp`/`nbf` and claims; opaque tokens via introspection or an AS-supported mechanism. Gateways/backends must never accept expired tokens due to stale cached results.
- **Client Credentials** normally returns an access token; **do not assume** a refresh token will be provided. Services can re-authenticate using protected client credentials to obtain a new access token. Handle based on actual AS responses and policies.
- **Refresh tokens**, when present in appropriate flows, are used only with the AS and never relayed to resource servers. Manage rotation, revocation, and protection at rest.
- **Revocation** may not be immediately visible to resource servers validating JWTs offline. If a scope is revoked or a client is disabled, old tokens may remain accepted until `exp` unless denylists, session/client state checks, or introspection are integrated.
- **Token/introspection caches** must be bounded by expiry and acceptable revocation lag; `active=true` caches must never be valid indefinitely. Every request still requires route/action, audience, and non-cacheable condition checks.

### 9.3. Preventing Theft and Replay

Bearer access tokens can be reused by anyone holding the token, even when scopes are narrow. Defensive practices:

1. Use TLS across hops and authenticate internal endpoints; mTLS is suited to protecting channels and service identities.
2. Store client secrets/private keys and tokens in a secret manager or secure store; never hardcode in images, public configs, or logs.
3. Never place tokens in URLs, query strings, tracing spans, metric labels, exceptions, or error response bodies.
4. Consider **sender-constrained access tokens** such as mTLS-bound tokens or DPoP. The backend must then verify proof of key possession matching the token; merely relaying the token string may not suffice.
5. For state-mutating or financial actions, add **idempotency keys**, unique constraints, or appropriate transaction logic. Scopes do not protect against duplicate execution when requests are retried/replayed.
6. Constrain routes, upstreams, and hosts that may receive tokens. Never forward access tokens to client-supplied URLs or non-allowlisted redirects.
7. Monitor anomalies by **service identity + audience + action** without collecting raw tokens.

## 10. Common Design Mistakes

| Mistake | Impact | Mitigation |
|---|---|---|
| Every service uses `admin` | One compromised service gains overly broad privileges | Domain/action-based scopes, caller allowlists, and least-privilege issuance |
| Checking JWT signature only without checking `aud` | Token meant for API A gets used at API B | Bind specific audience per resource server |
| Checking `scope` only at the gateway | Requests reaching the backend via other paths bypass permissions | Backend validates token/context and business permissions |
| Using `contains("write")` on the scope string | Similar-looking scopes match mistakenly | Parse scope set and perform exact matching |
| `inventory:reserve` permits all warehouses across all tenants | Data boundary breach | Backend checks tenant/resource ownership |
| `order-service` uses a `payments:charge` token to refund | Charge permission inferred as refund permission | Separate `payments:refund` scope + approval policy |
| Trusting client-supplied `X-Client-Id` | Service identity spoofing | Trust only verified claims or authenticated service identity channels |
| Using an OIDC ID token to call APIs | Wrong token purpose | Resource server accepts only proper access tokens |
| Sending a refresh token via `Authorization` to a backend | Exposes token-renewal credential | Refresh only with the AS under the appropriate grant |
| Relaying a user token meant for `order-api` to `payments-api` | Wrong audience usage | Token exchange or valid audience/delegation design |
| Caching `ALLOW` by `sub` and reusing for every action | Permission from one request misapplied to another | Cache by validation context; check action/resource per request |
| Signed JWT remains usable after scope revocation | Old permissions remain valid until expiry without revocation controls | Reasonable TTLs, revocation policies, introspection/denylists where needed |
| Services put access tokens in logs and URLs | Token leakage and reuse | Send only via Bearer header over TLS; redact and protect secrets |

## 11. Testing Permissions per Service Action

For `inventory-api`, build a test suite of tokens issued by a trusted AS:

| Test Case | Token / Request | Expected Result |
|---|---|---|
| **Correct action** | `aud=inventory-api`, `scope=inventory:reserve`, `POST /reservations` | Passes authn/scope checks; executes only if tenant/order/stock are valid |
| **Missing action** | `scope=inventory:read`, `POST /reservations` | 403, no reservation created |
| **Same-prefix scope** | `scope=inventory:reserve:preview`, `POST /reservations` | 403 unless exact `inventory:reserve` scope is present |
| **Wrong audience** | `aud=payments-api`, `scope=inventory:reserve` | 401 at `inventory-api` |
| **Wrong issuer** | Token issued by untrusted AS | 401; never load keys chosen by the token |
| **Expired JWT** | `exp` elapsed | 401 even if JWKS cache still holds the key |
| **Revoked opaque token** | Introspection `active=false` | 401; cache revocation state per policy |
| **Wrong caller** | Valid scope but `client_id=other-worker` not in allowlist | Rejected per policy; not executed |
| **Cross-tenant** | Valid token, `orderId` belongs to another tenant | Backend rejects before writing data |
| **Wrong HTTP method** | `inventory:read` used on `PATCH /stocks/sku-7` | 403, stock count unchanged |
| **Replay same command** | Resend identical charge/reservation request | No duplicate side effects when idempotency policy applies |
| **Sender constraint missing proof** | DPoP/mTLS-bound access token lacks valid proof | Rejected per profile |
| **Gateway bypass** | Call backend directly skipping gateway | Backend still enforces authn/authz |
| **AS disconnected** | Opaque token lacks valid cached state | Fail closed; never silently allow |

Also test JWKS key rotation, clock skew, encoded paths, route precedence, missing/duplicate `Authorization` headers, multiple gateway instances, and permission changes for a service after tokens have already been issued.

### Reasoning Exercises

`order-worker` holds a JWT access token with a valid signature and lifetime:

```json
{
  "iss": "https://id.example.com",
  "client_id": "order-worker",
  "aud": ["inventory-api"],
  "scope": "inventory:read inventory:reserve"
}
```

**Scenario A:** The service sends `POST /reservations` to reserve stock in a permitted warehouse. Provided all other claims/lifetimes are valid and the `inventory:reserve` rule passes, the backend **can** execute after checking business logic, tenant, and idempotency.

**Scenario B:** The same token is sent to `PATCH /stocks/sku-7`. The backend must **reject** because `inventory:adjust` is missing, even though the token carries `inventory:reserve` and `inventory:read`.

**Scenario C:** The same token is sent to `POST /charges` on `payments-api`. The backend must **reject** because the token is not intended for `payments-api` and lacks `payments:charge`. You cannot resolve this by letting another API “trust any JWT from the same issuer”.

**Scenario D:** The token still carries `inventory:reserve`, yet `order-worker` was stripped of that permission at the AS after issuance. A system validating JWTs solely offline may not notice immediately. You need policies for token lifetime, revocation/introspection/denylists, or additional permission-state checks proportional to risk.

## 12. Production Operations Checklist

- Scopes are consistently named by **business action** with explicit tables of owners, allowed callers, APIs, and routes.
- The AS issues tokens based on client identity, grants, and policies; requested scopes are never treated as automatically granted.
- Every resource server verifies **issuer, audience, signature/introspection, expiry, token type, scope**, and sender-constraint bindings where applicable.
- Backends validate **tenant, owner, resource ID, amount, state, and business constraints** before executing actions.
- Service-to-service requests carry narrow-audience access tokens; multi-hop/user delegation uses proper authorization and token exchange models where needed.
- Never use ID tokens or refresh tokens to call APIs; never infer user identity from client-credentials tokens.
- Tokens/credentials are protected at rest and in transit; TTL, caching, refresh, revocation, and key rotation follow clear rules.
- Automated tests cover missing scopes, lookalike scopes, wrong audiences, wrong clients, revoked tokens, direct backend access, replay, and identity system failures.
- Monitoring reflects **client -> API -> action -> outcome** without exposing tokens or sensitive data.

**Core mindset:** *service identity tells who is calling; audience restricts where the token may be used; scope states which actions the token may request; resource authorization decides whether that action is valid on the specific data.* Scopes per service action are effective when all four layers are consistently enforced throughout the access token lifecycle.

### Standard References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) (definition of scope and `client_credentials`)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449)
