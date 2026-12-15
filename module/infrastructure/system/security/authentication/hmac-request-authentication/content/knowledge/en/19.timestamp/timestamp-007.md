# Time Windows in HMAC HTTP Request Authentication

## Learning Objectives

In the **Timestamp** chapter, a **time window** (*freshness window*) is the interval during which a server considers a signed HTTP request **sufficiently fresh**. The client places the timestamp inside the **canonical request** and computes HMAC with a shared secret. The server verifies the HMAC, compares the timestamp against its trusted clock, and uses a **nonce** to detect whether the request has already been used within the valid interval.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HMAC HTTP request authentication with **method, URI, headers, or body** per a signing contract; verifying signatures, preventing replay via timestamp/nonce, managing key rotation, testing through proxies/gateways, and distinguishing **authentication** from **authorization**.

After completing this lesson, you can:

- Explain why a timestamp bounds **how long** a signed request can be used yet **does not block replay** within that window on its own.
- Distinguish server time, client timestamp, **clock skew**, network latency, Unix epoch seconds, milliseconds, UTC time, and timezones.
- Design a **symmetric** (e.g., ±300 seconds) or **asymmetric** (e.g., 300 seconds past, 60 seconds future) window, defining acceptance/rejection boundaries explicitly.
- Include the timestamp **verbatim per contract** in the canonical request so it cannot be changed while keeping a valid MAC.
- Calculate nonce retention duration matching the **entire time span a timestamp can be accepted**, not merely the past width.
- Write Java 17 with an injectable `Clock`, testing boundary instants **without `Thread.sleep`**, and distinguish MAC errors, window expiration, and replay.
- Operate systems safely under clock skew, proxy/gateway rewrites, retries/re-signing, key rotation, and tenant/resource-level authorization.

## 1. What Is a Time Window?

Suppose the server processes a request at instant `now`. The request declares `X-Timestamp = t`, signed with HMAC. The server applies the policy:

```text
now - allowedPastSeconds <= t <= now + allowedFutureSeconds
```

Where:

- `now`: **Unix epoch seconds** from the server clock, sampled when checking the request.
- `t`: client-declared timestamp, considered trustworthy only once the **HMAC is valid**.
- `allowedPastSeconds`: maximum seconds a request may be **older** than the server clock.
- `allowedFutureSeconds`: maximum seconds a timestamp may be **ahead of** the server clock.
- The `<=` operator means the example accepts **both boundary points**. Another API may use open bounds, provided it publishes and tests them consistently.

If one side signs the timestamp while the other interprets a different **unit** or **timezone** rule, valid requests can be rejected. If the server omits time checks, stolen signatures can be replayed far longer than intended. If the window is too wide, attackers get more replay opportunity; if too narrow, clients with network delay or minor skew suffer false rejections.

### 1.1. Asymmetric Window Example

Fix the server time:

```text
now = 1700000000      (epoch seconds, test fixture)
allowedPastSeconds   = 300
allowedFutureSeconds = 60

Acceptance range [1699999700, 1700000060]
```

| Request timestamp | Delta vs server | Result |
| --- | ---: | --- |
| `1699999699` | −301 seconds | **Rejected:** older than 300 seconds. |
| `1699999700` | −300 seconds | **Accepted:** exact past boundary. |
| `1699999701` | −299 seconds | Accepted. |
| `1700000000` | 0 seconds | Accepted. |
| `1700000060` | +60 seconds | **Accepted:** exact future boundary. |
| `1700000061` | +61 seconds | **Rejected:** ahead by more than 60 seconds. |

This window spans a total width of **360 seconds from earliest to latest boundary**, even though past tolerance is 300 seconds. When both endpoints are inclusive at 1-second resolution, there are **361 integer timestamp values** in the range. Time width and count of valid integer seconds are two distinct quantities; clarify this when designing TTLs.

### 1.2. Symmetric Window

A common illustrative policy is:

```text
abs(serverNowSeconds - signedTimestampSeconds) <= 300
```

Which is equivalent to:

```text
serverNow - 300 <= signedTimestamp <= serverNow + 300
```

This window permits timestamps **up to 300 seconds ahead**, not only 300 seconds old. Selecting "±5 minutes" requires accepting the consequences for the **replay horizon** and nonce storage requirements. An asymmetric choice like `past=300`, `future=60` curbs accepting requests from the "future", though it increases rejection rates for fast client clocks.

**There is no mandatory 300-second value for every API.** Banking, webhooks, intra-datacenter service-to-service APIs, or offline devices may require different policies. Values must derive from measured clock skew, latency, threat model, and nonce storage capacity.

### 1.3. Timeline Illustration

```text
                    Server now = N
                         |
       max past 300s      |        max future 60s
<------------------------|-------------->
   [N - 300]             N           [N + 60]
       |                 |               |
 ACCEPT BOUND      RECEIVE TIME     ACCEPT BOUND

Less than N-300 => reject; greater than N+60 => reject.
```

This is a **timestamp acceptance window**, not an HTTP timeout, retry deadline, business operation TTL, or access token lifetime. Those are separate concepts requiring their own policies.

## 2. Unix Epoch Seconds, UTC, Timezones, and Clock Skew

### 2.1. Timestamps Should Represent Absolute Time

The example contract uses **Unix epoch seconds**, i.e., seconds since 1970-01-01T00:00:00Z on the POSIX/Unix scale. In Java:

```java
import java.time.Clock;
import java.time.Instant;

Clock clock = Clock.systemUTC();
long epochSeconds = Instant.now(clock).getEpochSecond();
String signedTimestamp = Long.toString(epochSeconds);
```

This represents an **absolute instant**. User timezones, DST, or date formatting must never be used to apply arbitrary conversions to the epoch-seconds number.

Avoid:

```java
// WRONG UNIT if the server expects epoch seconds:
String timestamp = Long.toString(System.currentTimeMillis());

// WRONG SEMANTICS if turning local time into "UTC time"
// without ZoneId/Offset and an explicit contract:
String timestamp = java.time.LocalDateTime.now().toString();
```

`System.currentTimeMillis()` returns **milliseconds**: today it is typically a 13-digit number, whereas epoch seconds are roughly 10 digits. If the backend parses millis as seconds, the instant shifts tens of thousands of years from reality. If the backend divides by 1000 while the client signs the raw millis string, that must be an **explicit contract rule**, never "flexible" guessing during verification.

### 2.2. UTC Does Not Mean Zero Clock Skew

Even if client and server both call `Instant.now()`, their clocks can still diverge:

- Client clock runs 45 seconds ahead of server.
- Client clock runs 90 seconds behind server.
- Server instances A and B are unsynchronized and skewed from each other.
- VM/container migrates hosts and its OS clock gets adjusted.
- IoT devices or offline environments cannot sync via NTP for a period.

**Clock skew** is the difference between physical/logical clocks measuring instants. Timezones affect only local time display; changing timezone does not fix clock skew. A timestamp in **absolute UTC seconds** can still be wrong if the host clock runs fast or slow.

### 2.3. Network Latency and Request Transit Time

Suppose:

```text
Client signs at true time 10:00:00Z
Network queue + TLS/gateway + body upload: 70 seconds
Server receives for verification around 10:01:10Z
```

If the client clock is accurate, the timestamp is already **70 seconds** old when verified. Under a 300-second past window, it remains valid; under a 30-second window, it would be rejected. For large body uploads, the API/threat model must specify whether time is evaluated **when headers arrive**, **when hashing starts**, or **after the full body is read**. If a request can be held open for a very long time, checking the timestamp solely on header arrival **is insufficient** to stop an old request from causing side effects hours later.

An implementation choice is: lock `now` when the verifier has received the **complete request or complete payload snapshot**, verify HMAC, and claim the nonce; additionally enforce total timeouts and processing deadlines. This lesson's illustrative contract checks when the verifier processes a **fully read request**, preventing side effects when a signature has expired before commit. Streaming systems may pick another boundary, provided they enforce absolute deadlines and never rely on a header-only check to grant indefinite validity.

### 2.4. Clocks for Timestamps Differ from Clocks Measuring Intervals

Java has two time classes to distinguish:

- `Instant.now(clock)` computes **UTC/epoch instants** put into HMAC and compared on the server.
- `System.nanoTime()` is suited for measuring **elapsed time** and deadlines/backoffs within **a single process**, as it is not an epoch timestamp.

Never place `System.nanoTime()` into `X-Timestamp`; it shares no common epoch between client and server. Similarly, do not drive retries by "incrementing the signed timestamp by 1 second" if the clock has not actually advanced.

## 3. Why Must Timestamp Be Inside the Canonical Request?

HMAC protects only the bytes inside the **signed message**. If the timestamp is sent in a header yet **omitted from the canonical input**, an attacker can change `X-Timestamp` without altering the MAC of method/URI/body. The timestamp then becomes an **unauthenticated field**, and the time window no longer bounds signature age as designed.

Vulnerable example:

```text
MAC = HMAC(secret, method + "\n" + rawTarget + "\n" + bodyHash)
X-Timestamp: 1700000000          # NOT in MAC!
```

Someone holding an old request could swap the timestamp to the current time and resend it. If the system only checks the signature over method/target/body, the MAC **does not reflect** the altered timestamp.

Proper contract:

```text
canonical = join(LF, algorithm, version, audience, clientId, keyId,
                 method, rawTarget, contentType,
                 bodyHash, timestamp, nonce)
MAC = HMAC-SHA256(secret, UTF8(canonical))
```

The server must **reconstruct the canonical request from the actual HTTP request received**, rather than signing a client-supplied `X-Canonical` string. Altering the timestamp while keeping the old signature changes the expected MAC and must be rejected.

### 3.1. Do Not "Fix" Timestamp Before Re-Signing on the Server

Never handle it like this:

```text
If t is outside window:
  t = now                     # overwrite client's timestamp
  re-try computing HMAC on t
```

This alters the value **signed by the client**. Substituting the timestamp prior to verification to "heal" clock errors destroys canonical-byte agreement between client and server. **Reject** the request and let the client fix its clock or generate a **new attempt with a newly signed timestamp**, per policy.

### 3.2. Distinguishing Timestamp Headers from `Date` and Proxy Headers

An API may pick `X-Timestamp`, `Date` (HTTP-date), or another custom header. This lesson picks `X-Timestamp` in **epoch seconds**, without parsing HTTP `Date`. The two formats differ and must never be treated as interchangeable.

Never treat `X-Forwarded-Date`, `X-Original-Timestamp`, `X-Request-Start`, or proxy/client-declared clocks as a **trusted server time source** unless explicitly specified by contract. The server must use **its own clock** for freshness checks, or a trusted time source synchronized across instances. Headers arriving from the Internet can be forged.

## 4. Example Signing Contract `time-window-v1`

No single HMAC canonical request exists for all APIs. To practice applying time windows, this lesson defines an illustrative **POST create-order** endpoint:

```http
POST /v1/orders?tenant=merchant-42 HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Client-Id: orders-service-prod
X-Key-Id: key-2026-11
X-Timestamp: 1700000000
X-Nonce: <base64url-of-16-random-bytes>
X-Content-SHA256: <body-sha256-base64url>
X-Signature: <hmac-sha256-base64url>

{"itemId":"sku-42","quantity":1}
```

Timestamp `1700000000` is a **test fixture**, not a value valid at present time. Strings inside `<...>` are placeholders and must be computed from the real request and secret when sending.

### 4.1. 11-Line Canonical Request

UTF-8 fields are joined by **exactly one LF (`\n`)**, **with no trailing LF**:

```text
HMAC-SHA256
time-window-v1
orders-api-prod
orders-service-prod
key-2026-11
POST
/v1/orders?tenant=merchant-42
application/json
<body-sha256-base64url>
1700000000
<base64url-of-16-random-bytes>
```

| Line | Field | Handling |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Contract algorithm label; Java uses `HmacSHA256`. |
| 2 | `time-window-v1` | Version locking canonical structure and timestamp policy. |
| 3 | `orders-api-prod` | Audience from trusted config/registry, not arbitrarily chosen by client. |
| 4 | Client ID | `X-Client-Id`, matching credential, signed. |
| 5 | Key ID | `X-Key-Id`, used to look up client's matching secret, signed. |
| 6 | `POST` | Actual executed method, forbidding out-of-contract method overrides. |
| 7 | Raw target | `/v1/orders?tenant=[A-Za-z0-9_-]{1,64}`; no extra normalization beyond contract. |
| 8 | `application/json` | Exact Content-Type per contract. |
| 9 | Body hash | Unpadded Base64URL of SHA-256 over **exact bytes**. |
| **10** | Timestamp | **Unix epoch seconds** as canonical decimal string, HMAC-protected. |
| **11** | Nonce | **16 CSPRNG bytes** in unpadded Base64URL, signed with request. |

This contract enforces:

- `MAX_PAST_SECONDS = 300`, `MAX_FUTURE_SECONDS = 60`, **inclusive boundaries**.
- Accepts `X-Timestamp` once only, as an unsigned decimal digit string without leading zeros, spaces, `.0`, `1e9`, or milliseconds; length bounded to fit current time requirements.
- Nonce must be valid unpadded Base64URL of 16 random bytes (**22 unpadded characters**). HMAC-SHA256 signature is **32 bytes** → **43 unpadded Base64URL characters**.
- Canonical text fields must match grammar and contain no CR/LF. `Content-Encoding` for the illustrative endpoint may only be absent or `identity`; body hash is computed over **actual received content bytes**.
- Method, raw path/query, Content-Type, client/key IDs, timestamp, and nonce must be extracted by the server from the request **at the trusted verification boundary**.
- Duplicate/ambiguous headers, malformed targets, oversized bodies, or disallowed encodings must be rejected. The server uses HTTPS and enforces clock sync, key status, nonce, rate limiting, and authorization policies.

### 4.2. A Signed Timestamp Is Not an Independent Validity Guarantee

A timestamp becomes a freshness guarantee only when **authenticated by HMAC** and checked against the server clock. A timestamp inside the window with an invalid MAC **is insufficient**. A valid MAC with an out-of-window timestamp must still be rejected. A valid MAC with an unexpired timestamp **can still be a replay**, requiring a nonce store.

```text
AcceptedByAuthenticator =
    SupportedContract
    AND ActiveCredentialForAudience
    AND CanonicalRequestAndBodyValid
    AND HmacSignatureValid
    AND TimestampWithinWindow
    AND AtomicNonceClaimSucceeded
```

Only afterward comes **authorization** by scope/tenant/resource/action and business idempotency controls if the endpoint has side effects.

## 5. Choosing Window Thresholds with Justification

A wider window increases acceptance of requests with skewed clocks or slow networks, yet also widens the **interval during which a request can be replayed** if nonce protection fails. A narrower window tightens clock-sync requirements and reduces resilience under server/network delays.

| Choice | Benefit | Risk/Cost |
| --- | --- | --- |
| `past=30s, future=5s` | Short acceptance span. | Easily rejects slow uploads, weak networks, or skewed clocks. |
| `past=300s, future=60s` | Balances real latency with moderate clock skew. | Requires nonce TTL covering a **360s** span plus margin. |
| `past=300s, future=300s` | Easy integration for clocks skewed in both directions. | Total replay horizon reaches **600s**; corresponding nonce TTL needed. |
| `past=900s, future=900s` | Fewer false rejects under large clock skew. | Very wide replay window; increases storage overhead and exposure. |

These values are **illustrative**, not default recommendations for every organization. A better selection method measures:

1. Distribution of `serverNow - signedTimestamp` for **valid-HMAC requests** (never use unauthenticated request metrics as trusted clock data).
2. Clock skew of each client cohort, proxy, and server instance.
3. P95/P99/P99.9 latency between signing and when the verifier receives the **complete payload**.
4. Valid retry volume and rejection rate due to past/future expiration.
5. Operation sensitivity, concurrent instance count, nonce store capacity, and audit retention needs.

From those metrics, pick `allowedPastSeconds`, `allowedFutureSeconds`, upload/deadline caps, and clock-skew alerting. If a client persistently drifts, **fixing clock sync** is the long-term solution; never expand the window indefinitely to silence errors.

### 5.1. Time Policy Must Be Versioned and Uniform Across Nodes

When client/SDK/server use different windows, one node can accept requests another rejects. When changing policies across versions:

- Explicitly publish timestamp format and unit; provide boundary test vectors.
- Apply uniform policy across gateways/verifiers, with a coordinated rollout plan when changing.
- Never probe multiple timestamp interpretations ("epoch millis or seconds?", "ISO or number?") hoping an HMAC matches.
- Never let a client-sent header select an **arbitrary client-defined window**, as an attacker could request an extended validity horizon.

Separate **canonicalization/format** versioning from window width configuration: adjusting window width can be a server policy change, whereas changing the unit or semantics of a signed field warrants a **new contract version** and corresponding test vectors.

## 6. Timestamp and Nonce: Computing Anti-Replay TTL Properly

### 6.1. Timestamps Have No Memory

Suppose a request has an in-window timestamp and a valid HMAC. An attacker captures the **exact method, URI, headers, body, and signature**, and replays it seconds later:

```text
Attempt A (first):
  timestamp = T
  nonce = N
  MAC = HMAC(secret, canonical(..., T, N))
  -> Valid timestamp, valid MAC.

Attempt B (verbatim replay):
  timestamp = T
  nonce = N
  MAC = old MAC
  -> Timestamp still valid, MAC still valid.
```

If the server **only** checks timestamp/HMAC, both requests pass authentication. Timestamp **bounds the interval during which replay can occur**, whereas the **nonce store** tracks whether the request has already been consumed.

To block replay in a multi-instance system:

1. Client generates a fresh **CSPRNG** nonce, e.g., 16 bytes (128 bits), signed alongside timestamp and request.
2. Server checks HMAC and time window before claiming the nonce.
3. Record the nonce under a clear scoped key, e.g., `(audience, authenticatedClientId, nonce)`, via an **atomic put-if-absent** operation in a store shared across instances.
4. If nonce already used → reject; if the store cannot guarantee uniqueness → **fail closed** per published policy.
5. Purge/expire the nonce only after the **entire replay horizon** has passed, never immediately upon first acceptance.

**Why not key solely by `(nonce)`?** Different clients could accidentally generate colliding nonces, causing cross-client interference and DoS risk. Scoping by authenticated principal and audience isolates tenants/services cleanly. **Why consider omitting `keyId` from the replay key?** During key rotation, the same principal can use a new key; scoping by principal prevents a nonce from becoming "valid again" merely because the key ID changed. Every scoping choice must align with the security contract and identity registry.

### 6.2. TTL Must Not Equal Only `allowedPastSeconds`

Let a signed timestamp be `t`, with server-clock acceptance window:

```text
now - P <= t <= now + F
```

Where `P` = allowed **past** seconds and `F` = allowed **future** seconds. Rearranging:

```text
t - F <= now <= t + P
```

Hence **a request carrying timestamp `t` can be accepted from `t - F` through `t + P`** if its nonce has not yet been claimed. The maximum time span is **`P + F` seconds**.

Example with `P=300` and `F=60`:

```text
t = 1700000000
Earliest server acceptance: 1699999940 (t-60)
Latest server acceptance:   1700000300 (t+300)
Total span between bounds:  360 seconds
```

If the request is **received and the nonce claimed right at the earliest boundary**, the nonce must survive long enough to block replay through the **latest boundary**. Adding a 10-second safety margin for second-resolution rounding/store latency/bounded clock skew:

```text
nonceTTLSeconds >= allowedPastSeconds + allowedFutureSeconds + safetyMargin
nonceTTLSeconds >= 300 + 60 + 10 = 370 seconds (time-window-v1 example)
```

For a symmetric ±300-second window:

```text
nonceTTLSeconds >= 300 + 300 + 10 = 610 seconds (example)
```

**Common pitfall:** configuring a `±300` window with a nonce TTL of only `300s` from claim time. If the first nonce is claimed when the timestamp is **300s ahead of the server**, the nonce can expire midway while the request remains inside the window; the old request can be accepted again once the replay store forgets it.

The number `10` is only an **illustrative safety margin**; also account for verifier-node skew, store TTL semantics, clock sync, load, and queue delay. If node clocks diverge so far that windows barely overlap, a small margin will not fix the bug; **synchronize clocks and monitor them**, rather than merely lengthening TTL.

### 6.3. Claim Must Be Atomic and Occur After HMAC

A model flow:

```text
if !signatureValid: reject
if !timestampWithinWindow: reject
if !atomicClaimNonce(
    key = audience + ":" + authenticatedClient + ":" + nonce,
    ttl = 370 seconds
):
    rejectReplay
allowNextAuthorizationChecks()
```

With Redis, a common pattern is an atomic **`SET key value NX EX ttl`** (or equivalent datastore primitive). Never perform two separate `GET` then `SET` steps, as two nodes can concurrently observe the nonce as absent. Also never claim a nonce for requests with an **invalid MAC**: an attacker without the secret could send guessed nonces to consume slots and deny real requests.

Regarding check order, format/public timestamp can be checked before HMAC to save CPU. Yet the nonce **must only be written after HMAC is valid** and key status/contract are verified. When multiple keys exist, scope by **authenticated principal** rather than trusting a self-declared clientId header blindly.

### 6.4. Legitimate Retries Require a New Timestamp/Nonce/Signature

If the first request claimed the nonce and then the response was lost, resending the **exact signed request** will be rejected even while the timestamp remains in window. For API-permitted retries:

- Keep the same **logical operation**: method, raw URI, body bytes, semantic headers, and **Idempotency-Key** (if supported by the API).
- After waiting backoff/`Retry-After`, fetch the **current time** and a fresh CSPRNG nonce.
- Rebuild the canonical request, compute a new HMAC, and send a **newly signed attempt**.
- The server enforces anti-replay on the new nonce, while using Idempotency-Key/transactions to prevent executing the **same business operation** twice.

**Timestamp need not strictly increase on every attempt**: two attempts signed within the same second can share **the exact same integer timestamp**. The nonce must be new, and the signature must be recomputed over that nonce. Do not fake an incrementing timestamp when the real clock has not ticked; accurate clock time matters more than monotonic timestamp numbers.

## 7. Java 17: Window Validation with `Clock` and HMAC-SHA256

The following Java 17 example can be saved as `TimestampWindowHmacDemo.java`. It demonstrates:

- Contract `time-window-v1` with 11 canonical lines and a signed timestamp.
- **Unix epoch seconds**; `past=300`, `future=60`, inclusive boundaries.
- `Clock.fixed` for exact time testing without waiting via `sleep`.
- Body SHA-256 and HMAC-SHA256, comparing raw MACs with `MessageDigest.isEqual`.
- A mock single-process `NonceStore` with **atomic claim** and 370-second TTL; **not** to be used as a distributed solution.
- Testing replay, post-signing timestamp alteration, out-of-grammar milliseconds, and out-of-bounds cases.

### 7.1. Complete Java Code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Base64;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimestampWindowHmacDemo {
    private static final long MAX_PAST = 300;
    private static final long MAX_FUTURE = 60;
    private static final long NONCE_TTL = MAX_PAST + MAX_FUTURE + 10;

    private static final String AUDIENCE = "orders-api-prod";
    private static final String CLIENT_ID = "orders-service-prod";
    private static final String KEY_ID = "key-2026-11";

    private static final Pattern TARGET = Pattern.compile(
            "/v1/orders\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE_TEXT =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern MAC_TEXT =
            Pattern.compile("[A-Za-z0-9_-]{43}");

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private TimestampWindowHmacDemo() {}

    record RequestData(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        RequestData {
            body = Objects.requireNonNull(body, "body").clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record SignedHeaders(String bodyHash, String signature) {}

    enum Verdict {
        ACCEPTED,
        INVALID_INPUT,
        INVALID_CREDENTIAL,
        OUTSIDE_WINDOW,
        BAD_SIGNATURE,
        REPLAYED
    }

    // Demo with synchronized atomic claim within a single JVM.
    // Production needs a shared datastore (e.g., Redis SET NX EX).
    static final class DemoNonceStore {
        private final ConcurrentMap<String, Long> expires =
                new ConcurrentHashMap<>();

        synchronized boolean claimOnce(String key, long nowSeconds,
                                       long ttlSeconds) {
            Long existing = expires.get(key);
            if (existing != null && existing > nowSeconds) {
                return false;
            }
            expires.put(key, Math.addExact(nowSeconds, ttlSeconds));
            return true;
        }
    }

    static byte[] strictDecode(String value, int textLength, int byteLength) {
        if (value == null || value.length() != textLength ||
                !value.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid base64url format");
        }
        byte[] bytes = B64_DECODER.decode(value);
        if (bytes.length != byteLength ||
                !B64.encodeToString(bytes).equals(value)) {
            throw new IllegalArgumentException("Non-canonical base64url");
        }
        return bytes;
    }

    static void validate(RequestData r) {
        if (r == null || !"POST".equals(r.method()) ||
                !"application/json".equals(r.contentType())) {
            throw new IllegalArgumentException("Invalid method/type");
        }
        if (r.rawTarget() == null ||
                !TARGET.matcher(r.rawTarget()).matches()) {
            throw new IllegalArgumentException("Invalid raw target");
        }
        if (r.clientId() == null || !ID.matcher(r.clientId()).matches() ||
                r.keyId() == null || !ID.matcher(r.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (r.body().length > 1_048_576) {
            throw new IllegalArgumentException("Body exceeds limit");
        }
        if (r.timestamp() == null ||
                !TIMESTAMP.matcher(r.timestamp()).matches()) {
            throw new IllegalArgumentException("Invalid epoch seconds");
        }
        if (r.nonce() == null ||
                !NONCE_TEXT.matcher(r.nonce()).matches()) {
            throw new IllegalArgumentException("Invalid nonce format");
        }
        strictDecode(r.nonce(), 22, 16);
    }

    static byte[] sha256(byte[] body) throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(body);
    }

    static String canonical(RequestData r, String bodyHash) {
        validate(r);
        return String.join("\n",
                "HMAC-SHA256", "time-window-v1", AUDIENCE,
                r.clientId(), r.keyId(), r.method(), r.rawTarget(),
                r.contentType(), bodyHash, r.timestamp(), r.nonce());
        // 11 lines, UTF-8, LF; no trailing LF.
    }

    static byte[] computeMac(byte[] key, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(RequestData r, byte[] key)
            throws GeneralSecurityException {
        String hash = B64.encodeToString(sha256(r.body()));
        return new SignedHeaders(hash,
                B64.encodeToString(computeMac(key, canonical(r, hash))));
    }

    static Verdict verify(RequestData r, SignedHeaders headers, byte[] key,
                          Clock serverClock, DemoNonceStore store)
            throws GeneralSecurityException {
        if (headers == null || key == null ||
                serverClock == null || store == null) {
            return Verdict.INVALID_INPUT;
        }
        try {
            validate(r);
            // Mock registry with one client and one ACTIVE key.
            if (!CLIENT_ID.equals(r.clientId()) ||
                    !KEY_ID.equals(r.keyId())) {
                return Verdict.INVALID_CREDENTIAL;
            }

            long now = Instant.now(serverClock).getEpochSecond();
            long signedTime = Long.parseLong(r.timestamp());

            // Avoid Math.abs(now - signedTime) when inputs
            // can cause overflow or asymmetric policy is required.
            long earliest = Math.subtractExact(now, MAX_PAST);
            long latest = Math.addExact(now, MAX_FUTURE);
            if (signedTime < earliest || signedTime > latest) {
                return Verdict.OUTSIDE_WINDOW;
            }

            byte[] actualBodyHash = sha256(r.body());
            byte[] sentBodyHash = strictDecode(headers.bodyHash(), 43, 32);
            if (!MessageDigest.isEqual(actualBodyHash, sentBodyHash)) {
                return Verdict.BAD_SIGNATURE;
            }
            String hashText = B64.encodeToString(actualBodyHash);
            if (headers.signature() == null ||
                    !MAC_TEXT.matcher(headers.signature()).matches()) {
                return Verdict.INVALID_INPUT;
            }

            byte[] receivedMac = strictDecode(headers.signature(), 43, 32);
            byte[] expectedMac = computeMac(key, canonical(r, hashText));
            if (!MessageDigest.isEqual(expectedMac, receivedMac)) {
                return Verdict.BAD_SIGNATURE;
            }

            // Claim after valid MAC, scoped by principal + audience,
            // not key ID, to block repeats across key rotation.
            String replayKey = AUDIENCE + "|" + r.clientId() + "|" + r.nonce();
            if (!store.claimOnce(replayKey, now, NONCE_TTL)) {
                return Verdict.REPLAYED;
            }
            return Verdict.ACCEPTED;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return Verdict.INVALID_INPUT;
        }
    }

    static String freshNonce(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return B64.encodeToString(bytes);
    }

    static RequestData requestAt(long epochSeconds, SecureRandom rng) {
        return new RequestData(
                "POST", "/v1/orders?tenant=merchant-42",
                "application/json",
                "{\"itemId\":\"sku-42\",\"quantity\":1}"
                        .getBytes(StandardCharsets.UTF_8),
                CLIENT_ID, KEY_ID, Long.toString(epochSeconds),
                freshNonce(rng));
    }

    static RequestData withTime(RequestData r, long newTime) {
        return new RequestData(
                r.method(), r.rawTarget(), r.contentType(),
                r.body(), r.clientId(), r.keyId(),
                Long.toString(newTime), r.nonce());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        long fixedNow = 1_700_000_000L;
        Clock serverClock = Clock.fixed(
                Instant.ofEpochSecond(fixedNow), ZoneOffset.UTC);

        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);
        DemoNonceStore store = new DemoNonceStore();

        RequestData current = requestAt(fixedNow, rng);
        SignedHeaders currentSig = sign(current, secret);
        System.out.println("Current: " +
                verify(current, currentSig, secret, serverClock, store));
        System.out.println("Replay current: " +
                verify(current, currentSig, secret, serverClock, store));

        RequestData pastBoundary = requestAt(fixedNow - MAX_PAST, rng);
        System.out.println("Past boundary: " +
                verify(pastBoundary, sign(pastBoundary, secret),
                        secret, serverClock, store));

        RequestData tooOld = requestAt(fixedNow - MAX_PAST - 1, rng);
        System.out.println("Too old: " +
                verify(tooOld, sign(tooOld, secret),
                        secret, serverClock, store));

        RequestData futureBoundary = requestAt(fixedNow + MAX_FUTURE, rng);
        System.out.println("Future boundary: " +
                verify(futureBoundary, sign(futureBoundary, secret),
                        secret, serverClock, store));

        RequestData tooFuture = requestAt(fixedNow + MAX_FUTURE + 1, rng);
        System.out.println("Too far ahead: " +
                verify(tooFuture, sign(tooFuture, secret),
                        secret, serverClock, store));

        RequestData changedTimestamp = withTime(current, fixedNow + 1);
        System.out.println("Changed time, old MAC: " +
                verify(changedTimestamp, currentSig,
                        secret, serverClock, store));

        // New signature and new nonce for a valid retry.
        RequestData retry = requestAt(fixedNow, rng);
        System.out.println("New signed attempt: " +
                verify(retry, sign(retry, secret),
                        secret, serverClock, store));

        java.util.Arrays.fill(secret, (byte) 0);
    }
}
```

Expected output:

```text
Current: ACCEPTED
Replay current: REPLAYED
Past boundary: ACCEPTED
Too old: OUTSIDE_WINDOW
Future boundary: ACCEPTED
Too far ahead: OUTSIDE_WINDOW
Changed time, old MAC: BAD_SIGNATURE
New signed attempt: ACCEPTED
```

### 7.2. Detailed Code Analysis

**`Clock.fixed`** creates an immutable server instant. This is a major advantage of depending on `Clock`: unit tests can probe **exact 300/60-second bounds** and 1-second errors without depending on execution latency, scheduling, or wall-clock drift. For production, inject `Clock.systemUTC()` or a synchronized trusted time source; never let the client specify which `Clock` the server uses.

**`validate`** checks timestamp grammar before parsing. Pattern `[1-9][0-9]{0,11}` allows up to 12 decimal digits and rejects `+/-` signs, whitespace, decimals, leading zeros, or modern 13-digit milliseconds. This is an example policy, not an RFC rule applicable to every timestamp. Java `Long.parseLong` adds a valid integer check.

**`Math.subtractExact` / `Math.addExact`** make both bounds explicit and detect integer overflow instead of relying on `Math.abs(now - t)`. With modern clocks `long` overflow is unlikely, yet verification code should never assume arbitrary inputs are safe. `Math.abs(Long.MIN_VALUE)` is the classic case to avoid when taking absolute differences of unbounded values.

**`sign`** signs the exact timestamp string stored in `RequestData`. Altering the timestamp while retaining the old MAC breaks the HMAC even if the new time still **lies inside the window**. One cannot alter the signed time by updating a single header.

**`verify`** checks the time window before computing HMAC (avoiding pointless body hashing when the timestamp is already expired). This is an **intentional performance ordering**, not proof that the timestamp is trusted prior to HMAC. The nonce is claimed **only after expected MAC matches**. In real deployments, external responses can use a unified authentication error; enum `Verdict` is for learning and internal logging only.

**`DemoNonceStore`** uses `synchronized` to simplify atomic claims inside **a single JVM**; it lacks real TTL cleanup, cross-node sharing, persistence, memory bounds, and Redis semantics. Do not use it in production. When integrating a distributed store, enforce atomic claim + expiry in the store and fail-closed policies.

**Note on authorization:** The example returns only authentication/replay outcomes. A real server must look up scope/tenant/client principal from the registry post-MAC and verify permissions on the target/operation **before side effects**; `ACCEPTED` in the demo does not authorize creating arbitrary orders.

### 7.3. Testing Milliseconds, Bad Formats, and Tampered Timestamps

Invalid inputs to test:

```text
"1700000000000"     # epoch milliseconds, violates seconds contract
"01700000000"       # leading zero, non-canonical
"+1700000000"       # '+' sign outside grammar
"1700000000.0"      # floating point, disallowed
"1.7e9"             # scientific notation, disallowed
" 1700000000 "      # whitespace present
"2023-11-14T..."    # ISO timestamp, not epoch seconds per v1
""                  # empty
```

The server must never divide by `1000`, strip whitespace, or probe multiple formats to rescue a request. If a system needs ISO-8601 or millisecond timestamps, build a **separate contract/version**, publishing normalization rules and matching canonical-byte test vectors.

### 7.4. Boundary Unit Tests Without Sleeping

With `Clock.fixed` or a `MutableClock` in **test code**, you can verify:

```text
signedTime = 1700000000
serverNow = 1699999940   # t - 60: earliest accepted boundary
serverNow = 1699999939   # earlier than boundary: reject
serverNow = 1700000300   # t + 300: latest accepted boundary
serverNow = 1700000301   # later than boundary: reject
```

This is the **opposite perspective** from the initial table that kept `serverNow` fixed and varied `signedTime`. Both must derive from the same formula `now-P <= t <= now+F`.

When testing nonce TTL, use a mock store supporting controllable clock/expiry or an isolated test Redis instance; simulate claiming at `now=t-F` and verify replaying at `now=t+P` is still rejected. Never use `Thread.sleep(370_000)` in unit tests.

## 8. Operating Time Windows Across Multiple Instances

### 8.1. Time Synchronization Is Part of Security

In services deployed across multiple AZs, containers, VMs, or data centers, clocks can drift in different directions:

```text
Client signs with clock C
            |
            v
Load balancer
    |                   |
    v                   v
Verifier A (clock +3s)  Verifier B (clock -7s)
    |                   |
    +------- shared nonce store ------+
```

The same request can be **accepted by A and rejected by B** if the timestamp sits near a boundary and their policies/clocks diverge. Never configure node B to "accept wider" by adding 60 seconds per instance; monitor clock offsets and enforce operational sync standards.

Practices to follow:

- Synchronize host clocks via a trusted time service, such as **NTP**/platform-managed time sync. Containers typically share host clocks; changing container timezones does not fix clock skew.
- Track **clock offset**, sync status, drift, clock jumps, and divergence across verifier nodes.
- Alert before skew approaches `MAX_FUTURE` or `MAX_PAST`, rather than waiting for rejection spikes.
- Never force clients to adjust clocks using untrusted proxy-declared time headers; rely on standard time sources and controlled sync procedures.
- When sync fails severely, consider fail-closed behavior, draining traffic from skewed instances, or bounded incident controls; never silently open the window infinitely.

A system with a **fixed window width** yet **unstable server clocks** can still produce both false rejections and acceptance of stale requests. Timestamp freshness is security **dependent on trustworthy time**.

### 8.2. Clock Steps and Leap Seconds

In real systems, UTC/POSIX time sources can be adjusted due to time sync, leap-second handling, or infrastructure provider policies. Unix epoch seconds contain no local timezone, yet can still be affected by **wall-clock steps** when a host adjusts its clock. If a verifier clock steps backward, an expired timestamp can temporarily fall back inside that node's window.

A nonce store with TTL from claim time blocks requests already accepted once, yet **does not protect** stolen requests never claimed before the clock jumped. Combine **clock sync, step monitoring, max processing age controls, and nonces**.

Do not write custom leap-second conversion algorithms unless required. Use standard time APIs, one consistent unit, and test suites covering expected clock anomalies in your deployment environment.

### 8.3. Safely Measuring Timestamp Skew

Once the verifier confirms a valid HMAC, it can measure:

```text
signedAgeSeconds = serverNowSeconds - signedTimestampSeconds
```

A positive number means the timestamp is **behind the server** (aged request); negative means the timestamp is **ahead of the server**. However, this value combines:

- Clock skew between client and server.
- Transit delay between client signing and server verification.
- Queue, TLS/gateway, body upload, or scheduling time.
- Time configuration on both sides.

Thus it is not a **pure clock offset** measurement. Accurate offset measurement requires independent time-sync telemetry. When computing request age, also bound integers and reject overflow/malformed formats before subtracting.

Useful metrics:

| Metric/telemetry | Usage |
| --- | --- |
| `hmac_timestamp_rejected_past_total` | Tracks stale requests by client class/route without leaking secrets. |
| `hmac_timestamp_rejected_future_total` | Detects fast device/SDK/server clocks or unit mismatches. |
| `hmac_signed_age_seconds` on valid-HMAC requests | Distribution of sign→verify duration, exposing tail latency. |
| `hmac_replay_nonce_rejected_total` | Monitors replay attempts and buggy SDK retries reusing nonces. |
| `clock_offset_seconds` from time-sync agent | Verifies host/verifier clock drift. |
| `nonce_store_error_total`, `nonce_store_latency_seconds` | Measures availability and performance of replay protection. |
| `hmac_invalid_signature_total` | Separates MAC errors from timestamp/nonce errors internally. |

Never log **shared secrets**, HMAC key material, sensitive raw bodies, or full headers carrying credentials. Use request/correlation IDs and internal reason codes for investigation. Especially avoid returning "key ID exists, MAC valid, yet timestamp off by 31 seconds" to unauthenticated requests when doing so creates an unnecessary oracle.

### 8.4. Processing Budgets, Queues, and Late Operations

The timestamp window **is not an unlimited execution license** after a request passes middleware. If the server accepts a request at the gateway at 10:00 yet queues it for backend execution at 13:00, additional design is needed:

- Cap maximum elapsed time between **HTTP authentication** and side-effect execution.
- Bind authenticated principal, method, resource, and payload into trusted internal messages.
- If a queue has consumers in another system, establish dedicated internal message authentication/expiration; never carry hours-old HTTP HMACs forward and treat them as still fresh.
- For payouts/orders/jobs, enforce business authorization at execution time, idempotency, and business state checks.

Reasonable freshness checks at ingress still need a **business deadline** if requests can sit buffered for too long before causing side effects.

## 9. Proxies, Gateways, and Timestamp Trust Boundaries

### 9.1. Which Side Signs the Timestamp, Which Side Checks It?

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as API Gateway
    participant V as HMAC Verifier
    participant N as Shared Nonce Store
    participant B as Business Service
    C->>C: Get epoch seconds + fresh nonce, build canonical
    C->>G: Request with X-Timestamp and X-Signature
    Note over G: May rewrite URI, alter body/headers, or buffer
    G->>V: Method + target + headers + body at trust boundary
    V->>V: Clock.serverNow, window, registry, canonical + HMAC
    alt Outside window / invalid MAC
        V-->>C: Reject per policy
    else Valid HMAC + window
        V->>N: Atomic claim nonce with proper TTL
        alt Nonce already used
            N-->>V: Replay
            V-->>C: Reject
        else Claim succeeded
            N-->>V: OK
            V->>B: Authenticated principal + semantically valid data
            B->>B: Authorization on tenant/resource
        end
    end
```

**Gateway verifies HMAC:** If the edge acts as both verifier and authentication boundary, the gateway uses **its own clock** to check the window and claim the nonce in the shared datastore. The backend receives principal/operation over a protected internal channel; the gateway strips Internet-declared principal headers. If the backend needs additional time-bound policy, evaluate against gateway-bound data rather than trusting arbitrary client headers.

**Backend verifies HMAC:** Proxies/gateways must preserve **signed fields** (method, raw target, Content-Type, body bytes, timestamp, nonce), or pass original values via tamper-proof internal metadata. If the gateway rewrites the raw URI before the backend constructs canonical, the MAC fails even when the timestamp is valid. The backend must not implicitly trust `X-Original-URI` or `X-Forwarded-*` sent externally.

**May a gateway "fix" `X-Timestamp`?** No, unless the gateway is a signer holding the right secret and the contract permits re-signing. Changing the timestamp header alone invalidates the old MAC. A gateway designed as an **authorized re-signer** must have its own identity/key, clear trust boundary, and audit trail; that constitutes a **new request** with new credentials/semantics, not default proxy behavior.

### 9.2. Time Across Layers Is Not a Single Value

Distinguish:

- `X-Timestamp`: **client-signed** timestamp, representing when the signed attempt was created.
- `serverNow`: actual time at the **verifier** when enforcing freshness policy.
- `X-Request-Start` or similar metadata: **intermediary** timestamps potentially added by proxies/frameworks, not inherently signed time.
- Business record timestamps: when transactions were created/committed, set by business systems.
- HTTP response `Date`: response timestamp per HTTP semantics, distinct from the client-signed request timestamp.

Never take timestamps from access logs or client-sent `X-Forwarded-*` headers to substitute for `serverNow`.

### 9.3. Performance Optimization Without Weakening Security

In systems handling large files or high request rates, checking **format**, size limits, and timestamp window early can save CPU when a request is clearly expired. However:

- Unauthenticated timestamps prior to MAC must never establish an authenticated principal.
- Never claim the nonce before HMAC to prevent attackers from poisoning the nonce store.
- Never skip HMAC merely because the timestamp is "close to now".
- Never skip body hashing if the body is part of the canonical contract.
- Never widen the window to mask proxy bugs or SDKs signing before backoff waits.
- Rate-limit by client/network at appropriate boundaries to curb invalid-signature or large-body abuse.

A common order is **input limits → parse format & check window → look up active key → hash body/build canonical/verify HMAC → claim nonce → build principal → authorize → execute**, though cheap checks can be ordered per threat model. Decisions that might reveal key/registry existence must be controlled by error and rate-limit policies.

## 10. Retries, Key Rotation, and Authorization When Timestamps Change

### 10.1. Re-Sign After Backoff, Never Resend Stale Headers

Example:

```text
Attempt 1:
  X-Timestamp = T1
  X-Nonce = N1
  X-Signature = HMAC(keyA, canonical(..., T1, N1))

Network timeout; client waits backoff + Retry-After.

Attempt 2:
  X-Timestamp = T2 (sampled at retry, possibly same integer second as T1)
  X-Nonce = N2 (fresh, distinct from N1)
  X-Signature = HMAC(keyA, canonical(..., T2, N2))
```

For side-effecting operations (e.g., creating orders or payouts), a retried request with a fresh nonce is a **new attempt** and can pass anti-replay. The server needs **business idempotency** (e.g., a signed Idempotency-Key storing results per principal/operation) so losing the first response never creates a duplicate order/transaction.

Never auto-retry arbitrary POSTs unless the backend supports idempotency or status lookup, because a timeout does not prove the request failed to commit. `Retry-After` only signals when to retry, not permission to duplicate business side effects.

### 10.2. Timestamps and Key Rotation

During a secret rotation:

```text
Attempt A: clientId=C, keyId=key-old, timestamp=T1, MAC1
Attempt B: clientId=C, keyId=key-new, timestamp=T2, MAC2
```

The server must:

- Look up keys by **(clientId, keyId)**, verifying ownership of principal and audience.
- Accept only `ACTIVE` or `RETIRING` keys within a bounded transition window per policy.
- Reject `REVOKED` keys even if a MAC with the old secret still matches mathematically and the timestamp lies inside the window.
- Never use the timestamp window to extend the **lifetime of a revoked key**.
- Generate new secrets **independently**, rather than renaming the key ID or re-encoding the old secret.

When retrying the same logical operation across rotation, the backend should scope Idempotency-Key by **authenticated client principal/audience/operation** rather than key ID alone, preventing a key change from starting a new operation. Current authorization must still be checked before returning sensitive results.

### 10.3. Authentication Does Not Replace Authorization

A valid client holding the shared secret can sign a fresh request with current timestamp and new nonce for:

```http
POST /v1/orders?tenant=merchant-99 HTTP/1.1
X-Client-Id: orders-service-prod
X-Timestamp: <current-signed-epoch-seconds>
X-Nonce: <fresh-signed-nonce>
X-Signature: <valid-mac-for-this-request>
```

If the credential is permitted only on `merchant-42`, **valid MAC, valid window, and unused nonce** do not grant access to `merchant-99`. The server must resolve principal/scopes from the registry, verify the actual tenant and resource, and enforce authorization—e.g., returning `403 Forbidden` per API policy.

Timestamp protection is part of **request authentication**, not proof of data ownership.

## 11. Time Window Test Matrix

With `time-window-v1`, fix `serverNow=1700000000`, `P=300`, `F=60`. Tests must cover **timestamp grammar**, **MAC**, **nonce**, and **business state**.

| Test case | Value / variant | Expected outcome |
| --- | --- | --- |
| Current time | `t=1700000000`, valid MAC, fresh nonce | ACCEPTED if credential/schema pass. |
| Past boundary | `t=1699999700` | Accepted at exact −300s boundary. |
| Past beyond boundary | `t=1699999699` | OUTSIDE_WINDOW (−301s). |
| Future boundary | `t=1700000060` | Accepted at exact +60s boundary. |
| Future beyond boundary | `t=1700000061` | OUTSIDE_WINDOW (+61s). |
| Timestamp with `+` sign | `+1700000000` | Rejected by grammar. |
| Timestamp with leading zero | `01700000000` | Rejected as non-canonical per contract. |
| Milliseconds timestamp | `1700000000000` | Rejected: wrong unit/wrong grammar. |
| ISO timestamp | `2023-11-14T...` | Rejected: wrong format. |
| Empty/missing timestamp header | No `X-Timestamp` | Rejected by input/contract. |
| Duplicate timestamp headers | Two `X-Timestamp` | Rejected; do not pick first/last arbitrarily. |
| Alter timestamp post-signing | Change `t` keeping old MAC | BAD_SIGNATURE even if new timestamp is in window. |
| Alter nonce post-signing | Change `nonce` keeping old MAC | BAD_SIGNATURE. |
| Alter URI/body post-signing | Old signature, new payload | BAD_SIGNATURE/body mismatch. |
| Resend entire request | Same timestamp/nonce/MAC | REPLAYED after prior successful claim. |
| Replay near expiry | Same nonce at `now=t+P` | Still blocked by TTL from earliest claim. |
| Insufficient TTL | `P=300, F=300, TTL=300` | Test exposes replay risk after nonce expiry; must raise TTL. |
| Claim nonce on two instances | Send identical attempt concurrently | At most one atomic claim accepted. |
| Nonce store outage | Cannot guarantee uniqueness | Fail closed per policy; do not process as fresh request. |
| Slow client clock | Timestamp older than `P` | Reject; fix clock sync rather than dropping check. |
| Fast client clock | Timestamp greater than `now+F` | Reject; check NTP/time sync and SDK. |
| Gateway buffers body too long | Body completed after timestamp expired | Reject or enforce clear deadline boundaries; never widen window infinitely. |
| Gateway modifies `X-Timestamp` | Timestamp changed while signature old | HMAC fails. |
| Gateway rewrites URI | Canonical target changed | HMAC fails; do not "fix" by dropping URI signing. |
| Retry with new nonce | Same operation, current timestamp, new HMAC | Passes anti-replay if valid; business idempotency prevents duplicate processing. |
| Key `REVOKED` | MAC matches old secret, timestamp still fresh | Rejected due to credential state. |
| Unauthorized tenant | Valid MAC/timestamp/nonce | Authentication may pass; authorization rejects. |

### 11.1. Cross-Language Test Vectors

To ensure Java, Go, Node.js, or other SDKs produce identical signatures, publish **fixed test vectors with a dummy secret**:

- Method, raw request-target, Content-Type, exact body bytes, Base64URL SHA-256 body hash.
- Client ID, key ID, audience, timestamp, and nonce as raw bytes/Base64URL.
- **11-line UTF-8** canonical request, LF with no trailing LF.
- Raw HMAC-SHA256 MAC (hex), Base64URL signature, and expected outcome.
- Boundary test suite keeping `serverNow` fixed, and suite keeping signed timestamp fixed while moving `serverNow`.
- Rejection vectors: tampered signed timestamp, wrong unit/grammar, out-of-window, nonce replay, revoked key, unauthorized tenant.

Crucially, identical canonical bytes must yield identical HMACs **regardless of OS timezone**. When timestamps fail, separate **client/server clock** issues from **format/canonical byte** and **credential** errors.

## 12. Practice Exercise

Design an API `POST /v1/orders?tenant={tenantId}` protected by HMAC-SHA256 with a freshness policy:

1. **Define schema:** timestamp is canonical decimal Unix epoch seconds; method, raw URI, Content-Type, exact body bytes, and client/key IDs per `time-window-v1`. Forbid duplicate headers and unsupported encodings.
2. **Generate credentials and nonces:** strong HMAC secret, e.g., 32 CSPRNG bytes; new 16-byte CSPRNG nonce per attempt. Never transmit raw secrets over HTTP.
3. **Write Java signer:** use `Instant.now(clock).getEpochSecond()`, hash body via SHA-256, construct 11-line canonical request, and compute HMAC-SHA256; send `X-Timestamp`, `X-Nonce`, and unpadded Base64URL signature.
4. **Write verifier:** parse timestamp strictly, compute `now` via server `Clock`, compare against `now-300 <= t <= now+60` with explicit bounds; build canonical from actual received request, strictly decode MAC, and compare with `MessageDigest.isEqual`.
5. **Add nonce store:** shared multi-node atomic put-if-absent, scoped by audience/principal/nonce; TTL **at least 370 seconds** for the example policy (adjust margin for operational conditions), claimed post-MAC.
6. **Test boundaries:** with `Clock.fixed`, test timestamps at `now-301`, `now-300`, `now+60`, `now+61`. Write parameterized time tests without `Thread.sleep`.
7. **Test from fixed-timestamp perspective:** pick a timestamp `t` and move the server clock to `t-61`, `t-60`, `t+300`, `t+301` to confirm the same invariant.
8. **Test replay:** resend the exact old request and send the same nonce concurrently to two different verifiers. Ensure only one request claims the fresh nonce.
9. **Measure skew and latency:** simulate two fast/slow clients, add gateway and upload delays; observe post-HMAC signature age and configure alerts.
10. **Test retry:** simulate a lost response after server commit; client re-signs after backoff with new timestamp/nonce while preserving Idempotency-Key for the same operation. Ensure only one logical order record is created.
11. **Test key rotation:** old/new keys, `ACTIVE`/`RETIRING`/`REVOKED` states; confirm a valid timestamp never validates a revoked key.
12. **Test authorization:** client holds valid signature and timestamp yet is authorized only for `merchant-42`; requests targeting `merchant-99` must be denied per policy.
13. **Test clock incidents:** simulate server clock jumping forward/backward, two skewed nodes, and expiring nonce TTLs; assess replay/false-rejection risks and operational runbooks.

**Self-assessment questions:**

- Why does signing the timestamp prevent time tampering yet **fail to prevent replay** inside the same window?
- With `past=300s` and `future=60s`, across which `serverNow` interval is a request with timestamp `t` accepted?
- Why must nonce TTL consider `past + future` rather than `past` alone?
- With inclusive bounds, are timestamps at exactly `now-300` and `now+60` accepted?
- Why cannot `System.currentTimeMillis()` be placed directly into `X-Timestamp` in an epoch-seconds contract?
- If client and server both use UTC yet differ by 40 seconds, does changing timezone solve it?
- Why must the server not replace the request timestamp with `now` before computing HMAC?
- When retrying within the same second, must the timestamp differ, and how must the nonce change?
- When a key is revoked, is a request with valid MAC and valid timestamp authenticated?
- Why does a request authenticated at the gateway in the morning not inherently retain permission to cause side effects in a worker queue hours later?
- When MAC/timestamp/nonce are valid for an unauthorized tenant, which step must reject?

## 13. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** HMAC foundations with shared secrets and signed data.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** Unpadded Base64URL for nonces, body hashes, and MACs.
- **RFC 9110 — HTTP Semantics:** methods, request targets, HTTP Date, Retry-After, and HTTP semantics; note the example chooses epoch-seconds `X-Timestamp` rather than HTTP-date.
- **RFC 5905 — Network Time Protocol Version 4:** reference background on time synchronization; specific sync setups depend on infrastructure.
- **Java SE API — `java.time.Instant`, `java.time.Clock`, `java.time.ZoneOffset`:** obtaining epoch seconds and injecting testable clocks.
- **Java SE API — `java.security.SecureRandom`, `java.security.MessageDigest`, `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`:** CSPRNG nonces, SHA-256, and HMAC-SHA256.
- **Integration protocol/API documentation:** every provider defines different timestamp formats, allowed windows, anti-replay rules, and retry policies; follow the real contract rather than assuming the `time-window-v1` policy from this lesson.

**Conclusion:** A **time window** bounds how "fresh" a signed HTTP request must be, yet does not prove identity or block replays of unexpired requests by itself. Sign the timestamp with the canonical request, measure it against a synchronized server clock, define past/future bounds unambiguously, and retain nonces long enough to span the **entire lifetime a timestamp can be accepted**. Combined with HMAC over a valid secret, gateway trust boundaries, key rotation, retry/idempotency, and resource-level authorization, the system can process signed requests safely.
