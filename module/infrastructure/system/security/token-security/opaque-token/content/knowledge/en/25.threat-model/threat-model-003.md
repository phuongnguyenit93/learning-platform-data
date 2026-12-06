# Token Theft

**Token theft** is a situation where an unauthorized party obtains an OAuth 2.0 token or the ability to use a token from a client, transit path, storage system, log, proxy, or runtime environment. With a **bearer access token**, holding the valid credential string itself can be enough for an attacker to present it to a **Resource Server (RS)** and perform requests within the scope granted to the token. With a **refresh token**, the risk can last longer: an attacker can try asking the **Authorization Server (AS)** to issue new access tokens if the refresh credential and its binding conditions are compromised.

**Opaque access tokens** avoid exposing claims directly inside the token string and can be invalidated by the AS via the token store. However, **opaque does not mean immune to theft or replay**. Anyone who copies a bearer opaque token can try using that exact string just like a bearer JWT. The AS/RS must combine **TLS, secret storage hygiene, bounded scope and audience, token expiration, RFC 7662 token introspection, RFC 7009 revocation, bounded caching, and sender-constrained tokens** when needed.

This lesson belongs to the **Threat model** chapter, specifically covering **Token theft**, in the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module: understanding opaque access token mechanisms in OAuth 2.0, comparing them with JWTs, and how a Resource Server verifies them via introspection; thereby designing scope, audience, expiration, revocation, caching, and fail-safe resilience. The lesson presents the adversary and asset model, token exposure paths, exploitation preconditions, consequences, prevention, detection, incident response, and end-to-end testing. This is a **defensive** document; token values in examples are placeholders only, not real credentials.

## 1. Which Assets Must Be Protected?

Before listing theft techniques, classify credentials and the permissions they represent. An OAuth system may have multiple secret strings coexisting, yet **not with the same role**.

| Asset | Where It Commonly Appears | What Can an Attacker Gain? | Core Controls |
|---|---|---|---|
| **Opaque access token (AT)** | Client token manager, `Authorization` request header, AS token store | Call APIs as the presenter if AT is bearer, still active, and matches permissions | Prevent exposure, appropriate TTL, narrow scope/audience, introspection, and revocation |
| **Refresh token (RT)** | Client/BFF secure storage, token endpoint request | Obtain new ATs while RT/client/grant remain valid; can prolong access | RT rotation/reuse detection or sender constraint, lifecycle limits, and family revocation |
| **Client secret/private key** | Confidential client, KMS/secret manager, CI | Authenticate to AS, potentially request new tokens per client grant/permissions | Least privilege, secret protection, rotate/disable upon compromise |
| **DPoP private key** | Client keystore | Generate proofs for DPoP-bound tokens if holding the related AT | Prevent arbitrary key export, restrict signing capability, revoke on compromise |
| **mTLS private key/certificate** | PKI, workload keystore | Prove TLS/sender identity for bound tokens | Key protection, certificate verification, and rotation |
| **Authorization code/PKCE verifier** | Short-lived authorization flow | Can affect exchanging the code for tokens if other conditions are compromised | PKCE S256, exact redirect URI, one-time code, state protection |
| **Session cookie** | Browser/BFF | Hijack app session or call BFF, without necessarily obtaining OAuth AT | `HttpOnly`, `Secure`, `SameSite`, CSRF/XSS controls, session rotation |
| **Token metadata and audits** | AS token store, introspection, logs | Expose subject/client/scope/audience; if containing raw tokens, enables replay | Do not store raw bearer arbitrarily, access control, encryption, and redaction |

**Do not equate AT, RT, ID tokens, and session cookies.** An ID token is for OpenID Connect authentication context and **should not be accepted by a Resource Server in place of an OAuth access token**. An RT is used at the token endpoint, not in `Authorization: Bearer` to call APIs.

### 1.1. Token Permissions Are the First Boundary of Impact

Someone stealing an AT with `aud=orders-api`, `scope=orders:read` can only use it within what APIs accept for that token. If APIs enforce audience, scope, and tenant/object authorization properly, the token does not automatically permit calling `payments-api` or writing orders.

Conversely, if an RS checks only `active:true` and skips audience/scope/object-level policies, the same leaked token can cause far greater harm. **Blast radius depends not only on the token value; it depends on granted permissions and how every RS enforces them.**

## 2. Adversaries and Their Capabilities

A threat model must state **where the attacker already has access**, rather than assuming by default that “the attacker controls the entire network”.

| Adversary / Context | Capability | Must Not Automatically Assume |
|---|---|---|
| Unauthorized log reader | Reads mis-shared logs/traces, finds verbatim logged credentials | That they also hold client secrets or private keys |
| JavaScript runner via XSS | Reads accessible web data and sends requests within the compromised origin | Reading `HttpOnly` cookies or non-exportable hardware keys |
| Malicious browser extension | Can access data per extension permissions and browser surface | Every extension having identical access |
| Malware on client machine | Can read memory/files or abuse key APIs depending on OS privileges | That TLS protects tokens from the compromised client environment itself |
| Insider or leaked CI access | Reads configs, secrets, job outputs, artifacts within current privileges | That they automatically hold AS administrator rights |
| Proxy/telemetry controller | Sees headers/bodies after TLS termination if configured to allow | That they had to break TLS to get already-decrypted proxy data |
| Network interceptor without TLS termination/keys | Sees network metadata, tries interfering with connections | Reading properly verified HTTPS payloads |
| Compromised downstream integrator | Can capture tokens forwarded mistakenly by upstream, or use internal credentials | That the token matches the audience of all other APIs |
| Unauthenticated requester | Tries token values/endpoints or generates load | Ability to guess opaque tokens properly generated via CSPRNG with sufficient entropy |

### 2.1. Distinguishing Three Compromise Levels

1. **Obtained only the token string:** dangerous for Bearer, yet may be insufficient for sender-constrained tokens.
2. **Obtained token and corresponding private key/certificate:** can bypass most sender-constraint defenses; requires revocation/rotation.
3. **Directly controls client runtime or account/grant:** can use the legitimate client to request/call new tokens; **replacing a single AT** may not resolve the incident.

Incident response must follow **actual evidence levels**; do not revoke an entire tenant upon a single `401` error, nor revoke only one AT if a confidential client secret was made public.

## 3. Trust Boundaries and Opaque Token Paths

```mermaid
flowchart LR
    U[User / Device] --> C[OAuth Client / BFF]
    C -->|Authorization grant / refresh| A[Authorization Server]
    A -->|Metadata / state| S[(Opaque Token Store)]
    A -->|Access token response| C
    C -->|Authorization: Bearer AT| G[API Gateway / Proxy]
    G --> R[Resource Server]
    R -->|Authenticated introspection request| A
    A -->|active, aud, scope, exp, cnf| R
    G -.->|Redacted telemetry| L[(Logs / Traces)]
    R -.->|Redacted telemetry| L
    C -.->|Potential leakage if unsafe| L
```

The **trust boundaries** to map clearly:

- **Client → AS:** client credentials, authorization code/PKCE, or RT checked by AS; token responses are sensitive data.
- **Client → Gateway/RS:** bearer token travels in headers; gateway/RS must protect the token upon receipt and forwarding.
- **Gateway → RS:** authenticate internal hops and protect identity context; never trust headers self-assigned by Internet clients.
- **RS → AS introspection:** RS authenticates separately; token to check is in the form body; AS restricts caller and metadata.
- **AS → Token store:** read/write permissions for token state, grants/revocations, key fingerprints, and sensitive metadata.
- **Each service → Logs/Observability:** this is often **the path copying tokens into external systems**, requiring redaction at every layer.

### 3.1. Tokens Often Appear at More Points Than Expected

```text
OAuth token endpoint response
    -> client memory / session storage
    -> HTTP client interceptor
    -> Authorization header
    -> proxy / gateway
    -> RS middleware
    -> AS introspection body
    -> logs / traces / debug dump / incident capture  [PHẢI LOẠI BỎ RAW TOKEN]
```

When assessing token theft, merely checking “is the token encrypted in the database?” is not enough. **Every copy point** is a leakage surface needing its own owner, policy, and tests.

## 4. Token Theft, Token Replay, and Token Forgery Differ

| Term | Explanation | Example |
|---|---|---|
| **Token theft** | A credential or ability to use it is accessed without authorization | Access token enters logs readable by outsiders |
| **Replay** | An already obtained credential/proof is reused in a new request | Same Bearer AT sent from another environment |
| **Token forgery** | Crafting a token not issued by AS and getting RS to accept it | Flawed RS verification accepts a self-crafted string |
| **Token substitution** | Using a valid token in a different context to bypass policy | Audience A token accepted by API B |
| **Session hijack** | Taking over an application session, possibly without extracting AT directly | BFF cookie stolen or session abused |
| **Refresh token replay** | Consumed/stale RT is reused to request tokens | RT1 submitted after AS issued RT2 |
| **Key compromise** | Client or sender-constraint private key/secret is exposed | DPoP private key exported without authorization |

**High-entropy opaque tokens protect against forgery/guessing**, but do not automatically stop token theft or replay once the string leaks. **Introspection protects validity**, while **DPoP/mTLS protects sender**, and scope/audience limit permissions. They are distinct layers.

## 5. Common Theft Vectors and Preventive Controls

| Surface | Credential Exposure Path | Consequence | Priority Controls |
|---|---|---|---|
| **Browser JavaScript** | XSS, compromised dependencies, extensions reading storage | AT/RT leak or session abuse | CSP, output encoding, dependency hygiene, BFF where appropriate |
| **Browser storage** | Local/session storage accessible by same-origin scripts | Token read when XSS occurs | Avoid storing long-lived RTs in JS when safer architectures exist; minimize lifetimes |
| **URL/query/fragment** | Token appears in history, logs, analytics, referer | Credential copied outside protected channels | Never put Bearer AT/RT in URLs; use `Authorization` header |
| **Reverse proxy/API gateway** | Logging full headers or request bodies | Mass token leakage | Central redaction, internal mTLS, restrict telemetry read access |
| **Application log/exception** | `logger.info(req.headers)`, crash dumps, or debugging | Secret persists in logs longer than token lifetime | Allowlist log fields, structured logging, regression scanners |
| **HTTP client instrumentation** | APM/HAR/tracing auto-collecting headers | Tokens transferred to third-party SaaS/vendors | Redact at SDK and agent, disable sensitive payload capture |
| **CI/CD and environment** | Scripts printing env vars, artifacts, job logs | Client credentials, RTs, or build tokens exposed | Secret managers, output masking, least privilege |
| **Mobile/desktop** | Unprotected backups, compromised devices, debug logs | Tokens extracted from local storage/runtime | OS keystores, device integrity, short AT, RT protection |
| **Backend/BFF** | Memory dumps, SSRF requests carrying credentials, dependency compromise | AT/RT/service credentials exposed | Egress allowlists, service isolation, secret managers, no token forwarding |
| **AS token store** | Storing raw tokens as DB/Redis keys, readable backups | Widespread raw AT/RT leakage | HMAC/fingerprint lookups, RBAC, encryption, and backup controls |
| **Service-to-service** | Forwarding bearer tokens to services with wrong audience | Credentials exposed and reusable | Audience enforcement, token exchange, restrict forwarding |
| **Support/incident process** | Sending unredacted HARs, request screenshots, or logs | Tokens spread across tickets/chat | Redact before export, retention limits, restricted access |

Do not treat this table as a list of every attack technique. It is an **inspection checklist of token storage/transit points** for architecture reviews and prioritizing controls in real contexts.

## 6. Bearer Tokens Exposed via HTTP Headers and Logging

### 6.1. Standard Flow

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

The `Authorization` header is the standard carrier for Bearer ATs per RFC 6750. **It does not encrypt the token itself**. HTTPS/TLS protects requests in transit, yet after TLS termination the receiving component can access the token. If a proxy logs the header verbatim, the log becomes **a copy of the credential**.

**Prohibited log example:**

```text
INFO GET /orders/123 Authorization: Bearer AT1-SENSITIVE-SECRET
```

**Replace with controlled logging:**

```text
INFO request_id=req-123 auth_scheme=Bearer
     token_fingerprint=<server-side-HMAC>
     audience_match=true scope_match=true decision=allow
```

Log fingerprints only for legitimate investigative purposes under proper access controls; never send raw AT/RT, client secrets, DPoP proofs, or private keys into metrics.

### 6.2. Why Redacting at One Layer Is Insufficient

```text
Client SDK -> Load Balancer -> Gateway -> Service Mesh -> API -> APM
                          |               |
                       Access log      Trace payload
```

If the gateway masks the token yet the API's APM still captures `req.headers.authorization`, the secret still leaks. Checklists must cover:

- HTTP access/error logs of every proxy.
- Application structured logs and exception serializers.
- Tracing span attributes, baggage, and diagnostic context.
- Monitoring dashboards, support exports, and third-party log stores.
- Request/response bodies at token and introspection endpoints.

**Do not remove only the word `Bearer` and keep the credential part behind it.** Redaction must cover the entire header value, body fields `token`/`refresh_token`/`client_secret`, and related secret fields.

## 7. Tokens in URLs, Referrers, and Browser History

A dangerous design:

```text
GET https://api.example.test/orders?access_token=<opaque-access-token>
```

Tokens in URLs can appear in access logs, browser history, URL previews, analytics, and other observation points. RFC 6750 describes passing tokens via query parameters under limited conditions, yet **recommends avoiding it when safer methods exist**. For new APIs, prefer `Authorization: Bearer ...`.

### 7.1. Redirects and Referrers

If a page carries a token in its URL and navigates to another website or loads third-party resources, request handlers, history, or referrer data may leak it depending on **Referrer-Policy**, browsers, and how content loads. Do not rely on assuming “Referrer will always be stripped” to justify placing credentials in URLs.

**Stop URL leakage at the source:** never put bearer tokens in paths/queries/fragments for API requests; avoid sharing diagnostic strings containing tokens in tickets/emails; validate redirect URIs and do not forward credentials to redirect targets outside allowlists.

### 7.2. Redirects Do Not Mean Automatically Forwarding Authorization Headers

HTTP client behavior on redirects varies. Some libraries strip sensitive headers across origins, yet **never rely solely on library defaults**. Designs should:

1. Specify hosts/origins allowed to receive tokens.
2. Never forward `Authorization` across cross-origin redirects or untrusted targets.
3. Cap redirect counts and re-validate destinations.
4. Test real HTTP clients, SDKs, and gateways per version.

An access token with a valid audience **must not be sent indiscriminately** to any URL the client receives.

## 8. Browser: XSS, Extensions, Token Storage, and BFF

### 8.1. Storing Tokens in JavaScript-Accessible Storage

In Single Page Applications (SPAs), if AT/RT are stored where same-origin JavaScript can reach them, successful XSS can **read or use credentials** per script execution rights.

| Storage Method | Strength | Limitations to Understand |
|---|---|---|
| JavaScript memory | Does not auto-persist in storage; cleared on reload | Active XSS can still read/drive the app |
| `sessionStorage` | Typically scoped to tab/session lifetime | Same-origin JavaScript can read; does not stop XSS |
| `localStorage` | Easily reused across reloads | Persists long-term; same-origin JavaScript can read |
| `HttpOnly` session cookie for BFF | JavaScript cannot read **the cookie value**; OAuth tokens stay server-side | Needs CSRF/session controls; XSS can still issue requests via the app |
| OS/device secure storage | Protects keys/tokens better than plaintext files per platform | Malware/compromised runtime remains a risk |

**`HttpOnly` does not prevent all XSS consequences.** Malicious scripts can make requests within the browser-authenticated session. A BFF reduces **direct OAuth token extraction** from JavaScript yet still requires business and session protections.

### 8.2. BFF (Backend for Frontend)

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backend for Frontend
    participant A as Authorization Server
    participant R as Resource Server
    B->>F: Session cookie (HttpOnly, Secure)
    F->>A: OAuth code exchange / refresh theo policy
    A-->>F: AT / RT lưu phía server
    F->>R: Authorization: Bearer opaque AT
    R->>A: Introspection theo cấu hình RS
    A-->>R: active / aud / scope / exp
    R-->>F: Response
    F-->>B: Kết quả ứng dụng
```

This model limits the browser from directly holding AT/RT, while creating responsibilities:

- BFF must protect session cookies, defend against **CSRF** when using cookie authentication, and enforce proper `SameSite` controls.
- Server-side tokens/RTs must sit in protected storage and logs.
- BFF can still be abused when XSS/session hijacking enables calling APIs through the BFF.
- Authorization on **business objects** must still be checked by the RS.

Do not conflate **CSRF** and **token theft**: CSRF makes a browser send requests with cookies without the attacker **knowing the token value**; token theft involves a credential being read or its usage capability hijacked. Their defenses complement one another.

### 8.3. Does PKCE Stop Token Theft?

**PKCE S256** protects the authorization code flow from authorization code interception/exchange in certain contexts. It **does not directly lock down Bearer ATs** once issued. An attacker grabbing an AT from logs does not need `code_verifier` to use the AT.

Reducing token theft requires adding storage/lifecycle protections, audience/scope, revocation, and sender constraints when appropriate.

## 9. Mobile, Desktop, and Backend Workloads

### 9.1. Mobile/Desktop

Risks to consider:

- Tokens/RTs sitting in easily readable config files, caches, or backups.
- Debug builds printing full `Authorization` headers or token responses.
- Compromised devices or malware with access to memory/keystore APIs.
- Spoofed apps intercepting misconfigured deep links/redirects.
- Copying/pasting credentials into support or QA tools.

Controls: use proper OS keystores/keychains, configure deep links/redirects properly, never hardcode secrets, restrict logging in release builds, reasonable AT lifetimes, and RT rotation/sender constraints per AS policy.

**No secure storage guarantees safety if the entire device/runtime is compromised.** Combine with client/session state verification and revocation capabilities.

### 9.2. Backend/Daemon

Confidential clients typically hold a **client secret/private key** and may request ATs via `client_credentials`. A compromised backend may not need to steal an existing AT: it can try using the **client credential** to request **fresh ATs**.

Therefore:

1. Protect client credentials with appropriate secret managers/KMS/HSM.
2. Restrict scope/audience in **client registration and token issuance policies**.
3. Do not give all workloads the same client secret or system-wide tokens.
4. Restrict egress and `Authorization` forwarding when calling other services.
5. When a client credential leaks, **rotate/disable the credential and handle issued ATs/grants**, rather than revoking just one AT.

### 9.3. CI/CD and Scripting

Never pass real tokens as command-line arguments, record them in shell history, attach them to job logs, or store them in broadly shared artifacts. When tools require credentials, prefer secure secret injection and non-echoing configurations; test telemetry redaction results. Even a “test environment token” is a credential to protect if it holds privileges over data or infrastructure.

## 10. Opaque Tokens vs. JWTs When Stolen

| Criterion | Opaque Access Token | JWT Access Token |
|---|---|---|
| Does the token string have readable claims? | Usually no; metadata resides at AS/token store | Payload is typically base64url-decodable, **not encrypted by default** |
| When raw Bearer token leaks | Attacker can replay while valid | Attacker can similarly replay while valid |
| Common RS verification method | RFC 7662 introspection / trusted state check | Signature, issuer, audience, expiry, profile, and policy |
| Revocation before `exp` | AS can flip `active:false` in store, though RS cache may lag | Needs denylist/epoch/short TTL/introspection or equivalent for fast revocation |
| Information exposure in token string | Typically lower if random secret contains no claims | JWT payload can disclose claims if read |
| Sender constraint | Can use DPoP/mTLS with metadata from AS | Can also use DPoP/mTLS with claims/binding per profile |
| Biggest protection against replay | Not “opaque” itself; requires secret hygiene and PoP when needed | Same; valid signature does not prevent raw JWT replay |

**A signed JWT does not mean an encrypted JWT.** Likewise, “opaque” does not prove secrets were generated with CSPRNG; if secrets are predictable, attackers can guess tokens without reading logs.

### 10.1. Token Format Must Not Be Decided by Dot Count

A Resource Server should not pick a validation branch merely because a string has three dot-separated segments. Token format, issuer, and profile must follow the **AS–RS contract**. Never allow an opaque token to be accepted as a JWT or vice versa to bypass mandatory checks.

## 11. CSPRNG, Entropy, and Secrets in the Token Store

An opaque bearer token is usually generated from a high-entropy **CSPRNG**. For example, 32 random bytes yield roughly **256 bits of entropy**, then Base64URL-encoded for HTTP transport. **Base64URL adds zero entropy**; it is only an encoding.

```text
random_secret = CSPRNG(32 bytes)
access_token  = BASE64URL_NOPAD(random_secret)
```

Never use `user_id + timestamp`, counters, or hashes of predictable values in place of strong randomness.

### 11.1. Do Not Store Raw Bearer Tokens Arbitrarily as Redis Keys

Because KV store keys/values can appear in backups, monitoring, or debugging, the AS can use a lookup key:

```text
lookup_key = "at:v3:" + HEX(
    HMAC_SHA256(K_lookup, "access-token:" || access_token)
)
```

The AS keeps `K_lookup` in a secret manager, separate from permissions of token store readers. Metadata records can contain client, subject, scope, audience, `exp`, status, grant ID, and sender binding.

**HMAC lookup keys avoid storing raw tokens in the store yet do not prevent raw tokens from leaking via clients/headers/logs.** Anyone knowing the full token does not need to break HMAC to present it to the API. If the HMAC key/backup leaks, assess the data source and incident scope separately.

### 11.2. Raw Tokens and Fingerprints

Fingerprints/HMACs correlate events without logging original credentials. Ensure:

- Domain separation across AT/RT/credential types.
- HMAC key rotation with overlap supporting old keys while tokens remain alive.
- Do not attach unnecessary personal data alongside fingerprints in dashboards.
- Never use fingerprints as new Bearer credentials or proof that a token is active.

When a token is revoked, **do not resurrect it** when restoring a backup taken before revocation. Retention/versioning/epochs or corresponding recovery mechanisms are required.

## 12. Scope, Audience, and Tenant as Guardrails When a Token Is Stolen

Suppose the AS issues AT1 to Orders Portal:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000000
}
```

Someone obtaining AT1 must still be constrained:

| Request | Condition | Safe Outcome |
|---|---|---|
| `GET /orders/123` in permitted tenant | AT active, aud/scope and object permissions pass | May be permitted, though theft risk must be monitored |
| `POST /orders/123` requiring `orders:write` | AT has only `orders:read` | 403/`insufficient_scope` where appropriate |
| Calling Payments API | `aud=orders-api`, lacks `payments-api` | Reject wrong-audience token |
| Reading another tenant's order | AT active, yet subject lacks object permission | Reject |
| Sending RT in API `Authorization` | Wrong credential purpose/type | Reject |
| AT revoked by AS before `exp` | Fresh introspection returns `active:false` | Reject |

**A stolen token does not automatically become an “admin token”**. Yet if the RS skips audience/scope/object authorization, theft consequences become far worse. Never rely on `orders:read` scope alone to allow reading **every order**, because **scope does not replace tenant/object-level authorization**.

### 12.1. Do Not Forward Bearer ATs Across Multiple Microservices

If a frontend API receives a token with `aud=frontend-api` and then calls `payments-api`, forwarding the raw token to Payments is a design flaw when audience forbids it. When delegation is needed, use RFC 8693 token exchange or an AS-supported on-behalf-of flow; the AS issues a new token for the target resource with controlled actor, subject, and permissions.

Token theft risk also grows at **every extra hop a token touches**. Reducing token touchpoints reduces exposure surface.

## 13. Sender-Constrained Tokens: Reducing Replay After Raw Token Exposure

**Sender-constrained access tokens** bind tokens to a key or certificate that the client must prove possession of on the current request.

| Mechanism | Proof Beyond Token | Trusted Binding | When Attacker Holds Only Token String |
|---|---|---|---|
| **Plain Bearer** RFC 6750 | No mandatory proof-of-possession | No sender binding | Can replay while token is active and authorized |
| **DPoP** RFC 9449 | Signed JWT proof tied to method/URI/token/nonce per profile | `cnf.jkt` / public JWK thumbprint | Cannot forge proof with client's key without private key |
| **mTLS-bound token** RFC 8705 | Client certificate verified in TLS connection | `cnf["x5t#S256"]` / certificate thumbprint | Cannot authenticate with bound cert/private key |

### 13.1. DPoP with Opaque Tokens

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <opaque-dpop-bound-access-token>
DPoP: <signed-proof-jwt-for-this-request>
```

The RS must verify proof signature/JWK, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce if required, then match the JWK thumbprint with `cnf.jkt` provided by the AS via introspection or an equivalent trusted mechanism. **A validly signed proof that does not match the token must also be rejected**.

### 13.2. mTLS-Bound Access Tokens

```http
GET /inventory/items HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <opaque-mtls-bound-access-token>
```

With mTLS-bound tokens, the header may still be `Bearer`, yet the RS must check that **the current connection's client certificate** matches `cnf["x5t#S256"]`. If TLS terminates at a gateway, the backend trusts certificate/attestation passed only over an **authenticated internal channel** that Internet clients cannot spoof.

### 13.3. Limitations of Sender Constraints

- An attacker obtaining **both the token and private key/cert** can bypass the binding mechanism.
- Malware or XSS with rights to invoke **signing functions** in the legitimate runtime can still abuse proofs, even if the key is non-exportable.
- Old DPoP proofs can still be replayed if the RS skips `jti`/time/nonce checks or if the replay cache is inconsistent across nodes.
- A legitimate client holding the key can still act beyond authorization if the RS lacks object authorization.
- **DPoP-bound tokens must never silently downgrade to `Authorization: Bearer`** to work around implementation errors.

Sender constraints mitigate **one class of replay risk**, not guarantee safety when the client/runtime itself is completely compromised.

## 14. Refresh Token Theft Has Different Consequences Than Access Token Theft

An AT typically has a short lifetime and specific audience/scope. An RT can live longer and **be used to request fresh ATs**, so when an RT leaks, merely waiting for the old AT's `exp` may be insufficient.

### 14.1. RT Rotation Example

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant S as RT Family Store
    participant X as Suspicious Request
    C->>A: Refresh RT1 hợp lệ
    A->>S: Atomic consume RT1, issue RT2/AT2
    S-->>A: Commit
    A-->>C: AT2 + RT2
    X->>A: Trình bày RT1 lần nữa
    A->>S: Phát hiện RT1 đã consumed
    S-->>A: Reuse signal
    A->>S: Revoke current RT family theo policy
    A-->>X: invalid_grant hoặc lỗi phù hợp
```

Per OAuth 2.0 Security BCP (RFC 9700), public clients using RTs must have proper anti-replay protections, such as **refresh token rotation or sender-constrained RTs**. When a consumed RT is reused, the AS may not immediately know which party is legitimate and which is the attacker; **revoking the family** is a policy-driven risk mitigation.

### 14.2. Replay Signals Can Also Come from Client Races

Two tabs or BFF instances using RT1 simultaneously can generate a reuse signal with no attacker present. Still, do not **turn off replay detection** by assuming “it's probably just a race”. You need:

- Client single-flight per session/grant.
- AS atomic compare-and-swap/rotation so RT1 cannot yield multiple valid RT2s.
- Audit correlation IDs and family generations.
- Investigation/recovery policies when families are locked.

**Refresh timeouts are tricky:** the AS may have consumed RT1 and issued RT2 while the response was lost; a client blindly retrying RT1 can look like reuse. Use an AS-aligned recovery protocol rather than adding infinitely extended reuse grace periods.

### 14.3. Is Revoking Only the AT Enough?

If the attacker still holds a **valid RT or client credential** capable of requesting fresh ATs, revoking one AT will not stop the attack path. Conversely, if only a single AT is confirmed to have appeared in logs while RTs and client credentials remained protected, revoking that AT and fixing the leak path may be appropriate before widening scope.

**Revocation scope must follow evidence**, rather than applying one uniform level to every event.

## 15. How Does a Resource Server Verify a Stolen Token?

With opaque ATs, the RS should not try inferring state from string length or Base64URL shape. A stolen bearer token and a valid client token can be **byte-for-byte identical**; without sender constraints, the RS cannot tell from the token string alone who is actually presenting it.

The RS must verify **the token is authorized for use**, typically via RFC 7662 introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

In the example above:

- `Authorization: Basic ...` authenticates **the Resource Server to the AS**, not the user's bearer token.
- `token=...` carries **the credential whose state is queried** per RFC 7662.
- `token_type_hint` is only a lookup hint; it never proves the token is a valid access token.
- The AS must authenticate/authorize the introspection caller and restrict disclosable metadata.

### 15.1. A Usable Introspection Response

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1800000000
}
```

**`active:true` only confirms state according to the AS at evaluation time**; it does not prove the token was never stolen. The RS must also verify token type, trusted issuer/AS, audience, scope, lifetime, sender constraints if any, tenant, and object-level authorization. Under RFC 7662, `active` is mandatory; `aud`, `scope`, `exp`, and other metadata are optional in the spec, so the AS–RS contract must specify required fields for the API policy.

### 15.2. Revoked Token

After the AS commits revocation, a subsequent introspection query may receive:

```json
{"active": false}
```

The AS is not required to disclose why the token is inactive; it may be expired, revoked, nonexistent, or withheld from the caller. The RS must reject usage of that token and must not fall back to scopes from a stale cache.

**`HTTP 200 {"active":false}` differs from HTTP 401 from the introspection endpoint.** HTTP 401 at introspection can indicate the **Resource Server's** credential failed AS authentication; it does not prove the client's bearer AT was revoked.

### 15.3. Decision Flow at RS

```mermaid
flowchart TD
    A[Nhận request và Authorization header] --> B{Một credential đúng định dạng?}
    B -->|Không| C[Từ chối request / challenge]
    B -->|Có| D[Tra introspection hoặc cache còn hạn]
    D --> E{AS response / cache tin cậy?}
    E -->|Không, lỗi hạ tầng| F[Fail closed, lỗi dịch vụ]
    E -->|Có| G{active đúng boolean true?}
    G -->|Không| H[401 invalid_token khi phù hợp]
    G -->|Có| I{Token type, issuer, aud, exp, sender binding đúng?}
    I -->|Không| H
    I -->|Có| J{Scope endpoint đủ?}
    J -->|Không| K[403 insufficient_scope khi phù hợp]
    J -->|Có| L{Chủ thể có quyền object/tenant?}
    L -->|Không| M[Từ chối theo policy 403 hoặc 404]
    L -->|Có| N[Thực hiện request]
```

### 15.4. Fail-Closed Pseudocode

```text
authorize_request(request, endpoint_policy):
    token = parse_single_bearer_or_required_sender_credential(request)
    if token absent_or_ambiguous:
        return DENY

    result = introspect_or_read_current_verified_cache(
        token,
        configured_trusted_issuer,
        resource_server_identity
    )
    if result.transport_error or result.as_error:
        return SERVICE_UNAVAILABLE  # Không tự coi token active.

    metadata = result.body
    if metadata.active is not boolean true:
        return INVALID_TOKEN
    if not token_type_and_sender_binding_match(metadata, request):
        return INVALID_TOKEN
    if not audience_matches_exactly(metadata.aud, endpoint_policy.audience):
        return INVALID_TOKEN
    if not expiry_and_grant_policy_valid(metadata):
        return INVALID_TOKEN
    if not scope_contains_required_permissions(metadata.scope):
        return INSUFFICIENT_SCOPE
    if not subject_may_access_requested_object(metadata, request):
        return FORBIDDEN
    return ALLOW
```

**Note:** this is only a logical discussion model, not a production parser/validator. Duplicate Authorization headers, HTTP/2, JSON schemas, TLS, and DPoP proofs must be handled by tested components.

## 16. Introspection Caching and the Stolen-Token Usage Window

An RS may cache `active:true` to cut round-trips to the AS. Upon revocation, the AS updates the authoritative state while the RS may still serve a prior positive cache entry.

```mermaid
sequenceDiagram
    autonumber
    participant X as Bên giữ token bị lộ
    participant R as Orders API
    participant C as Introspection Cache
    participant A as Authorization Server
    X->>R: Authorization: Bearer AT1
    R->>A: Introspect AT1
    A-->>R: active=true, exp, aud, scope
    R->>C: Cache active=true trong TTL hợp lệ
    Note over A: AT1 bị thu hồi vì lộ credential
    X->>R: Gửi lại AT1
    R->>C: Cache lookup
    C-->>R: Có thể vẫn active=true khi TTL chưa hết
    R->>A: Introspect sau TTL / invalidation
    A-->>R: active=false
    R-->>X: 401 invalid_token
```

### 16.1. Positive TTL Must Be Capped by `exp`

```text
positive_cache_ttl =
    min(policy_cache_ttl, max(0, token_exp - current_time))
```

Example with a 20-second cache policy:

| Remaining AT Lifetime | Max Positive Cache in Example | Consequence |
|---|---|---|
| 300 seconds | 20 seconds | Maximum revocation lag window per cache, absent invalidation |
| 8 seconds | 8 seconds | Prevents caching past `exp` |
| 0 seconds | 0 seconds | Must not keep using active cache |
| Already expired | 0 seconds | AT is invalid per expiration |

This is a practical formula when responses carry a trusted `exp` and clocks are synchronized. If the AS omits `exp`, the RS requires a safe policy TTL and metadata contract; **never cache infinitely**. TTL is also affected by clock skew, replication, and multiple cache layers.

### 16.2. Factors Slowing Revocation

- AS records revocation on one replica or grant state is unsynchronized.
- Gateway and RS hold multiple independent positive caches.
- Invalidation events are dropped or arrive out of order.
- Token store is restored from a pre-revocation snapshot.
- In-flight requests already passed verification when revocation occurred.

**Never promise “instant system-wide revocation” from a single `DEL` or `status=REVOKED` command.** Measure a **revocation-to-denial SLO** against real APIs.

### 16.3. Coordinating Push Invalidation

When faster revocation than TTL is needed, the AS/token-state service can emit invalidation events. Events must:

1. Be authenticated from a trusted source with revision/sequence numbers preventing older events from overwriting newer ones.
2. Specify the token, client, grant, or epoch scope to avoid cross-tenant mis-invalidation.
3. Have retries/recovery when consumers transiently fail.
4. Contain no raw AT/RT/secrets.
5. **Never completely replace finite TTLs**; fallback is needed when events drop.

## 17. Distinguishing Authentication Errors from Infrastructure Errors

A client seeing `401` does not prove token theft; an AS timeout does not prove the token is inactive. Lumping every failure into “token theft” creates false positives and triggers **logout storms**.

| Occurrence | Appropriate Interpretation | Action |
|---|---|---|
| RS returns `401`, `invalid_token` | Token rejected; possibly expired/revoked/wrong issuer/aud | Client handles boundedly, monitors anomaly signals |
| RS returns `403`, `insufficient_scope` | Token may be active, lacks permissions | Do not auto-refresh to escalate scope |
| RS returns `403`/`404` per object policy | Lacks permission on specific data | Do not treat as proof of token leakage |
| AS introspection `200 {"active":false}` | AS does not confirm token active | RS rejects |
| AS introspection `401` | RS credential/caller may not be accepted by AS | Investigate RS config; do not mark user token revoked |
| AS introspection `429/5xx/timeout` | No fresh verification result | Valid unexpired cache or fail closed, e.g., `503` |
| Token endpoint `invalid_grant` | RT/grant rejected by AS; possibly expired/revoked/consumed | Stop using old RT; check rotation and re-authorization |
| Token endpoint `invalid_client` | Client authentication rejected | Inspect secret/key/registration; do not retry infinitely |

If the RS cannot introspect the token and lacks a trusted unexpired cache, **never allow merely because the token string looks well-formed**. A service error like `503 Service Unavailable` reflects outages more accurately than a false `401 invalid_token`. However, if a token was verified as `active:false`, never turn it into 503 to avoid rejecting it.

## 18. Threat Model by STRIDE: Capturing Both Secrecy Loss and Abuse Paths

**STRIDE** is an elicitation method during threat modeling, not a substitute for testing. For token theft:

| Category | Question in Opaque OAuth System | Related Risks |
|---|---|---|
| **Spoofing** | Can someone present a stolen AT to impersonate client/subject? | Bearer replay and hijacking |
| **Tampering** | Can someone alter token metadata, `active`, or identity headers at gateway? | RS accepts permissions not granted by AS |
| **Repudiation** | Are audits sufficient to confirm who revoked and which API accepted a token? | Unable to investigate/distinguish incidents |
| **Information disclosure** | Can AT/RT leak via logs, storage, headers, URLs, or debug dumps? | Direct token theft |
| **Denial of service** | Can someone use fake risk signals to mass-revoke users/clients? | Wrongful logouts/service lockouts |
| **Elevation of privilege** | Can APIs skip aud/scope/tenant when an AT is replayed? | Exceeding granted privileges |

### 18.1. Defensive Attack Tree Model

```mermaid
flowchart TD
    G[Goal: sử dụng quyền API trái phép] --> A[Chiếm được credential hoặc khả năng gọi API]
    A --> B[Raw AT bị lộ]
    A --> C[RT hoặc client credential bị lộ]
    A --> D[Session/client runtime bị chiếm]
    B --> E{Bearer hay sender-constrained?}
    E -->|Bearer| F[Thử replay với API có aud phù hợp]
    E -->|DPoP/mTLS| H[Cần khóa hoặc quyền ký/chứng thư đúng]
    C --> I[Thử phát hành AT mới qua AS nếu grant còn hợp lệ]
    D --> J[Thử gọi API như phiên hợp lệ]
    F --> K[RS phải kiểm tra active/aud/scope/object]
    H --> K
    I --> K
    J --> K
    K --> L[Phòng thủ: bảo mật secret, PoP, revoke và monitor]
```

This tree describes **incident conditions and control placements**, not exploitation instructions. During an assessment, add detection-source reliability, data owners, and technical specifics of the target system.

## 19. Risk Assessment: Likelihood and Impact Must Stay Separate

A **risk matrix** can help prioritize investigations; values below are illustrative only, not a standardized scale:

| Scenario | Likelihood Without Controls | Potential Impact | Mitigating Controls |
|---|---|---|---|
| Short-lived AT exposed in internal logs | Depends on log read rights and capture frequency | API access possible within TTL | Redaction, RBAC, short TTL, audience/scope, revoke |
| Long-lived RT stored in browser storage | Increases with XSS/dependency compromise | Can mint multiple ATs, prolong intrusion | BFF or protected storage, RT rotation/sender binding |
| AT and DPoP key exposed together | Usually requires deeper compromise | Can craft proofs if key is usable | Key isolation, revoke token/grant, client hardening |
| `client_credentials` secret made public | Depends on leak channel and client privileges | Can mint fresh ATs until secret is disabled | Rotate/disable secret, limit client rights, monitor issuance |
| Gateway skips audience checks | Depends on policy and exposure method | Token accepted by wrong API, expanding blast radius | Exact audience enforcement, negative integration tests |
| Pre-revocation token store backup restored | Depends on recovery practices | Revoked tokens can become active again | Durable revocation logs/epochs, restore validation |

**Do not assign “high/low” with certainty without knowing actual assets and controls.** An AT scoped solely to reading public data differs sharply from an AT with payment or tenant-admin scopes.

### 19.1. Scope to Evaluate in Every Incident

A structured questionnaire:

```text
Exposure:
  credential_type = AT / RT / client_secret / DPoP_key / mTLS_key / session
  verified_secret_exposed = yes / no / unknown
  first_possible_exposure = timestamp_or_unknown

Privilege:
  issuer, client_id, aud, scope, tenant, grant_id
  sender_binding = bearer / DPoP / mTLS
  remaining_lifetime / RT family lifetime

Propagation:
  token logged in additional systems?
  RS positive cache TTL?
  multi-region token store / replicas?

Response:
  smallest_sufficient_revocation_scope
  need_to_disable_new_issuance
  expected_revocation_to_denial_SLO
```

These fields must never become a dashboard holding raw credentials. Use protected fingerprints/IDs with restricted access.

## 20. Detecting Token Theft Without Collecting More Tokens

Detecting token theft usually relies on **multiple evidence sources**; an unusual IP or User-Agent alone is not enough to conclude a token was stolen.

### 20.1. Signals with Varying Confidence Levels

| Signal | What It May Indicate | What Requires Further Verification |
|---|---|---|
| Verified real credential found in public logs/repos | Secret exposed | Is token still active? Who had read access? Are RT/client secrets involved? |
| Consumed RT resubmitted | Replay or post-rotation race | Single-flight, request ID, family generation, timeline |
| One AT fingerprint appears from anomalous contexts | Possible token copying | Proxies/NAT, load balancers, valid devices, proof bindings |
| Duplicate DPoP `jti` or proof hash mismatch | Replay/proof error | Replay cache consistency, client retries, key versions |
| Spike in `client_credentials` issuance | Credential abused or buggy deploy | Client owner, release schedule, AS logs, aud/scope |
| Surge in audience mismatches | Misconfigured client or token substitution attempts | Route/gateway policy, origin, and client SDK |
| User reports strange session / lost device | Potential loss of session control | Verify report, isolate session/RT |
| Token query parameter appears in logs | Call site/design leaking token | Identify source and stop recurrence |

**Never collect raw tokens into detection systems to increase observability**. Most correlation works using HMAC fingerprints, event IDs, permission-controlled client IDs, and non-sensitive metadata.

### 20.2. When to Alert

Alerts should express **impact and confidence level**:

- **Confirmed token exposure:** evidence of an actual token value leaked; contain immediately per scope.
- **Suspected replay:** multiple anomalous signals yet legitimate possibilities remain; investigate, rate limit, or step-up per policy.
- **Credential compromise:** client secret/private key leaked; prioritize blocking new issuance and rotating.
- **Observation gap:** AS/RS/cache cannot verify revocation status within SLO; this is also an incident to handle.

An IP-only detector causes false positives with VPNs, carrier NAT, and mobile roaming. If a detector auto-revokes all tokens on weak signals, attackers can also exploit it to cause **denial-of-service** for other users.

## 21. Response Chain: From Detection to API Actually Rejecting the Token

```mermaid
flowchart TD
    A[Nhận tín hiệu token theft] --> B{Xác thực nguồn và bằng chứng?}
    B -->|Chưa đủ| C[Theo dõi / hạn chế phù hợp / điều tra]
    B -->|Đủ| D[Liên kết fingerprint với AT, RT, grant, client]
    D --> E[Chọn phạm vi revoke nhỏ nhất đủ chặn rủi ro]
    E --> F[Commit revoke / disable issuer credential]
    F --> G[Invalidate cache và phát revision]
    G --> H[Kiểm chứng introspection mới inactive]
    H --> I[Kiểm chứng request qua RS / region bị từ chối]
    I --> J{Đạt SLO?}
    J -->|Không| K[Escalate / khắc phục propagation]
    J -->|Có| L[Điều tra root cause, cấp credential mới, audit]
```

### 21.1. Action Scope

| Evidence | Typical Scope to Consider | Follow-Up Verification Required |
|---|---|---|
| Only AT1 leaked; RT and client show no impact | **Revoke AT1**, eliminate leak path | Introspection returns AT1 inactive and API rejects |
| RT1 leaked/replayed | Revoke RT family, evaluate grant's ATs | No new RT/AT issued from family; RS blocks related ATs per policy |
| Client secret leaked | Disable/rotate credential, restrict issued ATs/grants | Old secret can no longer mint ATs; old ATs handled per scope |
| DPoP/mTLS private key leaked | Rotate key/cert, revoke bound tokens and related grants as needed | RS rejects old proofs/certs per policy |
| Device/session compromised | Revoke session, RT family, and mapped ATs | Old session unusable; safe re-authorization provided |
| Confirmed multi-client/tenant compromise | Broad revocation with approval and incident policy | Avoid locking out unintended tenants; verify across regions |

**Cascading behavior is not identical across all ASs**. RFC 7009 defines token revocation; revoking an RT may cascade to ATs from the same grant per AS spec/policy, yet must be explicitly verified. Never report “all ATs revoked” solely because one RT was revoked.

### 21.2. RFC 7009 Revocation Endpoint

Example of a confidential client requesting revocation of an RT:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

The AS must authenticate the client appropriately, ensure the caller has authority to revoke, and update state reliably. Per RFC 7009, a valid request may receive **HTTP 200 even if the token does not exist or is already invalid**, avoiding leaking token existence. **HTTP 200 from the revocation endpoint does not prove every RS/cache has stopped accepting the token**.

Risk engines/administration may use internal APIs to revoke per incident policy, requiring authentication, authorization, auditing, idempotency, and scope limits.

### 21.3. Pipeline States to Track

```text
DETECTED
  -> EVIDENCE_VERIFIED
  -> REVOCATION_REQUESTED
  -> REVOCATION_COMMITTED
  -> INVALIDATION_PROPAGATING
  -> ENFORCEMENT_VERIFIED
```

An event queued but not yet committed **is not a revoked token**. An invalidation event sent without RS confirmation **is not completed verification**. If the SLO is missed, report degraded/incident rather than marking status as success.

## 22. Scenario 1: Access Token Logged into Proxy Logs

An enterprise runs Orders Portal and Orders API. Opaque AT1 has:

```text
token_type = Bearer
aud        = orders-api
scope      = orders:read
expires_at = 10:30 UTC
RS positive introspection cache TTL = 15 giây
```

At **10:20 UTC**, operations discovers the proxy logged full `Authorization` headers into a broadly readable log bucket.

| Example Timestamp | Action | Evidence Required |
|---|---|---|
| 10:20:00 | Verify log contents and restrict read permissions | Know which tokens/access paths were exposed |
| 10:20:02 | Isolate or disable further header capture | Tokens stop spreading |
| 10:20:04 | Revoke AT1 at AS; write audit without raw token | Token state transitions to inactive |
| 10:20:05 | Invalidate RS/gateway caches if supported | Shrink positive cache window |
| 10:20:07 | Introspect from authorized caller | Receives `active:false` |
| 10:20:09 | Test request with controlled credential on API test path | API actually rejects |
| Post-containment | Check whether RT/client secrets appeared in logs | Decide whether to widen revocation |
| Post-incident | Fix redaction pipeline, bucket ACLs, retention, and tests | Prevent recurrence |

Timestamps are **illustrative**, not default SLAs. Without cache invalidation, an RS may serve its positive cache until TTL expires per policy. **Never use real tokens to “test” in production outside approved response procedures**; use test credentials/canaries or controlled environments.

### 22.1. What Else Must Be Investigated

Do not just delete one log line. The token may have been:

- Synced to backup logging systems or observability vendors.
- Embedded in alerts, screenshots, HARs, or support tickets.
- Recorded across gateway, backend, and APM alike.
- Downloaded before read permissions were revoked.

Containment includes **stopping new leaks, restricting existing copies, and revoking credentials**, not just fixing one config line.

## 23. Scenario 2: Token Theft from SPA via XSS

An SPA holds ATs in JavaScript memory and RTs in JavaScript-accessible storage. An XSS flaw lets untrusted scripts execute in the application's origin.

**Threat path:**

```text
XSS trong SPA
  -> Script có quyền truy cập token storage / gọi chức năng ứng dụng
  -> AT hoặc RT có thể bị sử dụng trái phép
  -> Nếu RT bị lộ, AS có thể thấy reuse/refresh bất thường
  -> RS vẫn phải kiểm tra token state, aud, scope, object-level policy
```

**Layered controls:**

1. Prevent XSS with contextual output encoding, safe framework templates, CSP, dependency supply-chain reviews, and DOM sink audits.
2. Reduce token presence in JavaScript runtime; consider a BFF and server-side RT storage where architecturally suitable.
3. Use Authorization Code + PKCE per public client profile; never treat PKCE as post-issuance theft protection.
4. Apply RT rotation or sender constraints per AS policy.
5. Enforce short/narrow audience/scope and object authorization at the RS.
6. Support revoking AT/RT families, device investigation, and re-authorization.

Even if migrating to a BFF, **risk remains of XSS calling APIs through the valid session**. A BFF reduces the OAuth token exposure surface rather than making the browser a trusted zone.

## 24. Scenario 3: Client Credential Exposed in CI

Service `inventory-sync` uses `client_credentials` and holds `inventory:write`. A confidential client secret was printed into broadly readable CI logs.

Revoking known active ATs is **insufficient**, because anyone holding the secret can still request fresh tokens from the AS until the secret is disabled.

**Illustrative runbook:**

1. Stop the secret from appearing in CI logs/artifacts; tighten read permissions.
2. Identify the affected credential, exposure duration, and token issuance history.
3. **Disable/rotate** the client credential via a trusted channel; block issuance with the old credential.
4. Revoke affected ATs/grants per incident policy; use client/security epochs if a token set must be invalidated.
5. Verify the old credential cannot obtain new ATs and APIs reject revoked ATs.
6. Analyze `inventory:write` operations during the suspected window via restricted-access audits.
7. Issue and roll out the new secret; never re-enable the leaked secret to fix deploy errors.

If the AS sets only `client.status=DISABLED` without a tombstone/epoch, re-enabling the client can **reactivate** unexpired old ATs in unsafe designs. Policies must ensure credentials are never resurrected post-incident.

## 25. Scenario 4: Token Forwarded Mistakenly Downstream

A frontend calls Orders API with AT1 having `aud=orders-api`. Orders API needs to call Payments API to complete another step.

If Orders API forwards raw `Authorization: Bearer AT1` to Payments:

- Payments may **rightfully reject** because AT1 is not meant for `payments-api`.
- If Payments skips audience checks, the token becomes vulnerable to **token substitution**.
- If Payments/downstream is compromised, it becomes a token-harvesting point.
- With DPoP, the client's proof built for the Orders request is not valid for Payments; the backend lacks the client's key.

Risk-reducing design:

1. Clearly define each API's **audience** and minimal scope.
2. Never forward raw tokens to client-specified URLs or off-policy services.
3. Use **RFC 8693 token exchange** or AS-supported delegation models to obtain a properly targeted token.
4. Maintain an allowlist of services authorized to receive Bearer headers; write negative tests for wrong-audience forwarding.
5. Never log raw tokens in traces on downstream HTTP calls.

## 26. Preventive Code Example: Structured Logging Without Tokens

A common anti-pattern:

```javascript
// KHÔNG dùng:
logger.info({
  headers: req.headers,
  url: req.originalUrl,
  body: req.body
});
```

This pattern captures `Authorization`, URLs with query tokens, and `refresh_token`/`client_secret` bodies. Do not rely on scrubbing strings with a single regex and assuming safety. **Prefer allowlisting safe business fields**.

### 26.1. Logger Captures Only Required Data

```typescript
type SafeRequestEvent = {
  requestId: string;
  method: string;
  routeTemplate: string;
  status: number;
  authScheme: "Bearer" | "DPoP" | "none" | "other";
  decision: "allow" | "deny" | "error";
};

function authSchemeFromHeaders(
  authorization: string | undefined
): SafeRequestEvent["authScheme"] {
  if (!authorization) return "none";
  if (/^Bearer +/i.test(authorization)) return "Bearer";
  if (/^DPoP +/i.test(authorization)) return "DPoP";
  return "other";
}

function createSafeEvent(args: {
  requestId: string;
  method: string;
  routeTemplate: string;
  status: number;
  decision: SafeRequestEvent["decision"];
  authorization?: string;
}): SafeRequestEvent {
  return {
    requestId: args.requestId,
    method: args.method,
    // Inject an approved route template, never a raw URL/query string.
    routeTemplate: args.routeTemplate,
    status: args.status,
    authScheme: authSchemeFromHeaders(args.authorization),
    decision: args.decision
  };
}

// Ở điểm log: chỉ chuyển kết quả allowlisted cho logger.
// logger.info(createSafeEvent(...));
```

**Limitation:** this is merely a logging rule pattern, not an end-to-end sanitizer. Client secrets/RTs can still be logged at reverse proxies, HTTP SDKs, earlier middleware, or APM agents. Inspect **the entire pipeline** and restrict telemetry read access.

### 26.2. Fingerprints for Incident Correlation

When correlating requests for the same token **without logging the raw bearer string**, servers can compute an HMAC:

```text
fingerprint = HEX(
  HMAC_SHA256(K_telemetry, "access-token-log:" || access_token)
)
```

`K_telemetry` should be protected and separated from other keys via distinct keys or clear domain separation. Consider truncating fingerprints in metric labels per policy and avoid unbounded cardinality. **Fingerprints do not replace protecting raw tokens in memory and transit**.

## 27. End-to-End Token Theft Security Testing

Tests must cover places that can leak credentials and places that can **permit reuse**. Unit testing `active:true` or header-parsing middleware alone is not enough.

| Test Case | Condition / Simulation | Expectation |
|---|---|---|
| AT in valid header | `Authorization: Bearer AT1` | API allows only when introspection/policy pass |
| Missing header | Request to protected endpoint without AT | Appropriate 401/challenge |
| Duplicate/ambiguous headers | Two `Authorization` headers in one request | Rejected or handled safely per adapter policy |
| Token in URL | `access_token=...` in query | New APIs reject; raw token never logged |
| Cross-origin redirect | Client holds Bearer credential | Credential not forwarded to untrusted origin |
| Gateway log redaction | Request carries synthetic test AT | No raw AT in access/error logs |
| Backend/APM redaction | Request flows through middleware and traces | No AT/RT/secret/proof in telemetry |
| HAR/support export | Debug request with sensitive headers | Secrets masked before export |
| Browser XSS simulation | Script injected in test origin | Assess exposed token scope; BFF reduces raw AT exposure |
| BFF session CSRF | Browser auto-sends cookie in CSRF test | Mutating requests blocked by CSRF controls |
| Mobile token storage | Device backups/debug logs | No raw RT/AT per policy |
| CSPRNG entropy | Consecutively issued tokens | Unpredictable from timestamps/counters; uniqueness verified |
| KV backup | Token store uses HMAC lookup | No raw bearer token in keys/values per schema |
| AT off by one char | Fingerprint differs from real token | Introspection inactive / RS rejects |
| JWT/opaque confusion | Token with/without dots | Validation profile not picked by string shape alone |
| AT wrong audience | `aud=orders-api` calls Payments | Payments rejects |
| Missing scope | `orders:read` calls write endpoint | 403/`insufficient_scope` when appropriate |
| Wrong tenant/object | AT active, valid scope | API still rejects |
| Expired AT | `now >= exp` | Not accepted |
| Revoked AT | AS returns `active:false` | RS rejects within cache SLO |
| Wrong RS introspection credential | AS returns HTTP 401 | Integration error; do not treat user AT as revoked |
| AS timeout, no cache | No fresh result | RS fails closed, e.g., 503 |
| Positive cache near `exp` | AT has 4s left, cache policy 20s | Cache does not exceed 4s |
| Cache post-revocation | Revoke while RS holds active cache | Measure revocation-to-denial; invalidation supported |
| Multi-region revocation | Lagging replica / RS in other regions | Does not exceed published consistency/SLO |
| Old backup restore | Pre-revocation snapshot | Revoked tokens do not resurrect |
| RT rotation | RT1 → RT2 | RT1 consumed, single-use |
| RT replay | Consumed RT1 reused | Replay detection/family response follows policy |
| RT race | 20 concurrent refresh requests | Client single-flight and CAS at AS |
| RT refresh timeout | AS committed yet response lost | Never blindly retry RT1 |
| Client secret compromise | Old secret disabled | Cannot obtain new AT with old credential |
| DPoP token leak | Attacker assumed to hold only AT | Cannot satisfy proof requirement |
| DPoP proof replay | `jti` resubmitted | Rejected, even across different RS nodes |
| DPoP key compromise | AT and private key exposed together in test model | Incident response requires revoke/rotate |
| mTLS binding | AT bound to C1, request presents C2 | Rejected |
| Token forwarding | Backend calls wrong-audience service | No raw bearer forwarded; uses new token per policy |
| Duplicate revoke event | Same incident ID processed repeatedly | Idempotent, never re-enables token |
| Spoofed revoke event | Unauthorized caller | Token state unchanged |
| Incident telemetry | Token revoked via fingerprint | Audit does not output raw AT/RT |

**Every test using live-like tokens** should use dedicated test credentials, minimal scopes, and controlled environments. Never scatter production tokens across screenshots, tickets, or logs just to prove leakage.

## 28. Metrics and SLOs to Verify Defenses Work

| Group | Metrics | Purpose |
|---|---|---|
| **Exposure prevention** | Raw `Authorization`/`refresh_token` alerts in log scans | Find leakage sources |
| **Issuance** | Token endpoint QPS, `client_credentials` issuance anomalies, `invalid_client` | Detect client credential abuse |
| **Introspection** | `active:false` rate, HTTP error rate, p95/p99 latency | Separate invalid tokens from outages |
| **Authorization** | 401/403 by standardized reason code, audience/scope mismatches | Spot misconfigurations or token substitution |
| **RT replay** | Refresh token reuse detected, family revocations, CAS conflicts | Detect replay and concurrency bugs |
| **PoP** | DPoP `jti` replay, `ath` mismatch, mTLS cert mismatch | Monitor sender constraints |
| **Revocation** | Decision-to-commit latency, commit-to-AS-inactive latency | Evaluate AS revocation handling |
| **RS enforcement** | Revocation-to-denial latency per API/region/cache layer | Measure stolen-token usability window |
| **Recovery** | Restore/failover bugs turning revoked tokens active | Prevent credential resurrection |
| **False positives** | Reclassified incidents, forced reauthorization rate | Avoid DoS from overly sensitive detectors |

**Internal SLO example**: “99% of approved revocation commands will cause all in-scope API routes to reject the credential within at most 10 seconds, excluding requests that already passed the authorization checkpoint prior to the event.” This is an **example SLO phrasing**, not an OAuth requirement; systems must measure p99/tail and actual regions to verify compliance.

Never put raw tokens, user emails, client secrets, or `Authorization` headers into **metric labels**. High cardinality and telemetry credential exposure are both risks.

## 29. Misconceptions to Avoid

**“Opaque tokens can't be stolen because they can't be decoded.”** False. A Bearer opaque AT only needs its string copied verbatim to be replayed while still valid.

**“Signed JWTs cannot be replayed.”** False. Signatures prove integrity/issuer, not that the sender is the original owner.

**“HTTPS guarantees tokens never leak.”** False. Credentials can leak after TLS termination, in browsers, logs, backups, or compromised runtimes.

**“The `Authorization` header name keeps tokens out of logs.”** False. Proxies/APMs log full headers unless configured to redact them.

**“`localStorage` has the same protection as an `HttpOnly` cookie.”** False. Same-origin JavaScript can read `localStorage`; `HttpOnly` shields cookie values from direct JS reads, though not from all XSS/CSRF consequences.

**“PKCE protects issued access tokens from being read.”** False. PKCE protects the authorization code flow, not as a sender constraint for ATs.

**“High token entropy means leaked tokens can't be used.”** False. Entropy stops guessing, not copying.

**“A leaked token grants admin access.”** Not by default. Blast radius depends on audience/scope/tenant and RS enforcement.

**“Having `client_id` in introspection tells the RS who is sending the token.”** False. Copied credentials carry the same `client_id`; Bearer carries no sender proof.

**“DPoP always stops token theft.”** Not absolute. If both token and signing key/capability are compromised, attackers can still abuse it.

**“DPoP tokens can fall back to `Authorization: Bearer` on client proof errors.”** Never downgrade binding mechanisms for availability.

**“mTLS-bound access tokens don't use the Bearer header.”** False. The header may still be `Bearer`, yet the RS must verify the client certificate matches the binding.

**“A distant `exp` guarantees the token is active.”** False. The AS can revoke or disable grants early.

**“Revoking at the token store stops all APIs immediately.”** False. Caches, replication, and in-flight requests exist; an end-to-end SLO is needed.

**“Introspection timeout can be treated as verified `active:false`.”** Incorrect. Timeouts are service errors; the RS must fail closed while classifying the error accurately.

**“Revoking an RT automatically revokes all ATs on every AS.”** Not guaranteed. Verify cascade policies and measure in practice.

**“One strange IP proves token theft.”** Insufficient. VPNs, roaming, NAT, and client deployments produce similar signals.

**“After rotating client secrets, old ATs don't matter.”** False. Issued ATs may stay active depending on AS policy.

**“Old backups can safely roll back any revocation issue.”** Dangerous. Restoring pre-revocation snapshots can resurrect tokens; durable epochs/tombstones/recovery are needed.

**“Good investigations require logging full tokens.”** False. Use HMAC fingerprints, request IDs, and restricted audits rather than duplicating secrets.

## 30. Token Theft Threat Model Checklist

1. **Identify assets to protect:** AT, RT, client credentials, sender keys, session cookies, token metadata.
2. **Map trust boundaries** across client, AS, RS, proxy/gateway, token store, observability, and downstream.
3. **List actors and realistic capabilities**, without assuming attackers control everything in client/AS/RS.
4. **Distinguish theft, replay, token substitution, forgery, and session hijack** to pick proper controls.
5. **Never store/send bearer tokens in URLs**; protect redirects and Referrer-Policy per architecture.
6. **Transmit ATs via `Authorization` over TLS** only to approved Resource Servers.
7. **Redact credentials at every log/tracing layer**; inspect HARs, crash dumps, support exports, and CI artifacts.
8. **Design storage per client type:** BFF when suitable, OS keystores for mobile, secret managers for backends.
9. **Mitigate XSS/CSRF contextually**; never treat `HttpOnly`, CORS, or PKCE as standalone complete defenses.
10. **Generate opaque tokens via CSPRNG** with high entropy; never derive secrets from IDs/timestamps.
11. **Limit raw tokens in AS token stores**, using fingerprints/HMACs where appropriate and managing lookup key rotation.
12. **Bound AT scope, audience, lifetime**, and isolate clients/grants/tenants.
13. **RS checks `active`, `aud`, scope, expiry, type, and object permissions**, never trusting merely well-shaped headers.
14. **Apply sender constraints when the threat model demands**, verifying DPoP/mTLS per profile without downgrading.
15. **AS enforces client/grant/RT policy at the token endpoint**, never minting new tokens from revoked/disabled credentials.
16. **Protect RTs per RFC 9700**, using rotation or sender constraints suitable for public clients with replay detection.
17. **Single-flight/CAS for RT refresh**, avoiding race-induced reuse without turning off replay detection.
18. **Authenticate introspection callers separately** and disclose only needed metadata.
19. **Bound positive introspection cache TTLs by `exp`**, tying them to issuer/RS and revocation policy.
20. **Fail closed when AS/store cannot verify**, distinguishing 503 outages from 401 invalid tokens.
21. **Plan revocation by compromise scope**: single AT, RT family, grant, session, client, tenant.
22. **Prevent attacker-triggered false revocations** via authenticated security events and controlled audits/approvals.
23. **Measure revocation-to-denial on real RSs**, including caches, multi-region, and in-flight requests.
24. **Test restore/failover** so revoked tokens never resurrect.
25. **Test negative paths and observability**, not only successful API calls with valid tokens.
26. **Maintain an incident runbook** covering evidence verification, stopping leaks, revocation, validation, recovery, and postmortem.

## 31. Conclusion

**Token theft** is a core OAuth 2.0 risk because tokens directly represent access rights. **Opaque tokens** avoid placing claims in the token string and enable centralized AS state management/fast revocation via introspection, yet **do not resist replay if merely copied as Bearer tokens**. Signed JWTs do not prevent replay on their own either. Defenses must span **client → AS → gateway → RS → token store → observability**.

A useful threat model does not ask only “is the token encrypted?” but answers: **where does the token travel, who can read it, does the attacker also hold keys/RTs/client secrets, what rights does the exposed token grant, how does the RS verify it, how does the AS revoke it, and how long until every RS actually rejects it?** Those questions lead directly to concrete controls: **CSPRNG, TLS, secret hygiene, redaction, narrow scope/audience, tenant/object checks, sender-constrained tokens, RT replay detection, introspection, revocation, and fail-closed enforcement**.

**Standard references:** RFC 6749 (OAuth 2.0 Authorization Framework); **RFC 6750 (OAuth 2.0 Bearer Token Usage)**; RFC 7009 (OAuth 2.0 Token Revocation); **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 7638 (JSON Web Key Thumbprint); RFC 8693 (OAuth 2.0 Token Exchange); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 8707 (Resource Indicators); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); **RFC 9449 (Demonstrating Proof-of-Possession — DPoP)**; **RFC 9700 (OAuth 2.0 Security Best Current Practice)**; RFC 9110 (HTTP Semantics).
