# Canonical Format Migration in HMAC Request Authentication

## 1. Why Migrate a Canonical Format?

In the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, client and server share a secret to generate and verify HMAC tags on HTTP requests. Both sides must serialize the request into **the exact same byte sequence** (*canonical request*) before computing the MAC. The contract may sign the method, URI/query, headers, body digest, timestamp, and nonce. Only after the signature validates does the server attach an authenticated principal and enforce **authorization** per client/tenant/resource.

For example, a client signs `GET /v1/orders?b=2&a=1` in the query order received, whereas a new server sorts parameters to `a=1&b=2` before verifying. Both use `HmacSHA256`, the same secret, and the same body, yet **the MACs differ** because the input bytes differ. When hundreds of client SDKs, API gateways, and verifiers are running in production, modifying a canonicalization function on the server can trigger widespread `401` errors or introduce ambiguous interpretations open to exploitation.

**Canonical format migration** is the process of transitioning a signing byte contract (*canonicalization contract*) from an old version to a new version through controlled specification, testing, traffic shifting, monitoring, and retirement of the old version. It is a protocol compatibility **and** security problem, not just string concatenation refactoring.

Migration goals:

- Old and new clients never have to guess which rules the server uses to sign; each request carries an **explicit version bound into the MAC**.
- Each request is verified with **exactly one** canonicalization profile permitted for the client/key; an invalid signature never triggers retrying another profile.
- Canonical bytes consistently represent the HTTP data that business logic actually processes, even across proxies/gateways.
- Timestamp/nonce, key rotation, authorization, and resource limits are never relaxed during the transition period.
- Changes are provable using golden vectors, contract tests, security tests, and a compatibility matrix.

> The names `hmac-v1`/`hmac-v2` and formats below are **illustrative lesson protocols**, not default HMAC standards for all APIs. A real deployment must use a signing contract agreed upon and approved by both parties.

## 2. Identifying Exactly Which Part of the Canonical Format Changes

An HTTP request can be represented as byte sequences that appear equivalent at one layer yet differ at another. The table below helps pinpoint what must be versioned and tested before editing code.

| Component | Variants to check | Risk if changed silently |
| --- | --- | --- |
| Method | `GET`/`get`, extension methods, method extraction behind gateway | Signer and verifier produce different strings or interpret request intent differently. |
| Path | `/a/b` vs `/a//b`, trailing slash, `%2F`, `%2e`, dot-segments, path rewrites | Gateway/backend resolves a different path than signed; routing/resource mismatch. |
| Query | Order `a=1&b=2`, duplicate keys, empty values, keys without `=`, percent-encoding, `+` vs `%20` | Changes MAC or signs a different value than the application consumes. |
| Headers | Header name casing, OWS, duplicate names, multi-values, ordering, `Host`/authority, forwarded headers | Proxy alters headers or receiver picks a different value than the signer. |
| Body | Raw bytes vs parsed/re-serialized JSON; charset, newline, gzip, chunked transfer | Digest mismatch or missed tampering in the body. |
| Delimiters | LF/CRLF, `:`, empty lines, trailing newline, Unicode normalization | Same request produces different MAC due to formatting, not keys. |
| Signed field coverage | Adding/removing `Content-Type`, tenant header, authority, or body digest | Request semantics can be altered while the MAC stays valid. |
| Signing mechanics | HMAC primitive, key ID, signature encoding, tag size, domain separator | New contract becomes incompatible with old verifiers. |

**Canonical format version** is distinct from **API version** and **key version**. API `/v2/orders` can still use signature profile `hmac-v1` if policy permits; rotating a key ID does not automatically change the canonical format. Conversely, changing query sorting rules while keeping the name `hmac-v1` leaves deployed v1 clients unable to know which rules to sign with.

### 2.1. Classifying changes before choosing a migration strategy

**Compatible with current canonical format:** code refactoring that produces the exact same bytes for every valid input—for example, buffer optimizations where golden vectors remain unchanged. You can keep the profile if edge cases are also proven unchanged.

**Canonical byte changes:** changing query ordering, URI normalization, the signed headers list, charset, or body digest calculation. Requires a new profile and contract tests for both versions during the dual-support window.

**Security semantic changes:** the old profile did not sign a tenant-determining header, or duplicate query parsing caused verifier and backend to interpret parameters differently. Do not automatically keep the old profile active just for compatibility; assess risk, close the gap, or **fix-forward** if v1 is no longer safe.

## 3. Design Example: `hmac-v1` to `hmac-v2`

Suppose a system wants to stop signing query parameters in arrival order and move to a **stable canonical order** so SDKs in different languages produce the same MAC for the same parameter set. To focus on canonical migration, both versions below keep **HmacSHA256, SHA-256 body digest, and the same protected fields**; the main differences are canonical query handling and the signed version.

| Rule | `hmac-v1` (old) | `hmac-v2` (new) |
| --- | --- | --- |
| Profile selection header | `X-HMAC-Version: hmac-v1` | `X-HMAC-Version: hmac-v2` |
| Version line in canonical request | `hmac-v1` | `hmac-v2` |
| Canonical query | Keep raw query of request-target exactly as sent by client, unsorted | Parse and re-encode per v2 rules, sorted by key then value |
| Path | Percent-encoded path in request-target per v1 convention, no auto decode/re-encode | Same path representation in this example; change only if v2 specifies otherwise |
| Signed headers | `x-content-sha256`, `x-hmac-key-id`, `x-hmac-nonce`, `x-hmac-timestamp`, `x-hmac-version` | Same set and order |
| Signed data | Method, path, query, required headers, digest of body bytes | Same fields, interpreted per v2 rules |
| Digest / MAC | Body lowercase hex SHA-256; HMAC-SHA-256; unpadded Base64url | Same as v1 |
| Nonce/timestamp | Requires system's replay protection policy | Same policy retained; do not reset replay state on version upgrade |

### 3.1. Freeze v1 rules, strictly specify v2 rules

For this example, v1 uses the query string as **exact percent-encoded ASCII bytes** from the request-target without reordering. When v1 receives `b=2&a=1`, the signed query portion is `b=2&a=1`. A v1 client signing `a=1&b=2` produces a different MAC even if the API treats both queries as equivalent. Preserve the published v1 behavior; if v1 has a security issue due to ambiguous URI interpretation, do not keep v1 enabled in environments not assessed as safe.

Illustrative v2 rules:

1. **Take the raw request-target defined at the signing boundary.** Reject invalid percent-encoding, disallowed bytes, and invalid UTF-8 sequences. Define explicit rules for `?`, empty queries, and keys without `=`.
2. **Split the query into elements** delimited by `&` per the published syntax. This example treats `flag` as equivalent to `flag=` and canonicalizes it as `flag=`; empty values are preserved. Do not silently drop duplicate parameters. If the query contains empty elements like `&&` or invalid characters, reject per contract instead of guessing.
3. **Percent-decode valid key/value components into UTF-8 bytes**, then re-encode each key/value per RFC 3986: keep `A–Z`, `a–z`, `0–9`, `-._~` unchanged; encode all remaining bytes as `%HH` (uppercase hex). In this profile, **an unescaped `+` character is a literal plus sign**, not converted to space as in form-urlencoded; `+` becomes `%2B` and space becomes `%20`.
4. **Stable-sort by encoded ASCII byte string** of key, then value. Preserve all duplicate pairs (e.g., `tag=a&tag=b`). After sorting, join `key=value` with `&` with no trailing `&`. An empty query produces an **empty line** in the canonical request.
5. **Preserve path handling rules** agreed for the example; do not decode `%2F` to `/` or strip trailing slashes automatically. Any path normalization change must be specified and tested as a separate migration.
6. **Coordinate with business parsers:** if `tenant`, `account`, or authorization-critical keys appear multiple times, downstream handlers might pick first/last differently from the verifier. Reject duplicates on permission/routing-critical fields; do not treat query sorting alone as a fix for parser conflicts.

For headers in this example profile, names are lowercased, leading/trailing OWS is trimmed per contract, and internal content is preserved. **Reject** duplicate required headers or values containing CR/LF; do not silently join multiple header instances unless both sides share that exact rule. Body digests must be computed over the **exact payload bytes** at the signing and verification boundaries; do not parse and re-serialize JSON or change encoding while the verifier computes the MAC.

### 3.2. Canonical request and signed headers list

Both profiles have **12 lines**, joined by LF (`0A`) between lines, UTF-8 encoded, with no trailing LF. Fields in `<...>` below are structural placeholders, not literal transmitted values:

```text
HMAC-REQUEST
<hmac-v1-or-hmac-v2>
<UPPERCASE_METHOD>
<CANONICAL_PATH>
<CANONICAL_QUERY_BY_SELECTED_VERSION>
x-content-sha256:<LOWERCASE_HEX_SHA256_OF_BODY_BYTES>
x-hmac-key-id:<KEY_ID>
x-hmac-nonce:<NONCE>
x-hmac-timestamp:<UNIX_SECONDS>
x-hmac-version:<hmac-v1-or-hmac-v2>
x-content-sha256;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp;x-hmac-version
<LOWERCASE_HEX_SHA256_OF_BODY_BYTES>
```

`X-HMAC-Signature` carries the **unpadded** Base64url of the 32-byte MAC; this header is not included in the signed input itself. Putting the version in **both the header and two places in the canonical bytes** binds the selected profile to the signature. The verifier must still check whether the key/client is permitted to use this profile.

**Note on field protection obligations:** the signed headers list above is intended only for simple golden vectors. For real requests, if `Host`/authority, `Content-Type`, tenant headers, or other headers affect routing or authorization, the production profile must protect them via signing or authenticated binding. Do not take an example profile verbatim into production if it omits security-critical fields.

## 4. Golden Vectors to Prove Byte-Exact Migration

Golden vectors provide evidence independent of any specific signer/verifier implementation. A fixture records the input request bytes, a **test-only** secret, canonical bytes, body digest, expected MAC, and version. These immutable vectors isolate canonicalization bugs from key, Base64, or HMAC algorithm bugs.

Consider **the same HTTP request** with an empty body:

```http
GET /v1/orders?b=2&a=1 HTTP/1.1
Host: api.example.test
X-HMAC-Key-Id: partner-01
X-HMAC-Timestamp: 1795849200
X-HMAC-Nonce: fixture-0001
X-Content-SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
X-HMAC-Version: hmac-v1
X-HMAC-Signature: <computed-for-selected-version>
```

Use a test secret equal to the UTF-8 bytes of `contract-test-only-secret`. Timestamp and nonce are **fixed for testing**: the verifier must use an appropriately controlled clock when running signature acceptance tests; never use this fixed nonce or predictable key in production.

**Vector v1 — signs raw query in wire order:**

```text
HMAC-REQUEST
hmac-v1
GET
/v1/orders
b=2&a=1
x-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-hmac-key-id:partner-01
x-hmac-nonce:fixture-0001
x-hmac-timestamp:1795849200
x-hmac-version:hmac-v1
x-content-sha256;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp;x-hmac-version
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Output: **368 UTF-8 bytes**, `HmacSHA256`, and unpadded Base64url:

```text
jY4cPLjN5ixwDXWy4iaLhlaEsJ9lmuagxXKWB6AWwHQ
```

**Vector v2 — sorts query per v2 rules, signed version is `hmac-v2`:**

```text
HMAC-REQUEST
hmac-v2
GET
/v1/orders
a=1&b=2
x-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-hmac-key-id:partner-01
x-hmac-nonce:fixture-0001
x-hmac-timestamp:1795849200
x-hmac-version:hmac-v2
x-content-sha256;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp;x-hmac-version
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Output: **368 UTF-8 bytes**, `HmacSHA256`, and unpadded Base64url:

```text
JNEDKr9cgcO3dI8hS_0jiEzifH4GlfF1XgVI3RggqkM
```

To send the v2 request, update `X-HMAC-Version` and `X-HMAC-Signature` to the corresponding v2 values while keeping the wire request-target `?b=2&a=1`. Upon receiving that request, the v2 verifier canonicalizes the query to `a=1&b=2`. Both vectors use **the same nonce so operations can be compared on independent fixtures**; do not replay both against a system sharing a live replay store and expect both to succeed. In integration tests, reset/scope replay state per fixture or use distinct nonces and recompute the signatures.

### 4.1. Java unit test for the two immutable vectors

This JUnit 5 snippet verifies HMAC/JCA and the **published canonical bytes**. You must then separately verify that both client and server canonicalizers produce this exact string from HTTP inputs, rather than calling the same function to compute both expected and actual values.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class CanonicalMigrationGoldenVectorTest {
    private static final String SHA_EMPTY =
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";

    private static String fixture(String version, String query) {
        return String.join("\n",
                "HMAC-REQUEST",
                version,
                "GET",
                "/v1/orders",
                query,
                "x-content-sha256:" + SHA_EMPTY,
                "x-hmac-key-id:partner-01",
                "x-hmac-nonce:fixture-0001",
                "x-hmac-timestamp:1795849200",
                "x-hmac-version:" + version,
                "x-content-sha256;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp;x-hmac-version",
                SHA_EMPTY);
    }

    private static String signature(String canonical) throws Exception {
        byte[] secret = "contract-test-only-secret".getBytes(StandardCharsets.UTF_8);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] tag = mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
        return Base64.getUrlEncoder().withoutPadding().encodeToString(tag);
    }

    @Test
    void oldRawQueryGoldenVector() throws Exception {
        String canonical = fixture("hmac-v1", "b=2&a=1");
        assertEquals(368, canonical.getBytes(StandardCharsets.UTF_8).length);
        assertEquals("jY4cPLjN5ixwDXWy4iaLhlaEsJ9lmuagxXKWB6AWwHQ", signature(canonical));
    }

    @Test
    void newSortedQueryGoldenVector() throws Exception {
        String canonical = fixture("hmac-v2", "a=1&b=2");
        assertEquals(368, canonical.getBytes(StandardCharsets.UTF_8).length);
        assertEquals("JNEDKr9cgcO3dI8hS_0jiEzifH4GlfF1XgVI3RggqkM", signature(canonical));
    }

    @Test
    void contractVersionsMustNotBeInterchangeable() throws Exception {
        assertNotEquals(signature(fixture("hmac-v1", "b=2&a=1")),
                signature(fixture("hmac-v2", "a=1&b=2")));
    }
}
```

To test the actual v2 canonicalizer, add tests passing `?a=1&b=2` and `?b=2&a=1` into the signer and asserting **identical canonical queries and identical MACs when all other fields match**. For v1, the two orderings must produce two different canonical requests. Add tests for `%20`, `+`, `%2B`, duplicate keys, `flag`/`flag=`, empty queries, UTF-8 Unicode, `%2F` in paths, and malformed encodings. Do not compare only the final signature: inspect and compare the **canonical bytes** of test fixtures to trace discrepancies.

## 5. Selecting the Right Profile When the Server Supports Both Versions

During migration, the server may implement both `canonicalizeV1` and `canonicalizeV2`, but accepting each version must be governed by **server policy bound to key ID/principal**, not a fallback when a MAC fails.

```mermaid
flowchart TD
    A[HTTP request arrives at verifier] --> B[Enforce size limits and parse headers strictly]
    B --> C{Version supported?}
    C -- No --> X[Reject]
    C -- Yes --> D[Look up key ID and principal from protected registry]
    D --> E{Client/key allowed for this version?}
    E -- No --> X
    E -- Yes --> F[Check key state, timestamp, body digest]
    F --> G[Canonicalize per declared version only]
    G --> H[Compute HMAC and compare in constant time]
    H --> I{MAC valid?}
    I -- No --> X
    I -- Yes --> J[Atomically record nonce per principal]
    J --> K{Nonce unused?}
    K -- No --> X
    K -- Yes --> L[Establish principal then run authorization]
```

The version in the header is **untrusted** at parse time; the server uses it only as a selector against an allowlisted profile. Only when the HMAC validates over canonical bytes containing the version, and the key/principal policy permits that version, does the server accept the request. For instance, if `hmac-v2` fails verification, **do not retry `hmac-v1`**. Never let a request pass an arbitrary algorithm name directly into `Mac.getInstance(...)`.

### 5.1. Per-client and per-key allowlist policy

**Illustrative** configuration example, not built-in Spring Security properties:

```yaml
hmac:
  supportedCanonicalProfiles: [hmac-v1, hmac-v2]
  clientPolicies:
    partner-a:
      allowedKeyProfiles:
        partner-a-key-v1: [hmac-v1]
        partner-a-key-v2: [hmac-v2]
      v1AcceptUntilUtc: "2027-02-01T00:00:00Z"
    partner-b:
      allowedKeyProfiles:
        partner-b-key-v2: [hmac-v2]
      v1AcceptUntilUtc: null
  replayPolicy:
    namespace: authenticated-principal-and-nonce
    requireAtomicInsert: true
```

Keys/secrets should be managed per client and approved version; if a secret is shared across two profiles, you must bind the version in the MAC, review domain separation, and enforce explicit policy. Key rotation is a separate operation: you can rotate a secret without changing the canonical format, or roll out both simultaneously while making sure diagnostics isolate which field failed. A client configured as **v2-only** must be rejected when sending a **valid v1 MAC**, even if the server still retains v1 code for other clients.

### 5.2. Non-fallback verifier pseudocode

```java
AuthenticationResult authenticate(HttpRequest request) {
    SignatureHeaders headers = parseAndValidateHeadersStrictly(request);
    CanonicalProfile profile = approvedProfiles.get(headers.version());
    if (profile == null) return reject("unsupported_version");

    // Size- and time-bounded lookup; record determines principal/key state.
    Credential key = credentialStore.lookup(headers.keyId());
    if (key == null || !key.isActive()
            || !signaturePolicy.allows(key.principal(), key.id(), profile.id())) {
        return reject("credential_or_profile_denied");
    }
    if (!clockPolicy.accepts(headers.timestamp())) return reject("bad_timestamp");
    if (!bodyDigestMatchesExactBytes(request, headers.bodyDigest())) {
        return reject("body_digest_mismatch");
    }

    // Only one canonicalizer selected; version is included in signed bytes.
    byte[] canonical = profile.canonicalize(request, headers);
    byte[] expectedMac = hmacSha256(key.secretBytes(), canonical);
    byte[] suppliedMac = strictBase64urlDecode(headers.signature());
    if (suppliedMac.length != 32
            || !java.security.MessageDigest.isEqual(expectedMac, suppliedMac)) {
        return reject("bad_mac"); // Never retry v1/v2 or another key.
    }

    if (!replayStore.registerAtomically(
            key.principal(), headers.nonce(), headers.timestamp())) {
        return reject("replay_or_replay_store_unavailable");
    }
    return authenticated(key.principal()); // Authorization handled afterward.
}
```

This is pseudocode to clarify **decision order**, not complete production code. You must add query/header count limits, encoding exception handling, revoked key handling, policy expiry, backpressure, safe logging, and exact body-byte extraction in Servlet/WebFlux. `registerAtomically` must fail closed if the replay store is unavailable. Record the nonce only after the MAC is valid so forged requests cannot consume legitimate client nonces. The same nonce for the same principal must not be accepted again under another version if the replay contract requires uniqueness across all profiles.

## 6. Phased Rollout, Cutover, and Rollback Strategy

Canonical format migration should be a sequence of **observable, policy-reversible changes**, rather than a single deploy followed by ad-hoc fixes when `401` errors appear.

| Phase | Server/verifier | Client SDK | Gate to advance |
| --- | --- | --- | --- |
| 0 — Inventory | Measure versions, keys/clients, gateway paths, and current failure reasons | Classify SDKs and versions supporting signer config | Know which clients use v1 and which endpoints are signed. |
| 1 — Freeze v1 | Keep v1 byte-identical as published; add test fixtures | Do not silently alter v1 canonicalizer | v1 golden vectors pass reliably through server/gateway. |
| 2 — Publish v2 | Deploy v2 canonicalizer with allowlist policy not yet expanded | Release SDK with explicit version selection | v2 golden vectors and negative tests pass. |
| 3 — Scoped dual support | Accept v1/v2 only per approved key/client | Canary cohort signs v2; remainder stays on v1 | No unexpected `401`s and no downgrade/replay bypass. |
| 4 — Expand v2 | Open policy per integration cohort, monitor by version | Upgrade SDKs and keys/secrets as needed | SLOs and security tests pass; legacy clients have clear timelines. |
| 5 — Block v1 | Switch policy to `v2-only`, test with **valid v1 MAC** | Stop issuing v1 signatures | No legitimate client depends on v1; all replicas reject v1. |
| 6 — Cleanup | Retire v1-only keys, remove v1 code on schedule | Remove v1 option once EOL | Evidence of zero traffic impact and safe deployment rollback. |

### 6.1. How to select a canary and measure impact

Select canaries covering canonicalization-risky data shapes: reordered query parameters, duplicate keys, paths with `%2F`, JSON bodies with Unicode characters, requests traversing multiple gateways, and SDKs in different languages. Measure request success rates **split by profile and client**, rather than looking only at an aggregate `401` rate. Log SDK version, contract version, key state, endpoint, gateway route, and deployment timestamp; never log shared secrets, raw signatures, or sensitive bodies.

At each step, verify that gateway and backend share the **same semantics** for the signed request. If a proxy alters bytes or rewrites according to rules, design clearly where signing/verification occurs or how the approved request-target is obtained. Do not modify the verifier to "try all normalizations," as that makes multiple representations simultaneously acceptable and obscures what data is actually protected.

### 6.2. Safe rollback when v2 migration fails

Rollback should be an **operator-approved configuration change** scoped to the affected client cohort and bounded in duration. If a bug exists only in the v2 SDK while v1 still protects all authorization-critical fields and remains security-acceptable, canary clients may temporarily revert to v1. Other **v2-only** clients must remain restricted to v2. The server must never auto-fallback on MAC failure or silently reopen a disabled profile.

If the migration's goal is to fix a vulnerability in v1—for instance, v1 allowed the backend to interpret duplicate queries differently from the verifier or omitted a critical tenant header—**do not roll back to an exploitable v1**. In that case, fix forward, pause the affected flow, or revert to a tested safe gateway configuration. Compromised or revoked keys must never be restored merely to roll back a signer.

## 7. Handling Gateways, Proxies, and Frameworks

The hardest part of canonical migration is usually the HTTP boundary: **which bytes the client signed, what the proxy transformed, what the verifier sees, and what the backend actually executes**.

### 7.1. Transformation matrix to observe on the public path

| Transformation | Example | Verification question |
| --- | --- | --- |
| Route rewrite | Public `/api/orders` → internal `/orders` | Does canonical path use public request-target or internal path? Where does the verifier sit? |
| Percent-encoding decode | `/files/a%2Fb` → `/files/a/b` | Does the backend see 1 or 2 segments? Does that affect resource permissions? |
| Query reorder | `b=2&a=1` → `a=1&b=2` | v1 is affected; does v2 canonicalize query exactly per spec? |
| Slash/dot-segment normalization | `/a//b`, `/a/../b` | Can alter resources and signatures; requires explicit reject or preserve rules. |
| Forwarded headers | `Host`, `X-Forwarded-Host`, `Forwarded` | Trust only values set by trusted gateways; spoofed client headers must not set authority. |
| Body transformation | JSON re-serialization, gzip, charset conversion | Is the digest computed before or after which step; do both sides hash the exact same bytes? |
| Header normalization | Whitespace, casing, duplicate headers | Do the verifier and application read the exact same header value? |
| Transfer encoding | Chunked transfer/dechunking | Distinguish transport framing from representation body per contract; never sign arbitrary framing. |

Whenever possible, verify HMAC at the **point closest to the public boundary where the signed representation still exists**; then pass the authenticated identity internally over a trusted, tamper-resistant channel. If verification behind the gateway is mandatory, the contract must specify which request-target/authority fields are preserved and how the gateway authenticates forwarded metadata. Never trust `X-Forwarded-*` set by arbitrary Internet callers; configure trusted proxies and strip/overwrite spoofed headers at ingress.

### 7.2. Notes on Spring Security Servlet and WebFlux

In Servlet, `HttpServletRequest` methods such as `getRequestURI()`, `getQueryString()`, and header getters may reflect container/proxy decoding. They **do not automatically guarantee** preservation of the exact raw request-target bytes the client signed. If the contract depends on raw path/query, define the boundary and test over real HTTP instead of reconstructing from parsed parameters. When reading the body in an authentication filter, enforce size limits and ensure downstream handlers can still read the required bytes; `ContentCachingRequestWrapper` does not automatically read the full body merely by wrapping the request.

In WebFlux, the body is a `Flux<DataBuffer>` and is normally single-consume. The HMAC filter must verify or digest the exact byte stream while still allowing downstream consumption as designed, properly managing `DataBuffer`/reference counts and memory limits; never buffer unbounded bodies before MAC verification. Run `WebTestClient` against the real `WebFilter` and add end-to-end tests through the gateway to catch request-target drift. In both Servlet and WebFlux, set the principal only after MAC, timestamp, and replay guards succeed; authorization must still verify tenant and resource permissions.

## 8. Mandatory Contract Test Matrix During Migration

Do not test only "server accepts requests from the new SDK." Maintain **independent fixtures** and run the following cases across signer, verifier, and gateway:

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| M01 | Golden vector v1, raw `b=2&a=1` | 368 canonical bytes and v1 MAC matching Section 4. |
| M02 | Golden vector v2, query `a=1&b=2` | 368 canonical bytes and v2 MAC matching Section 4. |
| M03 | Same v2 request with both query orderings | Identical canonical bytes/MAC when all other fields match. |
| M04 | Same query in two orderings under v1 | Different MACs when raw queries differ in order. |
| M05 | `+`, `%2B`, `%20`, `%2f`, `%2F`, UTF-8 Unicode, empty query | v2 canonicalizes/encodes per spec; no query/path confusion. |
| M06 | Duplicate query key/value, `flag`/`flag=`, duplicate header | Preserved or rejected per contract; security-critical duplicates blocked if ambiguous. |
| M07 | Invalid query encoding, CR/LF in header, invalid Base64url signature, unsupported version | Rejected consistently before authentication. |
| M08 | Invalid v2 MAC where v1 MAC would succeed under old profile | **No fallback**; invalid v2 must be rejected. |
| M09 | v2-only client sends valid v1 MAC | Rejected by version policy. |
| M10 | Change `X-HMAC-Version` in request while keeping MAC | Rejected because version is inside signed canonical bytes. |
| M11 | Change method, path, signed header, or body byte | Not authenticated with old signature. |
| M12 | Body digest header matches signature but not actual body | Rejected before establishing principal. |
| M13 | Timestamp too old/too far in future and clock-skew boundary | Handled by same policy using controlled clock; migration does not widen windows. |
| M14 | Replay same validly signed request across one or multiple replicas | At most one request accepted within replay window. |
| M15 | Same principal + nonce re-signed under another version | Blocked per agreed replay namespace; changing profile does not reset nonce. |
| M16 | Key rotation and dual-support policy | Active keys/profiles accepted; revoked/expired keys or disallowed profiles rejected. |
| M17 | Proxy rewrites path/query, content encoding, or signed headers | Canonical semantics preserved or request rejected; no bypass. |
| M18 | Valid MAC accessing unauthorized resource/tenant | Authenticates correct principal; authorization denies. |
| M19 | v1 support window expired | **Valid** v1 MAC rejected on all replicas. |
| M20 | Key/nonce store failure, oversized body/query/header | Fail-closed when verification prerequisites fail; explicit load/resource limits. |

Cases M14/M15 must use requests with **valid MACs**, rather than sending bad signatures and assuming the replay guard worked just because `401` was returned. In M12, generate a valid MAC for the **declared** body digest while intentionally sending different body bytes to prove the verifier actually checks the digest against the payload. Permission-denied tests must verify both the authenticated principal and authorization outcome, without conflating `401` and `403`.

### 8.1. Client/server compatibility matrix

| Client signer | Server policy | Signature | Expected outcome |
| --- | --- | --- | --- |
| SDK v1, key v1 | Client/key allowed v1 | Valid per v1 | Authenticated if timestamp/nonce valid. |
| SDK v2, key v2 | Client/key allowed v2 | Valid per v2 | Authenticated if timestamp/nonce valid. |
| SDK v1, key v1 | Client v2-only | **Valid** per v1 | Rejected per policy. |
| SDK v2, key v2 | Allowed v2 | Invalid per v2 | Rejected; do not retry v1. |
| SDK v2, key v2 | Allowed v2 | Version header changed to v1, v2 MAC kept | Rejected; version is MAC-protected. |
| Old SDK v1 | Server removed v1 | Valid per v1 | Rejected per contract, prompting client upgrade. |

Run the matrix across unit contract fixtures, HTTP integration tests, and production-like gateway environments. In CI, combine JUnit 5, MockMvc, or WebTestClient; for cross-language contracts, manage canonical bytes/MAC fixtures as an independent specification rather than using the signer under test to generate expected outputs.

## 9. Operations and Incident Handling During Migration

### 9.1. Observability by version and failure reason

Track bounded-cardinality metrics: total requests by `signature_version`, `verification_result` (`bad_mac`, `expired`, `replay`, `unsupported_version`, `profile_denied`, `body_digest_mismatch`), p95/p99 latency, 401/403/429/5xx rates, key lookup/cache misses, nonce store conflicts/timeouts, and canonicalization overhead. Group by safe cohorts or classified clients, avoiding unbounded labels like raw nonces, signatures, secrets, or attacker-chosen key IDs.

For canaries, separately track verification success rates for v1 and v2 clients, errors by route/gateway, remaining v1-only keys, and remaining valid v1 volume. A spike in `bad_mac` after v2 rollout does not automatically mean the secret is wrong: inspect **canonical bytes, body digest, and request-target bytes at each hop** using non-sensitive fixtures. Never log shared secrets, raw signatures, or customer payloads for debugging convenience.

### 9.2. Runbook when `401` spikes after format changes

1. Identify the failing cohort, profile, and route; check key status, version allowlist, and timestamp/nonce before changing the signer.
2. Reproduce with an independent golden vector. Compare v1/v2 canonical bytes and HMAC with a test secret; isolate whether the bug is in canonicalization, body digest, signature encoding, or key lookup.
3. Inspect request-target/headers/body at ingress, gateway, and verifier; pay close attention to `%2F` paths, duplicate query params, `+`/`%20`, and content encoding.
4. If v2 was signed over the pre-proxy request while the verifier sees the rewritten request, fix the signing/verification boundary or proxy configuration per contract; do not add a branch that "tries both ways."
5. If a canary client must roll back, temporarily re-enable v1 only when v1 **remains safe**, scoped to that client/key, with an expiry and version-policy test coverage. Never grant extra permissions or disable replay protection to reduce `401`s.
6. After fixing, rerun golden vectors, matrix M01–M20, and canary; monitor recovery and prepare to block v1 on schedule.

### 9.3. Common mistakes that make migration dangerous

| Anti-pattern | Why it is wrong | How to fix |
| --- | --- | --- |
| Mutating the v1 canonicalization function in place | Unupgraded clients produce different bytes; may silently break signed semantics. | Freeze v1 and create a separate v2 profile. |
| Verifier tries v2 then v1 when MAC fails | Gives attackers a downgrade path or multiple request interpretations. | Select one profile per request, enforce allowlist, bind MAC/version. |
| Testing only happy-path `a=1&b=2` | Misses duplicates, percent-encoding, raw queries, and gateway rewrites. | Byte-level golden/negative vectors, cross-language tests, and E2E tests. |
| Sorting queries while dropping duplicate keys | Can alter request intent or open tenant/resource bypasses. | Preserve duplicates per contract or reject ambiguous inputs. |
| Trusting external `X-Forwarded-*` headers | Callers can spoof original authority/path before the verifier. | Use trusted gateways, strip/overwrite headers, verify at the boundary. |
| Hashing body after JSON re-serialization | Digest no longer protects the exact payload processed. | Standardize exact byte representation and hash point end-to-end. |
| Resetting the nonce store when enabling v2 | A request can be replayed across profiles or nodes. | Namespace replay by principal with window-covering TTL and atomic insert. |
| Blocking v1 solely because traffic appears zero | Low-frequency v1 clients may be missed; server still accepts v1 if code/policy allows it. | Inventory all clients/keys and test with a valid v1 MAC after cutover. |
| Sharing secrets/keys without separating versions | Harder to scope policies/revocation; invites profile confusion. | Distinct key IDs, profile binding, and separate key rotation when needed. |
| Skipping authorization because HMAC v2 passed | Signature proves identity, not permission on every tenant/resource. | Establish principal accurately and run authorization independently. |

## 10. Practice Exercise: Upgrading Canonical Queries for a Partner API

**Context:** An order API serves Java, Go, and Node.js clients behind a gateway that rewrites `/api/orders` to `/orders` upstream. Previously v1 signed the raw query in client arrival order; v2 must sort canonical queries per RFC 3986 as in Section 3. Clients use timestamps/nonces, body digests, and separate key IDs. Some requests contain duplicate query keys or `%2F` in paths.

Perform these steps in order:

1. Write byte-level v1 and v2 specifications, explicitly defining whether the signed path is external or internal to the gateway and which tenant-affecting headers must be protected. Do not proceed until byte rules are locked.
2. Implement both Section 4 golden vectors in Java; compute MACs with `javax.crypto.Mac` using the test secret and assert exact **368 bytes** for each version. Keep fixtures independent of production canonicalization code.
3. Implement `canonicalizeV2(request)` and test: swapping `a,b` yields identical MACs; changing `+` to `%20` alters semantics per contract; duplicate keys are preserved or rejected if security-sensitive; `%2F` in paths is not decoded to `/`.
4. Add version-based profile selection and key/client allowlists: client A is allowed v1/v2 during a short window, client B is v2-only. Send a **valid v1 MAC** from B and assert server rejection.
5. Send the same nonce on two validly signed requests under both versions across replicas; verify the shared replay guard allows only the first request per policy.
6. Run a canary through the gateway, tracking errors by client/profile, p95/p99 latency, key/nonce stores, and authorization. After upgrading all clients, block v1 in policy and test with a valid v1 MAC to prove it is no longer accepted.

**Self-check questions:** Why does changing query sorting immediately on the server break old SDKs? Why both sign `X-HMAC-Version` and enforce key/client policy? If the backend reads the last `tenant` query parameter while the verifier inspects only the first, is query sorting sufficient protection? Where should the verifier sit if the gateway rewrites paths? When v2 fails widely, what conditions determine whether a temporary rollback to v1 is permitted?

## 11. Canonical Format Migration Completion Checklist

- [ ] Inventoried SDK/client/key versions, signature profiles, gateway paths, and security-critical fields.
- [ ] Published byte-immutable v1/v2 specifications defining URI/query/header/body, encoding, newlines, and signed fields.
- [ ] Client and server both pass independent golden vectors, including negative/edge cases and the compatibility matrix.
- [ ] Version/profile is included in signed bytes, enforced by per-client/key allowlists, with no fallback on MAC failure.
- [ ] Proxy/gateway, Servlet/WebFlux, and backend agree on the protected request-target, headers, and body bytes.
- [ ] No ambiguous duplicate queries/headers exist that can change tenant, permissions, or resources undetected by the MAC.
- [ ] Timestamp/nonce work across profiles; shared replay store uses atomic insert with window-covering TTL.
- [ ] Key rotation and algorithm migration are managed independently; revoked keys are never resurrected on rollback.
- [ ] Clients are authenticated only after MAC/replay validation and still undergo independent authorization checks.
- [ ] Cohort rollout has telemetry, canary gating, stop conditions, and an approved rollback/fix-forward plan.
- [ ] After cutover, v1 requests with **valid MACs** are rejected across all replicas; old policies and keys are properly retired.
- [ ] Migration record includes golden vector readback evidence, test results, canary metrics, SLO impact, and v1 retirement milestone.

**Key takeaway:** Canonical format migration is migrating **the signed byte contract**. Success is not just making the v2 signature match—it requires preserving client identity, enforcing version policy, preventing replay, protecting request semantics across proxies, and enforcing authorization accurately throughout the transition.
