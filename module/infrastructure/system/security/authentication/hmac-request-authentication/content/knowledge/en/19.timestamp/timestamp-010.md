# Testing Timestamps

## 1. Goal of Timestamp Testing in HMAC Request Authentication

In an HTTP request authentication system using **HMAC with a shared secret**, the client constructs a **canonical request** from method, URI, selected headers, and/or body. The client computes the HMAC signature over that canonical string; the server rebuilds the same data and compares signatures.

If a signed request is replayed verbatim, its signature remains valid. **Timestamps** allow the server to accept a request only within a **finite time window**. However, a timestamp **does not prevent replay within that window on its own**; a **signed nonce** and a replay store supporting atomic reservations are also required.

The lesson **"Testing Timestamps"** belongs to the **Timestamp** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The module covers HTTP request authentication using HMAC over a canonical request containing method, URI, headers, or body; practicing signature verification, anti-replay via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

**Rather than merely showing how to attach a time header**, this lesson aims to prove via testing that:

1. Client and server use the **exact same timestamp unit and format**.
2. The timestamp **is genuinely bound to the HMAC signature**.
3. The server accurately enforces **past and future bounds**, including boundary tests.
4. Scenarios involving **clock skew, queue delays, retries, replays, and multiple servers** do not break time policy.
5. Nonces are never evicted from the replay store before the corresponding timestamp ceases to be acceptable.
6. No gateway path, key rotation flaw, or exception causes the verifier to **skip** validation.
7. Valid HMAC/timestamps **are never confused** with permission to access resources.

For every test, specify **input, simulated server time, expected decision, and deciding layer**. For instance, an in-window timestamp only means passing the **time** check; the request must still pass HMAC, replay detection, and authorization.

## 2. Four Testing Layers That Must Not Be Conflated

A strong timestamp test suite separates **parsing**, **window policy**, **signature binding**, and **end-to-end security**.

| Layer | Test question | Example |
| --- | --- | --- |
| **Syntax** | Is the timestamp valid decimal Unix seconds? | Reject `+1795856400` and `1795856400000` |
| **Time window** | Relative to the server clock, is the signed instant still valid? | Accept `now-300`, reject `now-301` |
| **HMAC binding** | Can the timestamp be altered while keeping the signature? | Changing one digit in `X-Timestamp` must invalidate the MAC |
| **Security integration** | Can a replay or revoked-key request bypass layers? | Valid timestamp with an already-used nonce must be rejected |

Flow diagram:

```mermaid
flowchart TD
    A[HTTP request] --> B[Check syntax and signed header cardinality]
    B --> C[Parse Unix seconds, check time window]
    C --> D[Look up candidate secret by client and key ID]
    D --> E[Build canonical request from actually received data]
    E --> F[Compute HMAC and compare raw tag]
    F --> G{HMAC valid?}
    G -- No --> X[Reject]
    G -- Yes --> H[Accept nonce via atomic insert-if-absent]
    H --> I{Nonce fresh and store healthy?}
    I -- No --> X
    I -- Yes --> J[Check permissions by principal and resource]
    J --> K[Idempotency and business processing]
```

Some systems check the time window **before HMAC** to shed CPU cost for expired requests. That is sound only as a **preflight on unauthenticated data**, never establishing a principal, never recording a nonce, and never running business logic before HMAC is verified.

**Testing principle:** do not merely assert "HTTP 401" for every case. In unit tests, verify **which layer rejected**; in integration tests, verify product-contract HTTP status codes and confirm **zero side effects**.

## 3. Locking Down the Timestamp Contract Before Writing Tests

Different systems can use different time formats. This lesson adopts the pedagogical contract **`HMAC-SHA256-V1`**, with specific rules:

| Property | V1 Rule |
| --- | --- |
| Header | `X-Timestamp`, **exactly one** value |
| Unit | **Unix epoch seconds**, not milliseconds |
| Representation | ASCII decimal integer, **unsigned** |
| Leading zeros | Only `0` permitted; `01` or `01795856400` rejected |
| Whitespace | Disallow spaces, tabs, CR, LF inside canonical value |
| Syntactic length | Maximum **12 digits** in this illustrative lesson |
| Past allowance | Maximum **300 seconds** allowed |
| Future allowance | Maximum **60 seconds** allowed |
| Boundary comparison | **Both bounds inclusive** |
| Server time source | Injected `java.time.Clock`; production uses synchronized system clock |
| Canonical line | `x-timestamp:<decimal-seconds>` inside HMAC-signed string |
| Nonce | Signed `X-Nonce` header, stored per authenticated principal |
| Error rule | Format, window, HMAC, nonce store, or key policy errors must **halt request progression** |

Temporal acceptance definition:

\[
t_{\text{server}} - 300 \leq t_{\text{signed}} \leq t_{\text{server}} + 60
\]

Where `t_server` is the **server's current time at the verification point**, and `t_signed` is Unix seconds read from the request. Both values must use **the same seconds unit**.

**Note:** 300, 60, and 12 digits are illustrative choices; they are **not mandatory standards** for all HMAC APIs. Whenever a product alters windows, formats, or units, update both contract and tests under the corresponding version.

### 3.1. Testing Whether the Timestamp Header Is Actually Signed

A timestamp resists tampering only when **part of the canonical request**. It is insufficient if:

```http
X-Timestamp: 1795856400
```

is sent yet HMAC signs only method, path, and body hash. Omitting the timestamp from canonical bytes lets an attacker overwrite the timestamp with a fresh value and reuse the old signature.

Mandatory golden test: **identical request + identical secret + timestamp shifted by 1 second** must yield **two different HMACs**. Section 9 test vectors demonstrate this.

### 3.2. Timestamp Does Not Prove the Client Clock Is Trustworthy

A sender holding the secret can sign any timestamp it chooses. The server must **compare against its own clock**, never trusting the client's clock. An HMAC-protected timestamp only stops **parties without the secret** from altering the value while keeping the old signature.

## 4. Testing Timestamp Syntax: Negative Inputs Matter Deeply

Even if a string parses as a number, it may violate the contract's **canonical representation**.

| Header string | Test case | V1 Result |
| --- | --- | --- |
| `1795856400` | Canonical Unix seconds | **Syntactically** valid |
| `0` | Decimal 0 | Syntactically valid, normally fails time-window check |
| `01795856400` | Leading zero | **Reject** |
| `+1795856400` | Plus sign | **Reject** |
| `-1795856400` | Minus sign | **Reject** |
| `1795856400.0` | Decimal number | **Reject** |
| `1795856400000` | Unix milliseconds | **Reject** |
| `1795856400000000000` | Suspected nanoseconds | **Reject** |
| `1795856400 ` | Trailing whitespace | **Reject** as canonical value |
| ` 1795856400` | Leading whitespace | **Reject** as canonical value |
| `1795856400\n` | Literal newline | **Reject**; HTTP parser must also block injection |
| `1_795_856_400` | Digit separators | **Reject** |
| `1.7958564E9` | Scientific notation | **Reject** |
| `2026-11-28T00:00:00Z` | ISO 8601 | **Reject** since V1 uses Unix seconds |
| `999999999999999999999999` | Numeric/length overflow | **Reject before parsing** |
| `1795856400,1795856401` | Folded header | **Reject** |
| Empty string or missing header | Missing timestamp | **Reject** |

A common bug:

```java
// AVOID: arbitrarily "fixing" client-received input.
String normalized = timestampHeader.trim();
long timestamp = Long.parseLong(normalized);

// If input contains leading zeros, '+' sign, or whitespace,
// code may accept out-of-contract representations.
```

If two sides sign **raw strings** yet one checks windows on a **normalized string**, mismatches produce hard-to-diagnose failures. Under V1, **reject non-canonical inputs** rather than stripping unwanted characters automatically.

### 4.1. The Milliseconds Bug Is Especially Easy to Miss

In Java:

```java
long seconds = java.time.Instant.now().getEpochSecond();
long millis = System.currentTimeMillis();
```

At the same instant, `millis` is roughly 1,000 times larger. Never handle this as:

```java
if (timestamp.length() == 13) {
    timestamp = timestamp / 1000; // WRONG: unit guessing.
}
```

A test suite must prove the server **never falls back** between milliseconds, seconds, and ISO text. Changing units is a protocol change, not a safe auto-fix.

## 5. Testing Past/Future Bounds Precisely

Pick a fixed server time **`T = 1795856400`** (test timestamp only). With a **300-second** past window and **60-second** future skew:

```text
T = 1795856400

Lower bound: T - 300 = 1795856100
Upper bound: T +  60 = 1795856460

Time-valid interval:
[1795856100 ... 1795856460]
```

| `X-Timestamp` header | Relative to T | Expected time-window |
| --- | ---: | --- |
| `1795856098` | 302s old | Reject |
| `1795856099` | 301s old | Reject |
| `1795856100` | Exactly 300s old | **Accept** |
| `1795856101` | 299s old | **Accept** |
| `1795856399` | 1s old | **Accept** |
| `1795856400` | Equal to T | **Accept** |
| `1795856401` | 1s future | **Accept** |
| `1795856459` | 59s future | **Accept** |
| `1795856460` | Exactly 60s future | **Accept** |
| `1795856461` | 61s future | Reject |
| `1795856462` | 62s future | Reject |

**Both boundary points are inclusive**. If a product team prefers `<` or `>` (exclusive bounds), state it in the contract and write matching tests. **Off-by-one** bugs frequently appear when one component uses `<` while another uses `<=`.

### 5.1. Inverting the Test: Keep Signed Timestamp Fixed, Move Server Clock

Given fixed signed timestamp `S = 1795856400`, it is valid only when:

\[
S - 60 \leq t_{\text{server}} \leq S + 300
\]

In other words:

```text
Server 1795856339 -> reject: request too far in the future
Server 1795856340 -> accept: exact future boundary
Server 1795856400 -> accept: matches signed timestamp
Server 1795856700 -> accept: exact past boundary
Server 1795856701 -> reject: older than 300 seconds
```

This inverted testing uncovers **sign-flip bugs** in time-comparison logic; testing only varying timestamps against a single fixed clock can occasionally hide such bugs from reviewers.

## 6. Java 17: Writing a Testable Time Policy

**Inject `Clock`** rather than calling `Instant.now()` directly inside validation logic. Unit tests can then construct any instant independently of run date or CI machine timezone.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.regex.Pattern;

public final class TimestampPolicyV1 {
    public static final long MAX_PAST_SECONDS = 300L;
    public static final long MAX_FUTURE_SECONDS = 60L;

    // "0" or up to 12 digits without leading zero.
    private static final Pattern DECIMAL_SECONDS =
            Pattern.compile("0|[1-9][0-9]{0,11}");

    private TimestampPolicyV1() {}

    public static boolean isCanonicalDecimal(String headerValue) {
        return headerValue != null
                && DECIMAL_SECONDS.matcher(headerValue).matches();
    }

    public static boolean isWithinWindow(
            String signedTimestamp, Clock serverClock) {

        Objects.requireNonNull(serverClock, "serverClock");

        if (!isCanonicalDecimal(signedTimestamp)) {
            return false;
        }

        final long signedSeconds;
        try {
            signedSeconds = Long.parseLong(signedTimestamp);
        } catch (NumberFormatException overflow) {
            return false;
        }

        long now = Instant.now(serverClock).getEpochSecond();

        // In practice system now lies far from long extremes;
        // still check overflow so extreme-clock tests never pass mistakenly.
        final long minAccepted;
        final long maxAccepted;
        try {
            minAccepted = Math.subtractExact(
                    now, MAX_PAST_SECONDS);
            maxAccepted = Math.addExact(
                    now, MAX_FUTURE_SECONDS);
        } catch (ArithmeticException outOfRange) {
            return false;
        }

        return signedSeconds >= minAccepted
                && signedSeconds <= maxAccepted;
    }
}
```

**Why is this design well-suited for testing?**

- `isCanonicalDecimal` checks only **text form**, without reading any clock.
- `isWithinWindow` uses **one server instant** for both boundaries.
- `Clock.fixed(...)` tests **boundaries down to exact seconds**.
- `Math.subtractExact` and `Math.addExact` prevent silent overflow when testing extreme clocks.
- `Long.parseLong` runs only after format checks, and all overflows are rejected.
- Returning `true` means only that the timestamp **passed syntax and window**. HMAC, nonce, and authorization remain unverified.

**Intentional limit:** 12 digits cover operational time spans in this lesson; it is not a universal constraint on Unix time across systems. If a product needs another year range or format, update both contract and tests.

### 6.1. Which Clock Does the Server Use?

Production initializes:

```java
Clock clock = Clock.systemUTC();

boolean timeOk = TimestampPolicyV1.isWithinWindow(
        request.getHeader("X-Timestamp"), clock);
```

Here `request.getHeader(...)` is only an example header API. A real HTTP adapter must **reject duplicate `X-Timestamp`**, handle OWS per contract, and block CR/LF injection **before calling** the validator. A single `getHeader` call does not guarantee the parser didn't hide duplicate headers.

`Clock.systemUTC()` reads the operating system's wall clock. Accuracy still depends on server clock synchronization.

## 7. JUnit 5: Deterministic Syntax and Boundary Tests

Use `Clock.fixed(...)` to remove real-time dependencies. The snippets below are **JUnit 5** examples for Java 17; include the JUnit dependency when integrating into a project.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TimestampPolicyV1Test {
    private static final Clock FIXED = Clock.fixed(
            Instant.ofEpochSecond(1795856400L),
            ZoneOffset.UTC);

    @Test
    void acceptsInclusivePastAndFutureBounds() {
        String[] accepted = {
                "1795856100", // now - 300
                "1795856101",
                "1795856399",
                "1795856400", // now
                "1795856401",
                "1795856459",
                "1795856460"  // now + 60
        };

        for (String timestamp : accepted) {
            assertTrue(
                    TimestampPolicyV1.isWithinWindow(
                            timestamp, FIXED),
                    "Expected valid timestamp: " + timestamp);
        }
    }

    @Test
    void rejectsJustOutsideEitherBoundary() {
        String[] rejected = {
                "1795856098",
                "1795856099", // now - 301
                "1795856461", // now + 61
                "1795856462"
        };

        for (String timestamp : rejected) {
            assertFalse(
                    TimestampPolicyV1.isWithinWindow(
                            timestamp, FIXED),
                    "Expected expired/future timestamp: " + timestamp);
        }
    }

    @Test
    void rejectsNonCanonicalTimestampText() {
        String[] rejected = {
                null, "", " ", "01795856400",
                "+1795856400", "-1795856400",
                "1795856400.0", "1795856400000",
                "1795856400 ", " 1795856400",
                "1795856400\n", "2026-11-28T00:00:00Z",
                "999999999999999999999999"
        };

        for (String timestamp : rejected) {
            assertFalse(
                    TimestampPolicyV1.isWithinWindow(
                            timestamp, FIXED),
                    "Expected invalid: " + timestamp);
        }
    }

    @Test
    void syntaxAndTimeValidityAreDifferent() {
        assertTrue(TimestampPolicyV1.isCanonicalDecimal("0"));
        assertFalse(
                TimestampPolicyV1.isWithinWindow("0", FIXED));
    }
}
```

These tests verify values **at both exact bounds** pass, 1-second out-of-bounds values fail, and non-canonical timestamps are rejected prior to time checks.

### 7.1. Testing Changing Clocks, Not Only Changing Inputs

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TimestampMovingClockTest {
    private static final Clock SIGNING_INSTANT = Clock.fixed(
            Instant.ofEpochSecond(1795856400L),
            ZoneOffset.UTC);

    @Test
    void sameSignatureTimestampHasLimitedLifetime() {
        String signedTimestamp = "1795856400";

        Clock earliestAllowed = Clock.offset(
                SIGNING_INSTANT, Duration.ofSeconds(-60));
        Clock tooEarly = Clock.offset(
                SIGNING_INSTANT, Duration.ofSeconds(-61));
        Clock latestAllowed = Clock.offset(
                SIGNING_INSTANT, Duration.ofSeconds(300));
        Clock tooLate = Clock.offset(
                SIGNING_INSTANT, Duration.ofSeconds(301));

        assertTrue(TimestampPolicyV1.isWithinWindow(
                signedTimestamp, earliestAllowed));
        assertFalse(TimestampPolicyV1.isWithinWindow(
                signedTimestamp, tooEarly));
        assertTrue(TimestampPolicyV1.isWithinWindow(
                signedTimestamp, latestAllowed));
        assertFalse(TimestampPolicyV1.isWithinWindow(
                signedTimestamp, tooLate));
    }
}
```

**This test needs no `Thread.sleep`.** It tests the policy over simulated time, avoiding 300-second waits or CI flakiness under heavy load.

## 8. Testing Timestamps Under Client–Server Clock Skew

In distributed systems, **clock skew** is a common source of failure. Sender and verifier can have diverging wall clocks due to configuration, NTP, VMs, or container hosts.

Assuming a request is sent immediately upon signing with zero network delay, the server sees `T`:

| Client clock vs server | Sent timestamp | Expected under -300/+60 window |
| --- | --- | --- |
| 301s slow | `T - 301` | Reject |
| 300s slow | `T - 300` | Accept for time |
| 120s slow | `T - 120` | Accept for time |
| Equal to server | `T` | Accept for time |
| 59s fast | `T + 59` | Accept for time |
| 60s fast | `T + 60` | Accept for time |
| 61s fast | `T + 61` | Reject |
| 120s fast | `T + 120` | Reject |

Actual behavior is also shaped by **network delay**. For instance, a client 60 seconds fast whose request takes 5 seconds to arrive yields a signed timestamp only 55 seconds ahead of the server, passing the window. Conversely, a client 299 seconds slow plus 5 seconds of transit delay can be rejected as 304 seconds old.

**Do not conflate clock offset with transit latency.** When investigating, separate:

```text
signedTimestamp
        |
        | network queue + proxy delay
        v
serverVerificationTime

apparentAge = serverVerificationTime - signedTimestamp
```

### 8.1. Testing Offsets in Java

```java
Clock server = Clock.fixed(
        java.time.Instant.ofEpochSecond(1795856400L),
        java.time.ZoneOffset.UTC);

Clock clientAhead = Clock.offset(
        server, java.time.Duration.ofSeconds(61));
Clock clientBehind = Clock.offset(
        server, java.time.Duration.ofSeconds(-301));

String aheadStamp = Long.toString(
        java.time.Instant.now(clientAhead).getEpochSecond());
String behindStamp = Long.toString(
        java.time.Instant.now(clientBehind).getEpochSecond());

assert !TimestampPolicyV1.isWithinWindow(aheadStamp, server);
assert !TimestampPolicyV1.isWithinWindow(behindStamp, server);
```

This illustrates clock offsets; in JUnit, use `assertFalse` instead of Java `assert` since JVM assertions can be disabled without `-ea`.

### 8.2. Timezones and Daylight Saving Time

Unix epoch seconds denote an absolute instant; they **never change when display timezones change**. Tests should verify:

- The same `Instant` formatted in `Asia/Ho_Chi_Minh` or `UTC` yields identical epoch seconds.
- A timezone-less `LocalDateTime` is never converted directly into a timestamp without specifying a timezone.
- Locale-dependent date strings or daylight-saving rules are never parsed to infer signed timestamps.

When clients produce accurate epoch seconds, **DST and timezones cannot cause** wrong signing. If using ISO text with offsets, that must be an explicit separate signing contract.

### 8.3. Leap Seconds and System Time

Unix/POSIX time does not represent leap seconds the same way as text timestamps containing `:60`. Because contract V1 uses **epoch seconds**, it rejects `:60` strings or arbitrary ISO text. NTP leap smearing or clock adjustments can still shift real offsets; monitor and test your operational environment's behavior rather than mutating client-signed timestamps.

## 9. Golden Vectors: Proving the Timestamp Is Actually Inside HMAC

Window unit tests alone do not prove the system **signed the timestamp**. An **independent cryptographic test vector** is needed where only the timestamp changes and the HMAC result is checked.

Sample request:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

**Test use only:** secret, timestamp, and nonce are fixed/public. Body is exactly **51 UTF-8 bytes** (no trailing LF), with lowercase hex SHA-256:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Canonical request `HMAC-SHA256-V1` has **10 lines**, joined by LF, **no trailing LF**:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

This canonical string is **240 UTF-8 bytes**. With ASCII test secret:

```text
0123456789abcdef0123456789abcdef
```

Full HMAC-SHA-256, padded standard Base64:

```text
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=
```

Keep **all other data identical**, changing only the timestamp from `1795856400` to `1795856401`:

```text
x-timestamp:1795856401
```

Canonical request remains **240 bytes**, yet Base64 HMAC becomes:

```text
yDUc2xZJMgJ2Gfa0IjTHiw1SFMmL5tMV8YNlPwj6gvk=
```

Both vectors are computed independently from body/secret/canonical bytes. **Signatures must differ** even for a 1-second change. If an implementation produces the **same signature** for both timestamps, the timestamp was likely omitted from the canonical request or the caller is signing a stale cached value.

### 9.1. Two Separate Tests From One Fixture

- **Cryptographic binding test:** with timestamp `T`, V1 signature must equal the first expected Base64; with `T+1`, the second expected Base64. No real clock needed.
- **Freshness test:** with fixed clock `T`, both `T` and `T+1` **pass the time window**. That does not let a signature for `T` verify a request carrying timestamp `T+1`.

**Never compare a fixed golden vector against real wall-clock time for freshness.** Comparing this timestamp to `Instant.now()` on the day CI runs will fail once expired—that is not an HMAC bug.

## 10. Java 17: Signing Fixture for Timestamp Unit Tests

To illustrate including the timestamp inside the MAC, the following provides a **complete test fixture** using a fixed secret and request. This is not a production signer; the utility is purely for canonicalization/HMAC testing.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimestampHmacFixtureV1 {
    private static final byte[] TEST_KEY = (
            "0123456789abcdef0123456789abcdef"
    ).getBytes(StandardCharsets.US_ASCII);

    private static final byte[] TEST_BODY = (
            "{\"orderId\":\"O-42\",\"amount\":250000,"
          + "\"currency\":\"VND\"}"
    ).getBytes(StandardCharsets.UTF_8);

    private TimestampHmacFixtureV1() {}

    public static String canonical(String signedTimestamp)
            throws GeneralSecurityException {
        if (!TimestampPolicyV1.isCanonicalDecimal(signedTimestamp)) {
            throw new IllegalArgumentException("Bad timestamp format");
        }

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(TEST_BODY);
        String bodyHash = HexFormat.of().formatHex(digest);

        return String.join("\n",
                "HMAC-SHA256-V1",
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "content-type:application/json",
                "x-client-id:client-42",
                "x-key-id:key-demo-01",
                "x-timestamp:" + signedTimestamp,
                "x-nonce:AAAAAAAAAAAAAAAAAAAAAA",
                bodyHash);
    }

    public static byte[] rawTag(String signedTimestamp)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(TEST_KEY, "HmacSHA256"));

        byte[] canonicalBytes = canonical(signedTimestamp)
                .getBytes(StandardCharsets.UTF_8);

        return mac.doFinal(canonicalBytes);
    }

    public static String signature(String signedTimestamp)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                rawTag(signedTimestamp));
    }

    public static boolean fixtureVerify(
            String signedTimestamp, String signatureBase64)
            throws GeneralSecurityException {

        if (signatureBase64 == null
                || signatureBase64.length() != 44) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException badEncoding) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getEncoder()
                        .encodeToString(supplied)
                        .equals(signatureBase64)) {
            return false;
        }
        return MessageDigest.isEqual(
                rawTag(signedTimestamp), supplied);
    }
}
```

**Important limitations:** `fixtureVerify` does not check the timestamp window, nonce store, key rotation, duplicate HTTP headers, or authorization. It only models **binding the timestamp into HMAC on a fixed test request**. The public secret in this source **may exist only in test fixtures**, never copied as a live key.

### 10.1. JUnit Verifying Signing and Anti-Tampering

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class TimestampHmacFixtureV1Test {

    @Test
    void signatureMatchesIndependentVectors() throws Exception {
        assertEquals(
                "GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=",
                TimestampHmacFixtureV1.signature("1795856400"));

        assertEquals(
                "yDUc2xZJMgJ2Gfa0IjTHiw1SFMmL5tMV8YNlPwj6gvk=",
                TimestampHmacFixtureV1.signature("1795856401"));
    }

    @Test
    void tamperingTimestampBreaksExistingSignature()
            throws Exception {
        String oldTag =
                TimestampHmacFixtureV1.signature("1795856400");

        assertTrue(TimestampHmacFixtureV1.fixtureVerify(
                "1795856400", oldTag));

        assertFalse(TimestampHmacFixtureV1.fixtureVerify(
                "1795856401", oldTag));
    }

    @Test
    void canonicalRequestHasExactlyTenLines()
            throws Exception {
        String canonical =
                TimestampHmacFixtureV1.canonical("1795856400");

        assertEquals(10, canonical.split("\n", -1).length);
        assertFalse(canonical.endsWith("\n"));
        assertEquals(240, canonical.getBytes(
                java.nio.charset.StandardCharsets.UTF_8).length);
    }
}
```

These tests **do not merely sign and verify with the same implementation**. They compare against **independent golden values**, catching bugs where both sides omitted the timestamp or joined newlines wrongly. Testing a real system also requires fixtures built from **real HTTP requests**, not just fixed strings inside a utility.

## 11. Testing Anti-Replay: Valid Timestamp Does Not Mean Fresh Request

Suppose the server verified a valid HMAC at `T=1795856400` using a `300/60` window. An attacker resends the **byte-exact** request at `T+10`.

```text
Timestamp = T
HMAC      = valid
T+10      = still within window
Nonce     = already used on first request
Outcome   = must reject replay
```

If checking only timestamp and HMAC, this duplicate could be accepted. Complete testing requires a **replay store** with an **atomic insert-if-absent** operation.

In the example, the nonce is **16 cryptographically random bytes**, encoded as unpadded Base64URL into **22 characters**. The sender must sign the nonce via line `x-nonce:<nonce>` alongside timestamp; the server must:

1. Validate timestamp and nonce formats.
2. Check the timestamp window per policy.
3. Look up candidate secret by client/key ID.
4. Build the canonical request **from the actual received request**, compute HMAC, and compare raw tags.
5. Only **after HMAC succeeds**, record the nonce via atomic insert-if-absent scoped by **authenticated principal**.
6. Reject already-existing nonces.
7. Proceed to authorization and idempotency for side-effecting requests.

### 11.1. Testing Execution Order

Two essential negative tests:

- **Invalid HMAC, new nonce:** verifier must reject and the replay store **must not record the nonce**. Recording it would let forged requests burn valid nonces and cause denial of service.
- **Valid HMAC, used nonce:** verifier must reject before business side effects, even if the timestamp remains inside the window.

A simple replay store mocked with `ConcurrentHashMap.putIfAbsent` in unit tests can verify **single-JVM** logic. Never mistake a fake store for real multi-node guarantees; integration tests must run against a real deployed store (Redis or equivalent) and verify failover/consistency.

### 11.2. Do Not Scope Replay Only by Key ID

If a client rotates secrets from `key-A` to `key-B`, a "single-use per client" nonce policy typically formats the replay key as:

```text
hmac-replay:v1:<authenticatedPrincipalId>:<nonce>
```

Using `(clientId,keyId,nonce)` lets the same nonce be accepted again when rotating keys. Decide and test scope per contract. In this lesson, scope is the **authenticated principal**, not individual key IDs.

## 12. Testing Nonce TTL Relative to Timestamp Window

**Replay record TTL** is part of temporal security. If the nonce entry expires before the timestamp expires, a signed request can be accepted a second time.

Under the policy:

\[
t_{\text{now}} - 300 \le t_{\text{signed}} \le t_{\text{now}} + 60
\]

Consider a first receipt at server time `T=1000` for a request carrying signed timestamp `1060`:

```text
server now at reserve  = 1000
signed timestamp       = 1060
max future skew        = 60
max past age           = 300

Request remains time-valid until:
    signedTimestamp + maxPastAge = 1360

Remaining span from reserve time:
    1360 - 1000 = 360 seconds
```

If the replay record expires after **300 seconds**, by `now=1301` the nonce is gone while timestamp `1060` remains valid (since `1301 - 1060 = 241`). That is a **TTL bug reopening a replay window**.

### 12.1. TTL Formula Based on Remaining Lifetime

A policy can calculate:

\[
\text{remaining} = (t_{\text{signed}}+300)-t_{\text{server}}
\]

\[
\text{TTL} = \max(1, \text{remaining}+\text{safetyMargin})
\]

Where `safetyMargin` must reflect **maximum clock skew across verifier nodes, reservation latency, and operational requirements**. A simple example uses a **60-second margin**, yielding a **420-second** TTL in the future-boundary scenario above.

**Note:** 420 seconds does not automatically guarantee safety for every cluster. If a node's clock lags beyond assumptions or the store loses records during failover, tighten policy or fix infrastructure; never raise a number alone and treat the problem as solved.

### 12.2. Java 17: Testable TTL Calculation Using Fixed Time

```java
public final class ReplayTtlPolicyV1 {
    private static final long SAFETY_MARGIN_SECONDS = 60L;

    private ReplayTtlPolicyV1() {}

    public static long ttlSeconds(
            long signedTimestamp, long nowSeconds) {

        long expiry = Math.addExact(
                signedTimestamp,
                TimestampPolicyV1.MAX_PAST_SECONDS);

        long remaining = Math.subtractExact(
                expiry, nowSeconds);

        long withMargin = Math.addExact(
                remaining, SAFETY_MARGIN_SECONDS);

        return Math.max(1L, withMargin);
    }
}
```

**Precondition:** call only after the timestamp passed window validation, keeping `remaining` within expected range; overflow errors must fail closed. In production, TTL must also align across **all verifier nodes**, NTP/clock policies, store expiry semantics, and failover consistency.

JUnit:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ReplayTtlPolicyV1Test {

    @Test
    void futureBoundaryNeedsMoreThanPastWindow() {
        // ts=now+60 -> 360s remaining + 60s margin
        assertEquals(420,
                ReplayTtlPolicyV1.ttlSeconds(1060, 1000));
    }

    @Test
    void nowTimestampAndOldBoundary() {
        assertEquals(360,
                ReplayTtlPolicyV1.ttlSeconds(1000, 1000));

        // ts=now-300 -> 0s remaining + 60s margin
        assertEquals(60,
                ReplayTtlPolicyV1.ttlSeconds(700, 1000));
    }

    @Test
    void expiredTimestampCannotBeMadeValidByTtl() {
        // TTL function does not decide timestamp validity.
        // Verifier must reject via TimestampPolicyV1
        // before reserving nonce.
        assertFalse(TimestampPolicyV1.isWithinWindow(
                "699",
                java.time.Clock.fixed(
                    java.time.Instant.ofEpochSecond(1000L),
                    java.time.ZoneOffset.UTC)));
    }
}
```

### 12.3. Must Test "Nonce Expired While Request Remains Valid"

In integration tests using a **fake clock or a store supporting virtual time**:

1. Set `serverNow=1000`, signed timestamp `1060`.
2. Accept first request and reserve nonce.
3. Advance time to `serverNow=1301`.
4. Verify timestamp **is still valid**.
5. Replay the exact request: **nonce must still be stored**, rejecting the request.
6. Advance past `1360`: timestamp has expired, so request is rejected even if the nonce record was purged.

Never use `Thread.sleep(420_000)` in unit tests to wait out a real TTL. Isolate time logic via `Clock` or test stores with short TTLs and controllable clocks, alongside a small set of end-to-end tests matching production configuration.

## 13. Property-Based and Metamorphic Tests for Timestamps

Testing a table of 11 values does not cover all inputs. For time policies, **mathematical invariants** are very effective.

### 13.1. Equivalence Between Two Ways of Writing the Condition

For timestamp `s` and server time `n`:

\[
n-300 \le s \le n+60
\]

is equivalent to:

\[
s-60 \le n \le s+300
\]

Tests can generate `(s, n)` pairs in a non-overflowing range and compare the outcomes of both expressions **independently**, catching sign-flip or swapped past/future bugs.

### 13.2. Continuity Along Server Clock

For a fixed signed timestamp `s`:

- Before `n=s-60`: too far in the future.
- From `n=s-60` to `n=s+300`: valid in time.
- After `n=s+300`: too old.

A request must never **become valid again** as server time continues advancing, barring a backward clock edit. This detects bugs like `Math.abs(now - signedTimestamp) < maxPast` when the policy intentionally has asymmetric bounds.

### 13.3. Fixed-Seed Randomized Tests

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Random;
import org.junit.jupiter.api.Test;

class TimestampPropertyTest {
    @Test
    void acceptanceMatchesWindowForRandomOffsets() {
        Random random = new Random(20261128L);

        long now = 1795856400L;
        Clock fixed = Clock.fixed(
                Instant.ofEpochSecond(now), ZoneOffset.UTC);

        for (int i = 0; i < 10_000; i++) {
            // Test values inside and outside ±1000s bounds.
            long offset = random.nextInt(2001) - 1000;
            long signed = now + offset;

            boolean expected =
                    offset >= -300 && offset <= 60;

            assertEquals(expected,
                    TimestampPolicyV1.isWithinWindow(
                            Long.toString(signed), fixed),
                    "Offset=" + offset);
        }
    }
}
```

This property does not replace exact boundary tests. If random sampling misses `-300` or `+60`, an off-by-one bug could slip past.

### 13.4. Bounded Malformed Timestamp Fuzzing

Generate inputs including:

- ASCII digits mixed with letters, `+`/`-` signs, tabs, CR/LF, Unicode digits.
- Strings thousands of characters long; empty/null.
- Leading zeros; digit-like characters outside ASCII `0-9`.
- Values near `Long.MAX_VALUE` or out of numeric range.
- Folded or duplicate headers at the HTTP adapter.

Acceptance criteria: malformed inputs are rejected **quickly, with bounded resource usage**, without throwing unhandled exceptions that crash the handler or fall into a **fail-open** branch.

## 14. Integration Tests Across HTTP Client, Proxy, and Gateway

In HMAC request authentication, the timestamp is a **signed header**. Network layers can modify header values, normalize method/path/query, or re-serialize bodies in ways that break HMAC even when the timestamp lies inside the window.

```mermaid
sequenceDiagram
    participant C as Sender
    participant G as Gateway/Proxy
    participant V as HMAC verifier
    participant R as Replay store
    participant B as Business
    C->>C: Get Unix seconds T and nonce N
    C->>C: Canonicalize request, sign HMAC over T and N
    C->>G: HTTP request + X-Timestamp + X-Nonce + signature
    G->>V: Forward request through proxy/rewrite rules
    V->>V: Parse format, check window
    V->>V: Build canonical bytes and compare HMAC
    alt Invalid HMAC or timestamp error
        V-->>C: Reject
    else Valid HMAC
        V->>R: Atomic reserve nonce by principal
        alt Nonce exists or store error
            R-->>V: Reject
            V-->>C: Replay/store error
        else Fresh nonce
            V->>B: Authenticated principal + request
            B->>B: Authorization and idempotency
        end
    end
```

**Scenarios to simulate:**

| Infrastructure behavior | What must be tested? |
| --- | --- |
| Gateway **keeps** `X-Timestamp` yet rewrites path | HMAC must detect altered canonical URI |
| Proxy replaces timestamp with arrival time | Old signature must fail; never "refresh" timestamp |
| Duplicate timestamp headers with two values | Reject before a parser picks first/last |
| HTTP/2 to HTTP/1.1 | Preserve method semantics, public URI, and signed metadata |
| Gateway/worker queue delay exceeds 300s | Request expires; never bypass window |
| Gateway verifies and backend also verifies against same nonce store | Avoid treating internal forwarded request as a self-replay |
| Two nodes have skewed clocks | Same request evaluated differently; must monitor clocks |
| Gateway changes JSON body, encoding, or signed Content-Type | HMAC must mismatch |
| Client self-sends `X-Original-Timestamp` / `X-Original-URI` | Never treat untrusted metadata as proof of original data |
| Valid timestamp yet nonce store down | Fail closed; do not run business logic |

### 14.1. Choosing Where to Check Timestamps and Record Nonces

**Option A — verify HMAC at the gateway** before rewrites: the gateway checks timestamp and reserves the nonce, then passes the authenticated principal over a **trusted internal channel**. The backend never accepts Internet-declared principal headers.

**Option B — verify at the backend**: the gateway must preserve public original request components or pass tamper-proof metadata. The backend must compute HMAC over the **exact values the client actually signed**, never an arbitrarily decoded/rewritten URI.

A system performing **two verifications** needs two replay scopes or a protected mechanism transferring the authentication decision. If the gateway reserves the nonce and the backend tries to reserve with the same replay key, the backend will reject **the valid request itself**.

### 14.2. CORS Preflight Is Not a Signed Business Request

For browser APIs, CORS preflight `OPTIONS` requests may be sent **without business signature headers**. Do not let HMAC middleware enforce `X-Timestamp` on every preflight prior to CORS policy and conclude the client is attacking.

Tests must distinguish **preflight** from **actual HMAC-signed business POST/GET** requests. CORS is a browser policy, **not a substitute for HMAC authentication**.

## 15. Retries, Queueing, and Timestamps Close to Send Time

Timestamps should be generated **close to signing and sending the request**, not when creating business intent or enqueuing a job.

```text
10:00:00  Create payment intent O-42
10:00:01  Enqueue job
10:15:00  Worker pops job
10:15:01  Generate timestamp T, nonce N, and signature S
10:15:02  Send HTTP request
```

If the timestamp were created at 10:00 yet sent at 10:15, a 300-second window would reject it. Integration tests should simulate long delays between **enqueue** and **send** without waiting 15 real minutes.

### 15.1. How to Retry After Timeout?

A request accepted by the verifier can succeed at the backend while the response is lost. If the client resends the **exact signed request**, the timestamp may still be valid yet the nonce is already reserved, so anti-replay rejects it.

A proper retry needs:

- **New timestamp** for the current send attempt.
- **New nonce**, generated via CSPRNG.
- **New signature**, since signed timestamp/nonce changed.
- **Same idempotency key** for the same payment intent.
- Body and semantic fields matching the idempotency contract.

If `Idempotency-Key` affects business outcomes, it must be **bound in the signing contract** or protected equivalently; never let an attacker change the key post-signing to alter the request's purpose.

### 15.2. A Signed Request Waiting Long on the Network After Signing

If the signer computes MAC and then holds the request in memory for minutes before the socket writes it, the timestamp can likewise expire. Never "patch" `X-Timestamp` alone post-signing; **rebuild the canonical request and re-sign** with the fresh value, preserving the exact body bytes sent on the wire.

## 16. Key Rotation, Signed Headers, and Authorization in Tests

Passing timestamp validation does not mean the request may proceed. Integration tests must cover **key lifecycle** and access permissions.

### 16.1. Key Rotation

Suppose `client-42` rotates from `key-A` to `key-B`:

- Requests with a fresh timestamp yet a **revoked key** must be rejected.
- Requests changing `X-Key-Id` while keeping old HMAC must fail because secret and signed metadata mismatch.
- While two keys remain valid during overlap, the resolver selects the exact secret for **client/key ID**, never falling back to revoked secrets.
- A client-signed timestamp **must never revive an old key** once server policy revokes it.
- Nonce replay keyed by **authenticated principal** must span key rotation without permitting reuse of the same nonce.

### 16.2. Authentication Is Not Authorization

A client can validly sign a request for:

```http
POST /v1/payments?merchantId=m-99 HTTP/1.1
X-Timestamp: 1795856400
X-Nonce: <fresh-nonce>
X-Signature: <valid-signature>
```

If the principal is authorized only for `merchantId=m-42`, the server must still reject at **authorization** even though timestamp, HMAC, and nonce all pass. Tests should verify both the **error status** and **zero business side effects**.

### 16.3. Duplicate Headers and Altered Request Content

Signed headers such as `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce` must be validated as **single-valued**. Never allow one layer to read the first timestamp while another reads the second. Similarly, duplicate query params or path percent-encoding can make verifier and router interpret requests differently; **end-to-end** timestamp tests must ensure the canonical request matches the request actually processed.

## 17. Comprehensive CI Test Matrix

The table below serves as a risk-based checklist for building test suites.

| ID | Input or scenario | Expected |
| --- | --- | --- |
| T01 | Canonical decimal timestamp | Valid syntax |
| T02 | Leading zero | Reject |
| T03 | `+`, `-`, fractional part | Reject |
| T04 | Milliseconds instead of seconds | Reject |
| T05 | Missing/empty header | Reject |
| T06 | Duplicate header (differing case) | Reject at HTTP adapter |
| T07 | Overly long string/overflow | Reject without abnormal load |
| T08 | `now-300` | Passes time window |
| T09 | `now-301` | Reject |
| T10 | `now+60` | Passes time window |
| T11 | `now+61` | Reject |
| T12 | Timestamp equals now | Passes time window |
| T13 | Alter timestamp keeping old signature | HMAC mismatch |
| T14 | Both golden HMAC vectors from Section 9 | Exact match with independently computed signatures |
| T15 | Body altered while timestamp preserved | HMAC mismatch if body hash signed |
| T16 | Signed method/path/query/header altered | HMAC mismatch |
| T17 | Valid signed timestamp yet used nonce | Reject replay |
| T18 | Nonce altered keeping old HMAC | HMAC mismatch |
| T19 | Wrong HMAC and fresh nonce | Do not reserve nonce |
| T20 | Two nodes receive same nonce concurrently | At most one reservation succeeds |
| T21 | 300s nonce TTL with future-bound timestamp | Test detects replay gap and rejects misconfiguration |
| T22 | Sufficient TTL + inter-node clock offset | Nonce persists until no node accepts timestamp |
| T23 | Revoked key, timestamp still fresh | Reject |
| T24 | Secret changes during key rotation | HMAC differs, timestamp format unchanged |
| T25 | Retry with new timestamp/nonce/signature | Passes anti-replay if valid; idempotency blocks duplicate business effect |
| T26 | Verbatim replay from network capture | Timestamp may pass; nonce store must reject |
| T27 | Proxy rewrites URI or body post-signing | Do not accept invalid MAC |
| T28 | Gateway alters `X-Timestamp` | Do not accept old signature |
| T29 | Clock skewed ±120 seconds | Verify past/future handling |
| T30 | Clock stepped backward or jumped forward | Never silently bypass window/nonce |
| T31 | Replay store timeout, eviction, or failover | Fail closed per policy; block repeats |
| T32 | Valid HMAC/time/nonce yet unauthorized merchant | Authorization rejects |
| T33 | Static timestamp tests run in another year | Tests stay stable thanks to `Clock.fixed` |
| T34 | CORS preflight without business HMAC | Handled per CORS policy; not treated as signed POST |
| T35 | Error responses leak no key/HMAC oracle | Keep public error detail minimal |

**Recommended CI tiers:** run syntax/window and golden-vector tests on every commit; run proxy-traversal tests when updating HTTP clients, Spring/Servlets, gateways, or route configs; run replay concurrency, failover, key rotation, and authorization regressions whenever modifying security components or state stores.

## 18. Diagnosing Test Failures and Common Design Mistakes

When a request is rejected, do not immediately assume **the timestamp is wrong**. HMAC failures have many distinct causes.

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Brand-new request already expired | Client uses milliseconds, slow clock, queue delay | Check unit, `Instant.getEpochSecond`, network latency |
| Fails on only one API node | Divergent clocks or policies | Monitor offsets and config cluster-wide |
| Boundary test passes intermittently | Using real `Instant.now()` in unit tests | Inject `Clock.fixed` |
| Invalid HMAC despite fresh timestamp | Timestamp unsigned, canonical mismatch, wrong key | Compare canonical bytes and golden vectors |
| Changing timestamp still passes signature | Timestamp omitted from signed input | Add HMAC-binding test |
| Valid timestamp yet replay still executes | Missing or non-atomic nonce store | Atomic insert-if-absent, check TTL and consistency |
| Nonce expires before window ends | TTL ignored future skew | Derive TTL from signed timestamp expiration |
| Timestamp differs between gateway and backend | Middleware rewrote header, duplicate headers | Lock verification point, reject duplicates |
| Timezone-dependent test failures | Local time string used instead of Unix seconds | Use `Instant` and UTC |
| Retry creates duplicate payment | Fresh nonce without idempotency | Maintain idempotency key and DB constraints |
| Revoked old key still passes | Resolver wrongly relied on signed timestamp | Enforce key policy at server verify time |
| Valid HMAC yet returns `403` | Client lacks merchant/tenant permission | Check authorization post-authentication |
| Replay store timeout ignored | Fail-open exception handling | Fail closed, measure availability |
| Timestamp parsed with multiple formats | Fallback unit guessing | Pin versioned contract |
| Valid request expires due to slow proxy | Timeouts/queues exceed policy | Sign close to send time, reduce delays, never patch signatures |

### 18.1. Logging/Observability Without Leaking Sensitive Data

In **test environments**, hex dumps of canonical bytes with test data may be logged to compare sender/verifier. In **production**, never log shared secrets, full signatures, sensitive payloads, or entire still-valid HTTP requests, as those could be used to replay before expiration.

Useful **metrics** to track:

- Rejection counts for `timestamp_bad_format`, `timestamp_expired`, or `timestamp_too_far_future`.
- Histogram of difference between server time and signed timestamp by client/region, respecting privacy.
- Clock offsets across nodes and NTP sync health.
- Rates of `bad_mac`, `replay_rejected`, `nonce_store_error`, `key_revoked`, and `authorization_denied`.
- Latency at gateway, verifier, and queues.

HTTP responses may use coarser codes than internal metrics to prevent creating an **oracle** revealing client/key/secret state. Specific status codes depend on the API contract; **never** treat all timestamp, HMAC, and authorization errors as the same root cause.

## 19. Practice Exercise: Writing a Complete Timestamp Test Suite

A payment API `POST /v1/payments` uses HMAC-SHA-256, `X-Timestamp` in Unix seconds, `X-Nonce` in 128-bit Base64URL, a **300s past / 60s future** window, and a shared replay store.

**Tasks:**

1. Write 8 distinct parsing tests for header `X-Timestamp`. Why must `01795856400` be rejected even though it parses numerically?
2. Given server time `1795856400`, determine outcomes for `1795856099`, `1795856100`, `1795856460`, and `1795856461`.
3. Hold signed timestamp `1795856400` constant and move server clock to `1795856339`, `1795856340`, `1795856700`, and `1795856701`. Spot the mistake if past/future bounds are swapped.
4. Create `Clock.fixed(...)` to test positive/negative cases without waiting for real time.
5. Verify the test vector with timestamp `1795856400`. When incrementing timestamp by one second only, what is the expected Base64 HMAC?
6. At which step must a request whose `X-Timestamp` was altered post-signing with unchanged signature be rejected?
7. A request with an unexpired timestamp and valid HMAC is sent a second time; which layer must block replay?
8. If the nonce store uses an exact 300-second TTL and the signed timestamp is **60 seconds in the future**, does a replay gap exist? Calculate it.
9. Write an integration test with two API nodes receiving the same request concurrently. What condition must be asserted?
10. How can you test detecting **duplicate headers** when a framework only exposes a single header getter?
11. One node's clock runs 120 seconds fast; why can the exact same signed request yield different outcomes across nodes?
12. Client retries payment after a timeout; how should timestamp, nonce, signature, and idempotency key change?
13. Client passes a revoked key ID with a fresh timestamp; why must it not be accepted?
14. A request passes HMAC/timestamp/nonce, yet the client does not own the requested merchant. What must the outcome be?
15. If business logic only needs accurate URL/body, why must timestamp tests still run through proxies/gateways?
16. Which claims can be proven via unit tests, and which strictly require concurrency/integration tests with a real replay store?

### Suggested Answers

1. Contract requires canonical decimal representation; leading zeros can make signing/parsing layers disagree.
2. `6099` rejected, `6100` accepted, `6460` accepted, `6461` rejected by time window.
3. `6339` rejected too far future; `6340` accepted; `6700` accepted; `6701` expired.
4. Use JUnit and `Clock.fixed(Instant.ofEpochSecond(...), UTC)`.
5. `yDUc2xZJMgJ2Gfa0IjTHiw1SFMmL5tMV8YNlPwj6gvk=`; old signature must not be reused.
6. HMAC must mismatch if timestamp is signed; if only the window check catches it, review whether timestamp was omitted from MAC.
7. Atomic nonce replay store after HMAC.
8. Yes. `360s` remains valid from future bound, plus operational margin if needed; a `300s` TTL is insufficient.
9. At most one reservation accepted for the same principal/nonce.
10. Inspect at gateway/HTTP server while raw headers remain accessible; reject ambiguities.
11. Nodes evaluate using different `t_server`, producing different window assessments.
12. **New** timestamp/nonce/signature; **unchanged** and protected idempotency key for the same payment intent.
13. Key resolver must reject revoked keys per policy at verification time.
14. Authorization layer rejects with zero side effects.
15. Proxies can alter signed headers or canonical request components.
16. Unit tests cover parsing/window/HMAC vectors; races, real TTLs, multi-node, and failover require integration/concurrency tests.

## 20. Summary

**Testing timestamps means testing a cross-layer security policy**, not merely checking `Instant.now()` or subtracting two numbers. A proper test suite pins **Unix seconds format**, checks both **past/future bounds**, uses **`Clock.fixed/offset`** for repeatability, and compares **golden HMAC vectors** proving the timestamp is genuinely signed.

Signed timestamps bound request reuse over time; yet an **atomic nonce store** is what blocks replay inside the valid window. TTL must cover the **entire acceptable lifetime of the signed timestamp**, including future skew and inter-node clock drift. Retries require re-signing, key rotation must honor key policy, and proxy traversal must preserve signed canonical components.

Ultimately, a valid timestamp guarantees neither **valid HMAC, fresh nonce, nor resource access permissions**. A system is trustworthy only when unit/golden tests are complemented by **end-to-end proxy, concurrency/replay, failover, key rotation, authorization, and idempotency tests**, with failures handled **fail closed**.
