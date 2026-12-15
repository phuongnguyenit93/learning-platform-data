# Concurrent Requests with the Same Token

## 1. Scenario: Are Three Parallel Requests a Replay Attack?

An order management application receives an access token (AT) from the authorization server. When the dashboard page loads, the browser sends concurrently:

```http
GET /orders?limit=20 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <AT-A>
```

```http
GET /orders/summary HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <AT-A>
```

```http
GET /orders/notifications HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <AT-A>
```

All three requests use **the same access token**. This is **not automatically a replay attack**: in the OAuth 2.0 **bearer access token** model, a token is typically valid for **multiple requests** to the proper resource server within its issued lifetime, audience, scope, and constraints. A legitimate client can call APIs concurrently via HTTP/2 multiplexing, multiple browser tabs, background polling, or mobile sync.

However, if an attacker copies that exact `<AT-A>` and sends their own request, the resource server (RS) may see **the same still-valid token**. Relying on a bearer token alone, the RS **cannot assert that the request came from the original client**.

Switch scenarios: two browser tabs almost simultaneously send **the same refresh token RT0** to the token endpoint in a system using **refresh token rotation**:

```text
Tab 1: POST /token grant_type=refresh_token&refresh_token=RT0
Tab 2: POST /token grant_type=refresh_token&refresh_token=RT0
```

The first successful refresh can **consume RT0** and issue RT1. The second presentation of RT0 afterward will be **reuse** under the rotation rule, potentially triggering token family revocation. This is a completely different problem from the three API requests using a valid AT above.

Switch again: a client uses a **DPoP-bound AT** and tries to send three requests while **reusing the exact same DPoP proof JWT** with the same `jti`. When the resource server checks replay per RFC 9449, an already-used proof must not be accepted again as a fresh proof within the acceptance window.

> **Core conclusion:** "Same token" alone does not tell you whether a replay attack has occurred. You must identify **the credential type, single-use vs. multi-use contract, sender binding, and anti-replay unit**: access token, refresh token, authorization code, DPoP proof, or business operation idempotency key.

The article **"Concurrent Requests with the Same Token"** belongs to the **Replay protection** chapter in the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module, which focuses on trust models and secure token lifecycles: JWT/opaque, access/refresh tokens, OAuth 2.0/OIDC, validating claims/scope/audience, storage, revocation, and preventing theft or replay.

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **parallel legitimate requests**, **network-error retries**, **duplicate delivery**, **credential replay**, and **business double execution**.
2. Understand why **a bearer access token is not inherently a single-use token**.
3. Explain the limits of `jti` in JWT: a token ID is different from a proof-of-possession replay ID.
4. Design a DPoP-bound AT that uses **the same AT but a fresh proof per request**, validating `jti/htm/htu/iat/ath` and nonce when required.
5. Distinguish DPoP from **mTLS-bound tokens** under request concurrency.
6. Ensure **refresh token rotation** allows only one successful consumption of the current RT, even across multiple authorization server nodes.
7. Handle false-positive reuse caused by **multiple tabs, lost responses, timeout/retry, and multi-pod BFFs** without opening replay vulnerabilities.
8. Design an atomic replay cache for DPoP, protect cache keys/TTLs, and handle cross-region consistency.
9. Distinguish **authentication anti-replay** from **HTTP/API idempotency**, avoiding double payment processing.
10. Build a test matrix covering races, token theft, clock skew, nonces, revoked grants, failed caches, and distributed outages.

## 3. Vocabulary: Do Not Call Every Repeated Request a Replay

| Phenomenon | Example | Is it necessarily an attack? |
| --- | --- | --- |
| **Concurrent requests** | Three GETs using the same active AT | **No**; can be completely normal |
| **Retry** | Mobile resends a request after a timeout | **No**; but can cause a double action |
| **Duplicate delivery** | A proxy/queue delivers a message twice | **No**; the system must handle it safely |
| **Bearer credential replay** | Attacker copies an AT and replays it | **May be an attack** |
| **DPoP proof replay** | Same proof `jti` reused within the acceptance window | Must be rejected by the anti-replay mechanism |
| **Refresh-token reuse** | Already-consumed RT0 is sent again after rotation | May be caused by an attacker **or a concurrency/retry bug** |
| **Authorization code reuse** | Same authorization code exchanged for tokens a second time | Must be rejected because the code has a single-use rule |
| **Business double execution** | One payment intent is executed twice | Business/availability/correctness bug requiring idempotency |
| **Revoked token reuse** | Revoked token is still presented by a client/attacker | Must not grant access once revocation has taken effect per policy |

### 3.1. A Key Insight: Who Is Allowed to Reuse What?

- **Access token:** usually used multiple times across many API requests within its validity period.
- **Refresh token with rotation:** each RT generation is usually **exchanged successfully only once**.
- **Authorization code:** exchanged for tokens **once**.
- **DPoP proof JWT:** designed for one HTTP request context; replay detection must control `jti` within a freshness window.
- **Idempotency key:** multiple attempts of **the same business operation** must return a consistent result per contract; it does not mean the token is authenticated only once.

### 3.2. Token Identity Differs from Request Identity

```text
Access token AT:
  identifies an authorization grant/resource permission boundary

DPoP proof P:
  demonstrates key possession for an HTTP request

HTTP request R:
  method, URI, headers, optional body, network attempt

Business command O:
  "Create payment 123" / "Submit order 42"
```

AT, P, R, and O have **different lifecycles**. If a design uses `access_token.jti` as the replay key for **every request**, it will accidentally block the second legitimate request using the same AT. If it uses `DPoP.jti` as the idempotency key for payments, a retry using a fresh proof can execute the payment a second time.

## 4. Threat Model: Legitimate Caller vs. Holder of a Copied Token

A bearer token is a secret string that whoever presents it can use to access an API while it remains valid.

```mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant X as Attacker with copied AT
    participant RS as Resource Server
    C->>RS: GET /orders + Bearer AT
    RS-->>C: 200 (AT valid, policy passes)
    X->>RS: GET /orders + same Bearer AT
    Note over RS: Bare AT cannot identify original holder
    RS-->>X: May return 200 if still valid and no sender constraint
```

**Seeing the same token is not sufficient proof to determine who the attacker is.** IP, User-Agent, geolocation, and request timing can assist risk analysis, but they are not cryptographic proof. A user can switch between 4G and Wi-Fi, use a corporate proxy, or send traffic behind the same NAT.

### 4.1. Where Can Replay Occur?

1. **Client -> Resource Server:** bearer AT / DPoP proof is copied.
2. **Client -> Authorization Server:** RT / authorization code is reused.
3. **Browser/redirect -> Client callback:** `state`, `nonce`, or the authorization response is replayed depending on the scenario/protocol.
4. **Gateway -> Backend:** an already-authenticated request is forwarded twice; the backend must have its own authorization/trust contract.
5. **Business API:** the same data-write operation is resent after a timeout.
6. **Queue/async worker:** an event/job is delivered at least once, requiring deduplication.

These points **do not share a single replay protection algorithm**.

### 4.2. Why Simply Comparing Raw ATs Is Not Enough

If the server sees:

```text
AT-A used at 12:00:00
AT-A used at 12:00:00.005
AT-A used at 12:00:00.011
```

all three can be legitimate HTTP/2 requests. A rule stating "an AT may only be used once" will break browser navigation, polling, prefetching, GraphQL calls, parallel mobile sync, and retries.

An AS can **define a special access token as a one-time token**, but that must be a **specific profile/protocol**, not the default OAuth bearer token.

## 5. Decision Table: Same Token Under Which Circumstances?

| Credential/request | Normal concurrent use? | Primary anti-replay focus |
| --- | --- | --- |
| Bearer AT calling multiple read APIs | **Yes**, if audience/scope/expiry are valid | Protect token, short TTL, sender-constraining if needed |
| JWT AT with `jti` | **Yes**, `jti` is not one-use by default | Revocation/tracing by token ID; PoP if needed |
| Opaque AT | **Yes**, if AS/RS policy permits | Introspection and status, do not inherently block concurrency |
| DPoP-bound AT with **different proofs** | **Yes** | Check `ath/htm/htu/iat/nonce/jti` per proof |
| DPoP-bound AT with **the same proof** | **No** within the replay detection window | Atomic replay cache keyed by proof identity |
| mTLS-bound AT across parallel requests | **Yes** if client cert binding matches | mTLS certificate proof and AT claims, not one-use |
| RT rotation with same RT0 presented concurrently | **At most one** succeeds in consuming | Atomic single-use + family state/reuse policy |
| Authorization code exchanged twice | **Only one** exchange succeeds | Atomic code consume + client/PKCE/redirect binding |
| OIDC nonce reused across login transactions | **No** for single-transaction binding | One-time/state transaction checks per flow |
| Retried POST creating a payment | Can be resent, **must not create two transactions** | Business idempotency key + atomic DB |

## 6. Three GET Requests with One Bearer Access Token

Legitimate flow:

```mermaid
sequenceDiagram
    participant C as Browser/BFF
    participant RS as Orders API
    participant AS as Authorization Server

    AS-->>C: Issue AT-A (aud=Orders, scope=orders:read)
    par Request 1
        C->>RS: GET /orders + AT-A
        RS-->>C: 200 orders
    and Request 2
        C->>RS: GET /orders/summary + AT-A
        RS-->>C: 200 summary
    and Request 3
        C->>RS: GET /notifications + AT-A
        RS-->>C: 200 notifications
    end
```

The resource server checks **every request**:

- Is the token of the correct **type/profile** as an access token?
- Is the JWT signature or opaque introspection/trust source valid?
- Does `iss` match a trusted issuer?
- Is `aud` intended for this resource server?
- Are `exp/nbf`/timestamps valid?
- Does the route have the required scope/permission?
- Is the user/client/tenant authorized for the current resource?
- If the token is sender-constrained, is the proof/certificate binding valid?
- Has the token/grant been revoked according to the SLO/policy?

**There is no need—and usually it is wrong—to enforce a lock like "one token may have only one in-flight request."** If an endpoint must prevent double side effects, use idempotency/transaction constraints rather than blocking multi-request authentication.

### 6.1. JWT `jti` Is a Token Identifier, Not a Request Counter

A JWT AT may look like:

```json
{
  "iss": "https://auth.example.com",
  "aud": "https://orders-api.example.com",
  "sub": "user-123",
  "scope": "orders:read",
  "jti": "at-7fa3",
  "iat": 1900000000,
  "exp": 1900000600
}
```

If the RS caches:

```text
SETNX seen:access-token-jti:at-7fa3
  first request -> allow
  second request -> reject
```

then the RS has **turned the AT into a one-time credential outside its contract**, breaking legitimate concurrency.

The AT's `jti` can be useful for **denylists, correlation, and scoped auditing**, but you must consider whether the claim is optional/profile-specific, its uniqueness scope, and privacy; do not automatically treat multiple uses of one `jti` as replay.

### 6.2. Can Bearer Token Theft Be Detected Purely Through Concurrency?

Not reliably. The same AT appearing quickly from multiple IPs/locations/devices may be an anomaly, but:

- Multi-region edge routing or mobile network handoffs are normal.
- A reverse proxy can make all traffic appear to come from one IP.
- An attacker may be on the same network/NAT as the victim.
- A copied token can be used long after the legitimate request finishes.

Use risk signals to alert, step-up, or revoke when appropriate; **do not use IP equality as sender proof**. If cryptographic anti-replay is required, use sender-constrained access tokens such as DPoP or mTLS.

## 7. Sender-Constrained Access Tokens: One Token, Many Proofs

A **sender-constrained token** binds the right to use an AT to possession of a key/certificate, reducing the ability to use a copied raw token from elsewhere.

Two important OAuth mechanisms:

1. **DPoP** (RFC 9449): each HTTP request carries a DPoP proof JWT bound to the method/URI/AT and public key.
2. **mTLS certificate-bound AT** (RFC 8705): the AT is bound to a client certificate; the RS must verify that the certificate used on the TLS request matches the token binding.

Neither **imposes a rule that the access token itself becomes one-use**. They bind the **sender** to a key or certificate.

### 7.1. One AT, Three Different DPoP Proofs

```text
AT0: sender-constrained to key K

Request A: AT0 + proof P1 (jti=a1, htm=GET, htu=/orders)
Request B: AT0 + proof P2 (jti=a2, htm=GET, htu=/summary)
Request C: AT0 + proof P3 (jti=a3, htm=POST, htu=/search)

All three:
  AT0 may be identical.
  Proofs must each satisfy DPoP validation for their own requests.
  jti values should be unique for proofs from this key.
```

### 7.2. Resending the Same Proof Is a Different Scenario

```text
Request 1: AT0 + DPoP proof P1 (jti=a1)
Request 2: AT0 + exact same DPoP proof P1 (jti=a1)

RS with replay tracking:
  First valid proof P1 may pass.
  Second P1 must be rejected as reused proof in active window.
```

**Do not confuse them:** the proof JWT's `jti` is the anti-replay element of the **proof**; the access-token JWT's `jti` is the identifier of the **access token**. They do not share the same namespace or semantics.

## 8. How a DPoP Proof Binds to an HTTP Request

Example header of a DPoP proof JWT:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<public-x>",
    "y": "<public-y>"
  }
}
```

Illustrative payload for a request to a resource server:

```json
{
  "jti": "proof-unique-random-001",
  "htm": "GET",
  "htu": "https://orders-api.example.com/orders/42",
  "iat": 1900000000,
  "ath": "<base64url-sha256-of-access-token>",
  "nonce": "<server-issued-nonce-if-required>"
}
```

**This is an illustrative structure, not a validly signed proof.** The `iat` timestamp and values must reflect actual runtime values. A DPoP proof uses an asymmetric signing algorithm per RFC 9449/profile; `jwk` in the header provides the public key, not the private key.

### 8.1. What Must the RS Check?

For DPoP at a protected resource, the verifier must check:

1. The token is presented under the proper DPoP authorization scheme/profile, e.g., `Authorization: DPoP <AT>`, without confusing it with another bearer token type.
2. JOSE header `typ=dpop+jwt`, signing algorithm is allowed and asymmetric, and the public `jwk` is valid and contains no private key fields.
3. The proof signature is valid against the declared public key.
4. `htm` matches the actual HTTP method of the request.
5. `htu` matches the HTTP target URI normalized per RFC 9449, **excluding query/fragment** during comparison per the rules.
6. `iat` is within the published freshness window; `nonce` is checked if required by the RS.
7. `jti` is checked for uniqueness/replay against the acceptance window and key context.
8. `ath` matches the **SHA-256 of the exact raw access token** presented, per Base64url rules.
9. The proof's public key thumbprint matches the sender binding in the AT, e.g., `cnf.jkt` per profile.
10. The AT still satisfies issuer, audience, expiration, scope, revocation, and business policy.

**Never verify only the proof signature while skipping `ath/htm/htu/cnf.jkt`.** A proof with a valid signature generated for another endpoint is invalid for the current request.

### 8.2. `htu` Must Be Based on a Trusted External Target

When the RS runs behind a CDN/API gateway:

```text
Client sends:
  GET https://api.example.com/orders/42

Gateway forwards internally:
  GET http://orders-service:8080/orders/42
```

Middleware must know **which target URI must be used per the protocol** and proxy trust configuration. Do not trust `X-Forwarded-Host`/`Forwarded` headers freely supplied by Internet callers; the gateway must sanitize/overwrite them, and the backend must trust only authenticated internal sources.

If the backend compares `htu` against an internal URL contrary to the architecture, false rejections can occur. If it blindly trusts attacker-controlled forwarded headers, a bypass can occur.

### 8.3. `ath` Prevents Swapping Tokens Under the Same Proof

A proof signed for AT-A must not be reused with AT-B merely because the HTTP method/URI matches. `ath` is the digest of **the presented AT**, not the subject, client ID, or JWS header.

```text
Proof P:
  ath = BASE64URL(SHA256(ASCII(access_token_A)))

Request:
  Authorization: DPoP access_token_B

RS:
  computed ath for B != proof.ath
  -> reject
```

**`ath` does not replace access-token signature/introspection validation.** It binds the proof to the AT string, while AT validation determines permissions.

### 8.4. DPoP Nonce and Anti-Replay

The AS or RS may require a nonce to limit how long a stolen proof can be used and help manage freshness.

- A nonce must be generated by a trusted server per the profile, not an equivalent security value fabricated by the client.
- When the server requires a nonce, the client must send a proof matching that nonce.
- A nonce does not allow skipping `jti`/signature/`ath` checks.
- **Do not treat one nonce used across multiple proofs as automatic replay** if the protocol allows that nonce to be reused. The anti-replay unit still needs to examine **proof identity/`jti`**.

### 8.5. A DPoP Proof Does Not Prove Per-Object Authorization

Suppose the proof is valid and the AT has `scope=orders:read`, allowing the client to access the Orders API. That **does not prove** the subject is allowed to read `order-42` belonging to another tenant. Resource-level ACL/ABAC must always be checked separately.

## 9. Atomic Replay Cache for DPoP

To reject the same proof when presented again, the RS or a trusted verification layer must maintain **seen-proof state** across the freshness window.

### 9.1. A Logical Key

```text
key = HMAC(
    server_cache_key,
    trusted_issuer_or_policy_context || "|" ||
    public_jwk_thumbprint || "|" ||
    proof_jti
)
```

Some architectures also partition by resource server/tenant/nonce context when needed. Choose the key so that it **does not confuse proofs from different key holders**, avoid collisions, and avoid cross-issuer token confusion.

Do not use:

```text
key = jti.substring(0, 6)
key = access_token.jti
key = user_id
key = IP_address
```

because they lack proper uniqueness/trust semantics. An HMAC cache key also helps avoid putting raw proof/token identifiers into observable logs or Redis keyspaces.

### 9.2. Test-and-Register Must Be **Atomic**

Wrong:

```text
if not cache.contains(key):
    cache.put(key, seen)
    allow()
```

Two RS workers could both observe `not contains` and both accept the proof.

Correct concept:

```text
atomic_insert_if_absent(key, TTL)
  -> inserted = true  => proof first-seen
  -> inserted = false => proof replay
```

Conceptual Redis example:

```redis
SET replay:<hmac_key> "1" NX EX 120
```

- Result `OK` -> cache key did not exist yet, registered for the first time.
- Result nil/unsuccessful because the key already exists -> proof has already been seen, reject.
- **Redis timeout/service failure** -> **do not allow by default**; handle fail-closed for endpoints requiring replay protection.
- The **120-second TTL is an example**; it must be based on the proof acceptance window, clock skew, and nonce/freshness policy.

### 9.3. TTL Must Cover the Entire Acceptance Window

If the RS accepts `iat` over a long window while the replay cache expires early, an attacker can wait for the key's TTL to expire and replay the still-valid proof.

A policy must guarantee:

```text
Replay key retention
  >= maximum remaining accepted lifetime of a proof
     + any configured skew/processing margin
```

Do not deduce this solely from `iat + 60s` if the RS accepts much older proofs due to clock skew. You must calculate **the exact accepted lifetime** and how cache TTL is designed.

### 9.4. Scale-Out and Multi-Region

An in-JVM `ConcurrentHashMap` cache **only prevents replay within a single process**. With 20 pods:

```text
Pod A sees jti=proof-1 -> allow
Pod B sees same jti=proof-1 -> allow
```

If the threat model requires anti-replay across all pods, you need a **shared atomic store**, deterministic partitioning/routing, or a coordinated system with appropriate consistency guarantees.

Eventually consistent cross-region replication can allow the same proof to be accepted in two regions nearly simultaneously. You must define security SLOs, key-partition/region affinity, globally consistent stores, or nonce/routing architectures to avoid race vulnerabilities.

### 9.5. Register `jti` Before or After Business Authorization?

A typical design:

1. Parse with size/type limits.
2. Verify cryptographic proof, method/URI/token hash/binding/time/nonce.
3. Perform **atomic replay registration** before executing side-effecting work.
4. Validate AT claims/revocation/resource permissions in the pipeline.
5. Execute the business operation.

You can adjust the order of some steps to reduce cache poisoning/DoS, but **never allow a business side effect to occur before the mandatory replay gate**. Marking `jti` only after sending the response can open a concurrent replay window.

A proof that has already been registered when the request is later rejected (e.g., missing scope) cannot be retried verbatim with the same proof; the client must generate **a fresh proof**. You do not necessarily "roll back" the replay record.

## 10. Network Error/Timeout: What Should a DPoP Retry Do?

Client sends:

```text
Request R1:
  AT0 + proof P1(jti=101)
RS:
  accepts P1, handles request
Network:
  response lost
Client:
  retries
```

If the client retries **the exact same P1**, the RS replay cache may reject it. That is the anti-replay mechanism working, not proof that the earlier R1 failed.

A fresh retry should create **a new proof P2 with a new `jti`**, signed with the same key and bound to the new request's method/URI/AT. However:

- **A fresh proof does not eliminate the risk that the business side effect was already executed in R1.**
- A retried payment POST with P2 can double-charge if idempotency is missing.
- The server must control **two independent problems**: DPoP proof uniqueness and business operation deduplication.

### 10.1. Does a Retry Need a Fresh `iat`?

You should generate the proof for the actual request/retry with a valid timestamp/freshness and unique `jti`. If the RS requires a new nonce, use a nonce matching the challenge. Do not try to construct `jti` from a millisecond timestamp or reuse one shared UUID across parallel requests.

### 10.2. Retry After HTTP 401 / DPoP Nonce Challenge

When the RS requires a DPoP nonce:

1. The client reads the challenge per profile (e.g., `DPoP-Nonce` header/status).
2. Do not skip AT/audience validation.
3. Generate **a new proof** with the received nonce, a unique `jti`, and accurate `htm/htu/ath`.
4. Bound retries to prevent infinite loops.
5. Do not log proofs/tokens when debugging challenges.

### 10.3. Requests Unsafe for Automatic Retries

Requests such as:

- `POST /payments`.
- `POST /orders`.
- `POST /refunds`.
- `POST /account/security/revoke-all`.

require a **business-level idempotency contract** if retried automatically after timeouts. HTTP method idempotency semantics and application operation design must be evaluated separately; **changing the DPoP `jti` does not make a POST idempotent**.

## 11. mTLS-Bound ATs and Concurrency

In OAuth mTLS certificate-bound access tokens (RFC 8705), the AT is bound to a certificate thumbprint (e.g., `cnf["x5t#S256"]` per token profile). The RS checks that the TLS client certificate matches the binding.

```text
AT0 bound to certificate C

Request 1:
  AT0 + TLS client certificate C -> valid sender binding

Request 2:
  AT0 + TLS client certificate C -> valid sender binding

Request 3:
  AT0 + TLS client certificate C -> valid sender binding
```

**Three parallel requests can still be valid.** mTLS helps prove the client possesses the private key across TLS connections/sessions per profile, but it does not automatically restrict an AT to a single use.

### 11.1. TLS Termination at the Gateway

If mTLS terminates at an API gateway, downstream services should trust certificate identity forwarded by the gateway only over an **authenticated/protected internal channel**. Never accept a caller-supplied `X-Client-Cert` header from the Internet as proof.

### 11.2. mTLS Does Not Replace API Idempotency

A client with a valid certificate can still send two `POST /payments` concurrently. The RS can authenticate both requests; the business system needs idempotency/unique constraints so it does not create two payment intents for the same logical operation.

## 12. Refresh Token Rotation: Same RT in Two Requests

**Unlike an access token**, a refresh token under rotation is typically a **single-use per generation** credential. On each successful refresh, the old RT transitions to `CONSUMED` and the AS issues a successor RT.

```mermaid
sequenceDiagram
    participant A as Tab A / Client A
    participant B as Tab B / Client B
    participant AS as Authorization Server
    A->>AS: POST /token using RT0
    B->>AS: POST /token using RT0 (concurrent)
    AS->>AS: Atomic compare-and-consume RT0
    AS-->>A: AT1 + RT1 (one winner)
    AS-->>B: invalid_grant / reuse handling
    Note over AS: Family may be revoked per rotation reuse policy
```

The A/B order in the diagram is illustrative; **you cannot tell who is legitimate vs. attacker merely from which request arrives first**.

### 12.1. Critical Invariants

1. A current RT has **at most one successful refresh transaction**.
2. A successful refresh outcome must be **atomic**: RT0 consumed and successor RT1 are stored/issued consistently.
3. No two active successor RTs exist in a family when the profile uses **single-current-token rotation**.
4. A consumed RT cannot be reused to mint new ATs/RTs.
5. The RT belongs to the proper **client/grant/family/sender binding**.
6. When the family is `REVOKED`, **no refresh succeeds** even if an RT row still shows `ACTIVE`.
7. Concurrent refresh and revoke must be ordered against authoritative family/grant state.
8. Response loss must not cause the AS to arbitrarily issue a second successor.
9. Reuse detection must be designed accounting for legitimate concurrency and the threat model.
10. Private refresh token values must not be logged or used as public metric/cache keys.

### 12.2. A Common Race

Wrong:

```text
Thread A reads RT0 ACTIVE.
Thread B reads RT0 ACTIVE.
Thread A creates RT1 ACTIVE.
Thread B creates RT2 ACTIVE.
Thread A marks RT0 CONSUMED.
Thread B marks RT0 CONSUMED.
=> Two successful refresh responses, two active successors.
```

If an AS permits this state outside its profile, reuse detection can be bypassed and an attacker ends up with a valid RT branch.

The right approach is using a **DB transaction/row lock/CAS** so only one request is permitted to consume RT0 and create a successor.

### 12.3. Rotation Reuse Detection Must Not Rely on IP

If RT0 is used first by an attacker, the legitimate tab sending RT0 afterward will be flagged as reuse. The AS cannot be certain which request is the attacker. A conservative response may revoke the token family, require re-login, record an audit event, and raise an alert.

Even if both requests come from the same device due to two tabs, they can still have their family revoked. Therefore the application should perform **single-flight refresh**; server policy must still maintain anti-replay.

### 12.4. `invalid_grant` Can Mean Many Things

The token endpoint typically returns:

```json
{"error":"invalid_grant"}
```

The error can result from an expired, revoked, invalid, client-mismatched, or used/replayed RT, grant policy, etc. **You cannot conclude solely from `invalid_grant` that a hacker stole the RT.**

Do not leak details such as token owner, family chain, or confirm RT existence in public error messages.

## 13. Single-Flight Refresh in Browser/BFF

A client can avoid causing duplicate refreshes itself by using **one promise/lock per session/RT family**.

### 13.1. Client Pseudocode

```text
function getAccessToken(session):
    if validAccessTokenCached(session):
        return cachedToken

    if refreshInProgress(session):
        return await sameRefreshPromise(session)

    promise = async:
        snapshot = session.version
        oldRT = loadCurrentRT(session)
        result = POST /token grant_type=refresh_token oldRT

        if session.version != snapshot or session.loggedOut:
            securelyDiscard(result)
            return LOGIN_REQUIRED

        atomicUpdateSessionTokens(
            expectedVersion = snapshot,
            accessToken = result.AT,
            refreshToken = result.RT1
        )
        return result.AT

    registerSingleFlight(session, promise)
    try:
        return await promise
    finally:
        clearSingleFlight(session, promise)
```

**This is pseudocode**; in a multi-tab SPA or multi-pod BFF, an in-memory promise only applies to **one runtime**. You need appropriately scoped locks/coordination, or a BFF token store with CAS.

### 13.2. Multi-Tab SPA

Two tabs on the same origin can:

- Share a session/cookie.
- Use the current RT from shared storage.
- Start refreshing at nearly the same time.

Possible solutions:

- BFF/server-side single-flight refresh.
- Cross-tab coordination (Web Locks API if supported, BroadcastChannel as a signal, shared worker/service worker per threat model).
- Token store with version/CAS.
- Retry/refresh failure flow that recognizes `invalid_grant` and clears state.
- Do not broadcast raw RTs between tabs without a security design.
- Do not trust cross-tab messages as an authorization authority; the server decides.

### 13.3. Multi-Pod Backend

A BFF running across multiple pods:

```text
Pod A and Pod B share session S / family F.
Both see AT expired.
Both attempt refresh with RT0.
```

A lock inside Pod A's JVM **does not lock Pod B**. Use a transaction/lease/CAS on the shared session/token store with timeouts, failure handling, and fencing tokens to ensure **one refresh operation per family**.

If you only use a distributed lock with a lease without DB CAS, lease expiration mid-request can let two workers run. You need **fencing/version checks** where token state is committed.

## 14. API Idempotency: Protecting the Operation, Not the Access Token Itself

Suppose a client sends:

```http
POST /payments HTTP/1.1
Host: payments-api.example.com
Authorization: DPoP <AT0>
DPoP: <proof-with-jti-p1>
Idempotency-Key: payment-checkout-92
Content-Type: application/json

{"order_id":"order-42","amount":100000,"currency":"VND"}
```

A network timeout occurs after the backend has created the payment. The client retries:

```http
POST /payments HTTP/1.1
Host: payments-api.example.com
Authorization: DPoP <AT0>
DPoP: <new-proof-with-jti-p2>
Idempotency-Key: payment-checkout-92
Content-Type: application/json

{"order_id":"order-42","amount":100000,"currency":"VND"}
```

- **Same AT0:** valid if the token still has permissions and valid binding.
- **Different DPoP proof:** P1 and P2 have unique `jti`s, each bound to its exact request context.
- **Same Idempotency-Key:** same logical payment operation; the backend must process it without creating another payment.

### 14.1. Idempotency Key Must Be Scoped Properly

A logical key:

```text
(identity or merchant/client account,
 API operation name/route,
 idempotency key,
 request-body fingerprint when applicable)
```

Do not allow client A with key `payment-checkout-92` to read sensitive results of client B merely because the key collides.

### 14.2. Atomic Business Deduplication

Wrong:

```text
if !payments.exists(idempotencyKey):
    chargeCard()
    savePayment(idempotencyKey)
```

Two workers can both observe it does not exist yet and **both charge**. You need an atomic claim / unique constraint / transaction and downstream PSP idempotency mechanisms.

Correct concept:

```text
transaction:
   INSERT operation(tenant, client, key, body_hash, status=IN_PROGRESS)
     with UNIQUE(tenant, client, operation, key)
   if conflict:
      ensure body_hash matches original
      return existing result or 'still processing'
   else:
      execute or durably enqueue once
      persist final status/result
```

**You cannot guarantee an exactly-once external side effect using only a local DB** if the external payment provider lacks an idempotency/transaction contract. You need an outbox, stable operation IDs, and provider idempotency keys.

### 14.3. Idempotency Does Not Replace Authentication

An attacker with a fake token or insufficient permissions must not access a cached payment result merely by guessing an idempotency key.

Every retry must still be properly **authenticated and authorized**. Idempotency handles **business action duplication**, whereas token/DPoP validation handles **credential presentation authority**.

## 15. Big Picture: Three Different Key Sets

```text
Bearer/JWT access token:
  may be reused for legitimate API calls
  require iss/aud/exp/scope/state and sender binding if configured

DPoP proof:
  per-request proof JWT
  require proof signature, htm/htu/ath/iat/nonce, unique jti
  replay cache key tied to proof key/thumbprint and policy

Business operation:
  idempotency key per client/tenant/command
  require request fingerprint + atomic result reuse
```

**Do not use a single Redis `SETNX` for all three purposes.** Their trust boundaries, TTLs, keyspaces, uniqueness rules, and duplicate handling all differ.

## 16. Authorization Code, OIDC State/Nonce, and Other Single-Use Values

Besides access/refresh tokens, several credentials in OAuth/OIDC have **single-use semantics**. Without distinguishing them, a system can either allow improper reuse or reject valid calls mistakenly.

### 16.1. Authorization Code Must Be Exchanged Once

Authorization Code Grant (RFC 6749) issues a short-lived code for the client to exchange at the token endpoint. The code is bound to the client, redirect URI, and additionally the PKCE code verifier when applicable.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    C->>AS: POST /token with code=C0, verifier=V
    AS->>AS: Atomically consume C0 after binding checks
    AS-->>C: AT (+ RT/ID Token per profile)
    C->>AS: POST /token with same code=C0
    AS-->>C: invalid_grant; reuse handling
```

An AS with multiple nodes must ensure **only one code exchange succeeds**, similar to RT rotation. If a code is reused, RFC 6749 recommends/requires the AS to reject it and may/must per spec consider revoking tokens previously issued from that code under applicable clauses.

**Do not confuse an authorization code with a bearer AT**: an AT can be used across many API requests; a code is not a multi-use credential.

### 16.2. OIDC `state` and `nonce`

In OIDC Authorization Code + PKCE:

- `state` helps the client bind the authorization response to the login transaction and prevent CSRF/session mix-up per profile.
- `nonce` (when used/required) binds the ID token to the authentication request.
- Code+state/nonce must be validated within **the proper login transaction**, preventing an old callback from unintentionally creating a new session.
- The client needs transaction storage/correlation state, unique IDs, TTLs, and atomic consumption when the flow requires it.

**Do not assume every JWT access-token request needs a new OIDC nonce.** `nonce` in an ID token is for the authentication transaction, not an HTTP request replay ID for resource APIs.

### 16.3. One-Time Passwords and Magic Links

OTPs/magic links can have single-use rules and atomic consumption similar to authorization codes; however, they belong to authentication/recovery workflows and do not govern access-token semantics. Do not share one generic `seen token id` cache across every credential type.

## 17. Concurrency When Revoking an In-Use Token

A user logs out or an admin revokes a grant while API requests are in-flight:

```text
T0  AT0 active.
T1  Request A enters Orders API and verifies AT0.
T2  Admin revokes grant/RT family at AS.
T3  Request B enters Orders API with same AT0.
T4  Request A finishes database work.
```

You must distinguish:

- **Requests starting after revocation:** must be rejected per the RS revocation policy/SLO.
- **Requests already verified before revocation:** may be running; the business must decide whether to cancel or re-check at the commit boundary, especially for high-risk operations.
- **Offline JWT:** can still pass until `exp` if the RS does not check state.
- **Opaque AT introspection:** RS can receive `active:false` after revocation, though a positive cache may be stale.

### 17.1. "Blocking New Tokens" Differs from "Aborting Started Transactions"

An example security requirement:

```text
After revocation commit:
  - AS must not issue new AT from revoked RT family.
  - RS must reject newly authenticated API requests within 10 s.
  - Existing payment transactions must revalidate policy before commit.
```

These thresholds are **examples**, not RFC mandates. The system must define semantics for in-flight operations, cancellation, rollback, and side effects.

### 17.2. Caching an Active Token Does Not Prove a Business Operation Is Still Valid

The RS might cache AT validation for 15 seconds while the user is removed from a tenant. An API like `POST /transfer` still needs current ACL/risk/business authorization per policy. A JWS signature, DPoP proof, or token introspection does not replace **current authorization**.

### 17.3. Long-Lived API Connections

WebSocket/SSE/streaming sessions are usually authenticated at handshake. If remote revocation occurs:

- Consider closing the connection/reauthorizing per the security SLO.
- Check permissions upon subscription/event delivery for sensitive data.
- Do not treat the same token repeated across messages as DPoP proof replay if the protocol does not use DPoP per message.
- If HTTP requests are sent inside a tunnel, define token/proof binding appropriate to the application protocol.

## 18. Java 17: Anti-Replay Gate Receiving Only Verified Proofs

The example below illustrates the layer registering a cryptographically verified `jti`. **This is not a complete DPoP verifier**; verifying the signature and `htm/htu/iat/ath/cnf.jkt` must be performed by a trusted library/protocol validator before calling this gate.

### 18.1. Atomic Replay Store Interface

```java
import java.time.Duration;
import java.time.Instant;

public interface AtomicReplayStore {
    /**
     * Atomically insert cache key only if absent.
     *
     * @return true  = first successful insertion (never seen)
     *         false = key already present (replay)
     * @throws RuntimeException when storage is unavailable
     *
     * TTL must cover the complete remaining proof acceptance window.
     */
    boolean registerOnce(String key, Duration ttl);
}

public record VerifiedDpopContext(
        String trustedIssuer,
        String publicJwkThumbprint,
        String proofJti,
        Instant acceptedUntil) {}
```

These are two public top-level declarations for illustration; place them in separate files when used in real Java code.

### 18.2. ReplayGate Using an HMAC Digest of Proof Identity

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DpopReplayGate {
    private final AtomicReplayStore store;
    private final byte[] cacheHmacKey;

    public DpopReplayGate(
            AtomicReplayStore store, byte[] cacheHmacKey) {
        if (cacheHmacKey == null || cacheHmacKey.length < 32) {
            throw new IllegalArgumentException("Cache HMAC key too short");
        }
        this.store = store;
        this.cacheHmacKey = cacheHmacKey.clone();
    }

    /**
     * Must be called ONLY AFTER full DPoP proof verification.
     * Register before executing the protected business operation.
     */
    public void requireFresh(VerifiedDpopContext proof) {
        Instant now = Instant.now();

        if (proof.acceptedUntil().isBefore(now)
                || proof.acceptedUntil().equals(now)) {
            throw new SecurityException("Expired proof acceptance");
        }

        if (proof.proofJti() == null || proof.proofJti().isBlank()
                || proof.proofJti().length() > 256) {
            throw new SecurityException("Invalid proof jti");
        }

        Duration ttl = Duration.between(now, proof.acceptedUntil());
        String key = "dpop-proof:" + replayDigest(
                proof.trustedIssuer(),
                proof.publicJwkThumbprint(),
                proof.proofJti());

        // Implementation MUST be shared atomic compare-and-register
        // across all enforcement nodes in the intended replay scope.
        // Cache/store failure MUST NOT mean "allow".
        if (!store.registerOnce(key, ttl)) {
            throw new SecurityException("DPoP proof replay");
        }
    }

    private String replayDigest(String issuer, String jkt, String jti) {
        try {
            // Length-prefix fields to avoid delimiter ambiguities.
            byte[] input = encodeLengthPrefixed(issuer, jkt, jti);
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(cacheHmacKey, "HmacSHA256"));
            byte[] digest = mac.doFinal(input);
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(digest);
        } catch (GeneralSecurityException e) {
            // Do not log cache key secret or proof fields.
            throw new IllegalStateException("Replay key service error", e);
        }
    }

    private static byte[] encodeLengthPrefixed(String... fields) {
        int size = 0;
        byte[][] values = new byte[fields.length][];
        for (int i = 0; i < fields.length; i++) {
            if (fields[i] == null || fields[i].isBlank()) {
                throw new SecurityException("Missing verified proof field");
            }
            byte[] bytes = fields[i].getBytes(StandardCharsets.UTF_8);
            if (bytes.length > 1024) {
                throw new SecurityException("Oversized proof field");
            }
            values[i] = bytes;
            size += Integer.BYTES + bytes.length;
        }

        ByteBuffer output = ByteBuffer.allocate(size);
        for (byte[] bytes : values) {
            output.putInt(bytes.length);
            output.put(bytes);
        }
        return output.array();
    }
}
```

### 18.3. Limitations of the Java Example

1. `VerifiedDpopContext` must come from a **real verifier** that has checked the DPoP signature, `typ/alg/jwk`, `htm/htu/ath/iat/nonce/cnf.jkt`, and AT validation. **Never let controllers construct the context directly from client data.**
2. `acceptedUntil` must be computed by the server from `iat`/freshness/clock-skew/nonce profile; **do not accept raw client-supplied timestamps directly**.
3. `AtomicReplayStore.registerOnce` must be an **atomic write-if-absent with TTL** over the right consistency scope. The snippet omits a Redis/DB driver implementation.
4. The snippet uses `Instant.now()`; production needs trusted clocks, clock skew tests, and monotonic consistency where appropriate.
5. TTL must not be shorter than the effective acceptance window; the system must account for proofs whose `iat` is slightly in the future within skew allowance.
6. The HMAC key must be managed as a secret, with synchronized key versioning/rotation so replays are not missed when nodes use different HMAC cache keys.
7. The two Java public top-level declarations in the first snippet must be placed in separate files to compile.
8. A `Base64`-encoded HMAC digest makes indexing safer than raw `jti`, but cache entries can still leak traffic patterns; protect Redis/DB and metrics.
9. Outage retry semantics are not handled here; the caller must **fail closed** and map errors appropriately rather than exposing stack traces.
10. Do not pass an access-token JWT's `jti` as `proofJti()`; this is the verified **DPoP proof `jti`**.
11. The snippet does not cap total proofs per client/user, so production needs quotas/rate limits to prevent cache-filling DoS.
12. There is no circuit breaker, backpressure, or capacity planning here; cache TTL/rate limits are needed at millions of requests per second.
13. HTTP API idempotency is not implemented here; every business POST still requires its own operation store.

### 18.4. Atomic Store with Redis (Conceptual)

```redis
SET dpop-proof:<keyed-hmac> "1" NX EX 120
```

A safe adapter must distinguish:

```text
Redis OK:
  first seen -> proceed if all other checks pass

Redis nil (key already exists):
  replay -> reject

Redis timeout/connection error:
  validation dependency failed -> DO NOT allow unverified request
```

**Do not solve this** by calling `GET` followed by a separate `SET`, because two workers could both pass.

### 18.5. Replay Cache HMAC Key Rotation

If region A uses key H1 and region B uses H2, the same proof produces two different cache keys; an attacker could replay across regions. When rotating the HMAC key:

- Coordinate key-versioning/dual-read or wait through the entire old-key acceptance window before dropping it, per design.
- Ensure all enforcement points share the same logical replay namespace/consistency.
- Do not use raw `jti` as a "temporary fix" if logs/tenants/collisions have not been designed for.
- Measure cross-region replay acceptance in integration tests.

## 19. SQL: Single-Use Refresh Token via Transaction

An AS must protect **two updates simultaneously**:

1. Transitioning RT0 from `ACTIVE` to `CONSUMED`.
2. Writing RT1 as **the sole active successor of the family**.

### 19.1. Minimal Illustrative Schema

```sql
-- Conceptual schema, missing full foreign keys/indexes/retention.
CREATE TABLE refresh_token_families (
    family_id         VARCHAR(128) PRIMARY KEY,
    issuer_id         VARCHAR(255) NOT NULL,
    client_id         VARCHAR(128) NOT NULL,
    grant_id          VARCHAR(128) NOT NULL,
    current_rt_id     VARCHAR(128),
    state             VARCHAR(24) NOT NULL,
    version           BIGINT NOT NULL
);

CREATE TABLE refresh_tokens (
    rt_id             VARCHAR(128) PRIMARY KEY,
    family_id         VARCHAR(128) NOT NULL,
    token_digest      VARBINARY(32) NOT NULL UNIQUE,
    state             VARCHAR(24) NOT NULL,
    generation        BIGINT NOT NULL,
    issued_at         TIMESTAMP NOT NULL,
    expires_at        TIMESTAMP NOT NULL,
    consumed_at       TIMESTAMP
);
```

RTs should have high entropy and be stored as **digests/HMACs**, not plaintext raw tokens unless needed.

### 19.2. Transaction Logic

```text
function rotateRefreshToken(rawRT, authenticatedClient, senderProof):
    digest = HMAC(serverLookupKey, rawRT)

    begin transaction
      // Find family reference; do not trust client-supplied family_id.
      rt = lookupTokenByDigest(digest)

      family = SELECT ... FROM refresh_token_families
               WHERE family_id = rt.family_id FOR UPDATE

      rt = SELECT ... FROM refresh_tokens
           WHERE rt_id = rt.rt_id FOR UPDATE

      require family.state == ACTIVE
      require rt.state == ACTIVE
      require rt.rt_id == family.current_rt_id
      require family.client_id == authenticatedClient
      require grant/issuer/expiry/tenant/sender binding valid

      UPDATE refresh_tokens
        SET state = CONSUMED, consumed_at = NOW()
        WHERE rt_id = oldId AND state = ACTIVE
      require rowsAffected == 1

      newRT = secureRandomHighEntropyToken()
      INSERT refresh_tokens(newRT_digest, family, generation+1, ACTIVE)
      UPDATE family.current_rt_id = newRT.id
      UPDATE family.version = family.version + 1

      persist audit metadata; perhaps durable issuance record
    commit

    return new AT + new RT only after successful commit
```

All nodes must lock/CAS **the same authoritative family state**. Use `FOR UPDATE` where supported by the DB; other DBs have different transaction/CAS semantics. Do not use an eventually consistent read replica to decide whether a successor can be issued.

### 19.3. Comparing Commit Ordering

```text
A and B both present RT0.

A locks family first:
  A consumes RT0 and creates RT1; commits.
  B sees RT0 CONSUMED; must fail/reuse handling.

B locks first:
  B wins; A fails.

Both cannot succeed if invariants hold.
```

### 19.4. Revoke and Rotate Race

If logout/family revocation runs concurrently:

```text
Refresh transaction:
  needs family state ACTIVE before issue.

Revoke transaction:
  marks family REVOKED with same lock/version/fence.

If refresh commits first:
  revocation must cover the successor already issued.

If revoke commits first:
  refresh must reject.

After revoke commit:
  no legitimate RT successor remains usable.
```

**Locking only the RT0 row without checking family/grant state can issue a successor after revocation**, which is a severe bug.

### 19.5. Exactly-Once Token Issuance and Response Loss

Suppose the AS commits `RT0->RT1` but the network response is lost. The client never receives RT1 and only has consumed RT0. The client retries RT0 and may trigger reuse detection.

There is no solution that lets you "retry RT0 arbitrarily many times" while preserving single-use semantics. Custom AS-designed options may include:

- A BFF server-side token store managing refresh transactions and response recovery.
- Transaction outcome records with correlation/idempotency **bound to caller/sender/session**, very short lifetime, and never returning RT1 to an attacker holding RT0.
- A bounded grace policy after security analysis, which may reduce reuse detection effectiveness.
- The client clearing the session and requiring re-authorization when safe recovery is impossible.

**A lost response does not prove token theft**, but allowing arbitrary reuse of an old RT is a replay vulnerability.

## 20. Java 17: Single-Flight Refresh in One JVM

This example only aims to **reduce two concurrent refresh requests within one process**. It does not replace AS-side single-use enforcement.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;

public final class LocalSingleFlightRefresh {
    public record TokenPair(
            String accessToken,
            String refreshToken) {}

    private final ConcurrentHashMap<String,
            CompletableFuture<TokenPair>> inFlight =
            new ConcurrentHashMap<>();

    public TokenPair execute(
            String sessionId, Callable<TokenPair> refreshOnce) {

        CompletableFuture<TokenPair> mine = new CompletableFuture<>();
        CompletableFuture<TokenPair> existing =
                inFlight.putIfAbsent(sessionId, mine);

        if (existing != null) {
            // Other caller is already refreshing same session.
            return existing.join();
        }

        try {
            // Caller must check cached AT/session version first.
            // This single-flight only coalesces OVERLAPPING attempts.
            TokenPair result = refreshOnce.call();
            mine.complete(result);
            return result;
        } catch (Exception ex) {
            mine.completeExceptionally(ex);
            throw new CompletionException(ex);
        } finally {
            inFlight.remove(sessionId, mine);
        }
    }
}
```

### 20.1. Guarantee Scope of the Snippet

- **Overlapping threads in a single JVM** typically wait on the same result.
- Does not protect across two JVM pods, browser tabs in different processes, or AS nodes.
- Does not prevent callers from using an old `RT0` **after** the flight finishes, because the map entry has been removed.
- Does not update a token vault; calling code needs to CAS the session version and serialize refresh/clear logout state.
- Does not stop an attacker holding a copy of RT0.
- Does not handle lost-response outcomes or AS `invalid_grant`.
- Does not protect raw RTs from logs/heap dumps.
- Does not replace server-side rotation atomics.

### 20.2. A More Complete BFF Pattern

```text
BFF request:
  get verified server session
  if AT valid and enough lifetime:
      return AT

  lock refresh by session/family (shared store/fencing)
  re-read current session/version/RT
  if another worker already refreshed:
      return new cached AT
  if session revoked/logged out:
      return login_required

  perform refresh with current RT exactly once
  atomically persist AT/RT successor if expected version matches
  release lock
```

A distributed lock lease is **insufficient** without a version/fencing check at commit time. A lease can expire before the HTTP refresh finishes, allowing another worker to acquire a new lock.

## 21. Eventual Consistency: Two Regions Accepting the Same Proof

An RS cluster has two regions, each with a local replay cache:

```mermaid
sequenceDiagram
    participant X as Attacker / Duplicate Sender
    participant A as RS Region A
    participant B as RS Region B
    participant CA as Replay Cache A
    participant CB as Replay Cache B

    par Same proof P
        X->>A: AT0 + DPoP P(jti=77)
        A->>CA: SETNX proof-77
        CA-->>A: first seen
    and Same proof P
        X->>B: AT0 + DPoP P(jti=77)
        B->>CB: SETNX proof-77
        CB-->>B: first seen
    end
    Note over A,B: Both can accept if caches do not coordinate
```

### 21.1. Why Slow Replica Sync Is Insufficient

If both A and B allow the proof before the `SETNX` result replicates, eventual sync afterward only tells you **the proof was used twice**, without preventing the side effects that already happened.

### 21.2. Design Options

| Option | Strengths | Risks/trade-offs |
| --- | --- | --- |
| Globally consistent atomic replay store | Blocks duplicates across regions | Latency/availability, quorum/cost |
| Deterministic routing of a key to one shard/region | Local atomic store for the same proof | Requires anti-bypass and reliable sticky routing |
| Server-issued nonce scoped by region/endpoint | Can restrict proof/replay scope | Complex nonce protocol and cross-region failover |
| Short proof acceptance window + telemetry | Shrinks replay window | **Does not guarantee** blocking concurrent replay |
| Eventual replication + after-the-fact detection | Simpler/higher availability | Detects only, **does not prevent** duplicate acceptance |

Never describe an eventual replay cache as "globally exactly once" if two regions can actually accept the same proof.

### 21.3. Behavior When the Cache Is Down

If policy requires strict DPoP anti-replay:

- Do not mark requests as authenticated just because Redis is down.
- Return an appropriate service dependency error when the replay gate cannot run, without exposing secrets.
- Use circuit breakers, backpressure, capacity planning, and multi-AZ availability.
- If there is a fallback, it must be **another anti-replay mechanism with clear security guarantees**, not `if cache_error then allow`.
- Distinguish `duplicate proof` from `cache unavailable` in telemetry so infrastructure faults are not mislabeled as attacks.

## 22. Storage and Security of the Replay Cache

### 22.1. Cache Keys Must Not Contain Raw Tokens

Do not do:

```text
SET replay:Bearer eyJhbGciOi... 1
SET replay:Authorization:DPoP <rawAT> 1
```

Keyspaces, metrics, and administrative consoles can be read. Use a keyed digest/HMAC of **the proof identity and verified trust context** with short TTLs, avoiding raw RT/AT/proof text.

### 22.2. The Replay Cache Can Be a DoS Target

Attackers can generate millions of proofs with unique `jti`s or invalid headers to try filling the cache. The system should:

1. Check request/token/proof byte size limits **before** expensive work.
2. Verify signature/key binding/freshness **before** registering `jti`.
3. Rate limit per client/key/resource where appropriate.
4. Limit `jti` length and enforce strict types/formats.
5. Apply quotas/capacity planning, eviction policies, and monitoring.
6. Never allow unauthenticated arbitrary data to occupy the replay cache unboundedly.
7. Set TTL based on the acceptance window, not "store forever."
8. Apply anti-abuse controls protecting both the RS and AS.

### 22.3. Eviction Before TTL Causes False Accepts

If a Redis eviction policy deletes a replay key before the proof's acceptance window expires, an old proof can return as "first-seen." Therefore:

- Ensure capacity/eviction settings match the security SLO.
- Track metrics for evictions/memory pressure.
- If the replay gate guarantee can no longer hold, fail closed or fall back to an equivalent-guarantee mechanism.
- Do not optimize memory by shrinking TTL below the freshness/skew window.

### 22.4. HMAC Digest Key Rotation Can Change the Namespace

When the HMAC cache key rotates, proof key hashes change. Design overlap/dual-read or wait for the old replay window to expire so the same proof cannot register again under the new key. All RS enforcement nodes must share a synchronized key-version policy.

## 23. Limits of IP, User-Agent, and Device Fingerprint Signals

You can monitor:

- Same AT from two distant locations within a short period.
- Unusual browser fingerprint.
- Sudden IP ASN change.
- Request concurrency exceeding baseline.
- Refresh-token reuse events.

These signals **only assist the risk engine**; they do not prove possession or non-possession of a token. A legitimate user can:

- Switch from Wi-Fi to 4G.
- Use a corporate VPN.
- Make API calls from both a web BFF and mobile.
- Have requests routed through different CDN edges.
- Refresh/retry after a network hiccup.

**Do not automatically revoke all sessions because of a normal burst of API concurrency.** When risk is high, you can step up, revoke the affected token family, throttle, or alert per policy. Monitor false positives and availability.

## 24. Token Theft and Sender-Constraining: Reducing, Not Eliminating Replay

### 24.1. Exposed Bearer AT

If an AT is copied, an attacker can present the raw token while it remains valid for the intended audience. Mitigations:

- TLS and certificate/hostname verification.
- Secure storage/BFF, XSS prevention.
- Short AT TTL, limited scope/audience.
- Logging redaction.
- Introspection/revocation when needed.
- DPoP or mTLS sender constraint where appropriate.

### 24.2. DPoP-Bound AT Exposed Without the Private Key

An attacker holding the raw AT without the DPoP private key **cannot create a new valid proof** for another request. If they also copied **an already-issued proof**, they can try racing/replaying that proof; freshness, the replay cache, and nonces reduce the chance of success.

### 24.3. Compromised Host

If an attacker compromises the application process or machine holding the DPoP key, they can request signatures for fresh proofs. DPoP **does not independently stop active endpoint compromise**. You need key isolation/attestation when available, endpoint hardening, incident response, and revocation.

### 24.4. Compromised mTLS Client Key

If an attacker obtains the corresponding private key/certificate and AT, they can impersonate the sender, requiring certificate/key revocation, AS grant/AT revocation, and proper telemetry.

### 24.5. Does Not Prevent All Request Duplication Either

Even with validly signed DPoP proofs, a **legitimate client** can deliberately send two distinct business commands or retry the same command with new proofs. You need authorization and business idempotency.

## 25. Anti-Patterns Across Three Control Layers

| Mistake | Consequence | Correct design |
| --- | --- | --- |
| One AT allowed for only one request | Blocks legitimate parallel API calls | Multi-use AT per OAuth profile |
| Using access-token `jti` as per-request replay key | False replay/DoS | Use DPoP proof `jti` under DPoP profile |
| Treating a 3-GET burst as token theft | False positives | Threat model + PoP/risk signals |
| Treating same AT from two IPs as hacker proof | Misdiagnosis | IP is only a risk signal |
| Verifying only JWT signature and skipping audience | Cross-resource replay | Validate `iss/aud/exp/type/scope` |
| Checking only AT `exp` and skipping revoke SLO | Revoked tokens still work | State/introspection/denylist |
| Verifying only DPoP signature | Proof from another URI/token passes | Check `htm/htu/ath/iat/cnf/nonce` |
| Reusing the same DPoP `jti` on every request | Legitimate requests blocked | Fresh proof with unique `jti` per request |
| Using `iat` as DPoP replay ID | Collisions for two proofs in the same second | Unique high-entropy `jti` |
| Using server nonce as a one-time replay key | Legitimate proofs sharing valid nonce blocked | Track proof `jti`; nonce per profile |
| Not checking `ath` | Proof can be attached to wrong AT | Hash exact presented AT |
| Trusting Internet `X-Forwarded-Host` for `htu` | URI trust bypass | Trusted gateway/proxy config |
| Using `GET then SET` for proof cache | Concurrent proofs both pass | Atomic set-if-absent |
| Replay cache living in only one pod | Cross-pod replay | Shared/global consistency |
| Eventual cache while promising global anti-replay | Cross-region double acceptance | Defined consistency/routing |
| Replay cache TTL too short | Proof reused after cache expiry | TTL covers acceptance window |
| Eviction before proof expiry | False first-seen | Capacity planning/fail closed |
| Allowing on Redis timeout | Replay gate bypass | Fail closed/dependency error |
| Cache key uses raw AT/JTI secret | Credential/identifier leakage | HMAC digest + isolation |
| Registering `jti` before verifying every invalid proof | Cache-filling DoS | Validate then atomic register |
| Proof without size/depth limits | Parsing/crypto DoS | Input limits |
| RT0 refreshed concurrently twice | Two active successors | Family lock/CAS/atomic consume |
| Checking only RT row, ignoring revoked family | Refresh after logout | Check authoritative family/grant |
| Retrying consumed RT indefinitely | Replay detection bypass | Bounded handling/re-auth |
| Always treating `invalid_grant` as an attacker | False alarms/UX degradation | Incident signals + race monitoring |
| Treating per-pod single-flight as cluster-wide | Cross-pod races | Shared session version/fencing |
| Lock lease expires without fencing | Two refresh operations commit | CAS/version check |
| Issuing RT2 from RT0 when RT1 response is lost | Breaks one-use | Safe recovery contract/re-auth |
| Using DPoP `jti` as payment idempotency key | New proof causes double charge | Separate business idempotency key |
| Idempotency key shared across tenants | Cross-tenant result leak | Scope by authenticated identity |
| Check idempotency then insert outside transaction | Double execution | Unique constraint/atomic claim |
| Idempotent GET API skipping token validation | Auth bypass | Validate every request |
| DPoP-bound AT skipping proof check on cache hit | Sender proof bypass | Proof per request |
| mTLS certificate read from untrusted header | Spoofed sender binding | Trusted TLS boundary |
| Replay check error returning "token invalid" | Wrong diagnosis | Distinguish infra vs credential errors |
| Logging raw AT/RT/proof in traces | Token/key leakage | Redact/token-safe telemetry |

## 26. Telemetry and Investigation When Seeing the Same Token Repeatedly

### 26.1. What to Log for Investigation?

A minimal audit event might look like:

```json
{
  "event": "dpop_proof_replay_rejected",
  "issuer_ref": "corporate-as",
  "resource": "orders-api",
  "client_ref": "orders-web",
  "proof_key_ref": "keyed-digest-of-jwk-thumbprint",
  "proof_ref": "keyed-digest-of-proof-jti",
  "decision": "reject",
  "reason": "jti_already_registered",
  "request_id": "req-b4a2",
  "region": "region-a",
  "occurred_at": "2026-11-23T03:00:00Z"
}
```

Illustrative data, not a standard schema. **Do not store** raw AT/RT, full DPoP proof JWT, DPoP private keys, cookies, client secrets, OAuth Authorization headers, or unnecessary personal data.

### 26.2. Do Not Label Every Duplicate Request as an Attacker

A security dashboard can distinguish:

```text
auth.bearer_at.concurrent_requests
auth.dpop.proof_replay_rejected
auth.dpop.proof_validation_error
auth.dpop.replay_cache_unavailable
auth.refresh.rotation_success
auth.refresh.reuse_detected
auth.refresh.concurrent_attempt_suspected
auth.refresh.invalid_grant
business.idempotency.duplicate_request
business.idempotency.payload_conflict
security.revocation.revoke_to_deny_latency
```

These metric groups have different meanings. The same AT appearing thousands of times on an API is a **traffic pattern**, not self-evident proof of a stolen token. Conversely, `dpop.proof_replay_rejected` is a **violation of the proof uniqueness policy**, though it can still stem from a client retry bug.

### 26.3. Key Measurements

1. Rate of rejected DPoP proofs due to duplicate `jti`.
2. Rate of DPoP proof errors by `ath/htu/htm/iat/nonce/key binding` (without logging raw values).
3. Replay cache insert latency, availability, evictions, and TTL/key memory.
4. Duplicate proof acceptance across pods/regions (target zero within the anti-replay scope).
5. Rate of consumed RT reuse caused by refresh races within the same client session.
6. Refresh rotation success / failure / response-loss rates.
7. Family revocation rate after reuse detection and false-positive investigations.
8. Rate of BFF single-flight coalesced requests.
9. Idempotency duplicate hits, key conflicts, and operations in progress.
10. External payment provider duplicate side effects.
11. AT acceptance after revocation and revoke-to-deny SLO.
12. Throughput/latency overhead of JOSE validation and the replay store.
13. Rate of outages resulting in fail-closed responses vs. unexpected allows.
14. Memory/cache key churn from unique `jti` floods.
15. User experience regressions from proof nonce challenge loops / clock skew.

Metric labels should have low cardinality; do not use raw tokens, proof JWTs, session IDs, or per-token `jti`s directly as labels.

### 26.4. "Detecting" Differs from "Preventing"

A log showing that `jti` appeared twice **after** both requests were already let through does not achieve **prevention**. To block replays, replay registration must be an **atomic security gate before side effects** within a defined consistency scope.

## 27. Operations: Failures and User-Facing Statuses

A client or RS may encounter these outcomes:

| Outcome | Meaning | Handling |
| --- | --- | --- |
| AT active, 3 valid requests | Normal concurrency | Allow per route/resource policy |
| DPoP proof duplicate `jti` | Proof replay within acceptance window | Reject proof, emit telemetry, allow bounded retry with a fresh proof if client-side retry is valid |
| DPoP invalid `htm/htu/ath` | Proof does not match request/token | Reject, fix client/proxy |
| DPoP nonce required | RS/AS requires a freshness nonce | Client generates fresh proof with nonce, bounded retry |
| Replay cache unavailable | Cannot verify uniqueness | Fail closed for protected endpoint, service dependency error |
| RT `invalid_grant` | RT unusable; may be expired/used/revoked/client mismatch | Clear current token state, require re-authorization per policy |
| RT reuse detected | A consumed RT was re-presented | AS applies family revocation/risk policy; do not assert attacker identity |
| Business duplicate same key/body | Retry of same logical operation | Return cached result or in-progress per contract |
| Business duplicate same key/different body | Key misuse/conflict | Reject conflict, do not alter started operation |
| AS/RS revocation propagating | Existing AT may be stale in cache | Enforce revocation SLO and describe status properly |

### 27.1. Mapping 401/403/503 in the Resource Server

- **Invalid/expired/wrong-audience AT or invalid DPoP proof:** usually reject authentication with `401` per Bearer/DPoP profile.
- **Valid token but insufficient scope/permissions:** usually `403` or error per API profile.
- **Replay store / AS dependency unavailable:** deny access; may return `503` instead of falsely claiming the token is definitely invalid, depending on security middleware/error policy.
- **Business idempotency conflict:** application status such as `409 Conflict` if fitting the contract, distinct from token authentication errors.
- **Refresh `invalid_grant`:** error from the token endpoint, not a resource API 401 response.

**Follow the specific RFC/protocol** and never expose token/key/family details in the error body.

### 27.2. Retrying After Network Failures

```text
GET API with bearer AT:
  may retry under HTTP semantics if policy permits; AT reused.

GET API with DPoP-bound AT:
  re-create valid proof (fresh jti) for retry; AT can stay same.

POST payment with DPoP-bound AT:
  re-create proof AND reuse business Idempotency-Key.

Refresh token rotation request:
  response-loss ambiguous; DO NOT blindly retry consumed RT
  without an AS-specific safe recovery protocol.

Token revocation request RFC 7009:
  valid duplicate requests are designed to be idempotent by response;
  bounded retry may be suitable.
```

## 28. Case Study A: Dashboard Sends 20 GETs with the Same JWT AT

**Context:** After login, a dashboard sends 20 GETs to the Orders API over HTTP/2. The JWT AT has `jti=at-001`.

**Flawed design:**

```text
onEveryApiRequest:
    SETNX seen-access-token-jti:at-001
    if key already exists:
       deny as replay attack
```

Result: the first request succeeds, and the remaining 19 fail authentication. Users think their session was compromised just by loading the dashboard.

**Root cause:** Confusing the **JWT access-token identifier** with a **one-time proof identifier**.

**Correct design:**

1. Verify the AT's signature/issuer/audience/expiration/scope per request.
2. Do not enforce "single-use" on an AT unless the profile explicitly requires it.
3. Add DPoP/mTLS sender binding if the resource needs bearer replay protection.
4. When using DPoP, create **a fresh proof for each HTTP request**.
5. Enforce ACLs and rate limits independently of proof replay.
6. Use the AT's `jti` for revocation/correlation per security policy, not for blocking duplicate requests in general.

**Lesson:** **One valid token can serve many requests**, while each PoP proof has its own freshness/replay policy.

## 29. Case Study B: Two Tabs Refresh Together and Accidentally Log the User Out

**Context:** A browser has two tabs open; the AT expires. Both read RT0 from storage.

```text
T0 Tab A starts POST /token RT0
T1 Tab B starts POST /token RT0
T2 AS handles A: RT0 consumed -> RT1 active
T3 AS handles B: RT0 reused -> invalid_grant
T4 AS revokes RT family per reuse policy
T5 Tab A stores RT1 but cannot refresh again
```

Users are repeatedly forced to log back in, security alerts spike, and the team thinks token theft occurred.

**Client-side fixes:**

- Single-flight refresh per session.
- Synchronize state safely across tabs/pods.
- Never overwrite a successor RT with an old RT from a stale tab.
- Stop refreshing when logout/epoch changes.
- Do not retry RT0 after the AS has consumed it if the response is lost.

**AS-side fixes:**

- Atomic consume allowing only **one winner**.
- Retain consumed RT metadata to detect reuse.
- Do not treat two successful rotations as valid behavior.
- Reuse-response policy balancing false positives vs. replay security.
- Monitor client versions/refresh races without logging raw RTs.

**Lesson:** A user-innocent race still **violates single-use RT semantics**. Fix client concurrency rather than disabling AS replay defense.

## 30. Case Study C: Same DPoP Proof Accepted in Two Regions

**Context:** A client has a DPoP-bound AT and a proof P1. An attacker obtains a copy of the HTTP request and sends P1 to region B at the same time the client sends it to region A.

```text
Region A cache: jti=P1 not found -> accept.
Region B cache: jti=P1 not found -> accept.
Later: caches replicate P1.
```

**Root cause:** The two caches are only eventually consistent. Each region sees its own "first-use"; post-replication detection cannot stop the side effects that already happened.

**Fixes:**

1. Choose a globally consistent replay store or non-bypassable key-affinity routing.
2. Or implement a nonce protocol with region scoping and proven failover semantics.
3. Bound the proof acceptance window and compute TTL accurately.
4. If the store is unreachable, fail closed per policy.
5. Test concurrently directly across both regions with **the exact same signed proof bytes**.
6. Never treat post-replication detection logs as prevention.

**Lesson:** "Atomic within one cache" is insufficient if the trust boundary spans **multiple regions**.

## 31. Case Study D: Payment Charged Twice Even Though DPoP Worked Properly

**Context:** A client sends `POST /payments` with AT0 + DPoP proof P1. The server completes the payment, but the response is lost. The client retries with **a fresh proof P2** (compliant with RFC 9449).

If the backend lacks idempotency:

```text
P1 unique -> authenticated -> charge 100,000 VND.
P2 unique -> authenticated -> charge 100,000 VND again.
```

**The bug is not in DPoP.** Two valid proofs authenticated two HTTP attempts; business logic failed to recognize that they belonged to **one checkout intention**.

**Fixes:**

1. Client generates a stable idempotency key for the checkout operation.
2. Retries reuse **the same idempotency key and same request fingerprint**, but use **a new DPoP proof**.
3. Server scopes the key by authenticated merchant/user/client and operation.
4. DB claims the operation via a unique constraint/transaction.
5. External PSP also receives a stable idempotency/operation reference.
6. On retry, return the existing result or pending status without creating a new charge.
7. Still authenticate/authorize every request before accessing the result.

**Lesson:** **Authentication replay protection and business idempotency are two independent layers**.

## 32. Case Study E: RT Revoked During Concurrent Refresh and API Requests

**Context:** A user reports a lost phone. The AS revokes RT family F; the client/attacker still holds a previously issued JWT AT.

```text
T0: Attacker sends AT0 to Orders API.
T1: User revokes family F at AS.
T2: Concurrent refresh tries RT0.
T3: Orders API begins another request with AT0.
```

**Flawed design:** The token endpoint only checks the RT row `ACTIVE` on a stale replica and issues RT1 after revocation. The RS only validates JWT offline, continuing to accept AT0 all the way until `exp` without a security SLO.

**Fixes:**

- The token endpoint checks **authoritative family/grant state**, making refresh vs. revoke transactional.
- Family revocation blocks successors across all AS nodes.
- The RS uses AT TTL/introspection/denylist/state validation meeting the revoke-to-deny SLO.
- High-risk operations check current user/tenant permissions right before commit.
- Do not attribute two concurrent AT requests to replay simply because AT0 is identical.

**Lesson:** Revocation consistency, refresh single-use, and AT acceptance are **three distinct decisions**.

## 33. Test Matrix: Concurrent Requests with the Same Token

Assumptions:

- Trusted authorization server `https://auth.example.com`.
- Orders resource server has audience `https://orders-api.example.com`.
- OAuth client `orders-web` receives access/refresh tokens per profile.
- AS supports refresh token rotation; RT families are managed server-side.
- RS supports Bearer AT or DPoP-bound AT per configuration; it does not blindly accept every token type simultaneously.
- DPoP proof verification follows RFC 9449, with an atomic-insert replay cache and TTL.
- Payment API has operation-level idempotency keys + atomic storage.
- Several cases assume a multi-pod/multi-region cluster to test consistency.
- **Never use real tokens/keys in test logs.**

### 33.1. Legitimate Access Token Concurrency and Trust Boundaries

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Three parallel GETs using the same Bearer AT | All can pass authentication when AT/permissions are valid |
| 2 | Two browser tabs using the same valid AT | Do not reject solely for sharing the token |
| 3 | HTTP/2 multiplexing 100 requests with the same AT | Per-request validation/authorization, no one-use AT rule |
| 4 | HTTP GET retry after timeout reusing AT | Handled per AT/HTTP policy, not automatically flagged as replay |
| 5 | JWT AT with the same `jti` across multiple requests | Do not reject based solely on AT `jti` |
| 6 | Opaque AT introspected as `active:true` then used multiple times | Permitted per scope/audience/current policy |
| 7 | AT with valid signature but wrong `iss` | RS rejects |
| 8 | AT with right `iss` but `aud` for another API | RS rejects |
| 9 | AT with expired `exp` | RS rejects |
| 10 | Unexpired AT whose grant was revoked | RS rejects per revocation SLO |
| 11 | AT with sufficient scope, user unauthorized to read order 42 | RS rejects resource authorization |
| 12 | AT is actually an OIDC client ID token | RS rejects token-type confusion |
| 13 | RT presented as Bearer AT at Orders API | RS rejects |
| 14 | AT from two IPs close together simultaneously | Do not conclude theft from IP alone |
| 15 | AT from two regions for same user during mobile network handoff | Do not auto-revoke all sessions |
| 16 | Attacker holds copied Bearer AT while unrevoked | Test recognizes replay risk and verifies appropriate PoP/TTL policy |
| 17 | AT with null/missing `jti` when profile does not require it | RS follows profile; does not fabricate `jti` |
| 18 | Authorization header contains two conflicting tokens | RS rejects ambiguous credentials |
| 19 | Oversized or malformed AT | RS blocks per input limits |
| 20 | On AT validation cache hit | Still verify per-request policies/sender proof when required |

### 33.2. DPoP Proof Validation and Uniqueness

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 21 | Same AT, three DPoP proofs with unique `jti` for three routes | Accepted if each proof is valid |
| 22 | Same AT, exact same DPoP proof P1 resent | RS rejects proof replay |
| 23 | Same P1 sent concurrently to two workers sharing the store | Only one atomic registration succeeds |
| 24 | Invalid DPoP signature | Rejected before replay registration |
| 25 | DPoP `typ` is not `dpop+jwt` | Rejected per profile |
| 26 | DPoP `alg` disallowed / not asymmetric | Rejected |
| 27 | DPoP public `jwk` invalid or contains private params | Rejected |
| 28 | DPoP thumbprint differs from AT `cnf.jkt` | Rejected |
| 29 | DPoP `htm=GET` but request is POST | Rejected |
| 30 | DPoP `htu` differs from external request target | Rejected |
| 31 | DPoP `htu` contains different query string while target URI is compared per RFC | Matches properly per normalization/query rules |
| 32 | DPoP `ath` computed from AT-A while client presents AT-B | Rejected |
| 33 | DPoP `ath` matches AT, but AT has wrong audience | Reject AT |
| 34 | DPoP `iat` too old | Reject freshness |
| 35 | DPoP `iat` in the future beyond skew policy | Rejected |
| 36 | DPoP missing `jti` | Rejected |
| 37 | DPoP `jti` empty, too long, or wrong type | Rejected |
| 38 | DPoP proof has valid nonce when RS requires it | Passes nonce check, still requires unique `jti` |
| 39 | DPoP missing/wrong nonce after challenge | Reject/challenge per profile |
| 40 | Two proofs with different `jti` using the same still-valid nonce | Do not reject just for matching nonce if protocol permits |
| 41 | Two proofs with same `jti` but different key thumbprints | Replay key scoped properly; do not accidentally block the other key's proof |
| 42 | Proof P1 of client A reused at an RS with wrong audience | AT/audience/`htu` checks reject |
| 43 | Reverse proxy rewrites internal host/path | `htu` mapping uses trusted forwarding context |
| 44 | Caller spoofs `X-Forwarded-Host` | Does not bypass `htu` validation |
| 45 | Same AT with fresh DPoP proof after network timeout | New proof passes replay gate if claims/binding are valid |

### 33.3. Replay Cache, TTL, and Distribution

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 46 | Cache SETNX/insert-if-absent on first call | Registration succeeds |
| 47 | Cache register same proof a second time | Reject duplicate |
| 48 | Non-atomic check-then-set across two threads | Test detects double acceptance; implementation forbidden |
| 49 | Cache is only a `ConcurrentHashMap` in Pod A | Cross-pod test reveals lack of global scope |
| 50 | Two regions using separate eventually consistent caches | Security test detects simultaneous replay risk |
| 51 | Globally consistent replay store under concurrent inserts | At most one winner within intended scope |
| 52 | Same proof through gateway failing over to another region | Still blocked per security contract |
| 53 | TTL shorter than proof acceptance window | Test fails; fix TTL |
| 54 | Early cache eviction due to memory pressure | Must not accept already-seen proof while still valid |
| 55 | Cache service timeout | Fail closed, do not allow |
| 56 | Cache returns transport error distinct from duplicate | Do not confuse replay with infrastructure failure |
| 57 | Key digest uses raw bearer token as Redis key | Security review fails |
| 58 | Cache key uses only first 6 characters of `jti` | Collision test fails |
| 59 | Cache key binds JWK thumbprint and policy context | No cross-key false collisions |
| 60 | HMAC key rotated out of sync between pods during proof lifetime | Must not create a namespace bypass |
| 61 | Cache insert runs before verification and gets flooded | Test detects cache-filling DoS |
| 62 | Cache rate limit/size constraints applied | Bounds abuse and resource usage |
| 63 | Request rejected after proof `jti` already registered | Retry must create a fresh proof, no arbitrary rollback |
| 64 | JTI retained in cache past validity period | Memory/retention policy handles cleanly |
| 65 | Replay cache emits PII in metric labels | Privacy test fails |

### 33.4. Refresh Token Rotation, Reuse, and Revoked Families

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 66 | RT0 first refresh | AT1/RT1 issued, RT0 CONSUMED |
| 67 | RT0 sequential second refresh | `invalid_grant`/reuse handling |
| 68 | Two concurrent RT0 refreshes on the same AS node | At most one succeeds |
| 69 | Two concurrent RT0 refreshes across two AS nodes | At most one succeeds |
| 70 | Two winners simultaneously issue RT1/RT2 | Test fails; require atomic family lock/CAS |
| 71 | Consumed RT0 presented by an attacker | Reuse detection/risk response per policy |
| 72 | Consumed RT0 presented by stale Tab B | Reject; telemetry distinguishes false-positive potential |
| 73 | Client single-flight coalesces two overlapping refresh calls | Only one token request sent by client runtime |
| 74 | Single-flight only within one BFF pod | Cross-pod CAS/lock still required |
| 75 | Distributed lock lease expires mid-refresh | Fencing/version prevents stale worker commit |
| 76 | AS response containing RT1 lost after commit | Client does not blindly retry RT0 forever |
| 77 | RT0 token value logged into metrics | Security failure |
| 78 | RT1 active while family is revoked | AS blocks refresh |
| 79 | Refresh commits before revoke | Revocation blocks successor RT1 |
| 80 | Revoke commits before refresh | Refresh rejected |
| 81 | Client sends RT belonging to another client ID | AS rejects client/grant binding |
| 82 | Sender-bound RT missing DPoP/mTLS proof | AS rejects per profile |
| 83 | Refresh family exceeds absolute/idle lifetime | AS rejects even if RT row still ACTIVE |
| 84 | Consumed RT metadata deleted too early | Test detects missing reuse/family mapping |
| 85 | AS returns `invalid_grant` and client displays "definitely hacked" | UX/telemetry test fails; use neutral messaging |
| 86 | User logs out while token refresh is in-flight | Do not restore session; AS family state governs |
| 87 | Retrying old RT lets AS uncontrollably issue a second successor | Test fails |
| 88 | RT family revoked due to high-confidence compromise | No RT successor remains active |
| 89 | Refresh attempted with wrong token purpose (ID/AT instead of RT) | AS rejects |
| 90 | Valid JWT RT signature but revoked family | AS rejects, does not rely solely on `exp` |

### 33.5. Business Idempotency, OAuth Flows, and Operations

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 91 | Retry POST payment with old AT + new proof + same idempotency key | Only one logical payment operation |
| 92 | Retry POST with same key and same body | Cached result or pending per contract |
| 93 | Retry POST with same key but different body | Reject conflict |
| 94 | Two concurrent POSTs with same idempotency key | Atomic unique claim, single side effect |
| 95 | Two tenants using identical idempotency key | No reading other tenant's result / cross-tenant leakage |
| 96 | Payment provider receives duplicate retry after local response loss | PSP idempotency/fencing prevents duplicate charge |
| 97 | API uses DPoP `jti` as idempotency key | Test detects double execution with fresh proof |
| 98 | API uses AT `jti` as idempotency key | Test detects unrelated operations merged improperly |
| 99 | Authorization code C0 exchanged twice | One succeeds; second rejected |
| 100 | Two AS nodes concurrently exchange authorization code C0 | One atomic consume succeeds |
| 101 | OIDC login callback reuses old state | RP does not create a new authentication transaction |
| 102 | Invalid OIDC ID token `nonce` | RP rejects |
| 103 | OIDC `nonce` confused with DPoP `jti` | Test detects protocol confusion |
| 104 | mTLS-bound AT sends 3 requests with valid certificate | Concurrent requests allowed |
| 105 | mTLS-bound AT uses different certificate | RS rejects binding |
| 106 | Gateway receives forged certificate header | RS ignores untrusted forwarded identity |
| 107 | WebSocket remains open after revocation | Close/reauthorize per security SLO |
| 108 | Unexpired JWT AT after family revocation, RS only verifies offline | Test measures revoke-to-deny gap |
| 109 | DPoP proof replay rejected, server returns raw proof in error | Privacy/security test fails |
| 110 | Redis outage configured fail-open on high-risk API | Security test fails |

### 33.6. Recommended End-to-End Tests

```text
Phase 1: Access-token concurrency
  Issue AT0 for Orders.
  Send 20 GETs concurrently with same AT0.
  Expect all individually valid requests can pass.

Phase 2: DPoP proof replay
  Bind AT1 to key K.
  Send requests with AT1 + proofs P1/P2/P3 (unique jti).
  Expect legitimate concurrency may pass.
  Replay exactly P1 across pods/regions simultaneously.
  Expect at most one acceptance within required replay scope.

Phase 3: Refresh-token rotation
  Issue RT0 to Client C.
  Submit RT0 concurrently from two workers.
  Expect exactly one consume/rotation success.
  Verify family/reuse policy and no second active successor.

Phase 4: Business idempotency
  Submit a payment with stable Idempotency-Key and DPoP P4.
  Lose response, retry with new DPoP P5, same operation key.
  Expect one logical payment and consistent result.

Phase 5: Revocation and outages
  Revoke RT family/grant.
  Confirm refresh denied, AT acceptance within revoke SLO.
  Simulate replay-cache outage; ensure fail closed.
```

Run under HTTP/2, multiple browser tabs, multiple AS/RS nodes, load balancer failover, region replication lag, and chaos/network timeouts. Unit testing a single `HashMap` is never enough to prove distributed anti-replay.

## 34. Production Checklist

1. **Token purpose:** Do AT, RT, code, DPoP proof, and idempotency key each have distinct semantics?
2. **Normal concurrency:** Are multiple API requests with the same AT supported per profile?
3. **Trust:** Are JWT signature/opaque introspection, issuer, audience, expiration, scope, and type validated?
4. **Resource policy:** Are tenant/row-level ACLs and current permissions checked on every request?
5. **No one-use AT:** Is access-token `jti` avoided as a blocker for legitimate multi-requests?
6. **Sender proof:** Does the AT have DPoP/mTLS binding if the threat model requires preventing raw-token replay?
7. **DPoP JOSE:** Are `typ=dpop+jwt` and asymmetric algorithm/public JWK signatures verified?
8. **DPoP request binding:** Are `htm/htu/ath` compared against the actual method/URI/raw AT?
9. **Key binding:** Does the DPoP proof key thumbprint match `cnf.jkt`?
10. **Time:** Are `iat` freshness and nonce challenges enforced per RFC 9449/profile?
11. **Unique `jti`:** Does every DPoP proof have a unique `jti`, rather than relying on timestamps alone?
12. **Atomic replay:** Does per-proof test-and-register use atomic write-if-absent?
13. **Cache scope:** Is anti-replay scoped to the proper key/issuer/resource context without mixing tenants?
14. **Cross-node:** Do all pods/regions share consistency guarantees or controlled routing?
15. **TTL:** Are replay entries kept long enough to cover the acceptance window plus skew/processing margin?
16. **Eviction:** Do capacity/quotas ensure keys are not evicted early?
17. **Fail closed:** Do cache/AS errors avoid automatically falling back to allow?
18. **DoS:** Are proof/token length, JSON nesting, signing workload, and cache insertion bounded?
19. **Raw tokens:** Are AT/RT/proof/cert/private keys kept out of logs, metrics, and traces?
20. **Refresh single-use:** Does RT rotation permit at most one successful consume?
21. **Family state:** Does the AS verify RT, family, grant, client, and sender binding prior to issuance?
22. **Atomic commit:** Are consumed RT0 and successor RT1 committed in one reliable transaction/CAS?
23. **Revocation race:** Is no RT successor issued after a family revoke commits?
24. **Client single-flight:** Do SPAs/BFFs avoid two tabs/pods issuing duplicate refreshes?
25. **Recovery:** Is there a strategy for lost refresh responses without retrying old RTs indefinitely?
26. **Risk policy:** Does reuse detection avoid assuming every concurrency error is an attacker?
27. **Code single-use:** Is authorization code consumption atomic with PKCE/redirect/client checks?
28. **OIDC transaction:** Do `state`/`nonce` bind the login request and response?
29. **Idempotency:** Do POST/payment retries have an operation idempotency key separate from DPoP `jti`?
30. **Unique storage:** Do idempotency records enforce unique constraints/atomic claims and payload fingerprints?
31. **Scope:** Is the idempotency key bound to the authenticated tenant/client/action?
32. **Downstream:** Do providers/queues also maintain idempotency/transaction contracts?
33. **Long-running:** Do WebSockets/SSE/jobs handle revocation/reauthorization?
34. **SLO:** Are AT revoke-to-deny, cache freshness, and per-region replay rejections measured?
35. **Client errors:** Are invalid token, replay, cache outage, and business conflict clearly distinguished?
36. **Tests:** Is the 110-case matrix tailored and run per profile across multiple nodes/regions?

## 35. Summary

**Concurrent requests with the same token do not equal a replay attack.** For OAuth 2.0 bearer access tokens, multiple parallel HTTP API requests are usually **permitted behavior**. A JWT `jti` is merely a token identifier per profile; it does not inherently force single-use semantics.

Protection depends on the credential:

- **Multi-use access token:** verify issuer/audience/expiry/scope/type and business permissions on **every request**; sender-constrain if bearer theft risk must be reduced.
- **DPoP-bound access token:** **the same AT** can be used across requests, but each request needs **an appropriate proof and a unique `jti`**. The replay cache must be **atomic**, have a TTL covering the acceptance window, provide appropriately scoped consistency, and fail closed when checks cannot be performed.
- **mTLS-bound access token:** multiple requests using the same AT with the proper client certificate can be valid; mTLS does not automatically make API operations idempotent.
- **Refresh token rotation:** each RT generation may be **successfully consumed at most once**, guarded by AS-side transactions/family locks/CAS. Concurrency or retries after lost responses can trigger reuse detection and must be handled per risk policy without opening bypasses.
- **Authorization codes and OIDC transactions:** allow single exchange or transaction binding per protocol, never multi-use like an AT.
- **Business operations:** payment retries with a new DPoP proof can still double-charge without **idempotency keys, atomic deduplication, and downstream coordination**.

A resilient system does not blindly "mark every seen token and block the rest." It **distinguishes the exact unit of trust**—token, proof, refresh generation, authorization transaction, and business command—and applies the right **validation, atomicity, revocation, caching, authorization, and observability**. That is how you prevent replays without breaking legitimate parallel requests.

## Standards and Further Reading

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** bearer access/refresh token usage, token endpoint, authorization code single-use, and `invalid_grant`.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** protected resource requests, bearer-token theft/replay, and error handling.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh-token rotation, sender-constraining, and replay protection.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof JWT `jti/htm/htu/iat/ath/nonce`, key binding, and replay detection.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate binding and client authentication.
- **RFC 7519 — JSON Web Token (JWT):** `jti/iss/aud/iat/exp` and claims validation.
- **RFC 8725 — JSON Web Token Best Current Practices:** algorithm/key/token-type confusion and validation BCP.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** computing public JWK thumbprints used in sender binding.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** authorization code binding with code verifier/challenge.
- **RFC 7662 — OAuth 2.0 Token Introspection:** resource-server token active status and caching/revocation.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation and idempotent handling.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT AT format/audience/type-specific validation.
- **OpenID Connect Core 1.0:** authorization transaction, `state/nonce`, ID token validation, and cross-token separation.
- **RFC 9110 — HTTP Semantics:** safe/idempotent methods and retries, distinct from business operation idempotency.
- **OWASP OAuth2 Cheat Sheet / REST Security Cheat Sheet / API Security Top 10:** access-token validation, sender binding, and replay/authorization risks.
