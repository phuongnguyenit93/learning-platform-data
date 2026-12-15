# Detecting anomalous reuse

A **Bearer token** grants authority to whoever holds it: if the token was validly issued, has not expired, and has the right audience/scope, the resource server normally cannot tell who *actually* sent the request from the token value alone. Thus a token stolen via XSS, logs, proxy misconfigurations, or compromised devices can be **replayed** to execute requests on behalf of the authorized subject.

However, **not every "token reuse" is an attack**. A Bearer access token is designed to be used across many requests during its lifetime. By contrast, **refresh token rotation** invalidates an old refresh token after a successful use; seeing the old value reappear is a notable signal of leakage, concurrency bugs, or retried requests. This lesson explains how to **detect anomalous reuse without mistaking normal behavior for intrusion**.

In the **Bearer security** chapter of the token security module, we connect the OAuth 2.0/OIDC trust model, JWT and opaque tokens, access/refresh tokens, scopes, audiences, storage, revocation, and theft/replay prevention. The focus is on **observable signals, detection algorithms, incident response upon suspicion, and testing**.

> **Core principle:** Reusing an **access token** does not by itself prove an attack; reusing a **rotated refresh token** is a security event requiring action. Every conclusion requires context, policy, and false-positive controls.

## 1. What is reuse? Distinguishing it from replay and token theft

- **Token reuse:** the same credential appears across multiple uses. For Bearer access tokens, this is normally **expected**; for an old refresh token invalidated after rotation, this can be anomalous.
- **Token replay:** a previously used credential or proof is resent in an unauthorized context, e.g., an attacker using a stolen access token or reusing a DPoP proof whose `jti` was already processed.
- **Token theft:** a credential is exposed to an unauthorized party. Observing reuse **does not always prove** theft; conversely, an attacker may use a token once or share the user's network/device.
- **Refresh token rotation:** the authorization server (AS) issues a new refresh token upon successful refresh and invalidates the old one, while tracking relationships across tokens within the same grant/token family.
- **Reuse detection:** identifying requests presenting disallowed tokens/proofs or behavioral patterns inconsistent with normal system operation.

| Credential | Normally used multiple times? | How should reuse signals be interpreted? |
| --- | --- | --- |
| **Bearer access token** | **Yes**, across many API requests while valid | Seeing the same token repeatedly is normal; only anomalous context warrants investigation |
| **JWT access token with `jti`** | Yes, unless profile specifies single-use | `jti` aids identification/correlation; **does not turn the token into a one-time token** |
| **Opaque access token** | Usually yes, per policy | AS/RS can track state and behavior if logging/introspection exists |
| **Rotated refresh token** | The **current** token normally exchanges successfully **once** | Re-presenting a spent token: suspected reuse, respond per policy |
| **Sender-constrained refresh token** | Design-dependent; may omit rotation | Key/certificate binding cuts the value of exposed token copies |
| **DPoP proof JWT** | **Must not** be accepted repeatedly within replay window | Proof `jti` must be checked for uniqueness with matching constraints |
| **OAuth authorization code** | No, codes exchange for tokens once | Re-exchanging a spent code must be rejected; may indicate bug or risk per context |
| **Session cookie** | Yes, across many HTTP requests | Repeated use is normal; session hijacking requires additional signals |

**Common confusion:** `access_token.jti` differs from `dpop_proof.jti`. Rejecting an access token simply because `jti` appeared on an earlier request will break nearly all applications. Meanwhile, replay protection for **DPoP proofs** requires detecting proof reuse within the validity window.

## 2. Trust model: who can observe which behavior?

A typical system has these components:

~~~mermaid
flowchart LR
    U["User"] --> C["Browser / Mobile / BFF"]
    C -->|"Access token"| GW["Gateway"]
    GW --> RS["Resource server / API"]
    C -->|"Refresh token"| AS["Authorization server"]
    AS --> ST["Token store / grant family"]
    GW --> OBS["Telemetry / detection"]
    RS --> OBS
    AS --> OBS
    OBS --> RESP["Risk policy / incident response"]
    RESP --> AS
    RESP --> RS
~~~

| Component | Reliable observations available | Limitations |
| --- | --- | --- |
| **Authorization server** | Past/active refresh tokens, token family, client/grant, refresh timing, old token reuse | Does not automatically see every API request if access tokens are verified offline |
| **Gateway/resource server** | Verified tokens, APIs, timestamps, session/request IDs, network and access token usage signals | Cannot automatically tell if a token was stolen when an attacker mimics the user |
| **Client/BFF** | Refresh concurrency, tabs, network retries, held token state | JavaScript clients can suffer XSS; cannot self-attest a clean environment |
| **Risk detection system** | Cross-event correlation by grant/client/user, velocity, devices, geography, behavior | Must manage false positives, privacy, and data retention |

No system can conclude "this is the rightful owner" solely from `Authorization: Bearer ...`. **Bearer semantics do not bind token possession to a device key**. Mechanisms for *sender-constrained tokens* like DPoP or mTLS add a possession-proof layer, while still requiring proper authentication/authorization.

## 3. Multi-use access tokens are standard behavior

Suppose a browser obtains a 15-minute access token for the API:

~~~http
GET /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <same-access-token>
~~~

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <same-access-token>
~~~

~~~http
POST /api/orders/123/notes HTTP/1.1
Host: api.example.com
Authorization: Bearer <same-access-token>
Content-Type: application/json

{"note":"verified"}
~~~

All three requests are valid if the token matches `iss`, `aud`, `exp`, scope, and the user has permission on the resources. **The AS is not expected to issue a fresh token per API call.**

### 3.1. `jti` is a token identifier, not a single-use nonce by default

The `jti` claim in JWT (RFC 7519) provides an issuer-defined unique identifier useful for auditing, event correlation, denylists, and usage pattern detection. However, **a JWT access token carrying `jti` is not automatically a one-time token**.

Illustrative payload example:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "jti": "at-4db3d2",
  "iat": 1800000000,
  "exp": 1800000900
}
~~~

The same `jti=at-4db3d2` across multiple requests **is not evidence of dangerous replay**. It merely identifies that the same token is in use. Only if the token appears concurrently across sharply divergent environments or unusual access patterns is there grounds to raise risk scores.

### 3.2. Why are stolen access tokens hard to detect?

A validly signed bearer access token remains accepted by the API if an attacker replays it from elsewhere **before `exp`**, unless revoked or blocked by extra controls. A valid JWT signature proves **the issuer minted the token**, not that **the current holder is the original client**.

Thus replay defense cannot rely on analytics alone. Combine:

- Short access token lifetimes, narrow scope/audience, resource ownership/tenant checks.
- HTTPS on every hop, protecting credentials across clients, proxies, and backends; keeping tokens out of URLs/logs.
- Considering DPoP/mTLS sender-constrained tokens where appropriate.
- Revocation/denylists, introspection, or session/grant checks for high-risk resources.

## 4. Refresh token rotation: a stronger reuse signal

In OAuth 2.0, **refresh tokens** are used by clients at the AS to obtain new access tokens. With **refresh token rotation**, on each successful refresh:

1. The client presents the current refresh token `RT-1`.
2. The AS validates the grant/client and checks `RT-1` state.
3. The AS invalidates `RT-1`, issues a new access token and refresh token `RT-2`, storing their relationship in the same **token family/grant**.
4. The client safely replaces `RT-1` with `RT-2`.
5. If `RT-1` reappears later, the AS knows a **rotated credential was used again** and responds.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization server
    participant DB as Token family store
    participant X as Attacker or failed retry
    C->>AS: refresh_token=RT-1
    AS->>DB: Is RT-1 ACTIVE?
    DB-->>AS: ACTIVE
    AS->>DB: RT-1=USED; issue RT-2=ACTIVE
    AS-->>C: AT-2 + RT-2
    X->>AS: refresh_token=RT-1 (already spent)
    AS->>DB: Check family/state
    DB-->>AS: RT-1=USED, RT-2=ACTIVE
    AS->>DB: Flag suspected reuse; revoke family per policy
    AS-->>X: invalid_grant (do not leak details)
    C->>AS: refresh_token=RT-2
    AS-->>C: Reject if family was revoked
~~~

**What cannot be inferred:** when `RT-1` is resent, the AS normally **cannot be certain** whether the request came from an attacker or the legitimate client (retry/concurrency race). Hence rotation-based replay detection is a **compromise signal**, not definitive proof of attacker identity.

Per OAuth 2.0 Security Best Current Practice (RFC 9700), **public clients** must have refresh token replay detection such as **sender-constrained refresh tokens or refresh token rotation** under applicable standard rules. Rotation requires the AS to store linkage across tokens in the same family to detect reuse.

### 4.1. Token families and states

Example:

~~~text
Grant/family F-7 for client invoice-app and user-42

RT-1  status=USED      successor=RT-2
RT-2  status=USED      successor=RT-3
RT-3  status=ACTIVE    successor=null

A request using RT-1 or RT-2:
  -> rotated token
  -> flag reuse signal
  -> per policy, revoke family F-7
  -> force re-authentication/re-authorization when needed
~~~

A token family should bind to **grant, client, subject/principal, device session where present, and AS policy**, rather than lumping all devices of a user into a single family unintentionally. Revoking a suspected compromised family should strip its ability to mint new tokens; **it need not revoke every session across all devices**.

### 4.2. Risks of non-rotating refresh tokens

If an AS issues endlessly reusable refresh tokens without sender binding, an attacker holding a copy can continuously fetch new access tokens **without generating an "old token reused" signal**. The system then relies far more heavily on telemetry, lifetimes, revocation, and sender constraints.

Never conflate `refresh_token` with `access_token` at APIs; refresh tokens go solely to the **token endpoint**, never to resource servers.

## 5. Reuse detection must handle concurrency and network failures

Multiple SPA tabs or BFF workers may notice an access token nearing expiry simultaneously. If all use `RT-1`:

~~~text
Tab A: refresh(RT-1) -> succeeds, receives RT-2
Tab B: refresh(RT-1) -> RT-1 already USED -> reuse signal
~~~

This can be a **benign race condition**, yet to the AS it looks identical to an attacker replaying an old token. If a client retries after a timeout when the response carrying newly minted `RT-2` was lost on the wire, `RT-1` can also be presented twice.

### 5.1. Reducing client-side races

- **Single-flight refresh:** one session/client runs only one refresh request at a time per grant; concurrent callers await the result and use the new token.
- **BFF/session backend:** centralize refresh server-side; avoid having multiple browser tabs directly juggle the same refresh token.
- **Atomic token updates:** persist the latest access/refresh token pair transactionally or using platform synchronization primitives.
- **Never retry token requests blindly:** when a refresh request drops mid-flight, do not endlessly resend the old token.
- **Do not share refresh tokens across distinct clients/devices** if the AS models one grant/family per device.

### 5.2. Reducing AS false positives without sacrificing protection

The AS can distinguish **detection** from **risk decisioning**, yet should never quietly accept old tokens and **mint multiple new refresh tokens** after rotation. Any grace period, if truly needed, must be carefully engineered to avoid giving holders of old tokens an open path.

A safe, clear approach is **rejecting spent tokens and revoking the family under an explicit policy**, accepting that occasional legitimate retries must re-authenticate. If token-endpoint retry/idempotency is desired, it must **bind requests to the exact client/sender and initial session**, have tight lifetimes, resist replay, and undergo dedicated threat modeling — never simply "allow `RT-1` for 30 more seconds."

**State the trade-off explicitly:** sensitive detection can increase re-logins; permissive reuse lets attackers maintain sessions.

## 6. Designing token families and atomic rotation

The AS must guarantee **two concurrent refresh requests cannot both succeed using the same old token**. Database row locks, compare-and-swap (CAS), or equivalent transactions/constraints are common approaches.

Illustrative schema:

~~~sql
-- Conceptual example; column names and types depend on the RDBMS.
CREATE TABLE refresh_grants (
    family_id        VARCHAR(100) PRIMARY KEY,
    client_id        VARCHAR(200) NOT NULL,
    subject_id       VARCHAR(200),
    status           VARCHAR(20) NOT NULL,  -- ACTIVE / REVOKED
    created_at       TIMESTAMP NOT NULL,
    revoked_at       TIMESTAMP
);

CREATE TABLE refresh_tokens (
    token_fingerprint VARCHAR(128) PRIMARY KEY,
    family_id         VARCHAR(100) NOT NULL
        REFERENCES refresh_grants(family_id),
    status            VARCHAR(20) NOT NULL,  -- ACTIVE / USED / REVOKED
    issued_at         TIMESTAMP NOT NULL,
    expires_at        TIMESTAMP NOT NULL,
    successor_fp      VARCHAR(128)
);
~~~

**You do not need to store plaintext refresh tokens in the database** if the AS can look them up by secure fingerprint/hash. Token values should be generated with a CSPRNG with sufficient entropy, e.g., 256 bits, and handled as secrets. Fingerprints can be HMAC-SHA-256 using a dedicated protected monitoring key to limit identifier leaks/guessing via logs or storage.

### 6.1. Serialized rotation transaction

The pseudo-SQL below clarifies security invariants, not a verbatim runnable stored procedure:

~~~sql
-- 1) Look up family_id from the fingerprint of the presented refresh token.
--    If token is unknown: reject; cannot infer a family to revoke.
SELECT family_id
FROM refresh_tokens
WHERE token_fingerprint = :presented_fp;

BEGIN;

-- 2) Lock the family first to serialize all rotations within the same grant.
SELECT status, client_id, subject_id
FROM refresh_grants
WHERE family_id = :family_id
FOR UPDATE;

-- 3) Re-read the token inside the transaction.
SELECT status, expires_at
FROM refresh_tokens
WHERE token_fingerprint = :presented_fp
  AND family_id = :family_id
FOR UPDATE;

-- 4) If family is not ACTIVE: reject.
--    If token is USED/REVOKED: record reuse event,
--    set family = REVOKED (per policy), COMMIT, then reject.
--    If token is expired or client/grant invalid: reject.

-- 5) If token is ACTIVE and all checks pass:
UPDATE refresh_tokens
SET status = 'USED', successor_fp = :new_fp
WHERE token_fingerprint = :presented_fp
  AND status = 'ACTIVE';

INSERT INTO refresh_tokens(
    token_fingerprint, family_id, status, issued_at, expires_at
) VALUES (
    :new_fp, :family_id, 'ACTIVE', :now, :new_expiry
);

-- 6) Write minimal audit, COMMIT, then return access token
--    and new refresh token matching the committed rotation.
COMMIT;
~~~

Real systems must assert **UPDATE row count equals 1**, unique constraints, and rollback behavior; never continue if state mutated unexpectedly. Concurrent requests must pass through the **same transaction boundary**, even across multiple AS instances.

**Important transaction note:** if reuse is detected and the family must be revoked, **commit the revocation/audit state before returning an error**. In Spring `@Transactional`, throwing an unchecked exception right after updating the DB can **roll back** the revocation. One pattern is returning a business result `REUSE_DETECTED` from the transaction, then mapping it to `invalid_grant` at the HTTP layer **after commit**, or using explicit transaction/exception rules.

### 6.2. Java example illustrating the security flow

Java/Spring-style example using application-defined interfaces to spotlight invariants; this is a **design pattern**, not a full authorization server:

~~~java
enum RotationStatus {
    SUCCESS, INVALID_GRANT, REUSE_DETECTED
}

record RotationResult(
    RotationStatus status,
    String accessToken,
    String refreshToken
) {
    static RotationResult invalid() {
        return new RotationResult(
            RotationStatus.INVALID_GRANT, null, null);
    }
    static RotationResult reuse() {
        return new RotationResult(
            RotationStatus.REUSE_DETECTED, null, null);
    }
}

// Service pseudocode: TokenStore must enforce transactions and row locks
// across instances; TokenFactory uses CSPRNG + appropriate policy.
@Transactional
public RotationResult rotate(String presentedToken, String clientId) {
    String fingerprint = tokenFingerprinter.hmac(presentedToken);
    TokenRecord snapshot = tokenStore.findByFingerprint(fingerprint);
    if (snapshot == null) {
        return RotationResult.invalid();
    }

    TokenFamily family =
        tokenStore.lockFamilyForUpdate(snapshot.familyId());
    TokenRecord current =
        tokenStore.lockTokenForUpdate(fingerprint);

    if (!family.isActive() || !family.clientId().equals(clientId)) {
        return RotationResult.invalid();
    }

    if (current.isUsedOrRevoked()) {
        tokenStore.revokeFamily(family.id());
        audit.recordReuse(family.id(), clientId); // do not log token
        return RotationResult.reuse(); // COMMIT when method returns
    }

    if (!current.isActive() || current.isExpired(clock.instant())) {
        return RotationResult.invalid();
    }

    // Verify additional client auth/binding, grant, scope, policy...
    String nextRefresh = tokenFactory.createSecureRefreshToken();
    String nextFingerprint = tokenFingerprinter.hmac(nextRefresh);

    tokenStore.markUsed(current, nextFingerprint);
    tokenStore.insertActive(family.id(), nextFingerprint);
    String nextAccess = tokenFactory.issueApprovedAccessToken(family);
    return new RotationResult(
        RotationStatus.SUCCESS, nextAccess, nextRefresh);
}
~~~

This is Java pseudocode, not a standalone compilable class: `TokenStore`, `TokenFactory`, `audit`, `clock`, and OAuth client checks are illustrative components. Return the new token to the client only after the transaction commits; apps must handle commit failures without **emitting orphaned tokens**. When a response drops after commit, **the old token remains USED**.

At the HTTP boundary:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
~~~

Per OAuth 2.0, invalid or revoked refresh tokens are typically rejected with `invalid_grant`. **Do not reveal to callers** which exact token in the family remains active or whether an attacker triggered an alert.

## 7. Detecting access-token replay via risk signals

For Bearer access tokens, there is no "use-once-per-token" invariant. Combine signals grouped by **the same token/grant/principal** or session, per policy:

| Signal | Detection value | False-positive risk |
| --- | --- | --- |
| Same token from **two sharply different ASNs/networks** within a short time | May indicate a copied token | VPNs, corporate proxies, mobile networks, failovers |
| Two geographic locations with implausible travel distance | Suggests multi-location token use | Geo-IP inaccuracy, VPNs, roaming, CDNs |
| Token used concurrently across multiple device fingerprints | May indicate credential cloning | Unstable fingerprints; browser updates |
| Same token suddenly calling high-risk endpoints | Suggests off-profile behavior | User performing a rare legitimate action |
| Sharp spike in request volume or unusual API breadth | Suggests abuse/automation | Batch jobs, app sync, network retries |
| Token used after recorded logout/revocation | Signals stale credential usage | Caches, sync lag, or client failing to purge token |
| Scope/audience mismatched to API | Request may be probing wrong resources | Misconfigured client/AS; must reject regardless of cause |
| Same rotated refresh token resent | **Strong signal** per state machine | Concurrency races and lost-response retries |

**IP address, User-Agent, and device fingerprints are only signals**, not cryptographic proof of the token holder. Many users share NATs, single users roam across IPs, and reverse proxies aggregate addresses; never revoke all sessions solely on IP changes.

### 7.1. Classifying signals by confidence level

- **Hard / protocol-defined:** `USED` refresh token presented again; DPoP proof `jti` already seen in window; sender-binding mismatch; invalid `aud`/`iss`/signature.
- **Medium / technical context:** same access token appearing from two independent client sessions within seconds, sudden endpoint category shift, mismatch against registered device session.
- **Soft / statistical:** geo-IP "impossible travel," User-Agent shifts, request volume spikes. Easily influenced by proxies, VPNs, app updates, and valid workflows.

A model can score risk:

~~~text
risk = signal(refresh_reuse)        [very high]
     + signal(proof_replay)         [very high]
     + signal(device_divergence)    [medium]
     + signal(geo_anomaly)          [low / medium]
     + signal(unusual_privileged)   [medium]

Weights/thresholds are tuned solely by the organization using operational data,
not standard values of OAuth 2.0 or OIDC.
~~~

Do not mechanically double-count signals sharing a single root cause (e.g., IP shift and geo-IP shift from one event). For sensitive accounts, design **fail-closed policies on high-risk actions** while avoiding mass false lockouts from noisy signals.

## 8. Safe telemetry: observing without exposing tokens

Correlating "the same token" requires a **correlation identifier**, yet **raw tokens must never enter logs, metrics, tracing, or analytics**.

A normalized event might contain:

~~~json
{
  "event_type": "access_token_observed",
  "observed_at": "2026-11-23T02:10:00Z",
  "token_fingerprint": "hmac-sha256:truncated-for-display",
  "issuer_id": "auth-primary",
  "audience_id": "orders-api",
  "principal_ref": "internal-user-ref",
  "client_id": "orders-web",
  "request_id": "req-abc",
  "route_group": "orders.read",
  "network_risk_bucket": "new-asn",
  "decision": "allow"
}
~~~

These values are **illustrative**, not operational data. Instead of scattering raw IPs, user agents, and locations everywhere, use protected risk buckets/identifiers and matching retention policies.

### 8.1. Using HMAC to compute fingerprints

When correlating the same token across requests is required, the AS/gateway can compute:

\[
\mathrm{fingerprint} = \operatorname{HMAC}_{K_\mathrm{audit}}
  (\mathrm{raw\ token})
\]

Key `K_audit` must be separate from JWT signing keys, client secrets, and data encryption keys; stored in a secret manager, access-restricted, and scheduled for rotation. Fingerprints need enough length to avoid collisions and optional system/environment namespacing. Never use `hashCode()`, Base64 of the token, or a few dozen raw token characters as "anonymization."

For opaque tokens or JWTs containing `jti`, still consider **not logging `jti`/subject directly** where cross-system user linkability poses privacy risks. Hash/HMAC identifiers can also constitute *pseudonymous* personal data, not automatically full anonymization.

### 8.2. Log at the gateway or resource server?

Avoid logging Bearer tokens across multiple tiers. Pick one trusted point to verify/identify tokens and emit **minimal events**. If downstream services need tracing, use correlation IDs or protected assertions instead of turning credentials into log labels. Control telemetry access, retention, and storage encryption, and keep tokens out of exception stacks, tracing spans, URLs, and crash dumps.

## 9. DPoP: proof replay detection and key-bound tokens

**Demonstrating Proof-of-Possession (DPoP, RFC 9449)** mitigates using copied Bearer access tokens from another location. The client owns a private key and signs a **DPoP proof JWT** per request; the access token is **bound to the matching public key**, typically via `cnf.jkt`.

Example using a DPoP-bound token:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: DPoP <access-token>
DPoP: <signed-proof-jwt>
~~~

The resource server must run **layered checks**, not merely check the proof's JWS:

1. Verify the access token's issuer, audience, timestamps, scope, and token type per profile.
2. Confirm the access token is **DPoP-bound**, verifying the DPoP proof's public key thumbprint matches `cnf.jkt` or trusted binding metadata.
3. Verify the DPoP proof signature with the public key declared inside the proof per spec; **never** allow `alg=none` or symmetric MAC algorithms.
4. Check `htm` (HTTP method) and `htu` (target URI per canonical rules) match the request.
5. Check proof `iat` falls within the allowed window and **proof `jti` has not been used** within the replay window; enforce nonces if required by the server.
6. When the proof accompanies an access token, verify `ath`: does the hash of the presented access token match the proof?

Illustrative **DPoP proof payload example**:

~~~json
{
  "htm": "GET",
  "htu": "https://api.example.com/api/orders",
  "iat": 1800000000,
  "jti": "unique-proof-id-8842",
  "ath": "<base64url-sha256-of-access-token>"
}
~~~

Unlike access tokens:

- **Access tokens** typically span many requests and may retain the same `jti`.
- **DPoP proofs** must be generated **per request**, with `jti` satisfying uniqueness requirements; replaying an old proof must be caught.

### 9.1. Replay cache for DPoP proofs

The replay cache can key on a combination of **DPoP key thumbprint, proof `jti`, and context/time**, retained long enough to cover `iat`/nonce acceptance windows. Writes must be **atomic** across instances, e.g., `SET key value NX EX ttl` in Redis; if the key already exists, reject the proof.

~~~text
Fresh proof:
  atomically insert proof-key if absent -> accept if all other checks pass

Repeated proof:
  proof-key already present -> reject

Expired-window proof:
  reject because iat is too old, independent of cache eviction
~~~

**Never simply evict cache entries early:** if a proof would still be considered fresh after the record's TTL expires, an attacker can replay it. Design cache TTLs around leeway, server count, clocks, and DPoP nonce policy. Redis/cache failures must never silently degrade to "allow all proofs" on high-risk endpoints.

### 9.2. Limitations of DPoP

DPoP strongly defends against someone stealing **only a token copy**, yet **is not immune** to XSS controlling JavaScript when the private key can be invoked at runtime, or malware stealing both token and key. DPoP also requires consistent AS/RS/client support; you cannot just slap a DPoP header onto an arbitrary Bearer token and call it bound.

## 10. mTLS and sender-constrained tokens

OAuth 2.0 mTLS (RFC 8705) binds access tokens to a **client certificate**. The access token or introspection metadata carries *confirmation* info such as certificate thumbprint `cnf["x5t#S256"]`; the resource server checks that the TLS certificate presented matches the token.

Comparison:

| Mechanism | Primary replay guard | What state is needed? |
| --- | --- | --- |
| Plain Bearer access token | Relies mainly on leak prevention, lifetime/revocation, anomaly detection | Can be stateless for JWT; extra telemetry |
| Refresh token rotation | Reuse signal on **already-spent** tokens | Tracks token family/used status |
| DPoP | Key-bound access token + per-request proof, `jti` replay protection | Replay cache or equivalent replay defense |
| mTLS-bound access token | Token bound to TLS client certificate/key | TLS infrastructure and trusted certificate binding data |

**mTLS token binding is not the same as mTLS client authentication at the token endpoint**, though ecosystems often use both. The resource server must verify the proper sender constraint rather than seeing `client_id` and assuming device authentication occurred.

## 11. Detecting reuse in JWT and opaque tokens

### 11.1. JWT access tokens: self-contained and often verified offline

JWTs can carry `iss`, `sub`, `aud`, `scope`, `exp`, `jti`. The RS verifies signature, algorithm, issuer, audience, expiry, and policy **without calling the AS on every request**. This helps performance, but:

- Immediate revocation is hard to learn via purely offline checks.
- The AS does not observe every access token usage without RS/gateway telemetry.
- Reuse detection relies on correlation and risk signals, not rejecting repeated `jti` values.

For sensitive actions, apply short lifetimes, denylists/token versions, current session/grant checks, or introspection/centralized authorization per policy.

### 11.2. Opaque access tokens: centralized state lookup capability

With opaque tokens, the RS can introspect:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>
~~~

Example response:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "orders-api",
  "client_id": "orders-web",
  "scope": "orders.read",
  "exp": 1800000900
}
~~~

The RS must treat introspection as an authoritative source per contract, authenticate/secure the connection, and still verify audience, scope, and resource permissions. **Opaque tokens do not prevent replay on their own**: anyone holding a valid copy can send requests unless sender constraints and other controls exist.

Caching introspection introduces revocation detection lag; TTLs must reflect risk and token state. Never equate "opaque" with "instant revocation" when caches are long.

## 12. Risk-proportional response

Not every signal warrants locking an entire account immediately. Suggested matrix:

| Detection | Confidence | Suggested response |
| --- | --- | --- |
| Access token reused by same client/device | Normal | No alert |
| User IP shifts within same session/habits | Low | Monitor, combine with other signals |
| Same token used concurrently across networks with sensitive calls | Medium–high | Alert, step-up, restrict operations, optionally revoke related token/session |
| Rotated refresh token resent | High for old token reuse | Reject, flag grant/family as suspected compromise; revoke family per policy, force re-login |
| DPoP proof `jti` replayed | High per protocol rules | Reject proof/request; rate limit and investigate |
| Sender constraint mismatch | High | Reject token and track incident |
| Wrong issuer, signature, or audience | Invalid token | Reject; grant no authority/resource reads |
| Token used after revocation | Context-dependent yet notable | Reject; check cache/propagation lag and theft signs |

A full incident response may include:

1. **Block invalid actions immediately at verification**, returning generic protocol-compliant errors.
2. **Scope revocation** to the grant/token family, device, client, or account based on evidence and risk.
3. **Revoke the refresh token family** upon rotation reuse per policy, and consider invalidating issued access tokens if immediate response is needed.
4. **Force reauthentication/step-up** at the OP for subsequent operations or suspected sessions.
5. **Protect the account and recovery factors**, inspecting sessions, client credentials, devices, and security logs if compromise indicators appear.
6. **Notify users/admins** with measured information, avoiding leaking tokens/attacker details, and provide a recovery flow.
7. **Investigate root cause** such as XSS, log leaks, backend retries, or client concurrency, and improve preventive controls.

### 12.1. Revoking a refresh family may not immediately revoke access tokens

If the AS revokes `RT-2`, clients/attackers can no longer refresh within that family, yet **already-issued JWT access tokens can remain valid until `exp`** if APIs validate offline. Rapid containment requires extra controls: token/session/grant denylists, introspection, short token lifetimes, or revocation-state policy checks. Factor in cache lag and downstream APIs.

### 12.2. Step-up does not eliminate stolen tokens

Prompting the user for passkey/MFA lowers risk for future actions, yet **does not erase a stolen bearer token**. Invalidate suspected credentials and patch the source leak. For critical transactions, add transaction binding, object-level authorization, and idempotency/anti-replay controls.

## 13. Example time-window anomaly detector design

Suppose telemetry is normalized using HMAC fingerprints for access tokens without recording raw tokens. Over a 5-minute window, the system tracks:

~~~text
token_fp        = fp-abc
unique_ASN      = 3
unique_sessions = 2
request_count   = 420
privileged_ops  = 7
recent_revoke   = false

Heuristic:
  - high unique_ASN => one signal
  - multiple sessions using same token => investigate
  - spike in privileged_ops => raise priority
  - request_count alone => insufficient to conclude
~~~

These numbers are **illustrative**, not universal safety thresholds. In enterprises with centralized VPNs, a valid token may traverse multiple POPs/ASNs; in mobile apps, rapid IP switches are normal.

### 13.1. Defining event-time and privacy

Detector design requires:

- **Event time**: actual request timestamp, never confusing delayed log-ingestion time.
- **Deduplication**: avoid double-counting events caused by log pipeline retries.
- **Correlation keys**: token fingerprint, grant family, issuer, client, user/session as legally and operationally appropriate.
- **Windows/TTL**: never retain fingerprints/IPs longer than operational need, avoiding unbounded tracking stores.
- **Environment isolation**: never mix dev/staging/prod or distinct issuer trust domains.
- **Explainability**: alerts must record which signals triggered the decision so operators can investigate false positives.

### 13.2. Inline blocking vs. offline detection

- **Inline checks** are mandatory for deterministic protocol rules: `USED` refresh token status, seen DPoP proof, sender-binding mismatch, invalid signature/issuer/audience/expiry.
- **Near-real-time detection** helps shrink attacker dwell time: same bearer token across anomalous devices/networks, bursts of sensitive privileges.
- **Offline analytics** suit trend analysis and policy tuning, never replacing inline enforcement.

If event analytics fails, the API **must never bypass token validation or object authorization**. For protocol-mandated replay checks (such as proof `jti`), fail-open/fail-closed rules must be explicit and lean fail-closed on sensitive operations.

## 14. Common implementation errors

### 14.1. Rejecting every request carrying the same access-token `jti`

**Wrong:** normal Bearer access tokens are multi-use. Treating the same `jti` as replay on the second request causes widespread outages.

**Right:** evaluate access token validity and permissions on every call, paired with contextual anomaly detection; enforce **one-time semantics** only where a specific protocol/token type requires it.

### 14.2. Accepting old refresh tokens during an overly permissive "grace period"

**Wrong:** after RT rotation, letting the server issue multiple new tokens from the spent RT for 60 seconds, giving an attacker who stole the old RT an opening.

**Right:** keep rotation single-use, handle retries through securely bound mechanisms or require reauthentication when prior responses are lost; any grace policy needs explicit threat analysis.

### 14.3. Deciding a token was stolen solely by comparing IPs

**Wrong:** IP addresses shift due to NAT, roaming, and VPNs. Never treat IP as cryptographic sender ownership.

**Right:** combine issuer, client/session, token family, behavior, and DPoP/mTLS where present; apply step-up or alerts proportionally to risk.

### 14.4. Logging raw Bearer tokens to spot duplicates

**Wrong:** logs, tracing, and metrics turn into stealable credential stores, prolonging exposure.

**Right:** fingerprint via HMAC and emit minimal events, protecting audit keys and retention.

### 14.5. Caching introspection results for too long

**Wrong:** revoked tokens still report cached `active=true`, or newly active tokens stay cached as `false`.

**Right:** risk-appropriate TTLs, invalidation, authenticated introspection, and RS scope/audience checks.

### 14.6. Having DPoP proofs without checking `ath`/`jti`

**Wrong:** proof signatures verify, yet proofs can be replayed or are not bound to the presented access token.

**Right:** verify public-key binding, method/URL, `iat`, `jti`, `ath`, and nonce where applicable; use an atomic replay cache over an appropriate window.

### 14.7. Revoking a family but rolling back the transaction

**Wrong:** code marks `REVOKED` then throws an exception causing automatic transaction rollback, leaving tokens active.

**Right:** commit revocation/audit decisions before returning `invalid_grant`, backed by integration tests verifying transaction commits on reuse.

### 14.8. Revoking only the refresh token and ignoring active access tokens

**Wrong:** leaves active access tokens usable by attackers until `exp`.

**Right:** choose an appropriate access-token invalidation policy based on revocation capability, resource sensitivity, and issued tokens.

## 15. Mandatory test suite

| Test case | Expected result |
| --- | --- |
| Same access token issues multiple valid `GET`s | **Not** flagged as replay merely for reuse |
| JWT access token repeats `jti` across two valid requests | Still permitted if token and policy are valid |
| Access token across two ASNs from valid VPN | Risk signal; avoid unfounded automatic lockouts |
| JWT with bad signature/issuer/audience/expired | Rejected before authorization |
| Valid scope, resource owned by another user/tenant | Object authorization denies |
| `RT-1` used once successfully | `RT-1=USED`, `RT-2=ACTIVE` |
| `RT-1` reused after rotation | Rejected, reuse event logged, family revoked per policy |
| Two concurrent refresh calls using `RT-1` | At most one succeeds, never creating two active successors |
| Network timeout after successful refresh, response lost | Does not accidentally mint extra RTs from old token; clear recovery path |
| `RT-2` used after family revocation | Rejected |
| Unknown token fingerprint/family | Rejected, never revokes another family by mistake |
| Token used with wrong client/grant or expired | Rejected |
| Reuse branch writes `REVOKED` then returns HTTP error | Revocation transaction genuinely **commits** |
| Refresh token leaked in logs/callbacks | No raw credentials appear in telemetry |
| DPoP proof reuses same `jti` within window | Replayed proof request rejected |
| DPoP proof `ath` mismatches access token | Rejected |
| DPoP key thumbprint mismatches `cnf.jkt` | Rejected |
| DPoP-bound access token sent as plain Bearer token | Rejected per sender-binding policy |
| Distributed replay cache race | At most one proof accepted under one-time semantics |
| Refresh family revoked while JWT access token unexpired | Tests access-token invalidation path per system policy |
| Detector/telemetry offline | Token validation and resource authorization continue safely |
| User changes network/device legitimately | False-positive handling exists without leaking other data |

### 15.1. Time-controlled testing

Use `Clock` or virtual time to verify:

- Access tokens before/after `exp`, refresh token expiration, and family status.
- DPoP `iat`/`jti` replay windows and cache TTLs.
- Reuse right after rotation, after network timeouts, or across concurrent workers.
- Introspection caches after revocation and update lag across gateways, AS, and RS.

In security tests, mocking `Authentication` checks only app permissions; add integration tests exercising real token decoders/introspection, locks/timing/replay stores to prove controls work.

## 16. Practical scenarios

**Scenario A — User calls API 30 times with one access token.** A mobile app syncs transaction history using the same Bearer token for 30 requests in 2 minutes.

**Analysis:** Completely normal behavior. The API validates token/permissions per request; never reject due to repeated `jti`.

**Scenario B — An old refresh token reappears.** The backend just rotated `RT-4` to `RT-5`, yet a request arrives using `RT-4`.

**Analysis:** The AS must reject, record a reuse signal, and enforce family policy. Cause could be an attacker or retry/race; clients need single-flight refresh, AS needs atomic rotation, and users may have to log in again.

**Scenario C — JWT accessed from two countries within seconds.** One access token appears from IPs far apart.

**Analysis:** Worth alerting, though geo-IP is imprecise. Correlate devices, sessions, behavior, and sensitive endpoints; step-up/revoke tokens when actual risk is high.

**Scenario D — Attacker steals access token without DPoP key.** Token leaked into a monitoring service's logs.

**Analysis:** If truly DPoP-bound and the API enforces proof/binding fully, the isolated access token copy cannot call APIs. Still remediate the leak source, review claim privacy, and ensure no Bearer fallback exists.

**Scenario E — Token family revoked, yet API keeps working.** The AS revoked the refresh grant after reuse, while issued JWT access tokens remain accepted by the API.

**Analysis:** Consequence of offline-verified JWT access tokens lacking denylists/versions/lookups. Decide acceptable revocation lag; for sensitive operations, add timely invalidation mechanisms.

## 17. Design and operations checklist

1. **Define reuse clearly by token type:** access tokens are multi-use; rotated refresh tokens and DPoP proofs have distinct one-time rules.
2. **Enforce trust bindings:** verify JWT signature/algorithm, issuer, audience, `exp`, `nbf`, token type; or introspection for opaque tokens.
3. **Design refresh grants/token families:** high-entropy random tokens, securely stored fingerprints, `ACTIVE/USED/REVOKED` states, successors, and revocation paths.
4. **Guarantee atomic rotation:** locks/CAS, unique constraints, never two active successors, commit revocation state before returning errors.
5. **Minimize benign races:** client single-flight, BFF, multi-tab sync, and non-replaying timeout policies.
6. **Observe access-token anomalies:** safe correlation, distinguish hard vs. soft signals; weigh VPN/NAT/roaming before broad revocation.
7. **Restrict telemetry:** never log tokens/secrets; HMAC fingerprints, retention, audit access control, and PII protection.
8. **Consider sender-constrained tokens:** DPoP or mTLS when required by the risk model; verify key binding and proof replay fully.
9. **Respond proportionally to incident scope:** revoke affected families/sessions/tokens, check issued access tokens, force reauthentication when needed.
10. **Protect token-issuance endpoints:** TLS, client authentication per client type, grants, scopes, rate limiting, and non-leaking errors.
11. **Preserve API authorization:** scope, tenant, resource ownership, and transaction binding are never skipped.
12. **Negative and concurrency testing:** RT replay, DPoP proofs, unknown families, lost responses, rollbacks, races, and cache expiration.

## 18. References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token semantics and leaked/stolen token risks.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, sender-constrained refresh tokens, replay detection, and OAuth security controls.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, `jti`, `htm`, `htu`, `iat`, `ath`, `cnf.jkt`, and anti-replay.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS, certificate-bound access tokens, and `cnf`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` status, metadata, and opaque token introspection.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `jti`, `exp`, `iss`, `aud` claims and JWT lifecycle.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and resource server type/audience verification.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, `invalid_grant` responses, and authorization server roles.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): never skip object authorization when tokens are valid.

**Remember:** **Reuse detection must reflect each credential's semantics.** Bearer access tokens are legitimately reused across requests, requiring contextual signals to catch anomalies. Refresh token rotation leaves a clear trail when old tokens reappear, yet must handle transactions/concurrency and false positives; DPoP proofs carry their own `jti` anti-replay rules. Detection is effective only alongside **properly scoped revocation, token protection, issuer/audience/scope validation, and resource-server authorization**.
