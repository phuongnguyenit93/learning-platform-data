# Access Token Replay

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, learners study trust models and the secure token lifecycle: distinguishing JWTs from opaque tokens, access tokens from refresh tokens; OAuth 2.0/OIDC authentication and authorization; issuance, verifying `iss`/`aud`/`scope`, storage, revocation, and protecting tokens against theft and replay. The **Replay protection** chapter covers defenses against **reusing the same credential by an unauthorized party**; this lesson, **"Access Token Replay,"** focuses specifically on **copied access tokens (ATs) being re-presented at a Resource Server (RS)**.

After completing this lesson, you will be able to:

- Accurately identify **access-token replay** and distinguish it from legitimate request retries, refresh-token reuse, authorization-code replay, CSRF, and business-level double submission.
- Understand why a **Bearer access token** is inherently a reusable credential across multiple requests; a JWT with a valid signature **does not prove that the presenter is the legitimate owner**.
- Analyze AT exposure vectors via JavaScript/XSS, `Authorization` logs, APM, URLs/query strings, browser extensions, proxies, backups, compromised devices, and mis-audienced token forwarding.
- Apply defense in depth: **TLS, never placing tokens in URLs, short TTLs, audience/resource binding, least-privilege scopes, appropriate storage, revocation**, and RS-side policies.
- Explain **DPoP (RFC 9449)**: key-bound access tokens (`cnf.jkt`), proofs containing `htm`/`htu`/`iat`/`jti` and `ath` when sent to an RS, and nonces/replay caches where required.
- Distinguish **mTLS certificate-bound access tokens (RFC 8705)** from DPoP, and understand the limits of both when an attacker controls the runtime or obtains the private key.
- Design **distributed replay detection**: uniqueness scoping of proof `jti`, atomic check-and-insert caches, TTLs, clock skew, duplicate requests, fail-closed behavior, and operational observability.
- Write Java/Spring pseudocode, HTTP requests, Mermaid diagrams, and test cases for Bearer tokens, DPoP/mTLS-bound tokens, revocation, protocol errors, and object-level authorization.

> **Core takeaway:** A valid **Bearer AT** is **allowed to be used multiple times** across legitimate requests. Therefore, you cannot stop someone else from replaying it **using only the JWT signature, `jti`, or `exp`**. Stopping use by someone who only **copied the token string** requires **sender-constraining** (e.g., DPoP/mTLS) or architectural changes that reduce token exposure; detecting reuse of a **DPoP proof** requires checking `jti`/time/nonce on the RS.

## 1. What Is Access Token Replay?

**Access-token replay** occurs when a party acquires an already-issued token and **re-presents that token to perform requests unintended by the principal/client**, typically at the same RS or at another RS with flawed token validation. A defining trait of replay is that **the credential already exists and may still be cryptographically valid**; the attacker does not necessarily need to break a signature, guess a secret, or mint tokens themselves.

### 1.1. Three Scenarios That Must Not Be Conflated

| Scenario | Credential/Request Being Repeated | Control Objective |
| --- | --- | --- |
| **Stolen Bearer AT** | Attacker copies `AT1` and calls an API with `Authorization: Bearer AT1`. | Reduce AT leakage, TTL/revocation, sender-constrain when needed, audience/scope/RS authorization. |
| **DPoP proof replay** | Attacker resends the exact **DPoP proof JWT** already used for a request/nonce/key in the same context. | Verify proof signature, `htm`/`htu`/`ath`/`iat`/nonce, and proof `jti` uniqueness. |
| **Business operation replay** | A legitimate client sends `POST /payments` twice with two fresh proofs for the same transaction. | **Idempotency key**, business transaction uniqueness, and double-charge prevention; DPoP does not solve this by itself. |

With a **Bearer token**, a client can legitimately use the same AT to call:

```http
GET /orders/101 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <access-token>
```

and immediately afterward:

```http
GET /orders/102 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <same-access-token>
```

**These two legitimate requests are not a replay attack** just because they share the same AT. If an RS enforces a policy of "each JWT `jti` may only be used once," every subsequent API request fails, breaking standard access token semantics. Preventing Bearer replay **differs** from preventing reuse of a one-time authorization code or a rotated RT.

### 1.2. Participants and Trust Boundaries

| Component | Responsibility | Common Pitfalls |
| --- | --- | --- |
| **Authorization Server (AS)** | Authenticate/authorize clients, issue ATs with proper resource/scope, TTL, `token_type`, and sender binding if used. | Issuing broad-audience bearer tokens, long TTLs, lacking key binding, or not supporting revocation. |
| **OAuth Client** | Keep tokens safe, send only to intended RS/AS, protect keys/secrets and sessions. | Sending ATs in query strings, logs, third-party endpoints, or storing where JS is vulnerable to XSS. |
| **Resource Server (RS)** | Verify token type, issuer, audience, timestamps, revocation, scopes, and per-resource policy; verify DPoP/mTLS when bound. | Accepting a DPoP-bound AT as Bearer, skipping `ath`, or failing to check client/key binding. |
| **Resource Owner** | User granting delegated OAuth access when required by the flow. | Trusting requests to hand tokens to fake sites or sharing token screenshots. |
| **Attacker** | May obtain ATs, proofs, or manipulate client/browser/network depending on threat model. | Does not necessarily control the AS or private signing keys. |

In OAuth, the **client** and the **resource owner** are not necessarily the same entity. Client credentials grants issue ATs representing a workload, whereas delegated user ATs carry user/actor context; both can be replayed if Bearer and leaked.

## 2. Why Doesn't a JWT Signature Stop Replay?

A JWS-signed JWT access token might have an illustrative payload:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "api://orders",
  "client_id": "portal-bff",
  "scope": "orders:read",
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "at-7db2d28c"
}
```

Timestamps are illustrative fixtures. `jti` is a **token identifier** (if issued by the AS), not a fresh random nonce for every API call.

An RS checks:

```text
signature PASS
iss == trusted AS
aud contains api://orders
nbf <= now < exp (clock skew policy)
scope includes orders:read

=> Token may be considered valid at the protocol level.
=> Does NOT prove the request came from the rightful client/user.
```

With a **Bearer token**, whoever holds the token string can present the credential. If an attacker obtains the **exact AT string** while it is unexpired, an `RS256`/`ES256` signature remains completely valid; the attacker **does not modify the payload**, so the verifier cannot detect the attack from the signature.

### 2.1. `exp` and `jti` Help, but Are Not Enough

- **`exp`:** bounds the *time window* a leaked token remains useful; does not make the token single-use.
- **`nbf`:** rejects tokens before a specified time; does not prove who sent the request.
- **`jti` on an AT:** can support revoking/denylisting **an AT** and correlating events; does not imply single-use semantics by default.
- **`iss`:** binds the token to a trusted issuer, preventing issuer substitution; does not bind to a client key holder.
- **`aud`:** stops a token intended for API A from being accepted by API B if the RS validates properly; does not stop an attacker from using the token at **API A itself**.
- **`scope`:** limits what a leaked token can access; does not prove the request originates from the rightful principal.

### 2.2. Opaque ATs Also Have Replay Risk

An opaque token can be introspected by the RS via RFC 7662:

```json
{
  "active": true,
  "iss": "https://identity.example.com",
  "client_id": "portal-bff",
  "sub": "user-42",
  "aud": "api://orders",
  "scope": "orders:read",
  "exp": 1800000900
}
```

As long as the **token is active** and is Bearer, an attacker holding the opaque string can still call the Orders API. Introspection merely makes state/claims management easier for the AS/RS; **it does not automatically bind the token to a client-held key**. Mitigating copy-and-replay requires sender-constrained ATs or equivalent architectural controls.

## 3. Threat Model: What Does the Attacker Have?

Not every replay attack assumes the same capabilities. Analysis should specify whether the attacker possesses **only the AT string**, **the AT and an old DPoP proof**, or **the entire private key/runtime**.

| Attacker Capability | Bearer AT | DPoP/mTLS-Bound AT | Conclusion |
| --- | --- | --- | --- |
| **Obtained only the AT string** from logs/backups/browser storage. | Can replay before expiry unless revoked by RS. | Usually insufficient to forge a valid proof or present the matching client cert. | Sender-constraining reduces string-leakage risk. |
| Holds AT and **an already-used DPoP proof JWT**. | Bearer does not use proofs. | Old proof should be rejected on duplicate `jti` inside replay window; requests with different `htm`/`htu`/`ath` also mismatch. | Replay-cache and method/URL/token binding matter. |
| Holds AT + **DPoP private key** or controls JS/runtime capable of signing. | Can call the API. | Can mint fresh proofs like the client, subject to key/device policies. | DPoP does not replace sandboxing/isolation and revocation. |
| Compromised mTLS client cert / private key. | Irrelevant to Bearer. | Can satisfy the binding while still accepted. | Protect private keys; revoke certs/tokens per policy. |
| Holds code/verifier or another refresh token. | Can attempt to mint new ATs at the AS if grant is valid. | AT sender constraints do not replace PKCE/RT security. | Protect the **entire token lifecycle**. |
| Can call APIs while user session is active via XSS. | Can use session/AT. | Can invoke app's signing/request capability if XSS controls runtime. | Defend against XSS, CSRF, and enforce business authorization. |

### 3.1. An Illustrative Attack Chain

```mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate OAuth Client
    participant AS as Authorization Server
    participant L as Misconfigured Log/APM
    participant A as Attacker
    participant RS as Orders API
    C->>AS: Request AT under valid grant
    AS-->>C: Bearer AT1 for api://orders
    C->>RS: GET /orders + Authorization Bearer AT1
    C-->>L: Accidentally logs Authorization AT1 header
    A->>L: Gains read access to logs
    L-->>A: AT1
    A->>RS: GET /orders + Bearer AT1
    RS->>RS: Verify signature/iss/aud/exp/scope PASS
    RS-->>A: Orders data if object policy also allows
```

**Core point:** `AT1` can be *completely valid*. If the attacker exercises the exact permissions/subject represented by the token, an RS checking only the token and scope cannot distinguish the origin of the request. **Object-level authorization** remains vital, yet if the AT legitimately lets `user-42` read their orders, it cannot distinguish the real sender from an attacker impersonating `user-42` with the stolen credential.

### 3.2. Real-World AT Leakage Sources

1. URL query `?access_token=...`, redirect chains, browser history, referrers, CDN/proxy logs.
2. `Authorization` headers, cookies, or HTTP bodies recorded in APM/tracing/error reporting.
3. `localStorage`/`sessionStorage`/IndexedDB/JavaScript memory read by XSS or malicious extensions.
4. Mobile/device backups, crash dumps, debug consoles, support screenshots, or accidental pastes into issue trackers.
5. Client mistakenly sending an AT to an untrusted resource endpoint or forwarding the same token across multiple APIs.
6. Reverse proxies / TLS termination and internal HTTP hops lacking proper protection.
7. Exposed refresh tokens enabling minting **fresh ATs**, sustaining attacks after old ATs expire.

Never use real credentials for demonstrations or tests in logs/chats. When AT exposure is suspected, **restrict further distribution, revoke per policy, and verify RS enforcement**, rather than merely deleting visible log lines.

## 4. Foundational Defense Layers: Reducing Bearer Replay Opportunities

Before adopting DPoP/mTLS, ensure baseline OAuth controls are enforced. Sender-constraining does not replace proper RS, HTTPS, or permission configuration.

| Control Layer | Benefit | Limitation |
| --- | --- | --- |
| **Proper end-to-end TLS** | Mitigates interception in transit. | Does not protect tokens already inside compromised JS/logs/runtime. |
| **`Authorization: Bearer` header over HTTPS** | Avoids exposing AT in URL queries/referrers/history. | Headers can still be logged if gateway/APM is misconfigured. |
| **Short AT TTL, strictly protected RT** | Shrinks the usable window of a leaked AT. | Does not stop replay while unexpired. |
| **Audience/resource restriction** | Other APIs reject ATs not meant for them. | Does not stop replay at the intended audience. |
| **Least-privilege scopes and object-level policies** | Limits data/actions an attacker can perform. | Does not distinguish an attacker from the legitimate client holding the same token. |
| **Opaque introspection / AT revocation** | Can block credentials once AS/RS learns of exposure. | Requires incident awareness; caches can delay invalidation. |
| **JWT denylist / grant / session state** | RS rejects old ATs before `exp`. | Adds state, caching, availability, and consistency concerns. |
| **BFF / server-side token vault** | Reduces raw RT/AT exposure in browser JavaScript. | Does not eliminate XSS session riding, CSRF, or backend compromise. |
| **DPoP/mTLS sender constraint** | Binds AT to a key/certificate on RS calls. | Does not stop an attacker who has the private key or controls the runtime. |

### 4.1. Bearer Transport

```http
GET /orders/101 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <access-token>
```

Avoid:

```text
https://orders.example.com/orders/101?access_token=<bearer-token>
```

Bearer tokens in URI queries are a known risk per RFC 6750 and leak far more easily. Even when tokens stay out of URLs, `Authorization`/`Cookie` must still be scrubbed from logs, metrics, and traces.

### 4.2. APIs Must Verify Issuer, Audience, and Scope

Suppose AT has:

```text
iss   = https://identity.example.com
aud   = api://orders
scope = orders:read
exp   = ...
```

Orders API must verify `iss`/`aud`/`exp`/token kind/signature or introspection, while Billing API must reject that AT if `aud` does not include `api://billing`. **A valid signature alone does not make a token usable at every RS.**

Accepting an AT with the **wrong audience** is a *token substitution / cross-resource replay* vulnerability. Accepting an AT with the **right audience from an attacker holding the Bearer string** is a *bearer token theft/replay* issue. Both risks complement each other.

### 4.3. When Must an AT Be Blocked Before Expiry?

If an AT leaks, the AS can revoke it via RFC 7009 if AT revocation is supported; the RS must **observe the state** via introspection, denylist, grant version, or event invalidation. For JWTs verified purely offline by the RS, marking a token `REVOKED` on the AS **does not change its signature**, so the token can remain usable until `exp` unless the RS checks state.

**Revoking a refresh token** stops minting new ATs but **does not automatically invalidate already-issued ATs**. For severe incidents, assess **ATs, RT family, grant, session, and client/key compromise** together.

## 5. Why Not Make Every Access-Token `jti` Single-Use?

Suppose `AT1` has `jti=at-123` and was issued for a session reading Orders:

```text
GET /orders/101  with AT1 -> succeeds.
GET /orders/102  with AT1 -> must continue to succeed while AT is valid.
GET /orders/103  with AT1 -> must continue to succeed while authorized.
```

If the RS marks `at-123` as "used" after the first request and rejects every subsequent request, you have **turned a Bearer AT into a one-time ticket contrary to application semantics**. That cannot distinguish an attacker from the legitimate client.

| Identifier | Nature | One-Time per Protocol? |
| --- | --- | --- |
| **Access token `jti`** | Identifies a **token instance** for audit/revocation/denylist if issued by profile. | **No**. An AT can serve multiple requests. |
| **DPoP proof `jti`** | Identifies a **specific proof JWT**, helping RS/AS reject proof reuse inside the acceptance window. | **Yes, for proof anti-replay**; requires caching scoped by issuer/key/context. |
| **Authorization code** | Token-exchange credential at AS, bound to client/redirect/PKCE. | **One-time**; consumed codes must be rejected. |
| **Rotated refresh token** | Prior-generation RT replaced by a new generation. | Rotated RT **must not be reused**; reuse can trigger family revocation. |
| **HTTP idempotency key** | Identifies a business operation so POST retries are safe. | Per API contract, not a cryptographic AT lock. |

**Do not use the same "replay cache" concept for both AT `jti` and DPoP proof `jti`.** An AT denylist records **revoked** tokens; a DPoP `jti` replay cache records **already-seen proofs** while proofs remain within their acceptance window. The two stores have different scopes, TTLs, and logic.

## 6. What Is DPoP? Public-Key Sender Constraining

**RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)** allows a client to prove it **holds the private key** matching the public key bound to an access token. The client generates a **DPoP proof JWT** per relevant HTTP request and sends it in the `DPoP` header; the RS verifies that the proof matches the AT and the request.

With a DPoP-bound AT, an attacker who only steals the token string **cannot forge a valid proof** without the private key or signing capability. If an attacker steals **an old proof JWT**, the `jti` replay cache and method/URL/token bindings block reuse on new requests.

### 6.1. Three Distinct Artifacts

1. **DPoP private key**: kept secret by the client; used to sign proof JWTs. Never place it in the `jwk` public header, access tokens, query strings, or logs.
2. **DPoP proof JWT**: short-lived JWT signed for a specific HTTP request; carries `jti`, `htm`, `htu`, `iat`, `ath` when presenting an AT at an RS, and `nonce` when required by the server.
3. **DPoP-bound access token**: credential issued by the AS carrying a `cnf.jkt` binding (or equivalent introspection metadata) to the public key's thumbprint; the RS must verify the proof's public key matches the binding.

**A DPoP proof is not an access token.** It is supplemental cryptographic evidence. **An access token is not a DPoP proof.** An RS that skips checking `ath`/`cnf.jkt` turns DPoP into a decorative header.

### 6.2. DPoP Token Issuance and API Call

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client holding DPoP private key
    participant AS as Authorization Server
    participant RS as Orders Resource Server
    C->>C: Generate asymmetric key pair K<br/>keep private key secret
    C->>AS: POST /token + DPoP proof signed by K
    AS->>AS: Verify proof htm/htu/iat/jti/nonce<br/>and OAuth grant/client policy
    AS-->>C: access_token AT1, token_type DPoP<br/>AT binding cnf.jkt = thumbprint(K.public)
    C->>C: Create new proof with htm=GET,<br/>htu=Orders URL, ath=hash(AT1), fresh jti
    C->>RS: GET /orders<br/>Authorization: DPoP AT1<br/>DPoP: proof
    RS->>RS: Verify AT; cnf.jkt<br/>proof signature/htm/htu/ath/iat/jti/nonce
    RS-->>C: Orders if scope + object policy PASS
    C->>C: Another request -> new proof jti
```

In practice, the token endpoint may require client authentication (confidential clients) and grant-specific security (PKCE, refresh-token binding, consent); **DPoP does not replace those requirements**.

### 6.3. Why Is It Called *Sender-Constrained*?

The AS does not just say "I issued this token." It also binds the token to a key that the client must **prove it holds when presenting the token**. The RS must verify both:

```text
Access token:
    trusted issuer
    right audience/resource
    exp/nbf and token kind
    scope and revocation policy
    cnf.jkt = JWK thumbprint(K.public)

DPoP proof:
    signature valid under K.public
    htm/htu match this HTTP request
    ath == hash(raw access token)
    iat within allowed time window
    jti not replayed in acceptance window
    nonce == server-issued nonce if required
    thumbprint(K.public) == token.cnf.jkt
```

If any critical binding check is omitted, an attacker can abuse a proof/token from another context or bypass the sender constraint. The RS **must never accept a DPoP-bound AT in Bearer mode** for "easy compatibility," which defeats the anti-replay goal.

## 7. DPoP Proof: JWT Structure and Verification Order

A DPoP proof is a **JWS** with header `typ=dpop+jwt`, an allowed asymmetric signing algorithm, and a **public JWK** so the verifier knows which public key to verify the signature against. Values in examples are **placeholders, not valid JWTs for calling live APIs**.

### 7.1. Proof Header

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<base64url-public-x-coordinate>",
    "y": "<base64url-public-y-coordinate>"
  }
}
```

**Embed only the public key.** The EC private parameter `d`, RSA private parameters, or PEM private keys **must never appear** in proof headers, logs, or responses. The verifier accepts only policy-allowed asymmetric algorithms/key parameters, rejecting `none` or symmetric HMAC algorithms wherever DPoP is required.

**Important note:** The proof signature only proves that **whoever created the proof holds the private key matching the JWK in the header**. Any attacker can generate their own key pair and sign their own proof; **there is no evidence that key is bound to the AT** until the RS verifies the thumbprint equals `cnf.jkt` from the verified/introspected AT.

### 7.2. Proof Payload for a Resource Server

```json
{
  "jti": "proof-8f5d7c91-unique",
  "htm": "GET",
  "htu": "https://orders.example.com/orders/101",
  "iat": 1800000100,
  "ath": "<base64url-sha256-of-raw-access-token>",
  "nonce": "<resource-server-issued-nonce-if-required>"
}
```

| Claim | What RS Must Check | Risk If Missing/Invalid |
| --- | --- | --- |
| **`jti`** | Identifier not reused inside the replay window for the proof signing key/context. | Observed proof can be re-sent to the same resource within its validity window. |
| **`htm`** | Actual HTTP method, e.g., `GET`, `POST`. | A GET proof can be abused on POST if unbound. |
| **`htu`** | Target HTTP URI after DPoP canonicalization, excluding query/fragment. | A proof for one endpoint/host can be used at another endpoint. |
| **`iat`** | Proof issuance timestamp sufficiently fresh within policy window and bounded clock skew. | Old proofs can be replayed later without freshness checks. |
| **`ath`** | SHA-256 of the **raw access token** in the request, unpadded Base64url. | A valid proof can be swapped onto someone else's AT if unbound to the AT. |
| **`nonce`** when required by server | Valid nonce value issued by the **relevant AS/RS**. | Proof lacks additional liveness or violates nonce policy. |

At the **token endpoint**, a DPoP proof serves to bind the key when **issuing tokens** and must still check `htm`/`htu`/`iat`/`jti`/nonce if required. The **`ath` claim binds the proof to an access token at an RS**; do not mistakenly assume a client must already have an AT before calling the token endpoint the first time.

### 7.3. HTTP Request with DPoP

```http
GET /orders/101 HTTP/1.1
Host: orders.example.com
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof-jwt>
```

Distinguish clearly:

- `Authorization: DPoP ...`: token presented under the DPoP authentication scheme.
- `DPoP: ...`: separate **proof JWS** bound to method/URI/token.
- The JWT in the `DPoP` header can be regenerated for every request; **the AT usually remains the same across requests** while still valid.
- An already-used proof **must not be replayed** just because the client is calling the same URI again. The client must generate a fresh proof with a different `jti`.

If an RS supports both Bearer and DPoP, policy must distinguish AT types/bindings. **Never downgrade** an AT carrying `cnf.jkt` to Bearer just because the proof is missing or fails verification.

### 7.4. Computing `ath`

`ath` is computed as:

```text
ath = BASE64URL-ENCODE(
        SHA-256(ASCII(access_token_value))
      )
      with no padding
```

Here `access_token_value` is the **credential string sent with the request**, **not** the decoded JWT payload, AT `jti`, JWT signature, or a user ID.

Java illustration:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

String calculateAth(String rawAccessToken) throws Exception {
    byte[] bytes = rawAccessToken.getBytes(StandardCharsets.US_ASCII);
    byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
    return Base64.getUrlEncoder().withoutPadding().encodeToString(digest);
}

// Test example: rsAth must equal "ath" claim in VERIFIED DPoP proof.
boolean sameAth = MessageDigest.isEqual(
    calculatedAth.getBytes(StandardCharsets.US_ASCII),
    verifiedProofAth.getBytes(StandardCharsets.US_ASCII)
);
```

**Never trust the `ath` claim before verifying the proof's signature.** In production, use a **vetted DPoP/JWT library** rather than hand-rolling JOSE, as key/algorithm/URI normalization details are error-prone. Never print real ATs in unit test logs.

### 7.5. JWK Thumbprint and `cnf.jkt`

The AS binds the AT to the public key via a **JWK thumbprint** computed per **RFC 7638**:

```json
{
  "iss": "https://identity.example.com",
  "aud": "api://orders",
  "scope": "orders:read",
  "exp": 1800000900,
  "cnf": {
    "jkt": "<rfc7638-jwk-thumbprint-of-proof-key>"
  }
}
```

This is an illustrative AT payload; the AT can be a JWT or opaque with matching trusted introspection metadata. `jkt` is not the raw public/private key; it is the **thumbprint of the public JWK** in canonical representation.

The RS must:

1. Verify the AT via issuer/key/claims or trusted introspection; check `aud`/`exp`/token type.
2. Obtain **`cnf.jkt` reliably from the token** or AS introspection result, **not** from self-asserted query/body/headers.
3. Verify the DPoP proof signature against the public `jwk` embedded in the proof header.
4. Compute the JWK thumbprint of the verified public key and compare it with `cnf.jkt`.
5. Check `htm`, `htu`, `iat`, `ath`, `jti`, and `nonce` when policy requires.

If an attacker creates a proof with **the attacker's own private key**, the proof signature may be completely valid, yet **`jkt` differs from the AT**, so the RS **must reject it**.

### 7.6. `htu`: URL, Query, Fragment, and Proxies

`htu` is bound to the target HTTP URI per RFC 9449 normalization rules; **query and fragment components are excluded from `htu`**. For example:

```text
HTTP request:
  GET https://orders.example.com/orders/101?view=summary

DPoP htm:
  GET

DPoP htu:
  https://orders.example.com/orders/101

Do not use:
  https://orders.example.com/orders/101?view=summary
```

**Consequence:** the proof does not directly bind **query parameters, request body, or business intent**. Two requests can share `htm`/`htu` with different queries/bodies; a replay cache and **business-operation replay defenses** are still required. This is especially critical for `POST`, payments, or privilege transfers.

When running behind a **reverse proxy / load balancer**:

- The RS must reconstruct the accurate **external HTTP target URI** from a trusted proxy chain.
- Never use unauthenticated client-supplied `X-Forwarded-Host`/`Forwarded` headers to determine `htu`, preventing host/header spoofing.
- You may need to configure scheme `https`, host, port, and path rewrites per trusted gateway metadata.
- If path rewriting makes the RS validate against an internal URL `http://service:8080` instead of `https://orders.example.com`, legitimate client DPoP proofs will be rejected or invite unsafe workarounds.

**Never "fix DPoP errors" by disabling `htu` checks altogether.** Fix proxy trust and canonicalization, and add tests for redirects, ports, paths, and real routes.

### 7.7. `iat` and Time Bounds

`iat` is generated right before the request. The RS must reject proofs that are too old or too far in the future outside the **freshness window / clock skew policy**. Never check only the signature and omit timestamp validation:

```text
Client time: 10:00:05
Proof iat:   10:00:05
RS time:     10:00:06 -> may PASS if all other checks PASS

Replay proof from 09:00:00 at 10:00:06
  -> must be rejected once past allowed window.
```

A wide window tolerates clock skew and slow networks but increases **how long `jti` must be remembered to stop proof replay**. A narrow window reduces risk but increases false rejections if clocks drift. A **server-issued nonce** can help enforce freshness/liveness, especially when client clocks are unreliable.

### 7.8. Nonce: Distinct from `jti`

**`jti`** is generated by the client to identify a **specific proof** and assist replay detection. **`nonce`** may be **issued by the AS/RS** to require the client to respond with a proof carrying that nonce. They are **not interchangeable**.

- A server-issued nonce can be **reused across multiple distinct proofs** within the server's allowed window; do not assume `nonce` is always single-use.
- Every new proof still needs a fresh `jti`.
- The AS and RS may use independent nonces; **do not assume a token endpoint nonce is accepted at the Orders API**.
- When a server requires a nonce, the client must create a **new proof** carrying the valid nonce; you cannot patch the payload of an already-signed proof.
- Never accept a client-invented arbitrary nonce as proof of a server challenge.

### 7.9. Error Response When the Server Requires a DPoP Nonce

A typical flow:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <resource-server-generated-nonce>
Cache-Control: no-store
```

The client must create a fresh proof with that `nonce`, a fresh `jti`, and matching `htm`/`htu`/`ath`, then resend the request **per the API's retry policy**. At the AS token endpoint, `use_dpop_nonce` can appear as an OAuth error response accompanied by `DPoP-Nonce` per RFC 9449.

**Do not blindly retry a non-idempotent POST** when the outcome of the prior request is unknown. Under standard nonce requirements, the server typically rejects the un-nonced request before executing business logic, yet network/path failures still require idempotency and correlation. Never turn a nonce challenge into a bypass for `jti` replay detection.

## 8. DPoP `jti` Replay Cache: Single-Use Enforcement at Distributed Scale

Each proof JWT must have a `jti` that is sufficiently random/unique within the context of its signing key. The RS must check **whether a proof ID has already been validly accepted/seen** to prevent reusing the proof while it remains acceptable.

### 8.1. Replay Cache Key

An illustrative internal key:

```text
proof_cache_key =
  HMAC(cache_secret,
    trusted_issuer + "|" + key_thumbprint + "|" + proof_jti)

value: accepted_at, proof_expiry_deadline, optional RS context
```

Key design can vary by architecture and RS partitioning; the critical invariant is that **the same proof under the same key/context cannot be re-accepted across multiple nodes serving the same resource**. Do not use `jti` without key/issuer namespacing and mix issuers/tenants; and do not let clients pick namespaces to evade checks.

**A `jti` replay cache differs from an AT `jti` denylist.** An AT can still be used repeatedly with **different proofs**; only an already-used proof is rejected.

### 8.2. Atomic Check-and-Insert Is Mandatory to Prevent Races

Counterexample:

```text
Node A: GET proof:jti = not found
Node B: GET proof:jti = not found
Node A: SET proof:jti = seen -> accept
Node B: SET proof:jti = seen -> accept

Result: the same proof is accepted twice.
```

You need an **atomic test-and-insert** operation on an appropriate shared store—such as Redis `SET key value NX PX ttl`, a database unique constraint, or an anti-replay service with equivalent isolation:

```text
Node A: INSERT_IF_ABSENT(proof_key, expiry) -> CREATED -> proceed.
Node B: INSERT_IF_ABSENT(proof_key, expiry) -> EXISTS  -> REJECT replay.
```

Never use a static `HashSet` or `ConcurrentHashMap` inside a single JVM when running multiple RS instances behind a load balancer; other nodes will not see used proofs.

### 8.3. Replay Cache TTL Must Cover the Full Acceptance Window

If the RS allows proof `iat` values up to 120 seconds in the past plus clock skew, the "seen" entry must survive at least **until that proof can no longer be accepted by any relevant node**.

```text
proofAcceptedAt = now
proofIat        = verified iat
latestAllowedUse = proofIat + serverFreshnessWindow + permittedSkew

cacheTtl = max(latestAllowedUse - now, 0) + safetyMargin
```

This is an **illustrative formula**, not a mandatory RFC formula. When using server nonces with separate lifetimes, TTL and replay semantics must reflect the **actual window in which the same proof remains acceptable to validators**, rather than borrowing the AT's TTL for the replay cache.

**Never evict a proof `jti` too early**: if a proof remains inside its freshness window after the cache entry is evicted, an attacker can replay it.

### 8.4. When Should `jti` Be Marked Used?

Safe ordering:

1. Enforce header/proof size limits to prevent DoS; parse JOSE with a safe library.
2. Verify signature, algorithm, key parameters, and proof type.
3. Verify the AT was issued for the resource/client, `cnf.jkt` binding, and `ath`.
4. Verify `htm`, `htu`, `iat`, and `nonce` when used.
5. **Atomically reserve `jti`** in the replay store before passing the request to business logic.
6. Check scope/object authorization per policy before allowing the operation.

A proof with an invalid signature must not arbitrarily **poison the replay cache** with an attacker-supplied `jti` to block valid client proofs. Rate limiting and traffic protection sit outside verified-proof `jti` uniqueness.

**Trade-off:** if a request carries a valid proof but later fails business authorization, the system may already have consumed the proof; the client should mint a fresh proof on retry. **Do not arbitrarily roll back `jti` reservations after a request timeout**, as that can allow an old proof to be reused. Rules must be consistent across nodes and retry policies.

### 8.5. When the Replay Store Is Unavailable

In strict DPoP replay-detection mode:

```text
ReplayState = SEEN    -> reject proof.
ReplayState = NEW     -> may proceed if all checks PASS.
ReplayState = UNKNOWN -> do not silently accept.
```

If Redis/DB cannot return an atomic insert outcome, **fail closed** with an appropriate infrastructure error or a fallback explicitly designed for the threat model. Never "temporarily skip replay checks" via `catch (Exception) { return allow; }`.

With an event bus or replicated store lacking strong consistency, two nodes can both accept a proof before replication finishes. That can violate anti-replay SLOs; enforce consistency **at atomic reservation time**, not merely via eventual invalidation.

### 8.6. Key Rotation, Rate Limits, and Cache Resources

An attacker holding a key or client runtime could send many validly signed proofs with different `jti` values to overload the replay store. A replay cache **does not replace rate limiting and abuse detection**:

- Rate-limit requests by client/key/resource/tenant using reliable signals.
- Bound JWT/JWK sizes, allowed algorithms, and the freshness window.
- Configure TTL/eviction policies so active markers are never dropped prematurely.
- Derive cache key namespaces from **verified thumbprints**, never raw unvalidated user-supplied JWKs/strings.
- Manage signing key rotation and token binding: when a client generates a new key, ATs bound to the old key do not automatically transfer to the new key; a new token must be obtained per AS profile.

## 9. mTLS Certificate-Bound Access Tokens

**RFC 8705** specifies mutual-TLS client authentication and certificate-bound access tokens. When the AS issues a token **bound to a client certificate**, the RS must check that the credential presented on the mTLS connection matches the certificate bound to the AT.

### 9.1. Certificate Thumbprint in the Token

An illustrative JWT AT contains:

```json
{
  "iss": "https://identity.example.com",
  "aud": "api://orders",
  "exp": 1800000900,
  "scope": "orders:read",
  "cnf": {
    "x5t#S256": "<base64url-sha256-of-client-leaf-certificate-der>"
  }
}
```

`x5t#S256` is the SHA-256 thumbprint of the certificate per profile; it is not a private key or proof `jti`. Opaque tokens can carry equivalent binding metadata via introspection.

### 9.2. mTLS-Bound AT Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client with private key + certificate
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Token request over mTLS / auth per registration
    AS->>AS: Verify client/grant and cert binding
    AS-->>C: AT with cnf.x5t#S256
    C->>RS: TLS client auth + Authorization Bearer AT
    RS->>RS: Verify AT issuer/aud/time/scope
    RS->>RS: Verify presented TLS client cert<br/>thumbprint == AT.cnf.x5t#S256
    RS-->>C: Allow if object policy PASS
```

**mTLS certificate-bound tokens and mTLS client authentication are related but distinct.** An AS can use mTLS to authenticate a client per registration; the token must still be **issued with the binding**, and the RS must enforce that binding to mitigate token replay.

### 9.3. Reverse Proxy / TLS Termination

If mTLS terminates at an API gateway, backend RSs do not directly see the TLS client certificate. The RS must trust certificate identity only when forwarded by an **authenticated gateway** over a protected internal channel, using appropriate header signing/trust policies and **stripping all client-supplied forwarded-cert headers**.

If an attacker can inject an `X-Client-Cert` header and the RS treats it as an authenticated certificate, **sender-constraining is bypassed**. Simply checking "header contains matching thumbprint" does not replace TLS client proof of private-key possession.

### 9.4. How Do mTLS and DPoP Differ?

| Characteristic | DPoP | mTLS Certificate-Bound AT |
| --- | --- | --- |
| Proof of key possession | Signed JWT proof per HTTP request. | TLS client certificate/private-key possession on the mTLS channel. |
| Token binding | `cnf.jkt` JWK thumbprint. | `cnf.x5t#S256` certificate thumbprint. |
| Request binding | `htm`/`htu`/`ath`/`iat`/`jti`/nonce in proof. | Binds token to cert via TLS; no DPoP proof `jti`. |
| Proof ID replay cache | Required when defending against DPoP proof reuse. | No DPoP `jti` to store; TLS protocol and cert binding differ. |
| Browser/public-client ergonomics | Usable with Web Crypto/JS or native keys; still needs XSS threat model. | Requires client cert/mTLS management and proxy/network support. |
| If only the AT string leaks | Attacker without private key generally cannot use it. | Attacker without client private key/cert channel generally cannot use it. |
| If attacker controls key/runtime | Can mint fresh proofs. | Can present matching cert. |
| Replaces token revocation? | **No**. | **No**. |

**Never deploy DPoP/mTLS "on paper" while the RS still accepts the same token in unbound Bearer mode.** Tests must verify **server enforcement**, not merely that the token response includes `cnf`.

## 10. Cross-Resource Replay, Token Forwarding, and Multiple APIs

A copied access token cannot only be replayed at the **same API**; it can also be carried over to **another API** if Resource Servers misconfigure audience, scope, or token-purpose checks.

### 10.1. Audience Is the First Boundary

Example:

```text
Orders API  => audience api://orders
Billing API => audience api://billing

AT1:
  iss   = https://identity.example.com
  aud   = api://orders
  scope = orders:read

Correct:
  GET Orders + AT1 -> may be processed if authorized.
  GET Billing + AT1 -> reject wrong audience.
```

If Billing checks only `iss`, signature, and `exp` while **skipping `aud`**, an Orders token becomes a misplaced credential. DPoP `htu` helps bind a proof to a URL, yet **does not replace audience validation**. If an attacker or client holds the **DPoP signing key**, they can craft a new proof for Billing and exploit an RS that ignores audience.

### 10.2. Avoid Forwarding the Same Bearer AT Across Multiple Hops

Architecture:

```text
Browser -> BFF -> Orders API -> Billing API
```

**Anti-pattern:** the BFF sends an AT intended for Orders to the Orders API, and Orders forwards **that same token** to Billing. Billing trusts the JWT because the same AS signed it, even though `aud` targets Orders. This creates **token forwarding/substitution** and increases the number of places holding the credential.

Better design:

- The client requests ATs with the **appropriate resource indicator/audience** per RS when the AS supports it (RFC 8707).
- For delegated API-to-API calls, consider **OAuth Token Exchange (RFC 8693)** if supported by the AS, constraining audience/scope and subject/actor delegation appropriately.
- Each RS checks token type, issuer, audience, scope, client/actor, and owner/tenant/object policy.
- Never pass raw ATs in requests or logs to untrusted downstream services.

**Replay protection must be enforced everywhere a token is actually accepted.** Enforcing DPoP at Orders while Billing allows Bearer fallback leaves a bypass.

### 10.3. Multiple RS Instances Behind One Endpoint

A load balancer distributes two requests carrying the **same DPoP proof** to nodes A and B:

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker with AT + old proof
    participant LB as API Load Balancer
    participant R1 as Orders RS Node 1
    participant R2 as Orders RS Node 2
    participant S as Shared Replay Store
    A->>LB: GET /orders + AT1 + proof P1
    LB->>R1: Forward P1
    A->>LB: Replay GET + AT1 + P1
    LB->>R2: Forward P1
    par Node 1
      R1->>S: Atomic reserve key(K,jti P1)
      S-->>R1: CREATED
    and Node 2
      R2->>S: Atomic reserve same key
      S-->>R2: ALREADY_EXISTS
    end
    R1-->>LB: May proceed if all checks PASS
    R2-->>LB: Reject replay
```

If each RS node uses separate local memory, **both** can accept proof `P1`. Never use an eventually consistent replicated cache when strict uniqueness is required without atomic reservation / strong consistency on the exact key.

### 10.4. Do Different RSs Need a Shared Replay Store?

If proof `htu` binds to RS A's hostname/path, RS B with a different URL rejects it immediately on `htu`. However, if multiple pods/gateways serve the **same external URI**, they **must share a uniqueness mechanism** for proofs accepted at that URI. With aliases, routes, or proxy rewrites, define the exact acceptance scope of a proof; never assume "one store per host" if two hosts canonicalize to the same target.

## 11. Business HTTP Request Replay: Separate Idempotency Is Required

DPoP proves private-key possession and limits reuse of the **same proof**. It **does not** prove a business request has never been processed before.

### 11.1. Two Valid Proofs, Same Transaction

```text
POST /payments
  Authorization: DPoP AT1
  DPoP proof P1 (jti=proof-1)
  body: pay 100 USD to merchant A

POST /payments
  Authorization: DPoP AT1
  DPoP proof P2 (jti=proof-2)
  body: pay 100 USD to merchant A

P1 and P2 both have valid signature/ath/htu/htm.
=> Both can PASS token replay protection.
=> Without business double-submit defense, two transactions may be created.
```

The solution is **business idempotency**: requests carry a dedicated key bound to **principal/client/operation/payload** and persisted with a transactional unique constraint, returning the prior outcome or an appropriate error on retry.

```http
POST /payments HTTP/1.1
Host: payments.example.com
Authorization: DPoP <payments-access-token>
DPoP: <new-proof-for-this-request>
Idempotency-Key: payment-attempt-84bf
Content-Type: application/json

{"invoice_id":"inv-42","amount_minor":10000,"currency":"USD"}
```

**`Idempotency-Key` in this example is an API contract**, not a mandatory part of DPoP/OAuth. The API must handle same-key **different-body** requests per policy and ensure atomic unique inserts with business commits.

### 11.2. Why Not Put a Body Hash in `ath`?

DPoP's `ath` **must be the hash of the access token**, **not the HTTP request body**. Replacing it with a body hash breaks the protocol. If an application needs integrity/anti-replay for business payloads, use idempotency keys, message signing, or a carefully evaluated separate protocol; **never alter the semantics of DPoP `ath`**.

### 11.3. Legitimate Retries and Fresh Proofs

When the network drops a connection:

```text
Client sends POST with proof P1.
RS reserved jti(P1) and may have executed business logic.
HTTP response is lost.

Client retries with the exact same P1:
  RS rejects due to duplicate proof jti (correct DPoP replay policy).

Client retries with a fresh proof P2:
  DPoP can PASS.
  Business idempotency must decide whether to execute or return the prior result.
```

**Do not disable replay checks just to make client retries "easier."** The client generates a fresh proof for the retry, and the business server uses idempotency/correlation. Even a safe HTTP GET should generate a fresh proof on retry so the `jti` cache does not reject it.

### 11.4. An Attacker Holding the Private Key Remains a Threat

If an attacker compromises the client runtime or DPoP private key, they can mint `P2`, `P3`, ... with different `jti` values for new requests. **DPoP cannot stop an attacker holding a valid key from issuing "fresh" requests.** Additional defenses:

- Key isolation / hardware-backed keys where supported by the platform and suitable for the threat model.
- JS runtime/XSS protection, malware defense, and strict permissions.
- Rate limiting / behavioral anomaly detection and step-up for sensitive actions.
- AT/RT revocation, rotating/re-enrolling client keys/sessions after compromise.
- Business-level authorization/idempotency, transaction limits, and auditing.

## 12. Java Pseudocode: Resource Server Verifying DPoP in the Right Order

This is **educational pseudocode**, not Spring Security/JOSE configuration ready to copy-paste into production. Use a vetted DPoP library and avoid hand-rolling JWT cryptography or URL canonicalization unnecessarily.

### 12.1. DPoP Request Verifier

```java
// PSEUDOCODE: classes/helpers named to illustrate security boundaries.
AuthorizationDecision verifyDpopRequest(
        HttpRequest request,
        Resource resource,
        Operation operation) {

    // Reject multiple ambiguous credentials.
    String rawAt = bearerResolver.requireSingleDpopAuthorization(request);
    String rawProof = requireSingleDpopHeader(request);
    enforceTokenAndProofSizeLimits(rawAt, rawProof);

    // Verify AT first: JWT trust policy or trusted introspection.
    VerifiedAccessToken at = accessTokenVerifier.verify(rawAt);
    requireExpectedIssuer(at, "https://identity.example.com");
    requireExpectedAudience(at, "api://orders");
    requireAccessTokenKind(at);
    requireTokenTimeWindow(at);          // exp, nbf, time policy
    requireNotRevokedUnderPolicy(at);
    requireDpopSenderConstraint(at);     // trusted cnf.jkt

    // JOSE proof must be signed by key in protected header,
    // using an allowlisted asymmetric alg and valid public JWK.
    VerifiedDpopProof proof = dpopJoseVerifier.verify(rawProof);
    requireEqual(proof.typ(), "dpop+jwt");
    requireAllowedAsymmetricAlgorithm(proof.algorithm());
    requireNoPrivateJwkParameters(proof.publicJwk());

    String proofJkt = trustedRfc7638Thumbprint(proof.publicJwk());
    requireConstantTimeEqual(at.cnfJkt(), proofJkt);

    requireEqual(proof.htm(), request.method().toUpperCase());
    String externalTarget = trustedExternalUriCanonicalizer
        .withoutQueryAndFragment(request);
    requireEqual(proof.htu(), externalTarget);

    requireFreshIat(proof.iat(), trustedClock.instant(), dpopWindowPolicy);
    requireNonceIfRequired(
        proof.nonce(), expectedRsNoncePolicy, proofJkt, request);

    String expectedAth = sha256Base64UrlNoPadding(rawAt);
    requireConstantTimeEqual(proof.ath(), expectedAth);
    requireUnpredictableJtiSyntax(proof.jti());

    // Atomic reserve MUST happen before starting business operations.
    String replayKey = replayKeyDeriver.derive(
        at.issuer(), proofJkt, proof.jti());
    Duration ttl = replayWindowPolicy.remainingValidity(proof, request);
    boolean reserved = proofReplayStore.insertIfAbsent(replayKey, ttl);
    if (!reserved) {
        throw new ReplayedDpopProofException();
    }

    // Token sender validity does not replace object-level authorization.
    requireScope(at.scopes(), operation.requiredScope());
    requireSubjectTenantObjectPermission(
        at.subject(), resource, operation);
    return AuthorizationDecision.allow();
}
```

**Explanation:**

1. The request carries **one AT under the DPoP scheme** and **one DPoP proof**; duplicate headers or ambiguous credentials are rejected.
2. The AT is verified for **trusted issuer, audience, timestamps, token purpose, and revocation**.
3. The proof is verified for signature/JOSE and public JWK.
4. The RS checks that the **public-key thumbprint equals the verified AT's `cnf.jkt`**.
5. The RS checks **`htm`/`htu`/`iat`/`ath`/nonce** against the actual request, never independent client-asserted values.
6. Atomic check-and-insert on `jti` blocks proof replay; a store query failure **must never turn into allow**.
7. Scopes and **owner/tenant/object-level authorization** are still enforced afterward.

**Regarding ordering errors:** the snippet deliberately runs `requireNotRevokedUnderPolicy` and `requireDpopSenderConstraint` before the proof cache, reducing the risk of outsiders poisoning the cache with malformed proofs. An implementation may reorder some steps for performance, but must preserve the invariant that **business processing never runs before the proof is verified and `jti` is atomically reserved**.

### 12.2. Atomic Replay Store Interface

```java
// Pseudocode, NOT a specific Redis library API.
interface ProofReplayStore {
    // true: key created for the first time, false: key already existed.
    // Backend failure: THROW, do not return true by default.
    boolean insertIfAbsent(String replayKey, Duration ttl);
}

boolean insertIfAbsent(String key, Duration ttl) {
    if (ttl.isZero() || ttl.isNegative()) {
        throw new InvalidProofLifetimeException();
    }
    // Equivalent to Redis SET key '1' NX PX ttlMillis:
    // must be one atomic operation, not GET then SET.
    return trustedDistributedCache.atomicSetNxWithTtl(key, ttl);
}
```

**Never convert a Redis/DB connection exception into `true`.** If uniqueness cannot be established, a strict RS policy must fail closed or use a vetted safe fallback. Never use a local `HashSet` as cluster-wide proof.

### 12.3. BFF Using DPoP: Who Holds the Signing Key?

In a **server-side BFF**, the BFF can keep DPoP signing keys and RTs inside a server-side token vault and sign proofs when calling the RS; the browser holds only a session cookie.

```text
Browser:
  Cookie __Host-session (HttpOnly, Secure, SameSite)
      |
      v
BFF:
  Verify session + CSRF + authorization
  Token vault: AT bound to Key K
  Protected key store: private key K
  Generate fresh proof jti/htu/htm/iat/ath
      |
      v
Resource Server:
  Verify AT + proof + jti replay cache + object policy
```

**Advantage:** JS XSS cannot trivially read raw ATs, RTs, or keys kept server-side. **Limitation:** XSS can abuse the active session to send requests to the BFF; the BFF still needs CSRF protection, authorization, rate limiting, and XSS defense. If the backend or key vault is compromised, DPoP cannot save it alone.

### 12.4. Java Client Creating Proofs Properly

The code below **only illustrates inputs to an existing DPoP proof generator**—do not hand-roll JWS signing:

```java
// PSEUDOCODE - use an OAuth DPoP/JOSE library supporting RFC 9449.
String accessToken = tokenVault.currentAccessToken();
PrivateKeyRef key = keyVault.forTokenBinding(accessToken);

DpopProof proof = trustedDpopLibrary.signProof(
    key,
    "GET",
    URI.create("https://orders.example.com/orders/101"),
    trustedClock.instant(),
    secureRandom.newUnpredictableIdentifier(), // distinct jti per proof
    sha256Base64UrlNoPadding(accessToken),      // ath
    nonceCache.currentRsNonceIfRequired()
);

HttpRequest request = HttpRequest.get(
    "https://orders.example.com/orders/101");
request.setHeader("Authorization", "DPoP " + accessToken);
request.setHeader("DPoP", proof.compactJws());
httpClient.sendOverTls(request);
```

The library must generate the proper `typ`/public `jwk`, `htm`/`htu` canonicalization, and sign with the private key matching the AT binding. **Never export private keys to logs** just to build manual proofs in app code. When the server returns a nonce challenge, the client generates a **new** proof with the new nonce rather than reusing the old proof.

### 12.5. Directional Spring Security Integration

If a Java application uses Spring Security Resource Server:

- Use a standard **JWT decoder** or **opaque token introspector** to verify the AT first.
- The DPoP validator/filter must read **`Authorization: DPoP` together with the `DPoP` header**, not just rely on the default `BearerTokenAuthenticationFilter` and skip binding.
- Execute **proof JOSE validation + `cnf.jkt` + `ath`/`htm`/`htu`/`iat`/nonce + atomic replay cache** before letting controllers run.
- Handle errors as **DPoP challenge/authentication failures** without echoing raw proofs or ATs.
- The RS still enforces authorization by scopes and owner/tenant/object through method/service policies.
- Check **actual RFC 9449 support in your library version**; filter names and DSLs change across versions, so never copy assumed method names into production.

**Do not treat parsing `cnf.jkt` from a JWT as supporting DPoP.** The proof JWT and replay cache must be fully validated.

## 13. HTTP Error Handling: Invalid Tokens, Invalid Proofs, Nonces, and Infrastructure

Protocol responses tell clients whether to generate a fresh proof, request a new token, stop, or retry safely. Do not conflate access token, proof, and business authorization errors.

### 13.1. Invalid or Revoked AT

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_token"}
```

Bearer token APIs may respond with `WWW-Authenticate: Bearer` instead of DPoP; **the scheme must match the protection mechanism of the RS**. `invalid_token` can indicate an expired, revoked, wrong-audience/issuer, or inactive AT—it **does not conclusively prove replay**.

### 13.2. Invalid Proof

A DPoP proof with a bad signature, mismatched `htu`, wrong `ath`, already-used `jti`, or mismatched `cnf.jkt` **must be rejected before any business operation**. At the token endpoint, RFC 9449 defines errors such as `invalid_dpop_proof`; at the Resource Server, the OAuth challenge/status follows RFC 9449 and the applicable profile.

Clients must never work around errors by **dropping the `DPoP` header and sending the AT as Bearer**. If key binding fails, fix registration/key/token issuance or halt the request.

### 13.3. Nonce Challenge and Retry

If the RS requires a nonce:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <server-nonce>
Cache-Control: no-store
```

The client mints a fresh proof with the requested `nonce`, a fresh `jti`, fresh timestamp, and accurate `ath` for the AT, then retries **if a business retry is safe**. At the token endpoint, the challenge may be HTTP 400 with `error=use_dpop_nonce` and a `DPoP-Nonce` response header.

**Never accept a nonce from an untrusted site** to redirect AT-bearing requests or replace the issuer. A nonce is protocol data issued by a legitimate server, never a reason for the client to change its target URL.

### 13.4. Valid Token, Insufficient Permissions

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: DPoP error="insufficient_scope"
Content-Type: application/json

{"error":"insufficient_scope"}
```

This is an **authorization failure**, distinct from token/proof replay. The AT and proof may be valid while the operation needs `orders:write` and the token only holds `orders:read`. When object/tenant permission is missing, the RS may return 403/404 per anti-enumeration policy. **Minting a proof with a new `jti` cannot create missing scopes or permissions.**

### 13.5. Replay Store / Introspection Unavailable

If a strict RS cannot verify `jti` uniqueness or token revocation state due to a backend failure, the request must **fail closed**, e.g., returning an infrastructure error like `503 Service Unavailable` with a safe correlation ID; never assume the proof is "unseen."

```java
// ANTI-PATTERN: unsafe under strict replay policy.
boolean firstUse(String proofKey) {
    try {
        return replayStore.insertIfAbsent(proofKey, cacheTtl);
    } catch (Exception unavailable) {
        return true; // FAIL OPEN: outage disables anti-replay.
    }
}
```

Clients should retry with backoff per policy, **generate a fresh proof**, manage POST idempotency, and avoid refreshing tokens just because the RS returned 503.

### 13.6. Error Decision Table

| Signal | Failing Layer | Client / RS Handling |
| --- | --- | --- |
| `401 invalid_token` | AT invalid/expired/revoked per RS policy. | Stop using old AT; if grant/RT is valid, refresh per flow without infinite loops. |
| Bad proof signature/`ath`/`htu`/`cnf.jkt`. | DPoP proof / token binding. | Reject without Bearer fallback; fix key/token/request. |
| Already-seen proof `jti`. | Proof replay detection. | Reject old proof; legitimate client mints a fresh proof for a new request. |
| `use_dpop_nonce`. | Server requires nonce. | Obtain nonce from proper server, mint fresh proof; retry safely. |
| `403 insufficient_scope`. | Insufficient OAuth scope. | Obtain new permissions/grant if appropriate; a fresh proof does not fix it. |
| `403/404` from owner/tenant/object policy. | Business authorization. | Deny access; do not leak forbidden objects. |
| `503` replay/check backend unavailable. | Verification infrastructure. | Fail closed; retry/backoff, never let the request through. |
| `400 invalid_grant` at AS refresh. | Invalid/expired/revoked RT/grant. | Halt old refresh flow; evaluate re-authorization. |

**Never return an error claiming "access token is under attack" from a single duplicate `jti`**: it could be a client retry reusing a proof after a timeout. Audits should log neutral events and investigate in context without publishing PII or tokens prematurely.

## 14. Anomaly Detection and Replay Auditing

With **Bearer ATs**, seeing the same token used repeatedly is **normal**. Therefore, you cannot write a detection rule like "second appearance of `jti` = replay attack." Multiple signals, a threat model, and investigation are needed while protecting privacy.

### 14.1. Potentially Useful Signals

| Signal | What It May Suggest | Why It Is Inconclusive Alone |
| --- | --- | --- |
| Same Bearer AT used from distant locations/IPs too quickly. | AT copied to another host. | VPNs, mobile networks, NAT, proxies/CDNs, IPv6 rotation can be legitimate. |
| Same AT seen across multiple unfamiliar user agents/devices. | Token shared or stolen. | User-Agent can be spoofed; BFF/gateways share UAs. |
| Requests continue shortly after AT revocation. | Attacker holds copy or client has stale cache/retry bug. | System may still have stale revocation caches. |
| Duplicate DPoP proof `jti` for a key inside replay window. | Proof resent/replayed. | Client retrying after timeout may resend the same proof due to a bug. |
| DPoP proof `cnf.jkt` differs from AT. | Swapped proof/token or client key desync. | Client rotated keys without requesting a new AT. |
| Mismatched proof `htm`/`htu`/`ath`. | Token substitution, wrong forwarding, tampered traffic. | Reverse proxy canonicalization or client bugs also cause false positives. |
| Proof `iat` too old or too far in the future. | Old proof replayed or clock tampering. | Clock drift or offline devices also happen. |
| Surge of distinct `jti` values from the same client/key. | Attacker holds signing capability or automation abuse. | Legitimate batch workloads also generate many proofs. |
| Wrong-audience AT sent to multiple APIs. | Incorrect token forwarding or cross-resource substitution. | Misconfigured client integrations are also common. |

**Never treat IP/UA as cryptographic binding in place of DPoP/mTLS** when proof of possession is required. They are mutable risk signals and not trustworthy client identities.

### 14.2. Minimal Credential-Free Audit Event

Example:

```json
{
  "event_type": "DPOP_PROOF_REPLAY_REJECTED",
  "event_id": "evt-8b4d",
  "correlation_id": "req-c31e",
  "issuer": "https://identity.example.com",
  "resource": "api://orders",
  "oauth_client_ref": "portal-bff",
  "proof_key_ref": "hmac-ref-key-8d",
  "proof_jti_ref": "hmac-ref-jti-13a",
  "token_ref": "hmac-ref-at-a21",
  "failure_class": "PROOF_JTI_ALREADY_SEEN",
  "occurred_at": "2027-02-10T10:01:02Z"
}
```

This schema is **system-specific for illustration**, not a mandatory RFC 9449 event. References/token identifiers must be access-controlled, bounded by TTL/retention, and never usable as bearer credentials. **Never write raw ATs, raw DPoP proofs, private keys, cookies, refresh tokens, `Authorization` headers, or session IDs** to audits.

### 14.3. Redaction Along the Path

- **API Gateway / Reverse proxy:** disable logging `Authorization` and `DPoP` headers on public paths; avoid full request dumps.
- **APM/tracing:** filter headers/bodies/queries so signed proofs and bearer tokens never enter span attributes.
- **Java HTTP client/server:** sanitize exceptions, debug loggers, HTTP wire logging, and distributed tracing.
- **Browser/SPA:** never print ATs, RTs, private JWKs, or proof JWTs to console, analytics, crash reports, or `localStorage` monitors.
- **Message queues / replay stores:** store controlled HMAC references/IDs; never emit raw proofs or ATs as events.
- **Support/incident tools:** use correlation IDs and safe references; never ask users to screenshot tokens.

Even though a `DPoP` proof is very short-lived, it can still be replayed **within its validity window**, so **never treat a proof JWT as harmless data safe for public logs**.

### 14.4. Meaningful Metrics and Alerts

```text
dpop_proof_verification_failures_total{reason="invalid_signature"}
dpop_proof_verification_failures_total{reason="ath_mismatch"}
dpop_proof_verification_failures_total{reason="htu_mismatch"}
dpop_proof_replay_rejections_total{resource="orders"}
dpop_nonce_challenges_total{resource="orders"}
proof_replay_store_unavailable_total
replay_cache_atomic_insert_latency_ms
access_token_revoked_use_attempts_total
wrong_audience_token_rejections_total
```

These are **suggested metric names**, not mandatory RFC metrics. Labels should have low cardinality; **never put raw `jti`, ATs, subjects, IPs, or emails** directly into metric labels. When investigating a specific token/session, use access-controlled, retention-bounded audit events rather than public dashboards.

### 14.5. Investigating a Proof Replay

1. Determine whether the proof was verified (do not trust a `jti` from a JWT with a bad signature).
2. Check for legitimate client retries/timeouts.
3. Inspect RS nodes, replay store atomicity, TTLs, proxy rewriting, and nonce policies.
4. Assess AT/proof or private key/runtime leakage across issuers, clients, and resources.
5. If compromise is likely, revoke AT/RT family/grant/session per policy; issue fresh keys/tokens if necessary.
6. Audit safely and notify users/ops according to risk without exposing raw proofs or tokens.

**A duplicate `jti` does not automatically mean an attacker accessed data.** If the RS rejected it before business logic, the evidence shows an **attempt to re-present a proof**; distinguish detection from successful exploitation.

## 15. Case Studies: AT Replay Across Architectures

### 15.1. Bearer JWT Exposed via APM

**Context:** a confidential Java BFF sends `AT1` to Orders API. APM accidentally logs `Authorization: Bearer AT1`, with `aud=api://orders` and 15 minutes remaining before `exp`.

**Scenario:**

```text
T0  AS issues AT1 to BFF.
T1  BFF calls Orders API; APM logs AT1 by mistake.
T2  Attacker reads log and calls Orders with AT1.
T3  Orders verifies JWT signature/aud/exp -> PASS.
```

**Analysis:** the JWT `jti` does not stop replay; the RS cannot tell who owns `AT1`. To mitigate:

- Redact logs, secure APM, TLS, and token vaults.
- Restrict `aud` and `scope`, keep AT TTL short.
- Upon exposure, revoke AT at the AS **and ensure RS enforcement** (denylist/introspection/grant state), rather than merely scrubbing logs.
- Consider DPoP/mTLS for client-to-RS calls, keeping private keys/certs out of logs.
- Check whether `AT1` was used before revocation and enforce business object policies.

### 15.2. Valid JWT Sent to Billing API

`AT1` has `aud=api://orders`, yet Billing API trusts the same issuer. A client or attacker takes `AT1` to `/billing/invoices`. If Billing checks only signature/`exp` and **skips `aud`**, that is **cross-resource token substitution**.

**Fix:** Billing verifies its own audience, token type, and scope; use resource-bound ATs or token exchange if supported by the AS. A DPoP proof targeting Billing does not replace the `aud` check.

### 15.3. Same DPoP Proof Sent Twice Through a Load Balancer

An attacker holds `AT1` and a copied proof `P1` still inside its freshness window, and sends them concurrently to two Orders nodes:

```text
Node A: signature/ath/htu PASS; reserve (K, jti P1) -> success.
Node B: signature/ath/htu PASS; reserve same key -> already exists.

Node A may continue after scope/object policy.
Node B must reject replay before business operation.
```

If A and B use separate local caches, both can pass. Use a shared atomic store / unique constraint with appropriate consistency. **Cluster-wide proof anti-replay cannot be guaranteed by checking `iat` alone.**

### 15.4. Old DPoP Proof vs. Fresh `jti` by Key-Holding Attacker

An attacker compromises the SPA runtime / DPoP signing key. They mint a new proof `P2` with a different `jti`, valid `htu`/`ath`, and valid signature:

- **DPoP verification succeeds**, because the attacker holds valid signing capability.
- This is not reuse of `P1`; a `jti` replay cache does not solve key compromise.
- Limit blast radius by revoking the AT/RT family, rotating keys/bindings, fixing the XSS/malware, and reviewing user sessions.

Never promise that DPoP stops every XSS or endpoint malware attack.

### 15.5. Proxy Corrupting `htu`

A browser client creates a proof for `https://orders.example.com/orders/101`. The gateway forwards to `http://orders-service:8080/api/v1/orders/101`. The backend constructs `htu` from the internal URI and hits a mismatch.

**Never fix this by disabling `htu` validation.** Use trusted external target metadata, configure ingress/forwarded headers properly, test path rewrites/hosts/ports, and reject client-supplied spoofed forwarding headers.

### 15.6. Opaque AT with Stale Introspection Cache

A user reports AT exposure, and the AS marks the token inactive. An RS caching `active=true` for 300 seconds can keep accepting the AT until the cache expires unless invalidated.

**Lesson:** opaque tokens / introspection improve revocation management, **without guaranteeing instant blocking** if the RS relies on stale caches. On compromise, coordinate AS/RS cache invalidation, revocation SLOs, and incident response.

### 15.7. Payment Transaction Submitted Twice with Fresh Proofs

A legitimate client loses the response to a payment POST and retries with a new DPoP proof. Both proofs are valid, yet the API processes the payment twice without idempotency.

**Solution:** transaction ID / idempotency key, unique constraints, payload-conflict detection, and business policy. **DPoP prevents only part of credential/proof replay**, not transaction idempotency.

### 15.8. Refresh Token Exposed After AT Expires

An attacker uses `AT1` until `exp`, yet still holds `RT1`. If the AS allows refreshing, they obtain `AT2` and keep calling Orders.

**Controls:** RT rotation / sender constraint, reuse detection, token family/grant revocation on compromise; harden RT extraction from clients; when immediate cut-off is needed, address both issued ATs and new ATs across AS/RS policies. **AT replay protection cannot be evaluated in isolation from the RT lifecycle.**

### 15.9. DPoP Proof and Nonce Misused Between AS and RS

A client receives a nonce from the AS token endpoint and by default reuses that same nonce in proofs sent to Orders, which enforces its own nonce policy:

- The RS may return `use_dpop_nonce` to require a different nonce.
- The client must store nonces per **issuer/resource endpoint context**, never merging them into a single global variable.
- Still generate a fresh `jti` for every proof; a nonce may be reused if server policy allows.

Never assume a **nonce is always single-use** or **each request only needs a nonce without a `jti`**.

### 15.10. Multi-Tab SPA Accidentally Shares a Proof

Two tabs share an AT/key; the SDK caches a pre-built DPoP proof and both tabs send GETs with it:

```text
Tab A -> proof P1, jti=J1 -> RS accepts.
Tab B -> same proof P1, jti=J1 -> RS rejects replay.
```

This is a client bug. **Every request must generate a fresh proof JWT**; never cache/reuse raw proofs like an access token. When key storage/crypto is shared across tabs, random `jti` values must have strong entropy/uniqueness and fresh `iat` values; never use a counter that resets to 0 on reload.

## 16. Access Token Replay Test Matrix

Fixture setup:

```text
Issuer:             https://identity.example.com
OAuth client:       portal-bff
Orders API:         https://orders.example.com / aud=api://orders
Billing API:        https://billing.example.com / aud=api://billing
Token AT1:          DPoP-bound, cnf.jkt = thumbprint(K1.public)
Token AT2:          Bearer, same issuer, aud=api://orders only
Token AT3:          Opaque; AS introspection initially active=true
DPoP key K1:        Valid client private key
DPoP key K2:        Different private key generated by attacker
DPoP proof P1:      jti=J1, htm=GET, htu=Orders /orders/101
DPoP replay store:  Shared atomic check-and-insert
```

All tokens and keys are **synthetic fixtures**; never use production bearer tokens or private keys. Each test case must assert the **expected security property**, not just the HTTP status.

### 16.1. Bearer Tokens: Leakage, Audience, Scope, and Expiry

| Scenario | Expected Result |
| --- | --- |
| Legitimate client uses same Bearer `AT2` to GET Orders a first and second time. | Both may PASS if token is valid and object policy allows; **do not** treat repeated AT `jti` as an attack. |
| Attacker copies `AT2` from logs and calls Orders before `exp`. | An RS verifying only Bearer struggles to distinguish callers; test exposes risk and drives mitigations/revocation strategy. |
| `AT2` past `exp`. | RS rejects with `401 invalid_token` or corresponding token error. |
| JWT `AT2` with bad signature or disallowed `alg`. | RS rejects; never trust unverified claims. |
| `AT2` `iss` from unknown issuer. | RS rejects even if JWT format resembles a valid token. |
| `AT2` with `aud=api://orders` sent to Billing. | Billing rejects wrong audience; no cross-resource replay. |
| `AT2` has `scope=orders:read` calling PATCH requiring `orders:write`. | RS rejects `403 insufficient_scope` per profile. |
| `AT2` has sufficient scope but order belongs to another tenant. | Object-level authorization rejects; do not treat scope as blanket permission. |
| Opaque `AT3` AS introspection `active=false`. | RS rejects; do not serve stale positive cache past policy. |
| JWT `AT2` revoked at AS while RS validates purely offline. | Test documents AT remains usable until `exp`; never promise immediate revocation without RS state checks. |
| JWT `AT2` revoked and RS checks denylist properly. | RS rejects token even though signature and expiry still pass. |
| RT revoked while `AT2` remains unexpired. | Do not assume `AT2` is blocked; verify AS/RS policy explicitly. |
| Client puts raw Bearer AT in URL query/referrer. | Security test FAILS due to trivial credential leakage; fix transport/logging. |

### 16.2. DPoP: Proof, Binding, and Replay

| Scenario | Expected Result |
| --- | --- |
| `AT1 + P1` with valid key `K1`, `htm`/`htu`/`ath`, `iat`/nonce, unseen `jti`. | DPoP verification passes, then scope/object policy must still be checked. |
| Resend **exact `P1`** through another node inside freshness window. | Atomic replay cache rejects the second `jti=J1`. |
| Attacker holds only `AT1` and crafts proof with `K2`. | Proof may verify under `K2` but **`cnf.jkt` mismatches**; RS rejects. |
| Attacker holds `AT1` with no proof. | RS rejects; no Bearer fallback. |
| `AT1` bound to `K1` presented under `Authorization: Bearer`. | RS rejects token scheme/downgrade; never drop sender constraints. |
| Proof has wrong `typ` (e.g., ordinary JWT). | Reject proof type. |
| Proof uses `alg=none` or disallowed symmetric algorithm. | Reject JOSE algorithm; never accept self-declared keys. |
| Proof `jwk` contains private key fields. | Reject proof per validation policy; never leak keys. |
| Proof payload tampered after signing. | Signature verification fails. |
| Proof signed with `K1` while header `jwk` holds `K2`. | Signature verification / key mismatch; reject. |
| Proof for GET used on POST with same `htu`. | Reject `htm` mismatch. |
| Proof for Orders `/orders/101` used at `/orders/102`. | Reject `htu` mismatch. |
| Proof `htu` contains query/fragment violating DPoP normalization. | Reject/normalize per profile; never drop URL binding. |
| Two requests with different queries share `htm`/`htu` and **same `P1`**. | Proof `jti` reuse rejected; queries are not part of `htu`. |
| Two requests with different bodies use fresh proofs `P2`/`P3`. | DPoP may PASS; business idempotency/authorization handles double-submit. |
| `AT1` swapped for another AT while reusing old proof carrying `AT1`'s `ath`. | Reject `ath` mismatch. |
| Proof `ath` is SHA-256 of JWT payload instead of raw AT. | Reject `ath` mismatch. |
| Proof `iat` too old or too far in future. | Reject per freshness/clock policy. |
| Proof missing `jti` or failing `jti` validation. | Reject; cannot reliably prevent proof reuse. |
| Proof `jti=J1` hits two RS nodes simultaneously. | Only one atomic insert succeeds; no double acceptance. |
| Replay caches on two nodes are local-only. | Security test FAILS because the same proof can be accepted on multiple nodes. |
| Replay cache keyed only by `jti`, omitting issuer/key namespace. | Test catches collisions / cross-client DoS or mis-scoping. |
| Cache marker evicted before proof exits freshness window. | Test catches replay vulnerability; lengthen TTL. |
| Cache store timeout in strict anti-replay mode. | Fail closed / infrastructure error; do not silently accept proof. |
| Bad-signature proof with `jti=J1` sent before real proof. | Must not poison replay cache for legitimate proof. |
| RS requires nonce while proof omits it or has wrong nonce. | Return nonce challenge per profile; do not process business request. |
| Client receives `use_dpop_nonce` and sends new proof with nonce and fresh `jti`. | May PASS if all other checks pass and business retry is safe. |
| Client sends AS nonce to RS with its own nonce policy. | Reject nonce; must use endpoint-appropriate nonce. |
| Client uses same server-issued nonce across two proofs with different `jti`, while valid and allowed by server. | Do not automatically treat same nonce as proof replay; check `jti` separately. |
| RS receives two `DPoP` headers or ambiguous `Authorization`. | Reject request ambiguity / header smuggling per policy. |
| Reverse proxy rewrites scheme/path and RS builds wrong external `htu`. | Test catches mismatch; fix trusted forwarding rather than bypassing `htu`. |
| Client spoofs `X-Forwarded-Host` to alter external target. | RS ignores untrusted header, blocking spoof. |
| Key `K1` rotated to `K3` while `AT1` remains bound to `K1`. | `K3` proof rejected for `AT1`; must request new AT bound to `K3`. |
| DPoP key `K1` stolen; attacker mints new proof `jti=J2`. | DPoP may PASS; test demonstrates need for key/token revocation and endpoint security. |

### 16.3. mTLS, Business Idempotency, and Operations

| Scenario | Expected Result |
| --- | --- |
| mTLS AT `cnf.x5t#S256` matches verified client leaf certificate. | RS may accept after token/authorization checks. |
| Only mTLS-bound AT string without private key/certificate. | Cannot complete matching client TLS authentication; RS rejects. |
| Token bound to certificate A presented on mTLS connection with cert B. | Reject thumbprint mismatch. |
| Attacker sends `X-Client-Cert` without passing through trusted gateway TLS. | Never trust forwarded cert header. |
| mTLS-bound AT accepted by RS as Bearer without checking cert. | Security test FAILS because sender constraint is bypassed. |
| Two identical payment POSTs, each with a fresh valid proof. | DPoP may PASS; business idempotency key prevents double charging. |
| Same idempotency key with different payload. | API rejects/handles per contract without recording a new transaction. |
| POST response lost, retried with old proof. | DPoP proof replay rejected; client needs fresh proof and idempotency policy. |
| AS revokes `AT1` while RS caches stale `ACTIVE`. | Test measures/bounds stale window; never claim immediate enforcement if unenforced. |
| RS verifies only at API gateway while a gRPC route bypasses it. | Security test FAILS: backend trust boundaries must prevent bypass. |
| Raw AT/proof/private key appears in logs/traces/metrics. | Security test FAILS; fix redaction and access controls. |
| AT/RT family revoked after attacker already copied data. | Further token reuse is blocked per policy; do not claim copied data deletes itself. |

### 16.4. Controlled Concurrency Tests

A key test verifies **two nodes concurrently**:

```text
Setup:
  Valid AT1 bound K1
  Valid proof P1, jti=J1, iat still fresh
  Shared replay store initially empty

Thread A: Verify AT + P1, wait at barrier before atomic insert.
Thread B: Verify AT + P1, wait at same barrier.
Release both threads.

Expected:
  Exactly ONE insertIfAbsent(K1,J1) returns CREATED.
  Other returns EXISTS and request is rejected.
  Exactly ONE business operation may proceed to authorization.
```

If using Redis as the backend, also test:

```text
Case 1: Primary failover right at insert time.
Case 2: Retry after timeout when unknown whether atomic insert committed.
Case 3: Cache TTL just expired while proof iat remains within freshness window.
Case 4: Offline RS node receives replay via local fallback.
Case 5: Events arrive out of order, accidentally deleting a revocation marker.
```

For **strict anti-replay**, if an atomic insert committed yet the client missed the acknowledgement due to a network partition, the response **must never assume "unseen" and allow proceeding**. Fail closed and require the client to mint a fresh proof combined with business idempotency.

### 16.5. Java Test Pseudocode

```java
// Pseudocode JUnit fixtures, NOT existing SDK classes.
@Test
void stolenDpopAccessTokenWithoutKeyIsRejected() {
    VerifiedAccessToken at = fixture.atBoundToKey(K1);
    DpopProof proof = fixture.validProofSignedBy(K2, at);
    assertDpopRejected(() -> rs.getOrders(at, proof));
}

@Test
void sameProofCannotBeAcceptedTwice() {
    DpopProof p1 = fixture.validProof(K1, AT1, "GET", ORDERS_URI, "J1");
    assertSuccess(rs.getOrders(AT1, p1));
    assertDpopReplayRejected(() -> rs.getOrders(AT1, p1));
}

@Test
void accessTokenReuseWithFreshProofIsAllowedByTokenLayer() {
    DpopProof p1 = fixture.validProof(K1, AT1, "GET", ORDERS_URI, "J1");
    DpopProof p2 = fixture.validProof(K1, AT1, "GET", ORDERS_URI, "J2");
    assertSuccess(rs.getOrders(AT1, p1));
    assertSuccess(rs.getOrders(AT1, p2));
}

@Test
void proofBoundToOtherAccessTokenIsRejected() {
    DpopProof p = fixture.validProof(K1, AT1, "GET", ORDERS_URI, "J3");
    assertDpopRejected(() -> rs.getOrders(AT_OTHER, p)); // ath mismatch
}

@Test
void replayStoreOutageDoesNotAcceptUnknownProof() {
    replayStore.simulateUnavailable();
    assertInfrastructureFailure(() ->
        rs.getOrders(AT1, fixture.freshValidProof(K1, AT1)));
}

@Test
void sameBusinessOperationWithNewProofDoesNotDoubleCharge() {
    String idemKey = "charge-84bf";
    assertChargeCreated(api.pay(AT1, fixture.proofWithFreshJti(), idemKey));
    assertSameChargeResult(api.pay(
        AT1, fixture.proofWithFreshJti(), idemKey));
    assertEquals(1, paymentStore.countForIdempotencyKey(idemKey));
}
```

**Notes:** `rs.getOrders` and `api.pay` are test doubles. The first test lacks key `K1`; the third test only verifies that the **token/DPoP layer** does not block multi-use ATs, not that business authorization always passes. The last test requires a real unique constraint/transaction in the payment store, not merely a mocked boolean.

## 17. End-to-End Walkthrough: DPoP-Bound AT from AS to Orders API

This section connects all steps into a complete conceptual HTTP flow. JWTs, OAuth codes, and keys are **placeholders**; never copy sample requests to call live services.

### Step 1 — Client Generates Key Pair and Authorization Transaction

The client generates a strong private/public key `K1` using a vetted CSPRNG/crypto API. For user-facing OAuth/OIDC Code Flow:

```text
Authorization request:
  response_type=code
  scope=openid orders:read
  resource=api://orders (if supported by AS)
  state=<unpredictable>
  PKCE S256 code_challenge=<challenge>

Authorization response:
  redirect_uri?code=<one-time-code>&state=<original-state>
```

The client verifies `state`/issuer binding and sends **`code_verifier`** when exchanging the code. DPoP **does not replace PKCE**, redirect URI validation, client authentication (when confidential), or user consent.

### Step 2 — Send DPoP Proof at the Token Endpoint

The client creates a proof **for the token endpoint** `https://identity.example.com/oauth2/token`:

```json
{
  "jti": "token-endpoint-proof-1",
  "htm": "POST",
  "htu": "https://identity.example.com/oauth2/token",
  "iat": 1800000000
}
```

The proof carries header `typ=dpop+jwt`, asymmetric `alg`, and public `jwk` of `K1`; the JWS is **signed with private key `K1`**. If the AS requires a nonce, the proof also carries the AS-issued `nonce`. Client sends:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <registered-confidential-client-credentials>
DPoP: <signed-proof-for-token-endpoint>

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&code_verifier=<pkce-verifier>
```

For public clients, **never** send an unprotectable shared secret; construct the token request per client registration. The AS verifies OAuth grant/client/PKCE **and** DPoP proof/nonce/replay policy.

### Step 3 — AS Issues an AT Bound to K1

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<dpop-bound-access-token>",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "orders:read"
}
```

The AT has binding `cnf.jkt` matching `K1`. **Never assume a token is automatically a JWT** just from `token_type=DPoP`; the AS may issue a JWT or an opaque access token. In the opaque case, the RS receives sender-binding metadata from trusted introspection metadata/profile instead of parsing the opaque string directly.

If the AS supports and issues a refresh token, it must follow RT security/binding/rotation per client/profile; **do not assume a DPoP-bound AT means the RT is properly bound** without verifying AS behavior.

### Step 4 — Client Calls Orders with a Fresh Proof

Fresh proof `P2`:

```json
{
  "jti": "orders-proof-2",
  "htm": "GET",
  "htu": "https://orders.example.com/orders/101",
  "iat": 1800000010,
  "ath": "<base64url-sha256-of-raw-access-token>"
}
```

HTTP:

```http
GET /orders/101 HTTP/1.1
Host: orders.example.com
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-proof-P2>
```

The RS checks:

```text
1. AT trusted issuer, right audience, time/typ, scope, revocation.
2. AT cnf.jkt == thumbprint(proof K1.public).
3. Proof signature valid, typ/alg correct.
4. htm == GET, htu == normalized external Orders URI.
5. ath == hash(raw AT), iat fresh, nonce correct if required.
6. jti orders-proof-2 not seen: atomic reserve.
7. Owner/tenant/order 101 object authorization PASS.

=> API may return order 101.
```

### Step 5 — Attacker Copies Only the AT

The attacker holds the AT but **not `K1` private key**; they generate a proof with `K2`:

```text
AT.cnf.jkt = thumbprint(K1.public)
Proof.jwk  = K2.public
Proof.sig  = valid under K2.private

=> Proof signature may PASS.
=> Binding cnf.jkt != thumbprint(K2.public).
=> RS must REJECT.
```

### Step 6 — Attacker Replays P2 Verbatim

If the attacker also captures `P2` right after the request:

```text
P2 jti = orders-proof-2
Same method/URL/token/iat

RS replay store:
  (issuer, thumbprint K1, orders-proof-2) already exists

=> REJECT duplicate proof.
```

Even if the replay store loses the marker, **`iat` still limits freshness**, yet **cannot replace an atomic replay cache** while proofs remain acceptable. If the attacker steals private key `K1`, they can mint **`P3` with a fresh `jti`**, requiring additional revocation and endpoint defenses.

### Step 7 — User/Logout/Security Revokes the AT

On device loss or suspected key/token compromise:

```text
AS/Revocation Service: AT1 -> REVOKED
RS: check token state via denylist/introspection/grant/session policy
RT family: evaluate revoking if attacker can mint new ATs
DPoP key: evaluate rotating/re-enrolling; handle private key compromise
```

**DPoP does not replace revocation.** Sender constraints only reduce the risk of someone holding **only the credential string** using the token; if the client runtime is compromised, key binding can also be abused.

## 18. Self-Check Questions

1. How does access token replay differ from a legitimate client sending two requests with the same Bearer AT?
2. Why does a valid JWT signature not prove an HTTP request came from the legitimate token holder?
3. Do access token `jti` and DPoP proof `jti` share the same one-time semantics?
4. What kind of replay does a valid `aud` prevent, and what kind does it not prevent?
5. Why does opaque introspection `active=true` not automatically defeat Bearer token theft?
6. In what ways are a DPoP proof and a DPoP-bound access token two distinct objects?
7. A DPoP proof header contains a public `jwk`; why is a valid proof signature **not enough** for an RS to accept it?
8. What does `cnf.jkt` bind the token to? From what trusted source must it come?
9. Must `ath` be computed from the raw access token or from the JWT payload?
10. Do `htm`/`htu` validate query parameters and the HTTP body?
11. If the same DPoP proof `jti=J1` arrives at two RS nodes simultaneously, what cache mechanism is required?
12. Until when must a replay cache marker live so an old proof cannot be resurrected?
13. How do `nonce` and `jti` differ? Is a server-issued nonce always single-use?
14. Why does using a fresh proof per POST not stop double-charging?
15. An attacker holds an AT and an old proof without the private key: how does DPoP reduce risk?
16. An attacker holds both the DPoP private key and the AT: why doesn't a `jti` replay cache solve everything?
17. How do DPoP and mTLS certificate-bound tokens differ in how key possession is proved?
18. How must an RS behind a proxy verify `htu` without trusting client-supplied `X-Forwarded-Host`?
19. When the replay store is unavailable in strict mode, why is failing open dangerous?
20. When an RS receives a valid AT lacking the required scope, why doesn't creating another proof fix it?
21. Does revoking a refresh token immediately cause an offline RS to reject an old JWT AT?
22. Does a `401 invalid_token` guarantee a replay occurred?
23. Why shouldn't raw `Authorization`/`DPoP` headers be used as metric labels?
24. If an access token intended only for Orders API is sent to Billing, what must both the DPoP and audience validators do?

**Suggested Answers:**

1. A Bearer AT can legitimately serve multiple requests; replay is an unauthorized party reusing a credential to gain access.
2. A signature proves issuer/integrity, not that the presenter is the party to whom it was issued.
3. No. AT `jti` identifies the token and is normally not one-time; proof `jti` identifies a proof to prevent reuse.
4. Stops cross-resource/token substitution; does not stop copying an AT and using it at the **intended** resource.
5. It only states the token is active; anyone holding the Bearer AT string can present it while active.
6. The AT is the credential carrying permissions and key binding; the proof JWT is signed per-request evidence.
7. An attacker can generate their own key/proof; the RS must compare the proof key thumbprint against `cnf.jkt` of the verified AT.
8. The JWK thumbprint of the client public key bound when the AT was issued; obtained from a verified AT or trusted introspection.
9. The raw access-token string, SHA-256 then unpadded Base64url.
10. `htm` is the HTTP method, `htu` is the normalized target URI without query/fragment; they do not protect the body.
11. Atomic `insert-if-absent` on a replay store consistent across all nodes.
12. At least until the proof can no longer be accepted under freshness/nonce/clock policy.
13. `nonce` is issued by the server when liveness is required and may be reused per policy; each proof's `jti` must be unique.
14. Two distinct proofs can both be valid; a business idempotency key / unique constraint is needed.
15. Without the private key they cannot mint valid new proofs; old proofs are constrained by method/URI/token binding and `jti`/time/nonce checks.
16. The attacker can sign new proofs with new `jti` values; endpoint/private-key protection, token/session revocation, and anomaly detection are needed.
17. DPoP uses a signed per-request proof JWT; mTLS uses a client certificate/private key over the TLS channel.
18. Use an external URL reconstructed from **trusted proxy configuration/metadata**; ignore arbitrary client-supplied forward headers.
19. An outage becomes a bypass of proof anti-replay, allowing old proofs to be accepted repeatedly.
20. The proof cannot alter the AT's scopes/grant; the RS must reject with `insufficient_scope`.
21. No. The JWT remains valid until `exp` unless the RS checks revocation-aware state.
22. No. It may be expired, revoked, wrong issuer/audience, or wrong token type.
23. They leak credentials/PII, explode cardinality, and create retention risks; use correlation or protected HMAC references.
24. Billing rejects the wrong `aud`; DPoP `htu`/proof binding must still be verified if required by token/profile, without replacing the audience check.

## 19. Access Token Replay Implementation Checklist

### 19.1. OAuth/RS Trust Model

- [ ] Define the **exact threat model**: attacker has AT only, AT + old proof, private key, or controls runtime/session.
- [ ] Distinguish **valid Bearer AT reuse** from **proof replay**, **RT reuse**, and **business operation retries**.
- [ ] RS verifies `iss`, `aud`, token kind/`typ` per profile, signature/introspection, `exp`/`nbf`, client/subject context, and scopes.
- [ ] RS enforces **owner/tenant/object-level authorization**; a valid token does not grant access to every object.
- [ ] AT is restricted to minimal resource/audience and scopes; avoid forwarding one AT across multiple APIs.
- [ ] Configure HTTPS properly; keep raw ATs out of URI queries, referrers, analytics, and logs.
- [ ] Keep AT TTL short per risk policy; evaluate RT rotation/sender-constraining, client authentication, and PKCE when supported by the AS.
- [ ] Revoke ATs with proper scope upon suspected compromise, **ensuring RS enforcement**, not just AS database updates.
- [ ] Never use AT `jti` as a per-API-request one-time nonce. Use DPoP `jti` when per-proof uniqueness is needed.

### 19.2. DPoP Issuance at the Authorization Server

- [ ] AS accepts proofs at the token endpoint, verifies asymmetric JOSE signature, `typ=dpop+jwt`, public `jwk`, `htm`/`htu`/`iat`/`jti`, and nonce policy.
- [ ] AS rejects `alg=none`, symmetric algorithms, and private key parameters inside public JWKs.
- [ ] AS combines DPoP with **OAuth grant validation, client/redirect binding, PKCE, and client authentication when applicable**.
- [ ] AT is bound to the **JWK thumbprint** via `cnf.jkt`, with token response `token_type=DPoP` per profile.
- [ ] Never issue JWTs with `cnf` without requiring RS enforcement of proofs/keys.
- [ ] Protect refresh tokens per client profile; do not assume a DPoP-bound AT implies the RT is rotated or sender-bound.
- [ ] AS defines the replay cache / nonce scope for the token endpoint itself, handling multiple AS nodes and infrastructure failures per policy.

### 19.3. DPoP Enforcement at the Resource Server

- [ ] RS accepts sender-constrained ATs only under the proper scheme (`Authorization: DPoP`) with a valid `DPoP` header; **never downgrade to Bearer**.
- [ ] Bound JWS/JWK size and complexity; handle duplicate/malformed headers safely.
- [ ] Verify the AT first; obtain `cnf.jkt` from **trusted token data**, never client-asserted token bindings.
- [ ] Verify the DPoP proof signature and asymmetric `alg`/`typ`/public JWK; compute thumbprint per **RFC 7638**.
- [ ] Compare the proof JWK thumbprint against the AT's `cnf.jkt`, not two unverified strings.
- [ ] Verify HTTP method `htm` and `htu` against the RFC-normalized external target URI, excluding query/fragment.
- [ ] Behind a reverse proxy, accept only **trusted forwarded metadata**, ignoring Internet client-supplied forward headers.
- [ ] Verify proof `iat` within a bounded freshness window / clock skew policy, rejecting stale proofs.
- [ ] Compute `ath` from the **raw AT** as unpadded Base64url SHA-256 and compare safely against the claim.
- [ ] When the RS requires `nonce`, verify it matches this RS and is within lifetime; never confuse `nonce` with `jti`.
- [ ] Proof **`jti` must not be reused**, must have high entropy, and must be namespaced by proof key/issuer/context appropriately.
- [ ] Atomically reserve `jti` **before business processing**, never via separate `GET` then `SET` or per-node in-memory stores.
- [ ] Replay cache entries live long enough until the proof can no longer be accepted by any relevant node.
- [ ] Inaccessible/unknown replay cache in strict mode **fails closed**, never auto-accepts.
- [ ] Client generates a fresh proof for every API request, including retries; never caches raw proofs like Bearer tokens.

### 19.4. mTLS Sender-Constrained ATs

- [ ] AS issues tokens with certificate binding `cnf.x5t#S256` when supported by profile; never equate mTLS client auth with token binding.
- [ ] RS reads client certificate from an actual mTLS channel or trusted gateway identity and matches its thumbprint to the AT.
- [ ] Never trust `X-Client-Cert` / forwarded cert headers from unauthenticated clients.
- [ ] Never allow mTLS-bound tokens to operate in Bearer mode without checking the cert.
- [ ] When a certificate/private key leaks, execute an incident plan revoking tokens/certs/sessions, not just rotating the AT string.

### 19.5. Business Correctness, Retries, and Double-Submit Prevention

- [ ] Distinguish **DPoP proof replay** from **legitimate HTTP retries** after timeout; clients retry with a fresh proof.
- [ ] For sensitive POSTs, enforce **idempotency keys**, business transaction uniqueness, and payload-conflict policy.
- [ ] Never use `ath` to hash the HTTP body; `ath` is strictly the access token hash.
- [ ] Never drop `jti` replay checks to make POST retries easier; handle retries at the business layer.
- [ ] For high-sensitivity actions, consider revalidating authorization near transaction commit and coordinating in-flight effects.
- [ ] If an attacker controls the private key/runtime, apply rate limits, key rotation/revocation, endpoint security, and additional business authorization.

### 19.6. Auditing, Monitoring, and Testing

- [ ] Redact raw ATs, RTs, `Authorization`, `DPoP` proofs, private JWKs, client secrets, and session cookies across all proxies/APM/logs/queues.
- [ ] Audit using safe references/correlation IDs, with access control and retention matching sensitivity.
- [ ] Monitor duplicate proof `jti`s, key/`ath`/`htu` mismatches, nonce challenges, clock drift, replay-store availability, and cache TTLs.
- [ ] Never put raw tokens/`jti`/PII in metric labels; alert on multi-signal patterns rather than calling a single retry an attack.
- [ ] Test valid repeated Bearer AT usage; test copied AT within the right audience and offline JWT revocation limits.
- [ ] Test cross-resource replay, wrong audience, wrong issuer, wrong token purpose, scope, and object policies.
- [ ] Test DPoP bad signature, weak/`none` `alg`, private keys in JWK, wrong `cnf.jkt`/`ath`/`htm`/`htu`/`iat`/nonce.
- [ ] Test replaying the same proof across **multiple RS nodes** with atomic reservation, cache expiry, concurrent races, and failover.
- [ ] Test key rotation, proxy forwarding spoofing, RS nonce distinct from AS nonce, duplicate headers, and token substitution.
- [ ] Test mTLS wrong cert, spoofed forwarded cert, and no scheme downgrades.
- [ ] Test POST retry with fresh proof + business idempotency, lost network responses, and in-flight operations.
- [ ] Test revocation SLO/propagation, Redis/introspection unavailability, fail-closed behavior, and redaction.

## 20. Foundational References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** clients, Authorization Server, Resource Server, access/refresh tokens, and authorization grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer semantics, `Authorization` header transport, credential protection, and `invalid_token`/`insufficient_scope` errors.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proof JWT, `typ=dpop+jwt`, `htm`/`htu`/`iat`/`jti`, `ath`, `nonce`, `cnf.jkt`, issuance, RS validation, and replay protection.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** computing JWK thumbprints, the basis for `cnf.jkt` binding.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and `cnf.x5t#S256` certificate-bound access tokens.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** audience/replay controls, sender-constraining, refresh token protection, and OAuth threats.
- **RFC 7519 — JSON Web Token (JWT):** `iss`, `aud`, `exp`, `nbf`, `iat`, `jti` claims; access token `jti` is not one-time by default.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** access token JWT profile, validation requirements, and separation from OIDC ID Tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens at the AS, impact on AT/RT/grant per policy, RS enforcement requirements.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying opaque token `active`/metadata and introspection cache implications.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience restriction to mitigate cross-resource token replay.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token delegation/exchange across APIs when supported by the AS.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** mitigates authorization code interception; does not replace DPoP.
- **OpenID Connect Core 1.0:** distinguishes OIDC ID Tokens for RP authentication from OAuth access tokens for calling RSs.
- **OWASP OAuth 2.0 Cheat Sheet / OWASP API Security Top 10:** token leakage, replay/threat modeling, least privilege, XSS, and BOLA/object-level authorization.

**Takeaway:** **Access token replay** is the risk that someone **reuses a copied credential** without necessarily modifying or forging a JWT. **Bearer access tokens can legitimately be used multiple times**, so signatures, `exp`, `aud`, `scope`, and AT `jti` only constrain/validate the token rather than **proving the sender holds a legitimate private key**. **DPoP/mTLS sender-constrained ATs** prevent using a bare copied token string; with DPoP, the RS must verify **proof signature, `cnf.jkt` key binding, `htm`/`htu`/`ath`/`iat`/nonce, and an atomic `jti` replay cache**. **Never confuse proof replay with business double-submit**: idempotency and object-level authorization remain mandatory. When ATs, RTs, or keys are compromised, **revoke and enforce state at the RS**, managing caches, scopes, audiences, TTLs, logging, and fail-closed behavior across the entire token lifecycle.
