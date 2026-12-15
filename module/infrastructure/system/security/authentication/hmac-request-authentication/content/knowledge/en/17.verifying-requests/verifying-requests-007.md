# Checking the Timestamp When Verifying an HTTP Request with HMAC

> **Chapter:** Verifying Requests  
> **Lesson:** Checking the Timestamp — determining whether a signed HTTP request is still within the acceptable time window before executing business logic.  
> **Scope:** Authenticating HTTP requests using **HMAC** with a shared secret and a canonical request containing method, URI, headers, or body per signing contract. This lesson coordinates timestamps with nonces for replay protection, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

## 1. Why Must a Valid HMAC Still Check the Timestamp?

Suppose a partner sends a transaction creation command:

```http
POST /v1/transfers?mode=commit HTTP/1.1
Host: payments.example.test
Content-Type: application/json
X-Client-Id: billing-service
X-Key-Id: billing-2026-11
X-Timestamp: 1795800000
X-Nonce: j8_8uTVXfukT01c7vnmD-w
X-Idempotency-Key: TX-2026-0101
X-Signature: <base64url-hmac-sha256>

{"transactionId":"TX-2026-0101","amount":100000}
```

The client computes the HMAC over a canonical string composed of the agreed HTTP components. The server reconstructs that exact string, uses the client's shared secret, and verifies the MAC.

An attacker who **does not know the secret** can still capture the entire signed request, including its signature, and resend it verbatim. Because the HMAC receives the exact same bytes, the old signature **still matches**. Without a time bound and spent-state tracking, an old request could be replayed indefinitely long after creation.

The **timestamp** is the time declared by the client when signing the request, checked by the server against an **acceptance window**. If the timestamp is too old or too far in the future, the request must be rejected even when the HMAC computes cleanly. The timestamp must **reside inside the HMAC-protected canonical bytes**, otherwise an attacker could rewrite an old request's timestamp to the present while keeping the old tag.

A replay-defense system relies on three coordinated components:

| Component | Question Answered | What Can It Not Do Alone? |
| --- | --- | --- |
| **Valid HMAC** | "Do the signed bytes match the shared secret?" | Does not know if the request was sent earlier |
| **Signed timestamp** | "Is the request within the allowed time range?" | Does not detect replays inside the valid window |
| **Signed nonce + replay store** | "Has this same client nonce already been used within the protection window?" | Cannot bound storage indefinitely if nonce entries expire without a timestamp |

**Goal:** validate exact timestamp syntax, verify it is signed, compare against server time using past/future policy, prevent replays via a nonce store, handle clock skew, and write boundary tests in Java 17.

## 2. How Should the Timestamp Be Represented?

There are many time formats: HTTP Date, ISO-8601, epoch seconds, epoch milliseconds, floating-point decimals, or timezone-offset strings. They are **not interchangeable** unless the signing contract explicitly defines conversion rules.

In this lesson, we choose a simple format:

```text
X-Timestamp: 1795800000
```

This is **Unix epoch seconds**: an integer number of seconds since `1970-01-01T00:00:00Z`, independent of display timezone. The timestamp in the example illustrates a sample value, not the current time expected when running the program.

### 2.1 Seconds and Milliseconds Differ

| Representation | Example | Issue |
| --- | --- | --- |
| Unix epoch seconds | `1795800000` | Format chosen by this lesson's profile |
| Unix epoch milliseconds | `1795800000000` | 1,000× larger; if parsed as seconds, appears far in the future |
| ISO-8601 | `2026-11-28T02:00:00Z` | Valid in a different profile; never mix with epoch seconds |
| Local time | `2026-11-28 09:00:00` | Lacks timezone, ambiguous |
| Decimal number | `1795800000.5` | Requires rounding and precision rules; rejected by this profile |

**Never auto-detect units by digit count and rewrite the input.** A `1795800000000` request must not be "rescued" by dividing by 1,000 when the contract specifies epoch seconds. To support a new format, release a new signing profile version or a strictly defined separate field.

### 2.2 Exact Grammar Before Parsing

The illustrative profile restricts timestamps to **10–12 ASCII decimal digits**, starting with `1`–`9`, with no `+`/`-` signs, no whitespace, and no leading zeros:

```text
[1-9][0-9]{9,11}
```

This rule is specific to this lesson and fits the modern timestamp range supported by the example system. Systems handling timestamps outside that range must update the grammar deliberately; do not mistake this for a universal rule for all Unix timestamps.

The following strings must be rejected:

```text
+1795800000          // plus sign
01795800000          // leading zero
1795800000.0         // floating point
1795800000           // valid
1795800000000        // 13 digits, e.g. milliseconds
1795800000           // valid when no whitespace
"1795800000 "        // trailing space
" 1795800000"        // leading space
"1795800000\n"       // newline
"1795800000,179..."  // merged header
```

The double quotes above are display delimiters for inputs; the profile's header value itself contains no quotes. Duplicate `X-Timestamp` headers must be rejected before parsing rather than arbitrarily picking first or last.

### 2.3 Safe Integer Parsing

In Java, use `Long.parseLong` after checking the grammar. Never use `Double.parseDouble` or `Float.parseFloat` for epoch seconds; never truncate, round, or permit numeric overflow.

Example:

```java
private static long parseTimestamp(String text) {
    if (text == null || !text.matches("[1-9][0-9]{9,11}")) {
        throw new IllegalArgumentException("Bad timestamp syntax");
    }

    try {
        return Long.parseLong(text);
    } catch (NumberFormatException overflow) {
        throw new IllegalArgumentException("Timestamp overflow", overflow);
    }
}
```

With at most 12 digits, `long` overflow cannot occur, yet handling the exception remains good practice if the grammar changes or the helper is reused. **The original decimal string** must enter the canonical request; never parse and reformat into a different representation when both sides agreed to sign the header bytes.

## 3. Defining the Acceptance Window

The server compares the client's timestamp against the **server's wall clock**, never taking time from the request, proxy headers, or client-supplied data as "now".

### 3.1 Asymmetric Past and Future Window

An illustrative policy:

- Accept timestamps **up to 300 seconds in the past**.
- Accept timestamps **up to 60 seconds in the future**.
- Both boundaries are **inclusive**.

Let:

- `t` = signed timestamp in Unix seconds.
- `now` = epoch seconds from the server's UTC clock.
- `PAST = 300`.
- `FUTURE = 60`.

Condition:

\[
now - PAST \le t \le now + FUTURE
\]

Logical form:

```text
if t < now - 300:
    reject TOO_OLD
else if t > now + 60:
    reject TOO_FAR_FUTURE
else:
    timestamp is in allowed window
```

**Meaning:**

- A request signed 300 seconds ago is at the valid boundary.
- A request signed 301 seconds ago must be rejected.
- A timestamp 60 seconds ahead of the server is valid.
- A timestamp 61 seconds ahead of the server must be rejected.

The window need not be symmetric. Choose `PAST` and `FUTURE` based on network latency, queue dwell time, and clock accuracy. Allowing timestamps far into the future extends how long a request remains replayable.

### 3.2 Numerical Examples with Mocked Time

Suppose `now = 1_800_000_000`:

| Signed Timestamp | Offset | Result |
| --- | --- | --- |
| `1_799_999_699` | 301 seconds ago | Reject too old |
| `1_799_999_700` | 300 seconds ago | Accept at lower bound |
| `1_799_999_999` | 1 second ago | Accept |
| `1_800_000_000` | Exact present | Accept |
| `1_800_000_060` | 60 seconds future | Accept at upper bound |
| `1_800_000_061` | 61 seconds future | Reject future |

Underscores in the table values are for readability only; **they must never appear in the timestamp header**. Actual values are contiguous digits.

### 3.3 Do Not Use Unchecked `Math.abs(now - t)`

Many examples write:

```java
if (Math.abs(now - signedTimestamp) <= 300) {
    // ...
}
```

This both forces an identical limit in both directions and risks numeric overflow in unusual domains if left unchecked. In a profile with separate `PAST` and `FUTURE`, compute both bounds explicitly.

When operating on arbitrary `long` values, use `Math.subtractExact` and `Math.addExact` and fail closed on overflow:

```java
static boolean insideWindow(long signedAt, long now) {
    try {
        long oldest = Math.subtractExact(now, 300L);
        long newest = Math.addExact(now, 60L);
        return signedAt >= oldest && signedAt <= newest;
    } catch (ArithmeticException overflow) {
        return false;
    }
}
```

For typical services, `Instant.now().getEpochSecond()` is far from `long` bounds, yet explicit checking prevents boundary test bugs and surprises under future code changes.

## 4. Timestamp Must Be Signed Inside the Canonical Request

Suppose a server checks the MAC only over method + URI + body hash, leaving `X-Timestamp` outside the signed message:

```text
canonical = method + LF + uri + LF + bodyHash
tag = HMAC(secret, UTF8(canonical))

HTTP header X-Timestamp is excluded from HMAC
```

An attacker keeps the captured method, URI, body, and tag, while rewriting `X-Timestamp` from an old time to the present. If the server uses the new timestamp to check freshness, it would accept an old request.

**Right approach:** timestamp and nonce must sit inside the HMAC-protected canonical bytes:

```text
hmac-timestamp-v1
payments-api-prod
POST
/v1/transfers?mode=commit
application/json
billing-service
billing-2026-11
1795800000
j8_8uTVXfukT01c7vnmD-w
TX-2026-0101
<sha256-hex-of-raw-json-body>
```

This is an illustrative contract with the following rules:

| Component | Representation | Why Signed? |
| --- | --- | --- |
| Version | `hmac-timestamp-v1` | Binds verification rules |
| Audience | `payments-api-prod` | Prevents replaying tag against another environment/target |
| Method | `POST` | Binds action |
| Raw target | `/v1/transfers?mode=commit` | Protects path and query |
| Content-Type | `application/json` | Binds body interpretation |
| Client ID | `billing-service` | Links identity to authorized key |
| Key ID | `billing-2026-11` | Selects the right active shared secret |
| **Timestamp** | Unix epoch seconds as canonical decimal text | Prevents altering time after signing |
| **Nonce** | Unpadded Base64URL, 16 random bytes | Prevents swapping nonce to evade replay store |
| Idempotency key | `TX-2026-0101` | Correlates retries of one transaction |
| Body digest | Lowercase hex SHA-256 of raw body bytes | Binds business payload |

Uses **UTF-8**, one LF byte `0x0A` between each line, and **no trailing LF**. The signature is the unpadded Base64URL of the full 32-byte HMAC-SHA256 tag, 43 characters long.

```text
bodyHashHex = lower_hex(SHA256(rawBodyBytes))
canonicalBytes = UTF8(joinFieldsWithLF(
    version, audience, method, rawTarget,
    contentType, clientId, keyId, timestampText,
    nonce, idempotencyKey, bodyHashHex))
tag = HMAC_SHA256(secret, canonicalBytes)
signature = BASE64URL_NO_PADDING(tag)
```

The timestamp must be signed in the **exact canonical string** sent in the header by the client. Do not let the verifier parse the timestamp and reformat it into a different string before checking HMAC, unless the signing contract itself specifies a canonicalization step and all parties follow identical rules.

If other headers such as `Host`, tenant, or `Content-Encoding` affect how the request is processed, they must also be bound in the signature or protected by a trusted gateway. The contract above is not a universal HTTP format for every API.

## 5. Server Check Ordering: Format, HMAC, Time, Nonce, Permissions

Timestamp formatting can be checked very early to shed load, yet a caller-declared value **is not authenticated** until the MAC matches.

```mermaid
flowchart TD
    A["HTTP request at trust boundary"] --> B{"Single header, valid format/size?"}
    B -->|No| R["Reject"]
    B -->|Yes| C["Look up active key by client ID, key ID, audience, and profile"]
    C --> D{"Key and profile allowed?"}
    D -->|No| R
    D -->|Yes| E["Build canonical bytes with timestamp + nonce"]
    E --> F["Compute HMAC and compare tag"]
    F --> G{"MAC matches?"}
    G -->|No| R
    G -->|Yes| H{"Timestamp inside server window?"}
    H -->|Too old or future| R
    H -->|Yes| I["Atomically claim signed nonce in replay store"]
    I --> J{"CLAIMED?"}
    J -->|"Already used or store error"| R
    J -->|Yes| K["Authorize by client, action, resource"]
    K --> L["Idempotency + business execution"]
```

**Mandatory principles:**

1. Never let a request pass if any authentication, timestamp, nonce, or authorization check fails.
2. Never claim the nonce **before** the HMAC is valid, so attackers cannot fill the replay store using forged requests.
3. Timestamp must be a **signed** field; never treat a self-declared timestamp as identity/trust evidence prior to HMAC.
4. Never skip the timestamp check just because the key is active or the signature matches.
5. If the replay store times out or its state is indeterminate, **fail closed**.

### 5.1 Where Does the Clock Come From?

The server reads time from a synchronized wall clock source (e.g., operationally maintained NTP sync). Java uses `Clock.instant().getEpochSecond()` or `Instant.now().getEpochSecond()`. UTC epoch seconds are independent of the JVM's display timezone.

Never use `System.nanoTime()` or a monotonic counter as a Unix timestamp: `nanoTime()` is only suitable for measuring elapsed durations within one process and has no shared epoch reference.

For unit tests, **inject `Clock`** instead of calling live wall time in multiple places. That lets you test the exact 300/301 and 60/61 second boundaries deterministically without sleeping or depending on machine speed.

### 5.2 Snapshot Time Once Per Verification

If a handler reads `now` before computing MAC and reads it again after claiming the nonce, boundaries can shift between reads. Capture a single `now` snapshot when evaluating the timestamp and reuse that same value for window checks within one verification. Systems must still ensure the pipeline finishes promptly with appropriate TTL/queue policies.

When a server enqueues a request and processes it much later, distinguish **authentication time at ingress** from job execution time. Never push expired requests into an unverified queue, or reuse signed data in a later step where trust boundaries have changed.

## 6. Timestamp and Nonce: Designing Exact Anti-Replay TTLs

Timestamp limits request age, but **does not prevent** multiple replays within that window. Nonce and the replay store determine whether a request has already been used.

### 6.1 Three Nonce Claim States

| Outcome | Meaning | Decision |
| --- | --- | --- |
| `CLAIMED` | Nonce entry newly recorded, previously unseen | Allow proceeding to authorization |
| `ALREADY_USED` | Client/audience nonce already exists | Reject replay |
| `UNAVAILABLE` or `UNKNOWN` | Timeout, disconnect, failover, or indeterminate write result | **Fail closed**, never execute business logic |

Nonce uniqueness must follow the contract scope, usually **client + audience + nonce**, plus any defined version/context. Avoid mechanically adding key ID to the namespace if clients can reuse a nonce across key rotation and policy requires cross-key replay defense.

### 6.2 Deriving TTL from the Acceptance Window

Let:

- `P` = seconds accepted in the past.
- `F` = seconds accepted in the future.
- `t` = signed timestamp.
- `now_claim` = server time at first claim.

A request is valid when:

\[
now - P \le t \le now + F.
\]

The **latest** time the same timestamp could still be accepted is:

\[
now_{\text{latest}} = t + P.
\]

At the earliest possible acceptance, `now_claim = t - F`, so the remaining validity duration after claim is:

\[
(t + P) - (t - F) = P + F.
\]

With profile `P=300, F=60`:

| Time Point | Time Relative to Signed Timestamp `t` |
| --- | --- |
| Earliest possible acceptance | `t - 60 seconds` |
| Client-signed timestamp | `t` |
| Latest possible acceptance | `t + 300 seconds` |

The total span is **360 seconds**, before adding margin for inter-node clock skew, operational delay, and TTL rounding. For instance, `TTL = 420 seconds` provides a 60-second buffer if the architecture validates that margin as adequate.

For a **symmetric ±300 second** window, the maximum span is **600 seconds**, not 300 seconds. That is why TTL must never equal "past allowance" while ignoring future timestamp acceptance.

**Two ways to choose TTL:**

- **Fixed TTL:** at least `P + F + margin` from the first claim.
- **Timestamp-relative TTL:** deadline `t + P` minus `now_claim` plus margin; ensure all nodes share consistent clocks/TTL semantics and overflow-safe math.

Never store a nonce with a TTL shorter than the time the request can remain valid, or an old request could be accepted again once the key expires.

### 6.3 Atomic Redis Claim

Example using Redis:

```redis
SET hmac-replay:v1:payments-api-prod:billing-service:<nonce> 1 NX EX 420
```

Here `EX 420` is **only** an illustrative setting for policy `P=300, F=60, margin=60` under matching architectural assumptions, not a universal formula.

- `NX`: write only if the key does not yet exist.
- `OK`: fresh claim succeeded.
- Nil: key already exists, request is a replay.
- Timeout or error: state unknown, must fail closed.

Single-primary Redis guarantees `SET NX EX` atomicity on that primary, yet **does not automatically guarantee durability across failovers** with asynchronous replication. When two regions have independent primaries, two claims of the same nonce can both succeed before syncing; evaluate global uniqueness and choose storage/routing matching business risk.

Never perform `GET` followed by `SET` as two separate steps; concurrent requests can both observe "nonce absent". Never use a per-instance `HashSet` for production replay protection.

## 7. Java 17: Verifying HMAC, Checking Timestamp, and Detecting Replays

The hands-on code below uses JDK 17 and a fixed profile to clarify **verification ordering**. It:

1. Uses `Clock.fixed` to test exact time boundaries.
2. Signs timestamp and nonce inside the canonical request.
3. Decodes the Base64URL signature and compares HMAC-SHA256 tags with `MessageDigest.isEqual`.
4. Checks `PAST=300`, `FUTURE=60` after MAC.
5. Claims the nonce once in a simulated store, rejecting retries with an old nonce.
6. Separates the error path for an unavailable store.

`DemoReplayStore` uses `ConcurrentHashMap.newKeySet` **within one JVM only, with no TTL and no durability**. The program makes no Redis calls or live HTTP requests. In production, replace it with a shared atomic store and a key resolver scoped by client/audience/profile.

Save as `TimestampVerifierDemo.java`:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimestampVerifierDemo {
    private static final String PROFILE = "hmac-timestamp-v1";
    private static final String AUDIENCE = "payments-api-prod";
    private static final String MAC_ALGORITHM = "HmacSHA256";
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 60L;

    private TimestampVerifierDemo() {}

    enum Result {
        ACCEPTED, BAD_FORMAT, BAD_SIGNATURE,
        TOO_OLD, TOO_FAR_FUTURE,
        REPLAY, STORE_UNAVAILABLE
    }

    static final class StoreUnavailableException extends Exception {
        StoreUnavailableException(String message) {
            super(message);
        }
    }

    interface ReplayStore {
        // Atomic insert-if-absent; production must enforce TTL.
        boolean claimOnce(String key, long ttlSeconds)
                throws StoreUnavailableException;
    }

    static final class DemoReplayStore implements ReplayStore {
        private final Set<String> used =
                ConcurrentHashMap.newKeySet();

        @Override
        public boolean claimOnce(String key, long ttlSeconds) {
            return used.add(key); // Single-JVM demo, no TTL.
        }
    }

    public record Request(
            String timestamp,
            String nonce,
            byte[] rawBody,
            String signature) {

        public Request {
            rawBody = rawBody == null ? null : rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
    }

    static String nextNonce(SecureRandom random) {
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    static boolean validNonce(String nonce) {
        if (nonce == null ||
                !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(nonce);
            return bytes.length == 16
                    && Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static Long parseTimestamp(String timestamp) {
        if (timestamp == null ||
                !timestamp.matches("[1-9][0-9]{9,11}")) {
            return null;
        }
        try {
            return Long.parseLong(timestamp);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    // Contract: method/target/contentType/client/key/audience
    // fixed in demo; production builds from real HTTP request.
    static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (parseTimestamp(request.timestamp()) == null
                || !validNonce(request.nonce())
                || request.rawBody() == null
                || request.rawBody().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.rawBody()));

        String text = String.join("\n",
                PROFILE,
                AUDIENCE,
                "POST",
                "/v1/transfers?mode=commit",
                "application/json",
                "billing-service",
                "billing-2026-11",
                request.timestamp(),
                request.nonce(),
                "TX-2026-0101",
                bodyHash);

        return text.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(canonical);
    }

    static Request signForDemo(
            byte[] secret,
            String timestamp,
            String nonce,
            byte[] body) throws GeneralSecurityException {

        Request unsigned = new Request(timestamp, nonce, body, "");
        byte[] tag = hmac(secret, canonicalBytes(unsigned));
        String signature = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);

        return new Request(timestamp, nonce, body, signature);
    }

    static Result verifyAndClaim(
            byte[] resolvedSecret,
            Request request,
            Clock clock,
            ReplayStore store) throws GeneralSecurityException {

        if (resolvedSecret == null || resolvedSecret.length < 32
                || request == null || store == null || clock == null
                || parseTimestamp(request.timestamp()) == null
                || !validNonce(request.nonce())
                || request.rawBody() == null
                || request.rawBody().length > 1_048_576
                || request.signature() == null
                || !request.signature().matches(
                        "[A-Za-z0-9_-]{43}")) {
            return Result.BAD_FORMAT;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder()
                    .decode(request.signature());
        } catch (IllegalArgumentException malformed) {
            return Result.BAD_FORMAT;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied)
                        .equals(request.signature())) {
            return Result.BAD_FORMAT;
        }

        byte[] expected = hmac(
                resolvedSecret, canonicalBytes(request));

        if (!MessageDigest.isEqual(expected, supplied)) {
            return Result.BAD_SIGNATURE;
        }

        // This timestamp IS PROTECTED BY HMAC.
        long signedAt = parseTimestamp(request.timestamp());
        long now = clock.instant().getEpochSecond();

        final long oldest;
        final long newest;
        try {
            oldest = Math.subtractExact(now, PAST_SECONDS);
            newest = Math.addExact(now, FUTURE_SECONDS);
        } catch (ArithmeticException overflow) {
            return Result.BAD_FORMAT;
        }

        if (signedAt < oldest) {
            return Result.TOO_OLD;
        }
        if (signedAt > newest) {
            return Result.TOO_FAR_FUTURE;
        }

        // Never claim nonce before HMAC/time pass.
        String replayKey = "hmac-replay:v1:"
                + AUDIENCE + ":billing-service:" + request.nonce();

        // Example TTL = past + future + 60 seconds margin.
        long ttlSeconds = PAST_SECONDS + FUTURE_SECONDS + 60L;

        try {
            if (!store.claimOnce(replayKey, ttlSeconds)) {
                return Result.REPLAY;
            }
            return Result.ACCEPTED;
        } catch (StoreUnavailableException unavailable) {
            return Result.STORE_UNAVAILABLE;
        }
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T02:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();

        SecureRandom rng = new SecureRandom();
        byte[] testSecret = new byte[32];
        rng.nextBytes(testSecret);

        byte[] body = (
                "{\"transactionId\":\"TX-2026-0101\","
                + "\"amount\":100000}"
        ).getBytes(StandardCharsets.UTF_8);

        DemoReplayStore store = new DemoReplayStore();

        Request first = signForDemo(
                testSecret, Long.toString(now),
                nextNonce(rng), body);

        System.out.println("First: "
                + verifyAndClaim(testSecret, first, clock, store));
        System.out.println("Exact replay: "
                + verifyAndClaim(testSecret, first, clock, store));

        // Properly sign an old/future timestamp to test time gate only,
        // avoiding confusion with MAC error from mutating post-sign header.
        Request oldRequest = signForDemo(
                testSecret, Long.toString(now - 301),
                nextNonce(rng), body);
        Request futureRequest = signForDemo(
                testSecret, Long.toString(now + 61),
                nextNonce(rng), body);
        Request oldestValid = signForDemo(
                testSecret, Long.toString(now - 300),
                nextNonce(rng), body);
        Request newestValid = signForDemo(
                testSecret, Long.toString(now + 60),
                nextNonce(rng), body);

        System.out.println("Too old: "
                + verifyAndClaim(
                        testSecret, oldRequest, clock, store));
        System.out.println("Too far future: "
                + verifyAndClaim(
                        testSecret, futureRequest, clock, store));
        System.out.println("Oldest boundary: "
                + verifyAndClaim(
                        testSecret, oldestValid, clock, store));
        System.out.println("Future boundary: "
                + verifyAndClaim(
                        testSecret, newestValid, clock, store));

        // Changing timestamp alone while keeping old MAC must fail at HMAC.
        Request changedTimestamp = new Request(
                Long.toString(now + 10),
                first.nonce(), first.rawBody(), first.signature());
        System.out.println("Tampered timestamp: "
                + verifyAndClaim(
                        testSecret, changedTimestamp, clock, store));

        ReplayStore unavailable = (key, ttl) -> {
            throw new StoreUnavailableException("timeout");
        };
        Request another = signForDemo(
                testSecret, Long.toString(now),
                nextNonce(rng), body);
        System.out.println("Replay store down: "
                + verifyAndClaim(
                        testSecret, another, clock, unavailable));
    }
}
```

Compile and run with JDK 17:

```bash
javac -encoding UTF-8 TimestampVerifierDemo.java
java TimestampVerifierDemo
```

Expected output:

```text
First: ACCEPTED
Exact replay: REPLAY
Too old: TOO_OLD
Too far future: TOO_FAR_FUTURE
Oldest boundary: ACCEPTED
Future boundary: ACCEPTED
Tampered timestamp: BAD_SIGNATURE
Replay store down: STORE_UNAVAILABLE
```

**Explanation:**

- **First:** request has valid tag, in-window timestamp, and fresh nonce.
- **Exact replay:** HMAC is unchanged yet the nonce is already claimed, so it is rejected.
- **Too old / Too far future:** these are **validly signed requests** using the demo secret with out-of-window timestamps, distinguishing time errors from signature errors.
- **Oldest/Future boundary:** illustrates the **inclusive** boundaries of 300 seconds past and 60 seconds future.
- **Tampered timestamp:** altering the signed header while keeping the old signature causes HMAC failure.
- **Replay store down:** despite valid MAC and good timestamp, the system fails closed.

### 7.1 Boundaries Between Example and Production Deployment

The example above is a verification core for learning, **not a production HTTP server**:

- Method, URI, Content-Type, client ID, key ID, audience, and idempotency key are fixed so learners focus on timestamps; a real server must extract them from the HTTP request at the trust boundary and validate thoroughly.
- `DemoReplayStore` remembers nonces only within one JVM, with no TTL/replication/failover; restarts wipe all state.
- `resolvedSecret` is passed in by the caller for testing; production needs a key resolver linking `clientId + keyId + audience + signingProfile` and checking key expiry.
- The HTTP adapter must reject duplicate `X-Timestamp`, `X-Nonce`, `X-Signature`, and other signed fields, as well as ambiguous framing/URI/headers.
- Raw body bytes used for verification must be the **exact bytes the backend processes**. If the JSON body has duplicate keys, invalid UTF-8, or schema errors, still reject before business logic.
- Returning `Result.ACCEPTED` in the demo only means passing **the checks it implements**. Authorization, idempotency, and business policy are not yet enforced.
- `Clock.fixed` keeps tests deterministic; production uses a trusted, properly synchronized server clock.

## 8. Clock Skew and Multi-Machine Operations

### 8.1 Clock Skew Can Cause Legitimate Requests to Fail

Suppose the client clock runs 45 seconds fast relative to the server. If the server allows only 30 seconds in the future, requests sent right now may be rejected despite a completely valid HMAC. Conversely, if the server clock lags behind real time, old requests remain valid too long.

Mitigations include:

- Synchronize client/server clocks via proper operational mechanisms like NTP; monitor drift and alert beyond thresholds.
- Size `PAST` and `FUTURE` windows based on actual latency, queue delay, and clock skew telemetry, rather than opening them overly wide by guesswork.
- Keep configurations consistent across API instances, gateways, and regions; a request shouldn't pass at node A yet fail due to massive drift on node B.
- Test exact boundaries via `Clock.fixed` and `Clock.offset`.
- If a server clock loses reliability or drifts severely, stop accepting time-protected requests under a **fail-closed** policy rather than bypassing timestamp checks.

### 8.2 Wall Clocks Can Jump

Real clocks can jump during NTP adjustments, manual operator fixes, or VM migrations. `Instant.now()` is wall-clock time and can step backward or forward; it is not a monotonic counter.

This affects:

- Timestamp acceptance policy across nodes.
- Time-based TTLs and nonce expiration moments.
- Request age observation and replay analysis.

`System.nanoTime()` is right for measuring intra-process intervals, not as a wire Unix timestamp. Use a monotonic clock **to measure latency** or internal timeouts, yet always use a synchronized epoch time source to evaluate signed timestamps.

### 8.3 Never Use Caller-Declared Gateway Time Headers

Example headers:

```http
X-Forwarded-Timestamp: 1795800000
Date: Sat, 28 Nov 2026 02:00:00 GMT
```

Do not automatically treat these as "server time". Headers may be sent by the client or altered by proxies. If a gateway genuinely provides a trusted timestamp, that constitutes a **separate authentication protocol between gateway and backend**: the gateway must sanitize external values, enforce the trust boundary, protect the hop, and bind it to the request. By default, the server uses **its own clock** to judge freshness.

## 9. Timestamps and HTTP Transformations Through Proxies/Gateways

A signed request can pass through client, CDN, gateway, reverse proxy, and backend. Uncontrolled mutations can cause the verifier to inspect different data than the client signed:

| Component | Common Mismatch | Mitigation |
| --- | --- | --- |
| `X-Timestamp` | Proxy trims/merges/duplicates value | Enforce singleton, exact grammar; never parse merged values |
| `X-Nonce` | Header stripped/altered or duplicated | HMAC must sign nonce; validate Base64URL and replay store |
| HTTP method | Method override or HTTP/2 `:method` translation | Sign effective method at agreed trust boundary |
| URI/path/query | Rewrite, percent-decoding, query reordering | Clear canonical request contract; test before/after gateway |
| Content-Type | Client or proxy appends charset parameter | Lock signed-header semantics prior to signing |
| Body bytes | JSON reformatting, gzip decompression, different body stream | Hash exact contracted bytes and use same payload for execution |
| Key ID | Gateway alters header or key propagation lags | Select key via server policy, never trust ID as proven identity |
| Replay store | Multiple instances/regions don't share state | Design uniqueness for exact audience scope |
| Server clock | Nodes drift tens of seconds apart | Synchronize and test clock skew |
| Retried request | Proxy/client resends exact signature | Nonce store rejects replay; business retries sign freshly per policy |

### 9.1 Gateway Test Plan

Set up a test environment with a simulated secret:

1. Sign request with current timestamp from synchronized client clock, fresh nonce, fixed method/path/body.
2. Send directly to verifier and through the gateway (HTTP/1.1, HTTP/2 if supported).
3. Record failure *categories* and canonical bytes via non-sensitive test vectors; never record production secrets.
4. Test gateway path rewrites, query changes, Content-Type alterations, duplicate timestamps, and added whitespace.
5. Test client clock fast/slow by 30, 60, 61, 300, and 301 seconds per policy.
6. Replay the exact request to the same API instance and another instance; both must respect the shared replay store.
7. Induce store failures/failovers and confirm zero business execution when claim state is uncertain.

Never confuse **MAC mismatch from canonicalization** with **timestamp expired**. Because timestamp is signed, when testing an expired request you must **sign that exact expired timestamp** with the test secret, as in the Java example in Section 7; merely editing the time header on an already-signed request must produce an HMAC failure.

## 10. Key Rotation, Timestamps, and Authorization

### 10.1 Key Validity Period Differs from Request Expiry

A key may have its own validity window or revocation timestamp. An in-window request timestamp **does not prove** the key is still permitted for use.

Example:

- Key `billing-2026-10` was revoked.
- A request using that key has a valid HMAC and a fresh timestamp.
- The server must still reject it because **key policy disallows this key**.

Conversely, a valid active key never makes an expired timestamp valid. Both policies must be evaluated independently.

### 10.2 Never "Renew" an Old Request During Rotation

When the client switches to a new key, new requests need:

- Key ID matching the new secret.
- Fresh timestamp and nonce.
- New signature over the profile's canonical bytes.

You cannot swap `X-Key-Id` on an old request and reuse its old signature: key ID is signed, and the tag was computed under a different secret.

If two active keys coexist during a transition window, the server accepts only keys allowed by policy for that client/endpoint. Never randomly try keys until a tag matches; never allow fallback to a weak signing profile or caller-requested algorithm.

### 10.3 Authorization and Idempotency Remain Necessary

Valid HMAC, fresh timestamp, and unused nonce **do not mean** the client is allowed to transfer money from any account. Authorization must still check client identity, resource ownership, tenant, action, and business limits.

A client can construct a **new request** with fresh nonce/timestamp/signature for the same transaction. To prevent duplicate side effects, the business layer needs an idempotency key/transaction ID bound to the client and signed content, alongside a durable result store or transaction.

## 11. Common Timestamp Implementation Bugs

| Bug | Consequence | Fix |
| --- | --- | --- |
| Timestamp excluded from HMAC | Attacker updates time to reuse old tag | Sign timestamp alongside nonce/method/URI/body |
| Checking HMAC only | Old requests replay indefinitely | Signed timestamp + replay store |
| Checking timestamp only | Multiple replays inside window | Atomic nonce claim |
| Epoch milliseconds parsed as seconds | Request appears far in future | Versioned format/unit, strict parsing |
| Floating-point parsing | Precision loss or rounding ambiguity | Exact decimal integer via `Long.parseLong` |
| Allowing whitespace/leading zeros | Multiple forms for one instant, parser differentials | Exact canonical grammar |
| Using `Math.abs` with default symmetric limit | Opens future too wide or overflows | Two explicit bounds, overflow-safe math |
| Using client clock as "now" | Attacker controls the window | Use trusted server wall clock |
| Large server clock drift | Inconsistent node accept/reject | NTP sync and monitoring |
| Nonce TTL equals `PAST` only | Nonce evicted while request remains valid | TTL ≥ `PAST + FUTURE + margin` in fixed design |
| `GET` then `SET` nonce | Race, two requests both accepted | Atomic insert-if-absent |
| Bypassing on replay store outage | Replays processed | Fail closed |
| Scoping replay namespace per key ID blindly | Nonce reusable across rotation | Scope appropriately by client/audience |
| Gateway merges duplicate headers | Verifier and backend read different timestamps | Reject duplicates where occurrences are visible |
| Logging secret/signature | Security data exposure | Restrict logs and access |
| Skipping authorization on valid HMAC | Client accesses unauthorized resources | Independent authorization |

### 11.1 Should Different Error Codes Be Returned for Each State?

Internally, the system can distinguish `BAD_TIMESTAMP_FORMAT`, `BAD_SIGNATURE`, `TIMESTAMP_TOO_OLD`, `TIMESTAMP_TOO_FAR_FUTURE`, `REPLAY_DETECTED`, or `REPLAY_STORE_UNAVAILABLE` for operational monitoring.

Public APIs should adopt a clear response policy without disclosing key secrets, expected MACs, or replay store internals. You may return authentication errors like `401 Unauthorized`/`400 Bad Request` per contract, and temporary availability errors like `503 Service Unavailable` when the store is down; more importantly, **never execute business logic** on any mandatory check failure.

## 12. Test Matrix for Timestamps in Signatures

| Test | Input/Condition | Expected |
| --- | --- | --- |
| Current timestamp | `t = now`, valid MAC, fresh nonce | Passes time gate |
| Past boundary | `t = now - 300` | Valid at boundary |
| Expired | `t = now - 301` | Reject too old |
| Future boundary | `t = now + 60` | Valid at boundary |
| Too far future | `t = now + 61` | Reject future |
| Alter timestamp header only | Keep old tag | MAC mismatch |
| Sign genuinely old timestamp | Valid HMAC for `t=now-301` | Time gate rejects |
| Epoch milliseconds | `1795800000000` | Rejected by grammar |
| Leading zero | `01795800000` | Rejected by format |
| Negative or plus sign | `-179...`, `+179...` | Rejected by format |
| Decimal/NaN | `1795800000.5`, `NaN` | Rejected by format |
| Whitespace | `" 1795800000"` or newline | Rejected by format |
| Duplicate timestamp header | Two `X-Timestamp` headers | Reject ambiguity |
| Header name casing | `X-Timestamp` vs `x-timestamp` | Same name; duplicate if both present |
| Fast client clock | Exceeds `FUTURE` | Reject |
| Slow client clock | Exceeds `PAST` | Reject |
| Server clock shift | NTP step/clock drift | Maintain time window policy and fail closed |
| Replay same nonce | Resend request verbatim | MAC/time may pass; replay store rejects |
| Concurrent replay | Two nodes receive same nonce | Only one claim succeeds |
| Replay store timeout | Indeterminate state | No business execution |
| TTL too short | Nonce evicted while timestamp still valid | Test catches replay risk |
| Revoked key | Valid MAC yet inactive key | Key policy rejects |
| Gateway rewrite | Method/target/body/header altered | MAC fails or request consistently rejected |
| HTTP/2 to HTTP/1.1 | Pseudo-headers and request line differ in form | Same canonical semantics per profile |
| Valid signature, wrong permissions | Client targets unauthorized resource | Authorization rejects |
| Fresh retry of same business op | Fresh timestamp/nonce, same idempotency key | No duplicate side effect |

### 12.1 Golden Test Vectors with `Clock.fixed`

Create a vector set containing:

```text
profile: hmac-timestamp-v1
algorithm: HmacSHA256
test_secret_hex: <32-byte-test-secret-hex>
fixed_server_time: 2026-11-28T02:00:00Z
method: POST
raw_target: /v1/transfers?mode=commit
content_type: application/json
client_id: billing-service
key_id: billing-2026-11
timestamp: <fixed-epoch-seconds>
nonce: <fixed-base64url-test-nonce>
idempotency_key: TX-2026-0101
raw_body_utf8_hex: <exact-test-json-bytes>
body_sha256_hex: <64-lowercase-hex>
canonical_utf8_hex: <exact-bytes>
expected_hmac_hex: <64-lowercase-hex>
signature_base64url: <43-ASCII-characters>
time_gate_result: ACCEPTED / TOO_OLD / TOO_FAR_FUTURE
```

Fields in `<...>` are placeholders, not precomputed test vectors. When authoring official vectors, populate fixed **test-only** keys and bytes, cross-verify MACs with an independent implementation, and test both valid and invalid timestamp formats.

### 12.2 Debugging Rejected Requests

When suspecting a timestamp issue:

1. Check failure category first: format, key, HMAC, timestamp, nonce, or authorization.
2. Confirm whether the profile expects epoch **seconds** or **milliseconds**; inspect the exact signed wire value.
3. Compare server epoch seconds against client-sent value; log bounded delta if logging policy allows.
4. Verify clock sync across client, gateway, backend, and regions; never rely on local timezone to infer epoch.
5. On HMAC mismatch, check method, raw target, duplicate headers, body encoding, and LF/CRLF in canonical bytes.
6. If MAC passes yet the time gate rejects, check `PAST`/`FUTURE`, boundary inclusivity, and clock drift.
7. If the time gate passes yet the nonce is rejected, inspect the replay store, TTL, concurrency, and retry policy.
8. Finally, distinguish authorization/business idempotency from authentication failures.

Never log secrets or full signatures to debug. Use correlation IDs and non-sensitive test vectors when comparing canonical bytes.

## 13. Hands-on Exercises

**Exercise 1 — Asymmetric Window:** Given `now=1_800_000_000`, `PAST=300`, and `FUTURE=60`, determine which timestamps are accepted or rejected at `now-301`, `now-300`, `now`, `now+60`, and `now+61`.

**Exercise 2 — Preventing Timestamp Tampering:** Sign an HTTP request with a signed timestamp, then change the time header while keeping the old MAC. Explain why it must fail at the HMAC step before reaching the time gate.

**Exercise 3 — Properly Signing an Expired Request:** Use `Clock.fixed` and a test secret to generate a valid MAC for timestamp `now-301`. Demonstrate that the HMAC succeeds while the timestamp is still rejected.

**Exercise 4 — Parsing Unit Mismatch:** Send a 13-digit epoch milliseconds timestamp from a Java client to a server expecting epoch seconds. Explain why the server should not auto-divide by 1,000 or fall back across formats.

**Exercise 5 — TTL:** With `PAST=300`, `FUTURE=60`, and earliest possible claim, compute how many seconds a request can remain valid. Repeat for a ±300 second policy. Propose a TTL with a justified safety margin.

**Exercise 6 — Concurrency:** Simulate two API instances receiving the same nonce simultaneously. Why is `GET` then `SET` unsafe? Replace with atomic insert-if-absent in a shared store.

**Exercise 7 — Clock Drift:** Use `Clock.offset` to simulate client/server skew of 30, 60, 61, 300, and 301 seconds. Verify boundaries and describe how to monitor production drift.

**Exercise 8 — Retry:** After a lost response, the client signs a new attempt with a fresh timestamp/nonce yet the same idempotency key. Design the business layer to return the prior result rather than creating a second transaction.

**Exercise 9 — Gateway:** Send requests through an HTTP/2 → HTTP/1.1 proxy, varying path, query, Content-Type, or duplicate timestamps. Isolate canonicalization bugs before concluding clocks are out of sync.

## 14. Self-Check Questions

1. Why can a request with a valid HMAC still be replayed?
2. Where must the timestamp appear in the canonical request so an attacker cannot modify the signing time?
3. How do Unix epoch seconds and milliseconds differ?
4. Why does this lesson's profile reject leading zeros, plus signs, and whitespace in the timestamp header?
5. With `PAST=300` and `FUTURE=60`, which two exact boundary timestamps are accepted?
6. Why don't past and future time windows have to be symmetric?
7. How do `Clock.instant()` and `System.nanoTime()` differ when verifying signed timestamps?
8. If you alter only the timestamp of a pre-signed request, should the HMAC error or the time-gate error trigger first?
9. Why cannot a fresh timestamp replace a nonce store?
10. What is the formula for the maximum time a nonce must be remembered from its earliest possible acceptance?
11. If the replay store times out after HMAC matches, may the server run business logic?
12. Does key rotation automatically make old timestamps valid again?
13. How can a proxy/gateway distort timestamp verification?
14. Do valid timestamp, nonce, and HMAC mean the client is allowed to transfer funds from any account?

**Key takeaway:** Checking the timestamp means **verifying an HMAC-protected time value with exact format and units that falls within the server-decided window**. In the illustrative profile, allow up to 300 seconds past and 60 seconds future; pair with an atomic nonce claim using a TTL covering at least `PAST + FUTURE + margin`. The server must build canonical bytes from the real request, use an active key, reject whenever MAC/time/nonce/store fails, and still enforce authorization and idempotency in the business layer.
