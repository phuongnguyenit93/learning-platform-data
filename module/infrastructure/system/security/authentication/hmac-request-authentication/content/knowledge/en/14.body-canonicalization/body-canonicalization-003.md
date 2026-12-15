# Empty body in body canonicalization for HMAC request authentication

An **empty body** is the case where an HTTP request has **content of exactly 0 bytes** after the HTTP layer has processed message framing. In HMAC HTTP request authentication, "having no body bytes" is still a fact that must be **defined, signed, and verified**. If the client omits the body digest while the server implicitly substitutes a different value, the two sides will compute different canonical requests; if the server does not verify that the body is genuinely empty, a request with a valid signature could be processed against content the client never signed.

The **Empty body** lesson belongs to the **Body canonicalization** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module guides the design of HTTP request authentication with a **shared secret** and a **canonical request** containing method, URI, signed headers, or body per the signing contract, while checking timestamp/nonce against replay, managing key rotation, testing proxies/gateways, and separating authentication from authorization. This lesson's topic is the **canonical convention for a 0-byte body**, not a built-in standard HMAC protocol in Java.

**Principle:** A 0-byte body **still has a deterministic SHA-256 value**; the system must not replace it with the string `null`, `{}`, a space, an empty header value, or a "do not hash" result. The signing policy must ensure the verifier checks the exact **received bytes** before permitting business processing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish a 0-byte body from JSON `null`, `{}`, `""`, whitespace strings, and a body lost because middleware consumed the stream.
2. Compute `SHA-256(empty bytes)` accurately and include the empty-body digest in an **HMAC-SHA256**-signed canonical request.
3. Explain why `Content-Length: 0`, omitting `Content-Length`, and HTTP chunked/HTTP/2 do not necessarily create different HMAC inputs when **message content** is 0 bytes.
4. Define policy for absent/present `Content-Type`, `Content-Encoding`, digest headers, and how the verifier rejects ambiguous data.
5. Write Java 17 examples using `HttpRequest.BodyPublishers.noBody()`, `MessageDigest`, `Mac`, a fixed test clock, and a simulated nonce store.
6. Design tests for requests through proxies/gateways, replay, key rotation, idempotency, and authorization.

## 2. What does a 0-byte body actually mean?

Consider an endpoint that records a heartbeat signal with no JSON payload needed:

~~~http
POST /v1/heartbeats?probe=primary HTTP/1.1
Host: api.example.test
Content-Length: 0
X-Client-Id: monitor-42
~~~

This request has a **0-byte** body if validly accepted by the HTTP parser with no message content per framing. The following payloads are **not** the same as an empty body:

| Application-sent data | UTF-8 body bytes | Byte count | Is it an empty body? |
| --- | --- | ---: | --- |
| No content sent | `byte[0]` | **0** | **Yes**. |
| Empty text string converted to bytes | `"".getBytes(UTF_8)` | **0** | **Yes**. |
| A single space | `20` (hex) | 1 | No. |
| A single LF newline | `0A` (hex) | 1 | No. |
| JSON `null` | `6E 75 6C 6C` | 4 | No. |
| JSON `{}` | `7B 7D` | 2 | No. |
| JSON `[]` | `5B 5D` | 2 | No. |
| Empty JSON string `""` | `22 22` | 2 | No. |
| Leading UTF-8 BOM with no other chars | `EF BB BF` | 3 | No. |

**Business meaning differs from byte data:** A controller may interpret an empty body as "update no fields," or reject it because the endpoint requires JSON; that is application policy. At the HMAC layer, the first question is simpler: **how many bytes were received and which exact bytes were hashed?**

### 2.1. Are "no body" and "empty body" the same when signing?

The signing contract may decide to treat **absent message content** and **0-byte message content** as the same representation for signing. For example, after the HTTP stack processes a valid request:

~~~text
No request content        -> byte[] length = 0
Explicit zero-byte body   -> byte[] length = 0
SHA256 of both            -> same digest
~~~

**This is a contract choice**, not a rule that every HTTP API must equate these cases at the application layer. If business logic needs to distinguish **whether a header is present**, or distinguish a "no body" publisher from another message form, you must describe and sign the relevant state in a way the server can verify.

This lesson's example chooses the **zero-byte representation**: the verifier only accepts a 0-byte body, regardless of whether HTTP/1.1 has `Content-Length: 0` or another valid framing that leads the HTTP parser to yield 0 bytes. The contract **does not directly sign `Content-Length`**, because framing headers may be re-determined by the HTTP stack/proxy; that does **not** permit skipping safe framing validation.

### 2.2. Do not confuse with response body rules

HTTP `204 No Content` responses or `HEAD` responses have their own content-transmission rules. This lesson covers **request content**, so do not assume that a `GET` request always has a 0-byte body, or that `POST` must always contain JSON. If an API requires a method/route to have no body, **check the actual body length** at the verifier.

## 3. SHA-256 of an empty body is a fixed value

The SHA-256 of **0 bytes** (an empty input sequence, not the digit `0`, `\n`, or the word `null`) is known in advance:

~~~text
SHA256(empty byte array), hexadecimal lowercase:
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

The digest is **32 bytes = 256 bits**, represented in hex as **64 characters**. This is a **public test vector** containing no secret whatsoever.

Java:

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] emptyBody = new byte[0];
byte[] sha256 = MessageDigest.getInstance("SHA-256").digest(emptyBody);
String emptyDigest = HexFormat.of().formatHex(sha256);

assert emptyDigest.equals(
    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
);
~~~

**Do not confuse the body hash with the HMAC signature:**

~~~text
bodyDigest = SHA256(bodyBytes)                      // Anyone can compute this
canonical  = Version + Method + URI + Headers
             + x-content-sha256:bodyDigest
tag        = HMAC_SHA256(sharedSecret, UTF8(canonical))
~~~

If the client only sends:

~~~http
X-Content-SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

that is **not authentication proof**. An attacker can compute SHA-256 of any body and forge the header. The digest header is only HMAC-**protected when it is present in the canonical request** and the verifier recomputes it from the actually received body bytes.

### 3.1. Why not omit the body hash line when the body is empty?

An error-prone design:

~~~text
if (body.length > 0):
    canonical += "x-content-sha256:" + SHA256(body)
else:
    // Skip body hash
~~~

When the two sides disagree on classifying "body present" versus "body absent," canonical strings diverge. This also creates two ambiguous contract forms that an adversary can exploit across headers, parsers, or gateways.

**Recommendation for the sample contract:** always include the `x-content-sha256:<digest>` line in the canonical string. For a 0-byte body, the digest is the fixed value shown above. Also **verify exact body length = 0** if the endpoint only accepts empty bodies. Never infer that a body is empty solely because a digest header declares the empty hash.

## 4. Content-Length, Transfer-Encoding, and HTTP/2 are not the body

An empty message body can be expressed through different transport framings:

~~~http
POST /v1/heartbeats?probe=primary HTTP/1.1
Host: api.example.test
Content-Length: 0
~~~

Or, on a connection where framing rules allow it, the body is sent via **chunked transfer coding** with an immediate terminating chunk:

~~~http
POST /v1/heartbeats?probe=primary HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked

0

~~~

The `0` and `CRLF` bytes of **chunk framing** are not application bytes to feed into `SHA-256(body)` when the contract signs **message content after stripping transfer framing**. On HTTP/2, sending no DATA bytes and using `END_STREAM` can likewise yield 0 bytes of message content; transport frame counts are not HMAC input.

| Scenario | Body bytes after a valid HTTP parser | HMAC canonical under sample contract |
| --- | --- | --- |
| `Content-Length: 0` | 0 bytes | Fixed SHA-256(empty). |
| No `Content-Length`, request framing indicates no content | 0 bytes | Fixed SHA-256(empty). |
| HTTP/1.1 chunked ending immediately | 0 bytes | Fixed SHA-256(empty). |
| HTTP/2 stream ends with no DATA content | 0 bytes | Fixed SHA-256(empty). |
| `Content-Length: 2` and body is `{}` | 2 bytes | **Reject** under empty-body policy. |
| Proxy injects whitespace bytes into content | At least 1 byte | **Reject**, do not auto-trim before hashing. |

**Major security note:** `Content-Length`, `Transfer-Encoding`, and parser disagreements can cause **HTTP request smuggling**. Never try to compute HMAC to "fix" requests with conflicting framing—for example, HTTP/1.1 input parsed as having two inconsistent body-length indicators. **Ingress must reject ambiguous framing, sensitive duplicate headers, and trailing garbage** per HTTP stack policy before passing the request to the verifier or backend.

### 4.1. Content-Encoding is a different matter

**`Content-Encoding: gzip`** refers to the representation of the content, **distinct** from `Transfer-Encoding: chunked`. A gzip representation of logically empty content can still contain **several compressed bytes**. If the client hashes gzip bytes while the verifier decompresses and hashes 0 bytes, the tags will differ.

The sample contract **does not support content coding**: `Content-Encoding` must be **absent**, never `gzip` or another value. The verifier checks absence before confirming an empty body. If another application needs gzip, it must define whether to sign **encoded bytes** or **decoded bytes**, where decompression happens, resource limits, and how to protect headers governing representation.

## 5. Content-Type: absent or present?

`Content-Type` describes the representation type when content is sent, yet HTTP does not require every request with an empty body to carry a specific header. These requests may be interpreted differently by an application:

~~~http
POST /v1/heartbeats?probe=primary HTTP/1.1
Content-Length: 0
~~~

~~~http
POST /v1/heartbeats?probe=primary HTTP/1.1
Content-Length: 0
Content-Type: application/json
~~~

In both requests, the body can still be 0 bytes. **Presence/absence of `Content-Type` is metadata**, not a source of body bytes.

This lesson chooses a **very strict policy for the heartbeat endpoint**:

- The body must be **exactly 0 bytes long**.
- `Content-Type` must be **absent**; if the client sends `Content-Type: application/json`, it is rejected even when the body is empty.
- `Content-Encoding` must be **absent**.
- Canonical lines contain internal markers **`body-state:empty`**, **`content-type:absent`**, and **`content-encoding:absent`**. These lines are **contract-determined values**, not headers the client may self-declare.
- The `X-Content-SHA256` header **must** contain the exact SHA-256 of 0 bytes; the verifier checks both this header and the actually received body.

This is **a lesson design choice**, **not a universal rule** requiring all APIs with empty bodies to omit `Content-Type`. If an API must accept `Content-Type: application/json` with a 0-byte body, document that choice in the contract, enforce the exact value on the server, and include the corresponding state/value in the canonical string.

### 5.1. Do not sign "absent" and then skip checking presence

A dangerous design flaw:

~~~text
canonical contains "content-type:absent"
server DOES NOT check whether the request actually has Content-Type
backend still uses Content-Type if the client sends one
~~~

An attacker could then add a header affecting backend parsing while the HMAC remains valid, because the `absent` marker fails to reflect the actual request. Therefore, any "absent" marker is only safe when the verifier **enforces absence at the trust boundary** and routers/backends cannot override policy after authentication.

## 6. Canonical request contract: HMAC-EMPTY-BODY-V1

To make the problem concrete, define the endpoint:

~~~text
Method          = POST
Raw target      = /v1/heartbeats?probe=primary
Audience        = monitoring-api
Body            = exactly 0 bytes
Content-Type    = absent
Content-Encoding= absent
~~~

The client sends application headers:

~~~http
POST /v1/heartbeats?probe=primary HTTP/1.1
Host: api.example.test
X-Client-Id: monitor-42
X-Key-Id: key-2026-11
X-Timestamp: <epoch-seconds>
X-Nonce: <32-lowercase-hex>
X-Content-SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
X-Signature: <base64-hmac-sha256-full-tag>
Content-Length: 0
~~~

Values in `<...>` are placeholders illustrating the format. `X-Signature` and `Content-Length` **are not in the canonical string**; a signature cannot sign itself, while `Content-Length` is framing handled separately at ingress.

Exact canonical string for the sample contract:

~~~text
HMAC-EMPTY-BODY-V1
POST
/v1/heartbeats?probe=primary
audience:monitoring-api
body-state:empty
content-encoding:absent
content-type:absent
x-client-id:monitor-42
x-key-id:key-2026-11
x-timestamp:<epoch-seconds>
x-nonce:<32-lowercase-hex>
x-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

**Byte rules**:

1. Join lines in the **exact order** above using **LF (byte `0A`)**, with no trailing LF; encode as UTF-8.
2. Method must be **uppercase `POST`** and raw target must match the executed route and query.
3. Audience `monitoring-api` comes from trusted service configuration; do not trust external client/proxy-declared `X-Forwarded-Host`.
4. The three lines `body-state:empty`, `content-encoding:absent`, `content-type:absent` are **policy assertions**, and the verifier checks that the body is **genuinely** empty and the headers are absent.
5. `x-client-id` and `x-key-id` are validated header values; the server selects the matching secret by client/key ID, validity status, and audience.
6. `x-timestamp` is canonical decimal ASCII epoch seconds; `x-nonce` is 16 random bytes encoded as 32 lowercase hex characters. The server checks the timestamp window and claims the nonce atomically after HMAC.
7. `x-content-sha256` is **64 lowercase hex characters** from SHA-256 of the actually received body bytes, even when the body is 0 bytes.
8. Sign the entire canonical string with **HMAC-SHA256** using a high-entropy secret; the full tag is **32 bytes**, transmitted in standard padded Base64 (typically 44 characters).

**Do not** allow the client to optionally omit the body hash line, alter `body-state`, change version, or declare a weaker algorithm when HMAC fails. For a different contract, use a distinct version/policy with explicit test vectors.

### 6.1. Why sign `body-state:empty` when the digest is already included?

Cryptographically, `SHA-256(empty)` already binds the content bytes to empty under hash assumptions; the `body-state:empty` marker is a **domain/policy marker** making endpoint semantics explicit rather than adding "security bits" to HMAC. Its practical benefit is preventing reuse of the same canonical template for endpoints that allow non-empty bodies with different body rules.

However, the marker **cannot replace** checking the actual request body length. A verifier that always signs literal `empty` while letting the backend read arbitrary bodies is **a broken design**.

## 7. Java 17: signing and verifying POST without a body

The following Java snippet is a **self-contained test program**. Client and verifier in the same process share a 32-byte secret generated via `SecureRandom` **for illustration only**; in real systems, the secret must be provisioned securely via a secret manager to both parties. The program builds an `HttpRequest` with `BodyPublishers.noBody()` but **does not send a network request**.

The example proactively tests: standard empty digest, valid signature, body with `{}` added, `Content-Type` present against policy, modified URI, replay, stale timestamp, and too-far-future timestamp.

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
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class EmptyBodyHmacExample {
    private static final String METHOD = "POST";
    private static final String TARGET =
        "/v1/heartbeats?probe=primary";
    private static final String CLIENT_ID = "monitor-42";
    private static final String KEY_ID = "key-2026-11";
    private static final String EMPTY_SHA256 =
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 60;

    record SignedRequest(
        String method, String rawTarget, String clientId, String keyId,
        String timestamp, String nonce, String bodyDigest,
        String signature, boolean contentTypePresent,
        boolean contentEncodingPresent, byte[] receivedBody
    ) {}

    // Single-JVM illustration only: no TTL, not shared across replicas.
    static final class DemoNonceStore {
        private final Set<String> used =
            ConcurrentHashMap.newKeySet();

        boolean claim(String clientId, String nonce) {
            return used.add(clientId + ":" + nonce);
        }
    }

    static String sha256Hex(byte[] data)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(data)
        );
    }

    static byte[] hmacSha256(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static String canonical(String method, String rawTarget,
            String clientId, String keyId, String timestamp,
            String nonce, String bodyDigest) {
        if (!METHOD.equals(method) || !TARGET.equals(rawTarget) ||
            !CLIENT_ID.equals(clientId) || !KEY_ID.equals(keyId) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null || !nonce.matches("[0-9a-f]{32}") ||
            !EMPTY_SHA256.equals(bodyDigest)) {
            throw new IllegalArgumentException("Invalid canonical policy");
        }
        return String.join("\n",
            "HMAC-EMPTY-BODY-V1",
            method,
            rawTarget,
            "audience:monitoring-api",
            "body-state:empty",
            "content-encoding:absent",
            "content-type:absent",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "x-content-sha256:" + bodyDigest
        );
    }

    static SignedRequest sign(byte[] secret, Clock clientClock)
            throws GeneralSecurityException {
        byte[] body = new byte[0];
        String digest = sha256Hex(body);
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(
            clientClock.instant().getEpochSecond()
        );
        String canonical = canonical(
            METHOD, TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, digest
        );
        String signature = Base64.getEncoder().encodeToString(
            hmacSha256(secret, canonical)
        );
        return new SignedRequest(
            METHOD, TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, digest, signature,
            false, false, body
        );
    }

    // Demo verifier: production must read fields from a trusted HTTP parser.
    static boolean verify(SignedRequest req, byte[] secret,
            Clock serverClock, DemoNonceStore nonces)
            throws GeneralSecurityException {
        if (req == null || req.receivedBody() == null ||
            req.receivedBody().length != 0 ||
            req.contentTypePresent() || req.contentEncodingPresent() ||
            req.signature() == null) {
            return false;
        }

        // Use actually received body bytes; DO NOT unconditionally default to empty hash.
        String actualDigest = sha256Hex(req.receivedBody());
        if (!actualDigest.equals(req.bodyDigest())) {
            return false;
        }

        final String canonical;
        try {
            canonical = canonical(
                req.method(), req.rawTarget(),
                req.clientId(), req.keyId(),
                req.timestamp(), req.nonce(), actualDigest
            );
        } catch (IllegalArgumentException invalidFields) {
            return false;
        }

        final long timestamp;
        try {
            timestamp = Long.parseLong(req.timestamp());
        } catch (NumberFormatException invalidOrOverflow) {
            return false;
        }
        long now = serverClock.instant().getEpochSecond();
        if (timestamp < now - PAST_SECONDS ||
            timestamp > now + FUTURE_SECONDS) {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(req.signature());
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
        if (suppliedTag.length != 32 ||
            !Base64.getEncoder().encodeToString(suppliedTag)
                .equals(req.signature())) {
            return false;
        }
        byte[] expectedTag = hmacSha256(secret, canonical);
        if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
            return false;
        }

        // Claim nonce ONLY AFTER HMAC is valid.
        return nonces.claim(req.clientId(), req.nonce());
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32]; // Test secret, do not use in production.
        RANDOM.nextBytes(secret);
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        SignedRequest request = sign(secret, fixed);

        if (!EMPTY_SHA256.equals(sha256Hex(new byte[0]))) {
            throw new AssertionError("SHA-256 empty test vector mismatch");
        }

        HttpRequest httpRequest = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + TARGET))
            .header("X-Client-Id", request.clientId())
            .header("X-Key-Id", request.keyId())
            .header("X-Timestamp", request.timestamp())
            .header("X-Nonce", request.nonce())
            .header("X-Content-SHA256", request.bodyDigest())
            .header("X-Signature", request.signature())
            .POST(HttpRequest.BodyPublishers.noBody())
            .build(); // Example does not send the HTTP request.
        if (!METHOD.equals(httpRequest.method())) {
            throw new AssertionError("Client method mismatch");
        }

        if (!verify(request, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Valid empty body must verify");
        }

        // A 2-byte JSON object is NOT an empty body.
        SignedRequest changedBody = new SignedRequest(
            request.method(), request.rawTarget(),
            request.clientId(), request.keyId(), request.timestamp(),
            request.nonce(), request.bodyDigest(), request.signature(),
            false, false, "{}".getBytes(StandardCharsets.UTF_8)
        );
        if (verify(changedBody, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Body {} must be rejected");
        }

        SignedRequest withContentType = new SignedRequest(
            request.method(), request.rawTarget(),
            request.clientId(), request.keyId(), request.timestamp(),
            request.nonce(), request.bodyDigest(), request.signature(),
            true, false, new byte[0]
        );
        if (verify(withContentType, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Present Content-Type must be rejected");
        }

        SignedRequest changedTarget = new SignedRequest(
            request.method(), "/v1/heartbeats?probe=other",
            request.clientId(), request.keyId(), request.timestamp(),
            request.nonce(), request.bodyDigest(), request.signature(),
            false, false, new byte[0]
        );
        if (verify(changedTarget, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Changed URI must be rejected");
        }

        DemoNonceStore replayStore = new DemoNonceStore();
        if (!verify(request, secret, fixed, replayStore) ||
            verify(request, secret, fixed, replayStore)) {
            throw new AssertionError("Replay nonce must be rejected");
        }

        Clock late = Clock.offset(fixed, Duration.ofSeconds(301));
        if (verify(request, secret, late, new DemoNonceStore())) {
            throw new AssertionError("Stale timestamp must be rejected");
        }
        SignedRequest future = sign(
            secret, Clock.offset(fixed, Duration.ofSeconds(61))
        );
        if (verify(future, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Too-far-future timestamp must be rejected");
        }

        System.out.println("PASS: empty body, HMAC, URI, replay, freshness");
    }
}
~~~

### 7.1. Analyzing the example

- `BodyPublishers.noBody()` expresses an empty request body in the Java HTTP client; `BodyPublishers.ofByteArray(new byte[0])` likewise provides **0 bytes of content**. Do not rely on whether the builder sends `Content-Length: 0` to determine the digest.
- `sha256Hex(new byte[0])` is checked against the public SHA-256 test vector; **never** substitute `SHA256(UTF8("null"))` or `SHA256(UTF8("{}"))`.
- `canonical` always includes `x-content-sha256` and `body-state:empty`, while `verify` **checks that received body length = 0** and both `Content-Type` and `Content-Encoding` are absent.
- `MessageDigest.isEqual` compares HMAC tags bytewise; Base64 is decoded and checked for exactly **32 bytes** per the full HMAC-SHA256 policy.
- `Clock.fixed` is for testing only; production needs synchronized server clocks. `DemoNonceStore` only prevents duplicate nonces within **one JVM**, without TTL or cross-replica sharing.
- `CLIENT_ID`, `KEY_ID`, and the secret are fixed/generated internally to clarify the flow. Production looks up the secret from a key manager by identity/key ID, checks active/revoked status and audience, and never shares one secret key across all clients.

### 7.2. What is still missing for production

`verify` takes a test record, **not an HTTP request parser**. On a real server, ensure:

1. Headers, method, and raw URI come from an HTTP parser at a **trusted boundary**, not a client-assembled record.
2. Reject **duplicate/ambiguous headers** (especially `Content-Type`, `Content-Encoding`, `X-Content-SHA256`, `X-Timestamp`, `X-Nonce`, `X-Signature`) before hops merge them into different values.
3. Reject suspicious framing (`Content-Length`/`Transfer-Encoding` conflicts, extra trailing bodies, request smuggling), applying time and size limits.
4. Extract **actually received body bytes** before business parsers or middleware interpret/transform them; verify there are **exactly 0 bytes**.
5. Select the exact key by `clientId + keyId`, checking validity state, audience, and method/route policy.
6. Atomically claim the nonce after HMAC in **shared** storage with TTL covering the timestamp window.
7. Enforce business **authorization** and idempotency before causing side effects.

## 8. Common empty-body pitfalls through proxies/gateways

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant G as Trusted gateway
    participant V as HMAC verifier
    participant B as Backend
    C->>P: POST + empty content + digest + HMAC
    P->>G: Forward, may alter framing/headers
    G->>V: 0-byte message content + signed fields
    V->>V: Check body length, digest, HMAC, nonce
    alt Valid
        V->>B: Verified request/identity
        B->>B: Authorization + idempotency
    else Non-zero body or policy violation
        V-->>C: Reject request
    end
~~~

| Scenario | Risk | Handling |
| --- | --- | --- |
| Gateway adds `Content-Length: 0` | Framing changes, yet body remains 0 bytes | Under this contract, does not change body digest; verify valid framing. |
| Empty HTTP/1.1 chunked converted to HTTP/2 `END_STREAM` | Wire representation differs | Hash 0-byte message content after framing, not chunk markers. |
| Proxy adds `Content-Type: application/json` | Absent-metadata policy no longer holds | Reject; do not silently treat as equivalent. |
| Proxy changes `Content-Encoding` to gzip | Encoded content may be non-empty | Reject under the contract that disallows content coding. |
| Middleware generates `{}` body for empty requests | Backend processes bytes different from what client signed | Verify on received bytes before transformation; reject or use a dedicated contract allowing transforms. |
| Filter consumes entire body stream before verifier | Verifier reads 0 bytes even though client sent content | Place verifier before parsers or use trusted buffering/stream digest; never assume EOF means client sent empty. |
| Proxy/ingress parse `Content-Length` and `Transfer-Encoding` differently | Request smuggling; backend may read extra bytes outside verified region | Reject conflicting framing at ingress; do not accept based on HMAC alone. |
| Proxy alters raw URI/query while body remains empty | Could invoke a different resource/operation | Method and raw URI/query must be signed and verified at the trust boundary. |
| Gateway trusts client-sent `X-Verified: true` | Allows bypassing verifier | Strip untrusted headers; secure the gateway→backend hop and block bypass paths. |
| Attacker replays exact request | Empty digest and HMAC both remain valid | Atomic timestamp/nonce store; idempotency if there are side effects. |

**A subtle bug:** If the verifier receives `byte[0]` because an earlier filter already consumed the original body, `SHA-256(empty)` **still matches**, yet it does not reflect the bytes the backend might process. Therefore, the trust boundary must ensure verifier and handler use the **same message content representation**, or a verified body object that cannot be swapped.

## 9. Replay, key rotation, and authorization for bodyless requests

### 9.1. No body does not mean a harmless request

An endpoint without a body can still cause side effects: sending a start command, settling a transaction, changing state, or triggering a workflow via method + URI alone. For example:

~~~http
POST /v1/jobs/42/execute HTTP/1.1
Content-Length: 0
~~~

A 0-byte body does not turn `POST` into a read-only action. Therefore, sign **method, URI/query, identity, timestamp, and nonce**, and enforce authorization per resource/job; do not rely solely on signing an empty hash that is identical across requests.

### 9.2. Timestamp + nonce replay protection

A canonical string with an empty body still yields distinct HMAC values when `x-timestamp` or `x-nonce` changes. The server uses the signed timestamp to verify freshness—e.g., at most 300 seconds in the past and 60 seconds in the future per **application policy**—and then, **after HMAC is valid**, atomically claims the nonce in a shared store.

Nonce TTL must cover the **entire duration a timestamp remains valid**. With `pastWindow = 300s` and `futureWindow = 60s`, a timestamp 60 seconds in the future can remain acceptable for **around 360 seconds** from earliest arrival; a fixed 60-second TTL is too short. Retain the nonce at least until `signedTimestamp + pastWindow + safetyMargin` per clock/storage policy.

An attacker does not need the key to **replay an unexpired request verbatim** if a nonce store is missing. HMAC only protects integrity of signed fields, not replay prevention.

### 9.3. Retries and idempotency

A client may resend the same business intent with a **fresh timestamp, fresh nonce, and fresh signature**. The replay detector sees a new nonce and may accept both requests. For endpoints with side effects, add a signed **idempotency key** and atomic business-state persistence. An empty body does not eliminate this need.

### 9.4. Key rotation

The verifier must look up the **shared secret** by `(clientId, keyId)`, verifying active status, audience, method/route scope, algorithm, and validity period. During rotation, both old and new keys may be accepted under server-defined policy, but **never** randomly try multiple keys, multiple versions, or omit the body digest to give a signature "a chance to match." Revoked keys must be rejected even if the timestamp is fresh.

### 9.5. Authentication is not authorization

A valid HMAC on an empty request confirms the sender can use the secret and signed data was not modified. It **does not** permit the client to run every job, delete another tenant's data, or bypass quotas. The backend needs separate **authorization** based on client identity, scope, method, resource, and tenant.

## 10. Empty-body test matrix

Use a test secret, a fixed test clock, and distinct nonces for independent cases. For replay tests, reuse the exact timestamp/nonce/tag. The results below are based on this lesson's **HMAC-EMPTY-BODY-V1**, not mandatory behavior for every API.

| Test case | Input or action | Expected result |
| --- | --- | --- |
| Valid empty body | `POST`, exact URI, 0-byte body, `Content-Type`/`Encoding` absent | `SHA-256(empty)` digest, HMAC matches, proceeds to nonce/authz checks. |
| SHA-256 test vector | `new byte[0]` | Exact hex `e3b0c442...b855`, not an empty string. |
| No `Content-Length` | Parser validly determines 0-byte body | Same digest/canonical as `Content-Length: 0` framing. |
| `Content-Length` equals 0 | Valid HTTP/1.1 framing | Same `SHA-256(empty)`. |
| Empty chunked | Immediate terminating chunk, no message content | Digest of 0 bytes; do not hash `0`/CRLF chunk framing. |
| HTTP/2 no DATA | Stream closes with no content bytes | Digest of 0 bytes. |
| Single-space body | `20` hex | Reject because body length = 1. |
| LF body | `0A` hex | Reject because body length = 1; do not trim. |
| JSON `null` body | 4 bytes | Reject; do not treat semantic "null" as 0 bytes. |
| JSON `{}` or `[]` body | 2 bytes | Reject, even though semantically an empty object/array. |
| JSON string `""` body | 2 bytes | Reject. |
| `Content-Type` present | `Content-Type: application/json` with 0 bytes | Reject per illustrative policy requiring absence. |
| `Content-Encoding` present | `gzip` or another value | Reject per illustrative policy. |
| Missing body hash header | Omit `X-Content-SHA256` | Reject; do not silently drop canonical field. |
| Spoofed body hash header | Send a different digest despite 0-byte body | Reject hash or HMAC. |
| Duplicate headers | Two `X-Content-SHA256` or `X-Signature` headers | Reject at trusted parser/ingress. |
| Wrong Base64 tag length | Only 8- or 16-byte HMAC prefix | Reject because contract requires full 32-byte tag. |
| Gateway injects `{}` body | Client signs 0 bytes, backend receives 2 bytes | Reject; do not "fix" body to make it valid. |
| Conflicting framing | `Content-Length` and `Transfer-Encoding` interpreted differently | Reject at ingress before business processing. |
| Altered method or URI | Change `POST` to `DELETE` or query `probe=other` | HMAC/route policy fails; reject. |
| Sequential replay | Resend exact timestamp, nonce, and tag | Second request rejected. |
| Concurrent replay | Two replicas claim same nonce | At most one claim succeeds. |
| Business retry | Same intent, fresh nonce, fresh HMAC | Requires idempotency to avoid duplicate side effects. |
| Revoked key | Digest/HMAC valid under old secret | Reject per key status policy. |
| Insufficient permissions | Valid HMAC on out-of-scope job/tenant | Authentication may PASS, authorization DENY. |

### Self-check questions

1. Why is `SHA256(new byte[0])` not an empty hex string?
2. How does `Content-Length: 0` differ from a body consisting of byte `0x30` (the digit "0")? Which one goes into SHA-256?
3. Should two requests with the same empty body hash but different methods/URIs have the same HMAC signature? Why?
4. `{}` and `null` may be viewed by a framework as "semantically empty," so why are they not treated as empty bodies in this contract?
5. If a gateway injects `Content-Type` or middleware consumes the body stream, is a matching HMAC for the empty digest secure enough?
6. Why is a nonce store needed even when the timestamp is within the window and the HMAC-SHA256 tag is valid?
7. For a bodyless `POST` that triggers a workflow, what authorization and idempotency checks are required?

## 11. Design and implementation checklist

- [ ] Define **empty body = exactly 0 bytes** on the message content representation supplied by a trusted HTTP parser.
- [ ] Use **SHA-256 of an empty byte array**, never substituting `null`/`{}` or arbitrarily omitting the body hash field.
- [ ] Sign the body digest **alongside method, raw URI/query, signed headers, audience, timestamp/nonce, and key ID** under a versioned contract.
- [ ] Lock down rules for `Content-Type` and `Content-Encoding`: what absent/present means and ensure the verifier actually enforces it.
- [ ] Exclude chunk/frame bytes and arbitrary framing headers from the body digest; still **reject conflicting framing/smuggling** at ingress.
- [ ] Never auto-trim whitespace, parse/re-serialize JSON, or treat a middleware-consumed stream as a 0-byte body sent by the client.
- [ ] On the client, serialize/confirm a 0-byte body (`BodyPublishers.noBody()` works well); verify the raw target the HTTP client actually emits.
- [ ] On the verifier, read body bytes independently, check `length = 0`, recompute digest, build canonical string with exact LF/UTF-8, and compare the full HMAC tag.
- [ ] Key store looks up client ID/key ID, checks algorithm, audience, expiration, key rotation, and revocation.
- [ ] Timestamp/nonce are signed; shared nonce store supports atomic claims and TTL covering the window; idempotency protects side effects.
- [ ] Reverse proxies/gateways must not alter content representation or signed URIs/headers without an explicit authentication contract.
- [ ] Backend enforces **authorization by identity, action, and resource**, never inferring "empty body = harmless action."
- [ ] Include test vectors for `SHA-256(empty)`, 1/2/4-byte bodies, content encoding, framing, replay, key rotation, and HTTP protocol translation.

**Remember:** An empty body is not a "skip authentication case." It is a **0-byte sequence** with the fixed SHA-256 digest `e3b0c442...b855`. The HMAC contract must inspect the actually received body, place the digest in the canonical request, bind method/URI/headers, and explicitly define absent metadata. Gateways must not silently change representation; timestamp/nonce, key management, and authorization remain mandatory.
