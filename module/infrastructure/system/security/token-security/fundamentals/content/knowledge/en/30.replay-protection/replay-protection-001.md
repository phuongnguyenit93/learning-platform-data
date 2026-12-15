# What Is a Replay Token? Understanding Token Replay Attacks in OAuth 2.0/OIDC

An API receives a valid access token, verifies its JWT signature, `iss`, `aud`, `exp`, and `scope`, and allows reading an account. A few minutes later, **someone else resends that exact same access token string**. The signature is still valid, the token has not expired, and the scope is still sufficient. If this is a **bearer token**, the resource server may have no way of knowing that the party sending the second request is different from the legitimate client.

That is a classic scenario of a **token replay attack**: an attacker **reuses a credential or authentication/authorization message that appeared previously** to gain unauthorized access, perform another action, or repeat an action unintended by the legitimate principal. The token does not need to be modified; **reusing it in an unauthorized context or at an unauthorized time** is the problem itself.

In the **Replay protection** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we examine replay within the trust model across **OAuth client, authorization server (AS) / OpenID Provider (OP), resource server (RS), and user**. This lesson connects replay to JWT/opaque tokens, access tokens/refresh tokens, claims, scopes, audiences, token verification, storage, revocation, and defenses against token theft/replay.

> **Key takeaway:** "Replay token" is **not a separate standard token type** alongside access tokens or refresh tokens. The phrase typically describes **the act of replaying an already-issued token or an already-used proof/message** to obtain unauthorized access. **A valid signature and an unexpired `exp` do not automatically prevent bearer-token replay.**

## 1. Understanding Replay Attacks Accurately

### 1.1. Definition

A **replay attack** occurs when a party captures or records a security-relevant value or message and then **re-presents** that value or message so a system processes it as a valid request, even though that party lacks authority or the message may not be used again.

In token security, the replayed artifact can be:

- **Access token:** a copy sent to the RS to call an API.
- **Refresh token:** an old or stolen token presented again at the token endpoint to request a new access token.
- **Authorization code:** a code from a callback used a second time or redeemed by someone else before the legitimate client.
- **ID token:** an old authentication JWT injected into another login context.
- **DPoP proof JWT:** a signed proof for an HTTP request re-sent if the RS fails to check `jti`/nonce/binding.
- **Session cookie:** a stolen session ID re-sent from a different browser session.
- **One-time token:** a password-reset link, invitation, email verification code, or transaction token used more than once.

**A legitimate retried request can also carry the same token.** You must distinguish *reusing an access token by design* from *replaying a message meant to be one-time*. Ordinary OAuth bearer access tokens are designed for a legitimate client to use across **multiple requests** until they expire or are revoked. Therefore:

1. **Illegitimate token replay** is when an attacker or unauthorized party uses a copied token to gain access.
2. **Protocol-message replay** is when any party re-presents a message that requires **uniqueness / single use**, such as an authorization code, a DPoP proof `jti`, or an already-rotated refresh token.
3. **Business-operation replay** is when the same business action, such as creating a payment, is executed multiple times; simply holding a valid OAuth token does not permit an API to create duplicate payments.

You cannot conclude "seeing the same bearer token twice = an attack"; that depends on token type, grant semantics, sender binding, and the operation.

### 1.2. How Replay Differs from Token Forgery, Token Theft, and Session Hijacking

| Term | Behavior | Example | Relationship to Replay |
| --- | --- | --- | --- |
| **Token theft / exfiltration** | Acquiring a token from an unauthorized place | Logs leaking `Authorization: Bearer` | Creates the precondition for an attacker to replay |
| **Token replay** | Re-presenting an existing credential/message | Attacker uses a copied bearer token | May not alter a single byte |
| **Token forgery** | Crafting or altering a token to fool a validator | JWT signed with a rogue key, injecting `scope=admin` | Prevented mainly by signature/trust validation |
| **Session hijacking** | Taking control of a session | Using a stolen session cookie | Often involves replaying a session cookie |
| **Credential stuffing** | Trying leaked username/password pairs | Logging in with a password from another system | Not necessarily token replay |
| **CSRF** | Forcing a legitimate browser to send an unintended request | POST leveraging auto-attached cookies | May exploit an existing session without stealing a token |
| **Request duplication** | Sending the same action multiple times | Client retries `POST /payments` | May be authentication-valid; requires idempotency |

**A replay attack does not necessarily require breaking cryptography.** A bearer token with a valid RS256 signature can still be abused if someone obtains the token string and the RS only checks static claims.

### 1.3. Trust Context: Who Trusts Whom?

| Role | What It Knows and Must Verify | What It Must Never Assume |
| --- | --- | --- |
| **OAuth client** | How to store/attach tokens, bind to user/device, lifetimes, and logout | That tokens in memory cannot leak |
| **AS/OP** | Who was issued tokens, client/grant, refresh rotation, revocation state, sender-constraining | That the client currently using a token is always the party originally issued it |
| **RS/API** | Whether the access token is for it, unexpired, sufficient scope, sender proof, resource permissions | That a valid signature means the sender is the legitimate owner |
| **Browser/user agent** | Cookies, redirects, local storage, request origin | That a cookie or ID token proves the user intentionally initiated the request |
| **Gateway/service mesh** | TLS termination, token forwarding, identity context | That client-supplied `X-User-ID`/`X-Client-Cert` headers are trustworthy evidence |

Replay can happen across many boundaries: client → RS, client → AS token endpoint, browser → RP, OP → RP back-channel logout, or gateway → microservice. Each boundary requires appropriate checks for **authenticity, freshness, binding, and authorization**.

## 2. Visual Example: Stolen and Reused Access Token

Suppose `shop-web` is issued a bearer access token `T` intended for `orders-api`, with scope `orders:read`, expiring in 10 minutes.

```mermaid
sequenceDiagram
    actor U as Legitimate User
    participant C as shop-web
    participant AS as Authorization Server
    participant RS as orders-api
    participant X as Attacker

    U->>C: Sign in via OIDC Authorization Code + PKCE
    C->>AS: Exchange valid authorization code
    AS-->>C: Access token T (Bearer, aud=orders-api)
    C->>RS: GET /orders + Bearer T
    RS->>RS: Verify token and permissions
    RS-->>C: Valid order list
    Note over C,X: T leaks via logs, XSS, or compromised device
    X->>RS: GET /orders + same Bearer T
    RS->>RS: Signature/iss/aud/exp/scope still valid
    alt Bearer-only validation
        RS-->>X: Data may be exposed
    else Sender-constrained token or revoke/deny
        RS->>RS: Verify proof/key binding and state
        RS-->>X: Reject when valid proof is missing
    end
```

**Note:** the diagram does not claim that every RS lets an attacker through. Actual behavior also depends on network restrictions, DPoP/mTLS, token binding, user/resource policy, introspection, and fraud detection. However, if only static bearer tokens are used and an attacker obtains the full string, **the RS has no cryptographic way to distinguish two callers presenting the exact same credential**.

### 2.1. Abbreviated JWT Payload Example

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893456000,
  "exp": 1893456600,
  "jti": "at-9b4c18"
}
```

This is **an illustrative payload only**, without a JOSE header or signature. When token `T` is replayed unmodified, **the signature, `iss`, `aud`, `exp`, `scope`, and `jti` are identical to the legitimate call**.

- Valid `iss` tells **who issued the token**.
- Valid `aud` tells **which RS the token is intended for**.
- Valid `exp` bounds the **time window**.
- `scope` describes the permissions the AS granted.
- `jti` is a **token identifier**, useful for audit/revocation/deduplication if **server-side state/policy** exists.

**None of these claims, merely by existing inside the JWT, prove that the party presenting the token is the client to which it was issued.** For multi-request bearer access tokens, **never mark `jti` as used on the first API request and reject all subsequent requests**—that breaks the semantics of ordinary bearer access tokens.

### 2.2. Why HTTPS Alone Is Still Not Enough

HTTPS/TLS protects communication **in transit** and prevents network eavesdropping or tampering when properly deployed, yet a token can leak **outside** the TLS channel:

- A browser compromised by XSS or a malicious extension reads tokens from script-accessible storage.
- Systems log full `Authorization` headers or HTTP request bodies.
- Reverse proxies, observability, or APM pipelines export traces containing bearer credentials to external systems.
- Mobile, desktop, or server clients suffer malware or host compromise.
- Tokens accidentally appear in query strings, referrers, browser history, or the clipboard.
- A gateway forwards the token to an untrusted downstream service or over an under-protected internal channel.

Therefore, you must combine **preventing token leakage** with **reducing the ability to replay a token after exposure**, rather than merely saying "we already use TLS."

## 3. What Types of Replay Exist in Token Systems?

| Replayed Artifact | Receiver | Scenario | Core Countermeasures |
| --- | --- | --- | --- |
| Bearer access token | RS/API | Attacker copies unexpired token | TLS + storage + narrow audience + TTL + revoke + sender constraint |
| JWT access token | RS | Validly signed JWT used by attacker | Cannot stop via signature/`exp` alone; needs PoP/context |
| Opaque access token | RS → AS introspection | Attacker re-presents handle | Introspection/revocation helps state, but active bearer is still replayable |
| Refresh token | AS `/token` | Attacker presents stolen refresh token | Rotation/reuse detection or sender-constraining and family revocation |
| Authorization code | AS `/token` | Code exchanged twice or from another client | One-time code, client/redirect binding, PKCE, and client auth |
| OIDC ID token | RP | Old ID token injected into another login flow | Verify `nonce` when used, `iss`/`aud`/`exp`, transaction binding |
| DPoP proof JWT | RS/AS | Re-sending the same `jti` and proof | Verify proof/binding/`ath`/`htm`/`htu`, replay store, nonce |
| Client assertion JWT | AS token endpoint | Reusing client auth JWT | `aud`/`exp`/`jti`/clock/AS replay policy per profile |
| Session cookie | RP | Session ID copied to another browser | Server-side revocation, idle/absolute timeout, secure cookie, risk checks |
| CSRF token | RP | Attacker uses token unbound to session/action | Session binding, origin check, proper double-submit, policy TTL |
| Password-reset token | Reset service | Already-used reset link reused | One-time atomic consumption, short TTL, account/action binding |
| OIDC Logout Token | RP back-channel | Re-sending logout event JWT | Verify issuer/audience/events/`iat`/`jti` and idempotent processing |
| Payment request | Business service | Retrying POST creates two transactions | Idempotency key/transaction uniqueness; OAuth token validation still required |

**Token replay is not a single mechanism**, so there is no single "anti-replay algorithm" that applies identically to access tokens, refresh tokens, proofs, codes, sessions, and business transactions.

### 3.1. Both JWT and Opaque Tokens Can Be Replayed

**JWT access tokens** carry claims/signatures so the RS can verify them offline. An RS verifying signatures properly **does not stop someone else from using the same JWT** if the token is a bearer token.

**Opaque access tokens** do not carry claims the RS can read directly; the RS typically calls introspection per RFC 7662. Yet as long as the AS returns `active=true` for an unexpired token and the RS requires no sender proof, **a stolen opaque string can still be replayed by an attacker**.

**Do not treat switching format from JWT to opaque as an automatic fix for replay.** Opaque tokens simplify state/revocation management in certain architectures, but **do not bind a bearer token to a device by themselves**.

### 3.2. Access Tokens and Refresh Tokens Have Different Semantics

**Access tokens** are normally used **multiple times** at the RS within their validity period; unauthorized replay is hard to detect from token ID alone. **Refresh tokens** are presented to the AS to obtain access tokens; a system using **refresh token rotation** can define the old token as consumed and detect reuse when it reappears.

Accordingly:

```text
Access token T used by legitimate client for GET /orders twice:
    Can be completely normal.

Refresh token R1 already rotated to R2:
    R1 reappearing may signal reuse/replay.

DPoP proof P1 with jti=J1:
    P1 reappearing within the validity window must be handled
    by replay detection at the AS/RS.
```

### 3.3. Token Replay and Request Replay Are Not Synonymous

Two requests with the same token may be two distinct actions:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

If the client sends a valid `GET` again with the same access token, that generally **does not** violate OAuth. However, if an attacker or network retry resends:

```http
POST /payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: pay-req-123
Content-Type: application/json

{"orderId":"42","amount":250000,"currency":"VND"}
```

then the system needs both **token security** and **business idempotency**. A valid token does not automatically make executing a `POST` twice safe.

## 4. Step-by-Step Attack Mechanics

### 4.1. Typical Attack Chain

```text
1. AS issues token T to the legitimate client.
2. Client uses T or stores T in the application environment.
3. Attacker obtains a copy of T through a security weakness.
4. Attacker sends a request with T to the relevant endpoint.
5. RS sees T is validly signed, unexpired, and authorized.
6. Without a sender constraint or other policy signals:
       RS cannot distinguish the real sender from the unknown sender.
7. Attacker executes operations within the limits of the token/RS policy.
```

**Replay does not require the attacker to possess the AS's private key.** An RSA/ECDSA signature protects token integrity; it does not prove client possession when the token is designed as a bearer credential.

### 4.2. Conditions That Amplify Impact

- Long-lived access tokens, overly broad scopes, multi-audience tokens.
- RS accepts ID tokens or access tokens meant for another resource.
- Tokens stored in logs, unprotected frontend storage, or URLs.
- Missing anomaly detection or proper issuer/client binding.
- Unrotated/non-sender-constrained refresh tokens valid for months.
- RS fails to enforce owner/tenant/object-level authorization.
- Token revocation propagates too slowly due to stale introspection caches or long offline JWT TTLs.
- Gateways/microservices forward raw bearer tokens across too many hops.

A replayed token **does not automatically grant privileges beyond its scope** if the RS checks scopes properly. Yet if the scope is broad, an attacker can abuse the privileges already granted in the token; this is why **least privilege and narrow audiences** limit blast radius.

### 4.3. Warning Signals, Not Absolute Proof

Signals that can aid investigation:

- The same access token used nearly simultaneously from two anomalous regions or devices.
- An already-consumed refresh token presented again after rotation.
- A DPoP proof `jti` appearing repeatedly within the replay window.
- A session ID appearing from conflicting browser fingerprints or network contexts.
- The same payment idempotency key used with a different payload.
- Request rates exceeding historical behavior or the token's client type/profile.

**IP address, User-Agent, and device fingerprint are not cryptographic proof.** NAT, mobile roaming, VPNs, and browser updates can cause false positives. Use them as risk and investigation signals, never as a substitute for token/proof verification.

## 5. Defense Foundations: Complementary Layers

No single flag `replayProtected=true` suffices for every token. Defensive layers include:

| Control | What It Prevents/Mitigates | What It Does Not Solve |
| --- | --- | --- |
| HTTPS/TLS and keeping tokens out of URLs/logs | Prevents exfiltration in transit and telemetry | Malware/XSS/compromised endpoints |
| Short-lived tokens (`exp`) | Limits how long an attacker can use a token | Replay while the token remains valid |
| `iss` + signature/AS trust | Blocks forged or wrong-issuer tokens | Copied valid tokens |
| Narrow `aud` and scopes | Limits APIs/actions that can be abused | Replay against the intended audience and scope |
| Object-level authorization | Restricts permissions per resource/tenant | Attacker using the token for actions allowed to the user |
| Token revocation/introspection | Blocks tokens once AS/RS knows they are revoked | Cache/offline JWT lag; theft not yet detected |
| Sender-constrained tokens (DPoP/mTLS) | Reduces usefulness of copied bearer tokens without the key/cert | Compromise of the device/private key itself |
| One-time consumption | Blocks re-presenting codes, old refresh tokens, one-time tokens | Must not be blindly applied to multi-use bearer access tokens |
| `nonce`/`jti`/replay store | Blocks duplicate proofs/messages in defined contexts | Does not block without storing/checking state |
| PKCE and client authentication | Binds authorization code exchange to client/transaction | Does not turn an access token into a PoP token |
| Idempotency and transaction binding | Prevents duplicate business side effects | Does not authenticate callers in place of OAuth |
| Monitoring, revocation/containment | Detects and limits incidents after theft | Does not replace preventive controls |

### 5.1. Checking `aud` and `scope` Is Necessary but Insufficient

An access token with `aud=orders-api, scope=orders:read` is invalid when calling `payments-api` or an `orders:write` endpoint. However, if an attacker uses that same token to read orders at `orders-api`, **audience and scope still pass**. You still need leak prevention, sender proof where supported, TTL/revocation, and object-level authorization.

### 5.2. `jti` Does Not Automatically Confer One-Time Semantics

`jti` (JWT ID) helps identify a JWT. However:

```java
// WRONG if this is a multi-request bearer access token:
if (seenJti.contains(accessToken.jti())) {
    deny(); // blocks legitimate subsequent requests too
}
seenJti.add(accessToken.jti());
```

For a **DPoP proof** or a **one-time authorization code/token**, replaying `jti` or the handle after the first use can be an error. For a **reusable bearer access token**, anti-replay controls must match its semantics rather than mechanically banning any previously seen token ID.

### 5.3. Token Binding Does Not Replace Business Authorization

DPoP/mTLS protects **who can present the token**, yet the RS must still check:

```text
Token has valid issuer/signature?
  AND matches intended audience/resource?
  AND matches expected token type/profile?
  AND is unexpired and not revoked per policy?
  AND has valid sender proof/certificate?
  AND has sufficient scope?
  AND subject/tenant is authorized for the target object?
```

A token with a valid sender proof that lacks the required scope or belongs to the wrong tenant **must still be rejected**.

## 6. Sender-Constrained Access Tokens: From Bearer to Proof of Possession

A **bearer token** has the semantics "whoever holds the token string can present it" within its granted permissions and validity. A **sender-constrained token** adds the requirement that the requester must **prove possession of a key or certificate** bound to the token by the AS.

```mermaid
flowchart TD
    A["Client is issued access token T"] --> B{"What kind of token is it?"}
    B -->|Bearer| C["RS verifies token and authorization"]
    C --> D["Anyone holding T can try to replay it"]
    B -->|Sender-constrained| E["RS verifies token and binding to key/certificate"]
    E --> F{"Does current request include valid proof?"}
    F -->|Yes| G["Proceed to check scope and resource policy"]
    F -->|No| H["Reject replay/token theft"]
```

A sender constraint **does not turn a token into a single-use credential**. A legitimate client can still call the API multiple times with one access token, but **each request must satisfy the appropriate proof of key/certificate possession**.

### 6.1. Why Does It Reduce the Impact of Token Theft?

If an attacker only copies the token string `T` **without obtaining the bound private key or certificate identity**:

```text
T has cnf.jkt = K1 thumbprint
Client possesses private key matching K1

Attacker steals T without private key K1:
    Cannot produce a valid proof for a new request.

If attacker also compromises private key K1:
    Can still produce valid proofs -> requires revocation/containment.
```

Thus, sender constraints are **a layer that mitigates replay after the token string leaks**, not an absolute guarantee when the entire device or application is compromised.

### 6.2. Two Common Standard Mechanisms

| Mechanism | Sender Proof | Verifier | Deployment Requirements |
| --- | --- | --- | --- |
| **DPoP (RFC 9449)** | Proof JWT signed by client key for the HTTP request | AS at token endpoint; RS at API | Verify proof, `htm`, `htu`, `iat`, `jti`, `ath`, `cnf.jkt`, and nonce if required |
| **OAuth mTLS certificate-bound token (RFC 8705)** | TLS client certificate bound to the access token | AS/RS/gateway trusted boundary | Verify mTLS handshake and `cnf.x5t#S256` / certificate binding |

You do not "enable DPoP" by adding an arbitrary `X-DPoP-Enabled: true` header. You must implement the protocol, token binding, and profile-compliant validators at both the AS and RS.

## 7. DPoP: Per-HTTP-Request Proof Against Replay

**Demonstrating Proof of Possession (DPoP, RFC 9449)** lets a client use a private key to sign a proof JWT bound to an HTTP request. The AS can issue a **DPoP-bound access token**, and the RS checks whether the current request includes a proof matching the token.

### 7.1. API Request with DPoP

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-dpop-proof-jwt>
```

The access token and proof are **two different values**. The `Authorization: DPoP` header carries the DPoP-bound access token scheme per profile; the `DPoP` header carries the proof JWT. Do not let a client send an ID token or refresh token in place of an access token just because both look like JWTs.

Example **JOSE header** of a proof:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-jwk-x>",
    "y": "<public-jwk-y>"
  }
}
```

Example **payload**:

```json
{
  "jti": "proof-4f349e14-78c6-4a60-bbcf-381cc6e60a0d",
  "htm": "GET",
  "htu": "https://api.example.test/orders/42",
  "iat": 1893456000,
  "ath": "<base64url-sha256-of-access-token>"
}
```

All values are illustrative; a real proof must carry a signature created with the private key matching the public JWK. `jwk` in the header is the **public key**, **never** containing private key fields. `ath` is the **unpadded base64url encoding of SHA-256(access-token value)** per RFC 9449 for requests to an RS.

### 7.2. Fields Verified

| Component | Why Is It Important? | If Left Unchecked |
| --- | --- | --- |
| `typ=dpop+jwt` | Prevents confusing proofs with other JWT types | Cross-JWT confusion |
| `alg` and proof signature | Proves the sender holds the private key | Attacker crafts arbitrary proofs |
| `jwk` public key | Computes the thumbprint to compare with token binding | Attacker picks any key without matching token |
| `jti` | Unique identifier of the proof | Old proof can be replayed within validity window |
| `htm` | Binds HTTP method | Proof for GET used to call POST |
| `htu` | Binds target URI | Proof for resource A used at resource B |
| `iat` | Bounds proof freshness | Old proof reused hours later |
| `ath` | Binds proof to the current access token | Valid proof attached to a different token |
| `nonce` if required by AS/RS | Prevents pre-computation, strengthens freshness | Precomputed proofs / time-window abuse |
| Token `cnf.jkt` or equivalent binding | Binds the access token to the proof's public key | Attacker uses **their own key** to sign a proof for a stolen token |

A dangerous vulnerability is **verifying the DPoP JWT signature without comparing `jkt` against the token binding**: an attacker can sign a proof using any private key they generate and present it alongside someone else's access token. **The signature only proves possession of the key inside `jwk`; the authorization server determines whether that key is bound to the access token.**

### 7.3. Replaying a Signed DPoP Proof

```text
P1:
  jti = J-123
  htm = POST
  htu = https://api.example.test/orders
  iat = t
  ath = HASH(T)

Client sends P1 with token T -> request #1
Attacker copies P1 and T verbatim -> request #2
```

If the RS only checks the signature, `htm`, `htu`, `ath`, and `iat`, then `P1` would still pass on request #2 within the time window. Therefore, the RS needs **replay detection** on `jti` within the enforced replay window per RFC/profile.

**A DPoP proof is request-specific; a DPoP-bound access token can still be used repeatedly with different valid proofs.** Do not reject all requests after seeing the access token's `jti` once.

### 7.4. DPoP Nonce

When the AS/RS requires a DPoP nonce, the client obtains it via the challenge/header defined in RFC 9449 and generates a fresh proof carrying the matching `nonce` claim. Nonces help the server limit proof age and control how clients generate proofs.

However, **a nonce does not replace all replay-state checks**. Two requests could share the same valid nonce within the policy-permitted interval if the server does not enforce uniqueness. Combine `jti`, `iat`, proof binding, and replay state according to your model.

### 7.5. Do Not Derive the URI from Untrusted Headers

An RS behind a reverse proxy might observe internally:

```text
http://orders-service:8080/orders/42
```

while the external request is:

```text
https://api.example.test/orders/42
```

The `htu` verifier must use the **public HTTP target URI** per RFC 9449, with proper normalization/constraints at the **trusted proxy boundary**. Never construct the URI from `X-Forwarded-Host` or `X-Forwarded-Proto` self-reported by an Internet client, as an attacker can exploit that to trick proof verification into validating for another target.

Per the RFC, DPoP `htu` strips query and fragment components during URI matching. Therefore **do not assume the proof binds to query or body parameters**. For payment operations that must bind amounts or order IDs, implement separate **business transaction binding, authorization details, idempotency, and permission checks**.

### 7.6. Distributed Replay Store for DPoP

A multi-pod RS must store seen proof identifiers **with sufficient consistency**:

```text
Replay key (logical):
  (trusted issuer / token binding / jwk thumbprint / jti / verifier domain)

Value:
  first_seen_at
  expires_at
```

**The replay key must match the RFC/profile and topology**: do not use a bare system-wide `jti` if collisions across senders/issuers are possible, and do not partition keys by node so a proof can be replayed against another node. One common approach uses `(jkt, jti)` scoped to the verifier/trust domain, with a TTL covering the `iat` acceptance window plus appropriate clock skew.

Key technical requirements:

- **Atomic put-if-absent / unique insert**: only the first request with a given proof replay key proceeds.
- **Shared replay state** across all pods/hops to which the same proof may be sent.
- **TTL long enough** for the proof acceptance window + skew, yet bounded to prevent memory DoS.
- **Bounded memory / rate limits** so attackers cannot exhaust the cache by minting endless fresh `jti` values.
- **Fail closed per policy** if an endpoint strictly requires proof anti-replay and the replay store is unavailable.
- Never store raw access tokens or private keys in the replay cache.

**Read-then-write alone**:

```java
// WRONG: race between two concurrent requests.
if (!cache.contains(replayKey)) {
    cache.put(replayKey, now);
    allowRequest();
}
```

is insufficient: two threads can both read "not present." You need an **atomic** operation such as Redis `SET key value NX EX <ttl>` or a database unique constraint committed before side effects.

### 7.7. Limitations of DPoP

DPoP helps defeat **token-only theft replay**, yet:

- If an attacker can invoke the API **from inside the client holding the private key**, the attacker can still mint fresh proofs.
- If the private key is exfiltrated, the attacker can sign new proofs.
- DPoP does not encrypt bodies or stop a valid HTTP request from being re-issued by the same sender.
- DPoP does not replace idempotency for payment/business operations.
- DPoP does not turn an insufficient scope into a valid one or fix missing authorization.
- A misconfigured gateway or single-pod replay cache can break anti-replay.

Therefore, pair it with **key protection, token storage, TTLs, revocation, sender-bound verification, and business authorization**.

## 8. OAuth mTLS Certificate-Bound Tokens: Replay Requires the Certificate

**RFC 8705** supports OAuth mutual-TLS client authentication and certificate-bound access tokens. In the certificate-bound model, the token includes a `cnf` confirmation claim carrying the SHA-256 thumbprint of the certificate per profile, typically `x5t#S256`.

Abbreviated payload example:

```json
{
  "iss": "https://auth.example.test",
  "aud": "payments-api",
  "scope": "payments:create",
  "exp": 1893456600,
  "cnf": {
    "x5t#S256": "<certificate-sha256-thumbprint>"
  }
}
```

**Signature/issuer/audience must still be verified by the RS** for JWTs, or metadata obtained via trusted introspection for opaque tokens. `cnf` is not valid simply because it appears in caller-supplied JSON.

### 8.1. What Does a Valid Request Require?

1. The TLS handshake verifies the client certificate against trust policy.
2. The RS/gateway knows which **authenticated certificate** belongs to the current connection.
3. The RS matches that certificate's thumbprint against the token's `cnf.x5t#S256`.
4. The RS proceeds to verify `iss`, `aud`, `exp`, scope, revocation, and resource permissions.

If an attacker only holds token `T` without the certificate's corresponding private key, the attacker cannot prove possession at the mTLS boundary. If an attacker steals the certificate private key as well, the sender constraint is compromised and rotation/revocation is required.

### 8.2. Gateways and Header Spoofing

**Wrong:**

```http
GET /payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <certificate-bound-token>
X-Client-Cert: <attacker-controlled-string>
```

If the RS trusts `X-Client-Cert` from the Internet, an attacker can self-assert a matching certificate without performing an mTLS handshake. When TLS terminates at a gateway:

- The gateway must genuinely verify the certificate.
- Backends must receive certificate identity only over an **authenticated internal channel**, never trusting unfiltered inbound headers.
- The gateway must strip/overwrite caller-supplied headers under a clear trust-boundary configuration.
- The backend verifies the token binding against the trusted certificate context.

### 8.3. Does mTLS Prevent Duplicate Requests from the Same Client?

**Not necessarily.** mTLS proves the peer possesses the private key on the connection; a legitimate client can still call the same API twice. Someone who compromised the private key can do the same. To stop **duplicate payments**, you need idempotency/transaction controls; to stop **access token theft replay**, mTLS-bound tokens neutralize bare stolen token strings.

## 9. Refresh Token Replay and Rotation

A refresh token is a sensitive credential because it allows a client to **mint multiple new access tokens** without forcing the user to sign in again. A copied refresh token can extend an attack well past the `exp` of the current access token.

### 9.1. How Does Refresh Token Rotation Work?

With **refresh token rotation**, each valid refresh can:

1. Client sends refresh token `R1` to the AS token endpoint.
2. AS checks that `R1` is still active, matches the client/binding/grant, and has not been used.
3. AS **consumes/invalidates `R1`** and issues a new access token alongside a new refresh token `R2` (per policy).
4. Client stores `R2` securely and stops sending `R1`.
5. If a subsequent request reuses `R1`, the AS detects **reuse** and handles the risk per policy, potentially revoking the active refresh token family/grant.

```mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant X as Attacker

    C->>AS: grant_type=refresh_token, R1
    AS->>AS: Verify R1 ACTIVE; atomically consume R1
    AS-->>C: access token A2 + refresh token R2
    Note over X: Attacker holds a previously stolen copy of R1
    X->>AS: grant_type=refresh_token, R1
    AS->>AS: R1 already consumed -> reuse detected
    AS-->>X: invalid_grant (no tokens issued)
    AS->>AS: May revoke family/grant and alert
    C->>AS: Refresh using R2
    AS-->>C: May receive invalid_grant if family was revoked
```

**The AS cannot always tell who the attacker is from reuse alone.** The party presenting the old token might be an attacker, a legitimate client hitting a race condition, or a client retrying after a lost response. Yet replay/reuse is a strong signal requiring **policy-driven revocation and investigation**.

### 9.2. Refresh Request Example

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<R1>&client_id=mobile-public-client
```

For public clients, `client_id` is merely an identifier, **not a client authentication secret**. The AS needs sender-constraining, rotation, or binding mechanisms per security profile/policy; **never embed a static client secret in a mobile binary and assume refresh tokens are safe**.

### 9.3. Reuse Detection and Token Families

A logical data model:

```text
RefreshFamily {
  family_id,
  issuer,
  client_id,
  subject_or_service_principal,
  grant_id,
  sender_key_binding_if_any,
  absolute_expires_at,
  revoked_at
}

RefreshTokenRecord {
  token_id_or_hmac,
  family_id,
  generation,
  status: ACTIVE | CONSUMED | REVOKED | EXPIRED,
  issued_at,
  consumed_at,
  successor_token_id
}
```

This is **not a mandatory RFC schema**. Goals:

- Each family/generation has **one current usable refresh token** per rotation policy.
- Consumption and successor issuance occur **atomically**.
- If a consumed `R1` is re-presented, the AS does not issue `R3` via a race path.
- Family revocation cannot be undone by an older transaction writing stale data.
- Auditing/alerting and a family lifetime bound exist, without logging raw refresh tokens.

### 9.4. Races from the Same Client

Two tabs or two workers may call refresh with `R1` concurrently:

```text
Worker A: R1 -> AS -> R2 (success)
Worker B: R1 -> AS -> reuse detected
```

If the AS revokes the family upon reuse, **the legitimate client is also logged out**. That may be the right security reaction, but applications should avoid the race:

- **Single-flight refresh** per client/session/token family.
- Serialize refresh operations in multi-instance BFFs.
- Persist `R2` durably and stop using `R1` once refresh succeeds.
- On network timeout after sending `R1`, **do not retry `R1` indefinitely**; handle uncertain outcomes per the AS contract.
- If the AS supports a specific retry/idempotency/grace contract, follow it strictly; **do not assume `R1` is validly reusable**.

### 9.5. Rotation Does Not Replace Token Storage

Refresh tokens should be protected according to the architecture:

| Client Type | Storage/Protection Considerations |
| --- | --- |
| BFF / server-side | Encrypted secrets store/DB, access controls, session-scoped token handles, not exposed to frontend |
| Native mobile | OS Keychain/Keystore and anti-logging; consider rooted/jailbroken devices |
| Public SPA | XSS/JS-visible storage threat model; BFF if possible; rotation/sender constraint per policy |
| Backend service | Do not use user refresh tokens if only `client_credentials` is needed; protect client auth keys |

If an attacker reads each new token `R2` and keeps refreshing continuously, rotation **does not solve it alone** without reuse or compromise signals or sender constraints. **Rotation, expiry, revocation, and anomaly detection reinforce one another.**

### 9.6. Refresh Reuse Differs from Access-Token Replay

A **consumed** refresh token reused at the AS is a specific protocol condition to detect. An **unexpired** access token used across multiple requests with the same `jti` is not improper reuse by itself. Never apply one-time refresh token policy to access tokens at the RS, as that will break normal API clients.

## 10. Authorization Code Replay: A Code May Only Be Exchanged Once

In the **OAuth 2.0 Authorization Code Flow**, the AS redirects the browser with a **short-lived authorization code**. The client later exchanges the code at the token endpoint. The code is not an access token; it is a temporary credential to obtain tokens.

### 10.1. Callback Example

```http
GET /oidc/callback?code=<authorization-code>&state=<state-value> HTTP/1.1
Host: app.example.test
```

The AS must protect authorization codes with:

- **Short lifetime** and **single use**; any subsequent exchange must issue no tokens.
- Binding to `client_id` and `redirect_uri` per registration/protocol.
- **PKCE**: the authorization request carries `code_challenge` and the token request provides the matching `code_verifier`.
- **Client authentication** at the token endpoint for confidential clients when required by registration.
- Authorization response `state`/issuer correlation at the client to prevent login CSRF and mix-up.

### 10.2. Code Replay After Exchange

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant X as Attacker

    B->>C: Callback code=K, state=S
    C->>C: Verify state and expected issuer
    C->>AS: POST /token code=K, code_verifier=V
    AS->>AS: Verify client/redirect/PKCE, consume K atomically
    AS-->>C: Access token (ID token if OIDC)
    X->>AS: POST /token code=K, code_verifier=unknown
    AS-->>X: invalid_grant / no token
```

**PKCE stops an attacker holding only code `K` from exchanging it without verifier `V`**, even if the attacker intercepts the code **before** the legitimate client. One-time consumption stops the code from being exchanged **a second time** after succeeding. Both defenses address different attack windows.

### 10.3. PKCE Is Not Anti-Replay for Access Tokens

PKCE protects the **authorization code exchange**. An access token issued after exchanging the code remains a **bearer token** unless the AS sender-constrains it. Never claim "we used PKCE so stolen access tokens cannot be replayed."

### 10.4. Reused Codes and AS Response

If an authorization code is presented a second time, the AS must **reject** it and may revoke tokens already issued from that code per OAuth requirements/policy. Do not restore the code to active simply because the client timed out on the first attempt.

An important operational case:

```text
t0 Client sends K + V to /token
t1 AS consumes K, issues tokens
t2 Response is lost due to network timeout
t3 Client retries K + V
```

At `t3`, the AS may return `invalid_grant` because `K` was consumed; **the client must not bypass this by requesting to exchange the code again without a verifier**. If a provider defines an explicit idempotent retry protocol, follow that contract exactly; never assume one by default.

## 11. OIDC ID Token Replay: `nonce` and Correlation

An **ID token** is a JWT enabling the RP to verify an authentication event at the OP, not a credential for calling business APIs. Because it is a signed JWT, an old ID token can still pass signature verification until `exp`. If the RP accepts an ID token without binding it to the current Authentication Request, an attacker can attempt **ID-token substitution/replay** or session swapping.

### 11.1. What Does `nonce` Do?

In OIDC, the RP can send `nonce` in the Authentication Request, the OP places that value in the ID token, and the RP verifies the exact value stored for the transaction.

```text
Authentication request A:
    nonce = nA
ID token A:
    nonce = nA

Authentication request B:
    nonce = nB

Attacker injects ID token A into response/flow B:
    nA != nB -> reject
```

In the **OIDC Authorization Code Flow**, `nonce` is optional per OIDC Core, but if sent, the RP **must verify** the corresponding `nonce` claim. For OIDC flows returning ID tokens via the authorization endpoint (implicit/hybrid per profile), `nonce` is required; new applications should prefer **Authorization Code + PKCE**.

### 11.2. `state` vs. `nonce`

| Value | Where Created? | Where Checked? | Role |
| --- | --- | --- | --- |
| `state` | Client/RP | Authorization response callback | Links callback to browser/session/authorization transaction; prevents login CSRF |
| `nonce` | Client/RP | ID token after verification | Links ID token to Authentication Request; mitigates replay/token injection |
| `code_verifier` | OAuth client | AS token endpoint | Binds code to the client that initiated authorization |
| `jti` in ID token | OP | RP per profile/policy if needed | Token identifier; does not replace `nonce`/transaction binding |
| `auth_time` | OP | RP when freshness needed | Time of active user authentication; not a `nonce` |

**Do not use `state` as a bearer credential** or skip the `nonce` check just because the ID token signature is valid. Conversely, a valid `nonce` does not replace checking `iss`, `aud`, `exp`, `azp` when needed, and the signature.

### 11.3. `iss`, `aud`, and Multi-OP Mix-Up

An RP supporting multiple OPs must know the transaction's expected issuer. If an attacker injects an ID token with `iss=op-B` into a flow initiated with `OP-A`, the RP must reject it even if token B is validly signed.

**A token valid in one trust domain is not valid by default in another.** Never fetch JWKS from an arbitrary URL inside a JWT header or an unverified `iss` just to make a token pass.

### 11.4. An Old ID Token Does Not Prove Authentication Freshness

An ID token with a recent `iat` can be issued by the OP based on an old SSO session; `iat` does not mean the user just re-authenticated. When business rules require step-up or re-authentication, use `max_age` and check `auth_time` and `acr`/`amr` per policy, not just `nonce` and `iat`.

Replay protection and authentication assurance are **two complementary requirements**, not substitutes for each other.

## 12. One-Time Tokens, Device Codes, and Session Cookies

### 12.1. Password-Reset or Email-Verification Tokens

For tokens designed for single use, the backend should:

1. Issue high-entropy tokens bound to the **right account + action + expiry**.
2. Store tokens as hashes/HMACs where possible, never logging raw values.
3. Verify the token is valid and matches the right action/account.
4. **Atomically consume** before committing the action or within the same transaction.
5. Reject any resubmission of a consumed token, even from the original user's browser.

```text
Reset token P:
    account=user-123
    action=RESET_PASSWORD
    exp=t+10m

P attempt 1 + new password: consume -> success
P attempt 2: consumed -> reject
```

Never use a password-reset token to verify an email or modify MFA merely because it contains the right `sub`. **Action binding** is part of preventing token replay and cross-context confusion.

### 12.2. OAuth Device Authorization Grant

In RFC 8628, a device uses `device_code` to **poll the token endpoint repeatedly** while the user confirms on another device. This is **valid** protocol behavior:

- `authorization_pending`: client waits per `interval` and polls again.
- `slow_down`: client increases the interval by at least 5 seconds each time and maintains it.
- `access_denied`/`expired_token`: client stops.
- After authorization succeeds and tokens are issued, **the device code must not be reused to request more tokens**.

Therefore, **do not mark a device code "consumed" on the first poll while it is still pending**; that breaks Device Grant. At the same time, never allow the same device code to issue multiple unauthorized tokens after success.

The short `user_code` is for user entry, not an access token. The AS must defend against brute force / code guessing and display enough context so users are not tricked into approving **an attacker-initiated device**.

### 12.3. Session-Cookie Replay

A browser session often operates via a cookie:

```http
Cookie: __Host-rp-session=<opaque-session-id>
```

If an attacker obtains a valid session ID and replays it, the RP may treat requests as coming from the user. Defenses require:

- Appropriate `Secure`, `HttpOnly`, and `SameSite`; mitigate XSS/CSRF.
- Do not log cookies or put session IDs in URLs.
- High-entropy session IDs, rotated after login or privilege elevation to defeat fixation.
- Server-side idle/absolute expiry, logout/invalidation, and session versioning if needed.
- CSRF/Origin checks on state-changing requests; **`SameSite` does not replace CSRF protection**.
- Risk detection can observe IP/UA/device context without treating them as cryptographic proof.

**Session cookie replay differs from DPoP proof replay**: a cookie is legitimately reused across multiple requests within a session, so do not mark a session ID single-use and reject later calls. On logout, the server must invalidate session state; deleting the cookie only in the browser does not invalidate a stolen copy.

### 12.4. OIDC Back-Channel Logout Token

An OP can send a **signed Logout Token** to an RP to request ending a session. The RP must verify `iss`, `aud`, `iat`, `jti`, exact `events`, presence of `sub` or `sid`, **absence of `nonce`** per the Back-Channel Logout profile, the signature, and replay protection.

A re-sent logout event may be a **legitimate delivery retry** after a network failure; the RP must process it **idempotently**, without deleting accounts or causing out-of-scope side effects. Never accept an ordinary JWT ID token as a Logout Token just because it has `sub` and a valid signature.

## 13. Java Pseudocode: Resource Server Verifying a DPoP-Bound Access Token

The snippet below is **Java-like pseudocode** illustrating the verification steps and trust boundaries. Interfaces such as `AccessTokenValidator`, `SignedJwtParser`, `DpopReplayStore`, `TrustedRequestContext`, `Crypto`, and `AuthorizationPolicy` are illustrative abstractions, **not built-in Java/Spring Security classes**. In production, use tested libraries/SDKs compliant with RFC 9449.

```java
VerifiedPrincipal verifyDpopBoundRequest(
    HttpRequest request,
    TrustedRequestContext context
) {
    // 1. Extract the Access Token from Authorization: DPoP.
    // Do not treat the DPoP proof JWT as an access token.
    String rawToken = request.requireAuthorizationScheme("DPoP");

    // 2. Verify the access token appropriately at the RS:
    // JWT -> signature/iss/aud/typ/exp/scope/profile;
    // opaque -> introspection/active + trusted metadata.
    VerifiedAccessToken token = accessTokenValidator.validate(
        rawToken,
        context.expectedIssuer(),
        context.expectedResourceAudience()
    );
    if (!token.isDpopBound()) {
        throw unauthorized("token_not_dpop_bound");
    }

    // 3. Extract and parse DPoP proof; reject duplicate/malformed headers.
    String rawProof = request.requireSingleHeader("DPoP");
    SignedJwt proof = joseParser.requireSignedJwt(rawProof);
    dpopProfile.requireTypeAndAllowedAsymmetricAlgorithm(
        proof.header(), "dpop+jwt"
    );
    PublicJwk senderKey = dpopProfile.requirePublicJwk(
        proof.header()
    );
    signatureVerifier.requireValid(proof, senderKey);

    // 4. Public JWK is self-asserted by the proof: it must MATCH the key
    // bound in the access token / introspection cnf.jkt.
    String actualJkt = jwkThumbprint.sha256Base64Url(senderKey);
    if (!constantTime.equals(
            actualJkt, token.confirmationJwkThumbprint())) {
        throw unauthorized("sender_key_mismatch");
    }

    // 5. Proof must describe THIS EXACT HTTP request.
    dpopClaims.requireMethodEquals(
        proof.claims().htm(), request.method()
    );
    dpopClaims.requireUriEquals(
        proof.claims().htu(),
        context.trustedExternallyVisibleUriWithoutQueryOrFragment()
    );
    dpopClaims.requireRecentIssuedAt(
        proof.claims().iat(), clock.instant(),
        dpopPolicy.acceptedProofWindow(), dpopPolicy.clockTolerance()
    );
    dpopClaims.requireNonceIfConfigured(
        proof.claims().optionalNonce(), context.dpopNonceContext()
    );
    dpopClaims.requireAccessTokenHash(
        proof.claims().ath(), crypto.sha256Base64UrlAscii(rawToken)
    );

    // 6. Anti-replay must be atomic across the ENTIRE verifier domain.
    String jti = dpopClaims.requireNonEmptyJti(proof.claims());
    ReplayKey key = replayKeyFactory.forSenderAndProof(
        context.expectedIssuer(), actualJkt, jti
    );
    boolean firstUse = replayStore.putIfAbsentAtomically(
        key, clock.instant(), dpopPolicy.replayRecordTtl()
    );
    if (!firstUse) {
        throw unauthorized("dpop_proof_replayed");
    }

    // 7. Only after binding/proof pass, check scope and resource.
    // Business object-level authorization is checked in the handler.
    authorizationPolicy.requireScopesForRoute(
        token, request.routePolicy()
    );
    return VerifiedPrincipal.from(token);
}
```

### 13.1. Why This Ordering?

- **Step 2:** the token must be valid for the **RS's issuer and audience** before evaluating the sender makes sense.
- **Step 3:** a valid proof signature proves possession of the private key matching the public JWK, yet the public JWK is self-declared by the proof.
- **Step 4:** comparing `jkt` against the token's `cnf.jkt` stops an attacker from **signing a proof with their own key** to use a stolen token.
- **Step 5:** the proof applies only to the **current method/URI/token**, within a narrow time window and with a nonce if required by the server.
- **Step 6:** an atomic replay record prevents the **same proof** from being processed concurrently across two pods. Never use separate `contains` then `put`.
- **Step 7:** a token with a valid sender that lacks scope or ownership must still be rejected.

**Replay-store availability:** if the system requires strict one-time proofs and the Redis/DB replay store times out, **never silently skip Step 6** and allow the request. Policy should fail closed / return a dependency error, backed by HA for the replay store.

### 13.2. Replay Store TTL Must Match the Proof Time Window

```text
acceptedProofAge = 60 seconds (example)
allowedClockSkew = 10 seconds (example)

Replay state must cover every moment at which the proof
could still be accepted by the server.
```

**There is no universal mandatory 60/10-second rule**: configuration must follow RFC 9449 and system policy. If a store entry expires **before** the verifier stops accepting the old proof, an attacker can replay the proof after eviction while `iat` still falls within the acceptance window.

Across multiple nodes:

```text
Node A and Node B both verify proof (jkt=K1, jti=J1)

Shared Redis:
    SET dpop:K1:J1 1 NX EX <ttl>

Node A -> OK (first use)
Node B -> NIL/duplicate (reject)
```

The Redis command illustrates **atomic create-if-absent**; real keys require proper namespacing/encoding/HMAC, rate limits, quotas, HA, and integrity protections. Never place raw bearer tokens in Redis keys.

### 13.3. What If the First Request Fails After `jti` Is Consumed?

Example:

```text
t0 Client sends POST /payments with token T and proof P1
t1 RS verifies P1, records jti=J1 (one-time proof)
t2 Business database times out; request does not complete
t3 Client retries the exact same JWT proof P1
```

The replay store must **reject `P1`** at `t3`. The legitimate client should mint a **new proof `P2` with a fresh `jti`** for the HTTP retry, while reusing the **same business idempotency key** so payment is not created twice. Two mechanisms address **two distinct replay domains**:

- DPoP `jti`: an HTTP request proof may not be repeated.
- Payment idempotency key: a single business operation may not commit multiple times.

**Never delete `jti` from the replay store when the API returns 500** so the client can resend `P1`; if an attacker holds a copy of `P1`, doing so opens the door to replay.

## 14. Java Pseudocode: AS Detecting Refresh-Token Reuse

This code illustrates **transactional refresh rotation**. A real AS must also verify client auth, sender binding, grant policy, absolute/idle expiry, rate limits, and concurrency in a standard library/framework.

```java
RefreshResult rotateRefreshToken(
    RefreshTokenRequest request,
    TrustedClientIdentity client
) {
    // Do not use raw refresh token as DB primary key/log key.
    String lookup = tokenHashing.secureLookupHash(request.rawToken());

    RotationDecision decision =
        transactionManager.withSerializableTransaction(() -> {
        RefreshTokenRecord current = tokenRepository.findForUpdate(lookup)
            .orElseThrow(() -> invalidGrant());
        RefreshFamily family = familyRepository.findForUpdate(
            current.familyId()
        );

        clientBinding.requireMatches(current, family, client);
        refreshPolicy.requireGrantNotExpiredOrRevoked(family);
        refreshPolicy.requireSenderConstraintIfConfigured(
            request, current, family
        );

        if (current.status() == CONSUMED) {
            // Reusing an old refresh token after rotation:
            // do not issue new access/refresh tokens.
            familyRepository.revokeIfRequiredByPolicy(
                family.id(), "refresh_reuse_detected"
            );
            securityEvents.recordRefreshReuseWithoutRawToken(
                client.id(), family.id(), current.id()
            );
            // Return decision so transaction COMMITS revocation + audit.
            // Only return invalid_grant to client after commit.
            return RotationDecision.reused();
        }
        if (current.status() != ACTIVE) {
            return RotationDecision.rejected();
        }

        // Only one transaction may consume an ACTIVE token.
        tokenRepository.markConsumed(current.id(), clock.instant());
        RefreshTokenValue successor = secureTokenGenerator.randomRefreshToken();
        tokenRepository.insertActiveSuccessor(
            family.id(),
            current.generation() + 1,
            tokenHashing.secureLookupHash(successor.value())
        );

        AccessTokenValue access = accessTokenIssuer.issueWithinGrant(
            family, client, request.requestedScope()
        );
        return RotationDecision.issued(access, successor);
    });
    if (!decision.isIssued()) {
        throw invalidGrant();
    }
    return decision.result();
}
```

**Pseudocode is not a complete transaction recipe.** A production AS needs:

- Never lose the revocation/reuse event via a transaction rollback caused by throwing an exception. For instance, return `RotationDecision.reused()` to **commit state/audit first**, then emit `invalid_grant`; real implementations should use transactions/outboxes and proper error mapping.
- An atomic **check ACTIVE → consume → create successor** transition; two requests must never both see `ACTIVE` and both mint successors.
- Audits free of raw refresh tokens or access tokens.
- Real sender/client binding, never treating a public client's self-declared `client_id` as a secret.
- Enforcement of absolute/idle expiry, grant status, and subject/client/resource/scope policies.
- Handling lost responses where retrying a consumed token is an uncertain outcome; follow the provider contract rather than letting old tokens be reused indefinitely.
- Issuing tokens with permissions **no broader than the grant**, never elevating scopes during refresh.

### 14.1. A Race Condition Without a Transaction

```text
AS Pod A: SELECT R1 status=ACTIVE
AS Pod B: SELECT R1 status=ACTIVE
AS Pod A: UPDATE R1=CONSUMED; ISSUE R2
AS Pod B: UPDATE R1=CONSUMED; ISSUE R3

Consequence:
    Two uncontrolled refresh successors
```

Prevent this with transaction isolation, row locking, compare-and-swap, or a consistent state machine. A retry with `R1` **must not become an independent issuance** simply because the request hit another pod.

## 15. API Idempotency: Preventing Business Operation Replay

For payment APIs, **a legitimate client may need to retry** because a response was lost. If `POST /payments` creates a new payment every time, a **double charge** can occur even without any token attack.

### 15.1. Idempotency Key Design

```http
POST /payments HTTP/1.1
Host: api.example.test
Authorization: DPoP <access-token>
DPoP: <new-proof-for-this-request>
Idempotency-Key: 41e707af-c5d3-4d9d-aaf1-797d7289f220
Content-Type: application/json

{"orderId":"order-42","amount":250000,"currency":"VND"}
```

The server can enforce uniqueness by:

```text
(authenticatedSubjectOrClient,
 tenant,
 operationType,
 idempotencyKey)
```

and store a **request fingerprint / canonical business fields** to detect when a key is reused with a different payload. Valid retries with the **same key + same payload** can return the stored result or an in-progress status; **same key + different payload** must be handled per contract (usually a conflict error).

### 15.2. Why Adding Only an Idempotency Key Is Not Enough

- An attacker with a valid bearer token can supply a **fresh key** to create another payment if the RS skips permission/transaction-intent checks.
- If the idempotency key is not scoped by subject/tenant, user A can affect or read user B's result.
- If the key is recorded **after** the side effect, two concurrent requests can both create the payment.
- If the business payload is not bound to authorization details / the transaction, an attacker can alter the amount or recipient.

**Authorization and idempotency are two independent layers.** A fresh DPoP proof request does not automatically make a payment consented. For sensitive transactions, use authorization details / RAR, amount/object limits, step-up authentication, and resource-level authorization checks at commit.

### 15.3. Replay vs. Responsible Retry

| Observation | Client Sends | What Server Should Do |
| --- | --- | --- |
| Bearer access token used for 2 API reads | Same token, different requests | Normal if every request is valid |
| Exact same DPoP proof sent a 2nd time | Same `jti` and signature | Reject proof replay |
| Client retries DPoP request | Same access token, **new proof**, old business key | Validate new token/proof; apply idempotency |
| Already-rotated refresh token reused | Old `R1` | Reuse detection, policy family revocation |
| Authorization code used a 2nd time | Consumed code `K` | `invalid_grant` / reject |
| User submits POST twice with new keys | 2 business intents? | Verify semantics/authorization; do not guess |

## 16. Revocation, Introspection, and Post-Replay Detection

When token theft or replay is detected, **time to block the credential** is critical. Actions include:

1. Revoke the access token / refresh grant / token family at the AS according to capabilities.
2. Invalidate the RP session and rotate session IDs and keys/client credentials if compromised.
3. For opaque access tokens, the RS introspects and must honor `active=false` responses with a sufficiently short cache TTL.
4. For offline JWT access tokens, use a `jti` denylist, session/grant version, or online authorization checks if near-real-time revocation is needed.
5. Broadcast events to API/gateway nodes to clear caches and block tokens and token families.
6. Investigate the exfiltration vector: logs, telemetry, XSS, browser extensions, malware, storage permissions.

### 16.1. Revocation Gap

```text
09:00  AS issues JWT T, exp=09:15
09:05  T detected in use by attacker; AS revokes grant
09:06  RS checks JWT offline: signature/exp/scope only
```

If the RS lacks a denylist or online check, **`T` may continue to be accepted until 09:15**. Revoking a token on the AS does not alter the payload or signature of an already-issued JWT.

For opaque tokens, introspection can observe inactivity sooner, yet a **positive cache TTL** at the RS can also create a stale window. Choose TTLs and invalidation based on your **revocation freshness SLA**, not performance alone.

### 16.2. Introspection Timeout Must Never Fail Open

A flawed design:

```java
// WRONG: AS timeout -> allow token through.
try {
    return introspection.active(token);
} catch (NetworkTimeout e) {
    return true;
}
```

A timeout means **no trustworthy conclusion exists**; for APIs requiring authorization, **fail closed** by default and return an appropriate dependency-unavailable error instead of letting the token pass or assuming it is active.

A cache **previously verified active and still within policy TTL** may serve as permitted evidence depending on risk, but never call an unbounded stale cache an "anti-replay fallback."

### 16.3. Revoke Access Token or Refresh Token?

| Target | Upon Compromise/Replay | Limitations |
| --- | --- | --- |
| Access token `T` | Revoke/denylist `jti` or mark inactive, depending on token format | Offline JWTs may survive until `exp` if RS skips state checks |
| Refresh token `R` | Revoke current token/family/grant, blocking new mints | Already-issued access tokens may still be alive |
| RP session cookie `S` | Invalidate server session/version, clear cookie | OP SSO session and other API tokens may remain active |
| DPoP/mTLS key | Rotate/revoke key binding, invalidate tokens bound to key per policy | Key compromise may affect multiple tokens |
| OP SSO session | OIDC RP-Initiated / Back-Channel Logout per contract | OP logout does not automatically revoke every access token |

**A sound response blocks current tokens, blocks minting new tokens, and closes the credential leak path.** Merely adding rate limits after a refresh token has been stolen will not guarantee long-term safety.

## 17. Threat Model Across Every Trust Boundary

Replay protection should not be handed off to a single middleware and declared done. You must understand where attackers can obtain credentials, where verifiers receive them, and what constitutes anti-replay proof.

| Trust Boundary | What Leaks or Is Replayed | Issuer-Side Controls | Receiver-Side Controls |
| --- | --- | --- | --- |
| Browser → RP/BFF | Session cookie, callback code | `HttpOnly`/`Secure`, `state`/PKCE, CSP/XSS controls | Session invalidation, `state` binding, one-time code |
| Client → RS | Bearer access token | Secure storage, TLS, narrow scope/audience, TTL | Crypto/introspection, PoP, authorization |
| Client → AS `/token` | Refresh token | Protected storage, single-flight rotation | Atomic consume, reuse detection, client/sender binding |
| Browser → AS `/authorize` | Authorization request/code | `state`/`nonce`/PKCE, trusted redirect URI | Registered client/redirect, one-time code, policy |
| OP → RP back-channel | Signed Logout Token | Event signing, right recipient | Issuer/audience/events/`iat`/`jti`/replay store |
| Gateway → microservice | Forwarded token/identity | mTLS/service identity, header filtering | Trust-boundary enforcement, audience/RS identity |
| Webhook producer → consumer | Signed event and timestamp/ID | Signature/key/nonce, TLS | Signature verification, age limit, deduplication |
| RS → business database | Payment/order command | Request identity/idempotency key | Transaction uniqueness, object policy, audit |

### 17.1. Gateways Must Never Trust "Authenticated" External Headers

Dangerous example:

```http
POST /admin/refund HTTP/1.1
Host: api.example.test
Authorization: Bearer <possibly-stolen-token>
X-Authenticated-User: admin
X-Granted-Scopes: payments:refund
```

If the backend trusts these two self-declared headers without verifying the token and header origin, an attacker can **escalate privileges beyond replay**. The gateway must strip/overwrite identity headers from the Internet, pass verified principals over a trusted channel, and enforce issuer/audience/scope; the final service still checks operation permissions.

### 17.2. Token Exchange Does Not "Clean" a Stolen Token

In microservices, an access token may undergo **token exchange (RFC 8693)** into a token for another audience if permitted by the AS. If the source token is replayed and the AS fails to verify sender/subject/authorization, an attacker can attempt to exchange it for a downstream token.

Token exchange must verify:

- Is the caller authorized to exchange tokens?
- Is the source token active, and what are its issuer, audience, subject, and actor context?
- Are the requested audience, resource, and scopes permitted by policy?
- Are required token bindings, actor delegation, or confirmation claims enforced?
- Do the new token's **expiry and permissions stay within policy**?

Never treat token exchange as an anti-replay mechanism; it is a **grant/capability** that must be controlled.

### 17.3. Replay of Signed Webhooks Follows the Same Principle

An HMAC-signed webhook has a valid signature both on initial delivery and when an attacker replays the exact raw request. If the system uses webhooks to **grant permissions, transfer money, or trigger workflows**, verify timestamps/freshness and event IDs / idempotent consumption as well.

This illustrates the general rule: **a signature authenticates origin and integrity, not message freshness or single use.**

## 18. Case Study 1: Bearer Access Token Exposed via Observability

A SaaS system has:

```text
AS:             https://auth.example.test
Client:         reporting-web
RS:             reports-api
Access token:   JWT bearer
Audience:       reports-api
Scope:          reports:read
JWT lifetime:   15 minutes (illustrative)
```

### 18.1. Before the Incident

The application stores the access token on the backend and calls the API, yet an HTTP debug interceptor accidentally logs:

```text
Authorization: Bearer eyJ...<redacted>...
```

into logs accessible by many staff and external systems. An attacker reads the token while `exp` is still valid.

### 18.2. Attacker Replays the Token

The attacker sends:

```http
GET /reports/quarterly HTTP/1.1
Host: reports.example.test
Authorization: Bearer <stolen-jwt-access-token>
```

The RS checks `iss`, signature, `aud=reports-api`, `exp`, `scope=reports:read`, and report permissions. If the user has permission to view the report, **the stolen token carries that permission while active**; without a sender constraint, the attacker can read the report.

### 18.3. Mitigations in Priority Order

1. **Prevent leakage:** redact `Authorization`, audit logging/APM, restrict log access, run secret scanning, and limit retention.
2. **Limit blast radius:** reasonable access token TTL, audience scoped only to `reports-api`, `reports:read` scope, resource authorization.
3. **Block token-only replay:** DPoP/mTLS-bound access tokens when client, AS, and RS all support them.
4. **Containment:** revoke token/grant, invalidate cache / denylist `jti`, inspect refresh family, rotate compromised credentials/keys.
5. **Detection:** analyze request locations, volumes, and sender-proof failures without relying on IP/UA as sole proof.

### 18.4. What Not to Do

Never claim "the RS256 signature was verified so it cannot be replayed." A valid signature only states the token was signed by the AS and unaltered; **the attacker is using the exact AS-signed token**.

## 19. Case Study 2: Refresh Token Reuse and Session-Extension Attack

A mobile app uses refresh token rotation:

```text
Mobile device M1: refresh R1
AS token family: F1
Access token TTL: 10 minutes
Refresh family max age: per AS policy
```

### 19.1. Scenario Where Attacker Copies R1

```text
t0  Attacker steals R1 from compromised device/logs
t1  Legitimate client uses R1 -> AS issues R2
t2  Attacker uses R1 -> AS sees token already consumed
t3  AS rejects R1 and handles reuse per security policy
```

If the AS revokes family `F1`, the legitimate client may also be forced to sign in again. That is not necessarily a bug: **the AS cannot reliably determine which holder of the old token is the attacker**, so invalidating the family is a safe response.

### 19.2. What If the Attacker Uses R1 Before the Client?

```text
t0  Attacker uses R1 -> AS issues R2 to attacker
t1  Legitimate client uses R1 -> reuse detected
```

Even though reuse detection triggers late, the AS gets an opportunity to detect compromise and revoke the family. **However, if an attacker continually steals each new token `R2` or the sender private key**, rotation cannot stop every attack alone. Endpoint security, storage protection, sender binding, device integrity, and response protection are still required.

### 19.3. What If Two Legitimate Refresh Requests Run Concurrently?

This can produce a false-positive reuse if client concurrency is designed poorly. Use single-flight per family and atomic updates at the AS. Do not allow unlimited reuse of `R1` to paper over race bugs, as that defeats rotation.

### 19.4. User Logs Out While a Refresh Request Is In Flight

```text
t0 Client sends R1 to refresh
t1 User logs out; local session revoked
t2 AS issues R2
t3 Client receives R2 response
```

The client/BFF must check **session version/epoch** before persisting `R2`. If the session is already revoked, do not write `R2` to the active token store and send a revocation per policy. Never let a late refresh response **resurrect a logged-out session**.

## 20. Case Study 3: Proof Replay and Payment Transaction Replay

A payment backend uses a DPoP-bound access token `T`:

```text
AS:       https://auth.example.test
RS:       payments-api
Scope:    payments:create
Audience: payments-api
Proof P1: jti=J1, htm=POST, htu=https://api.example.test/payments
Body:     orderId=order-42, amount=250000 VND
```

### 20.1. Attacker Holds Only Access Token T

Without the bound private key, the attacker cannot construct a proof with the matching `jkt`, so the RS rejects the call. This is the benefit of sender constraints.

### 20.2. Attacker Holds Both Token T and a Copy of Proof P1

If `P1` has already been used, the RS's **atomic replay store** recognizes `jti=J1` and rejects the proof replay. Without replay state or with a single-pod store, an attacker could replay `P1` to another node within the valid `iat` window.

### 20.3. Attacker Holds the Private Key

The attacker can sign `P2` with a new `jti=J2` and matching `htm`/`htu`/`ath`. DPoP cannot completely stop an attacker who has compromised the sender key itself. The RS/AS must revoke the token and binding key, check anomalies, enforce business policies, and use transaction confirmation where appropriate.

### 20.4. Legitimate Client Retries a Payment

A legitimate client sends a new `P2` after a timeout while keeping the **old `Idempotency-Key`** for the same order/payment intent. The RS must:

- Verify `T`/`P2` for the new request.
- Verify scope, issuer, audience, and sender key.
- Verify the exact order, user, tenant, and amount.
- Prevent creating two payments for the same idempotency key via an atomic transaction.

**DPoP `jti` prevents proof replay; payment idempotency prevents side-effect replay.** Never substitute DPoP for business deduplication or use a payment key in place of authentication.

## 21. Detecting and Responding to Replay Incidents in Production

### 21.1. Signals Worth Monitoring

| Metric/Event | Purpose | Caution |
| --- | --- | --- |
| `refresh_token_reuse_detected_total` | Detect consumed `R1` re-presented | Never log raw refresh tokens |
| `dpop_jti_replay_rejected_total` | Detect duplicate proofs inside replay window | Prevent cache-flooding by attackers |
| `dpop_sender_binding_mismatch_total` | Token and public key/cert mismatch | Distinguish misconfiguration vs. compromise |
| `dpop_nonce_challenge_total` | Track nonce challenges and retries | Nonce challenges are not login failures |
| `authorization_code_reuse_total` | Detect reused codes | Distinguish network retries from theft |
| `session_reuse_after_revocation_total` | Requests using revoked session IDs | Restrict access to session identifier logs |
| `token_invalid_audience_total` | Token presented to the wrong RS | May be misconfiguration or attack |
| `access_token_revocation_lag_seconds` | Delay from revocation to RS rejection | Critical for offline JWTs / introspection caches |
| `replay_store_unavailable_total` | Anti-replay state storage errors | Never silently fail open |
| `payment_idempotency_conflict_total` | Same key with different payload | Do not leak another user's payment |
| `token_leak_prevention_alerts_total` | Logs/telemetry containing credentials | Improves detection coverage |

**Evaluate signals by rate and context**; never label a user an attacker solely from a new IP or two requests sharing a bearer token. Detecting refresh reuse or DPoP proof replay carries stronger technical weight than repeated normal token usage.

### 21.2. Minimum Incident Response Process

1. **Verify the signal:** was a proof `jti` actually duplicated, a refresh token consumed, or a token used out of context?
2. **Scope the incident:** issuer, client, audience, subject/service principal, token family, sender key, and affected RSs.
3. **Contain:** revoke tokens, families, sessions, and key bindings per capabilities; block minting new credentials if needed.
4. **Investigate the leak:** browser XSS, dependencies, logs, APM, gateway forwarding, mobile devices, client secrets/private keys.
5. **Recover:** user re-authentication/rotation, least privilege, audit executed business operations.
6. **Prevent recurrence:** verify atomic replay stores, TTLs, sender bindings, monitoring, load tests, and revocation SLAs.

Never publish raw tokens or session IDs in unprotected incident tickets or emails. Use **internal event IDs and HMAC credential fingerprints** with appropriate retention and access controls.

### 21.3. How Should the System Fail When the Replay Store Loses Connectivity?

For paths that **strictly require proof replay protection**, if Redis/DB cannot verify `jti` uniqueness:

```text
Replay store timeout
    -> no one-time proof guarantee
    -> FAIL CLOSED / dependency unavailable
    -> do not execute sensitive action
```

Never fall back to an isolated local in-memory replay cache without evaluating multi-node replay; an attacker can send a copy to another node. If an organization has reliable replicated state or a specialized outage profile, it requires a **security review and explicit boundaries**, never `catch (Exception) { return allow; }`.

## 22. Replay Protection Test Matrix

The cases below test **positive behavior, negative behavior, concurrency, failure modes, and token lifecycle**. Do not test only an `isValidJwt()` function and conclude replay protection works.

| Test Case | Input / Scenario | Expected Result |
| --- | --- | --- |
| Bearer access token used for two GETs | Legitimate client sends same `T`, sufficient permissions | **Both may succeed**; do not make access tokens one-time |
| Leaked bearer token | Attacker uses unexpired `T` at the intended RS | Threat test proving need for sender constraint/containment |
| Expired bearer token | `now >= exp` | RS rejects |
| Forged JWT signature | Payload altered to `scope=admin:*` | Signature validation rejects |
| Wrong JWT issuer | Token from another OP/AS | RS rejects |
| Wrong JWT audience | `aud=reports-api` at `payments-api` | RS rejects |
| Missing JWT scope | `orders:read` calling write endpoint | RS rejects |
| Valid scope but wrong owner | User A's token reading user B's order | RS rejects object authorization |
| Repeated JWT `jti` in normal API calls | Same token used across multiple GETs | Do not reject arbitrarily under bearer semantics |
| JWT access token used as ID token | `aud=api` at RP login | RP rejects wrong type/aud |
| ID token used as API bearer | `aud=client_id` at RS | RS rejects |
| Active opaque token | AS introspection `active=true` | RS still checks audience/scope/resource |
| Revoked opaque token | `active=false` | RS rejects per freshness policy |
| Introspection timeout | AS returns no decision | Fail closed / 503 or fresh evidence per policy |
| Stale introspection cache after revocation | Positive entry past TTL | Never allow past policy |
| Token forwarded by gateway across resources | `aud` excludes target RS | Do not forward as a generic bearer |
| Valid DPoP proof | Valid signature/`jkt`/`htm`/`htu`/`iat`/`ath`/`jti` | RS proceeds to business auth |
| Missing DPoP header | DPoP-bound token without proof | Reject |
| Invalid DPoP proof signature | Tampered proof JWT | Reject |
| DPoP `alg=none` | Unsigned JWT | Reject |
| Wrong DPoP `typ` | ID token masquerading as proof | Reject |
| DPoP `jwk` contains private fields | JWK is not public-only | Parser/profile rejects |
| DPoP sender key differs from token `cnf.jkt` | Attacker signs with own key | Reject sender mismatch |
| Wrong DPoP `htm` | GET proof used for POST | Reject |
| Wrong DPoP `htu` | Proof for endpoint A used at B | Reject |
| Wrong DPoP `ath` | Proof for token T1 used with T2 | Reject |
| Stale DPoP `iat` | Proof outside accepted window | Reject |
| Anomalous future DPoP `iat` | Clock skew exceeds policy | Reject |
| Missing DPoP nonce | AS/RS requires nonce | Challenge/reject per RFC 9449 |
| Wrong DPoP nonce | Old proof under nonce-required policy | Reject |
| DPoP `jti` replay | Same proof submitted a second time | Reject second proof |
| DPoP replay across two pods | Two requests with same `jti` hit A/B simultaneously | **Atomic shared store** accepts only one |
| DPoP replay store unavailable | Redis/DB timeout | Fail closed per security policy |
| DPoP cache TTL too short | Proof still inside accepted `iat` window | Test catches replay risk after eviction |
| DPoP random `jti` flood | Attacker creates millions of keys | Quota/rate/capacity prevents memory exhaustion |
| Spoofed gateway `X-Forwarded-Host` | Client spoofs external URI | Trusted target validation; ignore raw header |
| mTLS-bound token with matching cert | `cnf.x5t#S256` matches verified cert | Proceed to authorization |
| mTLS-bound token with wrong cert | Attacker holds only token `T` | Reject |
| Spoofed gateway `X-Client-Cert` | Client self-declares thumbprint | Do not treat as mTLS proof |
| Same mTLS client sends same business command twice | Legitimate peer | Idempotency/business checks prevent duplicate side effects |
| First use of refresh `R1` | Active, valid client/grant | AS consumes `R1` and issues `R2` |
| Second use of refresh `R1` | `R1` consumed | `invalid_grant`, reuse handling per policy |
| Parallel refresh `R1` | Two AS pods receive `R1` simultaneously | Only one successor; atomic CAS/transaction |
| Refresh `R1` wrong client | Token belongs to client A, request from client B | AS rejects |
| Refresh wrong sender key binding | Copied `R1` without key | AS rejects sender mismatch |
| Refresh token past absolute expiry | Grant/token family expired | AS rejects |
| Revoked refresh family | Presenting `R2` from revoked family | AS rejects |
| Refresh scope escalation | `R1` grant has only `read`, requests `write` | Do not grant beyond original authorization |
| Refresh timeout then retry | AS may have already consumed `R1` | Client avoids retry storm; handles per contract |
| First use of authorization code `K` | Valid code, client, redirect, PKCE | Token endpoint issues once |
| Reused authorization code `K` | `K` consumed | AS rejects, `invalid_grant` |
| Authorization code missing PKCE verifier | Public client requiring PKCE | AS rejects |
| Authorization code wrong client | `K` issued for client A, client B exchanges | AS rejects |
| Authorization code wrong redirect URI | Token request mismatches redirect binding | AS rejects |
| OIDC `nonce` mismatch | ID token A in transaction B | RP rejects |
| OIDC `state` mismatch | Callback from another session | RP rejects |
| OIDC wrong issuer | OP-B ID token in OP-A flow | RP rejects |
| First use of password-reset token `P` | Valid account/action, unexpired | Atomic consume, single update |
| Second use of password-reset token `P` | `P` already consumed | Reject |
| Reset token wrong action | Reset token used to verify email | Reject |
| Pending device code | Valid poll per RFC 8628 | Allow polling per interval |
| Succeeded device code | Polled again after token issuance | Do not issue extra tokens against policy |
| Session cookie `S` after logout | Session `S` server-revoked | RP rejects |
| Session `S` replayed from another machine | Stolen cookie | Monitor/enforce session binding, revoke; never treat User-Agent as crypto proof |
| Back-channel Logout Token replay | Same signed JWT `jti` | Idempotent and replay protection |
| Payment request retry | New DPoP proof, old idempotency key, old body | No double charge |
| Duplicate payment key with different body | Same key, different amount | Reject conflict per contract |
| Payment from wrong tenant | Valid token/proof but cross-tenant object | RS rejects |
| Debug logging | HTTP wire logs enabled | Must not leak raw bearer/refresh/DPoP private keys |

### 22.1. Organizing the Test Suite

**Unit tests** need a fake clock, deterministic scheduler, test token issuer, and fake replay store with atomic semantics. **Integration tests** must verify:

- JWTs/DPoP proofs are **genuinely signed with test keys**, not merely Base64URL-parsed.
- Multiple RS instances share a replay store under high concurrency.
- AS/RS tokens carry real issuer, audience, and token type/profile checks.
- Refresh rotation runs in real transactions with races between two requests.
- Redis/DB replay store timeouts and failovers.
- Reverse proxies with TLS termination, forwarding headers, and trusted external URLs.
- Network timeouts right after the AS consumes an authorization code or refresh token.
- Revocation propagation / cache TTL in real time or with a controlled fake clock.
- Payment/idempotency API transactions under rollbacks, crashes, and retries.

**Goal:** prove the system creates no unauthorized access or side effects **when tokens/proofs are replayed**, while **not mistakenly blocking valid multi-use access token requests**.

## 23. Common Anti-Patterns

| Anti-Pattern | Why Is It Wrong? | Proper Approach |
| --- | --- | --- |
| "Valid JWT signature means it cannot be replayed" | Signature does not prove bearer token sender | PoP/revocation/TTL/least privilege by risk |
| "Opaque tokens cannot be replayed" | Opaque tokens are still credentials if bearer | Introspection/binding/revocation/storage |
| "HTTPS solves all token theft" | Tokens can leak at endpoints/logs/XSS | Secret hygiene and sender constraints |
| Putting access tokens in query strings | Logs/referrers/history can expose them | `Authorization` header per profile |
| Logging `Authorization`/refresh tokens | Credentials copied from observability | Redact and secure logs |
| Checking `iss` while skipping `aud` | Valid AS token accepted by wrong RS | Audience binding at RS |
| Skipping scope/object-level checks | Replay has wide blast radius | Least privilege and object auth |
| Marking access token `jti` single-use | Breaks access-token semantics | Single-use only for appropriate token/proof types |
| Validating DPoP proof signature alone | Attacker signs with own key | Match proof key `jkt` to token `cnf` |
| DPoP checking only `iat` | Proof can replay inside time window | `jti` replay store and nonce when needed |
| Per-pod DPoP replay store | Attacker replays across nodes | Shared atomic replay store |
| `contains` then `put` | TOCTOU race | Atomic put-if-absent / unique insert |
| Replay entry TTL too short | Attacker waits for key eviction | TTL covers full acceptance window |
| Replay store outage -> allow | Drops anti-replay during vulnerability | Fail closed per policy |
| Treating `X-Client-Cert` header as mTLS | Attacker self-asserts certificate | Verified TLS peer / trusted gateway |
| Skipping `ath` in API DPoP | Proof can be paired with wrong token | Bind proof to exact access token |
| Deriving `htu` from untrusted forwarded host | URI confusion/spoofing | Trusted public URL context |
| Refresh tokens without rotation/binding | Copied token mints tokens long-term | Rotation/sender constraint per BCP |
| Two workers refreshing `R1` concurrently | False reuse, family revoked | Client single-flight and AS atomic consume |
| Retrying `R1` indefinitely after timeout | Violates one-time semantics | Handle ambiguous outcomes per contract |
| Still issuing `R3` on reuse detected | Extends attacker session | `invalid_grant` + incident policy |
| Family revocation rolled back on throw | Reports reuse while family stays active | Commit state/outbox before returning error |
| PKCE means access tokens cannot replay | PKCE binds only code exchange | Protect access tokens separately |
| Omitting `state` because `nonce` exists | Login CSRF / mix-up remains possible | Correlate by transaction/session |
| Trusting ID tokens for API calls | Wrong token type/audience | Dedicated access token validator |
| Checking `exp` on reset tokens without consuming | Link usable multiple times | Atomic one-time token consumption |
| Using raw session cookie as log ID | Leaks bearer session | Opaque event ID or keyed fingerprint |
| Deleting browser cookie without server invalidation | Stolen copy stays usable | Server-side revocation |
| Valid DPoP proof allows repeating payment | Proof does not bind business idempotency | Payment key / transaction uniqueness |
| Treating every HTTP retry as an attack | Legitimate clients experience timeouts | Idempotent retry contract |
| Caching introspection too long after revocation | Revoked tokens remain accepted | Freshness SLA / invalidation / short TTL |
| Fallback on AS timeout -> `active=true` | Fail-open authorization | Fail closed / unavailable |
| Blocking solely on IP/UA as proof | NAT/VPN/mobile false positives | Cryptographic proof + risk signals |
| Exchanging tokens for any audience | Confused deputy / privilege expansion | AS delegation, audience/scope policy |

## 24. Replay Protection Implementation Checklist

1. **Clear semantics:** access tokens work across multiple requests, refresh tokens rotate, authorization codes / one-time tokens are consumed, DPoP proofs have replay state—do not apply one rule to every credential?
2. **Trust boundaries:** AS, OP, client, RS, gateway, and session store enforce concrete issuer/client/resource bindings and never trust caller-supplied identity headers?
3. **JWT/opaque:** RS verifies token type/profile, signature or introspection, `iss`, `aud`, `exp`, `nbf`, scope, client/subject, and resource policy?
4. **Token exposure:** TLS, log redaction, no URL tokens, CSP/XSS protections, secure storage, and least privilege?
5. **Sender constraint:** for sensitive tokens, do AS/RS enforce DPoP/mTLS key/certificate bindings per policy?
6. **DPoP proof:** verify `typ`, `alg`, signature, public JWK, `jkt` binding, `htm`, `htu`, `iat`, `ath`, nonce, and `jti`?
7. **Replay store:** atomic put-if-absent, shared multi-instance, TTL covering `iat`/clock skew, capacity limits, fail-closed when unavailable?
8. **Gateway:** trustworthy externally visible URI reconstruction and verified mTLS peers; reject Internet-supplied `X-Forwarded-*` / `X-Client-Cert`?
9. **Refresh lifecycle:** rotation or sender-constraining per profile, token family, atomic consume, reuse detection, revocation/alerts, and client single-flight?
10. **Grant scope:** refresh requests cannot escalate scopes; new access tokens adhere to AS audience and lifetime policies?
11. **Authorization code:** one-time, short-lived, bound to client/redirect/PKCE and confidential client auth; replay errors not bypassed by infinite retries?
12. **OIDC login:** `state`/session/issuer correlation, `nonce` checked when sent, ID token issuer/audience/signature/expiry verified, step-up `auth_time` when needed?
13. **Session security:** `HttpOnly`, `Secure`, `SameSite`, CSRF, server-side invalidation, idle/absolute timeouts, and fixation resistance?
14. **One-time workflows:** password-reset, device-code, and logout-token flows each have proper state machines, expiry, and consumption/replay rules?
15. **Business side effects:** payment/idempotency keys bound to subject/tenant/operation/payload, atomic deduplication, and resource/transaction authorization?
16. **Revocation freshness:** offline JWT / opaque introspection caches have TTLs and invalidation meeting the time bound to block attackers after compromise?
17. **Cross-service:** never blindly forward bearer tokens/identities across multiple hops; enforce policy on token exchange and audience binding?
18. **Detection:** monitor DPoP `jti` replay, refresh reuse, wrong-audience access, post-logout session reuse, mTLS key mismatch, and token leaks?
19. **Incident response:** revoke tokens/families/keys/sessions, safely purge tokens from logs/telemetry, investigate leaks, and force re-authentication when needed?
20. **Concurrency tests:** two DPoP requests with same `jti` hitting two pods, two refresh requests with same `R1`, Redis outage, timeout after consume, JWT revocation gap?
21. **UX tests:** legitimate client can retry API calls with a fresh proof and old business key; not logged out when using a bearer access token twice normally?

## Summary

**What is a replay token?** In OAuth 2.0/OIDC, this typically refers to a **token replay attack**: an attacker **obtains and reuses a previously issued or used credential or message**, rather than forging an AS signature. **There is no standard token type named "replay token."**

**The decisive distinction** is that **ordinary bearer access tokens are legitimately used multiple times**, so repeating an access token's `jti` does not prove an attack. Conversely, **authorization codes, rotated refresh tokens, DPoP proofs, and one-time tokens** carry explicit uniqueness or single-use semantics; replaying them can be detected and rejected through state and atomic consumption.

Effective replay defense combines **TLS, token storage and log hygiene, short token lifetimes, `iss`/`aud`/`scope`/resource authorization, PKCE/`nonce`/`state` per flow, refresh rotation/reuse detection, sender-constrained access tokens (DPoP/mTLS), atomic replay stores, revocation/introspection freshness, and business idempotency**. No single layer replaces the others.

**References:** RFC 6749 (The OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage); RFC 7636 (PKCE); RFC 9700 (Best Current Practice for OAuth 2.0 Security); RFC 9449 (DPoP); RFC 8705 (OAuth mTLS and Certificate-Bound Access Tokens); RFC 7662 (Token Introspection); RFC 7009 (Token Revocation); RFC 7519 (JSON Web Token); RFC 8725 (JWT Best Current Practices); RFC 9068 (JWT Access Token Profile); RFC 8628 (Device Authorization Grant); RFC 8693 (Token Exchange); RFC 8707 (Resource Indicators); RFC 9396 (Rich Authorization Requests); OpenID Connect Core 1.0 (`nonce`, Authentication Request, and ID token validation); OpenID Connect Back-Channel Logout 1.0.
