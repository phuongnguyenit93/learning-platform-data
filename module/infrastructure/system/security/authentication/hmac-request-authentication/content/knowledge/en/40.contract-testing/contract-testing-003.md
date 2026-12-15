# Header contract: testing the header contract for HMAC HTTP request authentication

## 1. Context and lesson objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server use a **shared secret** to compute and verify an HMAC signature over a **canonical request** according to a signing contract. Requests may be protected across the HTTP method, URI/query, selected headers, and body digest. The server must also verify timestamp/nonce anti-replay, key state during rotation, integrity across gateways/proxies, and **authorization** after authentication.

An API can implement `HmacSHA256` properly and still fail to interoperate: the client sends `X-Key-Id` twice, the gateway strips `X-Timestamp`, the client signs `Content-Type: application/json; charset=UTF-8` while the server sees only `application/json`, or HTTP/2 alters header representation. Such bugs often slip through when tests verify signatures only against a pre-built byte string.

A **header contract** is a verifiable agreement covering **header names, multiplicity, presence, syntax, semantics, normalization rules, signing scope, and cross-hop processing rules**. In the **Contract testing** chapter, the goal is not merely to test a parser, but to prove that the client signer, API gateway, and backend verifier share the exact same protocol interpretation.

After this lesson, learners will be able to:

- Identify mandatory HMAC headers, optional headers, and headers that must never be used to infer permissions.
- Write a contract table specifying exactly **which headers are signed and in what order**.
- Distinguish case-insensitive header names from **header values** that must obey dedicated canonical rules.
- Test missing, duplicate, empty, oversized, malformed headers, control characters, and intermediary modifications.
- Build byte-level golden vectors, consumer/provider contract tests, `MockMvc`/`WebTestClient` tests, and E2E proxy tests.
- Manage signing contract versioning, key rotation, timestamps/nonces, HTTP error semantics, and backward compatibility.

## 2. A header contract is a protocol, not a list of names

Saying "the API uses the `X-Signature` header" is **insufficient**. The client also needs to know the format, when the signature is computed, which key is chosen, and which components enter the signed string. The provider needs to know how to parse values, handle duplicate headers, and ignore or reject values outside the contract.

A complete header contract answers:

1. **Which fields are mandatory?** On which endpoints/methods? Are empty values accepted?
2. **What multiplicity is allowed?** Single header occurrence, single value, or multiple values?
3. **What syntax applies?** ASCII/UTF-8, formats for timestamp, key ID, nonce, hex digest, and Base64 signature.
4. **Which parts are signed?** How signed headers are ordered and serialized into canonical bytes.
5. **Which headers are excluded from signing?** For example, `X-Signature` holds the MAC output so it cannot feed into its own MAC input.
6. **What may the gateway modify?** Rewriting paths, `Host`, normalizing field names, adding trace IDs, or changing framing.
7. **What are the failure semantics?** Missing credentials, signature mismatch, replayed nonce, revoked key, or unavailable key store.
8. **How are versions upgraded?** How client and server identify versions and whether legacy versions are accepted concurrently.

If both sides agree on header names yet differ by one LF byte, one whitespace character, or one header-merging rule, the resulting MAC still diverges. Contract testing must therefore include **golden bytes** and end-to-end verification on the real HTTP pipeline.

## 3. An illustrative HMAC header contract

Suppose an API `POST /integrations/orders` accepts JSON. The table below represents a **hypothetical v1 application contract**, not a universal HMAC standard for all APIs:

| Header | V1 status for POST | Illustrative syntax/value | Included in signing scope? |
| --- | --- | --- | --- |
| `X-Hmac-Version` | Mandatory, single value | Exactly `hmac-v1` | **Yes** — serves as the version line in the canonical request |
| `X-Key-Id` | Mandatory, single value | Opaque ASCII ID, 1–64 allowlisted characters | **Yes** |
| `X-Timestamp` | Mandatory, single value | Fixed UTC ISO-8601, e.g., `2026-11-28T03:15:00Z` | **Yes** |
| `X-Nonce` | Mandatory, single value | Random nonce with sufficient entropy, defined ASCII format | **Yes** |
| `X-Content-SHA256` | Mandatory, single value | 64 lowercase hex characters of SHA-256 over body bytes | **Yes** |
| `X-Signature` | Mandatory, single value | Standard Base64 of full HMAC-SHA-256, 32 bytes after decoding | **No** — this is the output to compare |
| `Content-Type` | Mandatory for this POST, single value | `application/json` in illustrative v1 | **Yes** |
| `Accept` | Optional | Response negotiation header | No |
| `X-Request-Id` / `traceparent` | Optional for observability | Trust controlled by gateway/backend | No |
| `Host` / `:authority` | Mandatory at HTTP layer per protocol | May change during proxy routing | **No** in illustrative v1 |
| `Content-Length` / `Transfer-Encoding` | Per HTTP transport/framing | May change across hops | No |
| `Connection`, `Keep-Alive` | Per HTTP/1.x connection | Hop-by-hop | No |

**Additional rule:** for `GET` requests without a request body, v1 can specify `X-Content-SHA256` as the SHA-256 of an empty byte array and **omit `Content-Type`**. That must be an explicit rule for `GET`, rather than letting each client pick signed headers arbitrarily. Any business header affecting routing, tenant selection, or permitted actions must be protected by HMAC or another trust boundary; never rely on an unsigned custom header as proof of authorization.

### 3.1. Request over HTTP/1.1

```http
POST /integrations/orders?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Hmac-Version: hmac-v1
X-Key-Id: fulfillment-v2
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: n-0000000000000001
X-Content-SHA256: <64-lowercase-hex-of-body-bytes>
X-Signature: <base64-of-32-byte-hmac>
X-Request-Id: external-debug-hint

{"orderId":"O-17"}
```

Values inside angle brackets `<...>` are **placeholders**, not usable authentication headers. `X-Request-Id` arriving from the Internet is only an untrusted correlation hint; never treat it as a credential.

When computing the digest, the client must hash the **exact body bytes transmitted on the wire per contract**, rather than hashing a JSON object and re-serializing it into a different string. The server must verify those exact same bytes before passing the request to the controller; the fact that a JSON parser accepts equivalent business data does not guarantee matching HMACs.

### 3.2. Byte-level canonical request rules

For the illustrative v1 `POST`, define a format of UTF-8 lines separated by a **single LF (0x0A)** with **no trailing LF**:

```text
HMAC-V1
POST
/integrations/orders?source=partner
content-type:application/json
x-content-sha256:<64-lowercase-hex-of-body-bytes>
x-key-id:fulfillment-v2
x-nonce:n-0000000000000001
x-timestamp:2026-11-28T03:15:00Z
```

Signature:

```text
expectedMacBytes = HMAC-SHA256(
    keyRegistry["fulfillment-v2"].sharedSecret,
    UTF8(canonicalRequest)
)
X-Signature = Base64Standard(expectedMacBytes)
```

Header lines are sorted in **ascending ASCII lowercase name order** in this example. `X-Hmac-Version` is protected by the leading `HMAC-V1` line; the parser must require the version header to match the canonical version exactly. `X-Signature` does not appear inside its own input. For `GET`, the signed header policy changes by **server-defined** route/method rules; clients must not omit `X-Timestamp`, `X-Nonce`, key ID, or body digest when mandatory.

This is only an educational example for contract testing. **Do not assume** every real-world HMAC standard signs key IDs or methods in this format; always test and implement your service's actual signing contract.

## 4. Header names, header values, and canonicalization

### 4.1. Header names are case-insensitive

By HTTP semantics, `X-Key-Id`, `x-key-id`, and `X-KEY-ID` represent the **same field name**. An HTTP/1.1 client sending uppercase names must not cause the verifier to pick a different header. HTTP/2 and HTTP/3 require lowercase field names on the wire.

In illustrative v1, the canonicalizer outputs signed header names in **lowercase ASCII**. It does not alter the key ID value:

```text
X-Key-Id: fulfillment-v2
x-key-id: fulfillment-v2
→ canonical line: x-key-id:fulfillment-v2

X-Key-Id: FULFILLMENT-V2
→ canonical line: x-key-id:FULFILLMENT-V2
→ may resolve to a different key ID or be rejected by the registry
```

**Case-insensitive field names do not imply case-insensitive values.** Key IDs and nonces are typically treated as opaque values; never lowercase or Unicode-normalize them without an explicit contract rule.

### 4.2. OWS and whitespace inside values

HTTP syntax allows optional whitespace around field values. A contract must pick **one rule**: for HMAC headers in v1, a straightforward approach is requiring normalized ASCII values and **rejecting** leading/trailing SP/HTAB or newline characters observed by the application; `Content-Type` specifically must match `application/json`.

When supporting diverse HTTP clients that emit valid OWS, you may specify that parsers trim leading/trailing SP/HTAB before canonicalizing, provided this is applied **identically by signer and verifier** without altering internal whitespace. Crucially, verify identical results across all hops.

Under the strict example:

| Received value | Suggested v1 behavior |
| --- | --- |
| `fulfillment-v2` | Accept if registry contains active key |
| ` fulfillment-v2` | Reject if value retains leading SP after HTTP parsing |
| `fulfillment-v2 ` | Reject if value retains trailing SP after parsing |
| `fulfillment  -v2` | Reject: outside key ID charset |
| `FULFILLMENT-V2` | Do not lowercase value; look up as opaque ID |
| `fulfillment-v2, reporting-v1` | Reject because one header carries multiple IDs |
| Value containing CR/LF or control chars | HTTP layer/validator must reject; do not log raw input |

Note that HTTP stacks may normalize OWS **before** application code reads headers. Parser unit tests alone therefore cannot prove edge byte-level behavior; add E2E tests through a real proxy.

### 4.3. Duplicate headers must not be chosen arbitrarily

Ambiguous request example:

```http
X-Key-Id: reporting-v1
X-Key-Id: fulfillment-v2
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: n-0000000000000001
```

If the client signs the first header while the gateway/backend picks the last, the two sides operate on different keys, identities, or policies. V1 requires HMAC fields to be **single-valued**: multiple occurrences or list-combined values are rejected. Never rely on `getHeader()` returning the first value and ignoring the rest.

Test all three forms: two separate HTTP/1.1 lines, duplicate fields differing in case, and fields already comma-joined by an intermediary. Even if an HTTP parser combines certain fields, the security contract must specify how to detect and reject ambiguity.

### 4.4. Missing, empty, and malformed cases differ in tests

Test each scenario for `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`, and body digest:

- Header completely **absent**.
- Header present with an **empty** value.
- Header value containing only **whitespace**.
- **Duplicate** headers, whether identical or conflicting.
- Value exceeding **length limits**.
- Syntax errors, e.g., millisecond epoch timestamp when the contract requires ISO-8601.
- Values containing NUL, CR/LF, control characters, or non-allowlisted Unicode.
- Values modified or stripped by a gateway.

Each case must have an explicit expected outcome; never lump everything into a single `401` test without verifying which parser/verifier branch executed.

## 5. Timestamp, nonce, and key ID must be protected

`X-Key-Id`, `X-Timestamp`, and `X-Nonce` are not decorative metadata; they directly govern authentication correctness.

| Field | Critical contract test | Consequence if unprotected |
| --- | --- | --- |
| `X-Key-Id` | Altering key ID after signing must fail; revoked keys must be rejected | Key confusion, wrong client/tenant |
| `X-Timestamp` | Value is signed; UTC format, precision, and allowed skew are defined | Attackers can alter timestamps to extend validity |
| `X-Nonce` | Value is signed; uniqueness checked atomically per scope/TTL | Replay of an identical signed request |
| `X-Hmac-Version` | Header version matches canonical byte version | Downgrade or contract mismatch between sides |
| `X-Content-SHA256` | Header matches actual received body digest and enters the MAC | Body can be altered post-signing or left unprotected |

An **unsafe** design: the server signs only method, URI, and body while **omitting** timestamp/nonce from the signature, yet trusts them for anti-replay. An attacker can then overwrite timestamp/nonce while preserving the old MAC. V1 therefore mandates placing timestamp/nonce inside the canonical request.

The nonce store must support **atomic insert-if-absent** on a shared store (across multiple instances) with an appropriate TTL. A header contract test for `X-Nonce` checks syntax only; dedicated replay/concurrency tests are required to prove freshness enforcement works. Never substitute `requestId` or `traceId` for a nonce.

### 5.1. Key rotation is not a header contract version bump

**Protocol/canonicalization** version and **shared secret** version are distinct concepts:

```text
X-Hmac-Version: hmac-v1   # Signing contract
X-Key-Id: reporting-key-v3  # Credential version
```

A client can rotate from `reporting-key-v2` to `reporting-key-v3` while remaining on `hmac-v1` if the contract has not changed. The verifier must look up the exact active key ID, never falling back across other secrets on MAC mismatch. Requests carrying a revoked key must be rejected even if the MAC validates mathematically under the old secret.

## 6. Body digest header must match content bytes

Illustrative v1 requires:

```text
X-Content-SHA256 = lowercaseHex(
    SHA256(rawBodyBytesAccordingToContract)
)
```

For an empty body, standard SHA-256 is:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

For a JSON body:

```json
{"orderId":"O-17","amount":125000}
```

The raw bytes of this JSON **differ** from representations with line breaks, spaces, or reordered fields. When signing raw bytes, the client must hash the exact transmitted bytes and the server must hash the exact processed bytes; never parse and re-serialize JSON just to compute the digest.

Representative tests:

1. Valid body and valid digest header → may proceed to HMAC verification.
2. Body altered by one byte while keeping old digest and MAC → reject.
3. Digest header altered while keeping old MAC → reject.
4. Digest header updated to match new body **without** recomputing MAC → reject.
5. Empty body on GET carries standard empty digest; do not arbitrarily omit the header.
6. Proxy decompresses `Content-Encoding` or transforms representation → test per trust boundary; never silently skip digest checks to "fix" mismatches.

For very large bodies, streaming SHA-256 avoids buffering entire byte arrays; however, enforce size limits, body replay to the controller, memory bounds, and backpressure. Spring MVC may need a dedicated request wrapper; WebFlux requires careful `DataBuffer` release/caching/replay handling.

`Content-Length` is not an integrity proof substituting for SHA-256. `Transfer-Encoding: chunked` is HTTP/1.1 framing that disappears when a gateway converts to HTTP/2 DATA frames. Never sign chunk sizes as application body data when the contract signs content bytes.

## 7. Gateways, reverse proxies, and hop-by-hop headers

```mermaid
flowchart LR
    C["Client signer\nHTTP/2 or HTTP/1.1"] --> G["Gateway\nTLS termination / rewrite"]
    G --> P["Reverse proxy\nHTTP/1.1 or HTTP/2"]
    P --> V["Spring HMAC verifier\ncanonical request"]
    V --> A["Authorization\ncontroller"]
```

A request may traverse multiple hops with changing `Host` headers, rewritten paths, or altered transfer framing. The header contract must therefore document **which elements are preserved and which may be added/altered by a gateway**.

| Intermediary modification | Can cause mismatch? | Contract/E2E check required |
| --- | --- | --- |
| Field name casing changed | No if canonicalizer obeys HTTP semantics | Mixed-case H1 client ↔ lowercase H2 backend |
| Signed header value modified | **Yes** | Backend rejects or gateway verifies prior to transform |
| Duplicate `X-Key-Id` merged | Can create ambiguity | Reject single-valued violation |
| `Connection: X-Signature` on H1 | Gateway may strip signature on next hop | HMAC endpoint must fail closed |
| HTTP/1.1 chunked → HTTP/2 DATA | No if content bytes stay unchanged and content is signed | Do not sign `Transfer-Encoding`/framing |
| Path/query rewritten | Yes if request-target is inside MAC | Define signed external vs. internal request-target |
| `Host`/`:authority` rewritten | Yes if authority is inside MAC | Pin authority contract at trust boundary |
| `X-Request-Id`/`traceparent` added | No under v1 because these fields are unsigned | Never use for identity, permissions, or replay tokens |
| Body decompressed/transcoded | **Yes** if body bytes change | Digest must protect exact contract representation |

**HTTP/1.1 `Connection` is a connection-specific field**: intermediaries must process and strip the connection options it lists. Naming `X-Signature` or `X-Key-Id` inside `Connection` can cause it to be stripped before reaching the backend, yielding `401`. Organization-controlled gateways should reject HTTP/1.1 requests attempting to list **mandatory HMAC headers** as hop-by-hop options, while the backend still validates complete credentials after proxy processing.

HTTP/2 and HTTP/3 forbid HTTP/1.1 connection-specific fields as regular headers, with a narrow protocol exception for `TE: trailers`. Never sign `Connection`, `Keep-Alive`, or `Transfer-Encoding` as end-to-end data.

### 7.1. Verify HMAC at the gateway or the backend?

**Model A — verify at gateway before rewrite:** the gateway receives the external request-target, builds canonical bytes per contract, and verifies HMAC/timestamp/nonce/key; the backend receives the verified identity via mTLS, a signed internal assertion, or an equivalent protected channel. The gateway must strip any client-asserted identity headers.

**Model B — verify at backend:** the backend needs the exact representation of method/path/query and signed headers signed by the client. If the gateway rewrites paths, the contract must establish a trusted mechanism to convey the external request-target (or clients must sign the representation the backend actually receives). Never trust client-sent `X-Original-URI` or `X-Forwarded-*`.

Never try a series of alternative paths/hosts and accept whichever MAC matches without a versioned contract; doing so widens the accepted request set and masks signing bugs.

## 8. Defining the contract in machine-readable form

A contract specification file in a real project might use the schema below. This is an **illustrative YAML example for teaching**, not a standard configuration automatically parsed by Spring Security or any framework:

```yaml
protocol:
  name: hmac-request-authentication
  version: hmac-v1
  macAlgorithm: HmacSHA256
  signatureEncoding: base64-standard
  canonicalCharset: UTF-8
  lineSeparator: LF
  trailingNewline: false

routes:
  - method: POST
    route: /integrations/orders
    requiredHeaders:
      - X-Hmac-Version
      - X-Key-Id
      - X-Timestamp
      - X-Nonce
      - X-Content-SHA256
      - X-Signature
      - Content-Type
    signedHeaderNames:
      - content-type
      - x-content-sha256
      - x-key-id
      - x-nonce
      - x-timestamp
    versionHeader: X-Hmac-Version
    versionInCanonical: true
    contentType: application/json
    requireSingleValue: true
    bodyDigest: sha256-lowercase-hex
    allowClientSelectedSignedHeaderSet: false

security:
  maxClockSkewSeconds: 300 # Illustrative; choose per threat model
  nonceStore: atomic-shared
  rejectRevokedKeys: true
  rejectUnknownSignedContractVersion: true
```

**Required additions for production:** raw path/query rules, duplicate query parameters, percent-encoding, OWS, body encoding/`Content-Encoding`, size limits, nonce syntax/entropy, key and nonce TTLs, error response schemas, gateway forwarding rules, and supported contract versions. All of these must be tested together; do not treat the YAML above as a complete production spec.

Storing the spec in one place and generating test fixtures for client/server is helpful, yet **insufficient** if both sides share a buggy canonicalizer function. Golden vectors should be independently verified.

## 9. Golden vectors: byte-level source of truth

A solid golden vector captures:

```text
contract_version
test_key_id + test_shared_secret (synthetic secret only)
HTTP method + exact raw path/query
initial header names, values, ordering/multiplicity
signed header names per server policy
raw body bytes (hex or fixture file)
SHA-256 of body bytes
canonical request UTF-8 bytes (hex)
expected HMAC-SHA-256 bytes (hex)
expected X-Signature (standard Base64)
expected verify outcome
```

Retain both the **request representation** and **canonical bytes** so mismatches can be pinpointed to parsing, normalization, or MAC computation. Test vectors must be versioned, reviewed, and governed when the contract changes.

For example, the empty-body SHA-256 constant in Section 6 is an independent digest vector; HMAC-SHA-256 also has a public primitive vector:

```text
secret = 20 bytes of value 0x0b
ASCII message = "Hi There"
HMAC-SHA256 expected (hex) =
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This vector validates only the HMAC-SHA-256 algorithm, **not** HTTP header rules. To verify the protocol, include at least one valid v1 `POST` vector plus vectors for each small variation: altered field name casing, added whitespace, modified body, duplicate nonce, duplicate key ID, and gateway-rewritten path.

### 9.1. Which golden vectors must fail?

Starting from a valid signed request, create copies modifying **one property** without re-signing:

- `X-Key-Id` changed from A to B.
- `X-Timestamp` incremented by one second.
- `X-Nonce` altered by one character.
- `X-Content-SHA256` altered by one hex nibble.
- `Content-Type` changed from `application/json` to `text/plain`.
- Method changed `POST` → `PUT`.
- Raw path/query reordered when the contract forbids equivalence normalization.
- Body modified by one byte inside JSON.
- `X-Hmac-Version` altered while keeping the old MAC.

These cases must **fail authentication**, as they alter signed data or violate contract constraints. Conversely, changing **header name casing** while preserving semantics must not invalidate the MAC under a lowercase-normalizing contract.

## 10. Java parser: extracting a strict single header value

This Java helper for a **Spring MVC/Servlet** project illustrates the single-valued rule. It solves reading a field cleanly, yet **does not** by itself guarantee the HTTP container preserved every raw header byte:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Collections;
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacHeaderContract {
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TIMESTAMP =
            Pattern.compile(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T" +
                    "[0-9]{2}:[0-9]{2}:[0-9]{2}Z");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{16,128}");
    private static final Pattern BODY_HEX =
            Pattern.compile("[0-9a-f]{64}");
    private static final Pattern SIGNATURE_BASE64 =
            Pattern.compile("[A-Za-z0-9+/]{43}=");

    private HmacHeaderContract() {}

    private static String single(
            HttpServletRequest request, String headerName) {
        List<String> values =
                Collections.list(request.getHeaders(headerName));
        if (values.size() != 1) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }
        String value = values.get(0);
        if (value == null || value.isEmpty()
                || value.length() > 256
                || !value.equals(value.strip())
                || value.indexOf(',') >= 0) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }
        return value;
    }

    private static String checked(
            HttpServletRequest request, String name, Pattern pattern) {
        String value = single(request, name);
        if (!pattern.matcher(value).matches()) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }
        return value;
    }

    public static ParsedHmacHeaders parsePost(
            HttpServletRequest request) {
        String version = single(request, "X-Hmac-Version");
        if (!version.equals("hmac-v1")) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }
        String contentType = single(request, "Content-Type");
        if (!contentType.equals("application/json")) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }
        return new ParsedHmacHeaders(
                version,
                checked(request, "X-Key-Id", KEY_ID),
                checked(request, "X-Timestamp", TIMESTAMP),
                checked(request, "X-Nonce", NONCE),
                checked(request, "X-Content-SHA256", BODY_HEX),
                checked(request, "X-Signature", SIGNATURE_BASE64),
                contentType);
    }

    public record ParsedHmacHeaders(
            String version,
            String keyId,
            String timestamp,
            String nonce,
            String bodySha256Hex,
            String signatureBase64,
            String contentType) {}
}
```

**Intentional limitations of this code:** `SIGNATURE_BASE64` requires standard Base64 ending with `=`, corresponding to a 32-byte MAC, yet the verifier must still **decode and verify exact 32-byte length** and consider canonical Base64 encoding per contract. `TIMESTAMP` checks string shape only, without validating calendar dates or clock skew. The `NONCE` regex checks format, **does not prove entropy**, and does not replace a nonce store.

`String.strip()` handles whitespace per Java rules and is merely a strict policy for this example; production systems must specify OWS across all HTTP stacks. Parsers must reject values containing control characters; here, allowlist regexes tightly constrain HMAC headers while `Content-Type` and version use fixed exact strings.

For requests traversing a gateway, some proxies/containers may have **already comma-joined duplicate fields** into a single string. Backend list checks remain important, yet do not replace E2E tests at the outer boundary.

## 11. Building canonical bytes and verifying the body digest

The next Java example constructs the v1 `POST` format for this lesson. `rawPathAndQuery` extraction must already follow the gateway contract, rather than using an arbitrarily rewritten URI.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.List;

public final class HmacV1Canonical {
    private HmacV1Canonical() {}

    public static byte[] bytes(
            String method,
            String rawPathAndQuery,
            HmacHeaderContract.ParsedHmacHeaders h) {

        if (!"POST".equals(method) || rawPathAndQuery == null) {
            throw new IllegalArgumentException(
                    "Wrong method or missing request target");
        }
        // Values h.* have already been parsed per strict contract.
        return String.join("\n", List.of(
                "HMAC-V1",
                "POST",
                rawPathAndQuery,
                "content-type:" + h.contentType(),
                "x-content-sha256:" + h.bodySha256Hex(),
                "x-key-id:" + h.keyId(),
                "x-nonce:" + h.nonce(),
                "x-timestamp:" + h.timestamp()))
                .getBytes(StandardCharsets.UTF_8);
    }

    public static boolean bodyDigestMatches(
            byte[] receivedBody, String claimedLowerHex)
            throws java.security.NoSuchAlgorithmException {

        byte[] actualDigest =
                MessageDigest.getInstance("SHA-256")
                        .digest(receivedBody);
        byte[] claimedDigest = HexFormat.of()
                .parseHex(claimedLowerHex);
        return MessageDigest.isEqual(actualDigest, claimedDigest);
    }
}
```

`bodyDigestMatches` compares the digest header against the actual body digest; afterward, the verifier must still compute HMAC over `canonicalBytes`, look up the secret by `X-Key-Id`, and verify the MAC. **Matching the body digest alone is not authentication**, because an attacker can swap both an unsigned digest and the body simultaneously. Integrity comes from the MAC protecting the entire canonical request, including the digest header.

Note that `bodyDigestMatches` accepts the entire body as a byte array only to keep the sample concise; production can stream-hash via streams/`DataBuffer` with size limits. Once a filter reads the body, ensure the data remains available for the controller.

### 11.1. Never mix parsing with authorization policy

Only after verifying:

1. Mandatory headers match the contract.
2. Body digest matches raw content bytes.
3. MAC matches the secret of an active key version.
4. Timestamp is within window and nonce was unused and atomically claimed.

may the server construct an `Authentication` with the client/tenant from a trusted registry. Spring Security or business services then enforce `hasAuthority("ORDER_CREATE")`, tenant ownership, and resource policies. Client-sent `X-Key-Id` or `X-Tenant-Id` headers from the Internet never grant permissions by themselves.

## 12. Unit tests for the header parser

The example below uses `MockHttpServletRequest` from `spring-test` and JUnit 5 to test the **single-valued contract**. In a real project, add the appropriate imports and dependency configuration:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;

class HmacHeaderContractTest {
    private MockHttpServletRequest validPost() {
        var request = new MockHttpServletRequest("POST",
                "/integrations/orders");
        request.addHeader("X-Hmac-Version", "hmac-v1");
        request.addHeader("X-Key-Id", "fulfillment-v2");
        request.addHeader("X-Timestamp", "2026-11-28T03:15:00Z");
        request.addHeader("X-Nonce", "n-0000000000000001");
        request.addHeader("X-Content-SHA256",
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
        request.addHeader("X-Signature",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=");
        request.addHeader("Content-Type", "application/json");
        return request;
    }

    @Test
    void acceptsRequiredHeadersWithSingleValues() {
        var headers = HmacHeaderContract.parsePost(validPost());
        assertEquals("fulfillment-v2", headers.keyId());
        assertEquals("hmac-v1", headers.version());
    }

    @Test
    void rejectsMissingNonce() {
        var request = validPost();
        request.removeHeader("X-Nonce");
        assertThrows(BadCredentialsException.class,
                () -> HmacHeaderContract.parsePost(request));
    }

    @Test
    void rejectsConflictingDuplicateKeyIds() {
        var request = validPost();
        request.addHeader("x-key-id", "reporting-v1");
        assertThrows(BadCredentialsException.class,
                () -> HmacHeaderContract.parsePost(request));
    }

    @Test
    void rejectsCommaJoinedKeyIds() {
        var request = validPost();
        request.removeHeader("X-Key-Id");
        request.addHeader("X-Key-Id",
                "fulfillment-v2, reporting-v1");
        assertThrows(BadCredentialsException.class,
                () -> HmacHeaderContract.parsePost(request));
    }

    @Test
    void rejectsUnknownContractVersion() {
        var request = validPost();
        request.removeHeader("X-Hmac-Version");
        request.addHeader("X-Hmac-Version", "hmac-v99");
        assertThrows(BadCredentialsException.class,
                () -> HmacHeaderContract.parsePost(request));
    }
}
```

Tests using `MockHttpServletRequest` simulate an already-parsed HTTP request, not raw socket behavior; some containers/proxies merge headers or reject invalid HTTP syntax beforehand. Signer/verifier tests must be complemented with real HMACs and golden vectors rather than testing only the parser.

### 12.1. Change one variable at a time

When constructing negative tests from a valid request, modify **one** field while keeping everything else intact. For example, create a valid signature for key A, then swap `X-Key-Id` to B **without re-signing**. Ensure the timestamp stays valid and the nonce is fresh so `401` reflects key ID/MAC binding rather than accidentally failing from clock skew or replay.

If a test omits a header while using a placeholder MAC, recognize that you are testing **parser failure**, not MAC verification. Keep testing layers distinct to avoid false positives.

## 13. Integration testing with Spring MVC and MockMvc

An integration test must wire the real security filters, request signer, and test registry:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class HmacHeaderContractMvcTest {
    @Autowired MockMvc mockMvc;
    @Autowired CapturingAuditSink auditSink;

    @Test
    void tamperingSignedTimestampReturns401()
            throws Exception {
        byte[] body = "{\"orderId\":\"O-17\"}"
                .getBytes(StandardCharsets.UTF_8);

        String originalTimestamp = "2026-11-28T03:15:00Z";
        String changedTimestamp = "2026-11-28T03:15:01Z";
        String nonce = "n-0000000000000099";
        String keyId = "fulfillment-v2";

        // Fixture testSigner uses the right test key and HMAC-V1 canonical.
        String signature = testSigner.signPost(
                "/integrations/orders", keyId,
                originalTimestamp, nonce, body);

        mockMvc.perform(post("/integrations/orders")
                .header("X-Hmac-Version", "hmac-v1")
                .header("X-Key-Id", keyId)
                .header("X-Timestamp", changedTimestamp) // Alter only the signed field
                .header("X-Nonce", nonce)
                .header("X-Content-SHA256",
                        testSigner.sha256Hex(body))
                .header("X-Signature", signature)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isUnauthorized());

        // Additional assert: business service not called / no order created.
    }
}
```

`testSigner` and `CapturingAuditSink` are **application-built test helpers**, not built-in Spring APIs. Tests must inject `Clock.fixed` into the verifier so both original and altered timestamps remain within the allowed window; the test nonce store uses an isolated namespace or resets between tests. `testSigner` must never silently re-sign when a header is mutated.

For a positive control, use the **same endpoint with a different nonce**, sign all v1 fields properly, and assert the request passes authentication; if the test client lacks `ORDER_CREATE`, the result may be `403` rather than `201`, because authorization remains separate. Ideally configure the test client with the required authority and assert a successful business response.

### 13.1. Checking responses and side effects

Do not stop at `andExpect(status().isUnauthorized())`. Assert that the HMAC security chain actually executed, no unauthenticated principal entered `SecurityContext`, audit events record `auth.failure` with `client_ref=unknown`, and services/repositories produced zero side effects.

For public error semantics, all equivalent credential failures (unknown key, bad MAC, bad timestamp) can share the same external error code such as `INVALID_REQUEST_AUTHENTICATION` to curb key enumeration. Detailed reason codes belong strictly in controlled internal logs/metrics.

## 14. WebFlux: contract testing reactive header parsing

In Spring WebFlux, read value lists via `ServerHttpRequest.getHeaders()`; never call `getFirst()` alone and silently accept duplicate headers.

An illustrative parser:

```java
import java.util.List;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.BadCredentialsException;

static String uniqueHeader(HttpHeaders headers, String name) {
    List<String> values = headers.get(name);
    if (values == null || values.size() != 1) {
        throw new BadCredentialsException("Invalid HMAC credentials");
    }
    String value = values.get(0);
    if (value == null || value.isEmpty()
            || value.length() > 256 || value.indexOf(',') >= 0) {
        throw new BadCredentialsException("Invalid HMAC credentials");
    }
    return value;
}
```

Each value must still be validated against regex/contract rules just as in MVC; this helper verifies **uniqueness** only. Never assume `HttpHeaders.getFirst` knows whether a request carried multiple values.

With `WebTestClient`:

```java
webTestClient.post()
        .uri("/integrations/orders")
        .header("X-Hmac-Version", "hmac-v1")
        .header("X-Key-Id", "fulfillment-v2",
                "reporting-v1") // Intentional duplicate
        .header("X-Timestamp", "2026-11-28T03:15:00Z")
        .header("X-Nonce", "n-0000000000000001")
        .header("X-Signature",
                "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=")
        .header("X-Content-SHA256",
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new byte[0])
        .exchange()
        .expectStatus().isUnauthorized();
```

This is a **negative header parser test**: the signature is a placeholder and the body is empty. Rely on this result to assert the duplicate header contract only when paired with audit/test instrumentation proving the parser rejected **before** MAC comparison; `401` alone could stem from the invalid placeholder signature. Against a real HTTP server, HTTP clients may transmit multiple field lines or a single comma-joined list; E2E tests are needed to check wire behavior.

To verify bodies in WebFlux, `Flux<DataBuffer>` must be read reactively with size bounds and released/replayed cleanly. Never call `block()`/`subscribe()` manually inside a `WebFilter`; `AuthenticationWebFilter`/`ReactiveAuthenticationManager` must compose full authentication before allowing handlers to proceed.

## 15. Consumer-driven contract tests and provider verification

A header contract is not only a backend test. At least three parties can break interoperability:

```mermaid
flowchart LR
    S["Client SDK / Consumer\nrequest signer"] -->|"HTTP contract"| G["API Gateway / Proxy"]
    G -->|"HTTP contract\nwith declared transforms"| P["Provider API\nSpring verifier"]
    T["Golden vectors + contract specs"] -. "verify" .-> S
    T -. "verify" .-> G
    T -. "verify" .-> P
```

### 15.1. Consumer tests

An SDK signer test must produce:

- Mandatory headers with exact names and **exactly one value**.
- Key ID/timestamp/nonce/digest/signature formats matching the contract.
- Canonical UTF-8 bytes matching the independent golden vector.
- Base64 MAC matching the test secret and actual body digest.
- Nonce non-reuse across two newly signed requests per policy.
- No signing of hop-by-hop headers or client-selected subsets omitting mandatory headers.

### 15.2. Provider tests

The backend must verify consumer-generated requests and reject tampered variants. Provider tests use an active test key/registry, a fixed `Clock`, and an isolated nonce store, asserting status, audit events, principal, and side effects.

### 15.3. Gateway contract tests

Gateway tests verify that signed header values are not altered arbitrarily, duplicates do not introduce ambiguity, connection-specific headers are not forwarded into HTTP/2/3, and client-forwarded identities are untrusted. If path rewrites are part of the contract, test the **real path through the gateway** rather than calling the backend directly.

Consumer-driven contract tools like Pact can verify **HTTP header shape** between consumer and provider, yet **do not prove cryptographic integrity by themselves**. You still need golden HMAC vectors, tamper and anti-replay tests in the verifier, and E2E checks for cross-hop transformations.

## 16. Error semantics are part of the header contract

| Scenario | Typical response | What must be guaranteed |
| --- | --- | --- |
| Missing `X-Signature`, key ID, or nonce | `401 Unauthorized` | Never bypass HMAC |
| Malformed/duplicate credential value or invalid MAC | `401` per HMAC contract | Never create an authenticated principal |
| Unsupported HMAC version | `401` or agreed credential protocol error code | Never silently fall back to a weaker version |
| Invalid HTTP message syntax/framing | `400 Bad Request` from parser/gateway | Never pass ambiguous requests to the verifier |
| Body exceeds allowed limit | `413 Content Too Large` | Never cache unbounded bodies |
| Revoked key / expired timestamp / replayed nonce | `401` | Fail closed; zero side effects |
| Valid HMAC but missing authority | `403 Forbidden` | Authentication differs from authorization |
| Key store or nonce store down | Appropriate server error, typically `503` | Never treat infrastructure failure as valid MAC |

Per HTTP semantics, `401` responses must include a `WWW-Authenticate` challenge matching the API's published authentication scheme. If the application defines a custom `HMAC` scheme, document the challenge; never return `WWW-Authenticate: Bearer` when an HMAC-only endpoint does not support Bearer tokens.

Example standardized public error response:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="integrations"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "INVALID_REQUEST_AUTHENTICATION",
  "requestId": "req-8f42"
}
```

`HMAC` in the response above is an **illustrative scheme**, not a built-in Spring Security scheme. Contract tests must verify status/response schemas never leak secrets, server-computed signatures, valid key lists, or key existence states.

## 17. Security logging and tracing in contract tests

Before the HMAC verifier succeeds, `X-Key-Id` and `X-Client-Id` are unauthenticated inputs. When a signature fails, security audits should record `client_ref=unknown`, normalized request ID/tracing context, and an internal reason code, without assigning identity from self-asserted headers.

Never emit the following into logs or test snapshots that might surface in CI artifacts:

- Production shared secrets, decoded key material, or expected MACs.
- Raw `X-Signature`, canonical requests containing PII, or sensitive raw bodies.
- Nonce and timestamp paired with a full signature, which could enable replay within the valid window.
- Raw `X-Forwarded-*` headers or request IDs containing control characters.

Keep test fixtures using **synthetic secrets**, audit reason codes from an allowlist, and route templates without logging raw URIs/queries. To pinpoint which request caused a mismatch, use gateway/backend-generated or sanitized request IDs and trace IDs; they **do not replace** credentials and should not become high-cardinality metric labels.

## 18. Contract versioning and upgrade plans

One day v2 might require additionally signing `X-Tenant-Id` or changing query canonicalization. Such a change can be incompatible even when REST endpoints and JSON schemas remain unchanged.

Recommended upgrade workflow:

1. **Define v2 independently:** required headers/version name, signed headers, canonical bytes, signature encoding, parser/body rules.
2. **Generate v1/v2 golden vectors:** positive and negative fixtures for each version; verify no downgrade paths.
3. **Time-bounded dual support on provider:** the contract router selects a verifier based on validated `X-Hmac-Version` and server policy—never "try v2, if it fails try v1".
4. **Gradual client migration:** roll out SDKs with contract-version telemetry from **authenticated** requests; never treat pre-auth key IDs as verified identity.
5. **Manage keys separately:** rotating secrets does not require changing protocol versions; continue enforcing revocation and permissions.
6. **Test gateways:** ensure proxies do not drop new headers or rewrite signed fields outside the contract.
7. **Retire v1:** after the migration deadline/compatibility window, the provider rejects v1 per policy and updates docs and CI tests.

A new v2 API **should not** accept missing or ambiguous `X-Hmac-Version` values and guess a version. If legacy clients need support, publish a separate explicitly bounded legacy contract with no silent downgrade.

### 18.1. CI contract gate

To guard against regressions, a CI pipeline may include:

```text
1. Validate format/schema of contract spec
2. Verify independent golden canonical bytes + MAC vectors
3. Run client SDK signer tests
4. Run provider parser/verifier negative and positive tests
5. Run Spring MVC MockMvc or WebFlux WebTestClient integration
6. Run gateway protocol/rewrite E2E in test environment
7. Verify 401/403/503 semantics, anti-replay, key lifecycle
8. Check audit redaction and metrics bounded labels
```

CI does not need to connect to the production secret manager. Use test secrets in fixtures with controlled clocks and nonce stores. Whenever gateway configs change, re-run the E2E suite even if Java services have not changed.

## 19. Header contract test matrix

| # | Scenario | Expected outcome | Contract aspect tested |
| --- | --- | --- | --- |
| 1 | POST with all valid headers, active key, fresh nonce | Auth succeeds; proceeds to authorization | Positive control |
| 2 | `X-Key-Id` missing or blank | `401` | Presence and non-blank |
| 3 | Duplicate `X-Key-Id` with two values | `401`/reject | Single-valued |
| 4 | Different casing of `x-key-id` header name | Does not break MAC | Case-insensitive header names |
| 5 | Different casing of key ID **value** | Per opaque ID; typically `401` | Header value semantics |
| 6 | `X-Timestamp` not in valid UTC format | `401` | Syntax |
| 7 | Timestamp modified after signing | `401` | Signed timestamp |
| 8 | Timestamp outside allowed skew | `401` | Freshness |
| 9 | `X-Nonce` modified after signing | `401` | Signed nonce |
| 10 | Reused nonce with valid MAC | `401` | Atomic replay protection |
| 11 | Two concurrent requests with same nonce | At most one request accepted | Concurrency |
| 12 | `X-Content-SHA256` missing or not 64 hex chars | `401` | Digest header syntax |
| 13 | Body altered by one byte, keeping digest/MAC | `401` | Content integrity |
| 14 | `Content-Type` modified after signing | `401` | Signed content type |
| 15 | Invalid Base64 signature or decoded length ≠ 32 bytes | `401` | Signature encoding |
| 16 | Unsupported `X-Hmac-Version` | Rejected per contract | Version binding |
| 17 | Key ID v1 revoked yet validly signed with old secret | `401` | Credential lifecycle |
| 18 | Valid Key ID signed with a different key's secret | `401` | No key fallback |
| 19 | Signed headers modified by gateway | Fail closed or verify at proper trust boundary | Proxy contract |
| 20 | `Connection: X-Signature` over H1 | Gateway rejects or backend lacks signature → `401` | Hop-by-hop semantics |
| 21 | HTTP/1.1 → HTTP/2/3 with body bytes preserved | Auth succeeds if canonical semantics unchanged | Protocol translation |
| 22 | Valid HMAC, client lacks `ORDER_CREATE` | `403`, zero side effects | Separate authorization |
| 23 | Valid HMAC, client accesses another tenant's resource | `403`/`404` | Ownership |
| 24 | Registry/nonce store unavailable | Server error, fail closed | Dependency behavior |
| 25 | Response for unknown key ID vs. known ID + bad MAC | Identical public error | Prevent key enumeration |
| 26 | Gateway passes verified client ID via internal header | Trust only protected channel/assertion | Gateway identity trust |

**Testing principle:** each negative test should change only one condition wherever possible; keep timestamp and nonce valid, body intact, and key registry populated. If all requests return `401` because the test clock is wrong, a "wrong signed header" suite can pass falsely.

## 20. Practical exercise: consumer, gateway, and provider sharing one header contract

Suppose a service exposes two endpoints:

- `GET /integrations/orders/{id}` requiring `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_CREATE`.

Two clients:

- `partner-reporting`, tenant A, holds `ORDER_READ`; keys `reporting-v1`/`reporting-v2` in rotation.
- `partner-fulfillment`, tenant B, holds `ORDER_READ` and `ORDER_CREATE`.

Tasks:

1. Write a clear v1 contract for GET and POST: required headers, signed headers, canonical bytes, raw path/query, body hash, encoding, and error responses.
2. Build a consumer signer producing test requests with complete headers; record canonical bytes and expected MACs in an independently reviewed fixture.
3. Build a parser/provider verifier enforcing **exactly one value** per mandatory header, strict formatting, and active key versions.
4. Using `MockMvc` or `WebTestClient`, write positive tests with fresh nonces, a fixed clock, and appropriate authorities.
5. Create negative tests modifying only `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `Content-Type`, body, or version after signing. Assert `401`, no principal, and no side effects.
6. Test duplicate headers with differing casing, comma-joined values, empty headers, Unicode/control characters, and length bounds.
7. Test repeated nonces across two requests, key rotation overlap, and key revocation. Never "fix" replay failures by disabling the nonce store.
8. Send requests through a real gateway/proxy: HTTP/1.1, HTTP/2 if supported, path rewrites, signed header forwarding, and `Connection` token edge cases.
9. Test `403` when a client signs validly without permission, and server errors when the nonce/key store is unavailable.
10. Integrate consumer/provider/gateway contract suites into CI, tying spec updates to golden vector updates and versioning reviews.

### Self-check questions

**1. Must the `X-Signature` header appear inside the canonical request?** Not in this v1 contract: it is the HMAC output, and feeding the output back into the input would be circular. Other headers are signed per the server-defined list.

**2. Does changing HTTP header name casing break the signature?** No, if the canonicalizer lowercases names per contract; key ID values may still remain case-sensitive.

**3. Why can't you call `request.getHeader("X-Key-Id")` and ignore duplicate headers?** Because multiple values can lead gateway and backend to select different key IDs. Enforce single-valued checks and reject ambiguity.

**4. Is a matching SHA-256 body digest enough to authenticate a request?** No. Digests do not use a secret; you must verify the HMAC protecting the digest header and mandatory fields, alongside nonce, timestamp, and key lifecycle checks.

**5. Should `traceparent` be included in default signed headers?** Not required. In v1 it exists only for observability and may be altered by gateways; do not use it as proof of identity or authority.

**6. Why must a wrong-key-ID test have a positive control?** To confirm `401` comes from the invalid key ID rather than clock, nonce, route, body, or another filter blocking every request.

**7. Does key rotation require changing `X-Hmac-Version`?** No. Shared secret versions and protocol versions are two separate scopes.

**8. If a gateway URI rewrite breaks HMAC, should the backend try every possible path?** No. Establish the trust boundary and canonical request being signed, then fix the contract or verification point.

**9. Is a valid HMAC lacking `ORDER_CREATE` a header contract error?** No. Authentication succeeded, while authorization denied access; typically `403`.

**10. Are consumer-driven HTTP contract tests sufficient to prove anti-replay?** No. Dedicated atomic nonce store, clock skew, and concurrency tests are needed even when header schemas match.

## 21. Takeaways

**A header contract is a byte-level and security-level agreement between signer, intermediary, and verifier.** It must define field names, single/multi-value rules, required/optional status, syntax, canonicalization, signed headers, body digests, gateway transformations, and error semantics. For HMAC, `X-Key-Id`, timestamp, nonce, version, and body digest must be bound per contract; `X-Signature` carries verification proof, not access rights.

A trustworthy contract test suite includes **positive controls, independent golden vectors, single-field/byte mutation negative tests, real Spring Security tests, and E2E gateway/proxy tests**. When contracts change, enforce versioning, migration, and downgrade checks; during key rotation, never skip revocation; during nonce store outages, never skip anti-replay. Only after valid HMAC verification may the server resolve the client from the registry and enforce separate **authorization/tenant policies**.
