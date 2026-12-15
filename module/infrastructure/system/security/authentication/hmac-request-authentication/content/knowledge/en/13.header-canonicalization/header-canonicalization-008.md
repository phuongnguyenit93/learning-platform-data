# Content-Type Header in Canonical Requests: Protecting HTTP Body Interpretation with HMAC

> **Chapter:** Header canonicalization  
> **Lesson:** Content-Type header  
> **Context:** HTTP request authentication using HMAC with a shared secret. Client and server construct a canonical request from method, URI, signed headers, and/or body per signing contract, then verify signatures, prevent replay via timestamp/nonce, manage key rotation, and enforce authorization. This lesson focuses on **how to select, normalize, and sign the `Content-Type` field** so the verifier and application execute on the same authenticated representation.

## 1. What Is Content-Type and Why Does It Relate to Signatures?

`Content-Type` is an **HTTP field describing the media type of the representation content** sent in a message. It typically informs the server whether the body should be interpreted as JSON, plain text, form-urlencoded, multipart, or binary data.

Example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"ORD-42","amount":100000}
```

If an API changes the header to `Content-Type: application/x-www-form-urlencoded` while keeping the same body, the backend might pick a **different parser**, causing different behavior or rejecting the request. The exact same byte sequence does not guarantee the same **application semantics** under two different Content-Types.

In HMAC request authentication, we want the signature to bind the **exact bytes and metadata determining how the request is processed**:

```text
bodyDigest = SHA256(rawBodyBytes)

canonicalRequest = METHOD
                || canonical URI
                || canonical signed headers (including content-type)
                || bodyDigest
                || metadata signed per contract

tag = HMAC-SHA256(sharedSecret, bytesToSign(canonicalRequest))
```

In systems handling POST/PUT/PATCH with bodies, `Content-Type` is commonly one of the headers worth putting into the **signed headers** set, alongside method, URI, body digest, timestamp, and nonce.

**Key point:** Signing the body **without signing how the backend interprets the body** can leave a gap. Signing Content-Type **without signing the body** also fails to protect payload contents. Both must be considered together.

## 2. Structure of Content-Type

Per HTTP Semantics, a `Content-Type` value consists of a **media type** and **parameters**:

```text
Content-Type: type/subtype; parameter=value; parameter2=value2
```

Examples:

| Content-Type | Common meaning | What to remember when signing |
| --- | --- | --- |
| `application/json` | JSON content. | `application/json` does not define a `charset` parameter in JSON's registration (RFC 8259); many environments still recognize `charset=UTF-8`, yet a signing contract should not guess handling implicitly. |
| `text/plain; charset=utf-8` | Plain text with specified charset. | Charset can affect how body bytes decode into text. |
| `application/x-www-form-urlencoded` | Form content. | Form parsers can turn `+` into spaces and handle duplicate keys per specific rules. |
| `multipart/form-data; boundary=ABC123` | Multi-part body separated by boundary. | `boundary` must match the body and has a **case-sensitive value**. |
| `application/octet-stream` | Arbitrary byte content. | Never coerce binary bytes into text before computing body hash. |
| `application/problem+json` | JSON representation for problem details. | The `+json` suffix is part of subtype; specific media types must be permitted by the API. |

### Field Name and Field Value Are Two Different Things

- **Header name** is case-insensitive in HTTP: `Content-Type`, `content-type`, and `CONTENT-TYPE` refer to the same field name.
- **Media type `type/subtype`** is compared case-insensitively per media type rules; for instance, `Application/JSON` and `application/json` represent the same type/subtype at the media type layer.
- **Parameter names** are also generally case-insensitive per media type syntax.
- **Parameter values** **must not be arbitrarily lowercased**. Some values and syntaxes like multipart `boundary` carry case-sensitive meaning; values containing quotes, semicolons, or escapes require a standards-compliant parser.
- Whitespace around `;` and `=`, quotes enclosing parameters, and parameter ordering can create **multiple different representations** that media type parsers consider equivalent, which does not mean an application may rewrite them arbitrarily before signing.

Example:

```http
Content-Type: multipart/form-data; boundary=AaB03x
```

If a canonicalizer executes `value.toLowerCase(Locale.ROOT)`, it turns `AaB03x` into `aab03x`. Since the body uses the original boundary, information has been altered. This is not safe canonicalization.

**Never run `String.toLowerCase()` over the entire Content-Type value.** Normalizing type/subtype or parameter names should only be performed **after proper syntax parsing** and where the contract proves it does not change meaning.

## 3. What Does Canonicalizing an HTTP Header Mean?

In an HMAC signing contract, a **canonical header** is a rule-governed representation of fields included in the signed data. Example of a self-defined contract:

```text
Header name:      content-type
Canonical value:  application/json
Signed line:      content-type:application/json
```

Three levels must be distinguished:

1. **HTTP normalization:** handling case-insensitive field names, whitespace outside field values per HTTP semantics, and how HTTP versions represent headers.
2. **Media-type normalization:** interpreting type/subtype and parameters per standard syntax, if the contract chooses to sign **media type semantics** rather than the validated raw representation.
3. **Signing serialization:** specifying exact field ordering, `:`, `\n`, line endings, encoding, and concatenation with method/URI/body digest.

A common mistake is trying to do all three with:

```java
String canonical = rawHeader.trim().toLowerCase();
```

This fails to handle duplicate headers, does not understand parameter syntax, can break `boundary`, and implicitly relies on raw data already transformed by gateways/frameworks.

### Two Design-Valid Strategies

| Strategy | Method | Pros | Requirements / trade-offs |
| --- | --- | --- | --- |
| **Strict canonical form** | Accept only an exact list of specified Content-Type strings, e.g., exact `application/json`. | Easy to audit, minimal parser ambiguity, produces stable signing bytes. | Clients must use the exact allowed form; other valid variants may be rejected. |
| **Grammar-aware semantic normalization** | Parse media type and parameters with a compliant parser; normalize **only components with equivalence rules**, then serialize to one unique form. | Supports diverse representations from clients/frameworks. | Must handle quoted strings, escapes, duplicate parameters, charsets, boundaries, and align with backend parser. |

**There is no single canonical Content-Type suitable for every API.** For an internal API accepting only JSON, choosing **strict canonical form** is usually simpler and lower-risk. For multipart uploads or multiple media types, deeper design is needed instead of a blanket lowercase call.

## 4. Which Fields Are Actually Signed?

Suppose a client sends:

```http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: 7d6ab4099e6f4f80b19d0c152c56a4af
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"orderId":"ORD-42","amount":100000}
```

This is a **custom HMAC protocol** example. Timestamp, nonce, and signature are illustrative data, not to be reused in production.

A signing contract might require:

| Component | Protection method | Rationale |
| --- | --- | --- |
| `POST` | Sign method per allowlist. | Prevent reusing one method's tag for another method. |
| `api.example.test` | Sign authority when it affects service/tenant. | Prevent switching virtual hosts or unprotected processing targets. |
| `/v1/orders` and `currency=VND` | Canonicalize and sign path/query. | Bind endpoint, resource, and parameters. |
| `content-type:application/json` | **Sign exact canonical form.** | Bind **parser/representation type** to request. |
| `x-key-id:merchant-42-k2` | Sign key ID metadata and look up registry. | Prevent swapping key ID without changing signing input. |
| `x-timestamp:...`, `x-nonce:...` | Sign anti-replay metadata. | Prevent tampering with freshness/replay data. |
| `SHA256(rawBodyBytes)` | Include digest in canonical request then protect with HMAC. | Detect altered body bytes. |
| `X-Signature` | **Excluded from signing input** of this custom scheme. | Signature is the HMAC output, avoiding circular dependency. |

**A valid signature over Content-Type does not authenticate the caller without an appropriate shared secret.** The server must select the key by key ID from a trusted registry, check credential status, rebuild the signing input, and compare tags.

### Canonical Request Example

The illustrative `HMAC-SHA256/v1` contract takes the form:

```text
canonicalRequest =
    METHOD + "\n"
    + AUTHORITY + "\n"
    + CANONICAL_PATH + "\n"
    + CANONICAL_QUERY + "\n"
    + CANONICAL_SIGNED_HEADERS + "\n"
    + SIGNED_HEADER_NAMES + "\n"
    + LOWERCASE_HEX_SHA256_RAW_BODY

bytesToSign = UTF8("HMAC-SHA256/v1\n" + canonicalRequest)

tagBytes = HMAC-SHA256(secretBytes, bytesToSign)
```

For the sample request, the canonical string looks like:

```text
POST
api.example.test
/v1/orders
currency=VND
content-type:application/json
x-key-id:merchant-42-k2
x-nonce:7d6ab4099e6f4f80b19d0c152c56a4af
x-timestamp:1795800000
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_EXACT_BODY_BYTES>
```

`<SHA256_HEX_OF_EXACT_BODY_BYTES>` is a placeholder, not an actual digest. When signing, replace it with the 64-character lowercase hex SHA-256 of the **exact body bytes** to be sent and verified.

Lines are joined by **LF** (`\n`), with no trailing LF; canonical header names are lowercase; line order and header names **are specified by the contract**. Do not blindly copy this shape to accept arbitrary URI forms or arbitrary media types without specifying percent-encoding, duplicate queries, field whitespace, and supported values.

## 5. Dangerous Mistakes When Canonicalizing Content-Type

### 5.1. Omitting Content-Type While Signing the Body

Suppose the signer only computes:

```text
HMAC(secret, method + path + SHA256(rawBodyBytes))
```

omitting Content-Type. If the same body bytes can be decoded by the API via **multiple parsers** depending on Content-Type, an attacker can alter the header **without breaking HMAC**.

This can change field mapping, validation, default values, or content processing. Not every body is accepted by both parsers; real-world risk depends on the API. Yet in a sound request auth contract, data **governing how content is executed** should not be arbitrarily modifiable outside the signature.

### 5.2. Signing Content-Type Without Signing the Body

```text
HMAC(secret, "POST" + "/v1/orders" + "application/json")
```

This signature does not bind `{"amount":100000}`. Attackers can alter the body (absent other protections) while the tag stays valid. **Content-Type and body digest are two separate layers of binding.**

### 5.3. Lowercasing the Entire Value

```java
String unsafe = contentType.toLowerCase();
```

Especially severe with:

```text
multipart/form-data; boundary=Boundary-XYZ
```

`Boundary-XYZ` is case-sensitive and must match the delimiter inside the raw multipart body. Lowercasing destroys information. Beyond boundary, other parameters can have case-sensitive values per media type registrations.

### 5.4. Naive String Splitting by `;` or `,`

Example with a quoted-string parameter:

```http
Content-Type: application/example; profile="part;one"
```

`profile` here is an illustrative parameter, not an assertion that this media type is supported by applications. A `;` **inside a quoted value** is not a new parameter separator. Similarly, a `,` inside a quoted string does not allow a naive parser to split Content-Type into a list of multiple media types.

A proper parser must understand token syntax, quoted-strings, escaping, and parameter semantics. For a system accepting only JSON, **writing a generic parser is unnecessary**; tightly restricting supported syntax is safer.

### 5.5. Accepting Duplicate Header Names or Ambiguous Merging

```http
Content-Type: application/json
content-type: application/x-www-form-urlencoded
```

These are **two fields with the same name according to HTTP**, not two different names. Some layers may take the first value, some the last, or comma-join values.

`Content-Type` is not designed as a list of multiple media types. For HMAC request auth, **reject multiple occurrences or ambiguous multi-values**, rather than picking one value at the verifier while letting the backend use another.

**Note:** `request.getHeader("Content-Type")` or `getFirst(...)` is usually insufficient to detect duplicates. Use HTTP adapter header access that inspects **all occurrences** or reject duplicates at ingress before merging.

### 5.6. Adding a Default Content-Type After Signing

An HTTP client library might auto-attach `Content-Type: application/json`, append `charset`, or swap `application/json` for a variant when serializing the request. If the client computes HMAC **before** the library finalizes request headers, the server will observe a different signing input.

Principle: **freeze method, URI, signed headers, and body bytes before signing**; after signing, do not modify those fields. If the library uses middleware/interceptors that alter headers, place the signer at the right stage and write integration tests on real requests.

### 5.7. Inferring Content-Type from Body When Missing

A POST with a body is **not always required** to have a Content-Type in every HTTP scenario. However, an API may **require** Content-Type for secure verification.

If the contract mandates `Content-Type: application/json` and the header is missing, the verifier **must reject**, never defaulting to JSON and signing while the backend applies another rule. If an API allows absent Content-Type, clearly define an **absence marker** and ensure the backend interprets it the exact same way.

## 6. Parameters, Charset, and Multipart Boundary

### 6.1. `charset` Can Change Text Decoding

For example:

```http
Content-Type: text/plain; charset=utf-8
```

and:

```http
Content-Type: text/plain; charset=iso-8859-1
```

can decode the **same byte sequence** into different text. In an HMAC-authenticated API, if the backend supports multiple charsets, **`charset` must be bound into signed data under exact rules**.

For an API accepting only UTF-8, the simplest path is defining **one canonical form**:

```text
text/plain; charset=utf-8
```

and rejecting variants outside the contract, or parsing into media type + charset and serializing per an agreed rule.

**For JSON:** RFC 8259 defines no `charset` parameter for `application/json` and requires JSON exchanged between open systems to use UTF-8. Even though frameworks might accept `application/json; charset=UTF-8`, custom signing contracts should specify whether to accept or reject it, **never automatically treating all variants as identical**.

### 6.2. Multipart `boundary` Is Not Arbitrary Metadata

For file uploads:

```http
POST /v1/files HTTP/1.1
Content-Type: multipart/form-data; boundary=AbC_123

--AbC_123
Content-Disposition: form-data; name="file"; filename="a.txt"
Content-Type: text/plain

hello
--AbC_123--
```

This example simplifies display; valid multipart on the wire requires proper CRLF per MIME format. The key point is that **the boundary in the header must match the boundary in the body**. Both casing and delimiters can determine parsing success.

When an application signs multipart requests:

- Do not lowercase `boundary`.
- Do not rewrite boundary after hashing the body.
- Do not parse multipart into an object list and re-serialize to compute body hash if the contract signs **raw body bytes**.
- Check charsets/contents of each part if business logic relies on them; part headers live **inside the multipart body** and are thus byte-protected by the body digest.
- Specify clearly whether Content-Type is the raw header value signed or the canonicalized output of a verified media-type parser.

In real products, HTTP multipart clients commonly **auto-generate boundaries**. Therefore, finalize both body and corresponding Content-Type **before computing HMAC**, never signing a dummy header with a placeholder boundary and letting the library substitute another boundary.

### 6.3. Duplicate Parameters and Quoted Values

Example:

```http
Content-Type: text/plain; charset=utf-8; charset=iso-8859-1
```

This is a media type with duplicate parameter names, creating room for divergent interpretation across layers. For HMAC, **reject duplicate parameters** per media type grammar, especially when they alter parser behavior.

Variants:

```text
text/plain; charset=utf-8
text/plain;charset=UTF-8
text/plain; charset="utf-8"
```

may be viewed as equivalent by some parsers. If the signing contract uses strict canonical form, only **one form** is permitted. If supporting semantic normalization, build an exact parser and verify the server/backend applies identical semantics. Do not merely strip quotes or spaces with `replaceAll`.

## 7. Designing a Strict `CONTENT-TYPE-V1` Contract

To stay focused on the lesson, we define an **illustrative** contract for an internal API. It is **stricter than general HTTP** and unsuitable verbatim for systems needing many media types.

Rules:

1. The illustrated endpoint is `POST /v1/documents` and **requires exactly one Content-Type field**.
2. At HTTP ingress, field names are compared case-insensitively. **Reject any duplicate occurrences**; including `Content-Type` and `content-type`.
3. Reject comma-merged values, CR/LF/control characters, empty values, or values exceeding length limits; never pick the first element arbitrarily.
4. Accept only **three exact strings**:
   - `application/json`,
   - `application/octet-stream`,
   - `text/plain; charset=utf-8`.
5. Do not rewrite media types or arbitrarily lowercase/trim: the HTTP adapter must determine the field value after handling appropriate HTTP syntax; the application compares against the **canonical allowlist** on that value. Valid variants outside the allowlist are rejected.
6. Canonical line format is `content-type:<canonical-value>`, with no spaces around `:`.
7. The name `content-type` appears in `SIGNED_HEADER_NAMES` exactly once and in the contract-specified order.
8. The contract also signs method, authority, path/query, key ID, timestamp, nonce, and SHA-256 of raw body bytes.
9. `X-Signature` is an output and **is not part of the canonical input itself**. Signature version is bound inside `stringToSign`.
10. If `multipart/form-data` is needed later, add a **contract with its own parser and tests** rather than arbitrarily admitting `boundary` in current code.

| Input HTTP value | `CONTENT-TYPE-V1` | Reason |
| --- | --- | --- |
| `application/json` | **Accept** | Matches published canonical form. |
| `APPLICATION/JSON` | Reject | Although media types compare case-insensitively, contract requires one wire canonical form. |
| `application/json; charset=UTF-8` | Reject | Contract forbids this parameter; prevents client/backend divergence. |
| `text/plain; charset=utf-8` | **Accept** | Single canonical form for text/UTF-8. |
| `text/plain;charset=utf-8` | Reject | Does not match canonical string (missing space per contract). |
| `text/plain; charset="utf-8"` | Reject | Quoted representation outside strict allowlist. |
| `application/octet-stream` | **Accept** | Permits binary body. |
| `multipart/form-data; boundary=ABC123` | Reject | Contract does not yet support multipart; must be designed separately. |
| `application/json, text/plain` | Reject | Content-Type is a single-valued field in contract. |
| Missing or repeated header | Reject | No single deterministic value to sign and parse. |

**Why not use `trim()` on all values?** The HTTP layer may already handle OWS (optional whitespace) around field values per HTTP semantics. The contract must specify **which exact layer does that**. After receiving a field value properly normalized by the adapter, the illustrative code **does not modify it further**. Avoid situations where the client signs one string, the verifier trims differently, and the backend parses another way.

**Why doesn't this contract auto-"improve" every Content-Type?** The advantage of a strict contract is predictability. It does not claim rejected media types/representations are invalid under HTTP.

## 8. Java 17+: Signing and Verifying Content-Type Under Strict Contract

The example compiles on **Java 17+** using zero external libraries beyond the JDK. It verifies:

- Exactly **one Content-Type field value**.
- The field value belongs to the `CONTENT-TYPE-V1` allowlist.
- Canonical request puts `content-type:<value>` in signed headers with required metadata.
- HMAC-SHA256 signs body digest and headers; changing Content-Type even while **keeping body bytes identical** yields a different tag.
- Duplicate or unsupported Content-Type is rejected.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.List;
import java.util.Set;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedContentTypeDemo {
    private static final Set<String> ALLOWED = Set.of(
            "application/json",
            "application/octet-stream",
            "text/plain; charset=utf-8");

    private static final HexFormat HEX = HexFormat.of();

    private SignedContentTypeDemo() {}

    // values: ALL occurrences of Content-Type collected by HTTP adapter
    // by case-insensitive name, before selecting first/last value.
    // Adapter/ingress must reject duplicates immediately if parser merged
    // and lost original occurrence count.
    public static String canonicalContentType(List<String> values) {
        if (values == null || values.size() != 1) {
            throw new IllegalArgumentException(
                    "Require exactly one Content-Type field");
        }

        String value = values.get(0);
        if (value == null || value.length() > 80
                || !ALLOWED.contains(value)) {
            throw new IllegalArgumentException(
                    "Unsupported or noncanonical Content-Type");
        }
        return value;
    }

    public static String canonicalRequest(
            List<String> contentTypeValues,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        String contentType = canonicalContentType(contentTypeValues);
        // Simulates POST to fixed route; keyId/time/nonce values here
        // are test fixtures. Production must validate grammar, sizes,
        // path/query, and duplicate headers at the HTTP boundary.
        String bodyHash = HEX.formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));

        return String.join("\n",
                "POST",
                "api.example.test",
                "/v1/documents",
                "",  // Empty canonical query, keep empty line per contract.
                "content-type:" + contentType,
                "x-key-id:" + keyId,
                "x-nonce:" + nonce,
                "x-timestamp:" + timestamp,
                "content-type;x-key-id;x-nonce;x-timestamp",
                bodyHash);
    }

    public static byte[] sign(
            byte[] secret, String canonical)
            throws GeneralSecurityException {

        String stringToSign = "HMAC-SHA256/v1\n" + canonical;
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(stringToSign.getBytes(StandardCharsets.UTF_8));
    }

    private static void expectRejected(List<String> values) {
        try {
            canonicalContentType(values);
            throw new AssertionError("Must reject: " + values);
        } catch (IllegalArgumentException expected) {
            // Expected for intentionally invalid test cases.
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Demo key, not production.

        byte[] body = "{\"amount\":100000}"
                .getBytes(StandardCharsets.UTF_8);
        String keyId = "merchant-42-k2";
        String timestamp = "1795800000"; // Test fixture only.
        String nonce = "7d6ab4099e6f4f80b19d0c152c56a4af";

        String jsonCanonical = canonicalRequest(
                List.of("application/json"),
                keyId, timestamp, nonce, body);
        byte[] validTag = sign(secret, jsonCanonical);

        // Server tries rebuilding over the exact same verified bytes.
        byte[] expectedTag = sign(secret, canonicalRequest(
                List.of("application/json"),
                keyId, timestamp, nonce, body));
        if (!MessageDigest.isEqual(validTag, expectedTag)) {
            throw new AssertionError("Valid signature did not match");
        }

        // Body unchanged, yet Content-Type changed -> tag must differ.
        byte[] changedTypeTag = sign(secret, canonicalRequest(
                List.of("text/plain; charset=utf-8"),
                keyId, timestamp, nonce, body));
        if (MessageDigest.isEqual(validTag, changedTypeTag)) {
            throw new AssertionError("Changed Content-Type was accepted");
        }

        // Duplicate or non-canonical headers are rejected.
        expectRejected(List.of("application/json",
                               "text/plain; charset=utf-8"));
        expectRejected(List.of("APPLICATION/JSON"));
        expectRejected(List.of("application/json; charset=UTF-8"));
        expectRejected(List.of("application/json, text/plain"));
        expectRejected(List.of());

        System.out.println("PASS: signed Content-Type canonicalization");
        System.out.println("HMAC tag length: " + validTag.length);
    }
}
```

### Limitations of the Example

**This is one component of a signing pipeline, not a production HTTP security filter.** It does **not** directly read HTTP headers or ensure a framework preserved duplicate header names. The HTTP adapter must:

- Receive **all Content-Type field occurrences**, never calling `getFirst` before duplicate checks.
- Compare header names case-insensitively, preventing bypasses via differently cased `CONTENT-TYPE`.
- Reject CR/LF, merged values, and invalid fields at the HTTP layer before passing to the example.
- Pass the **exact verified Content-Type** to the business parser; never swap parsers after signature verification.
- Verify signed method/path/query and metadata under the same contract.
- Ensure `rawBody` has exact bytes at the verification point, not re-serialized JSON output.
- Verify key ID/timestamp/nonce, credential status, anti-replay, and authorization outside the demo.

The code generates a **random secret solely for testing**. When verifying real requests, never generate a new secret per request; the server must fetch the matching secret or key handle from a credential registry by controlled key ID.

### Why Doesn't the Code Auto-Lowercase Parameter Names?

Because `CONTENT-TYPE-V1` deliberately supports **three exact literal values**, without implementing a general media-type parser. It guarantees predictability over allowed requests. If the API expands to `multipart/form-data` or accepts multiple equivalent representations, build a safe parser/serializer and backend-coupled tests, rather than adding `toLowerCase` to the code.

## 9. Content-Type and Body Bytes Through Proxies/Gateways

An HMAC request can traverse multiple hops:

```mermaid
flowchart LR
    C["Client: body + Content-Type + HMAC"] --> G["Gateway / reverse proxy"]
    G --> V["Verifier: canonical headers + body digest"]
    V --> A["Authorization"]
    A --> B["Business parser / handler"]
    R["Credential registry"] --> V
    N["Replay nonce store"] --> V
```

Some gateway/framework transformations:

| Change | What can happen to HMAC? | Safe decision |
| --- | --- | --- |
| Header name `Content-Type` to `content-type` | **Should not** change canonical value. | Compare field names case-insensitively, sign lowercase name per contract. |
| `application/json` to `application/json; charset=utf-8` | Strict contract sees different value; tag mismatches or rejects. | Preserve signed header or standardize tested semantic normalization. |
| Header stripped / proxy adds default | Signing input changes. | Reject when missing or sign post-transform at a contract-trusted point. |
| Gateway merges duplicate Content-Type | May conceal the field backend picks. | Reject duplicates before merging or at ingress holding raw field list. |
| Proxy alters `Content-Encoding: gzip` or auto-decompresses | Body bytes at verifier may differ from bytes client hashed. | Specify hash point, raw content encoding, sign needed metadata, and test end-to-end. |
| Gateway parses/re-serializes JSON | JSON whitespace/field order can change. | Avoid rewrites pre-verify if contract signs raw body; do not rely on logical JSON alone. |
| HTTP/1.1 to HTTP/2 | Different wire representation of headers. | Sign canonical semantic fields, not raw wire framing. |
| Middleware attaches Content-Type late post-signer | Client sends different data than signed. | Sign only after request is finalized. |
| Multipart upload regenerates boundary | Both header and body change. | Sign after multipart body/boundary is finalized. |

**Where to place the verifier?**

- **At the gateway before altering Content-Type/body:** the gateway sees the data to sign, verifies it, and passes the principal over an authenticated internal channel. The gateway must **strip client-declared principal headers** before setting trusted identity, and the backend must not be bypassable.
- **At the service behind the gateway:** the gateway must preserve signing inputs or pass original data **via a trusted, authenticated source** per contract. Do not rely on `X-Original-Content-Type`/`X-Forwarded-*` headers that clients can send directly unless stripped and protected by the gateway.

**System principle:** the verifier signing one Content-Type while the backend uses another Content-Type is a form of **parser differential**. HMAC protects only the exact bytes fed into HMAC; it does not automatically ensure every layer interprets them alike.

## 10. Content-Type, Content-Encoding, Accept, and Body Digest: Do Not Confuse Them

| Field | Question it answers | Signature relationship |
| --- | --- | --- |
| `Content-Type` | What media type is the content, which parser is needed? | Should sign if it affects body handling. |
| `Content-Encoding` | Has content coding like gzip been applied? | Should bind if affecting byte hashing/parsing; specify pre-/post-decoding hash. |
| `Accept` | Which response media type does client want? | Contract-dependent; sign if affecting security/semantics of returned result. |
| `Content-Length` | Framing/length info in certain HTTP versions. | Never treat as body digest; intermediaries can alter framing. |
| `Transfer-Encoding` | HTTP/1.1 message transmission method (e.g., chunked). | Do not mix chunk framing bytes into application content hash if contract signs message content. |
| `Content-Disposition` | Disposition metadata; common in multipart part headers. | When inside signed raw multipart body, part header bytes are protected via body digest. |

### Compute Body Hash Before or After Decompression?

No single answer suits every system. The contract must specify **representation bytes at the verification point**:

```text
HTTP transfer framing
     -> message content bytes (may still be gzip-encoded)
     -> content decoding (if application performs it)
     -> parsed object (JSON, form, multipart,...)
```

If the client signs **gzip-encoded bytes**, the server must also hash **gzip-encoded bytes** before decompression; if the client signs **decoded content bytes**, the server must use post-decoding bytes and ensure Content-Encoding is also bound, avoiding inconsistent layers.

For JSON, never parse into objects and `toString()`/re-serialize to compute SHA-256 when the contract specifies **raw body bytes**. Two JSON payloads with identical logical values can differ in whitespace, field order, or Unicode escaping, and hence have different digests.

### Empty Body and Absent Content-Type

`SHA256(empty byte array)` still has a valid digest:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Never replace it with an empty string if the contract mandates a SHA-256 digest line. Conversely, never auto-insert `Content-Type: application/json` on empty bodies when a request lacks the header and the contract permits absence. In `CONTENT-TYPE-V1` being studied, the endpoint requires **exactly one Content-Type**, even for empty bodies; that is an **API policy**, not a universal HTTP rule.

## 11. Protecting Against Replay, Key Rotation, and Authorization

Signing Content-Type is **part of authentication**, not the entire HMAC request auth system.

### 11.1. Timestamp and Nonce

A request with valid Content-Type, body hash, and HMAC tag can still be **replayed verbatim**. HMAC is deterministic and retains no usage history.

Typical server flow:

1. Validate HTTP syntax, Content-Type, and required signed headers; reject duplicates and unreasonable sizes.
2. Look up `X-Key-Id` in the registry to find the **right credential**, principal, secret/key handle, status, version, and environment.
3. Verify signed timestamp lies within the allowed window, e.g., `abs(nowSeconds - timestampSeconds) <= 300`.
4. Build the canonical request using the **actual validated Content-Type**, method, URI, signed headers, and body digest at the verification point.
5. Use `Mac.init(selectedKey)` to compute tag, decode/validate received tag format, compare using `MessageDigest.isEqual` after length check.
6. **Only after valid signature**, claim `(keyId, nonce)` via **atomic insert-if-absent** on a shared replay store across all instances; duplicate nonces must be rejected.
7. Assign principal from credential registry and enforce **authorization** for endpoint, tenant, resource, and operation.
8. Business service parses body using the **exact protected media type**, never switching parsers.

**Nonce TTL** must cover the entire interval a request with that timestamp remains accepted. With a symmetric ±300-second window, a future-timestamped request can remain valid for nearly 600 seconds from earliest receipt; a 300-second TTL from claim time can expire too early.

### 11.2. Key Rotation and Content-Type Policy

When a client rotates from `merchant-42-k2` to `merchant-42-k3`:

- Server looks up the exact key ID, checks credential validity, and uses the matching secret.
- `REVOKED` or `EXPIRED` old keys must be rejected even if HMAC still computes cleanly using the old secret.
- `CONTENT-TYPE-V1` contract can continue applying when only the secret changes; **key version** and **signing contract version** are distinct concepts.
- Java `Mac.reset()` **does not change the key**; changing secrets requires `init(newKey)` or a new `Mac` object.
- If an API version permits adding a new media type, evaluate signing/parser contract changes and perform a controlled rollout, rather than loosely accepting values just because the HMAC provider can sign arbitrary bytes.

### 11.3. Authentication Differs from Authorization

Example of merchant A validly signing:

```http
POST /v1/merchants/B/orders HTTP/1.1
Content-Type: application/json
X-Key-Id: merchant-A-k3

{"amount":100000}
```

A matching HMAC authenticates A's credential over the signed bytes. It **does not mean** A may create orders for B. Authorization must decide whether the authenticated principal has permission on the tenant/resource and action.

Content-Type canonicalization does not grant permissions, mitigate compromised credentials, or replace replay controls.

## 12. Test Suite for Content-Type in HMAC Request Auth

Test **client HTTP library**, **gateway**, **verifier**, and **business parser** across the real ingress path. Use test secrets/fixtures; never log production secrets, full signatures, or sensitive bodies.

| # | Test case | Expected outcome |
| --- | --- | --- |
| 1 | `Content-Type: application/json`, JSON body, valid HMAC tag. | Canonical header `content-type:application/json`, auth succeeds if other conditions hold. |
| 2 | Rename header to `content-type` keeping value identical. | Identical canonical name; tag unchanged. |
| 3 | Switch Content-Type from JSON to `text/plain; charset=utf-8` keeping old tag. | Signature mismatch when differing value is still allowlisted. |
| 4 | Switch to `application/x-www-form-urlencoded`. | Rejected by strict allowlist. |
| 5 | Switch to `APPLICATION/JSON`. | Rejected by strict contract despite media-type case-insensitivity rules. |
| 6 | Append `; charset=UTF-8` after `application/json`. | Reject because contract disallows that parameter. |
| 7 | `text/plain; charset=utf-8`. | Accept canonical form. |
| 8 | `text/plain;charset=utf-8` or quoted charset. | Reject noncanonical representation per contract. |
| 9 | Two `Content-Type` headers with identical values. | Reject duplicate, do not pick first value. |
| 10 | Two `Content-Type` headers with different values or different field casing. | Reject duplicate / parser ambiguity. |
| 11 | `Content-Type: application/json, text/plain`. | Reject merged value that is not a valid single media type. |
| 12 | Omit Content-Type on required endpoint. | Reject per contract, never guess from body. |
| 13 | Change one byte in JSON body, keep Content-Type and tag. | Body digest changes, HMAC mismatches. |
| 14 | Re-serialize JSON in different field order post-signing. | Raw body bytes differ; HMAC mismatches when signing raw bytes. |
| 15 | Send empty body with `application/json` and valid empty hash. | Digest is SHA-256(empty bytes), do not drop digest line. |
| 16 | HTTP library attaches Content-Type after signer step. | Test catches mismatch; signer must run after request is finalized. |
| 17 | Gateway rewrites header to `application/json; charset=utf-8`. | Strict contract rejects/mismatches; never silently fall back. |
| 18 | Gateway re-parses/decompresses body before verifier. | Never skip body check; establish consistent hash point or fail closed. |
| 19 | Multipart boundary casing mismatch between header and body. | Parser/contract catches mismatch; never lowercase boundary. |
| 20 | Multipart header has duplicate `boundary` parameter. | Reject per multipart contract if implemented. |
| 21 | Quoted string parameter containing `;`. | General parser must not split naively; current strict contract rejects unsupported types. |
| 22 | Translate HTTP/1.1 to HTTP/2 with lowercase header names. | Identical signing bytes when data semantics remain unchanged and contract holds. |
| 23 | Alter method/path/query while keeping Content-Type and tag. | HMAC mismatches when those fields are signed. |
| 24 | Alter timestamp/nonce while keeping tag. | HMAC mismatch; metadata must be signed. |
| 25 | Replay exact request with same nonce. | Atomic nonce store rejects replay despite valid tag. |
| 26 | Sign with secret B while sending key ID A. | Authentication fails; never assign principal A. |
| 27 | Use revoked credential during key rotation. | Reject even if tag is mathematically valid under old key. |
| 28 | Principal A signs valid POST targeting resource permitted only for B. | Authentication may succeed; authorization rejects. |
| 29 | Backend has HMAC-gateway bypass path or trusts client-sent `X-Authenticated-Client`. | Blocked by network/internal boundary; gateway must strip fake headers. |
| 30 | Nonce store unavailable for sensitive POST. | Fail closed per policy, never skip replay prevention. |

### When Seeing `invalid_signature`, What to Check First?

Using **non-sensitive fixtures**, compare layer by layer:

```text
1. Contract/version and selected credential
2. Method, authority, canonical path, and canonical query
3. All occurrences of Content-Type (including case variants)
4. Actual field value sent by client library
5. Field value after gateway and at verifier
6. Media type/parameters used by business parser
7. Remaining signed headers, timestamp, and nonce
8. Raw body bytes, Content-Encoding, and SHA-256 digest
9. Canonical header line order, LF, and signed-header names
10. UTF-8 string-to-sign bytes
11. Raw HMAC tag, Base64URL/hex transport
12. Credential status, nonce store, authorization
```

If the HMAC provider computes test vectors accurately yet the HTTP signature differs, the root cause is usually **signing input, key, header representation, or body bytes**, not "broken SHA-256". Never resolve errors by **dropping Content-Type/body from the signed portion** if they govern request execution.

## 13. Self-Check Questions

**Question 1.** Why does `Content-Type` usually belong in signed headers when signing a POST with a body?

*Answer:* Because Content-Type can govern the parser and body meaning. Signing body bytes without signing interpretation allows attackers to swap parser metadata while keeping HMAC valid.

**Question 2.** Are `Content-Type` and `content-type` two independent headers?

*Answer:* No. HTTP field names are case-insensitive. If both appear together, that is a duplicate of the same field name; the illustrative contract must reject it.

**Question 3.** Should `contentType.toLowerCase()` be called to canonicalize every value?

*Answer:* No. `multipart/form-data` has a case-sensitive `boundary` parameter; lowercasing the whole string alters content. Normalize only parsed components with guaranteed equivalence rules.

**Question 4.** Do `application/json` and `APPLICATION/JSON` share the same media type? Why does the strict contract still reject the second form?

*Answer:* Media type `type/subtype` compares case-insensitively. However, a custom signing contract has the right to require **one single canonical representation** to avoid ambiguity; this is an API constraint, not a general HTTP law.

**Question 5.** If the body is already SHA-256 hashed, is signing `Content-Type` still necessary?

*Answer:* Yes, if Content-Type affects backend processing. The body digest protects content bytes only when covered by HMAC; it does not bind omitted parser metadata.

**Question 6.** Why shouldn't `split(";")` simply be used to parse Content-Type?

*Answer:* Semicolons can appear inside quoted parameter values. Proper parsers must understand tokens/quoted-strings/escapes, or the contract should strictly constrain allowed values.

**Question 7.** How should a situation where Content-Type is auto-attached by an HTTP library after the client signs HMAC be resolved?

*Answer:* Fix the pipeline so Content-Type and body are finalized before signing; never drop the header from signing input to patch over the error.

**Question 8.** Does a valid HMAC request automatically resist replay?

*Answer:* No. Old requests retain valid tags. Signed timestamp/nonce, freshness checks, atomic nonce store, and TTL covering the validity period are required.

**Question 9.** Does rotating keys from k2 to k3 require changing `CONTENT-TYPE-V1`?

*Answer:* No, if only the secret/credential changes. Contract version and key version are separate; the server must look up the valid credential and call `Mac.init` with the corresponding key.

**Question 10.** If merchant A signs a request with valid Content-Type/body targeting merchant B's resource, is execution allowed?

*Answer:* Not by default. HMAC authentication may succeed, yet authorization must reject if A lacks permission on B's resource.

---

## References

- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Content-Type`, media types, and HTTP field semantics.
- [RFC 6838 – Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838): media type and parameter model.
- [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): `application/json` media type and encoding rules.
- [RFC 7578 – Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578): multipart boundary and form-data semantics.
- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standardized signing of HTTP components, distinct from the example's custom contract.
- [RFC 9530 – Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): standard for HTTP content digest fields.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): computing HMAC with JCA/JCE.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): body SHA-256 and tag byte comparison.

**Remember:** `Content-Type` is not just a header label: it can dictate **how the backend understands and processes the body**. In HMAC request authentication, bind `Content-Type` inside canonical signed headers when it affects business logic, protect the **raw body digest**, reject duplicates/ambiguous values, and ensure proxies/gateways do not cause verifier and business parser to use two different media types. **Do not lowercase the entire Content-Type**, especially with multipart `boundary`. Signature verification must still be paired with timestamp/nonce replay protection, shared secret/key rotation management, and independent **authorization**.
