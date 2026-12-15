# Sending HMAC-Signed Requests: From Canonical Bytes to Real HTTP

When discussing "request signing," learners often focus solely on calling `Mac.doFinal()`. Yet **a signature only has meaning if the client actually sends the exact method, URI, headers, and body used during signing**. A client can compute HMAC-SHA256 accurately and still accidentally let an HTTP library change query encoding, a JSON serializer append a newline, or an interceptor mutate a header; the server receives **a different request** and computes a mismatched signature.

**Sending the request** connects **canonical request, shared secret, signature header, and HTTP client** into a verifiable network action. This is part of the **Signing Requests** chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication with HMAC using a shared secret and canonical request covering method, URI, headers, or body per signing contract; verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and separating authentication from authorization.

This lesson takes the **sender (client)** perspective and uses a local test server to prove the server reconstructs the exact same signing string. The goal is not merely "sending an HTTP POST," but **sending the exact bytes that govern authenticity**, handling network failures safely, and knowing how to test realistically.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the exact sequence **create payload → freeze bytes → build canonical request → HMAC → Base64 signature → build HTTP request → send**.
2. Align sources for method, raw URI/query, signed headers, and raw body between signed data and transmitted data.
3. Send signed HTTP requests using **Java 17 `HttpClient`**, using `BodyPublishers.ofByteArray(...)` to preserve body bytes.
4. Generate UTC timestamps and sufficiently random nonces, handling retries with **fresh nonces** without causing unintended business duplication.
5. Diagnose failures from client encoding, gateway rewrites, credential/key rotation, replay, authorization, and network errors.
6. Build end-to-end tests with a local Java server verifying real requests and responses, and identify the demo's boundaries compared to production systems.

## 2. How must a signed request be sent?

Suppose partner `partner-a` submits an order creation request:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

Values in `<...>` are **placeholders**, not real signatures. Each component has a distinct role:

| Component | Where does the client decide it? | Why does it matter when sending? |
| --- | --- | --- |
| Method `POST` | API contract and `HttpRequest.Builder.POST`. | Switching to `PUT` or `PATCH` changes the action and signing string. |
| Raw target `/v1/orders?channel=partner` | URI constructed before signing. | Query order, percent-encoding, path, and `?` must stay consistent. |
| `Content-Type` | Header configured in the HTTP builder. | Server must parse the body under the exact signed media type. |
| `X-Key-Id` | Client-configured credential. | Server looks up **one** ACTIVE secret by key ID; key ID is not the secret. |
| `X-Timestamp` | UTC time generated for this transmission. | Server checks time window; must be included in the signature. |
| `X-Nonce` | Fresh random value for this transmission. | Prevents replay when server claims nonces once. |
| Raw JSON body | A single serialized UTF-8 `byte[]`. | HTTP publisher must send the **exact bytes** hashed. |
| `X-Signature` | Base64 of HMAC over canonical request. | Server decodes and compares tags, **never** trusting it as identity before verification. |
| Transport | `https://...` and HTTP version chosen by client. | TLS secures the channel; gateways may translate HTTP/1.1 ↔ HTTP/2. |

**Important distinction:** `Host` and scheme can affect routing. This lesson's contract uses a **fixed audience** `orders-api-local` for the demo; multi-vhost or multi-tenant production services must bind trusted authority or pin specific hosts. Never assume signing path alone suffices for every topology.

## 3. Sending workflow: prepare everything before signing

A consistent eight-step workflow:

1. **Select credential:** load `keyId` and shared secret for the target client, audience, and environment. Secrets must come from a secret manager/keystore; never put them in URLs, logs, or production source code.
2. **Select method and URI:** lock `POST` method token, raw path, and raw query. Never rebuild the URI after signing.
3. **Produce body bytes once:** serialize the payload into a UTF-8 `byte[]`. Never sign `object.toString()` and let the HTTP library serialize a different object.
4. **Select signed headers:** e.g., `Content-Type: application/json`, `X-Key-Id`, timestamp, and nonce; define canonical ordering.
5. **Generate freshness fields:** UTC timestamp at second precision and fresh nonce from `SecureRandom` (e.g., 16 bytes unpadded Base64URL).
6. **Build canonical UTF-8 bytes:** include version, audience, method, raw target, signed headers, and SHA-256 of raw body bytes; use LF between lines with no trailing LF.
7. **Compute HMAC and encode:** `Mac.getInstance("HmacSHA256")` with secret; `doFinal(canonicalBytes)` produces 32 bytes; encode as 44-char padded standard Base64 and prepend `v1=`.
8. **Send exact signed request:** attach headers in `HttpRequest.Builder`, use `BodyPublishers.ofByteArray(body)`, send via `HttpClient`, and handle status/timeouts. Ensure no interceptor alters signed fields between steps 7 and 8.

```mermaid
flowchart TD
    A["Client identity + secret for keyId"] --> B["Method, URI, Content-Type"]
    B --> C["Serialize JSON once into byte[]"]
    C --> D["UTC timestamp + fresh 128-bit nonce"]
    D --> E["UTF-8 canonical request: method + target + signed headers + SHA256(body)"]
    A --> F["HMAC-SHA256(secret, canonical bytes)"]
    E --> F
    F --> G["Standard Base64, full 32-byte tag → X-Signature v1=..."]
    G --> H["Java HttpRequest: exact same URI, headers, byte[]"]
    H --> I["HttpClient.send over HTTP/TLS"]
    I --> J["Gateway/verifier rebuilds canonical request from received bytes"]
    J --> K["MAC + timestamp + nonce + authz"]
```

Core insight: **the signature is not a client "claim" for the server to trust**. The server builds canonical bytes from the actually received HTTP request, selects the secret from the registered key ID, and computes the expected MAC. Thus, the client must guarantee **the transmitted HTTP request matches the signed snapshot**.

## 4. Illustrative signing contract HMAC-SHA256-V1

This example uses an **application-defined** protocol, not a universal standard for every HMAC HTTP API:

| Rule | Lesson HMAC-SHA256-V1 |
| --- | --- |
| Audience | `orders-api-local` for loopback demo; production uses a service/environment-specific audience. |
| Method | Exact `POST`, no automatic case folding. |
| Raw target | Exact `/v1/orders?channel=partner`. |
| HTTP body | UTF-8 JSON, **raw content bytes** preserved intact; max 8 KiB in demo. |
| `Content-Type` | Exact `application/json`, single value, no extra encoding parameters. |
| `Content-Encoding` | Forbidden in V1; no body compression. |
| `X-Key-Id` | Credential identifier included in the canonical request. |
| `X-Timestamp` | UTC ISO-8601 at second precision, e.g., `2026-11-28T02:00:00Z`; ±300-second window. |
| `X-Nonce` | 16 CSPRNG bytes, unpadded Base64URL (22 chars); single-use. |
| Body hash | SHA-256 over **raw body bytes**, lowercase hex. |
| Canonical assembly | UTF-8, one line per item, LF (`\n`) separated, no trailing LF. |
| Algorithm | `HmacSHA256`, using the full **32-byte** MAC tag. |
| `X-Signature` | `v1=` + padded standard Base64 of 32 bytes (44 Base64 chars, 47 chars including prefix). |

Canonical request for the opening example:

```text
HMAC-SHA256-V1
orders-api-local
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY>
```

The client replaces the last line with the real digest, then computes:

\[
\begin{aligned}
D &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalString\ containing\ hex}(D)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K,C),\\
\mathrm{signatureValue} &= \texttt{v1=} \Vert \operatorname{Base64}_{\mathrm{padded}}(T).
\end{aligned}
\]

**SHA-256(body) is not HMAC**: the unkeyed body digest merely represents the payload inside the canonical string. HMAC over that entire string proves the sender holds the secret and binds **action, URI, headers, payload, and freshness together**.

### Why not sign `Content-Length`?

`Content-Length` and transfer framing can change when a proxy converts HTTP/1.1 chunked encoding into HTTP/2 DATA frames even though **content bytes** stay identical. V1 hashes content bytes **after the HTTP parser strips transport framing**. The server must still validate framing safety, content length/truncation, and request smuggling at ingress; merely signing `Content-Length` does not solve parser discrepancies.

### Why not sign `Host` directly in the demo?

The demo runs on a single loopback origin, one audience, and one fixed endpoint to highlight canonical signing cleanly. In production with multiple domains or host-based tenants, bind **trusted authority/host** via an explicit signing contract and test discrepancies between public host and backend host behind TLS termination. Never trust client-supplied `Host` in place of audience configuration or secret selection.

## 5. Java 17: preparing requests with `HttpClient`

Java 17 includes `java.net.http.HttpClient` and `HttpRequest` in the standard JDK. When body bytes must stay untouched:

```java
byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);

// Create body once and pass this exact array to both SHA-256 and network send.
// In the full example below, these values enter the canonical string.
java.net.http.HttpRequest request = java.net.http.HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/json")
        .header("X-Key-Id", keyId)
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .POST(java.net.http.HttpRequest.BodyPublishers.ofByteArray(body))
        .build();
```

This is an **integration snippet**, not a standalone program: `uri`, `keyId`, `timestamp`, `nonce`, and `signature` are built from the **same request** prior to invoking the builder.

**Never** use `BodyPublishers.ofString(json)` with a different string from what was signed, run a second `ObjectMapper` serialization, or let interceptors mutate URI/headers after computing HMAC. `ofString(json, StandardCharsets.UTF_8)` can work if serialization and encoding are consistent, yet `ofByteArray(body)` makes "sign these bytes, send these bytes" explicit.

### URI and raw query

A query ordered as:

```text
/v1/orders?channel=partner&currency=VND
```

differs from:

```text
/v1/orders?currency=VND&channel=partner
```

at the **raw byte** level. If an HTTP client builds URIs from an unordered `Map` or encodes `%2F` differently from what was signed, the server's HMAC computation over the raw request target will fail. **Freeze a single `URI` instance**, extract the raw target from it per rules, and pass that **exact `URI`** to `HttpRequest`. Never sign a normalized mapper path and transmit a different URI.

With Java `URI`, `getRawPath()` and `getRawQuery()` preserve percent escapes already present in the **`URI` object**. Still, proxies, gateways, or HTTP stacks can alter the URI **before the verifier sees it**; calling Java methods named "Raw" does not prove end-to-end byte preservation.

### Headers that affect body interpretation

`Content-Type` normally must be signed to bind backend parsing. If gzip is supported, specify whether hashed bytes sit **before or after decompression** and sign `Content-Encoding`. In this lesson's V1, **Content-Encoding is forbidden** to eliminate ambiguity. A client must not send `Content-Encoding: gzip` while hashing decompressed bytes or vice versa.

## 6. Java 17: demo sending real requests to a loopback server

The program below is **self-contained** on JDK 17 with no external libraries. It starts the JDK `HttpServer` on **127.0.0.1**, builds an HTTP request with `HttpClient`, signs it with HMAC-SHA256, and sends it to the server in the same JVM. The server **never trusts a pre-baked client signature**: it reads the received method, URI, headers, and body, rebuilds canonical bytes, computes HMAC, and validates timestamp and nonce.

**For learning/testing only:** the demo uses **plaintext HTTP on loopback**, shares the secret within the same process, and keeps nonces in JVM memory. **Production must use HTTPS**, a dedicated registry/secret manager, a shared multi-instance nonce store, and hardened ingress parser/gateway checks. Never deploy this prototype verbatim on the Internet.

Save as `SignedRequestSendDemo.java`, compile and run with full JDK 17 (including `jdk.httpserver`). Depending on the JDK image or module setup, `--add-modules jdk.httpserver` may be needed.

```java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.time.format.DateTimeParseException;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedRequestSendDemo {
    private static final String VERSION = "HMAC-SHA256-V1";
    private static final String AUDIENCE = "orders-api-local";
    private static final String TARGET = "/v1/orders?channel=partner";
    private static final String KEY_ID = "partner-a-202611";
    private static final String CONTENT_TYPE = "application/json";
    private static final String ALGORITHM = "HmacSHA256";
    private static final String SIG_PREFIX = "v1=";
    private static final int MAX_BODY = 8192;

    private SignedRequestSendDemo() {}

    private static String rawTarget(URI uri) {
        String path = uri.getRawPath();
        String query = uri.getRawQuery();
        if (path == null) {
            throw new IllegalArgumentException("Missing path");
        }
        return query == null ? path : path + "?" + query;
    }

    private static byte[] readBounded(InputStream in, int limit)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[2048];
        int count;
        while ((count = in.read(buffer)) != -1) {
            if (count > limit - output.size()) {
                throw new IllegalArgumentException("Body too large");
            }
            output.write(buffer, 0, count);
        }
        return output.toByteArray();
    }

    private static String singleHeader(Headers headers, String name) {
        List<String> values = headers.get(name); // Header names are case-insensitive.
        if (values == null || values.size() != 1) {
            throw new IllegalArgumentException("Missing/duplicate: " + name);
        }
        return values.get(0);
    }

    private static void validateSignedFields(
            String method, String target, String type, String keyId,
            String timestamp, String nonce, byte[] body) {
        if (!"POST".equals(method) || !TARGET.equals(target)
                || !CONTENT_TYPE.equals(type)
                || !KEY_ID.equals(keyId)
                || body == null || body.length > MAX_BODY
                || timestamp == null
                || !timestamp.matches(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || nonce == null || nonce.length() != 22) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(nonce);
            if (bytes.length != 16
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(bytes).equals(nonce)) {
                throw new IllegalArgumentException("Invalid nonce");
            }
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce", ex);
        }
        try {
            Instant.parse(timestamp);
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("Invalid UTC timestamp", ex);
        }
    }

    private static byte[] canonical(
            String method, String target, String type, String keyId,
            String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {
        validateSignedFields(method, target, type, keyId,
                timestamp, nonce, body);
        String hash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, method, target,
                "content-type:" + type,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestamp,
                "x-nonce:" + nonce,
                "sha256:" + hash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] bytes)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("Credential not provisioned");
        }
        Mac m = Mac.getInstance(ALGORITHM);
        m.init(new SecretKeySpec(secret, ALGORITHM));
        return m.doFinal(bytes);
    }

    private static String sign(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        return SIG_PREFIX + Base64.getEncoder()
                .encodeToString(mac(secret, canonical));
    }

    private static boolean verify(
            byte[] secret, byte[] canonical, String signature)
            throws GeneralSecurityException {
        if (signature == null || !signature.startsWith(SIG_PREFIX)
                || signature.length() != 47) {
            return false;
        }
        String encoded = signature.substring(SIG_PREFIX.length());
        if (!encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return false;
        }
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(encoded)) {
            return false;
        }
        return MessageDigest.isEqual(mac(secret, canonical), supplied);
    }

    private static void reply(HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(bytes);
        }
    }

    public static void main(String[] args) throws Exception {
        // Single secret for both sides in demo; production provisions via registry.
        byte[] sharedSecret = new byte[32];
        SecureRandom random = new SecureRandom();
        random.nextBytes(sharedSecret);
        Set<String> seenNonces = ConcurrentHashMap.newKeySet();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/orders", exchange -> {
            try {
                if (!"POST".equals(exchange.getRequestMethod())
                        || !TARGET.equals(
                              rawTarget(exchange.getRequestURI()))) {
                    reply(exchange, 404, "{\"error\":\"not-found\"}");
                    return;
                }

                // Demo HTTP adapter: block missing/duplicate signed values.
                // Production must check duplicate/merged headers at ingress.
                Headers headers = exchange.getRequestHeaders();
                if (headers.containsKey("Content-Encoding")) {
                    reply(exchange, 400, "{\"error\":\"bad-request\"}");
                    return;
                }
                String type = singleHeader(headers, "Content-Type");
                String keyId = singleHeader(headers, "X-Key-Id");
                String timestamp = singleHeader(headers, "X-Timestamp");
                String nonce = singleHeader(headers, "X-Nonce");
                String signature = singleHeader(headers, "X-Signature");

                byte[] receivedBody =
                        readBounded(exchange.getRequestBody(), MAX_BODY);
                byte[] expectedCanonical = canonical(
                        exchange.getRequestMethod(),
                        rawTarget(exchange.getRequestURI()),
                        type, keyId, timestamp, nonce, receivedBody);

                if (!verify(sharedSecret, expectedCanonical, signature)) {
                    reply(exchange, 401, "{\"error\":\"unauthorized\"}");
                    return;
                }

                Instant now = Instant.now();
                Instant requestTime = Instant.parse(timestamp);
                if (requestTime.isBefore(now.minusSeconds(300))
                        || requestTime.isAfter(now.plusSeconds(300))) {
                    reply(exchange, 401, "{\"error\":\"unauthorized\"}");
                    return;
                }
                // Demo stores nonces with no TTL; never use in production.
                if (!seenNonces.add(keyId + ":" + nonce)) {
                    reply(exchange, 401, "{\"error\":\"unauthorized\"}");
                    return;
                }

                // Production: next bind principal, authorize,
                // check idempotency, and execute order transaction.
                reply(exchange, 201, "{\"orderId\":42}");
            } catch (IllegalArgumentException invalidInput) {
                reply(exchange, 400, "{\"error\":\"bad-request\"}");
            } catch (GeneralSecurityException cryptoFailure) {
                reply(exchange, 500, "{\"error\":\"server-error\"}");
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            int port = server.getAddress().getPort();
            URI uri = URI.create(
                    "http://127.0.0.1:" + port + TARGET);
            String target = rawTarget(uri);
            byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                    .getBytes(StandardCharsets.UTF_8);
            String timestamp = Instant.now()
                    .truncatedTo(ChronoUnit.SECONDS).toString();
            byte[] nonceBytes = new byte[16];
            random.nextBytes(nonceBytes);
            String nonce = Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(nonceBytes);

            // Sign the exact data to send, before building HttpRequest.
            byte[] signedBytes = canonical(
                    "POST", target, CONTENT_TYPE, KEY_ID,
                    timestamp, nonce, body);
            String signature = sign(sharedSecret, signedBytes);

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Content-Type", CONTENT_TYPE)
                    .header("X-Key-Id", KEY_ID)
                    .header("X-Timestamp", timestamp)
                    .header("X-Nonce", nonce)
                    .header("X-Signature", signature)
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                    .build();

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(5))
                    .build();
            HttpResponse<String> first = client.send(
                    request, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            if (first.statusCode() != 201) {
                throw new AssertionError(
                        "Expected 201, got " + first.statusCode());
            }

            // Replay exact request: MAC still matches yet nonce is already used.
            HttpResponse<String> replay = client.send(
                    request, HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));
            if (replay.statusCode() != 401) {
                throw new AssertionError(
                        "Replay was not blocked: " + replay.statusCode());
            }
            System.out.println("Signed request sent; replay rejected.");
        } finally {
            server.stop(0);
        }
    }
}
```

### What does this program prove?

Running `main` sends a **real HTTP request** over loopback. On the first call, the server computes the same canonical HMAC and returns `201`; on the second call re-sending the exact request with the used nonce, it rejects with `401`. Expected output:

```text
Signed request sent; replay rejected.
```

The demo deliberately avoids hardcoding credentials in production source: the random secret lives only inside the test JVM, shared between client and server roles via a local variable for illustration. It does not exercise TLS, key rotation, multi-gateway routing, or full authorization.

**Crucial limitations:**

- `HttpServer` is for local demos only, not a hardened ingress layer. Its header API may already process OWS/duplicates; `singleHeader` cannot recover duplicates already merged by the parser.
- Body reading is bounded; production must also cap header size, path length, request duration, streaming, and handle I/O errors. Never verify a body and then mutate it before the handler reads it.
- `seenNonces` is a single-JVM set with no TTL, no distribution, and no persistence across restarts. Production must use **atomic insert-if-absent** in a shared store with an accurate TTL.
- Timestamp is parsed and checked within ±300 seconds, yet real-system clock synchronization and fail-closed policy when the nonce store errors must still be built.
- The demo returns `201` without writing a DB, checking `orders:create`, enforcing an idempotency key, rate limiting, or running business validation.
- Demo audience is `orders-api-local`, not production. HTTPS, credential registry/secret manager, trusted host/authority checks, and algorithm policies are mandatory in real deployments.
- If `client.send` is interrupted after server processing yet before the response arrives, the client cannot infer the action did not run. That is why managing **retries and idempotency** is part of request-sending design.

## 7. Integration flow with a production HTTPS API

In real environments, the client does not launch its own server. It calls a registered HTTPS endpoint:

```java
URI uri = URI.create(
        "https://api.example.test/v1/orders?channel=partner");

// Credentials loaded from client's secret manager/keystore.
// byte[] secret = ...; String keyId = ...;
// byte[] body = serializeJsonOnce(...);
// timestamp, nonce, signature = signRequestUsingSameData(...);

HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/json")
        .header("X-Key-Id", keyId)
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .timeout(Duration.ofSeconds(10))
        .POST(HttpRequest.BodyPublishers.ofByteArray(body))
        .build();

HttpResponse<String> response =
        HttpClient.newHttpClient().send(
                request, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
```

This is an **integration snippet**: `secret`, `keyId`, `body`, `timestamp`, `nonce`, and `signature` must be constructed from the exact same request using the published signing logic. Never copy the snippet while skipping canonicalization.

**HMAC does not replace HTTPS:** HMAC authenticates signed bytes yet does not encrypt payloads. Over plaintext HTTP, body, key ID, nonce, signature, and customer data are exposed; signatures can also be replayed before the window expires and the nonce is claimed. Use HTTPS/TLS, validate server certificates, and manage trust stores per policy. Never disable hostname verification to "fix certificate errors."

### `send` and `sendAsync`

Java `HttpClient` provides:

- `send(request, handler)`: blocks for the response and returns `HttpResponse`; may throw `IOException` or `InterruptedException`.
- `sendAsync(request, handler)`: returns `CompletableFuture<HttpResponse<T>>`; failures propagate through the future.

Whether sending synchronously or asynchronously, **signing must finish before sending**, the body publisher must transmit the exact signed bytes, and retries must **never** accidentally replay an old nonce.

Async callback example:

```java
// request and client are already built; integration snippet only.
client.sendAsync(
        request,
        java.net.http.HttpResponse.BodyHandlers.ofString(
                java.nio.charset.StandardCharsets.UTF_8))
    .whenComplete((response, failure) -> {
        if (failure != null) {
            // Record safe metrics/logs and apply controlled retry policy.
            return;
        }
        // Check statusCode; never print secret or signature to logs.
        int status = response.statusCode();
    });
```

In real code, futures must be awaited, composed, or lifecycle-managed properly; firing `sendAsync` right before process exit does not guarantee the request completes.

## 8. Common client-side mistakes

### 8.1. Signing one body yet sending another

```java
// WRONG: client signs the first string...
byte[] signedBody = "{\"sku\":\"BK-42\",\"quantity\":2}"
        .getBytes(StandardCharsets.UTF_8);

// ...but when sending, re-serializes and appends a newline:
byte[] sentBody = "{\"sku\":\"BK-42\",\"quantity\":2}\n"
        .getBytes(StandardCharsets.UTF_8);
```

The trailing byte differs, so SHA-256(body) in the canonical request changes and HMAC mismatches. **Serialize once and reuse the exact same `byte[]`.**

### 8.2. Signing one URL, sending a normalized URL

The client signs `/v1/items?b=2&a=1`, yet the HTTP request builder or SDK reorders it to `?a=1&b=2`. Those two raw targets differ byte-for-byte under a raw-query contract. The same issue occurs with percent-encoding `%2f` vs `%2F`, `+` vs `%20`, trailing slashes, or duplicate query parameters.

Never work around this by letting the server try both URIs. Inspect the URI **after building the request** and test through the gateway, or specify a versioned canonicalization contract if normalization is truly desired.

### 8.3. Signature uses the wrong Base64 variant

Full HMAC-SHA256 returns 32 bytes. `Base64.getEncoder()` produces **44 standard chars ending in `=`**; `Base64.getUrlEncoder().withoutPadding()` produces 43 chars with a different alphabet. This V1 **accepts only padded standard Base64** for the signature, whereas the nonce **uses unpadded Base64URL**. Each field has its own encoding contract; never mix up the helpers.

### 8.4. Timestamp regenerated after signing

If you sign timestamp `T1` yet an interceptor injects a fresh `X-Timestamp: T2` header right before sending, the MAC fails. Likewise, regenerating the nonce post-signing breaks the signature. Build an **immutable request context** holding method, URI, body, key ID, timestamp, nonce, and signed headers, then build both the HMAC and HTTP request from **that exact context**.

### 8.5. Leaking secrets in URLs, logs, or source code

Never put shared secrets into query strings, bodies, request headers, exception messages, or logs. `X-Key-Id` is only a public identifier, not key bytes. In development, you can print the MAC **length** or test-vector hex over dummy data; in production, avoid printing secrets, full signatures, and canonical requests containing sensitive data.

## 9. Retries: re-signing does not prevent duplicate processing

Sending over a network always carries the risk of "**no response received**" after the server **already processed the request**. Especially for order-creating `POST` calls, blind retries can create two separate orders.

| Situation | What does the client know? | Proper handling |
| --- | --- | --- |
| Connection failed before request bytes were sent. | Likely no side effects, though the client layer must know the failure point. | Safe to retry per policy; re-sign with fresh timestamp/nonce. |
| Timeout while awaiting response. | **Uncertain** whether server processed it. | Do not automatically re-create orders without idempotency or status reconciliation. |
| Received `401` due to expired timestamp or nonce replay. | Request rejected per policy; **cannot** fix by replaying old signature. | Check clocks, nonce generation, and credentials; build a new request if appropriate and permitted. |
| Received `429` or `503` with `Retry-After`. | Server requests throttling/backoff. | Honor backoff and retry policy with a newly signed request; still need idempotency for mutations. |
| Received `201` with request ID / business ID. | Server confirmed creation. | Record outcome; do not retry the same operation. |
| Gateway error occurred after backend committed. | Final state may have changed despite client seeing `5xx`. | Use idempotency/status lookup instead of assuming "failure means not created." |

### Per-attempt nonce and idempotency key

Suppose a client needs to retry an order-creation request:

1. Generate a stable **Idempotency-Key** for the **same business intent**, e.g., a random UUID.
2. For every **new HTTP transmission**, generate a fresh timestamp and nonce, rebuild canonical bytes, and compute a new HMAC.
3. Include **Idempotency-Key in the canonical request and signed headers** if the API uses it to deduplicate. The **V1 contract in the code example does not yet include an idempotency key**; production must extend the **protocol version or endpoint contract** before adding it.
4. The server pairs the idempotency key with principal/client, method, raw target, and payload fingerprint; executes **one transaction** per business intent; and returns controlled cached results on repeats.

**Nonce and idempotency key are not interchangeable.** A nonce is **fresh per request** to block replaying an identical signature; an idempotency key **stays constant across retries of one transaction** to prevent duplicate side effects. Reusing an old nonce gets blocked before idempotency logic even runs. Generating a new nonce without idempotency causes every request to authenticate and execute as a brand-new operation.

### How long should nonces be stored?

With timestamps accepted across a ±300-second window, a request signed **5 minutes ahead** of the server clock and received early remains valid for roughly **600 seconds after earliest receipt**. Thus, the nonce store must retain nonces until the timestamp can no longer be accepted (plus a safety margin), not simply expire after 5 minutes from insertion. Across multiple nodes, claiming `(keyId, nonce)` must be **atomic and shared**; if the store fails, endpoints requiring replay protection must *fail closed*.

## 10. Crossing proxies/gateways: "signed" does not mean "preserved"

A real path may span client → CDN → API gateway → service mesh → backend. Every hop can alter HTTP representation.

| Transformation in transit | Impact on signature | Design / testing |
| --- | --- | --- |
| HTTP/1.1 ↔ HTTP/2/HTTP/3. | Framing changes, yet method, raw target, and content bytes can stay intact. | Test received `:method`/`:path`, signed headers, and raw body. |
| Gateway strips `/public` prefix. | Client signed public path; backend sees rewritten path. | Verify at edge before rewrite or pass verified metadata over trusted channel. |
| Proxy reorders query or decodes `%2F`. | Canonical target changes; HMAC mismatch or router picks a different resource. | Block path ambiguity; place verification before dangerous normalizations. |
| Header name `X-Key-Id` becomes `x-key-id`. | Per HTTP, names are case-insensitive; should not alter MAC. | Canonicalize header **names** to lowercase; preserve **values**. |
| Proxy alters `Content-Type` or `X-Timestamp`. | Signed header value differs; MAC mismatch. | Never mutate signed fields unless contract defines verified mapping. |
| Middleware gunzips JSON or re-serializes body. | Body digest changes. | V1 rejects content coding; verify raw content bytes before parsing. |
| Proxy merges duplicate `X-Signature` or `X-Key-Id`. | Verifier and backend may pick different occurrences. | Detect duplicates at ingress; never trust merged maps. |
| Gateway adds `X-Authenticated-Client`. | Backend might trust spoofed client headers. | Strip Internet-sent headers; assert authenticated principal over protected internal hop. |

**Original URI provenance:** Headers like `X-Original-URI` or `X-Forwarded-*` are not trustworthy just because they say "original." External clients can forge them. If the backend needs pre-rewrite URI info, the gateway must strip client values, emit **protected** metadata, and ensure the router executes the exact authenticated resource.

**Test in the right order:** beyond canonical/HMAC unit tests, send real requests through the **exact HTTP client, proxy, gateway, framework, and backend**. A unit test calling `Mac.doFinal()` does not prove HTTP requests survive transit unmutated after signing.

## 11. HTTP responses, authentication errors, and authorization

After sending, clients must handle outcomes by status code rather than merely checking "got a response":

| Outcome | Common meaning | What should the client do? |
| --- | --- | --- |
| `200 OK`, `201 Created`, `204 No Content` | Succeeded per API contract. | Store business ID/ETag/state; do not gratuitously retry business operations. |
| `400 Bad Request` or `415 Unsupported Media Type` | Wrong method/headers/body/contract format or media type. | Fix request builder/serializer; **do not** try alternative algorithms. |
| `401 Unauthorized` | Invalid signature, credential, freshness, or replay. | Check policy, key ID, clocks, nonce, and canonical bytes with test vectors. |
| `403 Forbidden` | **Authenticated** yet lacks permission for principal/resource. | Never tweak signature to bypass permissions; request proper scope/roles. |
| `404 Not Found` | Resource/route missing or hidden per policy. | Check raw path and environment; never probe multiple paths to bypass MAC. |
| `409 Conflict`, `412 Precondition Failed` | Business conflict or stale precondition. | Fetch fresh state and build a new request; never blindly replay patches/orders. |
| `429 Too Many Requests` | Rate limited. | Back off and honor `Retry-After` per policy. |
| `500`, `502`, `503`, `504` | Service or infrastructure failure. | Check idempotency/status lookup before retrying mutations. |

These statuses are **common examples**, not a substitute for your API contract. Failures in `Mac.getInstance`/`Mac.init` due to provider or secret manager issues are **server configuration errors**—**fail closed** and alert operations rather than blaming the client. External responses must never reveal secrets, tag bytes, registry layout, or MAC comparison details.

**Boundary check:** a valid HMAC proves only that the client holds the credential's secret and the signed bytes stayed intact. It does **not** prove permission to create orders for tenant A, alter prices, refund, or delete resources. After authentication, the backend must still check **principal + method + resource/tenant + scope + business rules**. A client validly sending `POST /v1/orders` may still receive `403` or a business validation error.

## 12. Key rotation while sending requests

During rotation, a single client may hold two ACTIVE credentials across an overlap window:

| Key ID | Secret | Status | Sending / verification |
| --- | --- | --- | --- |
| `partner-a-202611` | Secret A | Old ACTIVE during overlap. | If client picks A, header uses old ID and MAC uses A. |
| `partner-a-202702` | Independent Secret B | New ACTIVE. | Client switches to new ID and computes HMAC with B. |
| `partner-a-202608` | Revoked | REVOKED. | Never send or accept new requests with this key. |

Clients must select **one consistent `(keyId, secret)` pair for the entire transmission**. A common bug is updating `X-Key-Id` to the new ID while still signing with the old secret. Since the key ID enters the canonical request, even swapping the ID alone alters canonical bytes—and the new key requires **secret B**.

The server looks up a single credential by key ID, checks ACTIVE/audience/expiry, and never tries A then B on signature mismatch. Client SDKs should load rotation pairs as immutable config objects, preventing races where one thread reads the new key ID and an old secret.

If a secret leaks, revoke the credential and provision a new secret; **changing the key ID alone is insufficient**. Upgrading from HMAC-SHA256 to another algorithm or altering the canonical request is a **protocol version change**, requiring dedicated test vectors and rollout—not mere rotation.

## 13. Test matrix for sending HMAC-signed client requests

| Test case | Expected result |
| --- | --- |
| Client builds UTF-8 body once, signs, and sends exact `byte[]`. | Valid HMAC when server rebuilds canonical bytes. |
| Append a newline to the body after signing. | Server rejects MAC mismatch. |
| Change method `POST` to `PUT` in HTTP builder. | Rejected by validation or HMAC. |
| Sign `?a=1&b=2` yet send `?b=2&a=1`. | MAC mismatch when signing ordered raw target. |
| Change percent-escape `%2f` → `%2F` post-signing. | MAC mismatch when contract signs raw URI. |
| Proxy lowercases header name `X-Key-Id` → `x-key-id`, keeping value. | Lowercase canonical header names keep MAC intact. |
| `X-Key-Id` appears twice with different casing. | Ingress rejects duplicate; no first/last selection. |
| Proxy gzips or re-serializes JSON body. | V1 endpoint rejects content coding or catches digest mismatch. |
| Client sends unpadded Base64URL instead of padded standard Base64. | Server rejects signature encoding. |
| Client signs timestamp T1 yet sends header T2. | HMAC mismatch. |
| Identical nonce in two nearly simultaneous requests. | Atomic nonce store admits at most one claim. |
| Client replays an old signed request whose nonce was already used. | MAC may match yet replay is blocked. |
| Timestamp too old or too far in the future. | Rejected despite valid MAC. |
| New key ID paired with old signing secret. | MAC mismatch; no fallback to other secrets. |
| REVOKED key or wrong audience. | Rejected even if signature computed validly under that key. |
| `send` times out after server commits order. | Client avoids blind retry; uses idempotency/status lookup. |
| Retry with fresh timestamp/nonce and same signed idempotency key. | Fresh auth succeeds; business action not duplicated if server implements idempotency properly. |
| HTTP/1.1 request translated to HTTP/2/3 and back. | Signed semantic fields/content bytes stay consistent; tested across real proxy. |
| Valid HMAC yet client lacks `orders:create` permission. | Authentication passes; authorization denies. |
| Secret manager or nonce store fails at verifier. | Fail closed, alert ops, zero side effects. |

Maintain **cross-language test vectors** using test-only secrets and non-sensitive data: method, raw target, signed-header names/values, timestamp, nonce, raw body bytes (hex or Base64), body SHA-256, canonical UTF-8 bytes, raw HMAC tag hex, and Base64 wire signature. When testing across a gateway, compare the **exact data the client signed** against the **exact data received at the verifier**, not merely two parsed JSON objects.

## 14. Practice exercises

### Exercise 1 — Sending different JSON than signed

A client signs the bytes of `{"a":1,"b":2}`, yet the SDK sends `{"b":2,"a":1}`. Both JSON payloads appear equivalent. Is the HMAC still valid?

**Hint:** No under a raw-body-byte signing contract. Different key ordering produces a different SHA-256 and different canonical request. Serialize **once**, using the exact same `byte[]` for digest calculation and the HTTP publisher.

### Exercise 2 — Retrying a timed-out POST

A client creates an order with a valid HMAC POST. The server commits the order, yet the response drops. Unaware, the client retries with a fresh nonce. What is the risk?

**Hint:** The fresh nonce authenticates the new request, yet **risks creating a second order**. You need a signed idempotency key, or a status-query mechanism to check the outcome before retrying mutations. Never equate a timeout with "server did not process."

### Exercise 3 — Reused nonce with a valid signature

A client replays a verbatim signed HTTP request. Because method/URI/headers/body are unchanged, the HMAC still matches. Should the server run business logic again?

**Hint:** No. The server must check timestamp and claim the nonce atomically. An already-seen `(keyId, nonce)` must be rejected regardless of a valid HMAC.

### Exercise 4 — Key ID switches to a new version

A client updates `X-Key-Id: partner-a-202702` while keeping secret A from `partner-a-202611`. What goes wrong?

**Hint:** The key ID–secret pair is inconsistent. The server looks up secret B for the new ID and HMAC mismatches. During rotation, swap the entire credential pair atomically and re-sign the full request.

### Exercise 5 — Can HTTPS replace HMAC?

An API already uses HTTPS. Is application-layer HMAC still needed?

**Hint:** Depends on goals and contract. TLS secures the transport channel between endpoints, whereas HMAC authenticates the client and binds request components across trust hops. HMAC does not encrypt content; when HMAC request auth is required, combine TLS **with** HMAC, nonce checks, and authorization. Neither automatically replaces the other.

### Exercise 6 — Backend verification after path rewrite

The client signs `POST /public/v1/orders`, the gateway rewrites to `POST /v1/orders`, and the backend computes HMAC over the rewritten target. What should be done?

**Hint:** The two signing strings differ; never try multiple URI variants hoping one matches. Verify at the edge before rewrites, or design a trusted mechanism preserving the original target while ensuring the executed resource matches the authenticated request.

### Exercise 7 — Does a valid signature permit editing any order?

A client has a valid HMAC for `PATCH /v1/orders/42`, yet its credential may only update orders in tenant B while order 42 belongs to tenant A. May the server allow it?

**Hint:** No. HMAC authenticates only the signed request and credential principal; authorization must check resource/tenant ownership and deny despite a valid signature.

## 15. Implementation checklist and conclusion

Before shipping an HTTP client that signs requests with HMAC:

- [ ] Client holds consistent `(keyId, secret, audience, protocolVersion)` per credential; secrets stay out of logs, URLs, and production source code.
- [ ] HTTPS/TLS is enabled with certificate and hostname verification; never treat HMAC as data encryption.
- [ ] URI and method are **frozen before signing**; never alter URI/query/order/encoding after canonicalization.
- [ ] Body is serialized to **`byte[]` once**, using the exact same bytes for SHA-256 and `BodyPublishers.ofByteArray`.
- [ ] Signed headers carry exact names and **exact signed values**; no duplicates, no blind value lowercasing.
- [ ] UTC timestamp and CSPRNG nonce are generated **once per HTTP attempt**, included in the signing string, and transmitted unchanged.
- [ ] Canonical request contains version, audience, method, raw target, signed headers, and body digest, joined as UTF-8/LF per contract.
- [ ] Signature is standard padded Base64 of the full 32-byte HMAC-SHA256 tag (under the V1 contract), never confused with the Base64URL nonce.
- [ ] HTTP client/gateway does not mutate signed fields after signing; run integration tests across proxies and HTTP/1.1, HTTP/2/3.
- [ ] Client handles `send`/`sendAsync`, timeouts, `401`, `403`, `429`, and `5xx` according to root cause and retry policy.
- [ ] Retrying mutations requires **fresh** timestamp/nonce/signature plus **idempotency** or status lookup; never replay old requests.
- [ ] Key rotation swaps both `keyId` and secret as a matched pair; backend uses only the secret tied to the registered credential.
- [ ] Server keeps nonces in a shared store, claims atomically, and fails closed; principal is assigned only after authentication/freshness.
- [ ] Business layer enforces **authorization by principal, method, resource, tenant, and scope**, never equating valid HMAC with permission.
- [ ] Logs capture only request ID, error code/category, and filtered metadata; never store secrets, full production signatures, or sensitive bodies.

**Conclusion:** *Sending signed requests* is an **end-to-end byte-level pipeline**, not an isolated `Mac.doFinal()` call. The client must sign **the exact method, raw URI, signed headers, and raw body bytes the HTTP library transmits**, format the signature in the right encoding, and issue a fresh timestamp/nonce per transmission. Server and gateway must reconstruct the identical canonical request, validate MAC, freshness, and key lifecycle; only then does the backend enforce **authorization and business logic**. A system is secure only when **what was signed, what was received, and what gets executed mean the exact same thing**.
