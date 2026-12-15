# Canonical request

In HMAC request authentication, a **canonical request** is the standardized representation of an HTTP request according to rules agreed upon between client and server. The client builds the canonical string from the method, path, query, headers, and request content, then uses the secret key to compute HMAC over this string. The server reconstructs the canonical request from the received request, computes the HMAC, and compares it against the signature sent by the client.

The purpose of a canonical request is to ensure both parties sign and verify **the same logical message**, even when HTTP exhibits representation differences such as header name casing, whitespace, or query parameter ordering. If the two sides normalize differently, valid requests may be rejected; more dangerously, if normalization is ambiguous or omits critical components, an attacker can alter the request while the signature remains accepted.

This lesson belongs to the **HMAC request authentication** chapter in the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Learners will learn how to construct a stable canonical request, choose components to sign, handle URIs/queries/headers/bodies, avoid parser bugs and request smuggling, design signatures with timestamps/nonces against replay, and test client-server interoperability.

## 1. Why is a canonical request needed?

An HTTP request has multiple components:

- Method such as `GET`, `POST`, `PATCH`.
- Request target consisting of path and query.
- Headers such as `Host`, `Content-Type`, `Content-Encoding`.
- Body, which may be JSON, form data, binary, or empty.
- Authentication context such as key ID, timestamp, nonce, and algorithm name.

Some representation differences do not alter meaning under protocol rules, whereas other differences change how the server routes or processes the request. For instance, header names are case-insensitive in HTTP, while paths, duplicate query parameters, and percent-decoding can affect endpoint semantics.

If the client signs an arbitrary raw request string directly, the server may not be able to recreate the exact byte sequence for verification. Canonicalization creates a **deterministic serialization**: the same logical request under the protocol must produce the same canonical string on both sides.

### 1.1. Simple example

Suppose the client sends:

```http
POST /v1/certificates?course=java&tenant=org-7 HTTP/1.1
Host: api.example.org
Content-Type: application/json
X-Client-Date: 2026-11-22T05:00:00Z

{"learnerId":"usr-57","courseId":"java"}
```

The client and server can agree on a canonical request consisting of:

1. Uppercase HTTP method.
2. Path following specified encoding and normalization rules.
3. Query parsed, encoded, and sorted according to rules.
4. Selected headers, lowercased names, normalized values, and sorted.
5. List of signed headers.
6. Hash of the body over the received byte sequence.

This example only illustrates the structure. **There is no single universal canonical request format for all HMAC systems.** AWS Signature Version 4, HTTP Message Signatures, and internal protocols have different rules. Client and server must implement the exact same profile; do not mix rules from multiple protocols.

### 1.2. Canonicalization is not encryption

A canonical request does not conceal data. It creates a standardized representation for signing. HMAC provides integrity checks and authentication of the party holding the secret key; it does not encrypt the body, hide URLs/headers, or replace TLS.

## 2. Structure of a canonical request

A simple profile may define a canonical request consisting of fields in exact order separated by newlines:

```text
HTTP_METHOD
CANONICAL_PATH
CANONICAL_QUERY
CANONICAL_HEADERS
SIGNED_HEADERS
PAYLOAD_HASH
```

Example:

```text
POST
/v1/certificates
course=java&tenant=org-7
content-type:application/json
host:api.example.org
x-client-date:2026-11-22T05:00:00Z
content-type;host;x-client-date
<hex-sha256-of-body>
```

The lines above are an **illustrative profile**. In a real implementation, explicitly specify:

- Whether LF (`\n`) or CRLF (`\r\n`) is used as the separator in the canonical string.
- Whether there is a trailing newline.
- Encoding of the canonical string, typically UTF-8.
- Rules for handling non-ASCII bytes, Unicode, and percent-encoding.
- How an empty body is represented.
- How duplicate headers, duplicate query parameters, and empty values are handled.
- Which headers must be signed and which headers must not influence business decisions.

**Field order, separators, and encoding are part of the protocol.** You cannot let each programming language choose its own serialization and hope the HMAC matches.

## 3. Canonicalize HTTP method

The method defines the HTTP action and must be included in the signature. For example, `GET`, `POST`, `PUT`, `DELETE` cannot be swapped while preserving the signature.

A profile may require converting the method to ASCII uppercase:

```text
get  -> GET
post -> POST
PATCH -> PATCH
```

HTTP method tokens follow case rules depending on implementation and server; proxies or middleware must not alter the method after signature verification.

Principles:

- Obtain the method from the request parsed by the HTTP server, not from a client-supplied override header.
- Canonicalize via a fixed rule, e.g., ASCII uppercase if required by the profile.
- Sign the actual method used by the router.
- Never allow middleware to verify `GET` while the final handler processes a different method due to rewriting.
- If supporting extension methods, define exactly how those tokens are preserved or normalized.

If the method is omitted from the canonical request, an attacker can attempt to change the operation type while leaving other parts intact. If two server layers interpret the method differently, fix the parser/routing rather than adding another string transformation.

## 4. Canonicalize path and request target

Paths are often error-prone because URLs involve percent-encoding, slashes, Unicode, dots, and proxies that may rewrite them.

### 4.1. Do not normalize intuitively

The following forms may be interpreted differently by different libraries:

```text
/v1/users/alice
/v1/users/%61lice
/v1/a/../users/alice
/v1//users/alice
/v1/files/a%2Fb
/v1/files/a/b
```

Do not assume all the forms above are equivalent. Specifically, encoded slashes (`%2F`), dot-segments (`.`, `..`), and double slashes can affect routing or access control.

A secure system needs **the same parser and the same representation** across signature verification, routing, and authorization middleware. If a reverse proxy decodes the path and the backend decodes it a second time, a request might be verified under one path but processed under another.

### 4.2. Path rules to define

A canonical path profile should answer:

1. Use the raw request target or the path parsed by the HTTP framework?
2. Is percent-encoding preserved as-is, hex-digit normalized, or selectively decoded for certain characters?
3. Are dot-segments resolved? If so, at which layer and per which standard?
4. Are trailing slashes, double slashes, and encoded slashes preserved?
5. Is Unicode represented via UTF-8 percent-encoding or another normalized form?
6. Can proxies/gateways rewrite paths before or after verification?

In general, avoid arbitrary decode/normalize steps. A safe option is to clearly define canonicalization per a chosen URI standard/profile, reject requests with ambiguous or invalid representations, and ensure the router uses the exact verified result.

### 4.3. Path and authorization must share the same semantics

Suppose HMAC is verified on `/v1/users/%2e%2e/admin`, but the router decodes and resolves it to `/admin`. If authorization relies on a normalized path different from the signed path, the signature fails to protect the actual action.

**Rule:** the components performing HMAC verification, routing, and permission decisions must share the exact same interpretation of the request target. If that cannot be guaranteed, reject the request rather than guessing.

## 5. Canonicalize query string

Query strings can vary in parameter order, duplicate keys, empty values, `+` signs, percent-encoded characters, and Unicode characters. Client and server must agree precisely on how to convert queries into canonical form.

### 5.1. Sorting and encoding

A typical profile may:

1. Parse the query into key-value pairs, preserving duplicate keys.
2. Percent-decode according to the chosen URL rule.
3. Percent-encode keys and values using a fixed allowed character set.
4. Sort by encoded bytes/strings, with a tie-breaking rule for duplicate keys.
5. Join each pair with `=` and pairs with `&`.

For example, under a hypothetical profile:

```text
Raw query:
z=last&course=java&tag=b&tag=a&empty=&flag

Canonical query:
course=java&empty=&flag=&tag=a&tag=b&z=last
```

The example above chooses the rule that a parameter without `=` is represented with an empty value and duplicate `tag` entries are sorted by value. Another protocol might preserve duplicate order or distinguish those cases. **Do not apply this example if an actual profile specifies otherwise.**

### 5.2. Cases to test

| Input | Canonicalization question |
| --- | --- |
| `a=1&a=2` | Keep both values? Is order significant? |
| `a=` and `a` | Considered equivalent or distinct? |
| `q=a+b` and `q=a%20b` | Does `+` mean space under form encoding or a literal plus? |
| `x=%2f` and `x=%2F` | How are hex digits in percent-encoding normalized? |
| `name=%C3%A1` | Under what rules are UTF-8 bytes kept/encoded? |
| `a=1&b=2` and `b=2&a=1` | Is parameter order ignored under the profile? |
| `a=1&&b=2` | Is an empty segment in the middle rejected or skipped? |

Do not call a generic query parsing function and assume its behavior matches every framework. Many libraries have distinct rules for `+`, duplicate keys, empty values, and Unicode.

### 5.3. Duplicate parameters are a source of ambiguity

If signature middleware reads the first value of `role=reader&role=admin`, while the business handler reads the last value, the two layers make different decisions. HMAC remains valid on the middleware's canonical form, yet the handler uses a different value.

How to handle:

- Choose a single duplicate-parameter rule and enforce it across all layers.
- For parameters not allowed to repeat, reject when appearing multiple times.
- If duplicates are allowed, sign the complete list and ensure the handler consumes that exact list in the same order/rule.
- Never silently convert the query into a map if the map discards repeated values.
- Test the proxy, gateway, framework, and application parser against the same test vector suite.

## 6. Canonicalize headers

HTTP header names are case-insensitive. Header values, meanwhile, can involve whitespace, value lists, duplicate fields, and header-specific rules.

A canonical header profile typically:

- Selects a mandatory set of headers to sign.
- Converts header names to ASCII lowercase.
- Normalizes whitespace according to a defined rule.
- Sorts headers by name.
- Represents duplicate headers per profile rules.
- Records the list of signed header names so the server knows which headers were protected.

Example:

```http
Host: api.example.org
Content-Type: application/json
X-Request-Date: 2026-11-22T05:00:00Z
X-Tenant-ID: org-7
```

Can produce canonical headers:

```text
content-type:application/json
host:api.example.org
x-request-date:2026-11-22T05:00:00Z
x-tenant-id:org-7
```

List:

```text
content-type;host;x-request-date;x-tenant-id
```

This is an illustrative profile. A protocol may require specific headers such as `host`, `date`, `content-digest`, or specify different normalization rules.

### 6.1. Which headers should be signed?

Headers affecting routing, body parsing, tenant, content, and security context usually need consideration. For example:

- `host` or authority: binds the request to the target service.
- `content-type`: binds body interpretation.
- `content-encoding`: binds body decompression.
- `content-digest` or payload hash: binds content.
- Timestamp/date and nonce: binds time/transaction.
- Tenant or idempotency headers if they influence business decisions.

There is no need to mechanically sign every header. Hop-by-hop headers like `Connection`, `Transfer-Encoding`, or metadata added by proxies can change in transit; handle them according to protocol and topology. The key point is that **every header affecting request action or interpretation must be protected or independently controlled**.

### 6.2. Duplicate headers and whitespace

Example:

```http
X-Tenant-ID: org-7
x-tenant-id: org-9
```

If a proxy merges the two headers into one string while the application reads the first header, the two sides can interpret different tenants. Do not merely lowercase and concatenate strings arbitrarily.

Specify:

- Which headers may appear only once.
- Which headers may repeat and how values are combined.
- Where OWS (optional whitespace) is trimmed.
- Whether commas in values act as semantic list separators or literal data characters.
- Whether duplicate or ambiguous headers are rejected.

For identity, tenant, content length, host, and security headers, rejecting duplicate/ambiguous representations is usually safer than guessing.

## 7. Canonicalize body and payload hash

HMAC must bind the body content if the body affects the operation. A common approach is to compute the hash of the **body byte sequence** and include the hash value in the canonical request.

Example:

```text
payload_hash = SHA-256(raw_body_bytes)
payload_hash_hex = lowercase_hex(payload_hash)
```

The canonical request can include `payload_hash_hex`, after which HMAC is computed over the entire canonical string.

### 7.1. Hash bytes, not arbitrarily parsed and re-serialized JSON

The following two JSON documents may have identical data-level meaning but different byte sequences:

```json
{"name":"Mai","active":true}
```

```json
{
  "active": true,
  "name": "Mai"
}
```

If the protocol requires hashing the raw body, these two bodies produce different hashes. Client and server must hash the exact byte sequence actually transmitted. Never have the client sign compact JSON while the server parses and re-serializes it with a different field order.

If you want to sign a canonical JSON representation, choose an explicit canonical JSON standard, apply it identically on both sides, and avoid discrepancies in numbers, Unicode, duplicate property names, or escaping. For HTTP request signing, hashing raw body bytes is usually easier to specify reliably if transport and middleware preserve the byte sequence.

### 7.2. Compression and content encoding

If a request has `Content-Encoding: gzip`, determine whether the hash is computed on compressed bytes or the decoded representation. The system must sign the content encoding header and specify precisely which layer computes the digest. If a proxy automatically decompresses and the backend hashes the decompressed body while the client signed compressed bytes, signatures will fail to match; if layers interpret it inconsistently, vulnerabilities can arise.

A sound principle is to verify the signature at a layer with access to the exact byte representation defined by the protocol, then ensure downstream processes the exact verified content. Never allow the body to be transformed between verification and business execution.

### 7.3. Empty body and streaming body

For an empty body, the profile must specify the hash of an empty byte string rather than arbitrarily omitting the payload hash field. For large/streaming bodies, a digest header, trailer, or chunk signing mechanism may be needed; follow a supported protocol. Never read only part of a body for verification while processing a full body differing from what was signed.

## 8. From canonical request to HMAC signature

After constructing the canonical request, the client computes HMAC with the secret key under the configured algorithm, typically HMAC-SHA-256 in a modern protocol:

```text
canonical_request = serializeCanonicalRequest(request)
signature = HMAC-SHA-256(secret_key, UTF8(canonical_request))
signature_hex = lowercase_hex(signature)
```

The server reconstructs the canonical request from the received request and recomputes HMAC. Compare signatures using a **constant-time comparison** function to prevent timing side-channels; simultaneously check key ID, key status, algorithm, and timestamp.

A hypothetical header:

```http
Authorization: HMAC keyId="client-42", algorithm="hmac-sha256", headers="content-type;host;x-request-date", signature="<hex-signature>"
X-Request-Date: 2026-11-22T05:00:00Z
```

This is illustrative syntax, not a universal HTTP standard. Do not invent a custom header format when an interoperable protocol already exists in a product; if building a custom protocol, implement versioning, test vectors, and security reviews.

### 8.1. Client-side pseudocode

```text
signRequest(request, key):
    bodyBytes = serializeBodyExactlyOnce(request.body)
    payloadHash = SHA256(bodyBytes)

    canonical = canonicalize(
        method = request.method,
        rawTarget = request.rawTarget,
        selectedHeaders = request.headers,
        payloadHash = payloadHash,
        profileVersion = "v1"
    )

    signature = HMAC_SHA256(key.secret, UTF8(canonical))

    return request.withBody(bodyBytes).withSignature(
        keyId = key.id,
        profile = "v1",
        signature = base64url(signature)
    )
```

The client must sign the exact body bytes it transmits. Re-serializing the body after signing can make the body diverge from the signature.

### 8.2. Server-side pseudocode

```text
verifyRequest(request):
    parsed = strictParse(request)
    key = lookupKeyById(request.signature.keyId)
    require key exists and key.status == "active"
    require key.algorithm == "HMAC-SHA-256"
    require key.profileVersion is accepted

    verifyTimestampAndReplayContext(request, key)

    bodyBytes = readBoundedRawBody(request)
    payloadHash = SHA256(bodyBytes)

    canonical = canonicalizeUsingTrustedProfile(
        method = request.method,
        rawTarget = request.rawTarget,
        selectedHeaders = request.headers,
        payloadHash = payloadHash,
        profileVersion = key.profileVersion
    )

    expected = HMAC_SHA256(key.secret, UTF8(canonical))
    supplied = decodeSignatureStrictly(request.signature.value)

    require constantTimeEqual(expected, supplied)
    markNonceConsumedAtomically(request.nonce, key.id)
    passVerifiedBodyToHandler(bodyBytes)
```

The pseudocode highlights the order: identify trusted key/profile, check timestamp/replay, read bounded body, canonicalize, compute HMAC, constant-time compare, and forward only the verified body. Real implementations must handle error handling, size limits, timeouts, concurrency, and atomic nonce consumption.

## 9. Replay protection and request binding

HMAC verifies that a request was created by a party knowing the secret, but if an attacker captures a signed request, they can resend that exact request. A valid signature does not automatically prove the request is fresh.

To mitigate replay:

- **Timestamp:** Sign the timestamp/date and reject requests outside the allowed time window.
- **Nonce:** Client generates a unique random value; server stores or caches used nonces scoped by key and validity window.
- **Request ID/idempotency key:** Used for business operations requiring guaranteed single execution or safe retries.
- **Body digest:** Binds body content to the signature.
- **Method/path/query/authority:** Binds the request to the right action and target service.
- **Key status/rotation:** Enables disabling compromised keys.

Timestamp is not enough on its own: within the acceptance window, an attacker can still replay. Nonces must be checked and marked used **atomically** so that if two concurrent requests use the same nonce, only one is accepted. In multi-node systems, replay state must be shared or consistently partitioned.

For non-idempotent operations such as issuing certificates or debiting funds, add business-layer idempotency. Signature replay prevention and business idempotency are two distinct controls.

## 10. Request smuggling and parser differentials

A major risk of canonical requests is that **client, proxy, signature middleware, and application handler may interpret the same request differently**. This is a parser differential; in certain scenarios it contributes to HTTP request smuggling or authorization bypass.

Examples of points requiring attention:

- Multiple `Content-Length` headers or conflicts between `Content-Length` and `Transfer-Encoding`.
- Duplicate headers or headers merged differently across proxies.
- Path percent-encoding decoded once at the gateway and a second time at the backend.
- Duplicate query parameters where the first parser picks the first value and the subsequent parser picks the last value.
- HTTP/2 or HTTP/3 `Host` and authority mapped inconsistently when downgraded to HTTP/1.1.
- Body decompressed, transcoded, or modified before the handler processes it.

Mitigations:

1. Use up-to-date, explicitly configured HTTP parsers and gateways; reject ambiguous message framing.
2. Verify signatures at a boundary sharing the exact representation with the handler, or pass a verified request object without re-parsing under different rules.
3. Strip client-supplied headers intended for internal proxy use; the proxy sets trusted headers on authenticated connections.
4. Reject duplicate headers/queries in security-sensitive fields unless an unambiguous handling rule exists.
5. Test end-to-end through the full chain of proxies, load balancers, middleware, and routers—not only unit tests of the canonicalizer.
6. Never allow downstream to alter method, path, tenant, or body after verification without re-verifying signatures or equivalent controls.

Canonicalization cannot fix an architecture where request-handling layers disagree. **The verified representation must be the executed representation.**

## 11. Versioning and canonicalization compatibility

Canonicalization is part of the protocol. Changing query sorting, path normalization, or header lists can invalidate old signatures.

Define:

- **Profile/version ID:** For example `canonical-v1`, understood identically by client and server.
- **Algorithm ID:** Such as `hmac-sha256`; never let the client pick weak or unsupported algorithms.
- **Signed header set:** Explicit list, preventing clients from omitting mandatory headers.
- **Encoding/separator:** UTF-8, LF, field order, and exact byte rules.
- **Key metadata:** Key ID bound to tenant/client, profile, and status.
- **Migration:** Allow a bounded transition window and avoid unsafe fallback.

Never try multiple canonicalization profiles until one matches if doing so lets an attacker exploit parser ambiguity. The server should select the profile from key metadata or trusted configuration, then verify in one unambiguous way.

## 12. Testing canonical requests

A solid canonicalizer needs shared test vectors across multiple client/server languages. Each vector should include the raw request, canonicalized components, byte-for-byte canonical string, payload hash, and expected HMAC result.

### 12.1. Required test categories

| Category | Input/change | Expected outcome |
| --- | --- | --- |
| Method | Change `GET` to `POST`. | Signature becomes invalid. |
| Path | Change segment, encoded slash, or dot-segment. | Invalid signature or request rejected per profile. |
| Query order | Change order of non-duplicate parameters. | If profile mandates sorting, canonical string stays same; otherwise, must differ. |
| Duplicate query | Add duplicate key or swap value order. | Duplicate rule applied; no parser silently drops data. |
| Header case | Change `X-Date` to `x-date`. | If header names are canonicalized lowercase, signature stays valid. |
| Header value | Add whitespace or duplicate header. | Follows normalization rules; ambiguous fields may be rejected. |
| Body | Change a single byte in JSON/binary. | Payload hash and signature must change. |
| Content encoding | Compress or decompress body. | Accepted only if profile defines matching representation and digest. |
| Timestamp | Send request outside window. | Rejected even when HMAC matches. |
| Nonce | Resend consumed nonce. | Reject replay; test concurrency. |
| Audience/host | Send signature intended for another API. | Rejected due to authority/host mismatch. |
| Parser chain | Send request through gateway and backend. | Every layer agrees on signed method/path/header/body. |

### 12.2. Illustrative test vector

A fixture can be stored in JSON:

```json
{
  "profile": "canonical-v1",
  "method": "POST",
  "path": "/v1/certificates",
  "query": "course=java&tenant=org-7",
  "headers": {
    "content-type": "application/json",
    "host": "api.example.org"
  },
  "bodyUtf8": "{\"learnerId\":\"usr-57\"}",
  "expectedCanonicalFields": [
    "POST",
    "/v1/certificates",
    "course=java&tenant=org-7",
    "content-type:application/json\nhost:api.example.org",
    "content-type;host",
    "<payload-sha256>"
  ]
}
```

In actual tests, `<payload-sha256>` must be replaced with the exact hash of the body bytes; the expected signature must also be generated with a fixed non-production test secret. Never use fixtures containing real secrets.

### 12.3. Property-based and differential tests

Beyond fixed examples, valid queries/headers/paths can be randomly generated to check properties:

- The same request under the profile must produce identical canonical bytes on client and server.
- Changing any signed component must cause signature verification to fail.
- Unsigned components must not alter routing/permission decisions in dangerous ways.
- Parsers from the gateway, signature middleware, and handler must agree on representation.
- Duplicate/ambiguous inputs are rejected consistently.
- Serialization/parsing must never drop or inject signed data.

## 13. Canonical request implementation checklist

- [ ] Choose a versioned canonicalization profile; do not mix rules from multiple protocols.
- [ ] Precisely define method, path, query, headers, payload hash, field order, separators, and encoding.
- [ ] Use the exact same representation for signature verification, routing, and authorization.
- [ ] Specify percent-encoding, Unicode, dot-segments, encoded slashes, trailing slashes, and duplicate queries.
- [ ] Specify signed headers, required headers, lowercasing, whitespace, and duplicate headers.
- [ ] Sign host/authority, content type/encoding, tenant, or metadata if they affect decisions.
- [ ] Hash exact body byte sequences; do not parse/serialize JSON arbitrarily between client and server.
- [ ] Protect message framing; reject Content-Length/Transfer-Encoding conflicts and ambiguous requests.
- [ ] Compute HMAC via standard libraries and compare signatures in constant time.
- [ ] Enforce key ID, algorithm, profile, timestamp, nonce, and audience per policy.
- [ ] Prevent replay using timestamps + single-use nonces/caches; handle atomically and distributedly.
- [ ] Use idempotency for business actions unsafe to execute repeatedly.
- [ ] Enforce body size limits, timeouts, and rate limits; do not let HMAC verification become a DoS vector.
- [ ] Never write secrets, sensitive signature material, or credentials to logs.
- [ ] Test cross-language test vectors and end-to-end through proxy/gateway/router.
- [ ] Establish clear versioning/migration when changing canonicalization profiles.

## 14. Self-check questions

**1. What is a canonical request used for?**  
It creates a deterministic request representation so client and server compute HMAC on the exact same logical message, eliminating representation differences and protecting selected components.

**2. Is there one canonicalization rule that applies to all HMAC APIs?**  
No. You must follow a specific profile/protocol and explicitly define byte sequences, fields, order, encoding, and separators.

**3. Why must method, path, and query be signed?**  
Because they determine the action and target resource. If omitted, the request could be redirected to another endpoint or modified parameters without invalidating the signature.

**4. Why must the body hash be based on the exact byte sequence?**  
Because JSON can be serialized in multiple ways. If client and server hash two different representations, signatures fail to match or one layer may process a different body from the one verified.

**5. Does a valid HMAC prevent replay?**  
Not automatically. An attacker can resend a signed request. Timestamps, nonces, a replay cache, and purpose-appropriate idempotency are required.

**6. Why are duplicate queries/headers dangerous?**  
Different parsers may pick the first value, last value, or merge them differently. Signature middleware and business handlers could process the request in two incompatible ways.

**7. Can paths be normalized by decoding all percent-encoding?**  
Not arbitrarily. Encoded slashes, dot-segments, and Unicode can affect routing; follow a profile unified across proxy and router, or reject ambiguous representations.

**8. Does HMAC encrypt requests or provide non-repudiation?**  
No. HMAC provides integrity checks and authentication of a shared-secret holder; requests still require TLS, and multiple parties holding the secret prevents sole attribution.

**9. If changing the canonicalization profile, is versioning needed?**  
Yes. Client and server must know precisely which profile is used; migration must be bounded without ambiguous fallbacks.

**Takeaway:** A canonical request is a byte-level contract between client and server. Normalize method, path, query, headers, and body under a versioned profile; ensure the exact same representation is signed, verified, and executed; handle duplicate/ambiguous inputs; and combine timestamps, nonces, idempotency, and key management to protect requests across their entire lifecycle.
