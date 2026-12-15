# Stale Requests: Checking Timestamps in HMAC HTTP Request Authentication

## 1. What Is a Stale Request and Why Must It Be Rejected?

An HTTP request with a **valid HMAC signature** can be captured and resent minutes, hours, or days later. If the server only verifies the HMAC over method, URI, headers, and body, a request **without a single altered byte** can continue passing signature verification. This is the basis of a **replay attack**: resending a message that was previously valid.

A **stale request** is a request whose signing or issuance time declared by the client lies **before the maximum age limit permitted by the server**. In an HMAC signing contract, the timestamp must be **a component of the signed canonical request**, and the server must check it against a **trusted server-side clock**. If too old, the request is rejected **even when the HMAC is valid**.

The **Stale Requests** lesson belongs to the **Timestamp** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module teaches HTTP request authentication using a **shared secret** and **canonical request** binding method, URI, signed headers, and/or body; verifying signatures, preventing replay via timestamp/nonce, managing key rotation, testing proxies/gateways, and distinguishing **authentication** from **authorization**.

For example, a customer signed a transfer order:

```http
POST /v1/transfers HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: wallet-a-2026-11
X-Signature-Version: hmac-time-v1
X-Timestamp: 2026-11-28T09:40:00Z
X-Nonce: abcdefghijklmnopqrstuvwxABCDEFGH
X-Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Signature: <64 lowercase hex characters>

{"from":"A123","to":"B456","amount":100000}
```

Suppose the **server is at `2026-11-28T10:00:00Z`**, and policy allows requests at most **5 minutes old**. The timestamp above is **20 minutes** old, so it must be rejected. Even though the client genuinely knows the secret and can produce a valid signature for that data, **a signature does not by itself prove the request is fresh**.

Three concepts to distinguish:

| Control | Question it answers | What it does not prove by itself |
| --- | --- | --- |
| **HMAC** | Do these canonical bytes have a valid MAC under the provisioned shared secret? | Whether the request is fresh, the nonce is unused, or the caller is authorized. |
| **Timestamp freshness** | Does the signed time lie within the allowed time window? | Whether the request has already been sent within the window. |
| **Nonce / replay store** | Has the credential and nonce pair been accepted previously? | Whether the caller is authorized to execute the business action. |
| **Authorization and idempotency** | Is the caller permitted, and is the same business command safely deduplicated? | Does not replace HMAC, timestamp, or nonce verification. |

**Initial takeaway:** a request that is both validly HMAC-signed and within the time window can still be a **replay** if the nonce was already used; conversely, a request with a never-before-seen nonce that is too old must still be rejected.

## 2. Timestamp Must Be Inside the Signed Portion

An **insecure** design occurs when the server reads a timestamp from a header yet **does not sign** the timestamp:

```text
Old canonical = METHOD + URI + BODY_DIGEST
Header outside MAC = X-Timestamp: ...
```

Then someone holding an old request and signature can **change only `X-Timestamp` to the current time**, keeping the HMAC of the remaining parts intact. If the server trusts the new timestamp, the "stale request" check is defeated.

A proper contract must bind it as follows:

```text
canonicalBytes = UTF8(
    VERSION + LF + METHOD + LF + TARGET + LF
    + SIGNED_HEADERS_INCLUDING_TIMESTAMP_AND_NONCE + LF
    + BODY_SHA256_HEX
)
signature = HMAC-SHA256(sharedSecret, canonicalBytes)
```

Changing any byte of `X-Timestamp` alters `canonicalBytes` and causes the old HMAC to fail matching. **However**, an **intact** valid request still has a valid MAC when replayed; hence the server must still check **request age** and **used nonces**.

### Do Not Confuse Signing Timestamp with Request Receive Time

- **Client timestamp:** when the client created the request or began signing, carried in a signed header. It is **client-declared data**, yet HMAC-protected against modification after signing.
- **Server now:** time read from the server's trusted UTC clock at verification. This is the **authoritative source** deciding whether a request is too old.
- **HTTP `Date` header:** has its own HTTP semantics; **not automatically an authentication timestamp** unless chosen by the signature contract.
- **Proxy log timestamps:** helpful for diagnostics, yet must not replace the verification clock unless boundaries and trust are explicitly defined.

A valid signature proves the credential signed the timestamp, **not that the client's clock is accurate**. The client could accidentally have the wrong time or intentionally use a future timestamp; the server must enforce its validation policy.

## 3. Defining "Too Old" with an Exact Time Window

The illustrative contract `hmac-time-v1` chooses:

- **MAX_AGE = 300 seconds** (5 minutes): requests cannot be older than this threshold.
- **MAX_FUTURE_SKEW = 30 seconds**: tolerates minor skew when a client clock runs **faster** than the server; rejects timestamps too far in the future.
- **Server uses UTC `Instant`**, independent of the machine's display timezone.

Let `issuedAt` be the client's signed instant and `now` be the server verification instant. A request passes the time check only when:

```text
now - 300 seconds <= issuedAt <= now + 30 seconds
```

Both endpoints **are considered valid** in this profile. Equivalently:

```text
requestAge = now - issuedAt

if requestAge > 300 seconds   => TOO_OLD
if requestAge < -30 seconds   => TOO_FAR_IN_FUTURE
otherwise                    => WITHIN_TIME_WINDOW
```

This is **not** a mandatory rule for all APIs. Some protocols choose a symmetric ±5-minute window; financial systems may set tighter limits and use queue-specific trust boundaries. Pick a policy with **explicit versioning or server config**, accounting for latency, clock drift, and business risk.

### Boundary Examples with a Fixed Clock

Given:

```text
serverNow = 2026-11-28T10:00:00Z
MAX_AGE = 300s
MAX_FUTURE_SKEW = 30s
```

| Signed `X-Timestamp` | Age at server | Result |
| --- | --- | --- |
| `2026-11-28T09:40:00Z` | 20 minutes | **TOO_OLD**, rejected even with valid MAC. |
| `2026-11-28T09:54:59Z` | 5 minutes 1 second | **TOO_OLD**, past threshold by exactly 1 second. |
| `2026-11-28T09:55:00Z` | Exactly 5 minutes | **Pass**, because lower bound is inclusive. |
| `2026-11-28T09:56:00Z` | 4 minutes | **Pass**. |
| `2026-11-28T10:00:00Z` | 0 seconds | **Pass**. |
| `2026-11-28T10:00:30Z` | -30 seconds | **Pass**, at future boundary. |
| `2026-11-28T10:00:31Z` | -31 seconds | **TOO_FAR_IN_FUTURE**, rejected. |
| `2026-11-29T10:00:00Z` | -24 hours | **TOO_FAR_IN_FUTURE**, do not "wait" until valid. |

**Watch comparison operators:** if the policy states *older than 300 seconds is rejected*, tests should use `issuedAt.isBefore(now.minusSeconds(300))`, **not** `!issuedAt.isAfter(...)`. Confusing `<`/`<=` can reject a request at exactly 5 minutes old, creating a boundary bug.

### Header Timestamp Is Untrusted Before HMAC

Checking `X-Timestamp` can be used to **filter out overly old requests before computing the MAC** to save CPU, since the client-sent time is public, caller-controlled data. Even then, logs must never state "authenticated signed request was too old" prior to checking HMAC; it is solely a **declared timestamp failing policy**.

The Java example below deliberately checks **MAC first and then freshness**, clearly demonstrating the case of **valid HMAC yet stale**. Production may order preliminary checks earlier, provided it never skips MAC and never trusts an unverified timestamp for authorization or business decisions.

## 4. Timestamp Format: UTC, Precision, and Canonicalization

To prevent discrepancies across Java, JavaScript, gateways, or other platforms, the signing contract must pick **one exact timestamp representation**. This lesson's profile uses **ISO-8601 UTC at second precision**, e.g.:

```text
2026-11-28T09:56:00Z
```

Published syntax constraints:

```text
YYYY-MM-DDTHH:mm:ssZ
```

- Uppercase `T` separator between date and time, uppercase UTC suffix `Z`.
- **No milliseconds, microseconds, or nanoseconds**, no fractional seconds.
- No spaces, timezone names, `+07:00`, `+00:00`, or lowercase `z` in this profile; those forms may represent the same physical instant, yet are **not the signed canonical representation**.
- Date/time must exist on the real calendar; `2026-02-30T09:56:00Z` is rejected.
- Validate **both syntax and time value**, not merely regex.

In Java 17:

```java
import java.time.Instant;
import java.time.format.DateTimeParseException;

static Instant parseTimestampStrict(String input) {
    if (input == null || !input.matches(
            "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
            + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
        throw new IllegalArgumentException("Bad timestamp format");
    }
    try {
        Instant result = Instant.parse(input);
        if (result.getNano() != 0
                || !result.toString().equals(input)) {
            throw new IllegalArgumentException("Not canonical UTC");
        }
        return result;
    } catch (DateTimeParseException invalid) {
        throw new IllegalArgumentException("Invalid instant", invalid);
    }
}
```

`Instant.parse` converts the string into an **absolute instant**, ignoring the machine's default timezone. Comparing via `Instant` and `Duration` avoids millisecond subtraction bugs or ambiguous timezone-less `LocalDateTime` handling.

### Common Format Pitfalls

| Value | Issue | Policy of `hmac-time-v1` |
| --- | --- | --- |
| `2026-11-28T09:56:00Z` | Canonical representation to seconds. | Accepted if inside window. |
| `2026-11-28T09:56:00.000Z` | Has fractional seconds despite same instant. | Rejected as non-canonical representation. |
| `2026-11-28T16:56:00+07:00` | Same instant as 09:56Z yet uses offset. | Rejected in example profile; client must emit UTC `Z`. |
| `2026-11-28 09:56:00` | Missing `T` and timezone. | Rejected. |
| `2026-11-28T09:56:60Z` | Leap second or syntax outside canonical contract. | Rejected if parse/round-trip differs from specified form. |
| `1764323760` | Epoch seconds of another instant, wrong format. | Rejected since profile does not use numeric epochs. |
| `1764323760000` | Looks like epoch milliseconds; ambiguous unit if unspecified. | Rejected since profile does not use epoch millis. |
| `null` or missing header | No actual timestamp. | Rejected; never default to `Instant.now()`. |

If another API picks **epoch seconds** instead of UTC strings, it must explicitly specify **seconds vs. milliseconds**, 64-bit integer, canonical decimal format (no `+` sign, zero padding, scientific notation), overflow behavior, and signing contract version. Confusing **10-digit seconds** with **13-digit milliseconds** makes requests appear ancient or far in the future. Never "guess units" from input length when verifying.

### Java `Clock`: Why Use `Clock`?

```java
Clock productionClock = Clock.systemUTC();
Instant now = productionClock.instant();
```

Rather than scattering `Instant.now()` calls within one verification, **capture a single `now`** to evaluate both past and future bounds. A request arriving right on a boundary should never be compared against two different instants in one verification pass.

For exact testing:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-11-28T10:00:00Z"),
        java.time.ZoneOffset.UTC);
```

`Clock.fixed` enables boundary tests without `Thread.sleep`. Production system clocks should have monitored time synchronization (e.g., operational NTP), drift alerts, and avoid manual clock edits. `System.nanoTime()` is a monotonic clock suited for internal durations, **not a UTC timestamp to transmit in requests**.

## 5. Contract `HMAC-TIME-V1`: Timestamp Is a Mandatory Signed Header

To connect "too old" detection to realistic HTTP HMAC authentication, we use **`hmac-time-v1`**, a **custom pedagogical** signature profile, not an existing HTTP standard.

Sample request:

```http
POST /v1/transfers HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: wallet-a-2026-11
X-Signature-Version: hmac-time-v1
X-Timestamp: 2026-11-28T09:56:00Z
X-Nonce: abcdefghijklmnopqrstuvwxABCDEFGH
X-Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Signature: <64 lowercase hex characters>

{"from":"A123","to":"B456","amount":100000}
```

**Signing and verification rules**:

1. **Method/target:** `POST` and raw request target `/v1/transfers`. Do not alter path/query before or after verification.
2. **Audience:** `https://api.example.test`, derived from trusted routing/ingress, bound to credential and route; never trust only client-declared `Host` or `X-Forwarded-Host`.
3. **Content-Type:** single `application/json` header, UTF-8 JSON body, and profile disallows `Content-Encoding`; server hashes **body bytes after stripping HTTP transfer framing yet before the JSON parser**.
4. **Single-valued headers:** `Content-Type`, `X-Key-Id`, `X-Signature-Version`, `X-Timestamp`, `X-Nonce`, `X-Idempotency-Key`, and `X-Signature` must each have **exactly one field line** by case-insensitive name. Missing, duplicate, or invalid-grammar values are rejected.
5. **Key ID/version:** `X-Key-Id` is an identifier; server retrieves the actual secret from credential store; `hmac-time-v1` maps rigidly to `HmacSHA256` and this canonical schema.
6. **Timestamp:** UTC `YYYY-MM-DDTHH:mm:ssZ`, between `now - 300s` and `now + 30s`, inclusive at both ends.
7. **Nonce:** unpadded Base64URL of 24 random bytes (32 characters), signed and atomically claimed on a shared store **after MAC succeeds and time window passes**.
8. **Idempotency key:** business operation identifier (e.g., lowercase UUID); included in canonical to prevent tampering. It **does not replace the nonce**; the business-layer idempotency store must validate matching operation/payload and avoid executing transactions twice.
9. **MAC:** full **32-byte** `HmacSHA256`, represented as **64 lowercase hex characters**. `X-Signature` is the output so it is excluded from the canonical message.
10. **Byte representation:** lines joined by LF (`0A`), entire canonical message UTF-8 encoded, **no trailing LF**. Header names are lowercase; values validated per schema.

Illustrative canonical message:

```text
HMAC-TIME-V1
POST
https://api.example.test
/v1/transfers
content-type:application/json
x-idempotency-key:550e8400-e29b-41d4-a716-446655440000
x-key-id:wallet-a-2026-11
x-signature-version:hmac-time-v1
x-timestamp:2026-11-28T09:56:00Z
x-nonce:abcdefghijklmnopqrstuvwxABCDEFGH
<64 lowercase hex characters of SHA-256(bodyBytes)>
```

**The last line is a placeholder** for actual `SHA-256(bodyBytes)`; do not sign `<` or `>` characters. Canonical bytes are built on both sides in exact line order; `X-Signature` is omitted from canonical to avoid self-referential loops.

```text
bodyDigestHex  = lowercaseHex(SHA-256(bodyBytes))
canonicalBytes = UTF8(canonicalMessage)
macBytes       = HMAC-SHA256(sharedSecretBytes, canonicalBytes)
signatureHex   = lowercaseHex(macBytes)
```

### Why Sign `X-Idempotency-Key` If `X-Nonce` Is Already Signed?

`X-Nonce` blocks replaying the **exact same signed request** within the time window: once claimed, the second request is rejected. Meanwhile, `X-Idempotency-Key` helps the business layer recognize the **same transfer command** if the client must **retry with a new timestamp/nonce and new MAC** after a timeout. When a retry is re-signed, the new nonce cannot tell whether it is an old or new transfer command; the idempotency key enables saving and returning the prior outcome instead of transferring funds twice.

Idempotency requires an appropriate **store/transaction boundary**, verifying the same key is never reused with a different payload and persisting processing state/results. Putting an idempotency key into HMAC alone **does not implement idempotency logic**.

## 6. Java 17+: Verifying HMAC Before Classifying a Request as Stale

The following example is a **standalone Java 17** class demonstrating:

- Collecting individual HTTP field lines to reject **missing, duplicate-named, or malformed signed headers**.
- Defining `hmac-time-v1` and signed fields under a **fixed contract**.
- Building canonical UTF-8 bytes from the received body and field lines; computing `HmacSHA256` via `Mac.init(SecretKeySpec)`.
- Comparing full MACs with `MessageDigest.isEqual`, never comparing signature strings with `String.equals`.
- Parsing UTC timestamps, marking **`issuedAt` before `now-300s`** as stale, and **after `now+30s`** as too far in the future.
- Claiming the nonce only after **valid MAC and valid time**. The server must still enforce authorization and business idempotency separately.
- Using `Clock.fixed` to test time boundaries without sleeping or depending on wall-clock time.

**Important assumptions:** The HTTP adapter must preserve the raw target, field lines prior to gateway merging, body bytes after stripping HTTP transfer framing, disallow `Content-Encoding`, and verify HTTP framing/authority before invoking the verifier. The sample targets a single endpoint without a real HTTP server. `NonceStore` in `main` uses in-memory storage in **one JVM without TTL**; it is purely a mock to observe replay, **not for production use**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class StaleHmacRequestDemo {
    private static final String VERSION = "hmac-time-v1";
    private static final String ORIGIN = "https://api.example.test";
    private static final String TARGET = "/v1/transfers";
    private static final String IDEMPOTENCY_KEY =
            "550e8400-e29b-41d4-a716-446655440000";
    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration FUTURE_SKEW = Duration.ofSeconds(30);
    private static final Duration NONCE_TTL = Duration.ofMinutes(6);
    private static final HexFormat HEX = HexFormat.of();
    private static final Set<String> SIGNED_FIELDS = Set.of(
            "content-type", "x-idempotency-key", "x-key-id",
            "x-signature-version", "x-timestamp", "x-nonce");
    private static final Set<String> ALL_FIELDS = Set.of(
            "content-type", "x-idempotency-key", "x-key-id",
            "x-signature-version", "x-timestamp", "x-nonce",
            "x-signature");

    public record FieldLine(String name, String value) {}

    public record Request(
            String method, String rawTarget, String trustedOrigin,
            List<FieldLine> headers, byte[] body) {
        public Request {
            headers = headers == null ? null : List.copyOf(headers);
            body = body == null ? null : body.clone();
        }
        @Override
        public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record Credential(
            String keyId, byte[] secret, boolean active,
            String audience, Set<String> allowedVersions,
            Set<String> allowedTargets) {
        public Credential {
            secret = secret == null ? null : secret.clone();
        }
        @Override
        public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    public interface CredentialStore {
        Credential find(String keyId);
    }

    public interface NonceStore {
        // Production must be atomic insert-if-absent with TTL in a shared store.
        boolean claim(String keyId, String nonce, Duration ttl);
    }

    // Measure age against server UTC clock; both boundaries inclusive.
    public static boolean withinWindow(Instant issuedAt, Instant now) {
        return !issuedAt.isBefore(now.minus(MAX_AGE))
                && !issuedAt.isAfter(now.plus(FUTURE_SKEW));
    }

    // Not just regex: must parse real calendar date-time and canonical round-trip.
    private static Instant parseTimestamp(String text) {
        if (text == null || !text.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad timestamp syntax");
        }
        try {
            Instant value = Instant.parse(text);
            if (value.getNano() != 0
                    || !text.equals(value.toString())) {
                throw new IllegalArgumentException("Not canonical UTC");
            }
            return value;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException("Invalid timestamp", invalid);
        }
    }

    private static String trimOws(String value) {
        int start = 0, end = value.length();
        while (start < end
                && (value.charAt(start) == ' '
                    || value.charAt(start) == '\t')) start++;
        while (end > start
                && (value.charAt(end - 1) == ' '
                    || value.charAt(end - 1) == '\t')) end--;
        return value.substring(start, end);
    }

    private static Map<String, String> readFields(
            List<FieldLine> lines, boolean requireSignature) {
        if (lines == null) {
            throw new IllegalArgumentException("Headers unavailable");
        }
        Set<String> required =
                requireSignature ? ALL_FIELDS : SIGNED_FIELDS;
        Map<String, String> found = new HashMap<>();
        for (FieldLine h : lines) {
            if (h == null || h.name() == null
                    || !h.name().matches("[A-Za-z0-9-]{1,128}")
                    || h.value() == null) {
                throw new IllegalArgumentException("Malformed field");
            }
            String name = h.name().toLowerCase(Locale.ROOT);
            if ("content-encoding".equals(name)) {
                throw new IllegalArgumentException("Unsupported encoding");
            }
            // Example signed fields allow only safe ASCII;
            // edge HTAB is trimmed yet internal HTAB is rejected.
            String value = trimOws(h.value());
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x20 || c > 0x7E) {
                    throw new IllegalArgumentException("Unsafe field value");
                }
            }
            if (ALL_FIELDS.contains(name)) {
                if (found.putIfAbsent(name, value) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate signed header: " + name);
                }
            }
        }
        if (!found.keySet().equals(required)) {
            throw new IllegalArgumentException(
                    "Required field missing or unexpected signature");
        }
        return Map.copyOf(found);
    }

    private static boolean nonceLooksCanonical(String nonce) {
        if (!nonce.matches("[A-Za-z0-9_-]{32}")) return false;
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(nonce);
            return bytes.length == 24
                    && nonce.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(bytes));
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    private static boolean validFields(Map<String, String> fields) {
        return "application/json".equals(fields.get("content-type"))
                && fields.get("x-idempotency-key").matches(
                    "[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
                && fields.get("x-key-id").matches(
                    "[A-Za-z0-9._-]{1,128}")
                && VERSION.equals(fields.get("x-signature-version"))
                && nonceLooksCanonical(fields.get("x-nonce"));
    }

    private static byte[] canonicalBytes(
            Request r, Map<String, String> fields)
            throws GeneralSecurityException {
        String digestHex = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));
        String canonical = String.join("\n",
                "HMAC-TIME-V1",
                r.method(),
                ORIGIN,
                r.rawTarget(),
                "content-type:" + fields.get("content-type"),
                "x-idempotency-key:"
                        + fields.get("x-idempotency-key"),
                "x-key-id:" + fields.get("x-key-id"),
                "x-signature-version:"
                        + fields.get("x-signature-version"),
                "x-timestamp:" + fields.get("x-timestamp"),
                "x-nonce:" + fields.get("x-nonce"),
                digestHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    // Must be called only once HTTP adapter built a contract-valid request snapshot.
    public static boolean verify(
            Request r, CredentialStore credentials,
            NonceStore nonceStore, Clock clock)
            throws GeneralSecurityException {
        if (r == null || credentials == null || nonceStore == null
                || clock == null || r.method() == null
                || r.rawTarget() == null || r.trustedOrigin() == null
                || r.headers() == null || r.body() == null) return false;

        if (!"POST".equals(r.method())
                || !TARGET.equals(r.rawTarget())
                || !ORIGIN.equals(r.trustedOrigin())
                || r.body().length == 0
                || r.body().length > 1_048_576) return false;

        Map<String, String> fields;
        Instant issuedAt;
        try {
            fields = readFields(r.headers(), true);
            if (!validFields(fields)
                    || !fields.get("x-signature")
                            .matches("[0-9a-f]{64}")) {
                return false;
            }
            issuedAt = parseTimestamp(fields.get("x-timestamp"));
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        String keyId = fields.get("x-key-id");
        Credential key = credentials.find(keyId);
        if (key == null || !key.active()
                || !keyId.equals(key.keyId())
                || !ORIGIN.equals(key.audience())
                || key.allowedVersions() == null
                || !key.allowedVersions().contains(VERSION)
                || key.allowedTargets() == null
                || !key.allowedTargets().contains(TARGET)) {
            return false;
        }
        byte[] secret = key.secret();
        if (secret == null || secret.length < 32) return false;

        byte[] expected = hmac(secret, canonicalBytes(r, fields));
        byte[] received = HEX.parseHex(fields.get("x-signature"));
        if (expected.length != 32 || received.length != 32
                || !MessageDigest.isEqual(expected, received)) {
            return false;
        }

        // Timestamp is MAC-authenticated; use a single UTC now.
        Instant now = clock.instant();
        if (!withinWindow(issuedAt, now)) {
            return false; // MAC may be valid yet request is stale.
        }

        // Never claim nonces for stale requests or invalid MACs.
        return nonceStore.claim(
                keyId, fields.get("x-nonce"), NONCE_TTL);
        // After true: authorization + business idempotency store still required.
    }

    private static Request signAt(
            String timestamp, byte[] secret, SecureRandom random)
            throws GeneralSecurityException {
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);

        byte[] body = (
                "{\"from\":\"A123\",\"to\":\"B456\",\"amount\":100000}")
                .getBytes(StandardCharsets.UTF_8);
        List<FieldLine> lines = new ArrayList<>(List.of(
                new FieldLine("Content-Type", "application/json"),
                new FieldLine("X-Idempotency-Key", IDEMPOTENCY_KEY),
                new FieldLine("X-Key-Id", "wallet-a-2026-11"),
                new FieldLine("X-Signature-Version", VERSION),
                new FieldLine("X-Timestamp", timestamp),
                new FieldLine("X-Nonce", nonce)));
        Request draft = new Request("POST", TARGET, ORIGIN, lines, body);
        Map<String, String> fields = readFields(lines, false);
        if (!validFields(fields)) {
            throw new IllegalArgumentException("Invalid signer fields");
        }
        String signatureHex = HEX.formatHex(
                hmac(secret, canonicalBytes(draft, fields)));
        lines.add(new FieldLine("X-Signature", signatureHex));
        return new Request("POST", TARGET, ORIGIN, lines, body);
    }

    // Alter timestamp while keeping old signature to test integrity.
    private static Request tamperTimestamp(
            Request r, String substitutedTime) {
        List<FieldLine> changed = new ArrayList<>();
        for (FieldLine line : r.headers()) {
            if ("x-timestamp".equalsIgnoreCase(line.name())) {
                changed.add(new FieldLine(line.name(), substitutedTime));
            } else {
                changed.add(line);
            }
        }
        return new Request(r.method(), r.rawTarget(),
                r.trustedOrigin(), changed, r.body());
    }

    private static void check(
            String caseName, boolean actual, boolean expected) {
        if (actual != expected) {
            throw new AssertionError(
                    caseName + " expected " + expected + " got " + actual);
        }
        System.out.println(caseName + ": " + actual);
    }

    public static void main(String[] args) throws Exception {
        // Random test secret, never emit to logs.
        SecureRandom random = new SecureRandom();
        byte[] secret = new byte[32];
        random.nextBytes(secret);
        Credential key = new Credential(
                "wallet-a-2026-11", secret, true, ORIGIN,
                Set.of(VERSION), Set.of(TARGET));
        CredentialStore credentials = id ->
                key.keyId().equals(id) ? key : null;

        // In-memory mock runs in a single JVM without TTL;
        // production strictly requires a shared atomic store.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (keyId, nonce, ttl) ->
                seen.add(keyId + ":" + nonce);

        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-11-28T10:00:00Z"),
                ZoneOffset.UTC);

        Request tooOld = signAt(
                "2026-11-28T09:54:59Z", secret, random);
        Request oldBoundary = signAt(
                "2026-11-28T09:55:00Z", secret, random);
        Request fresh = signAt(
                "2026-11-28T09:56:00Z", secret, random);
        Request futureBoundary = signAt(
                "2026-11-28T10:00:30Z", secret, random);
        Request tooFarFuture = signAt(
                "2026-11-28T10:00:31Z", secret, random);

        check("301 seconds old",
                verify(tooOld, credentials, nonces, fixedClock),
                false);
        check("300 seconds old (inclusive)",
                verify(oldBoundary, credentials, nonces, fixedClock),
                true);
        check("240 seconds old",
                verify(fresh, credentials, nonces, fixedClock),
                true);
        check("30 seconds future (inclusive)",
                verify(futureBoundary, credentials, nonces, fixedClock),
                true);
        check("31 seconds future",
                verify(tooFarFuture, credentials, nonces, fixedClock),
                false);

        // Same request, same nonce: signature still valid,
        // yet replay protection must reject.
        check("replay signed request",
                verify(fresh, credentials, nonces, fixedClock),
                false);

        // Alter stale request timestamp to look fresh;
        // timestamp is in canonical so old HMAC fails to match.
        Request forged = tamperTimestamp(
                tooOld, "2026-11-28T10:00:00Z");
        check("changed timestamp without resigning",
                verify(forged, credentials, nonces, fixedClock),
                false);
    }
}
```

### Why Does the Code Check MAC Before Checking Age?

In `verify`, the timestamp is **syntactically parsed** early to catch malformed inputs, while freshness verification runs **after `MessageDigest.isEqual`**. Consequently, a request validly signed by the client 301 seconds ago has an **entirely valid MAC** yet gets rejected at `withinWindow`. That is precisely the **Stale Request** case the lesson highlights.

In production, the server may apply a preliminary time-window check early to defend against DoS, yet must never recognize identity or log "valid signature" prior to computing the MAC. Nor should it return two distinctly detailed public messages like "valid key ID but wrong signature" versus "valid signature but stale timestamp" if they leak credential existence; external responses should follow a uniform authentication policy.

### Why Does the Code Use `Clock.fixed`?

With a live clock, if a test runs near the 5-minute threshold, outcomes could flip mid-test. A `Clock.fixed` allows testing **301 seconds rejected**, **300 seconds accepted**, **30 seconds future accepted**, and **31 seconds future rejected** deterministically. In real deployments, inject `Clock.systemUTC()` instead of a fixed clock; **never leave a fixed clock in production**, because time freezes and breaks freshness checks.

### What the Demo Does Not Replace

- A real credential store must manage key ID, tenant, active/revoked states, and rotation; never use test secrets as issued keys.
- A real nonce store must support **atomic insert-if-absent**, TTL, and cross-instance/region sharing per design.
- HTTP ingress must block duplicate fields, ambiguous framing, HTTP/2 pseudo-header issues, path rewrites, and out-of-contract content transforms.
- Real handlers must enforce **authorization on source/destination accounts**, limits, and **business idempotency** before transferring funds.
- When a backend processes background queues, never treat an HTTP HMAC request that "is no longer fresh" in the queue as automatically exempt from time checks. Verify the request at ingress, then place an **already-authenticated job over a trusted internal channel** into the queue under its own policy.

## 7. How Must Timestamp and Nonce Work Together?

Checking timestamp alone limits **how long replay is possible**, yet **does not prevent replay inside the accepted window**. Suppose the server accepts requests up to 5 minutes old:

```text
09:59:00  Client signs POST transfer, timestamp=09:59:00, nonce=N1.
09:59:01  Server receives 1st attempt: valid HMAC, age=1 second -> valid.
09:59:02  Attacker or client resends exact request with nonce=N1.
09:59:02  HMAC still valid, age=2 seconds -> timestamp still valid.
09:59:02  Nonce store sees N1 was already used -> REJECT.
```

Without a nonce store, the timestamp only caps the duration an attacker can replay the same request. For sensitive operations like funds transfers, order creation, or security configuration changes, that is a significant vulnerability.

### Claim Nonce Atomically and Only After Verification

Nonce storage pattern in principle:

```text
key          = (credentialKeyId, nonce)
operation    = INSERT_IF_ABSENT(key, TTL)
result       = inserted ? ACCEPT_REPLAY_CHECK : REJECT_REPLAY
```

Implement with a shared store supporting **atomic operations**, such as `SET key value NX EX ttl` in an equivalent key-value store. Never do:

```text
if !nonceStore.exists(key):
    nonceStore.put(key, 360s)
    accept()
```

Two nodes running concurrently can both observe `exists=false` and both accept the request before writing the key. Atomic insert-if-absent eliminates this race when all nodes use the **same consistent store**.

The nonce store must never record entries for requests with an **invalid MAC**, **stale timestamp**, revoked key, or wrong route. If an attacker without the secret can claim a nonce simply by sending a header containing it, they can cause **nonce poisoning/denial of service** against legitimate requests.

### TTL Must Cover the Entire Time Replay Could Still Succeed

With the illustrative window:

```text
MAX_AGE         = 300s
MAX_FUTURE_SKEW = 30s
```

A request with a timestamp **30 seconds ahead of the server** can still be accepted for the first time at `t0`. It only becomes stale after:

```text
lastPossibleValidServerTime = signedTimestamp + MAX_AGE
                            = t0 + 30s + 300s
                            = t0 + 330s
```

Therefore, when storing the nonce with a TTL from **first acceptance**, retention must be **at least 330 seconds plus a safety margin**. This lesson chooses **360 seconds (6 minutes)** for illustration, assuming nodes share consistent clock-skew policy, TTL runs from claim time, and the nonce store does not prematurely evict entries.

**Do not apply the formula blindly to every system:** if timestamps are permitted ±5 minutes into the future, requests remain valid longer; across multiple regions with wider drift, design time-windows and retention accordingly. Losing nonce store entries due to failover or eviction can also reopen replay within the time window. For sensitive requests, **fail closed** when the replay store cannot guarantee atomicity/persistence of entries.

### Nonce Does Not Replace Idempotency Keys

A **legitimate retry** after a timeout typically needs a **new** timestamp and nonce, and thus a **new MAC**. If this is still the exact same transfer order, the business layer must know **not to transfer money twice**. A common approach uses a **signed idempotency key** bound to caller and operation content, persisting processing state atomically and returning the appropriate result on retry.

| Scenario | Nonce | Idempotency key | Expected behavior |
| --- | --- | --- | --- |
| First request | N1 | I1 | Verify, claim N1, process command I1 once. |
| Verbatim replay | N1 | I1 | **Reject replay N1**, do not process command. |
| Safe client retry after timeout | N2 | I1 | New MAC valid; business idempotency store recognizes I1 and skips second execution. |
| Client sends new transaction | N3 | I2 | New MAC and new idempotency key; authorization and validation still required. |
| Client reuses I1 for different payload | N4 | I1 | Business layer rejects/conflicts per policy; never silently runs different command. |

## 8. Reasons Valid Requests Get Flagged as Stale

Not every "request too old" error is an attack. Operational causes must be distinguished from replay:

| Cause | Symptom | Proper handling |
| --- | --- | --- |
| **Client clock running slow** | HMAC may be valid yet timestamp precedes 300s threshold. | Synchronize client clock, use UTC; never widen the window arbitrarily. |
| **Server clock running fast** | Many clients report stale simultaneously, inconsistent across nodes. | Monitor clock drift, NTP, and alert per node/region. |
| **Client generated timestamp too early** | Signed request, waited in queue or batch too long before sending. | Generate timestamp and sign **right at actual send time**, or design a separate signed asynchronous envelope. |
| **HTTP retries reuse signature** | Request was already sent or held long; nonce may be stale. | Retry with fresh nonce/timestamp and re-sign; preserve idempotency key. |
| **High network latency / slow proxy** | Request reaches server with age > 300 seconds. | Measure per-hop latency, fix bottlenecks, evaluate max-age policy per threat model. |
| **Seconds/milliseconds unit confusion** | Timestamp turns into 1970 or far future. | One fixed timestamp representation, unit tests; never guess units. |
| **Local timezone confusion** | Instant off by multiple hours. | Use UTC `Instant` and canonical `Z`; never sign timezone-less `LocalDateTime`. |
| **Lost precision / fractional seconds** | MAC mismatch due to differing timestamp strings or parser rejection. | Use exact `YYYY-MM-DDTHH:mm:ssZ`, consistent canonical bytes. |
| **Gateway rewrites timestamp** | Client signs value A, backend sees B. | Never mutate signed timestamps; verify at the right boundary. |
| **NTP step or host clock jump** | Requests suddenly fail as stale/future in batches. | Alert and maintain clock sync; fail closed per policy, never drop freshness checks. |
| **Secret rotated/revoked** | Old request can fail key policy despite still sitting in window. | Separate key errors from time errors in internal metrics; never accept old keys against policy. |

### Queues and Asynchronous Workers

A webhook may be signed by a client at 09:00, pass through a queue, and only be processed by a worker at 09:20. If the worker directly uses the **external HTTP request's** timestamp for freshness at job execution time, it will treat the request as stale. **Never fix this by disabling timestamp checks.**

A cleaner architecture:

```mermaid
sequenceDiagram
    participant C as External client
    participant G as Authenticated ingress
    participant Q as Internal trusted queue
    participant W as Worker

    C->>G: HTTP request + signed timestamp/nonce
    G->>G: Validate canonical HMAC, age, nonce, scope
    alt Stale request / replay
        G-->>C: Reject
    else Accepted
        G->>Q: Verified identity + immutable payload + job metadata
        G-->>C: Accepted / receipt per API contract
        Q->>W: Job carrying internal identity/trust context
        W->>W: Verify job authenticity, authorization, idempotency
    end
```

Here **ingress** verifies HTTP request freshness right when the request arrives. Then the verified data enters a **protected** queue with dedicated internal trust and deduplication for jobs. The worker must never trust a raw `X-Verified-Client` forged by an Internet client, nor skip business authorization.

### Returning Client Errors Without Leaking Information

In real deployments, the server may classify errors internally:

```text
INVALID_TIMESTAMP_SYNTAX
INVALID_MAC
STALE_TIMESTAMP
TIMESTAMP_TOO_FAR_IN_FUTURE
REPLAY_NONCE
KEY_REVOKED
TARGET_OUT_OF_SCOPE
```

Yet public responses should follow an appropriate authentication policy, typically `401 Unauthorized` for missing/wrong/expired credentials; malformed HTTP requests can be blocked with `400 Bad Request` at ingress; valid authentication lacking permissions is typically `403 Forbidden`. Never leak expected MACs, shared secrets, key existence counts, or internal details helping attackers enumerate credentials. If using `401`, align `WWW-Authenticate` policy with the actual deployed scheme/challenge rather than inventing incompatible challenges.

A client **already authorized to sign requests** can be guided by its SDK to sync its UTC clock, generate a fresh timestamp/nonce, and re-sign; yet never write secrets, sensitive canonical bytes, or expected MACs into public logs for debugging.

## 9. Gateways, Key Rotation, and Changes That Invalidate Timestamp Checks

A request often traverses CDNs, load balancers, API gateways, and service meshes before reaching the backend. Signed timestamps can be broken or bypassed if components disagree on the contract:

```text
Client SDK                     API Gateway                 Backend
----------                     -----------                 -------
Serialize body bytes
Create UTC timestamp
Create random nonce
Build canonical request
Sign HMAC
    |                                |                         |
    +--- signed HTTP request ------->|                         |
                                     | validate/normalize?     |
                                     +--- forwarded HTTP ----->|
                                                               |
                                    verify same canonical bytes
                                    check MAC + timestamp age
                                    atomic nonce claim
                                    authorization
```

| Scenario | Risk | Defensive policy |
| --- | --- | --- |
| Gateway rewrites `X-Timestamp` to ingress time. | Original HMAC breaks, or server trusts unsigned "refreshed" time. | Never edit signed timestamps; if transformation is needed, verify at the right boundary and define a new contract. |
| Gateway strips `X-Timestamp` or `X-Nonce`. | Backend lacks data to verify freshness/replay. | Forward per contract, or gateway verifies and passes verified identity over a trusted channel. |
| Gateway adds request receive delay to age and backend adds it again. | Same request rejected inconsistently. | One component owns freshness verification and uses server time at that boundary. |
| CDN/cache serves response before auth. | Requests bypass verifier or cached responses leak across identities. | For private data, never share caches before enforcement; consider `Cache-Control: no-store`. |
| Proxy rewrites path/query or signed headers. | Client and backend canonicals diverge; MAC fails. | Define raw/logical target and verify before rewrite, or use versioned trusted metadata. |
| Gateway decompresses or re-serializes JSON. | Body digest changes; signature mismatch. | Sign/verify identical body snapshot; publish `Content-Encoding` contract. |
| Duplicate `X-Timestamp` with two values. | Filter checks timestamp A, HMAC verifier signs timestamp B. | Reject duplicates **case-insensitively** right at ingress. |
| HTTP/1.1 → HTTP/2 or vice versa. | HTTP target/authority representation changes; inconsistent header normalization. | Test adapters on `:path`, `:authority`, `Host`, and trusted routes; do not rely on hop-by-hop framing. |
| Regions A and B suffer clock drift. | Node A accepts, node B returns TOO_OLD or FUTURE. | Sync UTC clocks, alert on drift, enforce consistent window configs. |
| Regions A and B run uncoordinated independent nonce stores. | Replay can succeed in the other region. | Use a replay store scoped consistently with routing/credential policies, or safely pin traffic partitions. |

### Verify at Gateway or Backend?

**Gateway verifies before rewrite:** gateway sees the raw request and can check timestamp/nonce at ingress. Upon success, gateway forwards **verified identity, route, and body snapshot** over TLS/mTLS or equivalent trusted channel to the backend; backend blocks direct bypasses and distrusts client-supplied identity headers. Ensure business authorization remains in the right place.

**Backend verifies behind gateway:** gateway must preserve signed fields and request target/body per contract. If the backend needs the original URI, trust only metadata freshly generated by an **authenticated gateway** after stripping spoofed inputs; never trust `X-Original-URI`, `X-Original-Timestamp`, or `X-Verified-Client` sent from the Internet.

### Key Rotation Is Not a Mechanism to Extend Request Lifetimes

A request with an HMAC computed validly using an old secret yet a timestamp older than 5 minutes must still be rejected even if that key remains active. If a key is revoked, reject **even when** the request is within 5 minutes and the HMAC matches mathematically.

During rotation, the server can permit **two different key IDs** concurrently active with separate secrets, yet each request carries **only one key ID**. Never "try every secret" or fall back to old canonical/signature versions to save expired requests. Changing keys does not make an old timestamp fresh; the client must generate a **policy-compliant new request** and sign with an active credential.

## 10. Test Matrix: Stale Requests, Future Requests, and Replay

A suite of **golden fixtures** should record: method, raw URI, each field line, body bytes, key ID, **test-only** secret, ISO-8601 timestamp, nonce, UTF-8 canonical bytes, expected MAC, **fixed server clock**, nonce-store state, and outcome.

For expiration tests, **first construct a valid HMAC signature** over the exact canonical request before testing `MAX_AGE`. Sending an invalid MAC does not prove timestamp rejection works.

| Test case | Expected under `hmac-time-v1` |
| --- | --- |
| Timestamp `09:54:59Z`, `now=10:00:00Z`, valid MAC. | **TOO_OLD**, rejected: 301 seconds old. |
| Timestamp `09:55:00Z`, valid MAC, fresh nonce. | **Passes 300-second limit**, proceeds to replay check. |
| Timestamp `09:56:00Z`, valid MAC, fresh nonce. | **Passes**: request 240 seconds old. |
| Timestamp `10:00:00Z`, valid MAC. | **Passes** at age 0 seconds. |
| Timestamp `10:00:30Z`, valid MAC. | **Passes** at +30-second future skew boundary. |
| Timestamp `10:00:31Z`, valid MAC. | **TOO_FAR_IN_FUTURE**, rejected. |
| Timestamp 24 hours ago with valid MAC. | Rejected; HMAC does not grant indefinite validity. |
| Timestamp altered from `09:54:59Z` to `10:00:00Z`, old MAC kept. | **MAC FAIL**, cannot "refresh" signed request. |
| Valid time yet `X-Timestamp` missing. | Rejected due to missing signed header. |
| Two `X-Timestamp` headers with identical value, differing field name case. | Rejected as duplicate even when values match. |
| Timestamp `2026-11-28T09:56:00.000Z`. | Rejected: non-canonical format despite equivalent instant. |
| Timestamp `2026-11-28T16:56:00+07:00`. | Rejected: does not use UTC `Z` per profile. |
| Invalid calendar date `2026-02-30T09:56:00Z`. | Rejected by parse/round-trip. |
| Accidental epoch milliseconds. | Rejected because contract does not use numeric epochs; no unit guessing. |
| In-window timestamp, wrong MAC. | Rejected at MAC verification; do not claim nonce. |
| Valid MAC, fresh timestamp, nonce already claimed. | **REPLAY**, rejected even though MAC and time window pass. |
| Two nodes concurrently process same `(keyId, nonce)`. | Only **one** atomic claim succeeds; the other rejects. |
| Nonce store disconnected or key-value store fails. | Fail closed; never treat store errors as "unused nonce". |
| Credential revoked right before verification. | Rejected per key policy, regardless of timestamp and MAC. |
| Request signed for another route yet timestamp still fresh. | Rejected due to method/target/scope or HMAC mismatch. |
| Request waits 6 minutes in gateway before reaching backend. | Backend verifying at arrival rejects; if queueing is needed, verify at ingress and use a trusted job contract. |
| Client retries re-signed with fresh nonce, old idempotency key. | Authentication may pass; **business idempotency** must not create a second transfer. |
| Client signs new transfer with amount exceeding limit. | MAC may pass; **authorization/business validation** still rejects. |

### Pure `Clock` Testing for Boundary Conditions

When testing only time classification logic independently of HTTP/JCA:

```java
import java.time.Instant;

Instant now = Instant.parse("2026-11-28T10:00:00Z");
assert !StaleHmacRequestDemo.withinWindow(
        Instant.parse("2026-11-28T09:54:59Z"), now);
assert StaleHmacRequestDemo.withinWindow(
        Instant.parse("2026-11-28T09:55:00Z"), now);
assert StaleHmacRequestDemo.withinWindow(
        Instant.parse("2026-11-28T10:00:30Z"), now);
assert !StaleHmacRequestDemo.withinWindow(
        Instant.parse("2026-11-28T10:00:31Z"), now);
```

These assertions check only **time window logic**; proving replay safety requires **adding valid/invalid MAC fixtures, duplicate headers, atomic nonces, and authorization**. When running Java with `assert`, remember to enable assertions via `-ea`; or use a test framework whose assertions run by default.

## 11. Practice Exercises

1. With `now=2026-11-28T10:00:00Z`, calculate by hand the ages of four requests with timestamps `09:54:59Z`, `09:55:00Z`, `10:00:30Z`, and `10:00:31Z`. State the exact comparison operator at each boundary.
2. Run `StaleHmacRequestDemo` and explain why the **301-second-old** test returns `false` despite a signature built with the valid shared secret, while the **300-second-old** test returns `true` when the nonce is unused.
3. Modify a stale request's timestamp to look fresh while **keeping the old MAC**. Show why this fails at **HMAC verification**, not freshness.
4. Change `X-Timestamp` to `+07:00` or append `.000`; despite representing the same instant, explain why a strict canonical contract rejects it.
5. Write tests with `Clock.fixed` proving no `Thread.sleep` is needed, and explain why `Clock.fixed` must never remain in production.
6. Given nonce N1 already claimed on node A, send the same request to node B. Design a **shared atomic store** so only one node accepts N1.
7. Derive the TTL formula for a nonce first received with a timestamp **30 seconds ahead of now**. If TTL were only 300 seconds from claim time, what replay window could reopen?
8. Simulate a request sitting in a queue for 20 minutes. Propose an **ingress HMAC verification** boundary and a mechanism to forward verified job identity securely to workers.
9. Client resends the same transfer after a timeout using a fresh nonce and timestamp while keeping the idempotency key. Explain why **HMAC, nonce, and idempotency** solve three distinct problems.
10. Simulate rotating a key between request creation by client and receipt by server; describe the effect of active/revoked states and how to process without trying secrets outside the key ID.

## 12. Request Freshness Implementation Checklist

- [ ] Clearly specify **signature version**, timestamp format (UTC `YYYY-MM-DDTHH:mm:ssZ`), precision, max age, and future skew.
- [ ] Include timestamp, nonce, key ID, and version **in the HMAC-signed canonical request** alongside method, URI/target, signed headers, and body digest.
- [ ] Use a trusted server UTC clock (`Clock.systemUTC()` or injectable clock); never trust client time or proxy timestamps as authoritative.
- [ ] Check **both sides**: past `MAX_AGE` and past `MAX_FUTURE_SKEW`; publish inclusive/exclusive boundaries.
- [ ] Parse timestamps strictly, rejecting null, missing, out-of-format characters, wrong timezones, fractional seconds, and invalid calendar dates; never guess epoch seconds/milliseconds.
- [ ] Use only **validated single-valued** headers, blocking duplicate `X-Timestamp`, `X-Nonce`, `X-Key-Id`, and `X-Signature` before proxies/parsers merge them.
- [ ] Do not treat an in-window timestamp as full anti-replay: nonces must be signed, randomly generated, and claimed via **atomic insert-if-absent** in a shared store.
- [ ] Nonce TTL covers the **entire span a request can remain valid**, including future skew and safety margin; store failures must fail closed.
- [ ] Never claim nonces for requests with invalid MAC, stale timestamps, or revoked keys; never trigger business side effects before verification.
- [ ] Client generates timestamp **close to send time** and retries with fresh timestamp/nonce/MAC; business idempotency key must be signed and enforced separately.
- [ ] Load secrets from server credential store; check key rotation/revocation, tenant, route/audience scope, and allowed signature versions.
- [ ] Gateways/proxies do not alter signed timestamps, URIs, signed headers, or bodies; if a gateway verifies, forward only verified identity over a trusted channel and block bypasses.
- [ ] Monitor server clock drift, hop latencies, freshness/replay errors, and multi-region behavior; never log secrets, full signatures, or sensitive bodies.
- [ ] Maintain golden fixtures with fixed clocks testing exact 300/301s boundaries, 30/31s future boundaries, malformed times, concurrent replays, and queue delays.
- [ ] HMAC authentication **does not replace resource authorization**, business validation, idempotency, or server-authenticating HTTPS/TLS.

**Key takeaway:** A **stale request must be rejected even when its HMAC is completely valid**. A timestamp has security value only when **included in the signed canonical bytes**, evaluated against a **trusted server UTC clock** within an explicit window, and governed by unambiguous boundary rules. Timestamps shorten the replay horizon; **atomically claimed nonces** stop replays inside that window, while **authorization and idempotency** ensure transactions execute safely. Synchronizing clocks, testing gateways, and separating ingress HTTP authentication from queue processing keep systems resilient without weakening freshness policies.
