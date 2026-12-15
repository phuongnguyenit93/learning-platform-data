# Signature Input

## 1. What is Signature Input?

In **HMAC HTTP request authentication**, the *signature input* is the **exact byte sequence** that the client feeds into the HMAC algorithm to generate a signature and that the server reconstructs to verify it. An HTTP request has many parts — method, URI, query, headers, body — yet they are only protected if the **signing contract** consistently includes them in the signature input.

For the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server hold a shared secret. The signature computation model is:

```text
canonicalBytes = UTF8(canonicalRequest(request))
signatureBytes = HMAC_SHA256(sharedSecret, canonicalBytes)
signatureHeader = BASE64URL_NO_PADDING(signatureBytes)
```

When receiving a request, the server **does not trust** a signature input claimed by the client; the server takes the HTTP request actually received at the verification boundary, reconstructs `canonicalBytes` using the same contract, looks up the right secret for the client/key ID, and recomputes the HMAC.

This lesson focuses on the question **"Which exact bytes are signed?"**. This determines both integrity and interoperability across client, gateway, and backend. A standard HMAC-SHA256 algorithm can still protect the wrong data if the signature input omits critical fields or if the two sides interpret a field differently.

After this lesson, you will know how to:

- Distinguish *HTTP request*, *canonical request*, *signature input*, *signature output*, and shared secret.
- Select and bind method, URI/query, authority, selected headers, timestamp/nonce, and body/body hash into the signature input.
- Specify encoding, ordering, newlines, and canonicalization rules tightly enough for both sides to produce **the exact same byte array**.
- Implement signature input construction, HMAC computation, and byte-exact verification in Java 17.
- Test proxy/gateway rewrites, duplicate headers, JSON formatting, replay, key rotation, and the distinction between authentication and authorization.

## 2. Separating Easily Confused Concepts

| Concept | Contents | Is it a secret? |
| --- | --- | --- |
| **Actual HTTP request** | Method, request target, headers, body, and connection metadata | Not by default; body/headers may contain sensitive data |
| **Signature input** | Byte array selected and normalized from the request per the signing contract | **Not the shared secret**, though it may contain sensitive data |
| **Canonical request** | Deterministic text/structured representation before encoding to bytes | No, though it may contain business data |
| **Shared secret** | Secret key used in `HMAC_SHA256(key, input)` | **Yes**; held only by signer and verifier |
| **Signature/tag** | Output bytes of HMAC; sent in a header as Base64url in the example | Not a secret; copies of a request with its tag can be replayed without controls |
| **Key ID** | Key version identifier for server-side credential lookup | No; does not replace the secret |
| **Timestamp / nonce** | Freshness and single-use values; must be included in the signed portion | No; requires additional server-side policy checks |

Two different byte sequences representing the same business "value" still yield different HMAC results. For example, JSON `{"amount":250000}` and `{ "amount": 250000 }` are parsed similarly, yet **their body bytes differ**. Likewise, `/v1/orders?a=1&b=2` and `/v1/orders?b=2&a=1` may hit the same logic, yet their raw queries differ.

**"Semantically identical requests" does not always mean "identical signature inputs."** That is why you must clearly define canonicalization rules or consistently sign raw bytes.

### Data flow diagram

```mermaid
flowchart LR
    subgraph C["Client"]
        R["Intended HTTP request"] --> CC["Canonicalization per contract"]
        CC --> I1["Signature input: bytes"]
        K1["Shared secret K"] --> H1["HMAC-SHA256"]
        I1 --> H1
        H1 --> S["X-Signature"]
    end
    subgraph V["Verifier at ingress"]
        RE["Received HTTP request"] --> CV["Canonicalization per same contract"]
        CV --> I2["Reconstructed signature input"]
        K2["Secret K looked up from credential store"] --> H2["HMAC-SHA256"]
        I2 --> H2
        H2 --> EQ{"Constant-time HMAC match?"}
        S --> EQ
    end
```

If `I1 != I2`, the signature fails even when both sides share the same secret. If both sides omit a security-relevant field, the signature can still succeed **while an attacker modifies that unauthenticated field**.

## 3. Designing the Signature Input v1 Contract

This lesson constructs a **custom illustrative contract** named `HTTP-HMAC-V1` for a transfer endpoint. This is **not a mandatory HTTP format or universal HMAC standard**. In a real system, client and server must finalize an equivalent contract as an API specification, complete with test vectors and explicit versioning.

Intended request:

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <random-base64url-nonce>
X-Signature: <base64url-hmac-sha256>

{"transferId":"tr-101","amount":250000}
```

Values in angle brackets are **placeholders**; they must be replaced with real values when generating a signature. `HTTP-HMAC-V1` specifies exactly 11 lines in the following order, joined by LF (byte `0A`), **with no trailing LF**:

| Line | Data source | Rule for this example |
| --- | --- | --- |
| 1 | **Domain/version** | Fixed string `HTTP-HMAC-V1`, separating this contract from other data sharing a key |
| 2 | HTTP method | Uppercase, e.g., `POST`; must reflect the actually received method |
| 3 | URI path | **Raw path** at the verification point, e.g., `/v1/transfers`; no scheme/host/query |
| 4 | Query | **Raw query** (without `?`), preserving order/percent-encoding; empty line if absent |
| 5 | Authority | `authority:<canonical-authority>`, e.g., `authority:api.example.test` |
| 6 | Content-Type | `content-type:<canonical-content-type>`, e.g., `content-type:application/json` |
| 7 | Client ID | `x-client-id:<value>` |
| 8 | Key ID | `x-key-id:<value>` |
| 9 | Timestamp | `x-timestamp:<unix-seconds>` |
| 10 | Nonce | `x-nonce:<unique-nonce>` |
| 11 | Body digest | `SHA256_HEX(exactBodyBytes)` as **64 lowercase hex characters** |

In this structure, line 1 is the version and line 11 is the body digest. All examples and code below use these exact 11 lines.

The signature input for the example request looks like:

```text
HTTP-HMAC-V1
POST
/v1/transfers
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<random-base64url-nonce>
<64-lowercase-hex-characters-of-SHA256(bodyBytes)>
```

The last line is a **notation** for the digest, not an actual hash; this template cannot be used to test signatures until placeholders are replaced.

### Detailed rules for components

**Version/domain separation.** The `HTTP-HMAC-V1` line prevents using the same secret for messages from two protocols that accidentally share identical byte strings. When changing the contract, issue a new version and test compatibility; do not automatically try multiple variants on verification failure.

**Method.** Use the HTTP token as actually received, while only supporting methods in the endpoint's allowed set and requiring canonical uppercase. `POST` differs from `GET`: if the method is not signed, someone holding a signature copy might try changing the method against systems with differing dispatch behavior.

**Path and query.** Taken from the request-target at **the boundary agreed upon by both parties**, prior to any proxy rewrite in this example. `/v1/transfers` and `/v1/transfers/` differ; `%2F`, `%2f`, and `/` must not be automatically treated as identical. If the contract wants normalization, it must define a single normalization algorithm and enforce the same interpretation in both router and verifier.

**Authority.** If hostname/port affects tenant, routing, or permissions, signing authority prevents context tampering. In the v1 contract, authority must be extracted/validated by ingress from the request `Host`/HTTP authority, checked against an allowlist of valid hostnames, and lowercased per policy. The contract must specify default ports, IPv6, and IDNA; this example uses only an ASCII hostname without a port. Do not treat caller-supplied `X-Forwarded-Host` as truth.

**Headers.** Header names in canonical text are lowercase. Values are parsed according to uniform rules; for instance, accept only a single `Content-Type` from an allowed set, trim leading/trailing whitespace as defined in the contract, **reject** duplicate signed headers and CR/LF characters. Never concatenate/merge multiple values arbitrarily.

**Body.** Instead of embedding raw JSON into canonical text, sign the **lowercase hex SHA-256 of the exact body bytes**. HMAC protects this digest. An empty body is `SHA256(empty byte array)`, **not an empty line**. For v1, accept `Content-Encoding: identity` or no content coding; do not decompress, transcode charsets, or re-serialize JSON before hashing. Body bytes are obtained after removing HTTP *transfer framing* (e.g., chunked) and before application-level transformations.

**Timestamp and nonce.** Use decimal Unix seconds and a random nonce per defined rules. You must sign the **exact string being validated**. Simply placing these two values in the signature input does not prevent replay: the server must validate the time window and atomically store used nonces after HMAC verification.

**Signature header.** `X-Signature` **must not be included in the canonical text** because doing so creates a circular dependency when computing it. This header carries the HMAC output. `X-Key-Id` and `X-Client-Id` must be signed to bind key selection to the principal. The fixed `HmacSHA256` algorithm belongs to server/version policy; do not let the client choose algorithms via self-asserted headers.

## 4. Signature Input Is a Byte-Level Contract

### 4.1. Delimiter and encoding rules

A clear signing contract must answer concrete questions:

- Use `LF` (`\n`) or `CRLF` (`\r\n`) to join lines? This example uses **LF** exclusively.
- Is there an empty line when no query exists? **Yes**: keep the fourth query line empty.
- Is there a trailing LF? **No**. A single extra LF byte changes the HMAC.
- Which encoding? **UTF-8**; text in this example is restricted to ASCII in signed fields to avoid unwanted Unicode normalization differences.
- Lowercase the signature, header values, or URI? Lowercase only **header names** and hostname per contract; **do not arbitrarily lowercase** path, query, values, or body.
- What case for the body digest hex? **Lowercase** without `0x`.
- Does an empty body differ from an absent body? For body bytes in this example, both are an **empty byte array**; other HTTP requirements (`Content-Type`, `Content-Length`) must be enforced per endpoint policy.

Example of a one-byte difference:

```text
A: "HTTP-HMAC-V1\nPOST\n/v1/transfers\ncurrency=VND\n..."
B: "HTTP-HMAC-V1\r\nPOST\r\n/v1/transfers\r\ncurrency=VND\r\n..."
C: "HTTP-HMAC-V1\nPOST\n/v1/transfers\ncurrency=VND\n...\n"
```

Although visually similar as text, A/B/C are distinct byte arrays. A verifier must never "guess" line endings when a signature fails to match.

### 4.2. Distinguishing raw query from parsed query

Suppose the query is `amount=100&amount=200`. One library returns the first value, another returns the last value or an array. If the verifier signs one interpretation while the business handler uses another, an attacker can exploit the discrepancy.

With `HTTP-HMAC-V1`, canonical input signs the **raw query** at ingress, yet the route must still **reject duplicate parameter names that could alter business logic**, or ensure the handler uses the exact defined interpretation. Signing raw bytes does not replace semantic validation.

Pairs to test:

| Query/URI 1 | Query/URI 2 | Under raw v1 contract |
| --- | --- | --- |
| `a=1&b=2` | `b=2&a=1` | Different bytes; different signature input |
| `name=A%2FB` | `name=A/B` | Different bytes; not automatically decoded to the same string |
| `/orders` | `/orders/` | Different paths |
| `%2f` | `%2F` | Different hex characters in raw path/query |
| No `?` | `?` with empty query | Same empty query line in **this example contract**; add rules if the system needs to distinguish them |
| `amount=100&amount=200` | `amount=200` | Different raw queries; must also control duplicate parsing |

### 4.3. What does the body hash protect?

```text
bodyBytes: UTF-8 bytes of {"transferId":"tr-101","amount":250000}
bodyDigest: SHA256_HEX(bodyBytes)
signatureInput: ... + LF + bodyDigest
tag: HMAC_SHA256(secret, UTF8(signatureInput))
```

The body hash only provides **integrity** binding when that digest is inside the data protected by HMAC. **SHA-256 does not encrypt JSON**; if the request travels over non-TLS HTTP or is logged, eavesdroppers can still read the content. Therefore, continue using HTTPS/TLS for hops needing confidentiality and do not log sensitive bodies.

If a system signs `SHA256(parsed and re-serialized JSON)`, it must define exact canonical JSON rules on **both sides**. For a typical API, signing exact body bytes and avoiding middleware re-serialization is simpler and less ambiguous.

## 5. Java 17 Example: Building Signature Input and Computing HMAC

The snippet below demonstrates only the **core signing/verification logic** under `HTTP-HMAC-V1`. Fields in `SignedParts` must be extracted by the HTTP adapter at the trust boundary and thoroughly validated beforehand, especially duplicate headers, raw target, Content-Type, authority, and body bytes. The code does not itself handle authorization or nonce storage.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignatureInputV1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String VERSION = "HTTP-HMAC-V1";

    public record SignedParts(
        String method, String rawPath, String rawQuery,
        String canonicalAuthority, String contentType,
        String clientId, String keyId, String timestamp,
        String nonce, byte[] bodyBytes
    ) {}

    private SignatureInputV1() {}

    // Partial syntax check only here.
    // The HTTP adapter must still reject duplicate headers, ambiguous path/query,
    // unsupported content codings, and disallowed authority.
    private static String singleLine(String value) {
        if (value == null || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid signed field");
        }
        return value;
    }

    public static byte[] canonicalBytes(SignedParts p)
            throws GeneralSecurityException {
        if (p == null || p.bodyBytes() == null) {
            throw new IllegalArgumentException("Missing body bytes");
        }

        String rawQuery = p.rawQuery() == null ? "" : p.rawQuery();
        String digest = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(p.bodyBytes()));

        String canonical = String.join("\n",
            VERSION,
            singleLine(p.method()),
            singleLine(p.rawPath()),
            singleLine(rawQuery),
            "authority:" + singleLine(p.canonicalAuthority()),
            "content-type:" + singleLine(p.contentType()),
            "x-client-id:" + singleLine(p.clientId()),
            "x-key-id:" + singleLine(p.keyId()),
            "x-timestamp:" + singleLine(p.timestamp()),
            "x-nonce:" + singleLine(p.nonce()),
            digest
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        return mac.doFinal(canonical);
    }

    public static String sign(SignedParts p, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(hmac(secret, canonicalBytes(p)));
    }

    public static boolean verify(
            SignedParts p, byte[] secret, String suppliedSignature)
            throws GeneralSecurityException {
        // 32-byte HMAC-SHA256 => 43 unpadded Base64url chars.
        if (suppliedSignature == null
                || !suppliedSignature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }
        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(suppliedSignature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32) return false;

        // Enforce canonical Base64url representation, reject aliases.
        String normalized = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(supplied);
        if (!normalized.equals(suppliedSignature)) return false;

        byte[] expected = hmac(secret, canonicalBytes(p));
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

**Important technical notes:**

1. `canonicalBytes` builds a byte array from the provided fields. `singleLine` only blocks CR/LF and null; it **does not fully validate** URI syntax, HTTP method, hostname, Content-Type, encoding, or header value rules. That is the responsibility of the adapter/protocol validator.
2. `canonicalAuthority` must be the value normalized and validated per contract at ingress, **not** an external network-supplied `X-Forwarded-Host`.
3. `rawQuery == null` maps to an empty string per contract. Explicitly use `UTF-8`, without relying on the JVM default charset.
4. Body bytes are hashed **before a JSON parser alters the content**. If the client sends gzip or multipart, a contract version must specify which data representation is signed; v1 restricts content coding to identity.
5. `Mac` is stateful, so each computation creates its own instance. `MessageDigest.isEqual` is used when comparing tags. Do not share a single static `Mac` across concurrent requests.
6. `sign` and `verify` illustrate one protocol with HMAC-SHA256. Secrets must be generated with sufficient strength, provisioned per client/environment, and retrieved from a secret manager; never hardcode or print secrets.
7. `NoSuchAlgorithmException` (if the required MAC provider is missing) or `InvalidKeyException` is a **system/credential error**. Never bypass authentication or fall back to another algorithm; verify HMAC availability at startup and fail closed on errors.

### Usage with sample values

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;

byte[] secret = new byte[32];
new SecureRandom().nextBytes(secret); // test secret, do not log

SignatureInputV1.SignedParts p = new SignatureInputV1.SignedParts(
    "POST",
    "/v1/transfers",
    "currency=VND",
    "api.example.test",
    "application/json",
    "merchant-42",
    "key-2026-11",
    "1790000000", // sample timestamp, not valid by default
    "q1V7rK4Z0pT8nC2y",
    "{\"transferId\":\"tr-101\",\"amount\":250000}"
        .getBytes(StandardCharsets.UTF_8)
);

String signature = SignatureInputV1.sign(p, secret);
boolean ok = SignatureInputV1.verify(p, secret, signature);
// ok == true; this example does not yet check timestamp/nonce freshness.
```

The example uses `sign` from the same class to self-check canonical bytes. When integrating across languages/systems, **do not rely solely on signing and verifying with the same implementation**: both could share the same canonicalization bug. Independent test vectors containing exact input bytes, body digest, canonical bytes, and expected tag are required.

## 6. Boundary Between Signature Input and Authentication

Building the right signature input is only **one step** of the authentication mechanism. The verifier pipeline should look like this:

```mermaid
flowchart TD
    A["Receive HTTPS request at ingress"] --> B["Limit body/headers; reject invalid input"]
    B --> C["Look up key using claimed client ID + key ID"]
    C --> D{"Credential matches owner,\nactive, environment, and algorithm?"}
    D -- "No" --> X["Reject authentication"]
    D -- "Yes" --> E["Build signature input from received request"]
    E --> F{"Does HMAC-SHA256 match?"}
    F -- "No" --> X
    F -- "Yes" --> G{"Is signed timestamp within window?"}
    G -- "No" --> X
    G -- "Yes" --> H{"Atomic claim of signed nonce succeeded?"}
    H -- "No / store error" --> X
    H -- "Yes" --> I["Attach principal from verified credential"]
    I --> J{"Authorization: scope, action, resource?"}
    J -- "No" --> Z["403 Forbidden"]
    J -- "Yes" --> K["Idempotency + business processing"]
```

**Client ID and key ID:** initially are only input hints for credential lookup. The server must retrieve the record with the matching owner, fixed `HmacSHA256` algorithm, and active status; only after HMAC succeeds should a principal be created from **the verified record**. Never use the `X-Client-Id` header as a default identity before authentication.

**Signed timestamp:** for example, the server accepts Unix seconds within ±300 seconds, though format checks, timezone/epoch, and skew limits must be explicit. An attacker without the secret cannot alter the timestamp while keeping a valid HMAC.

**Signed nonce:** use a sufficiently random nonce, unique within the window per client. After HMAC validates, the server performs an *insert-if-absent* write on a shared atomic store (e.g., Redis `SET key value NX EX ttl`). The TTL must cover the entire duration the request can still be accepted, including clock skew across nodes. Never claim a nonce before HMAC verification because an unauthenticated attacker could pre-occupy valid nonces.

**Compromised key:** if an attacker obtains the secret, they can craft **a new signature input, timestamp, nonce, and HMAC**. Timestamp/nonce cannot save a leaked credential; the corresponding key ID must be revoked across all verifiers, a new secret issued, and transactions audited.

**Authorization:** a request with a valid signature from `merchant-42` is not necessarily authorized to transfer funds from every account. After authentication, check permissions by principal, scope, resource, limits, and business rules. Authentication failures typically return `401`, whereas an authenticated client lacking permissions typically receives `403`. Signature input does not replace authorization.

## 7. Proxy/Gateway: When Bytes Differ Between Both Sides

Proxies or API gateways are where signature input mismatches occur most frequently. Consider this example:

```text
Client signs:
POST /public/v1/transfers?currency=VND

Gateway rewrites:
POST /v1/transfers?currency=VND

Service builds signature input from rawPath:
  /v1/transfers
```

If the client puts `/public/v1/transfers` into the signature input while the service signs `/v1/transfers`, HMAC fails **even with the same secret and body**. One of two approaches must be chosen:

- **Verify at ingress before rewrite:** the gateway receives the exact external request, builds the signature input, verifies HMAC + timestamp/nonce, and forwards the verified principal to the service. The service must trust the principal via an authenticated internal channel, such as mTLS/signed assertion; the gateway strips any externally supplied principal headers from the client.
- **Verify at the service:** the proxy must preserve the exact raw data to be signed or pass an authenticated, unforgeable representation. The service must follow the exact published contract; never trust caller-supplied `X-Original-URI`/`X-Forwarded-*`.

If both the gateway and the service verify and **both claim the same nonce**, a valid request could be treated as a replay at the second layer. A single layer must be designated to own the replay store, or two distinct authentication layers with separate protocols/challenges must be designed.

### Transformations that must be tested

| Transformation at proxy, framework, or client | Consequence for signature input | Control |
| --- | --- | --- |
| Add/strip path prefix | Raw path differs | Verify before rewrite or pass trusted raw target |
| Reorder query | Raw query differs | Contract preserves order; test client/gateway |
| Decode/encode `%2F`, `%20`, or Unicode | URI bytes differ; router may interpret differently | Reject ambiguous URIs, align canonicalization and routing |
| Merge duplicate headers | One side reads first value, other reads last | Reject duplicate signed headers and ambiguous input |
| Change host/port | Authority differs, may alter tenant or route | Normalize authority at ingress, control `Host` and forwarded headers |
| Add default `Content-Type` | Signed header line differs | Client must send the exact signed value; adapter must not auto-add before verify |
| Re-serialize JSON | Body SHA-256 differs | Sign exact body bytes and verify before transformation |
| Auto-decompress gzip | Body hash differs | Lock representation/content coding; v1 is identity only |
| Translate HTTP/1.1 to HTTP/2 | Request line / header casing representations differ | Sign **contract-normalized semantic components**, not raw protocol framing text |
| Reconstruct URI via server URL helper | May re-decode/re-encode query/path | Capture exact raw target at verification point, write cross-language tests |

**HTTPS/TLS protects the transport**, while HMAC protects the bytes covered by the signature input. HMAC does not encrypt the payload or prevent signed requests from being harvested from post-TLS logs; access to logs and sensitive data must be governed.

## 8. Designing Test Vectors and Interoperability Testing

A high-quality test vector should contain:

```yaml
contractVersion: HTTP-HMAC-V1
algorithm: HmacSHA256
request:
  method: POST
  rawPath: /v1/transfers
  rawQuery: currency=VND
  authority: api.example.test
  contentType: application/json
  clientId: merchant-42
  keyId: key-2026-11
  timestamp: "1790000000"
  nonce: q1V7rK4Z0pT8nC2y
  bodyUtf8: '{"transferId":"tr-101","amount":250000}'
expected:
  bodySha256Hex: <compute-and-freeze-64-hex>
  canonicalUtf8BytesHex: <compute-and-freeze-exact-bytes>
  signatureBase64Url: <compute-and-freeze-with-test-secret>
```

This is a **data skeleton for the lab exercise**, without precomputed expected digest/tag values and not a complete test vector. When creating real vectors, use a **fixed test-only secret**, generate expected values via an independent implementation, store raw bytes in hex, and "freeze" them to avoid both sides reproducing the same bug.

The minimum vector suite must cover valid signatures, single-byte body changes, differing methods, differing raw URI/query, differing headers, empty body, stale timestamp, duplicate nonce, and gateway-proxied requests.

### Test matrix

| Test | Change relative to valid request | Expected |
| --- | --- | --- |
| T1. Baseline | Matching method/path/query/headers/body and secret | HMAC valid and passes authn if timestamp/nonce/key are valid |
| T2. Method | `POST` to `PUT`, keep signature | HMAC mismatch |
| T3. Path | `/v1/transfers` to `/v1/transfers/` | HMAC mismatch |
| T4. Query | `currency=VND` to `currency=USD` | HMAC mismatch |
| T5. Reorder query | `a=1&b=2` to `b=2&a=1` | Different input under raw-query contract |
| T6. Authority | Different valid host/port keeping signature | HMAC mismatch or rejected by host policy |
| T7. Header value | `Content-Type` modified | HMAC mismatch |
| T8. Duplicate header | Two `X-Client-Id` or two `X-Nonce` headers | Reject ambiguous request before establishing principal |
| T9. Body whitespace | Add a space in JSON | Body digest/HMAC changes |
| T10. Empty body | Verify hash of empty byte array | HMAC matches if both sides use SHA-256(empty) |
| T11. JSON re-serialize | Gateway changes field order/whitespace | Verify fails if verified after transform; fix verification point |
| T12. Percent encoding | `%2F` vs `/` in raw path/query | Different signed data; router/verifier must agree |
| T13. LF vs CRLF | Use different canonical line ending | HMAC mismatch |
| T14. Timestamp | Use old timestamp with properly computed HMAC | Signature mathematically valid, rejected for freshness |
| T15. Nonce replay | Resend identical valid request | HMAC still matches, nonce rejected after first use |
| T16. Key ID | Change key ID while keeping old signature | HMAC mismatch or credential rejected |
| T17. Key revoked | Use revoked secret/key ID | Rejected immediately even if HMAC is correct |
| T18. Different Client ID | Sign with `merchant-42` secret while claiming `merchant-73` | Does not authenticate as another client |
| T19. Gateway rewrite | Client signs external path; backend builds post-rewrite path | Discrepancy detected; choose proper verify boundary |
| T20. Parallel replay | Two requests with same nonce hit two instances | At most one nonce claim succeeds |
| T21. Authorization | Valid signature, client lacks permission for source account | Passes authn, returns `403` |
| T22. Signature encoding | Non-contract Base64url padding/alias | Reject signature format, no fallback mechanism |

### Three reasoning scenarios

**Scenario A — "HMAC passes, yet amount was modified."** The API signs method, path, and timestamp, omitting query and body. The endpoint reads query parameter `amount` and transfers accordingly. An attacker intercepts the request and changes `amount=100` to `amount=900`, keeping the signature.

**Analysis:** HMAC can still validate because **amount is outside the signature input**. All business/security-relevant fields (query/body) must be bound under the contract; complement with authorization and limits.

**Scenario B — "Same JSON, different signature."** The Java client signs `{"a":1,"b":2}`; the backend parses and re-serializes it as `{"b":2,"a":1}` before hashing the body.

**Analysis:** Two JSON strings can be object-equivalent yet differ in bytes. The v1 contract signs exact body bytes, so the backend must hash the **original body bytes**. If you want to sign JSON semantically, both sides must adopt and test the same explicit canonical JSON standard.

**Scenario C — "Timestamp and nonce are present—is that enough?"** The server includes timestamp/nonce in the signature input and verifies HMAC properly, yet does not store nonces; a signed request is extracted from logs and re-sent within the time window.

**Analysis:** HMAC still validates; timestamp only bounds lifetime. You need an **atomic nonce claim** scoped per client in a shared store, a TTL covering the validity window, and business-level idempotency. If the secret is leaked, an attacker can sign new requests; in that case, revoke the key.

## 9. Signing Contract Finalization Checklist

- [ ] Explicit version/domain separation defining how to construct canonical input and where the verifier reads raw HTTP data.
- [ ] Method, path, query, authority (when relevant to routing/tenant), selected headers, client ID, key ID, timestamp, nonce, and body digest are bound per contract.
- [ ] Byte-level rules exist for line order, LF/CRLF, UTF-8, lowercase/uppercase, whitespace, empty query, content coding, and empty body.
- [ ] Reject duplicate signed headers, ambiguous percent-encoding/query parameters, and inputs containing CR/LF that cause header/canonical injection.
- [ ] Verify against the **actually received request**; never trust a client-supplied canonical string or "verified principal."
- [ ] Server looks up the secret by client ID + key ID in a trusted store, checking algorithm, key state, environment, and rotation/revocation before attaching a principal.
- [ ] TLS, signed timestamp validation, and atomic nonce claim after HMAC passes are in place; business idempotency is enforced.
- [ ] Verify before gateway rewrites or pass a trusted representation to the backend; do not trust external `X-Forwarded-*` headers.
- [ ] Tests include **frozen, independent** expected canonical bytes across client/server, covering both positive and negative vectors.
- [ ] After HMAC authentication, always authorize by principal, action, and resource; never log shared secrets or sensitive data.

**Core takeaway:** The security of HMAC request authentication depends on **both the secret and the signature input**. The signing contract must specify **the exact bytes** representing method, URI, headers, body, and freshness metadata. Client and server must produce identical byte sequences, and gateway/backend must preserve identical request interpretation; timestamp/nonce, key rotation, and authorization provide layers of defense that HMAC alone does not supply.
