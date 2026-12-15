# No Replay Protection: An HMAC Anti-Pattern That Verifies Signatures Properly Yet Still Allows Request Replay

## 1. Context and Damage-Causing Scenario

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients sign HTTP requests using **HMAC with a shared secret** over a canonical request. The contract may include the method, URI/query, signed headers, and body digest. The verifier looks up the exact key ID, computes the HMAC with the corresponding secret, and compares it against the client's signature. That alone only establishes **evidence authenticity and integrity**.

**The "no replay protection" anti-pattern** occurs when the server concludes: *the HMAC signature is valid so this request may proceed*, without checking whether that proof has already been used. A duplicate copy of a signed request produces **the exact same valid HMAC** on the second, third, or thousandth attempt; the replayer does not need to know the secret.

Example partner funds transfer API:

~~~http
POST /api/hmac/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-prod-k004
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 77ae7eba-9be7-4b38-b5a7-a53a9f98a492
X-Signature: <base64-hmac-signature>

{"paymentId":"p-101","amount":250000,"currency":"VND"}
~~~

Suppose this request is validly signed with secret K4, logged along with its headers/body by a proxy or client, and later re-sent. If the server verifies only the HMAC without replay protection, multiple requests can all authenticate as `partner-a` and create **multiple transactions**. Good business idempotency may stop duplicate transactions, yet **does not eliminate the authentication replay flaw** on other APIs.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **HMAC authenticity/integrity** from **freshness, one-time use**, and **authorization**.
2. Explain why timestamp-only, nonce-only, or unsigned `X-Request-Id` fails to stop replay.
3. Design the invariant: valid signature, valid timestamp, and **atomic first-use nonce** before creating a principal.
4. Understand why MAC verification must precede nonce claiming to prevent **nonce poisoning**.
5. Design TTLs, namespaces, key rotation, multi-node/gateway handling, and fail-closed behavior on replay store outages.
6. Test Spring Security 6 Servlet, WebFlux, retry/idempotency, concurrency, and zero side effects.
7. Follow a procedure to detect, mitigate, and migrate away from a system suffering from this anti-pattern.

## 2. HMAC Does Not Guarantee One-Time Request Use

HMAC-SHA256 has the form:

\[
\mathrm{tag} = \operatorname{HMAC}_{K}(\mathrm{canonicalRequestBytes})
\]

When the verifier receives the exact `canonicalRequestBytes` and matching tag under the same secret `K`, the comparison remains true regardless of how many times it has been received.

| Property | Protected by plain HMAC? | Additional control |
| --- | --- | --- |
| Client holds proof of knowing shared secret | Conditionally, if key stays secret and registry selects the right key | Key lifecycle, exact key lookup |
| Method/URI/body/headers not modified | Yes, **only for fields actually signed** | Complete canonical contract |
| Evidence is still fresh | **No** | Timestamp + server Clock/window |
| Evidence has never been used before | **No** | Nonce + stateful atomic claim |
| Request cannot be copied from logs/proxies | **No** | TLS, log redaction, access controls |
| Client is authorized for tenant/resource | **No** | Authorization after authentication |
| Operation does not create duplicate side effects | **No** | Business idempotency/transaction semantics |
| Key is unexpired and unrevoked | **No** | Credential status/expiry/revocation |

**Reasoning trap:** the signature remains valid during replay because the data was not altered—that is precisely what HMAC is designed to prove. You cannot "upgrade HMAC from SHA-256 to SHA-512" to magically gain one-time use.

Distinguish **replaying a valid request** from **forging a new request**. Replay reuses existing evidence; it requires neither discovering the secret nor computing a new MAC. Replay defenses must therefore tie into **time context and usage state**.

## 3. Threat Model: Where Can Signature Copies Come From?

HTTPS/TLS reduces external eavesdropping in transit, yet does not eliminate all places a signed request can leak or be re-sent:

- Access logs/WAF/APM/tracing recording signatures, signed headers, and raw bodies.
- Browsers/devtools, partner servers, CI artifacts, or debug proxies with overly broad access.
- A compromised gateway or internal service reading requests past TLS termination.
- Client SDKs retrying the identical request after timeouts instead of generating a new nonce/signature.
- Message queues, job runners, or reverse proxies automatically retrying HTTP POSTs.
- An attacker able to re-send the request to a different connection/instance/region.
- Double-dispatch/double-filter bugs or infrastructure redelivery triggering a second execution.

There is no need to simulate attacks against unauthorized systems. Practice with **test credentials**, sandbox endpoints, request fixtures, and controlled load/fault injection.

### What a Replayer Needs

An attacker usually only needs a copy of the signed fields: method, raw target, signed headers, timestamp/nonce, signature, and body. If the body is missing in a body-signing system, they may be unable to reconstruct the request. However, the design **must never rely on hoping bodies are never copied**.

If an HMAC credential leaks, an attacker can sign *new* requests—a more severe situation than replay requiring key revocation/rotation. Replay testing does not replace secret-compromise incident response.

## 4. Typical Anti-Pattern: Only Recomputing the MAC and Letting the Request Pass

The following snippet is **intentionally flawed** regarding replay protection:

~~~java
// WRONG: illustrates an AuthenticationProvider lacking freshness.
Authentication authenticate(HmacAttempt attempt) {
    Credential credential =
        registry.findExact(attempt.keyId());

    if (credential == null || !credential.active()) {
        throw new BadCredentialsException("authentication_failed");
    }

    byte[] canonical = canonicalizer.build(attempt);
    byte[] expected = hmacSha256(
        credential.secretBytes(), canonical);

    if (!MessageDigest.isEqual(
            expected, attempt.signatureBytes())) {
        throw new BadCredentialsException("authentication_failed");
    }

    // BUG: no timestamp window + nonce claim.
    return authenticatedPrincipal(credential);
}
~~~

Even though it verified secret K4, the MAC, and ACTIVE credential state, this code has no proof that the request is unused. If the controller creates a payment after authentication, a second identical HTTP copy still passes the filter.

**Anti-pattern indicators:**

- No `nonceStore`/replay-guard anywhere in the authentication path.
- A timestamp header exists, yet the verifier only puts it into the MAC without checking current time.
- A nonce exists, yet only UUID format is validated without checking **unclaimed** state.
- A replay cache exists only inside a single JVM, unshared across instances.
- `GET nonce` followed by `SET nonce`, non-atomic.
- A `catch (RedisException) { return authenticated; }` branch.
- Checking `signature.equals(previousSignature)` in a tiny TTL cache without scope/consistency.
- Relying on payment idempotency to claim "replay is handled," leaving other endpoints exposed.

## 5. Attack Progression: Two Requests, Same Signature

~~~mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Gateway
    participant V as Verifier without replay guard
    participant B as Business Service
    C->>G: R1 = valid request + signature
    G->>V: R1
    V->>V: HMAC(K, canonical(R1)) = supplied
    V->>B: Authenticated, execute business logic
    B-->>C: Success
    Note over G: A copy of R1 is retained
    G->>V: R2 = exact copy of R1
    V->>V: HMAC(K, canonical(R2)) = supplied
    V->>B: Authenticated a second time
    Note over B: Side effect may occur a second time
~~~

In this example, the signature was not forged; both R1 and R2 carry **valid HMACs**. The controller receives the identical authenticated principal. This is why you must test **response + replay store + business side effects**, not merely HMAC helper unit tests.

An HTTP 409 from duplicate-payment logic at the business layer **does not prove** HMAC replay was blocked at authentication. Likewise, a 401 on R2 due to an expired timestamp does not prove the nonce guard works.

## 6. Anti-Pattern: "We Have a Timestamp, So No Nonce Is Needed"

A design might add `X-Timestamp` to canonical bytes and check only:

\[
|t_{\mathrm{server}}-t_{\mathrm{signed}}|\le W
\]

With `W=5 minutes`, a request whose timestamp is still inside the window can be replayed **many times during that period**. Timestamps bound how long proof stays valid; they **do not** make proof single-use.

~~~text
04:00:00 R1 timestamp=04:00:00, valid MAC -> accepted
04:00:03 R2 identical, timestamp=04:00:00 -> accepted
04:00:04 R3 identical, timestamp=04:00:00 -> accepted
04:06:00 R4 identical -> rejected as expired
~~~

**Fix:** timestamps must be signed and checked against window/clock skew; a **signed unique nonce** must be stored in a replay store and **atomically** claimed. Timestamps bound **how long state must be retained**, while nonces provide first-use proof within that timeframe.

### Testing Timestamp-Only Behavior

1. Using a fixed `Clock` at `04:00:00Z`, build a valid-MAC request with the same timestamp.
2. Send R1 and confirm the positive path succeeds.
3. Re-send R1 immediately without changing the signature.
4. If R2 reaches business logic, the server lacks replay protection.
5. Separately test timestamps at `04:05:01Z`/`03:54:59Z` per acceptance window; do not mix expiration tests with nonce tests.

Never conclude a system is safe merely because a 24-hour-old request returns 401.

## 7. Anti-Pattern: Nonce Is Generated Yet Never State-Checked

A client sends:

~~~http
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 77ae7eba-9be7-4b38-b5a7-a53a9f98a492
~~~

If the verifier only checks that `X-Nonce` is a UUIDv4, that header **does not prevent replay**. R2 keeps the exact same nonce and still passes format validation.

Other broken implementations:

~~~java
// WRONG: checks only presence/format.
if (nonce != null && nonce.matches("[0-9a-f-]{36}")) {
    return authenticated;
}

// WRONG: only checks nonce is random, stores no state.
// Server has no record that this nonce already appeared.
~~~

**Nonces must be bound into the signature and tracked** under the scope of the authenticated credential/client. A random 128-bit nonce makes **accidental collisions** negligible, but **does not replace server-side used-once state**. Replay attacks reuse **the exact same nonce**, never needing to guess a new one.

### When Clients Reuse Nonces

Some SDKs generate a nonce once at process startup and reuse it across all requests, or use the current second timestamp as the nonce. When the server enforces a replay guard, the second valid request fails even with different content. Clients must generate a fresh nonce per attempt per contract. Measure **collision/reuse** via tests and SDK documentation—never disable the nonce guard to boost success rates.

## 8. Anti-Pattern: Timestamp/Nonce Are Unsigned

A system might store nonces yet **omit them from the canonical request**. An attacker can then copy a request and swap the nonce header while **keeping the HMAC unchanged**. If the server accepts a MAC that does not bind the nonce, the replay guard treats it as a fresh nonce.

~~~text
R1:
  nonce=N1
  HMAC(K, method || path || bodyHash) = tag1

R2:
  nonce=N2   # attacker replaces N1 with N2
  HMAC(K, method || path || bodyHash) = tag1   # still matches
~~~

Similarly, if the timestamp is unsigned, an attacker can stamp a fresh timestamp when old proof nears expiration. If key ID or suite version is improperly bound, key/algorithm confusion can occur.

**Fixed contract:** the canonical request must include exact values of timestamp, nonce, key ID/version, method, target, and all signed fields per the reviewed protocol. Signature input must be built **from the actual request**, never trusting a client-supplied canonical string.

### Independent Tampering Tests

| Case | Action | Expected |
| --- | --- | --- |
| R1 valid, N1 | Valid MAC, fresh nonce | First use accepted |
| Keep MAC, change N1→N2 | Nonce altered after signing | Signature mismatch |
| Keep MAC, change timestamp | Timestamp altered after signing | Signature mismatch |
| Keep MAC, flip one body byte | Body integrity | Signature mismatch |
| Keep MAC, alter raw URI/query | Target integrity | Signature mismatch |
| Keep MAC, change key ID/suite | Identity/protocol binding | Reject |
| Resend exact R1 | MAC still valid | **Replay rejected** |

When testing field tampering, verify **that field is in the signed scope** of the contract. If intentionally excluded from the signature, the test must document the threat model and alternative binding mechanism.

## 9. Anti-Pattern: Check-Then-Write Nonce Lookup

The following pseudocode is non-atomic:

~~~java
// WRONG: race window between the two operations.
if (!nonceStore.exists(scope, nonce)) {
    nonceStore.put(scope, nonce, expiresAt);
    return authenticated;
}
return replayRejected;
~~~

Two concurrent requests hitting two gateways:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Shared Store
    A->>S: EXISTS(K4,N)?
    B->>S: EXISTS(K4,N)?
    S-->>A: false
    S-->>B: false
    A->>S: PUT(K4,N)
    B->>S: PUT(K4,N)
    A-->>A: authenticated
    B-->>B: authenticated
~~~

This is a **time-of-check/time-of-use (TOCTOU)** bug. Using `ConcurrentHashMap.putIfAbsent` inside **one JVM** solves local races, but does nothing across multiple independent instances.

### Atomic Primitives

Redis example:

~~~redis
SET hmac:nonce:<digest-of-scope-and-nonce> 1 NX PX 660000
~~~

`SET` with `NX` and `PX` executes in a single operation: at most one caller creates the key. Outcomes must be distinguished:

- `FIRST_USE`: SET genuinely succeeded.
- `ALREADY_USED`: key already existed.
- `UNKNOWN`: timeout, network loss, failover, or insufficient information.

This is **one approach**, not an automatic guarantee of global at-most-once semantics across every Redis topology. Replication/failover/eviction/independent regions still require threat modeling and testing.

## 10. Anti-Pattern: Storing Nonces Only in Single-Instance Memory

A static `HashSet` is not a distributed replay guard. If the first request is routed by a load balancer to node A and the second to node B, both nodes can see the nonce as "fresh."

~~~text
Client/attacker
   ├── R1 -> Gateway A -> localSetA.add(N) = true
   └── R2 -> Gateway B -> localSetB.add(N) = true
                                 |
                        Both authentications pass
~~~

You need a **shared authority** consistent across the declared anti-replay scope: for instance, one datastore for all verifiers of a credential or a credential-partitioned system with proven routing/consistency.

| Deployment scope | Mandatory check |
| --- | --- |
| Single JVM | Local atomicity is insufficient for future scale |
| Multiple pods in one region | Shared nonce scope, atomic claim |
| Multiple regions | Clarify global vs. region-bound guarantees |
| Redis primary + replica | Avoid deciding first-use from stale replicas |
| Failover | Acknowledged writes may be lost depending on consistency model |
| Gateway + backend | Never claim the same nonce twice under the same key |
| Disaster recovery | Restore replay state with sufficient retention |

**Never fall back to local memory** when the shared replay store fails. Doing so turns an infrastructure outage into an attack window.

## 11. Anti-Pattern: TTL Shorter Than Signature Validity Period

If the verifier accepts timestamps within a symmetric window:

\[
t_{\mathrm{server}} - W \le t_{\mathrm{signed}}
\le t_{\mathrm{server}} + W
\]

then a request carrying a timestamp near the future edge when first received can remain valid for nearly **2W** from the first claim. If Redis TTL is only W, the nonce record disappears **before the proof expires**.

Example:

~~~text
W = 5 minutes, server clock at claim = 04:00
Signed timestamp = 04:05 (still valid)
Nonce N claimed at 04:00, TTL only 5 minutes

04:05:01  Nonce expired in Redis.
04:05:01  Timestamp=04:05 is still valid.
          Exact replay R1 can succeed as a second first-use.
~~~

A conservative formula for TTL measured from claim time:

\[
TTL_{\mathrm{nonce}} \ge 2W + \varepsilon
\]

where `ε` accounts for clock skew/precision and system characteristics. For `W=5 minutes`, `TTL=11 minutes` can be an **implementation example**, not a universal standard. If expiration is computed from the signed timestamp:

~~~text
nonceExpiresAt >= signedTimestamp + W + safetyMargin
~~~

ensure the record persists until the very last moment the request could be accepted.

### An Important Nuance

If signed timestamps are only permitted to skew **into the past** (no future timestamps allowed), the TTL equation differs. Never blindly copy `2W` into every policy; prove it from **the actual acceptance window and replication/clock model** in use.

### Testing TTL

1. Send R1 at the valid future timestamp edge with a fresh nonce N.
2. Advance the test `Clock` past store TTL expiration yet before timestamp expiration.
3. Re-send exact R1.
4. If R2 authenticates, TTL/retention is insufficient.
5. Also test across region switches, failovers, eviction, and updated policy windows.

## 12. Anti-Pattern: Nonce Namespace Not Bound to a Trusted Principal

A design might construct the replay key from client-asserted headers:

~~~text
key = tenantHeader + ":" + nonceHeader
~~~

If the tenant is unverified/unbound in the MAC or the client can swap it to create a fresh namespace, an already-used nonce can be accepted under a different key.

A common scope:

~~~text
replayScope = credentialIdFromServerRegistry
replayKey = HMAC-or-SHA256(encodeLengthPrefixed(
    replayScope, signedNonce))
~~~

`HMAC-or-SHA256` here denotes an encoding/digest choice to avoid storing raw identifiers in keys; it is **not a mandatory requirement to use HMAC** for Redis keys. More importantly, the tuple/namespace must be **unambiguous**: use length-prefixing or canonical formatting rather than collision-prone concatenation.

Options carry trade-offs:

| Scope | Consequence |
| --- | --- |
| `(credentialId, nonce)` | Prevents reuse within one credential/key version |
| `(clientId, nonce)` from trusted registry | Can prevent reuse across key rotations of the same client |
| `(credentialId, suiteId, nonce)` | Creates separate namespaces per suite, requiring a cross-version replay threat model |
| Arbitrary `(tenant-header, nonce)` | Bypassable if tenant claim lacks binding |
| `(raw signature)` | Signature can change if re-signed even with an old nonce |
| `(IP address, nonce)` | Bypassable across IPs/proxies; not a principal identity |

**Never widen namespaces just to improve "retry success."** If a client needs to submit the same business intent multiple times, design dedicated idempotency instead of weakening replay scope.

## 13. Anti-Pattern: Claiming Nonce Before Verifying MAC

A common "patch" after discovering replay is recording the nonce immediately upon parsing:

~~~java
// WRONG: attacker consumes nonces without knowing the secret.
if (nonceStore.claim(keyId, signedNonce)) {
    verifyHmacOrThrow(request);
    return authenticatedPrincipal;
}
throw new BadCredentialsException("replay");
~~~

If an attacker knows or guesses nonce N of a legitimate request (e.g., when clients use timestamps or counters), they can submit N with a bad signature ahead of the client. The server records N, and the real request with a valid MAC gets rejected. This is **nonce poisoning**, a form of denial-of-service.

### Safe Ordering

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Strict header parse + body-size limit"]
    B --> C{"Timestamp/nonce valid format and window?"}
    C -->|No| X["Authentication failure"]
    C -->|Yes| D["Lookup exact key ID + ACTIVE state"]
    D --> E["Canonical bytes per signing contract"]
    E --> F{"HMAC matches key ID's secret?"}
    F -->|No| X
    F -->|Yes| G["Atomic claim signed nonce"]
    G -->|FIRST_USE| H["Trusted authenticated principal"]
    G -->|ALREADY_USED| R["Replay rejection"]
    G -->|UNKNOWN| U["Fail closed"]
    H --> I["Authorization tenant/action/resource"]
    I -->|Deny| K["403/404 per policy"]
    I -->|Allow| J["Business handler"]
~~~

You can validate **timestamp grammar and window before MAC** to drop malformed input early; those are read-only checks. However, **never record a nonce before a valid MAC**. Replay namespaces are derived from server-side looked-up credentials/principals, never arbitrary client-supplied tenant strings.

### Nonce Poisoning Test

~~~text
Clean store, key K4 ACTIVE, unused nonce N:
1. Send request with N, valid timestamp, but invalid signature.
   -> 401, nonce store lacks N, claim call count = 0.
2. Send request with valid MAC, same N and canonical contract.
   -> FIRST_USE, authentication passes.
3. Resend exact second request.
   -> ALREADY_USED, authentication rejected.
~~~

A test asserting only 401 at step 1 **misses early nonce-claiming bugs**.

### Nonce When Authorization Is Denied

In the illustrative pipeline, the nonce is claimed **before** authorization. A request with a valid HMAC lacking tenant permissions can receive 403 while the nonce remains USED. This is an acceptable decision: the authentication proof has been consumed. Never delete the nonce when the controller throws 500 or rolls back DB transactions, as side effects may already have occurred prior to the error.

## 14. Anti-Pattern: Failing Open When the Replay Store Is Unavailable

Changes aiming to "preserve availability" sometimes destroy authentication:

~~~java
// CRITICAL FLAW: Redis fails and request is allowed through.
try {
    return replayStore.claim(credentialId, nonce)
        ? authenticated() : replayRejected();
} catch (RedisConnectionFailureException ex) {
    return authenticated(); // fail-open
}
~~~

Distinguish outcomes accurately:

| Claim result | Meaning | Action |
| --- | --- | --- |
| `FIRST_USE` | Claim command succeeded | May proceed to authorization |
| `ALREADY_USED` | Nonce already exists | Reject authentication |
| `UNKNOWN` | Uncertain whether claim committed | **Fail closed**, typically 503 |
| Store unavailable | Cannot prove first-use | **Fail closed** |
| Key evicted before TTL | Lost anti-replay state | Severe incident requiring remediation |

If Redis recorded the nonce and the network reply dropped, a retried `SET NX` can return `ALREADY_USED` because the previous attempt wrote it. Do not infer from this that the current caller is "permitted" or an "attacker replay." For sensitive requests, handle `UNKNOWN` claims by **not executing business logic** and letting the client retry with a **fresh nonce**, paired with business idempotency.

### Never Fall Back to Local Cache

~~~text
Redis unavailable -> fallback in-memory HashSet
Node A: N claimed successfully
Node B: N also claimed successfully
-> replay bypass on the same credential
~~~

If the security requirement is system-wide replay protection, silently switching to local stores during outages is a **security downgrade**. Maintain an HA topology with committed consistency guarantees, or block requests/fail closed.

### Required Failure Injections

- Redis fails before receiving claim: no business execution.
- Redis executes `SET NX` then drops ACK: `UNKNOWN`, no business execution.
- Redis failover drops recently ACKed write: verify advertised guarantees.
- Unexpected eviction/TTL: expired record must not re-accept unexpired signature.
- Multi-region network split: no double first-use if global protection is advertised.

A mock returning `true` unconditionally cannot prove any of these scenarios.

## 15. Anti-Patterns Across Key Rotation and Signing Suites

Systems with multiple keys/versions face extra pitfalls:

- Request claims `K4`, yet verifier falls back to secret `K3` on K4 mismatch.
- `REVOKED` key `K3` remains accepted via fallback.
- Client alters unsigned `X-Signing-Suite` or key ID to evade replay namespaces.
- Nonce scope split per suite V1/V2 without a cross-version replay threat model.
- Gateway and backend claim the same nonce twice in the same namespace or use separate stores.
- Key ID `K4` is **reused** for a new secret, making audit/nonce/key state ambiguous.

| Key ID claimed in request | Secret verified | Outcome |
| --- | --- | --- |
| K4, MAC matches K4 secret | **Only K4** | Pass if ACTIVE and nonce fresh |
| K4, MAC signed with K3 | **Only K4** | Reject |
| K3 ACTIVE during overlap | **Only K3** | Can pass per policy |
| K3 REVOKED, MAC matches K3 | No principal granted | Reject |
| K4 yet suite disabled | No fallback to another suite | Reject |

With replay scope `(credentialId, nonce)`, key versions occupy separate namespaces. If the product requires **blocking reuse across keys of the same client**, use scope `(trustedClientId, nonce)` or an equivalent verified approach with proper migration retention. Never inject arbitrary client-supplied tenant/suite strings into namespaces to make claims "pass more easily."

**A request must select exactly one signing suite from an allowlist**, MAC-bound; never "try all algorithms/keys until one matches."

## 16. Separating Responsibilities Clearly in a Safe Verifier

~~~text
HTTP adapter:
  reject malformed/duplicate signed headers
  enforce header/body-size limits
  capture exact method, URI/query, signed headers, raw body

Credential resolver:
  exact key ID, ACTIVE/REVOKED/expiry, client binding

Pure crypto verifier:
  canonical bytes per versioned contract
  HMAC with exact key ID's secret, constant-time MAC comparison

Freshness validator:
  strict timestamp grammar, Clock acceptance window
  signed nonce grammar/uniqueness requirements

Replay gate:
  atomic claim (trusted scope, signed nonce) with sufficient TTL
  FIRST_USE / ALREADY_USED / UNKNOWN

Authentication:
  ONLY FIRST_USE creates trusted principal

Authorization:
  separate tenant/action/resource/grants

Business handler:
  side effects only after both authn + authz
~~~

**Never trust client-supplied canonical bytes**; the server builds them from the actual HTTP request at the agreed trust boundary. Gateway rewrites between external→internal URIs or body compression must be solved in the signing contract, never by trying multiple canonicalizations until a signature matches.

**Implementation invariant:** for a given replay scope and nonce, across the lifetime a signature remains valid, there is at most one authoritative `first-use`; invalid-MAC requests never record nonces; and if the claim outcome is uncertain, no authenticated principal is created.

## 17. Java 17: Core Verifier Checking MAC, Timestamp, and Nonce

The following example isolates the security core to explain how to **fix the anti-pattern**; it is not a complete production HTTP verifier. `SignedEvidence` must be constructed only by a **server-side** adapter from parsed/validated signed HTTP fields; never accept client-asserted canonical bytes.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record SignedEvidence(
    String credentialId,
    Instant signedAt,
    String nonce,
    byte[] canonicalBytes,
    byte[] signatureBytes
) {
    SignedEvidence {
        Objects.requireNonNull(credentialId);
        Objects.requireNonNull(signedAt);
        Objects.requireNonNull(nonce);
        canonicalBytes = canonicalBytes.clone();
        signatureBytes = signatureBytes.clone();
    }

    @Override
    public byte[] canonicalBytes() {
        return canonicalBytes.clone();
    }

    @Override
    public byte[] signatureBytes() {
        return signatureBytes.clone();
    }
}

enum ReplayClaim {
    FIRST_USE, ALREADY_USED, UNKNOWN
}

interface AtomicNonceStore {
    ReplayClaim claim(
        String trustedCredentialId,
        String validatedNonce,
        Duration ttl);
}

enum ReplayAuthResult {
    ACCEPTED, INVALID_SIGNATURE, INVALID_TIMESTAMP,
    REPLAY, AUTHENTICATION_UNAVAILABLE
}

final class HmacReplayGuard {
    private final byte[] secret;
    private final AtomicNonceStore store;
    private final Clock clock;
    private final Duration allowedSkew;
    private final Duration nonceTtl;

    HmacReplayGuard(
            byte[] secret,
            AtomicNonceStore store,
            Clock clock,
            Duration allowedSkew,
            Duration nonceTtl) {
        this.secret = secret.clone();
        this.store = Objects.requireNonNull(store);
        this.clock = Objects.requireNonNull(clock);
        this.allowedSkew = allowedSkew;
        this.nonceTtl = nonceTtl;
    }

    ReplayAuthResult verify(SignedEvidence input) {
        Instant now = clock.instant();

        // Illustrative inclusive symmetric window.
        if (input.signedAt().isBefore(now.minus(allowedSkew))
                || input.signedAt().isAfter(
                    now.plus(allowedSkew))) {
            return ReplayAuthResult.INVALID_TIMESTAMP;
        }

        byte[] expected = sign(secret, input.canonicalBytes());
        byte[] supplied = input.signatureBytes();

        // Nonce MUST NOT be claimed when MAC is invalid.
        if (supplied.length != expected.length
                || !MessageDigest.isEqual(expected, supplied)) {
            return ReplayAuthResult.INVALID_SIGNATURE;
        }

        ReplayClaim result;
        try {
            result = store.claim(
                input.credentialId(), input.nonce(), nonceTtl);
        } catch (RuntimeException ex) {
            return ReplayAuthResult.AUTHENTICATION_UNAVAILABLE;
        }

        if (result == ReplayClaim.FIRST_USE) {
            return ReplayAuthResult.ACCEPTED;
        }
        if (result == ReplayClaim.ALREADY_USED) {
            return ReplayAuthResult.REPLAY;
        }
        return ReplayAuthResult.AUTHENTICATION_UNAVAILABLE;
    }

    static byte[] sign(byte[] key, byte[] data) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            return mac.doFinal(data);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "hmac_runtime_unavailable", ex);
        }
    }
}
~~~

### Scope and Prerequisites

- **This is a core skeleton:** it omits the credential registry, key revocation, tenant grants, body capture, strict nonce grammar, and duplicate header parsing. `secret` must come from an **exact key ID** with verified active status.
- `SignedEvidence.canonicalBytes` and `credentialId` come solely from the server adapter/trusted registry, not the client's request body. Accepting client-supplied canonical bytes makes the design insecure.
- `allowedSkew`/`nonceTtl` come from trusted server config; require validation/retention proof.
- `Mac` is mutable; create a fresh instance per verification or manage thread safety.
- If the crypto provider fails, fail closed and map operational errors separately—never let it pass.
- `ReplayAuthResult.ACCEPTED` is not permission yet; still build the principal from the registry and run independent authorization.

## 18. Spring Data Redis: Atomic Adapters for Servlet and Reactive

A blocking adapter for Spring MVC/Servlet can use `StringRedisTemplate`:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisNonceStore implements AtomicNonceStore {
    private final StringRedisTemplate redis;

    RedisNonceStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public ReplayClaim claim(
            String credentialId,
            String nonce,
            Duration ttl) {
        // Encode digest over length-prefixed tuple to
        // avoid key collisions/dynamic raw identifiers.
        String key = "hmac:nonce:v1:" +
            ReplayKeyCodec.digest(credentialId, nonce);

        Boolean ok = redis.opsForValue()
            .setIfAbsent(key, "1", ttl);
        if (ok == null) return ReplayClaim.UNKNOWN;

        return ok ? ReplayClaim.FIRST_USE
                  : ReplayClaim.ALREADY_USED;
    }
}
~~~

`ReplayKeyCodec` is a helper **the project must implement**, not a built-in Spring class. Before calling Redis, bound/validate nonce, positive TTL, scope, and encoding. Redis exceptions are caught by the HMAC guard as `AUTHENTICATION_UNAVAILABLE`; never fall back to `FIRST_USE`.

In WebFlux, never invoke blocking Redis on the event loop:

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import reactor.core.publisher.Mono;

final class ReactiveRedisNonceStore {
    private final ReactiveStringRedisTemplate redis;

    ReactiveRedisNonceStore(
            ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    Mono<ReplayClaim> claim(String key, Duration ttl) {
        return redis.opsForValue()
            .setIfAbsent(key, "1", ttl)
            .map(ok -> ok ? ReplayClaim.FIRST_USE
                          : ReplayClaim.ALREADY_USED)
            .switchIfEmpty(Mono.just(ReplayClaim.UNKNOWN))
            .onErrorReturn(ReplayClaim.UNKNOWN);
    }
}
~~~

**Mandatory:** callers of the reactive adapter must map `UNKNOWN` to **fail closed**, never using `onErrorReturn(FIRST_USE)`. These snippets only illustrate the conditional-set API; consistency and failover semantics of the Redis deployment must be tested independently.

## 19. JUnit 5: Testing Exact Replay and Nonce Poisoning

This test suite focuses on `HmacReplayGuard` logic and an atomic fake store within a single JVM:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class HmacReplayGuardTest {
    private static final byte[] SECRET =
        "test-only-hmac-secret"
            .getBytes(StandardCharsets.UTF_8);
    private static final Instant NOW =
        Instant.parse("2026-11-28T04:00:00Z");

    static final class FakeStore implements AtomicNonceStore {
        final Set<String> seen = ConcurrentHashMap.newKeySet();
        final AtomicInteger calls = new AtomicInteger();

        @Override
        public ReplayClaim claim(
                String id, String nonce, Duration ttl) {
            calls.incrementAndGet();
            return seen.add(id + ":" + nonce)
                ? ReplayClaim.FIRST_USE
                : ReplayClaim.ALREADY_USED;
        }
    }

    private HmacReplayGuard guard(AtomicNonceStore store) {
        return new HmacReplayGuard(
            SECRET, store, Clock.fixed(NOW, ZoneOffset.UTC),
            Duration.ofMinutes(5), Duration.ofMinutes(11));
    }

    private SignedEvidence evidence(String nonce) {
        // Unit fixture: verifies core MAC/claim.
        // Separate HTTP tests must build canonical raw requests.
        byte[] canonical = (
            "POST\n/api/orders\n2026-11-28T04:00:00Z\n" + nonce)
            .getBytes(StandardCharsets.UTF_8);
        return new SignedEvidence(
            "cred-k4", NOW, nonce, canonical,
            HmacReplayGuard.sign(SECRET, canonical));
    }

    @Test
    void firstUseAcceptedButExactReplayRejected() {
        FakeStore store = new FakeStore();
        var signed = evidence("nonce-test-001");

        assertEquals(ReplayAuthResult.ACCEPTED,
            guard(store).verify(signed));
        assertEquals(ReplayAuthResult.REPLAY,
            guard(store).verify(signed));
        assertEquals(2, store.calls.get());
    }

    @Test
    void wrongMacCannotConsumeNonce() {
        FakeStore store = new FakeStore();
        var signed = evidence("nonce-test-002");

        byte[] corrupted = signed.signatureBytes();
        corrupted[0] ^= 1;
        var invalid = new SignedEvidence(
            signed.credentialId(), signed.signedAt(),
            signed.nonce(), signed.canonicalBytes(), corrupted);

        assertEquals(ReplayAuthResult.INVALID_SIGNATURE,
            guard(store).verify(invalid));
        assertEquals(0, store.calls.get());
        assertEquals(ReplayAuthResult.ACCEPTED,
            guard(store).verify(signed));
        assertEquals(1, store.calls.get());
    }

    @Test
    void unknownStoreOutcomeFailsClosed() {
        AtomicNonceStore unavailable =
            (id, nonce, ttl) -> ReplayClaim.UNKNOWN;
        assertEquals(ReplayAuthResult.AUTHENTICATION_UNAVAILABLE,
            guard(unavailable).verify(evidence("nonce-test-003")));
    }

    @Test
    void expiredTimestampIsNotNonceTest() {
        Clock afterWindow = Clock.fixed(
            NOW.plus(Duration.ofMinutes(6)),
            ZoneOffset.UTC);
        FakeStore store = new FakeStore();
        HmacReplayGuard subject = new HmacReplayGuard(
            SECRET, store, afterWindow,
            Duration.ofMinutes(5), Duration.ofMinutes(11));

        assertEquals(ReplayAuthResult.INVALID_TIMESTAMP,
            subject.verify(evidence("nonce-test-004")));
        assertEquals(0, store.calls.get());
    }
}
~~~

**Limitations:** the fake store lacks TTL, replication, failover, and multi-node execution; the tests only verify local logic and MAC-before-claim ordering. Independent golden vectors/canonical contracts and HTTP integration tests are required to prove raw body/URI/timestamp/nonce are actually signed.

### Mutation Testing

If you intentionally mutate the verifier to:

~~~java
// Buggy mutation: omit replay guard.
if (validSignature) return ReplayAuthResult.ACCEPTED;
~~~

`firstUseAcceptedButExactReplayRejected` **must FAIL** on the second call. If you swap the order to claim before MAC, `wrongMacCannotConsumeNonce` **must FAIL**. This confirms tests genuinely detect the anti-pattern rather than merely asserting 401.

## 20. Concurrency: 100 Copies with the Same Signature

An attacker does not have to wait for R1 to respond; they can fire 100 copies concurrently. The following unit test demonstrates a local atomic fake, **not a substitute for distributed tests**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class HmacReplayConcurrencyTest {
    @Test
    void oneOfHundredParallelCopiesIsAccepted() {
        Set<String> used = ConcurrentHashMap.newKeySet();
        AtomicNonceStore store = (id, nonce, ttl) ->
            used.add(id + ":" + nonce)
                ? ReplayClaim.FIRST_USE
                : ReplayClaim.ALREADY_USED;

        byte[] secret = "test-only-parallel-key"
            .getBytes(StandardCharsets.UTF_8);
        Instant now = Instant.parse("2026-11-28T04:00:00Z");
        byte[] canonical = "unit-canonical"
            .getBytes(StandardCharsets.UTF_8);

        SignedEvidence proof = new SignedEvidence(
            "cred-k4", now, "nonce-parallel-001",
            canonical, HmacReplayGuard.sign(secret, canonical));
        HmacReplayGuard verifier = new HmacReplayGuard(
            secret, store,
            Clock.fixed(now, ZoneOffset.UTC),
            Duration.ofMinutes(5),
            Duration.ofMinutes(11));

        AtomicInteger pass = new AtomicInteger();
        IntStream.range(0, 100).parallel().forEach(i -> {
            if (verifier.verify(proof) == ReplayAuthResult.ACCEPTED) {
                pass.incrementAndGet();
            }
        });
        assertEquals(1, pass.get());
    }
}
~~~

E2E tests must send 100 real HTTP requests across multiple pods/gateways/regions, ensuring exactly one **authoritative FIRST_USE** within the advertised scope, zero principals/side effects on the remaining copies, and fail-closed behavior on any Redis `UNKNOWN`. Never treat "a single payment row in DB" as sufficient: business idempotency can mask authentication replay bugs.

## 21. Spring Security Servlet: Testing Through the Real HMAC Filter

In Spring Boot/Spring Security 6 on Servlet, missing replay protection often lives in `OncePerRequestFilter` or `AuthenticationProvider`. A test calling only `Mac.doFinal` bypasses the filter, entry point, and nonce store, missing bugs in the real flow.

~~~mermaid
sequenceDiagram
    participant C as MockMvc Client
    participant F as HmacAuthenticationFilter
    participant P as AuthenticationProvider
    participant N as Shared Replay Store
    participant B as PaymentService
    C->>F: Valid R1: K4, T1, N1, MAC1
    F->>P: parse + canonical + verify MAC
    P->>N: atomic claim (K4,N1)
    N-->>P: FIRST_USE
    P-->>F: authenticated principal
    F->>B: authorize + create payment
    B-->>C: 2xx or business result
    C->>F: R2 = exact copy of R1
    F->>P: MAC still valid
    P->>N: atomic claim (K4,N1)
    N-->>P: ALREADY_USED
    P-->>F: authentication failure
    F-->>C: generic 401 response
    Note over B: No second business call
~~~

### MockMvc Test Skeleton

~~~java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class MissingReplayProtectionMvcIT {
    @Autowired MockMvc mvc;
    @Autowired HmacTestSigner signer;
    @Autowired ReplayTestFixture fixture;

    @Test
    void sameSignedHttpRequestNeverExecutesBusinessTwice()
            throws Exception {
        fixture.clearReplayState();
        fixture.useFixedClock("2026-11-28T04:00:00Z");
        fixture.activateCredential("partner-a-prod-k004");

        byte[] body =
            "{\"paymentId\":\"p-101\",\"amount\":250000}"
            .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        String nonce =
            "77ae7eba-9be7-4b38-b5a7-a53a9f98a492";
        String signature = signer.sign(
            "POST", "/api/hmac/payments", body,
            "partner-a-prod-k004",
            "2026-11-28T04:00:00Z", nonce);

        // Two requests with identical signed fields/bytes;
        // do not re-sign the second time.
        var r1 = fixture.signedPost(
            "/api/hmac/payments", body, nonce, signature);
        var r2 = fixture.signedPost(
            "/api/hmac/payments", body, nonce, signature);

        mvc.perform(r1).andExpect(status().is2xxSuccessful());
        long commitsAfterFirst =
            fixture.businessCommitCount("p-101");

        mvc.perform(r2).andExpect(status().isUnauthorized());
        assertEquals(commitsAfterFirst,
            fixture.businessCommitCount("p-101"));
    }
}
~~~

This is an **integration test skeleton**: `HmacTestSigner` and `ReplayTestFixture` must be built by the project; Spring does not ship them. `Clock.fixed` and an isolated/reset nonce store are prerequisites; if the 2026 timestamp expires under wall-clock time, R1 may also return 401 and **the test will not prove replay**.

### Additional Servlet Tests Needed

- R1 passes with exact signed chars/bytes, R2 returns 401, controller is not called a second time.
- Nonce N is unclaimed on bad MAC; subsequent valid MAC with same N still succeeds as first-use.
- Body capture does not leave `@RequestBody` empty: read body once with bounded caching/replay.
- Duplicate signed headers, malformed Base64, raw URI encodings rejected per contract.
- Filter is not registered **twice** in both the Servlet container and `SecurityFilterChain`.
- `REQUEST`/`ASYNC`/`ERROR` dispatches do not double-claim the nonce within one logical request.
- `AuthenticationException` in the filter maps via `AuthenticationEntryPoint`, not solely `@RestControllerAdvice`.
- A `REVOKED` key K4 cannot create a principal even with a mathematically valid signature.

If a quota/rate limiter returns 429 before HMAC, never mistake that 429 for "the replay guard blocked it." Observe the internal claim result and a business spy.

## 22. Spring WebFlux: Replay Guard in the Reactive Security Chain

WebFlux uses `SecurityWebFilterChain`, `ReactiveAuthenticationManager`, and `ReactiveSecurityContextHolder`. The request body is a `Flux<DataBuffer>`, which can be one-shot and backed by pooled/direct memory. If computing HMAC over raw body, capture it with bounds and replay it downstream **only after auth passes**.

Illustrative flow:

~~~text
WebFilter
  -> validate headers/size
  -> bounded DataBuffer capture + raw-body digest
  -> canonical request bytes
  -> exact credential/key HMAC check
  -> timestamp window
  -> reactive atomic nonce claim (Redis)
       FIRST_USE -> Reactor authenticated context
       ALREADY_USED -> AuthenticationException
       UNKNOWN -> AuthenticationServiceException / 503
  -> authorization -> handler
~~~

Never do this:

~~~java
// WRONG: turns replay store error into first-use.
return replayStore.claim(key, ttl)
    .onErrorReturn(ReplayClaim.FIRST_USE);

// WRONG: fires separate subscribe to write nonce,
// authentication may proceed before claim completes.
replayStore.claim(key, ttl).subscribe();
return Mono.just(authenticatedPrincipal);
~~~

In Reactor, **compose** the claim into the chain via `flatMap` so the security decision completes only when the result is known. Never call `block()` on the Netty event loop. Pooled `DataBuffer` instances must be released on success/error/cancel; byte/concurrency limits must be set explicitly to prevent DoS ahead of the nonce guard.

### WebTestClient Integration Skeleton

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class MissingReplayProtectionWebFluxIT {
    @Autowired WebTestClient client;
    @Autowired HmacTestSigner signer;
    @Autowired ReplayTestFixture fixture;

    @Test
    void sameNonceAndSignatureIsRejectedOnSecondCall() {
        fixture.clearReplayState();
        fixture.useFixedClock("2026-11-28T04:00:00Z");

        String body = "{\"paymentId\":\"p-201\"}";
        String timestamp = "2026-11-28T04:00:00Z";
        String nonce =
            "34dc41b1-2911-4bc5-900a-37af5ef75598";
        String signature = signer.sign(
            "POST", "/api/hmac/payments",
            body.getBytes(java.nio.charset.StandardCharsets.UTF_8),
            "partner-a-prod-k004", timestamp, nonce);

        send(body, timestamp, nonce, signature)
            .expectStatus().is2xxSuccessful();
        send(body, timestamp, nonce, signature)
            .expectStatus().isUnauthorized();
        fixture.assertOneBusinessCommit("p-201");
    }

    private WebTestClient.ResponseSpec send(
            String body, String timestamp, String nonce,
            String signature) {
        return client.post()
            .uri("/api/hmac/payments")
            .header("Content-Type", "application/json")
            .header("X-Client-Id", "partner-a")
            .header("X-Key-Id", "partner-a-prod-k004")
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Signature", signature)
            .bodyValue(body)
            .exchange();
    }
}
~~~

This test skeleton needs project-specific signer/fixture and clock injection; it will not compile standalone without them. Do not assert only HTTP 401: verify **no principal/context is created on replay**, zero second side effects, Redis claim result `ALREADY_USED`, and zero pooled buffer leaks.

### WebFlux Cancellation/Errors

If the client disconnects mid-body, the verifier must not claim the nonce before receiving and verifying **all signed bytes**. If the body was verified and the nonce claim succeeded yet the response cancels afterward, the nonce record must remain; the client retries with a fresh nonce and proper idempotency. Never roll back a nonce to rescue a canceled response.

## 23. Gateway/Proxy: Where Anti-Patterns Multiply

### Architecture A — Gateway Verifies HMAC

The gateway receives external requests, verifies HMAC, and claims the nonce. The backend trusts the principal via **mTLS/trusted workload identity or an internal signed assertion** with issuer/audience/expiry/method/target/body binding. If the backend also claims **the exact same client nonce** in the same namespace, R1 will trigger a false replay.

~~~text
Internet Client -> Gateway HMAC + nonce FIRST_USE
                -> signed internal assertion / mTLS
                -> Backend checks assertion + authorization
                -> business
~~~

Tests must prove:

- Exact replay R2 through Gateway B is rejected even when R1 went through Gateway A.
- Gateway never mints internal assertions when MAC or nonce fails.
- Client-supplied `X-Authenticated-Client`/`X-Original-URI` headers from the Internet are stripped/rejected.
- Direct backend access bypassing the trusted gateway is blocked.
- Internal assertions may require their **own** replay `jti`/nonce, never reusing the client nonce namespace.

### Architecture B — Backend Verifies HMAC

The gateway forwards the request; the backend uses the exact credential secret and shared nonce store. Clarify whether signed canonical bytes use the raw **external URI** or the post-rewrite internal URI.

| Proxy behavior | Impact |
| --- | --- |
| `/public/v1/payments` → `/internal/payments` | URI signature mismatch unless contract agrees |
| Query reordering/duplicate queries | Changes canonical target when signing raw query |
| Percent-encoding normalization | `%2F`/`%2f`, `+`/`%20` may differ in bytes |
| HTTP/2 → HTTP/1.1 | Header names/pseudo-headers/raw target handling differ |
| gzip decompression | Body digest can differ |
| JSON transformation | Raw body bytes changed |
| Duplicate signed headers | Proxy and app may pick different first/last values |
| Backend ingress bypass | May skip HMAC/replay middleware |

**Dangerous false-positive:** R1 with valid secret through the gateway returns 401 due to path rewrite, and R2 also returns 401. Looking only at R2 tricks the team into thinking replay was blocked. Require a **positive R1 along the exact same route** before concluding anti-replay works.

### Multi-Region Guarantees

If each region has its own replay store while a credential can hit both, the same signed request can be accepted twice. Explicitly define global consistency vs. credential region-binding. DNS/load-balancer failover is also a region change that must be tested.

## 24. Retries, Idempotency, and the Limits of Replay Protection

A client might send a valid R1 that the server processes, only for the HTTP response to drop. If the client resends **the exact R1** with the same nonce/signature, the replay guard must reject it. That is the right security behavior, yet clients still need a safe way to retry business operations.

~~~text
Business intent: CREATE_PAYMENT(paymentId=p-101)
Idempotency-Key: intent-p-101

Attempt 1:
  timestamp=T1, nonce=N1, signature=MAC(K,canonical1)
  server may have committed, client times out

Attempt 2 per protocol:
  timestamp=T2, nonce=N2 (fresh), signature=MAC(K,canonical2)
  Idempotency-Key remains intent-p-101
  service returns same business result or handles conflict per policy

Replay attack:
  timestamp=T1, nonce=N1, signature and body untouched
  authentication rejected because nonce is USED
~~~

### Separate the Two Stores

| Store | Logical key | Purpose |
| --- | --- | --- |
| Replay store | Trusted credential/client scope + signed nonce | One-time authentication evidence |
| Idempotency store | Principal + tenant + action + idempotency key + request binding | Prevent duplicating one business intent |
| Business transaction/outbox | Transaction ID / event ID | DB and side-effect consistency |

`Idempotency-Key` should be HMAC-signed or bound to principal, tenant, action, and body digest per contract. Reusing an idempotency key with a different payload must be rejected (e.g., 409) per contract, never returning the old payload's result.

**Never delete nonces on controller 500, authorization 403, or client timeout.** Side effects may have occurred before the error; deleting the nonce reopens replay of the old request. After authentication is accepted, client retries need a **fresh nonce** plus business idempotency.

### GET Needs a Threat Model Too

A safely designed side-effect-free GET carries less risk of duplicating transactions than POST, yet **a signed GET request can still be replayed to exfiltrate data** while the signature remains valid. Do not enable anti-replay only on POST if policy requires one-time evidence on sensitive read routes. If choosing **reusable signed URLs** with expiration instead of one-time HMAC, that is a **different protocol** with an explicitly published threat model, audience, scope, and TTL—do not call it one-time replay protection.

## 25. Authentication Differs from Authorization, Even When Replay Is Blocked

Credential K4 may authenticate principal `partner-a` belonging to `tenant-a`. A valid HMAC and fresh nonce prove only fresh, valid authentication proof; they do not prove permission for every tenant/resource.

~~~mermaid
flowchart TD
    A["Request with K4 and requested tenant-b"] --> B["Exact registry lookup K4"]
    B --> C["HMAC + timestamp + nonce first-use?"]
    C -->|No| X["401/503 authentication"]
    C -->|Yes| D["Trusted principal partner-a"]
    D --> E{"Does partner-a have grant for tenant-b?"}
    E -->|No| Y["403/404 authorization"]
    E -->|Yes| F["Business handler"]
~~~

**Related anti-pattern:** after adding a nonce store, developers treat any authenticated request as authorized for requested tenant `X-Tenant-Id`. Signing a tenant header protects **claim integrity**, not grants. Effective tenant must be resolved from principal/credential registry, delegations, and resource ownership.

Tests must separate:

- R1 valid MAC/fresh nonce, tenant-a granted → business allowed.
- R2 exact replay tenant-a → authentication rejected.
- R3 valid MAC/fresh nonce, tenant-b not granted → authorization rejected, no tenant-b data.
- R4 change tenant-a→tenant-b keeping MAC → signature mismatch if tenant is signed.
- R5 revoked key with valid signature → authentication rejected.

If authorization runs after nonce claiming, R3 consumes the nonce despite returning 403. Document this clearly in the client contract so retries behave properly.

## 26. Error Semantics, Logs, and Privacy When Blocking Replay

An API can expose generic authentication errors publicly:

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
  "requestId": "req-a912"
}
~~~

This response is **illustrative**. `WWW-Authenticate: HMAC realm="api"` applies only if the application has **defined its own HMAC challenge scheme**; Spring Security does not provide a standard HMAC challenge out of the box for all APIs.

| Error | Nature | Suggested public status |
| --- | --- | --- |
| Wrong HMAC/unknown key | Authentication failed | Generic 401 |
| Timestamp outside acceptance window | Authentication failed | Generic 401 |
| Nonce already used | Replay rejection | Generic 401 |
| Nonce store timeout/unknown | Insufficient authentication proof | 503, fail closed |
| Body exceeds limit | Request too large to verify | 413 |
| Invalid/duplicate headers | Malformed security input | 400 or 401 per API contract |
| Valid MAC and nonce, missing tenant permission | Authorization denied | 403/404 per policy |
| Same idempotency key, different body | Business conflict | 409 per contract |

**Avoid overly granular public error details** that let attackers probe credential existence, nonce state, or secret versions. Internal reason `REPLAY_DETECTED` is valuable for testing/monitoring, but should not be exposed to unauthenticated clients.

### Never Log

- Raw secrets, key material, or vault responses.
- Full HMAC signatures, raw request bodies, or full canonical requests holding sensitive data.
- Timestamp+nonce+signature+body together in a way that allows reconstructing a signed request.
- Key IDs, client IDs, or tenant IDs as high-cardinality **metric labels**.
- Full queries/tokens in HTTP tracing.

In ACL-protected audit logs, you may record correlation ID, route group, contract version, pseudonymized credential revision, and internal reason enum. Never assert "request replayed" with certainty when only timestamp expiration is known; that is a **freshness reject**, not proof the request was previously used.

## 27. Monitoring: Detecting Replay and Implementation Bugs

Logical metrics (illustrative names) should use bounded labels:

~~~text
hmac_authentication_attempts_total{
  route="payments", result="invalid", reason="replay"
}

hmac_nonce_claims_total{
  operation="claim", outcome="already_used"
}

hmac_authentication_attempts_total{
  route="payments", result="unavailable", reason="nonce_store"
}
~~~

Never use raw nonces, key IDs, client IDs, tenant IDs, full paths, full signatures, or request IDs as Prometheus labels. Routes should be **route templates/allowlists**, never raw URIs.

### Signals to Watch

| Signal | Hypothesis | Further check |
| --- | --- | --- |
| Replay rejections spike after SDK release | Client retrying with same nonce | Check retry policy, SDK signing |
| Replays spike after filter config change | Double filter registration | Observe single request claimed twice |
| Replays appear only on Gateway B | Differing namespaces/clocks | Cross-gateway contract tests |
| 401 spikes after proxy rewrite | Canonical mismatch | Positive signed vector over same route |
| K3 requests accepted after revocation | Stale policy cache | Revocation propagation test |
| Nonce store `UNKNOWN` spikes | Redis issue | Fail-closed outcomes, latency/failover |
| Duplicate side effects despite low replay metrics | Missing replay guard/wrong scope | DB/outbox events and signed request IDs |
| p99 HMAC latency spikes | Body capture/Redis latency | Bounded buffers, stage timers |

**A replay spike does not automatically prove an attack.** It can stem from client retries with the same nonce, clock drift, load balancers, or double filters. Investigate via controlled correlation without exposing raw signatures in dashboards.

### Actionable Alerts

- A synthetic exact-replay probe is accepted a second time.
- A replayed request produces a second business side effect.
- Nonce store errors while routes return 2xx (fail-open indicator).
- Revoked key still authenticates.
- Replay TTL is shorter than timestamp acceptance policy.
- Multi-node/region concurrent replay produces more than one `FIRST_USE`.
- Gateway and backend claim different namespaces when global policy is required.
- Body-size limits are bypassed before HMAC verification.

## 28. Detecting and Fixing the Anti-Pattern in Live Systems

Never switch on a new Redis nonce guard across all traffic without accounting for client retries, canonicalization, and rollout; doing so can trigger massive 401 outages despite sound security goals.

### Phased Remediation Plan

| Phase | Action | Passing evidence |
| --- | --- | --- |
| 0. Inventory | List all HMAC-protected routes/gateways/client SDKs | No protected endpoint missed |
| 1. Threat model | Define signed fields, timestamp window, audience, key scope | Versioned signing contract |
| 2. Golden vectors | Verify canonical method/URI/headers/body/timestamp/nonce | Byte-level signer/verifier parity |
| 3. SDK prep | Fresh nonce per HTTP attempt, UTC timestamp, sign exact fields | Client conformance tests |
| 4. Store deployment | Redis/shared atomic claim, sufficient TTL, HA/failover controls | Multi-node and fault-injection tests |
| 5. Shadow metrics | Record nonce reuse/dry-run **without blocking production claims** | Zero side effects, privacy-safe |
| 6. Canary enforce | Enable replay guard per route/credential cohort **server-side** | Positive + exact replay + wrong-MAC tests |
| 7. Expand | Expand as side-effect invariants/latency meet targets | No unexplained critical failures |
| 8. Enforce | Mandate nonces on all protected routes per policy | Synthetic replay always rejected |
| 9. Retire old path | Remove timestamp-only/fail-open fallbacks | No bypass routes remain |
| 10. Operate | Rotation/revocation, dashboards, runbooks | Security alerts + CI regressions |

**Critical note for legacy clients:** if HMAC V1 does not sign the nonce, merely adding a Redis store checking the nonce header **does not solve it** because an attacker can swap the nonce while keeping the MAC valid. You must **upgrade the signing contract version**, update SDKs to bind nonces into MACs, and plan key/suite rotation if needed. Permitting two contracts during overlap must follow **exact version/key/route policy**, never trying every verifier/algorithm until one accepts.

### Emergency Mitigation

When seeing active replay or repeated side effects:

1. Block/throttle affected routes and credentials within authorized scope.
2. If secrets may have leaked, **revoke/rotate** per incident response; anti-replay cannot save leaked-key signing.
3. Verify rate limiting, body-size limits, and operational fail-closed posture.
4. Reconcile DB/outbox/payments, halt duplicate effects, and support recovery.
5. Preserve evidence safely (request IDs, audits) without spreading full secrets/signatures.
6. Recover using a versioned signed-nonce contract + atomic store; run E2E before reopening.

### Never "Migrate" with Two Verifiers OR'd Together

When moving from legacy timestamp-only to nonce-based V2, writing `legacyPass || v2Pass` allows a V2 request rejected for replay to be "rescued" by the legacy path. Select the verifier strictly by **policy-allowed suite/version** bound into the MAC; never fall back automatically when V2 fails.

## 29. Anti-Pattern Test Matrix for "No Replay Protection"

| ID | Scenario | Expected |
| --- | --- | --- |
| AR-01 | Valid-MAC request, fresh nonce N | First use accepted |
| AR-02 | Exact copy of AR-01 immediately within window | Replay rejected |
| AR-03 | Same copy over a new connection | Replay rejected |
| AR-04 | Exact copy through another gateway | Replay rejected within same scope |
| AR-05 | Exact copy through another instance | Replay rejected |
| AR-06 | 100 concurrent requests with same signature | At most one `FIRST_USE` |
| AR-07 | Bad MAC, fresh nonce N | Rejected, N not claimed |
| AR-08 | AR-07 followed by valid MAC with same N | First-use accepted |
| AR-09 | Nonce altered after signing, keeping MAC | Signature mismatch |
| AR-10 | Timestamp altered after signing | Signature mismatch |
| AR-11 | Signed method/URI/query altered | Signature mismatch |
| AR-12 | Signed raw body/header altered | Signature mismatch |
| AR-13 | Valid timestamp yet R2 replayed | Rejected **because of nonce**, not expiration |
| AR-14 | Timestamp too old | Rejected by freshness, isolated test |
| AR-15 | Timestamp too far in future | Reject |
| AR-16 | Timestamp at ±W boundary | Exact inclusive/exclusive policy |
| AR-17 | Missing or malformed nonce | Rejected before state write |
| AR-18 | Random nonce without state storage | Replay test must FAIL |
| AR-19 | Nonce header excluded from signature | Tampered nonce test must FAIL |
| AR-20 | Timestamp header excluded from signature | Tampered timestamp test must FAIL |
| AR-21 | Nonce check via GET then SET | Concurrency test detects double-accept |
| AR-22 | Local per-node nonce `HashSet` | Cross-node test must FAIL |
| AR-23 | Redis `SET NX` + TTL under concurrency | Single claim succeeds |
| AR-24 | Redis command timeout before write | Fail closed, no business execution |
| AR-25 | Redis commits yet ACK lost | `UNKNOWN`, no business execution |
| AR-26 | Redis failover loses write | Detects guarantee violation |
| AR-27 | Redis eviction prior to TTL | Request must not be re-accepted |
| AR-28 | TTL shorter than active signature lifetime | TTL test must FAIL |
| AR-29 | Signed timestamp at future edge | TTL sufficiently covers window |
| AR-30 | Reuse nonce on same credential with new body and MAC | Rejected within retention scope |
| AR-31 | Nonce reuse across K3/K4 | Matches scope/key rotation contract |
| AR-32 | Nonce reuse across V1/V2 | No policy bypass across suites |
| AR-33 | Claim K4 yet signed with K3 secret | Rejected, no fallback |
| AR-34 | K3 REVOKED, valid MAC | Reject |
| AR-35 | Client disabled, valid MAC | Reject |
| AR-36 | Valid HMAC yet tenant-b lacks grant | Authorization denies, no leak |
| AR-37 | Requested tenant header altered keeping MAC | Signature/binding rejection |
| AR-38 | Spring MVC R1 accepted, R2 401 | Business handler runs only once |
| AR-39 | Double filter registration | R1 does not double-claim nonce |
| AR-40 | Servlet `ASYNC`/`ERROR` dispatch | No false replay |
| AR-41 | Spring WebFlux R1 accepted, R2 401 | No principal/context leak |
| AR-42 | WebFlux `DataBuffer` error/cancel | Released properly, no claim before MAC |
| AR-43 | WebFlux reactive Redis timeout | Fail closed, never blocks event loop |
| AR-44 | Gateway external/internal URI rewrite | Positive R1 passes contract, R2 replay rejected |
| AR-45 | HTTP/1.1↔HTTP/2 and query ordering | Byte-level canonical parity |
| AR-46 | gzip/JSON transform after signing | Rejected or transformed per contract |
| AR-47 | Client spoofs gateway identity header | No bypass |
| AR-48 | Direct backend route bypassing gateway | Blocked by trust policy |
| AR-49 | Business 500 after nonce claim | Nonce remains USED |
| AR-50 | HTTP timeout followed by identical retry of R1 | Replay rejected |
| AR-51 | Retry with fresh nonce + old idempotency key | No duplicate business effect |
| AR-52 | Same idempotency key, different payload | Business conflict |
| AR-53 | Payment idempotency stops duplicates while replay guard is off | Authn regression test must FAIL |
| AR-54 | Signed GET of sensitive data replayed | Matches one-time vs. reusable-token contract |
| AR-55 | Public response leaks nonce/key existence | Privacy/security test FAILS |
| AR-56 | Logs contain raw body + full signature | Security test FAILS |
| AR-57 | Nonce store unavailable yet HTTP 2xx | Test FAILS: fail-open |
| AR-58 | New route missing HMAC filter | Synthetic negative probe detects bypass |
| AR-59 | Primary V2 replay rejected yet legacy fallback passes | Test FAILS: downgrade |
| AR-60 | Multi-region active-active with same credential | Global/region guarantee matches policy |

### Grouping the Test Suite by Layer

- **Unit:** AR-01–20, AR-30–35, AR-49; fake `Clock`/atomic store and mutation tests.
- **Integration:** AR-21–24, AR-36–43, AR-49–53; Spring Security, Redis, DB/outbox.
- **Distributed/fault injection:** AR-04–06, AR-25–29, AR-44–48, AR-60.
- **Security regression:** AR-47–48, AR-54–59; authz, logs/privacy, and policy downgrade.

What matters is not a large test count, but that **every assertion confirms the exact failure mode**, backed by positive controls and real side-effect/trust-boundary verification.

## 30. Exercise: Why Does the Current Test PASS While the System Remains Vulnerable to Replay?

An integration team writes:

~~~java
@Test
void rejectsOldHmacRequest() throws Exception {
    mockMvc.perform(post("/api/hmac/payments")
            .header("X-Key-Id", "partner-a-prod-k004")
            .header("X-Timestamp", "2025-01-01T00:00:00Z")
            .header("X-Nonce", "nonce-test")
            .header("X-Signature", "invalid-signature"))
        .andExpect(status().isUnauthorized());
}
~~~

The team claims: "We have timestamp, nonce, and a 401 test, so replay is prevented." Yet the test has an **expired timestamp**, a malformed signature, no valid registry/secret/canonical body, and **never sends the request a second time**. A verifier checking only expired timestamps or malformed syntax would also PASS.

Answer these questions:

1. Why does the test above fail to prove the replay guard works?
2. What positive control R1 is needed to rule out an always-401 verifier or broken signer?
3. Which fields must R2 keep **identical to R1**?
4. Why must R2 still be rejected despite having a valid MAC?
5. How do you assert R2 was rejected due to nonce `ALREADY_USED`, rather than timestamp expiration?
6. If only an invalid MAC and fresh nonce N are sent, may the replay store record N?
7. Why does `SET NX PX` differ from `exists→set`?
8. With symmetric W=5 minutes, why can a 5-minute TTL be insufficient?
9. Can R2 through Gateway B bypass protection if A/B use local nonce stores?
10. When Redis drops an ACK, may the caller let the request proceed?
11. When R1 commits a payment yet the client times out, how should the client retry without weakening anti-replay?
12. Does a valid HMAC automatically grant `tenant-b` access?
13. Can a revoked key K3 with a mathematically valid MAC be accepted?
14. If legacy V1 does not sign the nonce, is merely adding a Redis claim on the nonce header secure enough?

**Hands-on guidance:** create an ACTIVE K4 test credential and an independent signer signing real canonical bytes (method, raw URI/query, headers, raw body hash, timestamp, nonce) with a fixed `Clock`. Send R1 and assert pass + `FIRST_USE` + one business effect. Send exact copy R2 within the same window and assert 401 + `ALREADY_USED` + zero second business effects. Send bad MAC with N3 followed by valid MAC with N3 to catch nonce poisoning. Repeat across multi-node, Redis timeout, key rotation, gateway, and tenant grant tests.

## 31. Checklist to Eliminate the "No Replay Protection" Anti-Pattern

- [ ] HMAC request contract is versioned and accurately signs method, URI/query, relevant signed headers/body digest, key ID, timestamp, and nonce.
- [ ] Shared secrets have high entropy, are independent per credential/environment, and live in an IAM-controlled secret manager with rotation.
- [ ] Server performs exact key ID lookup; credential is ACTIVE, not REVOKED, and matches principal/audience.
- [ ] Timestamp is signed and validated for grammar and window using a controlled `Clock`.
- [ ] Nonce is signed, obeys length/format/uniqueness policies, and is freshly generated per attempt.
- [ ] HMAC verifier does not merely check nonce format, performing an **atomic first-use claim**.
- [ ] Replay scope is computed from trusted credential/client identity, never arbitrary self-asserted tenant/headers.
- [ ] Nonce is claimed **only after a valid MAC**, preventing nonce poisoning.
- [ ] Replay store performs conditional insert-if-absent + TTL in one atomic operation, never GET then SET.
- [ ] TTL covers the entire period a signature remains valid, including future-edge timestamps and clock skew.
- [ ] Redis/shared store meets consistency and failover guarantees across multiple nodes/regions.
- [ ] Store timeouts/UNKNOWN/evictions never cause fail-open behavior or unsafe local fallbacks.
- [ ] Gateway and backend do not claim the same client nonce twice; internal assertions have their own trust/replay policies.
- [ ] Server never tries other keys/algorithms/canonical versions on MAC failure and never revives revoked keys.
- [ ] Servlet filter is not double-registered; body capture is bounded and controllers receive exact verified raw bytes.
- [ ] WebFlux `DataBuffer` is released on complete/error/cancel; reactive nonce claims are composed without blocking the event loop.
- [ ] Valid-MAC/fresh-nonce R1 traverses the exact same route/verifier as a positive control.
- [ ] Exact signed copy R2 is rejected **while the timestamp is still valid**.
- [ ] Internal reason/claim state proves replay rejection, not merely 401.
- [ ] R2 creates no principal, invokes no business handler, and causes zero second DB/outbox/queue side effects.
- [ ] Wrong-MAC with fresh nonce does not consume the nonce; subsequent valid-MAC still succeeds as first-use.
- [ ] Concurrency of 100 requests, multiple pods/gateways, and Redis failover are tested.
- [ ] Tampering with signed timestamp/nonce/key ID/suite/tenant is detected per contract.
- [ ] Nonces are never cleared due to authorization denials, handler 500s, or post-authentication timeouts.
- [ ] Client retries use fresh nonces/signatures paired with a separate business idempotency key.
- [ ] Passing HMAC never automatically grants tenant/action/resource permissions; authorization is separate.
- [ ] Public errors do not disclose secrets, key existence, nonce states, or full canonical bytes.
- [ ] Metrics/logs are low-cardinality and contain no full signatures, bodies, or raw secrets.
- [ ] Synthetic replay probes detect new routes missing the HMAC filter or legacy fallbacks.
- [ ] Migrating from timestamp-only/unsigned-nonce upgrades the contract, SDKs, store, and rolls out via canary.
- [ ] Incident runbooks cover locking compromised credentials, reconciling side effects, and verifying policy across all regions.
- [ ] All tests use sandbox credentials—never replay real HTTP requests from production partners.

**"No replay protection" is a security anti-pattern even when HMAC is computed completely accurately.** A request with a valid MAC proves signed data was unaltered and its creator possessed the secret; it **does not prove the request has never been used**. Eliminating this flaw requires signed timestamps/nonces, a replay store with atomic claims and sufficient TTL, fail-closed handling on uncertain state, and maintaining exact key lookup, canonical contracts, gateway trust, and separate authorization. Once implemented, the decisive proof is **valid R1 accepted exactly once and identical R2 rejected prior to any side effect**.
