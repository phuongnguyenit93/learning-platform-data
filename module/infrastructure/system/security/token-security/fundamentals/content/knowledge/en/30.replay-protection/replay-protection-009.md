# JTI and Replay Cache

An application receives a **JWT access token** with a valid signature, right `iss`, matching `aud` for the resource server, sufficient `scope`, and unexpired `exp`. An attacker copies the exact token and resends it. Because no bytes changed, the JWS signature remains valid. If the system verifies only the signature and expiration, the replayed request may still be accepted. This is the **replay attack** problem: reusing a previously valid message or credential at an unauthorized time or in an unauthorized context.

A JWT can carry the **`jti` (JWT ID)** claim—the unique identifier of a token per RFC 7519. However, **having `jti` does not mean replay is prevented**. To detect when a message is reused, the verifier needs a **replay cache** or equivalent state mechanism: recording used IDs, checking freshness, and marking consumption **atomically**, within an appropriate scope and time window.

The crux is **knowing which token types are allowed to be reused**. An ordinary Bearer access token is legitimately used across multiple requests, so "store `jti` on first sight and reject all subsequent requests" breaks the API. Conversely, a **DPoP proof** or **JWT client assertion** with a one-time policy must be rejected if reused inside its validity window, even when the signature remains valid.

This lesson belongs to the **Replay protection** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`. It covers `jti`, replay cache models, retention periods, distributed design, Java/Spring Security and Redis, and preventing token theft/replay in OAuth 2.0/OIDC—while distinguishing **JWTs, opaque tokens, access tokens, refresh tokens, ID tokens**, issuers, audiences, scopes, claims, storage, and revocation.

> **Principle:** A replay cache is meaningful only when paired with a **verified protocol/profile**, an **appropriate identifier**, **properly scoped cache keys**, a **TTL covering the acceptance window**, and an **atomic check-and-record operation**. Never treat `jti` alone as authentication, never replace signature/claims validation with a cache, and never enforce a one-time policy on all Bearer access tokens.

## 1. What Is a Replay Attack in Token Security?

**Replay** is the reuse of a prior token, proof, or assertion to make a recipient process it again even though the protocol expects the message to be valid only once, for a single transaction, or for a specific request.

Example:

```text
T0  Client A generates JWT proof P (jti=p-123).
T1  Client A sends P to the API; request is verified and processed.
T2  Attacker copies P from an insecure location.
T3  Attacker resends P unmodified.
T4  P's signature is still valid; without replay detection
    or request binding, the API risks reprocessing it.
```

However, **not every second request is an illegitimate replay**. Some credentials are intentionally reusable:

| Artifact | Legitimately Reusable? | Appropriate Anti-Replay Controls |
|---|---|---|
| **Bearer access token** | **Yes**, typically across many requests until `exp`/revocation. | TLS, secure storage, short TTL, `aud`/`scope`, revocation, sender constraints where applicable. |
| **DPoP proof JWT** | **Must not replay the same proof** within its validity window. | Proof signature, `htm`/`htu`/`iat`/`jti`, `ath`, `nonce` when required; replay cache keyed by proof key + ID. |
| **JWT client assertion** | Profile-dependent; typically must prevent assertion reuse. | Signature, `iss`/`sub`/`aud`/`exp`/`jti`, replay cache, and client authentication policy. |
| **One-time authorization code** | **No**. | AS atomically consumes code, binds client/redirect/PKCE; does not rely on JWT `jti`. |
| **Rotating refresh token** | Old token generally cannot be reused after successful rotation. | Atomic rotation, token-family/reuse detection, sender constraints when present. |
| **OIDC nonce** | Value binding an ID token to a login transaction. | Match nonce per transaction; stops login/ID-token replay per flow. |
| **One-time link/action token** | **No** when designed for single use. | Server-side consume state or replay cache with context-appropriate key/TTL. |
| **Opaque access token** | Usually reusable as a Bearer token. | Introspection/grant state, TTL/revocation/sender constraints; do not assume a JWT `jti`. |

An API designed to serve repeated `GET` requests with the same access token **cannot equate "same token" with "attacker replaying"** without further evidence.

## 2. What Does `jti` Mean in RFC 7519?

`jti` stands for **JWT ID**—a registered claim carrying a unique identifier for a specific JWT. RFC 7519 §4.1.7 requires values to be assigned in a manner ensuring **negligible probability of collision**, even across multiple issuers participating in the same system.

Example payload:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "iat": 1795410000,
  "exp": 1795410600,
  "scope": "orders.read",
  "jti": "9e44c75f-45cb-4e97-98e8-bb59ad623bdb"
}
```

Meaning:

- `jti` helps **distinguish JWTs**, even when `sub`, `aud`, and scope match.
- It can support **replay detection, audit correlation, and per-token revocation**.
- Not every JWT is required to carry `jti`; requirement depends on the profile.
- `jti` **is not inherently secret** and **is not a signature**, password, or proof of key possession.
- `jti` **does not confer automatic one-time semantics**: explicit verifier state and rules are required.
- Always treat `jti` as **untrusted input until the token/proof is verified**.

A string like `jti="abc"` can still be syntactically valid, yet **never** use predictable or high-collision values when anti-replay uniqueness is needed. Generate using a CSPRNG with sufficient entropy (e.g., 128 random bits) or a UUID v4 from a strong random source.

## 3. Example Distinguishing IDs by Reusability

Three JWTs from the same issuer:

```text
Access JWT A:
  jti = access-001
  aud = orders-api
  scope = orders.read
  May be used multiple times within TTL per OAuth Bearer policy.

DPoP proof P:
  jti = proof-001
  htm = GET
  htu = https://api.example.test/orders/123
  Generated fresh per request; P must not be reused.

Client assertion C:
  jti = assertion-001
  aud = https://id.example.test/oauth2/token
  Used for client authentication at the AS per policy;
  replaying the same assertion may need to be blocked.
```

**Same claim name `jti`, yet different lifecycles and cache scopes.** Never use one global cache keyed only by raw `jti` across all token types.

## 4. Signature Validation Does Not Equal Replay Detection

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant RC as Replay Cache
    participant A as Attacker
    C->>RS: Signed one-time proof P, jti=p1
    RS->>RS: Verify signature + profile + time + request binding
    RS->>RC: Atomic mark if absent (proof-key, jti)
    RC-->>RS: FIRST_USE
    RS-->>C: Allowed request
    A->>RS: Copy same proof P, same jti=p1
    RS->>RS: Signature still valid
    RS->>RC: Atomic mark if absent (proof-key, jti)
    RC-->>RS: ALREADY_USED
    RS-->>A: Reject replay
```

A signed token can be replayed **intact**. There is no need to break RSA, alter payloads, or guess secrets.

**A cache only detects repetition within the scope where state was stored.** It does not prove the first request came from a trusted principal if the proof could be stolen **before first use**. Sender binding, TLS, issuer verification, and request bindings remain necessary—do not place all defenses on the replay cache.

## 5. Threat Model: What Does the Attacker Obtain?

| Scenario | Attacker Capability | How Far Does a Replay Cache Help? |
|---|---|---|
| Copies a **Bearer access token** from logs. | Calls multiple APIs with real token. | Cannot block solely with one-time `jti` if reuse is permitted; needs revocation / sender constraints. |
| Copies an already-used **DPoP proof**. | Re-sends the exact proof. | Replay cache can reject within the same verifier scope. |
| Copies a DPoP proof **before first use** and access token. | Can race requests. | Cache guarantees only one winner, **not that the winner is the legitimate client**. |
| **DPoP private key** leaks. | Generates new proofs with different `jti`s. | Cache alone is insufficient; rotate/revoke tokens/keys. |
| Copies a JWT client assertion. | Tries to fetch tokens using old assertion. | Assertion replay cache can block the second attempt. |
| Client private signing key leaks. | Generates new assertions with new `jti`s. | Cache does not replace key-compromise response. |
| Copies an old rotated refresh token. | Tries to redeem old token. | Token-family reuse detector is the right tool, not merely a JWT cache. |
| Concurrent attack across multiple RS nodes. | Two requests with the same `jti` simultaneously. | Requires an atomic shared cache/consensus, not separate local maps. |
| Cache becomes unavailable. | Tries to force verifier to skip check. | Needs clear fail-closed/failure handling; avoid silent bypasses. |
| Floods arbitrary `jti` values. | Exhausts RAM / cache operations. | Validate before inserting; enforce quotas, limits, and rate limiting. |

## 6. What Needs Protection: Token, Proof, Assertion, or Operation?

Before deploying a replay cache, answer:

1. **Which messages carry "at most once" semantics?** JWT client assertions, DPoP proofs, one-time actions?
2. **How is the issuer/creator trusted?** JWS signature/MAC and trusted key source?
3. **Acceptance window:** `exp`/`iat`/max proof age/nonce lifetime?
4. **Uniqueness scope:** issuer, client ID, signing key thumbprint, token type, tenant/trust domain?
5. **Impact of replay:** duplicate token issuance, duplicate payment, unauthorized login?
6. **Legitimate retries:** HTTP clients may retry on timeouts; how is idempotency handled separately?
7. **Where does state live?** AS, RP, gateway, RS, or a Redis cluster?
8. **How does it fail when cache is lost?** Never validate and grant access without a replay record.

A replay cache unaware of protocol step ordering can cause **security flaws** or **functional breakage**.

## 7. When Must `jti` Be Required?

There is no rule that "every JWT must have `jti`." Common cases:

| Profile | Appropriate Rule |
|---|---|
| **General JWT (RFC 7519)** | `jti` is an **optional** registered claim. |
| **JWT Bearer assertion (RFC 7523)** | `jti` can be used by profiles to assist anti-replay; if server requires one-time use, enforce presence/uniqueness. |
| **DPoP proof (RFC 9449)** | **`jti` is required** as the unique ID of the proof. |
| **OIDC ID token** | Uses `nonce` to bind the authentication transaction when requested; `jti` is not mandatory by default. |
| **JWT access token (RFC 9068)** | May carry `jti` per token profile; never use it to make every API call single-use. |
| **One-time custom JWT** | Require `jti` if the one-time contract depends on this ID. |

If a one-time profile requires `jti` and a token omits it, the verifier must **reject** rather than arbitrarily falling back to `sub`/`iat` or an unvetted token hash as a "backup jti."

## 8. How to Generate `jti`

The goal is **negligible collision probability**. Two common choices:

- **UUID v4** from a secure random source.
- **128–256 bits from a CSPRNG**, encoded as unpadded Base64URL.

Java 17 example:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class JwtIdGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newJwtId() {
        byte[] random = new byte[16]; // 128-bit random ID
        RNG.nextBytes(random);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random);
    }
}
```

A 128-bit random ID gives a sufficiently large space for typical systems, provided the CSPRNG works properly without seed-reuse bugs. **Never use**:

- `System.currentTimeMillis()` or epoch seconds as a unique `jti`.
- `sub`/email/client ID as `jti`.
- A local counter that resets on restart without an issuer/instance namespace.
- Non-cryptographic `Random` for sensitive IDs.
- Caller-supplied `jti` values echoed by an issuer without checking/enforcing uniqueness per contract.

**`jti` does not need to be a secret**, yet should not contain PII or sensitive internal metadata. Avoid printing raw `jti`s/tokens in high-cardinality metrics.

## 9. What Does a Replay Cache Store?

A **replay cache** is short-lived state tracking whether an identifier has already been **successfully used the first time** within the window where replay must be blocked.

Two views:

| Form | Example | Meaning |
|---|---|---|
| **Seen-set** | `SET key 1 NX EX ttl` | Allows only the first request to claim the key. |
| **State record** | `(issuer, client, jti) → CONSUMED / PENDING / RESULT` | Combines replay protection with explicitly designed transaction/idempotency handling. |

For one-time proofs, **atomic check-and-insert** is required. Flawed pattern:

```text
if (!cache.exists(key)) {
    processRequest();
    cache.put(key);
}
```

Two threads can both see the key missing, run the logic, and **both succeed**. In distributed services, the race can cross two different pods.

## 10. Should Replay Checks Run After or Before Signature Verification?

**Never let an unverified `jti` drive authorization or write state under attacker control.**

For a one-time JWT assertion or proof, safe ordering is:

1. Reject oversized/malformed tokens and excessive parser depth or disallowed algorithms.
2. Select the trusted issuer/proof key per configuration and JOSE rules.
3. **Verify signature**, critical headers, and token type.
4. Validate `iss`/`sub`/`aud`/`exp`/`iat`/`nbf` per profile.
5. For DPoP, validate `htm`, `htu`, `ath`, and `nonce`/`cnf.jkt` where applicable.
6. Validate required `jti` is a non-empty string within length bounds and matching the uniqueness contract.
7. **Atomically reserve** the replay key in the shared cache.
8. If the key already exists, reject replay; only on success execute the protected operation.
9. Enforce business authorization/idempotency and record credential-free audits.

You may check a preliminary **rate-limited cache** for DoS mitigation, provided it never replaces cryptographic verification and never lets attackers pre-insert untrusted IDs to block legitimate requests (*cache poisoning*).

```mermaid
flowchart TD
    R[Receive one-time JWT / proof] --> P{Format + profile valid?}
    P -- No --> D[Reject]
    P -- Yes --> S{Signature + trusted key valid?}
    S -- No --> D
    S -- Yes --> C{Time, audience, binding, jti valid?}
    C -- No --> D
    C -- Yes --> X{Atomic claim replay key}
    X -- Already used --> D
    X -- First use --> A[Continue authorization / operation]
```

**Define "consumption" semantics clearly:** for one-time proofs, reserving before running the operation stops concurrent requests. If the operation fails after reservation, retrying with the **same proof** may be rejected. That is not inherently a bug; the client should mint a fresh proof or rely on a separate idempotency mechanism.

## 11. Replay Cache Keys Must Be Safely Namespaced

**Never use raw `jti` as a single Redis key across all protocols.** Identical IDs can be generated across different issuers, clients, and keys; attackers may also deliberately pick colliding IDs if a profile permits.

Key scoping by protocol:

| Protocol | Recommended Key Scope | Why? |
|---|---|---|
| JWT client assertion | `issuer/AS + client_id + assertion_jti` | A `jti` is unique within issuer–client–purpose; avoids cross-client interference. |
| DPoP proof | `proof public-key thumbprint + proof_jti` within shared verifier/AS domain. | `jti` is unique per key context, not globally across unrelated keys. |
| One-time action JWT | `token_issuer + token_type + action_id/jti` | Action tokens do not collide with logins or assertions. |
| Request nonce | `nonce issuer/transaction + nonce` | Nonce is valid within a specific flow and timeframe. |
| Refresh family | `grant/family ID + token version/hash` | Reuse detection is rotation state, not a generic JWT proof cache. |

In multi-issuer systems, add a **trusted issuer namespace**; with multiple RSs, define the **shared scope** explicitly. If a proof can reach multiple endpoints under the same key context, do not arbitrarily include `htu` in the replay key so a copied proof gets accepted at another endpoint; verify `htm`/`htu` independently.

### Domain Separation

An example input structure for building cache keys:

```text
domain = dpop-proof-v1
trustedKeyThumbprint = BASE64URL_JWK_THUMBPRINT
jti = VERIFIED_PROOF_JTI

cacheKey = HMAC(cacheKeySecret,
    canonicalEncode(domain, trustedKeyThumbprint, jti))
```

Use **HMAC-SHA-256 with a dedicated cache/audit key** to avoid leaking raw `jti`/key context in logs or Redis dashboards. HMAC alone does not fix flawed scoping logic or colliding `jti`s; it simply produces an **opaque bounded key** with domain separation.

## 12. Why Not Just `SHA-256(jti)`?

An unkeyed SHA-256 hash can serve as a digest when confidentiality is not needed, yet:

- If `jti` is predictable, its hash is equally predictable.
- Hashing `jti` alone fails to separate client, issuer, and proof-key contexts.
- Components must be encoded unambiguously so `"ab|c"` and `"a|bc"` never yield the same input text.
- Never treat a cache hash as **proof of a valid signature**.

**Recommendation:** generate IDs with a CSPRNG, validate against the profile, use canonical encoding, and apply keyed HMAC namespacing when hiding identifiers. Access controls on Redis reads remain mandatory.

## 13. Replay Cache TTL: Must Live Until the End of the Acceptance Window

Keeping `jti` too short creates a vulnerability: the same proof/assertion is replayed after the cache entry expires while **the proof itself is still accepted by the verifier**. Keeping it too long increases memory, cost, cleanup lag, and DoS surface.

**Invariant to maintain:**

```text
replayCacheEntryExpiry >=
    the latest timestamp at which a verifier could still accept
    the same proof/assertion under policy.
```

For a JWT assertion with mandatory `exp` and a max TTL cap:

```text
cacheTtlAtConsume >=
    max(0, exp + allowedClockSkew - verifierNow)
    + smallSafetyMargin
```

If verifiers have differing clock skew, compute against the **worst-case acceptance window**. Avoid accepting far-future `exp` values just because the cache could hold them: enforce a max assertion lifetime first.

### Example

```text
Assertion iat = 10:00
Assertion exp = 10:05
Verifier now = 10:02
Allowed skew = 30s
Safety margin = 30s

Cache should retain jti until at least 10:06 per policy,
corresponding to ~4 minutes remaining TTL from 10:02.
```

This is an illustrative formula only; if a profile enforces a shorter nonce/freshness window consistently, use the matching bound. **Never set an arbitrary 60-second TTL** when an assertion remains acceptable for 3 minutes.

## 14. TTL for DPoP Proofs Differs from JWT Access Tokens

A DPoP proof carries `iat` and optionally a server-supplied `nonce`; it is checked against the verifier's **short freshness window**. It does not use `exp` like a normal JWT access token.

Illustrative policy:

```text
DPoP proof accepted if:
  signature verified
  typ = dpop+jwt
  htm/htu match current request
  ath matches associated access token when applicable
  iat not older than 5 minutes
  iat not farther than 30 seconds in the future
  nonce matches current server challenge if required

Replay cache entry:
  keep until latest acceptance deadline for this proof,
  including allowed skew and safety margin.
```

When inserted on the first request, TTL can use a conservative bound of **max proof age + future skew + margin**, guarding against clock differences across verifiers rather than using the access token's `exp`.

**Do not reuse one TTL across all protocols.** A 5-minute assertion, 1–5 minute DPoP freshness window, and 15-minute access JWT have distinct semantics.

## 15. DPoP: Claims That Must Accompany `jti`

DPoP (RFC 9449) uses a **JWT proof** signed by the client's private key, carrying the public JWK in its header and bound to the HTTP request.

Example payload:

```json
{
  "jti": "proof-9c6e2b21",
  "htm": "GET",
  "htu": "https://api.example.test/orders/123",
  "iat": 1795410000,
  "ath": "BASE64URL_SHA256_OF_ACCESS_TOKEN"
}
```

Illustrative protected header:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_BASE64URL",
    "y": "PUBLIC_Y_BASE64URL"
  }
}
```

**Example is not a valid JWK for verification**; the coordinates are placeholders.

The resource server must check:

- Proof signature using the public JWK in the header and an allowed algorithm (no symmetric/`none`).
- Public key thumbprint actually matches the access token's trusted `cnf.jkt`.
- `htm` matches the HTTP method.
- `htu` matches the target URI per RFC 9449 canonicalization, excluding query/fragment when building `htu` per spec.
- `iat` lies inside the server's accepted freshness window.
- `jti` has not been reused within the proof-key scope and window.
- `ath` matches the access token hash for DPoP proofs sent alongside an access token to an RS.
- `nonce` matches the server challenge if the RS/AS requires a DPoP nonce.
- The access token itself passes issuer, audience, `exp`, scope, and authorization checks.

**A DPoP proof is not an access token.** The proof may be valid while the access token is revoked, wrong `aud`, or missing scope ⇒ the request must still be rejected.

## 16. DPoP Replay Key: Why Include the Public Key?

Suppose two legitimate clients with public keys `C1` and `C2` both pick `jti=abc` (by coincidence or via an attacker). If the cache stores bare `abc` globally, client `C2` gets falsely flagged as "replay" even though its proof uses a different key.

Including the **JWK thumbprint** (RFC 7638) resolves key scoping:

```text
K1 = replay:dpop:<jkt(C1)>:<abc>
K2 = replay:dpop:<jkt(C2)>:<abc>

K1 != K2 => no false collision between two different public keys.
```

Conversely, when **the same private key `C1`** signs two DPoP proofs sharing `jti=abc` within the window, the replay cache should reject the second proof even if `htm` or `htu` differs. Do not scope the cache by URL so narrowly that **the same proof ID under the same key** can be reused across endpoints. If multiple independent verifiers must enforce global uniqueness per protocol, they must share consistent state/partitions.

## 17. JWT Client Assertions and One-Time Issuance

With JWT Bearer Client Authentication/Assertions (RFC 7523 and OAuth/OIDC profiles), the token endpoint may receive a signed assertion to authenticate a confidential client.

Example payload:

```json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://id.example.test/oauth2/token",
  "iat": 1795410000,
  "exp": 1795410300,
  "jti": "assertion-7f11a2"
}
```

The AS must verify:

1. The client registered the JWT assertion auth method and signing key.
2. JWS signature is valid under the **trusted client public key**.
3. `iss`/`sub` match the client ID per profile.
4. `aud` matches the token endpoint / issuer identifier per registration contract.
5. `exp`, `nbf`, `iat`, and maximum assertion lifetime.
6. `jti` is present if policy requires one-time use; cache key binds client + AS scope + `jti`.
7. **Atomic claim** before issuing an access token.
8. Grant/scope/client authorization independent of the assertion signature.

When an assertion is replayed, the AS **must not issue another access token just because the signature and `exp` are still valid** if the profile requires single use. A leaked client secret or private key can mint fresh assertions with different `jti`s; a replay cache does not replace rotating or revoking compromised credentials.

## 18. OIDC `nonce` and ID Tokens: Related but Not `jti`

An OIDC RP may send `nonce` in an Authentication Request and must verify `nonce` in the ID token per flow requirements.

```text
RP creates login transaction X:
  state = random_state_X
  nonce = random_nonce_X

OP issues ID token:
  iss/aud/exp/iat valid
  nonce = random_nonce_X

RP:
  verify signature + OIDC claims
  match nonce with transaction X
  mark/complete login transaction X
```

If an attacker sends an ID token from **transaction Y** to complete X, the `nonce` mismatch blocks login replay/substitution.

**`nonce` is a transaction binding**, not a generic replacement for DPoP `jti`. You may need one-time state for the authorization response / login transaction, yet keep it distinct from a JWT assertion replay cache. When a flow does not require `nonce` per profile, rely on other protections such as `state`, PKCE, and issuer validation per standards.

## 19. Replay Cache vs. Token Revocation: Two Different Kinds of State

| Replay Cache | Revocation / Denylist |
|---|---|
| Answers **has this proof/assertion already been used?** | Answers **is this token/grant still valid?** |
| Usually short TTL matching the proof/assertion acceptance window. | TTL can last until token/grant expiry or per security policy. |
| When entry **exists** → typically reject reuse. | When entry **exists** → reject revoked token. |
| Typically uses `jti` of a **one-time credential**. | Can use `jti` of an **access JWT** to block a leaked token. |
| New entry may be written on **first use**. | Entry is written when a token is revoked or compromised. |
| Does not verify issuer or authorization itself. | Does not verify signature or claims itself. |

A JWT access token `jti=access-001` can be accepted by an RS across **100 legitimate GET requests**. It must not be written into a one-time cache on the first GET unless **the token profile explicitly mandates single use**.

Conversely, if the AS revokes `access-001`, the RS can consult a denylist to reject **every subsequent request**, even though the token's signature remains valid.

## 20. Why Can't a Cache Detect All Bearer Token Theft?

A Bearer access token is reusable by design. If an attacker replays the exact token:

- The signature is valid.
- `jti` is unchanged.
- TTL has not expired.
- The RS has no evidence inside the token itself distinguishing the rightful holder's request from the attacker's.

Mitigations include:

- TLS on every hop and keeping `Authorization` out of logs.
- Secure browser/mobile token storage, reducing leaks via XSS, browser extensions, and backups.
- Short access token TTL, minimal audience and scopes.
- **Token revocation** / denylist / introspection and incident response.
- **Sender-constrained tokens**: DPoP or mTLS token binding.
- Object/tenant authorization; rate limiting and anomaly detection.
- Refresh token rotation and reuse detection (limiting long-term session hijacking).

**A replay cache for DPoP proofs curbs reuse of a captured proof**, yet if the private proof key leaks, an attacker can generate fresh proofs; rotate keys and revoke bound tokens upon compromise.

## 21. Redis Replay Cache: Why Are Atomic Operations Mandatory?

In a service running multiple pods, suppose two requests with DPoP `jti=p-123` hit two pods:

```text
Pod A: GET replay:p-123 -> nil
Pod B: GET replay:p-123 -> nil
Pod A: SET replay:p-123 1
Pod B: SET replay:p-123 1
Pod A: ACCEPT
Pod B: ACCEPT   <-- replay slipped through
```

This is a **time-of-check to time-of-use (TOCTOU)** race. Never split "check" and "mark" into two separate Redis commands when security relies on uniqueness.

Redis supports a single command:

```redis
SET replay:dpop:v1:<opaque-key> 1 NX EX 600
```

Meaning:

- `NX`: set only if the key **does not already exist**.
- `EX 600`: set the TTL **in the same atomic operation** (600 seconds is illustrative).
- Success: the first request claimed the key.
- Null because the key already exists: treat as **replay**.
- Redis timeout/exception with unknown outcome: **never assume acceptance by default**.

**Never use `SETNX` followed by a separate `EXPIRE`.** If the process crashes between the two commands, the entry may never expire, causing DoS or manual cleanup headaches.

### What Guarantees Apply

A single Redis primary executes `SET NX EX` atomically on the primary at execution time. However, it **does not automatically guarantee exactly-once behavior across failovers or asynchronous replicas**. If a newly written state was not yet durable/replicated when the primary fails, a replay entry can be lost. Evaluate failover/durability and security SLAs, especially for financial or high-risk operations.

## 22. Key and TTL Design for Production Proof Caches

Example namespace design:

```text
dpop:<HMAC-SHA256(
  "dpop-v1" + keyThumbprint + verifiedJti
)>

client-assertion:<HMAC-SHA256(
  "client-assertion-v1" + trustedIssuer + clientId + verifiedJti
)>
```

To avoid encoding ambiguity, use **length-prefixing** or **Base64URL-encode each field before joining with a delimiter outside the alphabet**; never concatenate raw strings naively.

### What the Key Builder Must Guarantee

- Proper **domain separation**: DPoP vs. assertions never share a namespace.
- Proper **identity namespace**: trusted issuer/client or proof public-key thumbprint.
- `jti` already verified by JWS and profile, with **bounded length**.
- HMAC key kept in a **dedicated secret store**, separate from the AS signing private key.
- No raw JWT/PII inside Redis keys or logs.
- All RSs sharing a replay scope use **identical canonical encoding and HMAC key config**.
- A **version prefix** allowing controlled serialization/cache schema changes.
- Cache TTL derived from the **latest possible acceptance of the proof**, not arbitrarily from access token expiry.

### Avoiding Wrong TTLs When `iat` Is in the Future

If a proof carries an `iat` slightly in the future yet within permitted skew, the proof can remain acceptable longer than an older proof. Pick a TTL large enough to **cover future allowance + max proof age + margin** from first consumption, or compute the exact deadline per policy. Never simply take `now - iat` and assume all verifiers share identical clocks.

## 23. Java Spring Data Redis: Atomic Replay Claim

The example below is a **cache component integrable into Spring Boot 3 / Spring Data Redis**. It accepts inputs only from a layer that has **already verified the DPoP proof**, derives an opaque HMAC-SHA-256 replay key, and calls Redis `setIfAbsent` with a TTL.

```java
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.Objects;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisDpopReplayCache {

    private static final String DOMAIN = "dpop-proof-v1";
    private static final String REDIS_PREFIX = "replay:dpop:v1:";
    private static final Base64.Encoder B64 =
        Base64.getUrlEncoder().withoutPadding();

    private final StringRedisTemplate redis;
    private final byte[] cacheKeySecret;

    public RedisDpopReplayCache(
            StringRedisTemplate redis,
            byte[] cacheKeySecret) {

        this.redis = Objects.requireNonNull(redis, "redis");
        Objects.requireNonNull(cacheKeySecret, "cacheKeySecret");

        if (cacheKeySecret.length < 32) {
            throw new IllegalArgumentException(
                "Use a dedicated 256-bit or stronger HMAC key");
        }
        this.cacheKeySecret = cacheKeySecret.clone();
    }

    /**
     * Call ONLY AFTER:
     * - DPoP signature, typ, alg, public key are verified;
     * - htm, htu, iat, ath, nonce (when required) are valid;
     * - jkt matches access token's cnf.jkt (if applicable);
     * - jti has been validated for type/length/non-empty.
     *
     * ttl must be server-determined to cover the acceptance window.
     * true = first use, false = replay.
     * On Redis errors: throw so caller fails closed.
     */
    public boolean reserve(
            String verifiedJwkThumbprint,
            String verifiedJti,
            Duration ttl) {

        requireBounded(verifiedJwkThumbprint, "jkt", 128);
        requireBounded(verifiedJti, "jti", 256);

        if (ttl == null || ttl.isNegative() || ttl.isZero()
                || ttl.compareTo(Duration.ofMinutes(15)) > 0) {
            throw new IllegalArgumentException("Invalid cache TTL");
        }

        String key = REDIS_PREFIX
            + hmacDigest(canonical(
                DOMAIN, verifiedJwkThumbprint, verifiedJti));

        final Boolean firstUse;
        try {
            // Redis SET key value NX PX/EX ttl: atomic.
            firstUse = redis.opsForValue()
                .setIfAbsent(key, "1", ttl);
        } catch (DataAccessException e) {
            // Do not log raw proof, jti, or secret.
            throw new IllegalStateException(
                "Replay protection unavailable", e);
        }

        if (firstUse == null) {
            throw new IllegalStateException(
                "Replay protection result unknown");
        }

        return firstUse.booleanValue();
    }

    private static void requireBounded(
            String value, String name, int maxChars) {
        if (value == null || value.isBlank()
                || value.length() > maxChars) {
            throw new IllegalArgumentException(
                "Invalid verified " + name);
        }
    }

    private static String canonical(String... fields) {
        StringBuilder b = new StringBuilder();
        for (String field : fields) {
            if (b.length() > 0) {
                b.append('.');
            }
            b.append(B64.encodeToString(
                field.getBytes(StandardCharsets.UTF_8)));
        }
        return b.toString();
    }

    private String hmacDigest(String data) {
        try {
            Mac hmac = Mac.getInstance("HmacSHA256");
            hmac.init(new SecretKeySpec(
                cacheKeySecret, "HmacSHA256"));

            byte[] digest = hmac.doFinal(
                data.getBytes(StandardCharsets.UTF_8));
            return B64.encodeToString(digest);
        } catch (java.security.GeneralSecurityException e) {
            throw new IllegalStateException(
                "Replay key hashing unavailable", e);
        }
    }
}
```

### Important Limitations of This Example

- **This is only a cache component**; it does **not** parse JWTs or verify DPoP signatures or token claims.
- `verifiedJwkThumbprint` must be the RFC 7638 JWK thumbprint computed from a **verified public key**, never blindly copied from text input.
- `verifiedJti` must be passed only after verifying the proof profile and input length.
- `Duration.ofMinutes(15)` is a **server-imposed demo ceiling**, not an RFC requirement of 15 minutes. If the proof window policy is shorter, pick a matching bound.
- The HMAC secret must come from a CSPRNG, live in a secret manager, and stay consistent across verifiers sharing the replay domain. Plan secret rotation carefully, because changing the secret changes cache keys.
- `false` means the cache key already existed, **not** proof that the first request completed its business transaction.
- Redis failover, eviction, and multi-region setups must be addressed separately; this example does not solve them automatically.
- Never let the caller specify TTL. TTL must be set by server policy to ensure a proof cannot be re-accepted after entry expiry.
- With verified data, treat `IllegalArgumentException` as a configuration/input validation error without leaking raw details externally.

## 24. Wiring the Replay Cache into the Right Place in a DPoP Verifier

Service pipeline pseudocode:

```java
// Pseudocode: NOT default Spring Security / RFC classes.

AuthenticatedAccessToken access =
    accessTokenValidator.validate(
        authorizationHeader,
        expectedIssuer,
        expectedAudience);

VerifiedDpopProof proof =
    dpopProofValidator.verify(
        dpopHeader,
        requestMethod,
        targetHtu,
        access.rawTokenHash(),
        expectedNonceIfRequired);

// Validator already:
// - checked typ=dpop+jwt, allowed asymmetric alg, JWS signature
// - computed JWK thumbprint, matched access.cnf.jkt
// - checked htm/htu/iat/ath/nonce
// - checked jti string type, bounded

Duration replayTtl =
    proofTimePolicy.ttlCoveringAcceptableWindow(proof);

boolean firstUse = redisDpopReplayCache.reserve(
    proof.jwkThumbprint(),
    proof.jti(),
    replayTtl);

if (!firstUse) {
    throw new InvalidDpopProofException("Replayed proof");
}

// Even after reserve, enforce business authorization.
authorization.enforceScopeTenantAndOwner(access, request);
return operation.execute(request);
```

### Validation Order and Side Effects

**Reserve only after the proof has been verified** so attackers cannot use arbitrary `jti` values to poison the cache. With DPoP, if API authorization later rejects the request, the proof may remain consumed; that is a safe policy choice rather than recklessly "deleting the record to let them retry."

If you wish to avoid consuming a proof when a route will certainly return `403`, you can evaluate **pure read-only authorization checks** beforehand, provided **no business side effects execute before the atomic reserve** and failure paths open no races.

## 25. Testing Atomicity: 100 Concurrent Requests with the Same JTI

Test concept:

```text
Given:
  100 requests with SAME fully verified DPoP proof
  same JWK thumbprint and jti
  10 application pods
  shared Redis primary

When:
  all 100 call atomic SET NX with identical replay key

Expect:
  exactly one obtains first-use reservation,
  99 obtain already-used,
  ZERO request accepted on a cache error.
```

This guarantees **at-most-one successful reservation within one Redis consistency domain**, not an exactly-once business operation.

Running multiple independent Redis primaries without shared state can result in **two first-use successes** for the same proof. In multi-region architectures, coordinate state or scope geographically/by tenant so one replay domain has consistent state.

## 26. Multiple Regions: Is Eventual Replication Enough?

Suppose:

```text
Region A cache: no jti=p1
Region B cache: no jti=p1

Attacker sends proof p1 to both A and B simultaneously.
A writes p1 to cache A; B writes p1 to cache B.
Replication A <-> B arrives 100ms later.
Both thought p1 was FIRST_USE.
```

If replay must be blocked **across regions**, per-region eventual consistency is **insufficient**.

Design options depending on business sensitivity:

1. **Authoritative shared replay store** with atomic compare-and-set across all verifiers in scope.
2. **Deterministic routing/partitioning** by thumbprint/key scope to one owner region, with failover that preserves uniqueness.
3. **Strongly consistent distributed datastore** if global single use is mandatory.
4. Explicit **geographic acceptance boundaries**; never claim global replay protection if unenforceable.
5. Separate **idempotency / business transaction uniqueness** for side effects, such as a unique operation ID in the database.

**Never advertise "Redis cluster = global exactly-once"** merely because Redis supports `SET NX`. Atomicity on one primary does not resolve two asynchronous primaries or lost failover records.

## 27. When Redis Failover Loses Records

A Redis instance receives `SET key NX EX 600` and returns `OK`, yet the record has not reached the replica. The primary crashes; the replica promotes to primary without the key. The attacker replays the proof and the cache treats it as first use.

This is a **durability** risk distinct from atomic checking.

- Evaluate persistence, replication, and failover modes.
- For critical business operations, use a state store matching the **consistency requirement**, not merely a best-effort cache.
- You can add Redis `WAIT` or infrastructure durability features, yet **never assume they automatically provide exactly-once guarantees across all failure modes**.
- Monitor failovers and state loss.
- When cache integrity cannot be guaranteed for high-risk one-time proofs, **fail closed** or restrict functionality per incident policy.

A system may accept a documented risk envelope, yet **must state it explicitly** instead of claiming "absolute replay protection."

## 28. Cache Eviction and Memory Pressure

Redis configured with an eviction policy such as LRU can evict entries before their TTL expires under memory pressure. An already-used proof then reappears as "never seen."

Guidelines:

- For critical replay caches, consider **`noeviction`** or storage that never drops records before their acceptance window ends.
- Monitor memory, key counts, TTL distributions, and evictions.
- Bound proof windows, input sizes, and rates.
- When the cache is full, **fail closed** rather than returning false "first-use."
- Set quotas per client/proof key where feasible to resist valid-proof floods.
- Separate the replay namespace from non-critical evictable caches.

Never share a cache configured as "evict oldest to keep accepting writes" and expect it to preserve replay guarantees.

## 29. Clock Skew and TTL: Three Different Clocks

A system can involve:

1. **Issuer/client clock** — produces `iat`/`exp`.
2. **Verifier clock** — decides whether a proof is still fresh.
3. **Cache expiration clock** — evicts replay entries.

Never assume clocks are perfectly synchronized. Compute the latest acceptance timestamp from the **verifier policy** and pick a conservative TTL.

Example:

```text
Proof iat = 10:00:00
Server accepts proof until 10:05:30
First verification at 10:01:00
Cache record should survive until at least 10:05:30,
plus a bounded operational safety margin.

If cache record expires at 10:02:00:
  proof could replay at 10:03:00 and be accepted -> BAD.
```

If multiple verifiers allow differing skew, standardize on a **shared proof time policy**. Never rely solely on caller-provided timestamps. Use NTP and clock monitoring.

## 30. DPoP `nonce` and `jti`: Two Complementary Protections

A DPoP server can require a **nonce** to bind proofs to a server-issued challenge. The client then places that nonce in a new proof.

| Field | Role |
|---|---|
| `jti` | Identifies a used proof; helps prevent reuse. |
| `iat` | Proves freshness within the time window. |
| `nonce` | Binds the proof to a server challenge/nonce window per profile. |
| `htm`/`htu` | Binds the proof to the HTTP method and URI. |
| `ath` | Binds the proof to the access token on RS requests. |
| `cnf.jkt` | Binds the access token to the DPoP public key. |

**Never replace the replay cache with a nonce check if a nonce may be reused across multiple proofs/requests under server policy.** `nonce` and `jti` defend against different forms of replay.

An attacker reusing the **same `jti` + proof key** with a swapped nonce in a new proof must be evaluated under the uniqueness policy. Avoid embedding `nonce` in the replay cache key in a way that unintentionally gives **the same `jti`** a fresh namespace per nonce.

## 31. Idempotency Differs from Replay Protection

A payment request may be re-sent due to a client timeout. Separate two goals:

- **Proof replay protection:** the exact same DPoP proof / JWT assertion must not be reused.
- **Idempotency:** the same **business operation ID** may be retried without creating a second transaction.

Example:

```text
POST /payments
Idempotency-Key: pay-order-123
DPoP: proof jti=p1

First request:
  p1 reserved; payment processed; result saved.

Client timeout; retries same business operation:
  new valid DPoP proof jti=p2
  same Idempotency-Key pay-order-123
  server returns prior result; NO duplicate charge.
```

**Never use DPoP `jti` as the idempotency key**: each retry needs a fresh proof, whereas the business operation must still be deduplicated by its own operation ID.

### Exactly-Once Effects Do Not Come from the Replay Cache

Even when a proof is reserved once, a process can crash after charging the card but before sending the response. A retry using a fresh proof can charge again unless the business layer enforces an **idempotency record / unique constraint / transactional boundary**.

Key patterns:

- Unique constraint on `(merchant_id, operation_id)`.
- State machine `PENDING / COMMITTED / FAILED`.
- Transaction + outbox for guaranteed event delivery/reconciliation.
- Client retries with a **fresh proof** and the same idempotency key.
- Replay cache protects only protocol-level uniqueness of credentials/proofs.

## 32. Should a Replay Entry Be Deleted When an Operation Fails?

A dangerous pattern:

```text
reserve(jti)
try:
    operation()
catch:
    delete(jti)      // "let the client retry"
```

If an entry is deleted on error, an attacker can replay the proof or exploit error/race states to get two requests accepted.

**For one-time proofs, normally never delete the replay record just because the business operation failed.** Mint a fresh proof on retry; rely on separate idempotency so the operation does not execute multiple times. If domain-specific rollback semantics exist, build synchronized transactional state transitions and prove race-freedom rather than calling a bare `DEL`.

### Network Error After Redis Receives the Command

A caller may time out after Redis already wrote the key. When the caller retries:

- Redis returns "already used."
- The caller does not know whether the prior operation ran.
- This is why idempotency / business status endpoints are needed for side-effecting requests.

**Never guess "timeout means the command didn't run."** Above all, never treat a Redis exception as first use.

## 33. DoS via Replay Caches and How to Bound It

A replay cache is also a resource that can be abused:

- A valid client flooding millions of fresh proof IDs per minute.
- An attacker sending validly signed proofs to authorization-denied endpoints to consume memory.
- Random `kid`s / invalid JWSs causing CPU/crypto load before the cache.
- Extremely long `jti`s or arbitrary Unicode causing size/cardinality explosions.
- Unknown-`jti` floods hitting HMAC/Redis.
- DPoP proofs with far-future `iat`s forcing huge TTLs if computed from raw input.

Layered defenses:

1. **Request/body/header size limits** at the gateway.
2. **Cryptographic validation** before creating replay entries.
3. Bound `jti` length, key metadata, and allowed algorithms.
4. Bound the **proof acceptance window** and upper-bound TTLs.
5. Rate-limit by client/issuer/key thumbprint/IP according to context.
6. Quotas/monitoring on cache memory, key churn, and failures.
7. Never log raw proofs/tokens or put unbounded `jti`s in metric labels.
8. Block **unauthenticated arbitrary key lookups** and `jku` SSRF.
9. Separate invalid proofs from valid-but-unauthorized requests in telemetry.
10. Fail closed when replay state is unreliable.

**High volumes of valid proofs can still be a DoS**—passing signature verification does not entitle a caller to unlimited request rates.

## 34. `jti` Reuse Across Issuers or Token Classes

Suppose:

```text
Issuer A: client=alpha, jti=123 (client assertion)
Issuer B: client=alpha, jti=123 (client assertion)
Client C: DPoP proof jti=123
```

If the Redis cache key is `replay:123`, contexts collide. Consequences:

- **False replay:** a brand-new token is rejected because another context claimed the key.
- **Targeted DoS:** an attacker picks colliding `jti`s to break someone else's requests.
- **Policy bypass:** distinct processing paths share an entry/result erroneously.
- **Broken auditability:** impossible to tell which issuer/credential replayed.

Proper keys require **token-type / domain separation** and **issuer/client or key context**. For DPoP, key thumbprint is the primary scoping identity; for JWT client assertions, client registration / AS audience provides the trust boundary.

## 35. Logging and Auditing for Replay Detection

Never log raw access tokens, JWT assertions, or DPoP proofs. Log controlled events:

| Event | Data to Keep | Never Keep |
|---|---|---|
| `PROOF_REPLAY_BLOCKED` | Correlation ID, resource ID, normalized client/key-ref, time, reason. | Raw proof JWT, private key, or `Authorization` header. |
| `ASSERTION_REPLAY_BLOCKED` | AS issuer config, client reference, outcome. | Raw JWT client assertion. |
| `REPLAY_CACHE_DOWN` | Cache cluster ID, failure class, time, request class. | Full Redis keys or HMAC secrets. |
| `REPLAY_CACHE_EVICTION` | Eviction count, namespace, memory pressure. | Raw `jti` values / high-cardinality labels. |
| `JTI_INVALID` | Profile/type, field length category. | Unbounded attacker-supplied IDs. |
| `DPoP_BINDING_FAILED` | Error code `htu/htm/ath/jkt`, endpoint category. | Full access tokens, DPoP public/private proof details. |
| `REPLAY_FIRST_USE` | Opaque key reference, server/region, policy version. | PII and full token bytes. |

Keyed HMAC digests allow correlation without storing raw `jti`s. Restrict log retention, access rights, PII, and high-cardinality labels.

**Never tell the client the exact cache key, previously seen JTI, remaining TTL, or private trust source.** OAuth/DPoP error responses must obey the profile without acting as an information oracle.

## 36. Refresh Token Reuse Differs from DPoP Proof Replay

A public client exchanges rotating refresh token `R1` to receive `R2`. If `R1` later reappears:

- The AS detects reuse of an old token in the **refresh token family**.
- It can revoke the family / force re-authentication per risk policy.
- Reuse detection requires **atomic rotation state**, normally stored in the AS token/grant database.
- If a provider grants concurrency/retry leeway, define it tightly without creating unbounded multi-use.
- `jti` on a JWT refresh token **does not replace** token-family state and grant binding.

**Never use a generic Redis seen-set for all refresh token requests** without handling family versions, invalidation, sender constraints, and session semantics. An attacker holding the current refresh token can exchange `R1` for `R2` before the real client, causing a race: threat response—not just TTL—is needed.

## 37. One-Time Authorization Codes and PKCE: Similar Pattern, Not `jti`

An authorization code is typically an **opaque one-time credential** used at the token endpoint. The AS must consume the code atomically and verify:

- Client ID binding.
- Redirect URI used in the authorization request, where applicable.
- PKCE `code_verifier` against stored `code_challenge`/method.
- Code expiration.
- Issuing tokens **at most once** per code.
- Never re-issuing for consumed codes; handle replay per RFC 6749 and server policy.

Technically, "atomic consume" resembles a replay cache. Yet **there is no reason to inject a `jti` claim** into authorization codes or share a namespace with DPoP proofs. Code storage typically manages grant state and needs its own transactional/atomic compare-and-set.

## 38. How Can an Access Token's `jti` Support Revocation?

Suppose a JWT access token `A` has:

```json
{
  "iss": "https://id.example.test",
  "aud": "orders-api",
  "sub": "user-123",
  "jti": "access-77",
  "exp": 1795410600,
  "scope": "orders.read"
}
```

When the AS learns `A` leaked, it can write a denylist entry:

```text
deny:<trusted-issuer>:<access-jti> -> revoked
TTL ~= access_token_remaining_lifetime + bounded leeway
```

The RS still verifies the JWS signature and claims, then consults the denylist. This is a **revocation cache**, not a seen-set:

- **Do not** add `access-77` to the denylist on the first valid request.
- **Do** add it when the token is revoked or compromised.
- Every subsequent call is blocked within RS enforcement coverage.
- If the issuer's private signing key leaks, an attacker can mint tokens with fresh `jti`s; per-`jti` denylists **cannot stop forgery**. Emergency key-trust removal is required.

## 39. Never Let a Replay Cache Replace Authentication and Authorization

An unseen DPoP proof `P` does not grant the caller access on its own:

```text
Proof P:
  signature valid
  jti not seen
  htm/htu match
  iat fresh

Access token T:
  aud = inventory-api   <-- not orders-api
  scope = inventory.read

Result at Orders API:
  REJECT, even though P is fresh.
```

You must still verify:

1. Access token format/JWT or opaque introspection.
2. Trusted issuer and expected audience.
3. Expiration, scope, client, and subject authorization.
4. Token revocation / DPoP binding.
5. DPoP proof JWT, `htm`/`htu`/`iat`/`ath`/nonce.
6. Atomic replay cache check/mark.
7. Business object/tenant authorization.

**`jti` is one layer, not a master key** for OAuth.

## 40. Spring Security: Where the DPoP Replay Cache Fits

In Spring Security 6.x, a typical JWT Resource Server config validates **JWT access tokens** but **should not be assumed to automatically enforce full DPoP protocol and replay caching** across every application and version.

Basic config:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: "https://id.example.test"
```

**This config alone is not enough** to claim DPoP replay protection. A complete pipeline requires version-verified integration of:

```text
HTTP ingress
   |
   +--> Request size/rate constraints
   |
   +--> Access token validation (JWS or introspection)
   |      iss/aud/exp/type/scope/cnf
   |
   +--> DPoP proof validation
   |      JOSE signature with header jwk
   |      typ=dpop+jwt; allowed asymmetric alg
   |      htm/htu/iat/ath; nonce if required
   |      JWK thumbprint matches token cnf.jkt
   |
   +--> Atomic replay-cache reserve
   |      (proof key thumbprint, jti)
   |
   +--> Scope / client / tenant / object authorization
   |
   +--> Business operation + idempotency control
```

### Integration Points

- Use **DPoP-aware resource server support** if your framework version genuinely implements the required protocol and replay-state policies; verify version docs and tests.
- If building custom filters/validators, insert them in the security/authentication chain in proper order, **never bypassing bearer authorization**.
- DPoP proof verification should output a **`VerifiedDpopProof`** type constructible only after signature/binding/time checks.
- The replay cache must accept that type or verified fields, **never raw JSON claims** from a controller.
- Validation errors should return endpoint-appropriate OAuth/DPoP errors, **never leaking tokens or private keys**.
- When the cache is unavailable, **fail closed** on endpoints depending on proof replay protection.

**Never create a Spring `Authentication` simply because Redis `SET NX` succeeded.** The cache says the proof is unseen; authentication says issuer/client/key are valid; authorization says the operation is allowed.

## 41. Computing `ath`: Binding a DPoP Proof to an Access Token

A DPoP proof sent with an access token to an RS requires `ath` equal to the **Base64URL of SHA-256 over the exact ASCII bytes of the token** per RFC 9449, not a hash of decoded JWT claims.

Java example:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

public final class DpopAth {
    private DpopAth() {}

    public static String forAccessToken(String rawAccessToken)
            throws java.security.NoSuchAlgorithmException {

        if (rawAccessToken == null || rawAccessToken.isBlank()) {
            throw new IllegalArgumentException("Missing access token");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(rawAccessToken.getBytes(StandardCharsets.US_ASCII));

        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
    }
}
```

This only computes **`ath`**, not DPoP signature verification. The verifier still must:

- Identify the access token paired with the proof in the same request.
- Verify `ath` matches the exact presented token, not another token.
- Compare hashes without introducing unnecessary timing side channels (even for public digests, consistency and canonicalization matter).
- Match token `cnf.jkt` against the proof key thumbprint.
- Check `htm`, `htu`, and freshness.
- Run the atomic replay check on `jti`.

**Never log raw access tokens or `ath` if `ath` becomes a sensitive identifier in your system.**

## 42. Reverse Proxies and `htu`: Which URL Was Signed?

When an API sits behind ingress/proxies:

```text
Client calls:  https://api.example.test/orders/123?expand=true
Proxy routes:  http://orders.internal:8080/orders/123?expand=true
```

DPoP `htu` must be checked against the **target URI agreed upon by client and RS per RFC 9449**, rather than naively calling `request.getRequestURL()` on the internal backend and comparing raw strings.

Risks:

- Backend trusts `X-Forwarded-Host` / `X-Forwarded-Proto` from an Internet attacker.
- Proxy rewrites host/port/path inconsistently.
- Bad URI canonicalization rejects valid proofs or fails to bind the right endpoint.
- Query parameters are mistakenly treated as part of the `htu` URI hash when DPoP rules exclude query and fragment.
- Client and RS canonicalize scheme/host/port differently, mismatching logically identical URLs.

**Solution:** configure external origin/path routing on trusted reverse proxies; trust forwarding headers only from trusted proxies; implement RFC-compliant DPoP `htu` normalization, verify method, and never loosen URL matching to substring checks. The replay cache still keys on **proof key + `jti`**, rather than assuming `htu` stops all replay.

## 43. Cache Design Under Key Rotation

A client may rotate its DPoP key `C1 → C2`; two proofs can share `jti` while belonging to different keys.

```text
replay proof key scope C1:
    HMAC("dpop-v1", jkt(C1), jti)

replay proof key scope C2:
    HMAC("dpop-v1", jkt(C2), jti)
```

Critical conditions:

1. An access token bound to `C1` **must never** work with a proof signed by `C2`.
2. If `C1` is compromised, the used-proof cache **is not enough**; revoke bound tokens or key binding trust.
3. When rotating the HMAC secret used to build Redis keys, swapping the secret mid-flight can make **the same proof map to a different cache key**, letting replay slip through.
4. Use versioned HMAC secret handling or a dual-read strategy during the overlap window so still-valid entries are not forgotten.
5. Never delete `C1`'s replay entries just because `C2` became active if `C1` proofs can still be accepted by verifiers under policy.

### Failed Secret Rotation Example

```text
10:00  Cache key for p1 = HMAC(H1, jkt, jti).
10:01  RS rotates cache HMAC secret to H2.
10:02  p1 is replayed.
       New key = HMAC(H2, jkt, jti) -> key does not exist.
       => Replay may be treated as first use.
```

Design a **cache-key rotation overlap** or keep `H1` for lookups throughout the remaining proof acceptance window while using `H2` for new writes; all nodes must enforce the same strategy. This is a **dedicated lifecycle for the replay-cache secret**, separate from the AS JWT signing key.

## 44. JTI and Replay Cache Test Matrix

DPoP test assumptions:

- Orders API accepts only valid access tokens with `aud=orders-api`, right `iss`, and right `scope`.
- DPoP proof JWT carries `typ=dpop+jwt`, allowed asymmetric algorithm, public key `C1`.
- Access token carries `cnf.jkt=jkt(C1)`.
- Proof must match `htm`, `htu`, `ath`, `iat`, and `nonce` when required.
- Same proof key and `jti` are **one-time** inside the acceptance window.
- Replay cache is an authoritative shared store with atomic claim.
- Tests for JWT client assertions, refresh rotation, OIDC nonce, JWE, and access JWTs belong to **their respective profiles**.

### 44.1. ID, Signature, and Cache Scoping

| ID | Scenario | Expected Result |
|---|---|---|
| J01 | Valid JWT assertion with fresh CSPRNG `jti`. | Accepted on first use per profile. |
| J02 | Valid JWT assertion re-sent intact a second time. | Reject if assertion is one-time. |
| J03 | JWT assertion missing `jti` under profile requiring it. | Reject. |
| J04 | JWT assertion `jti` is wrong type (object/number). | Reject; never coerce arbitrarily. |
| J05 | JWT assertion `jti` is empty or whitespace-only. | Reject per one-time policy. |
| J06 | Multi-megabyte `jti`. | Reject before key allocation or Redis call. |
| J07 | Duplicate `jti` due to broken issuer RNG. | Test catches duplicate/replay and alerts issuer. |
| J08 | JWT with bad signature carrying another user's valid `jti`. | Reject signature without poisoning replay cache. |
| J09 | JWT `alg=none` with fresh `jti`. | Reject algorithm; never cache first use. |
| J10 | JWT signed by another issuer's key with forged `iss`. | Reject issuer/key trust. |
| J11 | Two different clients reuse identical `jti` string. | No false replay if cache key separates client namespaces. |
| J12 | Two issuers emit identical raw `jti`. | No cross-issuer collision with proper profile namespaces. |
| J13 | DPoP proofs for `C1` and `C2` share `jti`, different keys. | Two independent `jkt` namespaces. |
| J14 | Two `C1` proofs share `jti` with different `htm`. | Reject reuse within same proof-key scope. |
| J15 | Two `C1` proofs share `jti` with different `htu`. | Reject reuse within same proof-key scope. |
| J16 | DPoP proof with valid `jti` but wrong `typ`. | Reject profile. |
| J17 | DPoP proof using `HS256`/`none`. | Reject: requires public-key signature algorithm. |
| J18 | Bad DPoP proof signature with plausible public JWK. | Reject. |
| J19 | JWK thumbprint miscomputed by parser normalization. | Binding check catches mismatch. |
| J20 | Valid proof `jti`, yet access token `cnf.jkt` differs. | Reject sender binding. |

### 44.2. DPoP Request Binding and Freshness

| ID | Scenario | Expected Result |
|---|---|---|
| J21 | Valid GET proof + matching external `htu` + `ath`. | Passes when claims/scopes valid and `jti` unseen. |
| J22 | GET proof used on POST to same URL. | Reject `htm` mismatch. |
| J23 | Proof for `/orders/123` used at `/orders/456`. | Reject `htu` mismatch. |
| J24 | Proof `htu` matches path with different query, reuses same `jti`. | Replay cache rejects; check URI per RFC. |
| J25 | Backend checks `htu` against internal host behind proxy. | Integration test catches broken mapping. |
| J26 | Attacker sets `X-Forwarded-Host` from Internet. | Do not trust spoofed forwarded header. |
| J27 | Proof too old outside freshness window. | Reject before cache claim. |
| J28 | Proof `iat` too far in future. | Reject. |
| J29 | Proof with fresh `jti` but `ath` of another token. | Reject. |
| J30 | Expired access token with very fresh proof. | Reject access token. |
| J31 | Access token wrong audience with valid proof. | Reject `aud`. |
| J32 | Proof missing nonce when required by server. | Reject/challenge per DPoP profile. |
| J33 | Proof carries nonce mismatching server challenge. | Reject/challenge. |
| J34 | Proof carries fresh nonce yet reuses old `jti` with same key. | Reject duplicate `jti` per policy. |
| J35 | Request uses raw Bearer scheme instead of DPoP when sender-constrained. | Reject per token presentation/binding policy. |
| J36 | Attacker holds copied token without DPoP private key. | Cannot mint valid fresh proof; RS rejects. |
| J37 | Attacker copies proof after legitimate request succeeded. | Replay cache rejects. |
| J38 | Attacker copies proof before first use and races real client. | Only one reservation; no guarantee real client wins. |
| J39 | DPoP private key leaked; attacker mints fresh `jti`. | Cache cannot save it; revoke/rotate bound token/key. |
| J40 | DPoP proof omits `jti`. | Reject. |

### 44.3. TTL, Redis Atomics, and Consistency

| ID | Scenario | Expected Result |
|---|---|---|
| J41 | 100 requests with identical proof against one Redis primary. | Exactly one claim succeeds; 99 flagged replay. |
| J42 | Code does `GET` then `SET` instead of `SET NX`. | Concurrency test detects double acceptance. |
| J43 | Code does `SETNX` then separate `EXPIRE`, crashes between them. | Test detects entry without TTL. |
| J44 | `SET NX EX` on unseen key. | Claim succeeds and TTL set atomically. |
| J45 | `SET NX EX` on existing key. | Replay blocked. |
| J46 | Redis timeout, outcome unknown. | Fail closed; never assume first use. |
| J47 | Redis unreachable. | Fail closed on protected endpoint. |
| J48 | Redis `setIfAbsent` returns null. | Do not let request proceed. |
| J49 | Cache TTL expires before proof acceptance window closes. | Security test fails; replay slips through. |
| J50 | Conservative cache TTL covers latest acceptance. | Identical proof stays rejected until no longer fresh. |
| J51 | Proof `iat` near future skew allowance. | TTL covers longest possible acceptance. |
| J52 | Flood of far-future assertions attempting multi-day TTLs. | Reject via max lifetime / time policy. |
| J53 | Redis LRU evicts live replay entry. | Test detects lost guarantee; fail closed / reconfigure. |
| J54 | Redis primary failover drops unreplicated entry. | Durability test reveals replay-window risk. |
| J55 | Two regions with async-replicated local caches. | Concurrency test exposes global double claim. |
| J56 | Shared strongly consistent replay store across regions. | At-most-one claim within designed scope. |
| J57 | One pod uses HMAC key `H1`, another uses `H2`. | Test detects identical proof producing two Redis keys. |
| J58 | Cache HMAC key rotated mid-lifetime without dual-read. | Test detects replay bypass from changed key name. |
| J59 | Redis key contains only `jti` with no namespace. | Test catches cross-client false replay. |
| J60 | Redis value lacks expiration due to implementation bug. | TTL invariant test fails; resource leak. |

### 44.4. Authorization, Revocation, and Idempotency

| ID | Scenario | Expected Result |
|---|---|---|
| J61 | JWT access token has `jti` and serves 10 GET requests. | **Must not be rejected as one-time** when Bearer semantics permit. |
| J62 | JWT access token revoked after 5 GETs. | Denylist/status rejects later calls despite valid signature. |
| J63 | Valid fresh DPoP proof `jti` with insufficient scope. | Deny route; proof may remain consumed per policy. |
| J64 | Valid fresh DPoP proof `jti` targeting another tenant's order. | Deny object authorization. |
| J65 | Payment retry uses **fresh proof `jti`** and same idempotency key. | No duplicate charge created. |
| J66 | Payment retry reuses already-reserved proof `jti`. | Reject proof replay; instruct client to mint fresh proof. |
| J67 | Proof reserved, then operation crashes before side effect. | Replay blocked; business retry relies on idempotency + fresh proof. |
| J68 | Business side effect commits, then network times out. | Idempotency returns prior result; no second charge. |
| J69 | Code executes `DEL replayKey` on business exception. | Security test fails if it reopens replay/race. |
| J70 | One-time JWT client assertion sent twice to AS. | Second rejected per one-time profile. |
| J71 | Client signing private key leaks; attacker generates fresh `jti`. | Credential compromise response, not cache-only. |
| J72 | Refresh `R1` rotated and later reappears. | AS family reuse detection, not generic DPoP cache. |
| J73 | Authorization code redeemed concurrently by two requests. | AS atomic consume; exactly one succeeds. |
| J74 | OIDC ID token nonce from login Y used to finish login X. | RP rejects nonce mismatch. |
| J75 | Opaque access token has no JWT `jti`. | RS uses introspection/status rather than assuming JWS. |
| J76 | JWT access token forged with compromised issuer key and fresh `jti`. | Per-`jti` denylist insufficient; remove key trust. |
| J77 | Token with Payments audience sent to Orders with fresh proof. | Orders rejects audience. |
| J78 | Client submits two JWT assertions sharing `jti` with different claims. | One-time client+`jti` cache still rejects second. |
| J79 | Global "seen access jti" cache makes user's second GET fail 401. | Design test fails; fix token semantics. |
| J80 | Proof `jti` record deleted after 403 and then reused. | Test catches unauthorized release/reuse. |

### 44.5. Availability, Abuse, and Telemetry

| ID | Scenario | Expected Result |
|---|---|---|
| J81 | Legitimate client sends 1 million fresh proofs. | Quotas/rate/memory controls prevent abuse. |
| J82 | Attacker sends 1 million invalid JWTs with random `jti`s. | Signature/profile rejects before cache inserts. |
| J83 | JTI contains PII/email. | Data/privacy review flags; never store raw IDs. |
| J84 | Raw DPoP proof appears in HTTP request logs. | Log redaction test fails. |
| J85 | Redis key contains raw access token. | Security test fails; enforce HMAC domain-separated keys. |
| J86 | Metric label is unbounded arbitrary `jti`. | Cardinality/security test fails. |
| J87 | Cache over capacity yet service lets proofs pass "best effort." | Fail-closed/security test fails. |
| J88 | Unrecognized proof JWT `crit` extension. | Reject unsupported critical header. |
| J89 | Multi-tenant proof cache shares unscoped state. | Isolation test detects collision/bypass. |
| J90 | Auth service just suffered key compromise; cache still says "unseen jti." | Never treat cache as proof of identity; revoke/rotate keys. |

### Suggested Test Suite Structure

- **Protocol unit:** claim presence/types, proof header, JWK thumbprint, `htm`/`htu`/`ath`/`iat`/nonce.
- **Cryptographic:** genuinely signed DPoP proofs using test EC keys, invalid signatures, key substitution, `cnf.jkt` mismatch.
- **Replay storage:** atomic Redis `SET NX`, expiry, unknown outcomes, eviction, HMAC secret rotation.
- **Concurrency:** 100+ simultaneous requests and multiple pods; contrasting local maps vs. shared authoritative stores.
- **Multi-region:** concurrent first use, async replication, partition/failover scenarios.
- **Authorization:** 401/403, scope, audience, tenant/object, revoked tokens.
- **Business idempotency:** retry after timeout, crash after commit, DB unique operation keys.
- **Credential lifecycle:** refresh family reuse, client assertion reuse, compromised DPoP / AS signing keys.
- **Security/operations:** raw token logs, metric cardinality, Redis memory/rate exhaustion.

**Do not rely solely on Spring Security Test with a mock principal/`jwt()` to prove replay protection**: send **real signed DPoP proofs** and test an atomic store across multiple requests and instances.

## 45. Replay Cache Deployment Runbook

### 45.1. Pre-Deployment Design

1. **Inventory token/proof profiles:** DPoP, JWT client assertions, one-time actions, rotating refresh tokens, Bearer access tokens.
2. Mark **which profiles require single use** and which are intentionally reusable.
3. Define **trust anchors and validation sequence** per type: proof signature, issuer, client, audience, method/URI, timestamps, token binding.
4. Choose **key namespace/canonicalization:** issuer/client+`jti` or `jkt`+`jti`, with domain separation.
5. Define the **acceptance window**, bounded skew, and TTL so entries never expire before proofs do.
6. Choose an **authoritative store** matching consistency and risk; never assume eventual cache replication stops global replay.
7. Protect the HMAC namespace key in a secret manager with a rotation plan.
8. Define behavior for **cache timeout/eviction/failover**; high-risk one-time proofs must fail closed.
9. Solve **client retries/idempotency** independently, especially for payment, transfer, and provisioning POSTs.
10. Set SLOs, quotas, metrics, and audit/redaction rules.

### 45.2. In the Processing Pipeline

- [ ] Validate token/proof format and size first.
- [ ] Verify algorithm/type/signature with the right trusted key.
- [ ] Validate issuer/client/audience/`exp`/`iat`/`nbf` per profile.
- [ ] For DPoP, check JWK/thumbprint, `htm`/`htu`, `ath`, nonce, and token `cnf.jkt`.
- [ ] Reject missing, wrong-type, or out-of-bounds `jti` values.
- [ ] Compute the replay key **from verified fields** with domain separation.
- [ ] Use **atomic set-if-absent + TTL in a single operation**.
- [ ] If the record already exists, reject replay; issue no tokens and run no side effects.
- [ ] If the cache errors or returns an uncertain outcome, never default to first use.
- [ ] Enforce business-layer authorization and idempotency.
- [ ] Redact raw tokens/proofs/JTIs from logs.

### 45.3. Rollout Verification Gates

| Gate | Evidence |
|---|---|
| `FIRST_USE` | A fresh valid proof is accepted exactly once. |
| `DUPLICATE` | An identical proof re-sent to the same pod is rejected. |
| `CROSS_POD_DUPLICATE` | The same proof arriving at different pods is never accepted twice. |
| `CROSS_REGION_DUPLICATE` | All regions inside the replay domain enforce at-most-one reservation per architecture. |
| `TTL_EXPIRED_AFTER_WINDOW` | Entries vanish only after the proof itself can no longer pass verifier checks. |
| `CACHE_DOWN` | Requests requiring replay guarantees are rejected/blocked per runbook. |
| `KEY_ROTATION` | Rotating the HMAC key does not forget still-valid entries. |
| `NORMAL_BEARER_REUSE` | Ordinary access JWTs still work validly across multiple API calls. |
| `BUSINESS_RETRY` | Retried request with a fresh proof and same operation ID creates no duplicate side effects. |

## 46. Replay Incident Triage Runbook

A spike in `invalid_dpop_proof` / duplicate `jti` events does not automatically mean an active attacker; it could be an SDK bug **reusing proofs**, a broken shared cache, or network retries re-sending exact requests.

### Triage Before Acting

| Symptom | Possibilities | Investigation |
|---|---|---|
| Same `jkt`+`jti` appears repeatedly very quickly. | Replay, duplicate retry, SDK reuse bug. | Correlation ID, time gap, network pattern; never store raw proofs. |
| One `jkt` emits millions of new `jti`s. | Compromised client or high-rate abuse. | Rate-limit / tenant / client audit. |
| Cache misses jump after Redis failover. | Lost replay state. | Primary/replica logs, consistency/durability policy. |
| Duplicates accepted only when requests cross regions. | Async replication / partition bypass. | Shared replay domain topology. |
| Duplicates accepted right after HMAC secret rotation. | Split cache-key namespace. | `H1`/`H2` configuration, dual-read overlap. |
| Valid proof rejected after network timeout. | First attempt may have already reserved. | Guide toward fresh proof and idempotency query. |
| Repeated `cnf.jkt` mismatches. | Broken client key rotation or token theft. | Bound-token issuance / DPoP key ownership. |

### When Confirmed Replay Occurs

1. Open an incident tagging issuer, affected client/RS, and time window.
2. Identify the message type: DPoP proof, client assertion, refresh token, or reusable Bearer token.
3. Inspect cache integrity, consistency, eviction, TTLs, and atomic reservation coverage.
4. Throttle/block anomalous traffic and revoke credentials/keys/grants if compromise is evidenced.
5. Audit business side effects: payments, privilege changes, issued tokens, account accesses.
6. Reconcile operation IDs if duplicate processing could have occurred.
7. Fix race/replication/config issues and strengthen regression tests.
8. Coordinate rotation/re-authentication, auditing, and post-remediation verification.

**If a DPoP or client-assertion private key leaked, do not merely flush or rely on replay cache entries.** The attacker can mint fresh `jti`s, so revoke/rotate bound tokens and signing credentials per incident scope.

## 47. Practice Scenarios

### A. API Accepts Token `jti` Only Once

Orders API uses a JWT access token with `jti=access-99`. The client calls `GET /orders` twice with the same token within TTL. The API writes `access-99` to a seen-set on the first call and returns `401` on the second.

**Question:** Is this good replay protection?

> **No.** Ordinary Bearer access tokens are meant to be reused legitimately. Imposing one-time semantics on access tokens breaks OAuth usage. Distinguish an access-token revocation denylist from a replay cache for single-use proofs/assertions.

### B. DPoP Proof Copied Verbatim

Client sends DPoP proof `P1` with `jti=p1` and an access token `T` bound to the same key. An attacker copies `P1` and replays it with the same method/URI inside the acceptance window.

**Question:** Does signature verification stop it?

> **No**, `P1`'s bytes are unchanged. The RS needs a replay cache atomically recording `(jkt, p1)`. The second submission must be rejected.

### C. Client and Attacker Race Proof `P1`

An attacker captures `P1` before the client submits it. Both send it simultaneously to two API pods.

**Question:** Does Redis `SET NX` prove the first request came from the legitimate holder?

> **No.** It guarantees only **one reservation** within the consistency domain. The attacker could win the race. Protect proofs/tokens before sending, restrict request bindings, use sender constraints, and run incident/revocation procedures upon compromise.

### D. API Uses `GET` Then `SET`

Two pods query Redis concurrently, both find `jti` missing, and both execute a money transfer.

**Question:** What must be fixed?

> Use **atomic set-if-absent + TTL** for proof reservation. However, stopping a double money transfer also requires **business idempotency**, typically via an operation ID and a transactional unique constraint.

### E. Redis Eviction Triggers

Redis LRU evicts replay entry `P1` under memory pressure while `P1` is still within its freshness window.

**Question:** What happens?

> `P1` can be treated as first use again. Replay-critical stores must prevent evicting still-live records or fail closed when guarantees cannot be maintained.

### F. HMAC Cache Secret Rotated While Proof Remains Valid

Pod A creates key `HMAC(H1, jkt, jti)`, while newly deployed Pod B uses `H2`. `P1` hits A and is then replayed to B.

**Question:** Will the cache recognize it as the same proof?

> Likely not, because the Redis keys differ. Coordinate HMAC key rotation with overlap/dual-read or versioning so active replay records are never lost.

### G. Validly Signed JWT Client Assertion Reused

A Billing client sends client assertion `C1` to get an access token, then resends the exact same `C1` before `exp`.

**Question:** Should the AS issue another token?

> If the contract mandates one-time assertions, **no**. You need a `(trustedAS/clientId, jti)` cache and atomic consumption. Checking signature + `exp` without replay detection is insufficient.

### H. Used Refresh Token `R1` Reappears

Client refreshes `R1 → R2`. Another caller resends `R1`.

**Question:** Can this be solved solely with a DPoP replay cache?

> **No.** You must manage **refresh-token family and rotation state** at the AS, verify sender bindings where applicable, and handle reuse per security policy. JTI proof replay is a separate mechanism.

### I. OIDC ID Token Nonce Mismatch

An RP receives an ID token with a valid signature and matching issuer/audience, yet `nonce` does not match the current login transaction.

**Question:** Is a valid signature enough?

> **No.** The RP must verify `nonce` against the Authentication Request when used. This is login transaction binding, not a generic global `jti` cache.

### J. Valid DPoP Proof with Wrong Access Token Audience

Proof `P` has a valid signature, fresh `iat`, unused `jti`, and `ath` matching `T`. Yet `T` has `aud=payments-api` while the request goes to Orders API.

**Question:** Should access be granted because the proof was not replayed?

> **No.** Replay detection is only one check. The Resource Server must still verify the access token's issuer, audience, scope, expiration, and tenant/object authorization.

### K. Replay Caches in Two Asynchronously Replicated Regions

An attacker sends the same DPoP proof `P` to regions A and B within 50 ms. Each region has its own Redis primary with 200 ms async replication.

**Question:** Can both pass?

> Yes. Atomic `SET NX` holds only inside a single primary's consistency domain. Preventing cross-region replay requires an authoritative / strongly consistent store, deterministic routing, or explicitly accepting a documented risk boundary.

### L. Payment Retry After Timeout

Client POSTs a payment with `Idempotency-Key=pay-88` and DPoP `jti=p1`. The server succeeds, yet the client times out; the client retries the same operation with fresh proof `p2`.

**Question:** How do we prevent charging twice?

> The replay cache blocks reusing proof `p1`; the **idempotency ledger** sees the same business key `pay-88` and returns the prior transaction result. Never substitute `p1`/`p2` for the business operation ID.

## 48. Self-Assessment Questions

1. Does JWT `jti` automatically make an access token single-use?
2. Why is a Bearer access token allowed to be used multiple times?
3. What is the difference between a replay attack, token theft, and token forgery?
4. What checks must run **before** writing `jti` into a replay cache?
5. Why is a bare `jti` alone insufficient as a replay key in multi-issuer systems?
6. With DPoP, why must `jti` be scoped by **JWK thumbprint**?
7. Why shouldn't `htu` be included in the cache key if you want per-key uniqueness across endpoints?
8. Until what point must a cache entry TTL remain alive?
9. Why can a 60-second TTL be dangerous when proofs remain acceptable for 5 minutes?
10. What race does Redis `SET NX EX` solve compared to `GET` followed by `SET`?
11. How does a Redis primary failover impact at-most-once guarantees?
12. Can Redis LRU eviction break replay protection?
13. Can multiple regions with async replication prevent global replay?
14. What ambiguity arises if Redis times out after writing the record but before returning the response?
15. Why can rotating the cache HMAC secret create a replay bypass?
16. Which parts do DPoP `htm`, `htu`, `ath`, `iat`, `nonce`, and `jti` each protect?
17. Why is a fresh DPoP proof insufficient if the access token has the wrong `aud`?
18. Once a DPoP private key leaks, is a replay cache still enough?
19. How does JWT client assertion replay differ from refresh-token reuse?
20. Does OIDC `nonce` share the same semantics as a generic JWT `jti`?
21. How does a replay cache differ from a token revocation denylist in how entries are used?
22. Why can an access JWT's `jti` be used for revocation yet must not be marked consumed on the first GET?
23. How does at-most-one proof reservation differ from an exactly-once business effect?
24. How should payment retries use proof `jti` and idempotency keys?
25. Which integration tests prove replay protection works **across pods/regions**, rather than testing a variable in memory?

## 49. Key Takeaways

- **`jti` is a JWT ID** that helps distinguish tokens/proofs, **not an automatic replay blocker**.
- **An ordinary Bearer access token is usually legitimately reusable.** Never slap a one-time seen-set onto every access JWT merely because it carries `jti`.
- **DPoP proofs and one-time JWT assertions** require a replay cache or equivalent state scoped to key/client/profile.
- **Verify cryptographic signatures and protocol claims before reserving replay state**, avoiding cache poisoning via attacker-supplied `jti`s.
- **Namespace replay keys:** DPoP typically by public-key thumbprint + `jti`; client assertions by AS/client ID + `jti`.
- **Atomic check-and-record** is essential: Redis `SET key value NX EX/PX ttl`, never separate `GET` then `SET` or `SETNX` then `EXPIRE`.
- **TTL must cover the entire period a proof remains acceptable** (clock skew/nonce/time policy), never chosen arbitrarily.
- **Cache eviction, failover, and async replication can drop replay state**; enforce consistency within the required scope and fail closed when trustworthy state is unavailable.
- **DPoP `jti` does not replace `htm`, `htu`, `iat`, `ath`, `nonce`, or `cnf.jkt`.** Access tokens still require issuer/audience/`exp`/scope/revocation checks.
- **A leaked client-auth private key or DPoP key can mint new proofs with fresh `jti`s**; a replay cache does not replace key/credential rotation.
- **OIDC `nonce`, one-time authorization code consumption, refresh-token family reuse, and JWT `jti` replay caches are differently scoped mechanisms.**
- **Replay protection is not idempotency:** business retries need operation IDs and transactional state to prevent duplicate side effects.
- **Never put raw tokens, proofs, or private keys in Redis keys or logs**; bound TTLs, `jti` lengths, cache capacity, and request rates.
- **Verify with end-to-end evidence**, including real JWT/DPoP signatures, atomic Redis, multiple pods, and failure modes.

### Reference Standards

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): §4.1.7 `jti` and registered JWT claims.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof `jti`, `htm`, `htu`, `iat`, `ath`, nonce, and replay prevention.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): JWK thumbprint used for proof-key binding.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT assertions, claims/validation, and replay-related `jti`.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): token replay, refresh rotation/sender constraints, and OAuth security.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code single use, clients, and token grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer semantics and token leakage.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access JWT issuer/audience/claims/type validation.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009) and [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): revoked/active state distinct from replay caches.
- [RFC 7515 — JSON Web Signature](https://www.rfc-editor.org/rfc/rfc7515) and [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): signature verification, algorithm trust, cross-JWT confusion.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `nonce`, ID token validation, and login transaction binding.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): atomic `NX`, `EX`/`PX`, and key-value TTL.
- [Redis — EXPIRE command](https://redis.io/docs/latest/commands/expire/): key expiration semantics and TTL.
- [Spring Data Redis — Reference](https://docs.spring.io/spring-data/redis/reference/): `StringRedisTemplate`, `ValueOperations.setIfAbsent`, and Redis integration.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT access-token verification/authorization; DPoP replay policy must be integrated per stack.
