# HMAC Request Signing, Timestamps, and Canonical Payload Consistency

## 1. The Problem: Authenticating Requests Without Relying Solely on an API Key

In the **Authentication** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must construct URIs, headers, methods, request bodies, and responses accurately per contract, while protecting data when calling partners over unreliable networks with proxies, timeouts, retries, and connection reuse. Some partners reject plain API keys and require **per-request HMAC signatures**.

A hypothetical contract for a payment service:

~~~http
POST /v1/payments?mode=reserve HTTP/1.1
Host: payments.partner.example
Content-Type: application/json
X-Key-Id: partner-2026-a
X-Timestamp: 1796960400
X-Nonce: 5bf08efb-7d7c-4476-9d87-6817e77986e6
X-Idempotency-Key: payment-op-991
X-Content-SHA256: <base64-sha256-of-body>
X-Signature: v1=<base64-hmac>

{"orderId":"O-17","amount":125000}
~~~

**All headers, values, and URLs in this example are fictional for learning purposes**, not a mandatory standard across providers. `<base64-sha256-of-body>` and `<base64-hmac>` are placeholders describing values computed at runtime, never literal strings to send. Timestamps have meaning only when client and server agree on units, timezone, and validation window.

Failures that commonly occur:

- Client signs one JSON string while the HTTP library serializes and sends a different JSON string, even though both are logically equivalent.
- Client signs `/v1/items/A%2FB` while the server checks `/v1/items/A/B`.
- Query parameters get reordered, `+` gets interpreted as a space, or `%` gets double-encoded.
- Client computes the signature before gzip compression, proxy path rewriting, or middleware header edits.
- Timestamp uses milliseconds while the server expects seconds.
- Retries reuse a nonce already recorded by the server, or mint a new idempotency key for the same operation.
- Logging interceptors print raw signing keys, canonical strings holding PII, or full request headers.

The objective is building a pipeline—**serialize bytes once → canonicalize consistently → sign → send exact bytes → verify → prevent replay**—where timeouts and retries never alter the meaning of an operation.

### 1.1. Learning outcomes

After this lesson, you will be able to explain HMAC-SHA256, design a clear canonical request format, choose exactly which components to sign, implement signing in Java, handle timestamps/nonces/key rotation, diagnose `signature mismatch` without exposing secrets, and test using golden vectors and an HTTP test server.

## 2. What Is HMAC and What Does It Protect?

HMAC (*Hash-based Message Authentication Code*) uses a **shared secret key** and an input message to compute an authentication tag. With HMAC-SHA256:

\[
\operatorname{tag}=\operatorname{HMAC}_{SHA256}(K,M)
\]

Where:

- \(K\): secret key known only to the client and verifier.
- \(M\): sequence of **bytes** of the signed content, canonicalized identically by both parties.
- `tag`: authentication code, typically placed in a header as Base64 or hex per contract.

The verifier uses the same secret to recompute the tag and compare. If an attacker alters any component **included in the signed content**, the signature fails unless the attacker possesses the key or exploits a protocol/implementation flaw.

HMAC fits when two parties trust sharing a secret and need to verify **integrity** and **authorized message origin**. However:

- HMAC **does not encrypt the body**; observers on an unprotected channel can still read the payload. HTTPS/TLS remains mandatory.
- HMAC uses a symmetric secret and therefore **provides no non-repudiation** like asymmetric digital signatures.
- HMAC **does not inherently prevent replay**: an attacker capturing a signed request can replay it verbatim unless the server checks timestamps/nonces/idempotency.
- Only elements included in \(M\) are protected. If amount, path, or host is omitted from the canonical string, the signature does not bind them.
- A valid signature does not replace **authorization**: the server must still check whether that key is permitted for the operation, tenant, quota, and resource.

### 2.1. Why use HMAC instead of raw SHA-256?

Mistake:

~~~text
signature = SHA256(secret || message)
~~~

Ad-hoc formulas are not equivalent to HMAC and can introduce cryptographic or protocol vulnerabilities depending on construction. Use standard primitives:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] signature = mac.doFinal(canonicalBytes);
~~~

Never roll your own HMAC algorithm, and never use MD5 or SHA-1 for new protocols. Keys need high entropy and secret-manager provisioning; never derive secrets from timestamps, usernames, or weak passwords.

## 3. Signing Contracts Must Be Defined Before Coding

No single canonical request layout applies to every partner. APIs vary in what they sign:

- Method + request target + timestamp.
- Method + full path + query + body hash.
- A normalized subset of HTTP headers.
- Entire raw body bytes, or a body digest.
- A proprietary canonical string, or **RFC 9421 HTTP Message Signatures**.

**Always prioritize official documentation, SDKs, and test vectors from upstream.** Never copy partner A's HMAC format onto partner B.

### 3.1. Illustrative HMAC-SHA256-V1 contract used in this lesson

For consistent practice, we define a **self-contained, hypothetical** protocol:

| Field in canonical text | Value / rule |
| --- | --- |
| Version | Exact `HMAC-SHA256-V1` |
| Method | Uppercase HTTP method, e.g. `POST` |
| Raw target | Raw path + `?` + raw query if present; default path `/` |
| Authority | Lowercase ASCII hostname, no non-default port in demo |
| Content-Type | Exact `application/json` for requests with JSON body |
| Key ID | Stable non-secret identifier, e.g. `partner-2026-a` |
| Timestamp | Unix epoch **seconds**, ASCII decimal digits |
| Nonce | Fresh random ID per send attempt |
| Idempotency key | ID of a side-effecting **logical operation** |
| Body hash | Base64 of SHA-256 over **actual transmitted body bytes** |

Fields are joined in exact order separated by a single LF (`\n`) with **no trailing LF**.

~~~text
HMAC-SHA256-V1
POST
/v1/payments?mode=reserve
payments.partner.example
application/json
partner-2026-a
1796960400
5bf08efb-7d7c-4476-9d87-6817e77986e6
payment-op-991
<base64-sha256-of-body>
~~~

The **UTF-8 bytes of that exact string** are fed to HMAC. Changing a single space, swapping LF for CRLF, or adding a trailing newline produces a different signature.

### 3.2. Safety conventions for signed fields

In the demo protocol:

- Scheme must be HTTPS; hostname must be allowlisted.
- Demo restricts to hosts without custom ports; production must specify canonical authority rules for both default and explicit ports.
- Raw target contains only contract-compliant percent-encoded ASCII; disallow CR/LF and control characters.
- Key ID and idempotency key match permitted character sets with no newlines.
- Nonce comes from an entropy-rich CSPRNG, never derived directly from the timestamp.
- Timestamp has no commas, milliseconds, decimals, or timezone strings.
- `Content-Type` in the canonical string and on the wire must match byte-for-byte.
- Body hash is always computed over the final transmitted byte array, including empty bodies.

In production, you may also need to sign `X-Tenant-ID`, `Content-Encoding`, API version, or custom headers. Any header that alters permissions or business meaning should be considered for signing.

### 3.3. Signed vs. unsigned headers table

| Component | Signed in demo? | Reason |
| --- | --- | --- |
| Method and raw target | Yes | Prevents tampering with operation/path/query |
| Host/authority | Yes | Binds signature to intended upstream |
| Content-Type | Yes | Prevents reinterpreting body |
| Key ID | Yes | Prevents swapping key identity in metadata |
| Timestamp, nonce | Yes | Binds freshness and replay checks |
| Idempotency key | Yes | Binds logical operation identity |
| SHA-256 body digest | Yes | Prevents body byte tampering |
| Accept | No in demo | Include in contract if it changes business semantics |
| User-Agent | No in demo | Often added/modified by runtimes |
| Content-Length | No in demo | Transport may use chunked framing |
| X-Request-ID | No in demo | Tracing metadata, does not decide permissions |
| Authorization | Unused in demo | If combined with tokens, specify a combined protocol |

Leaving a header unsigned does not make it harmless; it is an intentional trade-off that must be tested.

## 4. Request Signing and Verification Flow

~~~mermaid
sequenceDiagram
    participant Caller as Integration service
    participant Signer as HMAC signer
    participant Client as HTTP transport
    participant Proxy as Gateway/proxy
    participant Server as Upstream verifier
    Caller->>Caller: Encode body once into bytes
    Caller->>Signer: method, target, host, headers, body bytes
    Signer->>Signer: SHA-256(body bytes)
    Signer->>Signer: timestamp, nonce, key ID
    Signer->>Signer: Build canonical bytes and HMAC-SHA256
    Signer-->>Caller: Signature + metadata
    Caller->>Client: Send exact signed body bytes
    Client->>Proxy: HTTPS request
    Proxy->>Server: Forward request per contract
    Server->>Server: Validate fields, timestamp, key
    Server->>Server: Reconstruct canonical bytes
    Server->>Server: HMAC + constant-time compare
    Server->>Server: Replay check + authorization
    Server-->>Client: Status and response
    Client-->>Caller: Result or error
~~~

**Crucial invariant:** client and server must observe the exact same body bytes and canonical representation of signed elements. If a gateway rewrites URLs or compresses/decompresses bodies, sign/verify at the matching pipeline boundary or define canonicalization invariant to those transformations.

### 4.1. Never sign two different serializations of the same request

Wrong:

1. Build JSON string A to hash and sign.
2. Pass the original DTO into `bodyValue(dto)`.
3. Framework re-serializes into JSON string B.
4. A and B differ in whitespace, field order, or number formatting.
5. Server hashes body B and rejects the signature.

Right:

1. Serialize the DTO **once** into `byte[] payload`.
2. Compute the digest from `payload`.
3. Compute HMAC over that digest and metadata.
4. Transmit that exact `payload` as the body without re-serializing the DTO.
5. Test that the server receives raw bytes matching the hashed bytes.

## 5. Canonical Method, Path, and Query String

### 5.1. Method must be exact

`GET`, `POST`, `PUT`, `PATCH`, and `DELETE` are distinct methods. If the canonical string says `POST` while the wire request is `GET`, the verifier must reject. Never hardcode GET when computing signatures.

### 5.2. Raw path differs from decoded path

Two request targets may look identical after decoding:

~~~text
/v1/items/A%2FB
/v1/items/A/B
~~~

In the first, `%2F` is a percent-encoded slash; in the second, `/` is a path separator. They do not necessarily identify the same resource. Never decode and re-encode paths between signing and sending.

### 5.3. Query ordering and percent-encoding

~~~text
/v1/search?q=a%20b&tag=blue&tag=red
/v1/search?tag=red&tag=blue&q=a+b
~~~

The server might treat both identically at routing time, yet their **raw bytes differ**. Under the demo contract, sign the **raw query as sent** without reordering. If a provider requires sorting, document exact rules for duplicate keys, empty values, percent-encoding, and UTF-8 ordering.

| Case | Must agree on |
| --- | --- |
| Query order | Preserve as sent or sort by encoded key/value |
| Duplicate parameters | Keep all or merge, and in what order |
| Empty value | Whether `a=` differs from `a` |
| Space | `%20` vs. `+` per specification |
| Percent encoding | `%2F` vs. `%2f`, and avoid decode/re-encode |
| Unicode | NFC/NFD or raw percent-encoded UTF-8 |
| Trailing slash | Whether `/items` differs from `/items/` |
| Default path | Whether an empty path normalizes to `/` |
| Fragment | Not sent in HTTP request target; never sign fragments |

**Never normalize Unicode to NFC automatically** unless the contract specifies it. Two sides may serialize Unicode characters into distinct byte sequences despite identical visual rendering.

### 5.4. Use the final resolved URI

With JDK HttpClient, you can extract:

~~~java
String rawPath = uri.getRawPath();
if (rawPath == null || rawPath.isEmpty()) {
    rawPath = "/";
}
String rawTarget = rawPath
        + (uri.getRawQuery() == null
                ? "" : "?" + uri.getRawQuery());
~~~

Even so, `URI.getRawPath()` does not guarantee the transport sends that exact target across all proxy/redirect configs. Write integration tests capturing the actual request line or HTTP/2 pseudo-headers.

## 6. Hash Body Bytes, Not JSON Semantics

SHA-256 hashes **bytes**:

\[
d = SHA256(bodyBytes)
\]

For JSON:

~~~json
{"orderId":"O-17","amount":125000}
~~~

has different bytes from:

~~~json
{
  "amount": 125000,
  "orderId": "O-17"
}
~~~

Even though both represent identical business data, field order, whitespace, and newlines differ, yielding different SHA-256 digests and HMAC tags.

### 6.1. Serialize JSON once

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

byte[] payload = objectMapper.writeValueAsBytes(command);

// Sign SHA-256(payload) and HMAC canonical request.
// Send exact payload via BodyPublisher or ByteArrayEncoder;
// never pass command to a second serializer.
~~~

If your JSON serializer can change timezones, decimal precision, escaping, or ordering, lock that configuration before serializing. Use `BigDecimal` for money when the contract requires exact decimals; never convert to `double` before signing.

### 6.2. Empty body does not mean missing digest

For an empty body, SHA-256 still produces a deterministic digest, not an empty string:

~~~text
SHA256(empty bytes)
= e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

When the header requires Base64, Base64-encode the 32 raw digest bytes of `SHA-256(empty)`, not the hex text. Signing a 4-byte JSON `null` body yields a different digest from a 0-byte empty body.

### 6.3. Content-Type, charset, and content coding

In the demo, send `Content-Type: application/json` with UTF-8 bytes. If the wire sends `application/json; charset=UTF-8`, the canonical `Content-Type` must match server policy—never assume two header strings are interchangeable inside HMAC.

If gzip runs **after hashing**, the server may hash compressed bytes and get a different digest. Decide explicitly:

- Hash/sign **representation data before content coding**, or
- Hash/sign **payload bytes after content coding**.

Both sides must agree per protocol; in the demo, **do not compress the body**. Chunked transfer framing and HTTP/2 frame bytes are not application body bytes; never hash chunk delimiters.

## 7. Timestamps: Stopping Replay of Stale Requests

Timestamps are normally Unix epoch seconds in UTC:

~~~java
long epochSeconds = java.time.Instant.now().getEpochSecond();
String value = Long.toString(epochSeconds);
~~~

The server verifies the timestamp falls inside an allowed window, e.g.:

\[
|serverNowSeconds - requestTimestampSeconds| \le 300
\]

The 300-second figure is an **illustrative policy example**, not a universal HMAC rule. Real contracts may use 30 seconds, 5 minutes, or millisecond timestamps. Both sides must agree on units.

### 7.1. Seconds vs. milliseconds mismatch

~~~java
long seconds = Instant.now().getEpochSecond(); // e.g., 1_796_960_400
long millis = Instant.now().toEpochMilli();     // e.g., 1_796_960_400_000
~~~

If the server expects seconds and receives milliseconds, the timestamp looks thousands of years in the future. Never fix this by widening the window indefinitely; fix the contract and test it.

### 7.2. Clock skew failures

If NTP on the client drifts 8 minutes behind a server allowing ±5 minutes, every request—even validly signed—gets rejected. You need:

- Reliable time synchronization and clock-drift monitoring.
- `Instant`/`Clock`, never local timezone strings.
- Never trust timestamps taken from external user input.
- Metrics for `TIMESTAMP_OUT_OF_WINDOW` without logging keys.
- Injectable `Clock` to unit-test fixed timestamps and skew.

Do not treat a timestamp as a nonce. Multiple requests within the same second share the same timestamp, and attackers can still replay requests within the valid window.

## 8. Nonces and Replay Protection

A **nonce** is a fresh, unpredictable value sent on each attempt and covered by the signature. The server tracks recently verified nonces over a window to reject duplicates.

Java example:

~~~java
String nonce = java.util.UUID.randomUUID().toString();
~~~

A random UUID (v4) offers sufficient entropy for many integrations; stricter systems may generate 128–256 random bits with `SecureRandom` and Base64url-encode them. Nonces are not secrets, yet they must have negligible collision risk and be signed to prevent substitution.

### 8.1. Replay cache must use atomic operations

Never write:

~~~text
if (!cache.contains(keyId, nonce)) {
    cache.put(keyId, nonce);
    acceptRequest();
}
~~~

Two concurrent requests can both see “absent” and both pass. Replace with an **atomic insert-if-absent** keyed by e.g. `keyId:nonce` (and tenant if applicable), with a TTL covering the timestamp window. Across multiple replicas, the replay cache needs sufficient consistency for your security model; per-pod local caches allow the same nonce across different pods.

### 8.2. Reasonable verification order

1. Parse and enforce limits on body size, header count, and header lengths.
2. Validate version/algorithm allowlists and timestamp freshness window.
3. Look up the secret by key ID within the matching scope.
4. Compute body hash, canonical string, expected HMAC, and constant-time compare.
5. Only after the signature verifies, insert the nonce into the replay cache—preventing forged requests from polluting the cache.
6. Check authorization, idempotency/quotas, and execute business logic per policy.

Exact ordering between authorization and replay insertion depends on server semantics, yet **replay checks must be race-free** and never accept duplicate nonces. If the replay store fails, the safe default for sensitive operations is fail-closed.

### 8.3. Nonce differs from idempotency key

| Component | When retrying the same logical operation | Role |
| --- | --- | --- |
| Nonce | **Generate new per signed attempt** | Prevents replay of identical signed request |
| Timestamp | **Generate fresh near attempt send time** | Rejects stale/far-future requests |
| HMAC signature | **Recompute for every attempt** | Protects new nonce/timestamp and request |
| Idempotency key | **Keep unchanged** if server supports it | Prevents duplicate execution of side effects |
| Operation ID | Usually kept unchanged | Correlates one business operation |
| Attempt ID | New per attempt | Diagnoses retries |

When a server uses a replay cache, resending the exact signed request with the same nonce will be rejected even if the body didn't change. Generating a fresh nonce/timestamp/signature **never** permits generating a new idempotency key for a POST.

## 9. Key ID, Rotation, and Secret Protection

Systems typically send a **non-secret key ID** so the server knows which secret to use:

~~~http
X-Key-Id: partner-2026-a
~~~

Key IDs must not let a caller pick another tenant's secret arbitrarily. The server maps key IDs to the exact principal, environment, active status, and scope. The key ID itself should be included in the canonical string to bind key metadata to the signature.

### 9.1. Secret storage

Prefer secret managers or controlled secret injection with auditing and least privilege. Avoid:

- Hardcoding shared secrets in Java, YAML, or container images.
- Placing secrets in URLs/queries.
- Passing secrets via CLI arguments exposed in process lists.
- Logging `SecretKeySpec`, canonical strings with sensitive data, or raw request headers/bodies.
- Sharing one secret across staging/prod, Catalog/Billing, or multiple tenants.

Generate HMAC-SHA256 keys randomly with high entropy—e.g., 256-bit random keys per policy. If a provider supplies a Base64-encoded secret, **Base64-decode it to bytes** before building the HMAC key; never use the UTF-8 bytes of the Base64 text unless the contract explicitly specifies doing so.

### 9.2. Key rotation with overlap

Workflow when upstream permits multiple concurrent valid keys:

1. Generate a new key and new key ID, storing them in the secret manager.
2. Upstream accepts signatures from both new and old keys during a transition window.
3. Clients switch providers to the new key, signing new attempts with the new key ID.
4. Monitor signature failures and remaining traffic on the old version.
5. Revoke the old secret after confirming all workloads have migrated.
6. Purge copies of the old secret per policy and audit.

If a partner allows only one active key at a time, plan a cutover window that may incur brief downtime. Never assume updating only the key ID header suffices: **HMAC must be computed with the matching secret**.

## 10. Java 17: Computing HMAC-SHA256 Signatures Properly

Java provides `javax.crypto.Mac` and `SecretKeySpec` for standard HMAC primitives.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256 {
    private HmacSha256() {}

    public static String signBase64(
            byte[] secret,
            String canonicalText) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] tag = mac.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(tag);
    }
}
~~~

Key details:

- `Mac` is stateful and mutable; **never share one `Mac` instance across threads**. Create a fresh instance per attempt (or manage pooling/thread-locals only after careful evaluation).
- `HmacSHA256` is the standard JCA algorithm name; `SHA-256` in `MessageDigest` is for body hashing.
- Standard Base64 uses `+`, `/`, `=`; Base64url is a distinct encoding. Contracts must specify output encoding explicitly.
- Secrets must be raw key bytes; never concatenate passwords and salts arbitrarily unless defined by the provider.
- Never log canonical text or signatures by default. Captured signatures can be replayed if replay protection is weak.

### 10.1. Golden test vector for the HMAC primitive

Verify the primitive against a published RFC 4231 HMAC-SHA256 test vector:

~~~java
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

@Test
void hmacSha256MatchesPublishedVector() throws Exception {
    byte[] key = new byte[20];
    Arrays.fill(key, (byte) 0x0b);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(key, "HmacSHA256"));

    String hex = HexFormat.of().formatHex(
            mac.doFinal("Hi There".getBytes(UTF_8)));

    assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7",
            hex);
}
~~~

This is a **known-answer test** for HMAC-SHA256, not a full HTTP request test vector. Next, add golden vectors for canonical strings and signatures **per your partner contract**.

## 11. Java 17: Building HTTP Requests from Exact Signed Body Bytes

This example illustrates a factory signing JSON POSTs per the **hypothetical HMAC-SHA256-V1** contract. It locks the destination to a single HTTPS host without custom ports, defensively copies the body byte array, and reads keys from a provider.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.util.Arrays;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedPaymentRequestFactory {
    public interface KeyProvider {
        SigningKey current();
    }

    public static final class SigningKey {
        private final String id;
        private final byte[] secret;

        public SigningKey(String id, byte[] secret) {
            if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IllegalArgumentException("Invalid key ID");
            }
            if (secret == null || secret.length < 32) {
                throw new IllegalArgumentException(
                        "Signing key too short");
            }
            this.id = id;
            this.secret = secret.clone();
        }

        public String id() {
            return id;
        }

        public byte[] secretCopy() {
            return secret.clone();
        }

        @Override
        public String toString() {
            return "SigningKey(REDACTED)";
        }
    }

    private static final String HOST = "payments.partner.example";
    private static final String CONTENT_TYPE = "application/json";

    private final KeyProvider keys;
    private final Clock clock;

    public SignedPaymentRequestFactory(
            KeyProvider keys, Clock clock) {
        this.keys = Objects.requireNonNull(keys);
        this.clock = Objects.requireNonNull(clock);
    }

    public HttpRequest signedPostJson(
            URI uri, byte[] jsonBody, String idempotencyKey)
            throws GeneralSecurityException {

        Objects.requireNonNull(uri);
        Objects.requireNonNull(jsonBody);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || !HOST.equalsIgnoreCase(uri.getHost())
                || uri.getPort() != -1
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "Payment URI is not allowed");
        }

        if (idempotencyKey == null
                || !idempotencyKey.matches("[A-Za-z0-9_-]{1,128}")) {
            throw new IllegalArgumentException(
                    "Invalid idempotency key");
        }

        String path = uri.getRawPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String target = path + (uri.getRawQuery() == null
                ? "" : "?" + uri.getRawQuery());

        // Demo protocol requires percent-encoded ASCII raw target.
        for (int i = 0; i < target.length(); i++) {
            char ch = target.charAt(i);
            if (ch < 0x21 || ch > 0x7e) {
                throw new IllegalArgumentException(
                        "Request target must be encoded as ASCII");
            }
        }

        byte[] body = jsonBody.clone(); // Freeze bytes for hash and send.
        byte[] sha256 =
                MessageDigest.getInstance("SHA-256").digest(body);
        String bodyHash =
                Base64.getEncoder().encodeToString(sha256);

        SigningKey key = keys.current(); // One atomic key snapshot.
        String timestamp =
                Long.toString(clock.instant().getEpochSecond());
        String nonce = UUID.randomUUID().toString();

        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                "POST",
                target,
                HOST,
                CONTENT_TYPE,
                key.id(),
                timestamp,
                nonce,
                idempotencyKey,
                bodyHash);

        byte[] secret = key.secretCopy();
        String signature;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            signature = Base64.getEncoder().encodeToString(
                    mac.doFinal(canonical.getBytes(
                            StandardCharsets.UTF_8)));
        } finally {
            Arrays.fill(secret, (byte) 0);
        }

        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .header("Content-Type", CONTENT_TYPE)
                .header("X-Key-Id", key.id())
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Idempotency-Key", idempotencyKey)
                .header("X-Content-SHA256", bodyHash)
                .header("X-Signature", "v1=" + signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();
    }
}
~~~

### 11.1. Deliberate constraints in this example

- Accepts only `https://payments.partner.example` **without an explicit port**; extend canonical authority rules carefully if `:443` or custom ports are needed.
- Never follows redirects on the credential-bearing transport (see next section).
- Includes `X-Idempotency-Key` and body SHA-256 in the canonical payload.
- `SigningKey` hides the secret in `toString`; constructor and accessor copy arrays to prevent mutable aliasing.
- Uses the exact same `body` array for hashing and `BodyPublishers.ofByteArray`; never invokes a JSON serializer a second time.
- `Arrays.fill(secret, 0)` clears only the method's local copy, not proving all other copies or JCE provider buffers were wiped.
- Never shares a singleton `Mac` across requests.
- The example omits body size caps, business validation, authz, and replay caching—which belong in a complete system.

### 11.2. Sharing HttpClient with redirects disabled

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// Each attempt builds a freshly signed HttpRequest,
// while the transport shares connections/pools across the app lifecycle.
~~~

Even on allowed redirects, never blindly carry secrets or signatures to a new host. Validate `Location` and build a new signed request for the permitted target per contract. A redirect can even change the HTTP method (e.g., 303), invalidating the old signature.

## 12. Keeping Body, Headers, and Connection Lifecycle Consistent

A subtle signing bug happens when the client signs at one layer and a lower layer mutates the request:

| Post-signing mutation | Impact |
| --- | --- |
| JSON serializer runs again | Whitespace, field ordering, escapes, or decimal formatting may change |
| Compression added automatically | Wire body bytes no longer match the digest |
| Framework appends charset to `Content-Type` | Canonical header and wire header diverge |
| Query builder sorts parameters | Raw request target changes |
| Redirect changes method/path/host | Canonical request no longer matches |
| Proxy rewrites path/host | Behind-proxy verifier sees a different target |
| Retry reuses a one-shot body publisher | Later attempt sends an empty or truncated body |
| Unbuffered streaming upload | Final digest unavailable before headers are sent |

### 12.1. Which layer should host the signer?

The signer must run **after method/URI/headers/body are finalized** and **before bytes hit the wire**. With JDK `HttpRequest.BodyPublishers.ofByteArray`, you control exact body bytes. In Spring `RestClient`, a `ClientHttpRequestInterceptor` receives the `byte[]` body produced by converters; in WebClient, `ExchangeFilterFunction` runs before body encoders finish, so final bytes are not guaranteed to be available there. In OpenFeign, `RequestInterceptor` operates on templates, so verify the signature uses final encoded body bytes and expanded targets.

**Never “fix” mismatches by disabling body-hash verification.** When the body contains critical fields like amounts or accounts, omitting the body from signing strips away essential integrity protection.

### 12.2. Request signing does not replace connection security

HMAC does not manage DNS, TCP, TLS, connection pools, or response lifecycles. You still need:

- HTTPS and hostname verification, never trust-all certificates.
- Proper connect, read, pool-acquire, and overall deadlines.
- Singleton clients/connection reuse per upstream and policy.
- Consuming/closing response bodies on both success and failure paths.
- Retries respecting idempotency, body replayability, and budgets.
- Credential isolation across origins/tenants and no accidental leaks through proxies.

## 13. Spring RestClient: Signing Once Final Body Bytes Are Available

`ClientHttpRequestInterceptor` in Spring RestClient receives `byte[] body` from converters when buffering/interception is enabled. You can compute digest and signature from those bytes and forward **that exact array** to the transport.

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor signing = (request, body, execution) -> {
    String operationKey = request.getHeaders()
            .getFirst("X-Idempotency-Key");
    if (operationKey == null) {
        throw new IllegalArgumentException(
                "Missing idempotency key");
    }

    // WireSigner/SignedFields are application abstractions,
    // not built-in Spring classes.
    SignedFields sig = wireSigner.sign(
            request.getMethod().name(),
            request.getURI(),
            request.getHeaders().getContentType(),
            body,
            operationKey);

    HttpHeaders h = request.getHeaders();
    h.set("X-Key-Id", sig.keyId());
    h.set("X-Timestamp", sig.timestamp());
    h.set("X-Nonce", sig.nonce());
    h.set("X-Content-SHA256", sig.bodyHash());
    h.set("X-Signature", sig.signatureHeader());

    return execution.execute(request, body);
};

RestClient paymentClient = RestClient.builder()
        .baseUrl("https://payments.partner.example")
        .requestInterceptor(signing)
        .build();
~~~

`wireSigner` must implement the canonical contract from section 3 and ensure `Content-Type` is non-null. An interceptor running after `signing` that modifies body or headers will break the signature. For unbuffered streaming bodies, never assume the interceptor holds all bytes to hash.

### 13.1. Sign at the right moment

Gateways should follow: (1) finalize method/target, (2) encode body, (3) compute digest, (4) sign, (5) transmit unmodified. Underlying gzip, redirect, or retry settings can make step (5) differ from the signed message. Test against a server inspecting raw bytes to catch discrepancies.

When retries originate at the service layer, RestClient rebuilds the request and the interceptor re-signs with a fresh nonce/timestamp. If the underlying transport retries an already-signed request, it can resend an old nonce; check multi-layer retry policies. For large uploads, use a streaming-signature protocol supported by the provider instead of buffering entire files.

## 14. Spring WebClient: Serialize Once and Sign Inside Mono.defer

`ExchangeFilterFunction` executes before body encoding completes, so the filter does not necessarily have final body bytes. For small JSON payloads, serialize once, sign from `byte[]`, and pass that exact array as the body.

~~~java
import java.net.URI;
import reactor.core.publisher.Mono;
import org.springframework.http.MediaType;

Mono<PaymentResponse> submit(
        PaymentCommand command,
        String idempotencyKey) {

    return Mono.defer(() -> {
        byte[] payload;
        try {
            payload = mapper.writeValueAsBytes(command);
        } catch (Exception ex) {
            return Mono.error(ex);
        }

        URI target = URI.create(
                "https://payments.partner.example/v1/payments");

        // AppSigner/SignedFields are implemented by the application
        // following the section 3 canonical contract.
        SignedFields sig = signer.signPostJson(
                target, payload, idempotencyKey);

        return webClient.post()
                .uri(target)
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Key-Id", sig.keyId())
                .header("X-Timestamp", sig.timestamp())
                .header("X-Nonce", sig.nonce())
                .header("X-Idempotency-Key", idempotencyKey)
                .header("X-Content-SHA256", sig.bodyHash())
                .header("X-Signature", sig.signatureHeader())
                .bodyValue(payload)
                .retrieve()
                .bodyToMono(PaymentResponse.class);
    });
}
~~~

`PaymentCommand`, `PaymentResponse`, `mapper`, `signer`, and `SignedFields` are application components. Wrap `GeneralSecurityException` into `Mono.error` if your signer throws checked exceptions. Ensure codecs write the raw byte array verbatim without re-serializing DTOs or compressing post-signing.

Because signing runs inside `Mono.defer`, resubscribing via Reactor `retryWhen` generates a new timestamp/nonce. **The logical operation's idempotency key stays unchanged.** Generating a new idempotency key per retry risks duplicate side effects.

### 14.1. Never buffer unbounded streams to sign

For `Flux<DataBuffer>` or large file uploads, never call `collectList()` unboundedly to compute a digest; that risks OOM or stalls. Use upstream-supported chunk-signing/trailers, or hash a replayable source first and reopen it to transmit exact bytes. One-shot consumed streams cannot replay themselves.

## 15. OkHttp and OpenFeign: Choosing the Right Signing Layer

### 15.1. OkHttp

OkHttp provides application interceptors per logical call and network interceptors per exchange. If another interceptor compresses the body after signing, the signature breaks. If redirects alter the target, the old signature no longer applies.

For small JSON, sign the serialized payload and build `RequestBody` from those exact bytes:

~~~java
RequestBody body = RequestBody.create(
        payload, MediaType.parse("application/json"));

Request request = new Request.Builder()
        .url("https://payments.partner.example/v1/payments")
        .header("X-Key-Id", signed.keyId())
        .header("X-Timestamp", signed.timestamp())
        .header("X-Nonce", signed.nonce())
        .header("X-Idempotency-Key", idempotencyKey)
        .header("X-Content-SHA256", signed.bodyHash())
        .header("X-Signature", signed.signatureHeader())
        .post(body)
        .build();
~~~

This is an illustrative snippet; import `okhttp3.*`, match your OkHttp version, and compute `signed` from the final URI/body. Never auto-follow redirects to unfamiliar origins. Reuse `OkHttpClient`/connection pools and close `Response` on all branches.

### 15.2. Spring Cloud OpenFeign

Feign's `RequestInterceptor` operates on `RequestTemplate`, not always seeing final post-encoder body bytes or post-expansion targets. When a protocol requires signing raw bytes, consider wrapping near `feign.Client.execute(Request, Options)` where `Request.body()` is already encoded. Test real requests behind proxies/transports and check whether redirects or retries resend stale signatures.

Catalog, Billing, and Payment need not share the same canonical contract. Never register one global HMAC interceptor across all Feign clients when upstreams use distinct secrets, header names, and policies.

## 16. Server Verifier: Bounded and Safe Verification

A server verifying requests should execute:

~~~mermaid
flowchart TD
    A["Receive bounded raw body + headers"] --> B{"Valid format/version?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C{"Timestamp within window?"}
    C -- "No" --> X
    C -- "Yes" --> D["Select secret by key ID and principal"]
    D --> E["SHA-256 over actual received body"]
    E --> F["Build exact canonical bytes"]
    F --> G["Compute expected HMAC-SHA256"]
    G --> H{"Constant-time compare?"}
    H -- "No" --> X
    H -- "Yes" --> I{"Nonce unused?"}
    I -- "No" --> X
    I -- "Yes" --> J["Reserve nonce atomically"]
    J --> K["Authorization, idempotency, quota"]
    K --> L["Execute business logic"]
~~~

Details:

1. Cap body size, header count, and header length before decoding.
2. Reject duplicate signing headers or define deterministic single-value handling so proxies and apps never pick different headers.
3. Check version/algorithm allowlists, key ID, valid Base64, and exact 32-byte tag length.
4. Parse timestamp seconds without overflow; enforce past/future skew bounds.
5. Resolve secret by key ID, tenant, environment, and active status.
6. Hash actual body bytes at the exact verification boundary.
7. Build canonical bytes in the same order, UTF-8, LF, and authority as the signer.
8. Compute HMAC and compare tags using a time-safe function.
9. Only after a valid signature, reserve the nonce atomically in the replay store.
10. Enforce authorization, idempotency, and business validation before committing.

### 16.1. Comparing signatures in bytes

~~~java
import java.security.MessageDigest;
import java.util.Base64;

boolean matchSignature(byte[] expectedRawTag, String b64) {
    // Header length was already bounded before entering here.
    byte[] submitted;
    try {
        submitted = Base64.getDecoder().decode(b64);
    } catch (IllegalArgumentException invalid) {
        return false;
    }
    return submitted.length == 32
            && MessageDigest.isEqual(expectedRawTag, submitted);
}
~~~

`String.equals` on Base64 text is unsuitable for security-sensitive comparisons. `MessageDigest.isEqual` reduces timing side channels during comparison, though error handling must still avoid acting as an oracle for probing key IDs or secrets.

Never return the expected HMAC, canonical text containing PII, raw secrets, or full bodies in invalid-signature error responses. Return safe error codes and request IDs.

## 17. Atomic Replay Cache and Idempotency Store

| Request | Timestamp | Nonce | Idempotency key | Outcome |
| --- | --- | --- | --- | --- |
| Initial attempt | T1 | N1 | OP-991 | Evaluated per contract |
| Verbatim replay | T1 | N1 | OP-991 | Rejected as replay |
| Valid retry | T2 | N2 | OP-991 | New signature verified; no duplicate payment |

Nonce and timestamp protect **signed-request freshness**. Idempotency keys protect **logical-operation side effects**. A retry uses a fresh nonce/timestamp while keeping the original idempotency key.

### 17.1. Avoiding races when checking nonces

Never do `cache.contains` then `cache.put`: concurrent requests will slip past. Use atomic insert-if-absent keyed by `principal:keyId:nonce` with TTL. Across multiple replicas, per-pod local caches cannot enforce cross-pod replay protection.

TTL must span the full lifetime during which a nonce could appear inside a valid timestamp window. With ±300s skew allowed, too short a TTL lets replays slip through once nonce records expire.

### 17.2. Idempotency is a server-side business rule

The idempotency store should bind the operation key to principal, payload fingerprint, and processing state. When a retry arrives while the first attempt is still executing, the server can return pending or the stored result per contract. A fresh nonce must never justify creating a second payment.

## 18. Retries, Deadlines, and Cancellation with Signed Requests

HTTP clients can retry at multiple layers: service, Reactor, Feign, Apache/OkHttp transport, or gateway. Know which layer issues extra network exchanges, because **resending a signed request verbatim** will be rejected by replay caches.

| Failure | Retry? | Signing behavior |
| --- | --- | --- |
| GET 503 | Possibly, within budget | Fresh nonce/timestamp/tag |
| GET connect failure | Possibly | Sign when the new attempt actually starts |
| POST `429 + Retry-After` | If contract and idempotency allow | Keep operation key; re-sign fresh |
| POST timeout after body | Remote outcome UNKNOWN | Reconcile before retrying |
| Invalid signature | Never blindly retry | Fix canonicalization/key/clock |
| Key revoked | Usually no | Rotate per workflow |
| Non-replayable body | No | Never resend consumed streams |
| Caller cancels during backoff | No | Do not start a new attempt |
| Expired timestamp | Never retry infinitely | Check clock and policy |

~~~mermaid
sequenceDiagram
    participant Caller
    participant Signer
    participant Server
    Caller->>Signer: OP-991, timestamp T1, nonce N1
    Signer-->>Caller: Signature S1
    Caller->>Server: POST attempt 1
    Server->>Server: Commit OP-991
    Server--xCaller: Response lost
    Caller->>Caller: Remote outcome UNKNOWN
    Caller->>Signer: OP-991, timestamp T2, nonce N2
    Signer-->>Caller: Signature S2
    Caller->>Server: POST attempt 2
    Server-->>Caller: Existing result/PENDING for OP-991
~~~

**Re-signing does not automatically make POST retries safe.** Without idempotency/reconciliation, lost responses still risk duplicate transactions.

On caller cancellation, cancel retry timers and in-flight exchanges, and clean up bodies/connections. Never mark an unstarted attempt as sent. Logical deadlines must encompass secret lookup, connection, requests, backoff, and reconciliation.

## 19. Reverse Proxies, HTTP/2, Redirects, and Request Transformations

### 19.1. Proxy target rewriting

Client signs:

~~~http
POST /public/v1/payments?mode=reserve HTTP/1.1
Host: api.example.com
~~~

Yet the gateway forwards:

~~~http
POST /internal/payments?mode=reserve HTTP/1.1
Host: payments-service.local
~~~

If a verifier behind the gateway builds the canonical string from the rewritten request, the method matches while authority/path differ, breaking HMAC. Agree on one approach:

1. Verify signatures **at the gateway before rewriting**.
2. Or have the gateway preserve original URI/authority via trusted metadata used by the verifier per contract.
3. Or define the canonical representation around what the downstream verifier actually observes.

Never trust `X-Forwarded-Host` or `X-Original-URI` sent directly by external clients. Trusted gateways must strip/overwrite forwarded headers, and verifiers must trust only authenticated gateways.

### 19.2. HTTP/2 and pseudo-headers

HTTP/2 uses `:method`, `:path`, `:authority` rather than an HTTP/1.1 request line and `Host` header. A protocol signing raw HTTP/1.1 request-line bytes is not natively HTTP/2-compatible. Sign normalized semantic components per contract, never TCP/TLS frames or chunked transfer framing.

**RFC 9421 HTTP Message Signatures** standardizes covered components, canonical signature bases, and `Signature-Input`/`Signature` fields. It is **not the same** as the demo's custom `X-Signature` header. When upstream supports the standard, prefer a full compliant implementation over ad-hoc canonicalization.

### 19.3. Redirects and Content-Encoding

Redirects can alter host, path, or HTTP method. Never copy signatures/keys to URLs outside the allowlist. For permitted new targets, construct a fresh request and signature matching the redirect policy and credential scope.

If the body is gzipped **after signing**, raw bytes seen by the verifier differ from the signed digest. Client and server must agree whether hashing precedes or follows content coding; in the demo, disable auto-compression. HTTP `Content-Digest` per RFC 9530 carefully distinguishes message content; custom `X-Content-SHA256` in this lesson does not carry RFC syntax/semantics automatically.

## 20. Step-by-Step Signature Mismatch Diagnosis

| Symptom | Possible cause | Safe check |
| --- | --- | --- |
| Only POSTs with bodies fail | JSON bytes/`Content-Type` mismatch | Digest raw test fixture body |
| GETs fail too | Method/path/query/host/key/timestamp | Golden canonical vectors |
| URIs with `%2F` fail | Path decoded/re-encoded | Capture raw request target |
| Multi-parameter queries fail | Ordering/duplicate handling | Test `a=1&b=2` vs. `b=2&a=1` |
| Unicode fails | UTF-8/NFC/NFD mismatch | Hex bytes of test data (no PII) |
| Fails only behind proxy | Rewritten host/path/coding | Recompute canonical at boundary |
| Fails only after redirect | Target/method changed | Disable redirects or re-sign |
| Fails only on retry | Reused nonce/timestamp | Inspect attempt metadata |
| Fails after sitting idle | Cached signed request expired | Sign close to send time |
| Fails on one pod | Clock drift or stale secret version | Compare clocks and key versions |
| Random failures under load | Shared mutable `Mac` instance | Instantiate `Mac` per attempt |
| Only large payloads fail | Streaming/buffering/compression | Byte cap and wire capture |
| HMAC valid yet 401 | Replay, expiry, authorization | Classify post-verify error |
| Right after rotation | Key ID and secret snapshot skewed | Atomic key snapshots |

8-step debugging procedure:

1. Verify protocol version, HMAC algorithm, and Base64/hex encoding.
2. Verify key ID, environment, and secret version **without printing key values**.
3. Check timestamp seconds/milliseconds, UTC, skew, and freshness window.
4. Compare method, raw path/query, authority, and `Content-Type` against a test fixture.
5. Compare SHA-256 of **bytes received by the server** against bytes signed by the client.
6. Compare against independently generated golden canonical bytes/signatures.
7. Inspect all transformations from proxies, redirects, gzip, serializers, and retries.
8. If HMAC matches, check nonce replay, idempotency, and authorization.

Never enable full wire logging with real secrets to debug. Use synthetic credentials and approved test data, logging only metadata and failure categories.

## 21. Observability and Secret Protection

Structured event for a signed request attempt:

~~~json
{
  "dependency": "payments-provider",
  "operation": "reservePayment",
  "routeTemplate": "/v1/payments",
  "method": "POST",
  "signingVersion": "HMAC-SHA256-V1",
  "keyVersion": "partner-2026-a",
  "attempt": 2,
  "httpStatus": 503,
  "durationMillis": 214,
  "failureKind": "UPSTREAM_HTTP",
  "retryDecision": "STOP"
}
~~~

Log `keyVersion` only when it is non-sensitive metadata. Never record raw shared secrets, HMAC tags, signing inputs/canonical strings with PII queries, full bodies, Authorization headers, or API keys. Never use nonces, idempotency keys, or operation IDs as high-cardinality metric labels.

### 21.1. Separating failure kinds

- `SIGNING_CONFIG_ERROR`: missing/invalid key, algorithm, or version.
- `CANONICALIZATION_ERROR`: signer inputs differ from wire representation.
- `TIMESTAMP_OUT_OF_WINDOW` and `CLOCK_SKEW`.
- `REPLAY_DETECTED`.
- `SIGNATURE_INVALID`.
- `AUTHORIZATION_DENIED` after valid signature.
- `UPSTREAM_HTTP_ERROR`, `TRANSPORT_ERROR`.
- `UNKNOWN_REMOTE_OUTCOME` after POST timeout/cancel.

A local signing error before sending has no real HTTP status. Never assign a fake 500 and never auto-retry configuration faults.

## 22. Testing from Primitives to HTTP Test Servers

| Group | Scenario | Expected |
| --- | --- | --- |
| Primitive | RFC 4231 HMAC-SHA256 known-answer | Exact tag |
| Canonical | Fixed clock/nonce/secret/body | Bytes and signature match golden vector |
| Method | Change POST to PUT | Different signature |
| Target | Change host/path/query | Different signature |
| Encoding | `%2F` vs. slash, `+` vs. `%20` | Matches raw target contract |
| Query | Duplicate keys, reordered params | Not altered unexpectedly |
| Unicode | NFC/NFD and percent-encoding | Byte-level deterministic tests |
| Body | JSON differing in whitespace/key order | Digest changes when bytes change |
| Empty | Empty body vs. JSON `null` | Different digests |
| Header | `Content-Type` with appended charset | Matches protocol or rejects |
| Signature | Invalid Base64, wrong tag length | Rejected early |
| Timestamp | Past/future/overflow | Accurate window check |
| Nonce | Verbatim request replay | Rejected |
| Race | Same nonce across two pods | Atomic reserve admits only one |
| Rotation | New/old key IDs during overlap | Picks matching secret |
| Tamper | Flip one body byte post-signing | Rejected |
| Retry | 503 then retry | Fresh nonce/timestamp/tag; same idempotency key |
| Cancel | Cancelled during backoff | No further attempt sent |
| Redirect | 302 to external origin | No credential forwarded |
| Proxy | Rewritten target/coding | Verifies at right boundary |
| Transport | TLS/timeouts/connection reuse | Never alters signed content |
| Logs | Signature verification failure | Zero raw secrets/bodies leaked |

### 22.1. Golden fixture for the demo contract

~~~yaml
name: post-reserve-with-query
method: POST
requestTarget: /v1/payments?mode=reserve
authority: payments.partner.example
contentType: application/json
keyId: test-key-1
timestampSeconds: "1700000000"
nonce: 00000000-0000-4000-8000-000000000001
idempotencyKey: test-op-1
bodyUtf8: '{"orderId":"O-17","amount":125000}'
~~~

To turn the fixture into a golden vector, add expected body SHA-256 and HMAC tag computed/verified independently of the code under test or supplied by the provider. Never use your production signer to generate both expected and actual outputs, as the same canonicalization bug will make the test pass falsely.

Inject `Clock.fixed` and a deterministic nonce supplier in tests; production uses real clocks and high-entropy randomness.

### 22.2. Raw HTTP integration tests

With MockWebServer/WireMock or a custom test server, capture:

1. HTTP method and raw target/path/query.
2. Exact authority/`Host` and signing headers.
3. Raw request body **bytes**, not just deserialized DTOs.
4. Response status and bounded error payloads.
5. Network attempt count, fresh nonces on retries, and preserved idempotency keys.

Compare raw bytes received by the server against the client's hashed `byte[]`; testing JSON object equality does not prove byte equality. Add HTTP/2, TLS, and reverse-proxy rewrite tests when production uses those layers.

## 23. Comprehensive Exercise: Signing Payment Creation Requests

Hypothetical Payment Partner API:

- `POST /v1/payments?mode=reserve` accepts a JSON body and idempotency key.
- HMAC-SHA256-V1 signature per section 3 contract.
- Timestamp skew max ±5 minutes; nonces cannot be reused.
- Server returns 201/202, 429/503, or drops the response after committing.

Exercise tasks:

1. Build a key provider backed by a secret manager/injection returning key ID + secret as an atomic snapshot.
2. Serialize `PaymentCommand` into a single UTF-8 byte array per attempt.
3. Construct raw target, authority, `Content-Type`, timestamp, nonce, and body hash in exact order.
4. Sign with `Mac.getInstance("HmacSHA256")` and Base64-encode the tag.
5. Transmit **exact signed bytes** with JDK HttpClient or WebClient.
6. Build an independent verifier comparing tags via `MessageDigest.isEqual`.
7. Add timestamp window validation and an atomic replay cache.
8. Test percent-encoding, duplicate query keys, Unicode, and JSON whitespace.
9. Test key rotation, revoked keys, and clock skew.
10. Test 503 retries using fresh timestamps/nonces while preserving the idempotency key.
11. Test dropped response after commit → reconciliation without duplicates.
12. Test caller cancellation during backoff → zero new HTTP requests.
13. Test redirects/proxies/gzip and ensure zero key leaks.
14. Emit operation/attempt telemetry without exposing secrets or bodies.

**Acceptance criteria:** verifier accepts only accurately signed payloads; replays are rejected; side effects never duplicate; timeouts, retries, and secret lifecycles remain controlled.

## 24. Pre-Production Review Checklist

1. Does the provider use custom HMAC or RFC 9421? Are official docs and test vectors available?
2. Are HMAC algorithm, secret encoding, Base64/hex, and version agreed?
3. Are canonical fields, ordering, LF/CRLF, and trailing newlines unambiguous?
4. Are method, raw target, authority, and critical business headers protected?
5. Are rules set for duplicate headers, query ordering, percent-encoding, Unicode, and ports?
6. Does the body digest hash the exact transmitted bytes rather than a DTO or second JSON serialization?
7. Can gzip, redirects, proxies, or serializers mutate anything after signing?
8. Are timestamps UTC in the right units, clocks synced, and freshness windows bounded?
9. Are nonces high-entropy, fresh per attempt, and covered by the signature?
10. Is the replay cache atomic, with sufficient TTL, and consistent across replicas?
11. Are secrets stored safely, with atomic key ID and secret rotation?
12. Are HMAC tags compared in constant time, with malformed inputs bounded before decoding?
13. Are authorization and idempotency still enforced after signature verification?
14. Do retries re-sign fresh while keeping idempotency keys, never blindly retrying timed-out POSTs?
15. Are bodies replayable, and is cancellation never misread as rolling back the server?
16. Are HTTPS/TLS verification, origin allowlists, and redirect policies configured?
17. Do tests cover primitive vectors, golden canonical fixtures, and raw HTTP byte captures?
18. Do logs/metrics/traces redact keys, signatures, PII, and raw queries/bodies?
19. Are runbooks ready for key leaks, clock skew, signature mismatches, and replay-store outages?

## 25. References and Standards

- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): HMAC primitive and key/message semantics.
- [RFC 4231 — HMAC test vectors](https://www.rfc-editor.org/rfc/rfc4231): test vectors for HMAC-SHA256.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): covered components, `Signature-Input`, and `Signature`.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): `Content-Digest`, `Repr-Digest`, and Structured Fields.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, headers, request targets, and redirects.
- [Java SE — Mac API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html): HMAC API.
- [Java SE — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html): SHA-256 and `isEqual`.
- [JDK HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): request builders, redirects, body publishers.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient and interceptors.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive request/response, body encoding, and cancellation.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): storing, rotating, and auditing secrets.

**Compatibility warning:** the `X-Signature` and `X-Content-SHA256` headers in this lesson are a **fictional custom protocol**, not standard RFC 9421/9530 fields. Never merely rename headers to `Signature-Input` or `Content-Digest` and claim RFC compliance; implement the full syntax and validation rules of the standards.

## 26. Key Takeaways

1. **HMAC uses a shared secret to authenticate canonical message bytes.** It does not encrypt data, prevent replay by itself, or replace authorization.
2. **Canonical requests are a byte-for-byte contract.** Never arbitrarily sort queries, normalize Unicode, or append newlines.
3. **Serialize the body once and sign the exact transmitted bytes.** Logically equivalent JSON can have completely different digests.
4. **Timestamps require exact units and freshness windows**; they do not replace nonces.
5. **Fresh nonces per attempt plus an atomic replay cache** prevent replay attacks; nonces differ from idempotency keys.
6. **Retries must re-sign** timestamp/nonce/signature while keeping the same operation's idempotency key.
7. **Timeouts/cancellations do not roll back the server.** Never blindly retry side-effecting POSTs.
8. **Proxies, redirects, gzip, and HTTP/2** can alter the representation seen by the verifier; lock down the signing boundary.
9. **Use JCA `HmacSHA256` and constant-time comparison**, never sharing mutable `Mac` instances across threads.
10. **Test primitive vectors, golden canonical data, and raw HTTP bytes**, alongside replay, rotation, race, and network-fault tests.
11. **Prefer RFC 9421 where applicable**, and never mistake a custom HMAC protocol for HTTP Message Signatures.

A properly signing HTTP client does more than compute valid HMAC tags. It **signs the exact bytes observed by the verifier**, enforces timestamps/nonces, prevents replays, preserves idempotency across retries, and protects signing secrets across their entire lifecycle. Paired with bounded observability and thorough tests, HMAC signing becomes a solid building block for reliable HTTP integration under abnormal network conditions.
