# Adding a Timestamp

## 1. Why add a timestamp when signing an HTTP request with HMAC?

In HTTP request authentication using **HMAC (Hash-based Message Authentication Code)**, client and server share a secret. The client builds a **canonical request** from agreed-upon HTTP components and signs it with HMAC; the server uses the matching secret to recompute and compare the signature.

If you sign only method, URI, headers, and body, a valid request can **remain valid when re-sent repeatedly**. An attacker needs no knowledge of the secret to copy an observed HTTP request and its signature. This is a **replay attack**—for example, repeating a payment-creation request.

Adding a **timestamp** places the **signing time** into the request **and directly into the HMAC-protected input**. The server can then reject requests that are too old or too far in the future.

```text
Sender generates timestamp T
        |
        v
Canonical request = method + URI + signed headers
                  + timestamp T + nonce N + body hash
        |
        v
HMAC(sharedSecret, canonical request)
        |
        v
Send request + T + N + signature
        |
        v
Server independently builds canonical request and HMAC
        |
        v
Check timestamp window + unused nonce
        |
        v
Establish principal, authorize, execute business logic
```

The lesson **"Adding a Timestamp"** belongs to the **Signing Requests** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module as a whole designs HMAC HTTP authentication with shared secrets and canonical requests containing method, URI, headers, or body per signing contract; learners practice signature verification, timestamp/nonce anti-replay, key rotation management, proxy/gateway testing, and separating authentication from authorization.

**Important note:** a timestamp **limits the time window** during which a request can be accepted, yet **does not by itself stop replays within that window**. Effective replay protection also requires a **signed nonce**, an **atomic server-side replay store**, plus retry and idempotency policies.

## 2. Distinguishing timestamp, nonce, signature, and idempotency key

These four concepts often appear together yet answer different questions:

| Component | Question it answers | Role | Limitation |
| --- | --- | --- | --- |
| **Timestamp** | "When does the request claim to have been signed?" | Bounds request age | Replays within the time window still carry a valid timestamp |
| **Nonce** | "What is the unique ID of this transmission?" | Detects previously accepted requests | Needs a sufficiently consistent store; must be signed |
| **HMAC signature** | "Does the sender hold the valid secret and is signed data intact?" | Authenticates key holder and protects integrity | Grants no permissions and has no replay memory |
| **Idempotency key** | "Which attempts belong to the same business intent?" | Prevents re-executing actions like creating a payment | Replaces neither HMAC nor nonce; needs separate result storage policy |

Example:

```text
Send 1:
  POST /v1/payments
  timestamp = T1
  nonce     = N1
  signature = S1
  idempotencyKey = PAY-O42

Attacker replays exact request:
  timestamp = T1
  nonce     = N1
  signature = S1
  idempotencyKey = PAY-O42

Legitimate client retry after timeout:
  timestamp = T2
  nonce     = N2
  signature = S2
  idempotencyKey = PAY-O42
```

In the verbatim replay, both timestamp and HMAC remain valid. The server must detect that **nonce N1 was already used** to block the duplicate. In the legitimate retry, fresh nonce N2 allows a new delivery attempt; the **idempotency key** tells the payment layer this is the same business intent, avoiding a duplicate transaction.

If `Idempotency-Key` is passed as a header and affects business behavior, include it in the signing contract or protect it with an equivalent trusted binding.

## 3. Choosing a consistent timestamp format

Time can be represented in many formats, yet **formats must never be mixed casually when computing HMAC**. A clear contract commonly selects **Unix timestamp in seconds**, encoded as an **ASCII decimal integer**.

Example:

```http
X-Timestamp: 1795856400
```

Rules for this lesson's illustrative **HMAC-SHA256-V1** contract:

1. `X-Timestamp` is **Unix epoch seconds** — seconds elapsed since 1970-01-01T00:00:00Z.
2. The string contains only ASCII digits `0-9`, with **no `+` sign**, `-` sign, whitespace, fractional part, or timezone suffix.
3. **No leading zeros** on multi-digit values; canonical representation produced by `Long.toString(epochSeconds)`.
4. The value must parse as `long` and fall within the server's permitted time window.
5. The server must **read the timestamp from the actually received request**, never taking a timestamp from an untrusted gateway/client side channel.
6. The timestamp string enters the canonical request under a fixed lowercase field name, e.g., `x-timestamp:1795856400`.
7. The header must appear **exactly once**; duplicates, empty values, or invalid syntax are rejected.

### 3.1. Unix seconds, not milliseconds

In Java:

```java
import java.time.Instant;

long seconds = Instant.now().getEpochSecond(); // Unix seconds
long millis = System.currentTimeMillis();      // Unix milliseconds
```

At the same instant, milliseconds are roughly **1,000 times** larger than seconds. If a client sends milliseconds while the server expects seconds, the request looks far into the future.

```text
Correct for the illustrative format:
  X-Timestamp: 1795856400

Wrong under a seconds contract:
  X-Timestamp: 1795856400000
```

Never auto-detect by digit count and "divide by 1,000 if it looks long." Guessing units makes the protocol ambiguous and adds hard-to-test variants. Moving from seconds to milliseconds requires a **new signing contract version** or an explicit migration agreement.

### 3.2. Timezones and system clocks

Unix timestamps are anchored to the **UTC epoch**, carrying no local timezone in the string. A sender in Vietnam and a server elsewhere compute the **exact same second count** at the same instant.

In Java, use `Instant.now(clock).getEpochSecond()`. Avoid `LocalDateTime.now().toString()` or locale-specific date formats because two machines can format them differently. **Accurate clocks** remain an operational prerequisite: if system time drifts too far, legitimate requests get rejected.

### 3.3. Never treat the client's timestamp as trusted ground truth

The timestamp is **self-declared** by the client. Signing it with HMAC prevents anyone without the secret from **altering the timestamp while keeping the signature valid**, yet it does not prove the client's clock is accurate. A client holding the secret can still sign any timestamp; the server must use **its own trusted clock** to evaluate the acceptance window.

## 4. The timestamp must be inside the canonical request

Suppose a contract signs only:

```text
POST
/v1/payments
merchantId=m-42
<body-sha256>
```

and the client later adds:

```http
X-Timestamp: 1795856400
```

If the timestamp is **not included in canonical bytes**, an attacker can edit the header to a fresh timestamp **without invalidating the HMAC**. Server-side timestamp checks then fail to block "refreshed" replays of old requests.

**Proper design:** put the timestamp into the canonical string before calling `Mac.doFinal(...)`:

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
<body-sha256-hex>
```

The lowercase header name `x-timestamp`, colon `:`, line position, and UTF-8 encoding must match between sender and verifier. Use **LF** (`\n`) between lines and no trailing LF when specified by the contract.

Changing a single timestamp digit from `1795856400` to `1795856401` while **keeping the old signature** changes the canonical bytes and invalidates the HMAC.

### 4.1. Why sign nonce and key ID as well?

- **Nonce:** if the nonce were unsigned, an attacker could replace `N1` with `N2` on an old request to slip past the replay store without recomputing the signature.
- **Key ID:** if key ID selects the verification secret, key selection must be bound to the client and contract; never let an attacker steer key/algorithm choice via an unprotected field.
- **Client ID:** initially only a lookup hint, not an authenticated principal. The server establishes identity only after HMAC matches an active secret belonging to that client.

A timestamp is a **signed field**, not a standalone security control operating independently of the rest.

## 5. Request acceptance time window

A server cannot require timestamps to **match the exact current second**, because it must tolerate network latency, load balancers, queues, and small client–server clock skew.

An illustrative policy:

- Requests must be **no older than 300 seconds** relative to the server clock.
- Requests may carry a timestamp **at most 60 seconds ahead** of the server clock.
- These two bounds are **operational examples**, not mandatory standards for every API.

Condition:

\[
t_{\text{server}} - 300 \le t_{\text{signed}} \le t_{\text{server}} + 60
\]

Example table when server time is fixed at `1795856400`:

| Signed timestamp | Offset | Result |
| --- | --- | --- |
| `1795856100` | Exactly 300 seconds old | Accepted **for time** |
| `1795856099` | 301 seconds old | Rejected |
| `1795856399` | 1 second old | Accepted for time |
| `1795856400` | Matches server | Accepted for time |
| `1795856460` | Exactly 60 seconds in future | Accepted for time |
| `1795856461` | 61 seconds in future | Rejected |

**"Accepted for time" does not mean the request is accepted.** HMAC, nonce, key status, authorization, and business validation must still succeed.

### 5.1. How wide should the window be?

A tight window shrinks the interval during which a stolen request can be replayed, yet risks rejecting legitimate requests under clock drift or slow networks. A wide window improves tolerance yet **extends the replay window** if the nonce store fails or is bypassed.

Consider:

- Real latency from sender to verifier, including retries and queuing.
- Monitored clock skew across clients, gateways, and servers.
- Endpoint sensitivity (payments, transfers, configuration changes).
- Operational capacity and retention duration of the replay store.
- Product requirements around retries and idempotency.

Never widen the window indefinitely to mask clock-sync failures. Use clock synchronization such as NTP appropriate to the environment, monitor **clock offset**, and alert on drift.

### 5.2. Why avoid unconditional `Math.abs(now - timestamp)`?

The `long` type is bounded; subtracting extreme values can overflow. With **untrusted** HTTP inputs, validate syntax and parseable range first. Comparing against **upper/lower bounds** such as `timestamp < now - maxPastAge` or `timestamp > now + maxFutureSkew` is readable and safe when `now` is within normal bounds.

In production code, guard against overflow if supporting extreme timestamps or use bounded time arithmetic. Either way, **never accept timestamp inputs with `+`, `-`, or out-of-range numbers** and bypass time checks.

## 6. HMAC-SHA256-V1 signing contract with timestamp

To provide verifiable data, pick a fixed sample endpoint:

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

**This is a test fixture**, not a reusable production HTTP request. The fixed timestamp, all-`A` nonce, and test key below must be used **only** for compatibility testing.

Illustrative V1 contract:

| Attribute | Value |
| --- | --- |
| HTTP method | `POST` |
| Public raw path | `/v1/payments` |
| Raw query | `merchantId=m-42` |
| Signed headers | `Content-Type`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce` |
| Timestamp | ASCII Unix seconds, **exactly one value** |
| Nonce | 16 random bytes, unpadded Base64URL to 22 chars |
| Body hash | `SHA-256` over UTF-8 JSON bytes **actually sent** |
| HMAC | `HmacSHA256`, full **32-byte** output |
| Signature encoding | Standard padded Base64, **44 chars** ending in `=` |
| Canonical encoding | UTF-8, 10 lines joined by LF, no trailing LF |

The body is exactly **51 bytes**, with no trailing LF, and lowercase hex SHA-256:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

The **10-line** canonical request:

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

Using a 32-byte ASCII test secret:

```text
0123456789abcdef0123456789abcdef
```

HMAC-SHA-256 (padded standard Base64) for the canonical request above:

```text
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=
```

This value is a **golden vector** for comparing implementations on identical canonical bytes. When the timestamp changes while nonce/body/URI/key stay the same, the canonical content changes, so HMAC must be recomputed; **never reuse the old signature**.

### 6.1. Why use static vectors to test timestamps?

A fixed test vector verifies **determinism of encoding and HMAC**. It does not test whether a request is "fresh" at the moment the test runs.

To test time-window policies, inject **`Clock.fixed`** setting the simulated server clock relative to the fixture timestamp. Never compare a static timestamp against the live wall clock in a unit test; otherwise the test will start failing over time even though HMAC remains correct.

## 7. Java 17: generating timestamp and nonce before signing

In Java, inject **`java.time.Clock`** so code stays deterministically testable. In production use `Clock.systemUTC()`; in unit tests use `Clock.fixed(...)`.

```java
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;

Clock clock = Clock.systemUTC();
SecureRandom random = new SecureRandom();

String timestampSeconds =
        Long.toString(Instant.now(clock).getEpochSecond());

byte[] nonceBytes = new byte[16]; // 128 bits
random.nextBytes(nonceBytes);
String nonce = Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(nonceBytes);

// timestampSeconds and nonce must enter the canonical request
// before computing HMAC and attaching them to the HTTP request.
```

**Mandatory ordering:** timestamp and nonce are generated **before** constructing the canonical request. Never compute HMAC first and then attach `X-Timestamp` to the header. Never use `Random` or timestamps as nonces when unpredictability and collision resistance are required; use a cryptographic randomness source like `SecureRandom`.

### 7.1. Choosing when to capture the timestamp

The sample protocol defines the timestamp as **when signing is prepared for transmission**, not when the business intent was created or when the JSON body was first serialized.

If a job waits in a queue:

```text
10:00:00  Create payment intent
10:00:01  Serialize body
10:15:00  Worker pops job from queue
10:15:01  Generate fresh timestamp + nonce, sign, and send
```

Do not use **10:00:00** to sign a request actually sent at **10:15:01** when the window is only 300 seconds. Queue the **business intent**, and generate the **transport signature** right before sending. On retry, re-sign per policy rather than reusing an expired signature.

### 7.2. Canonicalize once from the exact data being sent

Use **one immutable body byte sequence** for both hashing and sending the HTTP request. Method, path/query, signed headers, timestamp, and nonce must be the **final values** actually transmitted by the HTTP client.

An interceptor altering a header or a proxy rewriting the URI **after signing** causes sender and verifier canonical requests to diverge. Such failures can look like timestamp errors even when the real culprit is a modified method, URI, header, or body.

## 8. Java 17: request signing utility with timestamp

To illustrate the flow from timestamp to HMAC, we build a utility for **one fixed endpoint** `POST /v1/payments?merchantId=m-42`. Pinning the endpoint keeps the lesson focused on timestamps; this is **not a general-purpose SDK** for arbitrary URIs.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class TimestampedHmacV1 {

    public record Parts(
            String method,
            String rawPath,
            String rawQuery,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodyBytes) {

        public Parts {
            Objects.requireNonNull(bodyBytes, "bodyBytes");
            // Snapshot prevents caller from mutating array after signing setup.
            bodyBytes = bodyBytes.clone();
        }

        @Override
        public byte[] bodyBytes() {
            return bodyBytes.clone();
        }
    }

    private TimestampedHmacV1() {}

    public static String canonical(Parts p)
            throws GeneralSecurityException {
        Objects.requireNonNull(p, "parts");

        // Illustrative endpoint contract; do not accept
        // arbitrary paths/queries blindly.
        if (!"POST".equals(p.method())
                || !"/v1/payments".equals(p.rawPath())
                || !"merchantId=m-42".equals(p.rawQuery())
                || !"application/json".equals(p.contentType())) {
            throw new IllegalArgumentException(
                    "Request differs from HMAC-SHA256-V1 endpoint");
        }
        if (!validId(p.clientId()) || !validId(p.keyId())
                || !validTimestampSyntax(p.timestamp())
                || p.nonce() == null
                || !p.nonce().matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Invalid signed metadata");
        }

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(p.bodyBytes()));

        return String.join("\n",
                "HMAC-SHA256-V1",
                p.method(),
                p.rawPath(),
                p.rawQuery(),
                "content-type:" + p.contentType(),
                "x-client-id:" + p.clientId(),
                "x-key-id:" + p.keyId(),
                "x-timestamp:" + p.timestamp(),
                "x-nonce:" + p.nonce(),
                bodyHash);
    }

    public static byte[] rawHmac(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonical, "canonical");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Missing secret");
        }
        // Create a local Mac per call; never share mutable state.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(Parts p, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getEncoder()
                .encodeToString(rawHmac(secret, canonical(p)));
    }

    public static boolean validTimestampSyntax(String text) {
        // Disallow '+'/'-'/whitespace/decimal/leading zero.
        // Max 12 digits is an illustrative cap preventing long overflow.
        return text != null && text.matches("0|[1-9][0-9]{0,11}");
    }

    private static boolean validId(String id) {
        return id != null && id.matches("[A-Za-z0-9._-]{1,80}");
    }
}
```

Design notes:

- `Parts` snapshots `bodyBytes`; the bytes sent over HTTP must come from that **same snapshot**.
- `canonical` validates timestamp syntax yet **does not determine whether the timestamp is fresh**; that is the verifier's job using the server clock.
- `sign` uses the timestamp and nonce already inside `Parts`, never silently generating another timestamp mid-process.
- `Mac` and `MessageDigest` are created per calculation. Never store a shared `Mac` in a Spring singleton.
- `validTimestampSyntax` checks numeric syntax only; it proves neither currency nor client trustworthiness.
- Never reuse this template for other endpoints without defining matching **canonical URI, signed headers, body, and version contracts**.
- Secrets must be provisioned and held by trusted backends. Never embed long-lived shared secrets in browser JavaScript.

### 8.1. Integrating the utility with Java HttpClient

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;

byte[] bodyBytes = (
        "{\"orderId\":\"O-42\",\"amount\":250000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

Clock clock = Clock.systemUTC();
String timestamp =
        Long.toString(Instant.now(clock).getEpochSecond());

byte[] randomNonce = new byte[16];
new SecureRandom().nextBytes(randomNonce);
String nonce = Base64.getUrlEncoder()
        .withoutPadding().encodeToString(randomNonce);

TimestampedHmacV1.Parts parts = new TimestampedHmacV1.Parts(
        "POST", "/v1/payments", "merchantId=m-42",
        "application/json", "client-42", "key-demo-01",
        timestamp, nonce, bodyBytes);

// secretBytes retrieved from secret manager for client/key ID.
String signature = TimestampedHmacV1.sign(parts, secretBytes);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test"
                + "/v1/payments?merchantId=m-42"))
        .header("Content-Type", parts.contentType())
        .header("X-Client-Id", parts.clientId())
        .header("X-Key-Id", parts.keyId())
        .header("X-Timestamp", parts.timestamp())
        .header("X-Nonce", parts.nonce())
        .header("X-Signature", signature)
        .POST(HttpRequest.BodyPublishers.ofByteArray(parts.bodyBytes()))
        .build();
```

This is a **sender snippet** and does not perform network I/O in this lesson. It passes `parts.bodyBytes()` for both hashing and HTTP transmission, avoiding double JSON serialization after signing. `key-demo-01` is only an illustrative key ID; production must use an active key ID paired with its corresponding secret.

If an SDK automatically redirects, retries, rewrites host/path, changes `Content-Type`, or gzips bodies, ensure signing runs **after any allowed transformations**. Never send a transformed request carrying the signature of the old data.

## 9. Java 17: verifying timestamps on the server side

A timestamp is **untrusted input before HMAC verification**. The server may use syntax/time checks to reject obviously impossible requests early, yet treats a timestamp as **authenticated** only after HMAC passes.

A validator made testable via `Clock`:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class TimestampWindow {
    public static final long MAX_PAST_AGE_SECONDS = 300L;
    public static final long MAX_FUTURE_SKEW_SECONDS = 60L;

    private TimestampWindow() {}

    public static boolean isAccepted(String signedTimestamp,
                                     Clock serverClock) {
        Objects.requireNonNull(serverClock, "serverClock");
        if (!TimestampedHmacV1.validTimestampSyntax(signedTimestamp)) {
            return false;
        }

        long timestamp = Long.parseLong(signedTimestamp);
        long now = Instant.now(serverClock).getEpochSecond();

        // Applied to realistic system times; avoids abs(now - timestamp)
        // on arbitrary long inputs.
        return timestamp >= now - MAX_PAST_AGE_SECONDS
                && timestamp <= now + MAX_FUTURE_SKEW_SECONDS;
    }
}
```

In production, systems operate near current epoch seconds so `now ± 300` stays safely within `long`; if extreme timestamps must be supported, use overflow-safe arithmetic. `validTimestampSyntax` caps length at 12 digits in this profile, preventing arbitrary inputs from overflowing when parsed.

**Two key rules:**

- Syntax and time window are **prechecks** only, not HMAC authentication. An attacker without the secret can easily send the current timestamp.
- The server must verify the **exact signed timestamp**, never replacing it with `Instant.now()` when building the canonical string; doing so causes sender and verifier to sign different messages.

### 9.1. Check timestamp before or after HMAC?

You can check the timestamp **before** HMAC to save CPU on clearly expired requests, provided no business logic runs and no nonce is recorded from an unverified request.

A logically sound flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Validate size/headers/timestamp syntax]
    B --> C{Timestamp inside window?}
    C -- No --> X[Reject]
    C -- Yes --> D[Select candidate secret by clientId/keyId]
    D --> E[Build canonical request from received data]
    E --> F[Compute HMAC and compare tags]
    F --> G{Valid signature?}
    G -- No --> X
    G -- Yes --> H[Atomic nonce reserve per principal]
    H --> I{Unseen nonce?}
    I -- No --> X
    I -- Yes --> J[Check principal permissions]
    J -- No --> Y[Deny authorization]
    J -- Yes --> K[Idempotency and business logic]
```

If a trusted clock is unavailable, the nonce store fails, or secrets cannot be loaded per policy, **never skip the corresponding check** and let the request proceed.

## 10. Timestamp + nonce: replay protection requires state

A timestamp bounds a request to `[now-300, now+60]`, yet a duplicate sent seconds later still has a valid signature.

Example:

```text
10:00:00 - Client signs request R, T=10:00:00, N=abc...
10:00:01 - Server receives R, HMAC valid, accepts nonce N
10:00:02 - Attacker replays verbatim R, same T, N, signature
10:00:02 - Timestamp still valid, HMAC still valid
10:00:02 - Nonce N already in store -> reject replay
```

The server needs a **replay store** offering an **atomic check-and-set** operation such as insert-if-absent. Pseudocode:

```text
key = "hmac-nonce:" + authenticatedClientId + ":" + nonce
accepted = atomicInsertIfAbsent(key, ttl = 420 seconds)

if not accepted:
    reject("replay")
```

The **420 seconds** figure is an illustrative parameter covering `300` seconds past + `60` seconds future + `60` seconds safety margin. Production designs must ensure the effective TTL **never expires before every verifier stops accepting that timestamp**, accounting for inter-node clock skew, processing time, and rounding policies.

### 10.1. Why is atomic insert-if-absent required?

A broken workflow:

```text
Instance A: check N absent -> true
Instance B: check N absent -> true
Instance A: write N
Instance B: write N
Both A and B execute the transaction -> replay race
```

Only an atomic operation with suitable consistency guarantees at most **one** request wins a race on the same nonce. When backed by a store like Redis, you can use a primitive like `SET key value NX EX ttl` with proper configuration; production systems must also evaluate replication/failover, durability, and consistency rather than treating a single command as a total system guarantee across all failure modes.

### 10.2. Which principal should own the nonce scope?

Once HMAC succeeds, the server has an **authenticated client identity**. Scope nonces by principal—for instance, `client-42 + nonce`—so independent clients do not collide unnecessarily.

**Do not automatically include the key ID in the replay-store key.** If a client has two active keys during rotation, scoping by `(clientId, keyId, nonce)` could allow the same nonce to be accepted again when switching keys, violating a per-client single-use nonce policy. If a protocol specifies another nonce scope, document and test it explicitly; this example uses **`(authenticatedClientId, nonce)`**.

**Never record nonces before verifying HMAC**: an attacker lacking the secret could send predictable nonces to pre-occupy slots and block legitimate requests from the sender. Once HMAC passes, storing the nonce is a server-side safeguard that must **fail closed** when the store is unavailable for sensitive operations.

### 10.3. Clock skew and nonce TTL cannot be designed in isolation

Suppose the server accepts timestamps up to **60 seconds** ahead of its clock, and allows requests up to **300 seconds** old. From the server's initial perspective, that same timestamp can remain acceptable for **360 seconds** longer. If the nonce store keeps entries for only **300 seconds from acceptance**, the nonce could expire while the request is still inside the valid window—opening a replay hole.

Therefore, compute TTL from the **remaining lifetime of the timestamp window**, or use a fixed TTL **longer than the worst-case window** plus a suitable margin, applied uniformly across all API instances.

## 11. Verifier architecture example with key resolver and nonce store

The snippet below wires the time validator into the HMAC verifier from section 8. The interfaces are supplied by the application layer; the example **does not implement Redis, a secret manager, or authorization**.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;

public final class RequestVerifierV1 {

    @FunctionalInterface
    public interface KeyResolver {
        // Returns active secret belonging to the right client/keyId only.
        byte[] resolveActiveKey(String clientId, String keyId);
    }

    @FunctionalInterface
    public interface NonceStore {
        // Must be atomic insert-if-absent, sufficiently consistent
        // across API instances, with a real TTL.
        boolean reserve(String authenticatedClientId,
                        String nonce, long ttlSeconds);
    }

    private RequestVerifierV1() {}

    public static boolean verify(
            TimestampedHmacV1.Parts parts,
            String signatureHeader,
            Clock serverClock,
            KeyResolver keys,
            NonceStore nonces)
            throws GeneralSecurityException {

        // Step 1: syntax and time window.
        if (!TimestampWindow.isAccepted(
                parts.timestamp(), serverClock)) {
            return false;
        }

        // Step 2: select candidate secret. clientId/keyId before HMAC
        // remain unauthenticated hints.
        byte[] secret = keys.resolveActiveKey(
                parts.clientId(), parts.keyId());
        if (secret == null || secret.length == 0) {
            return false;
        }

        // Step 3: validate full 32B signature -> 44-char Base64.
        if (signatureHeader == null || signatureHeader.length() != 44) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureHeader);
        } catch (IllegalArgumentException badBase64) {
            return false;
        }
        if (received.length != 32
                || !Base64.getEncoder().encodeToString(received)
                        .equals(signatureHeader)) {
            return false;
        }

        // Step 4: server independently builds canonical bytes from real request.
        String canonical = TimestampedHmacV1.canonical(parts);
        byte[] expected = TimestampedHmacV1.rawHmac(
                secret, canonical);

        if (!MessageDigest.isEqual(expected, received)) {
            return false;
        }

        // Step 5: accept nonce only after HMAC passes.
        // Illustrative TTL must align with cluster-wide clock skew.
        return nonces.reserve(parts.clientId(), parts.nonce(), 420);
    }
}
```

**Integration layer responsibilities:**

- Before calling `verify`, extract method, raw path/query, signed headers, and **actually received raw body bytes**; enforce size limits and reject duplicate/malformed headers and ambiguous inputs.
- `Parts` must come from the **original request** at the trusted verification boundary, never from a client-supplied `X-Original-URI` header.
- If canonicalization throws on malformed input, the adapter must **reject the request**, never bypassing authentication.
- `KeyResolver` returns only keys belonging to the client within their validity window, never falling back endlessly to old secrets.
- `NonceStore.reserve` must be atomic with a real TTL. On store failure or timeout, never treat exceptions as `true`.
- Only when `verify == true` establish the **authenticated principal** and run **authorization**. A valid HMAC signature never grants permissions on another merchant.
- For real multi-route APIs, define a general signing contract; this sample **intentionally accepts only one endpoint**.

### 11.1. Delay between timestamp check and business processing

A request might pass timestamp validation at the edge gateway yet reach a business handler much later due to queuing. Define a clear **acceptance point**: typically the ingress verifier. Once authenticated and the nonce is recorded, downstream executes inside a controlled pipeline; never silently treat an aged signature as a **permanent credential** valid outside the verified request/transaction.

If multiple hops re-verify the same request, pick an explicit model: **verify once and pass the principal over a trusted channel**, or **give each hop its own contract and replay scope**. If the gateway accepts a request and records its nonce, and the backend tries to reserve the same nonce in the same store, the backend will reject it as a replay of itself.

## 12. Safe retries: new timestamp, new nonce, new signature

Timeouts can happen after the server executes the business action yet before the response reaches the client. This is critical for payments and state-mutating APIs.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant V as HMAC verifier
    participant D as Business/idempotency store
    C->>V: POST (T1,N1,S1) + Idempotency-Key: PAY-O42
    V->>V: Valid HMAC; reserve N1
    V->>D: Create payment PAY-O42
    D-->>V: Processed
    Note over C,V: Response lost, client times out
    C->>C: Generate T2,N2 and compute fresh S2
    C->>V: POST (T2,N2,S2) + same Idempotency-Key
    V->>V: Valid HMAC; reserve N2
    V->>D: Look up idempotency key
    D-->>C: Return stored transaction state, no duplicate created
```

**Never resend the exact bytes of a request carrying an old nonce** if the server already accepted it: anti-replay will block it. Instead, the sender creates a **fresh signed attempt** for the same business intent with a new timestamp and nonce. A stable **Idempotency-Key** must be inside the signed data if it affects business outcomes.

Comparison table:

| Scenario | Timestamp/nonce | Signature | Idempotency key | Desired outcome |
| --- | --- | --- | --- | --- |
| Initial attempt | `T1/N1` | `S1` | `PAY-O42` | May create transaction |
| Attacker replays verbatim request | `T1/N1` | `S1` | `PAY-O42` | Nonce store rejects |
| Intentional client retry | `T2/N2` | `S2` | `PAY-O42` | Anti-replay admits attempt; idempotency prevents duplication |
| New payment intent | `T3/N3` | `S3` | `PAY-O43` | May create a new transaction if allowed |

The **request timestamp** does not replace **business timestamps**. An order created yesterday but signed into an HTTP request right now still needs the **current signing timestamp**.

## 13. Timestamps across proxies, gateways, and distributed systems

A production topology often looks like:

```text
Partner backend (HMAC signing)
    |
    v
CDN / WAF / Load Balancer
    |
    v
API Gateway (may verify HMAC)
    |
    v
Backend verifier / service
    |
    v
Business handler + replay store
```

Common discrepancies:

| Symptom | Cause | Fix |
| --- | --- | --- |
| Client always gets "expired" | Client/server clock drift | Sync NTP, monitor offset, verify seconds unit |
| Passes on some nodes, fails on others behind LB | API instances have skewed clocks | Sync clocks, enforce uniform window across cluster |
| Signature fails behind gateway | Gateway altered signed method, raw URI, headers, or body | Verify before rewrites or preserve public canonical data |
| Signed timestamp changes across hops | Middleware modifies `X-Timestamp` | Never mutate signed headers after signing |
| Timestamp header appears twice | Parser/gateway merges or picks another value | Reject duplicates at ingress |
| Request waits in queue too long | Timestamp created long before transmission | Sign right before actual send; never queue signatures |
| Nonce accepted on two nodes | Local replay store or non-atomic check | Shared store with atomic reserve |
| Nonce TTL expires before timestamp | TTL ignores future skew | Retain nonce until timestamp is guaranteed expired |
| Gateway passes yet backend rejects replay | Two hops share one nonce store without scoped keys | Verify once / pass trusted principal or define hop-specific scopes |
| Hiding failures by dropping timestamp | Unsafe fallback | Keep time checks; fix clocks/protocol |
| Millisecond timestamp parsed as seconds | Two SDKs disagree on units | Pin Unix seconds contract and test fixtures |
| CORS preflight forced to carry signature | HMAC filter runs ahead of CORS | Separate side-effect-free OPTIONS preflight from signed requests |

### 13.1. HTTP requests must not mutate after signing

Even when the timestamp is unchanged, sender and verifier must agree on **method, raw URI, signed headers, and body bytes**. If the client signs public path `/v1/payments` while the gateway rewrites it to `/internal/payments` for the backend, HMAC will fail because the canonical request differs—this is **not a time error**.

Typical solutions:

1. **Verify at the gateway before rewrites**, passing the authenticated principal over a trusted internal channel.
2. Or preserve the **original public method/URI and body** across the gateway to the backend with protected metadata, rejecting Internet-supplied `X-Original-*` headers.

If the gateway terminates TLS while the backend verifies, specify where the **raw path/query** matching the contract comes from. A valid timestamp alone never ensures a matching canonical request.

### 13.2. Gateway and backend clocks are an operational security concern

If nodes have differing clock offsets, node A might accept a request that node B rejects. The replay store could also expire TTLs using another system's clock. Monitor and test:

- Maximum clock offset across nodes.
- Queue/transit delay from ingress to verifier.
- Replay TTL measured from **reserve** time, not merely nominal seconds.
- Behavior when clocks step forward or backward during time adjustments.
- Behavior when the clock service or replay store errors.

Timestamps do not replace **monitoring and clock synchronization**.

## 14. Key rotation and authorization are independent of timestamps

### 14.1. Timestamps do not determine key validity

During key rotation, `client-42` may have both `key-A` and `key-B` temporarily permitted. A request with a fresh timestamp using a **revoked key** must still be rejected.

The key resolver must check **client ID, key ID, key status, validity period, and rotation policy**. Never use a client-declared timestamp to resurrect a revoked key or blindly select an old secret. A request signed shortly before revocation may arrive after the key is revoked; **current verification policy** governs whether it is accepted.

If the client changes `X-Key-Id` from A to B while keeping secret A, HMAC under secret B will mismatch. In the sample contract, key ID is also inside the canonical request, so changing key ID modifies signed data.

### 14.2. Authentication does not grant authorization

After verifying HMAC + timestamp/nonce:

- The server trusts that the request came from a holder of the matching secret **within the security boundaries of that key**.
- The server knows **signed fields** were not tampered with.
- The server can conclude the request **was not replayed per nonce policy**.

Yet the server still **does not know whether the client may** create a payment for `merchantId=m-99` based on those facts alone. Authorization must inspect principal, scope, tenant, and the actual routed resource.

A fresh signed timestamp is not an **all-access token** and provides no authorization evidence.

## 15. Testing timestamps with `Clock.fixed`

Time tests relying on the live wall clock are **flaky**: a test fixture valid today expires tomorrow. Inject `Clock` and pin time.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TimestampWindowTest {
    private static final Clock FIXED = Clock.fixed(
            Instant.ofEpochSecond(1795856400L), ZoneOffset.UTC);

    @Test
    void acceptsInclusiveBounds() {
        assertTrue(TimestampWindow.isAccepted(
                "1795856100", FIXED));
        assertTrue(TimestampWindow.isAccepted(
                "1795856400", FIXED));
        assertTrue(TimestampWindow.isAccepted(
                "1795856460", FIXED));
    }

    @Test
    void rejectsOutsideWindow() {
        assertFalse(TimestampWindow.isAccepted(
                "1795856099", FIXED));
        assertFalse(TimestampWindow.isAccepted(
                "1795856461", FIXED));
    }

    @Test
    void rejectsNonCanonicalAndWrongUnit() {
        String[] invalid = {
                "", " 1795856400", "+1795856400",
                "01795856400", "1795856400.0",
                "1795856400000", "not-a-timestamp"
        };
        for (String value : invalid) {
            assertFalse(TimestampWindow.isAccepted(value, FIXED));
        }
    }
}
```

For HMAC test vectors, verify that **the right timestamp is signed** and **altering the timestamp invalidates the old signature**:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class TimestampedHmacV1Test {

    @Test
    void goldenSignatureIncludesTimestamp() throws Exception {
        byte[] body = (
                "{\"orderId\":\"O-42\",\"amount\":250000,"
              + "\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);
        byte[] secret = (
                "0123456789abcdef0123456789abcdef"
        ).getBytes(StandardCharsets.US_ASCII);

        var original = new TimestampedHmacV1.Parts(
                "POST", "/v1/payments", "merchantId=m-42",
                "application/json", "client-42", "key-demo-01",
                "1795856400", "AAAAAAAAAAAAAAAAAAAAAA",
                body);

        String signature =
                TimestampedHmacV1.sign(original, secret);
        assertEquals(
                "GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=",
                signature);

        var changedTimestamp = new TimestampedHmacV1.Parts(
                original.method(), original.rawPath(),
                original.rawQuery(), original.contentType(),
                original.clientId(), original.keyId(),
                "1795856401", original.nonce(), original.bodyBytes());

        assertNotEquals(signature,
                TimestampedHmacV1.sign(changedTimestamp, secret));
    }
}
```

The test snippets above use **JUnit 5** and require the corresponding dependency in a project. They are educational documentation examples; do not run Gradle/Python or Content QA during STEP 4 article authoring.

### 15.1. Additional tests to include

| Test group | Action | Expected |
| --- | --- | --- |
| **Valid format** | Canonical decimal Unix seconds timestamp | Parses cleanly; exact bytes enter canonical |
| Wrong unit | Send milliseconds | Rejected |
| Leading zero | `01795856400` | Rejected per V1 contract |
| Negative/plus sign | `-1`, `+1795856400` | Rejected |
| Whitespace | Timestamp with space/tab/CRLF | Rejected |
| Overly long number | Timestamp exceeds max digit limit | Rejected before long parsing |
| Past boundary | `now-300` | Passes time-window |
| Expired past | `now-301` | Fails |
| Future boundary | `now+60` | Passes time-window |
| Too far future | `now+61` | Fails |
| Timestamp tampering | Keep old HMAC, change one digit | HMAC mismatch |
| Unsigned timestamp | Try omitting `x-timestamp` line from canonical | Test catches missing binding |
| Unsigned nonce | Alter nonce while keeping signature | HMAC must mismatch in proper contract |
| Verbatim replay | Resend already-reserved nonce | Blocked |
| Concurrent replay | Two nodes reserve same nonce | At most one accepted |
| TTL too short | Nonce expires while timestamp remains valid | Test catches design flaw |
| Clock skew | Client behind/ahead beyond window | Cleanly rejected per policy |
| Valid retry | Fresh timestamp/nonce/signature, old idempotency key | No duplicate business effect |
| Key rotation | Old secret/key ID revoked | Rejected even with fresh timestamp |
| Gateway rewrite | Alters signed URI or headers | HMAC mismatch |
| Duplicate header | Two `X-Timestamp` headers with differing values | Rejected before selecting a timestamp |
| Valid HMAC, missing permission | Target merchant outside client's scope | Authorization denies |

A solid test suite combines **unit tests** for the time window, **golden HMAC vectors** for canonical bytes, and **end-to-end tests** through the HTTP stack/gateway. Having the sender call the verifier in the same codebase is insufficient: both functions might share the same canonicalization bug.

## 16. Common bugs and how to diagnose them

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| "Expired request" immediately on send | Milliseconds sent instead of seconds | Check `Instant.getEpochSecond()` and timestamp header |
| Fails only on certain nodes | Clock offset across API instances | Monitor clocks and sync NTP |
| Queued requests arrive expired | Timestamp generated too early | Capture timestamp/nonce right before signing/sending |
| HMAC fails even with in-window timestamp | Timestamp omitted from canonical or formatted differently | Diff sender vs verifier canonical bytes |
| HMAC fails when timestamp has leading `0` | One side normalizes integer, other signs raw string | Pin canonical decimal syntax |
| `X-Timestamp` header altered at gateway | Middleware modifies signed metadata | Do not alter after signing; verify at right boundary |
| Replays still succeed on second try | Timestamp present without atomic nonce store | Sign nonce; reserve atomically after HMAC |
| Replay accepted under a new key | Nonce scoped separately per key ID | Scope by authenticated client; test rotation |
| Retries get blocked | Client reuses old nonce/signature | Generate fresh T/N/S tuple; keep idempotency key |
| Properly signed yet `403` | Client lacks resource permission | Check authorization independently |
| Valid HMAC yet wrong body | Body hash unsigned or server skips recomputing | Sign raw body hash; verify same payload |
| Signature fails reaching backend | Proxy rewrites public path/query | Verify before rewrite or preserve trusted original target |
| Invalid timestamp yet backend executes | Exception caught and ignored | Fail closed; never bypass verifier |
| Insufficient nonce TTL | Future skew or cluster offset ignored | Retain until timestamp can no longer be accepted |
| Timestamp/key ID appears twice | Parser picks first vs last differently | Reject duplicates at ingress |
| Fails only during clock shifts | Server relies on unsynced wall clock | Monitor time, test clock jumps, never "widen window forever" |

### 16.1. Logging and protecting data while debugging

In test environments you can compare **canonical bytes** via hex dumps on dummy data. In production, avoid logging **shared secrets**, full replayable signatures, sensitive bodies, or URLs with private data. Safe diagnostic logging can include:

- Request ID and generic failure class (`bad_timestamp`, `bad_signature`, `replay`).
- Signing contract version and non-sensitive key ID if policy permits.
- Aggregated/monitored timestamp skew metrics rather than raw requests.
- Key resolver and replay store status outcomes without logging secrets.

Never turn the API into an **oracle for attackers** by exposing fine-grained distinctions between unknown keys, bad signatures, and revoked secrets. Maintain internal metrics for incident response without leaking security data.

## 17. Practice exercise: adding timestamps to a payment API

A Java backend signs `POST /v1/payments` with HMAC-SHA-256. The canonical request currently includes method, URI, Content-Type, and body hash. The team wants replay protection using a 300-second past window and a 60-second future skew.

**Questions:**

1. Pick a concrete timestamp format. Why must `System.currentTimeMillis()` not be sent directly when the contract requires Unix seconds?
2. Which HTTP header carries the timestamp, and how is it represented as a canonical line?
3. What happens if the timestamp header is added only **after** HMAC is computed?
4. Given server time `1795856400`, how are timestamps `1795856099` and `1795856460` handled?
5. Why does a signed timestamp still fail to stop replays within the first 10 seconds?
6. How must nonces be generated and where must they be stored so multiple API instances cannot accept the same nonce concurrently?
7. Should the nonce be written to the store **before** verifying HMAC? Why or why not?
8. With a 300s past window and 60s future skew, is a 300s TTL from reservation always sufficient?
9. The client retries after a timeout when the server may already have created the transaction. Which fields should change and which should stay the same to prevent business duplication?
10. If a client uses a revoked old key ID with a fresh timestamp, should the server accept it?
11. The server verifies HMAC successfully, yet the client is not authorized to pay for the target merchant. Which layer must reject?
12. The gateway rewrites the public URI before backend verification. Could that be a timestamp error? Which components must be checked?
13. How do you ensure unit tests for timestamps pass identically today and tomorrow?
14. If one API node's clock drifts +120 seconds ahead of others, what is the right fix instead of widening the window indefinitely?

**Answer hints:** (1) Unix seconds using `Instant.now(clock).getEpochSecond()`; (2) `X-Timestamp` and line `x-timestamp:<seconds>`; (3) timestamp is unprotected and can be altered; (4) `6099` is too old, `6460` is right on the future boundary so it passes the time window; (5) a nonce store is required; (6) 128-bit CSPRNG, shared replay store with atomic insert-if-absent; (7) no, to avoid attacker nonce-preemption; (8) no, future-dated timestamps can stay valid longer than 300s; (9) new T/N/S, same idempotency key; (10) no, key policy governs validity; (11) authorization; (12) method, raw URI, signed headers, body hash, canonical bytes; (13) inject `Clock.fixed`; (14) synchronize and monitor clocks, fix the infrastructure.

## 18. Summary

**Adding a timestamp to an HTTP request delivers real security value only when the timestamp enters the canonical request itself and is signed by HMAC.** Use an unambiguous format such as **ASCII decimal Unix epoch seconds without leading zeros**, sourced from a UTC clock, and enforce past/future windows on the server.

Timestamps bound validity duration yet **never replace nonces**: the server must record nonces atomically with sufficient consistency across nodes and retain TTLs covering the entire acceptance span. On retry, the client generates a fresh timestamp, nonce, and signature while preserving the idempotency key for the same business intent. At the same time, **method, URI, headers, body**, key rotation, proxies/gateways, and **authorization** must all adhere to the contract.

Test **timestamp parsing**, **window boundaries**, **golden HMAC vectors**, **replay concurrency**, and **end-to-end gateway flows** independently. A request with a valid timestamp does not guarantee a valid HMAC; a request with a valid HMAC does not guarantee freshness, an active key, or permission to execute the operation.
