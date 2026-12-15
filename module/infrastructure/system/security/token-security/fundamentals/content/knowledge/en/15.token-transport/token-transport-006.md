# Header forwarding between gateway and service

In microservice architectures, clients rarely call individual APIs directly; instead, they go through an **API gateway** or reverse proxy. The gateway receives requests from the Internet, may authenticate access tokens, selects a route, and **forwards** the request along with certain HTTP headers to internal services. This reduces duplication at the edge, yet raises a critical security question: **how does the downstream service know that the headers it receives are genuinely attested by a trusted gateway rather than values forged by the client?**

Suppose the frontend sends:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
X-User-Id: admin
X-User-Roles: SUPER_ADMIN
```

`X-User-Id` and `X-User-Roles` **are not trustworthy merely because they appear in the request**. Any client can inject them. If the gateway forwards those raw headers down to `orders-service` and the backend relies on them for authorization, an attacker can attempt privilege escalation without ever forging a JWT signature.

In the **Token transport** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson examines the **client → gateway → service** trust boundary, how to safeguard forwarding of `Authorization` and identity/authorization headers, choosing between gateway validation and backend validation, JWT vs. opaque access tokens, token exchange, audience/scope, OAuth 2.0/OIDC, refresh tokens, mTLS/DPoP, handling spoofed headers, and preventing token theft or replay.

**Overarching principle:** an HTTP header is merely data in transit. **Identity and permissions** are trusted only when derived from verified proof and transmitted over a **protected channel with authenticated sender and intended recipient**.

## 1. What is header forwarding?

**Header forwarding** is when an intermediary receives an HTTP request and passes selected headers along to an upstream/backend. Some headers carry HTTP protocol semantics, some carry distributed tracing, and others carry credentials or authentication outcomes.

| Header Group | Examples | Purpose | Sensitivity |
| --- | --- | --- | --- |
| Credentials | `Authorization: Bearer ...`, `Cookie` | Proves session or access rights | **Very high**; leaked credentials can be reused |
| Custom identity context | `X-User-Id`, `X-User-Roles`, `X-Tenant-Id` | Passes user/tenant metadata | **Untrusted** if client-supplied; valid only when provenance is guaranteed |
| Internal identity assertion | `X-Internal-Auth` with signed assertion | Gateway attests verified context to backend | High; must verify issuer, audience, expiry, and channel |
| Proxy/network metadata | `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host` | Original client IP, scheme, and host across proxies | Can be spoofed unless a trusted proxy chain is enforced |
| Tracing | `traceparent`, `X-Request-Id` | Request correlation across services | Not authentication proof; enforce size/format bounds |
| HTTP protocol | `Host`, `Content-Length`, `Connection`, `Transfer-Encoding` | Controls routing and message framing | Requires compliant parsers/proxies; normalization bugs cause request smuggling |

Never adopt a blanket rule to "forward all headers." The gateway must define **which headers clients may send**, **which headers must be stripped**, **which headers only the gateway may mint**, and **which headers may reach only a specific backend**.

### 1.1. Two distinct states: "header present" vs. "identity verified"

Example:

```text
Client sends:       X-User-Id: alice
Gateway sees:       X-User-Id: alice
Service receives:   X-User-Id: alice
```

Nothing in that chain proves **Alice** is actually the caller. By contrast:

```text
Client sends access token
    |
    v
Gateway verifies signature/issuer/audience/type/expiry
    |
    v
Gateway derives sub=user-123 from verified claims
    |
    v
Gateway sends signed assertion targeting orders-service
    |
    v
Service verifies assertion and checks permission on Order 42
```

In the second model, `sub` has **verifiable provenance**, and the service knows the assertion was issued specifically for it. Only then does delegating external authentication to the gateway have a solid foundation.

## 2. Three models for forwarding tokens and identity context

No single model fits every system; clearly define how the gateway and backend divide responsibilities.

| Model | What does the gateway do? | What does the service do? | What must be protected? |
| --- | --- | --- | --- |
| **A. Token pass-through** | Routes, optionally pre-validates, forwards original access token | **Independently validates access token** and authorizes | Never forward tokens to wrong audience; secure bearer tokens on every hop |
| **B. Gateway validation + internal assertion** | Validates external token, issues short-lived assertion for backend | Verifies assertion, trusts gateway, checks business permissions | Block header spoofing, protect keys/channel, restrict audience/TTL |
| **C. Token exchange / delegation** | Exchanges external token for a target-service token via AS | Validates **new token** as a resource server | AS governs audience, scope, actor/delegation, and grant |

A system may use different models per route, yet **never mix them haphazardly**. For example, an endpoint accepting both raw `Authorization` and unverified `X-User-Roles` makes it unclear which source is authoritative.

### 2.1. Model A: forwarding the original access token

Flow:

```mermaid
sequenceDiagram
    actor U as User / Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant S as orders-service

    U->>G: GET /orders/42 + Bearer access token
    G->>G: Apply routing, header filtering, request limits
    Note over G: Optional pre-validation per policy
    G->>S: GET /orders/42 + Bearer access token (exact route)
    S->>AS: Introspection if token is opaque
    AS-->>S: Status and metadata per contract
    S->>S: Verify token, aud, scope, tenant, owner
    S-->>G: 200 or auth/authz error
    G-->>U: Response
```

For a **JWT access token**, `orders-service` typically verifies signature/issuer/audience and claims using trusted keys without per-request introspection. For an **opaque access token**, it queries the AS via introspection and verifies resource binding.

**Forward a token only if it matches the intended recipient per contract.** If a JWT has `aud=api-gateway` while the backend is `orders-service`, the backend must not accept it merely because it arrived via the gateway. Decide explicitly whether gateway and backend share **one logical resource** audience, or whether boundary crossing requires assertions or token exchange.

**Advantage:** services validate tokens independently without relying on gateway-emitted identity headers. **Trade-off:** the original bearer token travels deeper into the internal network, creating more hops to protect from logging, leakage, and replay.

### 2.2. Model B: gateway validates and sends an internal assertion

Flow:

```mermaid
sequenceDiagram
    actor C as Client
    participant G as Gateway
    participant S as orders-service

    C->>G: Authorization: Bearer <external-access-token>
    G->>G: Verify issuer, audience, type, expiry, policy
    G->>G: Drop caller-supplied identity headers
    G->>G: Mint signed assertion aud=orders-service, short TTL
    G->>S: X-Internal-Auth: <signed-assertion> over protected channel
    S->>S: Authenticate gateway; verify assertion sig/iss/aud/exp
    S->>S: Check scope/tenant/owner and Order state
    S-->>G: Response
    G-->>C: Response
```

An internal assertion may be a JWT signed by the gateway or a trusted internal issuer, **yet should not be conflated with a standard OAuth access token**. It is an internal credential with its own defined profile, audience, purpose, and trust keys.

Illustrative **unsigned payload** for an internal assertion:

```json
{
  "iss": "https://gateway.internal.example.test",
  "aud": "orders-service",
  "sub": "user-123",
  "client_id": "shop-web",
  "tenant_id": "tenant-a",
  "granted_scopes": ["orders:read"],
  "iat": 1893456000,
  "exp": 1893456030,
  "jti": "b51647e2-2c7e-45fb-b39e-5a1dbf5a342f"
}
```

Claims like `granted_scopes` and `tenant_id` here are **system-defined internal claims**. The service must know precisely which claims are trusted, their semantics, and how to validate them. `jti` can support tracing or replay prevention **only if backed by stateful tracking**; it does not make an assertion single-use on its own.

Minimum requirements:

- The gateway **never** copies headers like `X-User-Id` or `X-User-Roles` from external requests as trusted data.
- The gateway mints assertions strictly from **verified claims/tokens/sessions**, scoped to the **exact target service** audience, short lifetime, and minimal permissions.
- The service pins trusted **issuers/keys**, restricts assertion types, and checks `iss`, `aud`, `exp`/`nbf`, signature, and remaining constraints.
- The gateway → service connection is protected via TLS/mTLS or equivalent service-to-service authentication; **no direct path exists** for clients to impersonate the gateway.
- The backend still enforces **object-level authorization** rather than trusting a generic `is_admin=true` flag alone.

Using an unsigned header like `X-Authenticated-User: user-123` relies entirely on guaranteeing requests **can originate only from the authenticated gateway** and every intermediate proxy strips/regenerates headers cleanly. While viable in tightly controlled networks, it carries higher configuration risk; signed, audience-bound assertions narrow that exposure.

### 2.3. Model C: token exchange for the target service

In OAuth 2.0, **Token Exchange** (RFC 8693) allows a component to present an input token and request a **new token** scoped for the target resource server under AS policy.

```text
Client → gateway token:
    iss=https://auth.example.test
    aud=public-api
    scope=orders:read

Gateway exchanges token with AS under permitted grant/delegation.

Gateway → orders-service token:
    iss=https://auth.example.test
    aud=orders-service
    scope=orders:read
    actor/delegation: per profile and AS policy
```

**Never alter `aud` or `scope` by tampering with a JWT payload.** The AS decides whether the client/gateway may exchange tokens and which scopes/resources are granted. Output tokens must not escalate permissions beyond the grant/delegation. If the gateway acts solely under its own service authority, `client_credentials` may fit better than on-behalf-of; in that case, **the service principal does not automatically represent a user**.

## 3. Golden rule: strip first, then set internal identity headers

A classic vulnerability:

```text
Gateway receives from client:
  X-User-Id: attacker
  X-User-Roles: ADMIN

Gateway appends:
  X-User-Id: user-123
  X-User-Roles: USER

Service sees duplicate headers and parser picks the first value:
  X-User-Id: attacker
  X-User-Roles: ADMIN
```

Even when a gateway "overwrites" headers, HTTP libraries vary in how they handle **duplicate headers**, comma-joining, or first-vs-last selection. **Never let untrusted values coexist** alongside gateway-attested values.

### 3.1. Safe inbound request pipeline

1. **Reject ambiguous requests**: duplicate credential headers, invalid syntax, oversized headers, parser conflicts, or suspicious HTTP framing.
2. **Normalize header names per HTTP** (header names are case-insensitive), handle underscore/dash quirks across proxies/frameworks, and block aliases that could be interpreted equivalently.
3. **Strip all client-supplied internal identity/authorization headers**, including variants such as `X-Authenticated-User`, `X-Internal-Auth`, `X-User-Id`, `X-User-Roles`, and `X-Tenant-Id`.
4. **Authenticate the external request/token** according to route and chosen model.
5. **Create fresh** internal assertions or metadata solely from verified context; populate outbound requests strictly via an **allowlist**.
6. **Transmit over a protected gateway → service channel**, targeting only configured backends.
7. The backend **verifies the provenance** of the identity context (signed assertion or authenticated gateway identity) and enforces business authorization.

```mermaid
flowchart TD
    A["Client sends request to gateway"] --> B{"Duplicate/ambiguous/invalid headers?"}
    B -->|Yes| REJECT["Reject request"]
    B -->|No| C["Strip X-Internal-*, X-User-*, client-supplied identity headers"]
    C --> D{"External token/session valid?"}
    D -->|No| REJECT
    D -->|Yes| E{"Route and audience/resource allowed?"}
    E -->|No| REJECT
    E -->|Yes| F["Build outbound headers from verified context"]
    F --> G["Gateway authenticates to service via mTLS/mesh"]
    G --> H{"Backend verifies assertion/gateway identity?"}
    H -->|No| REJECT
    H -->|Yes| I["Backend checks action, scope, tenant, owner"]
    I --> J{"Policy satisfied?"}
    J -->|No| DENY["403/deny"]
    J -->|Yes| OK["Process request"]
```

**Configuration trap:** if the gateway strips `X-Internal-Auth` while the service trusts `X-Auth-User` or `X-Forwarded-User`, an attacker simply switches to the unstripped header name. Maintain a **single documented schema** for all internal metadata; avoid proliferating synonyms that are filtered inconsistently.

### 3.2. Never use `append` where `replace` is required

When emitting verified headers, the gateway must **set/replace** after stripping inbound values, never append:

```java
// Pseudocode: outbound request contains only allowlisted headers.
outboundHeaders.remove("X-Internal-Auth");
outboundHeaders.set("X-Internal-Auth", signedInternalAssertion);
```

Although HTTP header names are case-insensitive, never assume framework header maps won't store different-cased keys as separate entries; use standard header abstractions and test with `x-internal-auth`, `X-INTERNAL-AUTH`, multi-valued headers, commas, and proxy normalization variants.

## 4. Forwarding `Authorization`: keep or strip?

`Authorization` is a high-value credential. Neither "always forward" nor "always strip" fits every architecture. **Choose explicitly per route and trust model.**

| Route Purpose | Handling of External `Authorization` Header | What Does the Backend Rely On? |
| --- | --- | --- |
| **Token pass-through to intended RS** | Forward access token if RS is an allowed audience and no other routes leak it | Backend validates access token in full |
| **Gateway authentication, internal assertion** | **Do not forward original bearer token** unless explicitly justified and reviewed | Backend verifies internal assertion / trusted gateway channel |
| **Token exchange** | Replace with **new audience-scoped token**, never pass external token downstream | Backend validates AS-issued token targeting itself |
| **Public/anonymous endpoint** | Typically strip credential if unnecessary, avoiding pointless exposure | Backend enforces anonymous policy without trusting external headers |
| **OAuth token endpoint at AS** | Route strictly to the AS per contract; protect client authentication | AS authenticates client and checks grant; never leak credentials to other services |

Never forward user refresh tokens to business APIs. Refresh tokens go to the **AS/token endpoint**, never to resource servers for reading/writing data. Likewise, **OIDC ID tokens** are for the client/Relying Party; neither gateways nor backends should accept ID tokens as OAuth access tokens merely because signature and issuer are valid.

### 4.1. Audience and issuer cannot be skipped behind a gateway

If an external token contains:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "payments-api",
  "scope": "payments:read",
  "exp": 1893456900
}
```

a route to `orders-service` **must not accept this token** merely because `iss` is the same AS. The gateway needs matching route policies, and any self-validating RS must enforce **its own** audience. A gateway accepting a valid payment token **cannot silently turn it** into a token for managing orders.

Even if `scope` included `orders:read`, it cannot override `aud`. **Issuer** answers *who issued it*, **audience** answers *who it is intended for*, and **scope** answers *what operations are permitted*; the backend must still verify ownership and tenant.

### 4.2. Redirects, retries, and rerouting can leak bearer tokens

Gateways and proxies must avoid forwarding `Authorization` or `Cookie` to another host specified dynamically by a redirect or upstream. If a backend responds `302 Location: https://evil.example.net`, the gateway **must not follow the redirect and send credentials** outside trusted configuration.

With retries, tokens may be transmitted across multiple upstream attempts; ensure operation **idempotency**, bound retries, and protect credentials on each attempt. Retrying onto a fallback route or alternate service must never leak a bearer token intended for the original audience.

Never place raw access tokens in URLs, query strings, logs, error messages, trace/span attributes, or diagnostic dumps. For correlation, use request IDs and policy-compliant one-way fingerprints instead of logging tokens.

## 5. Proxy metadata: `Forwarded` and `X-Forwarded-*` are not identity proof

Ingresses commonly receive:

```http
Forwarded: for=203.0.113.10;proto=https;host=api.example.test
X-Forwarded-For: 203.0.113.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
```

These fields help determine the **client IP and original scheme/host** across proxies, yet internet clients can **send the exact same headers**. They **do not prove** the request came from a trusted IP, arrived over external HTTPS, or represents an authenticated user.

### 5.1. Establishing a proxy trust chain

Recommended steps:

1. Identify which ingresses/reverse proxies are permitted to receive external internet traffic.
2. At the outermost trust boundary, **strip or normalize client-supplied forwarding headers** per policy.
3. Trusted proxies append/set metadata based on the **actual observed network connection**, never client claims.
4. Backends read `Forwarded`/`X-Forwarded-*` only when traffic arrives from an **identified, permitted proxy chain**.
5. Bound hop counts and use strict IP-list parsing rules; never naively trust the first IP in a client-supplied `X-Forwarded-For` header.

If an app uses `X-Forwarded-Proto` to set `Secure` cookies or build OAuth redirect URIs, misconfiguration causes insecure cookies, wrong redirects, or callback failures. **`X-Forwarded-Host`/`Proto` are never trusted sources for issuer/audience config**: expected issuer and audience must come from backend/AS–RS configuration.

### 5.2. Client IP headers are not authorization

Even a reliably determined client IP does not prove a user may read an invoice. NAT, VPNs, proxies, and corporate networks shift IP meanings over time. IP can serve as a **risk signal** in policy, never a substitute for token validation, scope, and resource permissions.

## 6. TLS termination, mTLS, and what "trusting the gateway" means

**TLS termination** typically happens at the gateway: clients connect via HTTPS to the gateway, which decrypts traffic and opens a new connection to the backend. This creates **two trust boundaries**:

```text
Client --HTTPS--> Gateway --TLS/mTLS/mesh--> Service
                   ^                          ^
                   |                          |
         verifies external token    verifies gateway/service
```

HTTPS on the first leg **does not secure** the gateway → service leg, nor does it block another internal workload from calling the service directly if firewalls/mesh allow it.

### 6.1. Is "internal network" alone enough?

**Not as a general assumption.** Private networks can harbor compromised workloads, unmanaged services, or accidentally exposed backend ports. If a backend trusts `X-User-Roles: ADMIN` assuming "internal requests must come from the gateway," any compromised internal service can forge admin headers.

Enforce caller authentication such as **mTLS service identity**, service mesh authentication/authorization, network policies, and firewalls restricting which services may call which routes. An mTLS channel only proves peer identity per configured PKI; the backend must still verify **which peers are authorized to issue identity assertions**.

### 6.2. Can certificate headers be trusted?

When external client mTLS terminates at the gateway, the backend **does not directly see** the original certificate. Headers like `X-Client-Cert` or `X-Forwarded-Client-Cert` carry metadata, yet **are not TLS proof on their own**. If clients or other workloads can inject those headers, backends can be impersonated.

If mTLS client identity must be passed downstream, the gateway must:

- Verify the certificate on the external connection.
- Strip client-supplied certificate headers and regenerate metadata solely from trusted TLS state.
- Transmit over an authenticated gateway → service channel, or wrap the result in a **signed assertion** with explicit audience and short lifetime.
- Require the service to authenticate the gateway/assertion source and accept only the agreed format.

**Copying a raw PEM certificate** into a header does not prove at the backend hop that the sender **possesses the matching private key**.

## 7. Can DPoP and sender-constrained tokens be forwarded?

OAuth 2.0 **DPoP** (RFC 9449) and **mTLS-bound access tokens** (RFC 8705) mitigate bearer token theft by binding token usage to a sender's key or certificate.

### 7.1. DPoP proofs bind to a specific HTTP request

A DPoP proof JWT includes claims such as:

| Claim | Role |
| --- | --- |
| `htm` | HTTP method for which the proof was generated |
| `htu` | Target HTTP URI per profile rules |
| `iat` | Timestamp when the proof was issued |
| `jti` | Proof identifier for replay prevention |
| `ath` | Hash of the access token when presenting an access token |

If the client signs a proof for:

```text
POST https://api.example.test/orders
```

while the gateway forwards the request to:

```text
POST https://orders-service.internal/orders
```

the backend **cannot simply validate the raw DPoP proof** against its internal URL. Method/URI context, sender keys, token audience, and proof-validation location must align with the trust boundary.

One option is for the **gateway to verify the DPoP proof at ingress** against the external URL, then issue a fresh internal assertion/token to the backend carrying attested assurance per contract. The backend validates the assertion **meant for it**. If the backend verifies DPoP itself, it must receive the exact external URL context **from a trusted proxy** and ensure the profile supports that architecture.

**Never cache "valid DPoP" per access token and skip proof checks on subsequent requests.** Verify `htm`/`htu`, signature, key binding, timestamps, and `jti` anti-replay per policy wherever proofs are validated.

### 7.2. mTLS-bound tokens after TLS termination

An access token may bind to a client certificate via `cnf`/thumbprint. If mTLS terminates at the gateway, downstream services **do not share the client–gateway TLS session**. Downstream services must rely on trusted sender-validation results attested by the gateway with strict binding, or use newly issued internal tokens per architecture.

Simply forwarding `Authorization` and `X-Client-Cert` does not establish that sender constraints were satisfied. The gateway must genuinely **verify key possession on the external connection**, and the backend must know **who owns that verification step**.

### 7.3. Sender constraints do not replace audience

A valid DPoP proof or mTLS check never turns an `aud=orders-api` token into a valid token for `payments-api`. Before granting access, the backend or gateway/AS (per chosen model) must still verify **issuer, audience, type, scope, and lifetime**.

## 8. Example route policy config: which headers pass through?

The pseudo-YAML below illustrates declarative policy, **not the literal syntax of any specific gateway**:

```yaml
# Pseudoconfiguration for architectural discussion
routes:
  - path: /api/orders/**
    backend: orders-service
    external:
      trusted_issuers: [https://auth.example.test]
      expected_resource: public-api
      required_scopes: [orders:read]
      accepted_token_type: oauth_access_token
    transport:
      mode: signed_internal_assertion
      strip_incoming_identity_headers: true
      drop_external_authorization_header: true
      allow_forward_headers:
        - Content-Type
        - Accept
        - traceparent
        - X-Request-Id
      generate_header: X-Internal-Auth
      assertion:
        issuer: https://gateway.internal.example.test
        audience: orders-service
        max_lifetime_seconds: 30
      backend_identity:
        require_mtls: true
        allowed_service_identity: spiffe://example.test/ns/orders/sa/orders-service
```

**Explanation:** The gateway issues an assertion only after validating the external token per policy. `expected_resource: public-api` illustrates the **resource the gateway is authorized to represent**, which does not satisfy downstream service audiences by itself; the downstream service receives a **new assertion** with `aud=orders-service`.

Do not treat `X-Request-Id`, `traceparent`, or `Accept` as identity. Client-supplied tracing headers may pass after size/syntax validation, or the gateway may mint a fresh correlation ID. Never let a client-supplied request ID influence permissions, tenant, or access keys.

In production, verify **routing**, outbound allowlists, multi-valued header handling, TLS/mTLS, and mesh/framework alignment; pseudo-config alone provides no security.

## 9. Java pseudocode: building safe outbound headers at a gateway

The Java below uses conceptual interfaces, **not standard Spring Cloud Gateway APIs**. It illustrates the proper order of responsibilities: reject untrusted/ambiguous input, verify credentials, mint assertions **from verified context**, and construct minimal outbound headers.

```java
HttpRequest forwardToOrders(HttpRequest inbound) {
    RoutePolicy route = routeRegistry.requireKnownRoute(inbound.path());

    // Reject ambiguous Authorization or identity headers.
    headerPolicy.rejectDuplicateCredentialsAndAmbiguousNames(
        inbound.headers()
    );
    headerPolicy.rejectInvalidFramingAndOversizedHeaders(
        inbound.headers()
    );

    // Verify access token against issuer, expected resource, type,
    // expiry, sender proof, and applicable profile checks.
    VerifiedExternalIdentity identity = externalVerifier.verify(
        inbound,
        route.expectedIssuer(),
        route.expectedResource()
    );

    // Never reuse any X-User-Id/X-Roles/X-Internal-* from client.
    // Build fresh headers from an allowlist rather than copying and patching.
    HttpHeaders outbound = new HttpHeaders();
    outbound.set("Accept", safeHeader(inbound, "Accept"));
    outbound.set("Content-Type", safeHeader(inbound, "Content-Type"));
    outbound.set("X-Request-Id", requestIds.generateOrValidate(
        inbound.headers().getFirst("X-Request-Id")
    ));

    InternalAssertion assertion = internalAssertionIssuer.sign(
        identity.subject(),
        identity.clientId(),
        identity.grantedScopesFor(route),
        identity.tenantClaimsAllowedFor(route),
        "orders-service",    // Fixed audience per route
        Duration.ofSeconds(30)
    );

    outbound.set("X-Internal-Auth", assertion.serialized());
    // Do not copy external Authorization header in this mode.

    return backendTransport.send(
        route.backend(),
        inbound.method(),
        route.mapTrustedPath(inbound.path()),
        outbound,
        inbound.body(),
        backendTransport.requireMutualTlsIdentity(route.backend())
    );
}
```

**Mandatory notes:**

1. `externalVerifier.verify` must be a **full token validator**, not just a JWT decoder; it must enforce signature/introspection, issuer, audience/resource, token type, expiry, sender proofs where applicable, and policy checks.
2. `safeHeader` must handle absent headers safely; pseudocode omits library details. **Never emit `Content-Type: null` or malformed values** upstream.
3. `InternalAssertionIssuer.sign` uses separately managed keys and an explicit profile; never embed raw external tokens inside assertions or logs.
4. `route.backend()` comes from a **trusted route registry**, never from a client-supplied URL, preventing SSRF and unintended token forwarding.
5. `requireMutualTlsIdentity` enforces **trusted mTLS target identity**; the gateway client must also be authenticated by the receiving service.
6. The snippet omits streaming bodies, timeouts, retries, error mapping, cancellation, and HTTP/2→HTTP/1 framing controls; rely on trusted frameworks/proxies for these.

### 9.1. What must the receiving service do?

The service **must not** write:

```java
// WRONG: any internal caller can forge these headers if the route is exposed.
String userId = request.header("X-User-Id");
String role = request.header("X-User-Roles");
if ("ADMIN".equals(role)) {
    deleteOrder(userId, orderId);
}
```

Instead:

```java
Response readOrder(InternalRequest request, String orderId) {
    // Peer must be an authorized gateway/service over mTLS/mesh.
    serviceAuth.requireAllowedCaller(
        request.peerIdentity(), "gateway-service"
    );

    // Assertion has valid signature from trusted internal issuer,
    // matching audience=orders-service, profile, exp, and nbf if present.
    VerifiedInternalIdentity identity = assertionVerifier.verify(
        request.singleHeader("X-Internal-Auth"),
        "https://gateway.internal.example.test",
        "orders-service"
    );

    if (!identity.scopes().contains("orders:read")) {
        return forbidden("insufficient_scope");
    }
    Order order = orderStore.findById(orderId);
    if (order == null) {
        return notFound();
    }
    if (!identity.tenantId().equals(order.tenantId())
            || !authorization.canRead(
                identity.subject(), identity.clientId(), order)) {
        return forbidden("not_authorized_for_object");
    }
    return ok(order);
}
```

**Key takeaway:** even with a valid assertion, `orders-service` still verifies **scope and object permissions**. If the order belongs to another tenant or access was revoked, a trusted `"user-123"` header **is not enough** to read that resource.

## 10. Header spoofing, duplicate headers, and HTTP request smuggling

The transport layer introduces hazards beyond JWTs:

### 10.1. Case-insensitive headers and duplicate values

HTTP field names are **case-insensitive**. A request may contain:

```http
X-Internal-Auth: fake
x-internal-auth: another-fake
X-User-Id: attacker
X-USER-ID: admin
```

Different proxies and frameworks may join values, keep lists, take the first value, or take the last value. Therefore:

- Reject duplicate **credential** or identity headers whenever the contract allows only a single occurrence.
- Strip all case-insensitive variants before setting internal headers.
- Never parse `Authorization` or `X-Internal-Auth` with `String.contains()`.
- Never accept differing header names collapsed by proxy normalization (such as underscores/dashes in certain stacks) without explicit rules.
- Constructing outbound requests from an **allowlist** is safer than copying everything and trying to patch a few fields.

### 10.2. HTTP framing and request smuggling

Discrepancies between proxies and backends in handling `Content-Length`, `Transfer-Encoding`, `Connection`, or HTTP/2 ↔ HTTP/1 translation can cause two components to **disagree on request boundaries**. A malicious request can smuggle trailing bytes into the next request, bypassing authentication and routing.

This requires **HTTP parsing and proxy hardening**:

- Use up-to-date gateways, reverse proxies, and HTTP libraries compliant with current RFCs.
- Reject ambiguous framing, invalid headers, and oversized payloads.
- Never arbitrarily forward **hop-by-hop fields**, including field names listed in `Connection`.
- Test HTTP/1.1, HTTP/2, and intermediate proxy paths across your actual architecture.
- Never write custom header parsers as a "security control" when trusted proxies/libraries exist.

**`Authorization` is not a hop-by-hop field by default**, so keeping or stripping it must be driven by **route policy**, not by blindly copying hop-by-hop lists without understanding their purpose.

### 10.3. Header injection/CRLF and resource limits

Enforce header length and header count limits to prevent **DoS**. Never interpolate unvalidated header values directly into logs, audits, redirects, or response headers. Middleware and proxies must reject control characters and malformed syntax per the supported HTTP stack.

When an identity header traverses CDN → ingress → gateway → mesh → service, document **which component adds, strips, or modifies it** and where trust boundaries lie. A single unhardened proxy layer can invalidate every assumption made by downstream services.

## 11. OAuth 2.0/OIDC and token boundaries when forwarding

### 11.1. JWT or opaque access tokens

For a **JWT access token**, the validating component must check signature, algorithm/key allowlist, `iss`, `aud`, `exp`/`nbf`, token type/profile, and mandatory claims. Never simply Base64URL-decode and forward `sub` or `roles`.

For an **opaque access token**, the gateway or RS uses AS introspection per RFC 7662 over an authenticated channel. An `active=true` response **does not prove the token is valid for every service**; enforce `aud`/resource binding or strong RS-scoped introspection contracts.

If the gateway caches introspection results, a **stale window** opens after AS revocation. An internal assertion minted from stale cache entries can preserve revoked privileges; align TTLs, invalidation, and dynamic permission checks with risk.

### 11.2. ID tokens differ from access tokens

An **OIDC ID token** typically has `aud=client_id` and targets the client/Relying Party. It may carry `auth_time`, `acr`, and `amr` describing the authentication event, yet **it is not a bearer access token for calling APIs**.

Never let a gateway accept an ID token and emit `X-User-Id` to services solely because the signature and issuer are valid. To use identity evidence from OIDC, the gateway/BFF needs a **verified login/session flow** and an explicit API authorization model. An ID token does not grant `orders:read` or access to Order 42.

### 11.3. Refresh tokens must never traverse resource routes

Refresh tokens are used at the **AS token endpoint** to obtain new access tokens. They can be rotated, revoked, or expire under absolute/idle limits. Forwarding refresh tokens from a gateway to `orders-service`, `payments-service`, or any business API **unnecessarily widens the exposure of long-lived credentials**.

If a gateway/BFF holds refresh tokens server-side, it sends them solely to the AS per permitted flows and client bindings. When browsers use session/refresh cookies with a BFF, **CSRF protection** is also required at the browser → BFF boundary; `HttpOnly` and `SameSite` do not replace Origin/CSRF token checks on state-changing endpoints.

### 11.4. Claims do not replace resource authorization

Suppose an assertion carries:

```json
{
  "sub": "user-123",
  "tenant_id": "tenant-a",
  "granted_scopes": ["orders:read"],
  "aud": "orders-service"
}
```

This is an illustrative payload. If `Order 42` belongs to `tenant-b`, the service must **deny access**, even though the gateway verified identity and the assertion includes the right scope. Forwarding claims never makes checking **owner, tenant, resource state, quotas, and current roles** optional.

## 12. Where is gateway-supplied data used?

A clean division of responsibilities:

| Data | Authoritative Source | Final Enforcer | Notes |
| --- | --- | --- | --- |
| `sub` / user identity | AS or verified OIDC session; re-attested by gateway if applicable | Gateway + service per trust model | Never trust client-sent `X-User-Id` |
| `client_id` | AS / verified token / grant | Gateway and service when client policy applies | Public client ID does not prove secret possession |
| `scope` | AS in access token / introspection | Service enforcing endpoint/action | Never take from client-supplied `X-Scope` |
| `aud` | AS for access token; gateway/AS for new assertion | Corresponding recipient | Each hop enforces its own audience |
| `tenant_id` | Trusted identity/authorization source | Service checking resource's tenant | Never assume user can access all objects in tenant |
| Client IP | Identified proxy chain, actual connection | Gateway / risk policy | Auxiliary signal, not authorization |
| Request ID / tracing | Gateway or caller per policy | Observability pipeline | Never use as authentication evidence |
| Device / certificate binding | Verified TLS session or DPoP proof | Component owning proof validation | A header containing a cert is not proof |

When services require dynamic authorization, the gateway must not freeze roles inside long-lived assertions and treat them as fresher than source-of-truth state. Short-lived assertions carry **identity context**, yet permissions on an invoice, order, or transaction can change between assertion issuance and service execution.

## 13. Common anti-patterns

| Anti-pattern | Risk | Remediation |
| --- | --- | --- |
| Gateway forwards all headers from the Internet | Attackers spoof user/role/tenant | Strip identity headers; build outbound allowlist |
| Gateway uses `add` instead of `set` | Duplicate headers misinterpreted by backend | Remove inbound and set single value; reject ambiguity |
| Service trusts `X-User-Id` from any internal connection | Compromised workload impersonates users | Authenticated gateway/service identity and verified assertions |
| Service exposed publicly bypassing gateway | Bypasses all perimeter checks | Network policies, private listeners, service auth, zero-trust policy |
| Using `X-Forwarded-For` as proof of admin access | Spoofed IPs or NAT/proxy ambiguity | Tokens + authorization; IP is only a risk signal |
| Treating client-supplied `X-Forwarded-Proto` as TLS truth | Cookies, redirects, and security logic manipulated | Trust proxy headers only from configured proxies |
| Decoding JWT without verification and forwarding `sub` | Claims can be forged | Verify signature, issuer, audience, type, lifetime |
| Gateway verifies access token and Service B accepts it despite `aud=A` | Token substitution / cross-resource confusion | Token exchange or audience-scoped assertions |
| Forwarding raw external bearer tokens to every microservice | Credential exposed across hops, replay risk | Least exposure, target-scoped tokens, BFF/assertions per architecture |
| Forwarding OIDC ID tokens as OAuth access tokens | Wrong purpose and audience | Distinct validators and token types |
| Forwarding refresh tokens to resource servers | Long-lived credential leakage | Send refresh tokens only to the AS token endpoint |
| TLS only on client→gateway, untrusted internal HTTP | Exposes tokens/headers, spoofing or MITM | TLS/mTLS or service mesh identity + network policy |
| Trusting `X-Client-Cert` without verification | Clients spoof certificate metadata | Gateway verifies TLS, attests result; backend verifies source |
| Reusing DPoP proofs across different internal URLs | Mismatched `htm`/`htu` or skipped anti-replay | Verify at proper boundary; mint new token/assertion if needed |
| Valid role header without tenant/object checks | BOLA/IDOR | Object-level authorization inside service |
| Retries/redirects forwarding Authorization to external hosts | Bearer token leakage | Route pinning; block cross-host credential forwarding |
| Shared JWKS/introspection cache missing issuer/audience keys | Cache poisoning or cross-resource token acceptance | Namespace cache keys by issuer/audience/profile; enforce TTL/invalidation |
| Gateway outage triggers direct public backend access | Complete control bypass | Fail closed; backend always requires authenticated principal |
| Treating `traceparent`/request ID as identity | Attackers control correlation headers | Observability only; sanitize or regenerate |

## 14. Case study: marketplace with gateway, orders, and payments

Architecture:

```text
Client (web/mobile)
       |
       | Bearer access token
       v
  API Gateway
    |         |
    v         v
orders-svc   payments-svc
```

Initially, the gateway forwards the raw request containing:

```http
Authorization: Bearer <access-token-for-orders>
X-User-Id: user-123
X-User-Roles: ADMIN
X-Tenant-Id: tenant-a
```

`orders-svc` reads `X-User-Id` and `X-Tenant-Id` to allow reading orders without validating them. An attacker changes `X-Tenant-Id` to `tenant-b`, risking cross-tenant data access. Even though the gateway verified the bearer token, **failing to strip identity headers** tricked the backend about authorization context.

After remediation:

1. Gateway rejects ambiguous credential headers and strips all client-supplied `X-User-*`/`X-Tenant-*`/`X-Internal-*`.
2. Gateway validates the external token: valid issuer, `aud` matching allowed resource, lifetime, type, scope, and sender proof if applicable.
3. Gateway mints a signed `X-Internal-Auth` for `orders-svc` with `aud=orders-service` and a very short TTL; raw external tokens are not forwarded in this mode.
4. `orders-svc` authenticates the gateway via service identity and validates the signed assertion, issuer, and audience.
5. `orders-svc` enforces `orders:read`, actual tenant of Order 42, owner, state, and policy.
6. When the client calls `payments-svc`, the gateway applies a **separate route policy** and mints a dedicated target assertion/token; orders assertions are never reused.

**Desired security outcome:** attackers cannot escalate privileges by injecting identity headers, cannot reuse tokens across wrong service audiences, and cannot read objects solely on a broad scope.

## 15. Header forwarding test matrix

| Test Case | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| Valid request | Bearer token with valid audience, scope; no spoofed headers | Gateway and service validate successfully; object check runs |
| Client spoofs `X-User-Id` | User ID header differs from token `sub` | Header stripped; service trusts verified context only |
| Client spoofs `X-User-Roles: ADMIN` | Regular user token | No privilege escalation |
| Client spoofs `X-Internal-Auth` | Caller-supplied assertion | Gateway drops; raw value not forwarded |
| Duplicate headers differing in case | `X-Internal-Auth` and `x-internal-auth` | Reject ambiguity or strip before minting |
| Duplicate Authorization | Two different bearer headers | Reject / never arbitrarily pick first or last |
| Multi-value comma-separated header | `X-User-Id: alice,bob` | Not parsed as valid identity when schema expects single value |
| Underscore/dash normalization | `X_User_Id` and `X-User-Id` | No bypass through proxy normalization |
| Oversized header / control chars | Payload exceeds limit or contains invalid CRLF | Rejected prior to forwarding |
| Spoofed `X-Forwarded-For` | Client sends admin IP | Not used as admin proof; proxy enforces trust chain |
| Spoofed `X-Forwarded-Proto` | Client claims https on non-HTTPS request | Only configured ingress/proxy trusted |
| Direct service access | Bypass gateway with forged headers | Service rejects due to invalid peer/credential |
| Internal workload spoofs gateway | Peer identity lacks assertion issuance authority | Service rejects |
| Assertion bad signature | Tampered role payload | Service rejects |
| Assertion wrong `aud` | Assertion for `payments-service` sent to orders | Service rejects |
| Expired assertion | `now >= exp` | Service rejects |
| Untrusted assertion issuer | `iss=attacker-service` | Service rejects |
| External token wrong audience | Payments access token sent to orders route | Gateway/RS rejects; never rewritten via header |
| OIDC ID token sent to API | Token has `aud=client_id` | Not accepted as access token |
| Refresh token sent to API route | Refresh credential presented as bearer | Rejected; not forwarded to RS |
| Token exchange requesting broader scope | Scope/resource outside grant | AS refuses out-of-policy escalation |
| Out-of-policy multi-audience token | `aud` lists unpermitted services | Service rejects per policy |
| Opaque token introspection inactive | `active=false` | Gateway/RS rejects |
| Opaque introspection active, wrong resource | Valid issuer, wrong audience | Rejected |
| DPoP external URL forwarded to wrong target | `htu` mismatches validation point | Not blindly treated as valid at backend |
| Reused DPoP `jti` | Previously used proof sent again | Blocked per profile replay protection |
| Spoofed mTLS client cert in header | No TLS proof, yet `X-Client-Cert` present | Self-asserted certificate claim rejected |
| Lost gateway→backend mTLS | Unauthenticated connection/peer | Fail closed |
| Gateway retries to alternate backend | Fallback route has different audience | Never leak wrong-audience bearer/assertion |
| Backend redirects to unknown host | `Location` outside allowlist | Never forward credentials to that host |
| Valid token, missing scope | Lacks `orders:read` | `403`/`insufficient_scope` per policy |
| Valid token and scope, wrong tenant | Order belongs to another tenant | Denied by object authorization |
| Role policy revoked | Stale cached identity/authorization | Reflects revocation per freshness policy |
| Gateway unavailable | Service exposed directly | Never fail open |
| CORS/CSRF with cookie session | Browser auto-sends session cookie via gateway | Enforce CSRF/Origin per cookie-auth architecture |

For integration testing, send requests through the **real proxy chain**, including HTTP/2 → HTTP/1.1 translation if used, and through the service mesh where applicable. Unit tests covering only a header mapper do not prove ingress configuration blocks all bypass paths.

## 16. Production deployment checklist

1. **Choose an explicit model:** is each route token pass-through, internal assertion, or token exchange? Who validates tokens at each hop?
2. **Validate tokens per role:** do JWT/opaque access tokens match issuer, audience, type, expiry, and scope? Are ID/refresh tokens rejected at RSs?
3. **Header allowlist:** does the gateway strip all client-supplied identity/authorization context and **re-mint** from verified principals? Are duplicates, casing, and aliases handled?
4. **Per-route `Authorization`:** is it forwarded only where permitted without leaking via redirects, retries, fallbacks, or logs? Is the original bearer dropped when using assertions/token exchange?
5. **Gateway identity:** does the service authenticate peers via mTLS/mesh or equivalent protection? Is direct access bypassing the gateway blocked?
6. **Internal assertions:** are they signed, from a trusted issuer, scoped to the service's audience, short-lived, schema-enforced, and replay-protected when required?
7. **Proxy metadata:** are `Forwarded`/`X-Forwarded-*` sanitized by trusted ingresses, do backends trust only allowed proxy chains, and are IPs excluded from authorization?
8. **TLS termination:** when using mTLS-bound tokens or client certs, does the right boundary validate and attest proof instead of trusting certificate headers?
9. **DPoP:** are proofs validated against external method/URI, token binding, and `jti`/nonce, and handled cleanly across hops?
10. **HTTP parsing:** do components reject duplicate credentials, ambiguous framing, oversized/invalid headers, and handle hop-by-hop fields properly?
11. **Dynamic authorization:** do services still check tenant, owner, current role/resource state, and scope at execution time rather than treating forwarded claims as absolute authority?
12. **Caching and revocation:** do JWKS/introspection/assertion caches enforce bounded TTLs and invalidation rather than honoring stale permissions beyond risk tolerance?
13. **Tracing and logging:** are request IDs generated/validated, and are raw tokens, cookies, signed assertions, and client secrets excluded from access logs and traces?
14. **Fail closed:** do gateway, mesh, or AS outages avoid skipping service identity checks or opening direct access?
15. **End-to-end testing:** do negative tests cover spoofing, duplicates/casing, direct-to-service access, wrong audiences, ID token confusion, DPoP/mTLS, retries/redirects, and cross-tenant attempts?

## Summary

**Header forwarding between gateway and service is part of the trust boundary, not merely copying HTTP fields.** If a backend trusts `X-User-Id`, `X-User-Roles`, or `X-Tenant-Id` that a client can inject, the system is vulnerable to **header spoofing and privilege escalation**, even when external JWTs carry valid signatures. The gateway must **strip untrusted identity headers**, validate external tokens by issuer/audience/type/expiry/scope, and propagate context through a clearly defined model: **pass-through for independent RS validation**, **signed internal assertions**, or **token exchange** targeting the specific service.

On every hop, secure the channel and authenticate peers, separate client IP/proxy metadata from identity, control duplicate headers and HTTP parsing, avoid forwarding raw tokens or refresh tokens to wrong targets, and never reuse DPoP/mTLS proofs outside their verified context. Ultimately, **the receiving service remains responsible for resource-specific authorization**. A trusted gateway transports verified evidence, yet never turns every request crossing it into an authorized one.

**References:** RFC 9110 (HTTP Semantics and header fields); RFC 9112 (HTTP/1.1 message framing); RFC 7239 (Forwarded HTTP Extension); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 6749 (OAuth 2.0 Authorization Framework); RFC 7519 (JSON Web Token); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7662 (Token Introspection); RFC 8693 (OAuth 2.0 Token Exchange); RFC 8705 (OAuth mTLS); RFC 9449 (DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice); OpenID Connect Core 1.0.
