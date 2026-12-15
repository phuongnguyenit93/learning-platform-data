# Delegation between client and resource

## 1. Who participates in OAuth 2.0 delegation?

In the **OAuth2 roles** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, **delegation** is granting a client the ability to access **a specific resource** within a **defined scope**, instead of having to know the user's password or possess all of the user's privileges. OAuth 2.0 establishes a trust boundary: the **authorization server (AS)** issues access tokens per grant and policy; the **resource server (RS)** only permits a client using a valid token issued for that resource with sufficient permissions.

Example: Alice uses the `sales-dashboard` application to view orders that Alice is permitted to read. The application must not unilaterally assert `scope=orders.read` and fetch every order. It must go through a valid authorization flow, receive an access token **intended for `orders-api`**, and present the token when calling the API. `orders-api` then verifies the token, access scope, and Alice's permissions on the specific order.

> **Core takeaway:** The Client **requests** permissions; the AS **decides which permissions to grant**; the RS **enforces** permissions. A user may consent to a delegation request, yet cannot grant permissions exceeding what they or organizational policy allow.

### Learning objectives

After this lesson, you will be able to:

1. Accurately distinguish the four OAuth roles: **resource owner**, **client**, **authorization server**, and **resource server**.
2. Explain the path **permission request → consent/policy → access token issuance → RS verification**.
3. Separate **delegated user access** from **app-only access** via client credentials and machine identities.
4. Use scope, audience, issuer, subject, and client identity in the proper context; never treat a valid token as permission on every object.
5. Design delegation across multiple microservices using token exchange or a controlled service authority model.
6. Identify confused deputy, token substitution, cross-tenant access, token theft, and replay; implement checks in Java/Spring Security.

Throughout this lesson, `example.test` domains, client identifiers, tokens, and records are **hypothetical** examples, not real endpoints or production credentials.

## 2. The four OAuth 2.0 roles and responsibility boundaries

RFC 6749 defines the core roles as follows:

| Role | Responsible for | In the orders example | Do not confuse with |
| --- | --- | --- | --- |
| **Resource Owner (RO)** | Party capable of granting access to a protected resource; when human, called the end-user | Alice, who has rights over certain orders | OAuth client, AS, or someone who always has every permission |
| **Client** | Application requesting access to resources, on behalf of the RO or in its own name | `sales-dashboard` | Browser/user; a client may have a backend, frontend, and multiple components |
| **Authorization Server (AS)** | Authenticates RO when needed, evaluates grant/consent/policy, and issues access tokens | `https://auth.example.test` | Resource server only receiving tokens, or where all domain decisions are resolved |
| **Resource Server (RS)** | Stores/serves protected resources, verifies access tokens, and authorizes requests | `orders-api` | AS issuing tokens; the RS must never self-issue scopes from a request |

A real system may co-locate the AS and RS within the same product or deployment. Regardless of physical placement, **logical responsibilities and verification checks must remain distinct**.

### 2.1. Minimal delegation diagram

~~~mermaid
flowchart LR
    U["Alice / Resource Owner"] -->|"Controlled authorization"| AS["Authorization Server"]
    C["sales-dashboard / Client"] -->|"Requests scope + resource"| AS
    AS -->|"Issues access token for orders-api"| C
    C -->|"Bearer access token"| RS["orders-api / Resource Server"]
    RS -->|"Verifies token, scope, aud, object policy"| P["Permitted orders"]
    RS -.->|"Trusted JWKS or introspection"| AS
~~~

The dashed line indicates that the RS can fetch public keys from JWKS or query token status via introspection, depending on access token format and design. It does not mean every JWT request must call the AS.

### 2.2. Delegation is not handing over passwords

In a properly designed OAuth flow, the client **does not need** Alice's password to call `orders-api`. Alice authenticates at the AS or associated identity provider; the AS then evaluates permissions and issues an appropriate token to the client.

An access token is a **credential representing permissions granted in a specific context**; it does not by itself prove Alice just logged in or is allowed to perform everything Alice can do. In OpenID Connect (OIDC), the **ID token** serves the client to authenticate the end-user; the **access token** is received and verified by the resource server to protect APIs.

### 2.3. "Client is granted access" does not mean "client owns the data"

A client may be permitted to read orders Alice can view, without owning rights to update HR accounts or access orders belonging to another tenant. The AS may grant `orders.read`, yet the RS must still verify **the relationship between principal, tenant, and record**.

OAuth provides the delegation framework; it does not standardize full domain models such as RBAC, ABAC, or per-object access-control lists.

## 3. Two primary contexts: user-delegated and app-only

Not every access token acts "on behalf of a user". This is the most important boundary when modeling OAuth roles.

| Property | **User-delegated access** | **App-only / machine-to-machine** |
| --- | --- | --- |
| Typical grant | Authorization Code + PKCE | Client Credentials |
| End-user in grant | Yes, usually requires authentication | No interactive user required |
| Basis of permissions | RO rights, client allowlist, consent if needed, AS policy | Client/service registration, workload identity, and AS policy |
| Primary principal | User/subject plus OAuth client/actor per profile | Client/service principal |
| Scope | Permissions delegated to client within user and policy limits | Permissions granted directly to the client/service |
| Resource server checks | Token + user/tenant/object ACL + client context if required | Token + service identity/tenant/object policy |
| Refresh token | May be issued per grant, client type, and AS policy | Should not be issued by default; RFC 6749 says **SHOULD NOT** in client credentials |
| Consent screen | May appear, not mandatory every time | Typically no user consent screen |

**Dangerous mistake:** reading the `sub` claim and always assuming it represents a human end-user. An AS may set `sub=client_id` or a service principal for client credentials depending on the profile. APIs must know the **token type and grant semantics** instead of applying a single interpretation to every token.

### 3.1. User-delegated access

Example of Alice using the dashboard to read her sales team's orders:

~~~text
RO:            Alice
Client:        sales-dashboard
AS:            auth.example.test
RS:            orders-api
Requested:     orders.read orders.write
Client policy: orders.read
Granted:       orders.read
Audience:      orders-api
~~~

Even if Alice consents to both read and write, if the AS only registered read permission for `sales-dashboard`, the AS must still withhold write permission. Even if the token holds `orders.read`, the RS must still withhold orders Alice is not allowed to see.

### 3.2. App-only access

Example of an `inventory-sync` job needing to read product catalogs:

~~~text
Principal:    inventory-sync-prod (service/client identity)
Grant:        client_credentials
Requested:    inventory.read
AS policy:    client may call inventory-api, may not call payments-api
Granted:      inventory.read
Audience:     inventory-api
~~~

Alice does not grant permissions for this job. Approval may come from an administrator or AS policy mechanism. If a machine-to-machine action is triggered by a request from Alice, the backend must still distinguish whether the operation uses the **service's own permissions** or **acts on behalf of Alice**; never use a privileged service token to bypass user permissions.

### 3.3. When is the resource owner not an end-user?

By OAuth 2.0's definition, a resource owner is an entity capable of granting access; it does not always have to be human. However, profiles/grants have distinct semantics. Do not fabricate a fake consent UI for client credentials, and do not assign a human subject to a machine token merely to reuse an authorization rule written for end-users.

## 4. Delegated authorization flow: Authorization Code + PKCE

For user-facing applications, **Authorization Code + PKCE** is widely recommended so clients request permissions without directly handling user passwords.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Resource Owner
    participant C as sales-dashboard / Client
    participant AS as Authorization Server
    participant RS as orders-api / Resource Server
    U->>C: Clicks "View orders"
    C->>AS: Authorization request: scope=orders.read, PKCE, state
    AS->>U: Authentication + consent if required by policy
    U-->>AS: Authenticates / approves
    AS->>AS: Verifies client, redirect, user rights, scope, resource
    AS-->>C: Authorization code to registered redirect URI
    C->>AS: POST /token: code + code_verifier (+ client auth if needed)
    AS-->>C: Access token aud=orders-api, scope=orders.read
    C->>RS: GET /orders/123 + Authorization: Bearer AT
    RS->>RS: Verifies issuer, signature/active, aud, exp, scope, tenant/ACL
    RS-->>C: Returns permitted data or 401/403
~~~

Mandatory requirements depend on client type and version/profile: confidential clients must authenticate appropriately at the token endpoint; public clients must not rely on a secret embedded in browser/mobile code to prove confidentiality. PKCE binds the authorization code to `code_verifier`, while `state` lets the client bind the authorization response to the transaction, preventing CSRF by design.

### 4.1. Illustrative authorization request

~~~http
GET /authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fclient.example.test%2Fcallback&scope=openid%20orders.read&state=<unpredictable-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

Here `openid` is the OIDC scope for end-user authentication; `orders.read` is the business scope requesting access at `orders-api`. To specify the target API, the AS may support **resource indicators** (RFC 8707), e.g., `resource=https://orders.example.test/`, with the audience decided by policy.

Placeholders `<...>` are illustrative only; production values must be generated per standard, and authorization codes/PKCE verifiers must never be logged.

### 4.2. Exchanging the code for a token

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=<registered-redirect-uri>&client_id=sales-dashboard&code_verifier=<original-verifier>
~~~

The authorization code is short-lived, bound to the client and grant conditions, and **single-use**. If two threads attempt to exchange the code simultaneously, the AS must enforce atomic single-use; the client must never treat a lost timeout response as license to mint unlimited tokens from the same code.

A hypothetical token response:

~~~json
{
  "access_token": "<access-token-for-orders-api>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

If the response includes an ID token because the client uses OIDC, the ID token is **not** a bearer access token to send to `orders-api`. The client must send the actual API access token. Whether a refresh token is issued depends on the grant, scope, client type, policy, and OIDC requirements.

## 5. Client Credentials: service permissions are not user permissions

In the OAuth client credentials grant, the client authenticates to the AS to request an access token under the **client's own approved permissions**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

HTTP Basic here illustrates a confidential client registered for `client_secret_basic`; OAuth also supports appropriate methods like private-key JWT, mTLS, or workload identity federation per profile/AS. Never hardcode client secrets into repositories or embed them in public client apps.

If the AS issues a JWT with audience `inventory-api`, `inventory-api` verifies:

1. **Issuer** and signing key or introspection endpoint belonging to a trusted AS.
2. **Token type/profile** matches an access token; not an ID token or client assertion.
3. **Audience** is `inventory-api`, not another API.
4. **Scope** `inventory.read` suffices for the task; client permissions stay within policy.
5. **Principal and tenant** represent a service/machine authorized to access the specific data.

An API must never implicitly interpret a service token as "Alice consented" or "Alice is acting" without valid delegation proof. Concluding "the service has permission X" is completely different from "Alice has permission X".

## 6. Scope, consent, and scope policy: clients do not grant themselves permissions

In OAuth 2.0, a client can **request** one or more scopes. The AS evaluates client registration, grant, resource owner or service rights, consent where applicable, organizational policy, audience, and risk conditions before issuing an access token.

Example:

~~~text
Client requested:       orders.read orders.write
Registered client:      orders.read
Alice authorization:    orders.read orders.write (in tenant shop-a)
Consent:                orders.read
AS policy allowed:      orders.read
Granted to client:      orders.read (for orders-api)
~~~

The AS may narrow scopes or deny the request per profile/policy; OAuth 2.0 does not require every AS to automatically grant the valid intersection. When granted scope differs from requested scope, the token response must reflect the granted scope per RFC 6749. **The client must enforce permissions based on what was actually granted, not the scope string it sent.**

### 6.1. Consent does not replace permissions

**Consent** is approval for a client to access under defined conditions. Alice cannot grant `sales-dashboard` read access to `shop-b` tenant orders if Alice lacks read rights on them. An administrator can approve an app/scope per organizational policy, yet admin consent does not give every subject rights over every record.

Moreover, **a consent screen does not have to appear on every token issuance**: prior consent may exist, pre-authorization policy may apply, or the grant may lack an interactive end-user such as client credentials.

### 6.2. Scope differs from role and object-level authorization

A resource server may enforce conditions like:

~~~text
ALLOW GET /orders/123 IF:
  accessToken.validFor(orders-api)
  AND accessToken.hasExactScope("orders.read")
  AND principal.isActive()
  AND order(123).tenantId == principal.allowedTenant
  AND domainPolicy.canRead(principal, order(123))
~~~

The `orders.read` scope restricts the **operation category** delegated to the client; system roles/ACLs/ABAC determine **who can access which record**. Using `scope.contains("orders.read")` on a raw string is wrong because it can falsely match `orders.readonly`; split the scope list per profile and match **exact tokens**.

### 6.3. Delegation should follow least privilege

A sound design typically:

- Defines clear scopes per API/action: `orders.read`, `orders.write`, `orders.export`.
- Requests only `orders.read` when users view lists; requests `orders.write` through a valid authorization flow only when functionality requires it.
- Constrains scopes by registration and grant type—for example, client credentials cannot request user-administration scopes.
- Enforces object/tenant permissions at the RS, even when scopes match.
- Uses short TTLs and narrow audiences to limit blast radius if an access token leaks.

**Never use a refresh token to escalate scopes** beyond the granted authorization. Requesting additional permissions must go through an appropriate authorization flow evaluated by the AS; for refresh tokens, RFC 6749 forbids requesting scopes exceeding what the resource owner originally granted.

## 7. Audience: ensuring the token is truly meant for the resource server

One AS may serve `orders-api`, `inventory-api`, and `payments-api`. Because all trust the AS's signature, if an RS checks only `iss` and the signature while **skipping `aud`**, a token for a low-sensitivity API can be used at a high-sensitivity API—a classic path to **cross-resource token substitution** and **confused deputy**.

Illustrative JWT payload example:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["inventory-api"],
  "client_id": "sales-dashboard",
  "scope": "inventory.read",
  "exp": 1795400300
}
~~~

This token **must not be accepted at `orders-api`**. Even if it carried `scope=orders.read` and a valid signature, `aud=inventory-api` establishes that the token **is not meant for orders**.

### 7.1. Audience is resource identity, not client ID

| Value | Meaning in contract | Do not infer |
| --- | --- | --- |
| `iss=https://auth.example.test` | Which AS issued the token | Every API trusting that AS can accept it |
| `aud=orders-api` | Token targets RS `orders-api` | User/client has rights on every order |
| `client_id=sales-dashboard` | Client issued the token | This is the user or resource |
| `sub=alice` | Token subject per profile | Alice is currently permitted to perform any action |
| `scope=orders.read` | Granted operation category | Cross-tenant reading allowed |
| `exp` | Token acceptance deadline | Token was not revoked or permissions still hold |

In OIDC, ID tokens typically target the **OIDC client** as audience, whereas OAuth access tokens target the **resource/API**. APIs must never accept ID tokens in place of access tokens simply because signature and `sub` look valid.

### 7.2. Resource Indicators (RFC 8707)

When supported by the AS, the client can specify the target resource:

~~~text
resource=https://orders.example.test/
scope=orders.read
~~~

The AS treats the requested resource as **an input to validate**. The AS must confirm the client and grant are authorized for that resource; never blindly grant any audience simply because the client sent a valid URI. For token profiles using `aud="https://orders.example.test/"`, the RS must match against the **identifier agreed upon with the AS**, never deriving it from a client-controlled `Host` header.

### 7.3. Multi-audience is not inherently wrong, yet widens boundaries

A JWT with `aud=["orders-api","inventory-api"]` can be structurally valid if intentionally issued by the AS. However, a bearer token accepted at two resources expands where the token is valuable and demands consistent scope policies. For sensitive APIs, **prefer per-resource tokens**; if multi-audience is used, the RS must maintain a clear allowlist/policy and check its own audience rather than checking "token has at least one audience in the company's API list".

## 8. Client identity, subject identity, and actor: who is really acting?

A token may represent a **delegating user**, a **service authorized to act**, or an **actor acting on behalf of a subject**. Recording or checking the wrong role creates business vulnerabilities and misleading audit trails.

### 8.1. Two independent questions

For a request `POST /orders/123/cancel`:

1. **Who is the principal authorized to act on the order?** E.g., Alice, a service principal, or an explicit actor/subject under delegation.
2. **Which client/workload is presenting the token to make the request?** E.g., `sales-dashboard` or `order-orchestrator`.

The answers can differ: Alice is the delegating user, while `sales-dashboard` is the client. If `order-orchestrator` calls downstream on Alice's behalf, the actor may be `order-orchestrator` and the subject Alice per a token exchange profile.

### 8.2. Claim semantics depend on the token profile

| Claim / attribute | Commonly represents | Notes |
| --- | --- | --- |
| `sub` | Token subject | Can be a user or service depending on grant/profile |
| `client_id` | OAuth client issued the token | RFC 9068 specifies rules; not synonymous with `sub` |
| `aud` | Resource server receiving the token | Not always a client ID; check token type |
| `scope` | Granted permissions | Not synonymous with roles or blanket object permissions |
| `act` | Actor in token-exchange profiles when present | Trust only after verification; structure/semantics must follow AS contract |
| `azp` | Authorized party in profiles using it, notably OIDC | Never substitute for `client_id` or audience on every JWT |
| `tenant_id` | Tenant per AS/app extension | Not a universal registered claim; verify source and policy |
| `jti` | Token identifier | Useful for audit/revocation if AS/RS tracks state; does not prevent replay alone |

Do not merge all `roles`/`groups`/`scp`/`scope` claims into one global permission bag. Each AS/token profile must define explicit converters and mappings. For example, Spring Security by default maps OAuth scopes to `SCOPE_...` authorities, while custom roles need explicit mapping.

### 8.3. Distinguish impersonation from actor-tracked delegation

**Impersonation** typically describes one party acting as another principal, sometimes omitting the actor's identity in tokens/traces. **Actor-tracked delegation** preserves both subject and actor when supported by contract so downstream systems know who is acting for whom.

For critical transactional systems, prefer audits capturing full context:

~~~text
subject = Alice
actor = order-orchestrator
client = sales-dashboard / exchange client per contract
resource = payments-api
action = payments.create
authorization = grant/policy verified by AS and RS
~~~

This is an **application audit model**, not a mandatory standard claim set in every token. Never invent `act=order-orchestrator` by letting clients inject an `X-Actor` header and trusting it for authorization.

## 9. Multi-service delegation: never forward access tokens blindly

A client may call service A, which then needs to call service B:

~~~text
Browser -> orders-api -> payments-api
~~~

On the first hop, the browser sends an `aud=orders-api` token to `orders-api`. When orders calls payments, **never forward the same token by default**: `payments-api` must require a token **intended for payments**, and permission to execute payment operations does not follow from an order-reading scope.

### 9.1. Dangerous pattern: forwarding Bearer tokens across wrong audiences

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant O as orders-api
    participant P as payments-api
    U->>O: AT aud=orders-api, scope=orders.read
    O->>P: Forwards same AT (wrong resource)
    P->>P: Checks only signature/iss; skips aud
    P-->>O: Returns data or performs action outside grant
~~~

If `payments-api` holds privileged backend credentials and acts on a wrong-resource token, it can become a **confused deputy**. A shared issuer does not turn an access token into a universal credential across APIs.

### 9.2. Token exchange per RFC 8693

When delegation across services is required, the AS/security token service (STS) may support **OAuth 2.0 Token Exchange**:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice
    participant O as orders-api / downstream client
    participant AS as Authorization Server / STS
    participant P as payments-api
    U->>O: AT1: aud=orders-api
    O->>O: Verifies AT1, Alice's rights on request
    O->>AS: Token exchange: AT1 + resource=payments-api + scope
    AS->>AS: Checks client, subject, actor, scope, audience, policy
    AS-->>O: AT2: aud=payments-api, permitted rights
    O->>P: Authorization: Bearer AT2
    P->>P: Verifies AT2 + subject/actor + object policy
    P-->>O: Valid result or denial
~~~

An illustrative request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <registered-service-client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<incoming-access-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Fpayments.example.test%2F&scope=payments.create
~~~

This illustrates **protocol structure**, not an endpoint guaranteed on every AS. Token exchange succeeds only if the AS registered the client/actor, understands the subject token, verifies trust, permits the resource and scope, and checks policy. The AS **must never automatically escalate** `orders.read` into `payments.create` just because a service can call the token endpoint.

### 9.3. Subject and actor in token exchange

RFC 8693 provides subject tokens, actor tokens, and the `act` claim in supporting configurations/profiles. Illustrative payload **showing how delegation trails are preserved**, not mandatory output from every AS:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "alice",
  "aud": ["payments-api"],
  "scope": "payments.create",
  "client_id": "order-orchestrator",
  "act": {
    "sub": "order-orchestrator"
  },
  "exp": 1795400300
}
~~~

The resource server must understand `sub`, `act`, and `client_id` per the AS contract before enforcing authorization. Never let actors self-declare `sub=admin` or clients pick post-exchange permissions themselves.

### 9.4. Token exchange vs. token forwarding vs. client credentials

| Method of calling service B | Identity / authority | Risks to avoid |
| --- | --- | --- |
| Forwarding A's access token | Token still has `aud=A`, invalid at B | B skips audience checks and accepts wrong-resource tokens |
| Token exchange/OBO | New token `aud=B`; can preserve user/actor per profile | AS over-escalating privileges or RS misunderstanding actor |
| Service A's client credentials | Service A acts under **its own** permissions | Bypassing Alice's rights when Alice initiated the action |
| Backend holds separate token issued for B | Token matches B and issued under valid grant | Caching wrong principal/tenant/scope or leaking credentials |

**No single approach fits every business case automatically.** For independent system tasks, an app-only token may suit. For sensitive operations on Alice's behalf, use delegation or authorization bindings enforcing Alice's actual rights.

## 10. A resource server does not authorize merely by verifying signatures

At the RS, **authentication/validation** and **authorization** are separate steps. Bearer token authentication typically means verifying a valid credential from a trusted AS and building a security principal per profile. Authorization asks whether that principal/client/actor is permitted to perform **this operation on this resource**.

### 10.1. Pre-authorization validation checklist

For JWT access tokens:

1. Accept only the specified access token format/profile; reject ID tokens, refresh tokens, or JWT client assertions.
2. Configure trusted issuers, JWKS/key sets, and allowed algorithms; never fetch arbitrary `jku`/`x5u` URLs from JOSE headers.
3. Verify the JWT signature and valid claim types; enforce sensible parser/DoS limits.
4. Require matching `iss` and `aud` containing **this RS's expected audience**.
5. Check `exp`, `nbf`, and time rules per profile with minimal clock skew.
6. Check exact granted scopes/authorities for the action, grant/principal type, and tenant/domain policy.

For opaque access tokens, the RS calls a **configured, authenticated introspection endpoint**, trusting only `active` and metadata returned per the AS contract. `active=true` does not permit a token everywhere: verify audience/resource binding, scope, principal, and object rights. Never fail open when introspection times out.

### 10.2. Decision table when Alice calls `orders-api`

| Token / request state | Outcome at `orders-api` |
| --- | --- |
| Validly signed JWT, valid issuer, `aud=orders-api`, `scope=orders.read`, Alice permitted on order 123 | Allow reading order 123 |
| Validly signed JWT, valid issuer, `aud=inventory-api`, identical scope | **Deny** due to wrong resource |
| JWT matches audience but lacks `orders.read` | **Deny** due to insufficient scope |
| JWT matches audience/scope, order belongs to another tenant | **Deny** due to object policy |
| Expired JWT `exp` | **Deny** even if user still has an active session |
| OIDC ID token with `sub=alice` used as access token | **Deny** due to wrong token type/purpose |
| Valid client credentials token for `inventory-sync`, endpoint requires user-delegated action | **Deny** unless policy permits the service |
| Opaque token `active=false` | **Deny** even if client injects extra scopes in request |

In OAuth Bearer APIs, invalid tokens normally return `401` with `WWW-Authenticate: Bearer error="invalid_token"`; valid tokens lacking scope normally return `403` with `insufficient_scope` per RFC 6750. For object-level policy failures, systems may choose `403` or `404` to prevent information disclosure.

### 10.3. Never derive permissions from client-supplied headers

Never let the frontend send:

~~~http
X-User: alice
X-Role: ADMIN
X-Tenant: shop-a
X-Actor: trusted-orchestrator
~~~

and use those values instead of token validation. If a gateway forwards identity headers to backends, there must be a **hop-protecting trust boundary** where the gateway overwrites client headers and backends trust only authenticated gateways. In many systems, having the RS verify access tokens directly is easier to audit.

## 11. AS policy and resource policy must complement each other

**Authorization server policy** determines which tokens may be issued. **Resource-server policy** determines which actions may run on the current resource. In many architectures, the AS owns no order data and therefore cannot make final per-order decisions.

### 11.1. Decisions typically owned by the AS

| Policy | Question checked by AS | Example |
| --- | --- | --- |
| Client registration | Is the client allowed this grant/scope? | Dashboard only allowed `orders.read` |
| Client authentication | Did the confidential client prove its identity? | Registered private-key JWT or mTLS |
| Resource owner | Is Alice permitted to delegate this action? | User belongs to tenant `shop-a` |
| Consent/pre-authorization | Did RO/admin/organization authorize client within this scope? | Consent `orders.read` |
| Audience/resource | Which resource is the token issued for? | `aud=orders-api` |
| Grant restrictions | User-delegated or client credentials—is the grant allowed? | Withhold user-only scopes from machine clients |
| TTL/refresh | How long does the access token live; is an RT issued? | 5-min AT, RT per policy |
| Risk and session controls | Are MFA/step-up, trusted devices, or other checks needed? | Sensitive exports require strong auth |

Not all of these capabilities are mandatory core OAuth 2.0 requirements; some depend on IAM products and extensions. What remains invariant is that **tokens are issued on a trusted permission basis**, not at the client's unilateral demand.

### 11.2. Decisions typically owned by the resource server

~~~text
Resource request: GET /v1/orders/123
Actor/subject:   Alice through sales-dashboard
Access token:    iss=auth.example.test; aud=orders-api; scope=orders.read

orders-api:
  (1) Validate token profile and issuer/signature/status
  (2) Validate aud/exp/nbf and exact granted scope
  (3) Resolve order 123 from trusted data store
  (4) Enforce order.tenantId == principal.allowedTenant
  (5) Enforce assignment/owner/role/domain constraints
  (6) Audit subject + client/actor + action
~~~

If order 123 belongs to tenant B while Alice only has tenant A permissions, the RS must deny even with a validly signed AS token. Never take `tenant_id` from a URL, query param, or header and treat it as proof the client belongs to that tenant.

### 11.3. Bounded delegation

A secure system should treat delegated authority as **upper-bounded by multiple boundaries**:

\[
\text{AllowedAction} =
\text{ValidTokenForResource}
\land \text{GrantedScope}
\land \text{PrincipalPermission}
\land \text{DomainPolicy}
\]

This is an illustrative logical expression, not a mandatory protocol formula. For user delegation, actor/client policies, consent, and tenant constraints may be added. For machine identities, never use "Alice's permissions" when Alice is absent; apply the service principal's policy instead.

Never build an API that returns data solely on `hasAuthority("SCOPE_orders.read")` while skipping record-level checks.

## 12. Access tokens, refresh tokens, and delegation lifecycles

Delegation does not end when the AS issues a token. User permissions, client registrations, consent, and session states can change while a token remains unexpired.

### 12.1. Short-lived access tokens; refresh tokens are not access tokens

- **Access tokens** are sent by clients to the RS; they must match issuer/audience/scope/time/token profile.
- **Refresh tokens** are sent by clients to the **AS token endpoint** to obtain new ATs while grant and policy allow. Never send RTs to resource APIs.
- **OIDC ID tokens** help clients authenticate end-users; never use them as API bearer tokens.
- **Authorization codes** are single-use short-lived credentials in the authorization code flow; never send them directly to call an RS.

A bearer access token can be copied and replayed throughout its validity window. Short lifetimes **shrink the exposure window** without eliminating immediate replay.

### 12.2. Refresh-token rotation and grant scope

If the AS uses refresh-token rotation, an RT is exchanged for a new RT and the previous one is invalidated:

~~~text
RT-1 --refresh--> RT-2 --refresh--> RT-3
~~~

Reusing an old RT may be treated as replay and trigger revocation per AS policy. Clients need **single-flight** refreshes to avoid parallel tabs/pods exchanging RT-1 concurrently, store new AT/RT pairs atomically via versioning/CAS, and never expand scope or audience beyond the granted authorization.

For client credentials, refresh tokens are usually omitted; the service re-authenticates to the AS for new ATs per policy. Never bolt a fake user consent screen onto client credentials just to mimic user delegation.

### 12.3. Logout/revocation and changing permissions

When Alice logs out or withdraws consent:

1. The application closes the local session and clears tokens it manages.
2. To block obtaining new ATs, call the revocation endpoint (RFC 7009) or the AS's grant/session revocation API.
3. The RS must decide whether **unexpired access tokens** are blocked immediately. Locally verified JWTs may remain accepted until `exp` unless supplementary revocation/denylist state exists.
4. For opaque tokens, introspection can return `active=false` once the AS revokes; caching `active=true` still introduces delay.
5. If a user loses a role/tenant permission, domain policy must block accordingly; never assume stale role claims inside a JWT update instantly.

**Logout is not refresh-token rotation.** Rotation sustains an active grant; logout aims to terminate continued use of the grant/RT within the requested scope.

### 12.4. When AS and RS views diverge

Example:

~~~text
10:00 AS issues AT for Alice, aud=orders-api, exp=10:05.
10:01 Admin revokes Alice's order-read permission.
10:02 RS verifies JWT offline and checks only scope.
~~~

The RS may still accept the old token if it fails to check live domain permissions or revocation state. If policy demands immediate revocation, check live user/ACL status, introspection/denylists, or an equivalent sync mechanism. Short TTLs alone cannot guarantee instantaneous revocation.

## 13. Preventing token theft, replay, and confused deputy

| Threat | Impact in delegation | Mitigation |
| --- | --- | --- |
| **Bearer token theft** | Attacker sends access token on behalf of valid client | TLS, restrict logs/storage, short TTL, narrow scope/audience, sender constraint where needed |
| **Token replay** | Copied token presented repeatedly while unexpired | DPoP/mTLS-bound AT and profile replay checks; never rely solely on `jti` presence |
| **Cross-resource token substitution** | Token for A used at B | RS verifies exact `aud`; AS issues tokens for approved resources |
| **Confused deputy** | Privileged service tricked into acting beyond caller's rights | Separate user/service authority, token exchange, and domain checks |
| **Consent phishing/over-scoping** | Malicious app asks for more rights than needed | Client allowlist, publisher validation, least-privilege scopes, clear consent UX |
| **Cross-tenant access** | Token has valid scope yet reads another tenant's records | Enforce tenant/object policy from trusted RS data |
| **Token type confusion** | ID token or client assertion used as access token | Verify token type/profile and audience |
| **Stale permission** | Old access token keeps scopes/roles after revocation | TTL, online state checks, revocation/ACL policy |
| **Key/source confusion** | RS trusts keys/JWKS from an unapproved issuer | Configured trusted issuers/JWKS; never fetch arbitrary `jku` |
| **Client credential leak** | Attacker mints ATs via client credentials | Secret manager, private-key auth/workload identity, rotation, audit |

### 13.1. Sender-constrained tokens do not replace audience

Ordinary bearer tokens can be replayed simply by copying the string. **DPoP (RFC 9449)** binds tokens to a public key and requires matching HTTP proofs (`htm`, `htu`, `iat`, `jti`, `ath`/nonce per profile). **mTLS certificate-bound access tokens (RFC 8705)** bind tokens to a client certificate; the RS must compare the token–certificate binding with the verified TLS peer.

Both mechanisms diminish the value of a copied token string **alone**. However:

- A legitimate client holding the private key still **must not** use an `aud=orders-api` token at `payments-api`.
- An actor can still exceed permissions if the RS verifies proof-of-possession while skipping scope/domain checks.
- If an attacker compromises both the token and the private key/proof generator, sender constraints are no longer a complete safeguard.

### 13.2. TLS and token storage

All exchanges of `authorization_code`, access tokens, refresh tokens, and client authentication must use TLS with **certificate + hostname validation**. An HTTP client with a `TrustManager` accepting all certificates can transmit RTs/client secrets to an attacker impersonating the AS.

Keep tokens out of URL queries, logs, tracing, error messages, and analytics. In browsers, consider a BFF to keep RTs server-side with hardened session cookies; never assume `HttpOnly` prevents CSRF/XSS by itself. Native apps should use platform-appropriate secure storage and implement refresh token rotation/revocation.

### 13.3. Confused deputy with high-privilege service tokens

A dangerous example:

~~~text
Alice: permitted to read order 123, not permitted to cancel payments.
orders-api: holds service token payments.admin for internal jobs.
Alice calls POST /orders/123/cancel-payment.
orders-api: checks only that Alice is logged in, then uses payments.admin to cancel.
~~~

Without a business authorization rule confirming Alice may cancel that payment, `orders-api` abuses its service privilege to perform what Alice is forbidden to do. This is **confused deputy**, even though every token has a valid signature.

Defense requires checking **the caller's permissions on the specific action** and bounding service authority; when direct delegation to payments is needed, use AS token exchange/OBO per policy while keeping accurate subject/actor and audience. Service tokens must be reserved for independent system tasks per contract.

## 14. Java/Spring Security: distinguishing resource server and OAuth client

Spring Security separates two easily confused capabilities:

- **Resource Server:** accepts bearer access tokens from callers, verifies them, and protects APIs.
- **OAuth2 Client:** acquires/manages access tokens that the application itself uses **when calling another API**.

A service in a microservice architecture **can be both an RS and an OAuth client**, yet these are **two separate trust directions**. Receiving an `aud=orders-api` token from Alice never authorizes forwarding that token to `payments-api`.

### 14.1. Configuring a resource server to accept JWTs

Example Spring Boot/Spring Security 6.x config for `orders-api`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.test
~~~

`issuer-uri` selects the trusted issuer and JWKS via metadata depending on framework/version. **It does not automatically know your business audience `orders-api`** in all configurations. Enforce explicit audience validation before creating an authorized principal.

### 14.2. `JwtDecoder` verifying issuer and audience

~~~java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class OrdersResourceSecurity {

    private static final String TRUSTED_ISSUER =
            "https://auth.example.test";
    private static final String JWKS_URI =
            "https://auth.example.test/oauth2/jwks";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri(JWKS_URI)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(TRUSTED_ISSUER);

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience().contains("orders-api")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                            "invalid_token",
                            "Access token was not issued for orders-api",
                            null));
        };

        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        standard, audience));
        return decoder;
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll());

        http.oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

**Explanation:**

1. The decoder fetches keys from a **fixed JWKS URL belonging to a trusted issuer**, not an arbitrary URL inside the JWT.
2. `JwtValidators.createDefaultWithIssuer` checks the issuer and standard framework validations; the audience validator requires `aud` to contain **exactly `orders-api`**.
3. `SCOPE_orders.read` and `SCOPE_orders.write` illustrate Spring Security's default scope-to-authority mapping. If the AS uses an array `scp`, separate roles, or a custom token profile, configure the converter **explicitly**.
4. This example assumes RS256-signed JWTs; in production, algorithm, trust, key rotation, and token `typ` profile must match the AS contract and library version.
5. Checking scope on routes alone **is insufficient** to stop cross-tenant access and broken object-level authorization.

This snippet is illustrative; add proper Spring imports for your version, method security configuration, exception handling, CSRF/cookies if browser sessions are used, and restrict unlisted endpoints.

### 14.3. Object-level policy using verified principal

~~~java
@Service
class OrderQueryService {
    private final OrdersRepository orders;

    OrderQueryService(OrdersRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.read') " +
        "and @orderPolicy.canRead(authentication, #orderId)")
    public OrderView getOrder(String orderId) {
        return orders.findById(orderId)
                .map(OrderRecord::toView)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}

@Component("orderPolicy")
class OrderPolicy {
    private final OrdersRepository orders;

    OrderPolicy(OrdersRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, String orderId) {
        if (!(auth instanceof JwtAuthenticationToken token)) {
            return false;
        }

        String subject = token.getToken().getSubject();
        String tenant = token.getToken()
                .getClaimAsString("tenant_id");
        if (subject == null || tenant == null) {
            return false;
        }

        return orders.findById(orderId)
                .map(order ->
                        tenant.equals(order.getTenantId())
                        && order.canBeReadBy(subject))
                .orElse(false);
    }
}
~~~

`OrdersRepository`, `OrderRecord`, `OrderView`, `OrderNotFoundException`, and `order.canBeReadBy` are **hypothetical domain types** that must be implemented separately. `#orderId` in SpEL requires compiling with parameter names preserved or explicitly naming `@P("orderId")`. This example depicts only a **user-delegated JWT** where `sub` maps to a user per AS contract; do not apply it verbatim to app-only tokens or opaque tokens.

If an API accepts both human users and service accounts, enforce two explicit policy branches:

~~~text
if principal is verified USER-delegated identity:
    check user scope + user tenant + order ownership
else if principal is verified SERVICE identity and allowed for this endpoint:
    check service scope + service tenant + service-specific policy
else:
    deny
~~~

In particular, never determine principal type solely from a client-supplied claim. Token type/identity semantics must come from **verified tokens and AS profiles**; `sub` carries different meanings across grants. For opaque tokens, `Authentication` is not necessarily a `JwtAuthenticationToken`; adapt trusted metadata into a unified domain principal.

### 14.4. Application acting as OAuth client to call another API

If `inventory-sync` uses client credentials, Spring Security OAuth2 Client can manage tokens for a registration:

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-as:
            token-uri: https://auth.example.test/oauth2/token
        registration:
          inventory:
            provider: company-as
            client-id: inventory-sync-prod
            client-secret: CLIENT_SECRET_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope: inventory.read
~~~

`CLIENT_SECRET_FROM_SECRET_MANAGER` is a **placeholder**, not a real secret value; in production, inject secrets via a secret manager or protected environment variables. For private-key JWT, mTLS, or workload federation, client authentication configuration differs.

An illustrative authorized-client manager:

~~~java
@Bean
OAuth2AuthorizedClientManager authorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService authorizedClients) {

    var manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                    registrations, authorizedClients);

    manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                    .clientCredentials()
                    .build());
    return manager;
}
~~~

Requesting an AT:

~~~java
OAuth2AuthorizeRequest authorizeRequest = OAuth2AuthorizeRequest
        .withClientRegistrationId("inventory")
        .principal("inventory-sync-prod")
        .build();

OAuth2AuthorizedClient authorized =
        authorizedClientManager.authorize(authorizeRequest);

if (authorized == null) {
    throw new IllegalStateException("Token authorization failed");
}

String accessToken = authorized.getAccessToken().getTokenValue();
// Send ONLY to inventory-api over HTTPS;
// never log accessToken or reuse it at payments-api.
~~~

This snippet illustrates client credentials in a service and **controlled token acquisition**; it does not perform token exchange/OBO and does not ensure the AT has the right audience unless the AS enforces matching policies. When a service needs delegation **on behalf of Alice**, use a flow/profile with explicit AS authorization verifying both subject and actor—never assume a client credentials manager turns a service token into a user-delegated token.

### 14.5. A service acting as both RS and client

For `orders-api`, you can structure it as:

~~~text
Inbound:
  Receive Alice's AT, aud=orders-api
  Verify token + user scope + domain permission

Outbound:
  Obtain a distinct AT, aud=payments-api
  Via valid token exchange / approved service grant
  Preserve delegation context if action is on behalf of Alice
  Call payments-api with this distinct token
~~~

Never write an HTTP interceptor that automatically forwards every inbound `Authorization` header downstream. Such an interceptor can leak tokens to other hosts or turn the system into a confused deputy if downstream skips audience checks.

## 15. Positive/negative test suite for delegation

Tests should include an AS and at least two mock RSs (`orders-api`, `payments-api`), signing test tokens with dedicated test keys. When testing audience, scope, or principal, **keep all other conditions valid** so you know exactly which validator fired; a system rejecting everything due to a broken JWKS does not prove audience policy works.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| D01 | Alice uses user-delegated token `aud=orders-api`, `orders.read`, matching tenant order | Reads order per domain policy |
| D02 | Client asks `orders.write` yet receives only `orders.read` | Client/API does not assume write permission |
| D03 | Scope request outside registration/policy | AS denies or narrows grant per contract |
| D04 | Alice consents to scope yet lacks business rights on another tenant's order | RS denies object-level access |
| D05 | User-delegated token used at resource with wrong `aud` | RS rejects despite valid signature |
| D06 | JWT has `aud=payments-api` with `scope=orders.read` | `orders-api` rejects |
| D07 | JWT missing `aud` when access-token profile requires it | RS rejects |
| D08 | JWT `aud=["orders-api","payments-api"]` | Accepted only if RS/AS explicitly permit multi-audience |
| D09 | Token `iss` from untrusted AS | RS rejects |
| D10 | Token matches issuer but invalid signature | RS rejects |
| D11 | Expired `exp` beyond clock skew | RS rejects |
| D12 | Client sends OIDC ID token to orders API | RS rejects wrong token purpose/audience |
| D13 | Client sends refresh token to resource API | RS rejects |
| D14 | Client sends `X-Role: ADMIN` while token lacks permission | RS ignores client-supplied header |
| D15 | Machine token `sub=inventory-sync-prod` posed as human Alice | Grant/principal-type policy rejects user-only action |
| D16 | Alice's user token used as service admin's own privilege | RS/domain policy blocks privilege escalation |
| D17 | App-only service token `aud=inventory-api`, `scope=inventory.read` | Permitted for appropriate machine task |
| D18 | Inventory machine token sent to payments | Payments rejects on audience |
| D19 | Token exchange with authorized client/actor and valid resource | AS may issue new token with right aud/scope |
| D20 | Token exchange asks `payments.admin` outside delegation | AS denies per policy |
| D21 | `orders-api` forwards `aud=orders-api` token to payments | Payments rejects on wrong aud |
| D22 | Token exchange returns forged `act` from unverified token | RS rejects or discards untrusted claim |
| D23 | Delegated AT has `sub=alice`, actor=orchestrator, valid scope | Authorizes/audits subject and actor per contract |
| D24 | Opaque token introspection returns `active=false` | RS rejects |
| D25 | Opaque token `active=true` without proving matching resource | RS rejects or enforces AS resource-binding contract |
| D26 | Introspection/JWKS TLS fails with no trusted result | Fail closed, grant no access |
| D27 | User loses order rights while JWT remains unexpired | Domain policy or revocation meets revocation SLA |
| D28 | Logout/revoked RT while old access JWT remains unexpired | RS follows published TTL/revocation policy |
| D29 | Two browser tabs refresh rotating RT simultaneously | Client single-flight; AS handles reuse per policy |
| D30 | DPoP/mTLS-bound access token used with wrong key/cert | RS rejects despite valid scope and aud |
| D31 | Token cache keyed by client ID mixes Alice and Bob | Tests detect and forbid returning wrong principal's token |
| D32 | Token cache reuses `aud=orders-api` for `payments-api` | Client/RS rejects; cache must partition by resource |
| D33 | Alice calls cancel payment; service holds admin token but Alice lacks rights | Domain policy blocks confused deputy |
| D34 | Client disabled at AS despite Alice's prior consent | AS issues no new tokens outside policy |
| D35 | User consented `orders.read` and wants `orders.write` added | Requires new valid authorization/grant, never scope escalation via RT |
| D36 | Token valid across all claims, record belongs to another tenant | RS rejects via ACL/tenant policy |

### 15.1. Controlled "role confusion" test

Construct two test tokens matching in issuer/exp/audience:

~~~json
{
  "user_delegated": {
    "sub": "alice",
    "client_id": "sales-dashboard",
    "aud": ["orders-api"],
    "scope": "orders.read"
  },
  "client_credentials": {
    "sub": "inventory-sync-prod",
    "client_id": "inventory-sync-prod",
    "aud": ["orders-api"],
    "scope": "orders.read"
  }
}
~~~

These two JSON objects are **illustrative claims only**, not valid JWTs. When generating test tokens, sign with test keys trusted by the RS and use token profiles distinguishing principal/authorized client types. If an endpoint is designed **exclusively for user-delegated tokens**, machine client requests must be rejected per policy even when scopes match. Conversely, machine-identity endpoints should not demand a fake user session.

Never guess token type merely from `sub` resembling a user email. Use AS-verified grant/principal/actor details and explicit contracts rather than heuristics like `sub.contains("@")`.

### 15.2. Multi-hop delegation testing

Set up a flow:

~~~text
Alice → orders-api (AT1, aud=orders-api)
orders-api → AS token exchange (AT1, subject/actor per contract)
AS → orders-api (AT2, aud=payments-api)
orders-api → payments-api (AT2)
~~~

Minimum test assertions:

1. AT1 is accepted only by `orders-api` and rejected by `payments-api`.
2. AT2 carries the payments audience and only actually granted scopes, not every scope requested by the client.
3. The AS verifies the actor's right to exchange and binds the delegated subject/resource.
4. `payments-api` enforces rights on the specific payment, not merely reading `act` and allowing.
5. Audits separate **subject**, **actor**, **client**, resource, and action; never log raw AT1/AT2.
6. Token exchange timeouts or `invalid_grant` errors **never fall back** to a privileged service admin token against policy.

### 15.3. Measure outcomes rather than HTTP status alone

A `403` response is necessary but insufficient. Verify that unauthorized requests **trigger no side effects**—no database writes, no downstream calls with privileged credentials, no false "success" audits, and no sensitive tokens/claims in logs. For read requests, confirm responses avoid leaking metadata about another tenant's object existence if policy hides it with 404.

## 16. Three real-world scenarios

### Scenario A: User consents, yet resource server returns another tenant's data

Alice consents for `sales-dashboard` to hold `orders.read`. The AS-signed token has `sub=alice`, `aud=orders-api`, and `scope=orders.read`. Alice changes the URL from `/orders/123` to `/orders/999`, where order 999 belongs to another tenant. The API verifies only token + scope and returns the order.

**Cause:** Scope delegation was mistaken for permission on all objects; RS lacked tenant/ownership checks (*broken object-level authorization*).

**Solution:** AS issues least-privilege scope and exact audience; RS fetches trusted order data and verifies tenant/owner/role/ACL before reading or writing. Never trust a client-supplied order tenant header to decide access.

### Scenario B: Privileged service becomes a confused deputy

Alice can read orders but cannot issue refunds. `orders-api` holds a `payments.refund` service credential for operational jobs. `POST /orders/123/refund` verifies only that Alice is logged in, then uses the service token to call payments and refund.

**Cause:** **Service** permissions were used in place of **Alice's delegated permissions** without policy permitting the action.

**Solution:** Domain policy confirms Alice is permitted to refund order 123; if payments needs principal/actor visibility, use AS-supported OBO/token exchange with narrow audience/scope and audit. If operational tasks require service credentials, isolate endpoints/caller policies so users cannot trigger them arbitrarily.

### Scenario C: Frontend sends ID token as an "access token"

After OIDC login, the client receives an ID token with `aud=sales-dashboard` and an access token with `aud=orders-api`. Due to a frontend bug, it sends the ID token via `Authorization: Bearer` to `orders-api`. The API checks only the shared issuer's signature and reads `sub=alice`, accepting it.

**Cause:** Confusing an OIDC authentication assertion for the client with an OAuth authorization credential for an API (**token type/audience confusion**).

**Solution:** RS accepts only profile-compliant access tokens, requiring expected audience `orders-api`, lifetime, scope, and domain permissions; reject ID tokens targeting client audiences. Clients never send ID tokens to call RSs. This illustrates why **client role differs from RS role**, even when both inspect JWTs signed by the same AS.

## 17. Delegation design checklist and self-check questions

### 17.1. Pre-production checklist

1. **Clear roles:** Identified RO, client, AS, and RS per flow; noted where a service acts as both RS and OAuth client?
2. **Permission model:** Separated user-delegated access, app-only service identity, and token-exchange subject/actor?
3. **Client registration:** Governed grant types, redirect URIs, client authentication, scopes, and resource allowlists?
4. **Grants and consent:** Does the AS verify RO/admin rights, consent where needed, and policies before issuing tokens?
5. **Audience:** Does each RS have a dedicated expected `aud`, and do clients/token exchanges target exact resources?
6. **Scope:** What scopes are actually granted; do APIs match exact scopes without using scopes as object ACLs?
7. **Token type:** Do APIs reject ID tokens/refresh tokens/client assertions, and validate JWT/opaque tokens per trusted profile?
8. **Subject/actor:** Does the domain understand `sub`/`client_id`/`act` per grant/profile without assuming service tokens are human?
9. **Multi-hop:** Avoid forwarding wrong-audience bearer tokens; apply anti-escalation policy and full auditing on OBO/exchange?
10. **Domain authorization:** Are tenant, owner, role/ACL, resource state, and actor permissions checked at the RS?
11. **Lifecycle:** Are TTL, refresh rotation, logout, revocation, and impact on unexpired ATs clearly defined?
12. **Transport/security:** TLS/certificate verification, secure token storage/log redaction, DPoP/mTLS where appropriate, and replay limits?
13. **Incident/audit:** Safe audit logs recording client/subject/actor/resource/action, monitoring scope escalation and confused deputy?
14. **Tests:** Covered user vs. machine, cross-tenant, cross-audience, ID token misuse, multi-hop exchange, and race/revocation?

### 17.2. Self-check questions

**Question 1.** Alice consents to `orders.read` for the dashboard. Can the dashboard read every order in the company?

**Answer:** No. Consent is part of granting permissions to the client; `orders-api` must still verify Alice's rights on each order and tenant.

**Question 2.** In `client_credentials`, can the access token represent end-user Alice?

**Answer:** Not by default. This grant relies on the **client/service's** permissions without Alice participating as resource owner in the request. If business logic requires acting for Alice, use a dedicated delegation mechanism supported and verified by AS/RS.

**Question 3.** Can `orders-api` forward an `aud=orders-api` token to `payments-api` because both trust the same issuer?

**Answer:** No. `payments-api` must verify its own audience. For API-to-API delegation, use token exchange/OBO or a properly designed service grant rather than forwarding wrong-resource tokens.

**Question 4.** Is an access token with `scope=payments.create` enough for a service to execute any payment?

**Answer:** No. The RS still verifies issuer, audience, token profile, principal/actor, tenant, object rules, and business conditions.

**Question 5.** A validly signed JWT has `aud=sales-dashboard`, meaning it may be an ID token issued to the client. Can the RS accept it as an access token?

**Answer:** No. The RS must verify the exact access token type and its own resource audience; never use OIDC ID tokens as API access credentials.

**Question 6.** If a service uses client credentials to call payments on Alice's behalf, what can go wrong?

**Answer:** The service could use its broader privileges to perform actions Alice is forbidden to perform (*confused deputy*). Enforce user/domain authorization at the appropriate boundary and/or use token exchange preserving subject/actor.

**Question 7.** Can a client widen scopes using a refresh token after the user leaves the app?

**Answer:** No. Refreshing must not expand permissions beyond the original grant; requesting new permissions requires a valid authorization/policy flow.

**Question 8.** Do mTLS- or DPoP-bound tokens still require audience validation?

**Answer:** Yes. Proof-of-possession does not prove the token was issued for the receiving API; audience and permission checks remain independent.

**Question 9.** Are `sub` and `client_id` always identical?

**Answer:** No. In user-delegated access, `sub` is typically the user and `client_id` is the application receiving the token. In app-only flows, token profiles may represent service principals differently; the AS contract defines exact semantics.

**Question 10.** Does revoking consent at the AS immediately block all issued JWT access tokens?

**Answer:** Not automatically. Locally verified JWTs can remain valid until `exp` unless the RS checks revocation state/denylists or live domain policies.

## 18. Standard references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): four OAuth roles, authorization grants, scopes, and token endpoint.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding authorization codes to client transactions.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): delivering access tokens to RS and `invalid_token`/`insufficient_scope` errors.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): indicating target resource/audience when requesting tokens.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens for downstream resources, subject tokens, and actor context.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token claims such as `iss`, `aud`, `client_id`, `scope`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims `sub`, `iss`, `aud`, `exp`, and `jti`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token validation and `active`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking access/refresh tokens per AS policy.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token replay, refresh rotation, OAuth defenses, and sender constraints.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): mitigating token type/algorithm/key confusion.
- [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and end-user authentication in OIDC.
- [Spring Security — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): protecting APIs with bearer access tokens.
- [Spring Security — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): client registration and managing authorized client tokens.

**Takeaway:** OAuth delegation is **not** "a client with a token can do everything". The **resource owner** is the authority source in appropriate delegation flows; the **client** requests access, the **authorization server** checks grant/consent/policy and issues tokens, and the **resource server** verifies tokens **intended for itself** before enforcing scopes and business permissions. Distinguish **user-delegated tokens**, **app-only service tokens**, and **subject/actor via token exchange**, and never use ID tokens or wrong-audience tokens to call APIs. Clear boundaries across client–AS–RS alongside TTL, revocation, TLS, least privilege, and object-level authorization prevent token confusion, privilege escalation, and confused deputy attacks.
