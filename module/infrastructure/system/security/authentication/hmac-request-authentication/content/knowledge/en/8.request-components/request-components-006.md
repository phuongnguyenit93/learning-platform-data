# Body in HMAC Request Authentication: Protecting Exact HTTP Request Content

The **HTTP request body** is the payload sent by a client with a request, such as JSON for creating an order, form data, an uploaded file, or a binary byte sequence. When building HTTP request authentication with **HMAC (Hash-based Message Authentication Code)**, signing only the method, URI, and headers is insufficient if the body contains values that can alter business outcomes. An attacker able to modify the body could change the amount, recipient, or requested privilege without changing the URL.

This **Body** lesson belongs to the **Request components** chapter in the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module designs HTTP request authentication using a **shared secret** and a **canonical request** covering method, URI, headers, and/or body per the signing contract. This lesson focuses on how to turn **exact body bytes** into HMAC-protected data, how to verify on the server, proxy/gateway impacts, timestamp/nonce, key rotation, and the difference between authentication and authorization.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish body bytes, parsed content, HTTP headers, content encoding, and transfer framing.
2. Compute a **SHA-256 digest of body bytes** and bind that digest into a canonical request signed via HMAC-SHA256 with a shared secret.
3. Explain why an unkeyed body hash is **not** proof of client authentication.
4. Write a Java 17 client that creates the body once, hashes and signs the request, and simulates a verifier checking the received body bytes.
5. Design handling for empty bodies, JSON, multipart, large payloads, compression, retries, and proxy rewrites under an explicit contract.
6. Test body tampering, timestamp/nonce, key rotation, gateway traversal, and post-authentication authorization.

## 2. What Data Is the HTTP Body?

Example payment creation request:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"ord-123","amount":50000}
~~~

Here, the body consists of the UTF-8 bytes corresponding to the JSON string:

~~~text
{"orderId":"ord-123","amount":50000}
~~~

Distinguish the data layers:

| Component | Example | Body Bytes to Hash? |
| --- | --- | --- |
| HTTP method | `POST` | No; must be signed **separately** in the canonical request. |
| Request target | `/v1/payments?currency=VND` | No; must be signed **separately** if it governs processing. |
| Header | `Content-Type: application/json` | No; metadata, so the contract must specify which headers are signed. |
| HTTP message content | JSON bytes | **Yes**, under this lesson's illustrative contract. |
| HTTP/1.1 chunk framing | Chunk sizes, CRLF chunk delimiters | **No**, if the contract signs message content after the HTTP layer strips transfer framing. |
| HTTP/2 DATA frame boundaries | Frame boundaries in HTTP/2 | **No**; frame boundaries are transport details. |
| Content coding | Body gzipped if `Content-Encoding: gzip` | Must specify clearly whether **encoded bytes** or **decoded bytes** are signed. |

In this lesson, the sample contract accepts only **uncompressed bodies**; the client **does not send** `Content-Encoding`, and the canonical request includes a logical field `content-encoding:identity` (meaning no content coding applied). `identity` in the canonical request is a value **defined by the contract itself**, not required to be sent as an HTTP header. The verifier rejects requests with a `Content-Encoding` outside the rule.

What gets hashed is the **HTTP message content bytes**—that is, the body bytes after the HTTP stack handles transfer framing, yet **before JSON parsing** and before any other content transformation. Automatically decompressing, changing charset, or re-serializing JSON before computing the digest causes the two sides to hash different data. For an API that actually permits gzip, a dedicated policy for encoded/decoded content and verification placement must be added.

Not every request has a body. `GET` normally has no body by API design, while `POST` may carry an empty body. **No body** must be defined consistently as **0 bytes** when computing SHA-256, rather than arbitrarily omitting the digest field.

## 3. What Happens When the Body Is Not Signed?

Consider a transfer request:

~~~http
POST /v1/transfers HTTP/1.1
Content-Type: application/json

{"from":"A","to":"B","amount":100000}
~~~

If HMAC signs only:

~~~text
POST
/v1/transfers
x-client-id:partner-42
~~~

an attacker at a proxy can change `"amount":100000` to `"amount":900000`, or replace the destination account. Because method, URI, and client ID stay intact, **the canonical string does not change** and the old signature remains valid. This is a **signed-scope** design flaw, not a weakness in HMAC-SHA256.

Conversely, if the client merely sends the header:

~~~http
X-Content-SHA256: {sha256-of-body}
~~~

**without including that value in the HMAC**, an attacker can alter the body **and recompute the hash**. SHA-256 uses no key; anyone who sees the body can compute the digest of a new body.

A secure contract must **bind the body to a keyed signature**. Two common ways are:

1. Include the body bytes directly in the HMAC input under an explicitly defined format.
2. Compute `SHA-256(bodyBytes)`, place the body digest into the canonical request, and then HMAC the entire canonical request.

This lesson uses **approach 2**, because it suits requests with large bodies and keeps the canonical request compact. This approach is secure only if both the digest **and the other critical components** are inside the HMAC scope; the verifier must compute the digest from **the actually received body bytes**.

## 4. Illustrative Signing Contract: HMAC-Protected Body Digest

Consider a payment service accepting only **uncompressed** UTF-8 JSON with the following rules:

| Field | Illustrative Contract Rule | Rationale |
| --- | --- | --- |
| Contract version | `HMAC-BODY-V1` | Binds the canonicalization version. |
| Method | `POST`, ASCII uppercase | Prevents switching to another method. |
| Request target | Exact raw path + raw query of the sent request | Binds route, resource, and query. |
| Audience | `payments-api` from service policy | Prevents using the request against the wrong service. |
| Client ID | `partner-42` | Identifies the secret holder. |
| Key ID | Secret version ID | Selects the right key for verification/rotation. |
| Timestamp | Decimal Unix epoch seconds | Bounds the replay window on the server. |
| Nonce | 16 random bytes, represented as 32 lowercase hex characters | Helps detect replayed requests. |
| Content-Type | **Exactly** `application/json` | Binds how the backend interprets the body. |
| Logical Content-Encoding | `identity` when the HTTP request has no Content-Encoding | Eliminates encoded/decoded body ambiguity. |
| X-Content-SHA256 | 64 lowercase hex chars of SHA-256 over raw body bytes | Binds the entire body into the HMAC. |

The canonical request is joined by **LF (byte 0x0A)** between lines, **with no trailing LF**; all text in the canonical request is encoded in **UTF-8**:

~~~text
HMAC-BODY-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:<key-id>
x-timestamp:<unix-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
content-encoding:identity
x-content-sha256:<64-lowercase-hex-characters>
~~~

Placeholders inside `<...>` describe **value positions**, not literal characters to transmit.

Computation:

~~~text
bodyHashHex    = lowercaseHex(SHA256(bodyBytes))
canonicalBytes = UTF8(JoinWithLF(canonicalFields))
fullTagBytes   = HMAC_SHA256(sharedSecretBytes, canonicalBytes)
signatureB64   = Base64_standard_with_padding(fullTagBytes)
~~~

**Signature rules:** HMAC-SHA256 returns a 32-byte tag; header `X-Signature` carries **44-character padded standard Base64**, not Base64URL. `X-Signature` is **not** in the canonical request because signing the signature itself creates self-reference. The client does not send the secret; `X-Key-Id` is only an identifier for the server to locate the right key.

**Header rules:** signed headers must be single-valued, free of CR/LF, and without extraneous whitespace outside the contract. Requests with duplicate `X-Content-SHA256`, `Content-Type`, or `X-Signature` must be rejected under strict parsing policy, rather than letting proxy and backend pick different values.

**URI rules:** if a query is present, use the raw query with exact ordering and percent-encoding from the request target. Do not convert `%2F` to `/`, `+` to space, or sort parameters. Verifier and router must use consistent information at the trust boundary.

This is an **example contract for learning purposes**. When integrating with another API, follow that API's exact contract; never alter line order, charset, encoding, or hash algorithm on your own.

## 5. Why Hash Body Bytes Instead of the JSON Object?

Hash functions take **bytes**, not the concept of "two semantically equal JSON objects":

~~~json
{"currency":"VND","amount":50000}
~~~

~~~json
{
  "amount": 50000,
  "currency": "VND"
}
~~~

Two JSON payloads may parse to identical field pairs yet have **different bytes**, because key order and whitespace differ. Their SHA-256 digests therefore differ as well. Sources of mismatch include:

| Change | Can Body Digest Change? | How to Handle |
| --- | --- | --- |
| Changing whitespace, newlines, or JSON key order | **Yes** | Serialize **once** into a byte array and use that exact array for both hashing and sending. |
| Changing UTF-8 to UTF-16 | **Yes** | Fix the contract charset; hash bytes, never rely on the JVM default charset. |
| Two different Unicode normalizations | **Yes** | If normalization is needed, perform it under the **same contract** prior to serialization. |
| JSON number `50000` becoming `50000.0` | **Yes** | Do not automatically reformat numbers or deserialize-reserialize after signing. |
| Server reads body into a JSON object, then re-serializes | **Yes** | Compute the digest on received bytes **before** parsing/transformation. |
| Gzip-compressed body | **Yes**, compared to uncompressed bytes | Disallow or explicitly specify content coding and verification point. |
| HTTP/1.1 chunk sizes / HTTP/2 DATA frames change | **No**, if message content bytes are unchanged | Strip framing in the HTTP stack, then hash message content bytes. |

Watch out for **multipart/form-data**: the boundary in `Content-Type` and delimiters in the body are part of the request representation. Generating the same form fields twice can yield different boundaries or bytes. For streaming uploads, you cannot assume a replay reads identically to the initial serialization. If an API uses multipart, sign both the `Content-Type` containing the actual boundary and the exact content bytes.

### Empty body, "null" body, and empty string differ

~~~text
bodyBytes = byte[0]                 // 0 bytes
bodyBytes = UTF8("null")            // 4 bytes
bodyBytes = UTF8("\"\"")            // 2 bytes: two quote characters
bodyBytes = UTF8("{}")              // 2 bytes: two curly braces
~~~

The SHA-256 digest of **0 bytes** is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

If a contract mandates the hash header even for an empty body, send the hash **of 0 bytes**. Do not use an empty string, `null`, or a placeholder like "no hash" in place of the digest the server expects. If the backend requires POST to contain a JSON object, a 0-byte body may still be rejected at **business validation**, even if HMAC is valid.

## 6. Java 17: Client Serializes Body Once and Signs with HMAC-SHA256

The program below constructs an **example HTTP request for testing**, without sending network traffic. The key is read from environment variable `HMAC_SHARED_SECRET_B64` containing Base64 of a real provisioned secret, and `HMAC_KEY_ID` is that key's ID. In real systems, **client and verifier must be provisioned with the same secret over a secure channel**; do not generate two independent secrets.

The example includes a signing function and a simulated verification function, showing an intact request accepted and a tampered body rejected. **Replay store, key lookup, and authorization belong to the real server** and are covered in subsequent sections.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacBodyExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final String CONTENT_TYPE = "application/json";

    record SignedHeaders(
        String clientId,
        String keyId,
        String timestamp,
        String nonce,
        String bodyHash,
        String signature
    ) {}

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
            "https://api.example.test/v1/payments?currency=VND"
        );

        // Serialize once: these are the bytes hashed and passed to the HTTP publisher.
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);

        String keyId = requiredEnv("HMAC_KEY_ID");
        byte[] secret = Base64.getDecoder().decode(
            requiredEnv("HMAC_SHARED_SECRET_B64")
        );
        if (secret.length < 32) {
            throw new IllegalArgumentException(
                "Example requires secret >= 32 random bytes"
            );
        }
        String clientId = "partner-42";
        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = newNonce();
        String bodyHash = sha256Hex(body);

        String canonical = canonical(
            "POST", rawTarget(uri), clientId, keyId,
            timestamp, nonce, bodyHash
        );
        String signature = Base64.getEncoder().encodeToString(
            hmacSha256(secret, canonical.getBytes(StandardCharsets.UTF_8))
        );
        SignedHeaders headers = new SignedHeaders(
            clientId, keyId, timestamp, nonce, bodyHash, signature
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("Content-Type", CONTENT_TYPE)
            // Content-Encoding omitted: contract requires identity.
            .header("X-Client-Id", headers.clientId())
            .header("X-Key-Id", headers.keyId())
            .header("X-Timestamp", headers.timestamp())
            .header("X-Nonce", headers.nonce())
            .header("X-Content-SHA256", headers.bodyHash())
            .header("X-Signature", headers.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(body))
            .build();

        // Simple example verifying signature over simulated server-received values.
        if (!verify(secret, "POST", rawTarget(uri), headers, body)) {
            throw new AssertionError("Intact body must verify");
        }
        byte[] tampered = body.clone();
        tampered[tampered.length - 2] ^= 1; // Flip exactly one byte.
        if (verify(secret, "POST", rawTarget(uri), headers, tampered)) {
            throw new AssertionError("Tampered body must be rejected");
        }
        System.out.println("PASS: " + request.method()
            + ", body intact, tampered body rejected");
    }

    static String canonical(String method, String target, String clientId,
            String keyId, String timestamp, String nonce, String bodyHash) {
        // Real apps must validate every field before calling this;
        // especially CR/LF, duplicate headers, method/URI, and client-sent values.
        for (String field : new String[] {
                method, target, clientId, keyId, timestamp, nonce, bodyHash
        }) {
            if (field == null ||
                field.indexOf('\r') >= 0 || field.indexOf('\n') >= 0) {
                throw new IllegalArgumentException("Invalid canonical field");
            }
        }
        return String.join("\n",
            "HMAC-BODY-V1",
            method,
            target,
            "audience:payments-api",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "content-encoding:identity",
            "x-content-sha256:" + bodyHash
        );
    }

    static String rawTarget(URI uri) {
        if (uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URI must not contain fragment");
        }
        String path = uri.getRawPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String query = uri.getRawQuery();
        return path + (query == null ? "" : "?" + query);
    }

    static String sha256Hex(byte[] data) throws GeneralSecurityException {
        byte[] hash = MessageDigest.getInstance("SHA-256").digest(data);
        return HexFormat.of().formatHex(hash);
    }

    static byte[] hmacSha256(byte[] key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(message);
    }

    static String newNonce() {
        byte[] random = new byte[16];
        RNG.nextBytes(random);
        return HexFormat.of().formatHex(random);
    }

    // Simulates body hash/HMAC checking only; does not implement nonce,
    // timestamp policy, key lookup, HTTP parser, or authorization.
    static boolean verify(byte[] secret, String method, String target,
            SignedHeaders headers, byte[] receivedBody)
            throws GeneralSecurityException {
        if (headers.bodyHash() == null ||
            !headers.bodyHash().matches("[0-9a-f]{64}") ||
            headers.signature() == null) {
            return false;
        }

        byte[] computedDigest = MessageDigest
            .getInstance("SHA-256").digest(receivedBody);
        byte[] claimedDigest = HexFormat.of().parseHex(headers.bodyHash());
        if (!MessageDigest.isEqual(computedDigest, claimedDigest)) {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(headers.signature());
        } catch (IllegalArgumentException badBase64) {
            return false;
        }
        if (suppliedTag.length != 32 ||
            !Base64.getEncoder().encodeToString(suppliedTag)
                .equals(headers.signature())) {
            return false; // Full tag, standard padded Base64.
        }

        String expectedCanonical = canonical(
            method, target, headers.clientId(), headers.keyId(),
            headers.timestamp(), headers.nonce(),
            HexFormat.of().formatHex(computedDigest)
        );
        byte[] expectedTag = hmacSha256(
            secret, expectedCanonical.getBytes(StandardCharsets.UTF_8)
        );
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }

    static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }
}
~~~

**Explanation:**

- `byte[] body` is created **once** and used for both `MessageDigest.getInstance("SHA-256").digest(body)` and `BodyPublishers.ofByteArray(body)`. This prevents the body from changing between signing and sending.
- `sha256Hex` returns the SHA-256 digest as **64 lowercase hex characters**; the client signs that exact `x-content-sha256:...` line inside the canonical request.
- `hmacSha256` uses **`javax.crypto.Mac`** and `SecretKeySpec`, rather than concatenating secret and body and calling SHA-256.
- `verify` computes the hash from the received body bytes, compares it with the client-declared body hash, builds the canonical string, and compares the HMAC using `MessageDigest.isEqual`. It rejects signatures not matching **32 bytes** or invalid Base64 representation.
- `canonical` uses LF with no trailing LF; if client/server differ on newlines, field order, raw URI, or Content-Type, signatures will mismatch.
- The secret must be provisioned securely with strong entropy; **the Base64 length of the secret does not directly mirror the tag length**. Never log secrets, sensitive bodies, or full canonical strings in production systems.

This simple example only simulates the verifier on inputs explicitly passed by the program. A production HTTP verifier **does not** treat `SignedHeaders` as already canonicalized: it must also read the request at the trust boundary, reject duplicate/invalid headers, verify `Content-Encoding` is truly absent, validate method/URI, look up the secret by key ID, and enforce replay/authorization policies.

## 7. Large Bodies and Streaming: How to Hash?

For small JSON, a body byte array is easy to verify. For large files, you can hash in chunks without holding the entire payload in memory:

~~~java
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256Stream(InputStream in) throws Exception {
    MessageDigest sha = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];
    int bytesRead;
    while ((bytesRead = in.read(buffer)) != -1) {
        if (bytesRead > 0) {
            sha.update(buffer, 0, bytesRead);
        }
    }
    return HexFormat.of().formatHex(sha.digest());
}
~~~

This computes the exact same SHA-256 as hashing the entire byte stream at once, **provided order and bytes are identical**. Note that `bytesRead` is **the actual number of bytes read**, not the buffer length. Calling `sha.update(buffer)` when the final chunk is partial would feed leftover buffer data into the hash.

### The "hash before sending" problem

If HTTP requires the `X-Signature` header before the client transmits the body, the client generally must **know the body digest before sending**. When the body is a **single-read stream**, you cannot read it completely to hash and then expect to send the same stream again: it has been consumed.

Options depending on architecture:

- For small/medium bodies, serialize into a byte array before signing and use a publisher that replays that exact byte array.
- For large bodies, spool data to a securely protected temporary file or repeatable source, compute the digest, and create a publisher reading **the exact same bytes** from that stable source; account for concurrent modifications, retention lifetime, and size limits.
- If the digest cannot be known ahead of time, use a **dedicated streaming/chunk-signing protocol** agreed upon by client and verifier; do not silently substitute partial hashing into a whole-body signing contract.

The server must also read the body as **one consistent representation** per contract. Logging middleware, JSON parsers, or filters that consume the stream before the verifier can leave the verifier with 0 bytes. If re-reading is needed, use a buffering/spooling mechanism or streaming digest properly integrated into the HTTP stack, with size limits and protection for sensitive data.

**Resource protection:** bound body bytes, read timeouts, multipart part counts, decompressed size, and request concurrency. HMAC does not stop an adversary from sending huge bodies to exhaust CPU/RAM before verification; never decompress untrusted data without limits.

## 8. Proxies, Gateways, and Body Transformations

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted proxy
    participant G as Trusted gateway
    participant V as Verifier
    participant B as Backend
    C->>P: Method + raw URI + headers + body bytes + HMAC
    P->>G: Forward, may alter request
    G->>V: Data at trust boundary
    V->>V: Hash body and verify canonical/HMAC
    alt Valid
        V->>B: Forward request and verified identity
        B->>B: Authorization + idempotency
    else Invalid hash/HMAC or replay
        V-->>C: Reject
    end
~~~

Passing through proxies, several transformations can occur:

| Case | Body Bytes Seen by Verifier | How to Handle |
| --- | --- | --- |
| Proxy forwards request without modifying message content | Same as signed by client | HMAC can verify if URI/headers also match. |
| HTTP/1.1 chunked de-framed, HTTP/2 DATA frame boundaries changed | **Message content bytes may still be identical** | Hash **message content**, excluding chunk/frame framing from digest. |
| Proxy reformats whitespace or re-serializes JSON | Differs from original bytes | Reject unless permitted by contract; do not re-sign with the client's secret. |
| Proxy compresses/decompresses gzip | Encoded/decoded bytes differ | This lesson's contract **rejects content coding other than identity**; other contracts must specify which representation is signed. |
| Gateway changes `Content-Type` or charset | Body may stay unchanged while parse semantics change | Sign headers governing interpretation and verify final values. |
| Proxy alters body while keeping X-Content-SHA256 and signature | Body hash mismatches | Verifier recomputes digest from received body and rejects. |
| Proxy alters both body and X-Content-SHA256 | Client-declared hash may match new body, but HMAC fails | Without the shared secret, the proxy cannot mint a valid new tag. |
| Gateway checks HMAC **after** modifying body | Verified data differs from what client signed | Move verification to a trusted point before transformation, or design a new protected mapping/protocol. |
| Proxy sets `X-Verified: true` / `X-Original-URI` | Metadata can be spoofed | Do not trust headers from outside the boundary; authenticate gateway→backend and block bypass paths. |

**Trust boundary:** if a system-operated gateway verifies and then normalizes the body before backend processing, ensure the backend processes **the same accepted semantics** and prevent request or identity substitution post-verification. If the backend verifies itself, the gateway must forward the exact body representation and request target the client signed, or preserve original metadata over an authenticated channel.

An external proxy can still replay a valid request verbatim even though it cannot forge signatures for modified bodies. Therefore **signing the body is not enough**; the system still needs timestamp/nonce checks and idempotency.

## 9. Server Verification Flow: Body Before Business Logic

A recommended sequence for a trusted verifier:

1. **Bound the request first:** reject ambiguous framing, duplicate security headers, oversized requests, and disallowed `Content-Encoding`; establish where method/raw URI/headers/body bytes come from.
2. **Select the secret:** look up `(clientId, keyId)` in the key store, verify the key is active, matches the right audience/route, and uses an allowed algorithm (e.g., HmacSHA256 full 32-byte tag). Never use key ID to read arbitrary files or brute-force through all secrets.
3. **Check timestamp and nonce format:** for example, allow skew up to ±300 seconds per policy and 16 random hex-encoded bytes for nonce. These are not universal fixed settings of HMAC.
4. **Hash the received body:** compute SHA-256 over raw message content bytes per contract; verify 64 lowercase hex characters; compare against `X-Content-SHA256`.
5. **Reconstruct canonical request:** use received method, raw target, signed headers, and recomputed digest; never trust a client-sent canonical string or unauthenticated `X-Original-URI`.
6. **Compute HMAC:** use selected secret and UTF-8 canonical bytes; Base64-decode signature, check full 32-byte tag, compare bytes using `MessageDigest.isEqual`.
7. **Atomically claim nonce:** only after HMAC is valid, record the nonce in a cross-replica shared store via insert-if-absent to block replay before any side effects.
8. **Authorize:** verify client identity, tenant, action, resource, and idempotency key (protected by signature if endpoint has non-repeatable actions).
9. **Process body:** only now parse/validate JSON and execute business logic on the verified body representation, or ensure post-verification transforms do not alter permitted semantics.

**The nonce store** must have a TTL long enough so every duplicate of a request still within the acceptance window is recognized as used. With a ±`S`-second timestamp policy, a request with a timestamp near `now+S` can remain valid for nearly `2S` seconds from first acceptance; never store nonces for only a few seconds. Design retention to last at least until `timestamp+S` plus safety margin, using a trusted clock and atomic operations.

**Idempotency differs from nonce:** a client resending a transaction with a **fresh nonce** and new HMAC is still a valid request. If the previous attempt succeeded and the response was lost, the server must rely on the idempotency key and business state to avoid double-charging. If using an idempotency key, include it in signed fields so proxies cannot alter it.

**Authentication differs from authorization:** a valid HMAC proves the request came from a party capable of using the secret and that signed fields were unmodified. It **does not** grant permission to act on another account, bypass amount limits, or read another tenant's resources. The server must check permissions **after** authentication and before side effects.

## 10. Hands-on Lab and Test Matrix

Create a test endpoint accepting POST JSON, capture body bytes at a trusted verifier, recompute SHA-256 and HMAC per section 4. Run a client through the cases below. Use a securely generated **test** secret; never log real secrets, bodies containing private data, or full canonical strings.

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Intact JSON body | Send exact signed bytes | Body hash and HMAC match; request proceeds to nonce/authorization. |
| Single-byte body tamper | Flip one character of amount post-signing | Rejected because digest/HMAC mismatch. |
| Body + hash both altered | Replace body and recompute `X-Content-SHA256` | Still rejected by HMAC because attacker lacks secret to sign new canonical request. |
| Semantically equal JSON, different bytes | Change whitespace or key order post-signing | Digest differs, rejected if contract signs raw bytes. |
| Empty body | Send 0 bytes with hash `e3b0c442...` | 0-byte digest matches; business logic may reject due to missing JSON. |
| Body is `null` or `{}` | Send actual byte strings | Distinct digests, not conflated with empty body. |
| Modified Content-Type | Change `application/json` to another value | Invalid HMAC or rejected per contract. |
| Content-Encoding other than identity | Add `Content-Encoding: gzip` | Rejected per lesson contract. |
| Different HTTP transfer framing | Change chunk sizes or HTTP/2 frame count while keeping message content bytes | Digest stays unchanged if HTTP stack emits same message content. |
| Large payload | Hash stream via `MessageDigest.update(buffer, 0, n)` | Digest matches single-shot byte hashing; leftover buffer bytes excluded. |
| Non-repeatable stream | Hash stream then try sending consumed stream | Error detected; use repeatable/spooled source or appropriate streaming protocol. |
| Proxy modifies query or path | Body unchanged, request target altered | Rejected because method/URI are in canonical request. |
| Duplicate header | Send two `Content-Type` or `X-Content-SHA256` | Ambiguous request rejected before verification. |
| Key rotation | Use active key, valid overlapping key, revoked key | Selects right secret by key ID; rejects revoked key. |
| Sequential replay | Replay exact request and nonce | Subsequent attempt rejected even though body/HMAC match. |
| Concurrent replay | Two replicas receive same nonce | At most one nonce claim succeeds. |
| Transaction retry | Send same body, fresh nonce, same idempotency key | Business layer handles per idempotency policy; no duplicate transaction recorded. |
| Unauthorized client | Valid HMAC targeting another tenant's resource | Authentication PASS, authorization DENY. |

### Self-check questions

1. Why is sending `SHA-256(body)` in a header **insufficient** to authenticate the client if that hash is omitted from the HMAC-signed canonical request?
2. Do two JSON payloads parsing into identical objects but differing in whitespace have the same digest? What is needed for client and server to hash the exact same bytes?
3. Distinguish HTTP/1.1 `Transfer-Encoding: chunked` from `Content-Encoding: gzip` when identifying the body bytes to sign.
4. If a large body can be read only once while the signature must go in headers before the body, what design options does the client have?
5. What can a proxy modifying the body do without knowing the shared secret, and what remains outside HMAC's protection?
6. Why are both nonce and idempotency key necessary for a retryable payment API?
7. After hash/HMAC succeed, why must the backend still check tenant, action, and resource?

## 11. Body-Signing Implementation Checklist

- [ ] Have a signing contract defining **body representation**, charset, `Content-Type`, `Content-Encoding`, and digest computation point.
- [ ] Client serializes the body **once**; hashes and sends the exact same bytes, or uses a reliably repeatable stream source.
- [ ] Body hash uses SHA-256 over exact raw bytes; empty body has the 0-byte digest; never treat an unkeyed hash as a signature.
- [ ] Include body hash in the canonical HMAC together with method, raw URI, security-relevant headers, audience, and replay metadata.
- [ ] Canonical request has consistent field order, LF, UTF-8, percent-encoding, and duplicate-header rules; verifier reconstructs from the actually received request.
- [ ] Reject ambiguous `Content-Encoding`/framing, oversized bodies, and unauthorized transforms; test proxies/gateways and HTTP/1.1↔HTTP/2.
- [ ] Use `Mac.getInstance("HmacSHA256")` with a securely provisioned shared secret; consistent tag Base64 encoding and length/encoding checks.
- [ ] Key ID maps to secret, algorithm, audience, validity state, and key rotation; reject revoked keys.
- [ ] Timestamp and nonce are in signed data; verifier uses an atomic nonce store and adequate TTL for replay protection.
- [ ] Business retries carry a signed idempotency key; post-authentication authorization checks tenant/resource.
- [ ] Never log secrets, signatures, or sensitive bodies; enforce timeouts, rate limits, and body size bounds to mitigate DoS risks.

**Takeaway:** In HMAC request authentication, **the body is safe when the verifier verifies the exact bytes the client signed**. SHA-256 of the body binds the content, yet only **HMAC over the canonical request containing that digest** provides shared-secret authentication. Do not let parsers, serializers, proxies, or gateways silently alter the representation; replay protection, key rotation, and authorization remain independent control layers.
