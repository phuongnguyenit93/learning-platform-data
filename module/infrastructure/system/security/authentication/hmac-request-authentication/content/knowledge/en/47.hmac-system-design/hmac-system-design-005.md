# Choosing Encoding When Designing an HMAC HTTP Request Authentication System

## 1. Why Encoding Is a Protocol Decision, Not Just an Implementation Detail

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, an HTTP request is authenticated using **HMAC with a shared secret** over a **canonical request**. The signing contract can include method, URI, headers, and/or a body digest. The verifier must also check timestamps/nonces against replay, key state during rotation/revocation, proxy/gateway transformations, and perform **authorization** only after authentication succeeds.

In the **HMAC System Design** chapter, the **Choosing Encoding** lesson focuses on a foundational question: **what data must both systems convert into bytes, and by what rules, before computing the HMAC and after receiving the signature?**

HMAC does not sign "semantically equivalent content." HMAC takes a **sequence of bytes**:

~~~text
MAC = HMAC(secretBytes, messageBytes)
~~~

If a Java client sends UTF-8 while the Java server uses the platform default charset, or if the client signs `%C3%A9` in the query while a gateway decodes it to `é` before the verifier signs it, both sides can compute **different MACs even though a user sees the same URL**.

Conversely, ambiguous encoding or canonicalization can be even more dangerous than a 401 error: the verifier thinks it authenticated request A, while the HTTP router or handler interprets it as request B.

**After this lesson, learners can:**

1. Distinguish *secret encoding*, *canonical message encoding*, *URI percent-encoding*, *body representation*, and *output signature encoding*.
2. Choose UTF-8, raw URI, SHA-256 body digest, and Base64/hex under a clear **versioned signing profile**.
3. Write a Java 17 signer/verifier using exact bytes, strict Base64 decoding, and byte-level MAC comparison.
4. Build golden vectors containing Unicode, compute exact body digests, canonical bytes, and HMACs, and catch Java/Go/JavaScript discrepancies.
5. Test normalization, header duplication, proxy rewrites, replay, key rotation, and authorization without weakening security.

> **Scope:** this lesson uses an illustrative `HMAC-V1` profile. HTTP has no single built-in canonical HMAC request rule that applies to every API. In deployment, only the **published contract between client and server** determines encoding, signed fields, and expected MACs.

## 2. Five Places Encoding Appears in an HMAC Request

| Location | Initial Input | Representation to Standardize | Common Pitfall |
|---|---|---|---|
| **Secret** | Random bytes in secret manager | Actual bytes, though *stored* as Base64/hex | Taking UTF-8 bytes of the Base64 string instead of decoding |
| **Canonical text** | Method, path/query, signed metadata | Deterministic-grammar string → **UTF-8 bytes** | Default charset, CRLF/LF mismatch, delimiter ambiguity |
| **URI** | Public path and raw query | Percent-encoding/canonical query per contract | Decoding `%2F`, swapping `+`/`%20`, or wrong sort |
| **Body** | HTTP entity bytes | Hash **exact body bytes** at contract boundary | Parsing JSON then re-serializing |
| **Signature** | 32-byte HMAC-SHA256 | Standard Base64, Base64URL, or agreed lowercase hex | Mixing variants, adding/dropping padding, double encoding |

These decisions are **technically independent yet security-coupled**. Choosing Base64 for the signature does not imply the secret must be a Base64 string; choosing UTF-8 for canonical text does not mean decoding the URI before signing; hashing the body does not mean signing a normalized body string.

### 2.1. Reference Blueprint for Profile HMAC-V1

Concrete choices for this lesson:

| Property | Illustrative Decision |
|---|---|
| Primitive | `HmacSHA256`, 32-byte MAC |
| Secret | 32 random bytes, stored as lowercase hex or Base64 but **decoded before use** |
| Canonical charset | UTF-8, no BOM |
| Line separator | LF byte `0A`, no trailing LF |
| Method | Contract-defined uppercase token |
| Path | **Public raw path**, from a trusted source before rewrite |
| Query | **Public raw query**, preserving order and percent escapes; excludes `?` |
| Body | SHA-256 of exact entity body bytes signed by both sides |
| Body digest in canonical | Lowercase hex, **64 ASCII characters** |
| Timestamp | `2026-11-28T10:00:00Z` — fixed UTC format per contract |
| Nonce | ASCII string within grammar/length bounds; unique in replay scope |
| Signature in HTTP header | **Standard padded Base64**, no line breaks |
| Signature version | `HMAC-V1` prefix inside the signed message |

These choices favor **verifiability and interoperability**. For a different API, unpadded Base64URL or deterministic canonical query sorting can also be sound, provided every client and server adheres to the same versioned profile.

## 3. Tracing Encoding from the First Byte to the Wire Response

~~~mermaid
flowchart TD
    A[Secret random bytes] --> B[Secret manager: encode hex/Base64 for storage]
    B --> C[Server/client: decode back to key bytes]
    D[Method + trusted public URI + signed metadata] --> E[Canonical grammar]
    F[Raw entity body bytes] --> G[SHA-256]
    G --> H[Lowercase hex body digest]
    H --> E
    E --> I[UTF-8 canonical bytes]
    C --> J[HMAC-SHA256]
    I --> J
    J --> K[32-byte MAC]
    K --> L[Standard padded Base64 in X-Signature]
    L --> M[HTTP request]
    M --> N[Server strict Base64 decode to MAC bytes]
    N --> O[Compare against server-recomputed MAC]
    O --> P[Timestamp / atomic nonce + authn]
    P --> Q[Authorization → handler]
~~~

**Critical boundary:** encoding is a representation transform; encoding **creates no entropy**, does not strengthen a secret, does not stop replay, and grants no permissions. Base64 is *binary-to-text encoding*, not security *encryption*.

### 3.1. Two Very Easy-to-Mistype Conversions

Wrong:

~~~java
// Config holds "ABEiM0RV...", NOT the secret bytes.
byte[] wrongKey = base64ConfigValue.getBytes(StandardCharsets.UTF_8);
~~~

Right:

~~~java
byte[] actualKey = Base64.getDecoder().decode(base64ConfigValue);
// actualKey holds the exact bytes issued by the key provider.
~~~

Similarly wrong:

~~~java
// Do not pass UTF-8 bytes of 64 hex characters as a 32-byte SHA-256 digest.
byte[] wrongDigest = bodyDigestHex.getBytes(StandardCharsets.UTF_8);
~~~

Right when bytes are needed:

~~~java
byte[] digestBytes = HexFormat.of().parseHex(bodyDigestHex);
// 64 hex characters -> 32 bytes.
~~~

However, **this lesson's V1 canonical format** expects the digest as **hex text**; when building the canonical string, append `bodyDigestHex` rather than arbitrarily inserting raw digest bytes into an LF-delimited text string. Format boundaries must be published clearly.

## 4. Encoding Secrets: Treating Bytes as the Source of Truth

### 4.1. A Secret Is Not a Text Passphrase

For HMAC-SHA256, provision secrets using a cryptographic random number generator with entropy matching security policy, storing them as bytes. Example 32-byte test secret:

~~~text
Secret HEX (32 bytes):
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff

Secret Base64:
ABEiM0RVZneImaq7zN3u/wARIjNEVWZ3iJmqu8zd7v8=
~~~

**This is a public dummy secret strictly for testing.** The HEX and Base64 strings above represent the exact same 32-byte sequence. Java code must decode them into bytes before constructing `SecretKeySpec`:

~~~java
import java.util.Base64;
import java.util.HexFormat;
import java.util.Arrays;

byte[] fromHex = HexFormat.of().parseHex(
        "00112233445566778899aabbccddeeff"
      + "00112233445566778899aabbccddeeff");
byte[] fromBase64 = Base64.getDecoder().decode(
        "ABEiM0RVZneImaq7zN3u/wARIjNEVWZ3iJmqu8zd7v8=");

if (!Arrays.equals(fromHex, fromBase64)) {
    throw new IllegalStateException("Secret encoding mismatch");
}
~~~

**Never call** raw `String.getBytes()` on a secret provisioned in Base64/hex. If an API intentionally derives keys from a passphrase, converting the passphrase requires an explicitly designed **password-based KDF**; never treat `passphrase.getBytes(UTF_8)` as a strong random secret.

### 4.2. Comparing Secret Storage/Exchange Formats

| Format | Benefits | Controls Needed |
|---|---|---|
| Binary / secret manager | Preserves original bytes, no unnecessary text conversion | API and RBAC restrictions |
| Hex | Easy byte inspection, no `+/=` characters | Twice as long as raw bytes, normalize lowercase |
| Standard Base64 | Shorter than hex, widespread | `+`, `/`, `=`, and strict decoding |
| Base64URL | Convenient under URL-safe constraints | `-`/`_`, distinct padding policy |
| Passphrase text | Human-readable | Never use directly as HMAC secret without a dedicated KDF design |

Secret storage, rotation, and revocation must be decoupled from text encoding choices. A new key ID must map to exact secret bytes and validity state. Never put secrets in request headers, audit logs, or queries—even if "encoded" in Base64.

## 5. UTF-8 for the Canonical Request: Specify Both Charset and Grammar

UTF-8 is standard for text in polyglot protocols, yet writing only "canonical uses UTF-8" is **not enough**. You must specify:

1. Which fields are signed, field order, and how missing fields are represented.
2. Separator: `LF`, `CRLF`, null byte, length-prefixing, or canonical JSON/CBOR.
3. Charset: UTF-8 **without BOM**; handling of invalid code points.
4. Unicode normalization: NFC, NFD, NFKC, or **none**.
5. Whether whitespace trimming, lowercasing, uppercasing, or field sorting is applied.
6. Maximum field lengths and control character bans to prevent distinct strings colliding into one canonical form.
7. How version/profile is recorded to avoid algorithm or semantic confusion.

Example in HMAC-V1:

~~~text
HMAC-V1
POST
/public/v1/orders
mode=preview&note=Caf%C3%A9
client-fixture-v1
2026-11-28T10:00:00Z
nonce-enc-001
<SHA256_BODY_LOWERCASE_HEX>
~~~

**No trailing newline** terminates the canonical message. In Markdown, code fences may display a newline after the last line; never feed an entire code block verbatim as HMAC input without checking exact bytes.

### 5.1. Unicode `é` Has More Than One Representation

Two strings can render identically:

~~~text
NFC: "Café" = U+0043 U+0061 U+0066 U+00E9
NFD: "Café" = U+0043 U+0061 U+0066 U+0065 U+0301
~~~

They are not the same UTF-8 byte sequence. If one side normalizes to NFC and the other keeps NFD, MACs differ. Under a contract signing the **raw query**, `note=Caf%C3%A9` is signed as ASCII text containing percent escapes without decoding it to "Café." If a contract defines canonical Unicode, decoding, normalization, and re-encoding rules must be documented in detail, versioned, and tested.

**Never apply Unicode normalization by default** inside the verifier to "fix" signature mismatches. Improper normalization can collapse requests with distinct meanings/representations onto the same signed input.

### 5.2. LF, CRLF, and BOM

| Data | Relevant Bytes | Consequence |
|---|---|---|
| LF | `0A` | Separator in illustrative profile |
| CRLF | `0D 0A` | Produces different HMAC than LF |
| UTF-8 BOM | `EF BB BF` | Prepended to canonical alters HMAC |
| ASCII Space | `20` | Differs from tab and Unicode spaces |
| Tab | `09` | Must be rejected/defined if signed fields disallow it |
| Unicode replacement `U+FFFD` | `EF BF BD` in UTF-8 | Masks invalid input if decoder silently replaces |

In Java, call `getBytes(StandardCharsets.UTF_8)` rather than the no-arg `getBytes()`. When receiving inputs that may hold malformed UTF-8 where strict text is required, use a decoder configured with `CodingErrorAction.REPORT` instead of letting replacement characters `U+FFFD` silently alter canonical text.

### 5.3. Preventing Delimiter Injection

If the canonical format is multi-line, an unvalidated header containing CR/LF can corrupt field boundaries:

~~~text
fieldA = "hello\nadmin"
fieldB = "true"
~~~

Do not pass such headers straight into `String.join("\n", ...)`. Two options exist:

- For tightly constrained fields (method, timestamp, nonce, key ID), **reject control characters**, enforce singleton headers, and restrict length/charset.
- For free-form fields, define escaping or an unambiguous **length-prefixed** canonical format, then version and publish test vectors for the new profile.

Servlet containers often block certain control characters on the HTTP wire, but that does not replace contract validation. Duplicate headers, folded/trailing whitespace, or proxies normalizing differently still need policy handling.

## 6. Choosing URI Encoding: Raw Path and Query Do Not Mean Decoded URI

HTTP request-targets already use **percent-encoding**. Signing URIs must clarify whether signer/verifier sign:

- **Raw public path/query**, keeping percent-escapes and query ordering as emitted by the client per contract; or
- **Canonical URI**, parsed/normalized/sorted/re-encoded via a published algorithm; or
- **Logical route identifier**, resolved by the system across a trusted boundary.

This lesson chooses **raw public path** and **raw public query**. Examples:

| Representation A | Representation B | Under Raw-Path/Raw-Query HMAC |
|---|---|---|
| `/orders/1` | `/orders/01` | Different bytes, not assumed equivalent |
| `/a%2Fb` | `/a/b` | Different raw paths; encoded-slash risk |
| `/a/%2e%2e/admin` | `/admin` | Different raw paths; dot-segment controls needed |
| `note=Caf%C3%A9` | `note=Café` | Different raw representations |
| `q=hello%20world` | `q=hello+world` | Different raw queries, though form parsers may equate them |
| `a=1&b=2` | `b=2&a=1` | Different raw queries per illustrative contract |
| `role=user` | `role=user&role=admin` | Different; guards against parameter pollution |
| No query | Trailing `?` without value | May require explicit distinction or normalization rule |

**Percent decoding is not Base64 decoding.** `%C3%A9` represents three percent-encoded bytes for UTF-8 `é`; Base64 is a completely different binary-to-text scheme.

### 6.1. `+`, `%20`, and Form Encoding Rules

In `application/x-www-form-urlencoded` data, `+` usually denotes a space. In **URL paths**, there is no general rule that "every `+` is a space." In a **raw query**, `q=a+b` and `q=a%20b` are distinct strings unless a canonical query algorithm defines them as equivalent.

Do not use `java.net.URLDecoder` (designed for HTML forms) to canonicalize arbitrary raw paths/queries. If an API wants canonical queries, it must specify exact percent-decoding, charset, normalization, parameter order, duplicate handling, and re-encoding.

### 6.2. Duplicate Query Parameters and Multi-Layer Interpretation

Frameworks may treat:

~~~text
role=user&role=admin
~~~

as first-value, last-value, a list, or an error. If the verifier builds canonical text from a `Map<String,String>` that drops one value while the business handler reads a `MultiValueMap` and picks the other, the MAC may **protect meaning A while the handler executes meaning B**.

Prefer rejecting duplicate parameters on single-valued fields; or explicitly sign every occurrence under a defined canonical query algorithm. An accepted request must bind the **effective operation/resource**, not merely a secondary URI string.

### 6.3. Fragments Do Not Appear on the Wire

The `#fragment` segment is a client-side URL fragment absent from the HTTP request-target. Never try to include a fragment in an HTTP request HMAC if the server cannot actually receive it as a distinct field. A literal `#` inside a query must be URL-encoded per contract (typically `%23`).

### 6.4. Proxies/Gateways and Whether the "Raw URI" Is Trustworthy

Example:

~~~text
Client signs:  /public/v1/orders?mode=preview&note=Caf%C3%A9
Gateway maps:  /orders?mode=preview&note=Caf%C3%A9
Handler sees:  /orders
~~~

If HMAC signs the **public URI**, the backend service cannot unconditionally take its internal `/orders` path and verify against the client signature. Options:

1. Verify HMAC at the edge prior to rewrite, then forward a protected assertion bound to the real operation; or
2. Forward trusted original-target metadata from ingress, stripping/overwriting spoofed client headers and authenticating the gateway→service hop; or
3. Sign a logical route identifier with an unambiguous mapping.

**Never trust client-supplied `X-Original-URI`/`X-Forwarded-*`.** With Java Servlet `getRequestURI()` or WebFlux `getURI().getRawPath()`, the word "raw" only describes the representation the framework received—it does not prove an upstream gateway did not already normalize it.

Tests must run through a real gateway, exercising percent escapes, double encoding, slashes, query order, and HTTP/2 `:path` → HTTP/1.1 request-target translation. Never "fix" 401s by removing path/query from the signature.

## 7. Choosing Encoding for Signed Headers

HTTP header names are case-insensitive, while **header values** can vary in whitespace handling, folding/combining multiple field lines, or forbidden characters across protocols and frameworks.

If a contract signs headers, document:

- Exact set of headers to sign and canonical names (typically lowercase ASCII).
- Whether `Host`, `Content-Type`, `Content-Digest`, or business headers are signed.
- Whether headers are strictly **single-valued** or allow multiple values; handling of duplicates and comma-joining.
- Whether leading/trailing optional whitespace is trimmed, or internal whitespace collapsed.
- Canonical ordering of headers and order of signed header names.
- Maximum length, charset/byte grammar, and control character rejection.
- How gateways add, strip, or rewrite headers.

For instance, if V1 signs `content-type:application/json`, a gateway appending `; charset=utf-8` or rewriting to `Application/Json` can alter the MAC depending on canonical rules. Never assume header values are case-insensitive simply because **header names** are case-insensitive.

**Do not include credential/signature headers in the signed-fields list unless the contract resolves the self-signing loop.** Usually `X-Signature` is the **output**, while version, key ID, timestamp, nonce, and bound metadata are **canonical inputs**.

### 7.1. Signing Headers vs. Body Digests

For HTTP request bodies:

- If signing raw body bytes, signer and verifier must observe the exact agreed entity bytes.
- If signing a digest header, the verifier must **hash the actual received body itself** and match it against the header digest, while ensuring the digest header is inside the MAC input.
- If signing media type or content encoding, those fields must also be properly canonicalized.

Never accept a client-declared body digest without independently verifying it. Never let middleware parse JSON and re-serialize different bytes prior to hashing if the contract specifies raw body.

## 8. Choosing Body Encoding: Bytes First, Objects Second

Bodies can be JSON, protobuf, form data, XML, or binary. **HMAC knows nothing of body syntax**; it signs a byte sequence or the digest of a byte sequence per contract.

Two JSON payloads:

~~~json
{"note":"Café","qty":2}
~~~

and:

~~~json
{"qty":2,"note":"Café"}
~~~

may be equivalent at the application data level yet have **different bytes**, yielding different SHA-256/HMAC values when raw bodies are signed.

Similarly:

- JSON whitespace or trailing LF changes bytes.
- Literal `é` vs. `\u00e9` in JSON are two distinct serializations.
- Unicode NFC vs. NFD produces different bytes.
- `Content-Encoding: gzip` alters the entity representation observed at different layers.
- Reverse proxies might decompress or re-serialize, breaking the signing contract.

### 8.1. SHA-256 Body Digest for Canonical Text

Suppose the body is **UTF-8 bytes with no trailing newline**:

~~~text
{"note":"Café","qty":2}
~~~

This body has **24 UTF-8 bytes**. Its lowercase hex SHA-256 is:

~~~text
1624a482a44dd3ec217a6586e92be7417e19c83559735e31c79836e88ccbe53b
~~~

For an empty body, the SHA-256 of the **empty byte array** remains a valid digest—which is **different** from omitting the body field from the canonical string. The contract must explicitly define absent/empty bodies and how `GET` requests are handled.

### 8.2. Servlet and WebFlux Must Preserve the Body Downstream

**Servlet/Spring MVC:** if a security filter reads `ServletInputStream` first, the controller may find no body left to read. `ContentCachingRequestWrapper` caches bytes as they are read, yet **does not automatically make an already-consumed stream replayable**. You need a wrapper supporting clean replay or a digest capture mechanism that does not break the handler.

**Spring WebFlux:** `Flux<DataBuffer>` is normally single-use; you must cap body size, manage pooled buffer release properly, and decorate the request safely so the handler receives the body. Never `block()` the event loop, and never unboundedly join streams to hash large payloads.

This is why **choosing raw-body encoding** must go hand-in-hand with choices around buffering, streaming digests, request size caps, and "verify before side effects."

## 9. Choosing Signature Encoding: Base64, Base64URL, or Hex?

Once HMAC-SHA256 finishes, the output is **32 binary bytes**. Sending it in an HTTP header or URL requires text encoding.

| Format | Alphabet | HMAC-SHA256 Length | Pros | Spec Details Required |
|---|---|---|---|---|
| Standard padded Base64 | `A–Z a–z 0–9 + / =` | **44 chars**, ending in `=` | Standard for HTTP headers | Mandatory padding, no line breaks |
| Unpadded Base64URL | `A–Z a–z 0–9 - _` | **43 chars** | Convenient for URL-safe tokens | No padding, reject mixed variants |
| Lowercase hex | `0–9 a–f` | **64 chars** | Easy test debugging, pure simple ASCII | Reject uppercase if profile mandates lowercase |
| Raw binary | Any octet | 32 bytes | Zero size expansion | Unsuitable for standard text headers |

Standard Base64 suits **headers**, needing no URL encoding when headers are handled properly. When signatures appear in **queries** (which carries log/cache/referrer risks to weigh), Base64URL avoids issues with `+`, `/`, and `=`. Even so, putting signatures in queries should not be chosen solely for encoding; sound request signing prefers headers to reduce URL-log exposure.

### 9.1. Pick *One* Format per Profile

This lesson's V1 requires:

~~~http
X-Signature: db4nssi0uL3RZRiDDAuCBDvf1FOvab2k/hWipr4+/IY=
~~~

Do not silently accept alternate variants:

~~~text
db4nssi0uL3RZRiDDAuCBDvf1FOvab2k_hWipr4-_IY   # Unpadded Base64URL
75be27b2c8b4b8bdd16518830c0b82043bdfd453af69bda4fe15a2a6be3efc86 # hex
~~~

Those strings can encode the **exact same MAC bytes**, yet have **different wire formats**. Letting the server auto-accept all three for "compatibility" causes client/server drift, complicates parsers, and prevents retiring legacy encodings.

To change output encoding, release a **new profile/version** or add allowlisted negotiation with contract tests; never let unauthenticated clients pick parsers/algorithms arbitrarily.

### 9.2. Strict Base64 Decoding and String Canonicality

Java's `Base64.getDecoder()` can accept some inputs missing padding. If the contract mandates **standard padded Base64**, decoding to bytes alone is insufficient: validate exact alphabet, length, padding, and verify **re-encoding produces the exact input string**.

~~~java
import java.util.Base64;
import java.util.regex.Pattern;

public final class StrictHmacMacEncoding {
    private static final Pattern SHA256_B64 =
            Pattern.compile("[A-Za-z0-9+/]{43}=");

    public static byte[] decodeHmacSha256(String text) {
        if (text == null || !SHA256_B64.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid MAC encoding");
        }
        byte[] bytes;
        try {
            bytes = Base64.getDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException(
                    "Invalid MAC encoding", malformed);
        }
        if (bytes.length != 32
                || !Base64.getEncoder().encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Non-canonical MAC encoding");
        }
        return bytes;
    }
}
~~~

This function applies to **full-length HMAC-SHA256 output** (32 bytes), **not** HMAC-SHA512 (64 bytes) or explicitly defined truncated MACs. Never use `Base64.getMimeDecoder()` for signature headers unless the protocol permits newlines/whitespace; MIME decoders are overly permissive for security-sensitive fields.

**For Base64URL:** use `Base64.getUrlDecoder()` and, if unpadded by contract, ensure no `=` is present and re-encode with `withoutPadding()` to verify canonicality. **For hex:** check 64 lowercase `[0-9a-f]{64}`, parse with `HexFormat`, and verify lowercase re-encoding matches. Never "auto-detect" formats by length and fall back.

### 9.3. Compare Bytes, Not Text

After strict decoding, the verifier computes `expectedMacBytes` from the canonical request and compares with an appropriate primitive, e.g.:

~~~java
boolean matches = MessageDigest.isEqual(
        expectedMacBytes, suppliedMacBytes);
~~~

Never rely on `String.equals` over Base64 as a substitute for deliberate byte-level MAC comparison. `MessageDigest.isEqual` avoids typical early-exit byte comparisons, though it does not make the entire request/key-lookup path constant-time. Protecting against key ID/profile enumeration requires dedicated policy errors, rate limits, and benchmarking.

## 10. Complete Golden Vector with Unicode and Query Percent-Encoding

The vector below contains **precomputed dummy data** generated independently of the sample Java class. Store it as expected literals in SDK/server tests to catch encoding discrepancies.

~~~yaml
profile: HMAC-V1
algorithm_jca: HmacSHA256
secret_hex: "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"
secret_base64: "ABEiM0RVZneImaq7zN3u/wARIjNEVWZ3iJmqu8zd7v8="
method: POST
public_raw_path: /public/v1/orders
public_raw_query: mode=preview&note=Caf%C3%A9
key_id: client-fixture-v1
timestamp: "2026-11-28T10:00:00Z"
nonce: nonce-enc-001
body_utf8_no_trailing_newline: '{"note":"Café","qty":2}'
body_bytes_count: 24
body_sha256_lowerhex: "1624a482a44dd3ec217a6586e92be7417e19c83559735e31c79836e88ccbe53b"
canonical_utf8_bytes_count: 176
expected_hmac_sha256_lowerhex: "75be27b2c8b4b8bdd16518830c0b82043bdfd453af69bda4fe15a2a6be3efc86"
expected_signature_base64_padded: "db4nssi0uL3RZRiDDAuCBDvf1FOvab2k/hWipr4+/IY="
same_mac_base64url_unpadded: "db4nssi0uL3RZRiDDAuCBDvf1FOvab2k_hWipr4-_IY"
~~~

### 10.1. Exact Canonical Text

~~~text
HMAC-V1
POST
/public/v1/orders
mode=preview&note=Caf%C3%A9
client-fixture-v1
2026-11-28T10:00:00Z
nonce-enc-001
1624a482a44dd3ec217a6586e92be7417e19c83559735e31c79836e88ccbe53b
~~~

**The signed part is 176 UTF-8 bytes with no trailing LF.** The canonical lines above contain only ASCII characters because the Unicode body is digested via SHA-256 and the query is ASCII percent-encoded. This does not convert the body "Café" to ASCII: **the body bytes remain UTF-8 containing `C3 A9`** for `é`.

If a Java client emits JSON with different field order, extra whitespace/newlines, writes `"Caf\u00e9"` instead of `"Café"`, or if a gateway decodes/rewrites the query, the vector changes as intended.

### 10.2. Three-Stage Verification of the Vector

1. Body is 24 bytes, SHA-256 is 32 bytes, hex digest is 64 characters.
2. Canonical UTF-8 is 176 bytes, exactly eight lines, seven LFs, no BOM or trailing LF.
3. HMAC-SHA256 is 32 bytes, standard padded Base64 is 44 characters and matches the vector literal.

Checking all three isolates root causes: body encoding, canonical encoding, or signature output encoding.

## 11. Java 17: Signer and Verifier for a Fixed Encoding Profile

The example below implements the **illustrative HMAC-V1 contract**, taking raw path/query provided by an HTTP adapter at the appropriate trust boundary, and a bounded captured snapshot of body bytes. For readability, the class performs only basic grammar checks; production must validate concrete HTTP method/URI syntax, input bounds, key state, anti-replay, and authorization.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacEncodingV1 {
    private HmacEncodingV1() {}

    private static void requireAsciiField(String field) {
        if (field == null || field.length() > 4096) {
            throw new IllegalArgumentException("Invalid signed field");
        }
        for (int i = 0; i < field.length(); i++) {
            char c = field.charAt(i);
            if (c < 0x21 || c > 0x7E) {
                throw new IllegalArgumentException(
                        "Invalid signed field character");
            }
        }
    }

    public static String canonical(
            String method, String publicRawPath, String publicRawQuery,
            String keyId, String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {

        requireAsciiField(method);
        requireAsciiField(publicRawPath);
        // Empty query allowed per HMAC-V1; query omits '?'.
        String query = publicRawQuery == null ? "" : publicRawQuery;
        if (!query.isEmpty()) requireAsciiField(query);
        requireAsciiField(keyId);
        requireAsciiField(timestamp);
        requireAsciiField(nonce);
        if (body == null) {
            throw new IllegalArgumentException("Body byte snapshot required");
        }

        String digestHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        return String.join("\n",
                "HMAC-V1",
                method,
                publicRawPath,
                query,
                keyId,
                timestamp,
                nonce,
                digestHex);
    }

    public static byte[] macBytes(byte[] secret, String canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static String signBase64(
            byte[] secret, String canonical)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                macBytes(secret, canonical));
    }

    public static boolean verifyBase64(
            byte[] secret, String canonical, String suppliedBase64)
            throws GeneralSecurityException {
        final byte[] supplied;
        try {
            supplied = StrictHmacMacEncoding.decodeHmacSha256(
                    suppliedBase64);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        byte[] expected = macBytes(secret, canonical);
        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

**Limitations of the sample code:** `requireAsciiField` only blocks ASCII control/non-ASCII characters in canonical fields; it **does not** validate URI grammar, percent escapes, duplicate queries, method allowlists, key ID format, or timestamp validity. Those checks belong in the contract/parser. A path with `%2F` is valid ASCII yet may be forbidden by route policy.

### 11.1. Decoding Secrets Explicitly from Config

~~~java
byte[] secret = HexFormat.of().parseHex(
        "00112233445566778899aabbccddeeff"
      + "00112233445566778899aabbccddeeff");

String canonical = HmacEncodingV1.canonical(
        "POST",
        "/public/v1/orders",
        "mode=preview&note=Caf%C3%A9",
        "client-fixture-v1",
        "2026-11-28T10:00:00Z",
        "nonce-enc-001",
        "{\"note\":\"Café\",\"qty\":2}"
                .getBytes(StandardCharsets.UTF_8));

String signature = HmacEncodingV1.signBase64(
        secret, canonical);
~~~

Never use the hardcoded secret above outside tests. In production, load key bytes from a secret manager/HSM, tracking key ID/tenant/profile and active/expired/revoked state. Never log secret byte arrays or real signatures.

## 12. JUnit 5: Test Vectors and Negative Encoding Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class HmacEncodingContractTest {
    private static final byte[] SECRET = HexFormat.of().parseHex(
            "00112233445566778899aabbccddeeff"
          + "00112233445566778899aabbccddeeff");
    private static final byte[] BODY =
            "{\"note\":\"Café\",\"qty\":2}"
                    .getBytes(StandardCharsets.UTF_8);

    private String canonical(String query, byte[] body)
            throws Exception {
        return HmacEncodingV1.canonical(
                "POST", "/public/v1/orders", query,
                "client-fixture-v1",
                "2026-11-28T10:00:00Z",
                "nonce-enc-001", body);
    }

    @Test
    void goldenVectorMatchesExactUtf8AndMac() throws Exception {
        assertEquals(24, BODY.length);
        String original = canonical(
                "mode=preview&note=Caf%C3%A9", BODY);
        assertEquals(176, original.getBytes(StandardCharsets.UTF_8).length);
        assertEquals(
                "db4nssi0uL3RZRiDDAuCBDvf1FOvab2k/hWipr4+/IY=",
                HmacEncodingV1.signBase64(SECRET, original));
        assertTrue(HmacEncodingV1.verifyBase64(
                SECRET, original,
                "db4nssi0uL3RZRiDDAuCBDvf1FOvab2k/hWipr4+/IY="));
    }

    @Test
    void standardBase64AndUrlBase64AreNotInterchangeable()
            throws Exception {
        String original = canonical(
                "mode=preview&note=Caf%C3%A9", BODY);
        String urlSafe = "db4nssi0uL3RZRiDDAuCBDvf1FOvab2k_hWipr4-_IY";
        assertFalse(HmacEncodingV1.verifyBase64(
                SECRET, original, urlSafe));
        assertThrows(IllegalArgumentException.class,
                () -> StrictHmacMacEncoding.decodeHmacSha256(
                        "db4nssi0uL3RZRiDDAuCBDvf1FOvab2k/hWipr4+/IY"));
    }

    @Test
    void changedRawQueryFailsWhenUsingOriginalMac() throws Exception {
        String queryA = "mode=preview&note=Caf%C3%A9";
        String queryB = "note=Caf%C3%A9&mode=preview";
        String original = canonical(queryA, BODY);
        String actual = canonical(queryB, BODY);
        String originalMac = HmacEncodingV1.signBase64(SECRET, original);
        assertFalse(HmacEncodingV1.verifyBase64(
                SECRET, actual, originalMac));
    }

    @Test
    void bodySerializationChangesMac() throws Exception {
        String original = canonical(
                "mode=preview&note=Caf%C3%A9", BODY);
        byte[] differentJson = "{\"qty\":2,\"note\":\"Café\"}"
                .getBytes(StandardCharsets.UTF_8);
        String actual = canonical(
                "mode=preview&note=Caf%C3%A9", differentJson);
        assertFalse(HmacEncodingV1.verifyBase64(
                SECRET, actual,
                HmacEncodingV1.signBase64(SECRET, original)));
    }

    @Test
    void secretHexAndBase64DecodeToIdenticalBytes() {
        byte[] fromBase64 = Base64.getDecoder().decode(
                "ABEiM0RVZneImaq7zN3u/wARIjNEVWZ3iJmqu8zd7v8=");
        assertArrayEquals(SECRET, fromBase64);
    }
}
~~~

This test preserves query A's signature while testing query B. **Do not re-sign query B after mutating**; doing so turns a negative test into a valid request. In integration tests, use fresh nonces, valid timestamps, and active keys—otherwise 401s could stem from replay/freshness rather than proving encoding behavior.

### 12.1. Testing Normalization and Percent Encoding

Important input pairs:

~~~text
note=Caf%C3%A9      vs note=Caf%c3%a9
q=hello%20world     vs q=hello+world
q=%2F               vs q=/
a=1&b=2             vs b=2&a=1
role=user           vs role=user&role=admin
/a%2Fb              vs /a/b
/orders             vs /orders/
~~~

**Raw profile:** strings differing textually per contract yield different MACs if the old signature is kept. **Canonical URI profile:** certain variants may be defined as equivalent; the mandatory requirement is that verifier, router, authorization, and handler **interpret the same operation/resource**. Tests must enforce explicit expected policies rather than blindly asserting 401 on every alias.

### 12.2. Parser Fuzzing and Strict Decoding

Also generate:

- Invalid percent escapes (`%`, `%Z1`), encoded nulls, double-encoded slashes/dots.
- Duplicate HMAC headers, blank signatures, unexpected whitespace, oversized MACs.
- Unpadded Base64, MIME newlines, mixed Base64URL alphabets, non-canonical trailing bits.
- Lower/uppercase hex, odd-length hex, non-hex characters.
- Malformed UTF-8, invalid surrogates from producers, Unicode combining marks.
- Gzipped bodies, trailing JSON newlines, variant serializations, untrusted `Content-Length`.

Run malformed/fuzz traffic only in authorized environments, never flooding production gateways or real partner endpoints. Ensure memory, CPU, and metric cardinality remain bounded.

## 13. Spring Security: Where Does Encoding/Verification Happen?

A sound pipeline:

~~~text
HTTP server / proxy trust checks
   ↓
Route matcher + input/header size limits
   ↓
Read signed fields per canonical contract
   ↓
Capture/stream exact body bytes with bounds
   ↓
Lookup key ID → secret bytes + key/profile policy
   ↓
Construct canonical bytes using fixed encoding
   ↓
Decode signature using strict expected variant
   ↓
Compute HMAC and compare bytes
   ↓
Validate freshness, atomically claim nonce
   ↓
Create authenticated principal
   ↓
Spring Security authorization → business handler
~~~

**Authentication vs authorization:** HMAC verifies a request was signed using the secret of a valid client/key record. Permissions like `orders:write` or resource/tenant ownership must come from trusted data and be checked at the authorization layer. A valid signature does not imply valid permissions.

**Header duplication:** a header `X-Signature` appearing twice must not let the filter read the first value while a proxy/library reads the last. Enforce singleton rules and reject duplicates per contract. Do the same for key ID, timestamp, nonce, and version.

**Failure semantics:** bad MAC or malformed credentials typically return 401 per contract; malformed paths may return 400/404; unavailable key/nonce stores should fail closed, typically 503; properly authenticated principals lacking permissions return 403. Never invoke the controller and only return 401 afterward.

**Filter coverage:** route aliases, trailing slashes, encoded paths, or gateway rewrites must never cause a Spring Security matcher to skip HMAC while the handler still executes.

## 14. Encoding, Timestamp, Nonce, and Key Rotation

Proper encoding **does not stop replay**. A validly signed request can be replayed verbatim within the timestamp window.

Therefore:

- Timestamps must have clear grammar and precision (e.g., UTC ISO-8601 with `Z`), be signed, and be verified against a trusted server clock.
- Nonces must have fixed grammar, length, and encoding (e.g., ASCII token or UUID text) and also be included in MAC input.
- Once MAC passes and key/principal are resolved, claim the nonce **atomically** within the verified scope (e.g., Redis `SET ... NX PX`).
- If the nonce store is unavailable, never let requests pass by "skipping the check"—fail closed.
- When switching signature profiles or key encodings, audit the nonce namespace **across versions** so replays across profiles are not accidentally permitted.
- Key rotation must separate `keyId`, secret bytes, secret textual encoding, and profile. K1/K2 can overlap as active, while revoked keys must be rejected per policy.

**A subtle bug:** the secret manager switches configuration from hex to Base64 while code still calls `HexFormat.parseHex`, triggering mass 401s. Conversely, implementing "try decoding hex, if that fails try Base64" without explicit metadata hinders auditing and creates ambiguity. Version the secret schema, bind one fixed codec per key record, and test rotation before rollout.

### 14.1. Nonce String or Nonce Bytes?

If a protocol transmits `X-Nonce: nonce-enc-001`, it can define the nonce as an ASCII token and sign its **literal string bytes** in canonical form. If a protocol sends Base64URL-encoded random nonce bytes, decide whether the canonical field contains:

1. Strictly canonicalized raw Base64URL text, or
2. Decoded nonce bytes placed into a length-prefixed binary canonical format.

The two are not equivalent. Never let an SDK sign the text while the verifier signs decoded bytes. Test both nonce reuse and non-canonical Base64 encodings of a nonce.

## 15. Which Encoding Changes Require a New Version?

Several changes break compatibility even when the HMAC primitive remains SHA-256:

| Change | Breaks Old Signatures? | Recommendation |
|---|---|---|
| Canonical UTF-8 → platform charset | Potentially | Never change arbitrarily; keep UTF-8 |
| LF → CRLF | Yes | New profile version if genuinely required |
| Raw query → sorted canonical query | Yes | Version + golden vectors |
| Raw path → decoded path | Yes, and risks security mismatches | Evaluate threat model, test proxy/routing |
| Body SHA-256 lowercase hex → Base64 text | Yes | Version canonical profile |
| Standard padded Base64 → unpadded Base64URL | Changes wire format; MAC bytes unchanged | Version wire profile/parser |
| Secret storage Base64 → hex decoding to identical bytes | No, provided all systems receive **identical secret bytes** | Schema/key metadata migration, test decoding |
| HMAC-SHA256 → HMAC-SHA512 | Yes | New profile, MAC length/secret policy/tests |
| Changing log format/metrics only | Should not | Do not touch canonical signing logic |

Never call `Mac.getInstance(clientHeader)` or try multiple codecs/algorithms until one matches. Clients may declare a profile version, yet the server must validate against an allowlist/policy attached to the key record—never falling back to weaker/older algorithms when a newer profile's MAC fails.

### 15.1. Plan for Rolling Out a New Version

1. Publish the V2 contract specifying charset, URI rules, body digest, and MAC output encoding.
2. Release **golden vectors for V1 and V2**, covering non-ASCII/encoding edge cases.
3. Issue new keys/profiles and per-client server policies without reusing old secrets outside allowed profile/key lifecycles.
4. Run cross-language SDK tests, gateway E2E, negative tests, and multi-replica replay tests.
5. Provide a bounded overlap window; track adoption using the **parsed** profile enum, not raw headers.
6. Switch clients to `v2-required` and verify **mathematically valid V1 MACs are rejected**.
7. Retire V1, revoke/disable legacy keys, and verify all regions stop accepting them.

**Never roll back** by re-enabling revoked keys or dropping signed fields merely to lower 401 counts.

## 16. Minimum Pre-Production Contract Test Matrix

| Case | Setup | Expected Outcome |
|---|---|---|
| V1 golden vector | Hex-decoded secret, UTF-8 body, raw query | Base64 HMAC matches literal |
| Base64 secret config | Decodes to identical 32 bytes as hex | MAC unchanged |
| Secret used as raw text | `getBytes` on Base64 config | MAC fails, never silently accepted |
| Base64URL instead of Base64 header | Same MAC bytes, wrong wire format | Rejected under V1 |
| Base64 missing padding | Valid alphabet, missing `=` | Rejected under strict V1 |
| Truncated MAC | 31/16 bytes instead of 32 | Rejected |
| Different body serialization | Changed field order/Unicode escapes | MAC fails when raw body is signed |
| CRLF or trailing LF in canonical | Alters canonical bytes | Golden vector mismatch |
| Query percent-encoding changed | Keep old signature, send altered query | 401 in raw mode |
| Duplicate query parameter | Parser sees multiple values | Reject/verify fully per contract |
| Encoded slash/dot path | Test via gateway | Never verify operation A and execute B |
| Duplicate signed header | Two distinct values | Rejected; no parser confusion |
| Malformed UTF-8 | Invalid text field | Strict reject, no silent replacement |
| Expired timestamp | Valid MAC, stale timestamp | 401 freshness, does not reach handler |
| Replay same nonce | Valid MAC, resent | Atomic reject, no side effects |
| New/revoked key | Correct secret, different policy | Accepted/rejected per lifecycle |
| Valid HMAC lacking scope | Read-only principal on write route | 403, no side effects |
| Key/nonce store unavailable | Staging fault injection | 503/fail closed |
| V2-required receives V1 | Valid V1 MAC | Rejected, no downgrade |

**Crypto-only tests are insufficient.** Run real HTTP tests through the security chain and actual gateway, asserting both **response status and zero handler/DB/event side effects** on rejected requests. A 401 caused by reusing a nonce proves nothing about encoding: when testing query/body mutations, use a fresh nonce and valid timestamp.

## 17. Monitoring and Diagnosing Encoding Failures

Useful signals:

- `signature_invalid` spikes by **route ID and profile enum**, especially right after gateway/SDK deploys.
- `timestamp_invalid`, `nonce_replay`, `key_not_found`, and `key_store_unavailable` **distinguished internally**.
- Accepted/rejected/unavailable counts and p95/p99 HMAC duration by route/profile.
- Strict Base64/hex decoder failures or malformed query/body rates above baseline.
- Discrepancies across replicas/regions and between HTTP/1.1 ↔ HTTP/2 across hops.

**Never put** raw `X-Key-Id`, full signatures, secrets, canonical bytes, nonces, body hashes, raw URIs/queries, IPs, or request IDs into metric labels. They are potentially sensitive and cause high cardinality. Use bounded enums; for deep debugging, use **synthetic golden vectors** and access/retention-controlled logs.

### 17.1. Triaging 401s After an SDK/Gateway Change

Check in order:

1. **Key bytes:** did the secret manager issue Base64 or hex? Did the server decode properly? Is the key ID/profile still active?
2. **Canonical grammar:** method, domain prefix, line count, LF/CRLF, trailing newline, UTF-8 BOM?
3. **Public URI:** which raw path/query did the client sign; did the gateway percent-decode, sort, collapse slashes, or rewrite?
4. **Headers:** header name/value normalization, duplicates/whitespace, and signed header list?
5. **Body:** did exact bytes change via JSON re-serialization/gzip/charset/streaming?
6. **MAC output:** standard vs URL Base64, padding, invalid chars, decoded length 32/64?
7. **Freshness/replay:** client clock/NTP, timestamp format, and whether the nonce was already claimed by an earlier attempt?
8. **Authorization:** if MAC passed yet 403 returned, inspect scope/resource rather than touching the signer.

Compare **golden-vector body SHA-256, canonical byte count, and expected HMAC** step by step. There is no need to dump raw secrets or production request payloads into general logs.

## 18. Architecture Decision Record: Documenting Encoding Choices

A concise ADR prevents SDK, gateway, and server developers from inventing divergent interpretations:

~~~yaml
decision_id: ADR-HMAC-ENCODING-001
status: Accepted
signature_profile: HMAC-V1
secret:
  canonical_type: opaque_random_bytes
  key_size_bytes: 32
  at_rest_text_format: base64_standard_padded
canonical_request:
  charset: UTF-8
  bom: forbidden
  line_separator: LF
  trailing_line_separator: forbidden
  path: trusted_public_raw_path
  query: trusted_public_raw_query_or_empty_without_question_mark
  body_digest: SHA-256_lowercase_hex_of_exact_body_bytes
  unicode_normalization: none_for_raw_path_query
  field_format: validated_ascii_for_metadata
signature:
  primitive: HmacSHA256
  output_bytes: 32
  header: X-Signature
  encoding: base64_standard_padded
  whitespace: forbidden
  alternative_encodings: rejected
security:
  timestamp: signed_utc
  nonce: signed_atomically_claimed_after_valid_mac
  key_policy: server_owned
  authorization: separate_from_authentication
verification:
  golden_vectors: required
  gateway_end_to_end: required
  cross_language_sdk_tests: required
~~~

**This is an illustrative ADR, not workspace metadata to generate.** In real projects, formalize the decision through appropriate review and publish test vectors using dummy secrets. If a canonical mismatch emerges between SDK and backend, fix the **contract or implementation**—never blindly accept multiple encodings to mask the bug.

## 19. Pre-Release Encoding Decision Checklist

- [ ] Secrets are provisioned as **random bytes**; Base64/hex are strictly storage/transport encodings with explicit metadata.
- [ ] Base64 is never treated as encryption; real secrets never appear in URLs, logs, or tests.
- [ ] Canonical grammar is complete: version, signed fields, order, missing values, LF/no trailing newline, UTF-8 without BOM.
- [ ] Text metadata enforces format/length/charset/CRLF rules; delimiter injection is prevented.
- [ ] Unicode normalization is specified (or explicitly disabled); NFC/NFD is never silently altered outside the contract.
- [ ] URI policy specifies raw public path/query vs canonical/logical target, including `%2F`, `%20`, `+`, and duplicate params.
- [ ] Gateway sanitizes forwarded metadata, keeping signed targets bound to effective handlers.
- [ ] Signed headers define canonical names/values, singleton/duplicate policy, and the signed-header list.
- [ ] Body SHA-256 is computed over **exact bytes**; JSON is never parsed/re-serialized; downstream body remains readable.
- [ ] Exactly **one** MAC output encoding is chosen per profile: standard Base64, Base64URL, or hex.
- [ ] Decoders are strict: alphabet, padding, canonical re-encoding, and MAC byte length.
- [ ] MACs are compared at byte level; timing/lookup differences do not form detailed oracles.
- [ ] HMAC version is inside canonical/domain data and governed by server key policy.
- [ ] Timestamp and nonce are signed, and nonces are claimed atomically after valid MAC; store failures fail closed.
- [ ] Key rotation/revocation/tenant isolation are verified; profiles/keys never silently fall back.
- [ ] HMAC handles authentication; **authorization checks permissions** afterward.
- [ ] Independent golden vectors exist covering Unicode + raw query + body digest + expected MAC.
- [ ] Negative tests cover wrong charset, line endings, Base64 variants/padding, URI normalization, headers, and body.
- [ ] Integration tests run through Spring Security and real proxies/HTTP versions asserting zero side effects.
- [ ] Metrics/logs use bounded enums and never expose secrets, raw signatures, nonces, or PII.

## 20. Conclusion

**Choosing encoding** for HMAC is a decision about the **byte-level semantics** of the entire protocol, not merely picking `Base64.getEncoder()` on the last line. A trustworthy design isolates five decisions: **secret bytes**, **UTF-8 canonical text**, **raw/canonical URI**, **exact body bytes/digest**, and **MAC wire encoding**. Every conversion requires explicit formatting, versioning, test vectors, and invalid-input policies.

Only when client, gateway, and server produce **identical canonical bytes and identical HMAC bytes**—while timestamps/nonces block replays, key rotations preserve secret integrity, authentication does not grant authorization, and failures **fail closed**—does the system achieve its goal. With HMAC, **"looking alike" is not enough—the bytes must be exact, and the policy must be exact.**
