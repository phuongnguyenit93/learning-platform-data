# Signature Transport: Carrying HMAC Signatures in HTTP Requests

> **Chapter:** Request signature  
> **Lesson:** Signature transport  
> **Context:** HTTP request authentication using HMAC with a shared secret. Client and server both follow a signing contract covering method, URI, headers, and/or body; using timestamp/nonce to mitigate replay, key ID for credential management and key rotation, and testing the path through proxies/gateways.

## 1. What Is Signature Transport?

In HMAC HTTP authentication, **signature transport** is the convention for **packaging, placing, and transmitting the signature value alongside verification metadata** inside an HTTP request. For instance, a client may send the HMAC tag in the `X-Signature` header while sending key ID, timestamp, and nonce in separate headers.

Things to distinguish right from the start:

1. **Signing input:** the exact bytes the client feeds into HMAC, built from the canonical request and protocol version.
2. **Signature/tag:** the output of `HMAC-SHA256(secretBytes, signingInputBytes)` as a byte array, **32 bytes** long for HMAC-SHA256.
3. **Encoding:** converting the tag into an HTTP-safe string such as unpadded Base64URL or hex; encoding neither strengthens the tag nor encrypts secrets.
4. **Transport:** deciding which header carries the tag and metadata, in what format, and how network components will handle them.
5. **Verification:** the server reads the agreed fields, decodes the tag, computes HMAC itself with the corresponding secret, compares them, and then applies freshness, replay, and authorization controls.

For example, `X-Signature: v1=...` is a **transport format**, whereas HMAC knows nothing about the header name `X-Signature`. If client and server compute the exact same tag yet one sends hex while the other expects Base64URL, the request is still rejected. Conversely, if signature transport succeeds yet both sides canonicalize the URI differently, the tags will not match.

**Learning objective:** After this lesson, learners can design a signature layout over HTTP, distinguish fields that must be signed from fields carrying the signature, write a safe Java codec to encode/decode signatures, and verify that signatures still validate behind gateways/proxies.

## 2. What Needs to Be Transported Alongside the Signature

A practical HMAC request usually needs more than the tag alone:

| Component | Illustrative example | Role | Secret? |
| --- | --- | --- | --- |
| **Key ID** | `merchant-42-k2` | Server selects the exact credential and secret from the registry. | No; does not replace HMAC proof. |
| **Signature version** | `v1` | Specifies the supported signing contract and encoding. | No; server must enforce version policy. |
| **Signature tag** | `Base64URL(HMAC-SHA256(...))` | Decoded by server and compared with self-computed tag. | Not a secret; still avoid logging in full. |
| **Timestamp** | `1795800000` | Bounds request validity window, e.g., epoch seconds. | No; **must be bound into signing input**. |
| **Nonce** | `e701c6b8d1e34fdd9915a477c1a59302` | Distinguishes each transmission to detect replay. | Need not be secret; must be unpredictable, single-use, and signed. |
| **Algorithm** | `HMAC-SHA256` | Describes the algorithm used for the signing contract. | No; **never let clients pick weak algorithms**. |
| **Signed headers list** | `content-type;x-key-id;x-nonce;x-timestamp` | Identifies exact headers in signed data, if the protocol carries this list. | No; server must enforce rules to prevent omitting mandatory fields. |
| **Body digest** | SHA-256 of raw body bytes | Binds payload into canonical request without placing the entire body into signing input. | No; bound by HMAC when inside signed data. |

**Watch out for confusion:** key ID is an index for looking up the secret, not the secret itself. Timestamp/nonce are transmitted publicly, yet must be signed; if an attacker can alter timestamp or nonce without breaking the signature, the system can lose its freshness/replay defense.

A valid signature is proof of **ability to use the shared secret for the signed bytes**. It does not prove the request is fresh and **does not grant permission** to access resources. Authentication and authorization must be two separate decisions.

## 3. Where Can a Signature Be Carried in HTTP?

### 3.1. Dedicated headers: an operationally friendly choice for custom APIs

This is an example of a **custom `v1` protocol**, not an HTTP-defined format:

```http
POST /v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-42-k2
X-Timestamp: 1795800000
X-Nonce: e701c6b8d1e34fdd9915a477c1a59302
X-Signature: v1=<BASE64URL_TAG>

{"amount":100000}
```

Here `<BASE64URL_TAG>` is a **placeholder**, not a valid tag; `timestamp` and `nonce` are mock data. A 32-byte HMAC-SHA256 tag encoded as unpadded Base64URL typically yields **43 ASCII characters**.

Example fields:

- `X-Key-Id`: credential name for server lookup, not information for trusting the client immediately.
- `X-Timestamp`: Unix epoch **seconds**, with clear rules on numeric format, clock skew, and valid window.
- `X-Nonce`: 16 bytes from a CSPRNG represented as 32 hex chars; server enforces uniqueness over `(keyId, nonce)` atomically.
- `X-Signature`: `v1=<tag>`, with the tag encoded in exactly one format; server rejects versions/encodings outside the contract.

**Pros:** clean separation of metadata, minimal dependence on `Authorization` scheme parsing, and well suited for HTTP service-to-service calls. **Risks:** proxies/WAFs may strip or alter custom headers, or gateways may fail to forward all of them; real configuration and testing are required.

Even though HTTP header names are case-insensitive, **header value normalization and duplicate header handling must be clearly defined**. Avoid accepting multiple `X-Signature` or `X-Key-Id` headers and ambiguously picking the first/last value.

### 3.2. Using `Authorization` with a clearly defined authentication scheme

Another design declares a custom scheme in the authorization header:

```http
Authorization: HMAC keyId="merchant-42-k2",signature="v1=<BASE64URL_TAG>"
X-Timestamp: 1795800000
X-Nonce: e701c6b8d1e34fdd9915a477c1a59302
```

**This is only illustrative syntax for a custom scheme**, not a universal HMAC scheme defined by HTTP. If chosen, both sides need exact grammar and escaping/quoting rules; keep scheme parsing distinct from HMAC value parsing. HTTP middleware may itself process or strip `Authorization` before the request reaches the service.

**Pros:** recognized by many frameworks, gateways, and security tools as authentication material, making redaction policies easier to apply. **Controls needed:** does the system already use Bearer/Basic/OAuth or another scheme on the same endpoint? Never "mash" multiple ambiguous schemes into one header; decide where verification happens and what data is forwarded.

If the backend verifies HMAC behind a gateway, verify that the gateway forwards `Authorization` intact. If the gateway verifies, the backend must receive the principal over an **authenticated internal channel** and never directly trust client-asserted identity headers.

### 3.3. Carrying signatures in the query string

For example, presigned URLs may place signatures in the query:

```text
/v1/download?keyId=...&expires=...&signature=...
```

This can fit **custom presigned URL protocols** for a single operation, yet carries major risks: queries readily land in access logs, browser history, copied URLs, monitoring, and analytics tools; URLs can also be forwarded to others. A link with a valid signature can be **replayed within its validity window** if the protocol lacks extra controls.

If truly necessary, enforce **narrow scope, signed method/URI/resource, short lifetime, restricted permissions, and anti-replay policy**. Never casually move a header-based protocol into the query string without redesigning the signing contract.

### 3.4. Carrying signatures in the body or HTTP trailers

Some business protocols wrap `signature` and data in a JSON envelope, or use HTTP trailers for values computed after streaming a body. These are specialized options:

- **Body envelope:** must define precisely **which portion is signed**; hashing the entire body including the `signature` field itself creates a circular definition. Parsing/re-serializing JSON can alter bytes and break the tag.
- **HTTP trailers:** verify that client, gateway, load balancer, framework, HTTP version, and service all preserve trailers; some components strip them. Never rely on trailers as mandatory authentication fields if the transport path can drop them.
- **Custom wire format:** demands strict parsing, length limits, and multi-version protocol tests; excess flexibility increases parser mismatch risk.

**Default recommendation for service-to-service HMAC:** use dedicated headers or a well-defined standard mechanism; choose query/body/trailers only for concrete operational needs matching the threat model.

## 4. Is There an HTTP Message Signatures Standard?

Yes. **RFC 9421 – HTTP Message Signatures** specifies how to represent and verify HTTP message signatures, including the `Signature-Input` and `Signature` HTTP fields. The RFC supports multiple signing mechanisms, including **HMAC-SHA256**, yet its rules for constructing signing data and field formats **differ** from the custom `X-Signature: v1=...` protocol in the examples above.

Additionally, **RFC 9530 – Digest Fields** describes fields like `Content-Digest` for representing HTTP content digests; to authenticate a body, the appropriate digest field must be **included in the signed components** per contract.

| Option | Fields carrying signature | How signing input is built | When to consider |
| --- | --- | --- | --- |
| **Custom HMAC headers** | `X-Signature`, `X-Key-Id`, `X-Timestamp`, `X-Nonce` per custom contract. | Canonical request thoroughly defined by both systems. | Both systems control the protocol, limited integration scope. |
| **Custom Authorization scheme** | Custom `Authorization` scheme with explicit grammar. | Custom canonicalization contract or scheme-defined rules. | Gateway/framework already has `Authorization`-based auth hooks. |
| **RFC 9421** | `Signature-Input` and `Signature` per standard structure. | Signature base and covered components built per RFC. | Need interoperable HTTP Message Signatures across multiple systems. |

**Never mix these formats interchangeably** simply because all use HMAC-SHA256. The same secret and algorithm produce different signatures whenever **signing input differs**. When adopting RFC 9421, implement the actual RFC rather than renaming `X-Signature` to `Signature` and assuming compatibility.

References: [RFC 9421](https://www.rfc-editor.org/rfc/rfc9421) and [RFC 9530](https://www.rfc-editor.org/rfc/rfc9530).

## 5. Signatures in Headers: Which Fields Are Signed?

An important principle: **the header carrying the signature is usually excluded from the data being signed**. If `X-Signature` holds the HMAC tag while that same tag is part of the signing input, a circular dependency is created.

However, **authentication-control fields** like key ID, timestamp, nonce, and version/algorithm **must be bound consistently into the signing contract**, so clients cannot change metadata while reusing an old signature.

An illustrative custom contract:

| Component | Included in signing input? | Reason |
| --- | --- | --- |
| `method` | **Yes** | Switching GET/POST can change side effects. |
| `path` and `query` | **Yes** | Changing endpoint/resource/tenant can change business logic. |
| `content-type` | **Yes**, if it affects business parsers | Prevents changing body type without breaking HMAC. |
| `x-key-id` | **Yes** | Binds credential choice to the signed request. |
| `x-timestamp` | **Yes** | Prevents altering timestamp to extend validity. |
| `x-nonce` | **Yes** | Prevents altering nonce to evade replay caches. |
| `bodyDigest` | **Yes**, when body has security-relevant meaning | Locks payload content to signature. |
| `x-signature` | **No**, under this custom protocol | This is the output value of the HMAC calculation. |
| Non-security `x-transport-debug` | Contract-dependent; must not alter business logic if unsigned | Keeps signing input stable despite proxy-added fields. |

If host/`:authority` determines service or tenant, **consider signing authority** and specify at which hop canonicalization occurs. Hop-by-hop headers like `Connection`/`Transfer-Encoding` are often rewritten by proxies; avoid depending on them as signed data across hops without a very strict contract.

### Illustrative canonicalization

Suppose contract `v1` specifies:

1. Method is uppercase; canonical path and query follow agreed rules for percent-encoding, query ordering, duplicate parameters, and trailing `/` policy.
2. Accept exactly one value for each of `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `Content-Type`. Signed names are lowercase; values normalized per contract; reject ambiguous headers.
3. Fixed signed headers list: `content-type;x-key-id;x-nonce;x-timestamp`.
4. Body hash is **SHA-256 over raw body bytes** (UTF-8 applies only when the original body is actually UTF-8 text).
5. Join canonical lines with LF (`\n`) and **no trailing LF**; `stringToSign` prepends version prefix `HMAC-SHA256/v1\n`.
6. Signature tag is encoded as **unpadded Base64URL**, sent via a single header `X-Signature: v1=<tag>`. Server **rejects** versions outside policy; clients cannot choose substitute algorithms.

For the sample request, after normalization, the canonical request takes the form:

```text
POST
/v1/payments
currency=VND&orderId=42
content-type:application/json
x-key-id:merchant-42-k2
x-nonce:e701c6b8d1e34fdd9915a477c1a59302
x-timestamp:1795800000
content-type;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_RAW_BODY>
```

`<SHA256_HEX_RAW_BODY>` **is not an actual digest**; in implementation, replace it with the 64-char hex SHA-256 computed over the exact bytes of `{"amount":100000}`. The header tag is likewise a placeholder.

```text
stringToSign = "HMAC-SHA256/v1\n" + canonicalRequest
expectedTagBytes = HMAC-SHA256(secretBytes, UTF8(stringToSign))
X-Signature = "v1=" + BASE64URL_NO_PADDING(expectedTagBytes)
```

This is an **illustrative** contract, not a universal HTTP canonicalization standard. Write precise specifications for URIs, duplicate query names, duplicate headers, encoding, whitespace, empty bodies, versioning, and verification point. Two parties sharing a secret yet disagreeing on these bytes will not interoperate.

## 6. Wire Format and Safe Parsing

For the `v1` header protocol, choose **a single unambiguous format**:

```text
X-Signature: v1=<43 unpadded Base64URL chars>
```

The actual value has `v1=` followed by 43 characters strictly from `A–Z`, `a–z`, `0–9`, `-`, `_`. When HMAC-SHA256 produces a 32-byte tag, unpadded Base64URL is 43 characters long. If choosing hex, explicitly require 64 hex characters; never guess format from the content.

### Parser rules required

- **Single-valued header:** reject `X-Signature` appearing multiple times, merged with commas, or violating the grammar. Same for `X-Key-Id`, `X-Timestamp`, and `X-Nonce`.
- **Length limits:** cap signature to a small contract length; reject oversized strings before decoding or logging.
- **Explicit version:** reject `v0`, `v2`, or `none` if unconfigured; verify exact version bound to the credential.
- **Strict encoding:** accept only unpadded Base64URL per policy; decode, re-encode, and compare to reject non-canonical forms.
- **Tag length:** full HMAC-SHA256 is 32 bytes. If the protocol uses truncation, define and assess it separately; never accept short tags arbitrarily.
- **Byte comparison:** decode sender tag and compare against server-computed tag with a timing-leak-resistant comparison like `MessageDigest.isEqual` for equal-length byte arrays.
- **Metadata headers:** validate syntax and size of key ID/nonce/timestamp; timestamp must use a standard unit and not overflow integer bounds.
- **Never trust client-selected version/algorithm:** server checks credential and signing contract policy; prevent downgrade paths.

HTTP header names are case-insensitive, yet that **does not mean** ignoring differences in occurrence counts, commas, whitespace, or values. If the framework returns multiple values for a header name, inspect them before calling `getFirst`.

### Java 17+: encoding, parsing, and verifying header-carried tags

The following example is responsible solely for **wire signature handling**; `bytesToSign` is assumed already constructed accurately from the canonical request per contract. It **does not** handle HTTP parsing, canonicalization, credential registry, replay protection, or authorization.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Objects;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSignatureHeader {
    private static final Pattern V1 =
            Pattern.compile("v1=([A-Za-z0-9_-]{43})");

    private HmacSignatureHeader() {}

    public static byte[] hmacSha256(byte[] secret, byte[] bytesToSign)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(bytesToSign, "bytesToSign");
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(bytesToSign);
    }

    public static String encodeTagForHeader(byte[] tag) {
        if (tag == null || tag.length != 32) {
            throw new IllegalArgumentException("Expected 32-byte HMAC tag");
        }
        return "v1=" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
    }

    public static byte[] parseHeaderTag(String headerValue) {
        if (headerValue == null) {
            throw new IllegalArgumentException("Missing X-Signature");
        }
        Matcher matcher = V1.matcher(headerValue);
        if (!matcher.matches()) {
            throw new IllegalArgumentException("Invalid signature format");
        }

        String encoded = matcher.group(1);
        byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Invalid Base64URL tag", invalid);
        }
        if (tag.length != 32) {
            throw new IllegalArgumentException("Invalid HMAC tag length");
        }
        String canonical = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
        if (!canonical.equals(encoded)) {
            throw new IllegalArgumentException("Noncanonical Base64URL tag");
        }
        return tag;
    }

    public static boolean verify(byte[] secret, byte[] bytesToSign,
                                 String signatureHeader)
            throws GeneralSecurityException {
        final byte[] supplied;
        try {
            supplied = parseHeaderTag(signatureHeader);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        byte[] expected = hmacSha256(secret, bytesToSign);
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

On the client side, after constructing the signing input and fetching the right secret:

```java
byte[] tag = HmacSignatureHeader.hmacSha256(secretBytes, bytesToSign);
String xSignature = HmacSignatureHeader.encodeTagForHeader(tag);
// Attach keyId, timestamp, nonce, and xSignature to request headers.
// Those metadata fields must already have been included in bytesToSign.
```

On the server, first look up the key by `X-Key-Id` in a trusted registry, reconstruct signing input from the received request, and invoke:

```java
boolean signatureMatches = HmacSignatureHeader.verify(
        selectedSecretBytes, bytesToSign, xSignatureHeader
);
// Only when tag is valid: claim single-use nonce and assign principal.
```

**Important limitation of the sample code:** it processes only **a single header value already properly extracted and checked for duplicates at the HTTP layer**. Calling only `request.getHeader("X-Signature")` when the framework ignores duplicate values leaves parser mismatch risks intact. The code also does not check key state, timestamp, nonce, or permissions; place those steps in the full authentication flow.

## 7. Signature Transport Across Proxies, Gateways, and Hops

Signatures are created at the client, while the server verifier may sit behind multiple intermediaries. Along the path, an HTTP request can change:

```mermaid
flowchart LR
    C["Client: compute HMAC, insert headers"] --> G["Reverse proxy / API gateway"]
    G --> V["HMAC verifier"]
    V --> N["Nonce store"]
    V --> A["Authorization"]
    A --> B["Business service"]
    R["Credential registry / secret store"] --> V
```

A system must choose **a verification point** and understand what has or has not been transformed before that point.

| Intermediary transformation | Impact on transport | Impact on signature |
| --- | --- | --- |
| Gateway **strips `X-Signature`** or `Authorization` | Server receives no tag. | Request must be rejected; never skip checks. |
| Gateway changes `Host` or `:authority` | Signature header remains intact. | If authority is signed, canonical input may mismatch. |
| Gateway rewrites path prefix | Signature header remains intact. | Server may compute HMAC over a different path than client. |
| Proxy normalizes query or percent-encoding | Header remains intact. | Canonical query may change, causing mismatch or parsing ambiguity. |
| Proxy adds `X-Forwarded-*` headers | Can introduce confusing metadata. | Never use attacker-supplied forwarded headers as trusted canonical source. |
| HTTP/1.1 to HTTP/2 or HTTP/3 | Header names may change case; representation changes. | Signing contract must rely on defined normalized HTTP components, not blindly copied raw wire bytes. |
| Proxy decompresses/transforms body | Signature field may stay intact. | Body digest over transformed bytes no longer matches client. |
| Duplicate headers merged/overwritten | Parser may see a different value from client. | Might verify one value while business logic reads another; reject ambiguity. |

### How do gateway verification and service verification differ?

**Gateway verifies HMAC itself:** gateway receives `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`, verifies the signing contract, and forwards the **authenticated principal** to the service. The service must enforce network controls/service-to-service authentication on internal paths, and the gateway **strips client-asserted principal headers** before setting trusted values.

**Target service verifies HMAC itself:** the gateway must forward tag/metadata and canonicalizable request parts consistently; if rewrites occur, define how the service obtains original data from a trusted source. Never "fix mismatches" by dropping method, path, host, or body from the signing contract when those fields govern permissions/resources.

**Live testing is mandatory:** the same request suite may pass directly against the service yet fail behind a gateway due to header mapping or URI rewrites. The HMAC provider computes solely over the bytes given to it; it cannot know what the proxy altered.

## 8. Anti-Replay: Transporting Timestamp and Nonce Properly

A cryptographically valid signature **does not make a request single-use**. An attacker can copy a valid request along with its tag and replay it if the server does not record nonces.

A minimal metadata transport contract might specify:

```text
X-Timestamp: <Unix epoch seconds, base-10 canonical>
X-Nonce: <32 lowercase hex chars from 16 random bytes>
X-Signature: v1=<Base64URL HMAC-SHA256 tag, no padding>
```

Timestamp and nonce must appear in the signing input. The server performs:

1. Check syntax and size before parsing; timestamp uses consistent **seconds**; nonce matches format.
2. Check timestamp falls within window, e.g., `abs(serverNow - timestamp) <= 300` seconds.
3. Recompute signing input from the request; verify HMAC tag using the secret looked up by key ID.
4. **Only after the signature is valid**, record `(keyId, nonce)` in a shared store via **atomic insert-if-absent**; if already present, reject.
5. Retain nonces long enough to cover the entire duration the request remains acceptable. A symmetric ±300-second window allows a timestamp to be accepted from `T-300` to `T+300`; a 300-second TTL from earliest receipt can expire too early.
6. After anti-replay, assign principal and enforce separate authorization before executing business logic.

**Do not transport the nonce as a "second secret."** Nonces can be public, yet must have strong entropy and never be reused within credential scope. They replace neither the shared secret nor the idempotency key.

## 9. Key Rotation and Wire Versioning of Signatures

Signature layout must accommodate **multiple credentials coexisting during key rotation**.

Example:

```text
X-Key-Id: merchant-42-k1
X-Signature: v1=<TAG_COMPUTED_WITH_K1>

X-Key-Id: merchant-42-k2
X-Signature: v1=<TAG_COMPUTED_WITH_K2>
```

These two pairs represent **two distinct requests**, not two key ID headers on one request. The server looks up the exact record `keyId → secret, principal, status, lifetime, algorithm/version`, then uses the selected key to recompute HMAC.

- **New key ID when rotating secret:** eliminates ambiguity while both k1 and k2 are permitted.
- **Never try all secrets** ignoring key ID until a tag matches: blurs identity, increases cost, and risks accepting out-of-scope credentials.
- **Revoke old keys:** requests using k1 must be rejected once k1 is revoked, even when the signature still matches mathematically.
- **Protocol version differs from key version:** `v1` in `X-Signature` describes encoding/canonical signing contract; `k2` in key ID identifies the credential. Rotating secrets **does not require** changing the signing contract.
- **Changing contract version:** when moving from `v1` to `v2`, specify new signing input, parsing, supported algorithms, compatibility process, and deprecation deadline for the old version. Disallow uncontrolled fallback to prevent downgrades.

**Example of preventing metadata substitution:** put `x-key-id`, `x-timestamp`, and `x-nonce` inside the canonical request, and put the version prefix inside `stringToSign`. That way, changing key ID or timestamp on the wire alters signing input. Meanwhile, the registry must enforce credential/tenant policy rather than trusting client-claimed metadata.

## 10. Common Implementation Mistakes in Signature Transport

| Mistake | Harm | Mitigation |
| --- | --- | --- |
| Sending shared secret in header with signature | Leaks symmetric key; anyone seeing the header can forge tags. | Send only key ID and tag; distribute secrets out of band. |
| Sending `X-Signature` while server checks only "header exists" | Anyone can put any arbitrary value as signature. | Look up key, recompute HMAC, compare tag, freshness, and nonce. |
| Client sends Base64URL, server decodes as hex or standard Base64 | Valid signatures rejected despite identical raw bytes. | Define and consistently enforce one encoding. |
| Duplicate/merged headers, verifier reads first while backend reads last | Parser mismatch and trust boundary vulnerability. | Reject duplicate/ambiguous auth headers prior to verification. |
| Server reads algorithm from a client-supplied header | Enables downgrade or bypass. | Protocol and credential policy fix allowed algorithms/versions. |
| Unsigned key ID or loose registry mapping | Risk of credential/principal confusion. | Bind key ID in signing input; unique registry mapping. |
| Timestamp/nonce on wire yet **unsigned** | Attackers can alter metadata to evade freshness/replay. | Include both in signing contract and verify bytes consistently. |
| Logging tags and signature headers in full | Exposes material aiding request replay or traffic analysis. | Log only reason codes, correlation IDs, and minimal metadata. |
| Putting signature in URL without tight time/permission bounds | Shared/logged links can be reused. | Dedicated presigned URLs with short TTL, narrow scope, and replay rules. |
| Proxy strips `Authorization` or custom headers | Backend receives no tag to verify. | Fix forwarding config; fail closed on missing metadata. |
| Tag verified at gateway yet backend trusts external identity headers | Bypassing gateway allows principal spoofing. | Gateway strips/overwrites principal; authenticate internal channel, block bypass. |
| Valid signature yet authorization skipped | Valid client can access another client's resources. | Authorize by principal and resource after authentication. |
| Client and server canonicalize URI/query differently | Tags mismatch or requests interpreted differently. | Fully specify canonicalization and test through real ingress. |
| Calling `getFirst("X-Signature")` ignoring duplicates | Ambiguous values may traverse layers differently. | Check header occurrence count before selecting and parsing. |

## 11. Signature Transport Test Suite

Prepare two clients A/B with distinct secrets, a request with a signed body, and an environment routed through a production-like gateway. Use **safe fixtures**, never real keys in logs/tests.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | Valid `X-Signature: v1=<43 unpadded Base64URL chars>` header. | Decodes to 32 bytes; HMAC passes when signed with right bytes and key. |
| 2 | Signature altered by one char while staying valid format. | HMAC mismatch; reject authentication. |
| 3 | Signature missing, empty, or wrong length. | Reject before business execution. |
| 4 | Signature contains `=` padding or standard Base64 `+`/`/`. | Reject if contract accepts only unpadded Base64URL. |
| 5 | Signature has unsupported `v0=` or `v2=` prefix. | Reject, no auto-fallback. |
| 6 | Two `X-Signature` or `X-Key-Id` headers, or comma-merged. | Reject ambiguous request. |
| 7 | `X-Key-Id` belongs to A while tag is computed with B's key. | Reject authentication; do not assign principal A. |
| 8 | Alter `X-Timestamp` or `X-Nonce` while keeping signature. | HMAC mismatch if both are signed. |
| 9 | Keep exact request/signature and resend already-used nonce. | Replay rejected by nonce store. |
| 10 | Timestamp outside window while tag remains valid. | Reject for freshness. |
| 11 | Alter signed method, URI, canonical query, Content-Type, or body. | HMAC mismatch; reject tampered request. |
| 12 | Two logically identical JSON bodies differing in whitespace/order. | When signing raw bytes, body digest and tag differ. |
| 13 | HTTP/1.1 translated to HTTP/2 and header casing changes. | Still verifies if canonicalization is sound and fields preserved. |
| 14 | Gateway strips `Authorization` or `X-Signature`. | Reject, never fall back to weaker auth path. |
| 15 | Proxy rewrites host/path prefix/query or decompresses body. | Keep signed bytes consistent or fail closed; never drop signed fields. |
| 16 | Client injects spoofed `X-Authenticated-Client`. | Gateway strips it; backend trusts only verified principal. |
| 17 | Caller hits backend directly, bypassing HMAC gateway. | Blocked by network boundary/internal auth. |
| 18 | Rotate k1 to k2 then revoke k1. | k2 works; k1 rejected even if HMAC tag computes mathematically. |
| 19 | Valid HMAC request from A operating on B's resource. | Authentication may succeed; authorization must deny. |
| 20 | Valid signature while nonce store is unavailable due to outage. | Sensitive API fails closed per policy; never skip anti-replay. |

### What should be logged during testing?

Log **correlation ID, endpoint, redacted/safe key ID, contract version, and internal failure category** (`signature_missing`, `signature_malformed`, `invalid_signature`, `stale_timestamp`, `nonce_reused`, `key_revoked`, `forbidden`). Never log shared secrets; avoid logging full signatures, sensitive bodies, or presigned URLs containing signatures.

When client and server tags diverge, compare in order: **credential/key bytes → version → raw request target → canonical URI/query → signed headers → raw body digest → string-to-sign bytes → HMAC tag bytes → wire encoding**. A signature failure must never be "fixed" by disabling verification or shrinking the protected fields.

## 12. Self-Check Questions

**Question 1.** Is `X-Signature` a shared secret?

*Answer:* No. It carries the computed HMAC tag; the secret stays with the client and verifier. Tags should not be logged openly, though they are not shared keys.

**Question 2.** If the client sends an unpadded Base64URL tag while the server expects hex, is HMAC-SHA256 broken?

*Answer:* No. This is an **encoding/transport contract** mismatch. Both sides must agree on format and decode to exact tag bytes before comparison.

**Question 3.** Should `X-Signature` itself be placed inside the canonical request of a custom scheme?

*Answer:* Usually no, since the signature value is the computation's output. However, key ID, timestamp, nonce, and version/algorithm must be bound per contract to prevent metadata tampering.

**Question 4.** Key ID is sent in a header—why can't the server treat the request as authenticated yet?

*Answer:* Key ID only indicates which credential to look up. The server must still compute HMAC with that credential's secret and verify tag, freshness, nonce, and key status before assigning a principal.

**Question 5.** Why does placing a signature in the query usually need extra restrictions?

*Answer:* Query URLs can land in logs, copied links, or history; while carrying a valid signature, anyone holding the URL can replay it within allowed bounds. Short TTL, narrow resource scope, and proper policies are needed.

**Question 6.** The gateway preserves the signature yet rewrites the path. What happens?

*Answer:* If the path is signed, the two sides construct different signing inputs and HMAC can mismatch. Define the signing/verification point or supply original data via a trusted channel.

**Question 7.** With two `X-Key-Id` headers sharing the same name but different values, should the first one be picked for processing?

*Answer:* No. That is ambiguous input; reject it or enforce one single thoroughly signed/parsed/tested rule across both sides. This example design **rejects duplicates**.

**Question 8.** When rotating from k1 to k2, must `v1` in `X-Signature` also change?

*Answer:* Not necessarily. `k1/k2` is credential lifecycle; `v1` describes signing format/contract version. If the contract stays unchanged, `v1` can continue with the new key.

**Question 9.** Should a valid-HMAC request accessing an unauthorized tenant succeed?

*Answer:* No. Signature handles only authentication of signed parts; authorization must check the principal's permissions against the endpoint/resource.

---

## References

- [RFC 9421 – HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard mechanism for representing signature input and signatures in HTTP.
- [RFC 9530 – Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): HTTP content digest fields.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP field, representation, and authentication concepts.
- [Oracle Java SE 17 – `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC computation via JCA/JCE.
- [Oracle Java SE 17 – `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): body digest computation and byte tag comparison.

**Key takeaway:** Signature transport handles how **key ID, timestamp, nonce, version, and HMAC tag** travel from client to the right verification point. Moving fields over HTTP alone is insufficient: you still need an **exact signing contract, consistent encoding and parser, request bytes preserved or reliably normalized across proxies/gateways, anti-replay, key rotation, and separate authorization**. A tag is accepted only when verified by the server against a valid credential and contract-compliant data.
