# Timestamp Freshness: Determining Whether an HMAC HTTP Request Is Still Valid in Time

**Timestamp freshness** is the check a server performs to decide whether an HMAC-signed HTTP request lies within an **acceptable time window**. A valid HMAC signature does not guarantee the request is recent: an attacker can capture an entire valid request and replay it. The timestamp is **included in the canonical request before signing**, while the verifier uses the **server's clock** to limit acceptance time.

This lesson belongs to the **Timestamp** chapter, module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. The module designs HTTP request authentication with a **shared secret** and canonical method/URI/headers/body; practices HMAC verification, anti-replay with timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**. The focus here is **accurate freshness verification**, computing time boundaries, and explaining why a timestamp **cannot replace a nonce**.

**Main point:** For the illustrative contract with `pastWindow = 300 seconds` and `futureTolerance = 60 seconds`, a request with timestamp `ts` is fresh only if:

~~~text
nowServer - 300 <= ts <= nowServer + 60
~~~

This is an **example application policy**, not a default rule of HMAC or HTTP. Both boundaries are chosen **inclusively**; server and client must agree on the rule, unit, timestamp format, and when the verifier samples its clock.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **valid HMAC**, **fresh timestamp**, and **non-replayed request**: three related conditions that are not synonymous.
2. Represent timestamps as **UTC Unix epoch seconds**, avoiding confusion with milliseconds, local timezones, or arbitrary ISO-8601 strings.
3. Write an asymmetric freshness condition: allowing past requests within `pastWindow`, accepting future timestamps within `futureTolerance`, and handling **exact boundaries**.
4. Explain the impact of clock drift, NTP, retries, queue delays, server replicas, and proxies/gateways on the authentication window.
5. Calculate **when a nonce may expire** from the signed timestamp, avoiding short TTLs that let replays slip back in.
6. Practice Java 17 with `Clock`, `Instant`, `Mac`, `MessageDigest.isEqual`, `SecureRandom`, and boundary test cases.
7. Combine freshness with key rotation, route/tenant authorization, and idempotency in side-effecting operations.

## 2. What Does Timestamp Freshness Protect?

Suppose a legitimate client sends:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: 1795831200
X-Nonce: 00112233445566778899aabbccddeeff
X-Content-SHA256: <64-hex-lowercase>
X-Signature: <base64-hmac-sha256-full-tag>

{"transferId":"t-123","amount":50000}
~~~

Fields in `<...>` are **placeholders** describing format. For instance, timestamp `1795831200` corresponds to **2026-11-28 02:00:00 UTC**. A request whose authentic signature is computed over the secret and all signed fields cannot have its timestamp modified arbitrarily while still matching the HMAC.

However, if an attacker **copies the request bytes verbatim** and resends them while the timestamp still lies inside the allowed window, **the HMAC remains valid**:

~~~mermaid
sequenceDiagram
    participant C as Legitimate client
    participant A as Attacker/replay proxy
    participant V as HMAC verifier
    participant N as Shared nonce store
    C->>V: POST + signed timestamp + nonce + HMAC
    V->>V: Valid HMAC, fresh timestamp
    V->>N: Claim nonce
    N-->>V: Unused, accepted
    A->>V: Replay exact request and signature
    V->>V: HMAC still valid, timestamp may still be fresh
    V->>N: Claim same nonce
    N-->>V: Already used, reject replay
~~~

**Timestamp** bounds the **time interval** during which a request may be accepted; **nonce** prevents **reusing the request within that interval**. For funds transfers, a **signed idempotency key** is also needed so a client generating a new nonce for the same intent does not cause duplicate side effects.

| Check | Question answered | If omitted |
| --- | --- | --- |
| HMAC over canonical request | Was the request created by a party knowing the secret, and are signed fields intact? | Attacker can easily alter method, URI, body, or timestamp. |
| Timestamp format/freshness | Does the signed time fall within the server's permitted span? | Old requests can be replayed indefinitely. |
| Atomic, shared nonce | Has this nonce already been authenticated for the same client/audience? | Replayable many times within the freshness window. |
| Business idempotency | Do two requests with different nonces represent the same side-effecting intent? | Legitimate client retries can still create duplicate transactions. |
| Authorization | Is the client permitted to perform the action on the resource/tenant? | Valid signatures can be abused for unauthorized access. |

## 3. Timestamp Format Must Be Part of the Signing Contract

### 3.1. Unix Epoch Seconds Instead of Arbitrary Time Strings

The illustrative contract specifies:

~~~text
x-timestamp:<decimal-epoch-seconds>
~~~

The timestamp is an **integer count of seconds** since **1970-01-01T00:00:00Z**, not a date-time string in the client's timezone, not milliseconds, and without fractional seconds.

| Sent value | Meaning or error | Under illustrative contract |
| --- | --- | --- |
| `1795831200` | Decimal epoch seconds, UTF-8/ASCII | Potentially valid after freshness/HMAC. |
| `1795831200000` | Epoch milliseconds sent by mistake | Rejected because too far in the future. |
| `01795831200` | Leading zero; numerically identical yet signed bytes differ | **Reject format**. |
| `+1795831200` | Plus sign present | **Reject format**. |
| `1795831200.000` | Fractional part present | **Reject format**. |
| `2026-11-28T02:00:00Z` | ISO-8601, wrong field type for this contract | **Reject format**. |
| `1795831200 ` | Trailing SP | **Reject format**, never trim silently. |
| `-1` or `0` | Violates example policy requiring positive integer without leading zero | **Reject format**. |
| Digit string exceeding `long` | Can overflow during parsing | **Reject safely**, do not wrap. |

The illustrative format uses regex `[1-9][0-9]{0,18}` followed by `Long.parseLong`; the regex checks only syntax, so the parse step must still catch `NumberFormatException` because a 19-digit number can exceed `Long.MAX_VALUE`.

**Why strict?** Two strings `1795831200` and `01795831200` represent the same numeric value, yet HMAC signs **the bytes of the canonical request**. If one side strips leading zeros while the other signs verbatim, the two sides disagree. Locking the contract to **one representation** ensures signer and verifier generate identical bytes and reject ambiguous inputs.

### 3.2. UTC, Timezones, and Leap Seconds

Epoch seconds represent a timezone-independent instant. In Java, use `Instant.now()` or `Clock.instant()`; never manually convert `LocalDateTime` with an ambiguous timezone before signing. **Display timezone** in Vietnam (UTC+07:00) does not change the epoch-seconds number of the same instant.

Epoch timestamps and OS clocks are also subject to time-synchronization policies and how systems handle leap seconds. This learning document **does not** invent a new time-scale standard; client and server must use the **same time scale/Unix time convention** with reliable clock synchronization configured.

### 3.3. Timestamp Must Be Inside the HMAC-Signed Portion

If the verifier checks `X-Timestamp` yet the canonical request **omits the timestamp**, an attacker can change an old timestamp to a fresh one without knowing the key.

~~~text
WRONG:
  HMAC(secret, method + path + bodyHash)
  Check unsigned X-Timestamp

RIGHT:
  HMAC(secret, method + path + x-timestamp + x-nonce + bodyHash + ...)
  Verifier checks the exact timestamp used to build canonical
~~~

Key ID, client ID, raw URI/query, method, signed headers, and body hash must likewise be signed per policy. Never let the gateway read the timestamp from one header while the verifier builds the canonical string from another; **the value checked for freshness must be the exact value that was signed**.

## 4. Freshness Formula and Time Boundaries

Let:

- `ts`: epoch seconds recorded by the client in the signed request.
- `now`: epoch seconds **measured by the verifier from the server clock** at check time.
- `P` = `pastWindowSeconds`: maximum seconds in the past still accepted.
- `F` = `futureToleranceSeconds`: maximum seconds in the future still accepted.

The illustrative contract picks `P = 300` and `F = 60`:

\[
\operatorname{fresh}(ts,now)\iff now-P\le ts\le now+F
\]

**Both boundaries are inclusive.** If another API prefers exclusive bounds, update policy and test vectors in lockstep. Never let individual replicas choose `<` or `<=` by guesswork.

<text color="secondary" size="sm">Illustrative timeline with server now = 1795831200 (2026-11-28 02:00:00 UTC).</text>

~~~text
Too old                      Accepted                    Too far in future
   |----------------------------|------------------------------|
 ts < now - 300         now - 300 <= ts <= now + 60       ts > now + 60
                       [----------------------]
 1795830899          1795830900   1795831200   1795831260  1795831261
   REJECT               ACCEPT        ACCEPT       ACCEPT       REJECT
~~~

| Signed timestamp | Offset vs server now | Freshness when `P=300,F=60` |
| ---: | ---: | --- |
| `1795830899` | -301 s | Reject, 1 second too old. |
| `1795830900` | **-300 s** | Accept, exact lower boundary. |
| `1795830901` | -299 s | Accept. |
| `1795831200` | 0 s | Accept. |
| `1795831259` | +59 s | Accept. |
| `1795831260` | **+60 s** | Accept, exact upper boundary. |
| `1795831261` | +61 s | Reject, 1 second too far in the future. |

### 4.1. Why Allow Timestamps in the Future?

Client and server clocks may not be perfectly synchronized. If a client runs 10 seconds fast, a legitimate request has `ts > now`. A small **future tolerance** accommodates expected clock skew. However, **allowing the future increases the potential lifetime of a request**, so `F` should remain small.

When skew exceeds policy, the proper fix is **fixing clock synchronization**, not widening the window infinitely to "stop HMAC errors". High-security services or sensitive environments may pick smaller tolerances depending on their threat model and sync precision.

### 4.2. Why Not Simply Use `Math.abs(now - ts) <= 300`?

The symmetric condition:

~~~java
// Does not accurately express 300s past, 60s future policy.
boolean symmetric = Math.abs(now - timestamp) <= 300;
~~~

permits timestamps **up to 300 seconds in the future**, rather than 60 seconds. Moreover, subtracting two `long`s or calling `Math.abs(Long.MIN_VALUE)` can overflow. Check using **two explicit bounds**, combined with canonical numeric validation and overflow handling.

~~~java
static boolean fresh(long ts, long now, long past, long future) {
    if (past < 0 || future < 0) {
        throw new IllegalArgumentException("Negative window");
    }
    try {
        long oldest = Math.subtractExact(now, past);
        long newest = Math.addExact(now, future);
        return ts >= oldest && ts <= newest;
    } catch (ArithmeticException overflow) {
        return false; // Fail closed on arithmetic anomalies.
    }
}
~~~

The example function assumes small positive windows, `now` from the server clock, and a successfully parsed `ts`. Systems needing to cover arbitrary extreme `long` values can use `Instant`/`BigInteger` per contract; never accept out-of-range values via wrapped numbers.

### 4.3. "Fresh" at Which Moment?

The verifier must read the **server clock close to verification time**, rather than using an external proxy's timestamp or a client header to decide `now`. If a request sits queued for 10 minutes before processing, freshness at execution time can differ from when the gateway received it. Specify the **trust boundary** and final check timing before granting authorization.

When a gateway verifies and a backend processes asynchronously, **do not let the backend rely on an unauthenticated `X-Verified` header** or reuse an expired verification result for a new action. The internal contract must bind identity, request, expiration, or gateway verification time over an authenticated gateway→backend channel with business-layer anti-replay/retry policies.

## 5. Timestamp Freshness Does Not Prevent Replay on Its Own

At instant `now`, a request with `ts = now` can be replayed many times over the next **300 seconds** without nonce enforcement; the HMAC over the exact same bytes remains valid.

~~~mermaid
flowchart TD
    R["HTTP request with signed timestamp + nonce + HMAC"] --> P["Strict parse and validate signed fields"]
    P --> T{"Timestamp still fresh per server clock?"}
    T -->|No| X["Reject"]
    T -->|Yes| H["Build canonical and compute expected HMAC"]
    H --> E{"Full HMAC tag matches?"}
    E -->|No| X
    E -->|Yes| N{"Atomic claim(client, audience, nonce)?"}
    N -->|Exists| X
    N -->|New nonce| A["Authorization + idempotency + business action"]
~~~

**Do not** claim the nonce before HMAC is valid: an attacker could send forged requests carrying nonces lifted from legitimate requests to **burn those nonces** in the store and deny service to real clients. Format/bounds and freshness may be checked early to shed load, yet record the nonce only after the tag has been verified.

### 5.1. Sufficiently Random Nonce and Proper Scope

For example, a 16-byte nonce generated by `SecureRandom`, encoded as **32 lowercase hex characters**. Every new request must carry a new nonce. The stored nonce key should be scoped to **client identity and audience**, e.g.:

~~~text
nonceStorageKey = (audience, authenticatedClientId, nonce)
~~~

**Do not** include the key ID in the storage key merely for convenience during key rotation if doing so lets a client reuse the **same nonce across old and new keys** and bypass replay detection. Maintain a consistent policy across all currently accepted keys for the same client/audience. Different systems may pick different nonce scopes (global per client, per audience), provided it is **consistent across replicas** and across key versions capable of signing the same action.

### 5.2. Nonce TTL Must Be Based on When the Request Can Expire

Given the two inequalities:

~~~text
ts <= now + F    -> request can arrive as early as now = ts - F
ts >= now - P    -> request can arrive as late as now = ts + P
~~~

Therefore, **the entire theoretical span during which a timestamp can remain fresh** runs from `ts-F` to `ts+P`, lasting up to **`F+P` seconds**.

<text strong>With `P=300,F=60`, the total span can be **360 seconds**, not merely 60 or 300 seconds.</text>

If the server receives the request at the earliest moment `now = ts-F` and claims the nonce immediately while the store sets a TTL of **300 seconds from claim time**, the nonce can vanish at `now=ts+240`, leaving the signed request with **60 seconds of remaining freshness**. An attacker could then replay successfully **after the nonce is purged yet before the timestamp expires**.

**Solution:** compute expiration from the **verified signed timestamp**:

~~~text
nonceExpiresAt >= signedTimestamp + pastWindowSeconds + safetyMargin
~~~

On first nonce insertion, TTL can be set to `expiresAt - trustedStoreNow`; the store must use a reliable clock and **atomic put-if-absent with expiration**. Avoid setting TTL to "300 seconds from request arrival" when future skew is allowed. If only a fixed TTL is supported, it must be at least `P + F + margin` from claim time under the policy's clock assumptions.

**Operational warning:** Replica and store clocks can skew, networks experience latency, expiration timestamps can suffer rounding, or a server clock might step backward. Include a safety margin, NTP monitoring, and fail-closed/degraded handling when clocks are untrustworthy. In systems requiring strong anti-replay, never allow early nonce deletion just because one node assumes the timestamp has expired.

### 5.3. Business Retries and Idempotency

Nonces block **resending the exact signed request**. Yet a client can retry with a new `nonce`, new `timestamp`, and new HMAC—a distinct request from the replay detector's perspective. A funds transfer needs an HMAC-protected **idempotency key** processed atomically at the business layer, not just a nonce.

## 6. Clock Skew, Time Synchronization, and Operational Reliability

### 6.1. How Many Sources Cause Skew?

| Source | Symptom | Mitigation |
| --- | --- | --- |
| Fast/slow client clock | Request rejected despite valid HMAC | NTP sync; instruct client to measure epoch seconds via accurate system clock. |
| Divergent server replicas | Request with same timestamp accepted on node A, rejected on node B | Sync all replicas, track `clock_offset`, enforce uniform window policy. |
| Load balancer/proxy delay | Timestamp ages in queue and expires | Cap queue/retry delay; do not trust external proxy-declared timestamps. |
| Offline client signs early and sends late | Valid signature, yet stale | Generate timestamp **right before sending** and re-sign on retry with a new nonce. |
| Server clock stepped backward | Old requests may re-enter the valid window | Clock sync, jump alerts, sufficiently long nonce TTL, fail closed when clock untrusted. |
| Server clock jumps forward | Many legitimate requests appear "too old" | Monitoring, alerts, limit blast radius via reliable clock sync architecture. |
| Gateway records receipt at A, backend processes at B | Freshness differs due to queueing | Clearly define verification boundary and lifecycle of verified results. |
| Client sends epoch milliseconds | Timestamp thousands of times larger than server's | Reject wrong unit; do not auto-divide by `1000` for "compatibility". |

**Wall-clock time** (`Instant.now()`/`Clock.instant()`) is used to compare timestamps across different machines. **Monotonic time** (`System.nanoTime()`) is useful for measuring local elapsed intervals, yet `nanoTime()` cannot be put into an HTTP header to compare against another system's epoch seconds.

Never enable an "accept every timestamp" mode when NTP fails. If freshness cannot be assured, enforce a risk-based degrade/fail-closed policy: reject sensitive side-effecting requests, throttle processing, or require supplemental authentication.

### 6.2. Choosing a Window Is a Trade-Off

| Choice | Benefit | Cost/Risk |
| --- | --- | --- |
| Small `P` | Limits replay exposure duration | Higher chance of rejecting delayed requests or slow client clocks. |
| Large `P` | Tolerates longer delays/queueing | Requests stay valid longer; larger nonce TTL and storage footprint. |
| `F = 0` | Rejects all future-dated timestamps | Even slightly fast client clocks get rejected. |
| Large `F` | More forgiving of fast client clocks | Increases request validity span and nonce retention. |
| Good NTP + small window | Shrinks window while preserving stability | Requires clock monitoring, configuration, and incident handling. |

There is no single `300/60` pair right for every product. For financial or side-effecting systems, select the window from measured latency (p99/p999), observed clock skew, nonce store speed, availability targets, and retry/idempotency controls. **Never substitute shrinking the window for randomness/atomic nonces**.

### 6.3. Logging and Telemetry

Log in a controlled manner:

- Request ID, tenant/audience, or authenticated client identifier at an appropriate level.
- Error codes `timestamp-format-invalid`, `too-old`, `too-far-in-future`, `replay-nonce`, `invalid-signature`.
- Difference `now - signedTs` after format validation and per disclosure policy; never treat unauthenticated timestamps as reliable indicators.
- NTP offset/clock drift and per-replica rejection rates to spot clock failures.

Never log secrets, raw signatures, sensitive tokens, or transfer bodies; never return data helping attackers probe keys. Reduce key-enumeration capability with uniform public error responses, rate limiting, and proper lookup policies.

## 7. Contract `HMAC-TIMESTAMP-FRESHNESS-V1`

For byte-exact practice, define a simulated endpoint:

| Property | Policy |
| --- | --- |
| Version | `HMAC-TIMESTAMP-FRESHNESS-V1` |
| Method | Uppercase `POST`, exact executed method |
| Raw target | `/v1/transfers?currency=VND` |
| Audience | `transfers-api` from server policy |
| Signed headers | `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`, `content-type`, `x-content-sha256` |
| Timestamp | Unix epoch **seconds**, regex `[1-9][0-9]{0,18}`, safe `long` parse |
| Freshness | `now-300 <= ts <= now+60`, **inclusive** boundaries |
| Nonce | 16 random bytes, 32 lowercase hex characters |
| Body | SHA-256 over actual UTF-8 JSON bytes received, lowercase hex |
| Signature | Full **32-byte** HMAC-SHA256, standard padded Base64 (44 ASCII chars) |
| Delimiter | LF line separator, UTF-8; **no** trailing newline |
| Key lookup | `client ID + key ID`, active key, valid audience/scope |

Canonical request:

~~~text
HMAC-TIMESTAMP-FRESHNESS-V1
POST
/v1/transfers?currency=VND
audience:transfers-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:1795831200
x-nonce:00112233445566778899aabbccddeeff
content-type:application/json
x-content-sha256:<lowerhex-sha256-body>
~~~

`<lowerhex-sha256-body>` is a placeholder. The contract does not take the timestamp **from when the server signs**; the client signs the timestamp of the **outgoing request itself** and the server uses only the server clock to evaluate freshness.

~~~text
canonicalBytes = UTF8(canonicalLinesSeparatedByLF)
tag           = HMAC_SHA256(sharedSecretBytes, canonicalBytes)
X-Signature   = Base64_standard_padded(tag)
~~~

**Why does timestamp sit in canonical?** A client cannot bump an old signed request's timestamp to extend its lifetime without recomputing HMAC. If another contract introduces a new timestamp header (e.g., `X-Signed-Date`), version the canonical/headers layout; never let the verifier hunt for "whichever timestamp is still fresh" across headers a proxy might merge.

## 8. Java 17: HMAC + Timestamp Freshness + Nonce

The example below uses **Java 17**. It simulates a client signing a request, a verifier using a server clock, and a local nonce store for demonstration. `java.net.http.HttpRequest` is only **constructed, not sent over the network**.

**Demo scope:** Fixed method/target, simulated parsed headers in `SignedRequest`, `SecureRandom`-generated test key, and a single-JVM `Set` nonce store **without TTL**. Do not take this model directly to production without HTTP ingress duplicate/framing checks, a key manager, shared atomic nonce store, authorization/idempotency, and proxy/gateway tests.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimestampFreshnessExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String METHOD = "POST";
    private static final String RAW_TARGET =
        "/v1/transfers?currency=VND";
    private static final String AUDIENCE = "transfers-api";
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final String CONTENT_TYPE = "application/json";
    private static final long PAST_WINDOW = 300;
    private static final long FUTURE_TOLERANCE = 60;

    record SignedRequest(
        String method, String rawTarget,
        String clientId, String keyId, String timestamp,
        String nonce, String contentType, String bodyDigest,
        String signature, byte[] body
    ) {}

    record KeyRecord(
        String clientId, String keyId, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}

    // Demo: atomic within one JVM, NO TTL or multi-node support.
    static final class DemoNonceStore {
        private final Set<String> seen =
            ConcurrentHashMap.newKeySet();

        boolean claim(String audience, String clientId, String nonce) {
            return seen.add(audience + ":" + clientId + ":" + nonce);
        }
    }

    static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );
    }

    static byte[] hmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );
    }

    static String canonical(
            String method, String rawTarget, String clientId,
            String keyId, String timestamp, String nonce,
            String contentType, String bodyHash) {
        if (!METHOD.equals(method) || !RAW_TARGET.equals(rawTarget) ||
            !CLIENT_ID.equals(clientId) || !KEY_ID.equals(keyId) ||
            !CONTENT_TYPE.equals(contentType) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null || !nonce.matches("[0-9a-f]{32}") ||
            bodyHash == null || !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                "Invalid signing contract or canonical fields"
            );
        }
        return String.join("\n",
            "HMAC-TIMESTAMP-FRESHNESS-V1",
            method,
            rawTarget,
            "audience:" + AUDIENCE,
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + contentType,
            "x-content-sha256:" + bodyHash
        );
    }

    // V1: full 32-byte HMAC-SHA256, standard padded Base64 (44 chars).
    static byte[] decodeSignature(String encoded) {
        if (encoded == null ||
            !encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] tag = Base64.getDecoder().decode(encoded);
            if (tag.length != 32 ||
                !Base64.getEncoder().encodeToString(tag)
                    .equals(encoded)) {
                return null;
            }
            return tag;
        } catch (IllegalArgumentException invalidBase64) {
            return null;
        }
    }

    static Long parseTimestamp(String text) {
        if (text == null || !text.matches("[1-9][0-9]{0,18}")) {
            return null;
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            return null;
        }
    }

    static boolean isFresh(long signedEpochSeconds,
            long serverEpochSeconds) {
        try {
            long oldest =
                Math.subtractExact(serverEpochSeconds, PAST_WINDOW);
            long newest =
                Math.addExact(serverEpochSeconds, FUTURE_TOLERANCE);
            // Inclusive bounds, do not use Math.abs().
            return signedEpochSeconds >= oldest &&
                   signedEpochSeconds <= newest;
        } catch (ArithmeticException overflow) {
            return false;
        }
    }

    static SignedRequest sign(byte[] secret, Clock clientClock)
            throws GeneralSecurityException {
        byte[] body =
            "{\"transferId\":\"t-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] nonceBytes = new byte[16];
        RNG.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(
            clientClock.instant().getEpochSecond()
        );
        String bodyDigest = sha256Hex(body);
        String canonical = canonical(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, CONTENT_TYPE, bodyDigest
        );
        String signature = Base64.getEncoder().encodeToString(
            hmac(secret, canonical)
        );
        return new SignedRequest(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, CONTENT_TYPE,
            bodyDigest, signature, body
        );
    }

    static boolean verify(
            SignedRequest req, Map<String, KeyRecord> keyring,
            Clock serverClock, DemoNonceStore nonces)
            throws GeneralSecurityException {
        if (req == null || req.body() == null ||
            req.body().length > 65536) {
            return false;
        }
        byte[] suppliedTag = decodeSignature(req.signature());
        if (suppliedTag == null) {
            return false;
        }
        Long signedSeconds = parseTimestamp(req.timestamp());
        if (signedSeconds == null) {
            return false;
        }

        final String signedCanonical;
        try {
            String actualBodyHash = sha256Hex(req.body());
            if (!actualBodyHash.equals(req.bodyDigest())) {
                return false;
            }
            signedCanonical = canonical(
                req.method(), req.rawTarget(), req.clientId(),
                req.keyId(), req.timestamp(), req.nonce(),
                req.contentType(), actualBodyHash
            );
        } catch (IllegalArgumentException invalidFields) {
            return false;
        }

        Instant serverNow = serverClock.instant();
        if (!isFresh(signedSeconds, serverNow.getEpochSecond())) {
            return false;
        }

        // Client ID/key ID are untrusted; look up from policy now.
        KeyRecord key = keyring.get(
            req.clientId() + ":" + req.keyId()
        );
        if (key == null || key.revoked() ||
            !req.clientId().equals(key.clientId()) ||
            !req.keyId().equals(key.keyId()) ||
            key.secret() == null || key.secret().length < 32 ||
            key.activeFrom() == null || key.expiresAt() == null ||
            serverNow.isBefore(key.activeFrom()) ||
            !serverNow.isBefore(key.expiresAt())) {
            return false;
        }
        byte[] expected = hmac(key.secret(), signedCanonical);
        if (expected.length != 32 ||
            !MessageDigest.isEqual(expected, suppliedTag)) {
            return false;
        }

        // Only claim nonce AFTER HMAC; production requires TTL/shared across replicas.
        return nonces.claim(
            AUDIENCE, req.clientId(), req.nonce()
        );
    }

    static SignedRequest replaceTimestamp(
            SignedRequest source, String newTimestamp) {
        return new SignedRequest(
            source.method(), source.rawTarget(), source.clientId(),
            source.keyId(), newTimestamp, source.nonce(),
            source.contentType(), source.bodyDigest(),
            source.signature(), source.body()
        );
    }

    static void check(boolean assertion, String message) {
        if (!assertion) {
            throw new AssertionError(message);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] vectorKey = new byte[20];
        Arrays.fill(vectorKey, (byte) 0x0b);
        byte[] tag = hmac(vectorKey, "Hi There");
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        check(expected.equals(HexFormat.of().formatHex(tag)),
            "HMAC-SHA256 RFC 4231 known-answer test failed");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        byte[] secret = new byte[32]; // Test-only, do not use in production.
        RNG.nextBytes(secret);
        Clock server = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        KeyRecord active = new KeyRecord(
            CLIENT_ID, KEY_ID, secret,
            Instant.parse("2026-01-01T00:00:00Z"),
            Instant.parse("2027-01-01T00:00:00Z"),
            false
        );
        String keyRef = CLIENT_ID + ":" + KEY_ID;
        Map<String, KeyRecord> keys = Map.of(keyRef, active);
        SignedRequest request = sign(secret, server);

        // Build Java HTTP request (not sent over the network).
        HttpRequest http = HttpRequest.newBuilder(
                URI.create("https://api.example.test" +
                    request.rawTarget()))
            .header("Content-Type", request.contentType())
            .header("X-Client-Id", request.clientId())
            .header("X-Key-Id", request.keyId())
            .header("X-Timestamp", request.timestamp())
            .header("X-Nonce", request.nonce())
            .header("X-Content-SHA256", request.bodyDigest())
            .header("X-Signature", request.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(request.body()))
            .build();
        check(METHOD.equals(http.method()), "Wrong client method");
        check(verify(request, keys, server, new DemoNonceStore()),
            "Current timestamp must be accepted");

        // Inclusive bounds: -300 and +60 accepted.
        for (long offset : new long[] {-300L, +60L}) {
            Clock clientClock =
                Clock.offset(server, Duration.ofSeconds(offset));
            SignedRequest boundary = sign(secret, clientClock);
            check(verify(boundary, keys, server, new DemoNonceStore()),
                "Boundary timestamp must be accepted: " + offset);
        }
        // 301s too old or 61s too far in future must be rejected.
        for (long offset : new long[] {-301L, +61L}) {
            SignedRequest rejected = sign(
                secret, Clock.offset(server, Duration.ofSeconds(offset))
            );
            check(!verify(
                    rejected, keys, server, new DemoNonceStore()),
                "Out-of-window timestamp must be rejected: " + offset);
        }

        // Future +60s accepted until now+360 (since P=300), then expires.
        SignedRequest future = sign(
            secret, Clock.offset(server, Duration.ofSeconds(+60L))
        );
        Clock atLastSecond = Clock.offset(
            server, Duration.ofSeconds(360L)
        );
        Clock afterExpiry = Clock.offset(
            server, Duration.ofSeconds(361L)
        );
        check(verify(future, keys, atLastSecond, new DemoNonceStore()),
            "Future+60 request must remain fresh at now+360");
        check(!verify(
                future, keys, afterExpiry, new DemoNonceStore()),
            "Future+60 request must be expired at now+361");

        // Altering timestamp without re-signing invalidates MAC.
        SignedRequest altered = replaceTimestamp(
            request, Long.toString(
                server.instant().getEpochSecond() + 1
            )
        );
        check(!verify(altered, keys, server, new DemoNonceStore()),
            "Altered timestamp must be rejected even inside window");
        check(parseTimestamp("01795831200") == null,
            "Leading zero must be rejected");
        check(parseTimestamp("1795831200000") != null &&
              !isFresh(1795831200000L,
                       server.instant().getEpochSecond()),
            "Milliseconds must be rejected as not fresh");
        check(parseTimestamp("9999999999999999999") == null,
            "Epoch seconds overflow must be rejected");

        // Same request/nonce can only be used once.
        DemoNonceStore nonces = new DemoNonceStore();
        check(verify(request, keys, server, nonces),
            "First request must succeed");
        check(!verify(request, keys, server, nonces),
            "Replaying same nonce must be rejected");

        // Revoked key: freshness/valid HMAC are still insufficient.
        KeyRecord revoked = new KeyRecord(
            CLIENT_ID, KEY_ID, secret,
            active.activeFrom(), active.expiresAt(), true
        );
        check(!verify(
                request, Map.of(keyRef, revoked), server,
                new DemoNonceStore()),
            "Revoked key must be rejected");
        System.out.println(
            "PASS: signed timestamp, inclusive limits, nonce and HMAC"
        );
    }
}
~~~

### 8.1. What Matters in the Program?

- `Clock.fixed` enables deterministic boundary tests **independent of when they run**; production uses a trusted system clock, NTP synchronization, and drift monitoring.
- `sign` generates the timestamp with `clientClock.instant().getEpochSecond()` and **puts that exact string into canonical**. Never sign ISO text and send epoch seconds, or vice versa.
- `parseTimestamp` checks syntax **before parsing**, catching overflow. Millisecond values may be syntactically valid integers yet **lie outside the freshness window** and get rejected.
- `isFresh` uses two asymmetric thresholds and inclusive bounds; it avoids `Math.abs` and handles addition/subtraction overflow.
- `verify` does not trust `bodyDigest` from the client: it recomputes SHA-256 over the **actual received body bytes**, builds the canonical string, and computes HMAC with the server-looked-up key.
- `MessageDigest.isEqual` compares the **full 32-byte HMAC tag**, not a Base64 string or prefix. Invalid signatures must not claim nonces.
- `DemoNonceStore` keys on `audience:clientId:nonce`, omitting key ID to prevent bypassing replay during rotation; however, it **has no TTL and does not operate across multiple JVMs**.
- Tests at offsets -300 and +60 are **accepted**, -301 and +61 **rejected**. A request signed at `now+60` remains fresh until `now+360`, proving why nonce TTL must cover more than 300 seconds in the worst case.

### 8.2. What Production Must Do Further

`SignedRequest` is only a test record, not a secure HTTP parser. Production must extract **method, raw URI/query, signed headers, body bytes, and signature** from an ingress enforcing framing/duplicate checks, size limits, and anti-request-smuggling controls. Timestamp must be a **single-valued header** in the contract; if two `X-Timestamp` headers appear and one hop picks the first while another picks the last, freshness and HMAC may inspect two different values.

Key lookup must bind identity to audience, route, algorithm, key active/revoked status, and rotation phase. Nonce storage must be **shared**, atomically claimed once, with TTL derived from signed timestamp plus margin. Business contracts must add idempotency, scopes, and tenant/resource permissions. Never copy this demo code to process real money directly.

## 9. Proxies/Gateways and Verification Timing

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy or CDN
    participant G as Trusted gateway
    participant V as HMAC verifier
    participant N as Shared nonce store
    participant B as Backend
    C->>P: POST + timestamp + nonce + HMAC
    P->>G: Forward, may delay or modify metadata
    G->>V: Parsed request, actual signed fields/body received
    V->>V: now = server clock; freshness check
    V->>V: Recompute canonical HMAC full tag
    alt Valid and fresh HMAC
        V->>N: Atomic claim nonce with proper expiration
        alt Fresh nonce
            N-->>V: Accepted
            V->>B: Verified identity/request
            B->>B: Authorization and idempotency
        else Replay
            N-->>V: Duplicate
            V-->>C: Reject
        end
    else Expired request or invalid MAC
        V-->>C: Reject
    end
~~~

| Scenario | Impact on freshness/HMAC | Handling |
| --- | --- | --- |
| Reverse proxy holds request in queue too long | Timestamp may expire before verification | Check at defined boundary, cap queue delay, and retry with a new signature if needed. |
| Proxy modifies `X-Timestamp` | Canonical string changes | HMAC must fail; forbid reading timestamp from unsigned headers. |
| Duplicate `X-Timestamp` headers | Hops may choose different values | Reject duplicates at ingress before framework merges them. |
| Gateway rewrites raw URI or method | HMAC signs one action while backend routes another | Verifier and router must agree on executed method/target; sign full semantics. |
| HTTP/2 ↔ HTTP/1.1 | Protocol uses `:method`/`:path` pseudo-headers, may reorder fields | Canonicalize method/URI per contract, independent of header order. |
| Client spoofs `X-Forwarded-Date` or `X-Verified` | Can forge time/identity if backend trusts them | Never use forwarded headers outside the trust boundary for server clock or auth. |
| Gateway verifies yet backend is directly reachable | Bypasses freshness/HMAC | Block bypass, authenticate internal hops, and pass identity securely. |
| Proxy replays request inside window | HMAC and freshness still PASS | Atomic nonce claim across all nodes. |
| Replica clock skew > tolerance | Same request yields inconsistent results | NTP offset monitoring, uniform policy, and clock incident handling. |

**Do not use a client-declared timestamp to "adjust now"**. Some systems expose a `Date` header or time-service response to help clients correct their clocks; that is a separate operational feature. The server verifier must still rely on **a trusted clock it controls**.

## 10. Key Rotation, Freshness, and Scope of Authentication

### 10.1. Key Rotation Does Not Extend Request Lifetime

The client signs `x-key-id` in the canonical request. The server looks up the matching secret, verifying active status, audience/scope, and revocation status. During rotation, both old and new keys may be accepted simultaneously during an overlap window, yet **every request must still satisfy freshness and nonce policy**. Never skip timestamp checks or try multiple timestamp parsing formats just because HMAC matched an old key.

If a key was just revoked, requests signed with it are rejected even if `ts` still falls in `now-300..now+60`. Likewise, if a key has expired, do not "revive" it by taking the client's timestamp as the moment to check key validity. A different design might consider key validity at signed time, yet that requires a threat model preventing backdating; this lesson checks **key validity at server verification time**.

### 10.2. Valid Authentication Does Not Grant Permission

A properly signed request with a fresh timestamp and unused nonce **can still** target a transfer belonging to a tenant not owned by the client. Thus:

~~~text
HMAC valid        -> Verifies ability to use shared secret
Timestamp fresh   -> Bounds age of the signed request
Nonce unique      -> Bounds replay of the same nonce
Authorization     -> Does client have permission on action/resource/tenant?
Idempotency       -> Is the same business intent executed repeatedly?
~~~

Never permit side effects merely because a signed request is fresh. The backend must use the **authenticated identity**, along with the method/route/resource bound in the canonical request, to check permissions and business limits.

## 11. Timestamp Freshness Test Matrix

Use `Clock.fixed(2026-11-28T02:00:00Z)` and a test secret. Each independent test uses a fresh nonce or fresh store; replay tests reuse the nonce. Cases with artificial out-of-window `ts` still carry a **valid HMAC for that exact `ts`**, proving the failure is due to freshness rather than bad signature.

| Test case | Data/action | Expected result |
| --- | --- | --- |
| Timestamp at now | `ts=1795831200` | Freshness PASS. |
| Exact past boundary | `ts=now-300` | PASS because lower bound is inclusive. |
| Past exceeded by 1 second | `ts=now-301` | Reject. |
| Exact future boundary | `ts=now+60` | PASS because upper bound is inclusive. |
| Future exceeded by 1 second | `ts=now+61` | Reject. |
| Inside window | `ts=now-120` | PASS. |
| Epoch milliseconds timestamp | `1795831200000` | Reject freshness; do not divide by `1000`. |
| Timestamp with leading zero | `01795831200` | Reject format, even though numerically equal. |
| Timestamp with plus sign | `+1795831200` | Reject format. |
| Timestamp with decimal/fraction | `1795831200.0` | Reject format. |
| ISO-8601 timestamp | `2026-11-28T02:00:00Z` | Reject as out-of-contract. |
| Empty/missing timestamp | No `X-Timestamp` | Reject. |
| Duplicate timestamp header | Two `X-Timestamp` headers with differing case | Reject at ingress/parser. |
| Timestamp exceeding `Long.MAX_VALUE` | `9999999999999999999` | Reject parse, no overflow/wrap. |
| Signed timestamp altered | Change `X-Timestamp` from now to now+1, keep old HMAC | HMAC FAIL even though both times are fresh. |
| Valid HMAC yet expired | Sign `now-301` with valid secret | Reject freshness. |
| Repeated nonce inside window | Send request with `ts=now` twice | Nonce store rejects second attempt. |
| Concurrent repeated nonce | Two replicas claim same nonce | At most one claim succeeds. |
| Too-short nonce TTL | `ts=now+60`, delete nonce at `now+300`, replay at `now+350` | **Risk exposed**; TTL must keep until at least `ts+300+margin`. |
| TTL per signed timestamp | Nonce expires after `ts+300+margin` | No replay while freshness remains valid. |
| Server clock skewed | Replica A skewed +120s, B accurate | Test catches inconsistent results; ops must fix drift. |
| 10-minute queue delay | Client signs at send time, request reaches verifier too late | Reject; do not silently bypass freshness. |
| Revoked key | HMAC may match old secret | Reject per key policy. |
| Proxy rewrites raw target | Signed method/path/query mismatches backend | Reject HMAC or route policy. |
| Business retry with new nonce | Same transferId, new timestamp/nonce/tag | HMAC/nonce may PASS; idempotency must block duplicate transfer. |
| Insufficient permissions | Valid client transfers cross-tenant | Authentication may PASS, authorization DENY. |

### Self-Assessment Questions

1. Why must a **valid-HMAC** request with timestamp at `now-301` still be rejected when `P=300`?
2. Given `now=1795831200`, are timestamps `1795830900` and `1795831260` accepted? Why?
3. Why not use `Math.abs(now - ts) <= 300` if policy allows at most 60 seconds into the future?
4. With `P=300` and `F=60`, why might a nonce need to be retained for **360 seconds or longer** from the earliest claim?
5. When a client sends `1795831200000`, should the server divide by 1000 to "self-heal" or reject? Explain based on the signing contract.
6. Why can checking the nonce **before** HMAC passes create a DoS vector?
7. When a gateway verifies successfully yet the request sits in a queue for a very long time, what policy does the backend need so it does not rely on stale authentication?
8. Why does timestamp freshness not replace authorization or business idempotency?

## 12. Implementation Checklist

- [ ] Define **Unix epoch seconds** timestamp, canonical ASCII decimal format, rejecting ms/ISO/leading zeros unless contract permits.
- [ ] Put `x-timestamp` inside the **HMAC-signed canonical request**, along with method, raw URI/query, signed headers, and body hash.
- [ ] Use a trusted **server clock**; never rely on `X-Forwarded-Date` or external proxy-declared timestamps to determine `now`.
- [ ] Check freshness using **two asymmetric bounds** `now-P <= ts <= now+F`, documenting inclusive/exclusive explicitly in the contract.
- [ ] Safely handle regex, `Long.parseLong` overflow, and boundary addition/subtraction; never auto-normalize malformed timestamps.
- [ ] Keep `P` and `F` small, grounded in measured latency/clock skew; monitor NTP offsets and clock jumps per replica.
- [ ] HTTP ingress rejects duplicate/ambiguous timestamps and security headers, bad framing, CR/LF injection, and request smuggling.
- [ ] Recompute HMAC from the actual received request; decode signature strictly and compare full tags using `MessageDigest.isEqual`.
- [ ] Claim the nonce **atomically** in a store shared across replicas only after a valid MAC.
- [ ] Design nonce expiration based on `signedTimestamp + P + margin` or conservative TTL `P+F+margin`, avoiding premature deletion.
- [ ] Scope nonces by audience/client consistently across key rotations; avoid permitting old nonces on new keys.
- [ ] Key lookup and rotation must verify key active/revoked status, algorithm, audience, and client permissions; never fall back to disallowed keys/formats.
- [ ] Gateway/backend share the same method, raw path/query, signed headers/body, and an authenticated internal path, disallowing bypass via self-declared headers.
- [ ] Authorization by action/tenant/resource and signed idempotency keys for side-effecting operations.
- [ ] Include tests for -300/-301/+60/+61 boundaries, 360-second future lifetime, clock skew, timestamp overflow, multi-replica nonce replay, key revocation, and proxy rewrites.

**Conclusion:** **Timestamp freshness** is a check on the **recency of an HMAC-signed time** against the **verifier's trusted clock**. It requires explicit units, formatting, past/future windows, and boundaries. Yet a fresh timestamp **does not prove a request has not been reused**: only atomic nonces, sufficiently long TTLs, idempotency, and key/authorization policies complete the protection of side-effecting requests.
