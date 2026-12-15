# Compatibility testing for HTTP HMAC: keeping the signing contract safe across versions

## 1. Problem to solve

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the application authenticates HTTP requests using **HMAC with a shared secret**. Client and server must share the exact same understanding of the **canonical request**: HTTP method, URI/query, signed headers and/or body digest, byte concatenation rules, and signature formatting. The receiver must also enforce **timestamp/nonce anti-replay**, key lifecycle/rotation, proxy/gateway transformations, and **authorization** afterward.

Issues arise when components do not upgrade simultaneously:

- An older Java SDK signs URIs under v1 rules while a newer backend constructs v2 canonical requests.
- An HTTP/2 gateway alters header name casing, rewrites paths, or transforms bodies before requests reach the verifier.
- The backend supports a new key while a group of clients has not updated `X-Hmac-Key-Id`.
- The system adds signed header `X-Tenant-Id` in a new version while an older verifier fails to bind that field to the signature.
- A mixed deployment runs two backend versions, causing the same request to succeed on node A and return 401 on node B.

**Compatibility testing** is controlled verification proving **which pairs of client, verifier, gateway, and policy versions must interoperate**, which combinations must be rejected, and that compatibility **never opens authentication, replay, or authorization gaps**.

This topic belongs to the **Contract testing** chapter. By the end of this lesson, learners will be able to:

1. Distinguish *backward compatibility*, *forward compatibility*, and *breaking changes* in HMAC.
2. Define a **byte-level** signing contract, versioning, acceptance policies, and deprecation dates.
3. Build **golden test vectors** and a client × verifier × gateway × key-state matrix.
4. Test positive/negative cases: signed headers, raw URI/query, body bytes, HTTP/1.1–HTTP/2, duplicate headers, and proxy rewrites.
5. Prevent **downgrades**, version confusion, and ambiguous fallback branches when running multiple versions.
6. Test compatibility across **key rotation**, nonce/replay stores, and authority/tenant mappings.
7. Integrate contract tests into CI/CD and phased rollout workflows.

> Header names, versions, and paths in this lesson are **illustrative protocols**, not default HMAC standards of HTTP or Spring Security. `SPECIAL_NOTE` imposes no extra constraints.

## 2. Compatibility in HMAC protocols differs from ordinary API compatibility

In ordinary REST APIs, reordering JSON fields, adding optional fields, or lowercasing header names often leaves business semantics unchanged. However, HMAC verifies the **bytes of a canonical representation**, not merely the meaning inferred by a JSON parser or router.

For instance, these two requests:

```http
POST /api/orders?customer=42&state=new HTTP/1.1
Content-Type: application/json

{"orderId":"O-1","amount":100}
```

```http
POST /api/orders?state=new&customer=42 HTTP/1.1
content-type: application/json; charset=UTF-8

{"amount":100,"orderId":"O-1"}
```

may be interpreted almost identically by a controller, yet if the signing contract preserves raw queries and raw bodies, **the query, `Content-Type`, and body bytes all changed**. They cannot be considered signature-compatible simply because parsed JSON matches.

### 2.1. Three compatibility dimensions to state explicitly

| Type | Question | Example in HMAC |
| --- | --- | --- |
| **Backward compatibility** | Does the new verifier still accept valid requests created by older clients? | Verifier v2 continues supporting canonical v1 for clients within a migration window |
| **Forward compatibility** | Can a new client interact safely with an older verifier? | New client uses v1 only under an authenticated negotiated capability; otherwise unsupported and rejected |
| **Security compatibility** | Does old/new acceptance preserve integrity, freshness, and authorization invariants? | Never skip checking a new tenant/header solely to let v1 signatures pass |

**Compatibility does not mean "accept everything".** An older verifier that does not understand a new canonicalization version must **fail securely**, rather than trying multiple algorithms/secrets or dropping signed fields until a MAC matches.

### 2.2. How contract testing differs from unit and E2E tests

| Tier | Scope | What it verifies |
| --- | --- | --- |
| HMAC unit test | `Mac`, digest, per-version canonical builder | Known-answer results over fixed bytes |
| **Compatibility contract test** | Consumer/provider version pairs, signing protocol, header schemas, error semantics | Supported pairs must accept; unsupported pairs must reject |
| Provider contract verification | Real server against consumer-published vectors | Never breaks behavior for still-supported consumers |
| Gateway/edge contract test | Real wire requests through reverse proxies, HTTP versions | Signed fields retain semantics; public target remains consistent |
| End-to-end test | Client SDK → gateway → verifier → authz → service | HTTP outcomes, principal, replay, permissions, and side effects |

An HMAC contract test **cannot** verify only response JSON schemas. It must validate **canonical bytes** and signatures while verifying that security invariants are enforced at the right version.

## 3. What must a versioned contract cover?

### 3.1. Matrix of signed request components

| Component | Questions the contract must answer |
| --- | --- |
| Algorithm | `HmacSHA256` or another algorithm? Hex or Base64 MAC encoding? |
| Shared secret | Where do key bytes come from? Is Key ID case-sensitive? Which version does key rotation select? |
| Protocol version | How is the version identifier transmitted, and is it part of the signed data? |
| Method | Uppercased before signing? Which methods are allowed? |
| URI | Sign raw path/query or percent-decode/re-encode? How are slashes, `+`, and duplicate queries handled? |
| Host/scheme | Is public authority signed? How do gateway TLS termination and rewrites affect it? |
| Signed headers | Field list, lowercase names, values, ordering, whitespace, duplicate handling |
| Body | Sign raw body bytes or digest? Charset? How is an empty body signed? |
| Message framing | Lines joined by `LF` or `CRLF`, trailing newline, length prefixes, separators |
| Timestamp | Format, UTC/epoch units, past/future skew bounds, signed field inclusion |
| Nonce | Format/length, uniqueness scope, TTL, and atomic reservation |
| Failure semantics | 400/401/403/413/429/5xx, safe response bodies, and challenges |
| Authorization | Identity/key mapping, authorities, tenant/resource scope |
| Proxy trust | Verification before vs. after rewrite, trusted forwarding metadata |

Merely writing `"SHA-256 + headers"` in docs does not constitute a contract. A discrepancy in **query normalization or a single newline character** will prevent SDK and verifier from interoperating.

### 3.2. Protocol version must be distinguished from key version

Suppose:

```text
canonicalization_version = v2
key_id = payment-service-key-2026-b
signature_algorithm = HmacSHA256
```

These fields **do not substitute for one another**:

- **Protocol/canonicalization version** defines how the signed message is constructed.
- **Key version/key ID** selects an active shared secret per lifecycle policy.
- **Algorithm identifier** defines the cryptographic primitive (and sometimes MAC length policy).

Keys can rotate without changing the canonical format; conversely, a new canonical version can roll out using the same key registry and active keys per policy. Never infer an unpublished parser/canonicalizer from a `keyId` suffix.

### 3.3. Example v1 and v2 contracts

Suppose an API currently has:

**V1 (legacy):** method, raw target, `Content-Type`, key ID, timestamp, nonce, SHA-256 raw-body digest; uses `LF` with no trailing LF. V1 clients send no version header.

```text
HMAC-V1
POST
/api/orders?tenant=t1&include=items
content-type:application/json
x-hmac-key-id:orders-key-a
x-hmac-nonce:nonce-001
x-hmac-timestamp:2026-11-28T00:00:00Z
<sha256-body-hex>
```

**V2:** adds version header `X-Hmac-Version: v2`, binds `X-Tenant-Id`, and applies a **separately defined** canonical query rule (e.g., sorting percent-encoded key/value pairs under an explicit rule).

```text
HMAC-V2
POST
/api/orders?include=items&tenant=t1
content-type:application/json
x-hmac-key-id:orders-key-a
x-hmac-nonce:nonce-001
x-hmac-timestamp:2026-11-28T00:00:00Z
x-hmac-version:v2
x-tenant-id:t1
<sha256-body-hex>
```

This is a **format diagram** where `<sha256-body-hex>` is a placeholder, not a computed signature test vector. Before implementing, precisely specify query sorting, duplicate parameter handling, percent-encoding, Unicode, empty values, signed header ordering, and byte representation. A v2 implementation must never grab an arbitrary framework query map and sort it if the contract specifies another raw representation.

**Security lock:** v2 must bind version and tenant in the **signed bytes**; clients must not be able to alter `X-Hmac-Version` or `X-Tenant-Id` while retaining the old signature. V1 does not protect the new tenant field, so never permit v1 on endpoints requiring the new tenant integrity guarantee unless an independent trust/authorization boundary already protects the tenant.

## 4. Designing a version acceptance policy resistant to downgrades

### 4.1. Never "try from v2 down to v1 until MAC matches"

This is a dangerous pattern:

```java
// DO NOT DO THIS:
if (!verifyV2(request)) {
    return verifyV1(request); // fall back to weaker format on signature failure
}
```

An attacker could alter the version header, strip signed fields, or send ambiguous inputs to force the server into the v1 branch. If v1 omits a newly security-critical field, this fallback introduces a **downgrade vulnerability**.

Instead, enforce this policy:

1. Parse the version header as **single-valued**, rejecting duplicate/unknown/malformed values.
2. Select **exactly one** canonicalization algorithm based on the version and endpoint/client policy.
3. Verify the signature using the client's valid key for that version.
4. Post-authentication, confirm the client is permitted to use the selected version; never trust an unverified self-declared `X-Client-Id`.
5. **Never try another version merely because a signature mismatched.**
6. Never let requests **without a version** default to v1 on all endpoints. Legacy no-version requests may be accepted only on explicitly configured routes/scopes, within a defined migration window, and under sufficient policy controls.

### 4.2. Version header is signed, yet is parsing it before verification safe?

The server must read the version header to know how to build canonical bytes. It acts initially as an **untrusted selector**, which is safe provided that:

- Its value only selects **a parser from an allowlist**, never granting permissions or trusting identity.
- That version's canonicalization **includes/binds the version value** per contract so altering it breaks the signature.
- After MAC verification passes, the **version policy** is further checked against the verified client/route/key.
- Unknown, duplicate, or malformed version values **are rejected**, with no fallback to a default.

For versionless legacy v1, routes accepting v1 must enforce deadlines, migrated-client allowlists, and only the security guarantees v1 actually delivers. The presence of legacy clients is never justification to relax API-wide authorization.

### 4.3. Version policy by route and security level

| Endpoint / consumer group | V1 | V2 | Decision |
| --- | --- | --- | --- |
| `GET /api/orders`, registered legacy client during migration | Temporarily accepted if v1 contract protects required data | Accepted | V1 retirement deadline |
| `POST /api/orders` requiring new signed tenant | Rejected unless v1 already binds tenant securely | Accepted | Never lower integrity requirements |
| Admin API introduced at v2 | Rejected | Accepted if authorized | Never enable legacy mode |
| Empty/unknown/duplicate version | Rejected unless explicit legacy route policy | Rejected if malformed | Fail closed |
| Invalid V2 signature where a V1 MAC might match | **No fallback** | Rejected | No downgrade |

Every policy change must be reviewed like a security change, with auditing, a rollback plan, and a deadline; never treat it as a harmless "compatibility flag".

## 5. Compatibility matrix: client × verifier × gateway × key policy

### 5.1. Component categories

- **C1:** Legacy SDK supporting HMAC-V1 only, sending no version header.
- **C2:** New SDK defaulting to HMAC-V2, capable of emitting v1 *only when explicitly configured safely and permitted by policy*.
- **S1:** Legacy verifier understanding HMAC-V1 only.
- **S2:** New verifier supporting v1/v2 via isolated parsers and per-route/client policies, with no ambiguous fallback.
- **G0:** Gateway preserving the exact canonical representation required by the backend.
- **G1:** Gateway rewriting path/Host/headers/body in ways that change signed bytes unless governed by a dedicated contract.
- **K1/K2:** Old or new key policy/revision during rotation.

### 5.2. Expected matrix for real requests

| Client | Server | Gateway | Expected outcome |
| --- | --- | --- | --- |
| C1 (v1) | S1 | G0 | PASS if key, freshness, nonce, and permissions are valid |
| C1 (v1) | S2 with legacy policy | G0 | PASS within v1 support window/scope |
| C1 (v1) | S2 post-v1 cutoff | G0 | REJECT per policy; never silently accept |
| C2 (v2) | S2 | G0 | PASS if v2 canonical bytes and policy are valid |
| C2 (v2) | S1 | G0 | Safe REJECT: server does not understand v2 |
| C2 (explicit v1, policy-permitted) | S1 | G0 | May PASS if SDK still constructs valid v1 and endpoint allows |
| C2 (v2) | S2 | G1 without contract support | REJECT or gateway error; never skip MAC check |
| C1 (v1) | S2 | G1 with trusted external-target contract | May PASS if v1 policy permits and target is properly bound |
| C2 (v2), new key ACTIVE | S2 new revision | G0 | PASS after checking all security invariants |
| C2 (v2), new key ACTIVE | S2 old revision | G0 | May REJECT due to key propagation; must monitor and fix rollout |
| C1/C2, REVOKED key | Any policy-compliant verifier | G0/G1 | REJECT regardless of cryptographic signature match |

Never write a contract stating "C2 × S1 must succeed" when S1 does not support v2. That is an **unsupported pair**; compatibility tests must assert it **is not accepted by mistake**, rather than forcing old servers to guess new protocols.

### 5.3. Pruning the 4-dimensional test matrix effectively

You do not need to test every mechanical cross-product of version × method × headers × gateway × key state. Build:

1. **Baselines/golden vectors** for every supported version.
2. **Client–server pairs** inside and outside the support matrix.
3. **Boundary cases** at cutoff dates, key rotation overlaps, timestamp windows, and nonce expiries.
4. **Gateway profiles** covering real HTTP/1.1, HTTP/2, and rewrites.
5. **Security regressions**: version mismatches, downgrades, unsigned security headers, double nonce reservations, and authorization bypasses.

Each case must explicitly state the **supported combination, rationale, and expected outcome**, rather than merely "401 means pass".

## 6. Golden vectors: a shared oracle across every client and verifier

### 6.1. Why not simply let the SDK sign and the server verify?

If both client and server depend on the same buggy canonicalizer library, "client signs and server verifies" tests still turn green. With **golden vectors** holding **independently computed and cross-checked** expected bytes and signatures, accidental changes in query sorting, encoding, or signed headers are caught immediately.

A sound fixture records at minimum:

| Group | Fields |
| --- | --- |
| Case identity | `id`, `description`, `contract_version` |
| Key | Test-only secret bytes + key ID, never a production secret |
| HTTP input | Method, raw target, signed header occurrences/values, raw body bytes |
| Canonical oracle | Expected canonical bytes (Base64/hex) and length |
| MAC oracle | Fixed, reviewed expected HMAC-SHA256 hex/Base64 |
| Security policy | Frozen clock, nonce state, key lifecycle, permitted protocol versions |
| Outcome | Expected accept/reject, internal reason, and HTTP status if applicable |

### 6.2. Illustrative fixture manifest example

```yaml
id: compatibility-v2-post-orders-001
contractVersion: v2
algorithm: HmacSHA256
testSecret:
  encoding: utf8
  value: test-only-not-for-production
request:
  method: POST
  rawTarget: /api/orders?include=items&tenant=t1
  headers:
    Content-Type: application/json
    X-Hmac-Version: v2
    X-Hmac-Key-Id: orders-test-key
    X-Hmac-Timestamp: '2026-11-28T00:00:00Z'
    X-Hmac-Nonce: nonce-compat-001
    X-Tenant-Id: t1
  bodyUtf8: '{"orderId":"O-1","amount":100}'
canonical:
  encoding: base64
  expectedBytes: "<BASE64_OF_REVIEWED_CANONICAL_BYTES>"
signature:
  encoding: hex-lower
  expected: "<REVIEWED_HMAC_HEX>"
expectation:
  supportedByVerifier: v2
  authentication: accept_if_fresh_and_nonce_unused
```

**Strings in `<...>` are placeholders**, not runnable fixtures. To turn this into a real test, replace them with independently computed canonical bytes and MACs, then **lock the expected values in source/test resources**; never auto-generate expectations from the signer's current output. For binary bodies, use `bodyBase64`/raw bytes rather than JSON/YAML strings that can alter newlines or Unicode.

### 6.3. Reference test in JUnit 5

One way to express consumer/provider contracts in Java:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class HmacCompatibilityFixtureTest {

    @Test
    void v2CanonicalBytesMatchGoldenFixture() {
        // fixture is versioned data, independently reviewed.
        HmacContractFixture fixture = fixtures.load(
            "compatibility-v2-post-orders-001"
        );

        byte[] actualCanonical = canonicalRequestBuilder
            .forVersion(fixture.contractVersion())
            .build(fixture.request());

        assertArrayEquals(
            fixture.expectedCanonicalBytes(),
            actualCanonical
        );
    }

    @Test
    void v2SignatureMatchesIndependentGoldenSignature() {
        HmacContractFixture fixture = fixtures.load(
            "compatibility-v2-post-orders-001"
        );
        byte[] actualCanonical = canonicalRequestBuilder
            .forVersion(fixture.contractVersion())
            .build(fixture.request());

        byte[] actualMac = signer.sign(
            fixture.testSecretBytes(), actualCanonical
        );
        assertEquals(
            fixture.expectedHmacHex(),
            HexFormat.of().formatHex(actualMac)
        );
    }
}
```

This is a **test structure pattern**, not built-in APIs: `fixtures`, `HmacContractFixture`, `canonicalRequestBuilder`, and `signer` are implemented by the project. The goal is an **independent oracle** decoupled from the code under test for both canonical bytes and signatures.

### 6.4. Every protocol change requires new test vectors

When migrating v1 → v2:

1. Retain v1 vectors to verify compatibility throughout the support window.
2. Add v2 vectors covering standard inputs, raw bodies, and newly signed fields.
3. Add **negative vectors**: altered version header with unchanged signature; altered tenant; v2 request sent to v1-only verifier.
4. Never rewrite v1 `expectedSignature` just to turn tests green after a code edit.
5. Once v1 retires, test the **rejection policy** on cutoff endpoints; you may keep v1 canonical unit tests for legacy migration checks if v1 code remains in libraries.

Golden vectors benefit Java, Go, JavaScript, and other SDKs by enforcing byte parity. Protect fixtures from "drift" caused by YAML formatters, Unicode normalization, UTF-8 BOMs, CRLF/LF conversions, or JSON re-serialization.

## 7. Compatibility tests for signed headers, URIs, and bodies

### 7.1. Header names and values

HTTP field names are **case-insensitive**. V1/v2 should publish lowercase canonical names. However, header **values** are not automatically case-insensitive and must never be arbitrarily trimmed or whitespace-collapsed unless specified by contract.

| Change | When is it compatible? | When must it reject? |
| --- | --- | --- |
| `X-Hmac-Nonce` → `x-hmac-nonce` | When canonicalizer lowercases names per contract | If verifier accepts only rigid casing contrary to contract |
| Reordering header lines on the wire | When signed in fixed canonical order | If implementation signs in arbitrary parser order |
| Adding an observability header **outside the signed set** | If the header does not affect security decisions | If the new header alters tenant/permissions without being signed/verified separately |
| Adding a mandatory signed header in v2 | When v2 clients sign it and v2 servers verify it | Never let v1 silently skip it on endpoints needing that integrity |
| Duplicate `X-Hmac-Key-Id`/`X-Hmac-Version` | Must not be accepted as single-valued | Reject at edge and verifier per policy |
| `Content-Type` gains a charset parameter | Only if contract canonicalizes it consistently | Reject when signed value deviates from contract |

**Mandatory HMAC headers** must have explicit multiplicity and formatting rules. `getHeader(...)` or `HttpHeaders.getFirst(...)` cannot prove the original request lacked duplicates if a gateway already merged them. Test both **before and after the proxy**.

### 7.2. URI, query, and percent-encoding

Seemingly harmless changes can break signatures:

```text
/api/orders?a=1&b=2
/api/orders?b=2&a=1

/api/orders?name=red%20fox
/api/orders?name=red+fox

/api/orders/%2Fdetail
/api/orders//detail
```

Never assume these pairs are equivalent. If v1 signs raw queries while v2 sorts/re-encodes under versioned rules, that is a **breaking change** to signed bytes; test two separate canonical builders. For duplicate queries:

```text
?scope=read&scope=write
```

specify whether to retain both, how to sort them, or to reject. Never collapse a `MultiValueMap` into `Map<String,String>` and silently drop a value, creating discrepancies across client, gateway, and backend.

### 7.3. Raw body, compression, and JSON

When signing `SHA256(rawBodyBytes)`, these two bodies can yield different MACs:

```json
{"amount":100,"currency":"VND"}
```

```json
{"currency":"VND","amount":100}
```

A JSON parser considers them identical data, yet their raw bytes differ. Never swap body serializers in an SDK without contract/regression tests. A gateway decompressing, re-encoding JSON, or appending a newline can trigger mismatches. When migrating to a canonical JSON scheme, **explicitly version the rules** and test binary data, Unicode, decimal numbers, repeated fields, and large payloads.

If the verifier reads the body prior to the controller, verify **exact body replay** (bounded Servlet request wrapper or WebFlux `DataBuffer` decorator), and never let requests bypass HMAC when body buffering fails.

### 7.4. HTTP/1.1 and HTTP/2

HTTP/2 mandates lowercase wire names and uses pseudo-headers `:method`, `:path`, `:authority`; when a gateway translates to HTTP/1.1, `Host` and the request target may be reconstructed. Tests across both protocol versions must confirm:

- Identical **logical signed fields** canonicalize identically per contract.
- Host/authority is either signed or verified explicitly via trusted gateway metadata.
- Hop-by-hop headers (`Connection`, `Transfer-Encoding`) are never signed as end-to-end fields.
- Content-length/body-framing ambiguities never slip through during proxy protocol translation.

**"Proxy preserves headers" does not mean preserving every wire byte.** What must be preserved are the exact values/representations demanded by the HMAC contract and their trust boundaries.

## 8. Implementing a safe version dispatcher in a Java verifier

A dispatcher must use an **allowlist and per-route policy**, not a loop trying every version.

### 8.1. Separating parsing, verification, and authorization

```java
import java.util.Map;
import java.util.Set;
import org.springframework.security.authentication.BadCredentialsException;

enum HmacProtocolVersion {
    V1, V2
}

interface VersionedCanonicalizer {
    byte[] canonicalize(VerifiedRequestBytes request);
}

record VerifiedRequestBytes(
    String method,
    String rawTarget,
    Map<String, String> signedHeaders,
    byte[] rawBody
) {}

final class HmacVersionSelector {

    HmacProtocolVersion select(
        String versionHeader,
        boolean versionHeaderPresent,
        boolean legacyRouteAllowed
    ) {
        // Caller must validate duplicate headers and format before reaching here.
        if (!versionHeaderPresent) {
            if (!legacyRouteAllowed) {
                throw new BadCredentialsException(
                    "HMAC protocol version required"
                );
            }
            return HmacProtocolVersion.V1;
        }
        if ("v2".equals(versionHeader)) {
            return HmacProtocolVersion.V2;
        }
        // No fallback when version is invalid, out-of-context, or unknown.
        throw new BadCredentialsException(
            "Unsupported HMAC protocol version"
        );
    }
}
```

`VerifiedRequestBytes` is merely a DTO holding parsed bytes/fields; **it does not mean the request has been authenticated**. In production code, name it `ParsedRequest` or `RequestToVerify` to avoid confusion; this lesson keeps the name only to illustrate canonicalizer inputs without granting `Authentication`.

### 8.2. Verifier invocation order

```java
// Business pseudocode: method names are application-defined.
Version version = versionSelector.selectVersion(request, routePolicy);

Canonicalizer canonicalizer = canonicalizers.get(version);
if (canonicalizer == null) {
    throw new BadCredentialsException("Unsupported HMAC version");
}

KeyMetadata key = keyRegistry.resolve(request.keyId());
routePolicy.requireAllowedVersion(key.clientRef(), version);
keyPolicy.requireActiveAndInScope(key, request);

byte[] canonical = canonicalizer.build(request);
byte[] expected = hmacSha256(key.secretMaterial(), canonical);
byte[] supplied = signatureDecoder.decodeStrictly(request.signature());

if (!MessageDigest.isEqual(expected, supplied)) {
    throw new BadCredentialsException("Invalid HMAC credentials");
}

freshnessPolicy.validateSignedTimestamp(request.timestamp());
nonceStore.reserveAtomicallyOrReject(key.clientRef(), request.nonce());

Authentication authenticated =
    principalFactory.createFromTrustedRegistry(key);
// Afterward SecurityFilterChain/AuthorizationFilter enforces authorities.
```

This pseudocode expresses **ordering and invariants**, not a complete implementation. Validate signature length, encoding, duplicate headers, body size, timestamp/nonce scope, key rotation/revocation, error handling, and cache freshness. Using `MessageDigest.isEqual` compares MAC bytes without custom short-circuit loops; it does not by itself make the entire pipeline constant-time.

Selecting the protocol version before knowing the client identity is **strictly parser selection**. It never proves the client is authorized to use that version; authorization of the version must bind to **trusted key metadata and policy**.

### 8.3. Why avoid one canonicalizer with nested `if` branches?

A single function filled with `if (v1) ... else if (v2)` branches works initially yet easily introduces unintended edits to old behavior while evolving v2. In practice:

- Freeze the v1 contract in golden vectors/tests.
- Implement v2 separately with explicitly documented rules.
- Dispatch strictly by version without falling back to v1.
- Review protocol edits with the same rigor as security-sensitive code.

## 9. Spring MVC and WebFlux contract tests

### 9.1. Provider tests with MockMvc

In Spring MVC, contract tests must run through the real **`SecurityFilterChain` and verifier**, or a test harness preserving the exact canonical builder, key policy, and replay guard. Never test only controllers with `@WithMockUser` since that establishes an `Authentication` without verifying HMAC.

Illustrative test skeleton, using test-project helpers:

```java
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;

class HmacProviderCompatibilityTest {

    @Test
    void supportedLegacyV1RemainsAcceptedWithinMigrationWindow()
        throws Exception {
        SignedContractFixture legacy = fixtures.load("v1-legacy-order");

        // Clock, nonce store, and key registry are all injected from fixtures.
        mockMvc.perform(legacy.toMockMvcRequest())
            .andExpect(status().isCreated());
    }

    @Test
    void v2WrongSignatureMustNotFallBackToV1() throws Exception {
        SignedContractFixture downgraded =
            fixtures.load("v2-invalid-signature");

        mockMvc.perform(downgraded.toMockMvcRequest())
            .andExpect(status().isUnauthorized());
    }

    @Test
    void legacyRequestRejectedAfterCutoff() throws Exception {
        migrationClock.setAt("2026-12-01T00:00:01Z");

        SignedContractFixture legacy =
            fixtures.load("v1-legacy-order-fresh-at-cutoff");

        mockMvc.perform(legacy.toMockMvcRequest())
            .andExpect(status().isUnauthorized());
    }
}
```

This is **illustrative code in a test class** and will not compile/run without implementing `fixtures`, `SignedContractFixture`, `migrationClock`, registry, dummy endpoint, and test nonce store. Never reuse an already-expired timestamp/signature in cutoff tests and conclude version policy worked: sign a **fresh fixture valid for freshness** that is no longer permitted by version policy.

### 9.2. Avoid conflating 401 and 403

| Scenario | Authentication | Authorization | Typical expected HTTP |
| --- | --- | --- | --- |
| Unsupported version, signature mismatch, revoked key | FAIL | Does not proceed | **401** per HMAC contract |
| Valid HMAC/version/key/freshness/nonce, missing authority | PASS | DENY | **403** |
| Malformed/duplicate headers or oversized request | Incomplete | Does not proceed | **400** or 401 per parser policy |
| Key registry/nonce store outage | Cannot prove validity | Does not proceed | **503/5xx**, fail closed |
| WAF/gateway blocks request prior to backend | Verifier does not run | — | Gateway status, possibly 403 |

Asserting `status().isUnauthorized()` alone does not distinguish a forbidden version from an expired timestamp. Tests should also verify **server-generated internal reason codes** or redacted spies/test hooks to confirm the exact branch executed without exposing registry/key/expected MAC details in API responses.

### 9.3. WebFlux: subscriptions and body replay

In Spring WebFlux, the verifier runs inside `SecurityWebFilterChain` via `AuthenticationWebFilter` or a custom `WebFilter`, storing principals in `ReactiveSecurityContextHolder`. Use `WebTestClient` to send HTTP fixtures:

- Allowed legacy v1 and new v2 both yield an `Authentication` with exact authorities.
- Invalid v2 signatures never fall back to v1 and never invoke downstream handlers.
- Gateway edits to path/content-type/body reject when signed bytes mismatch.
- Bodies are bounded and replayed faithfully to handlers after verifier reading.
- Nonces are reserved **once** per pipeline execution, even with retries/cancellations; never manually call `subscribe()` to probe multiple versions.

If parser/HMAC work is CPU-heavy or secret lookups use a blocking SDK, measure latency and assign appropriate schedulers; never call `block()` on the Netty event loop.

## 10. Consumer-driven contract tests and the gateway's role

### 10.1. Consumer contracts go beyond status/body

With multiple SDKs, consumer-driven contracts may specify:

```text
Consumer Java SDK v1:
  produces protocol=v1, raw query preserved, lowercase canonical headers
  expects provider S2 to support until cutoff
Consumer Go SDK v2:
  produces protocol=v2, signed version + tenant, sorted canonical query
  expects provider S2 to accept v2
Consumer JavaScript SDK v2:
  uses UTF-8 raw body bytes and explicit query encoder
  expects same golden MAC as Go/Java v2
```

CDC tools such as Pact help verify HTTP interactions, header presence, response schemas, and provider behavior, yet **do not replace byte-level golden HMAC vectors**. To verify signatures, use test plugins/custom matchers/test harnesses backed by independent byte oracles and key fixtures.

### 10.2. Gateway contracts must stay separate

When requests traverse NGINX/Ingress/API Gateway, verify:

1. `X-Hmac-Version`, `X-Hmac-Key-Id`, `X-Hmac-Timestamp`, `X-Hmac-Nonce`, `X-Hmac-Signature`, and signed business headers are forwarded per contract.
2. Duplicate/malformed security headers are rejected rather than one hop picking the first value and another picking the last.
3. HTTP/1.1 ↔ HTTP/2 preserves canonical field names/values.
4. Public URIs signed before/after rewrites follow a consistent mechanism; backends never trust client-supplied `X-Forwarded-*`.
5. Body digests are computed over the exact bytes the verifier inspects; no uncontracted compression/decompression/re-serialization.
6. Verifier 401/403/5xx responses are never turned into 200 by the gateway or enriched with error details leaking secrets.

If the gateway **verifies HMAC** and forwards an internal identity, also test the gateway → backend security channel, stripping Internet-client `X-Verified-Client` headers, authenticating gateway identity, and enforcing authorization policies. Never trust an asserted principal simply because clients can send a matching header.

## 11. Key rotation and anti-replay during multi-version support

### 11.1. Two independent migration axes

| Axis | Transition | Common pitfalls |
| --- | --- | --- |
| Protocol | V1 → V2 | New canonical request, new signed headers, downgrades |
| Shared-secret key | K1 → K2 | Key ID mapping, secret propagation, overlap, revocation |

A **V1 + K2** request can be valid if policy intentionally permits it; a **V2 + K1** request can also be valid during key overlap. Never assume "new key implies new protocol" unless policy explicitly binds them and tests enforce it.

### 11.2. Version × key-state test matrix

| Version | Key state | Expected |
| --- | --- | --- |
| V1 within legacy window | K1 ACTIVE or valid RETIRING | May authenticate if all other checks pass |
| V2 supported | K2 ACTIVE | May authenticate |
| V1 past cutoff | Any key | Rejected by version policy; cannot bypass using new key |
| V2 | K2 STAGED | Rejected, not yet active |
| V2 | K1 REVOKED | Rejected even if MAC matches |
| V1/V2 | Key lookup timeout | Fail closed; never fall back to out-of-policy stale cached keys |
| V1/V2 | Key ACTIVE, yet scope excludes endpoint/tenant | Rejected per authentication/authorization contract |

### 11.3. Replay protection must not reset during version upgrades

While V1 and V2 coexist, timestamps and nonces must still:

- Be included in **signed content** in each version.
- Have freshness bounds and an **atomic nonce reservation** in a store consistent across instances.
- Be scoped per verified client/key family per policy; if the same client sends both V1 and V2, never accidentally split into two independent nonce namespaces allowing unintended nonce reuse.
- Never be cleared or treated as "fresh" simply because a client changed key ID or canonical version.

Data-mutating systems also need **idempotency keys and business deduplication**: a client can send two validly signed fresh requests with distinct nonces for the same business operation. Anti-replay does not replace business exactly-once semantics.

### 11.4. Observing rotation and rollout

Track:

- Authentication success/failure rates by **bounded protocol version enum**.
- Errors: `UNSUPPORTED_VERSION`, `SIGNATURE_INVALID`, `KEY_NOT_ACCEPTED`, `TIMESTAMP_OUT_OF_WINDOW`, `NONCE_REPLAY`.
- Active key policy revision across verifiers/gateways; count of nodes caching stale revisions.
- 403 authorization denials after HMAC succeeds; avoid conflating with signature failures.

Never put raw key IDs, nonces, full URIs, signatures, or client-supplied tenants in Prometheus labels. Key rotation audits may store **opaque key references** in access-controlled storage; metrics should use only bounded version/route/region labels.

## 12. Zero-downtime deployment: expand → migrate → contract

### 12.1. Expand phase: server safely understands both versions

1. Specify the V2 format, security invariants, and golden vectors before coding.
2. Deploy verifier S2 with separate v1/v2 parsers and **zero fallback on invalid signatures**.
3. Roll S2 out across regions/nodes ahead of v2 clients. Meanwhile, v1 clients continue using the v1 contract on permitted routes.
4. Exercise v2 in gateway tests and real traffic with HTTP/1.1, HTTP/2, and URI rewrites to confirm signed bytes.
5. Verify shared nonce stores, key registries, and policies across all nodes.

Do not enable v1 on brand-new endpoints requiring v2 only; backward compatibility must be scoped to **specific routes/scopes and migration deadlines**, never applied globally.

### 12.2. Migrate phase: upgrading consumers

1. Update client SDKs to build V2 canonical bytes and signatures matching fixtures.
2. Canary across permitted client cohorts; monitor 401/403 rates, HMAC latency, nonce replays, and key-state rejections.
3. If clients require v1 during transition, configure explicit policy with a deadline. Never let SDKs auto-downgrade upon receiving 401 or 403.
4. Expand rollout once gateways and backend nodes all support V2 and the new key policy revision.
5. Support troubleshooting with internal reason codes and trusted request IDs; never log raw MACs/secrets.

### 12.3. Contract phase: retiring legacy behavior

1. Announce cutoff dates and check consumer contracts still declaring V1.
2. At the deadline, reject V1 on retired routes/scopes; verify enforcement across **every** node/gateway.
3. Remove legacy acceptance branches safely; keep regression tests proving unsupported V1 **is not accepted**.
4. Retire old keys under the separate key lifecycle policy; never confuse `protocol cutoff` with `key revocation`.
5. Audit version policy changes and monitor post-rollout.

### 12.4. Rollback never means lowering security

If deploying S2 or SDK V2 hits an issue, code rollback may be needed, yet:

- Never roll back to S1 if V2 clients and new endpoints rely on signed tenant/headers that S1 does not protect.
- Never re-enable banned V1 protocols or REVOKED keys just to lower 401 counts.
- If rolling back risks losing integrity over a field, prefer **failing closed**/controlled feature degradation over accepting unprotected requests.
- Every acceptance-policy change requires approval/auditing and a bounded support window.

## 13. Negative compatibility tests: must reject accurately

A secure compatibility suite needs more **negative assertions** than old/new happy paths.

| Test case | Threat to block | Expected |
| --- | --- | --- |
| Invalid V2 signature where a V1 signature might match another representation | Downgrade fallback | Reject; never retry V1 |
| `X-Hmac-Version` altered, MAC preserved | Version tampering | Reject |
| Missing version on V2-only endpoint | Implicit legacy default | Reject |
| Unknown/duplicate/off-contract mixed-case version | Version confusion | Reject |
| V1 request on endpoint requiring signed tenant | Unsigned security-sensitive field | Reject |
| Signed tenant altered while signature preserved | Tenant tampering | Reject |
| Wrong signed `Content-Type`/body digest | Integrity mismatch | Reject |
| V2 query sorted in raw V1 order | Canonicalization mismatch | Reject or match exact v2 contract expectation |
| Duplicate HMAC headers with differing values | Request desynchronization | Reject |
| New client sends V2 to S1 | Unsupported protocol | Fail safely; never accidentally accept |
| REVOKED key whose secret remains cached | Stale key acceptance | Reject |
| New STAGED V2 key | Premature activation | Reject |
| Nonce used via V1 re-signed under V2 by same client | Replay scope fragmentation | Reject if scoped per client |
| Nonce store timeout | Replay fail-open | Fail closed; 5xx policy |
| Valid HMAC lacking resource authority | Authentication/authorization confusion | 403 |
| Gateway alters signed path/body without rewrite contract | Proxy mismatch | Reject before creating Authentication |
| Client sends forged `X-Verified-Client` | Gateway identity spoofing | Untrusted; never bypasses auth |

For every negative case, verify at minimum: HTTP status, internal reason code, **no `Authentication` created**, and business controllers do not run or produce side effects. Never treat every 401 as "rejected the wrong version" if the actual failure was an expired timestamp because the test fixture failed to freeze the clock.

## 14. CI/CD: contract verification to prevent breaking consumers

### 14.1. Pipeline stages

```mermaid
flowchart TD
    A["Pull request modifying SDK / verifier / gateway"] --> B["Static schema + golden vectors"]
    B --> C{"Byte-level canonical + HMAC KAT pass?"}
    C -- "No" --> X["Block merge"]
    C -- "Yes" --> D["Consumer-provider compatibility matrix"]
    D --> E{"Supported accepted, unsupported rejected?"}
    E -- "No" --> X
    E -- "Yes" --> F["Security filter integration MVC/WebFlux"]
    F --> G["Gateway HTTP/1.1 / HTTP/2 / rewrite tests"]
    G --> H["Rotation/replay/concurrency tests"]
    H --> I{"Required gates pass?"}
    I -- "No" --> X
    I -- "Yes" --> J["Canary + telemetry + rollout"]
```

You do not have to run full multi-region/distributed chaos tests on every small PR. A practical CI plan:

| Stage | When run | Gate |
| --- | --- | --- |
| Canonical/HMAC golden vectors | Every PR touching signer/verifier | Mandatory |
| In-memory V1/V2 support matrix | Every security PR | Mandatory |
| `MockMvc`/`WebTestClient` filter tests | Every PR affecting Spring Security | Mandatory |
| Gateway integration with HTTP/1.1/HTTP/2 | Before merging to release branch or nightly + pre-release | Mandatory for proxy/version changes |
| Distributed nonce/key rotation tests | Pre-release and when changing replay store/key policy | Mandatory for related changes |
| Canary metrics/audit | Per-environment deployment | Monitored prior to widening rollout |

### 14.2. Baseline test artifacts and review

Store fixture/version manifests with:

- Case ID and support scope.
- Independently reviewed expected canonical bytes and signatures.
- Min/max client/provider versions per policy.
- Frozen time and nonce store isolation.
- Key lifecycle state/revision/overlap.
- Expected status and internal reason.
- Gateway profile and transformation contract.

Review every change to golden fixtures like an API security contract change. CI **must never auto-update expected values to match actuals** "to keep tests green". If the protocol genuinely changes, add a new version, migration plan, and negative tests for older versions.

### 14.3. Catching regressions during rollout

Useful metrics:

```text
hmac_authn_attempts_total{protocol_version,outcome,reason}
hmac_signature_invalid_total{protocol_version,route_id}
hmac_unsupported_version_total{route_id}
hmac_nonce_replay_total{protocol_version}
hmac_key_policy_revision_applied{region,component}
hmac_authz_denied_total{policy_id,route_id}
```

These are **example names**, not default metrics. Labels take only server-defined finite values; never attach key IDs, raw nonces, signatures, full paths/queries, request IDs, or raw client identities as metric labels. If one region shows a 401 spike post-deploy, cross-check gateway, canonical version, and key policy revision before blaming HMAC crypto.

## 15. Real-world bugs commonly overlooked

### 15.1. "Provider is always backward compatible because it accepts both v1 and v2"

False if v1 omits a header now used for tenant, permission, or routing decisions. Accepting v1 is **valid only insofar as v1 still satisfies security invariants**, or an independent trust mechanism protects the new field.

### 15.2. "If v2 client receives 401, retry automatically with v1"

False: 401 can stem from bad signature/key/timestamp/nonce. Auto-downgrading lets attackers steer protocol versions via failure injection. Select versions from verified capabilities/policy or explicit configuration, never via "retry until accepted".

### 15.3. "V1 and V2 share keys so signatures are compatible too"

False: MAC depends on **canonical message bytes**. Sharing a secret does not make two canonical versions produce identical signatures. Key rotation and protocol evolution must be tested independently.

### 15.4. "Status 200 is enough to prove compatibility"

False: an endpoint might return 200 because it is `permitAll` or its security filter was bypassed. Assert principals/authorities resolved from the registry **after signature validation**, timestamp/nonce verification, and absence of bypass paths.

### 15.5. "Testing HTTP requests with MockMvc covers the gateway"

False: `MockMvc` does not reproduce HTTP/2 pseudo-headers, TLS termination, ingress rewrites, duplicate merging, or byte-for-byte raw transport. Test against a real proxy in integration suites whenever that boundary belongs to the contract.

### 15.6. "Adding an optional header in V2 needs no version bump"

Not always true. If the new header influences security decisions or content integrity, a v1 verifier **that does not bind that header into the MAC** can open bypasses. Non-security observability headers can be added safely, whereas fields governing tenant/resource/permissions usually require a versioned contract or independent protection.

### 15.7. "Giving each version its own nonce store is simpler"

Dangerous when the same client can sign the same nonce across two versions during overlap: an already-processed request could gain an unintended second nonce window. Scope **nonces** by verified client/key family and share stores whenever policy requires.

### 15.8. "On key lookup error, fall back to the old secret"

False: a registry outage is not an invalid credential. Never use revoked keys from out-of-policy stale caches; never accept unauthenticated requests merely to preserve availability.

## 16. Checklist for applying HMAC compatibility testing

1. **Freeze each version's contract:** algorithm, key/version, method, raw target/query, signed header set/order/encoding, raw body digest, timestamp/nonce, and error semantics.
2. **Classify changes:** backward compatible, conditionally forward compatible, or breaking change; establish a deadline-backed support matrix.
3. **Protect version negotiation:** sign version in newer revisions, allowlist selectors, enforce route/client policy, reject unknown/duplicate versions, and never fall back on MAC mismatch.
4. **Maintain independent oracles:** fixed golden canonical bytes and expected MACs tested across Java/Go/JS SDKs where present.
5. **Test both accepted and rejected pairs:** old client–new server, new client–old server, post-cutoff legacy, and downgrade attacks.
6. **Test signed headers/body/query:** header name casing, duplicates, whitespace, `Content-Type`, Unicode, percent-encoding, and raw bodies.
7. **Run gateway contract tests:** HTTP/1.1/HTTP/2, TLS termination, path rewrites, forwarding trust, buffering, and body transforms.
8. **Separate key rotation from protocol migration:** ACTIVE/RETIRING/REVOKED, registry revisions, zero arbitrary fallbacks.
9. **Preserve replay invariants:** signed timestamp and nonce, atomic nonce reservation, shared cross-version scope, and business idempotency.
10. **Verify authentication/authorization:** invalid HMAC/version → typically 401; valid HMAC lacking permission → 403; backing store outage → fail closed.
11. **Integrate CI and canary gates:** fixture reviews, supported-pair gates, distributed replay/key tests, and dashboards with non-sensitive labels.
12. **Controlled rollbacks:** never lower integrity bars, and never re-accept banned versions/keys merely due to deployment errors.

**Key takeaway:** Compatibility testing in HMAC authentication is not about checking whether "old clients still get 200". It is proof that **every supported version pair signs and verifies the exact same canonical bytes**, while unsupported or security-weakening pairs are **intentionally rejected**. A sound strategy combines golden vectors, downgrade-resistant version policies, proxy/gateway contracts, key rotation, anti-replay, and authorization to upgrade safely without creating authentication gaps.
