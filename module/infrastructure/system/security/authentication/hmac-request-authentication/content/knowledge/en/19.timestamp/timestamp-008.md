# Future-Dated Requests

## 1. What Is a Request with a Future Timestamp?

In HTTP request authentication using **HMAC with a shared secret**, the client usually sends the request creation timestamp. The server not only verifies that the HMAC signature is valid, but also decides **whether the signed timestamp lies within an acceptable time range**. If the timestamp in the request is **greater than the server's current time**, it is a *future-dated request*—a request timestamped in the future from the server's perspective.

Example:

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000015
X-Nonce: Ft9uRe4qA2sK7bL5
X-Signature: <base64url-hmac-sha256>

{"transferId":"t-204","amount":190000}
```

Suppose the server's trusted current time is `1790000000` Unix epoch seconds; then `X-Timestamp: 1790000015` **is 15 seconds ahead of the server**. The request can be valid if the protocol allows a **maximum future skew of 30 seconds**. If the timestamp is `1790000031`, it is 31 seconds ahead and **must be rejected** under the same policy.

The lesson **Future-Dated Requests** belongs to the **Timestamp** chapter in module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module designs HTTP authentication using HMAC over a canonical request containing method, URI, headers/body, with anti-replay nonces, key rotation, proxy/gateway testing, and separating authentication from authorization. This lesson's topic is **handling timestamps ahead of the server clock**, rather than solely handling expired requests.

After this lesson, you will:

- Distinguish a **valid future timestamp from clock skew**, a **request too far in the future**, a **too-old request**, and a **valid-HMAC replay request**.
- Design an **asymmetric** acceptance range: e.g., up to 300 seconds in the past yet at most 30 seconds in the future.
- Specify the timestamp as **canonical decimal Unix epoch seconds**, without mixing milliseconds, timezones, or arbitrary date formats.
- Bind the timestamp into the **canonical request/HMAC**, without trusting client-declared headers prior to MAC verification.
- Calculate **nonce retention time** long enough to stop future-signed requests from being replayed throughout the entire validity window.
- Implement and test in Java 17 using an injectable `Clock`, overflow-safe comparisons, raw HMAC tags, atomic nonce claims, and key policies.
- Handle clock drift, NTP, divergent gateway/replica clocks, and clock failures in a **fail-closed** manner.

**Key message:** a request whose timestamp exceeds server time **is not automatically a forgery**, yet **cannot be accepted infinitely**. The system must enforce a small *future skew tolerance*, documented in the protocol contract as server policy, while still relying on **nonces/idempotency** to protect request freshness.

## 2. Which Clock Measures the Timestamp?

### 2.1. Unix Epoch Seconds and UTC

An interoperable contract uses Unix epoch seconds elapsed since `1970-01-01T00:00:00Z`. For example:

```text
serverNow = 1790000000
signedTs  = 1790000015

difference = signedTs - serverNow = +15 seconds
```

In this example, `serverNow` corresponds to **2026-09-21 14:13:20 UTC**, and `signedTs` to **2026-09-21 14:13:35 UTC**. These numbers are **fixed test fixtures**, not actual machine wall time when you read this document.

Unix epoch timestamps are independent of user timezones. In Java 17:

```java
import java.time.Clock;
import java.time.Instant;

Clock clock = Clock.systemUTC();
long nowEpochSeconds = clock.instant().getEpochSecond();
```

`Instant` represents a point on the timeline, not local calendar display time. Never call `LocalDateTime.now()` and manually add/subtract timezones, and never compare strings like `"2026-09-21 21:13:35"` lexicographically.

### 2.2. Do Not Mix Seconds and Milliseconds

A common mistake occurs when a JavaScript client calls `Date.now()` (milliseconds) while the server expects Unix **seconds**:

```text
seconds:      1790000015        (10 digits in fixture)
milliseconds: 1790000015000     (13 digits)

If server treats milliseconds as seconds:
  timestamp appears vastly far in the future.
```

Never silently guess units from digit length, e.g., "if 13 digits long, divide by 1000". The contract must mandate **a single unit**; wrong inputs are rejected so the client fixes its SDK.

In a JavaScript client, convert milliseconds to seconds intentionally:

```javascript
const epochSeconds = Math.floor(Date.now() / 1000);
const timestamp = String(epochSeconds);
// Sign THIS EXACT timestamp string in the canonical request.
```

In Java:

```java
String timestamp = Long.toString(
    Clock.systemUTC().instant().getEpochSecond()
);
```

### 2.3. Timestamp Is Caller-Declared Data

`X-Timestamp` sent by the client is not server-certified time. A caller can set it in the future, past, or anywhere else. Only when the HMAC **validates with a trusted secret** does the server have evidence that the timestamp was part of a request signed by that secret.

HMAC authenticates the **signed bytes**, not that the client's clock is accurate. Therefore the server must still check the time window **against the server-side clock**.

## 3. Asymmetric Time Window

### 3.1. Why Separate the Two Limits?

Some systems use a simple policy:

```text
abs(serverNow - signedTs) <= 300 seconds
```

This policy permits requests up to **300 seconds ahead**, as well as up to **300 seconds slow**. Though simple, it lets a future-signed request become valid **up to 5 minutes before the time written in it**, stretching the window during which replay attempts can occur.

This lesson's illustrative contract uses an **asymmetric window**:

```text
pastTolerance   = 300 seconds  (request at most 5 minutes old)
futureTolerance =  30 seconds  (client clock at most 30 seconds ahead)

Accept when:
  serverNow - pastTolerance <= signedTs
  signedTs <= serverNow + futureTolerance
```

Equivalent to:

\[
\text{now}-300 \leq \text{signedTs} \leq \text{now}+30
\]

This is an **example policy** for teaching how to handle future requests. Production windows must be chosen based on threat model, SLAs, time sync quality, client networks, and anti-replay requirements. There is no universal 30/300-second rule for every API.

### 3.2. Key Boundary Table

Fixing `serverNow = 1790000000`:

| Signed timestamp | Offset vs server | Result with (-300s, +30s) |
| --- | ---: | --- |
| `1789999699` | -301 seconds | **Reject: too old** |
| `1789999700` | -300 seconds | **Accept for time**, exact boundary |
| `1789999999` | -1 second | Accept for time |
| `1790000000` | 0 seconds | Accept for time |
| `1790000001` | +1 second | Accept if HMAC/nonce valid |
| `1790000015` | +15 seconds | Accept if HMAC/nonce valid |
| `1790000030` | +30 seconds | **Accept for time**, exact boundary |
| `1790000031` | +31 seconds | **Reject: too far in future** |
| `1790000300` | +300 seconds | **Reject: too far in future** |

"Accept for time" only means the **timestamp passes the window check**, not that the request is authenticated. HMAC, key state, nonce, access permissions, and idempotency still need verification.

### 3.3. A Future Request Can Become Valid Later

Suppose the server receives `signedTs = 1790000031` when `now = 1790000000`. The request is rejected as **31 seconds** ahead. If an attacker resends the **exact signed request** one second later when `now = 1790000001`, the offset drops to **30 seconds** and the request can pass the timestamp check.

This is not a calculation bug: the acceptance window **slides forward with time**. Therefore:

- A request too far in the future must be **rejected upon receipt**, never "slept on until the right time" and processed automatically.
- When a request **is accepted for the first time**, the nonce must be claimed atomically so subsequent resends are not processed again.
- When a request was rejected as too far in the future, the nonce typically **was not claimed** because it failed authentication/freshness policy. A retry after the clock catches up could still be the first acceptance if the signature is valid.
- Clients should fix clock drift and generate a fresh request with a new timestamp/nonce, **never treating a future rejection as an invitation to retry blindly in a loop**.

If a system wishes to forbid "pre-signing a request and waiting for validity", it must set **futureTolerance = 0** or add another protocol mechanism (server challenges, expiring transaction tokens, or session bindings). One cannot simultaneously allow positive skew and claim future requests can never become valid.

## 4. Legitimate Causes of Future Timestamps

### 4.1. Client Clock Running Ahead

A client machine, IoT device, or container may have a wall clock **faster** than the server by several seconds due to:

- Missing or misconfigured NTP synchronization.
- VM/container clock adjustments after suspend/resume or live migration.
- Devices offline for long periods with inaccurate RTCs.
- Applications mixing multiple time sources and confusing units/clocks.
- Code using local timezones instead of epoch seconds.

A client 15 seconds ahead can still succeed under a 30-second future tolerance. A client 90 seconds ahead will be rejected; the solution is **fixing the time source**, not expanding the window to hours to "fix" one skewed machine.

### 4.2. Server Clock Itself Running Behind

A client with accurate UTC time can appear in the future if the server drifts backward. Multiple clients will then report future-timestamp errors on a specific zone/replica. Monitor:

- Node offsets against a trusted time source.
- Differences between gateway and backend when layers use separate clocks.
- NTP corrections, host pause/resume, live migrations, deploys, or infrastructure desyncs.
- Distribution of `signedTs - serverNow` for **HMAC-verified requests**, avoiding trusting statistics from unauthenticated callers.

Never use caller-provided timestamps to correct the server's clock. When the server clock becomes untrustworthy, endpoints requiring strict freshness should **fail closed** or drain traffic off that node until the clock recovers.

### 4.3. Do Networking and Queueing Make Requests Future-Dated?

Ordinary network latency causes a client-signed request to **arrive later at the server**, meaning timestamps skew **into the past**, not the future. A future timestamp typically points to a fast client clock, a slow server clock, or a caller deliberately setting a future time.

Still, if a request traverses a gateway and a long queue, the instant evaluated can vary by checkpoint. The contract must define **where `serverNow` is sampled**: at ingress arrival, when the verifier starts, or before business execution. Never trust a caller-sent `X-Received-At` header as trusted server time.

### 4.4. NTP and Monotonic Clocks

- **UTC/epoch wall clock:** used to compare client-signed timestamps.
- **Monotonic clock:** suited for measuring elapsed time/timeouts; not a Unix epoch time exchangeable across machines.
- **Server clock synchronization:** NTP/time service and health checks prevent erroneous freshness verdicts.

Never replace epoch timestamps with `System.nanoTime()`. Its origin is not shared across client and server machines.

## 5. What Risks Do Future Timestamps Introduce?

### 5.1. Extending the Request Reuse Window

Under the acceptance policy:

```text
now - pastTolerance <= ts <= now + futureTolerance
```

a request signed at `ts` can be valid during the server-time interval:

```text
ts - futureTolerance <= now <= ts + pastTolerance
```

With past=300 and future=30, **the total acceptance span is 330 seconds** (between the two endpoints; counting inclusive integer seconds yields 331 points). Do not mistakenly assume a timestamp "only has a 300-second window" when future skew is permitted.

Example:

```text
Signed timestamp:      1790000015
Earliest accepted now: 1790000015 - 30  = 1789999985
Latest accepted now:   1790000015 + 300 = 1790000315

Total span: 330 seconds
```

Without nonces, anyone capturing the **intact signed request** can replay it repeatedly during this span. HMAC keeps matching because the bytes are unchanged. Thus picking a smaller tolerance merely limits exposure; **nonce replay protection remains essential**.

### 5.2. Pre-Signing and Scheduled Abuse

Anyone holding the shared secret can generate new requests with future timestamps, even pre-generating a batch of requests inside the window. If a secret is compromised, an attacker can forge valid signatures for fresh timestamps/nonces and wait for the right moment.

No timestamp rule replaces **key revocation** upon secret compromise. Detect anomalies, revoke keys, issue new secrets, restrict credential permissions, and audit transactions.

### 5.3. Replay Across Multiple Replicas

A request with the same tag, nonce, and timestamp can be sent simultaneously to two nodes:

```mermaid
sequenceDiagram
    participant A as Attacker / Retry
    participant G as Gateway
    participant V1 as Verifier A
    participant V2 as Verifier B
    participant N as Shared nonce store
    A->>G: Request (in-window timestamp)
    G->>V1: Copy 1
    G->>V2: Copy 2
    V1->>V1: Valid HMAC + valid time window
    V2->>V2: Valid HMAC + valid time window
    V1->>N: Atomic claim(client, nonce)
    V2->>N: Atomic claim(client, nonce)
    N-->>V1: Success (single winner)
    N-->>V2: Duplicate (loser)
    V1-->>G: Process first request
    V2-->>G: Reject replay
```

If using per-node local `ConcurrentHashMap`s or non-atomic `GET` then `SET`, both copies can be processed. The system needs a shared store with **atomic insert-if-absent**, or an equivalent synchronization mechanism per policy.

### 5.4. Nonce TTL Must Cover the Permitted Future as Well

In an asymmetric window, a nonce claimed at the earliest instant `ts - futureTolerance` must be remembered until **after** `ts + pastTolerance`.

For a fixed timestamp, the last instant the request can remain valid is:

\[
\text{lastAcceptableServerTime} = \text{signedTs}+\text{pastTolerance}
\]

The nonce store must retain the nonce **at least past that instant**, plus a safety margin for verifier/store clock skew and processing latency.

Example:

```text
signedTs = 1790000015
pastTolerance = 300 s
futureTolerance = 30 s
retentionMargin = 60 s

latestAcceptableNow = 1790000315
nonceExpireAt       = 1790000375

If claimed at now=1789999985:
  minimum retention ≈ 390 seconds

If claimed at now=1790000000:
  minimum retention ≈ 375 seconds
```

TTL formula from claim time:

```text
expiresAt = signedTs + pastTolerance + safetyMargin
ttlAtClaim = max(1, expiresAt - trustedNow)
```

**Never hardcode a 300-second TTL from claim time** when 30 seconds of future skew is permitted: if accepted right at the early edge, the nonce can be forgotten **before the timestamp expires**.

The nonce key scope should bind at least to **environment and verified client/principal**. Scoping only by `(clientId, keyId, nonce)` lets a client reuse the same nonce across key rotation. Policy v1 uses `(environment, clientId, nonce)` so nonces are not reset when switching key IDs.

## 6. Contract `HTTP-HMAC-FUTURE-TIME-V1`

This is a **dedicated illustrative contract** designed to highlight future timestamps. Do not assume every HMAC API or protocol uses this exact format.

### 6.1. Mandatory Rules

1. Header `X-Timestamp` carries **Unix epoch seconds in ASCII decimal** (no signs, leading zeros, decimal points, exponents, leftover SP/HTAB, or Unicode chars).
2. Syntax `[1-9][0-9]{0,18}`, parsed via `Long.parseLong` rejecting overflow. System handles positive epochs only; pre-1970 epochs require a different contract.
3. Method, raw path/query, trusted authority, selected headers, and exact body digest belong in the canonical request; **timestamp and nonce must be in the MAC input**.
4. Mandatory signed header set: `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, and `x-nonce`. Header names converted to ASCII lowercase, single occurrence per field; reject duplicates, CR/LF, and invalid schemas.
5. Signature format is unpadded Base64url of the **full 32-byte HMAC-SHA256 tag** (43 characters). `X-Signature` is excluded from MAC input yet checked for duplicates and encoding.
6. Server enforces `pastTolerance=300s` and `futureTolerance=30s`; **inclusive boundaries**, evaluated against trusted server clock at authentication boundary.
7. Validation uses **bounds comparisons with overflow-checked addition/subtraction**, never narrowing `long` to `int` or taking absolute values of overflow-prone subtractions.
8. HMAC must match and key owner/algorithm/state must be valid before treating timestamp as authenticated metadata. Claim nonce **only after both MAC and window pass**.
9. Nonce must be claimed atomically by `(environment, verifiedClientId, nonce)`; expiry = `signedTs + 300 + safetyMargin` in a shared store.
10. Post-authentication, principal is constructed from the trusted credential, then authorization checks scope/resource/action. Never use future timestamps to bypass rate limits or schedule business execution.

### 6.2. Golden 11-Line Canonical Request

Fixture:

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000015
X-Nonce: Ft9uRe4qA2sK7bL5
X-Signature: <base64url-tag>

{"transferId":"t-204","amount":190000}
```

Exact canonical text: **11 lines**, joined by LF (`0x0A`), **no trailing LF**, UTF-8 encoded.

```text
HTTP-HMAC-FUTURE-TIME-V1
POST
/v1/transfers
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000015
x-nonce:Ft9uRe4qA2sK7bL5
083da4a45ea1b02f7817ef2722403bb6a6f06de8d53f905da1485e5670caaa9f
```

The last line is **lowercase hex SHA-256 of exact body bytes**. There is a `1` at the 15-second place in `1790000015`, and this value **remains unaltered** when building canonical input. The server parses it to an integer to check the time window, yet the MAC must protect the **exact contract-canonicalized string**.

### 6.3. Independent Golden HMAC Vector

The following values are computed from SHA-256/HMAC-SHA256 primitives independently of the Java example below:

```text
Server now fixture (epoch seconds): 1790000000
Signed timestamp (epoch seconds):   1790000015
Future offset:                      +15 seconds
Future tolerance:                   +30 seconds
Past tolerance:                     -300 seconds
Expected timestamp decision:        ACCEPTABLE

Test key (32 bytes, hex, TEST USE ONLY):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Exact body bytes (UTF-8, no final LF):
{"transferId":"t-204","amount":190000}

SHA-256(body) hex:
083da4a45ea1b02f7817ef2722403bb6a6f06de8d53f905da1485e5670caaa9f

Canonical request: 11 lines, 270 UTF-8 bytes, LF, no trailing LF

HMAC-SHA256 full 32-byte tag, lowercase hex:
6a6716912e4d2dde6d28739dc527f8270e89fd833f1c654773782a7aedfa539e

Base64url no-padding (43 chars):
amcWkS5NLd5tKHOdxSf4Jw6J_YM_HGVHc3gqeu36U54
```

**Distinguish two test categories:** golden HMAC tests prove canonical bytes and primitives are right; timestamp tests using an **injected clock** prove future/past window policy is right. Even when the golden HMAC is valid, a request carrying this fixture timestamp at real wall time today would be **too old** and rejected.

## 7. Java 17: Safe Future Timestamp Verification

### 7.1. Using `Clock` and Overflow-Safe Arithmetic

The functions below handle **timestamp policy only**, without verifying HMAC themselves. Call after validating request schema; for the complete pipeline, see Section 8.

```java
public final class FutureTimestampPolicyV1 {
    public static final long PAST_SECONDS = 300;
    public static final long FUTURE_SECONDS = 30;
    public static final long NONCE_SAFETY_MARGIN_SECONDS = 60;

    public enum Decision {
        ACCEPTABLE,
        TOO_OLD,
        TOO_FAR_FUTURE
    }

    private FutureTimestampPolicyV1() {}

    public static long parseCanonicalSeconds(String value) {
        if (value == null
                || !value.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                "Timestamp must be canonical Unix seconds");
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException invalid) {
            throw new IllegalArgumentException(
                "Timestamp does not fit signed 64-bit integer", invalid);
        }
    }

    public static Decision decide(long signedTs, long serverNow) {
        final long lowerBound;
        final long upperBound;
        try {
            lowerBound = Math.subtractExact(serverNow, PAST_SECONDS);
            upperBound = Math.addExact(serverNow, FUTURE_SECONDS);
        } catch (ArithmeticException invalidClock) {
            // Clock/policy outside trusted computation range.
            throw new IllegalStateException(
                "Cannot compute trusted freshness window", invalidClock);
        }

        if (signedTs < lowerBound) return Decision.TOO_OLD;
        if (signedTs > upperBound) return Decision.TOO_FAR_FUTURE;
        return Decision.ACCEPTABLE;
    }

    public static long nonceExpirationEpoch(long signedTs) {
        try {
            return Math.addExact(
                Math.addExact(signedTs, PAST_SECONDS),
                NONCE_SAFETY_MARGIN_SECONDS);
        } catch (ArithmeticException invalid) {
            throw new IllegalArgumentException(
                "Timestamp exceeds supported nonce expiry", invalid);
        }
    }
}
```

**Why not use `Math.abs(now - ts)`?**

- Subtracting two `long` values can overflow if inputs are deliberately huge.
- `Math.abs(Long.MIN_VALUE)` stays negative because no corresponding positive `long` exists.
- This lesson's window is **asymmetric**, so `abs` loses the "300s slow, 30s fast" logic.

**Why not auto-convert units?** `parseCanonicalSeconds` rejects out-of-contract formats. A millisecond value appearing far in the future gets rejected by the time window, rather than being divided by 1000 to "rescue" a buggy client.

### 7.2. Testing Boundaries with a Fixed Clock

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
    Instant.ofEpochSecond(1790000000L),
    ZoneOffset.UTC
);
long now = fixed.instant().getEpochSecond();

assert FutureTimestampPolicyV1.decide(
    1790000015L, now)
    == FutureTimestampPolicyV1.Decision.ACCEPTABLE;

assert FutureTimestampPolicyV1.decide(
    1790000030L, now)
    == FutureTimestampPolicyV1.Decision.ACCEPTABLE;

assert FutureTimestampPolicyV1.decide(
    1790000031L, now)
    == FutureTimestampPolicyV1.Decision.TOO_FAR_FUTURE;

assert FutureTimestampPolicyV1.decide(
    1789999700L, now)
    == FutureTimestampPolicyV1.Decision.ACCEPTABLE;

assert FutureTimestampPolicyV1.decide(
    1789999699L, now)
    == FutureTimestampPolicyV1.Decision.TOO_OLD;

assert FutureTimestampPolicyV1.nonceExpirationEpoch(
    1790000015L) == 1790000375L;
```

In a lab, Java `assert` can run with flag `-ea`; in formal test suites, use JUnit assertions so the JVM does not skip `assert` by default.

### 7.3. Do Not Parse and Reformat When Computing HMAC

Suppose the client signs string `1790000015`. The verifier should:

- Validate schema and parse `long` to check the time window.
- Use the **exact received canonical string** as the `x-timestamp:1790000015` component of the canonical request.
- Never add timezones, convert to ISO-8601, divide by 1000, or round.
- Never accept `01790000015` as an alias for the same number under contract V1.

This keeps signature inputs identical across Java/JavaScript/Go and avoids parser disagreements.

## 8. Java 17: Verifying HMAC, Future Skew, and Nonce in One Pipeline

This is a practical skeleton assembling temporal policy with cryptographic verification. The HTTP adapter must supply the **exact request components controlled by the parser and gateway**; never derive `trustedAuthority` or principal from untrusted `X-Forwarded-*` headers.

### 8.1. Credential and Nonce Store Contracts

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacFutureRequestV1 {
    public record Request(
        String method,
        String rawPath,
        String rawQuery,
        String trustedAuthority,
        String contentType,
        String clientId,
        String keyId,
        String timestampText,
        String nonce,
        byte[] exactBodyBytes
    ) {}

    public record Credential(
        String ownerClientId,
        String keyId,
        String algorithm,
        boolean active,
        long notBeforeEpochSeconds,
        long expiresAtEpochSeconds,
        byte[] secret
    ) {}

    public record VerifiedPrincipal(String clientId) {}

    public interface CredentialStore {
        // Environment is pinned in trusted server configuration.
        Optional<Credential> find(
            String environment, String clientId, String keyId);
    }

    public interface NonceStore {
        // Must be atomic, shared across verifiers, and have TTL/expiration.
        // False = nonce exists; storage failures must fail-closed.
        boolean claim(
            String environment,
            String verifiedClientId,
            String nonce,
            long expiresAtEpochSeconds);
    }

    private HmacFutureRequestV1() {}

    private static void validate(Request r) {
        if (r == null
                || r.exactBodyBytes() == null
                || r.exactBodyBytes().length > 1_048_576
                || !"POST".equals(r.method())
                || !"/v1/transfers".equals(r.rawPath())
                || !"currency=VND".equals(r.rawQuery())
                || !"api.example.test".equals(r.trustedAuthority())
                || !"application/json".equals(r.contentType())
                || r.clientId() == null
                || !r.clientId().matches("[A-Za-z0-9._-]{1,64}")
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || r.nonce() == null
                || !r.nonce().matches("[A-Za-z0-9_-]{16,64}")) {
            throw new IllegalArgumentException(
                "Invalid request or signed component");
        }
        FutureTimestampPolicyV1.parseCanonicalSeconds(
            r.timestampText()
        );
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        validate(r);
        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
            .digest(r.exactBodyBytes());
        String bodySha = HexFormat.of().formatHex(bodyDigest);

        String canonical = String.join("\n",
            "HTTP-HMAC-FUTURE-TIME-V1",
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            "authority:" + r.trustedAuthority(),
            "content-type:" + r.contentType(),
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestampText(),
            "x-nonce:" + r.nonce(),
            bodySha
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] decodeSignature(String text) {
        // Full HMAC-SHA256 32 bytes -> 43 Base64url chars, no padding.
        if (text == null || !text.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid signature format");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                "Malformed Base64url tag", invalid);
        }
        String reencoded = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(bytes);
        if (bytes.length != 32 || !reencoded.equals(text)) {
            throw new IllegalArgumentException(
                "Noncanonical HMAC signature");
        }
        return bytes;
    }

    private static byte[] mac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "Configured HMAC secret missing/too short");
        }
        Mac hmac = Mac.getInstance("HmacSHA256");
        hmac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return hmac.doFinal(data);
    }

    // Only this method returns VerifiedPrincipal.
    public static Optional<VerifiedPrincipal> verify(
        Request request,
        String receivedSignature,
        String environment,
        CredentialStore credentials,
        NonceStore nonces,
        Clock trustedServerClock
    ) throws GeneralSecurityException {
        // Request is checked for header occurrences/duplicates/CRLF by parser
        // before building Request record. Re-validate internal schema.
        byte[] input = canonicalBytes(request);
        byte[] receivedTag = decodeSignature(receivedSignature);

        // clientId, keyId are still caller-declared selectors (unauthenticated).
        Optional<Credential> found = credentials.find(
            environment, request.clientId(), request.keyId());
        if (found.isEmpty()) return Optional.empty();

        Credential c = found.get();
        long now = trustedServerClock.instant().getEpochSecond();
        if (!c.active()
                || !request.clientId().equals(c.ownerClientId())
                || !request.keyId().equals(c.keyId())
                || !"HmacSHA256".equals(c.algorithm())
                || now < c.notBeforeEpochSeconds()
                || now >= c.expiresAtEpochSeconds()) {
            return Optional.empty();
        }

        // Never treat merely finding a key ID/secret as authenticated.
        byte[] expectedTag = mac(c.secret(), input);
        if (!MessageDigest.isEqual(expectedTag, receivedTag)) {
            return Optional.empty();
        }

        long signedTs =
            FutureTimestampPolicyV1.parseCanonicalSeconds(
                request.timestampText());
        if (FutureTimestampPolicyV1.decide(signedTs, now)
                != FutureTimestampPolicyV1.Decision.ACCEPTABLE) {
            return Optional.empty();
        }

        // TTL covers entire acceptable span of signed timestamp.
        long nonceExpiry =
            FutureTimestampPolicyV1.nonceExpirationEpoch(signedTs);

        // Claim nonce atomically only after HMAC + time window pass.
        if (!nonces.claim(
                environment, c.ownerClientId(),
                request.nonce(), nonceExpiry)) {
            return Optional.empty();
        }

        // Authenticated identity from trusted credential, not role header.
        return Optional.of(
            new VerifiedPrincipal(c.ownerClientId())
        );
    }

    // Lab fixture use only; real clients require client-specific keys.
    public static String signForTest(Request r, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(mac(secret, canonicalBytes(r)));
    }
}
```

**Important limitations:** This example is a skeleton for **one exact route** and implements neither an HTTP adapter, nonce store, permission engine, nor KMS. The HTTP server must reject duplicate signed headers, duplicate signature headers, malformed HTTP, and invalid body/content codings **before** constructing `Request`. If a framework exposes only a folded single value, the verifier here cannot detect that the wire request carried multiple occurrences.

A real credential store must enforce owner, environment, algorithm, key rotation/revocation, cache consistency, and permissions. The `active` flag in the demo is a simplified model; revoking a leaked secret requires propagating state across all replicas. Exceptions from JCA/KMS/nonce store must **fail closed**, never caught to return a principal.

### 8.2. Test Fixture with Injected Clock and Mock Nonce Store

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HexFormat;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;

byte[] testSecret = HexFormat.of().parseHex(
    "000102030405060708090a0b0c0d0e0f"
  + "101112131415161718191a1b1c1d1e1f"
);

var request = new HmacFutureRequestV1.Request(
    "POST", "/v1/transfers", "currency=VND",
    "api.example.test", "application/json",
    "merchant-42", "key-2026-b",
    "1790000015", "Ft9uRe4qA2sK7bL5",
    "{\"transferId\":\"t-204\",\"amount\":190000}"
        .getBytes(StandardCharsets.UTF_8)
);
String golden = "amcWkS5NLd5tKHOdxSf4Jw6J_YM_HGVHc3gqeu36U54";
byte[] canonical = HmacFutureRequestV1.canonicalBytes(request);

if (canonical.length != 270
        || !golden.equals(
            HmacFutureRequestV1.signForTest(request, testSecret))) {
    throw new AssertionError("Golden canonical/HMAC mismatch");
}

var credentialStore =
    (HmacFutureRequestV1.CredentialStore)
    (environment, clientId, keyId) ->
        "test".equals(environment)
        && "merchant-42".equals(clientId)
        && "key-2026-b".equals(keyId)
        ? Optional.of(new HmacFutureRequestV1.Credential(
            "merchant-42", "key-2026-b", "HmacSHA256", true,
            1789990000L, 1790100000L, testSecret))
        : Optional.empty();

// AtomicBoolean simulates a single TEST instance, NOT a shared nonce store.
AtomicBoolean claimed = new AtomicBoolean(false);
var nonceStore = (HmacFutureRequestV1.NonceStore)
    (environment, clientId, nonce, expiresAt) ->
        !claimed.getAndSet(true);

Clock onTime = Clock.fixed(
    Instant.ofEpochSecond(1790000000L),
    ZoneOffset.UTC
);

if (HmacFutureRequestV1.verify(
        request, golden, "test",
        credentialStore, nonceStore, onTime).isEmpty()) {
    throw new AssertionError("Valid +15-second request should pass");
}
if (HmacFutureRequestV1.verify(
        request, golden, "test",
        credentialStore, nonceStore, onTime).isPresent()) {
    throw new AssertionError("Same nonce must be rejected on replay");
}

// Test TOO FAR FUTURE request: same signedTs, serverNow moved back 16s more.
Clock tooEarly = Clock.fixed(
    Instant.ofEpochSecond(1789999984L),
    ZoneOffset.UTC
);
AtomicBoolean otherClaimed = new AtomicBoolean(false);
var anotherNonceStore = (HmacFutureRequestV1.NonceStore)
    (environment, clientId, nonce, expiresAt) ->
        !otherClaimed.getAndSet(true);

if (HmacFutureRequestV1.verify(
        request, golden, "test",
        credentialStore, anotherNonceStore, tooEarly).isPresent()) {
    throw new AssertionError("Future +31 s must be rejected");
}
if (otherClaimed.get()) {
    throw new AssertionError("Too-future request must not claim nonce");
}
```

The `AtomicBoolean` example only proves **single claim** in a lab; it does not protect multiple instances, lacks TTL, and is insufficient for production. Real implementations need shared atomic storage keyed on `(environment,verifiedClientId,nonce)`, contract-aligned expiry, and store-error handling.

**Do not use the fixture timestamp as real current time.** The fixture pins to 2026-09-21 UTC; production tests must use a trusted runtime clock, fresh nonces, test secrets, and re-signed requests. Golden vector and temporal policy are **two separate tests**.

## 9. Right Pipeline: From HMAC to Freshness then Authorization

```mermaid
flowchart TD
    A["HTTP request over TLS"] --> B{"Parser: syntax, body/headers, duplicates?"}
    B -- "Invalid" --> X["Reject"]
    B -- "Valid" --> C["Read clientId, keyId, and signed timestamp"]
    C --> D["Lookup credential by environment + clientId + keyId"]
    D --> E{"Owner, ACTIVE, algorithm, lifetime valid?"}
    E -- "No" --> X
    E -- "Yes" --> F["Build canonical bytes including timestamp/nonce"]
    F --> G{"HMAC raw tag matches?"}
    G -- "No" --> X
    G -- "Yes" --> H{"serverNow - 300 <= signedTs <= serverNow + 30?"}
    H -- "No" --> X
    H -- "Yes" --> I{"Atomic nonce claim by principal succeeded?"}
    I -- "No" --> X
    I -- "Yes" --> J["Verified principal from credential"]
    J --> K{"Authorization by action/scope/resource?"}
    K -- "No" --> Z["403 / deny policy"]
    K -- "Yes" --> L["Idempotency + business processing"]
```

Three points about ordering:

**1. HMAC must match before trusting client-sent timestamps.** Schema parsing of the timestamp may happen early to bound inputs, yet never let an unauthenticated timestamp affect the shared nonce store or business decisions.

**2. Check the time window before claiming the nonce.** If a timestamp is too far in the future, do not occupy a slot in the nonce store. As time catches up, a client might resend the signed request, and the first accepted attempt will claim the nonce.

**3. Authorization always follows authentication.** Even for requests with valid timestamps, matching HMACs, and fresh nonces, a principal may act only on resources within granted permissions. Never let a client-signed `owner` parameter bypass permissions.

**Note on status codes:** Per API contract, malformed timestamps may receive `400`; invalid credentials/HMAC or freshness failures typically receive `401`; authenticated principals lacking permissions typically receive `403`. Public responses should not expose key ID details or key states; infrastructure clock/nonce-store errors must be classified and fail closed rather than silently turning into successful authentication.

## 10. Gateways, Proxies, and Multi-Node Clocks

### 10.1. Client Signs with Clock A, Gateway Verifies with Clock B

In a distributed system, gateway and backend clocks can diverge:

```text
client signedTs = 1790000015

Gateway A now  = 1790000000 => +15 s -> ACCEPTABLE
Gateway B now  = 1789999979 => +36 s -> TOO FAR FUTURE
Backend C now  = 1790000020 =>  -5 s -> ACCEPTABLE
```

With the exact same HMAC tag, the request can be handled inconsistently. This is **clock-policy drift**. Requirements:

- Synchronize clocks across all verifiers using a trusted source; monitor offsets and health.
- Use a single past/future skew policy version; avoid +30s at the gateway yet +5m at the backend.
- Designate one layer as **owner of freshness/replay verification**. If verified at the gateway, the backend receives the verified principal over an authenticated internal channel; never let a layer alter the timestamp and re-verify.
- When a node drifts outside operational limits, drain traffic off it or fail closed per policy.

Never let the backend trust an `X-Verified-At` or `X-Original-Timestamp` header sent by Internet callers. If a gateway must pass trusted ingress arrival time, **protect the provenance and integrity** of that internal assertion.

### 10.2. Where Is "Request Receive Time"?

A common choice is `serverNow` at the **authentication boundary**, after the HTTP parser accepts the request and before constructing the verified principal. If using ingress time to avoid queue skew, record and pass it **within a trusted security context**, enforcing max processing latency caps.

If a gateway checked freshness upon entry yet held the request queued for hours before executing payment, enforce a **maximum processing delay** or reauthorization/revalidation. Checking the timestamp at ingress **does not grant permission** to defer transaction intent indefinitely.

### 10.3. Proxy Rewrites and Time Formatting

| Transformation | Risk | What to test |
| --- | --- | --- |
| Gateway changes `X-Timestamp` header name casing | HTTP header names are case-insensitive | Still extracts exact field |
| Proxy trims OWS during framing | Post-parser value may change representation | Clear contract; never sanitize CR/LF arbitrarily |
| Proxy adds/edits timestamp value | Client signature invalidated | HMAC fails; do not alter signed headers |
| Client sends both seconds and milliseconds | Parser disagreement | Accept canonical seconds only |
| Gateway modifies `Host`/path/query | Canonical input differs; route may change | Verify before rewrite/trusted representation |
| Proxy re-serializes JSON body | Body SHA-256 digest differs | Hash exact bytes at defined boundary |
| HTTP/1.1 → HTTP/2/3 | Framing/header names differ | Sign semantic components per contract |
| Backend invoked bypassing gateway | Bypasses authn/time checks | Block direct access or enforce equivalent verification |
| Two verifiers both claim nonce | Replay logic wrongly blocks valid request | Single replay owner or clear orchestration |
| One node has severely slow clock | Rejects legitimately valid requests | Clock-health checks, fail-closed/drain node |

**TLS** protects requests in transit, yet does not prevent replay when someone holds a copy of a valid request. HMAC protects the integrity of the signed timestamp; **nonces** block reusing the same request within the acceptance window.

## 11. Designing Tests for "Future-Dated Requests"

Tests must clearly separate **timestamp policy**, **HMAC signature**, **nonce replay**, and **gateway integration**. Calling `Clock.systemUTC()` directly in tests causes time-dependent flakiness; inject clocks and use fixed fixtures.

### 11.1. Boundary Tests

| Test | signedTs with serverNow=1790000000 | Expected outcome |
| --- | --- | --- |
| T01 | `1789999699` (-301s) | TOO_OLD |
| T02 | `1789999700` (-300s) | ACCEPTABLE, exact boundary |
| T03 | `1789999701` (-299s) | ACCEPTABLE |
| T04 | `1789999999` (-1s) | ACCEPTABLE |
| T05 | `1790000000` (0s) | ACCEPTABLE |
| T06 | `1790000001` (+1s) | ACCEPTABLE |
| T07 | `1790000015` (+15s) | ACCEPTABLE |
| T08 | `1790000029` (+29s) | ACCEPTABLE |
| T09 | `1790000030` (+30s) | ACCEPTABLE, exact boundary |
| T10 | `1790000031` (+31s) | TOO_FAR_FUTURE |
| T11 | `1790000300` (+300s) | TOO_FAR_FUTURE |
| T12 | `Long.MAX_VALUE` | Rejected by time window, no overflow |
| T13 | Computing bounds with clock outside `long` range | Fail-closed when `addExact/subtractExact` overflows |

### 11.2. Schema and Signed Data

| Test | Timestamp/input | Expected outcome |
| --- | --- | --- |
| S01 | `1790000015` | Canonical parse to `long` |
| S02 | `01790000015` | Reject leading zero |
| S03 | `+1790000015` or `-1790000015` | Reject sign |
| S04 | `1790000015.0` | Reject decimal |
| S05 | `1.790000015e9` | Reject exponent |
| S06 | `1790000015000` (milliseconds) | Do not divide by 1000; too far future |
| S07 | `" 1790000015 "` post-semantic parser | Reject SP, never auto-trim in app |
| S08 | Unicode digits or NBSP | Reject non-ASCII |
| S09 | 20 digits exceeding schema/`Long.parseLong` | Reject |
| S10 | 19 digits exceeding `Long.MAX_VALUE` | Reject parse overflow |
| S11 | Alter `X-Timestamp` post-signing, keep tag | HMAC mismatch |
| S12 | Two `X-Timestamp` headers (same or different case) | Reject duplicate before MAC |
| S13 | Timestamp with CR/LF/obs-fold | Reject at HTTP parser |
| S14 | Golden body SHA-256 and canonical request | 11 lines, 270 bytes, matching digest |
| S15 | Golden HMAC-SHA256 Base64url | `amcWkS5NLd5tKHOdxSf4Jw6J_YM_HGVHc3gqeu36U54` |
| S16 | Padded/non-canonical or wrong-length signature header | Reject encoding, establish no principal |

### 11.3. Replay, Key State, and Business Logic

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| R01 | Future +15s, valid HMAC, fresh nonce | Authn can succeed |
| R02 | Future +31s, valid HMAC | Reject; **do not claim nonce** |
| R03 | Resend R02 after 1 second, now +30s | Can be first acceptance since nonce unclaimed |
| R04 | Replay already-accepted request, same nonce | Reject replay even if timestamp still in window |
| R05 | Two replicas receive same nonce concurrently | At most one atomic claim succeeds |
| R06 | Nonce TTL only 300s from accept at future edge | Test exposes too-short TTL |
| R07 | Nonce TTL through `ts+300+margin` | Does not forget nonce before validity expires |
| R08 | Same nonce across key rotation of same client | Reject if claimed in client namespace |
| R09 | `REVOKED` key, mathematically valid MAC | Reject credential |
| R10 | Secret leaked, attacker signs fresh request | Revocation needed to block; nonce alone insufficient |
| R11 | Nonce store unavailable | Fail-closed for sensitive endpoints |
| R12 | Client clock 90s ahead | Reject rather than raising tolerance infinitely |
| R13 | Active credential lacking `transfers:create` | Authn passes, authz `403` |
| R14 | Owner in body does not belong to verified principal | Authorization rejects |
| R15 | Retry request with fresh nonce yet same transfer ID | Check idempotency to avoid duplicate transactions |
| R16 | Key rotation with different key ID, same algorithm | Timestamp/HMAC format unchanged; matches new secret |

### 11.4. Proxy/Gateway and Clock Stability

| Test | Condition | Expected outcome |
| --- | --- | --- |
| I01 | Gateway A accurate, gateway B 40s behind | Test exposes inconsistent freshness outcomes |
| I02 | NTP steps node clock back 2 minutes | Monitoring/health flag; never silently widen future tolerance |
| I03 | NTP jumps node clock forward suddenly | Avoid false accepts; fail-closed if clock untrusted |
| I04 | HTTP/1.1 → HTTP/2 lowercase names | Timestamp semantics unchanged |
| I05 | Proxy rewrites `X-Timestamp` | Signature fails or rejected |
| I06 | Gateway rewrites path/authority/body | HMAC mismatch or verify before rewrite |
| I07 | Caller self-declares `X-Received-At` | Not used as trusted `serverNow` |
| I08 | Direct backend access bypassing gateway | Blocked or equivalent verifier enforced |
| I09 | Queue holds request 1 hour after ingress verify | Processing-time policy blocks stale execution |
| I10 | Client floods future-rejected requests | Rate limit, telemetry, yet never claim bad nonces |
| I11 | Server errors expose key state details or internal offset | Verify minimized information disclosure |
| I12 | Multiple replicas/shared replay store | Uniform revocation, window, and nonce policies |

### 11.5. Useful Property-Based Tests

- With fixed `now` and window `[-300,+30]`, every timestamp in this range evaluates to **ACCEPTABLE**; outside yields `TOO_OLD` or `TOO_FAR_FUTURE`.
- As `now` steadily advances, a fixed timestamp transitions **TOO_FAR_FUTURE → ACCEPTABLE → TOO_OLD**; never reverses while clock advances normally.
- For every valid signed timestamp, `nonceExpirationEpoch(ts)` exceeds `ts + pastTolerance` when safety margin is positive.
- For every timestamp edit without re-signing, the old golden tag is rejected (barring negligible MAC collision probability).
- For every request passing HMAC and time window, only **one atomic nonce claim** can succeed in the same client namespace.
- For every malformed/overflowing timestamp input, the verifier never yields a principal or invokes business handlers.

**Avoid flaky tests:** never read real wall time and `sleep` waiting for a 30-second boundary. Use injected `Clock.fixed` and boundary unit tests. Only infrastructure integration tests check real clocks, under explicit safety buffers and operational preconditions.

## 12. Real-World Scenarios and Analysis

### A. Client 15 Seconds Ahead of Server

Client has a valid HMAC, `X-Timestamp` +15 seconds in the future. API has 30-second future tolerance, fresh nonce.

**Analysis:** Request **passes the time window**. Once MAC, key state, nonce, and permissions are verified, it can be processed. Do not automatically reject every timestamp ahead of `serverNow`; that breaks compatibility with devices having slight clock skew.

### B. Client 2 Minutes Ahead

Same request, yet client clock runs 120 seconds ahead of server. The team proposes raising future tolerance to 5 minutes because a key client keeps getting 401s.

**Analysis:** This is a time-synchronization operational issue. Widening the window extends the **acceptance lifetime of pre-signed/replayed requests** system-wide. Prioritize fixing the client clock, monitoring drift, and bounding controlled exceptions (if policy permits), rather than raising global tolerance just to mask a bug.

### C. Request Rejected at +31 Seconds, Then Accepted at +30 Seconds

A request with a valid HMAC tag is rejected when its timestamp is 31 seconds ahead of the server. One second later, that exact request is resent and passes the time window.

**Analysis:** This is a direct consequence of the allowed interval. Since the nonce was not claimed on the first rejection, the retry can be accepted as the first use. Once accepted, the nonce must be claimed, rejecting any subsequent replay. If a product rejects this behavior, change the policy/protocol rather than adding sleeps or bypassing nonces.

### D. 300-Second Nonce TTL with 30-Second Future Tolerance

A request signed +30 seconds in the future is accepted at the earliest edge. The server claims the nonce with a 300-second TTL. Once the TTL expires, the request's timestamp **remains valid for another 30 seconds**.

**Analysis:** This is a **replay gap**. The nonce must survive until **`signedTs + pastTolerance + safetyMargin`**, not merely "300 seconds from seeing the nonce". Test expiration boundaries against the shared store.

### E. Two Gateways with Different Clocks

One gateway has accurate time while another lags by 40 seconds; policy permits only +30 seconds. An accurate client succeeds through A yet gets rejected as a future request through B.

**Analysis:** Monitor and synchronize clocks, rather than "fixing" it by weakening security checks on B. The layer owning authn/freshness must maintain reliable clocks and uniform policy. When a node falls badly out of sync, fail closed or drain traffic.

### F. Valid HMAC, Yet Secret Compromised

An attacker obtains the shared secret, crafts a request at +20 seconds with a fresh random nonce, and signs a valid HMAC.

**Analysis:** HMAC and nonce can both pass cleanly; the attacker possesses the secret. **Revoke the key**, issue a new secret, restrict permissions, and investigate. Blocking future timestamps cannot remediate key compromise.

### G. Valid Future Timestamp, Yet Unauthorized Account

`merchant-42` sends a +10-second request with valid HMAC and fresh nonce, yet the body initiates a transfer from `merchant-73`'s account.

**Analysis:** Authentication can succeed, yet **authorization must deny** if the principal lacks access to that account. Timestamp, nonce, and HMAC do not replace permission checks or idempotency.

## 13. Future-Dated Requests Implementation Checklist

- [ ] Timestamp uses **UTC Unix epoch seconds**, canonical ASCII decimal format, without guessing milliseconds or timezones.
- [ ] `X-Timestamp` appears exactly once and **is included in HMAC input**, unaltered after signing.
- [ ] Separate **pastTolerance** and **futureTolerance** configured, explicitly documenting inclusive/exclusive bounds and accepted values.
- [ ] Keep future tolerance small per threat model/clock health; never widen infinitely to "cure" clock drift.
- [ ] Use an injectable `Clock` for testing; UTC wall clock for epoch comparison, monotonic clock strictly for elapsed duration.
- [ ] Validate schema/overflow and compare bounds with overflow-safe arithmetic; never use `Math.abs(now - ts)` for asymmetric windows.
- [ ] Full raw HMAC tag verified using shared secret matching client/key ID, key state, and algorithm; do not trust timestamp before MAC.
- [ ] Out-of-bounds future timestamps **must be rejected upon receipt**; never sleep waiting for the request to "become timely".
- [ ] Claim nonce **after valid HMAC and freshness**, using a shared atomic store across verifiers.
- [ ] Compute nonce TTL until **`signedTs + pastTolerance + safetyMargin`**, accounting for future skew lengthening the window.
- [ ] Scope nonces by environment + verified client, avoiding accidentally resetting anti-replay across key rotation.
- [ ] Monitor client drift and gateway/replica NTP offsets; fail closed when server clock is untrustworthy.
- [ ] Define `serverNow` sampling point at the trust boundary; if queued long, enforce time limits prior to execution.
- [ ] Test gateway/proxy rewrites on method/URI/headers/body, HTTP/1.1/2/3, signed timestamps, and forwarded headers.
- [ ] Synchronize key rotation/revocation across all replicas; revoke leaked secrets rather than tightening timestamps alone.
- [ ] Verified principal constructed only after authentication; **separate authorization per principal/scope/action/resource**.
- [ ] For sensitive transactions, enforce idempotency and retry limits to prevent duplicate processing across distinct nonces.
- [ ] Use TLS, protect secrets, and avoid logging tags, full requests, or unnecessary sensitive timestamp metadata.
- [ ] Golden vector and boundary tests must run independently; never treat `sign() == verify()` as proof of contract compliance.

**Conclusion:** *Future-dated requests* are a normal scenario arising from **clock skew**, yet must be bounded with **tight future tolerance, explicit boundaries, and a trusted server clock**. A +15-second timestamp can be valid under a +30-second contract; +31 seconds must be rejected. More importantly, permitting future timestamps expands the total validity lifetime of a request, making **atomic nonce claims and sufficient TTL** mandatory. HMAC, key state, anti-replay, gateway integrity, and **authorization** remain independent controls that must work together.
