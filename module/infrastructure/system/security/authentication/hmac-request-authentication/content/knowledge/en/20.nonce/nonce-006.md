# Nonce Expiration

In HMAC-based HTTP request authentication, a **nonce** (*number used once*) is a value attached to a request to help the server detect **replay** of a previously signed request. Unlike the HMAC signature itself, a nonce does not verify integrity on its own; it must be **included in the signed canonical request** and tracked by the server using an atomic state store.

**Nonce expiration** is the policy defining **how long the server must remember that a nonce has been used**. Retention duration must not be chosen arbitrarily or mechanically equated with a cache TTL. Deleting a nonce too early can allow a **signed request still inside its valid timestamp window** to be accepted a second time. Retaining it too long increases memory cost, risks overloading the replay store, and complicates operations.

This lesson belongs to the **Nonce** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module designs HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, and/or body per signing contract; it also covers key rotation management, proxy/gateway testing, and separating authentication from authorization.

> **Core principle:** A used nonce must remain remembered **throughout the entire period during which any replay of the corresponding signed request could still pass freshness checks**. Letting a key expire in Redis is safe only when the request has also **exhausted any possibility of acceptance under timestamp/key policies**, accounting for clock skew and deployment constraints.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **nonce uniqueness**, **nonce lifetime**, **request timestamp freshness**, **cache TTL**, and **idempotency**.
2. Explain why successful HMAC verification does not prevent replay on its own.
3. Derive the acceptance window of a signed timestamp and compute the corresponding nonce retention bound.
4. Catch the bug of **setting TTL equal to max-age while ignoring allowed future skew**.
5. Design replay key namespaces by audience and credential/key ID to prevent collisions or cross-service bypasses.
6. Use **atomic insert-if-absent with expiration** in a shared state store.
7. Write Java 17 code to validate timestamps, nonce format, expiration policies, and edge cases.
8. Handle clock drift, multiple nodes, Redis eviction, store outages, retries, and key rotation.
9. Build unit tests, concurrency tests, and end-to-end tests through a gateway while keeping authentication separate from authorization.

## 2. Where Nonces Sit in a Signed HTTP Request

An illustrative HTTP request:

~~~http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-k3
X-Timestamp: 1800000030
X-Nonce: 6bfb21974a08417199273b09ca49a3ec
X-Signature: <hmac-sha256-base64url-tag>

{"orderId":"order-42","amount":125000}
~~~

An illustrative canonical request built from method, canonical path/query, signed headers, audience, and body digest:

~~~text
HMAC-REQUEST-V1
POST
/v1/orders
currency=VND
audience:orders-api
content-type:application/json
x-key-id:partner-a-k3
x-timestamp:1800000030
x-nonce:6bfb21974a08417199273b09ca49a3ec
body-sha256:<sha256-of-raw-body-hex>
~~~

Lines are joined with LF, UTF-8 encoded, and HMAC signs the **exact canonical request bytes** per contract. `X-Signature` holds the output tag and does not appear inside the canonical bytes that produce that tag.

**Because both timestamp and nonce are signed**, an attacker cannot simply swap `X-Nonce` or `X-Timestamp` on a captured request and keep the same HMAC tag valid.

However, if the attacker resends the **entire** old request without changing a single byte, the HMAC still matches. To detect this, the server needs a replay store recording that **this nonce has already been accepted**.

### 2.1. A nonce is not a secret

Under the example contract:

- The client generates **16 random bytes** from a CSPRNG.
- The client encodes them into **32 lowercase hex characters**.
- The server checks the exact format.
- The nonce sits in signed metadata, visible on the HTTP request.
- The nonce must be **unlikely to collide within the credential scope and validity window**, not necessarily secret.
- A nonce becomes marked as "used" only when the server **successfully writes** it to the replay store per policy.

Having a nonce string look random does not prove it has never been used before. The server must track usage.

### 2.2. Nonces and timestamps complement each other

| Mechanism | What It Blocks | What It Cannot Solve Alone |
| --- | --- | --- |
| HMAC of canonical request | Tampering with signed method/URI/headers/body without the secret | Verbatim replay of the request |
| Signed timestamp | Requests that are too old or too far in the future | Replay inside the time window |
| Signed nonce + replay store | Repeated requests carrying the same nonce inside the retention scope | New requests with fresh nonces repeating a business action |
| Idempotency store | Executing the same event/operation multiple times by business key | Does not replace HMAC authentication |
| Authorization | Whether the principal is allowed to act on the resource | Does not protect tags or replay on its own |

**Nonce expiration** is the bridge between timestamp freshness and replay store TTL.

## 3. What Is Nonce Expiration?

Once a signed request passes HMAC verification and freshness checks and is accepted, the server writes a replay key:

~~~text
namespace: audience + keyId
nonce:     6bfb21974a08417199273b09ca49a3ec

replayKey: hmac-nonce:v1:orders-api:partner-a-k3:<nonce>
value:     seen
expiry:    decided by server
~~~

If another request uses the same replay key **before the record expires**, the server rejects it as a replay.

Once the replay record expires and is purged, the state store may treat the nonce as "unseen". At that point, the system **stops old requests only if freshness/key policies already guarantee the request can no longer be accepted**.

There are thus two separate time conditions:

1. **Request validity window:** Until when can the timestamp/credential still make the request valid?
2. **Nonce retention window:** Until when does the server keep the replay record blocking reuse of the same nonce?

A safe policy ensures the retention window **covers the entire request validity window after first use**, rather than ending before it.

### 3.1. Distinguishing three expiration concepts

| Term | When It Ends | Effect |
| --- | --- | --- |
| **Timestamp freshness** | When the timestamp falls outside the request age window | Prevents accepting signed requests that are too old/future |
| **Nonce retention / TTL** | When the replay store is allowed to forget a recorded nonce | Prevents reusing the same nonce while still valid |
| **Credential expiration** | When a key record expires or is revoked | Stops a credential from authenticating further requests |

A Redis key's TTL expiring does not mean the request automatically became invalid earlier; conversely, if a timestamp has expired, the request must be rejected **even after the replay key has been deleted**.

## 4. Time Model: Max-Age and Future Skew

Definitions:

- `t_s`: the request's signed timestamp, in Unix seconds.
- `t_now`: the server clock at verification time, also in Unix seconds.
- `A`: maximum accepted request age (**max past age**), e.g., 300 seconds.
- `F`: maximum allowed future drift (**max future skew**), e.g., 30 seconds.
- `M`: safety margin for inter-node clock skew, processing latency, and TTL/implementation tolerances.

A common freshness policy:

\[
t_{\mathrm{now}}-A \le t_s \le t_{\mathrm{now}}+F
\]

Equivalently, for **a fixed signed timestamp**:

\[
t_s-F \le t_{\mathrm{now}} \le t_s+A
\]

That means a request can be accepted from the moment the server sees it **not too far in the future** until the moment the server sees the timestamp as **not too old**.

**Key point:** The span during which a signed timestamp can remain inside the freshness window lasts at most roughly:

\[
A+F
\]

measured from the earliest edge of the window to the latest edge. Consequently, keeping a nonce for exactly `A` seconds from first acceptance **may not be enough**.

### 4.1. Concrete example: a 300-second TTL is not enough

Suppose:

~~~text
maxPastAge       A = 300 seconds
maxFutureSkew    F = 30 seconds
serverNow        t0 = 1_800_000_000
signedTimestamp ts = 1_800_000_030
~~~

At time `t0`, the request's timestamp is **30 seconds in the future**, right at the acceptance limit.

The request will continue passing freshness checks until:

~~~text
lastFreshServerTime = ts + A
                    = 1_800_000_330
~~~

If the nonce is first recorded at `t0` with a TTL of only **300 seconds**:

~~~text
nonce record expires at 1_800_000_300
request freshness ends at 1_800_000_330
~~~

A **30-second gap** opens during which:

- The replay record has already expired.
- The signed request still lies inside the accepted timestamp window.
- The original request's HMAC still matches.
- Checking only "is the nonce currently in Redis?" lets a replay slip through.

This is a **premature nonce expiration** bug.

### 4.2. Sufficiently long TTL in the example

A simple policy:

~~~text
maxPastAge           = 300 seconds
maxFutureSkew        = 30 seconds
safetyMargin         = 30 seconds
nonceRetentionTtl    = 360 seconds
~~~

If the nonce is recorded at `t0`, the key remains stored until roughly `t0 + 360`, past the point where the signed timestamp can pass freshness in this example (`t0 + 330`).

**360 seconds is only an illustrative value**, not a universal safe number for every API. Always measure clock drift, time sources, actual key TTL behavior, and your system's operational bounds before selecting retention.

### 4.3. Conservative formula for choosing a fixed TTL

When a request is accepted at `t_s ≤ t_now + F` and stays fresh until `t_s + A`:

\[
\text{nonceTtl} \ge A + F + M
\]

This gives a **conservative fixed TTL** measured from the time the nonce is written, provided `M` covers clock skew across nodes/stores and related implementation variances.

A tighter alternative computes the **nonce retention deadline** from the signed timestamp:

\[
\text{retainUntil} \ge t_s+A+M
\]

and converts that deadline into a positive TTL at write time. However, you must handle overflow, inclusive bounds, clock differences, and latency between verification and store write. For ordinary APIs, a fixed TTL with a safety margin can be simpler and easier to audit.

### 4.4. Never take TTL from a client-supplied header

Do not do this:

~~~text
X-Nonce-TTL: 5
server.SET(replayKey, seen, EX 5)
~~~

An attacker could demand deleting the nonce earlier than the signed request remains valid. Even if that TTL field were signed, a client holding the secret could deliberately sign an overly short value; **the server must enforce its own minimum retention policy**.

If a contract supports a signed `expiresAt`, the server must still validate syntax, maximum lifetime, algorithm/key policy, and clock bounds before using it to adjust retention.

## 5. Inclusive Boundaries and the Final Second

Checks like:

~~~text
ts >= now - A
ts <= now + F
~~~

typically use **equality**, meaning requests right on the boundary remain valid. When `now = ts + A`, the request still passes freshness; only once the clock crosses the boundary is it rejected.

Therefore, never design assuming "nonce expires at exact `ts + A` and is guaranteed safe" if policy permits requests at that exact timestamp or clocks/expiries have differing resolutions.

Add a safety margin to avoid off-by-one bugs, clock drift, and differences between integer Unix seconds and fractional time. Never rely on the store deleting keys down to the exact nanosecond; many systems apply second/millisecond TTL resolution and run expiration against the store's own clock.

### 5.1. Overflow-safe window comparisons

Directly computing `now - A` or `now + F` on unbounded `long` values can overflow on abnormal inputs.

A clean helper should:

- Reject negative timestamps if the contract allows only non-negative Unix epoch seconds.
- Parse timestamps as canonical decimals, rejecting `+`, whitespace, or millisecond values mistaken for seconds.
- Guard addition/subtraction against large numbers.
- Compute using `Instant`/`Clock` or bounded integers, never local timezone wall-clock time.

## 6. An Implementable `NonceExpirationV1` Contract

Example for service `orders-api`:

| Component | Rule |
| --- | --- |
| HMAC | HMAC-SHA256 full 32-byte tag, unpadded Base64URL |
| Signed metadata | `X-Key-Id`, `X-Timestamp`, `X-Nonce` |
| Nonce format | 16 random bytes → 32 lowercase hex characters |
| Timestamp | Unix epoch **seconds** in canonical decimal form |
| Max past age | **300 seconds** |
| Max future skew | **30 seconds** |
| Retention safety margin | **30 seconds** (example; must be validated in real environments) |
| Replay key TTL | **360 seconds**, fixed from first write |
| Replay namespace | protocol version + audience + key ID + nonce |
| Store semantics | Atomic insert-if-absent with TTL |
| When nonce already exists | Reject replay |
| When replay store is unavailable | **Fail closed** for sensitive APIs |
| Key policy | Exact key ID, algorithm, audience, and active status |
| Authorization | Principal/action/resource/tenant checked independently |

**Limitations of V1:** These A/F/M values are illustrative, not universal standards. If nodes experience clock drift exceeding margin M, a 360-second TTL no longer guarantees covering the full acceptance window. Enforce clock synchronization, operational alerting, or an appropriately larger margin.

### 6.1. Namespaces need sufficient context

A replay key may look like:

~~~text
hmac-nonce:v1:orders-api:partner-a-k3:6bfb21974a08417199273b09ca49a3ec
~~~

At minimum, include in the namespace:

- **Protocol version** to prevent sharing namespaces across incompatible formats.
- **Audience/service** to prevent cross-service nonce confusion.
- **Credential/key ID** or principal namespace specified by contract.
- Validated **nonce**.

Never join untrusted strings using unchecked delimiters. If key ID/audience can contain arbitrary characters, use length-prefix encoding or hash a deterministically encoded structure. Never trust a client-asserted replay namespace.

### 6.2. Key ID or principal ID in the namespace?

There are two choices:

- **Per key ID:** Nonces only need uniqueness under a specific credential, fitting when each key ID has its own secret and the key ID is HMAC-signed.
- **Per principal ID:** Blocks reusing the same nonce across multiple credentials of one principal during key rotation.

No single choice fits every system. You **must specify the scope explicitly** and apply it consistently across clients, servers, and tests. For V1, we choose **audience + key ID + nonce** because each key ID selects an exact secret/key record; if nonces must be unique across a principal's keys, design that policy explicitly.

### 6.3. Never reset TTL when detecting a replay

If a nonce already exists, duplicate requests must be rejected and **must not arbitrarily extend the TTL**:

~~~text
first use  -> insert nonce with TTL
replay     -> exists -> reject, keep original TTL unchanged
~~~

If every replay renewed the TTL, an attacker could keep keys alive by spamming repeats, increasing memory pressure and turning retention into a different policy than designed.

## 7. Java 17: Generating Format-Valid Nonces

Clients must generate a fresh nonce for each signed request:

~~~java
import java.security.SecureRandom;
import java.util.HexFormat;

public final class NonceGeneratorV1 {
    private final SecureRandom random = new SecureRandom();

    public String newNonce() {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);

        // 16 bytes -> 32 lowercase ASCII hex characters.
        return HexFormat.of().formatHex(bytes);
    }
}
~~~

Key points:

- `SecureRandom` is Java's CSPRNG; never use `Math.random()` for security nonces.
- Nonces do not have to be secret, yet must be hard to guess/collide within the namespace.
- Clients must not use fixed sample nonces in production.
- Nonces must enter the **signed canonical request** before computing HMAC.
- HTTP retries may need a **new nonce and new HMAC**, depending on idempotency policy.

### 7.1. Do not use timestamps as nonces

~~~text
Bad nonce: 1800000000
Bad nonce: requestCounterPerJvmWithoutSharedCoordination
Bad nonce: constant "abc"
~~~

A timestamp alone cannot guarantee uniqueness across multiple requests within the same second. Local counters can repeat after restarts or across parallel instances. Choosing a partitioned/instance-tagged counter requires analyzing durable uniqueness and key lifecycle; a 128-bit CSPRNG is the simpler starting choice.

## 8. Java 17: Checking the Freshness Window Safely

Java 17 example computing in Unix seconds:

~~~java
import java.time.Clock;
import java.util.regex.Pattern;

public final class SignedTimestampV1 {
    public static final long MAX_PAST_AGE_SECONDS = 300L;
    public static final long MAX_FUTURE_SKEW_SECONDS = 30L;

    private static final Pattern CANONICAL_DECIMAL =
            Pattern.compile("(0|[1-9][0-9]{0,18})");

    private SignedTimestampV1() {}

    public static long parse(String value) {
        if (value == null
                || !CANONICAL_DECIMAL.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException tooLarge) {
            throw new IllegalArgumentException("Invalid timestamp");
        }
    }

    public static boolean isFresh(long signedTimestamp, Clock clock) {
        long now = clock.instant().getEpochSecond();

        if (signedTimestamp < 0 || now < 0) {
            return false;
        }

        try {
            long earliestAccepted =
                    Math.subtractExact(now, MAX_PAST_AGE_SECONDS);
            long latestAccepted =
                    Math.addExact(now, MAX_FUTURE_SKEW_SECONDS);

            return signedTimestamp >= earliestAccepted
                    && signedTimestamp <= latestAccepted;
        } catch (ArithmeticException overflow) {
            return false;
        }
    }
}
~~~

**Why use `Clock`?**

- Enables unit tests with `Clock.fixed(...)`, without sleeping in real time to test expiration.
- Every server operates in UTC and epoch seconds, independent of display timezones.
- Makes simulating expired, exact-boundary, and future-skewed timestamps straightforward.
- Production supplies `Clock.systemUTC()` and monitors clock drift.

In production, timestamp lexical validation and HMAC must share **one canonical representation**. Never parse `001800000000` into a number and re-serialize it as `1800000000` without an explicit contract; doing so easily creates signer/verifier mismatches.

### 8.1. Local time is not Unix epoch seconds

Never call `LocalDateTime.now()` and manually adjust timezones to validate client timestamps. Unix epoch seconds are an absolute UTC timeline; timezones affect presentation only, not request age checks.

### 8.2. Clock skew across nodes

If one node's clock runs ahead of another's, a request considered expired on the fast node may still look fresh on the other. Set `M` and monitor clock synchronization (NTP/clock discipline) appropriately for your architecture. In multi-region systems, account for worst-case drift, failover, and store read/write latencies.

Never use `System.nanoTime()` to compare against an HTTP header's Unix timestamp; it is a **relative** monotonic timer, not an epoch timestamp. It measures intervals inside a single process, not expiry across nodes.

## 9. Java 17: TTL Policy and Atomic Claims

Separating **time policy** from **store implementation** keeps tests clean:

~~~java
import java.time.Duration;
import java.util.regex.Pattern;

public final class NonceExpiryPolicyV1 {
    public static final long MAX_PAST_AGE = 300L;
    public static final long MAX_FUTURE_SKEW = 30L;
    public static final long SAFETY_MARGIN = 30L;

    public static final Duration NONCE_TTL =
            Duration.ofSeconds(
                    MAX_PAST_AGE + MAX_FUTURE_SKEW + SAFETY_MARGIN);

    private static final Pattern NONCE =
            Pattern.compile("[0-9a-f]{32}");
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9._-]{1,80}");

    private NonceExpiryPolicyV1() {}

    public static String replayKey(
            String audience, String keyId, String nonce) {

        if (!"orders-api".equals(audience)
                || keyId == null || !KEY_ID.matcher(keyId).matches()
                || nonce == null || !NONCE.matcher(nonce).matches()) {
            throw new IllegalArgumentException("Invalid replay key");
        }

        return "hmac-nonce:v1:" + audience
                + ":" + keyId + ":" + nonce;
    }

    public interface AtomicReplayStore {
        /**
         * Atomically insert key only if absent, with TTL on creation.
         *
         * @return true if inserted; false if key already exists.
         * @throws ReplayStoreUnavailableException on uncertain/store errors.
         */
        boolean putIfAbsentWithTtl(
                String key, String value, Duration ttl);
    }

    /**
     * PRECONDITION: HMAC already verified, timestamp freshness checked.
     * Call exactly once at the replay admission boundary.
     */
    public static boolean claimVerifiedNonce(
            String audience, String keyId, String nonce,
            AtomicReplayStore store) {

        String key = replayKey(audience, keyId, nonce);
        return store.putIfAbsentWithTtl(key, "seen", NONCE_TTL);
    }
}
~~~

Here `ReplayStoreUnavailableException` is an illustrative application exception; you may define your own or let the adapter throw an appropriate runtime exception. **Never** catch an exception and return `true` pretending the request was accepted.

### 9.1. Crucial preconditions

`claimVerifiedNonce` **does not compute HMAC** and **does not check timestamps**. Invoke it **only after**:

1. The HTTP parser accepted the request unambiguously.
2. A key record with valid status/audience was selected.
3. The verifier reconstructed canonical bytes from the actual received request.
4. Expected HMAC matched the presented signature.
5. The signed timestamp falls inside the freshness window.

Calling claim before HMAC lets an attacker send a forged request with a predicted or observed nonce to **pre-claim the nonce entry**, blocking the legitimate request from using it.

### 9.2. Why not reset TTL on duplicates?

The store method must behave as:

~~~text
if key does not exist:
    create key and TTL in ONE atomic action -> inserted=true
else:
    leave existing value and TTL unchanged -> inserted=false
~~~

Never use "GET key then SET key" because two concurrent requests can both see the key absent. Never call `EXPIRE` separately after `SETNX` if a failure between them could leave an immortal key without TTL.

## 10. Redis: Atomic Insert-if-Absent with TTL

With Redis, the fitting pattern is:

~~~redis
SET hmac-nonce:v1:orders-api:partner-a-k3:6bfb21974a08417199273b09ca49a3ec seen NX EX 360
~~~

Meaning:

- `SET`: creates the replay entry.
- `NX`: creates only if the key does not exist.
- `EX 360`: sets a **360-second** TTL atomically.
- Redis replies `OK` on successful insert, and does not return `OK` when the key already exists (client libraries may represent this as null/false).
- A single command guarantees **atomic claim** on a single suitable Redis primary/instance.

Note: In multi-primary/multi-region operations, **do not assume asynchronous writes across replicas or eventually consistent multi-master stores are linearizable**. Prove that all verifiers share an atomic replay authority across the acceptance scope, or select a store/coordination mechanism suited to your guarantees.

### 10.1. Adapter pseudocode

~~~java
// PSEUDOCODE: exact API varies across Lettuce/Jedis/Spring Data.
boolean putIfAbsentWithTtl(
        String key, String value, Duration ttl) {

    // Single Redis operation: SET key value NX EX ttlSeconds.
    Object reply = redis.executeSetNxEx(
            key, value, ttl.getSeconds());

    if (reply == STORE_TIMEOUT_OR_UNKNOWN_RESULT) {
        throw new ReplayStoreUnavailableException();
    }

    return reply == REDIS_OK;
}
~~~

In production, if a Redis call times out after the server **may have already written the key**, the outcome is **uncertain**. Never retry the business operation as if the nonce were unused; for sensitive APIs, reject/fail closed and require the caller to use safe retry/idempotency mechanisms.

### 10.2. Eviction differs from expiration

**Expiration** removes a key when its configured TTL elapses. **Eviction** occurs when the store deletes keys **before TTL** due to memory pressure or eviction policies, reopening the replay window.

Therefore:

- Enforce capacity planning, quotas, memory metrics, and eviction alerts.
- For critical replay stores, pick memory/eviction settings that **never drop active nonces** (e.g., configuration aligned with fail-closed behavior).
- When the store runs out of memory and cannot write nonces, requests must not proceed automatically.
- Monitor evicted keys, insert errors, latency, and replication consistency.

Never assume that merely setting `EXPIRE` in Redis guarantees replay defense under memory pressure.

### 10.3. Capacity estimation

Approximate number of stored nonces:

\[
\text{activeNonceEntries} \approx \text{acceptedRequestRatePerSecond}\times \text{retentionSeconds}
\]

For instance, an API handling thousands of signed requests per second with multi-minute retention holds a large number of concurrent keys. Budget for key overhead, sharding, metrics, load tests, and abuse protection rather than lowering TTL below safe levels just to save RAM.

## 11. Fixed TTL or Deadline from Signed Timestamp?

Both designs can be sound when meeting policy.

### 11.1. Conservative fixed TTL

~~~text
ttl = maxPastAge + maxFutureSkew + safetyMargin
~~~

Advantages:

- Simple to implement and test.
- No per-request expiry math needed.
- From write time, retained long enough even for requests with future-skewed timestamps.
- Simple Redis `SET NX EX`.

Disadvantages:

- Requests whose timestamps are nearly expired still keep nonces for the full fixed TTL, consuming more memory than strictly needed.
- Requires tuning the safety margin carefully for clocks/drift and cluster setup.

### 11.2. Deadline from timestamp

An alternative computes:

~~~text
freshnessEnd     = signedTimestamp + maxPastAge
retentionEnd     = freshnessEnd + safetyMargin
remainingTtl     = retentionEnd - serverNow
~~~

When computing in seconds, handle inclusive bounds, overflow, clock skew, and the delay between `serverNow` and Redis key creation. Add margin so keys do not vanish before **every verifier** considers the request stale.

**Risk:** If a client sends a timestamp far in the future and the verifier forgets to enforce `F` before computing TTL, it could create a replay record with a massive TTL, exhausting memory. Always verify HMAC and freshness before setting deadlines.

### 11.3. When can TTL be shortened by key expiration?

If a key record carries a trusted `acceptUntil` and the system guarantees **all verifiers reject that credential** after that timestamp, you can analyze a shorter retention deadline:

~~~text
retainUntil = min(timestampFreshnessEnd, credentialAcceptUntil)
              + operationalSafetyMargin
~~~

Only do this when key-status propagation, cache invalidation, and clock skew are fully verified. Simpler and safer is sizing TTL from the freshness window and keeping key expiration as an independent rejection layer.

## 12. Race Condition: Two Concurrent Requests

Error-prone flow:

~~~text
Node A: GET nonceKey -> missing
Node B: GET nonceKey -> missing
Node A: SET nonceKey
Node B: SET nonceKey
Node A: accept
Node B: accept
~~~

Both instances accept the **exact same signed request** even though the nonce is stored.

Correct flow:

~~~text
Node A: SET nonceKey seen NX EX 360 -> OK     -> continue
Node B: SET nonceKey seen NX EX 360 -> exists -> reject replay
~~~

Only one request can win the **atomic claim** inside the same replay authority. This correctness property holds independently of TTL duration.

### 12.1. Never rely solely on a per-node in-memory cache

~~~java
// Insufficient when running multiple application instances.
ConcurrentHashMap<String, Long> seenNonces;
~~~

A local map only sees requests hitting **one JVM**. A load balancer can route a replayed request to another node with a different map. Across multiple nodes, you need a shared store with atomic semantics or an equivalently proven routing/coordination scheme.

### 12.2. Multi-region replication

If two regions run replay stores synchronized only **eventually**, the same nonce can be accepted in both regions before replication converges.

Depending on your threat model, solutions include:

- One consistent replay authority for the credential/audience scope.
- Sticky routing with verified bypass/failover controls.
- Transactional databases with unique constraints and matching consistency.
- Consensus/coordination mechanisms if strong cross-region anti-replay is required.

Never assume "distributed Redis" suffices if replication semantics are eventual.

## 13. Crashes, Timeouts, and Uncertain State

A request can fail after claiming the nonce yet before the business transaction completes.

~~~text
HMAC OK
timestamp OK
nonce claimed
application crashes
business action incomplete
~~~

In this situation, **never delete the nonce to let the exact request replay** as an ad-hoc retry mechanism: another execution path might have partially or wholly completed the action.

Instead:

- Have the client create a **new signed request** with a fresh nonce if the contract allows retries.
- Have the business layer use an **idempotency key/event ID** and a transactional/idempotency store to prevent duplicate effects.
- Return a status indicating uncertain outcome and expose an operation-status lookup API.
- Never tie nonce TTL to business transaction completion time; they are two different lifetimes.

### 13.1. Avoid shortening or refunding TTL on authorization failure

Suppose a request has a valid MAC and fresh nonce, yet the principal lacks permission on the resource. Should you "refund" the nonce to retry?

Do not automatically refund it. If the replay gate sits **before authorization**, a claimed nonce counts as used; if authorization sits before the gate, ensure no side effects or unwanted race/timing oracles arise. Maintain a consistent **admission order** and never delete nonces upon arbitrary exceptions.

For sensitive APIs, the clean rule is **a claimed nonce cannot be reused**, regardless of business success or failure.

## 14. Replay and Idempotency Are Not the Same

A client can create two requests:

~~~text
Request 1:
  idempotencyKey = order-42
  timestamp      = T1
  nonce          = N1
  signature      = HMAC(K, canonical(T1,N1,body))

Request 2:
  idempotencyKey = order-42
  timestamp      = T2
  nonce          = N2
  signature      = HMAC(K, canonical(T2,N2,body))
~~~

Both have fresh nonces, valid timestamps, and valid HMACs. **The replay gate does not view request 2 as the same nonce.** However, the business layer must recognize both belong to the same order operation so it does not charge or create the order twice.

| Problem | Solution | Retention Window |
| --- | --- | --- |
| Replaying exact signed request | Nonce store scoped by signed credential/time window | Freshness + skew/margin |
| Retrying same business operation with new signed request | Idempotency store keyed by signed operation/event key | Per business requirements, often much longer |
| Redelivery in messaging | Durable event deduplication/transactions | Per queue/workflow semantics |
| Revoked credential | Key registry/revocation policy | Per key lifecycle |

Never take an **unsigned** `X-Request-Id` or tracing header as a trusted idempotency key; an attacker could alter it while the HMAC over other fields remains valid.

## 15. Key Rotation and Nonce Expiration

A client rotates from k2 to k3:

~~~text
partner-a-k2 -> secret v2, RETIRING
partner-a-k3 -> secret v3, ACTIVE
~~~

Several cases arise:

- **K2 still accepted:** Nonces used under k2 must remain stored long enough until signed requests under k2 are no longer fresh or the key is no longer permitted.
- **K2 revoked:** Requests signed with k2 must be rejected regardless of whether nonce entries remain or expired.
- **K3 newly ACTIVE:** Uses nonce namespace for key ID k3. Never let an asserted key ID pick a different secret without verifying HMAC.
- **Re-keying under the same key ID:** Never swap the secret under an existing ID and try old/new secrets casually; that blurs auditing/revocation and replay scope.

### 15.1. Should all nonce entries of an old key be deleted?

Do not delete early simply because the client "was notified of the key switch". During overlap, requests signed with k2 may still be accepted. Purging k2's nonces before k2 is genuinely rejected on **every node** reopens the replay window.

Shorten retention only when key policy and propagation guarantee no verifier accepts k2 requests afterward, accounting for clock margins and cache invalidation.

### 15.2. Audience binding and cross-service replay

If the same credential/secret is shared across multiple services, requests can be replayed at another service unless the canonical request binds audience/authority properly. Including audience in the nonce namespace separates state, yet **does not replace signing and verifying audience**.

Prefer narrowly scoped credentials, distinct secrets per service, or signed audiences matched against key records/routing.

## 16. Proxy/Gateway and Nonce TTL

Common flow:

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as API Gateway
    participant V as HMAC Verifier
    participant R as Shared Replay Store
    participant A as Application

    C->>G: Signed request with timestamp and nonce
    G->>V: Forward request per signing contract
    V->>V: Canonicalize, lookup key, verify HMAC
    V->>V: Check freshness
    V->>R: Atomic claim nonce + TTL
    R-->>V: Inserted or Already exists
    V->>A: Proceed only if nonce is fresh and authorized
~~~

### 16.1. Verifier at the gateway

When the gateway verifies Internet-facing signatures:

- The gateway reads raw requests and signed headers at the defined boundary.
- Nonce claiming runs against a single trusted replay authority.
- The backend receives the authenticated principal/context over a protected internal channel, never trusting client-supplied `X-Authenticated-User`.
- The gateway must ensure route/action mapping to the backend matches the signed canonical request.
- If the backend runs a second verifier, specify **whether nonces are re-claimed**; having two tiers claim the same namespace can cause legitimate requests to be rejected at the second tier.

### 16.2. Verifier at the backend

If the backend verifies:

- The gateway must preserve timestamp/nonce/signed components intact or apply an official contract mapping.
- Never trust caller-asserted `X-Original-URI`, `X-Forwarded-Host`, or time metadata as authoritative proxy data.
- All backend replicas must share the same replay authority/consistency guarantees.
- Test HTTP/1.1↔HTTP/2, proxy retries, gateway timeouts, and TLS termination.

### 16.3. Internal gateway retries may look like replays

A gateway sends a request to the backend, times out waiting for a response, and **retries the exact signed request**. Because the nonce was already claimed, the retry can be rejected.

That is valid protective behavior, not necessarily an HMAC bug. Systems must design:

- Clear retry policies: never auto-retry non-idempotent operations when outcome is uncertain.
- Signed idempotency keys and a server-side idempotency store.
- Response/operation-status models when the backend completes work yet the gateway missed the ACK.
- Never disable the nonce replay gate just to let retries "get through".

## 17. Verification Timing and Fail-Closed Policy

A safe pipeline:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Validate framing, request size, signed headers]
    B --> C[Lookup key ID and policy]
    C --> D[Canonicalize method, URI, headers, raw body]
    D --> E[Compute HMAC expected tag and constant-time comparison]
    E --> F{HMAC valid?}
    F -- No --> X[Reject]
    F -- Yes --> G{Signed timestamp still fresh?}
    G -- No --> X
    G -- Yes --> H[Atomic nonce claim + TTL]
    H --> I{Claim succeeded?}
    I -- No/duplicate/error --> X
    I -- Yes --> J[Principal from key record]
    J --> K{Authorized for action/resource?}
    K -- No --> Y[Deny authorization]
    K -- Yes --> L[Business handler + idempotency]
~~~

Freshness may be checked **before HMAC** to reject out-of-window timestamps cheaply, provided it does not imply trusting client-supplied data. Never **record** nonces in the store before HMAC matches.

### 17.1. Store timeout: do not let requests pass

An anti-pattern:

~~~java
try {
    return replayStore.claim(nonce);
} catch (Exception unavailable) {
    return true; // EXTREMELY DANGEROUS for sensitive APIs.
}
~~~

When the replay store errors, an attacker can replay requests freely throughout the outage. For payments, sensitive actions, or strict at-most-once requirements, **fail closed**: reject or report temporary inability to verify anti-replay, and never run business logic.

Never log full signed payloads and secrets while handling store errors; mind log retention and security.

### 17.2. The store may have written even if the client timed out

If a claim command goes to Redis and the response is lost, you cannot know whether the nonce was recorded. When the outcome is indeterminate:

- Do not assume "claim failed so nonce is still fresh".
- Do not assume business logic ran.
- Respond per policy so callers can retry with a new request/operation ID.
- The business idempotency store is the source of truth for whether effects occurred.

## 18. Nonce Expiration Test Matrix

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Signature | Invalid HMAC with unseen nonce | Reject; do not claim nonce |
| Signature | Modify nonce while keeping old tag | HMAC mismatch |
| Signature | Modify timestamp while keeping old tag | HMAC mismatch |
| Freshness | Timestamp equals `now - A` | Accepted on boundary if policy is inclusive |
| Freshness | Timestamp 1 second below `now - A` | Reject expired |
| Freshness | Timestamp equals `now + F` | Accepted on boundary if policy is inclusive |
| Freshness | Timestamp 1 second above `now + F` | Reject future |
| Freshness | Milliseconds instead of seconds | Reject out of window/format |
| Freshness | Timestamp with `+` sign or leading zeros | Reject canonical format |
| Nonce input | 32 lowercase hex chars | Format valid |
| Nonce input | Too short/long, uppercase, or `g` | Reject |
| Nonce input | Same nonce with different timestamp, new signature | Reject within same replay namespace |
| Nonce store | First nonce | Atomic insert succeeds |
| Nonce store | Second nonce | Already exists, reject |
| Nonce store | 2 concurrent requests with same nonce | At most one passes claim |
| TTL | `A=300,F=30,ttl=300` | Negative test: TTL too short, replay gap exists |
| TTL | `A=300,F=30,ttl=360` | Nonce retained across full window under assumed margin |
| TTL | Future timestamp at `now+F` boundary | Nonce not forgotten before `ts+A` |
| TTL | Timestamp near expiry on first use | Fixed TTL holds longer, still safe |
| TTL | Key TTL expires right at inclusive boundary | Test must prevent off-by-one/margin gaps |
| TTL | Premature Redis eviction | Detected, never silently bypassed |
| TTL | Replay does not reset TTL | Entry preserves initial expiry |
| Clock | Nodes drift within allowed bound | Retention covers all nodes |
| Clock | Clock drift exceeds margin | Alert/limit; do not claim window remains safe |
| Store | Separate `GET` then `SET` | Negative test exposes race |
| Store | Atomic `SET NX EX` | Single winner |
| Store | `SETNX` then `EXPIRE`, crash between | Negative test exposes key without TTL |
| Store | Timeout/unknown result | Fail closed |
| Store | Store unavailable | Sensitive effects never execute |
| Distributed | Node A/B use independent caches | Negative test detects cross-node replay |
| Distributed | Eventually consistent regional stores | Negative test detects dual accept |
| Rotation | Key k2 ACTIVE/RETIRING | Nonce under k2 remains active across window |
| Rotation | Key k2 revoked | Reject even after nonce entry expired |
| Rotation | K3 new secret | K3 uses matching key record and namespace |
| Gateway | Retry identical signed request | Replay rejected if nonce already claimed |
| Gateway | Proxy rewrites signed URI/body | HMAC rejected or verified at right boundary |
| Authorization | Valid MAC/nonce, unauthorized tenant | Authorization rejected |
| Idempotency | New request, different nonce, same business event | Business deduplication stops duplicate effects |

### 18.1. Golden tests with a fixed clock

Suppose test parameters:

~~~text
T0 = 1_800_000_000
A  = 300
F  = 30
M  = 30
TTL = 360
~~~

Cases:

~~~text
ts = T0 - 300  -> fresh, exact past boundary
ts = T0 - 301  -> stale
ts = T0 + 30   -> fresh, exact future boundary
ts = T0 + 31   -> too far future
~~~

With `ts = T0 + 30`, the request stays fresh until `T0 + 330`; a nonce claimed at `T0` must persist beyond that span.

### 18.2. Java 17 unit test for timestamps

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

// Illustrative test logic; JUnit assertTrue/assertFalse may be used.
long t0 = 1_800_000_000L;
Clock fixed = Clock.fixed(
        Instant.ofEpochSecond(t0), ZoneOffset.UTC);

assert SignedTimestampV1.isFresh(t0 - 300, fixed);
assert !SignedTimestampV1.isFresh(t0 - 301, fixed);
assert SignedTimestampV1.isFresh(t0 + 30, fixed);
assert !SignedTimestampV1.isFresh(t0 + 31, fixed);
~~~

Running Java with `assert` requires `-ea`; in JUnit, use the framework's assertion APIs so tests run regardless of JVM flags.

### 18.3. Concurrency tests without relying on sleep

A concurrency test should:

1. Prepare the same replay key.
2. Start multiple workers simultaneously using a barrier.
3. Have every worker call **the same atomic store implementation**.
4. Count how many workers receive `inserted=true`.
5. Assert that count **equals 1**.
6. Repeat across multiple application nodes if the product runs distributed.

Never use `Thread.sleep` to "force a race"; sleeping is non-deterministic scheduling and easily misses the interleavings you need to test.

## 19. Common Design Mistakes

### 19.1. Nonce TTL equal to maxPastAge while forgetting futureSkew

If requests are accepted with timestamps `F` seconds in the future, freshness from first use can last `A+F`. Setting TTL to `A` creates a replay gap. Retain long enough to cover the full freshness window and margin.

### 19.2. Checking nonces only, skipping timestamp checks

Once a replay entry expires, the nonce looks new and old requests would be accepted regardless of age. **Always** check the signed timestamp on every request.

### 19.3. Recording nonces before verifying HMAC

Attackers can flood forged requests to fill the store or steal others' nonces. Claim nonces only after a valid HMAC, following a controlled pipeline.

### 19.4. `GET` then `SET` instead of atomic `NX`

Two nodes can accept the same nonce concurrently. Use atomic insert-if-absent with TTL set in the same operation.

### 19.5. Per-node local in-memory caches

Replays slip across instances. Use a single consistent replay authority per credential scope.

### 19.6. Ignoring Redis eviction

Entries evicted before TTL under memory pressure reopen the replay window. Monitor eviction settings, capacity, and fail-closed behavior.

### 19.7. Resetting TTL on every replay

Attackers can keep entries alive indefinitely, breaking capacity assumptions. Duplicate requests must be rejected **without changing expiry**.

### 19.8. Deleting nonces after business errors

If a business action partially ran or the response was lost, deleting the nonce enables replays. Never treat a nonce like a releasable business lock.

### 19.9. Treating nonces as idempotency keys

A fresh nonce for the same order can still be valid. Business idempotency requires its own key/TTL and store.

### 19.10. Assuming valid HMAC implies authorization

A client with a valid secret can sign requests targeting another tenant. Authorization must check principal/action/resource/tenant even with a fresh nonce and valid signature.

## 20. Real-World Scenario: Payment Webhook Replayed at the Final Second

A provider sends a signed webhook to a payment API configured with:

~~~text
maxPastAge = 300 seconds
futureSkew = 30 seconds
replayStoreTtl = 300 seconds
~~~

The client's clock is 30 seconds ahead of the server. A request signed with `ts = T0+30` is first accepted at `T0`, and the nonce is stored for 300 seconds.

An attacker captures and replays the exact request at `T0+310`.

- The HMAC tag still matches because nothing changed.
- The timestamp is still fresh: `T0+310 ≤ T0+30+300`.
- The nonce entry expired at `T0+300`.
- The replay store answers "nonce does not exist".
- The webhook risks being processed a second time.

**Root cause:** Nonce expiration did not cover the entire timestamp freshness window—not a broken HMAC.

**Fixes:**

1. Apply a sufficient TTL, such as `A+F+M`, after validating the right margin.
2. Always check the signed timestamp on every request, not only the nonce.
3. Use atomic insert-if-absent with TTL in one command.
4. Ensure the nonce store never evicts early and all nodes share it.
5. Test at `T0+300`, `T0+310`, `T0+330`, `T0+331`.
6. Maintain a dedicated idempotency store so processed webhook events never produce duplicate effects even if callers send newly signed requests with fresh nonces.

Key check: at `T0+330`, the request is still fresh under inclusive boundaries; at `T0+331`, it must be rejected as too old. The replay entry must cover through the end of acceptance plus a safety buffer.

## 21. Hands-On Exercises

1. **Calculate replay gap:** With `A=120` seconds, `F=20` seconds, and a nonce TTL of only 120 seconds, compute how long a request at the future boundary stays fresh after the key expires.
2. **Design retention:** Propose a TTL formula for a multi-node environment, explicitly stating clock skew assumptions and safety margin.
3. **Unit tests:** Write JUnit tests for `SignedTimestampV1.parse` and `isFresh` covering boundaries, leading zeros, negative timestamps, and overflow.
4. **Atomic claim:** Build a fake store with atomic `putIfAbsentWithTtl`, proving first claim succeeds and subsequent claims fail.
5. **Redis integration:** Call `SET key value NX EX ttl` from a Java Redis client, verify duplicates do not reset TTL, and run a real concurrency test.
6. **Failure modes:** Simulate Redis outages, timeouts with indeterminate outcomes, memory eviction, and cross-region replication lag. Propose fail-closed handling.
7. **Gateway retries:** A gateway retries an exact signed request after losing the response; explain why the replay gate rejects it and how idempotency/operation status resolves business state.
8. **Rotation:** During k2/k3 overlap, design a key-ID-scoped nonce namespace and verify requests signed with a revoked key cannot be accepted after nonce entries expire.
9. **Authorization:** Tenant A's client sends a valid HMAC, fresh nonce, and valid timestamp targeting tenant B's order; pinpoint the mandatory permission-denial step.

## 22. Nonce Expiration Implementation Checklist

- [ ] Signed timestamp and nonce are part of the HMAC-protected canonical request.
- [ ] Key ID, algorithm, audience, and secret are looked up from a trusted key registry, never decided by the client.
- [ ] Nonce has an explicit format and sufficiently random/unique generation source.
- [ ] Freshness window explicitly specifies max past age and allowed future skew.
- [ ] Inclusive/exclusive timestamp boundaries are defined and tested.
- [ ] Nonce TTL covers **max past age + future skew + margin** or an equivalent verified deadline.
- [ ] Clock drift, multiple nodes, and store clock are accounted for in the real margin.
- [ ] Clients cannot shorten TTL via any header.
- [ ] Freshness is always checked, even when the nonce entry is no longer in the store.
- [ ] Nonce is claimed **after valid HMAC** and freshness pass.
- [ ] Claim is atomic alongside expiration: `SET ... NX EX ...` or equivalent.
- [ ] Duplicate nonces are rejected without arbitrarily extending TTL.
- [ ] Replay namespace includes audience, credential/key ID, and nonce without delimiter ambiguity.
- [ ] All verifiers in scope share one replay authority with appropriate consistency.
- [ ] No local-only caches across multiple nodes unless proven routing/coordination guarantees apply.
- [ ] Redis eviction/outages/timeouts never open bypasses; metrics, capacity plans, and fail-closed policies exist.
- [ ] Key rotation/revocation never purges replay records prematurely during overlap.
- [ ] Gateway retries, proxy rewrites, and HTTP signing boundaries have explicit policies.
- [ ] Idempotency keys/event IDs are protected and stored separately per business requirements.
- [ ] Authorization by principal/action/resource/tenant runs independently of MAC/replay.
- [ ] Unit boundary tests, atomic concurrency tests, storage integration tests, and end-to-end gateway tests exist.

## 23. Self-Check Questions

1. **What is nonce expiration?** The point at which the server is permitted to forget a nonce was used—not the request's timestamp expiration.
2. **Does a valid HMAC prevent verbatim request replay?** No; identical message and secret yield the identical tag.
3. **Why must nonces be inside signed data?** So attackers cannot swap nonces while keeping the old tag valid.
4. **Why can a TTL equal to maxPastAge be too short?** Because future skew allows timestamps in the future; freshness can extend up to `A+F` from earliest receipt.
5. **With `A=300,F=30` and a timestamp at the future bound, when does the request stop being fresh?** Once the server clock passes `t_s+300`, under an inclusive policy.
6. **Is nonce TTL chosen by the client?** No; the server must enforce minimum retention per contract/trust policy.
7. **Why check timestamps even after the replay key expires?** Because the store lacks information to decide whether the request is still fresh.
8. **Why use atomic put-if-absent?** To prevent two verifiers from both accepting a previously unseen nonce.
9. **What does Redis `SET NX EX` accomplish?** Combines insert-only-if-absent and TTL in one atomic operation.
10. **Are per-JVM local caches sufficient in multi-node systems?** Not if replays can reach another node.
11. **Why is eviction dangerous?** It can delete nonces before TTL expires and reopen the replay gap.
12. **Should TTL be reset on each replay?** No; duplicates must be rejected while preserving original expiration.
13. **If the replay store times out, should checks be skipped?** For sensitive APIs, no; fail closed.
14. **Does a nonce replace an idempotency key?** No; nonces protect against request replay while idempotency protects against duplicate business effects.
15. **Can a revoked key be accepted after its nonces expire?** No; key policy must reject independently.
16. **Do valid HMAC, fresh nonce, and fresh timestamp grant access to another tenant?** No; separate authorization remains mandatory.

## 24. References and Further Reading

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication.** Shared-secret HMAC mechanics.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA-224/256/384/512.** Known-answer tests for validating HMAC computation.
- **RFC 9110 — HTTP Semantics.** Foundations of methods, header fields, and request semantics for signed fields.
- **RFC 3986 — URI Generic Syntax.** Raw vs. canonical path/query nuances affecting HMAC.
- **Redis SET command documentation.** `NX` and `EX`/`PX` options for atomically writing nonces with TTL.
- **Java SE 17 — `SecureRandom`, `Clock`, `Instant`, `Mac`, `MessageDigest.isEqual`.** APIs for nonce generation, time handling, and HMAC verification.

**Conclusion:** **Safe nonce expiration must be derived from the entire window during which a signed request can still be accepted**, not from an arbitrary cache TTL. For a freshness policy permitting past age `A` and future skew `F`, a conservative fixed TTL generally needs at least `A+F` plus an appropriate operational margin; otherwise, nonces can vanish while requests stay fresh. Combining proper TTLs with **HMAC protecting timestamps/nonces, an atomic shared replay store, clock discipline, key rotation, gateway signing boundaries, idempotency, and authorization** builds a reliable anti-replay defense.
