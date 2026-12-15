# Version contract in HMAC Request Authentication

## 1. Why does a signature contract need versioning?

In an HTTP request authentication system using **HMAC with a shared secret**, the client and server must agree on the exact way a request is converted into the signed byte sequence (*canonical request*). Even a minor difference—such as query parameter order, line-break characters, space encoding, or which headers are included in the signature—causes the two sides to compute different MACs. Conversely, if a change omits an important field from signing, a request may still have a valid HMAC while its meaning changes in transit.

A **version contract** is a versioned agreement between sender and verifier specifying request structure, canonicalization rules, signing algorithm, signature encoding, protected field scope, timestamp/nonce validation rules, and rejection conditions. Contract testing verifies whether both sides enforce **the same contract at the same version**, especially when upgrading clients, servers, or gateways.

For example: a system currently uses `hmac-v1`, signing only the method, path, query, a set of headers, and body digest. When requirements expand to also protect `Host` and `X-Tenant-Id`, silently modifying the old canonicalization logic would break existing v1 deployments en masse. The proper approach is to publish `hmac-v2` with an explicit contract, provide controlled migration support, and test both versions during the transition period.

> **Scope:** `hmac-v1` and `hmac-v2` below are **illustrative protocols defined by this lesson**, not the names of a universal HMAC standard. When integrating with a real system, all details must come from the contract agreed upon by both parties.

## 2. Distinguishing easily confused version types

| Concept | Example | Impact on HMAC |
| --- | --- | --- |
| API version | `/v1/orders`, `/v2/orders` | Changing the path changes the signed data; the signing algorithm does not necessarily change. |
| **Signature contract version** | `hmac-v1`, `hmac-v2` | Specifies the exact algorithm, canonical request, signed fields, and wire format. This is the main subject of this lesson. |
| Key ID / key rotation | `partner-01`, `partner-02` | Identifies which secret to look up; rotating secrets does not automatically change the signature contract. |
| Implementation version | Client `2.4.0`, server `3.1.0` | Multiple software releases may implement the same contract; do not use build numbers as signature versions. |

A client calling `/v2/orders` can still sign using `hmac-v1` if both sides agreed to do so. Conversely, a server supporting `hmac-v2` does not mean every key is allowed to use v2: policy must bind permitted versions to each client/principal and migration stage.

## 3. Defining a testable `hmac-v1` contract

Suppose the client and server agree on the following illustrative profile. These rules are **normative within the scope of this example**: changing a single rule can alter the signing output.

| Component | `hmac-v1` rule |
| --- | --- |
| Version declaration | Mandatory `X-HMAC-Version: hmac-v1` header; the version also appears in the canonical request. |
| Key identifier | `X-HMAC-Key-Id` mandatory; the server looks up keys strictly by authorized client/key identifier, never trusting a key supplied inline by the request. |
| Algorithm | `HmacSHA256`, where the key is a secret byte sequence provisioned over a secure channel; input is the UTF-8 encoding of the canonical request. |
| Signature | **Unpadded** Base64url of the 32-byte MAC; placed in `X-HMAC-Signature`, which itself is not signed. |
| Body digest | SHA-256 of the exact body bytes agreed upon at the signing/verification point, encoded as **64 lowercase hex characters** in `X-Content-SHA256`. An empty body has the fixed digest `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. |
| Timestamp | `X-HMAC-Timestamp` as UTC Unix seconds in standard decimal form; signed numbers or ambiguous formats are rejected. |
| Nonce | `X-HMAC-Nonce` unique per request; outside test environments, generate with sufficient cryptographic randomness (e.g., at least 128 bits). |
| Signed headers | `x-content-sha256`, `x-hmac-key-id`, `x-hmac-nonce`, `x-hmac-timestamp`, `x-hmac-version` in ascending lexicographical order. |
| Protection scope | Method, path, query, the headers listed above, and body digest. `Host`, `Content-Type`, and other custom authorization headers **are not yet protected** in this illustrative v1 profile. |

### 3.1. Canonicalization must be specified at the byte level

1. **Method:** use the ASCII uppercase HTTP method, e.g., `GET` or `POST`; reject unsupported methods.
2. **Path:** use the **external** request-target path actually signed by the client; starts with `/`, preserving percent-encoding per contract. Do not rewrite `//`, `%2F`, dot segments, or trailing slashes differently between sides. If the path form is ambiguous, both sides should reject the request rather than guessing how to normalize it.
3. **Query:** split into key/value pairs, preserving duplicate parameters and empty values (`key=`), decode valid percent-encoding to UTF-8, and re-encode per RFC 3986 (`%20` for space, `%2B` for `+`, uppercase hex escapes). Sort by encoded key and then encoded value; join with `&`. An empty query is an empty string. Do not treat unescaped `+` as a space under form-urlencoded conventions; if a framework layer applies different rules, handle them consistently right at the protocol boundary.
4. **Headers:** lowercase header names, strip leading/trailing OWS from values, preserve internal characters. Reject duplicate required signed headers, values containing CR/LF, or malformed formats; do not arbitrarily concatenate duplicate values. The required header list is fixed for v1.
5. **Body:** hash the exact payload bytes checked by the receiver. Clearly specify whether signing happens before or after steps such as `Content-Encoding` decompression, `Transfer-Encoding` handling, charset conversion, or gateway body rewriting. Do not sign JSON after parsing and re-serializing unless the contract separately specifies a JSON canonicalization algorithm.
6. **Encoding:** join lines with **LF (`\n`, byte `0A`)**, never CRLF, and with **no trailing LF**. Header, path/query, and signature strings must use agreed-upon representations/encodings, avoiding locale-dependent conversions.

The v1 canonical request consists of the exact lines below in order, joined by a single LF character between consecutive lines:

```text
HMAC-REQUEST
hmac-v1
<METHOD>
<CANONICAL_PATH>
<CANONICAL_QUERY>
x-content-sha256:<BODY_SHA256_HEX>
x-hmac-key-id:<KEY_ID>
x-hmac-nonce:<NONCE>
x-hmac-timestamp:<UNIX_SECONDS>
x-hmac-version:hmac-v1
x-content-sha256;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp;x-hmac-version
<BODY_SHA256_HEX>
```

The fifth line exists even when the query is empty. Including the version in **both the header and the signed string** prevents altering `X-HMAC-Version` to force the server to interpret the signature under another profile; the verifier must also enforce a policy permitting that version.

### 3.2. Golden vector: identical inputs must produce identical canonical request and signature

Test request (**0-byte** body; timestamp and nonce are fixed values for the fixture):

```http
GET /v1/orders?b=2&a=1 HTTP/1.1
Host: api.example.test
X-HMAC-Version: hmac-v1
X-HMAC-Key-Id: partner-01
X-HMAC-Timestamp: 1795849200
X-HMAC-Nonce: nonce-0001
X-Content-SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
X-HMAC-Signature: OccC2e0gyGrXB8B9rx9MD5SL4kFW3WGed1VoFjZFJ4I
```

Client and server must independently produce the exact **366 UTF-8 bytes** of the following string:

```text
HMAC-REQUEST
hmac-v1
GET
/v1/orders
a=1&b=2
x-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-hmac-key-id:partner-01
x-hmac-nonce:nonce-0001
x-hmac-timestamp:1795849200
x-hmac-version:hmac-v1
x-content-sha256;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp;x-hmac-version
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

With the **example-only** test secret `contract-test-only-secret` (UTF-8), the expected output is:

```text
HMAC-SHA256(canonical_request, test_secret)
  -> Base64url(no padding) = OccC2e0gyGrXB8B9rx9MD5SL4kFW3WGed1VoFjZFJ4I
```

This is a **golden vector**: place it into the contract shared across the Java client, a client in another language, and the API/gateway. Compare **canonical bytes**, **digest**, and **MAC** before HTTP testing to isolate whether a bug lies in normalization or the verifier. The key and nonce above are short/predictable purely for fixture readability; never use them in production.

Self-contained JUnit 5 example locking the vector result and detecting unintended changes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacV1GoldenVectorTest {
    private static final String EMPTY_SHA256 =
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";

    private static final String CANONICAL = String.join("\n",
            "HMAC-REQUEST",
            "hmac-v1",
            "GET",
            "/v1/orders",
            "a=1&b=2",
            "x-content-sha256:" + EMPTY_SHA256,
            "x-hmac-key-id:partner-01",
            "x-hmac-nonce:nonce-0001",
            "x-hmac-timestamp:1795849200",
            "x-hmac-version:hmac-v1",
            "x-content-sha256;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp;x-hmac-version",
            EMPTY_SHA256
    );

    private static String sign(String canonical) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        byte[] secret = "contract-test-only-secret".getBytes(StandardCharsets.UTF_8);
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] tag = mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
        return Base64.getUrlEncoder().withoutPadding().encodeToString(tag);
    }

    @Test
    void matchesPublishedGoldenVector() throws Exception {
        assertEquals(366, CANONICAL.getBytes(StandardCharsets.UTF_8).length);
        assertEquals("OccC2e0gyGrXB8B9rx9MD5SL4kFW3WGed1VoFjZFJ4I", sign(CANONICAL));
    }

    @Test
    void modifyingSignedNonceChangesTag() throws Exception {
        String modified = CANONICAL.replace("nonce-0001", "nonce-0002");
        assertNotEquals(sign(CANONICAL), sign(modified));
    }
}
```

These two unit tests verify the **cryptographic vector**. In a real project, separately verify that `canonicalize(httpRequest, version)` produces this exact string, then send requests through the real verifier to confirm valid signatures are accepted and tampering with any signed field is rejected. Do not substitute interoperability testing by having both client and server share a single canonicalization function in the same test: that can mask shared bugs.

## 4. When should `hmac-v2` be created, and what counts as compatibility?

Suppose a SaaS system adds per-tenant authentication and multi-host routing. Illustrative HMAC v1 does not yet sign `Host` or `X-Tenant-Id`. If the server relies on them to select a tenant or policy, a request could change semantics without changing the MAC. Proposed `hmac-v2`:

- Retain HmacSHA256, the body digest format, and v1's canonicalization principles.
- Change `X-HMAC-Version` and the second line of the canonical request to `hmac-v2`.
- Require and additionally sign `Host` (or the authority agreed upon at the gateway), `Content-Type` if used to interpret the payload, and `X-Tenant-Id`; explicitly specify the value when body/`Content-Type` are absent.
- Publish the **new signed headers list, ordering, and new golden vectors**; never assume a v1 verifier can automatically recognize v2.
- Bind `allowedSignatureVersions` policy per client/key and set v1 deprecation milestones for each integration group.

Here `hmac-v2` is an **extension concept**, not yet an implementable specification until the canonical form of authority, optional `Content-Type` handling, signed header list, and v2 golden vectors are finalized. Do not enable v2 in production before those details are documented and tested.

| Change | Requires bumping signature contract version? | Reason |
| --- | --- | --- |
| Rotate secret and `X-HMAC-Key-Id`, keeping signing rules identical | Usually no | This is key rotation; how signed bytes are interpreted does not change. |
| Add a response header or API field outside signed input | Not necessarily | Request signing protocol does not change. |
| Change query sorting, `%20`/`+` escaping, or line-joining rules | **Yes** | The same request can produce a different MAC. |
| Mandate signing tenant, host, or content type | **Yes** | The tamper-protected data scope has changed. |
| Switch from HmacSHA256 to another algorithm or signature encoding | **Yes** | Outputs and verification logic are incompatible. |
| Change API path `/v1` to `/v2` while keeping signing rules identical | Not automatically | The new path enters the MAC as ordinary request data. |

**Backward compatibility** here means the server intentionally accepts a published set of versions per principal during a transition window. It does **not** mean `hmac-v2` must yield the same signature as `hmac-v1`, and certainly never means the server tries v1 when a v2 signature fails.

## 5. Verification flow must bind the version strictly

A secure HTTP verification pipeline per the published contract can proceed in this order:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Validate header shape and version]
    B --> C{Version supported and allowed for principal/key?}
    C -- No --> X[Reject]
    C -- Yes --> D[Lookup key by key ID within client scope]
    D --> E[Check timestamp and nonce per policy]
    E --> F[Hash exact body bytes, verify digest]
    F --> G[Canonicalize per declared version]
    G --> H[HMAC and constant-time MAC comparison]
    H --> I{Valid?}
    I -- No --> X
    I -- Yes --> J[Atomically record nonce and create principal]
    J --> K[Enforce authorization independently]
```

Distinguish **checking the nonce early** from **recording the nonce as consumed**: do not allow a request with an invalid MAC to burn a legitimate client's nonce. Across multiple nodes, nonce registration must be atomic (`putIfAbsent` with TTL on a shared store, or equivalent); a race between two identical requests must succeed at most once. Allowed clock skew (e.g., ±5 minutes) and TTL must align with policy, using an injected fake clock in tests rather than relying on CI wall-clock time.

The server may read the unauthenticated version **solely to select the validation rule set**. The version becomes trusted only after being protected by the MAC and accepted by policy. Never implement `if v2 fails -> try v1` logic, pick algorithms from arbitrary inputs, or downgrade to a weaker version when a client sends malformed data. Once v1 is retired, configuration must reject v1 even when a v1 MAC is valid.

When comparing MACs, decode Base64url per the agreed format, assert exact 32-byte length, and compare bytes in constant time regarding content—e.g., `MessageDigest.isEqual(expectedMac, suppliedMac)` in Java. Avoid logging shared secrets, raw MACs, raw Authorization headers, or sensitive payloads; you may log controlled key IDs, version, categorized failure reasons, and correlation IDs.

## 6. Required contract test suite

Contract tests must execute at the **producer/consumer boundary**: the client SDK signs requests and the server/API gateway verifies them against the same independent fixtures, including negative cases. The expectations below use `AUTHENTICATED` / `REJECTED` to avoid confusing them with `200` / `403`: an authenticated request may still be denied by **authorization**.

| Group | Input / scenario | Expectation |
| --- | --- | --- |
| Golden vector v1 | Sample request from Section 3.2 with test secret | Exact 366 canonical bytes and published MAC; verifier accepts when timestamp/nonce match test clock. |
| Equivalent queries | `?b=2&a=1` and `?a=1&b=2` | Canonical query and MAC are identical under v1. |
| Queries with duplicates and encoding | `?tag=b&tag=a&q=hello%20world` and order variants; plus literal `+` | Preserves all duplicates, sorts properly; `%20` and `+` handled per RFC 3986 without ambiguity. |
| Modifying signed data | Alter method, path, query value, nonce, timestamp, key ID, or body byte | Verifier rejects the original signature. |
| Wrong body digest | Digest header mismatches body bytes, even if signature signs the digest header | Rejected before accepting authentication. |
| Malformed input | Duplicate required header, invalid timestamp, malformed Base64url signature, invalid query percent-encoding, CR/LF in header | Rejected consistently; do not attempt ambiguous normalization. |
| Unknown version | `X-HMAC-Version: hmac-v3` or missing version | Rejected per contract error code; no silent fallback. |
| Anti-downgrade | Request signed under v2 with header altered to v1; or v2-only client sending valid v1 MAC | Rejected by MAC/policy; no automatic version downgrade. |
| Dual-accept phase | Client A allowed v1/v2, client B v2-only | A authenticates under either allowed version; B using v1 must be rejected even with a valid MAC. |
| Replay | Resend same nonce, principal, and signed request within timestamp window | At most one request accepted across the entire cluster. |
| Clock skew | Timestamps inside/outside configured skew boundary | Handled accurately at both edges, with clock injection. |
| Key rotation | Two active key IDs sharing the same signature version | Valid keys accepted; revoked/wrong-client keys rejected. |
| Proxy/gateway | Path rewrite, percent-encoding, query reorder, header forwarding, `Content-Encoding` | Signed bytes retain identical meaning at verification point; discrepancies caught by tests through a real gateway. |
| Authorization | Valid MAC but principal lacks resource permission | Authentication succeeds, authorization denies; not reported as an HMAC failure. |

Important note: tests for `Content-Type`/`Host`/tenant must demonstrate **v1's boundaries** and verify their protection under **v2 once v2 is fully specified**. Do not write a v1 test expecting a modified `Host` to invalidate the MAC when the v1 contract does not sign `Host`: such a test contradicts the contract.

### 6.1. Organizing tests to avoid hiding drift

1. **Shared contract fixtures:** store request inputs, body bytes (e.g., UTF-8 or hex), canonical bytes, digest, expected MAC, version, and accept/reject outcomes as immutable, reviewed vectors. Group by `hmac-v1`/`hmac-v2`.
2. **Consumer conformance:** Java client or SDKs in other languages canonicalize and sign independently, comparing byte-for-byte against published vectors.
3. **Provider conformance:** invoke the verifier via real HTTP/filters with independently built requests/fixtures; assert security principal, authentication errors, and version policy.
4. **End-to-end through proxy:** send requests at the public boundary (TLS termination/load balancer/API gateway), inspecting path, host, query, and body as actually received by the verifier. If the gateway must transform signed data, verify at the gateway prior to transformation or redesign the signing/verification boundary in the contract.
5. **CI compatibility matrix:** run tests across all supported client-version/server-policy pairs; remove v1 fixtures only after policy and traffic have retired v1.

For Spring Security Servlet, provider conformance can run through `MockMvc` with the real HMAC filter; for WebFlux, use `WebTestClient` and the real authentication `WebFilter`. Simulate body reading/caching properly to test body digests; avoid testing only a signing function directly and concluding the entire filter works. Both stacks must also verify filter ordering so authenticated principals are established **only after HMAC and anti-replay pass**.

## 7. Upgrading versions without introducing downgrade vulnerabilities

A migration plan from `hmac-v1` to `hmac-v2` in a client–server contract can follow this sequence:

1. **Freeze v1:** publish the v1 spec, golden vectors, and rejection cases; any canonicalization changes go to a new version.
2. **Specify v2 before enabling:** lock down signed headers, authority, body representation, error semantics, and v2 golden vectors; run independent conformance tests on client and server.
3. **Deploy dual-accept server with allowlist:** explicitly configure which keys/principals may use v1/v2. Each request selects **one** version and is verified strictly against that version.
4. **Controlled client upgrade:** release SDK configured with `signatureVersion=hmac-v2`, canary it, monitor request ratios by version and MAC failures by key/client (without logging secrets).
5. **Block legacy versions per group:** once legitimate clients migrate, switch policy to `v2-only`, testing even a *valid* v1 MAC to prove the server rejects downgrades.
6. **Retire v1 support:** remove v1-only code after end-of-support; retain historical fixtures if needed for regression and audit checks.

Rollbacks are allowed only within the approved compatibility window, via explicit, monitored policy changes. Never allow the server to automatically roll back when signature verification fails: that creates an attacker-triggerable downgrade path.

## 8. Completion criteria for a version contract

A signature version is clear enough for integration only when it unambiguously answers:

- Which requests are signed and which exact bytes are hashed: method, path/query, header set, body, encoding, newlines, digest/MAC format?
- Who declares the version and how does the receiver select the verifier; which versions does each key/client policy allow?
- Are modifications to queries, URIs, headers, body, timestamp/nonce, key rotation, and proxies expected to be accepted or rejected?
- Are independent golden vectors, negative vectors, and a compatibility matrix running in CI?
- Can the version migration and old-version cutoff be tested using a valid MAC of the old version?

**Hands-on exercise:** from the Section 3.2 fixture, write a `canonicalizeV1(HttpRequest)` function producing the exact 366 bytes; sign with JDK `Mac` and verify the signature. Next, add three tests: reordered query produces the same signature; altering one body byte causes the verifier to reject; a client configured as `v2-only` rejects a v1 request even with a valid v1 MAC. Finally, send requests through a proxy simulating path rewriting to locate where the verifier must sit. This exercise validates byte contracts, version compatibility, and authentication/authorization boundaries simultaneously.

**Reference documents:** RFC 2104 (HMAC), RFC 3986 (URI and percent-encoding), RFC 9110/9112 (HTTP semantics/message syntax). When opting for a standardized HTTP signing protocol instead of a custom contract, study RFC 9421 (HTTP Message Signatures); do not assume RFC 9421 rules automatically match the illustrative profile in this lesson.
