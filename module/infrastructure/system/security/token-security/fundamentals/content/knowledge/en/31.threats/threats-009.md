# Replay — Token Replay Attacks

## 1. What Is Replay?

A **replay attack** occurs when an attacker acquires a previously valid token, authorization code, or authentication proof and **resends** it so the system accepts it as a fresh request. The attacker does not necessarily have to decrypt, modify contents, or forge the token's signature. Merely reusing the exposed credential may suffice to access resources or trigger unintended actions.

In the OAuth 2.0/OpenID Connect (OIDC) model, distinguish the parties:

| Component | Role in the Trust Model |
| --- | --- |
| **Authorization Server (AS) / OpenID Provider (OP)** | Authenticates principals and issues authorization codes, access tokens, refresh tokens, and optionally ID tokens. |
| **Client** | Application receiving tokens and presenting access tokens when calling APIs; responsible for protecting credentials and issued tokens. |
| **Resource Server (RS)** | API validating the token, `issuer`, `audience`, lifetime, permissions, and other constraints before granting access. |
| **Attacker** | May obtain a token or proof from logs, memory, browsers, compromised devices, or an intermediary component. |

Core point: **a valid token does not prove the presenter is the subject to whom the token was issued**. In particular, a *bearer token* operates on the rule "whoever holds the token can use it," unless the system enforces additional sender constraints.

> **Distinction to remember:** Sending multiple API requests with **the same access token** is normal OAuth behavior. A replay attack is an unauthorized party reusing a captured credential. Therefore, you cannot stop replay by treating every repeated use of an access token as suspicious.

## 2. How Does a Replay Attack Happen?

Suppose a system issues a JWT access token with `exp` five minutes out. The legitimate client calls `GET /api/orders` successfully. If the access token accidentally appears in logs or is extracted from a device, someone else can send a new request with that exact token while it remains valid.

```mermaid
sequenceDiagram
    participant U as Legitimate Client
    participant AS as Authorization Server
    participant API as Resource Server
    participant X as Attacker
    U->>AS: Authenticate / request access
    AS-->>U: Access token (bearer)
    U->>API: Call API + access token
    API-->>U: Authorized data
    Note over X: Obtains token copy from exposed source
    X->>API: Resend captured access token
    Note over API: Signature, exp, iss, aud, scope may all pass
    API-->>X: May return data without additional protections
```

Illustrative token payload that is **syntactically and claims-wise valid**, yet carries nothing proving the sender is the original client:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "token-id-abc"
}
```

This is solely an **illustrative payload**, not a complete JWT or usable token. An API verifying signature, `iss`, `aud`, `exp`, and `scope` may still accept a copy of the token. The `jti` claim gives the token a unique identifier; **`jti` by itself does not prohibit token replay**.

## 3. Replay Can Occur at Multiple Points in the Token Lifecycle

| Replayed Artifact | Typical Scenario | Potential Impact | Primary Control Point |
| --- | --- | --- | --- |
| **Bearer access token** (JWT or opaque) | Copy of token is resent to API while still valid. | Reading data, calling APIs, or acting within token permissions. | Protect storage/transit, short TTL, strict `aud`/`scope`, sender-constrained tokens if needed. |
| **Refresh token** | Long-lived token is stolen and used to request new access tokens. | Sustains access after the original access token expires. | Refresh token rotation with reuse detection, or sender binding. |
| **Authorization code** | Code is resubmitted to the token endpoint after prior use. | Risk of exchanging code for tokens if unconsumed or weakly client-bound. | Short-lived, single-use code bound to `client_id`/`redirect_uri` and PKCE. |
| **DPoP proof** | Attacker resends a proof JWT signed for a prior HTTP request. | Bypasses proof-of-possession layer if server fails to catch duplicate proofs. | Validate `htm`, `htu`, `iat`/nonce, `ath`, signature, and track `jti` within acceptance window. |
| **ID token / OIDC login response** | Old authentication response is injected into a new login flow. | Session mix-up or accepting an authentication result from another transaction. | Verify `iss`, `aud`, lifetime, and transaction-bound `nonce`/`state` when applicable. |

**Both JWTs and opaque tokens can be replayed.** JWTs allow local signature and claim checks at the RS; opaque tokens generally require lookup or introspection. Both verification approaches answer only "is the token acceptable?"—not necessarily "is the sender the party the token was issued to?"

### Replay Differs from Three Easily Confused Phenomena

- **Token forgery:** Crafting fake tokens, altering claims, or forging signatures; replay can reuse an authentic token unmodified.
- **Token expiration/revocation:** `exp` and revocation narrow the usability window, yet a valid copy can still be replayed beforehand.
- **Duplicate business requests:** A user or client may accidentally submit two valid payment commands. Preventing duplicate business execution uses *idempotency keys* or transaction bindings—a different problem from authenticating token ownership.

## 4. Why Standard JWT Checks Alone Are Insufficient

A Resource Server **must still** verify signatures and allowed algorithms, `iss`, `aud`, `exp`, `nbf` (if present), scopes, and profile-specific conditions. Those checks block wrong-origin, wrong-recipient, expired, or under-privileged tokens while shrinking blast radius on exposure.

However:

1. **Digital signatures authenticate integrity and issuer origin**, not who holds the token.
2. **`exp` bounds time**, without blocking reuse during the valid window.
3. **`jti` is merely an identifier**. Detecting replay of a single-use artifact requires server-side state or an equivalent anti-replay mechanism. Rejecting every access token `jti` on its second appearance would break normal API clients reusing one access token.
4. **`aud` and `scope` limit where and what is allowed**, not who is making the call.
5. **Opaque token introspection** can support faster revocation depending on architecture, yet `active: true` does not prove the token was not copied.

Therefore, token validity validation and replay protection are **two complementary layers of defense**.

## 5. Layered Defenses

### 5.1. Reduce Token Theft Opportunities

- Use **HTTPS/TLS** on every transport hop carrying tokens; secure internal links where tokens are forwarded too.
- Never place access/refresh tokens in query strings, URLs, logs, error messages, analytics tools, or distributed tracing data. When observability requires referencing, log masked identifiers or controlled digests.
- Prefer environment-appropriate storage: secure keystores on mobile; backend storage on servers; for web apps, consider Backend-for-Frontend or `HttpOnly`, `Secure`, `SameSite` cookies plus **CSRF protection** when authenticating via cookies.
- Bound lifetimes and privileges: short-lived access tokens, API-specific `aud`, minimal `scope`, and prompt revocation on risk detection.

**Limitations:** TLS protects data in transit, not tokens exposed via logs, XSS, malicious extensions, or compromised client devices. Short TTLs shrink the exploitation window without eliminating replay.

### 5.2. Sender-Constrained Tokens

With bearer tokens, APIs validate the token without requiring proof the sender holds a private key. With **sender-constrained tokens**, the token is bound to a certificate or cryptographic key, and every request must prove possession of the corresponding key.

**DPoP (Demonstrating Proof of Possession, RFC 9449):** The client signs a DPoP proof JWT with its private key. The API matches the proof's public key against the access token's confirmation binding, typically `cnf.jkt`, and verifies:

- Signature and structure of the DPoP proof under an accepted algorithm.
- `htm` = HTTP method and `htu` = target URI per DPoP normalization rules.
- `iat` within an acceptable window, or a valid server-required nonce.
- `ath` matching the hash of the access token sent with the request.
- Proof `jti` **has not been seen** within the RS's anti-replay window.

If an attacker copies only the access token **without the private key**, they cannot forge a valid proof for a new request. If they copy an old proof too, `jti` anti-replay tracking rejects the duplicate. Still, DPoP loses its guarantee if **both the token and private key are compromised**, and DPoP does not protect request body integrity by itself.

**mTLS-bound access tokens (RFC 8705):** The token is bound to a client certificate. The Resource Server must confirm the TLS connection's client certificate matches the token's binding (typically `cnf.x5t#S256`). A copied access token alone cannot call the API. This suits service-to-service environments or clients capable of certificate management.

> **Practical choice:** DPoP fits public clients handling application-layer keys and proofs; mTLS fits infrastructure with managed certificates. Both require coordinated deployment across the Authorization Server, client, and Resource Server.

### 5.3. Rotation and Refresh Token Reuse Detection

**Refresh token rotation** issues a fresh refresh token on every successful exchange while invalidating the previous one. When a consumed refresh token is presented again, the server treats it as a **reuse signal** and can revoke the entire *token family* or associated session, force re-authentication, and emit security alerts.

```mermaid
flowchart TD
    A[Client sends refresh token R1] --> B{Is R1 valid and unused?}
    B -->|Yes| C[Mark R1 used and issue R2 in an atomic transaction]
    C --> D[Client continues with R2]
    B -->|No, R1 already used| E[Reuse detected]
    E --> F[Revoke session or token family per policy]
    F --> G[Require re-authentication and log alert]
    B -->|Invalid / expired| H[Reject request]
```

The swap must be **atomic** so two concurrent requests cannot both succeed from one old refresh token. Backends normally store a **hash of the refresh token**, usage status, expiration, and token family ID—never storing or logging raw tokens. For public clients, OAuth 2.0 security guidance recommends sender-constrained refresh tokens **or** rotation to detect replay.

Operational note: network timeouts and retries can cause legitimate clients to resend a recently rotated token. Design retry handling, transactions, and alerting carefully so genuine reuse isn't missed while transient network errors don't lock out sessions unnecessarily.

### 5.4. Single-Use Artifacts and Anti-Replay for Login Responses

- **Authorization codes** must be short-lived and marked consumed immediately upon the first successful exchange; validate client, redirect URI, and PKCE (`code_verifier` vs. `code_challenge`). Marking "used" must be concurrency-safe.
- **OAuth `state`** binds authorization responses to initiating requests and defends against CSRF/response injection; match against the pending session rather than accepting stale values arbitrarily.
- **OIDC `nonce`** binds ID tokens to corresponding authentication requests where applicable; additionally validate `iss`, `aud`, lifetime, and required OIDC claims. ID tokens authenticate users to clients—**never substitute them for access tokens to call APIs**.
- **State-changing business transactions** like payments need idempotency keys bound to account/request and stored outcomes. This prevents duplicate business execution even from legitimate clients.

## 6. Illustrative DPoP Replay Control at the Resource Server

The following pseudocode focuses on the **replay layer**, assuming signature, key binding, and claims of both access token and DPoP proof were verified beforehand. Production implementations must use standard libraries rather than writing custom parsers or cryptographic verifiers.

```text
function authorizeDpopRequest(request, accessToken, proofJwt):
    verifyAccessTokenSignatureIssuerAudienceExpiryAndScopes(accessToken)
    proof = verifyDpopSignatureAndRequiredClaims(proofJwt)
    require proof.htm == request.method
    require normalizeHtu(proof.htu) == normalizeRequestTarget(request)
    require proof.ath == base64url(sha256(rawAccessToken(accessToken)))
    require proof.publicKeyThumbprint == accessToken.cnf.jkt
    require timestampOrServerNonceIsValid(proof, request)

    key = "dpop:seen:" + resourceServerId + ":" + proof.publicKeyThumbprint + ":" + proof.jti
    firstSeen = replayStore.setIfAbsent(key, "1", ttl = proofAcceptanceWindow)
    require firstSeen  // Reject replay if this proof was already seen

    return allowRequest()
```

**Implementation requirements:**

1. `setIfAbsent` and TTL assignment must be **one atomic operation** (e.g., Redis `SET key value NX EX seconds`), never split into `GET` then `SET` due to race conditions.
2. The TTL window must account for clock skew and accepted proof/nonce lifetimes. Scaled API instances must share anti-replay state or an equivalent mechanism; per-instance in-memory caches miss cross-instance replays.
3. Anti-replay keys must be partitioned by verification scope and sender key to prevent collisions across unrelated clients. Bound time windows and storage to protect caches from abuse.
4. Checking `htu`, `htm`, `ath`, `cnf.jkt`, `iat`/nonce, and signatures are all mandatory; storing `jti` **alone** without those checks does not produce a secure DPoP deployment.

**Do not apply this pattern directly to every bearer access token.** Access tokens are legitimately reused across many requests; banning access token `jti` reuse turns tokens single-use and breaks standard OAuth clients. Per-request replay state belongs on **DPoP proofs**, authorization codes, rotated refresh tokens, or inherently single-use operations.

## 7. Detection and Incident Response

Signals warranting investigation include: reuse of a **consumed** refresh token, duplicate DPoP `jti` within a valid window, anomalous concurrent access within one session, or requests with mismatched key/URI/method proofs. A changing IP address or user-agent **alone is insufficient** to prove replay, as mobile networks, proxies, and legitimate devices shift.

Upon detection:

1. Reject requests bearing invalid proofs, codes, or refresh tokens and record scrubbed security logs.
2. For refresh token reuse, enforce policy to invalidate the token family/session; for exposed tokens, revoke related tokens where supported.
3. Require re-authentication or step-up auth where appropriate; investigate leak sources such as logs, XSS, devices, or compromised services.
4. Track reuse counts, impacted sessions, retry false-positive rates, and token revocation latency.

Never log raw access tokens, refresh tokens, proof JWTs, or private keys during incident handling.

## 8. Self-Check Scenarios

**Scenario A — Unexpired JWT:** A JWT has a valid signature, `aud`, and `scope`. An attacker copies it and calls the API within its validity window. **Conclusion:** Signature and claims checks are mandatory yet do not stop bearer replay; consider sender binding and reducing token exposure.

**Scenario B — Same DPoP proof sent twice:** The first request with a valid proof succeeds. Another request repeats the exact same proof. **Conclusion:** The Resource Server must reject duplicate proof `jti` within the acceptance window; checking only signature and expiry leaves a vulnerability.

**Scenario C — Reusing refresh token R1:** The server rotated R1 to R2, then receives R1 again. **Conclusion:** This is a reuse signal that must be detected, handled via token-family policy, and investigated; concurrent requests must never both pass rotation.

**Scenario D — User clicks Pay twice:** Both requests use legitimate tokens and fresh valid proofs (if applicable). **Conclusion:** This is duplicate business execution; enforce idempotency or transaction locks rather than relying solely on token anti-replay.

### Pre-Production Checklist

- [ ] RS properly validates signature/algorithm, `iss`, `aud`, lifetime, and access token permissions.
- [ ] Sensitive tokens never appear in URLs, logs, traces, or uncontrolled storage.
- [ ] TTL, scope, audience, and revocation policies match risk levels.
- [ ] For sender-constrained tokens, RS verifies key/certificate bindings and per-request proofs.
- [ ] DPoP proofs enforce atomic `jti` replay tracking with shared state across scaled instances.
- [ ] Refresh token rotation consumes old tokens atomically and detects reuse.
- [ ] Authorization codes are single-use; `state`, PKCE, and OIDC `nonce` are validated per flow.
- [ ] Critical state-changing APIs enforce business-level duplicate-execution protection.
- [ ] Test plans cover replay, concurrency races, retries, and suspected-exposure response.

**Remember:** Replay requires no forged tokens. A real, properly signed, unexpired token becomes an attack vector the moment someone else acquires it. Effective defense combines **token protection, claims validation, least privilege, sender constraints, single-use artifact controls, and reuse detection** tailored to each token type.

*Standards for deeper study:* RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 8705 (OAuth 2.0 mTLS), RFC 9449 (OAuth 2.0 DPoP), RFC 9700 (Best Current Practice for OAuth 2.0 Security), and OpenID Connect Core 1.0.
