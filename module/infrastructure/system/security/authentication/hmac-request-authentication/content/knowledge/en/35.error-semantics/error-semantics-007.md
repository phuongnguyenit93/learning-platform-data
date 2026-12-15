# Reused Nonce: Anti-Replay Error Semantics in HMAC Authentication

## 1. When the HMAC Is Valid, Yet the Request Is Invalid

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client uses a **shared secret** to compute an HMAC signature over a **canonical request** consisting of the HTTP method, URI, selected headers, and/or body digest per contract. The server verifies using the exact secret registered for the key ID, checks credential state, timestamp, and nonce, and only then runs authorization.

An HMAC signature answers “was this request created by a party holding the secret, and are the signed fields intact?”. It does **not** answer “has this request already been processed?”. Anyone holding a copy of a validly signed request can replay it throughout the signature's validity window.

A **nonce** (*number used once*) is a single-use identifier signed alongside the timestamp and critical fields. The server records the nonce atomically. When a subsequent request reuses a nonce within the same scope, the system concludes **reused nonce** and rejects it before executing business logic.

Example:

~~~http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-k4
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 90f03696-0b90-4cb1-9240-52cf53cc81bb
X-Signature: <base64-hmac-sha256>

{"paymentId":"pay-101","amount":250000}
~~~

The signature here is an illustrative placeholder. The first submission can succeed if HMAC, timestamp, nonce, permissions, and payload are valid. If **the exact same request** is re-sent, the HMAC signature remains valid, but the nonce is already claimed and the subsequent request must be rejected.

**Invariant to protect:** within the published replay key scope, each nonce admits at most **one successful claim** while the signature remains valid, even when multiple gateways/instances process requests concurrently.

## 2. Distinguishing Reused Nonce, Authenticated Request, and Business Committed

“Reused nonce” means: **the replay store recorded that the nonce was already claimed** inside the protection window. It does **not** guarantee that business logic committed or that the client received a response.

| Event | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Valid HMAC | Sender knows the secret for the credential/key ID | Request has never been sent before |
| Timestamp in window | Request is fresh per time contract | No duplicate copy of the request exists |
| First-time nonce claim | No prior valid claim exists in scope | Business transaction succeeded |
| Principal authenticated | Identity confirmed | Permitted across all tenants/resources |
| Authorization allowed | Action/target allowed by policy | Transaction committed |
| Business transaction committed | Specific side effect persisted for the transaction | Client definitely received the response |

For example, a gateway receives a valid HMAC, claims nonce N1, and forwards to the service. The service writes to the DB, but the HTTP response drops on the network. The client does not know the outcome. Re-sending N1 is rejected as **replay**, even though the first transaction succeeded.

Conversely, suppose the gateway claimed N1 and the backend errored out before writing to the DB. N1 is still consumed, even though the transaction did **not** succeed. Therefore, never use the nonce store to infer payment or order outcomes.

### Replay Store States

| Outcome | Meaning | Safe Behavior |
| --- | --- | --- |
| `FIRST_USE` | New nonce key recorded successfully | May proceed after remaining checks |
| `ALREADY_USED` | Nonce key already exists | Reject replay |
| `OUT_OF_WINDOW` | Timestamp expired or too far ahead | Reject before business logic |
| `MALFORMED` | Missing, duplicate, oversized, or malformed nonce/header | Reject request |
| `UNKNOWN` / `UNAVAILABLE` | Cannot tell if claim succeeded due to store error/timeout | **Fail closed**, never treat as fresh nonce |

There is no “temporarily allow while Redis is down” mode in a system claiming replay protection.

## 3. Nonce and Timestamp Must Be Signed in the Canonical Request

An illustrative `HMAC-REQUEST-V1` contract might construct the following UTF-8 string using `LF` delimiters with no trailing `LF`:

~~~text
HMAC-REQUEST-V1
POST
/api/payments
application/json
partner-a
partner-a-k4
2026-11-28T04:00:00Z
90f03696-0b90-4cb1-9240-52cf53cc81bb
<sha256-hex-of-raw-body-bytes>
~~~

The string above is a **structural example**, not a real digest/HMAC vector. The contract must lock down URI/query handling, duplicate headers, percent-encoding, newlines, charset, empty bodies, key names, and version.

With the nonce included in canonical bytes:

- Outsider alters `X-Nonce` after client signs → HMAC signature must fail.
- Outsider alters `X-Timestamp` after signing → signature must fail.
- Exact request copied verbatim → HMAC remains valid, yet replay store must reject.
- **The client itself** signs a new request with its secret using the same nonce → HMAC may verify, yet the replay guard must reject if scope requires unique nonces.

If nonce/timestamp are **omitted from signed content**, an attacker can swap them without breaking the signature. Adding Redis cannot fix a broken protocol.

### Timestamp, Nonce, Request ID, and Idempotency Key Are Four Distinct Concepts

- **Timestamp:** limits how long a signed request remains eligible for evaluation.
- **Nonce:** identifies a single transmission attempt to detect reuse of HMAC proof.
- **Request ID / correlation ID:** supports tracing; need not be signed or globally unique.
- **Idempotency key:** identifies **one business intent**, allowing safe retries when an earlier result is unknown; maintains its own lifecycle and data store.

One idempotency key may stay constant across multiple attempts carrying **fresh nonces**. Never use a nonce as an idempotency key or treat a consumed nonce as proof that business work committed.

## 4. Ordering Authentication, Nonce Claim, and Authorization

Recommended pipeline:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Enforce size limits, parse method/URI/headers/body"]
    B --> C{"Timestamp/nonce valid format and window?"}
    C -->|No| Z["Reject authentication"]
    C -->|Yes| D["Look up exact credential and check ACTIVE/client enabled"]
    D --> E{"Canonical request + HMAC valid?"}
    E -->|No| Z
    E -->|Yes| F["Atomic claim (credentialId, nonce)"]
    F -->|ALREADY_USED| R["Replay: reject authentication"]
    F -->|UNKNOWN| U["Fail closed: dependency unavailable"]
    F -->|FIRST_USE| G["Create trusted principal"]
    G --> H{"Authorized for tenant/action/resource?"}
    H -->|No| Y["403 / 404 per policy"]
    H -->|Yes| I["Controller and business logic"]
~~~

**Mandatory rule:** **claim the nonce only after the HMAC is verified valid**. Recording it before proving the sender possesses the secret lets outsiders who observe or guess a valid request's nonce submit forged requests to “consume” that nonce (*nonce poisoning*). Rejecting malformed inputs or out-of-window timestamps can happen early to save resources, yet **never record replay entries** from unverified signatures.

In the diagram's policy, a request with a valid HMAC that **lacks tenant permissions** still claims the nonce before authorization denies it. Resending that identical request will also be rejected. That is valid behavior when documented in the design. Never let business logic execute **before** the nonce claim succeeds.

### Race Condition: Two Simultaneous Requests

~~~mermaid
sequenceDiagram
    participant A as Gateway A
    participant B as Gateway B
    participant S as Shared Replay Store
    participant P as Payment Service
    A->>S: SET nonce N1 IF ABSENT + TTL
    B->>S: SET nonce N1 IF ABSENT + TTL
    S-->>A: FIRST_USE
    S-->>B: ALREADY_USED
    A->>P: Run authorization and business logic
    B-->>B: Reject replay, do not call service
~~~

Never do `GET nonce` followed by `SET nonce` as two separate commands: both nodes can read “absent” simultaneously. Use an **atomic insert-if-absent with TTL**, such as Redis `SET ... NX PX ...` or a unique database insert.

## 5. Replay Key Scope Must Be Fixed and Trusted

A common pattern is:

~~~text
replayKey = (credentialId, nonce)
~~~

Here `credentialId` is determined by the server-side credential registry after verifying the key ID and HMAC, **not** an arbitrary namespace chosen by the client.

| Scope | Pros | Risks/Questions |
| --- | --- | --- |
| `(credentialId, nonce)` | Isolates clients/key versions; natural fit for HMAC | Same nonce string could repeat across key versions if contract allows |
| `(clientId, nonce)` | Guards against reuse across multiple keys of one client | Requires trusted client entity and rotation coordination |
| `(tenantId, nonce)` | May suit specific business needs | Can collide across clients in a tenant or weaken isolation if tenant claim varies |
| Global `nonce` | Conceptually simple | Cross-client false positives, high storage cost |

Do not include `requestedTenantId` in the replay key merely because an API is multi-tenant. If one credential holds grants to multiple tenants, `(keyId, tenantId, nonce)` creates separate namespaces for the same nonce; do so only if explicitly required by contract and proven safe against bypass.

### How Should Nonces Be Generated?

For clients running across multiple hosts, use a CSPRNG, such as UUIDv4 with sufficient entropy or 128-bit Base64url/hex random values. A nonce must:

- Be generated **fresh for every transmission attempt**.
- Have bounded length, allowed characters, and a standardized format.
- Contain no secrets, personal data, or timestamps as its sole source.
- Enter canonical bytes alongside key ID and timestamp.
- Not depend on synchronized counters across client instances.

Never treat a self-declared `X-Request-Id` as a nonce if it can repeat or is unsigned.

## 6. Timestamp Window and Nonce TTL Must Align

Suppose the system tolerates timestamps skewed up to **5 minutes** in both directions:

~~~text
now - W <= signedTimestamp <= now + W
W = 5 minutes
~~~

When a request arrives at the **5-minute future edge**, it can still appear “fresh” for the **next 10 minutes**, until server time passes `signedTimestamp + W`.

Therefore, a fixed TTL measured from claim time must cover the entire maximum window:

\[
\operatorname{nonceTTL} \ge 2W + \varepsilon
\]

`ε` is a buffer for clock skew, timestamp granularity, processing latency, and store expiry behavior. If `W = 5 minutes`, a conservative example is **11 minutes**—not a universal mandate for all systems.

Alternatively, compute expiry from the timestamp:

~~~text
expireAfter = max(0, signedTimestamp + W + safetyMargin - serverNow)
~~~

Either way, **a replay key must never disappear while the same signature could still be accepted by a valid verifier**. Use synchronized UTC clocks and test inclusive/exclusive boundaries.

| Timestamp When Server Is 04:00:00Z | Accepted with W=5m, Inclusive Bounds? |
| --- | --- |
| `03:54:59Z` | No |
| `03:55:00Z` | Yes |
| `04:00:00Z` | Yes |
| `04:05:00Z` | Yes |
| `04:05:01Z` | No |

**Common bug:** TTL = 5 minutes for a ±5-minute timestamp window. A nonce claimed with a future-skewed timestamp can expire while the signature is still deemed fresh. Replaying after TTL expiry would slip through without another guard.

By the time a nonce's TTL expires, the original request's timestamp **must** already be expired. Timestamps and nonces complement each other rather than replacing one another.

## 7. Redis Replay Store: Atomic, Yet Failover Needs Scrutiny

Redis can execute claim and expiry in **one atomic command**:

~~~redis
SET hmac:nonce:v1:<digest-of-key-and-nonce> 1 NX PX 660000
~~~

In this example, `660000 ms = 11 minutes`. `NX` succeeds only if the key does not exist. Never issue `SETNX` and `EXPIRE` as two separate commands, as a process crash between them leaves keys without TTL.

A single Redis primary guarantees `SET NX` atomicity for requests hitting that primary. Yet **asynchronous replication, split-brain, or failover data loss** can break a promise of “each nonce accepted at most once across all regions”. If global replay protection is promised, you need an **authoritative claim domain with matching consistency**, or bind credentials to specific regions and reject whenever state cannot be proven.

### Spring Data Redis Code (Servlet / Spring MVC)

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;

import org.springframework.data.redis.core.StringRedisTemplate;

enum ClaimResult {
    FIRST_USE, ALREADY_USED
}

interface ReplayStore {
    ClaimResult claim(
        String credentialId, String nonce, Duration ttl);
}

final class ReplayStoreUnavailableException extends RuntimeException {
    ReplayStoreUnavailableException(String message) {
        super(message);
    }
}

final class RedisReplayStore implements ReplayStore {
    private final StringRedisTemplate redis;

    RedisReplayStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public ClaimResult claim(
            String credentialId, String nonce, Duration ttl) {
        String key = keyOf(credentialId, nonce);

        Boolean inserted =
            redis.opsForValue().setIfAbsent(key, "1", ttl);

        if (inserted == null) {
            throw new ReplayStoreUnavailableException(
                "replay_store_result_unknown");
        }
        return inserted
            ? ClaimResult.FIRST_USE
            : ClaimResult.ALREADY_USED;
    }

    private static String keyOf(
            String credentialId, String nonce) {
        try {
            MessageDigest sha =
                MessageDigest.getInstance("SHA-256");
            byte[] id =
                credentialId.getBytes(StandardCharsets.UTF_8);
            byte[] nonceBytes =
                nonce.getBytes(StandardCharsets.UTF_8);

            // Length-prefix prevents tuple concatenation ambiguity.
            sha.update(ByteBuffer.allocate(Integer.BYTES)
                .putInt(id.length).array());
            sha.update(id);
            sha.update(nonceBytes);

            return "hmac:nonce:v1:"
                + HexFormat.of().formatHex(sha.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 unavailable", e);
        }
    }
}
~~~

This example illustrates **claiming with TTL**, omitting Redis config, TLS, retries, and full exception mapping. Redis connection failures/timeouts must translate into **authentication dependency errors** and fail closed—never `ALREADY_USED` or `FIRST_USE`. If `SET NX` succeeded on Redis yet the network reply dropped, the caller receives an **unknown** outcome and must not proceed.

Do not allow eviction policies to purge replay keys before TTL when Redis fills up. Monitor memory limits, keyspace metrics, access controls, replication, persistence/durability, and failover per security SLA.

In **Spring WebFlux**, never invoke blocking `StringRedisTemplate` on the event loop. Use `ReactiveStringRedisTemplate` or a non-blocking Redis client without calling `block()`.

## 8. Java 17: Checking the Nonce After Signature Verification

A clean separation of concerns has the HMAC verifier produce **verified evidence**, and the replay guard accepts evidence only from that trust boundary.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;

// Must only be created/passed into guard after HMAC signature verification.
record VerifiedHmacEvidence(
    String credentialId,
    Instant signedAt,
    String nonce
) {}

final class NonceReplayRejectedException
        extends BadCredentialsException {
    NonceReplayRejectedException() {
        super("authentication_failed");
    }
}

public final class NonceReplayGuard {
    private static final Duration WINDOW = Duration.ofMinutes(5);
    private static final Duration TTL = Duration.ofMinutes(11);
    private static final Pattern NONCE =
        Pattern.compile("[A-Za-z0-9_-]{16,128}");

    private final ReplayStore store;
    private final Clock clock;

    public NonceReplayGuard(ReplayStore store, Clock clock) {
        this.store = Objects.requireNonNull(store);
        this.clock = Objects.requireNonNull(clock);
    }

    public void checkAndClaim(VerifiedHmacEvidence proof) {
        if (proof == null
                || proof.credentialId() == null
                || proof.credentialId().isBlank()
                || proof.signedAt() == null
                || proof.nonce() == null
                || !NONCE.matcher(proof.nonce()).matches()) {
            throw new BadCredentialsException(
                "authentication_failed");
        }

        Instant now = clock.instant();
        if (proof.signedAt().isBefore(now.minus(WINDOW))
                || proof.signedAt().isAfter(now.plus(WINDOW))) {
            throw new BadCredentialsException(
                "authentication_failed");
        }

        ClaimResult result = store.claim(
            proof.credentialId(), proof.nonce(), TTL);

        if (result != ClaimResult.FIRST_USE) {
            throw new NonceReplayRejectedException();
        }
    }
}
~~~

This snippet uses inclusive timestamp boundaries; values at `now ± 5 minutes` remain eligible. In real applications, header timestamps must be parsed and canonicalized beforehand per the signing contract.

**Important:** `VerifiedHmacEvidence` itself is not an unforgeable token. Never deserialize it directly from caller JSON. Correct flow:

~~~text
parse HTTP + size limits
  → credential lookup by exact key ID + state
  → reconstruct canonical bytes from method/URI/signed headers/body
  → verify HMAC using exactly that credential's secret
  → construct VerifiedHmacEvidence from signed values
  → checkAndClaim nonce atomically
  → create trusted principal
  → authorization by tenant/action/resource
  → business handler
~~~

This sample omits the HMAC verifier, secret manager, client/tenant status, key rotation, and response mapping. It focuses on nonce policy, not a complete production authentication provider.

## 9. HTTP Error Semantics for a Reused Nonce

When timestamp/nonce checks are part of **HMAC authentication**, a reused nonce is typically treated as **authentication failed**. A public API may return:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="api"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-6c912"
}
~~~

This is an **illustrative contract**, not a response Spring Security generates automatically for HMAC. When choosing HTTP 401, include an appropriate `WWW-Authenticate` challenge; `HMAC realm="api"` should only be used if the API **explicitly defines that HMAC scheme**. `application/problem+json` under Problem Details permits `code` and `requestId` extensions when published by the API.

### Should We Tell the Client “Nonce Already Used”?

For APIs that must conceal credential state, **collapse** invalid HMAC, unknown/revoked key, bad timestamp, and duplicate nonce into a public `AUTHENTICATION_FAILED`. Log `REPLAY_DETECTED` only in internal security audits/metrics. Exposing `NONCE_ALREADY_USED` publicly lets attackers use status/body/timing as an **oracle** to probe credential or request activity.

Processing-time differences can still leak signals even with identical error bodies; apply rate limiting, align responses appropriately, and avoid promising constant-time behavior across networks/DBs. MACs must be compared with a suitable primitive like `MessageDigest.isEqual` over fixed-length byte arrays.

### Why Typically Not 409?

`409 Conflict` normally denotes a **resource or business-state conflict**. A duplicate nonce fails authentication requirements, so `401` is usually more appropriate. Reserve `409` for cases like an **idempotency key bound to a different payload** or business-state conflicts. If a product contract selects a different status for replay, specify it consistently without leaking information.

| Scenario | Example Internal Code | Suggested Public Status/Code |
| --- | --- | --- |
| Wrong HMAC signature | `SIGNATURE_MISMATCH` | 401 `AUTHENTICATION_FAILED` |
| Reused nonce | `REPLAY_DETECTED` | 401 `AUTHENTICATION_FAILED` |
| Timestamp outside window | `TIMESTAMP_OUT_OF_WINDOW` | 401 `AUTHENTICATION_FAILED` |
| REVOKED/EXPIRED credential | `CREDENTIAL_NOT_ACTIVE` | 401 `AUTHENTICATION_FAILED` |
| Malformed nonce/header | `NONCE_MALFORMED` | Generic 401 or 400 per contract |
| Replay store unavailable | `REPLAY_STORE_UNAVAILABLE` | 503 `AUTHENTICATION_UNAVAILABLE`, fail closed |
| Valid HMAC/nonce, lacking permission | `ACCESS_DENIED` | 403 or 404 per policy |
| Idempotency key reused with different payload | `IDEMPOTENCY_CONFLICT` | 409 per contract |
| Body exceeds size limit | `PAYLOAD_TOO_LARGE` | 413 |
| Rate limit exceeded | `RATE_LIMITED` | 429 |

## 10. Spring Security: Returning 401 at the Right Boundary

In Spring MVC with Spring Security 6, the `AuthenticationProvider`/replay guard can throw `BadCredentialsException` when a nonce is reused. A custom `OncePerRequestFilter` invoking `AuthenticationManager` directly must catch `AuthenticationException` at the right place and call `AuthenticationEntryPoint`, because a downstream `ExceptionTranslationFilter` will not automatically catch exceptions thrown **before** it is invoked.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as HMAC Filter
    participant M as AuthenticationManager
    participant N as Replay Guard + Store
    C->>F: HMAC request with nonce N1
    F->>M: authenticate(untrusted token)
    M->>N: checkAndClaim after valid HMAC
    N-->>M: NonceReplayRejectedException
    M-->>F: AuthenticationException
    F-->>C: Generic 401 via AuthenticationEntryPoint
    Note over F,C: Controller does not run, no side effects
~~~

A sound handler structure **catches only failures from the authentication step**, never wrapping `chain.doFilter` inside a `catch (AuthenticationException)` that might attempt a second error response after the controller/downstream has already committed the response:

~~~java
Authentication authenticated;
try {
    authenticated =
        authenticationManager.authenticate(hmacAttempt);
} catch (AuthenticationException ex) {
    SecurityContextHolder.clearContext();
    authenticationEntryPoint.commence(request, response, ex);
    return;
}

// Continuation after authentication succeeds.
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authenticated);
SecurityContextHolder.setContext(context);
try {
    chain.doFilter(replayableRequest, response);
} finally {
    SecurityContextHolder.clearContext();
}
~~~

This snippet is the **skeleton inside the filter**, omitting variables and adapter classes constructing the canonical request. If the replay store times out or returns an unknown state, handle it as a **dependency failure**, never fabricating a 401 “reused nonce” and never invoking `chain.doFilter`.

`@RestControllerAdvice` is not guaranteed to intercept exceptions from security filters before `DispatcherServlet`. In **Spring WebFlux**, use `ReactiveAuthenticationManager`, `ServerAuthenticationEntryPoint`, and Reactor Context; never use a blocking Redis client on the event loop.

### Double Registration Also Causes False Replays

If an HMAC filter is registered both as a global Servlet filter and inside `SecurityFilterChain`, it can run twice for the **same request**. The first pass claims the nonce; the second sees it as USED and returns 401. This is a configuration bug, not an attacker replay. Test filter ordering, `REQUEST`/`ASYNC`/`ERROR` dispatches, and security chain matchers.

## 11. Retry, Timeout, and Idempotency: Three Distinct Semantics

After sending a request with nonce N1, a client may hit a timeout or 503. Never automatically resend **the exact same HMAC signature and nonce**.

| What the Client Sees | What May Have Happened | Appropriate Action |
| --- | --- | --- |
| Generic 401 | Key/signature/timestamp/nonce failed | Do not blindly retry; inspect signing and credential status |
| Timeout without response | N1 may have been claimed; business work may have committed | Query status or perform idempotent retry with new nonce/signature |
| 503 from replay store | Claim may not have run or outcome is ambiguous | Fail closed; retry per policy with a fresh nonce |
| 403 lacking tenant permission | Principal authenticated, not permitted | Fix permissions/policy; do not merely swap nonce |
| 409 idempotency conflict | Business key already used for a different payload | Resolve conflict; never bypass with a fresh nonce |
| 429 rate limit | Quota exceeded | Honor `Retry-After`, re-sign when retry window opens |
| 2xx or 201 | Business operation completed per response | Do not replay the same request |

Example payment-creation intent:

~~~text
Business intent: CREATE_PAYMENT(payment-101)
Idempotency-Key: payment-101

Attempt 1:
  Timestamp: T1
  Nonce: N1
  Signature: HMAC(canonical request with T1, N1)
  Outcome: network timeout (unknown)

Attempt 2:
  Timestamp: T2 new
  Nonce: N2 new
  Signature: HMAC(canonical request with T2, N2)
  Idempotency-Key: payment-101 (KEPT SAME)
  Outcome: same business result if idempotency is properly implemented

Malicious replay:
  Timestamp: T1
  Nonce: N1
  Signature: old signature
  Outcome: blocked by replay/timestamp
~~~

**A fresh nonce only proves a “new transmission”, not protection against double payment.** The idempotency key must be signed/bound into the request and scoped to principal, tenant, action type, and payload digest. The server must enforce uniqueness and a durable transaction/idempotency store so one business intent never produces duplicate side effects. This operates independently of the replay store.

## 12. Should We Delete the Nonce When Downstream Returns 500 or 403?

Normally **do not delete a nonce once claimed**, even when authorization denies or business processing fails. Deleting nonces based on HTTP status allows a signed request to be replayed repeatedly even when partial side effects occurred before the failure.

~~~text
T0: Client sends signed request nonce N1
T1: Valid HMAC
T2: Nonce store claims N1 successfully
T3: Payment service publishes event to queue
T4: Database transaction rolls back
T5: Client receives 500
T6: If N1 were deleted, the same request could replay and emit the event again
~~~

The replay guard protects **single-use of authentication proof**, not atomicity of all downstream side effects. Achieving “exactly-once business effect” requires transactions, idempotency, outbox patterns, or equivalent mechanisms.

Under a claim-before-authorization policy, a validly signed request lacking grants can receive 403 while **leaving the nonce USED**. Document this choice clearly so client teams do not assume “403 means the nonce is still reusable”.

## 13. Gateways, Regions, and Multiple HMAC Verification Points

Two common architectures exist.

**A — Gateway verifies HMAC:** the gateway checks signature, key state, and timestamp/nonce, then passes the authenticated principal to the backend via **mTLS or a verified internal assertion**. The backend should not re-claim **the client's exact replay key** if the gateway already claimed it; internal assertions may have their own **separate replay mechanism** (e.g., `jti`).

**B — Backend verifies HMAC:** the gateway routes while preserving signed method/URI/headers/body per contract, and the backend claims nonces in a shared store. Proxy path rewrites or body decompression without an explicit contract will cause signature mismatches.

Distributed pitfalls:

| Flawed Design | Consequence |
| --- | --- |
| In-JVM `HashSet` storing nonces per instance | Replays hitting another instance can succeed |
| Separate Redis primaries in two regions with async replication only | Both regions can claim the same nonce |
| Failover drops a recently committed write | Used nonce can “vanish” |
| Eviction deletes replay records before TTL | Old requests can be accepted again |
| Both gateway and backend claim the exact same key | Valid requests may fail at the second check |
| Retrying the exact same request against a backup gateway | Retry may get 401 replay while first attempt's outcome remains unknown |
| Gateway skips nonce check when registry/store errors | Fails open, replay risk |
| Client spoofs `X-Authenticated-Client` bypassing the gateway | May bypass HMAC altogether if backend trusts header |

If promising **global** anti-replay, test under the actual topology and failure modes; a single atomic Redis command on one primary does not prove consistency across multiple primaries or regions.

## 14. Key Rotation, Credential State, and Tenant Authorization

Nonces are always evaluated within the **context of an allowed authentication credential**:

- Requests declaring key K4 must use **K4's secret**—never fall back to K3 on signature mismatch.
- A `REVOKED` K3 must be rejected even when the old-secret HMAC matches and the nonce is fresh.
- While K3 and K4 are both `ACTIVE` during a rotation window, credential-scoped nonces may allow the same nonce string in two namespaces; clients should still generate a fresh nonce per request.
- A `DISABLED` client or `DISABLED` tenant must be denied per policy—do not allow a newer key version to bypass it.
- Stale registry caches may keep a key `ACTIVE` after revocation; enforce freshness, invalidation, or fail-closed guarantees per revocation SLAs.
- A valid HMAC request with a fresh nonce **never automatically grants access** to another tenant: authorization still checks principal, target tenant, action, and resource.

Never put a client-supplied tenant into the Redis replay namespace arbitrarily. If one credential holds grants to multiple tenants, scoping nonces by tenant could allow reusing the same nonce by swapping tenants, unless the contract and policy explicitly prevent it.

## 15. Replay Store Failures: UNKNOWN Is Not NEW

An API can encounter:

~~~text
SET NX returns TRUE   → FIRST_USE
SET NX returns FALSE  → ALREADY_USED
SET NX timeout/error  → UNKNOWN
~~~

In the `UNKNOWN` case, the server does not know whether the nonce was recorded; **never let the request proceed**. Return an appropriate response such as 503 per contract, with alerts and correlation ID. Never fall back to a local in-memory cache; if multiple gateways each “cache temporarily locally”, global anti-replay breaks down.

Fault injection table:

| Scenario | Expectation |
| --- | --- |
| Redis timeout/connection refused | Fail closed, controller not called |
| Redis returns null/unknown | Fail closed, never assume fresh nonce |
| `SET NX` returns false | Reject replay, generic public error |
| Written to Redis but response lost | Do not run business logic when outcome is uncertain |
| Failover immediately after write | Test durability/freshness per SLA |
| Stale replica | Never rely on weak replica reads to decide claims |
| Redis out-of-memory/eviction | Alert, fail closed if retention cannot be guaranteed |
| TTL too short while signature remains valid | Caught by boundary tests |
| Backend fails after nonce claimed | Nonce remains USED; retry business logic via idempotency |

## 16. Reused Nonce Test Matrix

| ID | Scenario | Required Outcome |
| --- | --- | --- |
| N-01 | Valid HMAC, fresh nonce | Claimed once and proceeds |
| N-02 | Exact same request resent to same instance | Rejected, zero side effects |
| N-03 | Replay sent to second instance | Rejected within the same protection domain |
| N-04 | Two concurrent requests with same nonce | Exactly one claim succeeds |
| N-05 | Same nonce with different body, validly re-signed | Rejected per credential scope |
| N-06 | Same nonce with newer timestamp, validly re-signed | Rejected while record remains active |
| N-07 | Nonce altered after signing | Invalid HMAC, new nonce not claimed |
| N-08 | Bad signature with reused/fresh nonce | Attacker cannot poison nonce |
| N-09 | Timestamp older than `now-W` | Rejected |
| N-10 | Timestamp on `now±W` boundary | Outcome per contract |
| N-11 | Timestamp at future edge | TTL lasts until signature validity expires |
| N-12 | TTL too short, record expires while signature valid | Test detects unsafe configuration |
| N-13 | Two distinct credentials use same nonce | Follows published key scope |
| N-14 | Same credential/nonce swaps tenant | Does not arbitrarily open another namespace |
| N-15 | Key K3 REVOKED, fresh nonce | Credential rejected |
| N-16 | K3/K4 both ACTIVE during rotation | Exact key ID/secret used |
| N-17 | Client or tenant DISABLED | Rejected |
| N-18 | Empty/oversized/wrong-charset nonce | Input rejected |
| N-19 | Two nonce headers in same request | Ambiguity rejected |
| N-20 | Replay store timeout/unknown | Fail closed, no 2xx |
| N-21 | Controller returns 500 after claim | Nonce remains USED |
| N-22 | HTTP response lost after commit | Retry with fresh nonce + same idempotency key |
| N-23 | Same idempotency key + different payload | Business conflict per contract |
| N-24 | Valid HMAC, missing tenant grant | 403/404 per policy, no unauthorized writes |
| N-25 | Filter registered twice | Catches erroneous double-claim bug |
| N-26 | Proxy URI rewrite | HMAC matches contract or rejects |
| N-27 | Cross-region replication lag | No double-acceptance if global promise claimed |
| N-28 | Early Redis nonce-key eviction | Must not enable successful replay |
| N-29 | Nonce record exists, yet timestamp expired | Timestamp check still blocks |
| N-30 | Valid body/nonce, target resource in tenant B | Authorization denies if lacking grant |

### Java 17 Unit Tests, JUnit 5

Example using a fake store **for unit testing only** (does not support TTL or multi-node state):

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;

class NonceReplayGuardTest {
    static final class FakeStore implements ReplayStore {
        final Set<String> seen = ConcurrentHashMap.newKeySet();

        @Override
        public ClaimResult claim(
                String credentialId, String nonce, Duration ttl) {
            return seen.add(credentialId + ":" + nonce)
                ? ClaimResult.FIRST_USE
                : ClaimResult.ALREADY_USED;
        }
    }

    private final Instant now =
        Instant.parse("2026-11-28T04:00:00Z");

    private NonceReplayGuard guard(ReplayStore store) {
        return new NonceReplayGuard(store,
            Clock.fixed(now, ZoneOffset.UTC));
    }

    @Test
    void firstUseAcceptedAndSecondRejected() {
        FakeStore store = new FakeStore();
        NonceReplayGuard guard = guard(store);
        VerifiedHmacEvidence proof =
            new VerifiedHmacEvidence(
                "key-a-v2", now, "nonce-for-unit-test-001");

        assertDoesNotThrow(() -> guard.checkAndClaim(proof));
        assertThrows(NonceReplayRejectedException.class,
            () -> guard.checkAndClaim(proof));
    }

    @Test
    void oldTimestampDoesNotClaimNonce() {
        FakeStore store = new FakeStore();
        NonceReplayGuard guard = guard(store);

        assertThrows(BadCredentialsException.class,
            () -> guard.checkAndClaim(new VerifiedHmacEvidence(
                "key-a-v2", now.minusSeconds(301),
                "nonce-for-unit-test-002")));
        assertEquals(0, store.seen.size());
    }

    @Test
    void onlyOneConcurrentClaimWins() {
        NonceReplayGuard guard = guard(new FakeStore());
        AtomicInteger accepted = new AtomicInteger();

        IntStream.range(0, 100).parallel().forEach(i -> {
            try {
                guard.checkAndClaim(new VerifiedHmacEvidence(
                    "key-a-v2", now, "nonce-for-unit-test-003"));
                accepted.incrementAndGet();
            } catch (NonceReplayRejectedException expected) {
                // Remaining attempts must be rejected.
            }
        });

        assertEquals(1, accepted.get());
    }
}
~~~

This only tests **single-JVM state and concurrency**. Add integration tests with real Redis simulating failovers, store timeouts, and TTLs; plus E2E tests across at least two gateways/regions to prove real replay scope. Use an HMAC signer **independent of the verifier** and ensure bodies/URIs/headers are preserved across proxies. Fix `Clock` in unit tests to prevent flaky time-dependent assertions.

## 17. Observability and Separating Internal Errors from Public APIs

Track internal codes such as `REPLAY_DETECTED`, `TIMESTAMP_OUT_OF_WINDOW`, `SIGNATURE_MISMATCH`, `KEY_REVOKED`, and `REPLAY_STORE_UNAVAILABLE`. Public responses may share `AUTHENTICATION_FAILED` across multiple failures to reduce credential probing.

Useful metrics and alerts:

- Replay rates by route/gateway/region and signing contract version.
- Counts of Redis timeouts, failovers, evictions, and atomic claim latency.
- Anomalies where “reused nonce” triggers on every valid request from a service, hinting at double filter registration or a broken client generator.
- Clock drift and spikes in timestamp rejections after proxy deploys or timezone changes.
- Revoked keys still getting accepted at a gateway with a stale cache.
- Authorization denials after valid HMAC, distinguishing missing permissions from replays.
- Nonce record TTL compared against the configured timestamp window.

Never log shared secrets, full signatures, sensitive raw bodies, full canonical requests, or raw nonces unless strictly necessary. When correlation is needed, use bounded identifier hashes and system-generated correlation IDs. Avoid turning high-cardinality nonces/credential IDs into metric labels.

Auditing “nonce claim succeeded” **must not** be logged as “payment completed” without confirmation from the business transaction.

## 18. Practice Exercise

An API is configured with:

~~~text
Timestamp window: +/- 5 minutes
Replay key: (keyId, nonce)
Replay TTL: 5 minutes
Store: each region has one Redis primary with async replication only
Gateway: verifies HMAC before calling payment-service
~~~

A client sends a valid request N1 to Region A. Gateway A claims N1; the backend executes the transfer, but the response is lost. The client retries **with the exact same signature and N1** via Region B, where N1 has not replicated yet; payment-service receives the request again and may execute a second transfer.

Analyze:

1. Why is the HMAC still valid when resending the same request?
2. Is a 5-minute TTL enough for a ±5-minute window?
3. Why does async replication fail to guarantee global anti-replay?
4. How does an atomic claim differ from `GET` followed by `SET`?
5. Should the second submission of N1 be an authentication error or a business conflict?
6. Does claiming a nonce prove the payment committed?
7. How should nonces and idempotency keys be used when retrying after a network timeout?
8. Why should N1 not be deleted when the controller returns 500?
9. If K3 is REVOKED yet a gateway cache still shows ACTIVE, what must be done?
10. Which tests prove no duplicate side effects occur during gateway failover?

**Solution direction:** sign nonce/timestamp in the canonical request; TTL must cover the full time a signature can remain valid; claim atomically in a domain with sufficient consistency. Safe retries need a **fresh nonce and signature**, keeping the **idempotency key** for the same business intent and checking transaction status. Never accept REVOKED keys, never fail open on replay store errors, and never infer tenant permissions from a valid HMAC.

## 19. Production Checklist for “Reused Nonce” Errors

- Both timestamp and nonce are inside the **HMAC-protected canonical request**.
- Nonces are freshly generated with sufficient entropy; length, charset, and duplicate headers are validated.
- Credential lookup selects the exact key ID/version and uses only that key's secret; `ACTIVE` state and client/tenant policies are checked.
- Nonces are claimed **only after HMAC verification succeeds**, preventing nonce poisoning.
- Replay key scope is tied to trusted credential/client identity; clients cannot arbitrarily pick namespaces.
- Atomic claim happens in **one operation with TTL**, never check-then-set.
- TTL covers the entire timestamp acceptance window plus clock-skew/expiry margin.
- Replay store covers the full verifier domain promised; failover/replication/eviction match the anti-replay model.
- Redis timeouts/null/unknown states are never treated as `FIRST_USE`; fail closed and alert.
- Claimed nonces are never arbitrarily deleted after business or authorization errors.
- Replay error responses are consistent and disclose no sensitive nonce/credential state.
- **Authentication failure** is kept distinct from **authorization denial** and **business idempotency conflict**.
- Clients do not blindly retry with the same nonce/signature; use fresh nonces and dedicated idempotency when safe.
- Gateways do not rewrite signed fields outside contract; backends never trust spoofed forwarded/identity headers.
- Filters never claim nonces twice due to double registration or `ERROR`/`ASYNC` dispatches.
- Unit tests cover fixed `Clock`, concurrency, Redis TTL/failover, gateway E2E, timeout retries, and side-effect assertions.
- Audits/metrics classify `REPLAY_DETECTED` safely without logging secrets, signatures, or sensitive bodies.
- Key rotation, revocation, tenant isolation, and resource authorization cannot be bypassed using a fresh nonce.
- Store outages force fail-closed behavior; never fall back to partitioned in-memory state.
- All replay tests prove **business logic does not execute twice** for the same submission.

**“Reused nonce” describes an HMAC proof that cannot be accepted a second time, not the outcome of a transaction.** Proper design signs the nonce, validates timestamps, claims atomically with a sufficient TTL, protects across gateways/regions, and cleanly separates authentication, authorization, and idempotency. When an initial request's outcome is unknown, rebuilding the request with a fresh nonce is only the first step; retry safety further depends on business idempotency and transaction state.
