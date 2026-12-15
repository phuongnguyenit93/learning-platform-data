# Signature contract: testing the HMAC signature contract across client, gateway, and server

## 1. Context and objectives

In the **Contract testing** chapter, the **Signature contract** lesson focuses on one critical question: **are the client and server signing, transmitting, reconstructing, and verifying the exact same byte sequence?** HMAC-SHA256 is a standardized algorithm, yet using the right algorithm does not guarantee that two systems share the same interpretation of method, URI, signed headers, body, timestamp, or key.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication using **HMAC with a shared secret** and a **canonical request** consisting of the method, URI, headers, and/or body according to a signing contract. The system must verify the signature, prevent replay with timestamp/nonce, support key rotation, remain compatible with proxies/gateways, and distinguish **authentication** from **authorization**.

**Contract testing** here goes beyond checking whether an API returns HTTP 200 or 401. It defines a verifiable agreement between independent implementations, covering:

- How to choose which data **is included in the MAC** and which data is not.
- Rules for representing each field as **bytes**, including UTF-8/ASCII, line breaks, percent-encoding, and ordering.
- How to handle empty bodies, JSON with differing whitespace, duplicate headers/query parameters, query encoding, and request-target.
- Formatting of algorithm, signature, `clientId`/`keyId`, timestamp, nonce, and version.
- Server rules for checking keys, MAC, freshness, replay, permissions, and error responses.
- Which transformations a gateway is permitted to perform before or after the verification point.
- A suite of **golden vectors**, negative vectors, and integration tests run on both client and server to detect contract-breaking changes.

After this lesson, learners will be able to write an `HMAC-V1` specification clear enough for a Java client, a client in another language, and a Spring Security verifier to implement consistently; design fixed vectors and cross-proxy tests; and detect "false green" tests caused by both sides sharing a buggy canonicalizer implementation.

## 2. How does a signature contract differ from an API schema?

A typical API contract might describe:

```http
POST /api/v1/orders?source=partner
Content-Type: application/json

{"sku":"P100","quantity":2}
```

A standard REST test verifies that the endpoint accepts JSON and returns an appropriate response. A **signature contract** must also answer:

1. Must `POST` be uppercase in the canonical bytes?
2. Is the signed string `/api/v1/orders?source=partner` or a URL-decoded path?
3. Is the `Content-Type` header signed; how does `application/json` differ from `application/json; charset=utf-8`?
4. Is the body digest computed over the **raw HTTP entity bytes** or a deserialized/re-serialized JSON object?
5. How are `Host`, TLS authority, or proxy-forwarded host values signed?
6. Which headers carry key ID, timestamp, and nonce; must these fields be protected by the MAC?
7. Is there a trailing newline at the end of the canonical request? Are elements joined with LF (`0x0A`) or CRLF (`0x0D 0x0A`)?
8. Is the MAC standard Base64 with padding or hex; is the signature tag exactly 32 bytes?
9. When an upstream rewrites the path, does the verifier validate the **public target** or the rewritten target?
10. When the signature is valid, at which step are replay or missing permissions handled?

Even a minor discrepancy—such as the presence or absence of a trailing LF, or encoding spaces as `%20` versus `+`—can cause the two sides' MACs to diverge. Contract testing turns easily assumed rules into **fixed, versioned, and automatically verifiable** inputs and outputs.

## 3. Designing an illustrative HMAC-V1 contract

To make this lesson concretely testable, we define a **custom-designed** contract named `HMAC-V1`. This is an educational example, **not Spring Security's default HMAC format or a universal standard for every API**. A real service must publish its own exact version, threat model, and the data that requires protection.

### 3.1. Request inputs

| Field | Source | Illustrative V1 rule |
| --- | --- | --- |
| Version | `X-Hmac-Version` header | Exactly `HMAC-V1`. Must have a single value. |
| Method | HTTP request method | ASCII uppercase; `POST` in the example vector. Do not use `X-HTTP-Method-Override` to implicitly switch methods. |
| Public request-target | URI observed at the designated verification point | Origin-form ASCII `/path?query`, including `?` when a query is present, excluding fragments; do not decode/re-encode at the signing step. |
| Public authority | Host/`:authority` at trusted ingress | Allowlisted canonical value, lowercase; `api.example.test` with no port in the vector. |
| Content-Type | HTTP header | For the example endpoint, strictly `application/json`, with no parameters or extra whitespace. |
| Client ID | `X-Client-Id` | Exactly one value, restricted ASCII grammar. Serves only as a **credential lookup hint** prior to verification. |
| Key ID | `X-Key-Id` | Exactly one value, scoped by client/tenant and key lifecycle. |
| Timestamp | `X-Timestamp` | UTC in `yyyy-MM-dd'T'HH:mm:ss'Z'` format; whole-second precision, no other offsets or fractional seconds. |
| Nonce | `X-Nonce` | Random ASCII string with sufficient uniqueness, exactly one value, length-bounded. |
| Body | HTTP entity bytes | Body bytes after transfer framing, **before any JSON parsing/serialization**; V1 accepts only `identity` content-encoding. |
| Body hash | Self-computed | Lowercase hex of SHA-256 over the actual transmitted body bytes. |
| Signature | `X-Signature` | Standard Base64 with padding of **32-byte HMAC-SHA256**; the signature itself is not included in the canonical request. |

In this example, `Content-Type`/`authority` are signed; a system using GET/empty bodies must separately define the presence of `Content-Type` and should not arbitrarily omit the corresponding canonical line. To avoid cases where a "header may or may not exist depending on the library", the V1 demo intentionally chooses a JSON endpoint where `Content-Type: application/json` is mandatory.

**Do not assume every system must sign this exact list.** The scope of signed fields must be decided based on what affects routing, identity, permissions, and business semantics. For instance, if an API signs the query but not the method, an attacker can attempt to swap the method without altering the tag; if the body is outside the signed scope, payload integrity is not protected by HMAC.

### 3.2. Byte-level canonical request syntax

The contract specifies **10 lines**, joined by an LF byte `0x0A`, with no leading/trailing whitespace and **no trailing LF**:

```text
HMAC-V1
POST
/api/v1/orders?source=partner
authority:api.example.test
content-type:application/json
x-client-id:partner-a
x-key-id:key-a-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0
body-sha256:<lowercase hex SHA-256(body bytes)>
```

The structure consists of one version line, one method line, one request-target line, and seven field lines: `authority`, `content-type`, `x-client-id`, `x-key-id`, `x-timestamp`, `x-nonce`, and `body-sha256`. **The serializer must emit the exact 10 lines shown in the block**; adding or omitting a single line changes the HMAC.

Further clarifications:

- The `LF` byte is used only **between** lines; do not add CRLF or a newline after the final line.
- The seven field names use lowercase ASCII characters exactly as in the block; their order is fixed.
- Signed values are ASCII according to V1's grammar. For request-target, any non-ASCII bytes must be percent-encoded per the URL contract before signing; do not sign raw Unicode characters in path/query.
- `body-sha256` contains **64 lowercase hex characters**, not Base64 or Java's default `byte[]` string representation.
- There is no `: ` (colon + space) after a field line name; use exactly one `:` followed by the value.
- Any missing, duplicate, or invalid values containing CR/LF, control chars, or disallowed whitespace must be rejected **before signing/verification**, rather than having a parser pick one value.
- Canonical bytes are `UTF8(canonicalText)`. Since the example restricts all text parts to ASCII, each valid character maps to one byte; the body may contain multi-byte UTF-8 and is hashed **separately from raw bytes**.

**Do not copy a canonical request that "looks right" from logs to serve as a golden vector.** Every byte must be verified—especially LF, hex encoding, percent escapes, and whether a trailing LF is present.

### 3.3. Empty body, JSON, and encoding

The body is a **byte array**, not a JSON object. For example:

```json
{"sku":"P100","quantity":2}
```

and:

```json
{ "quantity": 2, "sku": "P100" }
```

have the same data meaning in many cases but **different bytes**, so their body SHA-256 differs and their V1 signatures must differ.

For a truly empty body (0 bytes), the standard SHA-256 hex is:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

An empty body **differs** from a body containing `{}`, `null`, a single newline, or an empty JSON string `""`. The contract must specify whether an endpoint permits an empty body. In the V1 demo, the POST orders endpoint requires a JSON body, so an empty body may be rejected by validation after verification; the empty body digest still needs to be defined consistently for signature checks on other endpoints.

The illustrative V1 requires `Content-Encoding` to be absent or set to `identity` per the allowed grammar; gzip is not supported. If gzip is needed, a clear rule must be published specifying **whether compressed or decompressed bytes are signed**, testing whether proxies compress/decompress, and distinguishing transport framing (chunked/Content-Length) from entity bytes. Never ignore the encoding header assuming "the proxy handles it".

## 4. URI, query, and authority: common sources of disagreement

### 4.1. Raw target or normalized target?

Under this contract, the client signs the **origin-form request-target** exactly as sent at the verification point, for example:

```text
/api/v1/orders?source=partner&tag=a%20b
```

The following strings **must not be automatically treated as equivalent in the signature contract**:

```text
/api/v1/orders?tag=a%20b&source=partner
/api/v1/orders?source=partner&tag=a+b
/api/v1/orders?source=partner&tag=a%20b
```

The first two lines differ in query parameter order or space-encoding notation. Under the V1 demo, **queries are not sorted**, and values are not decoded and re-encoded. Any byte-level change in the raw target can invalidate the HMAC, even if the application layer considers the parameters equivalent.

It is possible to build a contract that signs a **normalized query** with well-defined sorting and percent-encoding, but doing so requires testing duplicate keys, empty values, `+`, `%20`, uppercase/lowercase percent escapes, and Unicode. You must never collect parameters into a `Map<String, String>` and drop duplicate parameters before signing while still claiming to have signed "the entire query".

### 4.2. HTTP/1.1, HTTP/2, and proxy constraints

In HTTP/1.1, `Host` is a header; in HTTP/2, `:authority` is a pseudo-header. The demo uses the canonical line `authority:api.example.test` derived from the **public authority determined by a trusted edge/ingress**, rather than forcing the client to sign an untrusted forwarded header verbatim.

If a gateway terminates TLS, rewrites paths, or changes `Host: api.example.test` to `Host: orders.internal`, the backend **cannot** simply read the internal host/path and expect the client's tag to match. One approach must be chosen according to the trust boundary:

1. **Backend verification:** preserve the exact public target/authority to be signed, or pass gateway-authenticated metadata over a secure channel; the backend must accept metadata only from an authenticated proxy, never directly from client requests.
2. **Gateway verification before rewrite:** the gateway uses the public URI/authority, checks MAC/timestamp/nonce, and forwards an assertion of the verified principal to the backend via mTLS or an equivalent service-authentication mechanism; the backend still enforces authorization.
3. **TLS passthrough:** the backend directly observes the TLS connection/request, though TCP proxies still affect routing and must be tested according to the actual topology.

`Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Original-URI` headers **are not trustworthy merely because of their names**. If a client can send them directly and the backend uses them as canonical input, an attacker can create ambiguity or spoof metadata. The gateway must strip/overwrite them; the backend must trust only an authenticated source.

### 4.3. Duplicate headers, casing, OWS, and smuggling

According to HTTP, header names are case-insensitive, yet different libraries may handle multiple headers with the same name differently. The V1 demo specifies:

- Each signed application header has **exactly one value**; multiple instances or comma-combined ambiguity are rejected.
- Canonical header names are written in lowercase ASCII per a fixed list.
- Values must obey the grammar, with no leading/trailing optional whitespace outside the contract; CR/LF or control characters are rejected.
- Do not use "take the first value if multiple exist" at one layer and "take the last" at another.
- `Content-Type` must be `application/json` in the demo endpoint; `application/json;charset=UTF-8` is not automatically signature-equivalent.

Disagreements in parsing can be more dangerous than an ordinary MAC mismatch: if a proxy and backend interpret headers or paths differently, a request is signed under one meaning while the handler executes under another. Contract tests must pass through the **same parser chain, gateway, and runtime** used in production.

## 5. Key, version, and MAC format are part of the contract

A client needs to know more than just an HMAC algorithm. It must know how to select credentials and format data:

| Component | V1 demo | Failure scenarios to test |
| --- | --- | --- |
| Algorithm | `HmacSHA256`, 32-byte tag | Sender uses SHA-1/SHA-512 or truncates the tag. |
| Secret | Secret bytes provisioned by credential store; do not confuse hex strings with decoded bytes | Client signs "hex text" while server uses hex-decoded bytes. |
| Client ID | `partner-a`, MAC-protected | Swapping client ID after signing or using tenant B's key to impersonate A. |
| Key ID | `key-a-2026-11`, bound to the right client/tenant | Unknown, revoked, or verify-only outside its grace period. |
| Signature | Standard Base64 with padding, exactly 32 bytes after decoding | URL-safe Base64, whitespace, missing/invalid padding, wrong tag length. |
| Version | `HMAC-V1` in header and first canonical line | Client signs V1 but declares V2, or server unsafely falls back to V1. |
| Timestamp | Whole-second UTC, MAC-protected | Missing, invalid format, clock skew expired/future. |
| Nonce | Single value, MAC-protected | Replay of same nonce, collisions across nodes. |

**Distinguishing secret encoding:** if both sides receive the config `aabbcc`, this could be 6 ASCII bytes of the text `aabbcc` or 3 hex bytes `0xAA 0xBB 0xCC`. A production contract must explicitly specify key material storage/transport format. Never write secrets to test reports/logs; use only synthetic secrets with no real privileges.

**Version negotiation:** the server accepts only published, allowlisted versions, applying the corresponding canonicalization and algorithm. Do not try V1, then V2, then omit body/hash until a tag happens to match. Permissive "accept multiple signing styles" behavior can open downgrade or request confusion vulnerabilities.

**Rotation:** a key may be in `ACTIVE`, `VERIFY_ONLY`, or `REVOKED` state per policy; `VERIFY_ONLY` may be accepted during a transition window, while `REVOKED` is always rejected. **Signature protocol** version and **HMAC secret/key** version are two distinct concepts; rotating a key does not necessarily require changing `HMAC-V1`.

## 6. What must a contract test suite prove?

A solid contract test suite has multiple layers, each answering a specific question:

```mermaid
flowchart TD
    S["Signature contract HMAC-V1"] --> G["Fixed golden vectors"]
    S --> N["Negative / mutation vectors"]
    S --> P["Property + boundary tests"]
    S --> I["Cross-implementation interoperability"]
    S --> H["HTTP framework integration"]
    S --> W["Proxy / gateway end-to-end"]
    G --> CI["CI contract compatibility gate"]
    N --> CI
    P --> CI
    I --> CI
    H --> CI
    W --> CI
```

### 6.1. Golden vectors

A golden vector is a **fixed dataset**:

- Synthetic key, client/key ID, and explicitly specified key encoding.
- Method, public target/authority, signed headers, timestamp, nonce.
- **Body as bytes** (UTF-8 string/hex or base64 to eliminate ambiguity).
- Expected **canonical byte sequence**, ideally stored/compared in hex in addition to text view.
- Expected body SHA-256.
- Expected 32-byte HMAC tag (hex and/or Base64).
- Expected verifier outcome at a fixed `Clock`, with a reset replay store.

Golden vectors should be computed or cross-checked by an **implementation independent** of the production verifier and reviewed as contract data. If the test client calls production `canonicalize()` to generate the expected canonical value, the same bug can appear in both actual and expected, producing a false green test.

### 6.2. Positive / negative / mutation vectors

| ID | Change from a validly signed request | Expectation |
| --- | --- | --- |
| `P01` | Exact canonical bytes as fixture, active key, fresh nonce | MAC valid; authentication succeeds if timestamp is valid. |
| `P02` | Empty body on an endpoint supporting empty bodies | Digest is SHA-256 of 0 bytes; MAC valid. |
| `P03` | Multi-byte Unicode/UTF-8 in body | MAC valid over **actual transmitted UTF-8 bytes**, not characters/DTO. |
| `N01` | Modify one body byte after signing | Invalid signature, typically 401; handler does not execute. |
| `N02` | Change method while route remains valid | MAC invalid if method is signed. |
| `N03` | Change raw query or parameter order after signing | MAC invalid per V1 raw target contract. |
| `N04` | Alter `X-Client-Id` or `X-Key-Id` | Cannot impersonate another principal/key. |
| `N05` | Alter timestamp or nonce while keeping old tag | MAC invalid; do not treat as a pure "timestamp expired" test. |
| `N06` | Missing/malformed Base64 signature or wrong 32-byte length | Format rejected; do not run valid MAC comparison. |
| `N07` | Duplicate signed headers or ambiguous merged values | Rejected per grammar; do not pick one automatically. |
| `N08` | Semantically equivalent JSON body with different whitespace | Different digest; old MAC invalid. |
| `N09` | Non-existent, revoked, or cross-tenant key | Authentication rejected; do not try all secrets. |
| `N10` | Valid MAC over an actually signed expired timestamp | Freshness failure; do not confuse with signature mismatch. |
| `N11` | Identical signed request sent a second time | Replay store rejects; business logic does not re-execute. |
| `N12` | Two requests with the same nonce hitting two verifiers concurrently | At most one reservation succeeds. |
| `N13` | Valid MAC but principal lacks authority | Authentication succeeds, authorization returns 403. |
| `N14` | Gateway rewrites path/header/body altering signed component | Outcome follows verify-point contract; do not silently drop signed fields. |
| `N15` | Unsupported `HMAC-V2` or tampered version header | No fallback to V1 or weaker algorithm. |

**Important detail:** `N10` must be generated by a **valid signer signing the expired timestamp itself**, not by generating a MAC at the current time and only editing the timestamp header. Editing the header afterward proves a MAC mismatch, **not** an expiration check.

### 6.3. Property-based and fuzz contract testing

Alongside fixed vectors, generate valid and invalid inputs to verify:

- Canonicalization is **deterministic**: identical valid inputs -> identical byte output.
- Header names with differing case in HTTP passing through a valid parser must yield the same canonical names per policy; duplicate signed headers are rejected.
- For raw-target V1, different query ordering or percent escapes must be distinguished; the parser does not merge them automatically.
- 0-byte, 1-byte, multi-byte UTF-8 Unicode, JSON whitespace, binary data (if supported by endpoint).
- CR/LF injection, NUL/control chars, oversized headers, invalid percent-encoding, many query params.
- Exact boundaries `now - maxPast` and `now + maxFuture`; one second past the boundary is rejected.
- Multi-threaded nonce uniqueness, tenant isolation in key lookup, concurrent replay atomicity.
- `Content-Type` header is signed properly; changing type/charset/trimming does not implicitly produce a valid signature.

Property tests cannot assert "every byte change alters the tag" as an absolute theorem because a MAC has a finite tag space, even though collisions are astronomically unlikely with HMAC-SHA256. When using mutation tests, **assert that the verifier rejects deliberate mutations** rather than making an absolute mathematical assumption across arbitrary generated inputs.

## 7. A vector manifest and the independence principle

Example of describing a test vector in YAML **directly inside documentation** (not a separate file to be created):

```yaml
contract: HMAC-V1
vectorId: order-json-001
key:
  format: utf8
  value: TEST_ONLY_SHARED_SECRET_NOT_FOR_PRODUCTION
request:
  method: POST
  publicTarget: /api/v1/orders?source=partner
  publicAuthority: api.example.test
  contentType: application/json
  clientId: partner-a
  keyId: key-a-2026-11
  timestamp: '2026-11-28T03:00:00Z'
  nonce: 8f247364-7d4b-479e-8c36-b640f1ad39a0
  bodyUtf8: '{"sku":"P100","quantity":2}'
expected:
  canonicalVersion: HMAC-V1
  # Populate these values from an independent second tool;
  # then lock them via review/CI:
  canonicalHex: '<REVIEWED_CANONICAL_BYTES_HEX>'
  bodySha256Hex: '<REVIEWED_SHA256_HEX>'
  signatureBase64: '<REVIEWED_HMAC_BASE64>'
  verificationAt: '2026-11-28T03:00:01Z'
  outcome: ACCEPTED
```

The `<REVIEWED_...>` fields are **intentional placeholders**, not computed cryptographic outputs. Before bringing the manifest into CI, they must be replaced with **independently computed and reviewed** bytes/tags; tests must never automatically populate expected values by calling the production signer itself. Treating a manifest with placeholders as PASS is a test process failure.

To avoid randomness and flakiness:

- Choose a fixed **synthetic** secret for testing only; do not pull secrets from a production repository.
- Use `Clock.fixed(...)` or equivalent so timestamp/nonce have deterministic outcomes.
- Isolate or namespace the replay store per vector/suite with controlled resets; do not share nonce data from other suites.
- Define canonical bytes in the manifest with explicit encoding; compare full-string hex to check LF and no trailing LF.
- Maintain at least two **independent implementations**, e.g., a Java signer and a Node/Python signer, or a client SDK and a verifier service that share no canonicalization code.

If only one codebase exists, you can still write a **small reference implementation in tests** based on the specification and reviewed golden bytes, then test the production implementation against it. However, "two Java classes calling the same shared method" does not provide independence.

## 8. Java: exact canonical request representation

The helper example below **serves only to illustrate the V1 contract**, written with a fixed field list and order. Values are assumed to have already passed grammar checks before reaching this point. For a production application, duplicate header checks and raw URI extraction must occur in the appropriate HTTP parser/verifier layer; you cannot simply trust input strings in a record.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record ContractRequest(
    String method,
    String publicTarget,
    String authority,
    String contentType,
    String clientId,
    String keyId,
    String timestamp,
    String nonce,
    byte[] body) {}

final class ReferenceContractV1 {
    private ReferenceContractV1() {}

    static byte[] canonicalBytes(ContractRequest r)
            throws GeneralSecurityException {

        String bodyHex = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(r.body()));

        String canonical = String.join("\n",
            "HMAC-V1",
            r.method(),
            r.publicTarget(),
            "authority:" + r.authority(),
            "content-type:" + r.contentType(),
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            "body-sha256:" + bodyHex
        );
        // String.join does not append LF after the last line.
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] sign(byte[] testKey, ContractRequest request)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testKey, "HmacSHA256"));
        return mac.doFinal(canonicalBytes(request));
    }
}
```

This snippet assumes `method`, `publicTarget`, `authority`, and headers already satisfy the grammar: if strings containing CR/LF, disallowed Unicode, or duplicate headers are passed directly into the record, it will not reject them on its own. **Do not** use this reference helper in place of server input validation.

### 8.1. Testing canonical byte fixtures without deriving expected from actual

A Java test should verify each component:

```java
@Test
void canonicalContractHasExactlySpecifiedLineBreaks()
        throws Exception {

    byte[] empty = new byte[0];
    ContractRequest r = new ContractRequest(
        "POST",
        "/api/v1/orders?source=partner",
        "api.example.test",
        "application/json",
        "partner-a",
        "key-a-2026-11",
        "2026-11-28T03:00:00Z",
        "8f247364-7d4b-479e-8c36-b640f1ad39a0",
        empty);

    byte[] actual = ReferenceContractV1.canonicalBytes(r);
    String text = new String(actual, StandardCharsets.UTF_8);

    assertEquals(10, text.split("\n", -1).length);
    assertTrue(text.startsWith("HMAC-V1\nPOST\n"));
    assertTrue(text.endsWith(
        "body-sha256:" +
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    ));
    assertFalse(text.endsWith("\n"));
}
```

These assertions check **specific properties** (10 lines, no trailing LF, empty body hash) but do not replace comparing the **entire `canonicalHex` and `signatureBase64`** against a reviewed golden manifest. Add `assertArrayEquals(expectedCanonicalBytes, actual)` and `assertEquals(expectedTagBase64, ...)` once the independent vector is finalized.

### 8.2. Verifying the primitive with an independent cryptographic vector

To determine whether an issue lies in the HMAC primitive or in the canonicalizer, use a standard independently verified HMAC-SHA256 vector. For example, the well-known HMAC-SHA256 vector with a **20-byte `0x0b`** key, ASCII message `Hi There`, and expected tag:

```text
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
```

The two lines are only for display wrapping; concatenate them into a continuous **64-hex-character** string. Test:

```java
@Test
void hmacSha256PrimitiveMatchesKnownVector()
        throws Exception {

    byte[] key = new byte[20];
    Arrays.fill(key, (byte) 0x0b);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(key, "HmacSHA256"));
    byte[] tag = mac.doFinal(
        "Hi There".getBytes(StandardCharsets.US_ASCII));

    assertEquals(
        "b0344c61d8db38535ca8afceaf0bf12b"
      + "881dc200c9833da726e9376c2e32cff7",
        HexFormat.of().formatHex(tag));
}
```

This tests the **HMAC-SHA256 primitive**, not an `HMAC-V1` golden vector. This test can pass even if both client and server canonicalization are completely broken. Combining both kinds of vectors is what makes the suite effective.

## 9. Java: testing an independent signer against a Spring Security verifier

In a Spring Security application, treat the verifier as a **black box** at the integration layer. The test client constructs real HTTP requests using the signer fixture; the verifier must pass through the security filter and return results according to the contract.

### 9.1. A MockMvc scenario

Suppose a test endpoint `POST /api/v1/orders?source=partner` uses HMAC-V1, returning HTTP `201` when authenticated and authorized with `orders:write`. The Spring Boot test must load the real `SecurityFilterChain`, credential repository fixture, and an isolated replay store; otherwise, `MockMvc` returning 201 does not prove HMAC was checked.

```java
@SpringBootTest
@AutoConfigureMockMvc
class HmacContractMvcTest {

    @Autowired MockMvc mvc;

    // Synthetic key for test environment only.
    private final byte[] testKey =
        "TEST_ONLY_SHARED_SECRET_NOT_FOR_PRODUCTION"
            .getBytes(StandardCharsets.UTF_8);

    @Test
    void validSignatureReachesController() throws Exception {
        byte[] body =
            "{\"sku\":\"P100\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        ContractRequest req = new ContractRequest(
            "POST",
            "/api/v1/orders?source=partner",
            "api.example.test",
            "application/json",
            "partner-a",
            "key-a-2026-11",
            "2026-11-28T03:00:00Z",
            UUID.randomUUID().toString(),
            body);

        String signature = Base64.getEncoder().encodeToString(
            ReferenceContractV1.sign(testKey, req));

        mvc.perform(post("/api/v1/orders?source=partner")
                .header("Host", "api.example.test")
                .header("X-Hmac-Version", "HMAC-V1")
                .header("X-Client-Id", req.clientId())
                .header("X-Key-Id", req.keyId())
                .header("X-Timestamp", req.timestamp())
                .header("X-Nonce", req.nonce())
                .header("X-Signature", signature)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated());
    }
}
```

**Mandatory fixture condition:** the backend must use a fixed test `Clock` near `2026-11-28T03:00:00Z`; if run on a different real date, the timestamp will be expired and the test must return 401. A reliable test injects the clock into both fixture and verifier, or derives the fixture timestamp from a suite-managed test clock. The request must carry the contract-compliant public authority, the route must exist, and the credential fixture must hold `orders:write`.

This snippet omits full imports/JUnit setup to focus on the **contract boundary**; `ReferenceContractV1` here is an illustrative test reference implementation, not a production verifier. In the full test suite, in addition to sending a successful request, compare the test signer's signature against an **independently computed** golden tag.

### 9.2. WebFlux with WebTestClient

For Spring WebFlux, use `WebTestClient` with an application context containing the `SecurityWebFilterChain` or `bindToServer()` against a real server:

```java
WebTestClient.ResponseSpec result = webTestClient.post()
    .uri(URI.create("/api/v1/orders?source=partner"))
    .header("Host", "api.example.test")
    .header("X-Hmac-Version", "HMAC-V1")
    .header("X-Client-Id", request.clientId())
    .header("X-Key-Id", request.keyId())
    .header("X-Timestamp", request.timestamp())
    .header("X-Nonce", request.nonce())
    .header("X-Signature", signatureBase64)
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(request.body()) // exact bytes used by signer
    .exchange();

result.expectStatus().isCreated();
```

`request` and `signatureBase64` are prepared by the same client-side fixture per the contract. With a reactive body, the HMAC filter must not consume `Flux<DataBuffer>` and leave the handler with an empty body; a bounded body decorator/cache with proper pooled buffer management is required. Tests must assert both that the MAC is accepted and that the handler receives the exact payload.

**Do not use `mockUser`/`mockAuthentication` in tests intended to prove signature verification**: those helpers can bypass HMAC verification. They are useful for separate authorization unit tests, not for proving the public API enforces valid signatures.

### 9.3. Mutation tests are more valuable than checking 401 alone

A signature rejection test should observe:

- The base HMAC inputs were already confirmed valid in **a separate request with a fresh nonce**.
- The mutation modifies only **one signed field**.
- The route/method is valid so the request actually reaches the verifier; if the server returns 404/405 before the HMAC step, the test does not prove an invalid signature was detected.
- The response matches the contract's authentication failure.
- The business handler or service **is not invoked**; database/side effects remain unchanged.
- If internal metrics are used, the failure is classified as `SIGNATURE_INVALID` when MAC comparison actually runs, not conflated with `KEY_NOT_ACCEPTED` or `NONCE_REPLAY`.

If a new valid tag is generated for the modified body, the new request may succeed and it is **not a tamper test**. To test body integrity, sign body A and send body B **while keeping the original tag**.

## 10. Timestamp, nonce, and anti-replay belong to the signature contract

A valid MAC alone is not enough to establish `Authentication`. The contract must also define freshness and nonce semantics, because an attacker possessing a signed request can replay it verbatim within the valid time window.

V1 example:

- `X-Timestamp` is whole-second UTC, signed; the verifier accepts `[now - 300s, now + 30s]`, **inclusive at both boundaries**, per server `Clock`.
- `X-Nonce` is signed and sufficiently random/unique within the client + key scope; the server accepts only previously unrecorded nonces.
- The nonce store is shared across all verifier nodes, performing an **atomic insert-if-absent** operation with a TTL covering the freshness window and clock margin.
- Reserve the nonce **only after** the MAC, key state, and freshness are valid. If the store is unavailable, **fail closed** per error semantics.
- A validly signed but replayed request must be rejected, even when the two requests arrive over different TLS sessions.

Example logic flow:

```mermaid
sequenceDiagram
    autonumber
    participant C as Signed client
    participant V as HMAC verifier
    participant K as Scoped key store
    participant N as Shared replay store
    participant A as Authorization/Handler

    C->>V: Signed request + timestamp + nonce
    V->>V: Validate format/limits + freshness
    V->>K: Lookup key in client/tenant scope
    K-->>V: Active / verify-only credential
    V->>V: Canonical bytes + HMAC compare
    alt Invalid format/key/MAC/time
        V-->>C: 401 authentication failure
    else Signature and freshness valid
        V->>N: Atomic insert-if-absent(nonce, TTL)
        alt Nonce already used
            N-->>V: Duplicate
            V-->>C: 401 replay
        else Store unavailable
            N-->>V: Infrastructure error
            V-->>C: Fail closed (e.g., 503)
        else Nonce reserved
            N-->>V: New
            V->>A: Authenticated principal + authorities
            A-->>C: 2xx or 403 by authorization
        end
    end
```

### 10.1. Testing time and format

Use `Clock.fixed(...)` to test:

| Case | With `now = 03:00:00Z` | Freshness outcome |
| --- | --- | --- |
| `02:54:59Z` | 301 seconds ago | EXPIRED |
| `02:55:00Z` | Exact boundary 300 seconds ago | VALID |
| `03:00:00Z` | Present | VALID |
| `03:00:30Z` | Exact boundary 30 seconds ahead | VALID |
| `03:00:31Z` | 31 seconds in the future | TOO_FAR_IN_FUTURE |
| `03:00:00.000Z` | Fractional seconds outside V1 grammar | MALFORMED |
| `10:00:00+07:00` | Same instant but non-contract representation | MALFORMED |

Expired/future tests must **sign the expired/future value itself** to isolate freshness. If you merely change the timestamp after signing, the HMAC becomes invalid and cannot confirm that the timestamp policy works.

### 10.2. Concurrent replay across multiple nodes

Sending two requests with the same MAC, timestamp, and nonce sequentially verifies "seen before", but does **not** test atomicity when two verifiers process them simultaneously. Contract tests need a concurrent scenario across multiple backends sharing a replay store:

1. Construct a signed request with a fixed nonce in the test environment.
2. Dispatch two copies to two nodes nearly simultaneously, ensuring both reach the verification point.
3. Assert **at most one** request is marked authenticated and produces business side effects.
4. Inject timeouts/Redis failover in a dedicated scenario to prove fail-closed behavior.
5. Evaluate TTL when timestamps can be slightly in the future, ensuring nonces are not evicted while the request is still valid.

A nonce **is not an idempotency key**: two requests with different nonces and valid signatures can still trigger two transactions. APIs with side effects must design independent business idempotency.

## 11. Error semantics: testing both status and failure source

A signature contract should define public responses while also classifying testable internal causes:

| Cause | Authentication / authorization | Suggested HTTP |
| --- | --- | --- |
| Missing/malformed HMAC header, unsupported version, bad tag | Authentication did not succeed | 401 in the illustrative custom HMAC scheme. |
| MAC mismatch when key exists and tag matches grammar | Authentication failed | 401 Unauthorized. |
| Timestamp outside window or nonce replay | Authentication failed | 401 Unauthorized. |
| Unknown/revoked key, key from wrong client/tenant | Authentication failed | 401 Unauthorized. |
| Valid HMAC but missing authority | Authentication succeeded, **authorization** failed | 403 Forbidden. |
| Body exceeds limit | Request limit | 413 Content Too Large. |
| Replay store unavailable | Anti-replay infrastructure failure | Fail closed; e.g., 503 Service Unavailable. |
| Invalid JSON body with valid MAC | Codec/validation after authentication | 400 Bad Request per API. |

A system may choose 400 for certain request-format errors. The key is that **the contract chooses consistently and tests it**, rather than treating every error as a signature mismatch. Returning a generic message for credential errors helps avoid leaking key/client ID existence, while internal telemetry still distinguishes `MISSING_SIGNATURE`, `SIGNATURE_INVALID`, `TIMESTAMP_EXPIRED`, `NONCE_REPLAY`, and `STORE_UNAVAILABLE`.

When returning HTTP `401`, adhere to HTTP authentication semantics and include a `WWW-Authenticate` challenge header where applicable; a custom scheme using `X-*` headers must clearly document its challenge mechanism rather than claiming an undefined standard scheme.

## 12. Contract testing across TLS termination, gateways, and proxies

A unit test on a canonicalizer or `MockMvc` does not reproduce all HTTP stack transformations. HMAC operates on bytes and routing semantics that a **gateway can alter**.

| Gateway/proxy case | Observable change | Must assert |
| --- | --- | --- |
| Strip path prefix | `/public/api` → `/api` | Verify point receives the contract-defined public target or gateway verifies before rewrite. |
| Query order/encoding | `a=1&b=2` → `b=2&a=1`; `+` ↔ `%20` | Signature outcome consistent with raw-target policy; no silent normalization. |
| HTTP/2 → HTTP/1.1 | `:authority` becomes `Host` | Consistent canonical public authority; do not trust forged client values. |
| TLS termination then upstream HTTP/HTTPS | Backend sees internal scheme/host | Do not mistakenly sign internal authority/scheme instead of public contract. |
| Duplicate signed headers | Proxy merges/picks different value than server | Reject ambiguity; disallow signing confusion. |
| Body encoding | Gzip/decompress, JSON format, charset | V1 identity-only or explicit policy; hash exact signed body bytes. |
| Chunked/Content-Length | Transfer framing changes | Do not sign framing unless specified; hash entity bytes. |
| Retry after upstream timeout | Same signed request sent twice | Anti-replay/idempotency enforced; no duplicate side effects. |
| Forged `Forwarded`/`X-Original-URI` | Client injects original metadata | Gateway strips/overwrites; backend trusts only authenticated proxy. |
| Direct-backend access | Bypass public gateway | Authentication cannot be bypassed via client-supplied headers. |

### 12.1. Structuring the test suite

Organize the contract into three levels:

1. **Pure byte/vector tests**: JUnit/reference client, no HTTP server needed; catch formatting/encoding/canonicalization regressions quickly.
2. **Spring integration**: `MockMvc` or `WebTestClient` with security chain, credential fixture, body reader, and nonce store; catch filter ordering, handler bypass, and body consumption bugs.
3. **Real HTTP gateway tests**: send requests through TLS host, ingress, reverse proxy, multiple backend nodes, and replay store; catch path rewrites, forwarded-header confusion, body transforms, and mTLS/trust boundary bugs.

When the backend verifies after a rewrite, tests must explicitly specify how the **public target** per the contract is preserved. Never take `X-Original-URI` from an arbitrary client as a trusted canonical source. An architecture may move verification to the gateway to operate on the un-rewritten request, yet the backend must still authenticate the gateway's identity and assertion authority.

## 13. Compatibility, versioning, and contract releases

A signature contract is part of the **client–server protocol**. Changing a single byte in canonicalization can cause all existing clients to receive 401, even if the JSON API schema has not changed.

### 13.1. Classifying changes

| Change | Impact | Release path |
| --- | --- | --- |
| Add required signed header or reorder canonical lines | Existing clients' MACs will differ. | New version or migration plan with explicit parallel testing. |
| Switch from raw target to normalized target | Changes signature input; risks proxy disagreement. | New version, new golden vectors, and new gateway tests. |
| Change timestamp format or nonce grammar | Existing clients may be rejected before MAC. | Requires contract/version and transition period. |
| Change Base64 signature to hex | Incompatible wire format. | New version or explicitly designed negotiation. |
| Rotate shared secret, change key ID | Does not necessarily change canonical protocol. | Credential lifecycle: active/verify-only/revoke per key scope. |
| Code optimization where **canonical bytes are unchanged** | No contract change. | Regression/golden vectors must continue to PASS. |
| Widen/narrow timestamp window | Changes security/freshness semantics. | Review threat model, replay TTL, client clocks, and rollout. |
| Move verification from backend to gateway | Changes trust boundary and public URI source. | Integration + security architecture review, staged rollout. |

**Never alter the signature contract silently** via a refactor such as `URI.normalize()`, `ObjectMapper` config changes, framework upgrades, or "sorting query params for easier caching". Such changes can break compatibility or inadvertently open request confusion vulnerabilities.

### 13.2. Contract CI gate

A sample release pipeline:

```mermaid
flowchart LR
    A["Proposed change"] --> B["Update versioned spec"]
    B --> C["Independent golden vectors"]
    C --> D["Client SDK contract tests"]
    D --> E["Verifier contract tests"]
    E --> F["Spring full-chain integration"]
    F --> G["TLS gateway tests"]
    G --> H{"Compatibility PASS?"}
    H -->|No| I["Block release / revise"]
    H -->|Yes| J["Staged rollout + observability"]
```

For multiple clients, **consumer-driven contract testing** can be used: each client/SDK runs test vectors and declares expected behavior published by the provider; the provider runs those same vectors and corresponding failure expectations. Still, each client "claiming I sign correctly" is insufficient: reviewed golden bytes/tags verified by an independent implementation are mandatory.

During a V1-to-V2 migration, the server may concurrently support **allowlisted versions** for a defined window, yet each request must be processed using the **single** contract selected by the valid declared version. Never try falling back through all formats until a signature happens to match. Track V1/V2 usage with metrics carrying **bounded version labels**, without logging secrets, full signatures, nonces, or raw bodies.

## 14. Failure modes contract testing must catch

### 14.1. Sharing the same bug between signer and verifier

For example, both test client and server call `CanonicalRequest.toString()` containing an off-spec trailing LF. Tests send valid requests and the server returns 200, yet **third-party clients** signing strictly per spec cannot interoperate.

**Fix:** golden vectors with independently reviewed canonical bytes/tags; cross-language implementations; per-field mutation tests.

### 14.2. "Fixing" signature failures by dropping signed fields

Gateway path rewrites break HMAC, so the team decides to **remove the URI from the canonical string**. The 401 rate drops, but requests can now be retargeted while keeping a valid HMAC.

**Fix:** fix the trust boundary, verification point, or canonical URI rule. Any change to signed fields requires a threat model, new version, and regression tests.

### 14.3. Testing only JSON semantic equality

Two clients send JSON objects whose serializers output different field orders. If the signer computes the body SHA over an object serialized one way while the HTTP client sends another, the tag mismatches.

**Fix:** sign the **final `byte[]` payload**; transmit those exact bytes via the HTTP client, and deserialize only after authentication succeeds.

### 14.4. Timestamp tests that are actually signature tests

A test signs a current timestamp and swaps it for an old timestamp **while keeping the old MAC**. The API returns 401; the test concludes expiration works, even though the verifier may not check timestamps at all.

**Fix:** have the signer genuinely sign an expired timestamp; inject `Clock.fixed` in the verifier; test boundaries.

### 14.5. Replay tests that are only sequential or use per-node stores

A test resends a nonce sequentially against one node and gets 401, yet two nodes using separate local sets can **both accept** the same signed request.

**Fix:** atomic insert-if-absent on a shared store, multi-instance concurrency tests, and side-effect assertions.

### 14.6. Proxy/header handling leading to request-target confusion

Client signs `/public/api/orders`; gateway rewrites it to `/api/orders`; backend uses a client-supplied `X-Original-URI` to reconstruct the public path. An attacker can exploit untrusted inputs to make verifier and handler observe two different targets.

**Fix:** authenticate metadata sources, strip/overwrite at the gateway, bind routing, and sign the effective URI.

## 15. Signature contract acceptance checklist

- [ ] The contract specifies algorithm name/version, secret representation, tag Base64/hex format, and tag length.
- [ ] Signed data includes the exact method, public URI/query, authority, headers, and body digest selected by the threat model.
- [ ] Grammars exist for single/duplicate headers, OWS/CRLF, URI percent-encoding, query ordering, empty values, and empty/UTF-8/Content-Encoding bodies.
- [ ] Canonical byte format specifies exact LF/CRLF, line ordering, lowercase header names, and trailing newline behavior.
- [ ] Client/SDK signs the **actual payload bytes sent**, rather than signing a DTO and re-serializing differently.
- [ ] Timestamp, nonce, key ID, client ID, and protocol version are MAC-protected per contract.
- [ ] Credential lookup binds client/tenant; revoked keys are rejected; key rotation has clear grace periods.
- [ ] Nonce store is shared/atomic with TTL matching the timestamp window and fails closed on dependency errors.
- [ ] Authentication failure (401) is separated from authorization failure (403); codec errors/body limits and store outages have clear semantics.
- [ ] **Independent** golden vectors exist with reviewed canonical bytes, body SHA, and expected HMAC; no placeholders in CI.
- [ ] Tests cover body tampering, signed URI/header mutations, malformed/duplicate headers, empty bodies, and Unicode.
- [ ] Tests cover genuinely signed expired/future timestamps, sequential and concurrent nonce replay, cross-tenant keys, and key rotation.
- [ ] Spring MVC/WebFlux integration tests traverse the real security chain and assert handlers do not run on invalid signatures.
- [ ] Proxy/gateway integration verifies TLS termination, path rewrites, query encoding, authority/Forwarded headers, body transforms, and direct-backend bypasses.
- [ ] CI prevents unversioned/unreviewed canonical contract changes; version-labeled metrics track migration.
- [ ] Logs and test artifacts contain no production shared secrets, full signatures, sensitive canonical requests, or real bodies.

## 16. Self-assessment questions

1. Why can two parties both using HMAC-SHA256 still produce different signatures?
2. Which bytes in the canonical request must the contract specify beyond the list of signed fields?
3. Why may `/orders?a=1&b=2` and `/orders?b=2&a=1` not be equivalent under V1 raw-target?
4. Is the hash of an empty body the same as the hash of `{}`?
5. How does JSON with the same data but differing whitespace or field order affect `body-sha256`?
6. Why should `Map<String,String>` not be used to canonicalize queries with duplicate keys under a raw-target contract?
7. In HTTP/2, how must canonical authority align with `:authority` and reverse proxies?
8. Under what circumstances is `X-Forwarded-Host` untrusted and able to cause request confusion?
9. If test signer and verifier call the same buggy canonicalizer, why can the test suite produce a "false green"?
10. What data must a golden vector contain for **byte-level** comparison?
11. Is testing the HMAC primitive with the message `Hi There` sufficient to verify `HMAC-V1`?
12. To test an expired timestamp, why must the request be re-signed over the old timestamp itself?
13. How should two requests with the same nonce arriving at two nodes simultaneously be tested?
14. Why must an HMAC key in the `REVOKED` state fail authentication even when the MAC computes validly?
15. How do key rotation and signature contract versioning differ?
16. Does a valid signature where the principal lacks authority return 401 or 403?
17. When a gateway rewrites a URI containing signed components, should you adjust the verification point or silently drop the URI from the MAC?
18. Why must tamper tests verify that handlers did not run and the database remained unchanged?
19. Which contract tests and release gates must a PR pass if it switches to normalized queries or adds a trailing LF to the canonical string?
20. During a V1 → V2 migration, why should the verifier not try every algorithm/canonicalization sequentially until a tag matches?

**Remember:** A **signature contract** is a **byte-level and security-behavior agreement** between all participants in HTTP request HMAC authentication. It specifies exact canonical requests, tag encoding, key/version rules, timestamps/nonces, verification points, and error semantics. Strong testing relies on **independent golden vectors**, negative/mutation tests, full Spring Security integration, and HTTP gateway tests; a single 200 response from two components sharing signing code is not enough to prove interoperability. Preserving the contract or versioning changes, enforcing atomic anti-replay, and separating authorization ensure the system is both interoperable and secure.
