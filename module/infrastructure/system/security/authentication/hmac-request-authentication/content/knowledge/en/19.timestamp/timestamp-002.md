# Time Units in HMAC Request Authentication Timestamps

> **Chapter:** Timestamp  
> **Topic:** Time Units  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication using HMAC with a shared secret and a canonical request protecting method, URI, headers, or body; practicing signature verification, anti-replay with timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

## 1. Why Is the Time Unit a Security Detail?

When authenticating an HMAC-signed HTTP request, the server typically only accepts requests sent within **a short time window**. The client sends a timestamp and includes that exact timestamp in the signed data; the receiver recomputes the HMAC, checks the time, and prevents replay using a nonce.

Example:

~~~http
POST /v1/payments?mode=preview HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-sha256>

{"orderId":"o-123","amount":150000}
~~~

Crucial question: **Is `1795824000` in seconds, milliseconds, microseconds, or nanoseconds since epoch?**

If the client sends **milliseconds** while the server interprets it as **seconds**, the request may be rejected because the timestamp lies too far in the future. Conversely, if the verifier guesses the unit or a layer divides the value by 1,000 before signing, **the exact same header string** could be interpreted differently across the verifier, gateway, and business logic.

Fixed reference example for calculation:

~~~text
UTC instant:       2024-01-01T00:00:00Z
Unix seconds:      1704067200
Unix milliseconds: 1704067200000
Unix microseconds: 1704067200000000
Unix nanoseconds:  1704067200000000000
~~~

These values represent **the exact same instant** but contain different numbers of units. They **cannot be directly interchanged within a signing contract**.

**Lesson policy:** `X-Timestamp` is an **integer Unix epoch seconds in canonical ASCII decimal**; the illustrative acceptance window is **±300 seconds**, inclusive at both endpoints. This contract **does not guess the unit from digit count** and **does not automatically convert milliseconds to seconds** at the receiver.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish seconds, milliseconds, microseconds, and nanoseconds and convert accurately using Java `Instant`.
2. Understand **Unix epoch** and why time zones do not change an epoch timestamp.
3. Distinguish **wall-clock time** used to check freshness from **monotonic elapsed time** used to measure duration.
4. Design an unambiguous `X-Timestamp` format: unit, radix, sign, digits, precision, limits, and allowed characters.
5. Compute the `now - 300 <= ts <= now + 300` window and analyze clock skew and replay risks.
6. Embed the timestamp **in its exact canonical form** into the HMAC request and detect timestamp/unit tampering after signing.
7. Write a Java 17 example with an injectable `Clock` to test time boundaries and anti-replay.
8. Test proxy/gateway behavior, distributed nonces, key rotation, and authorization with consistent time units.

## 2. Fundamental Units and Conversion Factors

A **Unix timestamp** represents a duration measured from **1970-01-01T00:00:00Z**. The unit *must be explicitly stated*: "epoch time" alone is insufficient to know what unit an integer uses.

| Unit | Symbol | Equivalent in seconds | Example at 2024-01-01T00:00:00Z |
|---|---|---:|---:|
| Second | `s`, seconds | 1 | `1704067200` |
| Millisecond | `ms`, milliseconds | `10^-3` | `1704067200000` |
| Microsecond | `µs`, microseconds | `10^-6` | `1704067200000000` |
| Nanosecond | `ns`, nanoseconds | `10^-9` | `1704067200000000000` |

Exact **physical unit** relationships:

\[
1\,\text{s}=1000\,\text{ms}=10^6\,\mu\text{s}=10^9\,\text{ns}.
\]

From Unix seconds to milliseconds:

\[
t_{\mathrm{ms}}=1000\,t_{\mathrm{s}}
\]

when the value stays within a suitable integer range and has no fractional part. For instants with a millisecond remainder, divide `t_ms` by 1,000 and take the **floor integer part for pre-epoch times**.

### 2.1. 10- or 13-Digit Length Is Only a Common Heuristic

In modern times, a Unix seconds value often has 10 digits, and Unix milliseconds often has 13 digits. However:

- Digit length changes with the era and can grow in the future.
- Pre-epoch timestamps have a minus sign; timestamps near epoch can be very short.
- An attacker can deliberately send a 10- or 13-digit string outside realistic times.
- Some APIs use **epoch microseconds**, **ticks**, ISO 8601 strings, or timestamps not measured from 1970.

**Do not write:** `if (timestamp.length() == 13) timestamp /= 1000` in an HTTP verifier. A secure protocol must declare **a single unit in the contract/version**, rather than guessing from appearance.

### 2.2. Conversions Can Lose Precision

Example:

~~~text
2024-01-01T00:00:00.123456789Z

epoch seconds (integer): 1704067200
epoch milliseconds:      1704067200123
microseconds:            1704067200123456
nanoseconds:             1704067200123456789
~~~

If the contract uses integer epoch seconds, the `.123456789` part **does not appear in the header**. This is a resolution choice, not an HMAC bug. If a system requires millisecond-resolution timestamps, create **another contract version** with appropriate formatting, window calculation, and signed bytes.

Nanosecond precision is unnecessary to prevent replay of an HTTP request. Typically, the timestamp bounds **request age**, while a **unique nonce** blocks repeated replays within the window.

### 2.3. Integer Types Have Bounds

Java `long` is a signed 64-bit integer. Epoch seconds fit a very wide time span, however:

- Multiplying `seconds * 1000` can overflow.
- Epoch **nanoseconds** as a `long` have a much narrower range; do not blindly use `long` nanoseconds for arbitrary dates.
- `Long.parseLong` throws an error on out-of-range values; do not catch it and substitute 0 or the current time.
- For conversions needing overflow protection, use `Math.multiplyExact` or `Instant` with controlled conversion APIs.

Example:

~~~java
long epochSeconds = 1704067200L;
long epochMillis = Math.multiplyExact(epochSeconds, 1000L);
// => 1704067200000L

long secondsAgain = Math.floorDiv(epochMillis, 1000L);
// => 1704067200L
~~~

## 3. Unix Epoch Is Not a Local Time Zone

A Unix epoch timestamp represents an **instant** on the timeline. Time zones affect **calendar display**, not the instant itself.

~~~text
Instant:     2024-01-01T00:00:00Z
UTC:         2024-01-01 00:00:00
UTC+07:00:   2024-01-01 07:00:00
Unix sec:    1704067200    (UNCHANGED)
~~~

If a server is in Vietnam and a client is in another time zone, both can still send/verify **the same Unix epoch seconds number**. Do not add 7 hours to the timestamp because the server is in UTC+7; that is a double-offset bug.

### 3.1. Java APIs Easily Misused

| Java API | Unit/Meaning | Suitable for generating `X-Timestamp` seconds? |
|---|---|---|
| `Instant.now().getEpochSecond()` | Unix epoch **seconds** | **Yes** |
| `Clock.systemUTC().instant().getEpochSecond()` | Unix epoch **seconds**, injectable test clock | **Yes**, test-friendly |
| `System.currentTimeMillis()` | Unix epoch **milliseconds** | Do not send raw if contract requires seconds |
| `Instant.now().toEpochMilli()` | Unix epoch **milliseconds** | Do not send raw |
| `System.nanoTime()` | **Monotonic-ish elapsed ticks** with arbitrary origin | **Do not use** as a Unix timestamp |
| `LocalDateTime.now()` | Local date/time **without offset/zone** | Cannot auto-convert to epoch without a zone |
| `ZonedDateTime` / `OffsetDateTime` | Date/time with time zone/offset | Only use when converted **properly to `Instant`** |
| `Duration.ofSeconds(300)` | Length of time, not a point in time | Used to describe windows, TTL |
| `Thread.sleep(300)` | Wait duration in milliseconds | Unrelated to header unit; do not use to test boundaries |

### 3.2. `System.nanoTime()` Does Not Represent a Unix Instant

Incorrect usage:

~~~java
String timestamp = Long.toString(System.nanoTime());
// WRONG: nanoTime() is not nanoseconds since the Unix epoch.
~~~

`System.nanoTime()` is suited for **measuring elapsed duration** within one process:

~~~java
long start = System.nanoTime();
// Do work...
long elapsedNanos = System.nanoTime() - start;
~~~

Its origin is system-dependent and not specified as the 1970 epoch. Do not put `nanoTime` into a header compared against `Instant.now().getEpochSecond()`, even though both contain the word "time".

### 3.3. `Instant` and Pre-Epoch Time

For dates before 1970, be especially careful with integer division:

~~~java
long ms = -1L; // 1969-12-31T23:59:59.999Z

System.out.println(ms / 1000L);              // 0 (truncates toward 0)
System.out.println(Math.floorDiv(ms, 1000L)); // -1
System.out.println(
        Instant.ofEpochMilli(ms).getEpochSecond()); // -1
~~~

Negative timestamps **are not accepted by the illustrative contract**, yet the example shows that when writing a general conversion library, `/1000` is not strictly equivalent to `Instant.ofEpochMilli` for negative values.

## 4. Standardizing Timestamp Format in a Signing Contract

### 4.1. Illustrative Contract `hmac-timeunit-v1`

| Property | Rule |
|---|---|
| HTTP header name | `X-Timestamp` |
| Unit | **Unix epoch seconds**, not milliseconds |
| Type | Positive decimal integer, **ASCII** |
| Syntax | `[1-9][0-9]{0,18}` and must parse with `Long.parseLong` |
| `+`/`-` signs | Disallowed |
| Leading zero | Disallowed; `01704067200` differs from canonical `1704067200` |
| Decimals/fractions | Disallowed (`1704067200.123`) |
| Whitespace/quotes | Disallowed in the value normalized by the HTTP parser per contract |
| Millisecond values | **Never divide by 1,000**; rejected as outside the seconds window |
| Header multiplicity | **Exactly one** `X-Timestamp`, reject duplicates/comma-joined values |
| Freshness window | `-300 <= signedSeconds - nowSeconds <= +300` (inclusive) |
| Clock | `Clock.systemUTC()` or equivalent synchronized UTC time source |
| Signature | Sign the **exact canonical ASCII string received**, without altering format mid-flight |
| Nonce | 16 CSPRNG random bytes, unpadded Base64URL, signed |
| Anti-replay model | Shared nonce store, atomic reservation after valid MAC |
| Algorithm | HMAC-SHA-256, 32-byte tag, unpadded Base64URL |

**Note:** A regex permitting up to 19 digits is only a **syntactic** check. A string can still exceed `long` range; therefore, parse with `Long.parseLong` with overflow handling. The timestamp is bounded by both **format** and **time window**.

### 4.2. Do Not Modify the Timestamp Before Signing

Client and server must use the **same canonical text**. If the sender signs:

~~~text
X-Timestamp: 1704067200
canonical line: 1704067200
~~~

but the receiver automatically converts from seconds to milliseconds:

~~~text
canonical line: 1704067200000
~~~

then signature verification will fail. Conversely, if the verifier tries to "be helpful" by changing the format without a contract, a client can send multiple representations of the same instant, causing discrepancies in logging/nonce/error handling.

Simple rule:

1. Validate `X-Timestamp` format **before** parsing.
2. Parse into `long signedSeconds` **solely to check freshness**.
3. Use the **exact canonical-validated string** as the timestamp line in the canonical request.
4. Document format, unit, and time window in the version/protocol documentation.
5. If switching from seconds to milliseconds, create `hmac-timeunit-v2` or an explicit migration protocol; **do not guess implicitly**.

### 4.3. Where Does Timestamp Sit in the Canonical Request?

This lesson chooses a 10-line canonical request:

| Line | Value | Rule |
|---|---|---|
| 1 | `hmac-timeunit-v1` | Version literal |
| 2 | `payments-api-production` | Bound audience literal |
| 3 | `POST` | Exact method |
| 4 | `/v1/payments?mode=preview` | Raw origin-form target per route grammar |
| 5 | `application/json` | Single Content-Type, canonical lowercase |
| 6 | `merchant-17` | Signed Client ID |
| 7 | `key-2026-11` | Signed Key ID |
| 8 | `1704067200` | Canonical **epoch seconds**; fixed instant in the example |
| 9 | `b75sZVQmhTBcfnX-bNbGqw` | Base64URL nonce |
| 10 | `<sha256-body-hex>` | SHA-256 of raw body bytes, lowercase hex |

Use **LF** (`\n`) between lines, **no trailing LF**, UTF-8 encoding; HMAC is computed over these bytes. The signature is unpadded Base64URL of the full 32-byte tag, carried in `X-Signature`; **do not** include the signature inside the string being signed.

Canonical text example:

~~~text
hmac-timeunit-v1
payments-api-production
POST
/v1/payments?mode=preview
application/json
merchant-17
key-2026-11
1704067200
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-raw-request-body>
~~~

The final SHA-256 value is a **placeholder**, not to be copied verbatim into HMAC. `1704067200` is a 2024 fixture used to **illustrate format**, not a timestamp valid under the ±300-second window at all runtimes. In the Java program, the sender fetches seconds from `Clock` at test time to build a valid request.

### 4.4. Timestamp Is Not Trusted Data Until Verified

A client can send any `X-Timestamp`. Before verifying HMAC, the timestamp is merely a **client claim**, not a server-verified fact.

- **Valid format** does not prove the client possesses the secret.
- **Within window** does not prove the HMAC is valid.
- **Valid HMAC** does not prove the request has not been replayed.
- **Non-replay** does not prove the principal has permission on the resource.
- **Content-Type/method/URI/body** must be signed per contract so behavior cannot change post-authentication.

## 5. Checking Time Skew and Handling Clock Skew

Let `t` be the timestamp in seconds signed by the client and `n` be seconds from the server clock. With a ±300-second window:

\[
n - 300 \le t \le n + 300.
\]

Or equivalently:

\[
-300 \le t-n \le +300.
\]

### 5.1. Inclusive Boundaries

| `t - n` (seconds) | Expected |
|---:|---|
| `-301` | Reject: too old |
| `-300` | **Accept for time**: exact lower boundary |
| `-1` | Accept for time |
| `0` | Accept for time |
| `+1` | Accept for time |
| `+300` | **Accept for time**: exact upper boundary |
| `+301` | Reject: too far in the future |

"Accept for time" **does not mean the request is accepted**: HMAC verification, nonce check, and authorization must still pass.

### 5.2. Why Allow Future Timestamps?

Client and server clocks may drift by a few seconds due to clock synchronization, request send delay, or network jitter. A window permitting a small **future skew** reduces false rejections. However, accepting timestamps **too far** in the future extends the period during which a valid request can be replayed if the nonce store fails.

If a system requires stricter bounds, it can choose an asymmetric window, such as allowing +30 seconds in the future and 300 seconds in the past. **The lesson's contract uses symmetric ±300** for ease of calculation; the number 300 is an illustrative configuration, not a mandatory RFC standard for every HMAC API.

### 5.3. Safe Offset Calculation

An overflow-prone implementation:

~~~java
long difference = Math.abs(clientSeconds - serverSeconds);
if (difference <= 300) accept();
~~~

With extreme `long` values, subtraction can overflow; `Math.abs(Long.MIN_VALUE)` remains negative. An illustrative alternative uses `Math.subtractExact` followed by a range check:

~~~java
boolean inWindow(long signedSeconds, long nowSeconds) {
    try {
        long delta = Math.subtractExact(signedSeconds, nowSeconds);
        return delta >= -300L && delta <= 300L;
    } catch (ArithmeticException overflow) {
        return false;
    }
}
~~~

In a real API, parse and validate the timestamp **once** into a constrained type, using a consistent `Clock`. Do not "fix" the timestamp on the server by replacing the client's claim with `nowSeconds`: that breaks matching the exact signed message.

### 5.4. Clock Synchronization

A request with a valid HMAC can still receive a 401 if the client clock is excessively slow or fast. Requirements:

- Configure NTP or a trusted time synchronization service on both client and server.
- Use UTC epoch seconds; never use local timezones to add/subtract offsets.
- Account for a few seconds of network delay, load balancers, and queueing.
- Emit a **`clock_skew_seconds`** metric in environments where safe logging is possible, avoiding logging secrets or sensitive bodies.
- If many requests exhibit clock skew, **fix the clocks** rather than expanding the window from 5 minutes to several hours without evaluating replay risk.
- Test scenarios where server wall-clock time adjusts after an NTP step or leap-second handling according to actual OS/JVM behavior.

`Clock.systemUTC()` is a **wall-clock**; it can jump when the OS re-synchronizes time. Use `System.nanoTime()` for internal latency/timeout measurement, but never convert `nanoTime` into epoch seconds.

## 6. Timestamp and Nonce: Two Different Mechanisms

The timestamp bounds the time interval during which a signed message is accepted, yet **does not stop someone from resending the exact same message within the window**.

~~~text
Request A:
   timestamp = t
   nonce = N
   signature = HMAC(K, canonical(A))
   
Request A (replay):
   timestamp = t
   nonce = N
   signature = HMAC(K, canonical(A))

The timestamp is still valid; the HMAC still matches.
The nonce store itself must detect the reuse of N.
~~~

### 6.1. Which Unit Does the Nonce Store TTL Use?

For the window `t - 300 <= now <= t + 300`, a timestamp can be **accepted at the earliest** at `now = t - 300` and remain valid until `now = t + 300`: a total span of **600 seconds**.

If the nonce is recorded at the start of the window with a TTL of only **300 seconds**, the entry can expire while the timestamp is still accepted, allowing replay via a "forgotten" nonce.

Illustrative policy:

~~~text
timestampUnit = SECONDS
clockSkewWindow = ±300 seconds
nonceKey = (audience, clientId, keyId, nonce)
atomic reserve only after successful MAC
nonce TTL = at least 600 seconds + operational margin
example TTL = 660 seconds
~~~

**Do not confuse TTL units in Redis or cache APIs.** For example, Redis `EX 660` denotes **seconds**, whereas `PX 660000` denotes **milliseconds**. `EX 660000` retains the nonce far longer; `PX 660` retains it for only ~0.66 seconds, far too short. SDKs offering `Duration` parameters can reduce unit mistakes, though conventions must still be verified.

The nonce store must use an **atomic insert-if-absent** operation shared across verifier nodes, such as the Redis primitive equivalent to `SET nonceKey 1 NX EX 660`. Never use "GET then SET" because two concurrent requests could both pass.

**Only reserve the nonce after a valid MAC.** If the nonce is reserved before the MAC check, an attacker sending a forged signature with a legitimate request's nonce could consume the nonce and deny the valid request. If anti-replay is mandatory and the store is unavailable, **fail closed**.

### 6.2. A Timestamp Is Not an Idempotency Key

Even with a fresh nonce and valid HMAC, a client can send **two requests with the same business intent**:

~~~text
POST /v1/payments
Request 1: timestamp=t1, nonce=N1, HMAC=valid
Request 2: timestamp=t2, nonce=N2, HMAC=valid
~~~

The nonce store does not block Request 2 because the **nonce differs**. For funds transfers or order creation, **idempotency** is needed at the business layer, typically driven by a client-supplied idempotency key bound into the signed data. Timestamp/nonce/HMAC do not by themselves guarantee "execute transaction once".

## 7. Java 17: Signing Epoch Seconds, Checking Freshness and Replay

The example below **runs on JDK 17+**, requiring no Spring or external libraries. The code focuses on aspects directly related to **time units**:

- Uses `Clock.fixed` for tests to avoid real-time dependency and avoid `Thread.sleep`.
- Accepts only canonical ASCII **epoch seconds**; rejects +/- signs, leading zeros, decimals, millisecond heuristics, and overflow.
- Fixes the canonical request containing version, audience, method, raw target, Content-Type, client/key IDs, timestamp, nonce, and SHA-256 body digest.
- Computes full 32-byte HMAC-SHA-256, decodes unpadded Base64URL of exactly 43 characters, and compares raw tags via `MessageDigest.isEqual`.
- Checks ±300 seconds using `Math.subtractExact` before accepting the MAC.
- Demonstrates atomic nonce reservation with `ConcurrentHashMap.compute` **within a single JVM**; production requires a distributed store and real eviction/TTL.

### 7.1. Complete Java Code

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimestampUnitHmacDemo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "hmac-timeunit-v1";
    private static final String AUDIENCE = "payments-api-production";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    private TimestampUnitHmacDemo() {}

    public record Request(
            String method, String rawTarget, String contentType,
            String clientId, String keyId, String timestamp,
            String nonce, byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
            }
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    // Do not auto-detect milliseconds based on digit length.
    public static long parseEpochSeconds(String text) {
        if (text == null
                || !text.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                    "Timestamp must be canonical epoch seconds");
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    "Timestamp overflows signed long", ex);
        }
    }

    // Compute delta without using abs(Long.MIN_VALUE).
    public static boolean timestampInWindow(
            String signedText, long nowSeconds) {
        try {
            long seconds = parseEpochSeconds(signedText);
            long delta = Math.subtractExact(seconds, nowSeconds);
            return delta >= -WINDOW_SECONDS
                    && delta <= WINDOW_SECONDS;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return false;
        }
    }

    private static String asciiField(String value, int max) {
        if (value == null || value.isEmpty()
                || value.length() > max
                || value.chars().anyMatch(c -> c < 0x21 || c > 0x7E)) {
            throw new IllegalArgumentException("Invalid signed field");
        }
        return value;
    }

    private static String canonicalContentType(String input) {
        if (input == null || input.length() > 128
                || input.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String value = input.trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(value)) {
            throw new IllegalArgumentException("Unsupported media type");
        }
        return value;
    }

    private static String canonicalNonce(String input) {
        // 16 random bytes => 22 unpadded Base64URL chars.
        if (input == null || !input.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Invalid nonce encoding");
        }
        final byte[] nonceBytes;
        try {
            nonceBytes = Base64.getUrlDecoder().decode(input);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce", ex);
        }
        if (nonceBytes.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(nonceBytes).equals(input)) {
            throw new IllegalArgumentException("Non-canonical nonce");
        }
        return input;
    }

    public static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (request == null || !"POST".equals(request.method())) {
            throw new IllegalArgumentException("Only POST is allowed");
        }
        String target = asciiField(request.rawTarget(), 2048);
        if (!target.matches(
                "/v1/payments\\?mode=(?:preview|commit)")) {
            throw new IllegalArgumentException("Invalid raw target");
        }
        String client = asciiField(request.clientId(), 64);
        String keyId = asciiField(request.keyId(), 64);
        if (!client.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid identity");
        }
        String timestamp = asciiField(request.timestamp(), 19);
        parseEpochSeconds(timestamp); // Keep original text unchanged.
        String nonce = canonicalNonce(request.nonce());

        byte[] body = request.rawBody();
        if (body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }
        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                VERSION,
                AUDIENCE,
                request.method(),
                target,
                canonicalContentType(request.contentType()),
                client,
                keyId,
                timestamp,
                nonce,
                bodyHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32 || data == null) {
            throw new IllegalArgumentException("Bad HMAC input");
        }
        Mac engine = Mac.getInstance(ALGORITHM);
        engine.init(new SecretKeySpec(secret, ALGORITHM));
        return engine.doFinal(data);
    }

    public static String sign(Request request, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(secret, canonicalBytes(request)));
    }

    public static byte[] decodeSignatureStrict(String signature) {
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                    "Expected full HMAC-SHA256 Base64URL signature");
        }
        final byte[] decoded;
        try {
            decoded = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Bad signature", ex);
        }
        if (decoded.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(decoded).equals(signature)) {
            throw new IllegalArgumentException("Non-canonical tag");
        }
        return decoded;
    }

    public static boolean verifyMac(
            Request request, byte[] secret, String signature)
            throws GeneralSecurityException {
        final byte[] provided;
        try {
            provided = decodeSignatureStrict(signature);
        } catch (IllegalArgumentException badFormat) {
            return false;
        }
        final byte[] expected;
        try {
            expected = hmac(secret, canonicalBytes(request));
        } catch (IllegalArgumentException invalidRequest) {
            return false;
        }
        return MessageDigest.isEqual(expected, provided);
    }

    // Single-JVM illustration only, NO background cleanup.
    public static final class LocalNonceStore {
        private final ConcurrentHashMap<String, Long> expiries =
                new ConcurrentHashMap<>();

        public boolean reserve(
                String scope, long nowSeconds, long ttlSeconds) {
            AtomicBoolean added = new AtomicBoolean(false);
            expiries.compute(scope, (key, expiry) -> {
                if (expiry != null && expiry > nowSeconds) {
                    return expiry;
                }
                added.set(true);
                return Math.addExact(nowSeconds, ttlSeconds);
            });
            return added.get();
        }
    }

    // Demo: caller already looked up and checked key state properly.
    // Authorization happens AFTER authentication completes.
    public static boolean verifyRequest(
            Request request, byte[] secret, String signature,
            Clock clock, LocalNonceStore store)
            throws GeneralSecurityException {
        if (request == null || clock == null || store == null) {
            return false;
        }
        long now = clock.instant().getEpochSecond();
        if (!timestampInWindow(request.timestamp(), now)) {
            return false;
        }
        if (!verifyMac(request, secret, signature)) {
            return false;
        }
        String scope = AUDIENCE + "|" + request.clientId()
                + "|" + request.keyId() + "|" + request.nonce();
        return store.reserve(scope, now, NONCE_TTL_SECONDS);
    }

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void expectInvalid(Runnable check) {
        boolean rejected = false;
        try {
            check.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        require(rejected, "Expected malformed timestamp rejection");
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        // Fixed clock => test does not depend on current time.
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();

        require(Instant.parse("2024-01-01T00:00:00Z")
                .getEpochSecond() == 1704067200L,
                "Seconds fixture");
        require(Instant.ofEpochMilli(1704067200000L)
                .getEpochSecond() == 1704067200L,
                "Millis fixture");
        require(Instant.ofEpochMilli(-1L)
                .getEpochSecond() == -1L,
                "Negative milliseconds floor semantics");

        require(timestampInWindow(
                Long.toString(now - 300), now), "Lower edge");
        require(timestampInWindow(
                Long.toString(now + 300), now), "Upper edge");
        require(timestampInWindow(
                Long.toString(now), now), "Current instant");
        require(!timestampInWindow(
                Long.toString(now - 301), now), "Too old");
        require(!timestampInWindow(
                Long.toString(now + 301), now), "Too far future");

        String millis = Long.toString(
                Math.multiplyExact(now, 1000L));
        require(!timestampInWindow(millis, now),
                "Milliseconds must not be accepted as seconds");
        expectInvalid(() -> parseEpochSeconds("0" + now));
        expectInvalid(() -> parseEpochSeconds("+" + now));
        expectInvalid(() -> parseEpochSeconds(now + ".123"));
        expectInvalid(() -> parseEpochSeconds("-1"));
        expectInvalid(() -> parseEpochSeconds("1704067200 "));
        expectInvalid(() -> parseEpochSeconds(
                "9999999999999999999"));

        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Demo only.
        byte[] nonceRaw = new byte[16];
        new SecureRandom().nextBytes(nonceRaw);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceRaw);

        Request request = new Request(
                "POST", "/v1/payments?mode=preview",
                "application/json", "merchant-17", "key-2026-11",
                Long.toString(now), nonce,
                "{\"orderId\":\"o-123\",\"amount\":150000}"
                        .getBytes(StandardCharsets.UTF_8));
        String signature = sign(request, secret);
        require(verifyMac(request, secret, signature), "Valid MAC");

        LocalNonceStore store = new LocalNonceStore();
        byte[] changedTag = decodeSignatureStrict(signature);
        changedTag[0] ^= 1;
        String forged = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(changedTag);
        require(!verifyRequest(
                request, secret, forged, clock, store),
                "Invalid MAC must not reserve nonce");
        require(verifyRequest(
                request, secret, signature, clock, store),
                "Valid request accepted once");
        require(!verifyRequest(
                request, secret, signature, clock, store),
                "Replay is blocked");

        Request changedTimestamp = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.clientId(),
                request.keyId(), Long.toString(now + 1),
                request.nonce(), request.rawBody());
        require(!verifyMac(changedTimestamp, secret, signature),
                "Timestamp text must be signed");

        Request changedTarget = new Request(
                request.method(), "/v1/payments?mode=commit",
                request.contentType(), request.clientId(),
                request.keyId(), request.timestamp(),
                request.nonce(), request.rawBody());
        require(!verifyMac(changedTarget, secret, signature),
                "Target must be signed");

        Request millisRequest = new Request(
                request.method(), request.rawTarget(),
                request.contentType(), request.clientId(),
                request.keyId(), millis, request.nonce(),
                request.rawBody());
        String signedMillis = sign(millisRequest, secret);
        require(verifyMac(millisRequest, secret, signedMillis),
                "Even wrong-unit text can have a correct MAC");
        require(!verifyRequest(
                millisRequest, secret, signedMillis,
                clock, new LocalNonceStore()),
                "Wrong-unit request fails freshness");

        require(!verifyMac(request, new byte[32], signature),
                "Wrong secret fails");
        System.out.println("PASS HMAC timestamp unit/window/replay checks");
    }
}
~~~

Save the code into `TimestampUnitHmacDemo.java` and run on JDK 17+:

~~~bash
javac TimestampUnitHmacDemo.java
java TimestampUnitHmacDemo
~~~

Expected output:

~~~text
PASS HMAC timestamp unit/window/replay checks
~~~

### 7.2. Distinguishing Valid MAC from Valid Timestamp

In the test, `millisRequest` uses a **milliseconds** timestamp yet is signed with the real secret, so `verifyMac` can return `true`. `verifyRequest` still returns `false` because **that value lies outside the epoch seconds window**.

~~~text
Valid MAC         -> canonical bytes signed with correct secret.
Valid timestamp   -> correct format, correct unit, within window.
Fresh nonce       -> not yet reused per policy.
Authorization     -> principal has permission to perform the action.
~~~

A client possessing the secret can still send a request with an invalid time. Never skip freshness checking or divide milliseconds by 1,000 solely because the HMAC is valid.

### 7.3. Limitations of the Example Code

- The program is only a **core demo**, lacking an HTTP server/filter, signed header multiplicity checks, extracting actual raw path/body from the network, or authorization.
- `verifyRequest` accepts the secret directly; production must look up `(clientId, keyId, audience)`, verify key state, and handle key rotation/revocation.
- `LocalNonceStore` is atomic only within one JVM; it is **not** distributed, does not automatically evict expired entries, and does not handle downtime. A shared store with real TTL is needed for deployment.
- `Clock.fixed` only ensures deterministic tests; it does not prove production clocks are synchronized.
- Route grammar/Content-Type are constrained to focus on timestamps. Real contracts must define method, URI, header, and body canonicalization consistently with the gateway.
- `MessageDigest.isEqual` only protects raw tag comparison; it does not make the entire pipeline constant-time.

## 8. Generating and Converting Epoch Timestamps in SDKs

### 8.1. Java Sender Generating Correct-Unit Timestamp

~~~java
Clock clock = Clock.systemUTC();
String signedTimestamp = Long.toString(
        clock.instant().getEpochSecond());

// Must sign THIS EXACT signedTimestamp string,
// and put the same string in X-Timestamp.
~~~

Do not use raw `System.currentTimeMillis()` as epoch seconds:

~~~java
String wrongMilliseconds =
        Long.toString(System.currentTimeMillis());
// Wrong unit: milliseconds, not seconds.

String wrongNanoTime =
        Long.toString(System.nanoTime());
// Wrong origin: nanoTime is not Unix epoch.

String wrongLocalText =
        java.time.LocalDateTime.now().toString();
// Wrong format: local wall time, not epoch seconds.
~~~

For an `Instant` with nanoseconds, `getEpochSecond()` represents the integer seconds **floored to the nearest second**. Avoid manually using `Math.round(instant.toEpochMilli()/1000.0)`: that is **rounding**, which can push the timestamp into the next second and change the signed string.

### 8.2. When Integrating an API That Uses Milliseconds

A third party may genuinely specify timestamps in epoch milliseconds. In that case, convert in a controlled manner at the **protocol boundary**:

~~~java
long signedMillisFromAnotherProtocol = 1704067200123L;
Instant instant = Instant.ofEpochMilli(
        signedMillisFromAnotherProtocol);
long secondsForOurProtocol = instant.getEpochSecond();
// => 1704067200
~~~

Never take a client's milliseconds header and turn it into seconds **before verifying the milliseconds protocol's signature**. That alters the signed bytes. If both formats must be supported, use an **explicit contract version** or a trusted gateway that verifies the original protocol before issuing an internal request under the target protocol.

### 8.3. Common APIs and Units

| Platform/API | Typical Unit | Note |
|---|---|---|
| Java `Instant.getEpochSecond()` | Seconds | Fits `hmac-timeunit-v1` |
| Java `Instant.toEpochMilli()` | Milliseconds | Do not send raw into a seconds contract |
| Java `System.currentTimeMillis()` | Milliseconds | Different from `System.nanoTime()` |
| Java `System.nanoTime()` | Elapsed nanoseconds, arbitrary origin | Do not use as epoch |
| JavaScript `Date.now()` | Epoch milliseconds | Use `Math.floor(Date.now()/1000)` if seconds needed |
| Go `time.Now().Unix()` | Epoch seconds | Matches contract unit |
| Go `time.Now().UnixMilli()` | Epoch milliseconds | Different from `Unix()` |
| Python `time.time()` | Epoch seconds as float | Must convert to integer per contract |
| Python `time.time_ns()` | Integer epoch nanoseconds | Do not send raw if seconds needed |
| Redis `EX 660` | TTL seconds | Different from `PX 660` |
| Redis `PX 660000` | TTL milliseconds | Equivalent to EX 660 in duration |

JavaScript example:

~~~javascript
const seconds = Math.floor(Date.now() / 1000);
const signedTimestamp = String(seconds);
// Use this exact signedTimestamp in header and canonical request.
~~~

Go example:

~~~go
timestamp := strconv.FormatInt(time.Now().Unix(), 10)
~~~

Python example:

~~~python
import time
timestamp = str(time.time_ns() // 1_000_000_000)
~~~

These are **API/unit illustrations**; they do not by themselves solve clock skew, timezone issues, or distributed atomic nonce store requirements of a real system.

### 8.4. The `Date` Header Is Not Epoch Seconds

HTTP also has text-based date fields:

~~~http
Date: Sat, 28 Nov 2026 00:00:00 GMT
~~~

It **does not share the same format** as `X-Timestamp: 1795824000`. A contract may choose to sign the `Date` header, but it must specify dedicated RFC date parsing/formatting and canonicalization; do not implicitly convert it to epoch seconds in the receiver.

## 9. Gateways/Proxies and Time Unit Disagreements

~~~mermaid
sequenceDiagram
    participant S as Client SDK
    participant G as Gateway / Reverse Proxy
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant B as Business Handler
    S->>S: Get Unix seconds and nonce, sign canonical request
    S->>G: POST + X-Timestamp seconds + HMAC
    G->>V: Signed headers, method, target, body
    V->>V: Check timestamp format, epoch seconds, and ±300s
    V->>K: Lookup clientId + keyId + audience
    K-->>V: Valid key for verification
    V->>V: HMAC-SHA-256 and compare full 32-byte tag
    V->>N: Reserve nonce atomically after valid MAC
    N-->>V: Fresh nonce
    V->>B: Authenticated principal + request
    B->>B: Authorization on action/resource/tenant
~~~

### 9.1. Errors to Detect Across the Gateway

| Gateway/SDK modification | Risk | Verification direction |
|---|---|---|
| Converting `1704067200000` to `1704067200` | Alters signed header bytes, even for same instant | Never auto-rewrite signed header before verification |
| Auto-generating `X-Timestamp` when missing from client | Client did not sign the claim per spec | Reject or use a separate edge-signer contract |
| Stripping `+` sign/leading zeros to look "clean" | Canonical representation no longer matches original | Reject invalid format immediately at designated check |
| Joining two `X-Timestamp` headers with a comma | Verifier picking first/last may differ from proxy | Reject duplicates/comma-lists |
| Converting seconds to ISO 8601 | Alters signing bytes and syntax | Use explicit protocol/version |
| Gateway queues for too long | Request may be stale when reaching verifier | Design timeouts and skew monitoring, never drop check |
| Verifiers have skewed clocks | Node A accepts, node B rejects | Synchronize clocks and run multi-node tests |
| HTTP/2 `:path` → HTTP/1.1 URI | Signed target may change | Test canonical bytes at the exact verifier |
| Client retries with the same nonce | Anti-replay rejects per contract | Generate new timestamp/nonce and re-sign; add idempotency |
| Gateway caches authentication result | Can bypass freshness/nonce | Do not let cache bypass request authentication |
| Gateway alters `X-Key-Id` | Resolves to different secret | Bind key ID in canonical bytes; do not trust forged metadata |

Do not trust `X-Original-Timestamp`, `X-Verified-Client`, or `X-Original-URI` supplied by an Internet client. If the edge verifies HMAC and forwards the principal, the gateway must strip forged client headers and protect the internal channel to the backend.

### 9.2. Verification Location Must Be Defined

**Verify at edge:** the edge sees original headers/target/body, verifies signature and freshness, reserves the nonce, and forwards the authenticated principal over a trusted channel. The backend **still performs authorization** on the resource.

**Verify at backend:** the proxy must preserve signed fields unchanged per contract; the backend's clock serves as the baseline for freshness. With multiple verifier nodes, all must share the same seconds policy, the same nonce store, and synchronized clocks.

**Never** let the gateway check timestamps in milliseconds while the backend signs timestamps in seconds without an explicit protocol translation step.

## 10. Key Rotation Has Its Own Deadlines, Not Taken from Client Time

`X-Key-Id` selects the corresponding secret for the principal/audience. Beyond the request timestamp, the key store also manages **validity periods, transition deadlines, and revocation times**.

| Key state | Meaning | Outcome |
|---|---|---|
| `ACTIVE` | Permitted for verification | Can compute HMAC |
| `VERIFY_ONLY` | Old key during approved overlap window | Verify only before deadline |
| `REVOKED` | Revoked key | Reject even if HMAC/time are valid |
| Key does not belong to client/audience | Wrong secret/principal | Reject; do not try other tenants |
| Key does not exist | No provisioned record | Reject; do not use a fallback secret |

Distinguish:

~~~text
requestTimestamp = signed client claim, not server time.
serverNow        = trusted wall-clock for freshness/expiry.
keyDeadline      = server-managed policy.
nonceExpiry      = TTL generated by server/datastore management.
~~~

Do not accept a `REVOKED` key simply because the client signed a timestamp prior to when the key was revoked. That is **confusing the source of truth**: the client must not control key rotation policy.

### 10.1. Bug When Key Deadline Is Stored in Milliseconds

~~~java
long keyDeadlineMillis = 1795824000000L;
long nowSeconds = clock.instant().getEpochSecond();

// WRONG: comparing two numbers with different units.
boolean validWrong = nowSeconds < keyDeadlineMillis;

// CORRECT: use Instant to compare two true instants.
boolean valid = clock.instant()
        .isBefore(Instant.ofEpochMilli(keyDeadlineMillis));
~~~

Suffix variable names with `Seconds`, `Millis`, `Duration` to avoid confusion, and prefer `Instant`/`Duration` in the domain layer. Avoid code treating a key deadline and a nonce TTL as the same unitless timestamp.

## 11. Authentication Differs from Authorization Even When the Timestamp Is Valid

For example, merchant 17 holds a valid shared secret and signs a fresh request:

~~~http
POST /v1/payments?mode=commit HTTP/1.1
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: <valid-epoch-seconds>
X-Nonce: <fresh-nonce>
X-Signature: <valid-hmac>
~~~

The body requests payment from an account owned by merchant 42:

~~~text
Authentication:
  timestamp unit  = seconds, valid
  freshness       = within window
  HMAC            = valid
  nonce           = fresh
  principal       = merchant-17

Authorization:
  action          = payments:commit
  resourceOwner   = merchant-42
  principal       = merchant-17
  decision        = DENY
~~~

A valid signature and timestamp prove the request was signed with the proper secret and is not stale per policy, yet **grant no permission** on arbitrary resources. Action, resource, tenant, and ownership checks must rely on the **actual resource handled by the router/handler**, preventing Broken Object Level Authorization (BOLA).

## 12. Time and Unit Test Matrix

### 12.1. Parser, Format, and Conversion

| Input / conversion | Expected |
|---|---|
| `1704067200` in a seconds contract | Parses exact epoch seconds for 2024-01-01T00:00:00Z |
| `1704067200000` at the same seconds clock | Outside freshness window; do not guess unit |
| `1704067200.123` | Reject: invalid fractional part |
| `01704067200` | Reject: leading zero |
| `+1704067200` | Reject: plus sign |
| `-1` | Reject per positive-only contract |
| `1.7040672e9` | Reject: scientific notation |
| `9999999999999999999` | Reject: exceeds `Long.MAX_VALUE` |
| 20 digits | Reject: outside grammar |
| Unicode digits or whitespace | Reject: non-canonical ASCII |
| Missing `X-Timestamp` | Reject |
| Two `X-Timestamp` headers | Reject at HTTP adapter |
| Milliseconds `-1` converted via `Instant.ofEpochMilli` | `getEpochSecond()==-1`; avoid integer division truncating to 0 |
| `System.nanoTime()` placed in header | Wrong epoch and rejected when outside window |

### 12.2. ±300-Second Window with a Fixed Clock

Suppose `now = 2000000000`:

| `X-Timestamp` value | Delta vs now | Freshness |
|---|---:|---|
| `1999999699` | -301 | Reject |
| `1999999700` | -300 | **Accept for time** |
| `1999999701` | -299 | Accept for time |
| `2000000000` | 0 | Accept for time |
| `2000000299` | +299 | Accept for time |
| `2000000300` | +300 | **Accept for time** |
| `2000000301` | +301 | Reject |

Use `Clock.fixed` and integer comparisons, never `Thread.sleep` to wait across boundaries. Also test `long` overflow/extremes: subtraction must never turn a huge timestamp into a small delta via overflow.

### 12.3. Tampering, Replay, and Key Rotation

| Case | Expected |
|---|---|
| Client modifies timestamp after signing | HMAC fails |
| Client signs valid **milliseconds** timestamp per raw value | HMAC may pass, seconds freshness **fails** |
| Change method `POST`, query `mode`, or body | HMAC fails |
| Prepend leading zero to timestamp | Format rejected |
| Change client ID or key ID | Does not produce another principal; MAC/key lookup fails |
| Send old request with old nonce | Replay blocked |
| Two nodes receive same nonce concurrently | At most one atomic reserve succeeds |
| Nonce TTL only 300 seconds for ±300 window | Test must expose risk of TTL expiring before window ends |
| Nonce store unavailable | Fail closed |
| `VERIFY_ONLY` key past deadline | Reject |
| `REVOKED` key | Reject despite valid HMAC/time |
| Authenticated principal accessing cross-tenant resource | Authorization DENY |

### 12.4. Integration Tests Across SDK, Gateway, and Backend

Run requests through a path close to production:

~~~text
Java / JS / Go / Python client
      -> TLS endpoint
      -> CDN / API Gateway
      -> Reverse proxy
      -> HTTP verifier
      -> Shared nonce store
      -> Authorization / Business
~~~

Observe at least **three time-related values**: (1) timestamp text actually sent by sender, (2) timestamp text received and re-signed by verifier, (3) server `nowSeconds`. Use test fixtures without sensitive data to compare canonical bytes, measure skew, key state, and nonce outcome.

Also verify HTTP/1.1↔HTTP/2, gateway rewrites, duplicate headers, queue delays, retries, multiple backends with differing clock skew, NTP adjustments, and different UTC/local timezone settings.

### 12.5. Property-Based Tests

- **Round-trip:** `Instant.ofEpochSecond(s).getEpochSecond()==s` for valid `s`.
- **Format:** `Long.toString(s)` is canonical for valid positive numbers.
- **Unit fidelity:** millis x1000 must not be implicitly accepted as seconds.
- **Window boundaries:** -300/+300 inclusive, -301/+301 rejected.
- **No overflow bypass:** extreme numbers must be safely rejected.
- **Signature binding:** changing timestamp string leads to a different MAC with overwhelming probability.
- **Replay uniqueness:** same nonce cannot be accepted twice within the same scope/window.
- **Cross-node consistency:** uniform policy, clock, nonce namespace/TTL.
- **Authorization:** passing MAC/time/nonce does not imply resource access.

## 13. Diagnosing Common Failures

### 13.1. "Invalid Signature" Is Actually Wrong Unit

~~~text
Client X-Timestamp: 1704067200000
Receiver contract: epoch seconds
Result: too far in future
~~~

Check whether the SDK uses `Date.now()`/`System.currentTimeMillis()` or seconds, and compare text at edge/verifier. Never disable timestamp checks or probe multiple units to "make the request work".

### 13.2. Client Clock Is 6 Minutes Behind

With a ±300-second window, the request must fail freshness despite a valid HMAC. Resolve via NTP synchronization, inspect drift metrics, and resend with a fresh timestamp/nonce alongside idempotency for side-effecting requests. Do not widen the window to hours without evaluating replay exposure.

### 13.3. Nonce Store Uses Wrong TTL Unit

`PX 660` keeps the key for only **0.66 seconds**, not 660 seconds. Because the timestamp remains valid much longer, replays can slip through if the system relies entirely on the nonce store. `EX 660` or `PX 660000` represents roughly **660 seconds**.

### 13.4. Converting Local Time to Epoch Without Time Zone

~~~java
// DO NOT assume local time is UTC:
var local = java.time.LocalDateTime.now();
long wrong = local.toEpochSecond(java.time.ZoneOffset.UTC);
~~~

`LocalDateTime` carries no time zone. Attaching `UTC` to a wall time that is actually local can create an epoch off by hours. For request timestamps, use `Instant.now(clock).getEpochSecond()`; for local calendar conversions, require an explicit offset/`ZoneId` and handle DST.

### 13.5. Server Uses Client Timestamp as "Now"

If the system compares `X-Timestamp` against `X-Timestamp` itself instead of the server clock, freshness can always pass. The source of `now` must be **trusted server time**.

### 13.6. Using `nanoTime` as Epoch Time

`System.nanoTime() / 1_000_000_000` still **does not** yield Unix epoch seconds: division converts the unit but **does not change the clock's origin**. Use `nanoTime` for elapsed performance measurement, never to sign HTTP timestamps.

### 13.7. Confusing Duration and Instant

`Duration.ofSeconds(300)` is a **length of time**, whereas `Instant.ofEpochSecond(300)` is a specific instant right after the 1970 epoch. Never pass a TTL/timeout duration into `X-Timestamp`.

## 14. Exercises

**Exercise 1 — Conversion:** Write the epoch seconds, milliseconds, microseconds, and nanoseconds for `2024-01-01T00:00:00Z`. Why can they describe the same instant yet produce different canonical bytes?

**Exercise 2 — Fractional part:** For `2024-01-01T00:00:00.123456789Z`, compute `Instant.getEpochSecond()` and `Instant.toEpochMilli()`. Which precision is lost under a seconds contract?

**Exercise 3 — Java APIs:** Compare `Instant.now().getEpochSecond()`, `System.currentTimeMillis()`, and `System.nanoTime()`; which API is used for timestamps and which is suited for measuring elapsed duration?

**Exercise 4 — UTC:** The server is in UTC and the client displays UTC+7 for the same instant. Does the epoch seconds number differ? Why is adding 7 hours to the header wrong?

**Exercise 5 — Boundaries:** With `now=2000000000` and a ±300 window, calculate the results for `1999999699`, `1999999700`, `2000000300`, and `2000000301`.

**Exercise 6 — Tampering:** Client signs timestamp `1704067200`; gateway changes the header to `1704067200000`. Why does HMAC fail? If the client re-signs the milliseconds value with the real secret, what must the server do?

**Exercise 7 — Strict parser:** Write tests for `01704067200`, `+1704067200`, `1704067200.0`, `9999999999999999999`, and duplicate timestamp headers.

**Exercise 8 — Nonce TTL:** A request with timestamp `t` is accepted at the earliest at `t-300`. If TTL is only 300 seconds, how can an attacker replay within the window? Design the proper TTL with an operational margin.

**Exercise 9 — Clock skew:** Two backends have skewed clocks; can the same request pass one node and fail the other? Design a test using two `Clock.fixed` instances and operational mitigations.

**Exercise 10 — Key rotation:** An old key is now `REVOKED`, yet the timestamp signed by the client belongs to when the key was `ACTIVE`. Which timestamp must the server use to decide?

**Exercise 11 — Authorization:** Merchant A signs a fresh request with a valid MAC requesting a funds transfer from merchant B's account. How do authentication and authorization outcomes differ?

## 15. Implementation Checklist and Conclusion

End-of-lesson checklist:

1. **Explicit unit:** epoch seconds or milliseconds must be in the signing contract, never guessed by digit count.
2. **Canonical text:** exact ASCII integer, no +/- signs and no leading zeros; reject decimals/duplicate headers/overflow.
3. **Trusted clock:** `Clock.systemUTC()` on the server, `Clock.fixed` for tests; do not use `nanoTime()` as epoch.
4. **Freshness:** bound skew, check inclusive boundaries, avoid arithmetic overflow.
5. **Canonical request:** sign verbatim validated timestamp, along with method, URI, headers, raw body digest, audience, and client/key IDs.
6. **HMAC tag:** full 32-byte HMAC-SHA-256, strict unpadded Base64URL, compare using `MessageDigest.isEqual`.
7. **Nonce:** CSPRNG, signed nonce, atomic reserve after MAC, TTL computed accurately in seconds covering the full window.
8. **Key rotation:** key lookup by client/audience, ACTIVE/VERIFY_ONLY/REVOKED, deadline per trusted server time.
9. **Gateway:** do not auto-alter timestamp unit/text or signed fields; test HTTP/1.1/2, rewrites, time skew.
10. **Authorization:** check principal/action/resource/tenant; nonce does not replace idempotency.
11. **Testing:** cross-language unit fixtures, boundaries, tamper/replay, multi-node clocks, TTL, and key revocation.
12. **Observability:** error codes `invalid_timestamp_format`, `timestamp_out_of_window`, `replayed_nonce`, `invalid_signature`; never log secrets or sensitive raw bodies.

**Conclusion:** `1704067200` seconds and `1704067200000` milliseconds represent **the same instant**, yet are **two different messages in HMAC request authentication**. A secure receiver must accept **one explicit unit format**, check the time window against the server clock, sign the exact canonical timestamp, apply a sufficiently long nonce TTL in the same unit, and continue checking key state, gateway behavior, and authorization. Explicitly choosing seconds/milliseconds is a **protocol and security decision**, not merely a time display choice.

**References:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP field values, methods, and date formats.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request framing and header parsing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and protocol translation.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication.
- [RFC 4231 — HMAC test vectors](https://www.rfc-editor.org/rfc/rfc4231): reference values for HMAC-SHA-256.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL and canonical encoding.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard, distinct from the illustrative contract `hmac-timeunit-v1`.
- [Java SE 17 — Instant](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html): `getEpochSecond`, `toEpochMilli`, and instant semantics.
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): `systemUTC`, `fixed`, and clock injection.
- [Java SE 17 — Duration](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Duration.html): durations versus absolute timestamps.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 from JCA.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): `isEqual` for MAC comparison.
