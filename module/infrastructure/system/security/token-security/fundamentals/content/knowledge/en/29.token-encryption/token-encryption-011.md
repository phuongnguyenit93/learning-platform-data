# When opaque tokens are simpler than encrypted tokens

An e-commerce system has an **Authorization Server (AS)** issuing access tokens for `orders-api`, `payments-api`, and `profile-api`. Each API only needs to verify whether the token is still valid, came from the right issuer, carries the matching audience/scope, and whether the caller is permitted to access the requested record. Concerned that users might read JWT contents, the development team proposes: **“Let's encrypt JWTs into JWEs so everything is hidden and secure.”**

JWE can hide the payload from anyone lacking the decryption key, yet it immediately raises operational questions: **who holds the decryption key, which APIs can decrypt, how keys rotate, how tokens are revoked early, how multiple recipients are handled, and whether successful decryption proves the issuer is trusted?** If the application simply needs a credential that does not reveal claims on its own, a random **opaque access token** paired with server-side state at the AS is often **simpler**: the API sends the token to an authenticated introspection endpoint, and the AS returns authorized metadata plus the `active` status.

This does **not** mean opaque tokens are always superior to JWEs. An opaque reference token trades cryptographic complexity across verifiers for **token store, lookup, introspection, caching, latency, and availability**. This lesson helps you choose based on **trust boundaries, data privacy, revocation, latency, availability, and operations**, rather than appearances like “the string looks more mysterious”.

This lesson belongs to the **Token encryption** chapter of module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, where you learn trust models and token lifecycles, distinguishing JWTs, opaque tokens, access tokens, refresh tokens, and OAuth 2.0/OIDC, along with claim checks, scope, audience, storage, revocation, and theft/replay defenses. **The direct scope here is: when using an opaque token avoids unnecessary complexity from encrypted tokens.**

> **Key takeaway:** If the goal is simply **preventing the token string from revealing claims** while letting the AS **centrally manage state and revocation**, an opaque reference token is usually the shorter path. **You do not need JWE solely to stop users from Base64URL-decoding a JWT.** Still, an opaque token **remains a bearer credential** requiring TLS, secure storage/logging, audience/scope validation, authorization, and proper replay protections.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **opaque reference tokens**, **JWS-signed JWTs**, **JWE-encrypted JWTs**, **nested signed-and-encrypted JWTs**, and **server-side token state**.
2. Explain that **Base64URL encoding is not encryption**, how JWS signatures differ from JWE confidentiality, and why JWE alone does not replace issuer authentication or authorization.
3. List requirements that make opaque reference tokens simpler: **data minimization, near-real-time revocation, grant state, few RSs, and centralized trust**.
4. Describe the flow where the AS generates a CSPRNG token, stores a fingerprint/metadata, and the RS introspects via RFC 7662 and evaluates `active`/`scope`/`aud`/`iss`/`exp`.
5. Identify constraints: **introspection latency, AS dependency, cache staleness, outages, rate limiting, and data-store consistency**.
6. Distinguish **RFC 7009 revocation** from deleting JWE keys, access token expiration, refresh token rotation, and logout.
7. Analyze JWE key distribution, algorithm/key management, AEAD, multi-service recipients, key rotation, and nested token validation complexity.
8. Compare OAuth 2.0/OIDC architectures: backend/BFF, microservices, mobile/public clients, mTLS/DPoP, opaque access/refresh tokens, and ID tokens.
9. Read examples of HTTP introspection/revocation, Java CSPRNG/token fingerprinting, and Spring Security opaque-token Resource Servers.
10. Build decision matrices, security threat tables, test scenarios, and checklists to choose **opaque vs. JWE** based on concrete requirements rather than slogans like “stateless is better”.

## 2. Naming things accurately: what is a token and what does “opaque” mean?

### 2.1. Opaque token: clients cannot decode useful internal structure

In OAuth 2.0, an **access token is an AS-issued credential** used by the client to call a Resource Server; its specific format may be undefined to the client. **Opaque** means any party handling the token as a credential string **must not rely on internal structure**.

A common design is a **reference token**: the AS generates an unpredictable random string and uses it as a key to look up a server-side token/grant record.

~~~text
Client receives:  8rP3...random...Qm7

AS trusted token store:
  fingerprint(token) -> {
      token_type: "access",
      issuer: "https://login.example.com",
      subject: "user-742",
      client_id: "shop-bff",
      audience: ["orders-api"],
      scope: ["orders:read"],
      expires_at: "...",
      revoked_at: null,
      tenant_ref: "tenant-beta"
  }
~~~

The token value above is **strictly illustrative**, not a real token. An opaque token can be implemented differently under the hood; **opaque does not guarantee every AS performs a database lookup**, yet the **opaque random reference + AS state/introspection** model is the focus of this lesson.

### 2.2. A JWS-signed JWT is not an encrypted token

A compact JWS JWT typically has **three parts**:

~~~text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
~~~

The JWS payload contains claims and is usually **readable** after Base64URL decoding. The signature verifies integrity and signing origin under key trust; it does not hide `sub`, `aud`, `scope`, or email from anyone holding the token.

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-742",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

These claims are illustrative. Being able to **read the payload** does not mean someone can **alter claims** when signatures are valid and the RS verifies properly; still, exposing sensitive data to readers remains a privacy issue. Never try to fix that by pretending Base64URL is “encryption”.

### 2.3. JWE: encrypting token contents

JWE Compact Serialization typically has **five parts**:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

The protected header may declare:

~~~json
{
  "alg": "RSA-OAEP-256",
  "enc": "A256GCM",
  "kid": "orders-recipient-key-2026-11"
}
~~~

- `alg`: **key management** algorithm, such as RSA-OAEP-256 or ECDH-ES.
- `enc`: **authenticated content encryption** algorithm, such as A256GCM.
- `kid`: key selector inside a **trusted recipient key source**, never proving who the issuer is on its own.
- Only parties holding the matching key can decrypt contents per profile.

**JWE alone is not proof that the AS signed the token.** For profiles requiring issuer signatures, protect content provenance using a well-defined model (such as a **nested sign-then-encrypt JWT**) and validate every required layer. Successful decryption never automatically authorizes a request.

### 2.4. Three non-equivalent options

| Property | Opaque reference token | Signed JWT (JWS) | Encrypted JWT / JWE |
|---|---|---|---|
| Does string directly expose claims? | No, if purely a random handle. | Claims readable via Base64URL decode. | Plaintext hidden from anyone lacking decryption key. |
| Must client interpret payload? | No. | Clients should not interpret access tokens; RS reads per contract. | No, except the designated recipient. |
| How does RS obtain authorization metadata? | Authorized AS introspection/lookup. | Validate signature and token claims. | Decrypt, then validate layers/claims per profile. |
| Must RS hold private/symmetric decryption keys? | No, when using introspection over a secure channel. | No with asymmetric signing/public JWKS. | Usually requires decryption capability (local key or decrypt service). |
| Pre-expiry validity checks | AS token state `active` if RS queries/updates; caching introduces lag. | Typically requires denylist/state/events for pre-`exp` revocation. | Still requires state/denylist/events for pre-`exp` revocation. |
| Per-request AS dependency | Present when introspecting live. | Usually absent when JWKS is cached and verified locally. | Usually absent for local decryption, though present with remote KMS decryption. |
| Key management | Random tokens and AS storage; transport/service credentials still need keys. | Issuer signing key + verifier public keys. | Decryption key management/rotation + issuer authenticity if required. |
| Replay risk if leaked | **Yes** while Bearer and active. | **Yes** while Bearer and unexpired. | **Yes** while Bearer and accepted by recipient. |

**Do not pick opaque simply because “it has no dots”.** An opaque token still needs strong entropy, TTLs, audience, scope, and proper authorization checks. A Base64-encoded user ID or short random string **is not a secure credential**.

## 3. First question: what needs to be hidden, and from whom?

### 3.1. When you only need the token string not to expose claims

If a frontend, gateway log, or intermediary might see the access token and has no business reading `sub`, email, address, roles, or tenant, the simplest solution is often **never putting those claims into the token string**.

~~~text
Opaque:
  Client sees random handle only
  RS gets only minimum metadata through trusted AS introspection

JWE:
  Client sees ciphertext
  RS must decrypt or call trusted decryption service
  Then validate provenance and authorization
~~~

With opaque tokens, sensitive claim data moves into the **trusted AS/token store**, governed by a policy returning minimal metadata. With JWE, you take on **cryptographic recipients and key custody**, though you can avoid per-request network introspection when tokens support self-contained validation.

### 3.2. Token confidentiality differs from resource confidentiality

If the order details returned by an API are sensitive, using an opaque access token does not encrypt the **response body**. Conversely, encrypting the token with JWE does not encrypt order tables, API responses, or logs containing order records. TLS, encryption at rest, and application authorization are still separately required.

### 3.3. Privacy is more than choosing an algorithm

Suppose a JWS currently carries a user's email and phone number. Engineering has several options:

1. **Remove unnecessary claims** from the access token.
2. Include only `sub`/internal IDs, minimizing PII.
3. Choose an opaque access token if the token string itself should disclose zero metadata.
4. Use JWE if there is an explicit recipient-level confidentiality requirement with managed key custody.
5. Regardless of format, **never log raw access/refresh tokens**; store and transmit tokens securely.

A JWE hides PII from clients, yet once the RS decrypts it, the application might still dump that PII into logs. **Encryption does not replace data minimization.**

### 3.4. An opaque token is not “encryption without keys”

An opaque random reference does not encrypt user attributes; it **contains no plaintext claims to decrypt**. The real secret is the **random token value itself**. The AS may compute an HMAC/SHA-256 fingerprint for lookup, apply encryption at rest to the token store, and require TLS for introspection. Never conclude an opaque-token system needs no cryptography: it still depends on **CSPRNGs, transport identity, storage protection, and sometimes sender-bound proofs**.

## 4. Why does JWE sometimes solve too much compared to the requirement?

### 4.1. JWE key lifecycle

If the AS sends encrypted JWTs to `orders-api`, you must answer:

- **Which recipient owns the decryption key?** Orders RS itself or a gateway/decryption service?
- Should it use `RSA-OAEP-256`, `ECDH-ES`, or another key-management profile? `A256GCM`/AEAD with proper nonces and tags?
- Through what trusted channel does the AS obtain the RS's public encryption key?
- Does the private decryption key live in KMS/HSM, a keystore, or a container? Is it non-exportable?
- When Orders RS spans **multiple replicas or regions**, how is key material synchronized or decryption routed?
- When K1 rotates to K2, how are unexpired K1 JWEs handled?
- Must the AS sign the JWT before encrypting so the RS can verify **issuer provenance**?
- Is `kid` resolved inside a trusted recipient key set, or could an attacker steer key selection?
- When RS decryption fails, do responses, errors, or logs leak plaintext, key IDs, or oracle signals?
- How is a second RS onboarded to receive tokens without carelessly sharing private keys?

Each question has valid answers, yet together they impose **real system overhead** if the original goal was simply “keep PII out of access tokens”.

### 4.2. Key distribution across multiple Resource Servers

~~~mermaid
flowchart TD
    AS[Authorization Server]
    O[Orders API]
    P[Payments API]
    R[Reports API]
    K1[Orders decryption key K1]
    K2[Payments decryption key K2]
    K3[Reports decryption key K3]
    AS -->|Encrypted token for Orders| O
    AS -->|Encrypted token for Payments| P
    AS -->|Encrypted token for Reports| R
    O --> K1
    P --> K2
    R --> K3
~~~

When using **recipient-specific keys**, you need mechanisms to target the right recipient and enforce audience boundaries. Sharing a **single symmetric decryption key** across multiple RSs lets any key holder decrypt tokens meant for another service whenever traffic or ciphertexts overlap, increasing blast radius. Meanwhile, **multi-recipient JWE** formats and key management add complexity compared to single-recipient compact JWEs.

### 4.3. “Stateless” JWE does not remove the need for revocation

An encrypted JWT carrying a future `exp` will still decrypt and be accepted **after a user account is disabled or consent is withdrawn** unless the RS tracks state changes. **Rotating decryption keys** merely revokes decryption capability globally—it is no substitute for revoking a specific grant.

Revoking an individual JWE ahead of `exp` without disrupting every other token requires state, such as:

- A centralized denylist / `jti` store.
- Short access-token TTLs paired with refresh token revocation.
- Push revocation events with local caches and bounded staleness.
- Backend grant/session status lookups.
- Per-user/per-grant key rotation (usually too complex to adopt by default).

Once **state and network checks** become mandatory anyway, ask whether JWE self-contained claims are truly needed or whether opaque reference tokens are simpler.

### 4.4. Encryption does not prevent token replay

A **Bearer** JWE access token can still be replayed by an attacker while valid. An attacker **never needs to read plaintext** to resend the ciphertext verbatim in an HTTP header:

~~~http
GET /api/orders HTTP/1.1
Host: orders.example.com
Authorization: Bearer <captured-encrypted-token>
~~~

`<captured-encrypted-token>` is a placeholder, not a live credential. Replay defense relies on protecting token storage/logs, TLS, minimal TTLs/audiences/scopes, revocation, and **sender-constrained tokens** (DPoP or mTLS) where the threat model requires them. JWE alone does not bind a token to its sender.

## 5. Opaque reference tokens: trading “RS cryptography” for “AS state checks”

### 5.1. General flow

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant T as Secure Token Store
    participant RS as Orders Resource Server

    C->>AS: Valid OAuth grant / token request
    AS->>AS: Verify client, grant, subject, scope, audience
    AS->>AS: Generate high-entropy random reference token
    AS->>T: Store token fingerprint, grant metadata and expiry
    AS-->>C: Opaque access token
    C->>RS: Authorization Bearer opaque-token
    RS->>AS: Authenticated RFC7662 introspection over TLS
    AS->>T: Resolve fingerprint and current token state
    T-->>AS: active metadata or inactive
    AS-->>RS: active, scope, aud, iss, exp and authorized metadata
    RS->>RS: Validate audience, scope, principal, tenant and object policy
    RS-->>C: Allowed resource or denial
~~~

Instead of holding private JWE decryption keys, the RS authenticates using least-privilege **introspection client credentials or service identity** to query the AS. The token string acts solely as a reference. The AS queries its database, Redis, or grant store to decide `active`.

### 5.2. “One decision point” does not mean “all authorization lives at the AS”

The AS validates token/grant state, issuer, granted scopes, and audience. Even so, **Orders RS** must still verify:

- Is this token meant for `orders-api`?
- Does its scope include `orders:read`?
- Is the principal a user or service identity, and is this endpoint allowed for that principal type?
- Does the user belong to the target tenant?
- Does this order ID belong to or permit access by this user?
- Does any current business policy forbid the request?

Do not offload BOLA/IDOR or tenant ACL checks onto `active=true`; introspection returns metadata, **it never replaces API authorization decisions**.

### 5.3. Server-side data can be updated or revoked

~~~text
accessTokenIndex[tokenFingerprint] = {
  token_type: ACCESS,
  issuer: trustedIssuer,
  subject: user-742,
  client_id: shop-bff,
  audience: orders-api,
  scope: orders:read,
  tenant: tenant-beta,
  issued_at: ...,
  expires_at: ...,
  revoked_at: null,
  grant_ref: internalGrantRef
}

Revoke:
  set revoked_at = now
  introspection returns active=false
~~~

You do not need to re-encrypt or reissue **every other token** just to invalidate one reference. That is a clear advantage when **per-token/per-grant revocation** matters. Still, effective enforcement at the RS depends on **introspection caching, replication lag, and outage policies**.

### 5.4. “No decryption key at the RS” does not mean “zero RS credentials”

The RS must **authenticate to the introspection endpoint**: mTLS, client secret, private_key_jwt, or another trusted service-to-service method per AS profile. Those credentials must be protected, introspection permissions scoped narrowly, and TLS plus logging kept secure. **An RS lacking a JWE decryption key** does not imply introspection can run unauthenticated or open to the public.

## 6. RFC 7662 introspection: the actual contract to verify

### 6.1. Request sent by an authenticated Resource Server

~~~http
POST /oauth2/introspect HTTP/1.1
Host: login.example.com
Authorization: Basic <redacted-rs-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<redacted-opaque-access-token>&token_type_hint=access_token
~~~

This is an illustrative request using redacted placeholders, **never real credentials**. Per RFC 7662, the introspection endpoint typically accepts an HTTP POST with form-encoded `token` and optional `token_type_hint`; the caller must be authenticated and authorized by AS policy. `token_type_hint` is strictly a hint—**never authorization and never blindly trusted by the AS**.

### 6.2. Active response

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "shop-bff",
  "username": "user-742",
  "token_type": "Bearer",
  "exp": 1893456000,
  "iat": 1893452400,
  "sub": "user-742",
  "aud": ["orders-api"],
  "iss": "https://login.example.com"
}
~~~

RFC 7662 defines `active` alongside optional metadata fields; **not every AS returns every field**. The RS must verify required contract conditions: `active` true, expected issuer, audience, scope, and lifetime where profiled. If the AS omits a field required by the RS for security decisions, **fail closed or update the contract**—never invent safe defaults.

### 6.3. Inactive response

~~~json
{
  "active": false
}
~~~

The AS may return `active=false` for tokens that do not exist, have expired, were revoked, or are disallowed from introspection by policy. **Never disclose user, tenant, or inactivity reasons to unauthorized callers.** The RS treats `active=false` as an invalid token, never branching access decisions on “revoked vs. unknown”.

### 6.4. HTTP 200 does not mean the token is active

An introspection response with HTTP status **200 OK** and body `{"active":false}` still indicates an **unacceptable** token. Parse the body and enforce `active===true`. Never write:

~~~text
if (introspectionHttpStatus == 200) {
    acceptBearerToken();  // WRONG
}
~~~

Similarly, HTTP timeouts or 401/403/5xx responses from introspection must never be interpreted as `active=true`. Separate **service faults** from **inactive tokens** in logs and metrics, yet **never let a request through** without verified policy proof.

### 6.5. Return only the metadata needed by the RS

If `orders-api` needs only `sub`, `aud`, `scope`, `exp`, and a tenant reference, the AS should omit PII such as street addresses or phone numbers, as well as unrelated scopes. Introspection metadata is **potentially sensitive** and must be disclosed only to authenticated, authorized RS callers under strict audience/tenant policies.

### 6.6. Never treat introspection as a public token validator

An unauthenticated or unthrottled introspection endpoint easily becomes a **token enumeration/probing oracle**, credential brute-forcing tool, and DoS target. Enforce:

- TLS and caller authentication with dedicated key/secret lifecycles.
- Resource-level authorization restricting which token metadata a caller may inspect.
- Rate limiting, throttling, and strict request size constraints.
- Response minimization, especially for inactive tokens.
- Auditing of `introspection_active`/`inactive`/`failed` via **fingerprints/internal refs**, never raw tokens.
- Never caching user-bearing responses on shared public CDNs or proxies.

## 7. RFC 7009 revocation: one place to stop a token by state

### 7.1. Revocation request

~~~http
POST /oauth2/revoke HTTP/1.1
Host: login.example.com
Authorization: Basic <redacted-authorized-client-credential>
Content-Type: application/x-www-form-urlencoded

token=<redacted-token>&token_type_hint=access_token
~~~

Under RFC 7009, the revocation endpoint requires **client authentication when applicable** and verifies client ownership/authorization per spec; success typically returns HTTP **200** even when the token was already invalid or nonexistent, preventing token-existence probing. **HTTP 200 does not prove the token had previously been active.**

### 7.2. Effect on opaque access tokens

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant T as Token Store
    participant RS as Resource Server
    C->>AS: RFC7009 revoke opaque access token
    AS->>T: Mark token/grant state revoked atomically
    AS-->>C: HTTP 200 under revocation rules
    RS->>AS: Next authenticated introspection
    AS->>T: Look up fingerprint and active state
    T-->>AS: Revoked
    AS-->>RS: active false
    RS-->>C: Reject further use
~~~

Without positive caching at the RS and with consistent state reads, the RS observes revocation on the **very next request**. Across multiple regions, replicated stores, and caches, however, **propagation lag** occurs. Never promise “absolute instantaneous revocation” merely because tokens are opaque.

### 7.3. Refresh tokens and access tokens must remain distinct

- **Access tokens** authorize RS API calls and are typically short-lived.
- **Refresh tokens** are presented to the AS token endpoint to obtain new access tokens under a grant; never send refresh tokens to an RS.
- Revoking a refresh token may affect grants and related tokens depending on AS policy and RFC 7009 semantics; never assume every AS immediately revokes all associated access tokens.
- Refresh-family rotation and reuse detection are a **distinct state machine**; opaque access tokens do not automatically imply refresh rotation.
- Clearing a BFF session cookie, revoking a refresh family, and revoking an access token are **separate actions**.

### 7.4. JWE still needs an equivalent revocation mechanism

An issued JWE access token that still decrypts under key/trust policy will still be accepted after its grant is revoked unless the RS checks state. Revoking an individual JWE without invalidating an entire recipient key requires adding a denylist/state/event mechanism or relying on extremely short TTLs. Once centralized state is already required, the operational advantage of opaque tokens often becomes clear.

## 8. The opaque trade-off: introspection caching and the revocation window

### 8.1. Why is caching needed?

If `orders-api` handles 20,000 requests/second and queries AS introspection on every request, the AS and token store absorb all those lookups alongside added network latency, dependency exposure, and cost. Many architectures therefore cache **positive introspection results** at the RS or a trusted gateway.

~~~text
First request with token T:
  RS -> AS authenticated introspection
  AS -> active=true, exp, aud, scope, sub
  RS -> cache approved metadata with bounded TTL

Next request using T:
  RS -> cache lookup
  RS -> if cache valid, enforce audience/scope/object policy
~~~

**Caching does not replace authorization**: every request must still enforce resource permissions, tenant/object ownership, and sender binding where applicable.

### 8.2. TTL and revocation visibility

A design-level upper bound:

\[
T_{\mathrm{cache}}\leq\min(T_{\mathrm{configured}},T_{\mathrm{remainingTokenLifetime}},T_{\mathrm{riskLimit}})
\]

For instance, if 120 seconds remain on the token, configured positive-cache TTL is 15 seconds, and the revocation visibility target is 20 seconds, caching may be capped at **15 seconds or less**. Even then, **a 15-second TTL does not automatically guarantee a 20-second SLA** if token-store replication lag, clock skew, multi-tier caches, in-flight requests, or message-bus delays add up. Measure **end-to-end revoke-to-deny latency**.

Never slide/extend TTL indefinitely “from last cache hit”. Cached metadata must never remain valid past `exp`, and cache keys must include the appropriate issuer, RS, and token identity context.

### 8.3. Why revocation is not strictly instantaneous

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    participant ST as Token Store
    C->>RS: Request with token T
    RS->>AS: Introspect T
    AS->>ST: Read token state
    AS-->>RS: active true
    RS->>RS: Cache active metadata for short TTL
    C->>AS: Revoke T
    AS->>ST: Set revoked state
    AS-->>C: Revocation acknowledged
    C->>RS: Reuse T before cache expiry
    RS->>RS: May still see cached active metadata
    RS->>AS: Re-introspect after TTL or invalidation
    AS-->>RS: active false
    RS-->>C: Reject
~~~

High-risk APIs may demand shorter cache TTLs, push invalidation, online permission checks, or fresh introspection on every sensitive operation. A low-sensitivity read API may tolerate a wider window. **Never apply the same cache TTL to every scope.**

### 8.4. Negative caching, token guessing, and log leaks

Short-lived caching of `active=false` can curb repeat lookups, yet attackers must not be able to flood the cache with millions of random strings. Avoid:

- Keying caches with raw bearer tokens that might surface in dumps or logs.
- Putting token strings into high-cardinality metrics or traces.
- Long negative caching of `active=false` when issuance/replication races occur.
- Returning distinct unknown/revoked/expired details or PII to unauthorized callers.
- Turning `active=false` into `active=true` on introspection timeouts.

Where negative caching is needed, key by token fingerprint with strict capacity bounds, short TTLs, rate limits, and issuer/RS namespacing.

### 8.5. Push invalidation does not exempt distributed-systems engineering

The AS can publish `TOKEN_REVOKED` events to RSs or gateways to purge positive caches. Yet message delivery, event authentication, duplicates/reordering, subscriber downtime, and replication consistency become critical operational dependencies. **Push invalidation does not eliminate state**; when events drop, bounded TTLs or online checks are still required to cap stale acceptance.

## 9. Introspection outages: availability is a real cost

### 9.1. Classifying outage conditions

| Condition | Observation | Safe behavior |
|---|---|---|
| Inactive token | HTTP 200, `{"active":false}`. | Reject token. |
| Introspection auth error | HTTP 401/403 from AS against RS credential. | Do not trust token; fix caller authentication. |
| AS timeout or 5xx | No fresh trusted metadata. | Fail closed or use approved bounded cache; never assume active. |
| Valid cached active entry | Verified entry within bounded window. | May proceed per policy; still verify `exp`/`aud`/`scope`/binding. |
| Expired cache and unreachable AS | No valid current evidence. | Fail closed on protected resources; return no protected data. |
| AS signer KMS failure | New token issuance may fail. | Introspection can continue working if token-state service is independent. |

Never write `if AS down then allow all bearer tokens`. Achieve high availability through **AS introspection HA, token-store replication, and capacity engineering**, never by skipping authentication.

### 9.2. Both self-contained and reference tokens have dependencies

~~~text
Signed/encrypted self-contained JWT:
  May be verified/decrypted locally with cached trusted keys.
  Early revocation may require state or events.
  Remote KMS decryption reintroduces dependency.

Opaque reference token:
  Central AS state can reflect revocation.
  Live introspection adds network and AS availability dependency.
  Bounded cache reduces traffic but increases stale-state window.
~~~

Never claim JWE is always “offline” if decryption relies on a remote KMS. Conversely, never claim opaque always “hits the DB on every request” when policy-compliant caching is in place.

### 9.3. Reliability patterns

- Short timeouts aligned with P99 introspection latency.
- Bounded retries with jitter, avoiding retry storms.
- Circuit breakers and bulkheads shielding AS and token stores.
- Rate limits on token probes plus strict header/body size caps.
- Metrics for cache hit/miss/TTL and AS introspection failure classes.
- Token-store persistence, replication, and DR ensuring failovers never “resurrect” revoked tokens.
- Explicit outage behavior: when a token cannot be verified, **never fail open**.

An open circuit breaker must never bypass introspection to accept tokens. Return 401 `invalid_token` per the Bearer contract when credentials are known invalid; when a dependency outage prevents verification, returning 503 Service Unavailable may fit the gateway contract, while **never returning 200 protected data**.

### 9.4. High availability is more than adding AS replicas

Token state requires consistent revocation writes, expiry enforcement independent of background cleanup jobs, careful replication and clock management, and tested backup restores. Failovers must never revert a revoked token back to `active=true` from a stale replica. Measure revoke-to-deny across failovers, regional outages, cache expirations, and invalid-token floods.

## 10. Requirements that typically make opaque tokens simpler than JWE

### 10.1. Rapid per-token or per-grant revocation

Examples:

- An admin locks an account, and access tokens must be blocked within seconds.
- A user revokes client consent, stopping continued use of existing tokens.
- A device is reported stolen, requiring revocation of a specific session/token.
- Refresh token reuse is detected, triggering grant/related-token revocation per policy.
- Scopes/grants narrow and RSs must reflect changes quickly.

When centralized state is already mandatory, **opaque reference + introspection** is often simpler than JWE plus a denylist/`jti` store and key rotation machinery. Still, factor introspection cache and replication lag into the SLA.

### 10.2. Few Resource Servers within one trust domain

~~~mermaid
flowchart LR
    BFF[Shop BFF]
    O[Orders API]
    P[Payments API]
    AS[Authorization Server with Token Store]
    BFF -->|Audience-scoped opaque access token| O
    BFF -->|Different audience-scoped access token| P
    O -->|Authenticated introspection| AS
    P -->|Authenticated introspection| AS
~~~

With a handful of internal APIs, an existing introspection endpoint, and moderate traffic, maintaining a token record typically introduces fewer moving parts than distributing JWE decryption keys to each API. Every RS must still validate `aud`, `scope`, and tenant/object permissions—never issue one broad-audience token just to save token minting calls.

### 10.3. Metadata frequently evolves with grants and consent

If applications need to observe grant revocations, tenant membership shifts, or client permission updates, server-side state checks help. However, **never silently upgrade an existing token's scopes by mutating stored metadata without a valid grant**. Enforce policy clearly: revoke and reissue tokens, cap scopes to consent, and invalidate caches.

### 10.4. Keeping PII out of client-visible tokens

A properly designed opaque reference reveals no email, roles, or tenant inside the token string. The AS supplies minimal metadata solely to authenticated RSs. Note that this does not stop XSS or malware from stealing a raw bearer token; where suitable, keep **access and refresh tokens server-side in a BFF** while browsers hold only an `HttpOnly`/`Secure`/`SameSite` session cookie with CSRF defenses.

### 10.5. AS already operates a token/grant store

If the AS already persists refresh families, OAuth grants, sessions, and consent records, adding an access-token reference index can be simpler than operating a full JWE encryption/decryption key lifecycle. In return, measure storage load, indexes, TTL cleanup, cache coherence, and HA. Simply “having a database” does not automatically prove introspection meets P99 latency targets.

## 11. When JWE has a clear justification

### 11.1. Recipients must read confidential claims offline

A recipient holding a secure decryption key that must validate self-contained claims without reaching the AS can use JWE under an appropriate profile. Real-time revocation will be constrained, requiring short lifetimes, key-compromise runbooks, and explicit issuer/provenance verification.

### 11.2. Per-recipient or contractual confidentiality

When a token or message traverses intermediaries yet only a designated recipient may read the plaintext, **object-level JWE encryption** may be warranted. Opaque references require recipients to query the AS for metadata; when no trusted introspection channel exists or contracts disallow it, opaque cannot substitute for JWE.

### 11.3. Partners requiring encrypted ID tokens or UserInfo

OIDC and certain regulated sectors define specific encryption profiles. You cannot unilaterally replace an encrypted ID token or UserInfo JWT with an opaque access token when the counterparty protocol expects JWE. Implement compliant `alg`/`enc`, recipient keys, issuer signatures, and token-purpose checks.

### 11.4. One-way or asynchronous processing

If a recipient processes assertions hours later when introspection is unavailable, JWE can fit well. Note that not every encrypted application message needs to masquerade as an OAuth bearer access token; dedicated message-encryption formats can be cleaner.

### 11.5. High throughput, minimal claims, no real-time revocation required

In that scenario, a **minimal-claims JWS JWT** can be simpler than both opaque tokens and JWEs: the RS verifies locally against cached trusted public JWKS without per-request decryption or network introspection. **Do not treat opaque vs. encrypted JWT as a binary world.**

### 11.6. Context comparison table

| Context | Preferred candidate to evaluate | Factors to measure |
|---|---|---|
| Internal APIs, AS available, fast revocation needed | Opaque + introspection | P99 lookup, AS HA, cache/revocation lag. |
| Only need claims hidden from token string | Opaque + data minimization | Metadata minimization, issuer/RS trust. |
| Multiple RSs with isolated audiences | Per-audience opaque or per-audience signed JWT | Issuance policy, audience isolation. |
| Offline recipient needing confidential claims | Profiled JWE | Key custody, expiry, issuer validation, offline revocation. |
| Compliance mandates encrypted ID tokens | JWE/OIDC | Key distribution, algorithm registration, nested validation. |
| Very high traffic, minimal PII, short TTL | Minimal JWS | Local verification, token theft and revocation policy. |
| Instant revocation on high-risk actions | Online state/authorization regardless of token format | End-to-end SLA, caches, consistency. |
| Stolen access token threat | TLS/storage protection + DPoP/mTLS where suitable | Bearer replay tests, client key binding. |

## 12. Decision tree: do not encrypt “just to feel secure”

### 12.1. Ordered architectural questions

~~~mermaid
flowchart TD
    A[Why encrypt this OAuth token?] --> B{Must recipient read claims offline?}
    B -->|Yes| C{Ready for decryption key custody and issuer validation?}
    C -->|Yes| D[Evaluate JWE profile]
    C -->|No| E[Revisit requirements and deployment]
    B -->|No| F{Need hidden claims or centralized revocation?}
    F -->|Yes| G{Reliable AS introspection and token store?}
    G -->|Yes| H[Evaluate opaque reference access token]
    G -->|No| I[Engineer HA, latency and security SLA first]
    F -->|No| J[Evaluate minimal claims signed JWT JWS]
    D --> K[Always check aud, issuer, time, scope, replay]
    H --> K
    J --> K
~~~

This is an architectural discussion heuristic, **not** a substitute for a formal design review. If a system simultaneously demands offline confidentiality and instantaneous revocation, clarify SLAs early because offline validation and real-time revocation conflict.

### 12.2. Requirements must be measurable

| Criterion | Question | How to verify |
|---|---|---|
| Confidentiality | Who must not read claims? Are those claims even needed in the token? | Data-flow review, PII audit, Base64URL/decryption checks. |
| Issuer provenance | Which issuer/keys or introspection endpoint does RS trust? | Wrong-issuer / wrong-key-source tests. |
| Authorization | Where are `aud`, `scope`, tenant, and object policies enforced? | BOLA/IDOR and cross-audience tests. |
| Revocation | What is the maximum time after revocation before every RS denies? | End-to-end revoke-to-deny measurements across caches/failover. |
| Availability | How does verification behave if AS/Redis/KMS goes down? | Dependency outage drills, HA, bounded caches. |
| Latency | What is the P95/P99 token verification budget? | Cache hit/miss, network, and crypto benchmarks. |
| Key custody | Who holds private decryption keys or `Decrypt` rights? | KMS/Secret Manager IAM audits and non-exportability checks. |
| Interoperability | Which format do OIDC/clients/partners require? | Contract and conformance tests. |
| Replay | Can a stolen token string be reused? | TLS/storage and DPoP/mTLS proof tests. |

### 12.3. Do not choose based on the “stateless” slogan

Self-contained JWE/JWS tokens allow local cryptographic verification, yet **grants, consent, signing/decryption key states, revocation, and sessions** remain stateful across the architecture. Opaque references bring token state onto the online verification path while sharply reducing private decryption-key distribution complexity. Compare **total operational and security cost**, not just database query count.

## 13. Authorization Server: issuing opaque tokens safely

### 13.1. Generating reference credentials with CSPRNG

~~~text
randomBytes = CSPRNG(32 bytes)
opaqueToken = BASE64URL_NO_PADDING(randomBytes)
fingerprint = SHA256(UTF8(opaqueToken))

store(fingerprint, approvedTokenMetadata)
send opaqueToken only to authorized client over TLS
~~~

32 random bytes yield 256 bits of entropy when drawn from a sound CSPRNG. Never generate bearer reference tokens from Base64(user ID), auto-incrementing integers, timestamp+clientId, `Math.random()`, or `java.util.Random`.

### 13.2. Store fingerprints rather than raw tokens where appropriate

Illustrative PostgreSQL schema:

~~~sql
CREATE TABLE oauth_access_token (
    token_hash BYTEA PRIMARY KEY,
    issuer TEXT NOT NULL,
    subject_ref TEXT NOT NULL,
    client_id TEXT NOT NULL,
    audience TEXT NOT NULL,
    scopes TEXT NOT NULL,
    tenant_ref TEXT,
    grant_ref TEXT NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ
);

CREATE INDEX idx_token_grant ON oauth_access_token(grant_ref);
CREATE INDEX idx_token_expiry ON oauth_access_token(expires_at);
~~~

This schema is intentionally minimal: production systems may need audience arrays, sender bindings, token purpose, grant families, unique indexes, transaction isolation, auditing, and partitioning/TTL cleanup. With **high-entropy tokens**, a SHA-256 fingerprint can suit lookup under the threat model; consider keyed HMAC-SHA-256 with a server-only key to further curb correlation across token-store dumps in certain contexts. **Token lookup hashing differs from password hashing**: passwords require dedicated slow KDFs and salts.

### 13.3. Persist only metadata approved by grant policy

The token record must bind to an **authenticated/registered client ID, properly typed subject/service principal, approved audience/scope, issuer, token type, issue/expiry times, tenant/grant refs, revocation state, and confirmation key where applicable**.

A random token does not prevent scope escalation: if the AS stores `scope=admin` beyond the approved grant, introspection will happily return invalid privileges alongside `active=true`. **The AS must validate client, grant, consent, subject, scope, and resource prior to issuance.**

### 13.4. Server-side active predicate

~~~text
fingerprint = hash(receivedToken)
record = tokenStore.lookup(issuerNamespace, fingerprint)

isActive =
    record exists
    AND record.type == ACCESS
    AND record.revokedAt == null
    AND now < record.expiresAt
    AND now >= record.notBefore when applicable
    AND grant state permits use

if not isActive:
    return {"active": false}

return minimum metadata allowed for authenticated RS
~~~

Never look up a record by request-supplied `sub`/`client_id` and mistake that for token possession. Expiry must still be checked even if background cleanup jobs have not yet purged expired rows; namespacing and caller-authorized introspection prevent cross-issuer confusion and leakage.

### 13.5. Storage backends

| Backend | Strengths | Operational risks |
|---|---|---|
| SQL | Clear transactional/grant audits, durability, queries. | P99 lookup latency, index pressure, replica/lock contention. |
| Redis | Low-latency reference lookups and native TTLs. | Persistence/eviction, replication lag, failovers resurrecting revoked state. |
| DB + Redis cache | Durable source of truth with high read throughput. | Cache invalidation, stampedes, race/consistency gaps. |
| Provider-managed token store | Less custom code. | Verify exact introspection/revocation semantics and scaling limits. |

**Switching from JWE to opaque does not automatically make the system highly available or fast.** Run load tests and recovery drills matching actual RS request volumes.

## 14. Java 17: generating opaque tokens and token fingerprints

### 14.1. CSPRNG and Base64URL

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenFactory {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int TOKEN_BYTES = 32;

    private OpaqueTokenFactory() {}

    public static IssuedReference generate() throws Exception {
        byte[] secretBytes = new byte[TOKEN_BYTES];
        RNG.nextBytes(secretBytes);

        String token = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(secretBytes);

        byte[] fingerprint = MessageDigest
            .getInstance("SHA-256")
            .digest(token.getBytes(StandardCharsets.US_ASCII));

        return new IssuedReference(token, fingerprint);
    }

    public record IssuedReference(
        String token,
        byte[] fingerprint
    ) {}
}
~~~

### 14.2. Security boundaries of this example

- `generate()` creates only a reference credential; it does **not** validate OAuth grants/clients/scopes/audiences or persist to a token store.
- Wrap persistence in a database transaction ensuring metadata is durably written before issuing the token, with uniqueness/collision handling.
- **Never log `token`** or retain it in plaintext at the RS/AS unnecessarily. Java `String` instances cannot be wiped; limit lifetimes/copies and protect heap dumps.
- `fingerprint` is strictly a lookup index—it is neither a JWS signature nor a JWE ciphertext.
- This example targets Java 17; maintained AS frameworks often supply vetted token generators that should be preferred where appropriate.

### 14.3. Distinguish keys from credentials

~~~text
CSPRNG 32-byte string -> opaque bearer credential
SHA256(token)         -> token-store lookup fingerprint
HMAC(serverKey, token)-> optional keyed fingerprint scheme
AS signing private K  -> JWS issuer signing
JWE recipient key     -> decrypt encrypted token in JWE profile
~~~

Never reuse key material casually across HMAC fingerprinting, HS256 JWT signing, AES encryption, and client authentication. Each purpose requires isolated key usage, rotation, and IAM controls.

### 14.4. A refresh token is not just a longer-lived access token

Refresh tokens are likewise commonly opaque random credentials, yet they are **used exclusively at the AS token endpoint** per grant and require refresh-family rotation, reuse detection, and client binding. Never pass refresh tokens to an RS merely because both look like random strings. Rotating the AS JWT signing key does not automatically revoke active refresh families.

## 15. Spring Security Resource Server: opaque-token introspection

### 15.1. Illustrative Spring Boot 3 / Spring Security 6 configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://login.example.com/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: REPLACE_FROM_SECRET_MANAGER
~~~

`client-secret` here is a **placeholder**, not a live credential. In production, inject secrets securely or use workload identity / mTLS per the AS profile, configuring TLS, timeouts, and credential rotation. Never commit client secrets to source control, container images, or logs. This is a common pattern; verify exact Spring versions and client-authentication support during implementation.

### 15.2. SecurityFilterChain with scope enforcement

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersResourceServerConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

`hasAuthority("SCOPE_orders:read")` depends on how your provider/framework maps introspected scopes into authorities. **Scope checks alone cannot enforce object ownership.** Likewise, service-principal tokens must not inadvertently pass user-only identity rules.

### 15.3. Checking issuer, audience, and token purpose

Configuring an introspection URI alone does not guarantee custom contract enforcement for `aud`, `iss`, `exp`, principal type, tenant, or DPoP/mTLS binding. Wrap `OpaqueTokenIntrospector` or apply a policy adapter enforcing conceptual checks:

~~~text
if active != true: REJECT
if issuer != trustedIssuer: REJECT
if audiences exclude expectedResource: REJECT
if tokenType != access-token: REJECT
if required expiry missing or expired: REJECT
if required scope missing: FORBID
if sender-constrained proof invalid: REJECT
if tenant/object unauthorized: FORBID
else: ALLOW
~~~

Never trust claims taken from unverified HTTP headers. If the AS omits a field required by RS policy, **update the introspection contract or fail closed**, never defaulting to allow.

### 15.4. Illustrative Java policy helper

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class OrdersTokenPolicy {
    private static final String ISSUER = "https://login.example.com";
    private static final String RESOURCE = "orders-api";

    public record Metadata(
        boolean active,
        String issuer,
        Set<String> audiences,
        Set<String> scopes,
        Instant expiresAt,
        boolean isAccessToken
    ) {}

    public static boolean permitsRead(Metadata t, Clock clock) {
        Objects.requireNonNull(t);
        Objects.requireNonNull(clock);
        return t.active()
            && t.isAccessToken()
            && ISSUER.equals(t.issuer())
            && t.audiences() != null
            && t.audiences().contains(RESOURCE)
            && t.scopes() != null
            && t.scopes().contains("orders:read")
            && t.expiresAt() != null
            && t.expiresAt().isAfter(clock.instant());
    }
}
~~~

`Metadata` must be populated strictly from a **trusted introspection response**; this helper performs no HTTP calls, tenant/object ACL checks, or DPoP/mTLS verification. Production Spring adapters must test `aud` as string vs. array, space-delimited `scope`, `exp` Unix timestamps, missing claims, and clock skew.

### 15.5. Distinguishing 401, 403, and outages

- Inactive/expired token → authentication failure, typically Bearer 401/`invalid_token`.
- Active token lacking scope → authorization failure, typically 403/`insufficient_scope` per contract.
- Valid token for wrong tenant/object → business authorization denial.
- AS introspection timeout/5xx → dependency failure; **never admit the token**; return 503 if specified by contract.
- Bad RS introspection client credentials (AS 401/403) → service-identity misconfiguration, not proof the user's token is invalid.
- HTTP 200 introspection **does not imply active**; always inspect the body.

## 16. An active token can still target the wrong tenant or object

### 16.1. BOLA/IDOR with opaque tokens

~~~text
GET /api/orders/123
Authorization: Bearer <opaque-token>

AS introspection:
  active=true
  sub=user-742
  aud=orders-api
  scope=orders:read
  tenant=tenant-beta

Order 123:
  tenant=tenant-anpha
  owner=user-999
~~~

If Orders checks only `active` and scope, **BOLA/IDOR** vulnerabilities follow. Opaque tokens do not replace authorization at the business and data layers.

### 16.2. Illustrative SQL guard

~~~sql
SELECT id, tenant_id, owner_user_id, total_amount
FROM orders
WHERE id = :orderId
  AND tenant_id = :trustedTenantId
  AND owner_user_id = :authenticatedUserId;
~~~

This illustrates an owner-only policy; production systems may use team/role ACLs. Both `trustedTenantId` and `authenticatedUserId` must derive from the verified principal/current policy, **never from query parameters or self-asserted `X-User-Id` headers**.

### 16.3. Client Credentials do not prove user consent

A `client_credentials` token represents a service principal. A `GET /me` endpoint requiring a user principal must reject service-only access tokens even when introspection returns `active=true`. Never treat `client_id` or `sub` blindly as evidence of user presence or MFA.

### 16.4. Four policy layers

~~~text
Credential validity  -> trusted AS introspection
Coarse API privileges -> verified scope/audience and client type
Current tenant roles -> tenant authorization service / DB
Object ownership     -> Orders service / DB
Sender binding       -> DPoP or mTLS proof when required
~~~

Each layer can be cached independently with its own TTL and consistency trade-offs. **An opaque reference does not automatically update permissions on individual orders** when role memberships change.

## 17. Replay remains possible with both opaque tokens and JWE

### 17.1. Attackers do not need to read claims

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Legitimate Client
    participant X as Attacker
    participant RS as Resource Server
    participant AS as Authorization Server
    U->>RS: Valid Bearer opaque token T
    X->>X: Copies T from unsafe storage/log
    X->>RS: Replays T unchanged
    RS->>AS: Authenticated introspection T
    AS-->>RS: active true
    RS-->>X: May return data absent binding/other policy
~~~

An opaque token is still a credential even though its string exposes no claims. Likewise, a JWE bearer token can be replayed: an attacker resends the exact ciphertext **without needing to decrypt it**.

### 17.2. Layers of token-theft defense

- TLS and trusted proxy termination; never log `Authorization`, URLs with tokens, or cookies.
- Browser BFF keeping tokens server-side behind `HttpOnly`/`Secure`/`SameSite` session cookies with CSRF protections.
- Short token TTLs with minimal scope and audience.
- Refresh-token family rotation, reuse detection, and revocation.
- DPoP or mTLS sender constraints where supported by AS, RS, and client.
- Rate limiting, anomaly detection, and auditing free of raw credentials.
- Never mistake encryption for binding a token to its legitimate sender.

### 17.3. DPoP-bound opaque tokens

The AS can bind an access token to the client's public-key thumbprint. The RS must:

1. Introspect the token and obtain trusted confirmation metadata.
2. Verify the DPoP proof JWT signature and public key per profile.
3. Validate `htu`/`htm`/`iat`/`jti`/nonce as required.
4. Validate `ath`, binding the proof to the presented access token.
5. Match the proof's key thumbprint against the token's `cnf.jkt`.
6. Enforce replay freshness/caching appropriately.

`active=true` is insufficient for sender-constrained tokens. Note that compromise of **both the token and the holder's private key** remains a risk to defend against.

### 17.4. mTLS certificate-bound opaque tokens

Under RFC 8705, an access token can carry a `cnf.x5t#S256` binding. The RS must validate the actual TLS client certificate against that metadata; never trust `X-Client-Cert` from public HTTP requests unless gateway identity propagation is strictly protected.

### 17.5. Logout differs from revocation

When a BFF deletes a session cookie, refresh and access tokens at the AS are not revoked unless explicitly coordinated. To invalidate a leaked token or device session, explicitly connect logout flows, RFC 7009 revocation, refresh-family invalidation, and cache expiration lags.

## 18. Standards-compliant JWE still demands validation and key lifecycles

### 18.1. Decryption does not replace issuer verification

An AEAD JWE conceals its payload from parties lacking the key. However, **successful decryption does not guarantee the AS issued the token** in every trust model—especially if multiple parties share a symmetric encryption key. Where issuer authentication is required, sign a JWS first and encrypt it into a nested JWE:

~~~text
Recipient validates:
  trusted recipient key and JWE alg/enc
  decrypt and AEAD authenticate
  if nested signed JWT: verify trusted issuer JWS signature
  check iss, aud, exp, nbf, type, scope
  check tenant/object authorization
  check revocation/state/sender proof as required
~~~

Never decrypt and trust `role=admin` without checking issuer, audience, and current permissions.

### 18.2. Decryption key rotation differs from revoking one credential

If Orders rotates decryption key K1→K2:

- The AS must encrypt new tokens to K2's trusted public recipient key.
- The RS may temporarily retain K1 decryption for older JWEs during a bounded transition.
- When private K1 is compromised, retaining K1 can be dangerous depending on the encryption/provenance profile.
- You cannot revoke a single user or grant merely by swapping shared key K1 without impacting other tokens.
- Multi-recipient JWE and key distribution become complex as the number of RSs scales.

Opaque references store per-credential state for granular revocation, **in exchange for** lookup latency and AS availability dependency.

### 18.3. Decryption key custody does not remove operational auditing

An RS decrypting JWEs may store private keys in KMS/HSM or a protected keystore; teams must govern IAM, `Decrypt` permissions, rotation/backup/DR, rate limits, algorithm/profile controls, environments, and side-channel/log exposure. With opaque introspection, the RS holds caller credentials to query the AS instead of JWE decryption keys. That is a **shift in trust model**, not an elimination of secrets.

### 18.4. Data minimization before encryption

If the AS stuffs excessive PII into a JWE “because it's encrypted”, the RS still decrypts it and may log or re-serialize sensitive fields. Always consider **stripping unneeded claims**, using opaque tokens with minimal metadata, or issuing compact signed JWSs before opting for JWE.

## 19. Four architectural examples: when opaque is simpler and when it is not

### 19.1. BFF and APIs in the same organization

~~~mermaid
flowchart LR
    BR[Browser] -->|Secure session cookie| BFF[Shop BFF]
    BFF -->|OAuth token/refresh grant| AS[Authorization Server]
    AS --> TS[Token and grant state store]
    BFF -->|Opaque access token aud orders| ORD[Orders API]
    ORD -->|Authenticated introspection| AS
~~~

Here the browser never needs to see access or refresh tokens if the BFF manages them server-side. Opaque access tokens expose no claims; Orders introspects against the AS and enforces object ACLs. Benefits include clear AS revocation state and no JWE decryption keys in APIs. Trade-offs include making **AS introspection and the BFF session store** highly available with protected credentials. `HttpOnly`/`Secure`/`SameSite` cookies, CSRF/session-fixation defenses, and XSS protections remain mandatory.

### 19.2. Internal microservices with multiple audiences

~~~text
Token A: opaque access token, audience=orders-api, scope=orders:read
Token B: opaque access token, audience=payments-api, scope=payments:write

Orders -> validate Token A and its audience
Payments -> validate Token B and its audience
~~~

Never forward Orders' Token A to Payments expecting Payments to treat `active=true` as enough. **Cross-audience token forwarding remains a security failure** regardless of format. If one API must call another on the user's behalf, obtain a properly audience-scoped token from the AS or use **RFC 8693 token exchange** where the architecture/profile supports it.

### 19.3. External partner Resource Servers

If an external partner cannot maintain a secure introspection channel to your AS, short-lived JWS-signed JWTs or contractually profiled JWEs may fit better. If a partner does use introspection, establish:

- Dedicated authenticated client/service identity and permissions for the partner.
- Audience-scoped metadata: never return extraneous tenant/user PII.
- TLS, network/availability SLAs, and rate limiting.
- Explicit contracts for response fields, cache TTLs, error categories, and migrations.
- Revocation/compromise notification procedures and redacted logging.
- Data residency and privacy controls aligned with organizational and regulatory rules.

A partner contract mandating **profiled encrypted JWTs** cannot simply be switched to opaque tokens solely because internal teams find opaque easier.

### 19.4. Offline devices or one-way processing

If a recipient processes tokens for hours **with no AS connectivity**, online opaque introspection may be infeasible. Locally validated self-contained JWE/JWS tokens can be a viable option, bearing in mind **real-time revocation cannot be guaranteed offline**. Enforce key/issuer pinning, short TTLs, periodic revocation updates, compromise plans, and keep highly sensitive data off devices vulnerable to physical loss.

### 19.5. Public clients / mobile apps

Mobile apps and SPAs cannot safeguard a client secret like confidential backends. Opaque access tokens keep claims unreadable in client strings, yet **do not protect against compromised app storage**. Use Authorization Code + PKCE, appropriate lifetimes, OS secure storage or WebCrypto where applicable, and DPoP if supported. Never embed RS introspection client secrets inside a mobile app or SPA so the client can call introspection itself; introspection belongs to AS-authorized confidential callers.

## 20. Operating opaque reference tokens takes more than “adding a DB table”

### 20.1. Capacity planning

Introspection typically introduces an internal RPC and at least one state lookup. Measure:

- External request rate per RS, region, and client.
- Cache hit/miss ratios and TTLs by risk class.
- P50/P95/P99 AS introspection latency.
- Primary vs. replica read patterns and write/replication lag.
- Token revocation write throughput and end-to-end propagation time.
- Redis/DB CPU, memory, network, and connection pool saturation.
- Unknown/inactive token probe rates and rate-limiting behavior.
- Circuit breakers, retry volume, and cache stampedes during AS recovery.

Never assume a token store is fast enough simply because hash lookups have O(1) average complexity or fast indexes; networking, connection pooling, replication, locking, and TLS handshakes often dominate P99 latency.

### 20.2. An outage sequence that must be tested

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders API
    participant AS as Introspection Service
    participant ST as Token Store
    C->>RS: Request token T
    RS->>AS: Introspect
    AS->>ST: Read token state
    ST--xAS: Timeout
    AS--xRS: 5xx or timeout
    Note over RS: No trusted active response
    RS-->>C: Protected resource is not returned
~~~

Teams may return 503 rather than 401 to reflect an AS dependency outage. Still, **a service error is never equivalent to accepting a token**. Any fallback to prior cached active entries during an outage must obey expiry and approved bounded-cache policy.

### 20.3. Multi-region revocation

If AS region A writes `revoked_at` to the primary DB while RS region B introspects against a lagging replica, RS B can continue seeing stale `active=true`. Mitigations include strong reads for revocation-sensitive endpoints, event invalidation, tight caches, or live online checks on high-risk actions. What matters is **setting explicit SLA targets and measuring them**, never claiming “opaque revocation is instant”.

### 20.4. End-of-lifecycle, cleanup, and retention

- Expired or revoked records must evaluate inactive immediately even if cleanup jobs have not run.
- Separate retention policies for token metadata, grant audits, introspection events, and security logs.
- Exclude raw tokens from backups and traces while preserving metadata under data-minimization rules.
- When using TTL eviction, beware deleting revocation tombstones so early that restores or fallbacks accept stale tokens again.
- Manage vacuum/index bloat, partitioning/archiving, and schema-migration compatibility.
- Refresh-family and consent revocations carry dependencies independent of a single access token's TTL.

### 20.5. Auditing and metrics

~~~text
oauth_introspection_total{issuer,resource,result}
oauth_introspection_latency_seconds{issuer,resource}
oauth_introspection_cache_total{resource,result}
oauth_token_revocation_total{issuer,token_class,result}
oauth_revocation_visibility_lag_seconds{resource}
oauth_token_store_read_errors_total{region}
oauth_introspection_auth_failure_total{resource}
oauth_access_denied_total{resource,category}
oauth_sender_binding_failure_total{resource,proof_type}
~~~

Avoid putting raw tokens, user IDs, `jti`/token hashes, subjects, attacker-controlled `kid`s, or high-cardinality tenant IDs into metric labels. Logs require strict redaction and may record only **authorized safe internal references**, never raw credentials.

### 20.6. Attributing errors accurately

A `401` from the RS may come from an inactive token, audience mismatch, missing/malformed credential, or failed DPoP proof; a `403` may indicate insufficient scope or an object ACL denial; a `503` may stem from an introspection outage. **Never label errors “token decrypt failed”** when using opaque references, since no decryption step exists.

## 21. Threat model: opaque can be simpler, yet is not automatically secure

| Mistake / Threat | How are opaque or JWE affected? | Control |
|---|---|---|
| **Low-entropy opaque token** | Attackers guess valid reference handles. | CSPRNG with sufficient entropy; length/pattern checks. |
| **Base64 user ID called “opaque”** | Easily predictable; not a secret credential. | Random credential independent of user or sequence. |
| **Raw tokens in DB or logs** | Exposed bearer credentials can be replayed. | Lookup by token fingerprint; strict secret redaction. |
| **Unauthenticated introspection** | Enables token probing/enumeration and metadata leaks. | Caller authentication/authorization, TLS, rate limits. |
| **Treating HTTP 200 as active** | `active=false` tokens get accepted. | Parse JSON body and enforce `active===true`. |
| **Fail-open on AS timeout** | Revoked or forged tokens get accepted. | Fail closed or use approved bounded cache. |
| **AS returns excessive PII** | RS/client logs leak user profiles. | Metadata minimization and caller-scoped responses. |
| **RS ignores `aud`** | Orders token accepted at Payments. | Enforce audience at every RS. |
| **RS ignores scope/tenant/ACL** | Cross-tenant BOLA/IDOR. | Object-level authorization in service/DB layer. |
| **Service token treated as user token** | Client Credentials bypass user-only checks. | Validate principal type and grant semantics. |
| **Excessively long positive cache TTL** | Revoked tokens keep working. | Cap TTL by expiry and risk; measure visibility lag. |
| **Cache key ignores issuer/resource** | Token metadata reused in wrong context. | Namespace cache keys and validate audience per RS. |
| **Negative cache promoted to active** | Broken auth during AS outages. | Fail closed; permit only verified active metadata. |
| **Stale replicas post-revocation** | Revoked tokens stay active in one region. | Consistency strategy, canaries, end-to-end tests. |
| **Old DB backup restored** | Revoked tokens get “resurrected”. | Durable revocation state and tested DR runbooks. |
| **Introspection credentials leaked** | Attackers query metadata or enumerate tokens. | Secret storage/IAM/mTLS, rotation, scope restrictions. |
| **HMAC lookup key shared with JWT signing** | Key reuse and cross-purpose blast radius. | Separate keys/purposes; apply HMAC properly per threat model. |
| **JWE plaintext assumed issuer-verified** | Attackers or colluding key holders forge ciphertext. | JWS issuer verification / nested profile where required. |
| **Unallowlisted JWE `alg`/`enc`** | Algorithm confusion, downgrades, key misuse. | Strict JOSE profiles and key-usage enforcement. |
| **Broadly shared JWE decryption key** | Exposes token contents across many APIs. | Recipient-specific keys, KMS/HSM, least privilege. |
| **JWE rotation without overlap policy** | Valid old tokens fail decryption or old keys linger too long. | Lifecycle controls separating expiry vs. compromise. |
| **JWE treated as replay-proof** | Captured bearer ciphertext still replays verbatim. | TTLs, storage/TLS protection, DPoP/mTLS, revocation. |
| **Assuming JWS hides claims** | Base64URL payloads expose PII. | Data minimization, opaque tokens, or JWE when justified. |
| **ID token sent as access token** | Cross-JWT confusion; wrong permissions granted. | Token type, purpose, and `aud` enforcement. |
| **Refresh token sent to RS** | Exposes long-lived credential able to mint new tokens. | Restrict refresh tokens to AS; enforce client binding/rotation. |
| **Mutating token metadata to inflate scopes** | Introspection returns unauthorized privileges. | Immutable grant ceilings, revoke/reissue, auditing. |
| **Introspection errors log raw tokens** | Credentials leak via APM/logs. | Allowlisted logging and normalized error categories. |
| **DDoS using random opaque strings** | Overwhelms AS and token store. | Rate limiting, bounded negative caches, connection pools. |
| **Ignoring DPoP/mTLS binding** | Copied tokens still replay despite `cnf`. | Validate sender proofs and certificate bindings. |
| **Using encryption instead of authorization** | JWE decrypts and passes despite lacking rights. | Issuer, `aud`, scope, tenant, and object policies. |

### 21.1. Key compromise vs. token theft incidents

- Leaked **opaque access token** → attackers can replay it within its TTL/scope/audience if bearer; remediate by revoking the record/grant and plugging the leak source.
- Leaked **AS JWT signing private key** → attackers can sign arbitrary forged JWTs as long as RSs trust that key; execute emergency issuer-key distrust and reissue.
- Leaked **JWE decryption private key** → compromises confidentiality of ciphertexts encrypted to that key; assess key custody, ciphertext exposure, and migration.
- Leaked **introspection client credential** → lets attackers query token metadata unless bounded by other controls; rotate credentials and tighten query scopes.
- Leaked **refresh token** → can mint fresh access tokens under the grant unless revoked or client-bound; trigger refresh-family incident response.

**Never treat “encrypt the token” or “rotate the JWT signing key” as a universal fix for every incident class.**

## 22. End-to-end testing from issuer to Resource Server

### 22.1. Test fixtures

~~~text
Issuer: https://login.test.example
Resources: orders-api, payments-api
Client: shop-bff
Subject: user-test-742, tenant-beta
Opaque token T1:
  32 bytes CSPRNG
  active=true
  scope=orders:read
  aud=orders-api
  exp=future
Opaque token T2:
  revoked=true
Opaque token T3:
  expired=true
Opaque token T4:
  active=true
  aud=payments-api

JWE test token J1:
  encrypted for orders recipient test key
  includes signed issuer JWT under nested profile

AS introspection:
  authenticated caller, RFC7662 response
AS revocation:
  authorized client, RFC7009 response
Cache:
  bounded positive TTL and negative TTL
~~~

Fixtures must use **test keys, synthetic random tokens, and simulated grants/consent**, never production credentials or real JWT/refresh tokens.

### 22.2. Token validation and purpose tests

| Test | Action | Expected |
|---|---|---|
| Valid T1 | RS introspects; audience/scope/expiry match. | Authentication succeeds, followed by ACL checks. |
| Unknown opaque token | High-entropy random string without a stored record. | `active=false`; RS rejects. |
| Revoked token T2 | AS returns inactive. | RS rejects after policy cache/consistency window. |
| Expired token T3 | Past `exp`. | RS rejects even if DB record remains. |
| Wrong audience T4 | Payments token sent to Orders. | RS rejects even if `active=true`. |
| Missing required scope | Endpoint needs `orders:write` while token holds read. | Scope denied; resource not accessed. |
| Wrong issuer | Introspection metadata `iss` != trusted AS. | Reject per contract. |
| Missing issuer/audience | Metadata omits required fields. | Fail closed; no default allow. |
| Missing/invalid `exp` | Contract mandates expiry. | Fail closed; never treat as non-expiring. |
| Refresh token at RS | Client submits refresh token in Bearer header. | Reject as access credential. |
| ID token at RS | Client submits OIDC ID token. | Reject token purpose and audience. |
| Client-credentials token at user endpoint | Service principal calls `GET /me`. | Reject despite active status. |
| Cross-tenant resource | Beta user reads Anpha's Order. | Object ACL rejects. |
| Revoked token while cached | Cache stale within approved bounds. | Measure window and verify expiry meets SLA. |
| DPoP-bound token missing proof | Absent `DPoP` header. | Reject. |
| DPoP proof key mismatch | Wrong proof key or `ath`. | Reject. |
| mTLS-bound token wrong cert | Peer cert mismatches bound fingerprint. | Reject. |

### 22.3. RFC 7662 and RFC 7009 tests

| Test | Action | Expected |
|---|---|---|
| Introspection HTTP 200/`active=false` | Invalid token. | RS never treats HTTP 200 as authenticated. |
| Unauthenticated introspection caller | Anonymous request. | AS rejects per policy without leaking metadata. |
| Orders caller queries Payments token | Token outside caller's allowed audience/metadata. | AS restricts response; RS does not accept. |
| Introspection HTTP 401/403 | Bad RS client credentials. | RS fails closed and flags config error. |
| Introspection timeout/5xx | AS unreachable. | Never accepts unverified token; 503 or bounded cache per policy. |
| Wrong token hint | `token_type_hint=refresh_token` on an access token. | Hint never overrides grant policy; handled per AS rules. |
| RFC 7009 revoke active token | Authorized caller revokes T1. | Server state becomes inactive; RS eventually rejects. |
| RFC 7009 revoke unknown token | Nonexistent token. | Response semantics do not leak existence. |
| Unauthorized revocation client | Client does not own or lack permission to revoke token. | AS enforces authorization; prevents cross-client revocation. |
| Refresh family reuse | Old R1 replayed post-rotation. | Family/reuse policy fires; no unauthorized tokens minted. |
| Multi-region AS | Revoke in region A, introspect in B. | Measure propagation and verify SLA compliance. |
| AS DB restore | Restore pre-revocation snapshot. | Revoked tokens do not resurrect per DR policy. |

### 22.4. Cache, load, and failure tests

| Test | Action | Expected |
|---|---|---|
| Cache hit | Valid cached metadata within TTL. | Skips repeat introspection if allowed; still enforces expiry/aud/ACL. |
| Token expires while cached | `exp` arrives before cache TTL. | Cached entry unusable past `exp`. |
| Sliding TTL bug | Repeated cache hits. | Must not extend active lifetime indefinitely. |
| Negative-cache flood | Burst of random tokens. | Bounded cache size, rate limits, AS shielded. |
| Cache collision / cross-issuer | Hypothetical shared fingerprint namespace. | Never reuses context across issuers or resources. |
| Lost invalidation event | Revocation push message dropped. | TTL or online checks still bound stale window. |
| Introspection retry storm | AS returns 5xx while many RSs retry. | Circuit breakers, bulkheads, bounded retries. |
| AS unavailable, cache empty | No trusted metadata. | Fail closed; return no protected data. |
| AS unavailable, valid positive cache | Policy permits bounded stale use. | Honors `exp`/`aud`/`scope`/risk and cache expiry. |
| Token-store replica lag | Delayed revocation propagation. | Latency measured within risk SLA. |
| High QPS | Thousands of requests per second. | P99, throughput, and cache metrics meet SLOs. |

### 22.5. JWE comparison tests

| Test | Action | Expected |
|---|---|---|
| JWS Base64URL decode | Read signed JWT payload. | Demonstrates JWS does not conceal PII. |
| JWE right recipient | Decrypt with trusted key K1. | AEAD succeeds, followed by issuer/aud/exp/scope checks. |
| JWE wrong recipient | Mismatched K2. | Decryption fails without arbitrary key fallback. |
| JWE tag tampering | Modify ciphertext/tag. | Authentication failure. |
| JWE unsupported `alg`/`enc` | Header asks for non-allowlisted algorithm. | Reject. |
| JWE decrypts with forged issuer | Profile mandates nested signed JWS. | Reject for missing/invalid issuer provenance. |
| Nested JWE inner JWT wrong audience | Decrypt/signature pass, Payments `aud` sent to Orders. | Reject. |
| Expired JWE | Past `exp`. | Reject despite decrypting. |
| JWE revoked in grant state | Self-contained JWE still decrypts. | State/denylist/event check rejects per policy. |
| JWE bearer replay | Attacker replays raw ciphertext. | Encryption does not block; sender binding/revocation required. |
| JWE key K1 rotation | Unexpired K1 tokens during K2 rollout. | Bounded overlap or risk-driven cutoff, no silent acceptance. |
| JWE decryption key compromise | Recipient private key leaked. | Executes privacy/key incident plan and key migration. |

## 23. Integration pseudocode: testable assertions, not pretty demos

### 23.1. Generating opaque tokens safely without leaking claims

~~~text
test "random reference token does not embed claims":
    approvedGrant = AS.authorize(
        client="shop-bff",
        subject="user-test-742",
        audience="orders-api",
        scope={"orders:read"}
    )
    token = AS.issueOpaqueAccessToken(approvedGrant)

    assert token has enough CSPRNG entropy
    assert token has no encoded sub/email/scope claims
    assert tokenStore.containsFingerprint(hash(token))
    assert tokenStore.doesNotStoreRawToken(token)
    assert logsDoNotContain(token)
    assert metricsDoNotUseTokenAsLabel(token)
~~~

This states a design test requirement; **entropy cannot be proven by regex or length alone**. Pair generator unit tests over controlled entropy sources with CSPRNG code review and uniqueness/throughput tests.

### 23.2. Introspection as the source of state

~~~text
test "Orders accepts active opaque access token only for Orders":
    T = AS.issueOpaqueAccessToken(
        grant=authorizedUserGrant,
        audience="orders-api",
        scope={"orders:read"}
    )

    response = AS.introspect(
        token=T,
        caller=authenticatedOrdersRS
    )
    assert response.httpStatus == 200
    assert response.body.active == true
    assert response.body.aud contains "orders-api"
    assert response.body.scope contains "orders:read"

    assert ordersRS.acceptsAuthentication(T)
    assert paymentsRS.rejects(T)
    assert ordersRS.rejectsReadOfOtherUsersOrder(T)
~~~

### 23.3. HTTP 200 inactive must be rejected

~~~text
test "HTTP 200 does not mean token active":
    introspectionStub.returns(
        status=200,
        body={"active": false}
    )
    assert ordersRS.rejectsBearerToken("random-unknown-token")
    assert noProtectedContentReturned()
~~~

### 23.4. Revoke-to-deny and cache lag window

~~~text
test "revoke-to-deny meets configured SLA":
    T = AS.issueOpaqueAccessToken(validGrant)
    ordersRS.introspectAndCache(T)
    assert ordersRS.accepts(T)

    revokeAt = fixedClock.now()
    AS.revoke(T, authorizedClient)

    advanceClockWithinCacheTTL()
    observeSecurityDecisionFor(T)

    advanceClockPastBoundedTTLAndPropagation()
    assert ordersRS.rejects(T)
    assert observedRevokeToDeny <= approvedSecuritySLA
    assert cacheNeverExtendsBeyondTokenExpiry()
~~~

**This pseudocode includes an SLA assertion** that must be measured in a realistic integration environment; never rely solely on a mock clock to prove multi-replica or multi-region compliance. If policy demands rejection immediately upon revocation acknowledgment, use synchronous state, strong consistency, or invalidation rather than TTLs alone.

### 23.5. Outages never fail open

~~~text
test "AS introspection unavailable and no trusted cache":
    introspectionEndpoint.timeout()
    cache.clear()
    response = ordersRS.getProtectedOrder(withToken=T)
    assert response.hasNoProtectedResource()
    assert response.status in configuredFailClosedStatuses
    assert logsContainSafeDependencyErrorOnly()
~~~

### 23.6. DPoP/mTLS-bound tokens are not plain Bearer tokens

~~~text
test "sender-bound opaque token rejects copied token":
    T = AS.issueDPoPBoundOpaqueToken(clientPublicKeyA)
    assert RS.accepts(T, validProofSignedByPrivateKeyA)
    assert RS.rejects(T, missingProof)
    assert RS.rejects(T, proofSignedByPrivateKeyB)
    assert RS.rejects(T, reusedProofJti)
    assert RS.rejects(T, wrongHtuOrHtmOrAth)
~~~

### 23.7. JWE does not replace issuer validation

~~~text
test "JWE decryption is not sufficient for access":
    token = encryptForOrdersRecipient(
        innerClaims={iss:"attacker-issuer",
                     aud:"orders-api",
                     scope:"admin"}
    )
    assert ordersRS.canDecryptWhenKeyMatches(token)
    assert ordersRS.rejectsWithoutTrustedIssuerSignature(token)

test "encrypted bearer token can still be replayed":
    T = AS.issueEncryptedBearerAccessToken()
    attacker = copiedTokenOnlyWithoutDecryptKey()
    assert encryptionAloneDoesNotBindSender(T, attacker)
    assert senderBindingAndRevocationPolicyControlsAcceptance()
~~~

### 23.8. Test runs do not replace threat modeling

Pseudocode is not directly executable. A test asserting only `active=true` without scope/tenant checks is **incomplete**. A JWE test checking only decryption success without issuer/JWS/purpose validation is likewise **incomplete**. Before production, run integration tests covering **real AS/RS or test providers, KMS/Secret Manager test keys, client auth, DB/Redis replication, network failures, and security telemetry**. Never put production refresh tokens or private keys into fixtures.

## 24. Case exercises and explained solutions

### 24.1. Exercise 1 — “Encrypt JWT so users cannot see email”

The shop frontend handles an access JWT containing `email`, `phone`, and `roles`, whereas Orders API only needs user ID, scope, and tenant.

**Question:** Do we need JWE?

**Answer:** First **strip email, phone, and unneeded claims**. If the sole objective is keeping metadata out of client-visible tokens and the AS already maintains a token store and introspection, an **opaque access token** is usually simpler than JWE. JWE pays off only when concrete recipient-confidentiality, offline, or profile mandates exist.

### 24.2. Exercise 2 — “HTTP 200 from introspection means valid token”

The RS calls the endpoint and receives:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**Answer:** **Reject.** RFC 7662 returns HTTP 200 because the introspection HTTP call succeeded; `active=false` in the body means the credential is unacceptable. Never check HTTP status alone.

### 24.3. Exercise 3 — “Revoking opaque means immediate rejection everywhere”

The AS marks a token revoked, while the RS caches positive results for 60 seconds.

**Answer:** The RS may continue accepting the token for up to the cache window by design. Achieving a 5-second revocation SLA requires shorter TTLs, cache invalidation, online checks, or consistent state architecture. Always **measure end-to-end**, not just the `revoked_at` DB write.

### 24.4. Exercise 4 — “Let requests through if AS times out”

Orders API cannot introspect during an AS outage, so a developer adds `catch timeout { return active=true; }`.

**Answer:** **Wrong and dangerous.** Revoked or forged tokens would be accepted. Fail closed, optionally returning 503 per contract; previously verified cached entries may be used only within bounded validity and risk policy. Invest in HA and circuit breakers rather than failing open.

### 24.5. Exercise 5 — “Encrypted JWE cannot be replayed”

An attacker steals a JWE Bearer token without possessing the private decryption key.

**Answer:** They do not need to decrypt it. **Replaying the raw ciphertext** to the RS succeeds whenever the token remains valid and lacks sender binding. Enforce TLS/secure storage, short TTLs, revocation, and DPoP/mTLS where suitable.

### 24.6. Exercise 6 — “Opaque tokens need no cryptography”

A team generates tokens via `base64(userId + currentTime)`, saves them in a DB, and calls them opaque.

**Answer:** Unsafe because tokens are predictable. You need **high-entropy CSPRNG generation**, TLS/storage protection, fingerprint lookup / DB security, and authenticated introspection callers. Opaque tokens eliminate RS JWE decryption, not cryptography across all other layers.

### 24.7. Exercise 7 — “One token is active across every API”

Orders and Payments share an AS. Introspection returns `active=true` for a token with `aud=orders-api`; Payments checks only `active`.

**Answer:** Payments must **reject** due to audience mismatch. Every RS must enforce scope, audience, principal type, and tenant even after successful introspection; issuer validity does not grant cross-API authority.

### 24.8. Exercise 8 — “Opaque tokens handle tenant permissions”

User Beta holds `orders:read` and requests an order owned by Anpha.

**Answer:** No. Orders API must still check current tenant membership and object ACLs. `active=true` and matching scope do not permit cross-tenant BOLA/IDOR.

### 24.9. Exercise 9 — “Offline partner should still use opaque”

A factory partner processes tokens for hours without AS connectivity, while needing to read confidential claims.

**Answer:** Online introspection will not work. Evaluate JWE under a recipient profile (with signature/issuer verification as needed), appropriate TTLs, key provisioning, and offline revocation risks. Never assume opaque is simpler in disconnected topologies.

### 24.10. Exercise 10 — “Use JWE to eliminate refresh token storage”

The AS wants to emit encrypted refresh tokens and stop storing grant state altogether, despite needing refresh-reuse detection.

**Answer:** Encryption does not detect reuse by itself; **refresh rotation/family state** is still required. Encrypted refresh tokens can be used within a profile, yet rapid revocation and reuse detection still require state. Opaque refresh tokens backed by family records are typically easier to audit and revoke.

### 24.11. Exercise 11 — “Can we debug without logging raw tokens?”

Introspection returns 5xx and the team wants to log raw bearer token T to locate the database record.

**Answer:** Log the **server-side token fingerprint or internal token record reference**, trace ID, and error class—never raw T. Aggregate metrics by issuer, resource, and outcome rather than using token hashes or `jti` as high-cardinality public labels.

### 24.12. Exercise 12 — “If JWE decrypts, `role=admin` is trustworthy”

The RS receives a JWE containing `role=admin`, completes AEAD decryption, and accepts it.

**Answer:** Successful decryption alone does not prove issuer provenance across all schemes. Follow the profile with a nested signed JWT or trusted issuer authentication, checking `iss`/`aud`/`exp`/scope/purpose and object policies—never trusting `role` solely because ciphertext authenticated under a shared recipient key.

### 24.13. Exercise 13 — “Every RS holds the same decryption key”

Three RSs share a single symmetric JWE decryption key, expecting each RS to read only claims intended for itself.

**Answer:** Any holder of the shared key can decrypt tokens if it accesses the ciphertext, enlarging blast radius. Use audience isolation, recipient-specific key management, or opaque introspection scoped by caller identity alongside auditing and policy enforcement.

### 24.14. Exercise 14 — “Choosing a format for a financial API”

An application has a highly available AS, token store, and internal payment API. Requirements: revoke tokens within 3 seconds of device loss, keep PII out of tokens, with acceptable P99 introspection latency.

**Answer:** **Opaque reference** is a strong candidate, provided you verify end-to-end revocation visibility ≤ 3 seconds **across all caches and regions**, caller authentication, consistent state, and load/failover tests. Never assume an SLA is met merely because tokens are opaque.

### 24.15. Exercise 15 — “Could a compact signed JWT beat both?”

A high-traffic API uses JWTs carrying only `iss`, `aud`, `sub`, `scope`, and a short `exp`, with zero sensitive PII and expiration-based revocation.

**Answer:** A **JWS-signed JWT** verified locally via public keys can be the simplest fit: no per-request introspection and no JWE decryption keys on RSs. Still verify signatures, issuer, audience, timestamps, purpose, bearer/sender risk, grant policy, and object ACLs.

## 25. Checklist for choosing and implementing opaque instead of encrypted tokens

- [ ] Clarified whether true **token confidentiality** is required or simply hiding claims from clients.
- [ ] Stripped unnecessary claims, especially PII, before picking between JWE and opaque.
- [ ] Distinguished opaque reference tokens, JWS-signed JWTs, JWE-encrypted JWTs, and nested signed+encrypted JWTs.
- [ ] Avoided equating Base64URL with encryption; recognized JWS does not conceal payloads by default.
- [ ] Avoided treating JWE decryption success as complete issuer authentication or authorization.
- [ ] Documented a concrete reason if JWE is chosen: offline recipients, object confidentiality, or standard/partner profile mandates.
- [ ] Evaluated **minimal signed JWT (JWS)** as a third candidate where appropriate.
- [ ] Generated opaque references via high-entropy CSPRNGs, never user IDs, timestamps, or sequences.
- [ ] Indexed token store lookups via protected fingerprints/references rather than storing raw tokens unnecessarily.
- [ ] Enforced client/grant/consent/subject/resource/scope/tenant policies at the AS prior to issuance.
- [ ] Maintained separate roles, records, TTLs, and rotation mechanics for opaque access tokens vs. refresh tokens.
- [ ] Implemented RFC 7662 introspection over HTTP POST/form with caller authentication and authorization.
- [ ] Rejected HTTP 200 responses with `active=false`; never equated HTTP 200 status with an active token.
- [ ] Prevented inactive responses from leaking PII, owners, or unauthorized revocation details.
- [ ] Returned only minimal metadata required by the RS, enforced per caller and audience.
- [ ] Validated expected issuer, audience, expiry, token type, scope, and principal semantics at the RS.
- [ ] Enforced current tenant membership and object ownership/ACLs at the RS; `active=true` never replaces BOLA/IDOR controls.
- [ ] Rejected ID tokens, client assertions, or refresh tokens submitted as OAuth access tokens.
- [ ] Enforced authorization and RFC 7009 semantics on revocation without leaking unauthorized token existence.
- [ ] Measured **revoke-to-deny SLAs** end-to-end across caches, replicas, and failovers rather than timing only DB writes.
- [ ] Bounded positive cache TTLs to never exceed token expiry and prevented indefinite sliding extension on cache hits.
- [ ] Bounded negative cache TTLs, size, and request rates against random-token cache pollution.
- [ ] Scoped cache keys by issuer, resource, and trust domain to prevent cross-audience reuse.
- [ ] Authenticated and audited push revocation events while bounding stale windows when events drop or lag.
- [ ] Ensured fail-closed behavior on introspection timeouts/401/5xx with explicit 401/503 contract handling.
- [ ] Engineered HA, timeouts, circuit breakers, bulkheads, and capacity planning for the token store and AS introspection.
- [ ] Verified in DR tests that revoked tokens cannot resurrect via stale replicas or snapshot restores.
- [ ] Managed introspection credentials as secrets and never embedded them in public SPAs or mobile apps.
- [ ] Kept tokens server-side in a BFF where appropriate, retaining cookie/session/CSRF/XSS protections.
- [ ] Treated opaque, JWE, and JWS bearer tokens alike as vulnerable to replay if leaked.
- [ ] Validated proofs/certificates and confirmation bindings when DPoP/mTLS sender-constraining is required.
- [ ] Enforced trusted recipient encryption keys and allowlisted `alg`/`enc` whenever JWE is used.
- [ ] Evaluated JWE key management, rotation, decryption, and backups alongside issuer validation.
- [ ] Verified every required layer, token purpose, and OAuth claim for nested JWE/JWS tokens.
- [ ] Avoided broadly shared JWE decryption keys where privacy or trust boundaries prohibit them.
- [ ] Avoided using JWT signing-key rotation to revoke individual opaque tokens or grants.
- [ ] Kept raw access/refresh tokens, Authorization headers, private keys, and decryption plaintexts out of logs.
- [ ] Used bounded metric labels without token hashes, `jti`, attacker `kid`s, or user PII.
- [ ] Built negative tests covering wrong issuer/audience/scope, missing claims, revoked/expired tokens, 401/403/5xx, and BOLA.
- [ ] Built failure tests covering AS outages, positive-cache expiry, replication lag, rate limiting, and recovery.
- [ ] Built tests covering JWE decryption/tag/alg/key rotation, issuer signatures, and bearer replay.
- [ ] Established security, availability, and latency targets alongside a documented decision matrix revisited as scale changes.
- [ ] Enforced **fail-closed** defaults at the RS whenever valid token proof is absent rather than guessing permissions.

**Remember:** **An opaque token is simpler than an encrypted token when the main goals are preventing token strings from exposing claims and centralizing state/revocation at the AS**, especially inside an internal trust domain with existing introspection and acceptable network latency. It eliminates distributing private JWE decryption keys to many RSs, in exchange for operating a **token store, authenticated introspection, bounded caches, HA, and revocation SLAs**. **JWE** fits when true payload confidentiality for designated recipients is genuinely needed—particularly offline or under mandated profiles—while a **minimal JWS** remains a strong option when neither encryption nor online lookups are required. Regardless of choice, **authorization, audience, scope, token purpose, token storage, replay resistance, and revocation** never disappear.

## 26. Standards and references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Roles of client, AS, and RS, access/refresh tokens, grants, and scopes.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer replay/credential protection, HTTP authorization, and error challenges.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, request/response metadata, authenticated introspection callers, and inactive token privacy.
- **RFC 7009 — OAuth 2.0 Token Revocation:** Authorized client revocation requests, token/grant semantics, and HTTP response behavior.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** Selecting target resource/audience during token issuance.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security, access/refresh token hardening, PKCE, audience, and replay protections.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `at+jwt` token typing, standard access token claims, and RS validation.
- **RFC 7515 — JSON Web Signature (JWS):** Signing input, `alg`/keys, integrity, and signature verification.
- **RFC 7516 — JSON Web Encryption (JWE):** Key management, `enc`, ciphertext/tag, compact and JSON serializations.
- **RFC 7517 — JSON Web Key (JWK):** Key types, public/private parameters, JWKS, and `kid`/`use`/`key_ops`.
- **RFC 7518 — JSON Web Algorithms (JWA):** `RSA-OAEP`, `ECDH-ES`, `A256GCM`, JWS signature algorithms, and key semantics.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and token representation.
- **RFC 8725 — JWT Best Current Practices:** Algorithm confusion, issuer/audience validation, cross-JWT/token substitution, and nested JWTs.
- **RFC 8693 — OAuth 2.0 Token Exchange:** Exchanging tokens for resource/actor delegation under trust policies.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS confirmation/binding of access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** Proof JWTs, `ath`, `htu`, `htm`, `jti`, and sender binding.
- **OpenID Connect Core 1.0 / Discovery 1.0:** ID tokens, optional encryption, issuer/client metadata, and validation profiles.
- **NIST SP 800-57 — Recommendation for Key Management:** Decryption/signing key lifecycles, storage, rotation, and compromise response.
- **NIST SP 800-38D — GCM and GMAC:** AEAD nonce/tag handling when using JWE AES-GCM.
- **OWASP OAuth 2.0 Cheat Sheet:** Authorization/token endpoints, bearer safety, audience/PKCE, and token lifecycles.
- **OWASP JSON Web Token Cheat Sheet:** Signed/encrypted JWT validation, storage, token theft, and revocation.
- **OWASP Cryptographic Storage Cheat Sheet / Key Management Cheat Sheet:** Encryption at rest, key custody, and rotation.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** Object/tenant authorization even when tokens are active.
- **Spring Security Reference — OAuth2 Resource Server Opaque Tokens:** Introspection configuration, `OpaqueTokenIntrospector`, authorities, and error handling.
- **Spring Security Reference — OAuth2 Resource Server JWT:** `NimbusJwtDecoder`, issuer/JWKS validation, and signed access tokens.
- **Spring Authorization Server Reference:** OAuth2 access/refresh token issuance, token stores, introspection/revocation, and OAuth/OIDC configuration.
