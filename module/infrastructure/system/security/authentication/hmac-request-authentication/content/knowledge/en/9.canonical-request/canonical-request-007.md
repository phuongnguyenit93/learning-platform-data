# Canonical Body

## 1. What Problem Does Canonical Body Solve?

In HTTP request authentication using **HMAC with a shared secret**, the client signs a **canonical request** and the server reconstructs that exact same representation to verify it. The canonical request can include the HTTP method, URI, selected headers, and the body or a hash of the body. Because HMAC operates on **bytes**, differing by even a single byte between sender and verifier invalidates the signature.

**Canonical body** refers to how the signing contract defines **which body bytes are protected and how they enter the signing input**. The name can be misleading: not every system needs to convert JSON into a new "canonical" representation. Many protocols choose to sign **the hash of the raw body bytes**. Under that approach, the canonical body is simply the payload byte sequence defined at an agreed boundary, and the value placed in the canonical request is that byte sequence's hash.

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, learners build HTTP request authentication using HMAC with a shared secret, binding method, URI, headers, or body per signing contract; then verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and separating authentication from authorization. The **Canonical body** lesson in the **Canonical request** chapter focuses on identifying and preserving the **signed HTTP body content**, without conflating application objects with the bytes actually sent over the wire.

Consider a payment request:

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

The timestamp, nonce, and key here are for **test vectors only**; never copy these static values into a real application. If an attacker changes `amount` from `250000` to `2500000` after the request is signed, HMAC detects the modification only if the body is covered by the signing contract or an equivalent integrity mechanism.

## 2. Distinguishing HTTP Body, Application Object, and Canonical Body

There are at least three views of a request body:

| Perspective | Example | Can it change across software layers? |
| --- | --- | --- |
| **Business object** | `Payment(orderId="O-42", amount=250000)` | Yes; one object can serialize in many ways |
| **Body bytes** | UTF-8 bytes of `{"amount":250000,...}` | Yes if middleware re-serializes, compresses/decompresses, or changes charset |
| **Signed representation of body** | `hex(SHA-256(bodyBytes))` | Changes whenever `bodyBytes` changes |

These two JSON payloads are typically parsed into objects with identical values:

```json
{"amount":250000,"currency":"VND"}
```

```json
{
  "currency": "VND",
  "amount": 250000
}
```

Yet they are **two distinct byte sequences** because property order and whitespace differ. Under **raw body byte hashing**, their digests and HMACs differ. This behavior is **expected**, not a SHA-256 bug.

Subtler mutations also change the bytes:

- One string uses literal Unicode characters while another uses JSON `\uXXXX` escapes.
- A number is formatted as `1`, `1.0`, or `1e0`, even though some parsers consider them equal values.
- The payload has or lacks a trailing newline; `LF` differs from `CRLF`.
- A serializer changes property order, slash escaping, or spaces after commas.
- One side uses UTF-8 while the other transcodes to UTF-16 or another charset.
- A truly empty body has **0 bytes**; it differs from the two bytes `{}`, the four bytes `null`, or a single newline byte.

**Core principle:** always define explicitly **which bytes are signed**, at **which observation point** in the HTTP pipeline, and whether any transformations are permitted before verification.

## 3. Three Common Strategies for Including the Body in a Signature

| Strategy | Representation in canonical request | Advantages | Risks and conditions |
| --- | --- | --- | --- |
| **Sign raw body bytes directly** | HMAC consumes body bytes inside the signed message | Protects exact bytes without a separate hash | Large/streaming bodies must preserve order and delimiters |
| **Sign hash of body bytes** | One line `hex(SHA-256(bodyBytes))` | Compact, fixed-size canonical request; easy test vectors | Must align SHA-256 input bytes, hex format, and empty body rules |
| **Canonicalize data structure then sign** | `hash(canonicalJson(value))` or canonical JSON bytes | Different serializers can produce one unified representation | Requires a strict canonicalization spec, aligned parser/schema, and rigorous number, Unicode, and duplicate-key rules |

These strategies are **not mutually compatible**. If the client computes `SHA-256(rawBody)` while the server parses JSON and re-serializes before hashing, the two parties are enforcing **two different contracts**.

In many Java server-to-server APIs, the easiest-to-control choice is **SHA-256 over raw body bytes**, placing the 64-character lowercase hex string in the canonical request. This lesson uses that choice for illustration. The final HMAC-SHA-256 signature is still computed over the **entire canonical request**, not only the body hash.

### 3.1. A Body Hash Does Not Replace HMAC

SHA-256 **uses no secret**. Anyone who receives the body can recompute SHA-256. Therefore:

```text
bodyHash = SHA-256(bodyBytes)             // Does not authenticate sender
canonicalRequest = method + URI + ... + bodyHash
signature = HMAC-SHA256(secret, canonicalRequest)
```

Hashing lets HMAC bind the body without embedding the entire body in the canonical string. It is the **HMAC over the canonical request**, paired with key policy, that provides secret-keyed integrity verification.

If the server receives a client-sent header such as `X-Body-SHA256`, **never trust that value blindly**. The server must recompute SHA-256 from the actually received body and compare against the declared header (if the contract uses such a header); when building the canonical request, always use the **server-computed hash**.

## 4. Defining Clear Body Byte Boundaries

In HTTP, software observes the body at multiple layers:

```text
Sender application
    |
    | Serialize JSON → application byte[]
    v
HTTP client / interceptor
    |
    | May add Content-Encoding: gzip
    v
HTTP transport (TLS, HTTP/1.1 or HTTP/2 framing)
    |
    v
Reverse proxy / gateway
    |
    | May strip framing, decompress, transcode, modify payload
    v
HTTP server / framework
    |
    | Body byte sequence exposed to verifier
    v
JSON parser and business logic
```

**Transfer framing** and **content coding** are distinct concepts:

- In HTTP/1.1, `Transfer-Encoding: chunked` splits a payload into chunks during transport. Chunk markers and chunk sizes **are not part of application body bytes**. Normally, the HTTP stack strips framing before the application reads the body.
- `Content-Encoding: gzip` represents **compressed content**; if one party hashes compressed bytes while the other hashes decompressed bytes, signatures diverge. Saying "sign the body" without specifying before/after content decoding is insufficient.
- `Content-Type` and `charset` affect how **bytes are interpreted as data**, without changing bytes by themselves. However, middleware may decode and re-encode, producing new bytes.

Therefore, the **illustrative contract** in this lesson adopts a simple policy:

1. Accept only UTF-8 JSON bodies sent **without content coding**. `Content-Encoding` must be **absent**; if present, the verifier rejects rather than decompressing and attempting verification.
2. `bodyBytes` are the HTTP message content bytes **after transport framing is stripped**, yet **before the application parses, changes charset, or deserializes/serializes JSON**.
3. The sender transmits the exact `bodyBytes` that were hashed; gateways must not alter the body before the verification point.
4. `Content-Type` is fixed to `application/json` and bound into the canonical request. If the system must allow `charset` parameters, define explicit normalization in a new contract.
5. Enforce body size limits **before reading/buffering** large payloads.

This policy is **one specific design choice**, not a universal rule for all HMAC systems. If compression, multipart, streaming uploads, or canonical JSON are required, publish and test a more specific contract.

## 5. `HMAC-SHA256-V1` Signing Contract with Body Hash

To provide a verifiable example, define the learning contract:

| Property | Exact rule |
| --- | --- |
| MAC algorithm | `HmacSHA256`, full 32-byte tag |
| Secret | High-entropy random key provisioned per client, looked up by `clientId` and `keyId` |
| Method | Uppercase `POST` |
| Public path | `/v1/payments` (agreed raw path) |
| Raw query | `merchantId=m-42` (excluding `?`) |
| Content-Type | Exact `application/json` |
| Content-Encoding | Must not be present |
| Body | Exact UTF-8 bytes, never parsed and re-serialized |
| Body digest | `SHA-256(bodyBytes)` as **64 lowercase hex characters** |
| Timestamp | Unix seconds, signed and checked within time window |
| Nonce | Fresh random string per signing, signed and stored against replay |
| Canonical encoding | 10 UTF-8 lines joined by **LF**, no trailing LF |
| Signature output | Standard padded Base64 of the full HMAC-SHA-256 tag |

Using the exact **51-byte** body (with no trailing newline):

```json
{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The hash of these 51 bytes is:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

Corresponding canonical request:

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

These are **ten lines**, separated by **9 LF bytes**, with no LF after the digest. To construct a concrete test vector, use a **test-only** secret of exactly 32 ASCII characters:

```text
0123456789abcdef0123456789abcdef
```

Expected Base64 signature:

```text
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=
```

**Test vector warning:** the all-`A` nonce, fixed timestamp, and public secret are strictly for interoperability testing. They are unsuitable for production requests. Real implementations must generate fresh CSPRNG nonces, use the current time, and store secrets in a key management system.

This contract fixes path/query to focus on the body. When generalizing to arbitrary URIs, both parties must specify percent-encoding, query key/value ordering, duplicate parameters, and `/` handling; **never** assume `URI.getPath()`, `URI.getRawPath()`, and the gateway return identical bytes.

## 6. Java 17+: Hashing the Body and Signing the Canonical Request

The JDK provides `MessageDigest` for SHA-256, `javax.crypto.Mac` for HMAC, and `HttpRequest.BodyPublishers.ofByteArray` to send the exact signed byte array.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CanonicalBodySigning {
    private CanonicalBodySigning() {}

    public static String sha256Hex(byte[] bodyBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(bodyBytes, "bodyBytes");
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(bodyBytes);
        return HexFormat.of().formatHex(digest);
    }

    public static String canonicalRequest(
            byte[] bodyBytes, String clientId, String keyId,
            String timestampSeconds, String nonce)
            throws GeneralSecurityException {
        // Other HTTP parts are fixed under test contract V1.
        // Production code needs appropriate parsers/validators per field.
        String hash = sha256Hex(bodyBytes);

        return String.join("\n",
                "HMAC-SHA256-V1",
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "content-type:application/json",
                "x-client-id:" + clientId,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestampSeconds,
                "x-nonce:" + nonce,
                hash);
    }

    public static byte[] mac(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Secret cannot be empty");
        }

        // Mac is stateful: create a new instance per computation.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    public static String signBase64(
            byte[] secret, String canonical)
            throws GeneralSecurityException {
        byte[] signature = mac(
                secret, canonical.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(signature);
    }
}
```

Example using the body from **a single serialization pass**, never signing one copy while sending another:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.security.SecureRandom;
import java.util.Base64;

byte[] bodyBytes = (
        "{\"orderId\":\"O-42\",\"amount\":250000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

// In production: secretBytes comes from the secret manager and keyId
// must correspond to the active secret version.
String timestamp = Long.toString(Instant.now().getEpochSecond());

byte[] nonceBytes = new byte[16];
new SecureRandom().nextBytes(nonceBytes);
String nonce = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(nonceBytes);

String canonical = CanonicalBodySigning.canonicalRequest(
        bodyBytes, "client-42", "key-demo-01", timestamp, nonce);
String signature = CanonicalBodySigning.signBase64(
        secretBytes, canonical);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test/v1/payments?merchantId=m-42"))
        .header("Content-Type", "application/json")
        .header("X-Client-Id", "client-42")
        .header("X-Key-Id", "key-demo-01")
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .POST(HttpRequest.BodyPublishers.ofByteArray(bodyBytes))
        .build();
```

`secretBytes` is supplied by the key management layer; never hard-code real secrets in examples. `key-demo-01` is an illustrative key name only: real environments must keep key ID and secret **on the exact matching version**.

Note: hardcoding path/query in `canonicalRequest` fits only the sample endpoint. If reusing for other URIs, implement the **full canonical URI contract** and validate that inputs contain no newlines or invalid fields. This example illustrates **canonical body and data flow**, not a complete general-purpose HMAC SDK.

### 6.1. Verifying the Test Vector in Java

```java
import java.nio.charset.StandardCharsets;

byte[] sampleBody = (
        "{\"orderId\":\"O-42\",\"amount\":250000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

String digest = CanonicalBodySigning.sha256Hex(sampleBody);
if (!digest.equals(
        "ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9")) {
    throw new AssertionError("Unexpected body hash");
}

String canonical = CanonicalBodySigning.canonicalRequest(
        sampleBody, "client-42", "key-demo-01",
        "1795856400", "AAAAAAAAAAAAAAAAAAAAAA");

byte[] testSecret = (
        "0123456789abcdef0123456789abcdef"
).getBytes(StandardCharsets.US_ASCII);

String actual = CanonicalBodySigning.signBase64(testSecret, canonical);
if (!actual.equals(
        "GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=")) {
    throw new AssertionError("Unexpected HMAC signature");
}
```

The test vector verifies body hash, 10-line ordering, LF separators, and signature encoding together. **Never** use the test secret or fixed nonce in real integrations; replace them with a random secret and a fresh nonce per request.

## 7. How Does the Server Verify the Canonical Body?

On the verifier side, the hash must be computed from the **body bytes actually received** at the contract-defined observation point. Never accept a signature, read a client-declared body hash, and verify HMAC while ignoring the actual body.

Logical flow:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Enforce body and header size limits]
    B --> C{Content-Encoding absent and Content-Type exact?}
    C -- No --> X[Reject]
    C -- Yes --> D[Read body bytes at verification boundary]
    D --> E[Compute SHA-256 of body bytes]
    E --> F[Build canonical request with method, URI, headers, timestamp, nonce, hash]
    F --> G[Lookup secret by client ID / key ID]
    G --> H[Compute HMAC and compare tag]
    H --> I{Signature valid?}
    I -- No --> X
    I -- Yes --> J[Atomically record nonce against replay]
    J --> K{Nonce fresh?}
    K -- No or store error --> X
    K -- Yes --> L[Authorize and execute business logic]
```

**The exact check order may vary for performance**, provided no business logic runs and no nonce is accepted before signature verification passes. Timestamps should be checked before expensive HMAC calculations; before authentication, key ID is merely a lookup hint, not an authenticated principal.

### 7.1. Verifying the Signature Is Not Parsing JSON

After verifying the signature, the server **must still validate the JSON**. Different checks answer different questions:

- **HMAC / body hash:** Were the signed bytes modified, and does the sender know the secret?
- **JSON parsing and schema validation:** Is the body syntactically valid with valid types, `amount > 0`, valid currency, valid business IDs?
- **Authorization:** Is the authenticated client permitted to create payments for that `merchantId`?
- **Idempotency:** Was one business intent executed twice due to a retry with a different nonce?

A request with an intact body and valid signature **can still** contain unauthorized business data.

### 7.2. Never Parse and Re-Serialize JSON to Verify Raw-Body HMAC

This is a common flawed design:

```java
// WRONG for a SHA-256(raw body bytes) contract:
PaymentDto payment = objectMapper.readValue(
        requestBodyBytes, PaymentDto.class);
byte[] normalized = objectMapper.writeValueAsBytes(payment);
byte[] hash = MessageDigest.getInstance("SHA-256").digest(normalized);
```

If `PaymentDto` drops unknown fields, reorders properties, reformats numbers, or normalizes Unicode, `normalized` differs from the original body. That can reject valid requests; worse, the verifier may **verify different content than what downstream processes** when multiple parsers interpret payloads differently.

For a raw-body contract, the right action is hashing **`requestBodyBytes` verbatim** before parsing. After authentication succeeds, parse and process **that exact verified body**, applying schema validation to prevent semantic ambiguity.

## 8. When Is Semantic Canonical JSON Needed?

Some systems need both sides to produce the same signature despite differing property order and whitespace. They can adopt **canonical JSON** under an explicit standard such as **JSON Canonicalization Scheme (JCS, RFC 8785)**, yet this requires deeper agreement:

- Both sides parse the same JSON data under one profile and constraint set rather than guessing how each language's serializer behaves.
- Properties are sorted and numbers serialized according to the **standard's exact rules**; calling `Map.sortByKey()` or Jackson `ORDER_MAP_ENTRIES_BY_KEYS` does not guarantee compatibility.
- Inputs with **duplicate object member names**, Unicode, number formatting, invalid NaN/Infinity, string escapes, arrays, and type distinctions must be handled per chosen policy.
- Some canonical JSON standards impose input prerequisites such as I-JSON compliance; validate those **before canonicalizing**.
- Ensure the server verifies the signature over **canonical JSON bytes** and then parses/consumes the payload under the exact same rules, preventing two interpretations between auth and business layers.

**Watch out for Unicode:** visually identical character sequences can have different code point representations. Never apply Unicode normalization automatically unless the chosen canonical JSON standard **explicitly** specifies it. In raw-body signing, any byte difference changes the hash regardless of visual appearance.

A new contract may specify:

```text
canonicalJsonBytes = RFC8785Canonicalize(parsedAndValidatedJson)
bodyHash = SHA-256(canonicalJsonBytes)
signature = HMAC(secret, canonicalRequestUsing(bodyHash))
```

This is a **different contract version** from `SHA-256(raw body bytes)`. Never mix the two within one version, and never "try both raw and normalized" to see which matches, as doing so risks divergence between verified bytes and executed data.

## 9. Multipart, Form Data, and File Uploads

### 9.1. Multipart/form-data

A multipart body includes boundaries, per-part headers, line endings, and content bytes. Two multiparts with identical files/fields yet **different boundaries** have different body bytes. Therefore:

- Under a **raw multipart bytes** contract, the client must build the entire multipart body **once** with a fixed boundary before signing and transmit those exact signed bytes.
- If an HTTP library auto-generates boundaries while sending, hashing a pre-built multipart will mismatch.
- Never parse multipart into a map and re-serialize to verify unless the contract defines its own canonical multipart mechanism.

### 9.2. application/x-www-form-urlencoded

`a=1&b=2` and `b=2&a=1` may represent identical pairs yet differ in bytes. `a=1&a=2` also contains duplicate keys; converting it into `Map<String,String>` loses information. When signing raw bytes, the server hashes only the original bytes. To sign semantic content instead, define ordering, percent-encoding, `+` interpretation, duplicate keys, and empty values.

### 9.3. Large Files and Streaming

For large files, avoid always loading the entire body into RAM. `MessageDigest.update(byte[], offset, length)` computes SHA-256 incrementally across chunks. However, you must decide:

1. Hash before sending or while sending? If the hash goes into a **signature header**, the client typically needs the digest **before sending headers**. It may need a first pass over the file and then transmit the **exact same data snapshot**.
2. Can you guarantee the file does not change between hashing and sending? Snapshot the file, use an immutable file, or buffer appropriately.
3. The verifier must **avoid consuming the body away from downstream** while capping accepted bytes. Use streaming digests paired with spool-to-disk or bounded buffering rather than unbounded reads.
4. When streaming uploads through a gateway, confirm the gateway does not transcode content or apply mutations that alter the contract digest.

**Streaming a hash** and **streaming HMAC directly over the body** are two different strategies; they cannot be swapped without changing signatures.

## 10. Proxies/Gateways and Body Transformations

A signature can fail even when sender and server both use HMAC-SHA-256 if an intermediary alters the payload:

| Mutation on the path | Impact under raw-body hash contract | Mitigation |
| --- | --- | --- |
| Gateway decompresses `gzip` and forwards JSON | Server body bytes differ from client-hashed bytes | V1 rejects content coding; other versions must define compression boundary |
| Middleware reformats JSON | Alters whitespace/property order | Never re-serialize before verification; sign/transport exact bytes |
| Proxy changes charset | Bytes differ | Forbid transcoding or define a new contract version |
| HTTP/1.1 chunked → HTTP/2 framing | Changes **transport framing**, not necessarily content bytes | Contract signs content bytes **after framing handling**; test end-to-end |
| Trailing newline appended to body | Hash differs | Preserve original bytes |
| API gateway WAF alters content | Signed bytes differ | Verify before transformation or ensure downstream consumes exact verified content |
| JSON parser drops unknown fields | Downstream sees different object | Protect raw bytes; validate schema under consistent policy |
| CDN/cache returns altered body | Incompatible with signed data | Never verify original signatures against mutated representations |

**Two common boundary patterns:**

- **Verify at the gateway before altering the body**: the gateway still sees the exact sender bytes; post-verification, the backend accepts only the gateway-authenticated principal over a trusted channel. If the gateway subsequently transforms the body, enforce policy ensuring the transformation is controlled and the backend processes data aligned with the verification decision.
- **Verify at the backend**: the gateway must **preserve signed body bytes** or provide a tamper-protected mechanism conveying the original. The backend must never trust an internet-client-supplied `X-Original-Body-Hash` header and skip verifying the trust boundary.

Never fix mismatches by removing the body from HMAC or accepting bad signatures; that eliminates payload tamper detection.

## 11. Java Server Frameworks: Reading the Body While Preserving Bytes

A Java controller may receive objects produced by a JSON parser, yet raw-body HMAC verification requires bytes **before object conversion**. In Spring, for example, use a filter or interceptor designed to read the **exact request body bytes** and allow downstream code to re-read from a buffered source or safe streaming wrapper.

Implementation notes:

1. Enforce request/body size limits before buffering to prevent heap exhaustion.
2. Never call `request.getReader()` and convert to a String with an implicit charset; preserve **raw bytes**.
3. If using a request wrapper to cache the body, ensure downstream reads **identical bytes**, including empty bodies, newlines, and Unicode characters.
4. Check whether any filter already read, decompressed, or mutated the body before the verifier; test those interceptors too.
5. Separate **signature verification** from **JSON validation/authorization** so body hash errors are not confused with business data errors.
6. Under concurrent requests, instantiate `MessageDigest`/`Mac` per computation; never share a mutable `Mac` across requests.
7. For sensitive bodies, log only request ID, error codes, and redacted data—never log raw bodies, secrets, or full signature headers.

Example logic at the verification boundary:

```java
// Pseudocode: bodyBytes extracted from HTTP input before the JSON parser
// runs; framework wiring and body replay wrapper omitted.
byte[] bodyBytes = readBoundedBodyBytes(request, maxAllowedBytes);

String calculatedBodyHash =
        CanonicalBodySigning.sha256Hex(bodyBytes);

String canonical = buildCanonicalRequestFromTrustedHttpParts(
        method, rawPublicUri, signedHeaders, calculatedBodyHash);

// Then lookup secret by client/key ID, verify HMAC and nonce.
// Downstream must parse the exact bodyBytes that were verified.
```

This is **flow-illustrative pseudocode**, not standalone compilable code; `readBoundedBodyBytes` and `buildCanonicalRequestFromTrustedHttpParts` do not exist in the JDK. Applications implement them according to their HTTP stack and signing contract.

## 12. Body Hash, Replay, Key Rotation, and Authorization

### 12.1. Body Hash Does Not Stop Replay

Suppose a payment request has the right body hash and a valid HMAC signature. An attacker holding the full signed request can still **resend it verbatim**: the body hash stays identical and the HMAC remains valid.

To prevent replay:

- The sender includes **timestamp and nonce** in the canonical request before signing.
- The server checks the timestamp against the allowed window.
- The server computes HMAC from the actually received body bytes and verifies the signature **before accepting the nonce**.
- The server records the nonce per principal via an **atomic insert-if-absent** operation in a shared store, with TTL covering the entire period the timestamp can be accepted.
- Valid retries generate a fresh timestamp, nonce, and HMAC; a **business idempotency key** stays constant for the same payment intent to avoid duplicate transactions.

**A nonce is not a body hash.** Two requests with completely different bodies can have different nonces, and two requests with identical bodies still require distinct nonces. Body hash checks content; nonce checks **whether the request was received previously**.

### 12.2. Key Rotation Does Not Change the Canonical Body Definition

During rotation from `key-A` to `key-B`, the same body bytes produce the **exact same SHA-256 body hash**, while the final HMAC tag changes because the secret changed. `keyId` must be bound into the canonical request, and the server may only accept key versions currently valid for that client.

Changing **how the body hash is computed** (e.g., switching raw bytes to canonical JSON, or SHA-256 to another algorithm) is a **signing protocol change** requiring a new version and new test vectors. Never allow clients to select weaker algorithms via unbound headers.

### 12.3. A Valid HMAC Does Not Grant Authorization

A request with a valid body hash and HMAC can still ask to pay on behalf of a merchant the client is unauthorized to act for. The server must enforce **authorization** after authenticating the principal, while also validating amount, currency, idempotency key, and business rules. The body hash **does not guarantee business validity**; it only binds bytes to the signature.

## 13. Canonical Body Test Matrix

A test suite should use **independent test vectors**: raw body bytes (or hex dump), body hash, canonical request bytes, dummy secret, and expected Base64 signature. Each case must clearly specify the body bytes at both signing and verification points.

| Test | Action | Expected result |
| --- | --- | --- |
| Sample body vector | Use exact 51 JSON bytes from Section 5 | SHA-256 and HMAC match expected values |
| Flip one byte | Change `250000` to `250001` after signing | Body hash and HMAC differ; rejected |
| JSON whitespace change | Add a space while keeping amount | Hash differs under raw-body contract |
| Reorder properties | Serialize same object with different field order | Hash differs under raw-body contract |
| Swap Unicode escape | Use `\uXXXX` instead of literal Unicode character | Bytes differ, hash differs |
| Empty body | Send exactly 0 bytes | Hash equals SHA-256 of empty input, not hash of `{}` |
| Trailing newline | Append one LF byte after `}` | Hash differs |
| UTF-8 vs. UTF-16 | Change charset while keeping text meaning | Hash differs or rejected per Content-Type contract |
| Content-Encoding gzip | Send compressed body though V1 forbids compression | Rejected prior to content verification |
| Chunked transport | Vary chunk boundaries while preserving content bytes | Content byte digest remains unchanged |
| Multipart boundary | Change boundary in multipart payload | Raw byte hash differs |
| Middleware re-serializes body | JSON parser then serializer emits different bytes | Mismatch caught in end-to-end test |
| Gateway path rewrite | Body unchanged yet public URI differs from canonical URI | Signature fails; check proxy boundary |
| Alter timestamp/nonce | Keep body yet change signed metadata | Signature fails without re-signing |
| Verbatim replay | Resend previously accepted request with old nonce | Blocked by replay store |
| Key rotation | Same body, switch valid secret/key ID | Body hash unchanged, HMAC changes |
| Missing authorization | Valid HMAC yet merchant does not belong to client | Denied at authorization |
| Oversized body | Send request exceeding configured limit | Rejected by size policy before buffering |

**Empty body test vector:** SHA-256 of exactly **0 bytes** is:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

This prevents confusing an absent body with an empty JSON object, an encoded empty string, or the literal string `null`.

### 13.1. Separating Crypto Tests from Wire-Byte Tests

A unit test for `sha256Hex` only proves the digest algorithm runs properly on the supplied input. It **does not prove the HTTP client actually sends those bytes**. Integration testing is needed across layers:

1. **Byte fixture:** hash and HMAC of fixed vectors match expectations.
2. **Sender:** body publisher transmits the exact bytes that were hashed.
3. **Proxy/gateway:** intermediaries preserve the body and canonical fields.
4. **Verifier:** body is read prior to JSON parsing; no charset/encoding discrepancies.
5. **Business logic:** handler consumes the exact verified data, with authorization and idempotency operating independently.

## 14. Analysis Exercises

A Java service uses HMAC-SHA-256 to authenticate `POST /v1/payments`. The client builds JSON with Jackson, computes `SHA-256(bodyBytes)`, and puts the digest in the canonical request. An API gateway may decompress bodies before forwarding. The backend reads the body into a DTO before computing the signature.

Explain:

1. If the client serializes JSON to bytes A for hashing yet the HTTP client serializes again to bytes B when sending, when does the signature fail?
2. If two JSON payloads hold identical data yet differ in whitespace, should a raw-bytes-signing server treat them as **the same bytes**?
3. Gateway gzip decompression changes body bytes. Can you solve this simply by removing the body hash from the canonical request? Why or why not?
4. If the backend re-generates JSON from a DTO and hashes it, what risks arise regarding unknown fields, property ordering, and number representation?
5. For an empty body, which digest must be used? Does it match the digest of `{}`?
6. Why doesn't a SHA-256 checksum of the body alone prove the client knows the shared secret?
7. Should a request with a valid body hash and HMAC yet an old nonce be accepted again? If it has a fresh nonce yet repeats a payment intent, what other mechanism is needed?
8. When rotating key IDs without changing the body, how do the body hash and HMAC change?
9. To allow two clients to serialize JSON differently and still yield the same signature, what prerequisites are required before choosing canonical JSON?
10. Why must merchant access permissions still be checked even when canonical body, signature, and nonce are all valid?

**Answer hints:** (1) Whenever A differs from B, the server hashes B so HMAC fails; (2) no, raw bytes differ; (3) no, that strips payload integrity protection—align the byte boundary or verify before mutation instead; (4) DTOs/serializers can alter data, causing the verifier to validate different content than executed; (5) 0-byte digest from the Section 13 vector, different from `{}`; (6) SHA-256 is unkeyed; (7) old nonces must be blocked, and idempotency handles business retries; (8) SHA-256 stays the same while HMAC changes due to keyId/secret; (9) choose an exact canonical JSON standard, align validation/parsers, and version the contract; (10) HMAC provides authentication/integrity, not authorization.

## 15. Principles to Remember

**Canonical body does not necessarily mean "normalized JSON."** In a common design, it is the **raw body bytes at a defined HTTP boundary**, represented in the canonical request by a SHA-256 hash. Both sides must align on the **exact bytes**, **exact hash/encoding method**, and **exact signed method/URI/headers**, then apply the shared secret for HMAC.

Across real systems, inspect serializers, charsets, compression/decompression, HTTP framing, gateways, filters, body streaming, and parsers. After HMAC verification, the system still requires timestamp/nonce replay defense, key rotation management, resource authorization, and business idempotency. A small bug at a **byte boundary** can break every signature even when the cryptography itself is used properly.
