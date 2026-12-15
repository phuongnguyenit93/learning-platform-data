# Canonical body testing: ensuring client and server sign the exact same bytes in HMAC request authentication

> **Chapter:** Body canonicalization  
> **Lesson:** Canonical body testing  
> **Context:** Authenticating HTTP requests using HMAC and a shared secret. Client and server construct a canonical request from method, URI, signed headers, and/or body per signing contract. This lesson focuses on **designing fixtures, test vectors, mutation tests, and integration tests** to guarantee the body authenticated by the verifier is the exact body processed by the backend.

## 1. Why test canonical bodies?

In HMAC request authentication, the cryptographic calculation is usually just the final step:

```text
bodyDigest = SHA-256(bytesOfBodyDefinedByContract)
canonicalRequest = canonical(method, URI, signedHeaders, bodyDigest)
signature = HMAC-SHA256(sharedSecret, bytesToSign(canonicalRequest))
```

The hardest problem is not calling `MessageDigest.getInstance("SHA-256")` or `Mac.getInstance("HmacSHA256")`. It is guaranteeing that **client and verifier feed the exact same body byte sequence**, and that **the business handler consumes the exact authenticated content**.

Consider two JSON bodies:

```json
{"amount":100000,"currency":"VND"}
```

and:

```json
{"currency":"VND","amount":100000}
```

They may represent equivalent business data, yet have **different bytes**. If the contract computes SHA-256 over raw body bytes, they yield **different digests** and different HMAC signatures. That is **correct per contract**, not a SHA-256 bug.

Conversely, if the client signs one byte stream, a gateway parses/re-serializes JSON, and the verifier hashes a different byte stream, verification fails even though the content looks alike. More dangerously, if the verifier hashes a representation that stripped or mis-normalized data while the backend uses the stripped data, HMAC can **match on data differing from actual business impact**.

### Learning outcomes

Learners can:

1. Explicitly specify **which body is signed** and lock down the byte-observation boundary.
2. Create golden fixtures containing body bytes, body digest, canonical request, and HMAC tag.
3. Distinguish cases that **must yield the same digest**, **must yield a different digest**, and **must be rejected**.
4. Test raw JSON, text, form, multipart, binary, empty bodies, streaming, `Content-Encoding`, and proxies/gateways.
5. Separate body canonicalization issues from replay, idempotency, key rotation, and authorization.

## 2. "Canonical body" has two different meanings

There is no **single** way to canonicalize a body for all protocols. Before writing tests, choose the system's model explicitly.

| Model | Data hashed/signed | Testing implication |
| --- | --- | --- |
| **Raw-body binding** | Exact **content bytes** defined by the contract at sign/verify points, e.g., `SHA256(rawBodyBytes)`. | Differing by one byte usually yields a different digest; never auto-parse and re-serialize. |
| **Semantic canonicalization** | Parse a supported format, transform to canonical form per a **fully specified algorithm**, then hash/sign canonical bytes. | Differing byte representations yield the same digest **if and only if** the canonical algorithm deems them equivalent. |
| **Selected-field signing** | Sign only chosen fields from an object/format. | Must prove every business-impacting field is bound; omitting fields creates major risk. |

**Safe, auditable default for HMAC HTTP APIs:** hash **raw body bytes at a specifically defined boundary** and place the digest in the canonical request. Never use `object.toString()` or a default serializer as a "canonical body" without a formal contract.

If you need JSON with different whitespace/key order to yield identical signatures, evaluate **JSON Canonicalization Scheme (JCS, RFC 8785)** and its prerequisites rather than writing `sortKeys()` and assuming compatibility. JCS has non-trivial rules on input validity, number serialization, Unicode, duplicate property names, and numeric types. Test the **full** rule set and share compliant implementations/fixtures.

**Do not mix both models in the same protocol version.** A client signing raw bytes while the server signs "normalized JSON" leads to divergent accept/reject behavior.

## 3. Experimental contract `BODY-RAW-V1`

To ensure reproducible test results, this lesson uses a **custom pedagogical protocol** named `BODY-RAW-V1`. It is **not a universal HMAC specification for every HTTP service**.

### 3.1. Which body is hashed?

Assumptions of `BODY-RAW-V1`:

1. `bodyBytes` are the **HTTP message content bytes after HTTP transfer framing is stripped**, but **before `Content-Encoding` decoding**. For HTTP/1.1 chunked, chunk delimiters **do not** belong to hashed body bytes. For gzip content coding, the **gzip-encoded** bytes are the hashed body bytes.
2. The client must hash the **exact final bytes it sends**. Signatures are generated **after** serializers, multipart builders, and content-modifying middleware finish.
3. The verifier must read the **exact same byte representation**. If a gateway decompresses, transcodes charsets, or re-serializes the body before the verifier, the contract must relocate the verify point or pass original data over a trusted channel; never silently hash transformed bodies.
4. A `0-byte` body is represented by **SHA-256 of the empty byte array**. Never substitute `""` in the digest line.
5. Never add or strip newlines, BOMs, or whitespace; never normalize JSON prior to SHA-256.
6. Bodies are bounded in size and read duration. Disallow unbounded streams; all bytes must be validated before business logic.
7. `Content-Type` is signed if it affects parsing. `Content-Encoding` is also bound to prevent altering how identical body bytes are decoded.
8. In sample implementations, the HTTP adapter must clearly separate **body content bytes** from metadata/framing and reject unsupported variants.

### 3.2. Building the canonical request

To cover the body while preserving overall request protection, the example uses:

```text
bodySha256Hex = lowercaseHex(SHA256(bodyBytes))

canonicalRequest =
    METHOD + "\n"
    + CANONICAL_PATH + "\n"
    + CANONICAL_QUERY + "\n"
    + "content-type:" + canonicalContentType + "\n"
    + "content-encoding:" + canonicalContentEncoding + "\n"
    + "x-key-id:" + keyId + "\n"
    + "x-nonce:" + nonce + "\n"
    + "x-timestamp:" + timestamp + "\n"
    + bodySha256Hex

bytesToSign = UTF8("HMAC-SHA256/BODY-RAW-V1\n" + canonicalRequest)
tagBytes = HMAC-SHA256(secretBytes, bytesToSign)
```

Method, path, query, `Content-Type`, `Content-Encoding`, key ID, nonce, and timestamp must each have their own **parse/validate and canonicalization rules**. The string above is an **example format**, not a complete URL/header canonicalizer. In services distinguishing tenants by authority, **sign/pin authority**; the example simplifies by assuming a fixed API host and controlled routing boundary.

`X-Signature` only carries the tag (e.g., unpadded Base64URL) and **is not** included in the signing input in this contract.

Detailed `Content-Encoding` definition:

- In fixtures, use canonical value `identity` when **`Content-Encoding` is absent**. This is an **internal contract marker**, not an assumption that HTTP sent `Content-Encoding: identity`.
- If `gzip` is supported, the body hash is computed over **gzip-compressed bytes** at the defined point, and `content-encoding:gzip` must be HMAC-protected.
- Requests with multiple content codings or unsupported codings **must be rejected** in this illustrative contract version.

**Never send or trust a client-declared `x-body-sha256` field while skipping independent computation from the received body.** If the wire protocol carries a client-sent body digest, the verifier must verify that digest **matches the actual body** and is covered by the signature per contract.

## 4. Invariants as test "oracles"

Tests cannot merely compare "do both sides agree" if client and server **both implemented a function wrong**. You need both **known-answer vectors** and byte-level invariants.

| Invariant | How to check | Correct outcome |
| --- | --- | --- |
| Same body bytes, same algorithm | Compare byte-array digest against streaming digest. | **Equal**, regardless of read chunk splits. |
| Body altered by one byte | Keep other fields intact, change one body byte. | SHA-256 almost certainly differs; specific test fixture must differ. |
| Body differs only in whitespace/newline | `{"a":1}` vs `{"a": 1}` or LF/CRLF. | **Different** under raw-body contract. |
| Logically equal JSON, reordered keys | `{"a":1,"b":2}` vs `{"b":2,"a":1}`. | **Different** under raw-body contract. |
| Empty body | Hash `byte[0]`. | Equals standard `SHA-256(empty)`, not digest of `"null"` or `"\n"`. |
| Same body, changed `Content-Type` | Body digest may match, HMAC tag must change since header is signed. | **Different** tag. |
| Same body, changed `Content-Encoding` | Body digest may match, HMAC tag must change since metadata is signed. | **Different** tag. |
| Altered method/path/query | Body digest may match, HMAC tag must change. | **Different** tag. |
| Altered key ID, timestamp, or nonce | Body digest unchanged, HMAC tag must change. | **Different** tag. |
| Altered shared secret | Same canonical request yet different secret. | Tag differs; verifier must pick exact key from registry. |
| Exact request replay | Body digest and HMAC tag still match. | **Rejected by replay store**, not by SHA-256. |
| Matching signature yet missing permission | Authn may succeed. | **Rejected by authorization**. |

**Note:** SHA-256 is collision-resistant by design, yet saying "different bytes **must mathematically** yield a different hash" is inaccurate because the output space is finite. In tests with concrete fixtures, you can and should assert that **actual results differ**.

## 5. Golden fixtures: assert bytes first, not objects

A good fixture contains at least:

```yaml
fixtureId: post-json-lf-v1
method: POST
canonicalPath: /v1/payments
canonicalQuery: orderId=42
contentType: application/json
contentEncodingMarker: identity
keyId: merchant-test-k1
timestamp: "1795800000"
nonce: 8e04673624234fe3935f0f9e65d38f6a
bodyEncoding: UTF-8
bodyText: '{"amount":100000}'
bodyBytesHex: <computed from exact bodyText, DO NOT add newline>
bodySha256Hex: <computed by vetted reference/fixture tool>
canonicalRequestUtf8Hex: <if cross-language comparison needed>
expectedSignatureBase64url: <computed with fixed test secret>
```

This is an **illustrative schema**; `<...>` entries are placeholders not to be used in live fixtures. For binary bodies, omit `bodyText` and use hex/Base64 of the **raw bytes**.

Store **byte fixtures**, not just text representations, because file/IDE saving habits can alter BOMs or line endings. Tests should assert **byte length** and **expected digest** of the fixture to detect accidental test-data corruption.

### Basic known-answer tests (KATs)

Two public SHA-256 values verifiable by JCA or any compliant implementation:

```text
SHA-256(UTF8("abc")) =
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad

SHA-256(empty bytes) =
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

HMAC-SHA256 also needs independent test vectors. **RFC 4231, test case 1**:

```text
key:     20 bytes of 0x0b
message: ASCII "Hi There"
tag:     b0344c61d8db38535ca8afceaf0bf12b
         881dc200c9833da726e9376c2e32cff7
```

Concatenate the two tag lines into **one 64-character hex string**. Test vectors are public and **are not production secrets**.

**Why KATs are needed:** if client and server share a mistaken encoding or sign a string deviating from the contract, "both sides match" cannot catch the bug. KATs prove the hash/HMAC primitives match known vectors, while canonical-request fixtures prove **protocol bytes** conform to the contract.

## 6. Java 17+: self-contained test harness for `BODY-RAW-V1`

The Java 17+ example below is a standalone program using standard JDK classes. It does not open HTTP connections; its goal is **testing semantics along the bytes → SHA-256 → canonical request → HMAC boundary**.

The program:

- Verifies SHA-256 and HMAC-SHA256 KATs.
- Verifies streaming `MessageDigest.update(...)` is invariant to chunk boundaries.
- Verifies tag stability for identical fixtures.
- Verifies differences across JSON variations, newlines, UTF-8, and BOM.
- Verifies `Content-Type`/`Content-Encoding`, URI, key ID, timestamp, and nonce binding.
- Verifies gzip body differs from uncompressed body.
- Distinguishes empty body from `null` and an LF character.

```java
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.zip.GZIPOutputStream;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalBodyTest {
    private static final HexFormat HEX = HexFormat.of();
    private static int assertions = 0;

    // FIXED test key so fixture results are reproducible.
    // Never use this key for any production credential.
    private static final byte[] TEST_SECRET = HEX.parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");

    private CanonicalBodyTest() {}

    record Request(
            String method,
            String path,
            String query,
            String contentType,
            String contentEncoding,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) {}

    private static byte[] utf8(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HEX.formatHex(MessageDigest
                .getInstance("SHA-256")
                .digest(body));
    }

    // Split bytes into chunks to simulate streaming.
    // Digest MUST be independent of chunk splits.
    private static String sha256HexChunks(byte[] body, int chunkSize)
            throws GeneralSecurityException {
        if (chunkSize <= 0) {
            throw new IllegalArgumentException("chunkSize must be positive");
        }
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        for (int pos = 0; pos < body.length; pos += chunkSize) {
            int len = Math.min(chunkSize, body.length - pos);
            sha.update(body, pos, len);
        }
        return HEX.formatHex(sha.digest());
    }

    // Demo: fields are already parsed, validated, and canonicalized
    // BY THE TRUSTED/HTTP LAYER per contract. Never pass unvalidated
    // header/query strings directly in production code.
    private static String canonical(Request r)
            throws GeneralSecurityException {
        return String.join("\n",
                r.method(), r.path(), r.query(),
                "content-type:" + r.contentType(),
                "content-encoding:" + r.contentEncoding(),
                "x-key-id:" + r.keyId(),
                "x-nonce:" + r.nonce(),
                "x-timestamp:" + r.timestamp(),
                sha256Hex(r.body()));
    }

    private static byte[] hmac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(input);
    }

    private static byte[] signature(byte[] secret, Request r)
            throws GeneralSecurityException {
        String toSign = "HMAC-SHA256/BODY-RAW-V1\n" + canonical(r);
        return hmac(secret, utf8(toSign));
    }

    private static Request withBody(Request r, byte[] body) {
        return new Request(r.method(), r.path(), r.query(),
                r.contentType(), r.contentEncoding(), r.keyId(),
                r.timestamp(), r.nonce(), body);
    }

    private static Request withContentType(Request r, String ct) {
        return new Request(r.method(), r.path(), r.query(),
                ct, r.contentEncoding(), r.keyId(),
                r.timestamp(), r.nonce(), r.body());
    }

    private static Request withContentEncoding(Request r, String ce) {
        return new Request(r.method(), r.path(), r.query(),
                r.contentType(), ce, r.keyId(),
                r.timestamp(), r.nonce(), r.body());
    }

    private static Request withMethod(Request r, String method) {
        return new Request(method, r.path(), r.query(),
                r.contentType(), r.contentEncoding(), r.keyId(),
                r.timestamp(), r.nonce(), r.body());
    }

    private static Request withPath(Request r, String path) {
        return new Request(r.method(), path, r.query(),
                r.contentType(), r.contentEncoding(), r.keyId(),
                r.timestamp(), r.nonce(), r.body());
    }

    private static Request withQuery(Request r, String query) {
        return new Request(r.method(), r.path(), query,
                r.contentType(), r.contentEncoding(), r.keyId(),
                r.timestamp(), r.nonce(), r.body());
    }

    private static Request withMetadata(
            Request r, String keyId, String timestamp, String nonce) {
        return new Request(r.method(), r.path(), r.query(),
                r.contentType(), r.contentEncoding(), keyId,
                timestamp, nonce, r.body());
    }

    private static void require(boolean value, String message) {
        assertions++;
        if (!value) throw new AssertionError(message);
    }

    private static void signatureMustDiffer(Request original, Request changed)
            throws GeneralSecurityException {
        byte[] before = signature(TEST_SECRET, original);
        byte[] after = signature(TEST_SECRET, changed);
        require(!MessageDigest.isEqual(before, after),
                "Signature should differ after a signed field changes");
    }

    private static byte[] gzip(byte[] source) throws Exception {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream stream = new GZIPOutputStream(output)) {
            stream.write(source);
        }
        return output.toByteArray();
    }

    public static void main(String[] args) throws Exception {
        // Independent of canonical request: verify JCA algorithm correctness.
        require(sha256Hex(utf8("abc")).equals(
                "ba7816bf8f01cfea414140de5dae2223"
              + "b00361a396177a9cb410ff61f20015ad"),
                "SHA-256 abc KAT");
        require(sha256Hex(new byte[0]).equals(
                "e3b0c44298fc1c149afbf4c8996fb924"
              + "27ae41e4649b934ca495991b7852b855"),
                "SHA-256 empty KAT");

        byte[] rfcKey = new byte[20];
        Arrays.fill(rfcKey, (byte) 0x0b);
        require(HEX.formatHex(hmac(rfcKey, utf8("Hi There"))).equals(
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7"),
                "RFC 4231 HMAC-SHA256 case 1 KAT");

        byte[] json = utf8("{\"amount\":100000,\"currency\":\"VND\"}");
        Request request = new Request(
                "POST", "/v1/payments", "orderId=42",
                "application/json", "identity",
                "merchant-test-k1", "1795800000",
                "8e04673624234fe3935f0f9e65d38f6a", json);

        // Identical bytes: hash and signature must be deterministic.
        require(sha256Hex(json).equals(sha256Hex(json.clone())),
                "Same bytes should have same digest");
        require(MessageDigest.isEqual(
                signature(TEST_SECRET, request),
                signature(TEST_SECRET, withBody(request, json.clone()))),
                "Same canonical body should have same HMAC");

        for (int size : new int[] {1, 2, 3, 7, 8192}) {
            require(sha256Hex(json).equals(sha256HexChunks(json, size)),
                    "Digest must ignore chunk boundaries: " + size);
        }

        // RAW-BODY-V1: JSON semantic equality does not mean byte equality.
        signatureMustDiffer(request, withBody(request,
                utf8("{\"amount\":100000, \"currency\":\"VND\"}")));
        signatureMustDiffer(request, withBody(request,
                utf8("{\"currency\":\"VND\",\"amount\":100000}")));
        signatureMustDiffer(request, withBody(request,
                utf8("{\"amount\":100000,\"currency\":\"VND\"}\n")));
        signatureMustDiffer(request, withBody(request,
                utf8("{\"amount\":100000,\"currency\":\"VND\"}\r\n")));
        signatureMustDiffer(request, withBody(request,
                utf8("{\"amount\":900000,\"currency\":\"VND\"}")));

        byte[] bomAndJson = new byte[3 + json.length];
        bomAndJson[0] = (byte) 0xEF;
        bomAndJson[1] = (byte) 0xBB;
        bomAndJson[2] = (byte) 0xBF;
        System.arraycopy(json, 0, bomAndJson, 3, json.length);
        signatureMustDiffer(request, withBody(request, bomAndJson));

        // Headers and other request parts must also bind the signature.
        signatureMustDiffer(request,
                withContentType(request, "text/plain"));
        signatureMustDiffer(request,
                withContentEncoding(request, "gzip"));
        signatureMustDiffer(request, withMethod(request, "GET"));
        signatureMustDiffer(request, withPath(request, "/v1/refunds"));
        signatureMustDiffer(request, withQuery(request, "orderId=99"));
        signatureMustDiffer(request, withMetadata(request,
                "merchant-test-k2", request.timestamp(), request.nonce()));
        signatureMustDiffer(request, withMetadata(request,
                request.keyId(), "1795800001", request.nonce()));
        signatureMustDiffer(request, withMetadata(request,
                request.keyId(), request.timestamp(),
                "ea26e9493fbc46a48a2df55c3add968d"));

        // GZIP content is signed on COMPRESSED bytes in BODY-RAW-V1.
        byte[] compressed = gzip(json);
        require(!sha256Hex(compressed).equals(sha256Hex(json)),
                "Gzip bytes and raw JSON bytes must not hash equally here");
        Request gzippedRequest = withContentEncoding(
                withBody(request, compressed), "gzip");
        require(MessageDigest.isEqual(
                signature(TEST_SECRET, gzippedRequest),
                signature(TEST_SECRET, gzippedRequest)),
                "Same compressed bytes must verify with same fields");
        signatureMustDiffer(request, gzippedRequest);

        // Empty body differs from text "null" and from a single LF byte.
        Request empty = withBody(request, new byte[0]);
        signatureMustDiffer(empty, withBody(empty, utf8("null")));
        signatureMustDiffer(empty, withBody(empty, utf8("\n")));

        // Changing secret changes tag; verifier must look up exact secret by keyId.
        byte[] anotherSecret = TEST_SECRET.clone();
        anotherSecret[0] ^= (byte) 0x01;
        require(!MessageDigest.isEqual(
                signature(TEST_SECRET, request),
                signature(anotherSecret, request)),
                "Different credential key must not match test fixture");

        System.out.println("PASS: " + assertions + " assertions");
        System.out.println("Body bytes length: " + json.length);
        System.out.println("Body SHA-256: " + sha256Hex(json));
        // Never print shared secrets or production signatures.
    }
}
```

Run the program when Java 17+ is available:

```bash
javac CanonicalBodyTest.java
java CanonicalBodyTest
```

**Distinguish writing tests from verifying execution:** the snippet above is an example compilable on Java 17+. A production pipeline must still execute real unit/integration tests including gateway and framework behavior; **merely having test code in documentation does not prove an implementation passed testing**.

### What the program proves and does not prove

The program verifies **properties of the pure signing pipeline**: byte inputs fed to SHA-256, canonical request, and HMAC are deterministically bound. It **does not implement**:

- HTTP parser, checking duplicate/missing `Content-Type` or `Content-Encoding`.
- Full URI/query canonicalization.
- Identity checks, key status, timestamp expiration, or nonce store.
- Resource-bounded decompression or JSON parsing.
- Business routing, authorization, and idempotency.
- Guarantees that the gateway preserves signed representation bytes.

In the sample code, `Request` holds a mutable `byte[]`. In production, use **immutable snapshots or defensive copies** to prevent body mutation between signing, sending, and processing. If the framework uses streaming, ensure the hashed bytes are the exact bytes delivered to the parser, or use controlled spooling to replay one single copy.

## 7. Testing empty bodies, absent bodies, and invisible characters

This is a common failure category because logs look identical while bytes differ.

| Actual body | Bytes (hex) | SHA-256 under `BODY-RAW-V1` |
| --- | --- | --- |
| Absent body, normalized to zero content bytes | *(0 bytes)* | `SHA-256(empty)`. |
| Empty body via `Content-Length: 0` | *(0 bytes)* | Same `SHA-256(empty)` **if contract equates both states**. |
| JSON `null` | `6E 75 6C 6C` | Digest differs from empty. |
| Empty JSON object `{}` | `7B 7D` | Digest differs from empty. |
| Empty JSON string `""` | `22 22` | Digest differs from empty. |
| Single space | `20` | Digest differs from empty. |
| Single LF | `0A` | Digest differs from empty. |
| Single CRLF | `0D 0A` | Digest differs from LF. |
| Leading UTF-8 BOM before content | `EF BB BF ...` | Digest differs from same content without BOM. |

**Never use `String.isBlank()`, `trim()`, or JSON object equality to decide a body is "empty" before hashing.** Those operations discard transmitted bytes.

If a protocol must distinguish **absent body** from **zero-length body**, include a signed marker preserved by both framework and business logic. The illustrative `BODY-RAW-V1` contract maps absent content to zero bytes.

Note that `Content-Length` and transfer framing often change across proxies: **never infer body hash from `Content-Length`**. You must hash the actually read content data.

## 8. JSON: testing both byte-level and semantic edge cases

For `application/json` and the raw-body model, the following variants **must not** be silently re-canonicalized:

| Test variant | Example | Expectation |
| --- | --- | --- |
| Whitespace | `{"a":1}` vs `{"a": 1}` | Digest differs. |
| Object key order | `{"a":1,"b":2}` vs `{"b":2,"a":1}` | Digest differs. |
| Array order | `[1,2]` vs `[2,1]` | Digest differs; array order is typically meaningful. |
| Numeric representation | `1` vs `1.0` vs `1e0` | Digest differs; semantic equivalence is not inferred from text. |
| JSON string escapes | Direct Unicode vs valid JSON escape | Digest differs when bytes differ. |
| Trailing newline | `{}` vs `{}\n` | Digest differs. |
| BOM | UTF-8 body with/without BOM | Digest differs; API may reject BOM per parser rules. |
| Duplicate object keys | `{"role":"user","role":"admin"}` | **Test parser policy**: reject when duplicate keys risk layer disagreement. |
| Invalid UTF-8 | Bytes not forming valid UTF-8 | Digest still deterministic on bytes, yet JSON API must reject invalid body instead of silently substituting bytes. |
| Composed/decomposed Unicode | `é` vs `e` + combining accent | Digest differs unless semantic canonicalization defines otherwise. |
| Raw vs post-parsing | Bytes before and after formatter/serializer | Verifier must hash exact signed bytes; formatter must not run in between. |

**Critical boundary:** a valid HMAC **does not make invalid JSON valid**. JSON grammar/schema/duplicate-property/numeric-bound checks and authorization must still run at the content layer. Conversely, the parser must never quietly rewrite content and cause the backend to execute a body differing from what the verifier protected.

### When genuinely adopting canonical JSON (not `BODY-RAW-V1`)

If the design moves to a `BODY-JCS-V2` using RFC 8785, the test suite **must differ**:

- Certain whitespace and object-key order differences may yield **identical canonical bytes**.
- Array element order must still be preserved.
- Inputs must satisfy I-JSON data constraints, disallowing arbitrary duplicate property names.
- Unicode, numbers, and serializers must conform fully to JCS; never arbitrarily convert `BigDecimal`/`double` claiming every runtime prints numbers identically.
- Golden fixtures must cover tricky Unicode, numeric edge cases, escape sequences, and parser rejections.
- **String-to-sign version must be clearly distinct** to avoid confusing raw-byte and canonical-JSON contracts.

Never "fix" raw-body tests to pass by inserting `ObjectMapper.readTree(...).toString()` before hashing. That changes protocol semantics.

## 9. Form, multipart, binary, and streaming

### 9.1. Form-urlencoded

Example body:

```text
amount=100&note=hello+world
```

versus:

```text
note=hello%20world&amount=100
```

A form parser may treat some fields as equivalent, yet raw bytes differ. When `BODY-RAW-V1` signs raw bytes, tests must show **different digests**. Also test:

- `+` versus `%20`.
- Duplicate parameter names: `role=user&role=admin`—some frameworks pick first, last, or a list.
- Charsets and percent-encoding.
- Pair ordering and `name=` vs `name`.
- Form values containing `%26`, `%3D`, and double decoding.

**Never hash a `Map<String,String>` that already dropped duplicates** and claim you signed the original form body. Duplicate policies must align between verification and business execution.

### 9.2. `multipart/form-data`

A multipart body contains **boundaries and CRLFs**, plus per-part headers and file content:

```text
Content-Type: multipart/form-data; boundary=BOUNDARY-A

--BOUNDARY-A\r\n
Content-Disposition: form-data; name="file"; filename="a.txt"\r\n
Content-Type: text/plain\r\n
\r\n
hello\r\n
--BOUNDARY-A--\r\n
```

This block shows `\r\n` sequences as **readable notation**, not a self-validating raw multipart body. Real fixtures must store and assert exact CRLF bytes.

Required tests:

- Same file and fields yet multipart builder picks a **different boundary** → body bytes and `Content-Type` may change → HMAC differs.
- Modify one byte of file content → digest differs.
- Reorder parts → digest differs; if the backend treats order as meaningful, test the parser thoroughly.
- Modify `Content-Disposition`, `filename`, or part headers → raw body changes; business parser must still validate inputs.
- Multipart with duplicate field names or missing closing delimiter → enforce appropriate reject/validate policy.
- Size limits and nested multipart → never read unboundedly or exhaust memory.

**Finish constructing the multipart body and the boundary-bearing `Content-Type` before signing.** If the client library auto-generates a boundary after the signer runs, the signature will fail.

### 9.3. Binary bodies

For files or binary blobs:

```text
00 01 7F 80 FF
```

that is **5 bytes**, not a UTF-8 string to parse. Test:

- `0x00` bytes do not truncate content.
- `0x80` and `0xFF` bytes are not converted to UTF-8 replacement characters.
- Do not call `new String(body)` then `getBytes()` to "normalize."
- Changing a single file byte changes SHA-256 in the fixture.
- Large bodies are hashed incrementally via streaming with size limits enforced.

### 9.4. Streaming and chunk boundaries

`MessageDigest.update(byte[], offset, len)` computes SHA-256 incrementally. As long as chunks concatenate to the **exact same byte sequence**, the digest must not depend on how chunks were split.

```mermaid
flowchart LR
    A["Body bytes"] --> B["Split into 1 KB / 8 KB / random chunks"]
    B --> C["MessageDigest.update on all bytes in exact order"]
    C --> D["SHA-256 digest"]
    A --> E["MessageDigest.digest whole array"]
    E --> F["SHA-256 digest"]
    D --> G{"Results equal?"}
    F --> G
    G -->|Yes| H["Streaming semantics correct"]
    G -->|No| I["Dropped/duplicated/reordered bytes or bad read buffer"]
```

Distinguish **streaming read chunks in code** from **HTTP/1.1 `Transfer-Encoding` chunked**. Transfer framing is not application content; hashing code must operate over body bytes delivered by the HTTP stack at the defined point.

Java example (snippet; requires appropriate imports):

```java
// Illustrative example: applies to an InputStream containing the exact content bytes
// defined by the signing contract (not raw TCP chunks).
static String sha256HexOfLimitedStream(
        java.io.InputStream in, long maxBytes)
        throws java.io.IOException, java.security.GeneralSecurityException {
    if (maxBytes < 0) throw new IllegalArgumentException("maxBytes");
    java.security.MessageDigest digest =
            java.security.MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];
    long count = 0;
    int n;
    while ((n = in.read(buffer)) != -1) {
        if (n == 0) continue;
        if (n > maxBytes - count) {
            throw new java.io.IOException("Body too large");
        }
        count += n;
        digest.update(buffer, 0, n);
    }
    return java.util.HexFormat.of().formatHex(digest.digest());
}
```

**Test goals:** compare `sha256HexOfLimitedStream` against one-shot digests on the same fixture, vary chunk sizes, test empty streams, mid-stream stops, streams throwing `IOException`, quota-exceeding byte counts, and truncated streams. If a body is truncated, never return an authenticated result as a valid request and never pass partial bodies to business logic.

**Never close the stream inside the helper by default** when ownership belongs to the HTTP framework; the caller must manage lifecycle, timeouts, request cancellation, and resources properly. An `InputStream.read` spinning endlessly returning `0` is an abnormal condition requiring HTTP-layer timeouts; the snippet shows only how to hash bytes.

## 10. `Content-Encoding`, `Content-Length`, and proxy transformations

HTTP has multiple transformation layers. Test suites must model them **in exact order**:

```text
Client representation bytes (may be gzip-encoded)
    |
    v
HTTP transfer framing (HTTP/1.1 chunked, HTTP/2 frames...)
    |
    v
Gateway / reverse proxy
    |  [may alter transfer framing]
    |  [may decompress / recompress / rewrite body]
    v
Verifier receives body bytes at locked point
    |
    v
SHA-256 + HMAC verification
    |
    v
Content decoding / parser / business execution
```

### 10.1. `Transfer-Encoding` is not `Content-Encoding`

| Concept | Example | Meaning for body hash |
| --- | --- | --- |
| **Transfer framing** | HTTP/1.1 chunked; HTTP/2 DATA frames | Per-hop transport mechanics. `BODY-RAW-V1` hashes **content bytes**, not chunk/TCP framing delimiters. |
| **`Content-Encoding`** | `gzip`, `br` | Content coding transforming representation bytes. Contract must lock hashing **before or after decoding** and sign corresponding metadata. |
| **`Content-Type`** | `application/json` | Governs parser/representation semantics; must match backend-executed content. |
| **`Content-Length`** | `123` | HTTP-layer length metadata; never replaces hashing every actual byte. |
| **Raw body digest** | SHA-256 over defined body bytes | Placed into signing input to protect payload. |

**Two requests with identical decoded JSON yet different gzip byte streams** can still produce **different body hashes** under a contract hashing gzip-encoded bytes. That is correct under `BODY-RAW-V1`.

### 10.2. Minimum gateway test suite

1. Send a valid HMAC request directly to the verifier: must pass.
2. Send **the same fixture** through the gateway with intact body bytes: must pass.
3. Vary HTTP/1.1 chunk sizes or switch to HTTP/2 while preserving content bytes: body digest must remain unchanged.
4. Configure gateway to decompress gzip before the verifier under an encoded-byte hashing contract: must **fail closed** or relocate verification before decompression; never let the old tag pass on a different body.
5. Configure gateway to re-serialize JSON/normalize newlines: must mismatch under raw-body contract.
6. Have gateway add/modify signed `Content-Type` or `Content-Encoding`: HMAC must mismatch or reject.
7. Send requests exceeding body size limits, timeouts, truncated chunked uploads, and client disconnects: never return authenticated status for incomplete requests.
8. Send duplicate/malformed `Content-Type` or inconsistent body parsers: verifier and backend must use the exact same representation, or reject.

**Never "fix" a mismatch by dropping the body digest from the signature.** If amounts, recipients, or payloads can change while the tag stays valid, a crucial layer of protection is gone.

## 11. Implementation-independent testing: golden, mutation, property, and differential

A single unit test suite checks many things, yet is insufficient to guarantee multi-language, multi-proxy systems behave properly.

### 11.1. Golden vector tests

Create fixed fixtures containing:

- Fixed test key (test-only), key ID, and signing contract version.
- Method, path, query, list of signed headers with canonical values.
- **Body byte length**, hex or Base64 of raw bytes, `Content-Type`/`Content-Encoding`.
- Expected SHA-256 digest.
- Canonical request / string-to-sign bytes (hex is unambiguous).
- Expected HMAC tag in hex and Base64URL.

Golden values should be verified by an **independent implementation** or trusted test vector, never by copying the test subject's own output into expected values. Version fixtures alongside the signing contract to avoid silently updating expectations and hiding bugs.

### 11.2. Mutation tests

Start from a valid HMAC request and mutate **one signed element** at a time:

```text
method: POST -> PUT
path: /v1/payments -> /v1/refunds
query: orderId=42 -> orderId=99
content-type: application/json -> text/plain
content-encoding: identity -> gzip
body: amount 100000 -> 900000
body: LF -> CRLF
timestamp: t -> t+1
nonce: nonce-A -> nonce-B
keyId: k1 -> k2
```

Without recomputing the tag, the verifier must **reject** every mutation. Tests should distinguish:

- **Digest mismatch:** body bytes differ.
- **Signature mismatch:** canonical request or key differs.
- **Policy rejection:** unsupported body/`Content-Type`/encoding even if signature could be valid.
- **Replay rejection:** old request with valid HMAC yet reused nonce.
- **Authorization rejection:** request with valid signature yet unauthorized principal.

### 11.3. Property-based tests

With controlled generated inputs:

- Any split of body bytes into contiguous chunks must yield the **same digest**.
- Two identical byte-buffer copies must yield the **same digest/tag** given identical metadata.
- Any byte difference in concrete mutated fixtures must change the **digest or full signing input**, assuming no semantic normalization.
- Encoding/decoding signatures on the wire must round-trip exact bytes; reject malformed/overlong encodings.
- When the model is `BODY-JCS-V2`, every JSON pair deemed equivalent by JCS must produce identical canonical bytes; JCS-forbidden inputs must be rejected.

**Be careful with randomized tests:** differing bytes do not strictly imply differing hashes mathematically. A property claiming "all differing bytes always produce differing digests" is not a theorem; instead of asserting collisions are impossible, test concrete known mutation fixtures and verify exact outcomes.

### 11.4. Differential tests

When supporting Java, JavaScript, Go, or mobile clients:

1. Give every client the exact same **raw body bytes** fixture; verify length and hex.
2. Each implementation computes SHA-256 independently; compare against golden.
3. Compare canonical request UTF-8 bytes in hex, not merely printed strings.
4. Compare HMAC tags prior to encoding.
5. Test UTF-8 JSON bodies, BOMs, CRLFs, binary `0x00`/`0xFF`, multipart, and gzip.
6. Route through a real gateway to catch body rewrites or metadata drift.
7. Verify the endpoint consumes the **HMAC-protected body**, not a transformed copy.

This is typically how platform-default, default-charset, serializer, or middleware bugs are caught.

## 12. Reference test matrix: which cases to prioritize?

This table separates **same/different/reject** expectations. "Different" is the expected check on specific fixtures, not a claim that hash collisions are impossible.

| # | Scenario | Body bytes | Primary expectation |
| --- | --- | --- | --- |
| 1 | SHA-256 of `abc` | `61 62 63` | Matches standard KAT. |
| 2 | SHA-256 empty body | 0 bytes | Matches empty KAT. |
| 3 | RFC 4231 HMAC case 1 | Vector bytes | Matches standard tag. |
| 4 | Identical body bytes, two array copies | Equal | Digest/HMAC equal. |
| 5 | Full-body read vs 1-byte chunk stream | Equal | Digests equal. |
| 6 | Streaming with 7-byte vs 8 KB chunks | Equal | Digests equal. |
| 7 | Stream truncated before valid EOF | Missing bytes | Never authenticate request as complete. |
| 8 | Stream throws `IOException` mid-read | Missing bytes | Fail closed; never process incomplete body. |
| 9 | Body exceeds quota | Too large | Reject before consuming unbounded resources. |
| 10 | JSON adds whitespace | Different bytes | Digest differs (raw-body). |
| 11 | JSON reorders keys | Different bytes | Digest differs (raw-body). |
| 12 | JSON number `1` vs `1.0` | Different bytes | Digest differs (raw-body). |
| 13 | JSON array reordered | Different bytes | Digest differs. |
| 14 | JSON appends trailing LF | Different bytes | Digest differs. |
| 15 | Body LF vs CRLF | Different bytes | Digest differs. |
| 16 | Body with/without UTF-8 BOM | Different bytes | Digest differs; separate parser policy. |
| 17 | Composed vs decomposed Unicode | Different UTF-8 bytes | Digest differs without semantic normalization. |
| 18 | JSON duplicate object keys | May pass/mismatch depending on parse | Reject if backend/verifier have parser differentials; never silently drop fields. |
| 19 | Invalid JSON/UTF-8 | Bytes still have a digest | Parser/validation must reject. |
| 20 | Empty vs `null` vs `{}` | Different bytes | Digest differs. |
| 21 | Form-urlencoded: `+` vs `%20` | Different bytes | Digest differs; parser semantics must align. |
| 22 | Duplicate form names | Potentially ambiguous | Reject or use exact signed multimap. |
| 23 | Changed multipart boundary | Body+header differ | Digest/signature differs. |
| 24 | Single file byte changed in multipart | Different bytes | Digest differs. |
| 25 | Binary containing `0x00` and `0xFF` | Exact bytes | Hash/verify without `String` conversion. |
| 26 | Gzip bytes vs uncompressed JSON | Different bytes | Digest differs under `BODY-RAW-V1`. |
| 27 | Two distinct gzip byte streams, same decoded text | Different bytes | Digest differs under `BODY-RAW-V1`. |
| 28 | Gateway alters transfer chunk framing | Content bytes preserved | Digest must remain unchanged. |
| 29 | Gateway re-serializes JSON | Content bytes differ | Signature mismatch / fail closed. |
| 30 | Gateway decompresses before verifier | Content bytes differ | Mismatch / fail closed, or verify before transform. |
| 31 | Change `Content-Type` while keeping body | Body digest identical | Signature mismatch due to signed header. |
| 32 | Change `Content-Encoding` while keeping body | Body digest identical | Signature mismatch due to signed header. |
| 33 | Change signed method/path/query | Body digest identical | Signature mismatch. |
| 34 | Change key ID without re-signing | Body digest identical | Signature mismatch / policy reject. |
| 35 | Change timestamp/nonce while keeping tag | Body digest identical | Signature mismatch. |
| 36 | Secret B tag sent with key ID A | Body digest identical | Authentication fails. |
| 37 | Use old revoked key | Tag may match under old key | Credential policy rejects. |
| 38 | Replay exact request with same nonce | Digest + HMAC still valid | Replay store rejects. |
| 39 | Retry POST with fresh nonce, same idempotency key | Body may match | Business layer prevents duplicate effect. |
| 40 | Principal A validly signs body targeting resource B | Authn may succeed | Authorization denies if unpermitted. |

## 13. Procedure for testing over real HTTP

Execute these steps in an **authorized** test environment with test credentials and an endpoint having observable business state.

### Step 1: Lock down the byte point and contract

Know whether the signer runs **before or after** the JSON serializer, gzip compressor, and multipart writer. Also know **where** the verifier reads the body and when the HTTP framework processes `Content-Encoding`.

Write the contract explicitly:

```text
Signing contract: BODY-RAW-V1
Body hash stage: after transfer framing removal, before content decoding
Body digest encoding: lowercase hex SHA-256 (64 chars)
Body empty: zero bytes -> SHA-256(empty)
Signed metadata: method, URI, content-type, content-encoding,
                 keyId, nonce, timestamp
String-to-sign charset: UTF-8
Line separator: LF (0x0A)
```

If two teams cannot answer **"which exact bytes are hashed?"**, you are not ready to conclude the HMAC API is interoperable.

### Step 2: Build fixtures and compute results from two implementations

Create raw-byte fixtures (hex/Base64), expected SHA-256, and expected HMAC. Check body length before comparing digests. Use internally shareable test keys; never use real secrets. If multiple languages exist, run the same fixture across every client.

### Step 3: Test directly against the verifier

- Valid requests must pass authentication.
- Every single-byte/signed-field mutation must fail.
- Wrong media types, malformed, oversized, and truncated bodies must be rejected per policy.
- Executed business content must correspond to **the exact verified body**.

### Step 4: Test through real gateways/proxies

Route the same fixtures through gateways, load balancers, and service meshes over supported HTTP/1.1 or HTTP/2. Check header/`Content-Encoding`/body rewrites, chunking, large uploads, stream aborts, and request timeouts.

If the gateway decompresses or rewrites bodies, **relocate the verify point** or update the signing contract at a trust boundary with intact data. Never drop the digest on mismatch.

### Step 5: Test concurrency, replay, and retries

Send the same nonce concurrently to two instances: **only one request may claim it**. Retry a valid POST with a **different nonce** while keeping the signed idempotency key: must not cause duplicate business effects. If the store fails on sensitive endpoints, fail closed per policy.

### Step 6: Test credentials and authorization

Sign with key A while sending key ID B → rejected. Revoke old key then verify again → rejected even though HMAC under the old secret is valid. Have principal A sign a request targeting tenant/resource B → authorization must deny if A lacks permission.

## 14. Anti-replay, idempotency, and key rotation live outside the body hash

Crucially, **never let cryptographic tests obscure system-level tests**.

### Replay protection

A valid HMAC request can be replayed verbatim:

```text
POST /v1/payments
signed timestamp = t
signed nonce     = N
body              = {"amount":100000}
signature         = HMAC(K, bytesToSign)
```

Identical body bytes and metadata produce identical HMACs. Replay protection requires:

1. Timestamp and nonce **bound inside the signing input**.
2. Server enforces freshness window (e.g., `abs(now - timestamp) <= 300` seconds).
3. **Only after HMAC succeeds**, claim `(keyId, nonce)` atomically in a shared store.
4. TTL long enough to span the entire period the timestamp remains acceptable; with a ±300-second symmetric window, a 300-second TTL from earliest receipt can be too short.
5. Existing nonce or store failure on sensitive policy → fail closed.

### Idempotency for POST

If a timeout occurs after the server recorded a transaction, the client can send a **new request** with the same business body and signed `Idempotency-Key` yet with a **new nonce/timestamp/signature**. The idempotency store must atomically check per principal and operation, verify business fingerprint match, and return the appropriate status/result without executing the payment twice.

**Nonce stores and idempotency stores solve two different problems**: blocking **replays of an identical old request** versus blocking **re-execution of the same valid operation**.

### Credential rotation

The server retrieves the secret by **key ID from a trusted credential registry**, never accepting a secret sent inside the request. When rotating from `k1` to `k2`, use `Mac.init(key2)` or a fresh `Mac` instance; `Mac.reset()` does not change keys. `REVOKED`/`EXPIRED` keys must be rejected even if a tag computed with the old secret is mathematically valid.

The body canonicalization version can stay the same when only secrets rotate, yet switching from raw-body to canonical JSON is a **signing-contract change** requiring a separate version and controlled rollout.

### Authentication differs from authorization

A valid HMAC tag proves only the ability to use a credential for **the signed bytes**. It does not grant permissions:

```text
Signed body: {"tenantId":"B","amount":100000}
Authenticated principal: tenant-A
```

If tenant A is not authorized for B, the application must deny, even when body hash and HMAC are exact.

## 15. Common testing mistakes and fixes

| Anti-pattern | Why it is dangerous | Fix |
| --- | --- | --- |
| Asserting only "HMAC threw no exception" | Does not verify signing the right bytes or contract. | KATs, golden body digests, canonical request bytes, and negative cases. |
| Using `Map`/JSON objects as fixtures instead of bytes | Serializers can alter order/whitespace/encoding. | Store raw bytes in hex/Base64 plus expected length/digest. |
| Using Java `String` for binary uploads | `0xFF`/NUL bytes can be altered or lost. | Hash exact `byte[]`/`InputStream`. |
| Testing empty body with `new String("")` and assuming equal to `null` | "No body" and text `"null"` do not share bytes. | Test zero bytes, `null`, LF, BOM separately. |
| Testing only single-line ASCII JSON | Misses CRLF, BOM, UTF-8/Unicode edge cases. | Diverse mutation matrix and cross-language fixtures. |
| Hashing JSON after parsing into an object | Changes raw-body contract and can drop duplicate fields. | Hash before parsing at sign/verify points; reject ambiguous JSON. |
| Ignoring `Content-Encoding` | Client signs gzip bytes, server hashes decoded bytes. | Sign metadata and lock byte boundary; test gzip through gateway. |
| Hashing HTTP chunk delimiters | Digest depends on per-hop framing. | Hash message content bytes after stripping transfer framing. |
| Testing streaming with buffer while calling `update(buffer)` blindly | Can hash stale bytes in unread buffer tail. | Use `update(buffer, 0, actualBytesRead)`. |
| No body size/time limits | Attacker exhausts memory/CPU/disk. | Enforce limits/timeouts before/during read; fail closed on stream errors. |
| Testing gateway only via mocks/stubs | Misses real body rewrites, chunking, or content decoding. | Run fixtures through real ingress. |
| Letting a passing HMAC execute POST directly | Skips replay/idempotency/authz. | Test each security decision separately. |
| Testing key rotation with `Mac.reset()` only | `reset()` does not swap credentials. | Re-init new key, test revoked/expired keys in registry. |
| Disabling body digest on signature mismatch | Drops business payload protection. | Fix byte source/verify point/contract; never shrink signed data. |

### Troubleshooting checklist

When a body signature mismatches, compare on **non-sensitive fixtures** in order:

```text
01. Contract version and keyId -> secretRef
02. Method, authority, path, query
03. Signed header names/values, Content-Type, Content-Encoding
04. Client body byte length after finalizing
05. Verifier body byte length before parsing
06. Hex/sha256 of raw content bytes on each side
07. Any BOM, whitespace, CRLF, or Unicode encoding differences?
08. Any gzip decompression, re-serialization, or multipart rebuild?
09. Any duplicate JSON/form fields dropped by parser?
10. Canonical request bytes: line order, LF, trailing separator
11. String-to-sign bytes and HMAC SHA-256 tag bytes
12. Base64URL/hex transport decoding and signature version
13. Timestamp/nonce freshness, replay store, credential status
14. Principal and authorization against actual resource
```

**Never log secrets, full HMAC tags, sensitive raw bodies, or canonical requests exposing production data.** Log correlation IDs, error categories, policy-safe length/metadata, and test with shareable fixtures.

## 16. Self-check questions

**Question 1.** Why can two JSON payloads with identical business data yet different key order be rejected by HMAC?

*Answer:* If the contract signs **raw body bytes**, key order changes the JSON bytes. Both the SHA-256 digest and canonical signing input differ, so the old HMAC tag mismatches. This is expected per contract.

**Question 2.** Does body SHA-256 authenticate the client on its own?

*Answer:* No. Anyone with the body can recompute SHA-256. The digest binds the payload only when **placed inside HMAC-signed data** using the shared secret.

**Question 3.** Why must empty bodies be tested separately from `null` and `\n`?

*Answer:* Zero bytes, the ASCII string `null`, and one LF byte are three distinct byte sequences that must produce different digests in raw-body fixtures.

**Question 4.** If content bytes stay identical while HTTP/1.1 chunk sizes change, does the body hash change?

*Answer:* No under `BODY-RAW-V1`. Transfer framing is not part of the hashed message content bytes. If the hash changes, you are likely hashing the wrong byte layer.

**Question 5.** Why test both `Content-Type` and `Content-Encoding` when the body digest is already signed?

*Answer:* Those two headers can alter how the backend interprets the exact same body bytes. If unbound, an attacker can alter metadata without changing the HMAC.

**Question 6.** If a gateway decompresses gzip before the verifier, what should you do?

*Answer:* Under a contract hashing compressed bytes, the verifier must receive the exact pre-decompression bytes or the protocol must have a dedicated signing point/method; never silently hash decoded bytes and ignore the mismatch.

**Question 7.** Is testing JSON canonicalization with `sortKeys()` sufficient?

*Answer:* No. A solution like RFC 8785 requires exact rules for numbers, Unicode, escaping, duplicate object names, and more. Use the full specification and independent golden fixtures.

**Question 8.** Why can a valid HMAC still cause duplicate payments?

*Answer:* HMAC does not detect already-used requests. You need signed timestamp/nonce and a replay store; valid retries with fresh nonces also need an idempotency key and transaction policy.

**Question 9.** During key rotation, does the body digest test need to change?

*Answer:* Given the same body bytes and SHA-256 algorithm, the digest stays unchanged. The **HMAC tag** changes when the secret changes; the server selects the secret by key ID and verifies credential status.

**Question 10.** Does a valid HMAC request with a body containing `tenantId=B` automatically grant client A access to B?

*Answer:* No. A signed body does not replace **authorization**. The principal must come from the authenticated credential, and business logic must enforce permissions on the actual tenant/resource.

---

## References

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP content, `Content-Type`, `Content-Encoding`, and representation semantics.
- [RFC 9112 – HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing, `Transfer-Encoding`, and HTTP/1.1 messages.
- [RFC 9530 – Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): content digest and representation digest fields.
- [RFC 8259 – JSON](https://www.rfc-editor.org/rfc/rfc8259): JSON syntax, encoding, and notes on object member names.
- [RFC 8785 – JSON Canonicalization Scheme (JCS)](https://www.rfc-editor.org/rfc/rfc8785): JSON canonicalization standard when signing semantic JSON instead of raw bytes.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): signature base and covered components for HTTP Message Signatures, distinct from the custom `BODY-RAW-V1` contract.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): byte hashing, `update`, and `digest`.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC with JCA/JCE.

**Remember:** Canonical body testing is not merely "SHA-256 works." You must **lock down the exact body bytes to protect**, verify KATs and golden vectors, test JSON/text/form/multipart/binary/streaming variants, confirm `Content-Type` and `Content-Encoding` are signed consistently, and test real transformations across gateways/proxies. A valid HMAC must still pass **timestamp/nonce, credential/key rotation, idempotency, and authorization** checks; above all, **the authenticated body must be the exact body consumed by business logic**.
