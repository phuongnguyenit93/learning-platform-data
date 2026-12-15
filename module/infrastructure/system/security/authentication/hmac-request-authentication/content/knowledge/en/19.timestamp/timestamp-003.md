# UTC in HMAC Authentication Timestamps: Signing a Consistent Instant, Verifying Freshness Accurately

> **Chapter:** Timestamp  
> **Lesson:** UTC  
> **Context:** Designing HTTP request authentication using HMAC with a shared secret. Client and server build a canonical request consisting of method, URI, headers, or body per a signing contract; the timestamp aids anti-replay when combined with a nonce. This lesson explains why a **global time reference** is needed, how to represent UTC in Java 17+, how to check time windows, and practical pitfalls across gateways, multi-timezone systems, clock skew, and key rotation.

## 1. What Problem Does UTC Solve?

An HMAC system may have a client in Vietnam, a server in Europe, a gateway in the US, and multiple instances verifying requests concurrently. If each machine signs or checks timestamps using **local wall-clock time** without an accompanying timezone, two machines can interpret **two different instants** for the same string.

Example:

```text
2026-01-01 07:00:00  (Vietnam time, UTC+07:00)
2026-01-01 00:00:00  (UTC)
2025-12-31 19:00:00  (New York, UTC-05:00 at this instant)
```

All three strings above can refer to **the exact same instant**: `2026-01-01T00:00:00Z`. They differ in **wall-clock display**, not in the actual instant.

**UTC (Coordinated Universal Time)** provides a shared time convention across systems. In request authentication, what matters most is **comparing along a single timeline**, independent of the display timezone of the client or server machine.

The security question is not: "What time is it right now on the server according to some timezone?" Rather, it is:

> **What instant does the signed timestamp represent, and does the difference between that instant and the instant the server receives/verifies the request fall within the permitted policy?**

### Lesson Objectives

After this lesson, learners can:

- Distinguish **UTC**, **time zone**, **UTC offset**, `Instant`, and **Unix epoch seconds**.
- Generate timezone-independent timestamps using Java's `Instant.now(clock).getEpochSecond()`.
- Specify **one canonical timestamp form** in the signing contract; never confuse seconds, milliseconds, or local date-time strings.
- Check too-old/too-far-future timestamps, boundary cases, and clock skew with an injectable `Clock`.
- Sign the timestamp into the HMAC; combine with a nonce for true anti-replay.
- Design replay store TTLs matching the time window and handle desynchronized clocks.
- Test across multiple timezones, DST, proxies/gateways, key rotation, and distinguish authentication from authorization.

## 2. UTC, Time Zone, Offset, and `Instant` Are Not the Same Concept

| Concept | Example | Relevance to HTTP HMAC |
| --- | --- | --- |
| **UTC** | `2026-01-01T00:00:00Z` | Unified time reference so both sides compare the exact same instant. |
| **UTC offset** | `+07:00`, `-05:00` | Offset recorded alongside a date-time string; not a historical region name. |
| **Time zone** | `Asia/Ho_Chi_Minh`, `America/New_York` | Calendar/display rule set, potentially involving DST or legislative changes. |
| **LocalDateTime** | `2026-01-01T07:00:00` | **Has no offset/time zone**: by itself, it does not sufficiently define a global instant. |
| **OffsetDateTime** | `2026-01-01T07:00:00+07:00` | Date-time with offset, convertible to `Instant`. |
| **ZonedDateTime** | `2026-01-01T07:00:00+07:00[Asia/Ho_Chi_Minh]` | Date-time with time zone rules; suited for display/calendars. |
| **Instant** | `2026-01-01T00:00:00Z` | A point on the timeline; suited for authentication timestamps. |
| **Unix epoch seconds** | `1767225600` | Number of seconds since epoch `1970-01-01T00:00:00Z`, timezone-independent. |

**The `Z` character** in ISO 8601/RFC 3339 time formats denotes **a zero offset from UTC**. It is not a magical character inherently understood by HMAC; it is merely one timestamp representation.

### Same Instant, Multiple Display Forms

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

Instant instant = Instant.parse("2026-01-01T00:00:00Z");

ZonedDateTime vietnam =
        instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
ZonedDateTime newYork =
        instant.atZone(ZoneId.of("America/New_York"));

System.out.println(instant);  // 2026-01-01T00:00:00Z
System.out.println(vietnam);  // 2026-01-01T07:00+07:00[Asia/Ho_Chi_Minh]
System.out.println(newYork); // 2025-12-31T19:00-05:00[America/New_York]
System.out.println(instant.getEpochSecond()); // 1767225600

OffsetDateTime offsetTime =
        OffsetDateTime.parse("2026-01-01T07:00:00+07:00");
System.out.println(offsetTime.toInstant().equals(instant)); // true
```

**Do not** use `LocalDateTime.now().toString()` as an HMAC timestamp if the contract lacks an offset/time zone. Machine A may interpret the string under timezone A, machine B under timezone B, treating the request as skewed by hours.

### UTC Does Not Mean "The Machine Must Set Its Time Zone to UTC"

A machine can have its default zone set to `Asia/Ho_Chi_Minh` or `America/New_York` and still generate the exact same epoch seconds at the same instant:

```java
long signedAt = Instant.now().getEpochSecond();
```

`Instant` does not derive timestamp meaning from `ZoneId.systemDefault()`. Therefore, **changing the JVM/OS time zone to UTC is not required for HMAC to be accurate**. What is required is using a sufficiently accurate clock source and converting to **the agreed-upon instant representation**.

However, standardizing logs, monitoring, and timestamp storage to UTC helps operations, because it reduces confusion when reading multi-region traces.

## 3. Unix Epoch Seconds: A Timestamp Format Suited to Signing Contracts

In many custom request authentication protocols, the timestamp is transmitted as **a decimal integer of seconds elapsed since the Unix epoch**.

```text
Epoch base:    1970-01-01T00:00:00Z
Timestamp :    1767225600
Equivalent:    2026-01-01T00:00:00Z
```

Advantages:

- One instant yields one integer value, unaffected by local machine time zones or date formatting.
- Easy to parse, check length, and compare time intervals.
- No need to convert `dd/MM/yyyy` or resolve timezone names.
- Avoids equivalent UTC string representations differing in the signing input.
- Convenient for verbatim signed timestamps and replay caches.

**Note:** Unix/POSIX time counts seconds using a convention that does not represent a leap second as a separately numbered second; Java `Instant` provides standard time APIs, and one should not manually construct timestamps by parsing `23:59:60` strings unless the contract defines how to handle them. For typical HTTP request authentication, use consistent epoch seconds rather than custom leap-second handling.

### Seconds vs. Milliseconds

This is a very common real-world bug:

```java
long epochSeconds = Instant.now().getEpochSecond();
long epochMillis = System.currentTimeMillis();
```

At the same instant in the 2020s:

```text
epoch seconds      ~ 1_7xx_xxx_xxx       (10 digits)
epoch milliseconds ~ 1_7xx_xxx_xxx_xxx   (13 digits)
```

If the server expects **seconds** but the client sends **milliseconds**, the difference is not a few minutes, but thousands of years. **Do not auto-guess the unit** by "dividing by 1000 if the number looks long" within the same contract version: doing so accepts ambiguous forms and causes interoperability failures.

**Good contract:** explicitly specifies epoch seconds, an ASCII decimal digit sequence, **no minus/plus signs, no whitespace, no floats, and no leading zeros**. The lesson example uses 10–11 digits to illustrate the current era and a near-future period; long-lived APIs can define a different grammar while preventing overflow.

## 4. Can ISO 8601/RFC 3339 String Timestamps Be Used?

Yes, **if the protocol specifies them very strictly**. For example:

```text
2026-01-01T00:00:00Z
2026-01-01T07:00:00+07:00
2025-12-31T19:00:00-05:00
```

They can refer to the same instant. However, **HMAC signs bytes**, so three strings produce **three different signing inputs** if the client signs verbatim.

If accepting string timestamps:

1. Pick a single format, e.g., **UTC with `Z`**, second precision, no fractional part.
2. Parse with a strict parser, rejecting non-canonical values or non-`Z` offsets if disallowed by the contract.
3. Format/validate into **one canonical string** before putting it into the signing input.
4. Ensure the sent value and the value signed by the verifier follow the exact same rules.
5. Test invalid calendar dates/times, leap seconds, fractional seconds, offsets, and uppercase/lowercase per specification.

Thus, **there is no rule saying "HMAC timestamps must be numeric"**. That is a protocol choice. This lesson chooses **epoch seconds** to eliminate most time-format ambiguity.

### When to Use `Instant.parse`?

`Instant.parse("2026-01-01T00:00:00Z")` is useful for test fixtures, logs, schedules, or APIs designed to accept ISO time. It **does not** replace an epoch-seconds numeric parser if the contract requires `X-Timestamp: 1767225600`. Mixing two forms without versioning creates multiple representations for the same instant.

## 5. Why Must the Timestamp Be Signed with HMAC?

Suppose a client signs a request with a timestamp:

```http
POST /v1/payments?orderId=42 HTTP/1.1
X-Key-Id: client-a-k1
X-Timestamp: 1767225600
X-Nonce: 64afdc80b6f94876a145087dd2e7f3f9
X-Signature: v1=<TAG>
```

If the timestamp **is not included in the signed data**, an attacker can replace it with the current time while keeping an old request's tag. The freshness check can then be bypassed if the server fails to bind metadata to the signature.

**Invariant:** timestamp, nonce, key ID, and all metadata affecting the acceptance decision must be covered by HMAC per contract, or protected by another explicitly defined layer.

Minimal canonical request example for illustration:

```text
POST
api.example.test
/v1/payments
orderId=42
content-type:application/json
x-key-id:client-a-k1
x-nonce:64afdc80b6f94876a145087dd2e7f3f9
x-timestamp:1767225600
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_RAW_BODY_BYTES>
```

`<SHA256_HEX_OF_RAW_BODY_BYTES>` is only a placeholder. In practice, the digest of the exact transmitted body bytes must be used. Version prefix, line endings, method/URI, header order, and tag encoding are part of a **specific signing contract** and must not be altered arbitrarily.

```text
bytesToSign =
    UTF8("HMAC-SHA256/UTC-TS-V1\n" + canonicalRequest)

rawTag =
    HMAC-SHA256(sharedSecretBytes, bytesToSign)

X-Signature =
    "v1=" + Base64URLNoPadding(rawTag)
```

Changing `X-Timestamp` from `1767225600` to `1767225660` while keeping the old signature must result in an **HMAC mismatch**.

**Do not confuse:** A signed timestamp binds the **instant declared by the holder of the secret**, not an unforgeable objective wall time. A client holding the shared secret can sign a new timestamp at will; the server still needs to enforce policy and permissions.

## 6. Freshness Window: UTC Enables Comparison, Not Policy Replacement

A verifier typically accepts timestamps only within a bounded distance from the server clock.

Let:

- `T`: **signed** timestamp, in epoch seconds.
- `N`: server verification time, in epoch seconds.
- `P`: maximum accepted lag in the past (past skew).
- `F`: maximum accepted lead in the future (future skew).

General condition:

\[
N - P \le T \le N + F
\]

The example uses `P = F = 300` seconds:

\[
|N - T| \le 300
\]

**This is an operational decision**, not a fixed constant mandated by HMAC. The wider the window, the longer old requests remain potentially replayable; too narrow a window can reject legitimate clients during network delays or minor clock skew.

| Scenario (assuming `N = 1\,767\,225\,600`) | `T` | Difference | Result with ±300 s |
| --- | ---: | ---: | --- |
| Same instant | 1767225600 | 0 s | **Pass freshness** |
| 299 seconds old | 1767225301 | -299 s | **Pass freshness** |
| Exactly 300 seconds old | 1767225300 | -300 s | **Accept if boundary inclusive** |
| 301 seconds old | 1767225299 | -301 s | **Reject** |
| 300 seconds in future | 1767225900 | +300 s | **Accept if boundary inclusive** |
| 301 seconds in future | 1767225901 | +301 s | **Reject** |

**Important:** "Pass freshness" **does not** mean the whole request is valid. HMAC, credential status, nonce uniqueness, and authorization must still succeed.

### What Is the Benefit of Setting `P` and `F` Separately?

Future and past tolerances do not have to be equal. For instance, an API may choose:

```text
P = 300 seconds  // tolerate send delay, queueing, network latency
F = 30 seconds   // restrict clocks running too far ahead
```

The contract, replay TTL, client docs, and test fixtures must reflect **the two distinct values**. Never write "±300" in documentation while the code uses another interval without explicit versioning/policy.

### At What Point Is the Timestamp Checked?

On an HTTP server, several points exist:

1. When the load balancer receives the request.
2. When the gateway begins processing.
3. When the verifier starts checking.
4. After receiving a large body completely.
5. When the business handler executes.

The protocol must choose **a single trusted point** to determine `N`. Never trust an `X-Received-At` sent from the Internet. If reading an early timestamp from a trusted ingress, protect that metadata and account for requests sitting in queues for too long. For learning examples, call `clock.instant()` **directly at the verifier**.

**Do not use `System.nanoTime()` to generate epoch timestamps**. `nanoTime` measures elapsed duration inside one JVM and is not tied to the UTC epoch.

## 7. UTC Alone Does Not Guarantee Synchronized Clocks

Even when client and server both use UTC/`Instant`, their physical clocks can still diverge:

- Client machine has misconfigured time, weak clock hardware, or manual adjustments.
- VM/container experiences time shifts from the host.
- NTP/time synchronization temporarily loses connectivity, causing drift.
- Clock is adjusted forward or backward, pushing pending requests outside the freshness window.
- Queues, latency, large body uploads, or proxies add processing time.
- Verifier nodes have different clock skews; the same request may pass on node A yet appear stale on node B.

**UTC is a reference scale, not a clock synchronization service.**

### Safe Operations

1. Use an organization-approved time synchronization service (e.g., NTP with time-source protection policies), monitoring host and node skew.
2. Define an error budget covering drift, network transit, and body read/verification time.
3. Never resolve clock incidents by **disabling the freshness check**.
4. Alert when `stale_timestamp` error rates rise; investigate clocks, seconds/milliseconds units, serialization, and latency.
5. Check server skew across availability zones and after VM failover/restore.
6. Never trust timestamps from an untrusted "original request time" header; if the gateway supplies receive time, the internal channel must protect the data.
7. Rate-limit requests and cap body size so an attacker cannot exploit a large window to bloat the nonce store's memory.

### DST (Daylight Saving Time) Must Not Alter Epoch Seconds

Daylight saving transitions change **local wall-clock display**, not an existing `Instant`. If timestamps are constructed with `LocalDateTime.now()` and assigned a timezone afterward, the system can hit **non-existent** or **ambiguous/repeated** local hours during DST shifts.

**Right approach:** construct `Instant` first, converting to `ZonedDateTime` only for display or reporting; never use local calendars as an authentication source.

## 8. Timestamp and Nonce: Two Different Anti-Replay Layers

The timestamp limits the **time span** during which a request can be accepted. It **does not by itself stop** two identical requests from being sent within that span.

Suppose a validly signed `POST` request:

```text
keyId = client-a-k1
timestamp = 1767225600
nonce = 64afdc80b6f94876a145087dd2e7f3f9
signature = HMAC(K, canonicalRequest)
```

An attacker replays the exact request 10 seconds later:

- The timestamp is still inside the freshness window.
- The HMAC over the exact same bytes still matches.
- **The used nonce** must cause the verifier to reject if the replay store works properly.

| Control | Solves | Does not solve by itself |
| --- | --- | --- |
| Signed timestamp | Bounds validity window. | Replay immediately within the window. |
| Signed nonce | Binds a single-use random value to the tag. | Duplicate nonces if no state is stored. |
| Atomic shared replay store | Allows claiming `(keyId, nonce)` only once. | A client holding the secret actively signing a new request with a new nonce. |
| Idempotency key | Prevents repeating **the same POST operation** after legitimate retries. | Client spoofing, HMAC verification, or exact request replay. |
| Authorization | Determines whether the principal has rights to the action/resource. | Whether the signature is valid or the nonce was reused. |

**Security ordering:** grammar/freshness checks may run early per policy, yet **never claim the nonce before HMAC is valid**, preventing an attacker from using invalid tags to burn valid nonces.

## 9. Nonce Store TTL and Its Relationship to UTC Timestamp

Suppose the signed timestamp is `T`; the freshness condition permits:

\[
T \ge N - P \quad\text{and}\quad T \le N + F
\]

Rewritten in terms of `N` (server time):

\[
T - F \le N \le T + P
\]

That means **a request with timestamp `T` can be accepted from `T-F` to `T+P`**.

With `P = F = 300`:

```text
Signed timestamp T
Earliest server receive time: T - 300
Latest server receive time:   T + 300
Total acceptance span:        600 seconds
```

If the nonce is claimed right at `T-300`, setting a TTL of **300 seconds from claim time** causes the nonce to expire at `T`, while the request remains valid for another **300 seconds**. An attacker can then replay the request after the nonce expires while the timestamp is still valid.

**Better design:** store the nonce until at least:

```text
expiresAt = signedTimestamp + pastWindowSeconds + safetyMargin
```

In this formula, `pastWindowSeconds = P` because the latest validity condition is `N = T+P`. For a general `P`/`F` window, the TTL computed from claim time `N` must cover at least the remaining span `T+P-N`, plus a reasonable safety buffer.

Example:

```text
T = 1767225600
P = F = 300
claimed at N = T - 300
freshness expires = T + 300
remaining TTL needed from claim ≈ 600 seconds (+ safety margin)
```

**Caution:** Do not confuse `pastWindowSeconds` with `futureWindowSeconds` when computing nonce expiration. The latest boundary `T+P` depends on **maximum allowed past age**.

### Multiple Instances Require a Shared Store

Two instances must not track nonces in separate `HashSet`s; both could accept a replay. An **atomic insert-if-absent** on a store with appropriate consistency guarantees is required, such as a conditional DB insert or Redis `SET ... NX` with TTL.

A failed nonce store on a sensitive endpoint must **fail closed**; do not skip replay control during a network partition.

## 10. Java 17+: Signing UTC Epoch Seconds and Checking Freshness with `Clock`

### 10.1. Generating Timestamps in Production

```java
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.util.HexFormat;

Clock clock = Clock.systemUTC();
String timestamp = Long.toString(Instant.now(clock).getEpochSecond());

byte[] nonceBytes = new byte[16];
SecureRandom random = new SecureRandom();
random.nextBytes(nonceBytes);
String nonce = HexFormat.of().formatHex(nonceBytes);
```

Because `Clock.systemUTC()` yields instants along the same UTC timeline, the timestamp is unaffected by the JVM's configured time zone. In practice, **inject `Clock`** into signers/verifiers rather than calling `Instant.now()` directly everywhere, enabling deterministic time-boundary testing.

### 10.2. Self-Contained Example with HMAC and Replay Check

The code below uses **Java 17+**, standard library only. It demonstrates:

- Canonical epoch seconds, explicit grammar, rejecting milliseconds or arbitrary ISO strings.
- Server rebuilding the canonical request and verifying `HmacSHA256` over the signed timestamp.
- Checking the ±300-second window via an injectable `Clock`.
- Atomic nonce claiming in a `ConcurrentHashMap` **for single-JVM testing only**; production needs a shared store.
- Testing valid request, replay, tampered timestamp, too-old/too-future timestamps, ±300 boundaries, different timezones, revoked credential, and unavailable nonce store.
- No real HTTP transport required; method/authority/query parsing and header occurrence checks are simplified as fixed per contract.

#### Demo Contract `UTC-TS-V1`

The test endpoint accepts only `POST /v1/payments?orderId=42` to `api.example.test`. `Content-Type` is fixed to `application/json`; the body is signed via SHA-256 of raw bytes. Headers `X-Key-Id`, `X-Timestamp`, and `X-Nonce` are all inside the canonical input. The tag uses `v1=` + unpadded Base64URL of **32-byte HMAC-SHA256**, exactly **43 tag characters**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class UtcTimestampHmacDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 300L;
    private static final long NONCE_MARGIN_SECONDS = 30L;
    private static final String PREFIX = "HMAC-SHA256/UTC-TS-V1\n";

    private UtcTimestampHmacDemo() {}

    record Request(
            String method, String keyId, String timestamp,
            String nonce, byte[] rawBody, String signature) {
        Request {
            Objects.requireNonNull(method);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(rawBody);
            Objects.requireNonNull(signature);
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    record Credential(String principal, byte[] secret, boolean active) {
        Credential {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(secret);
            secret = secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    enum Decision {
        ACCEPT, MALFORMED, UNAUTHENTICATED, STALE, REPLAY, UNAVAILABLE
    }

    interface NonceStore {
        // Returns true exactly once for an active (keyId, nonce).
        boolean claim(String key, long expiresAtSeconds, long nowSeconds);
    }

    // Single-JVM demo: lacks cleanup/replication; not for production.
    static final class LocalNonceStore implements NonceStore {
        private final ConcurrentHashMap<String, Long> seen =
                new ConcurrentHashMap<>();

        @Override
        public boolean claim(
                String key, long expiresAtSeconds, long nowSeconds) {
            if (expiresAtSeconds <= nowSeconds) return false;
            AtomicBoolean acquired = new AtomicBoolean(false);
            seen.compute(key, (ignored, previousExpiry) -> {
                if (previousExpiry == null || previousExpiry <= nowSeconds) {
                    acquired.set(true);
                    return expiresAtSeconds;
                }
                return previousExpiry;
            });
            return acquired.get();
        }
    }

    // Choose a canonical grammar for epoch seconds.
    // Intentionally accepts only 10-11 positive digits, no leading zero, no sign.
    private static long parseTimestamp(String value) {
        if (!value.matches("[1-9][0-9]{9,10}")) {
            throw new IllegalArgumentException("Noncanonical timestamp");
        }
        return Long.parseLong(value);
    }

    private static void validate(Request r) {
        if (!"POST".equals(r.method())
                || !"client-a-k1".equals(r.keyId())
                || !r.nonce().matches("[0-9a-f]{32}")
                || r.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid request contract");
        }
        parseTimestamp(r.timestamp());
    }

    private static String canonical(Request r)
            throws GeneralSecurityException {
        validate(r);
        String bodyHash = HEX.formatHex(MessageDigest
                .getInstance("SHA-256").digest(r.rawBody()));
        // Authority, path, query, Content-Type are fixed by the
        // example's strict endpoint contract, not read from spoofed headers.
        return String.join("\n",
                "POST",
                "api.example.test",
                "/v1/payments",
                "orderId=42",
                "content-type:application/json",
                "x-key-id:" + r.keyId(),
                "x-nonce:" + r.nonce(),
                "x-timestamp:" + r.timestamp(),
                "content-type;x-key-id;x-nonce;x-timestamp",
                bodyHash);
    }

    private static byte[] hmac(byte[] secret, Request r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String toSign = PREFIX + canonical(r);
        return mac.doFinal(toSign.getBytes(StandardCharsets.UTF_8));
    }

    private static String encodeTag(byte[] tag) {
        if (tag.length != 32) {
            throw new IllegalArgumentException("Wrong HMAC tag length");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);
    }

    private static byte[] decodeTag(String wire) {
        if (!wire.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Bad signature grammar");
        }
        String encoded = wire.substring(3);
        byte[] tag = Base64.getUrlDecoder().decode(encoded);
        if (tag.length != 32
                || !encoded.equals(Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(tag))) {
            throw new IllegalArgumentException("Noncanonical signature");
        }
        return tag;
    }

    // For creating test fixtures only: key must match keyId.
    static Request sign(Request r, byte[] secret)
            throws GeneralSecurityException {
        return new Request(r.method(), r.keyId(), r.timestamp(),
                r.nonce(), r.rawBody(), encodeTag(hmac(secret, r)));
    }

    static Decision verify(
            Request r, Map<String, Credential> registry,
            Clock clock, NonceStore nonceStore) {
        try {
            validate(r);
            byte[] supplied = decodeTag(r.signature());
            Credential credential = registry.get(r.keyId());
            if (credential == null || !credential.active()) {
                return Decision.UNAUTHENTICATED;
            }
            byte[] expected = hmac(credential.secret(), r);
            if (!MessageDigest.isEqual(expected, supplied)) {
                return Decision.UNAUTHENTICATED;
            }

            // Check freshness ONLY AFTER HMAC matches in this demo.
            long signedAt = parseTimestamp(r.timestamp());
            long now = clock.instant().getEpochSecond();
            if (signedAt < now - PAST_SECONDS
                    || signedAt > now + FUTURE_SECONDS) {
                return Decision.STALE;
            }

            // Timestamp T is valid at the latest at N = T + PAST.
            long expiry = signedAt
                    + PAST_SECONDS + NONCE_MARGIN_SECONDS;
            String replayKey = r.keyId() + ":" + r.nonce();

            // Claim only after signature + freshness are valid.
            if (!nonceStore.claim(replayKey, expiry, now)) {
                return Decision.REPLAY;
            }
            return Decision.ACCEPT; // Authn+replay; authz is in downstream layer.
        } catch (IllegalArgumentException badInput) {
            return Decision.MALFORMED;
        } catch (GeneralSecurityException cryptoFailure) {
            return Decision.UNAVAILABLE; // Fail closed.
        } catch (RuntimeException infrastructureFailure) {
            return Decision.UNAVAILABLE; // Fail closed, do not accept.
        }
    }

    private static void expect(Decision actual, Decision expected) {
        if (actual != expected) {
            throw new AssertionError(
                "Expected " + expected + " but got " + actual);
        }
    }

    private static Request unsigned(String timestamp) {
        return new Request(
                "POST", "client-a-k1", timestamp,
                "64afdc80b6f94876a145087dd2e7f3f9",
                "{\"amount\":100000}".getBytes(StandardCharsets.UTF_8),
                "");
    }

    public static void main(String[] args) throws Exception {
        // Public test key; strictly never use in production.
        byte[] secret = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        Map<String, Credential> registry = Map.of(
                "client-a-k1", new Credential("client-a", secret, true));

        long fixedSeconds = 1767225600L;
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(fixedSeconds), ZoneOffset.UTC);

        // One instant, even when displayed across different time zones.
        Clock vietnamZone = fixed.withZone(
                ZoneId.of("Asia/Ho_Chi_Minh"));
        if (!fixed.instant().equals(vietnamZone.instant())) {
            throw new AssertionError("Instant changed with time zone");
        }
        if (!"1767225600".equals(
                Long.toString(fixed.instant().getEpochSecond()))) {
            throw new AssertionError("Unexpected epoch seconds");
        }

        Request valid = sign(unsigned("1767225600"), secret);
        LocalNonceStore replay = new LocalNonceStore();
        expect(verify(valid, registry, fixed, replay), Decision.ACCEPT);
        expect(verify(valid, registry, fixed, replay), Decision.REPLAY);

        // Time zone name does not alter freshness calculation.
        expect(verify(valid, registry, vietnamZone,
                new LocalNonceStore()), Decision.ACCEPT);

        // Timestamp altered while keeping old signature: invalid HMAC.
        Request tampered = new Request(
                valid.method(), valid.keyId(), "1767225660",
                valid.nonce(), valid.rawBody(), valid.signature());
        expect(verify(tampered, registry, fixed,
                new LocalNonceStore()), Decision.UNAUTHENTICATED);

        // The following requests are properly re-signed with their timestamps.
        expect(verify(sign(unsigned("1767225300"), secret),
                registry, fixed, new LocalNonceStore()), Decision.ACCEPT);
        expect(verify(sign(unsigned("1767225900"), secret),
                registry, fixed, new LocalNonceStore()), Decision.ACCEPT);
        expect(verify(sign(unsigned("1767225299"), secret),
                registry, fixed, new LocalNonceStore()), Decision.STALE);
        expect(verify(sign(unsigned("1767225901"), secret),
                registry, fixed, new LocalNonceStore()), Decision.STALE);

        // Milliseconds, ISO string, or leading zero outside contract.
        expect(verify(unsigned("1767225600000"), registry,
                fixed, new LocalNonceStore()), Decision.MALFORMED);
        expect(verify(unsigned("2026-01-01T00:00:00Z"), registry,
                fixed, new LocalNonceStore()), Decision.MALFORMED);
        expect(verify(unsigned("01767225600"), registry,
                fixed, new LocalNonceStore()), Decision.MALFORMED);

        // Revoked credential: HMAC with old secret must still be rejected.
        Map<String, Credential> revoked = Map.of(
                "client-a-k1", new Credential("client-a", secret, false));
        expect(verify(valid, revoked, fixed,
                new LocalNonceStore()), Decision.UNAUTHENTICATED);

        // Nonce store failure: verifier fails closed.
        NonceStore unavailable = (key, expiry, now) -> {
            throw new IllegalStateException("Replay store unavailable");
        };
        expect(verify(valid, registry, fixed, unavailable),
                Decision.UNAVAILABLE);

        System.out.println("PASS: UTC timestamp + HMAC freshness/replay");
    }
}
```

Run after saving under the exact class name on JDK 17+:

```bash
javac UtcTimestampHmacDemo.java
java UtcTimestampHmacDemo
```

**Expected results:** The program prints `PASS: UTC timestamp + HMAC freshness/replay` if all assertions pass. The code here is a pedagogical example; its presence in the lesson **does not prove tests were executed** on a real system.

### Limitations to Understand

1. `Request` does not hold dynamic URI, header occurrences, or Content-Encoding; method/authority/path/query/Content-Type are **fixed by the test endpoint contract**. A real HTTP adapter must verify them properly before creating the request object and **reject duplicate/malformed headers**.
2. The credential `Map` is a fixture. Production needs a secret manager/registry, key states, environment, policy version, principal, and authorization checks.
3. `LocalNonceStore` is atomic only within one JVM, not across multiple instances. It also does not purge expired entries, so it is not for production.
4. The code does not address queue/proxy transformations, invalid JSON content, idempotency, or full body streaming. Those steps must be verified at the real service/gateway.
5. `Clock.fixed(...)` is for tests; production clients/servers use a synchronized and monitored system clock. **Do not** use fixed timestamps or fixed nonces outside fixtures.
6. `Decision.ACCEPT` in the example means **passing HMAC, freshness, and replay**. It is **not** business approval: authorization and idempotency must still be checked separately.
7. The 10–11-digit timestamp grammar only covers an illustrative multi-year span for the demo contract. If a system requires dates outside this range, version/specify the grammar rather than guessing.

## 11. Testing with Java `Clock`: ±300-Second Boundaries and Time Zones

Testing with `Clock.fixed` is far better than using `Thread.sleep`: deterministic, fast, and free of real-time race conditions.

### 11.1. Basic Test Cases

```java
Clock atEpoch = Clock.fixed(
        Instant.ofEpochSecond(1767225600L), ZoneOffset.UTC);

long now = atEpoch.instant().getEpochSecond(); // 1767225600

boolean valid =
        (1767225300L >= now - 300L)
        && (1767225300L <= now + 300L);
// true: request at -300-second boundary (if policy is inclusive)
```

Each test **needs the right tag for the timestamp being used**; modifying only the timestamp on an old request while keeping the signature fails at HMAC and never reaches the freshness check.

### 11.2. Testing Display Time Zone Changes

```java
Clock utc = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);

Clock vietnam = utc.withZone(
        ZoneId.of("Asia/Ho_Chi_Minh"));

Clock newYork = utc.withZone(
        ZoneId.of("America/New_York"));

assert utc.instant().equals(vietnam.instant());
assert utc.instant().equals(newYork.instant());
assert utc.instant().getEpochSecond()
        == newYork.instant().getEpochSecond();
```

This test confirms that changing the **`Clock`'s display zone** does not change `Instant`. By contrast, calling `LocalDateTime.now(clock)` and parsing under another zone carries no such guarantee.

### 11.3. DST Testing

Pick an instant near a DST transition in a daylight-saving region, construct **two distinct `Instant`s**, and verify `ZonedDateTime` can display the same repeated local hour with different offsets. The HMAC timestamp in epoch seconds must still reflect **two distinct instants**.

**Key point:** DST only matters if you parse/format local times. With `Instant.getEpochSecond()`, a DST change never makes the epoch number jump backward.

### 11.4. Testing Time Moving Forward and Backward

Simulate verifier clock shifts:

```text
server N = T                  -> freshness pass
server N = T + 300            -> freshness pass (inclusive)
server N = T + 301            -> stale
server N = T - 300            -> freshness pass
server N = T - 301            -> future too far
```

Beyond unit tests, integration tests must check real clock skew across instances. A subtle bug occurs when instance A accepts a request, instance B has a clock lagging behind and receives a replay after A's TTL expires; if the replay store expires too early, the request could be accepted again. Hence TTL must be locked down based on **window policy and trusted clock skew bounds**, not an arbitrary number.

## 12. Policy for Rejecting Invalid Timestamps

A useful classification table for an HTTP verifier:

| Input form | Example | Expected behavior |
| --- | --- | --- |
| Missing timestamp | No `X-Timestamp` | Reject authentication/contract. |
| Duplicate timestamp header | Two lines with differing header name casing | Reject duplicate; do not pick first/last. |
| Local time without offset | `2026-01-01 07:00:00` | Reject per epoch-seconds contract. |
| ISO string even with `Z` | `2026-01-01T00:00:00Z` | Reject in `UTC-TS-V1`; only use if another protocol permits it. |
| Milliseconds | `1767225600000` | Reject wrong unit/grammar. |
| `+` or `-` sign | `+1767225600`, `-1` | Reject non-canonical text. |
| Leading zeros | `01767225600` | Reject; do not silently fix. |
| Whitespace/CR/LF | ` 1767225600`, `1767225600\n` | Reject after trusted HTTP field parsing. |
| Float / scientific | `1767225600.0`, `1.767e9` | Reject; never parse as `double`. |
| Letters/Unicode digits | `now`, digits outside ASCII `0-9` | Reject. |
| Overly long digit string | Thousands of characters | Reject early to prevent CPU/memory abuse. |
| Grammar-valid epoch seconds, too old | `T < N-P` | Reject freshness even with valid HMAC. |
| Grammar-valid epoch seconds, too far in future | `T > N+F` | Reject freshness even with valid HMAC. |
| Timestamp changed while signature unchanged | `T → T+60` | Reject HMAC before or during verification. |
| Untrusted/unverifiable clock | Clock infrastructure failure | **Fail closed** per policy. |

If the design needs to accept UTC ISO strings or 13-digit epoch millis, define **another version or an official compatibility policy**, rather than parsing every form "for convenience".

### Note on Status Code: 401 or 400?

A grammatically invalid timestamp can be classified as a **malformed request** (4xx), whereas an expired timestamp with a valid HMAC is a **freshness failure** (typically authentication error 401 or equivalent per contract).

**HTTP status must not be chosen in a way that leaks useful attacker information.** An API may unify HMAC/credential/freshness errors into a generic external message, while internal logs still classify `malformed_timestamp`, `stale_timestamp`, `future_timestamp`, `replay_nonce`, and `bad_signature` for monitoring.

## 13. UTC Timestamps Through Proxies/Gateways and Service Meshes

```mermaid
sequenceDiagram
    participant C as HMAC-Signing Client
    participant G as API Gateway
    participant V as HMAC Verifier
    participant N as Shared Nonce Store
    participant B as Business Service
    C->>C: Instant.now(clock) -> epoch seconds T
    C->>C: Canonical request with x-timestamp:T + nonce
    C->>G: HTTPS request + signature
    G->>V: Forward request with protected metadata
    V->>V: Fetch now from trusted clock
    V->>V: HMAC match + freshness(N,T)
    V->>N: Atomic claim (keyId,nonce) until expiry T+P+margin
    N-->>V: New claim succeeded
    V->>B: Authenticated principal, continue to authorization
```

Gateway behaviors to watch for:

| Scenario | Potential divergence | Control |
| --- | --- | --- |
| Gateway modifies `X-Timestamp` or reformats number | Changes signing input; old tag fails to match. | Do not alter signed header; if rewrites occur, verify before rewriting or use a dedicated contract/trust boundary. |
| Proxy adds a "received-at" header | Client could spoof it if all headers are trusted. | Only trust receive time from an authenticated gateway transmitted over a protected channel. |
| Gateway rewrites method/URI/query | HMAC mismatch outside timestamp. | Preserve covered components or choose an appropriate verification point. |
| Proxy decompresses or re-serializes body | Body hash differs even when timestamp is right. | Sign the exact representation at the verification point; never omit body digest. |
| Slow processing queue | Timestamp may expire before verifier starts. | Define verification point and latency budget; do not widen window infinitely. |
| Load balancer routes to skewed verifier | Same request intermittently passes/stales. | Monitor/synchronize clocks across all nodes. |
| HTTP/1.1 → HTTP/2 | Raw field syntax differs while HTTP semantics remain unchanged. | Canonicalize per contract; do not sign raw network framing. |
| Gateway verifies then forwards principal | Backend can be spoofed if trusting Internet headers. | Strip spoofed headers, protect internal channel, and block backend bypass. |

**Do not rely on a proxy's timezone to determine timestamps.** When clients sign **epoch seconds**, the verifier only needs to compare `Instant`s/epoch seconds. A proxy can have any default time zone configured as long as its absolute clock is accurate.

## 14. Key Rotation, Authentication, and Authorization Remain Separate from UTC

### 14.1. UTC and Key Rotation

A request may use:

```http
X-Key-Id: client-a-k2
X-Timestamp: 1767225600
X-Nonce: 64afdc80b6f94876a145087dd2e7f3f9
X-Signature: v1=<HMAC_TAG>
```

When rotating `k2` to `k3`:

- Client fetches the new secret, sends the new key ID, and re-signs the canonical request with a new timestamp/nonce.
- Server selects the secret **by the validated key ID** in a trusted registry, never trying every key until a signature matches.
- A `REVOKED` or `EXPIRED` key must be rejected even if the request time is fresh and the HMAC computed with the old secret is mathematically valid.
- `Mac.reset()` does not change the key; call `Mac.init(newKey)` or use a new `Mac` instance.
- Key version and timestamp format/signing contract version are distinct concepts: rotating secrets **does not require** switching from epoch seconds to ISO strings.

### 14.2. A Valid Timestamp Does Not Prove Identity

An attacker without the secret can still send a current timestamp and a plausible-looking nonce. Only after a **valid HMAC over the signed data and an active credential** does the server have grounds to authenticate a principal.

Never assign a principal from `X-Key-Id` or a tenant ID in the body **before** verifying the signature.

### 14.3. Valid Authentication Does Not Grant Permission

Suppose client A signs a valid HMAC for:

```text
POST /v1/tenants/B/payments
X-Timestamp: <fresh epoch seconds>
Principal from credential: tenant-A
```

The server may accept HMAC/freshness/nonce, yet must **deny authorization** if A lacks permission to create payments for tenant B.

Logical order:

```text
Validate HTTP + timestamp grammar
    -> Credential lookup + status
    -> Canonical request + HMAC verification
    -> Freshness window (UTC epoch seconds)
    -> Atomic nonce replay claim
    -> Authenticated principal
    -> Authorization(action, resource, tenant)
    -> Business/idempotency/transaction policy
```

## 15. Test Matrix for UTC Timestamps in HMAC APIs

Test **pure time-handling functions**, **verifier**, and **HTTP end-to-end through the gateway**. Use test keys/fixtures; never reuse fixed timestamps and nonces on real APIs.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | `2026-01-01T00:00:00Z` and `2026-01-01T07:00:00+07:00`. | Resolve to the same `Instant` and epoch seconds. |
| 2 | Same `Instant` displayed in New York and Vietnam. | Identical epoch seconds value. |
| 3 | `Instant.now(clock)` with `Clock.systemUTC()`. | Produces epoch seconds, independent of `ZoneId.systemDefault()`. |
| 4 | Java `Clock.withZone(...)` with different zones, same `Instant`. | Identical freshness decision. |
| 5 | Using offset-less `LocalDateTime` instead of epoch seconds. | Rejected per protocol; do not guess timezone. |
| 6 | Sending 13-digit milliseconds into a seconds contract. | Grammar rejected. |
| 7 | Sending ISO string with `Z` into a numeric epoch contract. | Grammar rejected, even though valid for display. |
| 8 | Sending number with leading zero, `+` sign, or whitespace. | Non-canonical rejected. |
| 9 | Sending float/scientific notation/Unicode digits. | Timestamp grammar rejected. |
| 10 | Sending overly long number causing overflow. | Rejected early, no arbitrary parsing. |
| 11 | Timestamp equals `N`, valid tag, fresh nonce. | Passes freshness, continues to authn/replay/authz. |
| 12 | Timestamp `N-300` with inclusive policy. | Passes freshness at exact bound. |
| 13 | Timestamp `N-301`. | Rejected as stale. |
| 14 | Timestamp `N+300` with inclusive policy. | Passes freshness at exact bound. |
| 15 | Timestamp `N+301`. | Rejected as future. |
| 16 | Asymmetric freshness `P=300,F=30`. | Uses both bounds accurately, no swapped signs. |
| 17 | Keep old tag, alter timestamp `T→T+60`. | HMAC mismatch; never reaches business logic. |
| 18 | Keep body, change signed nonce, keep tag. | HMAC mismatch. |
| 19 | Request has valid tag, expired timestamp. | Rejected at freshness; do not claim nonce. |
| 20 | Request has valid tag, fresh timestamp, reused nonce. | Rejected as replay. |
| 21 | Two instances receive the same nonce concurrently. | Only one atomic claim succeeds. |
| 22 | Nonce claimed early at `T-F`, replayed near `T+P`. | Nonce must not have expired yet; replay rejected. |
| 23 | TTL only 300 seconds with ±300-second window. | Test exposes short-TTL risk. |
| 24 | Replay store unavailable. | Fail closed, no bypass. |
| 25 | Client clock 10 minutes fast. | Server rejects per future window. |
| 26 | Client clock 10 minutes slow. | Server rejects per past window. |
| 27 | Server clock skew between two zones/instances. | Monitoring detects; test verifies policy and sync requirement. |
| 28 | Across DST transition in a DST region. | Epoch seconds still reflect true timeline, unaffected by repeated local hour. |
| 29 | Proxy alters `X-Timestamp` after client signs. | HMAC mismatch. |
| 30 | Gateway adds untrusted receive-time header. | Verifier ignores client-controlled headers. |
| 31 | Gateway queues too long causing request to exceed window. | Rejected at defined verification point or per trusted ingress time contract. |
| 32 | HTTP/1.1 ↔ HTTP/2, header name casing changes. | Signed timestamp value unchanged; canonical semantics preserved. |
| 33 | Credential key ID A, tag signed with secret B. | Reject authentication even with fresh timestamp. |
| 34 | Key revoked after rotation. | Reject credential even though HMAC/freshness may pass. |
| 35 | Valid HMAC, valid timestamp, principal lacks permission. | Authorization deny. |
| 36 | POST retry with new nonce/timestamp/signature and same idempotency key. | Does not create duplicate business side effects. |
| 37 | POST retry with same idempotency key yet different body. | Idempotency conflict per contract. |
| 38 | Body modified, timestamp and signature kept. | HMAC mismatch when body digest is signed. |
| 39 | URI/path/query modified, timestamp and signature kept. | HMAC mismatch or contract rejection. |
| 40 | Clock desync after VM failover/restore. | Never auto-disable freshness; alert/recover clock, fail closed per policy. |

### Which Tests Should Be Prioritized First?

If building a payment API, prioritize in order:

1. **Golden timestamp:** identical epoch seconds regardless of JVM default timezone.
2. **Freshness boundaries:** `N-P`, `N-P-1`, `N+F`, `N+F+1`.
3. **Signed timestamp:** changing one digit while keeping old tag must fail HMAC.
4. **Anti-replay:** the same nonce across two instances can only be claimed once.
5. **TTL:** nonce never expires before the timestamp ceases to be valid.
6. **Interop:** HTTP client, gateway, and server share the exact same epoch unit, parser, and signed header.

## 16. Troubleshooting: "Valid Signature, Yet Timestamp Rejected"

Investigate in order using **fixtures without secrets/sensitive data**:

```text
01. Timestamp protocol in use: epoch seconds or ISO string?
02. Exact X-Timestamp value on the wire (unaltered by gateway)?
03. Did client use Instant.now().getEpochSecond() or millis?
04. Is LocalDateTime parsed with default zone anywhere?
05. Are client/server clocks synchronized? What is measured skew?
06. Is timestamp signed in the canonical request?
07. Do client and verifier share the same UTF-8/LF/signing contract?
08. Key ID -> secret, algorithm/version, and credential status
09. Base64URL signature encoding, exact 32-byte tag
10. Freshness policy: P/F, inclusive/exclusive, verification point
11. Server queue/body-read latency and HTTP gateway transforms
12. Nonce store: key scope, atomicity, TTL, and expiry calculation
13. Authenticated principal, authorization, and idempotency outcome
```

### Symptoms and Checks

| Symptom | Common cause | Action |
| --- | --- | --- |
| All requests fail "timestamp future" | Client sends epoch **milliseconds** or client clock wrong. | Check digit length, time sync, and parser contract. |
| Passes intermittently under load balancing | Clock skew across verifier nodes or retry alters path/header. | Compare each node's clock drift and canonical request. |
| Client in timezone A passes, timezone B fails | `LocalDateTime`/default zone used in signing path. | Switch to `Instant`/epoch seconds. |
| Fresh timestamp, yet tag mismatch | Timestamp generated **after signing** or altered by interceptor. | Finalize metadata before signer. |
| Old request accepted again inside freshness window | Short nonce store TTL or per-instance local storage. | Shared atomic store, expiry `T+P+margin`. |
| Freshness passes, yet server returns 403 | Principal lacks permission. | Check authorization; never alter timestamp to fix. |
| Valid HMAC, yet POST creates two transactions | Retry uses new nonce without idempotency. | Design separate idempotency key/fingerprint/transaction. |

**Never log raw shared secrets, full signatures, or sensitive bodies.** Log correlation ID, redacted key ID if necessary, timestamp age bucket, error category, and node clock drift under appropriate access controls.

## 17. Practice Exercises

### Exercise A: Converting Times Across Time Zones

Given:

```text
2026-01-01T00:00:00Z
2026-01-01T07:00:00+07:00
2025-12-31T19:00:00-05:00
```

Use Java `Instant`/`OffsetDateTime` to prove all three instants are equal and return **epoch seconds**.

**Expected result:** `1767225600` for all three. Never parse an offset-less string like `2026-01-01 07:00:00` and assign an arbitrary time zone.

### Exercise B: Designing TTL for Asymmetric Freshness

Server uses:

```text
past window P = 180 seconds
future window F = 30 seconds
timestamp T = 1767225600
```

Find the range of `N` for which timestamp `T` is valid.

**Guided answer:**

```text
T - F <= N <= T + P
1767225570 <= N <= 1767225780
```

If the nonce is claimed at `N = T-F`, it must be retained at least until `T+P`, i.e., **210 seconds** from the earliest claim, plus a margin. Do not mistakenly set TTL to `F=30` or `P=180` alone.

### Exercise C: Testing a Verifier Behind a Gateway

Build a fixture with valid HMAC over `POST`, raw body, key ID, timestamp/nonce. Test over direct HTTP and through the gateway:

- Signature matches at verification point without modifying `X-Timestamp`.
- Send two requests with the same nonce concurrently through two verifier instances.
- Simulate one node with clock skewed past the window.
- Alter URI/body while keeping tag to verify HMAC rejection.
- Use a revoked credential and an unauthorized principal.

**Completion criteria:** executed request data matches verified data; replay is blocked cluster-wide; infrastructure failures do not fall back to accept; authentication and authorization have separate assertions.

## 18. Self-Check Questions

**Q1.** Is UTC a local time zone name like `Asia/Ho_Chi_Minh`?

*Answer:* No. UTC is a global time reference; `Asia/Ho_Chi_Minh` is a time zone with local display rules. `Instant` represents a point on the timeline independent of display zone.

**Q2.** Why is `LocalDateTime.now()` unsuitable for sending directly as an HMAC timestamp across machines?

*Answer:* Because `LocalDateTime` carries no offset/time zone, so the same string can be interpreted as different instants. Use `Instant`/epoch seconds or a specified canonical ISO format with offset.

**Q3.** If the server is in Vietnam and the client is in the US, must seven hours be added/subtracted from epoch seconds before signing?

*Answer:* No. Epoch seconds already represent an instant on the same timeline; **do not add an offset** to the epoch number.

**Q4.** Which Java call generates valid epoch seconds for requests?

*Answer:* `Instant.now(clock).getEpochSecond()`, with an injected, operationally synchronized `Clock`. `System.currentTimeMillis()` returns milliseconds and does not directly fit a seconds contract.

**Q5.** Why must the timestamp be in signed headers?

*Answer:* If unprotected by HMAC, an attacker can change an old request's timestamp to a new time while keeping the tag, defeating the freshness check.

**Q6.** Does a signed timestamp still within ±300 seconds completely prevent replay?

*Answer:* No. The old request still has a valid HMAC within the window. A signed nonce and shared atomic replay store are required.

**Q7.** Why can a 300-second nonce TTL be wrong for a ±300-second window?

*Answer:* A request with timestamp `T` can be valid from `T-300` to `T+300` (600 seconds). A nonce claimed at the earliest point can expire while the timestamp remains valid. Retain until at least `T+P` with a margin.

**Q8.** If freshness uses `P=180,F=30`, what is the latest receive time for timestamp `T`?

*Answer:* `N=T+P=T+180`; `F` governs the earliest receive time `T-F`.

**Q9.** Does changing the time zone on a `Clock` alter `Clock.instant()` for the same instant source?

*Answer:* No. The zone affects local time interpretation/display; `Instant` still points to the same instant.

**Q10.** If a credential is revoked yet the timestamp is fresh and HMAC matches the old secret, should it be accepted?

*Answer:* No. Credential state and key rotation policy are separate authentication conditions; revoked keys must be rejected.

**Q11.** Do a fresh timestamp and valid HMAC prove the client is authorized to write to tenant B?

*Answer:* No. Authorization must still verify that the authenticated principal has permission on the specific tenant/resource and action.

**Q12.** Does retrying a POST with a new nonce automatically prevent duplicate payments?

*Answer:* No. A new nonce prevents the retry from being treated as a replay of the exact old request; `Idempotency-Key`, business fingerprinting, and transaction policies are needed to avoid duplicate business effects.

---

## References

- [RFC 3339 – Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Internet date/time representation with offset/UTC, when selecting string protocol timestamps.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP request fields and semantics.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): covered components and signature parameters in an HTTP signing standard (distinct from the custom illustrative contract `UTC-TS-V1`).
- [RFC 2104 – HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed MAC principles and message integrity/authentication.
- [NIST SP 800-107 Revision 1](https://csrc.nist.gov/pubs/sp/800/107/r1/final): security guidance on hash function applications.
- [Oracle Java SE 17 – `Instant`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html): epoch seconds and absolute instants.
- [Oracle Java SE 17 – `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): injectable clock sources, `systemUTC`, and `fixed`.
- [Oracle Java SE 17 – `ZonedDateTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZonedDateTime.html): displaying the same instant by time zone.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC-SHA256 via JCA.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 of raw body bytes and tag comparison using `isEqual`.

**Key takeaway:** **UTC and Unix epoch seconds give client and server a timezone-independent way to represent the same instant**; they do not by themselves make clocks accurate or requests secure. In HMAC request authentication, the timestamp must have a **unified grammar and unit**, be **signed into the canonical request**, checked against a freshness window on a trusted `Clock`, and paired with an **atomic nonce store whose TTL covers the full validity span**. Across proxies/gateways, signed data must remain intact; credential rotation, HMAC verification, idempotency, and **authorization** remain separate control layers.
