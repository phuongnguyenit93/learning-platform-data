# Timestamp Format in HMAC Request Authentication

## Learning Objectives

After this lesson, you can:

- Explain what a **timestamp** in an HMAC-signed HTTP request is, why it requires a **fixed time unit and wire format**, and why a timestamp alone does not prevent replay.
- Distinguish **Unix epoch seconds**, Unix epoch milliseconds, and ISO 8601/RFC 3339 date-time strings; avoid confusing UTC with the timezone of the machine running the application.
- Design an `X-Timestamp` contract consisting of ASCII decimal digits, without leading zeros, `+`/`-` signs, whitespace, decimal points, or implicit library numeric conversions.
- Bind the **exact received timestamp string** into the canonical request before computing HMAC-SHA256, avoiding data loss through arbitrary trimming/parsing/reformatting.
- Use `java.time.Instant`, `Clock`, and `Long.parseLong` to produce/parse bounded timestamps and accurately test acceptance window boundaries.
- Design a *clock skew window*, a shared nonce store with atomic operations, and a TTL covering early-arriving requests.
- Test tampered timestamps, expired timestamps, too-far-future timestamps, unit confusion, duplicate headers, proxy rewrites, key rotation, and the separation between authentication and authorization.

**Context:** This lesson belongs to the **Timestamp** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers designing HTTP request authentication with **HMAC and a shared secret**, a **canonical request** containing method, URI, headers, or body per a signing contract, combined with signature verification, anti-replay via timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing authentication from authorization. The focus of this lesson is **Timestamp format**: turning an abstract "point in time" into a **byte-level uniform value between client and server**.

> The `X-*` header names and the `hmac-ts-v1` contract below are self-defined pedagogical examples, not the default format of every HMAC service.

## 1. What Is a Timestamp in a Signed HTTP Request?

A timestamp is information about a **point in time** attached to the request by the client, usually representing when the client created or prepared to sign the request. It helps the verifier bound the interval during which a signature can be considered.

Example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: 1760000000
X-Nonce: <random-nonce>
X-Signature: <hmac-sha256-tag>

{"orderId":"O-42","amount":120000}
```

`1760000000` is only an **epoch-seconds syntax example**, not a timestamp valid for a request sent at arbitrary times; the verifier checks it against the **actual server clock**. Strings in `<...>` are placeholders.

Time information has security meaning only when **included in HMAC-protected data**. If the timestamp is a header outside the signing contract, an intermediary can alter it from "expired" to "current" without changing the tag.

### Which Problem Does Timestamp Solve?

An HMAC-signed request can be captured and replayed verbatim. The signature remains valid because neither the secret nor the canonical bytes changed. The timestamp bounds **request age**, yet does not distinguish **first transmission** from **replay** within the acceptance window.

| Mechanism | Primary Goal | Limitation |
|---|---|---|
| HMAC over canonical request | Proves use of the shared secret and integrity of signed fields | Does not prove the request is fresh |
| **Signed timestamp** | Bounds the acceptance time interval | Still replayable within the window |
| **Signed nonce + shared nonce store** | Blocks reuse of a nonce within the defined scope | Does not stop an entity holding the secret from creating a new request/nonce |
| Key rotation/revocation | Limits the lifetime of a secret | Does not replace time-window controls |
| Authorization | Determines whether the principal has rights to the action/resource | Not derived directly from timestamp/HMAC |

**Conclusion:** timestamp is **one component** of replay protection, not a complete standalone defense.

## 2. How Do Unix Epoch Seconds, Milliseconds, and ISO 8601 Differ?

The **Unix epoch** is `1970-01-01T00:00:00Z`. In many HTTP signing protocols, timestamps are transmitted as the number of seconds or milliseconds elapsed since that epoch.

| Format | Syntactically similar example | Unit/characteristic | Risk |
|---|---|---|---|
| **Unix epoch seconds** | `1700000000` | Seconds since Unix epoch | Must agree on whether fractional parts are allowed |
| Unix epoch milliseconds | `1700000000000` | Milliseconds since epoch | Confusing with seconds shifts the instant dramatically |
| Unix epoch microseconds | `1700000000000000` | Microseconds | Unit confusion and overflow in constrained parsers |
| RFC 3339/ISO 8601 | `2023-11-14T22:13:20Z` | Date-time string with timezone/offset | Multiple ways to write the same instant |
| HTTP-date | `Tue, 14 Nov 2023 22:13:20 GMT` | Date string in HTTP-date syntax | Commas, whitespace, distinct format from epoch |

In the first example in the table, `1700000000` seconds and `1700000000000` milliseconds represent the same instant `2023-11-14T22:13:20Z`. This illustrates **units**, not a value still valid inside the timestamp window today.

**Lesson choice:** `hmac-ts-v1` uses **Unix epoch seconds, non-negative integer, written in base-10 ASCII digits**. Never accept milliseconds, ISO 8601, or HTTP-date as interchangeable alternatives.

### Why Not Use Local Time?

Unix epoch seconds represent an **absolute instant**. `Instant.now(clock).getEpochSecond()` does not depend on whether the server resides in Vietnam, Japan, or the US. Converting to `LocalDateTime` or formatting with `ZoneId.systemDefault()` before signing is a frequent source of timezone and daylight-saving bugs.

```text
Absolute instant -> Instant -> epoch seconds -> ASCII decimal
Avoid extra path: Instant -> LocalDateTime -> timezone text -> re-parse
```

Client and server clocks can still **differ in actual time**; eliminating timezone bugs **does not** mean clocks are synchronized.

## 3. Specifying `X-Timestamp` Under a Single Grammar

In `hmac-ts-v1`, the timestamp format is defined as:

```text
timestamp = "0" / (nonzero-digit *11DIGIT)
nonzero-digit = "1"..."9"
DIGIT = "0"..."9"

Syntactically valid examples:
0
1
1700000000
1760000000

INVALID examples:
""
"01700000000"
"+1700000000"
"-1"
"1700000000.0"
"1700000000000"  (13 digits milliseconds)
"1.7e9"
"2023-11-14T22:13:20Z"
" 1700000000"
"1700000000 "
```

This is a **1–12 digit** grammar in which zero is represented solely by `"0"`. Equivalent Java regex:

```java
private static final Pattern UNIX_SECONDS =
        Pattern.compile("(?:0|[1-9][0-9]{0,11})");
```

**Scope note:** the 12-digit grammar is a bounded choice for this profile, not a claim that "Unix timestamps are always at most 12 digits long". We also bound supported calendar years on the verifier, rather than blindly accepting any number a `long` can hold.

| Case | Accepted for format? | Reason |
|---|---|---|
| `X-Timestamp: 1700000000` | Yes | Canonical decimal seconds, no leading zero |
| `X-Timestamp: 0` | Yes | Canonical representation of epoch; typically rejected by **time-window** |
| `X-Timestamp: 01700000000` | No | Leading zero, multiple representations for same value |
| `X-Timestamp: 1700000000.000` | No | Fractional part excluded from this version |
| `X-Timestamp: 1700000000000` | No | 13 digits, typically milliseconds |
| `X-Timestamp: +1700000000` | No | `+` sign outside grammar |
| `X-Timestamp: ١٧٠٠٠٠٠٠٠٠` | No | Unicode digits are not ASCII `0-9` |
| `X-Timestamp: 1e9` | No | Scientific notation outside grammar |
| `X-Timestamp: 1700000000, 1700000001` | No | Multiple values/folded header |
| Two `X-Timestamp` headers | No | Duplicate headers cause parser disagreement |

**HTTP whitespace warning:** on the wire, HTTP defines OWS (*optional whitespace*) around field values. For this profile, the HTTP adapter must publish how it extracts **the parsed field value** and forbid whitespace outside the contract. Do not read raw headers by one rule on the client while the verifier calls `trim()` by another rule. If valid HTTP OWS must be tolerated, handle it solely at the parser/ingress and feed the **contract-normalized value** into HMAC.

### Can Timestamp Be Omitted?

In this profile, **no**: `X-Timestamp` is a mandatory header, **occurring exactly once**. Never default to `now()` if the client forgets to send a timestamp—doing so breaks signature binding between what the client signed and when the server processes it.

## 4. Parsing Timestamp Does Not Mean Trusting Timestamp

A server can perform three distinct checks:

1. **Syntactic validation:** does the string match the ASCII decimal seconds grammar?
2. **Temporal validation:** does that number of seconds fall within the clock skew window relative to the **server's `Clock`**?
3. **Authenticity validation:** does that timestamp value appear in the canonical bytes of a request that passed **HMAC verification**?

These three questions are **not the same**.

For example, an attacker sends `X-Timestamp: 1760000000` with exactly 10 digits. It may be **syntactically valid**, yet proves neither that the request was signed with a valid secret nor that the timestamp is inside the acceptance window. Conversely, a client with the right secret can sign a request with an expired timestamp; a valid signature **does not bypass the time window**.

### Keep the Parsed String Unchanged When Signing

Mistake:

```text
Client signs: x-timestamp:01700000000
Server parses into long 1700000000
Server reformats: x-timestamp:1700000000
```

Unless the contract explicitly specifies such normalization, the two sides fed **different bytes** into HMAC. The `hmac-ts-v1` example chooses an easier-to-test approach:

- Reject `01700000000` right at format validation.
- Keep the validated ASCII string unchanged, e.g., `1700000000`.
- Use `Long.parseLong(text)` **only for time checking**, never using the parsed number to synthesize another signed representation.
- Put `"x-timestamp:" + text` into the canonical request.

**Do not accept invalid syntax via "if it parses, reformat it".** JSON/JavaScript libraries can lose precision on very large numbers, and some languages have parsing sensitive to locale, leading zeros, or overflow. A **single unambiguous** text form enables cross-language interoperability.

## 5. Clock Window: How Much Past and Future Skew Is Allowed?

Suppose the server specifies `W = 300` seconds, i.e., **±5 minutes**. Let:

- `t`: parsed timestamp (epoch seconds);
- `now`: epoch seconds read from the **server clock at verification time**.

The server accepts **for time** when:

\[
now - W \leq t \leq now + W
\]

Both boundaries **are accepted** if the contract selects `≤` as above. Exceeding either boundary by one second must be rejected. The timestamp still must be **HMAC-protected** and accompanied by a fresh nonce.

| Case when `W=300` | Offset `t-now` | Time-window |
|---|---:|---|
| Exact server time | `0` | Pass |
| Client 299s slow | `-299` | Pass |
| Client exactly 300s slow | `-300` | Pass at boundary |
| Client 301s slow | `-301` | Reject |
| Client exactly 300s fast | `+300` | Pass at boundary |
| Client 301s fast | `+301` | Reject |

With a controlled server clock, `Instant.now(clock).getEpochSecond()` yields the current UTC instant. In a multi-replica system, machines need clock synchronization via an appropriate operational mechanism, such as NTP/chrony, with clock drift monitoring. If replica clocks differ, the same request can pass time checks on replica A yet fail on replica B.

### Do Not Use Unchecked `Math.abs`

The snippet:

```java
return Math.abs(timestamp - now) <= 300;
```

can suffer **integer overflow** on extreme values or malfunctioning runtimes. For this profile, we constrain both timestamp and clock to a valid epoch-seconds range before subtracting, then compare via:

```java
long delta = timestamp - now;
return delta >= -300 && delta <= 300;
```

With `timestamp` and `now` already validated to lie within `[0, 253402300799]` (up to the end of year 9999 UTC), subtraction is safe in `long`. Never use `Integer.parseInt` because seconds will exceed `int` capacity in year 2038; use `long`.

### Why Should the Server Receive Time From `Clock`?

`Clock` allows unit tests to **freeze time** without `Thread.sleep` or OS clock dependencies, while enabling explicit clock-injection policies in production.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);
long now = fixed.instant().getEpochSecond();
```

This example picks a fixed instant **for testing**; never use `Clock.fixed` in a production verifier without an extraordinary operational reason.

## 6. Where Does Timestamp Sit in the HMAC Canonical Request?

The timestamp is not a line **outside** the signature. Contract `hmac-ts-v1` illustrates endpoint `POST /v1/orders`:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-20261128-01
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <unix-seconds>
X-Nonce: <base64url-nonce-128-bit>
X-Signature: <base64url-hmac-tag>

{"orderId":"O-42","amount":120000}
```

The `<...>` parts are placeholders; real clients must supply valid timestamp, nonce, and signature values. Body is assumed to be **the exact displayed UTF-8 bytes**, with no trailing newline.

| Order | Canonical line | Constraint |
|---|---|---|
| 1 | `hmac-ts-v1` | Fixed protocol version and purpose |
| 2 | `POST` | Method the backend intends to execute |
| 3 | `/v1/orders` | Accepted raw request-target; profile has no query |
| 4 | `host:api.example.test` | Ingress-validated public authority |
| 5 | `content-type:application/json` | Media type used to parse body |
| 6 | `idempotency-key:order-20261128-01` | Prevents tampering business key while retaining signature |
| 7 | `x-client-id:partner-17` | Client claim for selecting proper key scope |
| 8 | `x-key-id:k2` | Signed key version |
| **9** | **`x-timestamp:<unix-seconds>`** | **Exact validated ASCII string** |
| 10 | `x-nonce:<nonce>` | Signed CSPRNG nonce |
| 11 | `body-sha256:<digest>` | SHA-256 of exact raw body bytes |

Corresponding canonical string:

```text
hmac-ts-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-20261128-01
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<22-char-base64url>
body-sha256:<base64url-sha256-of-raw-body>
```

Byte-level rules:

1. Join lines with **LF** (`0x0A`), no trailing LF.
2. Encode canonical text in **UTF-8 without BOM**.
3. Write header line names in **fixed lowercase**, keeping the timestamp value intact after format validation.
4. Hash **exact representation body bytes** with SHA-256, encoding the digest as unpadded Base64URL.
5. Compute `HMAC-SHA256(secretKeyBytes, canonicalBytes)` returning a **32-byte tag**; encode tag as unpadded Base64URL into **43 ASCII characters**.
6. `X-Signature` is excluded from the signed message to avoid self-reference.
7. `Idempotency-Key` is signed because the backend uses it to decide retry handling; if an API does not use this header, publish another appropriate contract.

**Important consequence:** altering `X-Timestamp` after signing, even just adding a leading zero or changing the seconds, causes either a format error or a different canonical message so the old signature fails. The server clock must never fill in the timestamp on the client's behalf.

## 7. Timestamp, Nonce, and TTL: Computing Anti-Replay Retention Properly

A valid timestamp does not guarantee the request **has never been processed**. An attacker can replay **the exact method, URI, body, timestamp, nonce, and signature** within the ±300-second window.

### Why Is Checking Time Alone Insufficient?

```text
t = timestamp signed by client
now = t + 10 seconds: request is timely, server processes it
now = t + 11 seconds: attacker resends identically, still timely
```

To block the second request, **used nonces** must be stored.

```mermaid
sequenceDiagram
    autonumber
    participant C as HMAC client
    participant V as Verifier
    participant K as Key store
    participant N as Shared nonce store
    participant B as Backend
    C->>C: Generate Unix seconds timestamp and CSPRNG nonce
    C->>C: Sign canonical request including timestamp/nonce
    C->>V: HTTPS request + signature
    V->>V: Check format and time window
    V->>K: Lookup(env, clientId, keyId, audience)
    K-->>V: Secret + principal + key state
    V->>V: HMAC over canonical bytes; compare tag
    alt Invalid tag or key
        V-->>C: Reject authentication
    else Valid HMAC
        V->>N: Atomic insert-if-absent(scope, nonce, TTL)
        alt Nonce exists or nonce store error
            V-->>C: Reject replay / fail closed
        else Fresh nonce
            N-->>V: Claimed
            V->>B: Authenticated principal + verified request
            B->>B: Authorization and idempotency
            B-->>C: Business response
        end
    end
```

### How to Choose a TTL That Is Not Too Short

Suppose the verifier accepts `t` when `now - W ≤ t ≤ now + W`. A request with timestamp `t` can **arrive at the earliest at `now = t - W`**, and remain valid **until `now = t + W`**.

Hence the lifetime span can reach **`2W` seconds**, not just `W`.

```text
W = 300 seconds
t - 300       t            t + 300
   |----------|---------------|
   <-------- 600-second window ------->
```

If the nonce is claimed when the request arrives early at `t - 300` and the store deletes it after 300 seconds, an attacker can replay the same nonce during the second half of the window **once the nonce's TTL expires**. This is a replay-protection failure even when HMAC, timestamp format, and time-window code are all correct.

Options:

- **Compute TTL relative to the timestamp's own expiration**, e.g., retain the nonce at least until `t + W`, plus a safety margin for inter-replica clock skew, TTL resolution, and network processing.
- Or set a fixed TTL of **at least `2W + margin`** from claim time; with `W=300`, one can choose e.g. **`605` seconds** in a lab with synchronized clocks and a 5-second margin.
- If setting a deadline at `t + W` and replica clocks are unsynchronized, analyze **worst-case skew**; do not copy lab numbers verbatim into production.
- The nonce store must be **shared across all replicas** and use an **atomic** `insert-if-absent`; `GET` then `SET` is a race condition.
- Nonce scope should persist across **key rotation** for the same principal/client, e.g., `(environment, audience, clientId, nonce)`, rather than partitioning by key ID in a way that creates replay opportunities.

**When the nonce store is unavailable, sensitive endpoints should fail closed**. Allowing requests without nonce checks because "the timestamp is still fresh" weakens replay protection down to only the time window.

## 8. Java 17+: Generating, Parsing, Validating, and Signing Properly Formatted Timestamps

The example below combines time formatting with canonical requests, scoped key lookup, HMAC verification, and a hook for the nonce store. In production, the HTTP adapter must extract the exact **method, request-target, public Host, headers, and raw body actually received**, rejecting duplicates before creating `RequestSnapshot`.

### 8.1. Self-Contained Illustrative Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedTimestampV1 {
    private static final String CONTRACT = "hmac-ts-v1";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String AUDIENCE = "orders-api";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 605L;
    // Example supported time upper bound: 9999-12-31T23:59:59Z.
    private static final long MAX_EPOCH_SECONDS = 253402300799L;
    private static final int MAX_BODY_BYTES = 16384;

    private static final Pattern TS =
            Pattern.compile("(?:0|[1-9][0-9]{0,11})");
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIG =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private SignedTimestampV1() {}

    // HTTP adapter is responsible for header cardinality/proxy trust.
    // Defensive copy: prevent body modification after snapshot creation.
    public record RequestSnapshot(
            String method, String rawTarget, String publicHost,
            String contentType, String idempotencyKey,
            String clientId, String keyId,
            String timestampText, String nonceText, byte[] rawBody) {
        public RequestSnapshot {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
            }
            rawBody = rawBody.clone();
        }

        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record KeyRecord(
            String environment, String clientId, String keyId,
            String audience, String principal, boolean canVerify,
            byte[] secret) {}

    public interface KeyStore {
        Optional<KeyRecord> find(String environment, String clientId,
                                 String keyId, String audience);
    }

    // Production: atomic insert-if-absent with TTL, shared across replicas.
    public interface NonceStore {
        boolean claim(String scope, String nonce, long ttlSeconds);
    }

    // ONLY parse published epoch-seconds syntax; do not trim/reformat.
    public static long parseUnixSeconds(String text) {
        if (text == null || !TS.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid timestamp format");
        }
        final long parsed;
        try {
            parsed = Long.parseLong(text);
        } catch (NumberFormatException badNumber) {
            throw new IllegalArgumentException("Timestamp out of range");
        }
        if (parsed < 0 || parsed > MAX_EPOCH_SECONDS) {
            throw new IllegalArgumentException("Timestamp unsupported");
        }
        return parsed;
    }

    // Controlled clock enables exact testing of -300, +300 bounds.
    public static boolean isWithinWindow(String timestampText, Clock clock) {
        final long timestamp;
        try {
            timestamp = parseUnixSeconds(timestampText);
        } catch (IllegalArgumentException invalidTime) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (now < 0 || now > MAX_EPOCH_SECONDS) {
            return false;
        }
        // Both operands are bounded within [0, 253402300799].
        long difference = timestamp - now;
        return difference >= -WINDOW_SECONDS &&
               difference <= WINDOW_SECONDS;
    }

    private static byte[] decodeCanonical(
            String text, Pattern pattern, int expectedBytes) {
        if (text == null || !pattern.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid Base64URL grammar");
        }
        final byte[] value;
        try {
            value = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Invalid Base64URL value");
        }
        if (value.length != expectedBytes ||
                !B64.encodeToString(value).equals(text)) {
            throw new IllegalArgumentException("Noncanonical Base64URL");
        }
        return value;
    }

    private static void validate(RequestSnapshot r) {
        if (r == null || !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.publicHost()) ||
                !"application/json".equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !ID.matcher(r.idempotencyKey()).matches() ||
                r.clientId() == null ||
                !ID.matcher(r.clientId()).matches() ||
                r.keyId() == null ||
                !ID.matcher(r.keyId()).matches() ||
                r.rawBody().length == 0 ||
                r.rawBody().length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Invalid signed request");
        }
        parseUnixSeconds(r.timestampText());
        decodeCanonical(r.nonceText(), NONCE, 16);
    }

    public static byte[] canonicalBytes(RequestSnapshot r)
            throws GeneralSecurityException {
        validate(r);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.rawBody());
        String canonical = String.join("\n",
                CONTRACT,
                "POST",
                TARGET,
                "host:" + HOST,
                "content-type:application/json",
                "idempotency-key:" + r.idempotencyKey(),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                // Put the exact validated TEXT into HMAC.
                "x-timestamp:" + r.timestampText(),
                "x-nonce:" + r.nonceText(),
                "body-sha256:" + B64.encodeToString(digest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeHmac(
            byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes(r));  // 32-byte tag.
    }

    // For creating fixtures or running the demo client only.
    public static String signForTest(
            byte[] secret, RequestSnapshot request)
            throws GeneralSecurityException {
        return B64.encodeToString(computeHmac(secret, request));
    }

    public static Optional<String> authenticate(
            RequestSnapshot request, String encodedSignature,
            Clock clock, String serverEnvironment,
            KeyStore keys, NonceStore nonces)
            throws GeneralSecurityException {
        final byte[] suppliedTag;
        try {
            validate(request);
            suppliedTag = decodeCanonical(encodedSignature, SIG, 32);
        } catch (IllegalArgumentException malformed) {
            return Optional.empty();
        }

        // Expired timestamps may be rejected early, yet only after valid
        // HMAC is the timestamp considered signed by the secret holder.
        if (!isWithinWindow(request.timestampText(), clock)) {
            return Optional.empty();
        }

        Optional<KeyRecord> candidate = keys.find(
                serverEnvironment, request.clientId(),
                request.keyId(), AUDIENCE);
        if (candidate.isEmpty()) return Optional.empty();

        KeyRecord key = candidate.get();
        if (!key.canVerify() ||
                !serverEnvironment.equals(key.environment()) ||
                !AUDIENCE.equals(key.audience()) ||
                !request.clientId().equals(key.clientId()) ||
                !request.keyId().equals(key.keyId()) ||
                key.principal() == null ||
                key.secret() == null || key.secret().length < 16) {
            return Optional.empty();
        }

        byte[] expected = computeHmac(key.secret(), request);
        if (!MessageDigest.isEqual(expected, suppliedTag)) {
            return Optional.empty();
        }

        // Nonce scope omits keyId to remain consistent across rotation.
        String scope = serverEnvironment + "|" + AUDIENCE +
                "|" + key.clientId();
        if (!nonces.claim(scope, request.nonceText(), NONCE_TTL_SECONDS)) {
            return Optional.empty();
        }

        return Optional.of(key.principal());  // Authn; not authz yet.
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"), ZoneOffset.UTC);
        long now = fixed.instant().getEpochSecond();

        // Test inclusive bounds and 1 second outside bounds.
        if (!isWithinWindow(Long.toString(now - 300), fixed) ||
                !isWithinWindow(Long.toString(now + 300), fixed) ||
                isWithinWindow(Long.toString(now - 301), fixed) ||
                isWithinWindow(Long.toString(now + 301), fixed)) {
            throw new AssertionError("Wrong timestamp window");
        }

        // Milliseconds/leading-zero/ISO strings must all be rejected.
        for (String wrong : new String[] {
                Long.toString(now * 1000), "0" + now,
                "+1700000000", "2026-11-28T00:00:00Z", "1.7e9"
        }) {
            try {
                parseUnixSeconds(wrong);
                throw new AssertionError("Accepted bad format: " + wrong);
            } catch (IllegalArgumentException expected) {
                // PASS.
            }
        }

        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);

        RequestSnapshot request = new RequestSnapshot(
                "POST", TARGET, HOST, "application/json",
                "order-20261128-01", "partner-17", "k2",
                Long.toString(now), B64.encodeToString(nonceBytes),
                "{\"orderId\":\"O-42\",\"amount\":120000}"
                    .getBytes(StandardCharsets.UTF_8));

        KeyStore keys = (env, client, kid, audience) ->
                "production".equals(env) &&
                "partner-17".equals(client) &&
                "k2".equals(kid) &&
                AUDIENCE.equals(audience)
                ? Optional.of(new KeyRecord(
                    env, client, kid, audience,
                    "partner-17", true, secret))
                : Optional.empty();

        // In-memory fixture: NO TTL and NO replica sharing.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (scope, nonce, ttl) ->
                seen.add(scope + "|" + nonce);

        String signature = signForTest(secret, request);
        if (!"partner-17".equals(authenticate(
                request, signature, fixed, "production",
                keys, nonces).orElse(null))) {
            throw new AssertionError("Valid request rejected");
        }

        // Valid signature, yet nonce already used: blocked.
        if (authenticate(request, signature, fixed, "production",
                keys, nonces).isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        // Intermediary alters timestamp while keeping old tag: invalid HMAC.
        RequestSnapshot changedTimestamp = new RequestSnapshot(
                request.method(), request.rawTarget(), request.publicHost(),
                request.contentType(), request.idempotencyKey(),
                request.clientId(), request.keyId(),
                Long.toString(now + 1), request.nonceText(),
                request.rawBody());
        if (authenticate(changedTimestamp, signature, fixed,
                "production", keys, nonces).isPresent()) {
            throw new AssertionError("Changed timestamp accepted");
        }

        System.out.println("Timestamp format + HMAC checks: PASS");
    }
}
```

### 8.2. Why Does the Code Keep the Timestamp Text Unchanged?

`parseUnixSeconds()` confirms a **single canonical representation**, while `isWithinWindow()` uses the numeric value to test time boundaries. `canonicalBytes()` reuses the validated **`r.timestampText()`**, never reformatting the timestamp after parsing.

- `1700000000` is syntactically valid, yet **does not guarantee freshness**.
- `01700000000` is rejected before HMAC, never silently corrected to `1700000000`.
- A 13-digit milliseconds string is rejected rather than divided by `1000`.
- The server obtains `Clock` and `serverEnvironment` **from trusted configuration**, never taking those values from the client.
- Java `long` avoids `int`/Year 2038 issues during parsing.
- `MessageDigest.isEqual` compares the **binary 32-byte HMAC tag** after the Base64URL signature is decoded and format-checked.
- `NonceStore` is an interface; the in-memory demo only demonstrates a single process and **does not meet production TTL/multi-replica synchronization requirements**.
- `KeyRecord`/`KeyStore` is a lookup model; production requires a secret manager/KMS, cache invalidation, and key-state enforcement.

**Important limitation:** the code does not parse HTTP network bytes; the HTTP adapter must check **exactly one `X-Timestamp`**, exactly one `X-Signature`, Host/`:authority`, method, request-target, signed headers, body size, and HTTP framing. It also does not perform business authorization.

### 8.3. When a Java Client Must Generate a Timestamp to Send

```java
import java.time.Clock;
import java.time.Instant;

// Unix epoch seconds, ASCII decimal per contract:
Clock clock = Clock.systemUTC();
String timestampText =
        Long.toString(Instant.now(clock).getEpochSecond());

// Do not use:
// String.valueOf(System.currentTimeMillis())  // milliseconds!
// LocalDateTime.now().toString()                // no clear UTC reference
```

**Where to place timestamp generation:** generate as close as possible to actually signing/sending the request, after finalizing body/URI/headers. If the request sits in a queue for long or retries late, rebuild the timestamp **and signature** upon sending per policy; never change only the timestamp header while keeping the old tag.

## 9. Clock Synchronization, Retries, and Diagnosing Time Errors

### Clock Skew Is an Operational Condition

Operating system clocks can drift, be adjusted by NTP, or jump due to configuration. A verifier must:

- Use a reliable host clock source and monitor drift and sync status.
- Explicitly configure `W` per security requirements and network latency; a larger window **increases replay exposure** if the nonce store fails, while too small a window creates false rejections.
- Never treat the HTTP `Date` header or a client-declared timestamp as **current server time**.
- Apply the same time policy across replicas, especially when a request may be retried against different zones/clusters.
- Monitor `timestamp_out_of_window` error rates, yet **never expose key details or server internals** in public responses.

**No ±300-second number fits every system.** That value is a common illustrative trade-off; production must pick a window from latency SLOs, observed clock skew, and threat model.

### Distinguishing Retry from Replay

Suppose an order-creation request is processed yet the response is lost:

- Retry **the exact request** with old timestamp/nonce/tag: HMAC may still match, yet the nonce store must block the replay.
- Retry with a **new timestamp/nonce**: the client must compute a **new HMAC tag**. The replay store may admit it as a fresh request, yet the backend still risks creating a **duplicate order**.
- A signed `Idempotency-Key` and an idempotency table atomically bound to principal and operation content can prevent repeated side effects. This is a **different** problem from timestamp/nonce.

On request timeout, the client needs a result-checking/lookup policy using the idempotency key, never disabling replay protection to "make retries easier".

### Format Errors Are Not Always Clock Errors

| Symptom | Typical cause | How to verify |
|---|---|---|
| Time off by decades | Client sends milliseconds, server expects seconds | Check digit count and unit |
| Client sends `2026-11-28T...Z` | Client uses ISO text instead of epoch seconds | Check schema/scheme version |
| Leading zero prepended | Serializer formats fixed-width numbers | Reject leading zero; fix client |
| Client/server share same timestamp yet HMAC fails | Timestamp value trimmed/reformatted; canonical differs | Compare canonical bytes in test environment |
| Only one replica rejects outside window | Clock skew or inconsistent W config | Check replica sync/status |
| Request passes first, fails later | Timestamp expired or nonce already claimed | Distinguish error classes via protected metrics |
| Format valid, yet request rejected | Revoked key, wrong MAC, duplicate nonce, missing permission | Analyze pipeline by layer; do not blame clock blindly |

## 10. How Can Proxies/Gateways and Parsers Corrupt Timestamps?

`X-Timestamp` is a text HTTP header, so multiple hops can affect it before the verifier constructs the canonical request.

| Scenario | Risk | Defense |
|---|---|---|
| Two `X-Timestamp` headers | Gateway uses first value, verifier/backend uses last value | Reject duplicates before collapsing into a single String |
| `X-Timestamp: 1700000000, 1700000001` | Multiple values folded | Reject per single-timestamp grammar |
| Different header name casing | `X-Timestamp` and `x-timestamp` treated as two headers by a buggy adapter | Use a compliant HTTP parser; detect duplicates case-insensitively |
| Out-of-contract whitespace | `1700000000 ` or tab | Do not canonicalize via arbitrary trimming; enforce one shared policy |
| Middleware converts milliseconds → seconds | Server signs different form than client | Single end-to-end format; never guess units |
| Gateway injects a new timestamp | Timestamp header is no longer client-signed | Never modify signed fields after client signs |
| Header stripped | Verifier lacks original data | Reject or fix forwarding path configuration |
| Replay across multiple replicas | Nonce held only in per-machine RAM | Shared atomic nonce store with proper TTL |
| Automatic HTTP client retry/redirect | Resends old signature or follows redirect to different host | Disable unsafe automatic retry/redirect; re-sign intentionally |
| Host/path/body rewritten | HMAC mismatch despite valid timestamp | Protect full signed semantics, not just timestamp |

In HTTP/1.1 and HTTP/2, header names are case-insensitive; HTTP/2 mandates lowercase wire names. The canonicalizer should use a **fixed line name** `x-timestamp:` and the **parser-validated** value, rather than hashing raw header lines like `X-Timestamp: ` with variable spacing.

**Crucial invariant:** the timestamp value the verifier feeds into HMAC must be the **validated value from the actual received request per contract**, not a string synthesized by the backend or proxy; the request executed by the handler must match the verified method, URI, Host, headers, and body.

## 11. Key Rotation and Authorization Are Still Required Even With Valid Timestamp Format

### Key Rotation

A client may rotate from key `k1` to `k2`. The verifier uses `(environment, clientId, keyId, audience)` to select the secret and verify key state and principal. Header `X-Key-Id` must appear in the signed canonical bytes.

- During rotation, both `k1` and `k2` can temporarily be permitted per policy with an explicit deadline.
- Once `k1` is revoked, requests using it must be rejected **immediately per policy**, even if the timestamp is valid and the computed HMAC matches.
- Never assume that because a timestamp falls within ±5 minutes, a revoked key can continue to be accepted.
- Nonce scope must not accidentally partition by `keyId` if a principal could replay a logical request across two key versions.
- If a secret is compromised, an attacker can generate a current timestamp, fresh nonce, and valid signature: the replay store **cannot stop** forged requests signed with a leaked secret; revoke and rotate the secret.

### Authentication Differs from Authorization

A request with a valid timestamp and an HMAC matching `partner-17`'s key only proves **an appropriately scoped key** was used to sign the data. The backend must still verify whether `partner-17` has permission on the actual resource/tenant/operation.

Example: `partner-17` can sign a valid request to edit order `O-99`, yet if the order belongs to `partner-42`, the backend must **deny**. Time window, HMAC, and `MessageDigest.isEqual` do not grant "admin privileges" or cross-tenant access.

### Verification Order to Remember

```text
HTTP parse / signed-field format
       -> timestamp format and server time-window (prefilter)
       -> scoped key lookup + key state
       -> server-side canonicalization + HMAC comparison
       -> atomic nonce claim + TTL
       -> authenticated principal
       -> authorization / validation / idempotency / transaction
```

Prefilter placement can be adjusted per threat model to minimize key-enumeration or timing side channels, yet **never record a nonce or establish a principal before HMAC is verified**.

## 12. `Timestamp format` Test Matrix

| Test | Input/action | Expected result in `hmac-ts-v1` |
|---|---|---|
| Canonical decimal seconds | Decimal timestamp without leading zeros | Passes **format**; must still check window and MAC |
| Epoch 0 | `0` | Passes format; currently fails time window |
| Empty header value | `X-Timestamp:` | Reject format |
| Missing header | No `X-Timestamp` | Reject |
| Duplicate header | Two `X-Timestamp` headers, even with different casing | Reject at HTTP adapter |
| Comma-joined | `1700000000,1700000001` | Reject |
| Milliseconds | `1700000000000` | Reject 13 digits |
| Microseconds | `1700000000000000` | Reject |
| ISO 8601/RFC 3339 | `2023-11-14T22:13:20Z` | Reject in this version |
| Negative Unix | `-1` | Reject |
| Plus sign | `+1700000000` | Reject |
| Leading zero | `01700000000` | Reject |
| Decimal/float | `1700000000.0` | Reject |
| Exponential | `1.7e9` | Reject |
| Non-ASCII digits | Unicode digits outside `0-9` | Reject |
| Trailing space in header | `1700000000 ` outside contract | Reject or handle OWS solely at adapter per profile |
| Clock matches | `t=now` | Passes time-window |
| 300 seconds slow | `t=now-300` | Passes at boundary |
| 301 seconds slow | `t=now-301` | Reject |
| 300 seconds fast | `t=now+300` | Passes at boundary |
| 301 seconds fast | `t=now+301` | Reject |
| Modify timestamp after signing | Keep old tag, increment `t` by 1 second | HMAC mismatch |
| Out-of-window timestamp with valid HMAC | Client signs stale timestamp | Rejected per time policy |
| Replay inside window | Resend exact request/tag/nonce a second time | Rejected once nonce is claimed |
| Cross-replica replay | Two concurrent requests with same nonce | At most one processed via atomic store |
| Too-short nonce TTL | Claim at `t-W`, replay near `t+W` | Test catches replay slipping through; fix TTL |
| Revoked key | Valid tag, current timestamp, revoked key `k1` | Rejected per key policy |
| HTTP proxy modifies method/URI/Host/body | Timestamp unchanged, signed fields changed | HMAC mismatch or rejection |
| Valid HMAC, wrong permissions | Principal A targeting resource B | Authn passes; authz denies |
| Retry using new timestamp/nonce | Recompute tag with same Idempotency-Key | Backend prevents duplicate execution via idempotency policy |

### Testing at Fixed Instants

Use `Clock.fixed` to verify `-301, -300, 0, +300, +301` without waiting for real time. Test the parser **independently** of the time window: `0` is syntactically valid yet fails normal server time; `1700000000000` is rejected **right at format**, rather than "waiting to see it is too far in the future".

When testing behind a gateway, use a real HTTP client to verify duplicate headers, whitespace, retries, signed header propagation, and replicas with different clocks. Unit-testing `parseUnixSeconds()` proves only a tiny slice.

## 13. Practice Exercise: Standardizing Timestamp for Orders API

The `orders-api` system receives `POST /v1/orders` over HTTPS and an API gateway. Client and verifier share an HMAC-SHA256 secret per `clientId/keyId`; the verifier runs three replicas; the server is multi-tenant; the nonce store is shared.

**Requirements:**

1. **Define wire grammar:** choose Unix epoch seconds, ASCII decimal, no leading zeros, bounded digit length and value; explain why milliseconds and ISO strings are rejected in the same version.
2. **Construct canonical request:** include version, method, raw target, Host, Content-Type, Idempotency-Key, client/key IDs, `x-timestamp`, nonce, and SHA-256 of raw body; enforce LF/UTF-8 without BOM.
3. **Write Java client:** use `Clock.systemUTC()`/`Instant.now(clock).getEpochSecond()` for timestamp, 16-byte CSPRNG nonce, build canonical request, and sign via `javax.crypto.Mac`. Send the exact signed bytes over HTTPS.
4. **Write verifier:** reject duplicate `X-Timestamp`, parse strict grammar, verify ±300 clock window, scoped key lookup, compute expected MAC, and compare 32-byte tag with `MessageDigest.isEqual`.
5. **Build shared nonce store:** use atomic insert-if-absent + TTL covering early-arriving timestamps; explain why with `W=300`, a `300`-second TTL is insufficient in the worst case.
6. **Test `Clock.fixed`:** test `t=now±300` and `t=now±301`; verify `0` passes format yet fails time-window. Test millisecond timestamps, leading zeros, plus signs, minus signs, ISO strings, and scientific notation.
7. **Test replay and rotation:** send requests to two replicas, rotate `k1 → k2`, revoke the old key, and prove requests are no longer verified even with a fresh timestamp.
8. **Test gateway:** duplicate headers, altered timestamp post-signing, rewritten Host/path, re-serialized body, automatic HTTP client retry/redirect.
9. **Authorization and idempotency:** a client successfully signing a request targeting another tenant's resource is still denied; retries with a new timestamp/nonce do not create duplicate orders thanks to signed Idempotency-Key and transactions.

**Completion criteria:** demonstrate **valid timestamp format → timestamp within server window → timestamp value inside HMAC-protected canonical bytes → unused nonce → valid authorization**. Also explain why **valid timestamp format does not imply valid signature, fresh request, or authorized request**.

---

## Key Takeaway

In module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **Timestamp format** must be a **byte-level contract**: for instance, **Unix epoch seconds in ASCII decimal without leading zeros**, avoiding confusion with milliseconds or ISO 8601 strings. The server must parse strictly, check the time window against the **server's clock**, place the **exact validated timestamp text** into the HMAC canonical request, and block replays using an **atomic nonce store with sufficient TTL**. Valid formatting does not substitute for MAC verification, key rotation, proxy/gateway testing, or **resource-level authorization**.
