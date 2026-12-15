# Checking Client Signing: Verifying an HTTP Request Is Properly Signed Before Sending

> **Chapter:** Signing Requests  
> **Lesson:** Checking Client Signing  
> **Context:** Building HTTP request authentication using HMAC with a shared secret and canonical request. The client signs method, URI, headers, and/or body per contract; the receiver validates signatures, timestamp/nonce anti-replay, credential status/key rotation, proxy/gateway interactions, and access permissions. This lesson focuses on **how to verify the entire client-side signing workflow**, not just the `Mac.doFinal` call.

## 1. What does "proper client signing" mean?

In HTTP HMAC authentication, **client signing** means the sending application computes a **signature tag** from a provisioned secret and the **exact request data to be transmitted**. The process typically spans four layers:

1. Finalize the request: pick HTTP method, URL, query, signed headers, timestamp, nonce, and body bytes.
2. Build the canonical request and string-to-sign **matching the exact signing contract version**.
3. Compute HMAC, encode the tag into the agreed transport format, and attach authentication headers.
4. Transmit the exact signed request, **preventing serializers, interceptors, or gateways from silently mutating protected content**.

Success does not mean "the client outputs a valid Base64URL string." A client can compute mathematically valid HMAC-SHA256 yet still fail in production because it signed the wrong path, omitted the body, used the wrong secret, signed one JSON payload and sent another, or signed before the HTTP client injected extra headers.

### Invariants to prove

| Invariant | Verification question |
| --- | --- |
| **Right key** | Did the client use the secret tied to the provisioned `keyId`, environment, and credential state? |
| **Right algorithm** | Did it actually use `HmacSHA256` rather than unkeyed `SHA-256` or another algorithm? |
| **Right request** | Do signed method, authority, path, query, headers, and body match what goes out on HTTP? |
| **Right bytes** | Are UTF-8, LF, percent-encoding, body hash, and line ordering consistent? |
| **Right metadata** | Are timestamp, nonce, key ID, version, and idempotency key (if applicable) signed? |
| **Right tag format** | Are HMAC bytes encoded using the exact Base64URL/hex, padding, length, and prefix? |
| **Real interoperability** | Can an independent verifier validate requests traversing the real gateway, proxy, and server framework? |
| **Fail safely** | Does mutating any signed field, swapping keys, or replaying old requests get rejected at the right layer? |

**Distinction:** Client signing produces cryptographic evidence over the request; **server verification** checks that evidence. Client-side checks must use **an independent verifier and real wire requests** as corroboration rather than merely calling the client's own signing helper in reverse.

## 2. Signing and verification model for HMAC HTTP requests

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as API gateway / proxy
    participant V as HMAC verifier
    participant R as Credential registry
    participant N as Nonce store
    participant B as Business service
    C->>C: Finalize method, URI, headers, body
    C->>C: Canonical request + HMAC tag
    C->>G: Real request + keyId + timestamp + nonce + signature
    G->>V: Forward across trust boundary
    V->>R: Fetch secret, principal, and status by keyId
    R-->>V: Permitted credential
    V->>V: Rebuild canonical request from received request
    V->>V: Compute HMAC and compare raw tags
    V->>N: Atomic claim keyId + nonce
    N-->>V: Unseen nonce
    V->>B: Authenticated principal; proceed to authorization
    B-->>C: HTTP response per contract
```

For a request to verify cleanly, both sides must agree on:

```text
bytesToSign = UTF8(contractPrefix + canonicalRequest)

clientTag = HMAC-SHA256(clientSecret, bytesToSign)
serverExpectedTag = HMAC-SHA256(serverSecret, rebuiltBytesToSign)

successful cryptographic match =
    same secret bytes
    + same signing-input bytes
    + same algorithm
    + same full-tag length/encoding rules
```

A matching signature **is not sufficient** to execute business logic: the timestamp may be expired, the nonce may already be used, the credential may be revoked, or the principal may lack permission on the resource.

## 3. Freeze the signing contract before testing

To make examples reproducible, this lesson defines a **custom educational contract** named `CLIENT-SIGN-V1`. It is **not a universal standard** for all HMAC APIs and is not automatically compatible with RFC 9421 HTTP Message Signatures.

### 3.1. Sample request

```http
POST /v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-ord-42-001
X-Key-Id: merchant-test-k1
X-Timestamp: 1795800000
X-Nonce: 4f7213e195ea4ad7bc03523b4a8da811
X-Signature: v1=<BASE64URL_NO_PADDING_HMAC_TAG>

{"amount":100000}
```

`<BASE64URL_NO_PADDING_HMAC_TAG>` is a placeholder, not a computed tag. `timestamp` and `nonce` are fixed **test-only** fixtures and must never be reused in production.

### 3.2. Canonicalization rules for the example

1. **Method:** exact `POST`, without blindly uppercasing arbitrary methods; the API uses a method allowlist.
2. **Scheme/authority:** HTTPS to `api.example.test` with no explicit port; multi-host systems require explicit rules to sign or pin authority.
3. **Path:** exact `/v1/payments`. Other paths, encoded slashes, dot segments, and route aliases are rejected in this example.
4. **Query:** exact canonical form `currency=VND&orderId=42`, two unique keys. This endpoint rejects duplicate parameters or ambiguous encodings. General APIs need a dedicated percent-encoding canonicalizer.
5. **Signed headers:** `content-type`, `idempotency-key`, `x-key-id`, `x-nonce`, `x-timestamp`; lowercase names, validated values, sorted in fixed order.
6. **Body:** SHA-256 over **raw body bytes** after stripping transfer framing and before content decoding. The example allows uncompressed JSON only, so `Content-Type` is `application/json` with no `Content-Encoding`.
7. **Body digest encoding:** 64 lowercase hex characters.
8. **Line separator:** join canonical lines with LF (`\n`) and **no trailing LF**.
9. **Domain/version:** `stringToSign = "HMAC-SHA256/CLIENT-SIGN-V1\n" + canonicalRequest`.
10. **MAC:** `HmacSHA256`, shared secret as **raw bytes** of the selected credential, full **32-byte** tag.
11. **Transport:** `X-Signature` carries `v1=` + **unpadded Base64URL** of the 32-byte tag, exactly 43 tag chars.
12. **Unsigned parts:** `X-Signature` is the output and excluded from the canonical request; however, **key ID, timestamp, nonce, and idempotency key are signed**.

This contract is **deliberately narrow** to keep focus on checking client signing; it does not imply all URIs, media types, or gateways follow these same constraints.

### 3.3. Canonical request of the fixture

```text
POST
api.example.test
/v1/payments
currency=VND&orderId=42
content-type:application/json
idempotency-key:pay-ord-42-001
x-key-id:merchant-test-k1
x-nonce:4f7213e195ea4ad7bc03523b4a8da811
x-timestamp:1795800000
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_RAW_BODY_BYTES>
```

The final line is a **placeholder**; when computing HMAC, replace it with the SHA-256 of the exact UTF-8 bytes of `{"amount":100000}`, **with no trailing newline**.

**Note on idempotency:** This contract signs `Idempotency-Key` because POST creates a transaction. The idempotency key does not replace the nonce; it lets the service avoid re-executing the **same business operation** when the client retries legitimately with a fresh nonce.

## 4. Execution order: sign after finalizing the request

This is where many client signers go wrong.

```mermaid
flowchart TD
    A["Build method, URI, and query"] --> B["Serialize body into final byte[]"]
    B --> C["Finalize Content-Type and signed headers"]
    C --> D["Set keyId, timestamp, nonce; fetch right secret"]
    D --> E["Freeze signing request snapshot"]
    E --> F["SHA-256 body bytes + canonical request"]
    F --> G["HMAC-SHA256, Base64URL"]
    G --> H["Attach X-Signature; build HTTP request from same snapshot"]
    H --> I{"Did interceptor/serializer alter signed fields?"}
    I -->|Yes| J["Re-sign / fix pipeline; never send old tag"]
    I -->|No| K["Send via client stack and inspect actual request"]
```

**Common mistake example:**

```java
// Illustrating what NOT TO DO:
// Signing a JSON object before the HTTP library serializes it.
String canonicalBody = object.toString();
byte[] tag = sign(canonicalBody.getBytes(StandardCharsets.UTF_8));

// Then the HTTP library serializes the JSON object into different bytes.
// Signature fails even though Java Mac works perfectly.
httpLibrary.sendJson(object);
```

**Right direction:**

```java
byte[] bodyBytes = jsonSerializer.serializeToUtf8Bytes(payload);
// BodyPublisher/RequestBody must send THIS EXACT byteBytes array.
byte[] tag = sign(buildCanonicalRequest(bodyBytes, finalizedHeaders));
sendWithExactBytes(bodyBytes, finalizedHeaders, tag);
```

Method names above are pseudocode illustrating ordering. Real code should enforce **immutable snapshots** so byte arrays cannot be altered after signing.

### Sources of mutation after the signer runs

| Layer | Possible mutation | Symptom |
| --- | --- | --- |
| JSON serializer | Whitespace, field order, Unicode escaping, newlines, number formatting. | Body SHA-256 on client differs from server. |
| Form encoder | `+`/`%20`, parameter order, duplicate keys. | Canonical query/form differs. |
| Multipart builder | Generates boundary, CRLF, part headers, filenames. | Both body digest and `Content-Type` change. |
| HTTP interceptor | Adds/modifies `Content-Type`, idempotency key, or auth headers. | Signed headers differ on the wire. |
| Redirect handler | Changes authority/path or resends to a different host. | Key/credential may leak to wrong target; HMAC mismatches. |
| Retry handler | Resends identical nonce/timestamp/tag. | Rejected by anti-replay; needs safe retry policy. |
| Reverse proxy | Rewrites prefix, percent-encoding, query, host, or body compression. | Passes directly yet fails behind gateway. |
| Framework body reader | Decodes gzip, parses and re-serializes JSON. | Verifier hashes different bytes than client sent. |

## 5. Pre-send inspection: a byte-level checklist

A worthwhile test checks more than `signatureHeader.startsWith("v1=")`; it checks **every signed component**.

| Component | What to check? | Why does it matter? |
| --- | --- | --- |
| HTTP method | Exact `POST`, no method override. | Prevents using a POST tag for another action. |
| URI raw path | `/v1/payments` exact bytes and percent-encoding. | Path identifies the endpoint. |
| Raw query | `currency=VND&orderId=42`, no lost duplicates. | Query can dictate amount, tenant, or resource. |
| Authority | `api.example.test` matching allowed host. | Protects routing/tenant and stops sending secrets to foreign domains. |
| Content-Type | Exact signed `application/json`. | Backend may parse differently if header changes. |
| Body bytes | Length/hex/SHA-256 before signing and before sending. | Never sign an object/string differing from transmitted bytes. |
| Idempotency-Key | Matches business intent and is in signed headers. | Prevents changing retry key while keeping tag. |
| Key ID | Matches credential used to compute HMAC. | Server picks matching secret and principal. |
| Timestamp | Epoch seconds unit, synchronized clock. | Avoids freshness-window failures from ms vs seconds. |
| Nonce | CSPRNG-generated, single-use per signing attempt. | Prevents replay. |
| Signing input | UTF-8, LF, no trailing LF, exact order. | A single byte difference alters HMAC. |
| Signature encoding | Unpadded Base64URL, 43 chars, `v1=`. | Server parser rejects malformed formats. |

In production, never log secrets or sensitive raw bodies just for verification checks. Use **harmless test fixtures** in tests, or log access-controlled diagnostics only.

## 6. Java 17+: standalone client signer and offline check

The snippet below uses **JDK 17+** to demonstrate the end-to-end flow:

- Prepare a **snapshot** containing exact URI, signed headers, and body bytes.
- Build the canonical request and HMAC-SHA256 over `UTF-8 bytesToSign`.
- Build `java.net.http.HttpRequest` with `BodyPublishers.ofByteArray(...)` from the **exact same body byte snapshot**.
- Verify the constructed `HttpRequest` holds the signed method/URI/headers.
- Verify public RFC 4231 test vector and SHA-256 of `abc`.
- Verify that **altering body, nonce, or credential key** changes the tag.
- Verify the Base64URL tag length and round-trip decode to 32 bytes.

**This is an offline program**: it constructs an `HttpRequest` without sending network traffic, so it does not yet prove a real proxy or server receives identical wire bytes. Pair it with the integration tests in section 8.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ClientSigningCheck {
    private static final HexFormat HEX = HexFormat.of();
    private static final String SIGNING_PREFIX =
            "HMAC-SHA256/CLIENT-SIGN-V1\n";
    private static final String SIGNED_NAMES =
            "content-type;idempotency-key;x-key-id;x-nonce;x-timestamp";

    private ClientSigningCheck() {}

    // Holds a snapshot of body bytes; callers cannot mutate signed content
    // via the original byte[] reference or accessor.
    public record Prepared(
            URI uri,
            String contentType,
            String idempotencyKey,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) {

        public Prepared {
            Objects.requireNonNull(uri);
            Objects.requireNonNull(contentType);
            Objects.requireNonNull(idempotencyKey);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(body);
            body = body.clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    // Validator below serves the fixed fixture endpoint only.
    // Production needs a general URI/header canonicalizer per contract.
    private static void validate(Prepared p) {
        if (!"https".equals(p.uri().getScheme())
                || !"api.example.test".equals(p.uri().getHost())
                || p.uri().getPort() != -1
                || p.uri().getRawUserInfo() != null
                || p.uri().getRawFragment() != null
                || !"/v1/payments".equals(p.uri().getRawPath())
                || !"currency=VND&orderId=42".equals(
                        p.uri().getRawQuery())) {
            throw new IllegalArgumentException("Unexpected URI fixture");
        }
        if (!"application/json".equals(p.contentType())
                || !p.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !p.idempotencyKey().matches("[A-Za-z0-9._-]{1,64}")
                || !p.timestamp().matches("[0-9]{10,11}")
                || !p.nonce().matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid signed metadata");
        }
    }

    private static String sha256Hex(byte[] bytes)
            throws GeneralSecurityException {
        return HEX.formatHex(MessageDigest
                .getInstance("SHA-256").digest(bytes));
    }

    public static String canonical(Prepared p)
            throws GeneralSecurityException {
        validate(p);
        return String.join("\n",
                "POST",
                "api.example.test",
                p.uri().getRawPath(),
                p.uri().getRawQuery(),
                "content-type:" + p.contentType(),
                "idempotency-key:" + p.idempotencyKey(),
                "x-key-id:" + p.keyId(),
                "x-nonce:" + p.nonce(),
                "x-timestamp:" + p.timestamp(),
                SIGNED_NAMES,
                sha256Hex(p.body()));
    }

    private static byte[] hmacSha256(
            byte[] secret, byte[] input)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(input);
    }

    public static byte[] sign(byte[] secret, Prepared p)
            throws GeneralSecurityException {
        String toSign = SIGNING_PREFIX + canonical(p);
        return hmacSha256(secret,
                toSign.getBytes(StandardCharsets.UTF_8));
    }

    public static String signatureHeader(byte[] tag) {
        if (tag == null || tag.length != 32) {
            throw new IllegalArgumentException(
                    "Expected full HMAC-SHA256 tag");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding().encodeToString(tag);
    }

    public static HttpRequest buildRequest(
            Prepared p, String signature) {
        validate(p);
        if (signature == null
                || !signature.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Invalid signature grammar");
        }
        // Same body byte snapshot is used for SHA-256 and publisher.
        return HttpRequest.newBuilder(p.uri())
                .header("Content-Type", p.contentType())
                .header("Idempotency-Key", p.idempotencyKey())
                .header("X-Key-Id", p.keyId())
                .header("X-Timestamp", p.timestamp())
                .header("X-Nonce", p.nonce())
                .header("X-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(p.body()))
                .build();
    }

    private static Prepared withBody(Prepared p, byte[] changed) {
        return new Prepared(p.uri(), p.contentType(),
                p.idempotencyKey(), p.keyId(), p.timestamp(),
                p.nonce(), changed);
    }

    private static Prepared withNonce(Prepared p, String changed) {
        return new Prepared(p.uri(), p.contentType(),
                p.idempotencyKey(), p.keyId(), p.timestamp(),
                changed, p.body());
    }

    public static void main(String[] args) throws Exception {
        // KAT independent of HTTP canonicalization.
        check(sha256Hex("abc".getBytes(StandardCharsets.US_ASCII))
                .equals("ba7816bf8f01cfea414140de5dae2223"
                      + "b00361a396177a9cb410ff61f20015ad"),
                "SHA-256 abc KAT failed");

        byte[] rfcKey = new byte[20];
        Arrays.fill(rfcKey, (byte) 0x0b);
        byte[] rfcTag = hmacSha256(
                rfcKey, "Hi There".getBytes(StandardCharsets.US_ASCII));
        check(HEX.formatHex(rfcTag).equals(
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7"),
                "RFC 4231 HMAC-SHA256 KAT failed");

        // Fixed secret for reproducible demo; not a production key.
        byte[] testSecret = HEX.parseHex(
                "000102030405060708090a0b0c0d0e0f"
              + "101112131415161718191a1b1c1d1e1f");
        byte[] body = "{\"amount\":100000}"
                .getBytes(StandardCharsets.UTF_8);
        Prepared p = new Prepared(
                URI.create("https://api.example.test/v1/payments"
                        + "?currency=VND&orderId=42"),
                "application/json", "pay-ord-42-001",
                "merchant-test-k1", "1795800000",
                "4f7213e195ea4ad7bc03523b4a8da811", body);

        String canonicalRequest = canonical(p);
        byte[] tag = sign(testSecret, p);
        String header = signatureHeader(tag);
        HttpRequest http = buildRequest(p, header);

        check("POST".equals(http.method()), "Wrong HTTP method");
        check(http.uri().equals(p.uri()), "Wrong HTTP URI");
        check(http.headers().firstValue("Content-Type")
                .orElseThrow().equals(p.contentType()),
                "Content-Type changed");
        check(http.headers().firstValue("Idempotency-Key")
                .orElseThrow().equals(p.idempotencyKey()),
                "Idempotency-Key changed");
        check(http.headers().firstValue("X-Key-Id")
                .orElseThrow().equals(p.keyId()),
                "Key ID changed");
        check(http.headers().firstValue("X-Timestamp")
                .orElseThrow().equals(p.timestamp()),
                "Timestamp changed");
        check(http.headers().firstValue("X-Nonce")
                .orElseThrow().equals(p.nonce()),
                "Nonce changed");
        check(http.headers().firstValue("X-Signature")
                .orElseThrow().equals(header),
                "Signature changed");

        // Full 32-byte HMAC -> 43 Base64URL chars -> 46 total with v1=.
        check(tag.length == 32 && header.length() == 46,
                "Wrong tag or wire length");
        check(Arrays.equals(tag, Base64.getUrlDecoder()
                .decode(header.substring(3))),
                "Base64URL tag round-trip failed");

        // Caller mutates array after snapshot creation: signature stays stable.
        body[0] ^= (byte) 0x01;
        check(MessageDigest.isEqual(tag, sign(testSecret, p)),
                "Mutable caller buffer changed the prepared request");

        // Mutation negative tests: signed impactful fields are protected.
        check(!MessageDigest.isEqual(tag, sign(testSecret,
                withBody(p, "{\"amount\":900000}"
                        .getBytes(StandardCharsets.UTF_8)))),
                "Tampered body should not match");
        check(!MessageDigest.isEqual(tag, sign(testSecret,
                withNonce(p, "2f7213e195ea4ad7bc03523b4a8da811"))),
                "Tampered nonce should not match");

        byte[] otherSecret = testSecret.clone();
        otherSecret[0] ^= (byte) 0x01;
        check(!MessageDigest.isEqual(tag, sign(otherSecret, p)),
                "Different credential secret should not match");

        check(canonicalRequest.contains(
                "content-type:application/json\n"
              + "idempotency-key:pay-ord-42-001"),
                "Signed headers missing or reordered");

        System.out.println("PASS: client signing fixture");
        System.out.println("Body SHA-256: " + sha256Hex(p.body()));
        System.out.println("Signature header length: " + header.length());
        // Never print secrets or full tags in production.
    }
}
```

Run with Java 17+ once saved under the matching class name:

```bash
javac ClientSigningCheck.java
java ClientSigningCheck
```

**Technical limitations:** `HttpRequest` in the example uses `BodyPublishers.ofByteArray` from a byte snapshot. The program checks method, URI, and headers on the built object yet **captures no network packets and inspects no bytes received by a real proxy or server**. Nor does it implement a full URL/query canonicalizer for arbitrary inputs, freshness windows, or authorization. Pair it with integration/contract tests.

### 6.1. Why never hard-code secrets in production?

`testSecret` is fixture data only. Production systems need:

- High-entropy secrets stored via a secret manager or suitable keystore.
- `keyId` bound to the right client, environment, permissions, and credential status.
- Shared secrets never sent inside HTTP headers or bodies.
- Secret rotation on schedule; never reuse production keys as test fixtures.
- Raw keys or full signatures kept out of logs, crash reports, and telemetry.

### 6.2. Why not reuse the same timestamp/nonce forever?

Fixed fixtures verify signer determinism; production clients must use:

```java
import java.security.SecureRandom;
import java.time.Instant;
import java.util.HexFormat;

String timestamp = Long.toString(Instant.now().getEpochSecond());
byte[] nonceBytes = new byte[16];
new SecureRandom().nextBytes(nonceBytes);
String nonce = HexFormat.of().formatHex(nonceBytes);
```

This is a standalone snippet. In production systems, reuse a single `SecureRandom` per policy. **Timestamps must be epoch seconds**, never raw milliseconds from `System.currentTimeMillis()` when the contract specifies seconds.

Clients generate a fresh nonce for **each transmission intended as a new request**. When retrying a timed-out POST, never reuse the old nonce hoping the replay check lets it slide; instead generate a fresh timestamp/nonce, re-sign, and retain the bound `Idempotency-Key` for retrying the same business operation.

## 7. Checking client signing with golden vectors and an independent verifier

A test that calls `sign(request)` twice and asserts the two outputs match is not enough. Both calls could **fail the signing contract identically**.

### 7.1. Golden fixtures must record **bytes**, not just text

A fixture should specify:

```yaml
fixtureId: post-payment-client-sign-v1
contract: CLIENT-SIGN-V1
method: POST
url: https://api.example.test/v1/payments?currency=VND&orderId=42
keyId: merchant-test-k1
timestamp: "1795800000"
nonce: 4f7213e195ea4ad7bc03523b4a8da811
contentType: application/json
idempotencyKey: pay-ord-42-001
bodyUtf8: '{"amount":100000}'
bodyBytesHex: <hex of exact body bytes>
bodySha256Hex: <independent golden SHA-256>
canonicalRequestUtf8Hex: <hex of canonical request>
stringToSignUtf8Hex: <hex of string-to-sign>
expectedHmacHex: <64 hex chars of full HMAC tag>
expectedBase64Url: <43 URL-safe chars without padding>
```

This is a **fixture template**. Replace every `<...>` with **independently cross-checked concrete values** before putting it into tests. Use only public test-only key material.

Each test must assert:

1. Exact body byte length and hex match the fixture.
2. `SHA-256(rawBodyBytes)` matches the golden digest.
3. Canonical request **UTF-8 hex** matches, including LF, header order, URI, and final line.
4. String-to-sign bytes match prefix/version.
5. Raw HMAC bytes match the golden tag from an independent implementation.
6. Wire Base64URL text matches grammar and decodes back to the exact tag.

### 7.2. Cryptographic known-answer tests do not replace canonicalization tests

You can run:

```text
SHA-256(ASCII "abc") =
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad

RFC 4231, HMAC-SHA256 test case 1:
key = 20 bytes of 0x0b
message = ASCII "Hi There"
tag = b0344c61d8db38535ca8afceaf0bf12b
      881dc200c9833da726e9376c2e32cff7
```

If KATs pass, your Java crypto provider computes hashes and HMACs accurately on test vectors. That still **does not prove** the client constructs URI/query/headers/body properly or sends the exact signed bytes.

### 7.3. Independent verifier

To catch "both sides sharing the same bug," run an **independent verifier**:

- Implemented on the server using a library or code path separate from the client signer.
- Reads received requests from the HTTP adapter rather than trusting a client-supplied `canonicalRequest`.
- Reads raw body itself, builds the canonical request, and fetches the secret by key ID.
- Compares raw tag bytes after strict decoding and checks policy.
- Compares golden fixtures between Java and any other language clients (e.g., JavaScript or Go).

**Never accept a client-sent canonical request as an authoritative input for server re-signing.** The server must construct it from the **actual request received at the trust boundary**; otherwise an attacker can craft a clean canonical string while sending an HTTP request with a different method, URI, or body.

## 8. Checking the actually transmitted request: from `HttpRequest` object to gateway

There are three verification tiers:

| Tier | What it observes | What it leaves unproven |
| --- | --- | --- |
| **Unit signer** | Canonical string, body digest, raw HMAC tag, encoding. | Whether the HTTP stack altered data before sending. |
| **Client transport integration** | Method/URI/headers/body bytes received by a test server or byte-capturing adapter. | Whether production reverse proxies/gateways preserve them unchanged. |
| **End-to-end via real ingress** | Data reaching the verifier and authorization/business outcomes. | Still requires testing multi-instance replay, retry, rotation, and infrastructure failures. |

### 8.1. Building a test HTTP capture endpoint

In a test environment, run an HTTP capture server/endpoint that:

1. Captures the **actual method**, `raw path/query`, all occurrences of signed headers, **raw body bytes**, and body byte length.
2. Enforces bounds on body size, timeouts, access logs, and test data; avoids capturing production secrets or live traffic.
3. Reconstructs the canonical request **from received values**, never taking a client-sent canonical string.
4. Strictly decodes `X-Signature`; verifies 32-byte HMAC against its own computed tag.
5. Returns test diagnostics with a correlation ID and reason code without returning secrets or raw keys.

Then run the same fixture along:

```text
Client (offline fixture)
    -> client HTTP library / interceptors
    -> capture endpoint directly
    -> capture endpoint via gateway
    -> service verifier + nonce store
```

Compare `raw body byte length`, `SHA-256(body bytes)`, URI, signed headers, and tag at every hop. **Never rely on redacted/normalized logs as proof of raw bytes** if the log formatter modified the data.

### 8.2. Proxy/gateway cases to test

| Network transformation | Risk to client signing | How to check |
| --- | --- | --- |
| Rewrite `/public/v1/payments` to `/v1/payments` | Client and verifier sign different paths. | Lock verification boundary or trusted logical path source. |
| Change `Host`/`:authority` | Signature diverges when authority is bound. | Inspect host client signed vs authority verifier receives. |
| Normalize query or percent-encoding | Can drop duplicates or alter `+`/`%20`. | Test raw query and canonical query independently. |
| Header name casing changes | HTTP field names are case-insensitive. | Signing contract lowercases names; never alter value case. |
| Merge duplicate `X-Key-Id`/`X-Signature` | Verifier and backend may read different values. | Reject duplicates at ingress seeing all field occurrences. |
| Append `Content-Type` post-signing | Signed header no longer matches. | Finalize headers before signer runs. |
| Gunzip, re-zip, or re-serialize JSON | Alters body bytes. | Sign exact representation at verify point; compare body digests before/after. |
| HTTP/1.1 translated to HTTP/2 | Wire framing and field encoding change. | Sign specified HTTP semantic components, not raw framing. |
| Redirect to another host | Can leak credential metadata or misroute tags. | Never auto-forward signed requests to another authority; re-evaluate and re-sign per policy. |
| Move tag into query/form | Standard Base64 `+` turns into space. | Keep transport contract; use Base64URL if protocol selects URLs. |

**Key invariant:** Business handlers must consume **the exact body and request fields protected by the verifier**. Even if a signature matches, a security vulnerability remains if the handler parses queries or bodies differently from the verifier.

## 9. Negative testing: mutate one thing, keep the old tag

Negative tests matter because they prove the system **rejects** requests tampered with after signing.

### 9.1. Request-layer mutations

| # | Action | Expected |
| --- | --- | --- |
| 1 | Change `POST` to `GET`, keep old tag. | Signature/contract rejection because method is signed. |
| 2 | Switch host to another virtual host/tenant. | Rejected when authority is signed or pinned. |
| 3 | Change `/v1/payments` to `/v1/refunds`. | Signature mismatch / endpoint rejection. |
| 4 | Change `orderId=42` to `orderId=99`. | HMAC mismatch. |
| 5 | Add duplicate `orderId`. | Reject query ambiguity before processing. |
| 6 | Change percent-encoding or encoded slash. | Reject noncanonical route or signature mismatch per contract. |
| 7 | Change `Content-Type` from JSON to form. | Reject unsupported/mismatch since parser metadata is signed. |
| 8 | Alter `Idempotency-Key`, keep old tag. | HMAC mismatch. |
| 9 | Alter one byte of `amount`. | Body SHA-256 changes and HMAC mismatches. |
| 10 | Alter JSON whitespace only. | HMAC mismatches under raw-body-byte contract. |
| 11 | Reorder JSON fields. | HMAC mismatches under raw-body contract. |
| 12 | Append BOM, LF, or CRLF to body. | HMAC mismatches as bytes differ. |
| 13 | Change key ID while keeping tag. | Rejected due to signature/policy/secret mismatch. |
| 14 | Alter timestamp or nonce, keep tag. | HMAC mismatches since metadata is signed. |
| 15 | Change `v1` prefix to unsupported `v2`. | Rejected; no automatic fallback. |
| 16 | Alter one Base64URL char in tag within valid grammar. | Decoding succeeds, yet tag comparison fails. |
| 17 | Append `=` padding to tag. | Rejected when contract mandates unpadded Base64URL. |
| 18 | Send two `X-Signature` headers. | Reject duplicates; no first/last selection. |
| 19 | Send hex tag instead of Base64URL in `v1`. | Reject format. |
| 20 | Send truncated 16-byte tag outside contract. | Reject length; never accept short tags. |

**Never "fix" a client-signer bug by removing method, path, query, body digest, or signed headers from the contract** when those fields govern business execution.

### 9.2. Failure outcomes have distinct root causes

A well-engineered HMAC verifier distinguishes internally:

- `malformed_signature`: missing signature or invalid grammar/encoding.
- `unknown_key` / `revoked_key`: unusable credential.
- `bad_signature`: tag mismatch.
- `stale_timestamp`: request outside time window.
- `nonce_reused`: request has a valid tag yet was already seen.
- `forbidden`: authentication may succeed yet principal lacks permission.

You need not expose every granular reason code externally; logs and metrics must avoid leaking secrets or assisting credential enumeration.

## 10. Replay, retry, and idempotency: verifying client signing across the request lifecycle

### 10.1. HMAC signs the request; it does not enforce single use

HMAC on identical input and secret always produces the same tag. If a client replays:

```text
POST /v1/payments?orderId=42
timestamp: 1795800000
nonce: 4f7213e195ea4ad7bc03523b4a8da811
signature: v1=<same-tag>
```

the server computes the exact same HMAC as on the first attempt. **Replay protection** requires:

1. Timestamp and nonce are **signed** in the canonical request.
2. Server checks freshness, e.g., `abs(serverNow - timestamp) <= 300` seconds.
3. Server **claims the nonce only after HMAC passes**, via atomic insert-if-absent in a store shared across all instances.
4. Duplicate nonces are rejected; TTL must cover the **entire duration the timestamp remains acceptable**.
5. With a symmetric ±300-second window, a future-dated request can stay valid nearly 600 seconds from earliest receipt; a 300-second TTL from earliest claim is too short.

Production clients should generate high-entropy nonces—for example, **16 random bytes from `SecureRandom`**—and never reuse a nonce within a credential's scope.

### 10.2. Retrying a POST after a timeout

Suppose the server created the payment, yet the response was lost. The client does not know the outcome and wants to retry.

- **Never re-send the exact request with the already-used nonce** just because a timeout happened.
- Generate a **fresh timestamp, fresh nonce, and fresh signature** for the retry per API rules.
- **Keep the exact signed `Idempotency-Key`** and business fields defining the same operation.
- The business service uses an atomic idempotency store and request fingerprint to prevent creating two payments; if the same idempotency key arrives with a different business body, reject with conflict.
- If the API policy forbids automatic retries, the client must query status before re-sending to avoid unintended effects.

**Nonces** block replaying an old request; **idempotency keys** prevent duplicating a **business effect**. Neither replaces the other.

### 10.3. Clocks and concurrency

Client test suites should cover:

- Epoch seconds timestamps; never milliseconds.
- Client clock faster/slower than server and freshness boundaries.
- Two threads signing concurrently yet generating distinct nonces.
- Never sharing mutable `Mac` instances across threads without explicit ownership/synchronization; each signing operation should have a `Mac` initialized with the right key.
- Retries never silently reusing a `Mac`/snapshot holding an old nonce when the new request needs a fresh nonce.

## 11. Verifying key rotation and credential policy on the client

The server picks the secret by key ID, and the client must ensure the **signing key matches the key ID sent on the wire**.

Example transition from `merchant-42-k1` to `merchant-42-k2`:

| Phase | Client | Server expectation |
| --- | --- | --- |
| Pre-rotation | Signs with secret k1, sends `X-Key-Id: ...-k1`. | Accepts if k1 is ACTIVE. |
| During allowed overlap | Explicitly picks k1 or k2; each request uses **one matching key ID + secret pair**. | Accepts valid credentials per policy. |
| Post-cutover | Signs with secret k2, sends ID k2. | Accepts k2; no signature format change if contract stays unchanged. |
| After revoking k1 | Stops using k1. | Rejects k1 even though HMAC tags under secret k1 remain mathematically valid. |
| Key loss/compromise | Stops using credential, updates secret store, coordinates revocation. | Never treat changing encodings as a fix for secret compromise. |

Test cases to include:

- Header declares key ID k2 while client signs with key k1 → verification fails.
- Client reads Base64 secret text yet forgets to decode, passing **UTF-8 bytes of the Base64 string** as key → wrong tag.
- Self-chosen UTF-8 password instead of provisioned key bytes → fails key material policy.
- Client rotates secret yet reuses a cached `Mac` instance initialized with the old key → wrong tag.
- Revoked credential → no fallback to another tenant's or environment's credential.
- Client tries a staging credential against the production API → rejected per registry/environment.

**Java `Mac.reset()` does not switch keys.** When rotating credentials, call `Mac.init(newKey)` or create a new `Mac` instance. Never log secrets while troubleshooting.

## 12. Successful client signing does not imply authorization

Suppose merchant A holds a valid shared secret and signs:

```http
POST /v1/merchants/B/payments HTTP/1.1
X-Key-Id: merchant-A-k2
X-Signature: v1=<VALID_HMAC_FOR_REQUEST>
```

The server verifies the signature and concludes the request was signed by someone authorized to use credential **A**. It must **not conclude that A is permitted to create a payment for B**.

Proper pipeline:

```text
Parse and validate request
    -> Credential lookup and status
    -> Canonical HTTP request + HMAC verification
    -> Timestamp freshness + nonce replay claim
    -> Authenticated principal
    -> Authorization(principal, action, resource/tenant)
    -> Business logic with idempotency/transaction policy
```

When testing client signing, never try to "fix" an HTTP 403 by changing the signature: a valid HMAC tag already cleared authentication yet was denied by **authorization**, which is the exact intended security behavior.

## 13. Comprehensive test matrix for checking client signing

Use this table to plan tests from client through verifier. "Reject" outcomes can arise from syntax/contract checks, signatures, freshness, nonces, or authorization; assert the exact failing layer in each test.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | SHA-256 `abc` known-answer test. | Matches standard digest. |
| 2 | RFC 4231 HMAC-SHA256 test case 1. | Matches 32-byte tag. |
| 3 | Identical request snapshot and identical secret. | Identical canonical bytes and tag. |
| 4 | Golden fixture body digest and signing input UTF-8 hex. | Matches independently verified values. |
| 5 | Base64URL of 32-byte tag. | Exactly 43 unpadded chars; header carries `v1=`. |
| 6 | HTTP client request object carries exact method/URI. | Signed data unmutated. |
| 7 | HTTP client sends exact `Content-Type` and idempotency key. | Wire headers match signing snapshot. |
| 8 | HTTP client sends exact body byte length/digest. | Sent bytes match SHA-256-hashed bytes. |
| 9 | Serializer alters JSON whitespace post-signing. | Signature mismatches; signer must run after serializer. |
| 10 | JSON body alters amount or field order. | Mismatches under raw-body contract. |
| 11 | Empty body, LF, CRLF, BOM, and Unicode. | Digests differ matching byte fixtures. |
| 12 | Form-urlencoded with `+`/`%20` or duplicate keys. | Query/body parsed per contract; reject ambiguity. |
| 13 | Multipart builder changes boundary post-signing. | Mismatch; finalize multipart before signer. |
| 14 | Binary body containing NUL/`0xFF`. | Never converted through String; byte hash accurate. |
| 15 | Swap GET/POST or use method override. | Cannot execute a different method than signed. |
| 16 | Encoded slash, duplicate query, URI alias. | Rejected or safely canonicalized per contract. |
| 17 | Switch hostname/tenant target. | Cannot reuse signature violating contract/authority policy. |
| 18 | Alter signed header name/value/significant casing. | Header names canonicalize cleanly; value changes alter tag. |
| 19 | Send two `X-Signature` or two `X-Key-Id` headers. | Reject duplicates; no first/last selection. |
| 20 | Missing/wrong `v1=` or off-contract tag padding. | Reject format. |
| 21 | Alter one char in tag while keeping valid Base64URL. | HMAC comparison fails. |
| 22 | Secret k1 paired with key ID k2. | Authentication fails. |
| 23 | Base64 secret not decoded into raw key bytes. | Tag differs from golden fixture. |
| 24 | Revoked or expired key. | Server rejects even if HMAC computes under old secret. |
| 25 | Client sends millisecond timestamp instead of seconds. | Rejected by timestamp grammar/freshness. |
| 26 | Timestamp outside acceptance window. | Freshness rejected. |
| 27 | Alter signed timestamp/nonce while keeping tag. | Signature mismatch. |
| 28 | Replay exact request with already-claimed nonce. | Replay rejected despite valid tag. |
| 29 | Two concurrent requests with same nonce across two instances. | At most one atomic nonce claim succeeds. |
| 30 | Retry POST with fresh nonce, same idempotency key/body. | No duplicated business side effects. |
| 31 | Same idempotency key with different body. | Conflict rejected per idempotency policy. |
| 32 | Gateway rewrites path/query/host. | Verified per contract or fail closed; never drop signed fields. |
| 33 | Proxy re-serializes or decompresses body. | Catches body mismatch or verifies at right boundary. |
| 34 | Gateway strips `X-Signature`. | Authentication rejected; no bypass. |
| 35 | HTTP/1.1 → HTTP/2, lowercased header names. | Signature passes when semantic bytes stay intact. |
| 36 | Verifier trusts client-declared canonical string instead of rebuilding. | Test exposes broken design; server must build from received request. |
| 37 | Backend trusts caller-sent `X-Authenticated-Client`. | Gateway strips/overwrites; blocks direct backend bypass. |
| 38 | Client A validly signs request to resource B. | Authentication may succeed; authorization denies. |
| 39 | Secret store, HMAC provider, or nonce store errors. | Fail closed per policy; never fall back to unsigned pass-through. |
| 40 | Upgrade JDK, HTTP library, proxy, or serializer version. | Re-run golden, wire-level, and integration fixtures. |

### How to evaluate test results

Do not merely assert **HTTP status 401** for every failure:

- **400/4xx parser/contract:** structurally invalid request, duplicate headers, ambiguous URI.
- **401 or defined auth code:** missing/invalid credentials or signature.
- **403 or defined authorization code:** valid principal lacking permissions.
- **409 or defined idempotency conflict code:** same idempotency key with differing payload.
- **5xx/503 per policy:** verification infrastructure unavailable; never turn failures into auth bypasses.

Exact codes depend on the API, yet the **security outcome** must be accurate. Never expose details revealing whether a key exists to avoid credential-oracle leaks.

## 14. Debugging a mis-signed client request: from bytes to system

When a server reports `invalid_signature`, the most effective investigation creates a **non-sensitive test fixture** and checks layer by layer:

```text
01. Contract ID/version: CLIENT-SIGN-V1
02. HMAC algorithm: HmacSHA256, full 32-byte tag
03. keyId and key bytes/decoding match credential
04. Actual method sent / method executed by backend
05. Authority/host signed by client and received by verifier
06. URI raw path / canonical path / percent-encoding
07. Raw query / canonical query / duplicate parameters
08. Signed header names, order, duplicate occurrences
09. Content-Type, Idempotency-Key, Timestamp, Nonce values
10. Body byte length, UTF-8 encoding, newlines, BOM
11. SHA-256 of exact finalized body bytes
12. Canonical request bytes (UTF-8, LF, no trailing LF)
13. String-to-sign prefix/version and UTF-8 bytes
14. Raw HMAC bytes (32 bytes), not guessed hex strings
15. Base64URL encoding and wire X-Signature header
16. Gateway rewrites or framework body transformations
17. Freshness window, atomic nonce status, credential state
18. Authenticated principal and authorization outcome
```

Root causes fall into three buckets:

| Symptom | Primary suspect |
| --- | --- |
| **Client SHA/HMAC KATs fail** | Algorithm, provider, key bytes, or core crypto code. |
| **KATs pass yet client and server raw tags differ** | Secret mismatch or **divergent `bytesToSign`**. |
| **Raw tags match yet request still fails** | Wire encoding/parser, credential status, timestamp, nonce, policy, or authorization. |

**Never "make tests pass" by disabling HMAC, omitting signed headers/body digest, turning off nonces, or permitting any key ID.** That weakens the protocol instead of fixing the underlying discrepancy.

## 15. Practice exercises

### Exercise A – Building golden tests for a Java client

Using the `CLIENT-SIGN-V1` contract and a fixed test secret:

1. Prepare a POST with exact method/path/query, UTF-8 JSON body, and fixed timestamp/nonce.
2. Record body bytes as hex along with SHA-256, canonical request bytes, and full HMAC tag.
3. Have an **independent implementation** verify the golden vector.
4. Write negative tests mutating `amount`, query, timestamp, and idempotency key while retaining the old signature.
5. Inspect the transmitted `HttpRequest` using a capture endpoint.

**Passing criteria:** golden values remain invariant, all mutations of signed fields are rejected, and the server never trusts a client-supplied canonical string over the actually received request.

### Exercise B – Resolving a gateway mismatch

Suppose:

```text
Client signs:
POST https://api.example.test/public/v1/payments?currency=VND&orderId=42

Gateway forwards:
POST http://payment.internal/v1/payments?currency=VND&orderId=42
```

Design both approaches:

- Gateway verifies HMAC **before rewriting** and forwards the principal over a protected internal channel.
- Service verifies **after rewriting**, yet receives a trusted logical/original request target per signing contract and ignores client-sent `X-Original-URI`.

**Passing criteria:** verifier signs the exact contract URI, path is never omitted from the signature, backend cannot be bypassed, and authorization still checks the real resource.

### Exercise C – Safe retry of a payment POST

A client sends a POST; the server creates the transaction yet the response times out. Write tests verifying:

- Retry uses a **fresh nonce/timestamp/signature**.
- Keeps the same `Idempotency-Key` and business fingerprint.
- Two concurrent retries with fresh nonces still create only one payment.
- Client uses the ACTIVE credential; a revoked old key is rejected.
- Another tenant cannot execute the same request solely by holding a valid HMAC.

**Passing criteria:** authentication, replay, idempotency, and authorization each have dedicated assertions.

## 16. Self-check questions

**Question 1.** If `Mac.doFinal` yields a 32-byte tag and valid Base64URL, is client signing proven correct?

*Answer:* Not yet. You must verify the right key and signing input, exact transmitted request bytes, right metadata, an independent verifier, and all remaining security checks.

**Question 2.** Why should JSON be serialized before signing?

*Answer:* Because HMAC under a raw-body contract protects the **final body bytes**. A serializer running after signing can alter whitespace, field ordering, escaping, or newlines.

**Question 3.** Why is testing `sign(request) == sign(request)` insufficient?

*Answer:* Both calls can run the exact same buggy implementation signing an off-contract canonical request. You need independent golden vectors and a server verifier building signing input from the actually received HTTP request.

**Question 4.** If a client signs `POST` yet sends `GET` to the same URL, should the server accept it?

*Answer:* No. Method is a signed component; the two requests carry different semantics and must produce different signatures.

**Question 5.** Why is a key ID in a header insufficient to prove identity?

*Answer:* Key ID merely helps the server look up a credential. Only recomputing HMAC with the matching secret and checking credential state establishes authentication.

**Question 6.** Why does Java demo code building an `HttpRequest` still need integration tests?

*Answer:* The request object does not prove that the HTTP library, interceptors, redirects, gateways, and server framework preserve all method/URI/headers/body bytes on the wire.

**Question 7.** A client resends a validly signed request with the same nonce after a timeout; what must happen?

*Answer:* The already-used nonce must be rejected by the replay store. Legitimate retries require a fresh nonce/timestamp/tag plus separate idempotency policy to avoid duplicating business actions.

**Question 8.** When rotating to k2, is calling `Mac.reset()` enough?

*Answer:* No. `reset()` keeps the previously initialized key; you must call `Mac.init(key2)` or create a new instance, and send the matching key ID k2.

**Question 9.** Can client A with a valid HMAC execute a POST against resource B automatically?

*Answer:* No. HMAC authenticates only the credential and signing input; authorization must check principal A's permissions on resource B.

**Question 10.** When direct client-to-verifier calls pass yet calls through a gateway fail, should you remove path/body from signing?

*Answer:* No. Inspect the verification boundary, path/authority/query rewrites, signed headers, body transforms, and trust boundaries, then fix the architecture or contract.

---

## References

- [RFC 2104 – HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC concepts and tags.
- [RFC 4231 – Test Vectors for HMAC-SHA-224/256/384/512](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests for HMAC-SHA256.
- [RFC 3986 – URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URIs, path/query, and percent-encoding.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, fields, and request semantics.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 framing and request-lines.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard for signing HTTP components; distinct from the custom `CLIENT-SIGN-V1` format in this lesson.
- [RFC 9530 – Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): HTTP body/content digests.
- [Oracle Java SE 17 – `HttpRequest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.html): building HTTP requests and `BodyPublisher`.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): body SHA-256 and raw tag byte comparison.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): using `HmacSHA256` over signing inputs.
- [Oracle Java SE 17 – `Base64`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Base64.html): Base64URL encoding for wire tags.

**Key takeaway:** Checking client signing means proving **the client signs the exact final request it transmits**, not merely testing that `Mac.doFinal` returns 32 bytes. Pin the signing contract, finalize body/URI/headers before signing, keep an immutable byte snapshot, cross-check golden vectors and an independent verifier, and test end-to-end across HTTP proxies/gateways. **Timestamp/nonce anti-replay, key rotation, idempotency, and authorization** remain separate control layers even when the HMAC tag is completely valid.
