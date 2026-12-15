# Canonicalization Checklist: Summary and Verification of the HTTP HMAC Signing Contract

## 1. Purpose: One Different Byte Means a Different Signing Contract

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module covers authenticating HTTP requests using HMAC with a **shared secret** and a **canonical request** composed of method, URI, headers, and/or body per the signing contract. The system must also check timestamp/nonce against replay, manage key lifecycle and rotation, test gateways/proxies, and separate **authentication** from **authorization**. The **"Canonicalization Checklist"** lesson in the **HMAC Authentication Summary** chapter serves as the final verification table before putting an HMAC signing protocol into production or changing its version.

Canonicalization maps **an HTTP request in a mutually agreed manner** to a deterministic byte sequence fed into HMAC. If the client signs `M1` and the server computes HMAC over `M2`, differing by even a single byte causes signature verification to differ:

\[
\mathrm{Signature}=\mathrm{HMAC}_{K}(\mathrm{CanonicalBytes}(\mathrm{Request}))
\]

More dangerous than a **false reject** is when the verifier **omits a field that needs protection**, tries multiple canonicalization profiles, or trusts unverified input—allowing an attacker to alter a business-significant attribute while the signature is still accepted.

Example:

```text
Request A: POST /orders/42/approve, amount=100
Request B: POST /orders/42/approve, amount=900

If the body affects the business outcome but is NOT part of the signed message,
both requests can share the same MAC despite different amounts.
```

A proper checklist does not merely ask "does HMAC-SHA256 work?", it confirms **exactly which bytes are signed, where they are obtained, when they are checked, and which components could transform them**.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Specify a **versioned canonicalization contract** so client, gateway, and backend implement independently yet produce identical bytes.
2. Audit method, raw target/path/query, signed headers, body digest, encoding, delimiters, key ID, and timestamp/nonce.
3. Identify inputs to **reject** rather than auto-fix or guess: duplicate headers, malformed percent-encoding, unsupported algorithms, ambiguous paths.
4. Check proxy rewrites, HTTP/1.1–HTTP/2, container normalization, and trust boundaries of forwarded metadata.
5. Produce golden vectors and negative tests; explain why testing "client and server sharing the same code" is not an independent oracle.
6. Separate **canonicalization**, MAC, key policy, freshness/replay, authentication, authorization, and business idempotency.
7. Use a release checklist and a 401 troubleshooting runbook without lowering signing standards.

### 1.2. Rules for Using This Checklist

Each check item should have four components:

| Field | Mandatory Question |
| --- | --- |
| **Contract** | Which exact bytes and behaviors does the specific profile/version define? |
| **Enforcement** | Where do client, verifier, and gateway/parser enforce that rule? |
| **Evidence** | Which golden vector, negative test, proxy test, or CI assertion proves it? |
| **Failure semantics** | On failure, how does it reject/fail closed, and who is alerted? |

Do not mark PASS just because "it works on localhost" without testing proxies and invalid cases. Parameters in this lesson are **illustrative profiles**, not a universal HTTP HMAC standard applicable out-of-the-box to every API.

## 2. Quick Checklist: 24 Non-Negotiable Conditions

Read this table before diving into each technical section. `P0` represents foundational safety conditions; `P1` represents compatibility/operational conditions. Both must be verified within the product scope.

| ID | Priority | Condition to Confirm | Minimum Evidence |
| --- | --- | --- | --- |
| CAN-01 | P0 | Signing protocol has an explicit **version/domain separator** | Golden bytes include version prefix |
| CAN-02 | P0 | Method has a single canonical rule | `POST→PUT` invalidates MAC |
| CAN-03 | P0 | Request target is taken from a **trusted perspective** | Gateway/backend use expected target |
| CAN-04 | P0 | Path/percent-encoding is not arbitrarily decoded/re-encoded | `%2F`, `%252F`, dot-segment tests |
| CAN-05 | P0 | Query preserves repeated names, empty values, and order per spec | `a=1&a=2`, `a=` fixtures |
| CAN-06 | P0 | Signed headers list and order are deterministic | Golden header block |
| CAN-07 | P0 | Duplicate security headers are rejected per policy | Multiple/comma-combined tests |
| CAN-08 | P0 | Whitespace/value normalization is exact; rejects CRLF injection | OWS/obs-fold tests |
| CAN-09 | P0 | Raw body vs. normalized body is explicitly chosen | Single byte flip changes digest/MAC |
| CAN-10 | P0 | Body digest has fixed algorithm/encoding | SHA-256 hex vector |
| CAN-11 | P0 | Canonical message encoding specified at byte level | UTF-8/LF/no trailing LF test |
| CAN-12 | P0 | Key ID is bound into signed request/policy | Swapping key ID keeping MAC → reject |
| CAN-13 | P0 | Timestamp and nonce are **both signed** | Altering either keeping MAC → reject |
| CAN-14 | P0 | Algorithm/protocol version cannot be downgraded by caller | Unknown alg/version → reject |
| CAN-15 | P0 | Verifier selects exactly one candidate key | Never tries historical secrets |
| CAN-16 | P0 | Key/client revocation holds even when MAC matches | Revoked → no Authentication |
| CAN-17 | P0 | Signature bytes match format/length; no ambiguous encoding | Malformed/truncated tests |
| CAN-18 | P0 | Freshness + atomic nonce reservation after valid MAC | Cross-instance replay rejected |
| CAN-19 | P0 | Identity/authority never comes from unsigned/untrusted headers | Forged tenant/role → deny |
| CAN-20 | P0 | Gateway does not alter signed fields post-verify into a different backend meaning | Trusted assertion/route tests |
| CAN-21 | P1 | HTTP/1.1–HTTP/2 and framework parsers follow the same profile | Real proxy integration |
| CAN-22 | P1 | Golden vectors have an oracle **independent** of code under test | Versioned fixture |
| CAN-23 | P1 | Logs/metrics do not leak secret/MAC/nonce/body | Sentinel/redaction tests |
| CAN-24 | P1 | Cutover/rollback have compatibility matrix/security gates | 401/403/5xx, no downgrade |

**Rule:** Never waive a P0 without isolation controls and proper approval. Elevated `400/401` after canonicalization changes may indicate a compatibility bug; **do not fix it by removing method/path/body from the signature**.

## 3. A Profile Must Be Defined Before Implementation

An HMAC API has no "default canonical request." For the same HTTP request, different systems may sign the raw URI, normalized URI, body digest, or different headers. Canonicalization is **wire protocol**, not an internal detail to tweak casually between releases.

### 3.1. Reference Profile

Assume contract `HMAC-REQ-V1` for the lab:

```http
POST /api/orders?channel=web&tag=a&tag=b HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Hmac-Key-Id: client-a-key-01
X-Hmac-Timestamp: 2026-11-28T08:00:00Z
X-Hmac-Nonce: 00112233445566778899aabbccddeeff
X-Hmac-Version: v1
X-Hmac-Signature: <64 lowercase hex chars>

{"orderId":"DEMO-001","amount":100}
```

**This profile specifies:**

- Only `POST` method.
- Raw request target is signed verbatim as received at the trusted verification point: `/api/orders?channel=web&tag=a&tag=b`. Do not sort, decode, or re-encode the query.
- `Content-Type` must have exact single value `application/json`.
- `X-Hmac-Key-Id` has a bounded format, serves solely to select the candidate key, and **is signed**.
- `X-Hmac-Timestamp` is ISO-8601 UTC to whole seconds with trailing `Z`; `X-Hmac-Nonce` consists of 16 CSPRNG bytes encoded as 32 lowercase hex characters.
- `X-Hmac-Version` must equal `v1` and is among signed fields; any other version is rejected.
- Body hash is computed from **raw bytes** using SHA-256, lowercase hex digest; no JSON normalization.
- Canonical text has **9 lines**, joined by LF `0x0A`, no trailing LF; UTF-8. Signature is 32-byte HMAC-SHA256 encoded as 64 lowercase hex characters.
- `Host` and `Content-Length` **are excluded from the lab profile**. In production, threat-model authority/host binding or authenticated routing; never assume omitting `Host` is always safe.
- `X-Hmac-Signature` must not be included in the signed message itself, avoiding self-reference.

### 3.2. Byte-Level Canonical Format

```text
HMAC-REQ-V1
POST
/api/orders?channel=web&tag=a&tag=b
content-type:application/json
x-hmac-key-id:client-a-key-01
x-hmac-timestamp:2026-11-28T08:00:00Z
x-hmac-nonce:00112233445566778899aabbccddeeff
x-hmac-version:v1
<sha256-raw-body-hex>
```

In fixtures, **replace the final placeholder with the actual digest** to form a complete vector. Never copy `<sha256-raw-body-hex>` as literal signing data. Add no blank lines or trailing newline; keep the exact order.

### 3.3. Versioning Is a Boundary, Not a Slogan

Some systems choose to sort query parameters, sign `host` or `date`, use Base64 body digests, or use Base64URL signatures. Those choices can be valid **when fully defined in the contract and testable**, but never mix them via "flexible client, guessing server."

```text
profile-id: HMAC-REQ-V1
content-type: application/json (exact value)
signed-methods: [POST]
request-target: raw path + raw query, no normalization
signed-header-order:
  content-type
  x-hmac-key-id
  x-hmac-timestamp
  x-hmac-nonce
  x-hmac-version
body-digest: SHA-256(raw bytes), lowercase hexadecimal
canonical-delimiter: LF, no trailing LF
canonical-text-charset: UTF-8
mac: HmacSHA256, 32 bytes, lowercase hexadecimal
nonce: 16 CSPRNG bytes / 32 lowercase hex characters
timestamp: ISO-8601 UTC seconds, signed
duplicate-security-headers: reject
unsupported-protocol-and-algorithms: reject
```

`HMAC-REQ-V1` is a **domain/version separator** preventing accidental reuse of the same message format across different protocols. To add `HMAC-REQ-V2`, introduce a new profile rather than silently mutating V1 while clients rely on it.

## 4. Method, Raw Target, and Path: Sign the Exact Action the Server Executes

### 4.1. Method

**Checklist:**

- [ ] Method is obtained from the trusted HTTP parser/router, not from a caller-supplied `X-HTTP-Method-Override` header unless the protocol explicitly supports and signs it.
- [ ] Contract specifies casing, allowed methods, and `HEAD`/`GET`/`POST`/`PUT`/`PATCH`/`DELETE` semantics.
- [ ] Changing the method while keeping the signature must be rejected.
- [ ] Gateway does not alter the method between verification and business execution.

If the client signs `GET` yet the framework interprets the request as `POST` due to method override, **the executed action** is no longer the signed action.

### 4.2. Raw Path or Normalized Path?

The following paths might route to the same resource or differ depending on the router/framework:

```text
/api/orders/123
/api/orders/123/
/api//orders/123
/api/orders/%31%32%33
/api/orders/123/../124
/api/orders/%2Fadmin
/api/orders/%252Fadmin
```

If the verifier **percent-decodes once** while the router decodes twice, both components may resolve two different resources. **Never** call `URLDecoder.decode(path)` and assume it is the target the server will process: `URLDecoder` is designed for `application/x-www-form-urlencoded` data, not general HTTP path canonicalization.

Mandatory questions to answer:

1. Does the client sign the raw origin-form target (`/path?query`), absolute URI, or canonical normalized target?
2. How does the router handle encoded slash `%2F`, encoded dot-segments, or semicolon path parameters?
3. Does the container/gateway collapse `//`, `/./`, `/../`, or percent-decode?
4. If the gateway rewrites `/public` to `/internal`, which component verifies and against which target?
5. Do the handler and authorization layer use the **same resource semantics** as the authenticated target?

**The lab** chooses the raw target and a fixed route; production may choose a normalized target with a tight specification. Both require **parser differential tests**.

### 4.3. Reject Ambiguity, Never Try Multiple Normalizations

```java
// Anti-pattern: accept if ANY path form matches the MAC.
for (String candidatePath : List.of(
        rawPath,
        decodeOnce(rawPath),
        normalizeSlashes(rawPath))) {
    if (hmacMatches(candidatePath, signature)) {
        return authenticated;
    }
}
```

Instead, **select one canonicalization profile based on signed version and server policy**, then reject malformed/ambiguous input. Never try decoded, normalized, or slash-trimmed paths to "rescue" a 401.

### 4.4. Host/Authority and Virtual Hosting

If routing or tenancy depends on `Host`, scheme, port, or virtual host, **failing to sign authority** may allow a signature to be replayed on another host in some designs. You must:

- Bind host/authority into the signature according to defined rules for casing, default ports, IDN, and trusted forwarding; **or**
- Bind the key to authority/ingress/route in server-side policy and **test against cross-host replay**.

Do not ambiguously include `Host` in signed fields if a proxy rewrites `Host` prior to verification; and never trust `X-Forwarded-Host` supplied by an Internet caller.

## 5. Query String: A Query Map Is Not the Raw Query

### 5.1. Mandatory Fixtures

```text
?a=1&b=2
?b=2&a=1
?a=1&a=2
?a=2&a=1
?a=
?a
?a=&a
?q=hello+world
?q=hello%20world
?q=%2F
?q=%2f
?unicode=%C3%A9
?unicode=e%CC%81
```

These strings may become equivalent after certain decode/normalization passes yet have **different raw bytes**. Profile `HMAC-REQ-V1` chooses the unsorted raw query: `?a=1&b=2` differs from `?b=2&a=1`. If a system chooses a normalized query, it must clearly define:

- Sort by **encoded bytes** or decoded Unicode strings?
- Do repeated names preserve original order or sort by value?
- Are `?a` and `?a=` distinguished?
- Are `+` and `%20` treated identically?
- Is `%2f`/`%2F` case-normalized?
- Does an empty query `?` differ from an absent query?
- How is malformed percent-encoding (`%`, `%G0`, truncated multibyte) handled?
- Is Unicode NFC/NFD normalized, at which step, and does it affect resource semantics?

### 5.2. Never Drop Duplicate Query Values

Wrong:

```java
// Semantically wrong when the contract requires the raw query.
String account = request.getParameter("account");
// Many servlets/containers pick the first value, while another handler may pick the last.
```

For `?account=alice&account=bob`: if the verifier signs only `alice` while the controller uses `bob`, the signature protects **a different value than the one acted upon**. For a raw-target profile, keep the raw query at the trusted verification point; for a normalized profile, parse into an **ordered list of pairs** preserving duplicates and handle consistently. Avoid `Map<String,String>` if it drops data.

### 5.3. Never Log Raw Queries When Handling 401s

Queries can contain PII, tokens, or resource identifiers. Log route template, profile ID, stage, reason code, and trusted correlation ID; avoid raw target/query or unkeyed hashes of low-entropy values (which can be dictionary-guessed).

## 6. Headers: Names, Values, Duplicates, and Signed Field Set

### 6.1. Canonical Header Names and Order

HTTP field names are case-insensitive; in HTTP/2 they are typically lowercase. The illustrative profile canonicalizes header names to lowercase and uses a **fixed order**:

```text
content-type
x-hmac-key-id
x-hmac-timestamp
x-hmac-nonce
x-hmac-version
```

Do not derive ordering from `HashMap.entrySet()` or packet order because proxies may reorder headers. Never mix an "alphabetically sorted" profile with a "predefined order" profile without versioning.

### 6.2. Header Values and OWS

Header values can have leading/trailing optional whitespace (OWS), and HTTP parsers sometimes normalize OWS automatically. Profile `HMAC-REQ-V1` applies **strict value formatting on parser output**: exact `Content-Type` `application/json`; security fields use constrained patterns disallowing comma-combined values.

```text
Content-Type: application/json               -> allowed
Content-Type: application/json;charset=utf-8 -> reject in lab
X-Hmac-Version: v1                           -> allowed
X-Hmac-Version: v1, v2                       -> reject
X-Hmac-Nonce: <32 lowercase hex>             -> allowed
```

Do not promise to compare raw wire values when the framework already normalizes whitespace before application code reads the header. Rules must align with the **parser semantics actually executed by ingress** and reject representations that cannot be safely distinguished. Check control characters, CRLF/obs-fold, and non-ASCII in security headers per contract.

### 6.3. Duplicate Security Headers

```http
X-Hmac-Key-Id: client-a-key-01
X-Hmac-Key-Id: client-b-key-09
```

A gateway might pick the first, the backend might pick the last, or both values might be joined by a comma. This is a **parser differential** that can cause verifier and controller to see different identities. Checklist:

- [ ] Security headers have **exactly one occurrence**; if the parser already joined them, reject comma/non-contract representations.
- [ ] Header names differing in casing are still **the same name**, not two valid occurrences.
- [ ] `getHeader(name)` returning one string does not prove there are no duplicates; test `getHeaders(name)` and gateway behavior.
- [ ] Reject obs-fold, CRLF, newline injection, or multi-value serialization outside the contract.
- [ ] `X-Verified-Client` or forwarded identity assertions from the Internet are stripped/overwritten before the gateway sets trusted values.

### 6.4. Which Headers Must Be Signed?

Sign fields whose alteration changes meaning:

- Key/protocol/algorithm selection: `X-Hmac-Key-Id`, version/algorithm if declared.
- Replay/freshness: `X-Hmac-Timestamp`, `X-Hmac-Nonce`.
- Payload interpretation: `Content-Type`, `Content-Encoding` if supported.
- Tenant, idempotency, and business routing context: signed fields **or** binding to server-side trusted context per threat model.

A signed `X-Tenant-Id` header proves only that **the client owning the key declared that value**, not that the client is authorized for that tenant. Authorization must still verify ownership/scope from the registry and resource state.

## 7. Body: Bytes, Digest, Streaming, and Limits

### 7.1. Raw Bytes Differ From Post-Parse Objects

Two JSON payloads can be equivalent as objects yet differ in bytes:

```json
{"orderId":"DEMO-001","amount":100}
```

```json
{
  "amount": 100,
  "orderId": "DEMO-001"
}
```

If the profile signs `SHA-256(rawBodyBytes)`, differing digests is **correct**. It is wrong for the client to hash raw JSON while the server deserializes and re-serializes it: key order, whitespace, escapes, numbers, and Unicode normalization can change.

### 7.2. Body Digest Checklist

- [ ] Choose representation: **raw bytes at the verification point** or a structured canonical representation with its own spec; never mix.
- [ ] Lock SHA-256 or another algorithm, and lowercase hex/Base64 output per spec.
- [ ] Empty body hashes **zero bytes**, not literal `null`, `{}`, or a newline.
- [ ] Specify `Content-Type` and handling of compression/decompression, charsets, and HTTP chunked framing.
- [ ] Do not normalize line endings in the raw body unless permitted by contract.
- [ ] Enforce size/time limits **before** buffering/hashing; prevent attackers from forcing unbounded body retention.
- [ ] Downstream receives the exact **verified bytes**, avoiding verify-then-transform.
- [ ] Raw body contents, canonical bytes, and expected signatures must never enter production logs.

### 7.3. Servlet and WebFlux

In Spring MVC, `HttpServletRequest.getInputStream()` is typically single-use: if a filter reads the body to hash it, `@RequestBody` will see an empty stream unless a bounded request wrapper replays the bytes. Test body limits, empty bodies, IO failures, and multipart/async if supported.

In Spring WebFlux, `Flux<DataBuffer>` has ownership and reference counting; double subscription or unreleased buffers cause signature mismatches, lost downstream bodies, or memory leaks. Use bounded buffers and a request decorator with explicit lifecycle management; never call `block()` on a Netty event loop.

### 7.4. "Signed Body Hash" Must Be Paired With Semantic Validation

A valid MAC over the raw body **does not validate schema or permissions**. For example, a payload sending `"amount": -500` with a valid signature still requires business validation; `tenantId` inside JSON can be forged by a **client holding a genuine key**, so authorization for that tenant/resource must be verified. HMAC protects bytes against **parties without the secret**, not against valid clients sending false claims.

## 8. Encoding, Unicode, Delimiters: "Same Text" May Not Have the Same Bytes

### 8.1. Exact UTF-8 and LF

**Checklist:**

- [ ] Choose one explicit charset (e.g., **UTF-8**) for canonical text; do not depend on OS/JVM default locale.
- [ ] Choose one explicit delimiter (**LF** `0x0A`), not `System.lineSeparator()`.
- [ ] Specify whether there is a trailing newline; profile V1 has **none**.
- [ ] Lock `:`, spaces, and header name separators; avoid ambiguous concatenation.
- [ ] Lock lowercase vs. uppercase hex, standard Base64 vs. Base64URL, padded vs. unpadded.
- [ ] Lock Unicode normalization if fields allow Unicode; never apply NFC/NFD after MAC computation.
- [ ] Reject invalid UTF-8 if fields are defined as text; do not silently replace invalid bytes with `U+FFFD`.

Examples of characters that look identical visually yet have different UTF-8 bytes:

```text
é (U+00E9)             -> C3 A9
e + ◌́ (U+0065 U+0301) -> 65 CC 81
```

If the profile signs raw URI/query/body bytes, **do not normalize Unicode** before HMAC. If the profile specifies Unicode normalization, bind it to the version and ensure business routing/validation uses identical semantics.

### 8.2. Byte Boundaries Differ From Encoding Boundaries

Beware of concatenating multiple fields with ambiguous delimiters:

```text
field1=ab ; field2=c  -> abc
field1=a  ; field2=bc -> abc
```

If a profile joins fields by plain concatenation, ambiguity can occur. Solutions:

- Use a delimiter and **reject/escape the delimiter** inside values per spec, or use length-prefixing.
- Use a line-oriented canonical form with fixed line count and order; verify field values contain no newlines or control chars.
- Include a version/domain separator to prevent cross-protocol ambiguity.
- Test field injection with `\n`, `\r`, colons, and commas to ensure two semantically different requests cannot yield identical canonical bytes.

### 8.3. ASCII Wire Fields Should Be Strictly Validated

Key ID, nonce, timestamp, version, and signature in the sample profile allow only ASCII and constrained regexes. This eliminates unexpected Unicode equivalence inside **security selector fields**. For business headers permitting Unicode, add explicit encoding, normalization, max-length, and parser-agreement rules.

## 9. Key ID, Algorithm, and Protocol Version Must Be Bound

### 9.1. Key ID Is a Selector, Not a Principal

Correct flow:

```text
untrusted keyId
    ↓ bounded format validation
trusted key registry lookup (exactly one key version)
    ↓ key material + owner + allowed algorithms/protocols
canonical bytes include signed keyId and version
    ↓ HMAC comparison
verified clientRef from key registry
    ↓ timestamp / atomic nonce / state policy
Authentication from trusted metadata
    ↓
Authorization for tenant/resource/authority
```

An attacker can alter `X-Hmac-Key-Id`. The verifier must use it to **select one candidate** and verify the signature; never assign identity based on that header before MAC verification succeeds.

### 9.2. Do Not Iterate Through Keys or Algorithms

Anti-pattern:

```java
// DO NOT DO THIS.
for (String algorithm : List.of("HmacSHA512", "HmacSHA256")) {
    for (SecretKey key : allOldKeys) {
        if (tryVerify(algorithm, key, message, signature)) {
            return authenticated;
        }
    }
}
```

Risks: accidentally accepting a `REVOKED` key or forbidden algorithm, creating timing differences/load, and making audits unable to tell which key actually authenticated the request.

Instead:
1. Parser permits only **one** `keyId`, **one** signed `version`, and a policy-allowed algorithm (which may be implied by the key/profile).
2. Key registry looks up **exactly one** key version/owner.
3. Key state, client state, effective timestamps, and allowed routes/algorithms/protocols are checked.
4. Build canonical bytes for that exact profile.
5. Compute **one** HMAC and compare the signature with exact length/encoding.
6. Check freshness/replay and only then create `Authentication`.

### 9.3. Version Downgrade and Compatibility

If profile `HMAC-REQ-V2` additionally signs `X-Tenant-Id`, a request signed under V2 whose `X-Hmac-Version` is altered to V1 must have no fallback path "because V1 does not sign tenant." Version must be **cryptographically bound** inside the canonical text and allowed by key/client/route/time policy.

Do not let both legacy and candidate paths "rescue" a request by trying multiple signatures/normalizations. For migrations, use:
- A client/key/protocol/algorithm compatibility matrix with time-bound acceptance.
- Strict legacy route/credential scoping and cutoffs.
- Independent golden fixtures for each version.
- Negative tests: unsupported, unknown, malformed, and downgraded versions.

### 9.4. Rotation and Revocation Are Gates Alongside/After MAC

| Client | Key | MAC | Authentication Outcome |
| --- | --- | --- | --- |
| ACTIVE | ACTIVE | Matches | Can succeed if freshness/nonce pass |
| ACTIVE | RETIRING within `acceptUntil` | Matches | Can succeed during overlap |
| ACTIVE | STAGED | Matches | Reject |
| ACTIVE | REVOKED | Matches | Reject |
| REVOKED | ACTIVE | Matches | Reject **at client level** |
| ACTIVE | ACTIVE | Mismatch | Reject |
| ACTIVE | ACTIVE | Matches but nonce used | Reject replay |

A key past `acceptUntil` must be rejected by **server time** even if an old `signedAt` is still fresh. A key metadata cache TTL is not "instant revocation"; policy epoch/freshness barriers are required per stated security guarantees.

## 10. Timestamp, Nonce, and Replay: Must Be Signed AND Stateful

### 10.1. Signing Timestamp/Nonce Is Necessary

If timestamp or nonce **is omitted from canonical bytes**, an attacker can change them on an old request while keeping the MAC. The signed message must include both with strict formatting; altering either must cause the old MAC to fail.

However, a **MAC over the nonce** does not prove the nonce has not been used. The verifier requires atomic check-and-reserve on a shared store.

### 10.2. Example Freshness Policy

For the lab:

```text
maxPast   = 5 minutes
maxFuture = 1 minute

Accept only when:
  now - maxPast <= signedAt <= now + maxFuture
```

`now` comes from the **trusted server Clock**, not the client, and is evaluated with `Instant`. Test boundaries `now-maxPast` and `now+maxFuture`, out-of-bounds, and malformed timestamps. System clock skew must be fixed via clock synchronization, not by disabling freshness to eliminate 401s.

### 10.3. Nonce Scope and TTL

The project must define namespaces by **verified clientRef**, not unverified raw `X-Client-Id`. For client-wide uniqueness:

```text
nonce key scope = (verifiedClientRef, nonce)
atomic reserve  = SET key "1" NX PX ttlMillis
ttl >= maxPast + maxFuture + safetyMargin
```

If a nonce is reserved right when the timestamp is near the future boundary, the record must be retained until **that same signed request** is no longer fresh. Shorter TTLs open a replay window. A shared consistency domain must span all verifier instances; separate `get` then `set` introduces races.

**Important:** Reserve the nonce **after MAC and freshness pass**. Reserving before MAC allows an unauthenticated attacker without a key to pollute the client's nonce namespace via forged input. Do not delete the nonce record when downstream returns 403/500 just to allow an old request to retry.

### 10.4. Replay Differs From Retry/Idempotency

Resending **the exact signed HTTP request** must be blocked by the replay guard. When a client misses a response and must retry a **logical business operation**, it generates a fresh timestamp/nonce/MAC while retaining the `Idempotency-Key` bound into signature/policy; the business layer prevents duplicate side effects.

**A valid HMAC does not mean exactly-once business execution.** Redis atomic nonce reservation does not replace database unique constraints/idempotency and transaction logic.

## 11. Signature Encoding, Crypto, and Byte Comparison

### 11.1. Length and Encoding

HMAC-SHA256 outputs **32 bytes**. If the contract uses lowercase hex, the signature must be **64 ASCII lowercase hex characters**; do not "auto-detect" Base64, accept truncated signatures, or allow surrounding whitespace. HMAC-SHA512 outputs **64 bytes**, accepted only where protocol/key policy specifies it.

### 11.2. Independent Primitive Test

RFC 4231 HMAC-SHA256 test vector, case 1:

```text
Key bytes: 0x0b repeated 20 times
Message:   ASCII "Hi There"
Expected:  b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This vector proves only the **HMAC primitive**, not HTTP canonicalization. Follow up with separate body digest, canonical bytes, and HTTP MAC golden vectors.

### 11.3. Never Write an Early-Exit MAC Comparison

In Java, use `MessageDigest.isEqual(expectedBytes, suppliedBytes)` after strict decoding and exact length validation. Never use string equality that stops at the first mismatching character; never log expected MAC, raw signature, or shared secret.

A proper MAC comparison **does not make the entire verifier constant-time**: key lookup, parser validation, and state/tenant policy still exhibit timing variation. Avoid returning detailed error messages that enable key enumeration.

## 12. Gateway/Proxy/HTTP/1.1–HTTP/2 Are Part of the Contract

### 12.1. Every Hop Can Break Uniformity

```mermaid
sequenceDiagram
    participant C as Client signer
    participant G as API gateway
    participant P as Reverse proxy
    participant V as HMAC verifier
    participant B as Business handler
    C->>G: Signed method, external target, headers, raw body
    Note over G: May rewrite path/query/host/headers
    G->>P: Forward request
    Note over P: May normalize or decode
    P->>V: Observed request
    V->>V: Canonicalize per trusted contract
    V->>V: Check MAC, key state, timestamp, nonce
    V->>B: Only when authn/authorization pass
```

Example:

```text
Client signs:    /public/orders?tag=a&tag=b
Gateway maps:    /internal/orders?tag=a&tag=b
Backend sees:    /internal/orders?tag=a&tag=b
```

If the backend uses the internal path while the client signed the external path, a MAC mismatch is **mathematically right** yet deployment-architecturally broken without a contract mapping. Never "fix" it by removing the path from the signature.

### 12.2. Two Architectures With Clear Responsibilities

**Gateway verifies:** Gateway validates HMAC against the pre-rewrite target, checks replay once, and forwards a **verified identity assertion** over an authenticated gateway→backend channel (e.g., mTLS/network policy), stripping/overwriting caller-supplied identity headers. The backend still enforces authorization on tenant/resource. Block direct-backend bypass.

**Backend verifies:** Backend uses a trusted representation of the client-signed target via a gateway-authenticated mapping; never trust `X-Original-URI`/`Forwarded` from the Internet. Body and signed header semantics must remain unchanged in between.

**Do not double-reserve nonces:** if the gateway already consumed the nonce in the same namespace, having the backend consume it again causes legitimate requests to fail as replays. Use a single authoritative replay check or two security-reviewed, hop-specific authentication contracts.

### 12.3. HTTP Versions and Header Semantics

| Scenario | Required Evidence |
| --- | --- |
| HTTP/1.1 vs. HTTP/2 lowercase header names | Identical canonical header names |
| HTTP/2 `:path` mapping | Signed target matches the route used by backend |
| HTTP/2 `:authority` / HTTP/1.1 `Host` | Consistent host/authority policy |
| Duplicate security headers | Rejected at boundary, no first/last ambiguity |
| Proxy auto-appends charset to Content-Type | Canonical value matches version contract |
| Query reordering or percent re-encoding | Raw/normalized semantics verified |
| Chunked transfer or compression | Hashes exact application body representation |
| Proxy retries signed POST | Replay guard and business idempotency both work |
| Gateway path aliases | All protected paths pass through authn chain |
| Direct backend access | Forged forwarded identity rejected |

Do not expect HTTP/1.1 and HTTP/2 to share identical **wire framing**; require them to produce identical canonical bytes **per defined profile** after semantic mapping. Tests must traverse a **real proxy**, not just MockMvc.

## 13. Separating Layers: Canonicalization Is Not All of Authentication

```mermaid
flowchart TD
    A["HTTP request"] --> B["Strict parse + selected canonical profile"]
    B --> C["Exactly one key candidate / trusted policy"]
    C --> D["Canonical bytes + MAC comparison"]
    D --> E{"MAC valid?"}
    E -- "No" --> R["Reject authentication"]
    E -- "Yes" --> F["Key/client ACTIVE + trusted times"]
    F --> G{"Allowed to use key?"}
    G -- "No" --> R
    G -- "Yes" --> H["Signed timestamp freshness"]
    H --> I["Atomic nonce reservation"]
    I --> J{"Fresh & unused?"}
    J -- "No" --> R
    J -- "Dependency unavailable" --> X["Fail closed 5xx"]
    J -- "Yes" --> K["Create Authentication from registry"]
    K --> L{"Authorization/tenant/resource?"}
    L -- "No" --> N["403 Forbidden"]
    L -- "Yes" --> O["Business handler + idempotency"]
```

The ordering among key policy, MAC, and timestamp validation can be tuned to the threat model, **but all conditions must complete before creating `Authentication`**, and nonces must never be recorded under an unauthenticated client.

| Case | Stage | Typical Response |
| --- | --- | --- |
| Missing/malformed signed header | Parse/authentication | 401 or 400 per public contract |
| Invalid MAC | Authentication | 401 |
| Unsupported version/algorithm | Protocol policy | 401/contract error |
| Key/client REVOKED | Credential acceptance | 401 |
| Timestamp too old/future | Freshness | 401 |
| Nonce replay | Replay guard | 401 |
| Key registry/nonce store outage | Dependency, fail closed | 503/5xx |
| Authn valid, missing `ORDER_CREATE` | Authorization | 403 |
| Authn and authz valid | Business | Business 2xx/4xx |

Do not jump to "canonicalization bug" merely because HTTP 401s rise. Inspect internal stage/reason codes, policy revision, route, and gateway hops; **never return expected signatures or detailed key states in public responses**.

## 14. Java 17+: Canonical Builder With Deterministic Output

The example below implements **the lesson's HMAC-REQ-V1 profile** (one route/one query/one content type) to demonstrate strict byte-level behavior. Components scaling to multiple routes or versions must separate into a **profile registry** and undergo compatibility testing; never modify `V1` at runtime.

### 14.1. Immutable DTO and Input Validation

```java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Objects;
import java.util.regex.Pattern;

record HmacWireFields(
    String method,
    String rawTarget,
    String contentType,
    String keyId,
    String timestamp,
    String nonce,
    String version,
    byte[] rawBody
) {
    HmacWireFields {
        Objects.requireNonNull(rawBody, "rawBody");
        rawBody = rawBody.clone(); // Do not retain mutable caller reference.
    }

    @Override
    public byte[] rawBody() {
        return rawBody.clone();
    }
}

final class HmacWireValidator {
    private static final Pattern TIME = Pattern.compile(
        "\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z"
    );

    void requireV1(HmacWireFields f) {
        if (!"POST".equals(f.method()) ||
            !"/api/orders?channel=web&tag=a&tag=b".equals(
                f.rawTarget()) ||
            !"application/json".equals(f.contentType()) ||
            f.keyId() == null ||
            !f.keyId().matches("[a-z0-9][a-z0-9._-]{0,63}") ||
            f.timestamp() == null ||
            !TIME.matcher(f.timestamp()).matches() ||
            f.nonce() == null ||
            !f.nonce().matches("[0-9a-f]{32}") ||
            !"v1".equals(f.version()) ||
            f.rawBody().length > 1_048_576) {
            throw new InvalidCanonicalInput("WIRE_FORMAT_INVALID");
        }

        try {
            Instant.parse(f.timestamp()); // Verify real ISO date/time.
        } catch (DateTimeParseException exception) {
            throw new InvalidCanonicalInput("TIMESTAMP_MALFORMED");
        }
    }
}

// Project-defined domain exception, not part of JCA/Spring.
final class InvalidCanonicalInput extends RuntimeException {
    InvalidCanonicalInput(String reasonCode) {
        super(reasonCode);
    }
}
```

**Note:** the example intentionally compares `rawTarget` to an exact value for the fixture—**never use `startsWith`**, which could accept `/api/orders-malicious`. Ensure the request router and key policy know the exact route, and trust client/tenant metadata from the registry only after MAC verification. Format parsing does not mean the timestamp is still fresh; check `Clock` and nonce separately.

Having a `byte[]` inside a `record` requires defensive cloning: the code clones in both constructor and accessor, though in production you should also limit retention time of raw body bytes and avoid logging default `toString()`, since record-generated `toString` can expose sensitive metadata.

### 14.2. Canonicalizer: 9 Lines, LF, No Trailing Newline

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class V1Canonicalizer {
    private final HmacWireValidator validator =
        new HmacWireValidator();

    byte[] build(HmacWireFields f) {
        validator.requireV1(f);

        final byte[] bodyDigest;
        try {
            bodyDigest = MessageDigest
                .getInstance("SHA-256")
                .digest(f.rawBody());
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 unavailable", exception
            );
        }

        String digestHex = HexFormat.of().formatHex(bodyDigest);
        String canonicalText = String.join("\n",
            "HMAC-REQ-V1",
            f.method(),
            f.rawTarget(),
            "content-type:" + f.contentType(),
            "x-hmac-key-id:" + f.keyId(),
            "x-hmac-timestamp:" + f.timestamp(),
            "x-hmac-nonce:" + f.nonce(),
            "x-hmac-version:" + f.version(),
            digestHex
        );
        return canonicalText.getBytes(StandardCharsets.UTF_8);
    }
}
```

Choosing `String.join("\n", ...)` instead of `StringBuilder.append(System.lineSeparator())` keeps output **consistent across Windows/Linux**. Any field capable of carrying CR/LF must be rejected **before** joining; otherwise input could break line counts and field boundaries.

In a real HTTP deployment, `rawTarget` is sourced from an avenue verified with the gateway/router: the code above **does not** by itself guarantee that the Servlet API returns raw bytes untouched by proxy normalization.

### 14.3. JCA HMAC-SHA256: One Selected Secret, No Fallback

```java
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class V1HmacVerifier {
    byte[] calculateMac(
        byte[] selectedSecret,
        byte[] canonicalBytes
    ) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                selectedSecret, "HmacSHA256"
            ));
            return mac.doFinal(canonicalBytes);
        } catch (Exception exception) {
            throw new IllegalStateException(
                "HMAC unavailable or invalid key", exception
            );
        }
    }

    boolean matches(
        byte[] selectedSecret,
        byte[] canonicalBytes,
        String signatureHex
    ) {
        if (signatureHex == null ||
            !signatureHex.matches("[0-9a-f]{64}")) {
            return false;
        }
        byte[] supplied = HexFormat.of().parseHex(signatureHex);
        byte[] expected = calculateMac(
            selectedSecret, canonicalBytes
        );
        return MessageDigest.isEqual(expected, supplied);
    }
}
```

**Warning:** `selectedSecret` must come from **exact key ID → trusted key metadata → secret provider**, never from a raw caller-supplied secret. Never share a mutable `Mac` singleton across threads; each invocation above initializes its own `Mac`. Never log `selectedSecret`, `canonicalBytes` containing sensitive details, or `signatureHex` in production.

`MessageDigest.isEqual` compares bytes without writing a short-circuiting loop; it does not mask timing variations from the repository or key policy. Mitigate key enumeration via public errors.

### 14.4. HTTP Parser Must Check Duplicates Before Canonicalizer

Example for Spring MVC/Servlet, **illustrating header reading only**:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Collections;
import java.util.List;

final class StrictHmacHeaderReader {
    String exactlyOne(
        HttpServletRequest request,
        String name
    ) {
        List<String> values =
            Collections.list(request.getHeaders(name));
        if (values.size() != 1) {
            throw new InvalidCanonicalInput(
                "HEADER_MISSING_OR_DUPLICATE"
            );
        }
        String value = values.get(0);
        if (value == null ||
            value.isEmpty() ||
            value.indexOf(',') >= 0 ||
            value.indexOf('\r') >= 0 ||
            value.indexOf('\n') >= 0) {
            throw new InvalidCanonicalInput(
                "HEADER_AMBIGUOUS"
            );
        }
        return value;
    }
}
```

For profile V1, `Content-Type` and security headers have constrained patterns in `HmacWireValidator`, so commas are invalid. However, an HTTP parser **already merging duplicates** before the app receives the request can easily make `values.size()==1`; tests must traverse a real gateway and, where needed, reject ambiguity at the edge prior to merging. This code does not by itself replace ingress request-smuggling defenses.

## 15. Golden Vectors, Independent Oracles, and Mutation Tests

### 15.1. Why Running One Demo Client Is Not Enough

If the Java signer and Java verifier **both call the same buggy `V1Canonicalizer`**, both will still sign and verify successfully. That test only proves **both copies agree on the bug**, not that the contract is right.

You need:
1. Known-answer vectors for the **HMAC-SHA256 primitive** (e.g., RFC 4231).
2. Golden **canonical bytes** written from the spec and independently reviewed.
3. Golden **body SHA-256** over exact raw bytes, including empty bodies and JSON with multi-byte Unicode.
4. Golden **HTTP HMAC** from an independent oracle (implemented in another language or a reviewed tool).
5. Negative tests mutating one signed field at a time **without** re-signing.
6. Real gateway integration to confirm the representation at the verifier matches the contract.

### 15.2. Golden Fixture With Empty Body

SHA-256 of a **0-byte** sequence has the standard digest:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Therefore, with a zero-byte body, the full expected canonical text is:

```text
HMAC-REQ-V1
POST
/api/orders?channel=web&tag=a&tag=b
content-type:application/json
x-hmac-key-id:client-a-key-01
x-hmac-timestamp:2026-11-28T08:00:00Z
x-hmac-nonce:00112233445566778899aabbccddeeff
x-hmac-version:v1
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

This is a complete **canonical bytes** fixture (no trailing newline). It does not yet include the HTTP fixture MAC hex because the key bytes and oracle for the fixture are not specified here. A complete golden suite must **fix test-only key bytes** and independently compute and review the expected MAC; never invent an expected MAC.

### 15.3. Java Unit Test: Compare Bytes, Never Self-Derive Expected Values

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

final class V1CanonicalizerTest {
    @Test
    void emptyBodyMatchesApprovedCanonicalBytes() {
        HmacWireFields fields = new HmacWireFields(
            "POST",
            "/api/orders?channel=web&tag=a&tag=b",
            "application/json",
            "client-a-key-01",
            "2026-11-28T08:00:00Z",
            "00112233445566778899aabbccddeeff",
            "v1",
            new byte[0]
        );

        String expected = String.join("\n",
            "HMAC-REQ-V1",
            "POST",
            "/api/orders?channel=web&tag=a&tag=b",
            "content-type:application/json",
            "x-hmac-key-id:client-a-key-01",
            "x-hmac-timestamp:2026-11-28T08:00:00Z",
            "x-hmac-nonce:00112233445566778899aabbccddeeff",
            "x-hmac-version:v1",
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );

        assertArrayEquals(
            expected.getBytes(StandardCharsets.UTF_8),
            new V1Canonicalizer().build(fields)
        );
    }
}
```

The test expected value is a **reviewable literal** from the spec; never call `V1Canonicalizer` to generate expected values. For other fixtures, store source + expected bytes/version and review diffs when modified.

### 15.4. Negative Tests Must Mutate Exactly One Field at a Time

Given a known valid signed request:

```text
Baseline: valid MAC, ACTIVE key, fresh timestamp, unused nonce
Mutation A: POST → PUT, keep old MAC
Mutation B: change %2F to /, keep old MAC
Mutation C: reorder raw query, keep old MAC
Mutation D: change amount in body, keep old MAC
Mutation E: change Content-Type, keep old MAC
Mutation F: change keyId, keep old MAC
Mutation G: change timestamp, keep old MAC
Mutation H: change nonce, keep old MAC
Mutation I: change v1 → v2, keep old MAC
```

If those mutations make the request fail parsing **before MAC**, that is still a safe rejection; however, to prove **signed-field binding**, add schema-valid mutations and assert **internal reasons** at the crypto stage or compare canonical bytes before/after.

### 15.5. Do Not Confuse a 401 Test With a Canonicalization Test

A request with a bad MAC, expired timestamp, and revoked key will return 401 even if the parser/canonicalizer is broken. To test a field binding:

1. Keep key/client in an allowed state.
2. Use a **fresh** timestamp and new nonce.
3. Confirm the baseline passes MAC and authentication.
4. Change **one** signed field, keeping the MAC.
5. Ensure rejection occurs at the right MAC/parse stage.
6. Verify the controller does not run and no business side effects occur.

A `@WithMockUser` test only injects a fake principal and proves nothing about the HMAC signature pipeline.

## 16. Spring MVC, WebFlux, and Security Chains: Checking Framework Differences

### 16.1. Servlet / Spring MVC

- [ ] `SecurityFilterChain` protects **all protected routes/methods**, including requests missing HMAC headers.
- [ ] Custom filter executes **exactly once**, not registered both at the container level and via `addFilterBefore(...)` causing double nonce reservation.
- [ ] Filter obtains method and trusted raw target per tested contract/gateway mapping.
- [ ] Header reader does not assume `getHeader` suffices to detect duplicates.
- [ ] Body reader enforces size limits and supplies exact verified raw bytes to `@RequestBody`.
- [ ] `Authentication` is created **only after** MAC, key/client acceptance, freshness, and nonce checks.
- [ ] `SecurityContext` is created per request and cleaned up per lifecycle; never cache principals by key ID.
- [ ] Authn exceptions at the filter boundary are mapped properly; never wrap downstream exceptions and report `SIGNATURE_INVALID`.
- [ ] Authorization enforces separate route/authority/tenant/resource checks.

### 16.2. WebFlux / Reactor

- [ ] `SecurityWebFilterChain` protects routes even when headers are missing/malformed.
- [ ] Builds and verifies from the **exact raw body bytes** the downstream handler will observe.
- [ ] Manages `DataBuffer` ref-counts, memory limits, cancellation, and body replay via a decorator.
- [ ] Never `block()` on the Netty event loop; key registry/nonce store use non-blocking adapters or managed schedulers.
- [ ] Never call `subscribe()` to run shadow canonicalization/nonce reservation outside the request lifecycle.
- [ ] Principal is placed into `ReactiveSecurityContextHolder` only after authn completes; never use Servlet `ThreadLocal`.
- [ ] One HMAC request **reserves the nonce in the authoritative store at most once**.
- [ ] Timeout/error/cancel never turn into `Mono.just(authenticated)` or `onErrorResume(permitAll)`.

### 16.3. Testing Scope by Layer

| Layer | Must Prove | Suitable Tools |
| --- | --- | --- |
| Pure unit | Canonical bytes, SHA-256, HMAC, format rules | JUnit 5, known-answer fixtures |
| Spring filter | Missing/duplicate headers, principal, authn vs. authz | `MockMvc` / `WebTestClient` with real security chain |
| Redis/nonce | Atomic reserve, TTL, replay | Redis test instance / Testcontainers |
| Multi-process | Two verifiers do not accept the same nonce | Two app processes, shared nonce store |
| Gateway | Post-proxy raw target/header/body, HTTP versions | Real gateway/proxy harness |
| Business | No duplicate side effects, accurate scoping | DB unique constraints / transaction tests |
| Operations | Revocation, stale cache, rollback, alarms | Controlled staging drills / fault injection |

Never use a mock Redis returning `true` to prove replay protection; never use two instances sharing an in-memory map to prove distributed behavior.

## 17. Regression Matrix: 50 Cases to Consider

The cases below are **test templates** for building test IDs against an actual profile. Each case requires an ACTIVE baseline key/client, test-only secret, trusted time/nonce, and expected stage/reason. If an input is rejected by the strict parser before reaching MAC, record that reason—do not infer canonical byte correctness from HTTP 401 alone.

### 17.1. Method, Raw Target, Path, Query

| ID | Input / Mutation | Expected |
| --- | --- | --- |
| CT-01 | Golden `POST` and valid raw target | Canonical bytes match fixture |
| CT-02 | `POST` → `PUT`, keep signature | Reject; do not alter downstream method |
| CT-03 | `/api/orders` → `/api/orders/` | Reject per route/profile |
| CT-04 | Extra slash `//` in path | Reject or canonicalize per defined profile |
| CT-05 | Dot-segments `/./` or `/../` | No verifier/router differential |
| CT-06 | Encoded slash `%2F` / double-encoded `%252F` | Reject ambiguity or test per spec |
| CT-07 | Encoded ASCII `%31` vs. literal `1` | Raw/normalized semantics match profile |
| CT-08 | Reordered raw query | MAC differs under raw-query V1 |
| CT-09 | `tag=a&tag=b` vs. `tag=b&tag=a` | No dropped repeated values |
| CT-10 | `a=` vs. `a` or empty query | Per spec, not auto-equated |
| CT-11 | `+` vs. `%20` | Do not form-decode raw target |
| CT-12 | Percent hex `%2f` vs. `%2F` | Follow exact normalization rule |
| CT-13 | Query with malformed `%`/`%G0` | Reject/route per safe parser contract |
| CT-14 | NFC/NFD in query/path | Follows byte-level Unicode policy |

### 17.2. Headers, Payload, and Encoding

| ID | Input / Mutation | Expected |
| --- | --- | --- |
| CT-15 | Header name casing differences via HTTP/2 | Canonical lowercase per spec |
| CT-16 | Reordering raw headers | Canonical signed order invariant |
| CT-17 | Two `X-Hmac-Key-Id` headers | Reject duplicates |
| CT-18 | Single `X-Hmac-Key-Id: a,b` | Reject non-contract value |
| CT-19 | Missing/duplicate `X-Hmac-Timestamp` | Reject |
| CT-20 | `Content-Type` with appended charset | Reject per V1 exact-value profile |
| CT-21 | Abnormal header value OWS | Per approved ingress/parser policy |
| CT-22 | Header with CRLF/obs-fold/control chars | Reject, no field injection |
| CT-23 | Body changed from compact JSON to pretty JSON | Body digest and MAC differ |
| CT-24 | Change 1 byte of JSON string, keep signature | Reject |
| CT-25 | Reorder JSON fields, keep signature | Reject under raw-body signing |
| CT-26 | Empty body | SHA-256 of zero bytes matches golden |
| CT-27 | Body with multi-byte UTF-8/NFC/NFD | Raw digest matches exact bytes |
| CT-28 | LF to CRLF in body | Raw digest differs |
| CT-29 | Body exceeds limit | 413/appropriate error, no unbounded buffer |
| CT-30 | gzip/chunked/transfer framing through gateway | Signed application-body bytes per contract |

### 17.3. Signature, Key, Version, Anti-Replay

| ID | Input / Mutation | Expected |
| --- | --- | --- |
| CT-31 | RFC 4231 known HMAC primitive vector | JCA expected MAC matches |
| CT-32 | HTTP golden canonical fixture V1 | Exact bytes, no trailing LF |
| CT-33 | Signature hex 63 or 65 characters | Reject format |
| CT-34 | Signature uppercase hex, Base64, whitespace | Reject if outside profile |
| CT-35 | Swap key ID, keep signature | Reject; do not try all secrets |
| CT-36 | Algorithm header unsupported/policy mismatch | Reject; no fallback |
| CT-37 | Change signed version V1→V2, keep signature | Reject; no downgrade |
| CT-38 | Key STAGED/REVOKED, valid MAC | Reject authentication |
| CT-39 | Client REVOKED, key ACTIVE, valid MAC | Reject authentication |
| CT-40 | Timestamp outside past/future window with valid MAC | Reject freshness |
| CT-41 | Change timestamp or nonce, keep MAC | Reject signed binding |
| CT-42 | Replay same signed request/nonce | Second attempt `NONCE_REPLAY` |
| CT-43 | Same nonce with key K1 then K2 of same client | Reject per client-scoped nonce policy |
| CT-44 | Multiple instances reserve same nonce concurrently | At most one new reservation succeeds |
| CT-45 | Nonce store outage/timeout | Fail closed, no local fallback |

### 17.4. Gateway, Authorization, and Operations

| ID | Input / Mutation | Expected |
| --- | --- | --- |
| CT-46 | Public path rewritten to internal path | Verify exact trusted target or reject |
| CT-47 | Caller sends `X-Verified-Client: admin` | No forged principal created |
| CT-48 | Valid HMAC+nonce without authority/tenant scope | 403/404 per policy, no business side effect |
| CT-49 | Revoke key then roll back backend code | Old key not re-accepted |
| CT-50 | Test sentinel secret/signature/nonce in HTTP error/log | Sensitive values never leaked |

**Additional tests:** gateway bypass route aliases, lost response / POST retry, business idempotency, out-of-order cache events, load-after-invalidate, regional policy freshness, HTTP version switching, and distributed cancellation. Do not cap a project at 50 tests if the threat model calls for more.

### 17.5. Structure of an Auditable Test Case

```text
TestID: CT-37
Profile: HMAC-REQ-V1
Preconditions:
  - key K1 ACTIVE; client A ACTIVE
  - server Clock fixed, timestamp fresh
  - fresh nonce; isolated Redis test namespace
  - baseline request has valid MAC
Mutation:
  - change x-hmac-version: v1 => v2 while KEEPING old MAC
Expected:
  - Authentication is NOT created
  - Controller is NOT called
  - HTTP error per contract
  - Internal reason = UNSUPPORTED_VERSION / MAC_INVALID
    per defined check order
  - No business side effect
Evidence:
  - golden request bytes + test report
  - redacted audit reason
```

Never attach production raw signatures/nonces/secrets under `Evidence`. For test-only fixtures, raw expected bytes may be stored in learning/test repos per team policy.

## 18. Diagnosing 401s: How to Debug Without Exposing Signing Material

### 18.1. Symptoms and Suspect Layers

| Symptom | Potential Issue | Check |
| --- | --- | --- |
| All V2 clients fail 401, V1 still works | Version/canonical contract mismatch | Signed version, profile registry, golden tests |
| Only requests via gateway fail | Target rewrite/header/body transform | Trusted raw target at each hop |
| Only requests with repeated query params fail | Parser drops duplicates | `a=1&a=2` raw-query fixture |
| Only HTTP/2 fails | `:path`/header names/casing | Real HTTP/2 test |
| Only JSON bodies with Unicode fail | UTF-8 normalization/serialization | Raw-body byte fixture |
| Only large POST bodies fail | Buffered-body limit/lifecycle | Size/streaming tests |
| Failures during key rotation | Key ID binding, stale registry/cache | Key state/revision/owner |
| Intermittent failures with valid signature | Timestamp skew/nonce reuse | Clock/atomic nonce events |
| 403s rise while MAC passes | Authority/tenant/resource policy | Authorization decision |
| Registry/Redis errors | Dependency outage | Fail-closed 5xx, do not merge into signature invalid |

### 18.2. A Runbook That Never Logs Raw Canonical Requests

```text
Incident: HMAC authentication failures rising at gateway region B.

1. Confirm route template, request method, profile/version, region.
2. Separate reason codes:
   PARSE_INVALID / UNSUPPORTED_VERSION / KEY_NOT_ACCEPTED /
   MAC_MISMATCH / TIMESTAMP_OUT_OF_WINDOW / NONCE_REPLAY /
   KEY_REGISTRY_UNAVAILABLE / AUTHZ_DENIED.
3. Compare policy revisions and key/client lifecycles across verifiers.
4. Check trusted ingress raw-target handling against test fixtures.
5. Compare 9-line golden canonical bytes in staging using dummy data.
6. Check proxy rewrites, HTTP/2 :path, Content-Type, duplicate headers,
   body streaming, and encoding.
7. Check trusted clock, freshness window, and shared nonce store.
8. Never log secrets, raw MACs, nonces, or production request bodies.
9. Fix the source of mismatch and add a regression test.
10. Run canary/rollback per security policy; never disable HMAC.
```

If diagnostic fingerprinting in production is required, do not assume `SHA256(canonicalRequest)` is safe: low-entropy fields can be dictionary-attacked. You may use an **HMAC fingerprint with a dedicated telemetry-only key**, domain-separated, with strict retention, rotation, and access controls over approved data. Fingerprints only aid comparison and **do not replace byte testing in staging**.

### 18.3. Useful Metrics Without Cardinality Explosion

| Reference Metric | Meaning | Labels |
| --- | --- | --- |
| `hmac_authentication_total` | Authentication decisions | outcome, reason_code, route_id |
| `hmac_canonicalization_rejections_total` | Input/protocol parse failures | profile, reason_code |
| `hmac_signature_invalid_total` | MAC mismatch | route_id, profile |
| `hmac_nonce_replay_total` | Replays rejected | region, route_id |
| `hmac_key_policy_revision_applied` | Key policy revision applied | component, region |
| `hmac_key_lookup_errors_total` | Registry/secret provider errors | reason, region |
| `hmac_authorization_denied_total` | Authn passed but missing permission | route_id |
| `hmac_gateway_contract_mismatch_total` | Synthetic mismatch between hops | profile, gateway |

Metric names are **suggestions**, not built-in Spring/Micrometer metrics. Labels should be allowlisted enums/route templates, **never** raw key ID, client ID, nonce, signature, full URL/query, body, or arbitrary request ID.

## 19. CI and Release Gates: When Can a Canonical Contract Change?

### 19.1. Grouping Checks Before Deployment

| Gate | Minimum Verification | Action on Failure |
| --- | --- | --- |
| G0 — Protocol spec | Fields, encoding, delimiter, ambiguity, version, signed fields review | Do not start implementation |
| G1 — Golden vectors | HMAC primitive, HTTP canonical bytes, body hash, independent MAC | Do not merge |
| G2 — Negative security | Tamper method/URI/query/header/body/keyId/version/time/nonce | Do not merge |
| G3 — Authn/authz | Spring filter/matcher, principal mapping, tenant/authority, 401/403 | Do not merge |
| G4 — Distributed replay | Atomic nonce, concurrency, outage/fail-closed, TTL | Do not cut over |
| G5 — Proxy compatibility | Gateway HTTP/1.1/HTTP/2, rewrite, duplicate headers, body transformations | Do not ramp canary |
| G6 — Key lifecycle | Rotate/revoke, stale cache, fail-closed, client-level disable | Do not release |
| G7 — Observability | Privacy/redaction, reason codes, metrics cardinality | Do not release |
| G8 — Canary | Correctness parity, unexpected accepts, false rejects, side effects | Roll back / hold per policy |

**Hard gate:** Any candidate verifier that accepts a dangerous request rejected by policy or the active verifier, or assigns a principal to the wrong client/tenant, must be treated as a **security regression**—never traded off against good P95 latency or a high 200 rate.

### 19.2. Do Not Use 200 Status as the Sole Oracle

During a V1→V2 transition, a V1 request lacking a V2 signature **cannot be labeled a V2 crypto failure** if the V2 candidate lacks a matching credential. Mark it `NOT_APPLICABLE` and validate using V2-signed synthetic requests or a security-reviewed controlled dual-sign pilot. If a shadow verifier is used, it must be **read-only**, never reserving real nonces or creating `Authentication`.

### 19.3. Rollback Must Not Resurrect Revoked Credentials

Rolling back code and rolling back **security policy** are separate operations. If a key/client is `REVOKED` or an algorithm was banned due to risk, do not re-enable it just to cut 401s. Ensure both the candidate and rollback binaries can read the new policy; if no safe serving path remains, fail closed or degrade functionality in a controlled way.

## 20. Sign-Off Review Sheet for Team Approval

The following template can be used in code review, security review, or release checklists. It is an **evidence capture template**, not a substitute for project threat modeling.

```text
CANONICALIZATION REVIEW
Service: SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION
Owner/team: __________________________
Protocol profile ID/version: __________
Signing algorithm + key scope: _______
Covered routes/methods: ______________
Trusted ingress/verify point: ________
Gateway rewrites and assertions: _____
Accepted HTTP versions: _____________

Signed fields:
  [ ] Method                         Evidence: ________
  [ ] Trusted path/query target       Evidence: ________
  [ ] Required signed headers         Evidence: ________
  [ ] Body representation + digest    Evidence: ________
  [ ] Key ID + version/algorithm      Evidence: ________
  [ ] Timestamp + nonce               Evidence: ________

Canonical format:
  [ ] UTF-8 / bytes convention        Evidence: ________
  [ ] LF/order/no trailing newline    Evidence: ________
  [ ] Duplicate/ambiguous reject      Evidence: ________
  [ ] Unicode/percent/query rules     Evidence: ________
  [ ] Empty body/empty query          Evidence: ________

Security boundaries:
  [ ] Key/client state and rotation   Evidence: ________
  [ ] Freshness + shared atomic nonce Evidence: ________
  [ ] Authentication != authorization Evidence: ________
  [ ] Gateway -> backend trust        Evidence: ________
  [ ] Dependency failure closed       Evidence: ________

Verification:
  [ ] Independent golden vectors      Evidence: ________
  [ ] Negative mutation matrix        Evidence: ________
  [ ] MVC/WebFlux security-chain test Evidence: ________
  [ ] Real proxy/HTTP version tests   Evidence: ________
  [ ] Multi-instance replay test      Evidence: ________
  [ ] Redaction / observability       Evidence: ________
  [ ] Canary + rollback drill         Evidence: ________

Open risks / exceptions and expiry:
  _________________________________________________
Approvals (security, service owner, gateway owner):
  _________________________________________________
```

When marking a field `NOT_APPLICABLE`, provide an architectural justification (e.g., "route has no body") and a **negative test proving** omitting it introduces no unintended side effect. Never skip a requirement merely because a client SDK does not yet support it.

## 21. Anti-Patterns Often Disguised as "Compatibility"

### 21.1. Automatically Trying Multiple Canonicalizers

"Try raw path first; if mismatch, decode once; if still mismatch, sort query" makes the verifier accept **multiple out-of-contract request representations**. Attackers can exploit parser differentials, and debugging struggles to identify which profile was used. Replace with versioned profiles and strict rejection.

### 21.2. Signing Only URL, Skipping Method/Body

A signature covering `/orders/42` is insufficient if the same path accepts `GET`, `DELETE`, or `POST` with differing payloads. Sign all fields affecting business decisions, or prove via routing policy that unsigned fields cannot be altered beneficially.

### 21.3. Signing Parsed Objects Instead of Raw Body

If client and server parse/serialize JSON differently, false rejects occur; if parsers ignore unknown fields, signed data may be lost. Choose raw bytes or a complete, versioned structured canonicalization standard with independent test vectors.

### 21.4. Allowing Duplicate Headers Where Each Hop Picks Differently

The verifier picks the first key ID; the backend uses the last tenant ID. This creates **request ambiguity** even when both believe they obey HTTP. Reject ambiguity at the trust boundary and test both edge and backend.

### 21.5. Deriving Principal Directly From Request Key ID

The key ID is unverified; client/authorities must come from the registry **after MAC + policy checks**. A role or tenant header signed with the client's key does not let the client grant itself permissions.

### 21.6. Unsigned Nonce/Timestamp or Node-Local Memory State

Unsigned timestamps/nonces can be altered; per-instance in-memory anti-replay accepts replays across load balancers. Sign both, use atomic shared nonce state with TTL, and fail closed.

### 21.7. Treating HTTP/2 as "Byte-for-Byte Identical to HTTP/1.1"

HTTP/2 pseudo-headers and wire framing differ; the security contract must canonicalize at the defined semantic layer and test `:path`/`:authority`/header name casing. Never rely on the accidental text representation of a particular proxy.

### 21.8. Dropping HMAC or Enabling Legacy When 401s Spike

Canonicalization mismatches must be resolved via contracts and golden tests, never by disabling signed fields, trying old secrets, or marking routes `permitAll`. Rollbacks must never re-accept revoked keys/clients.

### 21.9. Logging Raw Canonical Requests for "Debugging Convenience"

A canonical request may include URI/query/body digest and security headers; paired with a signature or nonce it becomes sensitive material. Use synthetic fixtures, redacted reason codes, and access-controlled audits.

## 22. Final Checklist Before Marking Complete

1. **Fixed protocol version:** Each profile has a domain separator, signed version, and allowlist; no automatic fallback.
2. **Exact method:** Executed operation matches signed method; method overrides follow policy.
3. **Trusted request target:** Path/query taken from the right hop; never trust client-supplied forwarded headers.
4. **Parser differentials handled:** Encoded slashes, dot-segments, double-decoding, and path aliases are all tested.
5. **Clear query semantics:** Ordering, duplicates, empty values, percent-encoding, `+`/`%20`, and Unicode are defined.
6. **Fixed header order:** Case-insensitive names, canonical lowercase if profiled, never map iteration order.
7. **Strict header value format:** OWS, commas, CRLF, obs-fold, and duplicates have explicit rejection rules.
8. **Complete signed-field set:** Key ID, version/algorithm, timestamp/nonce, content type, and business-critical fields are bound.
9. **Consistent body digest:** Raw bytes or dedicated structured canonicalization standard, with fixtures for empty bodies and encoding.
10. **Explicit byte encoding:** UTF-8, LF delimiter, no trailing LF, length/escaping prevents ambiguity.
11. **Proper signature format:** HMAC algorithm/key per policy, exact length, and safe byte comparison.
12. **Exact key lookup:** Single key version/owner from registry; never try multiple secrets to rescue a request.
13. **Key/client lifecycle:** STAGED/REVOKED/expired/revoked-client blocked even with valid MAC; cache freshness guaranteed.
14. **Complete freshness/replay:** Signed timestamp/nonce, trusted Clock, shared atomic nonce reservation, and adequate TTL.
15. **No mixing authn/authz:** Principal from trusted mapping; authorities/tenant/resource checked server-side.
16. **Gateway trust boundary:** Edge/backend assertions protected, direct routes cannot bypass; no double-reserving nonces.
17. **Framework body lifecycle:** MVC wrappers / WebFlux `DataBuffer` ensure the handled body is the exact signed body.
18. **Independent golden vectors:** Primitive, canonical byte-level, body digest, and HTTP HMAC expected values independently reviewed.
19. **Negative and distributed tests:** Tampering, malformed values, multiple instances, and network/revocation failures executed.
20. **Safe observability:** Internal reason codes, low-cardinality metrics, redaction; no secrets, MACs, nonces, or full production bodies logged.
21. **Gated canary/rollback:** Do not promote unexpected accepts/identity mismatches; rollbacks do not downgrade or un-revoke.
22. **Review evidence:** Each item has contract reference, test ID, outcome, owner, and release decision.

**Conclusion:** Canonicalization is **part of the authentication protocol**, not just a string-joining helper before calling `Mac.doFinal()`. A trustworthy HMAC implementation must prove that the client, gateway, and verifier **agree on the exact bytes and semantics of the signed request**, across method, URI/query, headers, body, key ID, version, and timestamp/nonce. Whenever an input has multiple interpretations, prefer **rejecting per contract** rather than trying extra signing variants. Only with independent golden vectors, negative tests, distributed anti-replay verification, separate authorization, and real proxy evidence does the canonicalization checklist warrant a PASS.
