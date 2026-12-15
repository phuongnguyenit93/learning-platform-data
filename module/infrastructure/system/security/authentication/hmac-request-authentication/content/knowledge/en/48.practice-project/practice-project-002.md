# Hands-on Project: Writing an HMAC Client Signer for HTTP Requests in Java 17

## 1. Objectives and Business Problem

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server use a **shared secret** to generate and verify an HMAC over a **canonical HTTP request**, including the HTTP method, URI, headers, or body per the signing contract. The server also checks timestamp/nonce for replay protection, manages key rotation, ensures gateway/proxy compatibility, and separates **authentication** from **authorization**.

**Assignment:** build a Java 17 client signer from scratch to sign requests to `orders-api`. The client must accurately sign the method, raw path/query, `Content-Type`, body bytes, timestamp, and nonce, then send real requests via JDK `HttpClient`. The completed solution includes independent test vectors, positive/negative integration tests, proxy tests, and an error-handling runbook.

APIs in the lab:

- `GET /api/orders/{id}`: read an order.
- `POST /api/orders`: create an order with JSON.
- `POST /api/orders/preview`: preview without side effects.

All endpoints are **learning fixtures** on a system you own. Never test credentials or mutations against unauthorized third-party systems.

### 1.1. Required Deliverables

| Deliverable | Contents |
| --- | --- |
| Signing contract | Defines canonical field order, encoding, newlines, algorithm, key ID, and error contract |
| `HmacRequestSigner` | Java 17, signs method/URI/headers/exact body, returns a signed request |
| HTTP adapter | JDK `HttpClient`, does not re-serialize body, does not auto-follow redirects or downgrade |
| Credential fixture | **Test-only** key ID + shared secret, injectable `Clock` and nonce source |
| Golden vectors | Canonical bytes and Base64 MAC confirmed by an independent reference implementation |
| Unit tests | Empty body, Unicode, query encoding, body mutation, input immutability |
| Server integration | Valid/invalid HMAC, timestamp/nonce replay, rotation, `401`/`403`/`5xx` |
| Gateway E2E | Signing public paths, proxy rewrites, spoofed forwarded metadata, and signed-header mutation |
| Runbook | Error triaging, secret protection, acceptance checklist |

The client signer does not decide whether a credential holds the `orders:create` permission. It produces **proof of possession of the shared secret for a specific request**; the server makes authentication and authorization decisions.

## 2. Why Signers Commonly Fail Despite Correct HMAC-SHA256

Three layers must align:

1. **Cryptography:** bytes fed into HMAC and the shared secret must match; `SHA-256(body)` is not an HMAC.
2. **Canonicalization:** client and server construct the exact same byte sequence from method, request target, signed headers, body hash, and timestamp/nonce.
3. **Transport:** the HTTP client and gateway actually transmit and forward the exact signed components.

For example, the client signs:

```text
POST /api/orders
{"sku":"A","quantity":2}
```

but the library sends:

```text
POST /api/orders/
{ "quantity": 2, "sku": "A" }
```

If path and raw body are signed, those two requests must yield different signatures. Never "fix" this by letting the server try multiple path or JSON variants until the MAC matches.

Another error is a client correctly signing `DELETE /api/orders/42` using a read-only credential. The HMAC may be **completely valid**; the server must still deny the unauthorized operation, typically returning `403`. **HMAC does not replace authorization.**

## 3. Trust Boundaries and Project Structure

The Java project can be organized as suggested below:

```text
hmac-client-lab/
  src/main/java/example/hmac/
    HmacRequestSigner.java
    DemoClient.java
  src/test/java/example/hmac/
    SignerGoldenVectorTest.java
    SignerMutationTest.java
    HmacHttpIntegrationTest.java
    GatewayContractTest.java
  src/test/resources/
    golden-vectors/
  docs/
    hmac-v1-contract.md
    client-runbook.md
```

```mermaid
flowchart TD
    A["Provisioned key ID + test secret"] --> D["Java HMAC signer"]
    B["Method + URI + exact body bytes"] --> D
    C["Clock + nonce source"] --> D
    D --> E["SignedRequest freezes request data"]
    E --> F["JDK HttpClient redirects NEVER"]
    F --> G["Gateway / proxy rewrite boundary"]
    G --> H["Spring Security HMAC verifier"]
    H --> I["Credential registry + nonce store"]
    H --> J{"Authentication valid?"}
    J -->|No| K["401 or dependency 5xx"]
    J -->|Yes| L["Authorization"]
    L -->|Denied| M["403 / resource-hiding 404"]
    L -->|Allowed| N["Orders handler"]
```

The client signer does not verify whether a nonce has already been used on the server, does not grant tenant permissions, and does not trust an `X-Verified-Client` header self-declared from the Internet.

## 4. The Lab's HMAC-REQ-V1 Contract

**There is no universal default HMAC canonical format across all APIs.** This lab selects a single illustrative contract:

| Component | Rule |
| --- | --- |
| Protocol | Literal `HMAC-REQ-V1` |
| Algorithm | Wire ID `HMAC-SHA256`; Java JCA `HmacSHA256` |
| Key ID | Header `X-Key-Id`, ASCII grammar |
| Method | Uppercase ASCII; lab supports GET/POST/PUT/PATCH/DELETE |
| URI | `raw path` and `?raw query` if a query **is present** |
| Signed header | `content-type` with exact value or empty string if absent |
| Body digest | Standard Base64 with padding of `SHA-256(exact request entity bytes)` |
| Timestamp | Unix epoch **seconds**, ASCII decimal |
| Nonce | Base64url without padding of 16 bytes from `SecureRandom` |
| MAC | `HMAC-SHA256(secret, UTF8(canonical))`; do not truncate |
| Signature | Standard Base64 with padding, header `X-HMAC-Signature` |
| Newline | Single LF byte `0x0A` between lines, **no trailing LF** |

Wire headers add `X-HMAC-Version`, `X-HMAC-Alg`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce`. HTTP header names are case-insensitive, while canonical values in this contract are processed strictly as specified.

### 4.1. Exact Canonical String

Nine lines joined by `\n`:

```text
HMAC-REQ-V1
alg:HMAC-SHA256
kid:<KEY_ID>
method:<UPPERCASE_METHOD>
target:<RAW_PATH_WITH_OPTIONAL_QUESTION_QUERY>
content-type:<CONTENT_TYPE_VALUE_OR_EMPTY>
body-sha256:<BASE64_SHA256_EXACT_BODY>
timestamp:<UNIX_EPOCH_SECONDS>
nonce:<NONCE>
```

`<...>` are placeholders **for illustration only**; they must be replaced with actual values before signing. Version, algorithm, and key ID are all **inside the MAC input**, preventing a signature from being reinterpreted under different metadata. The server must still check the algorithm allowlist and key policy rather than trusting a client to pick any primitive.

Example:

```http
POST /api/orders?region=vn HTTP/1.1
Host: 127.0.0.1:8080
Content-Type: application/json
X-HMAC-Version: HMAC-REQ-V1
X-HMAC-Alg: HMAC-SHA256
X-Key-Id: lab-key-v1
X-Timestamp: 1795834800
X-Nonce: AQIDBAUGBwgJCgsMDQ4PEA
X-HMAC-Signature: <REAL_BASE64_MAC>

{"sku":"A-12","quantity":2}
```

The fixed timestamp and sequential nonce above are for **test vectors only**, not production requests. Do not resend multiple requests with the same nonce when the server enforces anti-replay.

### 4.2. Fields Not Signed in This Contract

This illustrative contract **does not sign scheme/hostname/port**. This is an intentional limitation, not a universal recommendation. Production requires TLS, audience/service binding, and potentially contract versioning to sign host or authority. The same signature must not be arbitrarily usable against another service with an identical request target.

If a production API uses canonical query normalization, a **new version or frozen rule** must be published rather than silently altering the parser on one side.

## 5. Signer Input Invariants

The signer must:

1. Accept a key ID matching the grammar, within length limits, with no control characters.
2. Use a shared secret with sufficient entropy; the lab requires at least 32 **test-only** bytes.
3. Sign only absolute HTTP(S) URIs with a host and no userinfo or fragment.
4. Normalize the method to uppercase and reject methods outside the contract.
5. Use the exact `Content-Type` value to be sent; reject CR/LF/control chars.
6. Freeze a copy of the `byte[]` body before hashing.
7. Obtain the timestamp from `Clock` and the nonce from a unique per-request source.
8. Compute SHA-256 over **exact bytes**, then HMAC over the UTF-8 canonical string.
9. Build `HttpRequest` from frozen data; never re-serialize JSON.
10. Never auto-follow redirects or auto-retry `POST` with an old signature.

### 5.1. An Empty Body Is 0 Bytes, Not the String `null`

Actual value for an empty byte array:

```text
SHA256(empty_bytes) Base64:
47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=
```

`{}` is 2 bytes, `null` is 4 bytes, and JSON with different whitespace or field ordering yields a different raw digest even if semantically equivalent. HTTP chunked framing is not part of the signed entity bytes in the lab contract.

## 6. Processing Flow Before Sending an HTTP Request

```text
Input: keyId, shared secret, method, absolute URI, Content-Type, exactBody
  -> validate key/method/URI/header/size
  -> clone body bytes
  -> raw target = raw path + optional ?raw query
  -> timestamp = UTC epoch seconds
  -> nonce = secure 16 random bytes Base64url
  -> bodyHash = Base64(SHA256(body bytes))
  -> canonical = 9 lines joined by LF without trailing LF
  -> mac = HMAC-SHA256(secret, UTF8(canonical))
  -> signature = Base64(mac)
  -> SignedRequest(method, URI, exact body, signed headers)
  -> JDK HttpClient sends same bytes
  -> inspect status without leaking credential/signature
```

## 7. Java 17 Source Code: HmacRequestSigner.java

This is a **pure JDK** implementation usable as a starting point. Callers produce body bytes themselves; the signer does not invoke a JSON serializer. `Clock` and the nonce source are injected for deterministic unit tests, while production uses `SecureRandom`.

```java
package example.hmac;

import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;
import java.util.function.Supplier;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestSigner {
    public static final String VERSION = "HMAC-REQ-V1";
    public static final String ALGORITHM = "HMAC-SHA256";
    private static final String JCA_MAC = "HmacSHA256";
    private static final Set<String> METHODS =
            Set.of("GET", "POST", "PUT", "PATCH", "DELETE");

    private final String keyId;
    private final SecretKeySpec signingKey;
    private final Clock clock;
    private final Supplier<String> nonceSource;

    public HmacRequestSigner(
            String keyId, byte[] secret,
            Clock clock, Supplier<String> nonceSource) {

        if (keyId == null ||
                !keyId.matches("[A-Za-z0-9._-]{1,128}")) {
            throw new IllegalArgumentException("Invalid key ID");
        }

        Objects.requireNonNull(secret, "secret");
        if (secret.length < 32) {
            throw new IllegalArgumentException(
                    "Require >=32 bytes of HMAC test secret");
        }

        this.keyId = keyId;
        this.signingKey = new SecretKeySpec(secret, JCA_MAC);
        this.clock = Objects.requireNonNull(clock, "clock");
        this.nonceSource = Objects.requireNonNull(
                nonceSource, "nonceSource");
    }

    public static Supplier<String> secureNonceSource() {
        SecureRandom random = new SecureRandom();
        return () -> {
            byte[] bytes = new byte[16];
            random.nextBytes(bytes);
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(bytes);
        };
    }

    public SignedRequest sign(
            String method, URI absoluteUri,
            String contentType, byte[] exactBody)
            throws GeneralSecurityException {

        Objects.requireNonNull(method, "method");
        Objects.requireNonNull(absoluteUri, "absoluteUri");
        Objects.requireNonNull(exactBody, "exactBody");

        String wireMethod = method.toUpperCase(Locale.ROOT);
        if (!METHODS.contains(wireMethod)) {
            throw new IllegalArgumentException(
                    "Unsupported HTTP method");
        }

        validateUri(absoluteUri);

        String ct = contentType == null ? "" : contentType;
        if (ct.chars().anyMatch(c -> c < 32 || c == 127)) {
            throw new IllegalArgumentException(
                    "Invalid Content-Type");
        }

        byte[] body = exactBody.clone();
        if (wireMethod.equals("GET") && body.length != 0) {
            throw new IllegalArgumentException(
                    "GET body unsupported by lab contract");
        }

        String target = rawTarget(absoluteUri);
        String timestamp = Long.toString(
                clock.instant().getEpochSecond());

        String nonce = Objects.requireNonNull(
                nonceSource.get(), "nonce");

        if (!nonce.matches("[A-Za-z0-9_-]{16,128}")) {
            throw new IllegalArgumentException(
                    "Invalid nonce format");
        }

        String bodyHash = Base64.getEncoder()
                .encodeToString(
                    MessageDigest.getInstance("SHA-256")
                        .digest(body));

        String canonical = String.join("\n",
                VERSION,
                "alg:" + ALGORITHM,
                "kid:" + keyId,
                "method:" + wireMethod,
                "target:" + target,
                "content-type:" + ct,
                "body-sha256:" + bodyHash,
                "timestamp:" + timestamp,
                "nonce:" + nonce);

        Mac mac = Mac.getInstance(JCA_MAC);
        mac.init(signingKey);
        String signature = Base64.getEncoder()
                .encodeToString(mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8)));

        return new SignedRequest(
                absoluteUri, wireMethod, ct, body,
                keyId, timestamp, nonce, signature);
    }

    private static void validateUri(URI uri) {
        String scheme = uri.getScheme();
        if (!uri.isAbsolute()
                || scheme == null
                || (!scheme.equalsIgnoreCase("http")
                    && !scheme.equalsIgnoreCase("https"))
                || uri.getHost() == null
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "Expected absolute HTTP(S) URI without userinfo/fragment");
        }
    }

    private static String rawTarget(URI uri) {
        String path = uri.getRawPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String query = uri.getRawQuery();
        return path + (query == null ? "" : "?" + query);
    }

    public record SignedRequest(
            URI uri, String method, String contentType,
            byte[] body, String keyId, String timestamp,
            String nonce, String signature) {

        public SignedRequest {
            Objects.requireNonNull(uri, "uri");
            Objects.requireNonNull(method, "method");
            Objects.requireNonNull(contentType, "contentType");
            Objects.requireNonNull(body, "body");
            Objects.requireNonNull(keyId, "keyId");
            Objects.requireNonNull(timestamp, "timestamp");
            Objects.requireNonNull(nonce, "nonce");
            Objects.requireNonNull(signature, "signature");
            body = body.clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }

        public HttpRequest toHttpRequest() {
            HttpRequest.BodyPublisher publisher =
                    body.length == 0
                    ? HttpRequest.BodyPublishers.noBody()
                    : HttpRequest.BodyPublishers
                            .ofByteArray(body.clone());

            HttpRequest.Builder builder = HttpRequest
                    .newBuilder(uri)
                    .timeout(Duration.ofSeconds(10))
                    .method(method, publisher);

            if (!contentType.isEmpty()) {
                builder.header("Content-Type", contentType);
            }

            return builder
                    .header("X-HMAC-Version", VERSION)
                    .header("X-HMAC-Alg", ALGORITHM)
                    .header("X-Key-Id", keyId)
                    .header("X-Timestamp", timestamp)
                    .header("X-Nonce", nonce)
                    .header("X-HMAC-Signature", signature)
                    .build();
        }

        @Override
        public String toString() {
            return "SignedRequest[redacted]";
        }
    }
}
```

### 7.1. Explaining Core Design Decisions

- `SecretKeySpec` copies the key bytes at construction time; however, this is **not** a mechanism that guarantees memory zeroization.
- `Mac` is instantiated per request, avoiding sharing stateful instances across threads.
- `Clock` is injectable so tests can use a fixed timestamp independent of wall-clock time.
- `SecureRandom` generates fresh nonces for production requests; fixed nonces belong only in unit test vectors.
- `URI.getRawPath()` and `URI.getRawQuery()` avoid decoding and re-serializing the target.
- `String.join("\n", ...)` pins LF across Windows and Linux.
- The body is copied during signing and on each caller read, so mutating the caller's array post-signing does not change the hashed bytes.
- `HttpRequest.BodyPublishers.ofByteArray(...)` sends the exact frozen body without invoking a JSON serializer a second time.
- `SignedRequest.toString()` is redacted; you must still avoid logging getters, headers, or the raw body.
- The lab does not sign host/scheme, so production requires evaluating audience binding and gateway trust policies.

**Limitation:** Java `URI`/`HttpClient` may normalize certain request targets on send; for percent-encoded slashes, dot segments, empty queries, and duplicate slashes, inspect the actual HTTP bytes arriving at the server. At ingress, ambiguous paths should be rejected/normalized under a unified contract; **do not** relax the firewall just to make signatures pass.

## 8. DemoClient.java: Sign and Send a Local Request

```java
package example.hmac;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.util.Arrays;
import java.util.Base64;

public final class DemoClient {
    public static void main(String[] args) throws Exception {
        String secretB64 =
                System.getenv("LAB_HMAC_SECRET_BASE64");

        if (secretB64 == null || secretB64.isBlank()) {
            throw new IllegalStateException(
                    "Set a TEST-ONLY LAB_HMAC_SECRET_BASE64");
        }

        byte[] secret = Base64.getDecoder().decode(secretB64);

        try {
            URI uri = URI.create(
                    "http://127.0.0.1:8080/api/orders");

            HmacRequestSigner signer =
                    new HmacRequestSigner(
                        "lab-key-v1",
                        secret,
                        Clock.systemUTC(),
                        HmacRequestSigner.secureNonceSource());

            byte[] json = """
                    {"sku":"A-12","quantity":2}
                    """.trim().getBytes(StandardCharsets.UTF_8);

            var signed = signer.sign(
                    "POST", uri, "application/json", json);

            HttpClient http = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpResponse<Void> response = http.send(
                    signed.toHttpRequest(),
                    HttpResponse.BodyHandlers.discarding());

            System.out.println(
                    "HTTP status: " + response.statusCode());
        } finally {
            // Clears only the caller's copy; does not guarantee the JVM
            // or SecretKeySpec holds no remaining copies.
            Arrays.fill(secret, (byte) 0);
        }
    }
}
```

This is a **lab-only** client: do not send requests to default Internet systems. The localhost server must be configured with a test credential `lab-key-v1` and matching secret, conforming to HMAC-REQ-V1, the timestamp window, and the nonce store. In production, use a secret manager or protected provisioning channel; non-loopback environments must use TLS and validate server identity.

`HttpClient.Redirect.NEVER` prevents sending an old signature to a different target. If business rules allow redirects, the caller must validate the new destination/audience, **re-sign with a fresh nonce/timestamp**, manage idempotency, and never send secrets to untrusted hosts.

## 9. Golden Vectors and Independent Reference Signer

A client signer must not be considered correct merely because the production verifier—sharing the same canonicalizer code—accepts its signatures. If both share the same bug, tests stay green. **Independent golden vectors** are needed covering method, raw URI, Content-Type, body bytes, timestamp, nonce, canonical bytes, and expected MAC.

| Field | Illustrative Vector |
| --- | --- |
| `keyId` | `lab-key-v1` |
| `secret` | 32 test-only bytes: hex `01 02 ... 20` |
| `method` | `POST` |
| `target` | `/api/orders?region=vn` |
| `contentType` | `application/json` |
| `body` | `{"sku":"A-12","quantity":2}` |
| `timestamp` | `1795834800` |
| `nonce` | `AQIDBAUGBwgJCgsMDQ4PEA` |
| `expectedCanonical` | 9 LF-delimited lines, no trailing LF |
| `expectedSignature` | Base64 from a verified independent implementation |

### 9.1. Python Reference Signer for Cross-Checking Java

The following Python snippet is a **self-runnable educational example** using a public test secret; never use it in production:

```python
import base64
import hashlib
import hmac

secret = bytes(range(1, 33))  # Public test-only vector.
kid = "lab-key-v1"
body = b'{"sku":"A-12","quantity":2}'
digest = base64.b64encode(
    hashlib.sha256(body).digest()).decode("ascii")

canonical = "\n".join([
    "HMAC-REQ-V1",
    "alg:HMAC-SHA256",
    "kid:" + kid,
    "method:POST",
    "target:/api/orders?region=vn",
    "content-type:application/json",
    "body-sha256:" + digest,
    "timestamp:1795834800",
    "nonce:AQIDBAUGBwgJCgsMDQ4PEA",
])

mac = hmac.new(secret, canonical.encode("utf-8"),
               hashlib.sha256).digest()
print("canonical =", repr(canonical))
print("sha256-body =", digest)
print("signature-base64 =", base64.b64encode(mac).decode())
```

Record the actual output and **pin** it into your Java test's golden vector. Never write a placeholder as an expected signature; never use `HmacRequestSigner.sign()` itself as the oracle. Test the HMAC-SHA256 primitive separately against public known-answer vectors (such as RFC 4231) before debugging HTTP canonicalization.

### 9.2. Java Fixed-Input Setup

```java
Clock fixed = Clock.fixed(
    Instant.ofEpochSecond(1795834800L), ZoneOffset.UTC);

byte[] testSecret = new byte[32];
for (int i = 0; i < testSecret.length; i++) {
    testSecret[i] = (byte) (i + 1);
}

HmacRequestSigner fixture = new HmacRequestSigner(
    "lab-key-v1", testSecret, fixed,
    () -> "AQIDBAUGBwgJCgsMDQ4PEA");
```

`Instant` and `ZoneOffset` must be imported. Fixed nonces are only for vector unit tests; never send them repeatedly to a server with replay defense enabled.

## 10. Unit Tests for the Signer

### 10.1. Deterministic HMAC for Unchanged Inputs

```java
@Test
void fixedVectorMatchesIndependentReference() throws Exception {
    var fixture = publicVectorSigner();

    byte[] body = "{\"sku\":\"A-12\",\"quantity\":2}"
        .getBytes(StandardCharsets.UTF_8);

    var signed = fixture.sign("POST",
        URI.create("http://127.0.0.1:8080/api/orders?region=vn"),
        "application/json", body);

    assertEquals(
        pinnedReferenceSignature(),
        signed.signature());
}
```

`publicVectorSigner()` and `pinnedReferenceSignature()` are test helpers to implement from the vector in Section 9. This is not standalone runnable code, as the expected value must be generated and reviewed by the reference signer.

### 10.2. Defensive Copy for the Body

```java
@Test
void callerCannotMutateSignedBody() throws Exception {
    byte[] input = "original".getBytes(StandardCharsets.UTF_8);

    var signed = signerWithFreshNonce().sign(
        "POST", URI.create("https://api.example.test/api/orders"),
        "text/plain", input);

    input[0] = (byte) 'X';
    byte[] exposed = signed.body();
    exposed[1] = (byte) 'Y';

    assertArrayEquals(
        "original".getBytes(StandardCharsets.UTF_8),
        signed.body());
}
```

`signerWithFreshNonce()` is a test helper. Test invalid inputs: empty/CRLF/overlong key ID; null/under-policy secret; non-HTTP(S) URI, userinfo/fragment; unknown method; Content-Type with control characters; nonce source returning malformed grammar; GET with body.

Do not print secrets, raw signatures, or sensitive payloads in assertion failure output.

## 11. Exact Body Bytes, JSON, and Unicode

Do not call the JSON serializer **once to sign and again to send**. Instead, retain the raw body:

```java
byte[] body = objectMapper.writeValueAsBytes(orderPayload);
var signed = signer.sign("POST", uri, "application/json", body);
HttpRequest wireRequest = signed.toHttpRequest();
```

`objectMapper` is Jackson if your project uses it; the pure-JDK signer in Section 7 **does not** depend on Jackson. Bodies can be binary `application/octet-stream` or UTF-8 with Vietnamese text/emoji:

```java
byte[] body = "{\"message\":\"Xin chào Việt Nam 🌿\"}"
        .getBytes(StandardCharsets.UTF_8);

var signed = signer.sign(
        "POST", uri, "application/json;charset=UTF-8", body);
```

`application/json;charset=UTF-8` and `application/json` differ if the contract signs the raw header value. `{"x":1}` and `{ "x": 1 }` share business meaning but have different bytes, producing different body SHA-256 digests.

For large streaming bodies, use two-pass hashing and a **repeatable publisher** that guarantees emitting the exact hashed bytes within size/memory limits. Never read an `InputStream` once and assume it can replay the exact bytes.

## 12. Raw URI and Variants That Must Be Tested

In the lab, `target = raw path + optional ?raw query`:

| URI | Canonical target |
| --- | --- |
| `https://api.test/api/orders/42` | `/api/orders/42` |
| `https://api.test/api/orders?a=1&b=2` | `/api/orders?a=1&b=2` |
| `https://api.test/api/orders?b=2&a=1` | `/api/orders?b=2&a=1` |
| `https://api.test/api/orders?x=1&x=2` | `/api/orders?x=1&x=2` |
| `https://api.test/api/orders?q=a%20b` | `/api/orders?q=a%20b` |
| `https://api.test/api/orders/%34%32` | `/api/orders/%34%32` |
| `https://api.test/` | `/` |

Do not automatically sort query parameters, decode `%2F`, convert `+` to `%20`, or sign the Spring route pattern `/api/orders/{id}` instead of the actual path `/api/orders/42`. Duplicate query keys can affect semantics, so policy must be explicitly specified.

`URI.getRawPath()` and `getRawQuery()` reflect only the client-side view; Java `HttpClient` or a gateway may normalize the request target. Test raw paths with encoded slashes, trailing slashes, duplicate slashes, dot segments, and empty queries, verifying actual bytes and routing at the server. At ingress, ambiguous paths should be rejected/normalized per a unified contract; **do not** weaken the firewall just to let signatures pass.

Fragments `#...` are not sent in HTTP request targets; the lab signer rejects URIs containing fragments. If Spring `StrictHttpFirewall` or ingress rejects a malformed URI before the verifier, `400` may be a valid security outcome rather than a reason to relax the firewall.

## 13. Timestamp, Nonce, and Replay Prevention

### 13.1. Choosing Clock and Timestamp Format

```java
String timestamp = Long.toString(
        Clock.systemUTC().instant().getEpochSecond());
```

The lab uses **Unix epoch seconds**, not milliseconds or local datetime. The acceptance window must be defined by the server contract (e.g., `±300s` for testing), accounting for clock skew tolerance, boundary moments, and queued requests.

A client-declared timestamp remains untrusted input until the HMAC is verified. The parser may check grammar/length early, but must never issue a principal from a "valid" timestamp alone.

### 13.2. Random Client Nonce, Atomic Server Reservation

`secureNonceSource()` in Section 7 generates 16 bytes from `SecureRandom` and encodes them as unpadded Base64url. Each request must carry a fresh nonce. The server scopes it per appropriate credential/key and performs an atomic reservation, such as Redis `SET key value NX EX ttl` or an equivalent unique constraint. Replicas cannot rely on local `HashSet` instances for distributed replay prevention.

The TTL must ensure an accepted nonce remains recorded for the entire duration the request timestamp **could still be valid**, including skew/window margins. Do not arbitrarily pick a "60s TTL" when the server accepts timestamps across a longer window.

### 13.3. Retries After Timeout and Idempotency

```text
Client sends signed POST with nonce N.
Server verifies, reserves N, creates order.
Response is lost on the network.
Client resends identical POST with nonce N.
Server returns replay rejection: expected behavior.
```

If the client re-signs with nonce M, that is a **new request** to anti-replay and could create a second order. A nonce does not replace a **business idempotency key**. For write APIs, retry only with an approved idempotency strategy, timeout budget, and policy. Never automatically retry with a different secret/key or legacy Basic/API key auth.

### 13.4. Dependency Outages Must Fail Closed

When the key store or nonce store cannot return a safe decision, the server must never let the request reach the handler merely because the HMAC bytes match. The response is typically `503`/`5xx` per API design; the client applies bounded backoff/circuit breaking without dropping the nonce.

## 14. Key Rotation, Credential Scope, and Algorithm Agility

### 14.1. Key ID Is a Lookup Hint, Not an Identity

`X-Key-Id` only helps the server select a credential record. Before MAC verification, a client can declare any ID. The server establishes the principal **after** verifying the MAC, key state, timestamp, and nonce; only then does it apply authority/tenant policies.

Shared secrets must be provisioned securely with proper entropy, service/tenant scope, and clear versioning. Never put raw secrets into headers, URLs, or logs.

### 14.2. Key Rotation

| Key version | State/policy | Client usage |
| --- | --- | --- |
| `lab-key-v1` | Previous allowed during overlap | Sign only until the announced cutoff |
| `lab-key-v2` | Current active | Use the new secret/key ID |
| `lab-key-v0` | Revoked | Must never be accepted by the server |

Rotating keys does not alter the principal's permissions. An HMAC validly verified with an old secret **must still be rejected** if the key is revoked. The client must never try every key or algorithm until an HTTP request succeeds.

### 14.3. Algorithm Agility

The lab pins `HMAC-SHA256`. When `HMAC-SHA512` is needed, you must define a per-credential algorithm allowlist, protocol/canonical version, signed algorithm ID, new signature length, test vectors, and migration cutoff. Never pass raw `X-HMAC-Alg` into `Mac.getInstance(...)` and never accept `alg=none`.

## 15. Authentication vs. Authorization in Practice

| Request | Authentication | Authorization | Expectation |
| --- | --- | --- | --- |
| Client A GETs tenant A order | Valid HMAC, fresh nonce | Has `orders:read`, right tenant | Success |
| DELETE order using read-only key | Valid HMAC, fresh nonce | Lacks `orders:delete` | `403` |
| Tenant A key GETs tenant B order | **Valid HMAC for path B** | Lacks tenant B access | `403` or `404` per hiding policy |
| GET path B while keeping path A signature | Signature mismatch | Does not enter authorization | `401` |
| Revoked key with valid MAC | Key lifecycle failure | No verified identity | `401` |
| Nonce store timeout | Cannot complete authn | Must not ALLOW | `5xx`, fail closed |

HMAC proves **credential possession** for a single request; it does not grant blanket resource access. When writing authorization tests, sign the **forbidden path itself** using a valid test key and fresh nonce. Signing path A and sending path B only tests message integrity, not authorization.

Never treat self-declared `X-Role`, `X-Tenant-Id`, or `X-Key-Id` headers as granted roles or tenants, even if those headers are HMAC-signed.

## 16. Integration Tests with a Real Spring Boot Verifier

Server tests should execute the full `SecurityFilterChain` (Servlet MVC) or `SecurityWebFilterChain` (WebFlux), a test key registry, a nonce store with atomic semantics, and sufficient policy logic to separate authentication from authorization.

### 16.1. Path Binding Test Triad

**Case A — Baseline:**

```text
signed_target = /api/orders/42
sent_target   = /api/orders/42
nonce         = fresh-A
expected      = authentication accepted
```

**Case B — Changed path:**

```text
signed_target = /api/orders/42
sent_target   = /api/orders/43
nonce         = fresh-B (never used before)
signature     = signature for /42, UNCHANGED
expected      = 401 signature mismatch
```

**Case C — Positive control:**

```text
signed_target = /api/orders/43
sent_target   = /api/orders/43
nonce         = fresh-C
expected      = authentication accepted
```

If Case B reuses Case A's nonce, `401` could be caused by replay, yielding a **false positive**. If path B does not exist, the request could return `404` before reaching the verifier. Case C confirms path B is a valid protected route.

### 16.2. Mutation Helper Restricted to Test Sources

```java
static HttpRequest tamperUriForTest(
        HmacRequestSigner.SignedRequest signed,
        URI mutatedUri) {

    HttpRequest.Builder b = HttpRequest
            .newBuilder(mutatedUri)
            .method(signed.method(),
                HttpRequest.BodyPublishers.ofByteArray(
                    signed.body()));

    if (!signed.contentType().isEmpty()) {
        b.header("Content-Type", signed.contentType());
    }

    return b.header("X-HMAC-Version",
                    HmacRequestSigner.VERSION)
            .header("X-HMAC-Alg",
                    HmacRequestSigner.ALGORITHM)
            .header("X-Key-Id", signed.keyId())
            .header("X-Timestamp", signed.timestamp())
            .header("X-Nonce", signed.nonce())
            .header("X-HMAC-Signature", signed.signature())
            .build();
}
```

This helper keeps the old body/headers/signature **while changing the URI on the wire**, verifying whether the server binds the path into the HMAC. Never include this helper in production API code.

### 16.3. HTTP Integration Over Real Transport

```java
var signed = signer.sign(
        "GET",
        URI.create("http://127.0.0.1:" + port
                + "/api/orders/42"),
        "",
        new byte[0]);

var result = httpClient.send(
        signed.toHttpRequest(),
        HttpResponse.BodyHandlers.discarding());

assertEquals(200, result.statusCode());
```

`signer`, `httpClient`, and `port` are fixtures. A 200 status is only valid when the test server holds the corresponding resource and permissions. Add a spy/audit check to confirm the HMAC verifier actually processed the request rather than hitting a `permitAll` endpoint.

### 16.4. Testing with MockMvc/WebTestClient

```java
var signed = signer.sign(
        "POST",
        URI.create("http://localhost/api/orders"),
        "application/json",
        exactJsonBytes);

mockMvc.perform(post("/api/orders")
        .contentType(signed.contentType())
        .content(signed.body())
        .header("X-HMAC-Version",
                HmacRequestSigner.VERSION)
        .header("X-HMAC-Alg",
                HmacRequestSigner.ALGORITHM)
        .header("X-Key-Id", signed.keyId())
        .header("X-Timestamp", signed.timestamp())
        .header("X-Nonce", signed.nonce())
        .header("X-HMAC-Signature", signed.signature()))
    .andExpect(status().isCreated());
```

This snippet assumes POST order creation returns `201`. Never use `@AutoConfigureMockMvc(addFilters=false)` because it bypasses the security chain. With WebFlux, `WebTestClient` must go through the real `SecurityWebFilterChain`; enforce size limits, release `DataBuffer`s, and replay the exact body bytes to the handler. Never call `block()` on the event loop.

### 16.5. Side-Effect Assertions

For invalid MAC, replay, wrong tenant, or missing scope, assert zero business side effects:

```java
verifyNoInteractions(orderMutationService);
```

If a Mockito spy retains history from another test, reset fixtures per test. With WebFlux, also ensure the publisher is not subscribed eagerly when authentication or authorization is denied.

## 17. Gateway/Proxy and Public Canonical Target

The public URI signed by the client might be:

```text
https://api.example.test/public/v1/orders/42
```

The gateway forwards to:

```text
http://orders-svc:8080/internal/orders/42
```

If the contract requires signing the **public request target**, the verifier must verify the HMAC at the edge before rewriting, or the service must receive the **original target via trusted proxy metadata**. Never "try public and internal paths sequentially until the signature matches".

RFC 7239 `Forwarded` defines `for`, `by`, `host`, and `proto`, **not standardized original path/query**. Custom headers like `X-Original-URI` and `X-Forwarded-Prefix` must be stripped/overwritten at ingress if supplied by the client and only accepted from a trusted proxy.

### 17.1. Gateway E2E Tests

| Case | Expectation |
| --- | --- |
| Sign public path A, valid gateway rewrite | HMAC accepted |
| Sign A, send B with A's signature, fresh nonce | HMAC rejected |
| Gateway alters signed Content-Type/body | Signature mismatch |
| Query order changed under raw query contract | Signature mismatch |
| Client sends spoofed `X-Original-URI` | Does not alter trusted canonical target |
| Key belongs to a different service audience | Rejected by credential scope |
| Signed request hits service directly | Still enforces security trust boundary |
| Revoked key or nonce store outage | Reject/fail closed, controller does not run |

Testing only on localhost does not prove public API and gateway compatibility. Test against the actual proxy configuration or an environment simulating the verified trust boundary.

## 18. Comprehensive Security Test Matrix

| Group | Test | Expectation |
| --- | --- | --- |
| Crypto | SHA256 empty bytes | Known-answer Base64 |
| Crypto | HMAC-SHA256 vector | Matches independent reference |
| Canonical | Same input, fixed time/nonce | Deterministic |
| Canonical | Mutate method/path/query/header/body | Reject |
| Canonical | Body JSON whitespace or Unicode changes | Different digest if bytes change |
| Canonical | Percent encoding / empty query | Follows raw target contract |
| Input | Missing/duplicate header / malformed Base64 | Reject without parser 500 |
| Input | Invalid URI, fragment | Signer fails early |
| Freshness | Current timestamp | Accepted with valid MAC |
| Freshness | Expired/future timestamp | Rejected |
| Freshness | Replay same nonce | Rejected on second attempt |
| Freshness | Concurrency across two replicas with same nonce | At most one accepted |
| Credential | Active/previous allowed | Accepted per policy |
| Credential | Revoked/unknown | Rejected |
| Authorization | Valid HMAC, missing permission | 403 |
| Authorization | Valid HMAC, wrong tenant | Denied |
| Failure | Key store / nonce store timeout | 5xx, fail closed |
| Gateway | Public target/rewrite | Per contract |
| Gateway | Spoofed forwarded headers | No bypass |
| Transport | Redirect/timeout | No auto-retry causing duplicate operations |
| Privacy | Logs/traces/metrics | No leaked secret/MAC/body |
| Concurrency | Parallel `sign()` | Valid signatures, independent nonces |

Asserting "status != 200" is insufficient. Mutation tests must prove the verifier actually received the request and rejected it due to a signed-field mismatch, not merely `404`, `403`, or nonce replay.

## 19. HTTP Responses, Errors, and Client Retry Policy

| Response | Preliminary Interpretation | Handling |
| --- | --- | --- |
| `2xx` | Endpoint succeeded per contract | Read body/business status; do not assume all business successes are 200 |
| `400` | Invalid syntax/contract input | Fix URI, headers, body; do not retry indefinitely |
| `401` | HMAC authentication did not complete | Check clock/nonce/key/version/canonical bytes; **never fall back to Basic/API key** |
| `403` | Principal may be authenticated but lacks permission | Check scopes, tenant/resource ownership |
| `404` | Route/resource missing or resource-hiding policy | Do not conflate with signature mismatch |
| `409` | Business conflict/idempotency | Follow idempotency contract |
| `429` | Rate limiting | Bounded backoff, verify retry safety |
| `5xx` | Server/dependency could not produce a valid result | Bounded retry/circuit breaker; never bypass HMAC |
| Network timeout | Unknown whether server processed the request | Check idempotency/transaction status; do not blindly resend POST |

HTTP status is only partial evidence: a proxy can return errors before the HMAC verifier. Integration tests need audits/spies inspecting the security stage to avoid misattribution.

### 19.1. Do Not Use 401 as a Downgrade Signal

Wrong:

```text
HMAC-SHA256 401 -> try HMAC-SHA512
HMAC-SHA512 401 -> try Basic
Basic 401 -> try legacy API key
```

A `401` can result from wrong body hashing, clock skew, nonce replay, a revoked key, or gateway rewriting. Falling back to weaker schemes does not fix the root cause and opens attack paths. Switch protocols or algorithms only under an **authenticated policy** with versions and cutoffs.

### 19.2. Do Not Mutate Raw Target on Retry

If the server returns `307` or `308`, HTTP method and body may be preserved, but the URI changed. The old signature is no longer valid when the signed target differs. The client must validate the redirect destination/audience, decide whether the request may be repeated, re-sign with a fresh nonce, and use idempotency if the API has side effects.

## 20. Protecting Secrets, Signatures, and Telemetry Data

**The shared secret is a security credential**, not debug data. A production client signer must:

1. Never hard-code or commit production secrets into source code, test vectors, CI artifacts, or issue trackers.
2. Use an authenticated secret manager/provisioning flow with clear key IDs/versions and least privilege.
3. Never pass raw secrets in URLs/queries, and never log the `X-HMAC-Signature` header, expected MAC, or full canonical string.
4. Never log raw bodies/queries containing tokens or PII; never write secrets into tracing baggage/attributes.
5. Use TLS with server identity validation for network connections outside loopback.
6. Set `HttpClient.Redirect.NEVER`; never automatically forward credentials to unknown hosts.
7. Keep test keys isolated from production; public golden vector keys **must never** be installed on production servers.
8. Never use raw key IDs, nonces, signatures, order IDs, or URIs as metric labels.
9. When rotating, manage old secrets through their lifecycle and revoke on cutoff; never log either old or new keys.
10. On suspected key compromise, follow the incident runbook: restrict access to evidence, rotate/revoke, and assess blast radius.

The redacted `toString()` in the example blocks only one logging path. The `signature()`, `nonce()`, and `body()` getters still expose data; JSON reflection serializers, HTTP wiretaps, proxy access logs, and exception dumps can leak them unless configured safely.

### 20.1. Bounded Metrics for Integration Tests

Server-side events/metrics such as these can be used if the application is instrumented:

```text
hmac.authentication.outcome=accepted|rejected|unavailable
hmac.authentication.reason=invalid_signature|replay|expired|...
hmac.authorization.outcome=allowed|denied
hmac.credential.key_class=current|previous_allowed
hmac.gateway.route_class=orders
```

These names are **custom metric suggestions**, not built-in Spring Boot meters. Never treat a client-declared `X-Key-Id` as a verified client identity before verifying MAC and freshness.

## 21. Phased Implementation Plan

### Phase A — Specification Before Coding

1. Write the nine-line canonical format with LF delimiters and no trailing newline.
2. Specify raw URI/path/query, Content-Type value, and exact body bytes.
3. Define Unix epoch seconds, nonce format, and Base64 signature encoding.
4. Define key ID/algorithm/protocol version and credential scope.
5. Author at least three golden vectors: empty body, Unicode JSON, encoded query.
6. Explicitly note the v1 unsigned-host limitation and audience policy recommendations.

**Gate criteria:** two independent signer authors can produce identical canonical bytes from the same request without guessing encoding rules.

### Phase B — Java Signer and Transport

1. Implement `HmacRequestSigner` per Section 7.
2. Configure `Clock` and `Supplier<String>` nonce source.
3. Validate URI/method/header/body-size, and freeze body bytes.
4. Hash exact body, HMAC the canonical string, and Base64-encode the signature.
5. Build `SignedRequest` and `HttpRequest` with matching method/URI/body/headers.
6. Disable automatic redirects and arbitrary retries.
7. Protect secrets/signatures from logs and test failure dumps.

**Gate criteria:** golden vectors match the independent oracle; caller mutations cannot alter the signed body.

### Phase C — Server Integration

1. Provision an active test credential and a lifecycle-aware key registry.
2. Route requests through the real HMAC security filter/manager.
3. Test success, invalid signature, expired timestamp, and nonce replay.
4. Test key rotation overlap, revoked keys, and malformed signature lengths.
5. Test `401` vs. `403`, resource/tenant authorization, and zero side effects.
6. Test key store/nonce store timeouts: **fail closed**.
7. Run concurrency tests with the same nonce across multiple replicas.

**Gate criteria:** valid HMAC cannot bypass permissions; invalid requests never reach business logic; replay is blocked atomically.

### Phase D — Gateway, CI, and Operations

1. Test public targets through gateway rewrites.
2. Test spoofed forwarded/original URIs and signed header mutations.
3. Verify the Java client sends the real raw URI, especially percent-encoding.
4. Verify logs/traces/metrics and artifacts contain no credentials.
5. Integrate golden-vector unit tests and security integration tests into CI.
6. Write runbooks for `401`/`403`/`5xx`, key rotation, and gateway deployment.

**Gate criteria:** a signed request produces the expected outcome **at the public entrypoint**, not just in unit tests.

## 22. Common Failures and Troubleshooting

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Every request returns `401` | Wrong secret/key ID/contract version/timestamp | Golden vector, key registry test |
| GET succeeds, POST JSON returns `401` | JSON serializer/body bytes or Content-Type mismatch | Sign and send the exact same `byte[]` |
| Fails only on Windows | CRLF from `System.lineSeparator()` | Pin LF `0x0A` |
| Fails only on encoded paths | Percent decoding/URI normalization | Wire capture + firewall policy |
| Succeeds locally, fails through gateway | Path/query/header rewrite or body encoding | Test public target through proxy |
| Invalid signature after redirect | Sent old signature to new URI | Disable auto-redirect and re-sign per policy |
| Retried request rejected as replay | Old nonce already reserved | Distinguish timeout vs. idempotency |
| Client in another timezone gets `401` | Epoch millis vs. seconds / local time | UTC epoch seconds and clock sync |
| Request gets `403` despite valid HMAC | Missing authority or wrong tenant | Authorization policy, do not blindly change secrets |
| Key v1 works, key v2 fails | Mismatched key version/secret reference | Registry + rotation cutoff |
| `5xx` when Redis fails | Anti-replay failing closed | Restore dependency, never remove check |
| Path tamper test passes falsely | Duplicate nonce or 404 route | Fresh nonce + positive control |
| CPU spikes under concurrent signing | Shared mutable `Mac` or crypto allocations | Per-call Mac, benchmark profile |
| Logs leak signatures | Wiretap/debug/exception dumps | Redaction allowlist, security logging tests |

Never resolve a `401` by removing the path from the canonical string or disabling the nonce check. That might make a demo "work", but it destroys authentication guarantees.

## 23. Upgrades After Completing the Baseline

Extensions should use versioned signing contracts with dedicated test vectors:

- Signing multiple headers via an allowlist and canonical duplicate/whitespace rules.
- Signing host/audience to prevent cross-service replay; verify HTTP/2 `:authority`.
- HMAC-SHA512 with authenticated algorithm negotiation, disallowing `alg=none`.
- Streaming hashes and repeatable publishers with max body size limits.
- Credential provider backed by a secret manager/KMS, with cutoff-based key rotation and cache invalidation.
- Cross-language golden vectors (Go/JavaScript/Python/Java).
- Synthetic non-mutating signed probes across multi-region gateways.
- Raw percent-encoded URI and proxy canonical target tests under HTTP/1.1 and HTTP/2.
- Reactive clients/WebFlux, backpressure, timeouts, and `DataBuffer` retention.
- Thread-safe high-throughput signing without sharing mutable `Mac` instances.

Never add "try every key/protocol/algorithm until the server returns 200". Maintain a single authenticated selection, explicit policies, and zero downgrades.

## 24. Project Acceptance Checklist

| Criterion | Evidence |
| --- | --- |
| Clear protocol contract | Nine canonical lines, LF, encoding, URI, body, version |
| Correct HMAC primitive | Independent known-answer test |
| HTTP golden vectors | Canonical bytes + signature match reference signer |
| Frozen inputs | Mutating caller `byte[]` post-signing does not change request |
| Correct clock/nonce | Epoch seconds, `SecureRandom`, fixed nonce only in unit tests |
| Correct wire transport | JDK `HttpClient` does not re-serialize or auto-redirect |
| Correct authentication | Valid accepted; mutated/expired/replayed rejected |
| Separate authorization | Valid HMAC lacking scope/tenant is still denied |
| Key rotation | Current/previous/revoked states tested |
| Fail-closed | Key/nonce/policy unavailable yields zero side effects |
| Gateway compatible | Public path through rewrites, spoofing negative cases |
| Secure logging | No secrets/signatures/sensitive bodies exposed |
| Trustworthy tests | Fresh nonces for mutations, positive control on path B |
| Documentation | Code, golden vectors, test output, troubleshooting runbook |

### Suggested Score Breakdown

| Category | Weight |
| --- | ---: |
| Contract and canonicalization | 25% |
| Java signer and HTTP transport | 25% |
| Golden vectors and unit tests | 15% |
| HMAC/anti-replay/authz integration | 20% |
| Gateway, privacy, operations | 15% |

This is an **educational grading rubric**, not a security certification standard. Without anti-replay or authorization tests, an application should never be deemed "secure" simply because of a high total score.

## 25. Self-Check Questions and Conclusion

**Q1.** If a client holds the shared secret and validly signs `DELETE /api/orders/42`, must the server allow the deletion?  
**A:** No. A valid HMAC only proves the request was signed with a valid credential; deletion rights belong to authorization.

**Q2.** Why shouldn't the server deserialize JSON and re-serialize it to compute the HMAC?  
**A:** When the contract signs exact raw bytes, re-serialization can alter whitespace, field ordering, or encoding and change the digest.

**Q3.** When the nonce store fails, is a valid HMAC enough to keep accepting requests?  
**A:** No. Anti-replay cannot be guaranteed; the server must fail closed per policy.

**Q4.** Can a signature be reused when a redirect only changes the host?  
**A:** The lab contract does not sign the host, yet credentials must still carry audience/scope; never automatically forward a signed request to a new service/host. In production, consider binding host/audience in a new version.

**Q5.** Why does testing "sign path A then send path B" require a fresh nonce and a positive control on B?  
**A:** To separate signature mismatch from replay or 404, proving the verifier actually protects the request target.

**Q6.** Once the server finds the key ID in the registry, can it immediately create the principal?  
**A:** Not yet. The key ID is self-declared by the client; MAC, key state, timestamp, and nonce must all succeed first.

**Q7.** Can `HmacSHA256` be swapped for `HmacSHA512` in code without bumping the contract version?  
**A:** Not by default. Algorithm ID, signed metadata, signature length, allowlist, golden vectors, and migration must be defined together.

**Conclusion:** Writing a correct **HMAC client signer** goes far beyond calling `Mac.getInstance("HmacSHA256")`. You must sign the **exact canonical method, raw request target, signed headers, exact body bytes, timestamp, nonce, and key version**, and then send the exact signed request over HTTP transport. Independent golden vectors, negative mutation tests, replay protection, gateway compatibility, and separating authentication from authorization are all mandatory evidence for completing the project. A valid signature protects the authenticity and integrity of a **specific request**, while **business permission is always decided by the server**.
