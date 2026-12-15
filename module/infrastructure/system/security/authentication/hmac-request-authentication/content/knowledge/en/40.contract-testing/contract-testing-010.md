# Contract regression: regression testing the HMAC authentication contract

## 1. Why does an HMAC system need contract regression testing?

In the **Contract testing** chapter, the **Contract regression** lesson focuses on **proving that an engineering change does not break the published contract between the HTTP request-signing client and the HMAC-verifying server**. Regressions can happen even when the HMAC-SHA256 algorithm never changes: a single refactor to URI normalization, a change in JSON serialization, an HTTP library upgrade, or a gateway path rewrite is enough to make the two sides construct different canonical requests.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The system uses a **shared secret** to authenticate HTTP requests via signatures over a **canonical request** comprising method, URI, headers, and/or body per contract. Beyond HMAC comparison, the verifier checks **timestamp/nonce anti-replay**, performs **key rotation**, traverses **proxies/gateways**, and establishes a principal for **authorization separate from authentication**.

**Contract regression does not merely ask "do valid requests still return 200?".** It must simultaneously ensure:

- Requests **valid under the current version** still authenticate while keys and policies remain active.
- Requests **previously rejected** for invalid signatures, replay, invalid timestamps, revoked keys, or missing permissions **do not unexpectedly start getting accepted**.
- **Signed bytes** continue to be interpreted identically across client versions, gateways, Spring Security, HTTP frameworks, and backends.
- When intentionally changing the protocol, all parties transition to a **new contract version** with a compatibility window and clear rollback path.
- Never optimize latency, fix 401 errors, or increase compatibility by disabling MAC checks, dropping the body from signed fields, or letting requests through when the replay store fails.

After this lesson, learners will be able to design a **regression suite with frozen baselines**, build independent golden vectors, test negative cases, run tests across Spring MVC/WebFlux and gateways, evaluate multi-node key rotation, establish CI merge gates, and interpret failures without confusing **breaking changes**, **regressions**, and **intentional policy changes**.

## 2. How do contract, compatibility, and regression differ?

A **signature contract** specifies what the client must send and how the server must verify it. **Contract regression testing** re-verifies those commitments after any change that could affect the request path. Beyond MAC values, regression testing validates authentication behavior and cross-version interoperability.

| Concept | Meaning | Example |
| --- | --- | --- |
| Contract | Published, versioned rules between signer and verifier. | `HMAC-V1` signs method, raw URI/query, signed headers, body SHA-256, timestamp, and nonce. |
| Golden vector | A fixed input/output pair independently verified. | Expected canonical bytes and HMAC tag for a specific UTF-8 payload. |
| Backward compatibility | New server continues accepting valid requests from older clients within supported version bounds. | V1 client with active key still signs successfully after a Spring Boot upgrade. |
| Negative compatibility | Requests that were forbidden remain forbidden. | A request with a body altered after signing must still return 401 rather than "self-healing" canonicalization. |
| Regression | New behavior that **unintentionally** diverges from the contract/baseline. | Refactor drops LF between two lines; new server rejects every valid V1 client. |
| Intentional breaking change | A designed and versioned contract change. | V2 mandates signing `Host` as well; V1 stays supported only during migration. |
| Policy change | Changing acceptance rules without necessarily changing the signing algorithm. | Tightening the timestamp window, changing nonce TTL, or revoking a key. |
| Implementation change | Changing code/framework **without** changing the contract. | Migrating from MVC to WebFlux while canonical bytes and outcomes remain identical. |

A test that "still returns 200" **does not prove compatibility** if both test client and backend invoke the same buggy canonicalizer. A test where "all V1 requests return 401" may represent an **intentional policy change** after V1 reached end-of-support. Therefore, tests must bind to **declared supported contract versions and lifecycles**, never blindly freezing every historical behavior.

### Regressions must verify both allowed and forbidden behavior

Suppose someone edits one line of code to fix a mismatch when a proxy rewrites paths. If after that change the system accepts valid requests yet **no longer signs the path**, happy-path tests stay green. A mutation test ("sign path A, send path B") must turn red, because the HTTP target has lost protection.

A strong regression suite is built from **security invariants** and **actual outcomes**, not just an arbitrary collection of status codes.

## 3. Which boundaries must be locked into a contract?

An HMAC request traverses multiple layers:

```mermaid
flowchart LR
    C["Client SDK / signer"]
    G["TLS gateway / ingress"]
    F["Spring Security HMAC verifier"]
    K["Credential + key state"]
    R["Shared replay store"]
    A["Authorization"]
    H["Business handler"]

    C -->|"HTTP bytes + HMAC"| G
    G -->|"forward/rewrite"| F
    F --> K
    F --> R
    F --> A
    A --> H
```

The regression suite must distinguish each layer:

| Contract layer | Must remain stable | What can cause a regression |
| --- | --- | --- |
| Client wire format | Header names, timestamp/nonce format, signature encoding, signed content. | Changing HTTP client/serializer, auto-appending charset, URL-safe Base64. |
| Canonicalization | Field ordering, newlines, URI encoding, raw body bytes, header rules. | Refactoring `StringBuilder`, query parser, JSON mapper, URL normalization. |
| Credential selection | Client ID/key ID scoped to right tenant, key state, algorithm. | Stale key cache, broken key rotation mapping, cross-tenant fallback. |
| HMAC verification | HMAC over exact canonical bytes, tag and length checks. | Swapping JCA provider, loose tag decoding, unsafe comparison. |
| Freshness/replay | Signed timestamp, clock window, atomic nonces, TTL/shared store. | Clock policy drift, local cache, wrong TTL, fail-open on Redis timeout. |
| Security integration | Create `Authentication` only post-verify; authorization separate. | Filter ordering, reactive context, tests using `mockUser` hiding verification path. |
| Gateway/proxy | Public path/authority and signed headers preserved or verified pre-rewrite. | TLS termination, prefix stripping, query normalization, spoofed forwarded headers. |
| Error semantics | 401/403/413/429/503 per cause; zero business execution on auth failure. | Catching wrong exception, handler falling back to 200, conflating authn with authz. |
| Observability | Metrics/logs reflect accurate reasons without leaking secrets. | Enabling debug request dumps, lumping all errors into `signature_invalid`. |

**Test ownership:** canonicalizer unit tests verify bytes; integration tests verify the security chain; HTTP end-to-end tests verify proxies; concurrency tests verify replay; multi-version deployment tests verify compatibility. No single testing tier replaces all the others.

## 4. Baselines must be specified, not snapshotted from current code

A common process mistake occurs when a test fails and the author updates the expected file with the production implementation's new output to "fix the snapshot". If that new output holds an unreviewed divergence, the regression suite loses its ability to detect regressions.

For HMAC, the **source of truth** must be:

1. **A versioned signature contract specification**, stating signed fields and HTTP semantics.
2. **Immutable golden vectors** with inputs and expected canonical bytes/tags generated or verified by an **independent** implementation.
3. **An accept/reject outcome table**, including 401/403, freshness/replay, and key lifecycle.
4. **A compatibility matrix** stating which client/gateway/backend versions must still work.
5. **A threat model and changelog** explaining why specific fields are signed, why the timestamp window exists, and which paths must be blocked.

Never capture production responses automatically as a security baseline. Production might already be **accepting invalidly**; regression tests should guard the **contract and invariants**, not enshrine old bugs as the standard.

### An auditable baseline example

```yaml
contractVersion: HMAC-V1
scenarioId: order-post-v1-001
clockUtc: "2026-11-28T03:00:01Z"
request:
  method: POST
  publicTarget: /api/v1/orders?source=partner
  publicAuthority: api.example.test
  contentType: application/json
  clientId: partner-a
  keyId: key-a-2026-11
  timestamp: "2026-11-28T03:00:00Z"
  nonce: "8f247364-7d4b-479e-8c36-b640f1ad39a0"
  bodyUtf8: '{"sku":"P100","quantity":2}'
key:
  format: utf8
  value: "TEST_ONLY_SHARED_SECRET_DO_NOT_USE_IN_PROD"
expected:
  canonicalHex: "<REVIEWED_HEX_BYTES>"
  bodySha256Hex: "<REVIEWED_SHA256_HEX>"
  signatureBase64: "<REVIEWED_HMAC_BASE64>"
  authentication: ACCEPTED
  authorization: ALLOWED
  httpStatus: 201
```

This is an **inline YAML example**, not a separate file to create. `<REVIEWED_...>` values are intentional placeholders; **never** commit a manifest containing placeholders and treat tests as passing. Before bringing the suite into CI, compute and review expected bytes/tags using an **independent** signer/reference, then freeze them. Test keys are synthetic data granting zero production privileges.

Golden vectors must also record **secret encoding**: the text `aabbcc` in UTF-8 **differs** from the 3 hex-decoded bytes `AA BB CC`. Never guess or alter key decoding across refactors. For bodies, use unambiguous byte representations (hex or base64) whenever non-printable bytes are possible.

## 5. Example of a canonical HMAC-V1 contract locked against regression

To keep this lesson self-contained, we use an illustrative contract; **do not** assume it is Spring Security's default standard.

### 5.1. Inputs and signed field scope

Suppose the demo API requires:

- HTTP method: ASCII uppercase `POST`.
- Public origin-form target: `/api/v1/orders?source=partner`, using **raw target** per contract without auto-sorting queries.
- Public authority identified by a trusted edge: `api.example.test`.
- `Content-Type`: exact `application/json`.
- `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce` mandatory, **single-valued**, and all signed.
- `X-Hmac-Version: HMAC-V1`, with the version appearing as the first canonical line.
- Body: exact HTTP entity byte array per contract before JSON parsing/serialization; body digest uses lowercase hex SHA-256.
- `X-Signature`: standard Base64 of the 32-byte HMAC-SHA256 tag; **never** sign the signature header itself.

Canonical text consists of **10 lines**, joined by LF `0x0A`, with no trailing LF:

```text
HMAC-V1
POST
/api/v1/orders?source=partner
authority:api.example.test
content-type:application/json
x-client-id:partner-a
x-key-id:key-a-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0
body-sha256:<64 lowercase hex characters>
```

Here one version line + one method line + one target line + seven remaining field lines = **10 lines**. When testing bytes, assert trailing LF absence, field order, and lowercase header names. Adding a trailing LF or replacing `%20` with `+` changes the tag.

Client computes:

```text
bodyHash     = SHA256(rawBodyBytes)
canonical    = UTF8(join10LinesWithLFWithoutTrailingLF(...))
expectedTag  = HMAC_SHA256(sharedSecretBytes, canonical)
X-Signature  = standardBase64(expectedTag)
```

The server must reconstruct the **exact canonical bytes** from the HTTP request after permitted steps and compare MACs. Never parse JSON and re-serialize it before computing the body hash, unless the contract specifies an independent canonical JSON standard.

### 5.2. Bytes that "look equivalent" yet are not

| Scenario | Two values | Regression invariant |
| --- | --- | --- |
| Query ordering | `?a=1&b=2` and `?b=2&a=1` | V1 raw-target does not auto-sort; different bytes yield different tags. |
| Space encoding | `q=a%20b` and `q=a+b` | Never auto-convert percent-encoding. |
| Percent escape | `%2F` and `%2f` | Never auto-normalize when the contract signs raw bytes. |
| Duplicate query | `?tag=a&tag=b` and `?tag=b` | Never collapse multi-values into a single `Map`, losing data. |
| JSON spacing | `{"a":1}` and `{ "a": 1 }` | Body SHA-256 differs when bytes differ. |
| JSON property order | `{"a":1,"b":2}` and `{"b":2,"a":1}` | Never treat as equivalent under a raw-body contract. |
| Content-Type | `application/json` and `application/json;charset=UTF-8` | Demo V1 mandates a single grammar; never auto-append parameters. |
| Duplicate headers | Two differing `X-Timestamp` headers | Reject ambiguity rather than taking first at gateway and last at backend. |
| Empty body | 0 bytes and `{}` text | Digests differ; validation may differ, yet MAC signs exact bytes. |
| Unicode | UTF-8 `é` and combining Unicode forms have different bytes | Never apply out-of-contract Unicode normalization. |

SHA-256 of a 0-byte body is a stable vector:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

This is the **empty-body digest**, not the HMAC tag of the POST orders example. Separating body-digest checks from canonical-serialization checks pinpoints failures faster.

## 6. Structuring a multi-tier contract regression suite

A well-run suite typically includes these verification stages:

```mermaid
flowchart TD
    A["PR / JDK-Spring-gateway-client change"] --> B["Static spec + baseline review"]
    B --> C["Golden byte vectors"]
    C --> D["Independent client/server interoperability"]
    D --> E["Negative and boundary tests"]
    E --> F["Spring Security full-chain integration"]
    F --> G["Gateway/proxy live HTTP contract"]
    G --> H["Multi-node replay and key rotation"]
    H --> I{"Contract compatible?"}
    I -->|No| X["Block merge/release; classify change"]
    I -->|Yes| J["Staged rollout + metric monitoring"]
```

| Tier | Expected speed | What it catches | What it cannot replace |
| --- | --- | --- | --- |
| Pure canonical vector test | Fast | Wrong canonical bytes, digest, tag, encoding, and newlines. | Filter order, proxies, replay stores. |
| Cross-language SDK test | Fast/medium | Serializer, Base64, URI parser differences across clients. | Real security chain, gateways. |
| Parser/mutation test | Fast | Ambiguous headers/queries, body mutation, untrusted headers. | Multi-verifier races, TLS proxies. |
| Spring MVC/WebFlux integration | Medium | HMAC filter/WebFilter, body replay, principal, 401/403. | Real gateway rewrites/TLS. |
| Multi-node nonce/key test | Medium/slow | Atomic replay, TTL, key cache/revocation, races. | External HTTP request-target compatibility. |
| HTTP gateway/contract test | Medium/slow | TLS termination, path/host rewrites, header forwarding, body transforms. | Every bug in pure cryptographic primitives. |
| Rolling upgrade compatibility | Slower | Serving V1/V2 clients and mixed old/new versions during staggered deploys. | Independent cryptographic safety tests. |

Every pull request does not need long stress/load runs. However, **core security contract cases** belong in the merge gate, while gateway, multi-node, or soak suites require mandatory runs prior to release and on changes to relevant layers. Execution schedules must be transparent; never mark a build "CI PASS" if mandatory tiers did not run.

## 7. Golden vectors and independent oracles

### 7.1. Why test clients must not pull expected outputs from the production verifier

Suppose both test client and production verifier call a shared `canonicalize()` method that bugs out by appending a trailing newline. The test computes expected bytes from the same code, the verifier repeats the same bug, requests succeed, and the suite turns **false green**. Meanwhile, third-party clients following the spec receive 401.

Therefore:

1. Document the byte spec independently of any single library.
2. Maintain an **independent reference signer** or an implementation in another language.
3. Produce reviewed input/output pairs as immutable test data.
4. In tests, compare actual output against **stored expected values**; never recompute expected values using the function under test.
5. Whenever expected values change, explicitly classify the change: bug fix restoring the old contract vs. versioned breaking change.

You can use standard HMAC known-answer vectors to test the **primitive** and golden contract vectors to test **message construction**. A passing HMAC-SHA256 primitive does not imply the canonical request is right.

### 7.2. Byte-level testing: ASCII, UTF-8, CRLF, LF

Golden fixtures should store:

- Raw request body bytes; for binary, represent as hex/base64 rather than ambiguous-encoding text.
- Raw request-target or designated canonical target (distinguishing wire target from URI parser output).
- Expected canonical bytes (hex) and expected HMAC tag (Base64/hex).
- Exact test-secret encoding details (UTF-8 bytes, hex bytes, or base64-decoded bytes).
- A fixed `Clock`, key state, and replay store fixture.
- Expected outcomes for the initial request and subsequent replay.

When JSON bodies contain Unicode, tests must never depend on the host machine's default charset. In Java use `StandardCharsets.UTF_8`. If the contract permits ASCII headers only, reject non-ASCII inside signed headers rather than letting locale defaults or HTTP decoders mangle them.

### 7.3. Java: comparing canonical bytes independently of implementation

The snippet below is illustrative. `FixtureRequest` and `productionCanonicalizer` belong to the test application, while `expected` is built **directly from the spec** and must match reviewed vectors.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class CanonicalRegressionTest {
    @Test
    void emptyBodyDigestDoesNotRegress() throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(new byte[0]);

        assertEquals(
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            HexFormat.of().formatHex(digest));
    }

    @Test
    void canonicalTextUsesExactLineDelimiters() {
        // Vector locked per demo HMAC-V1, empty body.
        String expected = String.join("\n",
            "HMAC-V1",
            "POST",
            "/api/v1/orders?source=partner",
            "authority:api.example.test",
            "content-type:application/json",
            "x-client-id:partner-a",
            "x-key-id:key-a-2026-11",
            "x-timestamp:2026-11-28T03:00:00Z",
            "x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0",
            "body-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );

        byte[] expectedBytes =
            expected.getBytes(StandardCharsets.UTF_8);

        byte[] actualBytes =
            productionCanonicalizer.canonicalize(
                fixtureRequestWithEmptyBody());

        assertArrayEquals(expectedBytes, actualBytes);
        assertEquals(10, expected.split("\n", -1).length);
        assertFalse(expected.endsWith("\n"));
    }
}
```

`productionCanonicalizer` and `fixtureRequestWithEmptyBody()` are **project-provided** APIs; this snippet will not compile without implementing them. Here `expected` verifies one specific canonical vector, yet the full suite still needs independent golden tags for real bodies and diverse input variations rather than checking length or prefixes alone.

### 7.4. Testing the HMAC primitive to localize bugs

The known HMAC-SHA256 vector with a 20-byte `0x0b` key and message `Hi There` produces the hex tag:

```text
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
```

Two lines are for display only; concatenate them into 64 hex characters. Java:

```java
@Test
void hmacSha256PrimitiveKnownAnswer() throws Exception {
    byte[] key = new byte[20];
    java.util.Arrays.fill(key, (byte) 0x0b);

    javax.crypto.Mac mac =
        javax.crypto.Mac.getInstance("HmacSHA256");
    mac.init(new javax.crypto.spec.SecretKeySpec(key, "HmacSHA256"));

    byte[] tag = mac.doFinal(
        "Hi There".getBytes(java.nio.charset.StandardCharsets.US_ASCII)
    );

    assertEquals(
        "b0344c61d8db38535ca8afceaf0bf12b" +
        "881dc200c9833da726e9376c2e32cff7",
        java.util.HexFormat.of().formatHex(tag));
}
```

If the primitive test PASSES while the golden contract tag FAILS, inspect body bytes, canonicalization, and secret encoding before blaming JCA/HMAC. If the primitive FAILS, suspect test inputs/provider/setup or algorithm selection.

## 8. Positive and negative regression test matrix

Starting from a valid baseline request with tag `T`, the following mutations must yield explicit outcomes. For negative tests, vary **one factor** at a time and check both **HTTP outcome and side effects**.

| ID | Change from baseline | Expectation | Regression caught |
| --- | --- | --- | --- |
| `P01` | V1 client signs validly, active key, fresh timestamp, fresh nonce, authorized | 2xx/201 and handler executes properly. | Sudden loss of V1 compatibility. |
| `P02` | Multi-byte UTF-8 body signed over actual transmitted bytes | MAC passes; handler receives intact payload. | Charset/serializer altered signed bytes. |
| `P03` | Empty body on endpoint genuinely permitting empty bodies | Standard digest, valid signature. | Null/empty confusion. |
| `N01` | Sign body A, send body B | 401; zero side effects. | Body digest dropped from contract. |
| `N02` | Sign method POST, send another method on a still-valid route | 401 if method is signed. | Verifier skipped method. |
| `N03` | Sign raw URI/query A, send raw URI/query B | 401; no out-of-contract normalization. | Silent query sorting/decoding. |
| `N04` | Alter signed `Content-Type`/signed header | 401 or grammar rejection per policy. | Header no longer protected. |
| `N05` | Alter client ID/key ID post-signing | Cannot impersonate new client/tenant. | Unbound credential lookup. |
| `N06` | Invalid Base64 signature, truncated tag, duplicate headers | Reject input; never bypass verifier. | Parser accepts ambiguous data. |
| `N07` | Expired timestamp **validly signed** | Auth failure, never enters handler. | Freshness check removed. |
| `N08` | Future timestamp beyond skew **validly signed** | Auth failure. | Unbounded future timestamps allowed. |
| `N09` | Valid MAC with already-reserved nonce | Replay blocked; side effects do not increment. | Nonce guard disabled. |
| `N10` | Two nodes verifying same nonce concurrently | At most one request passes guard. | Check-then-set race or local store. |
| `N11` | `REVOKED` key computes valid MAC under old secret | Auth failure. | Stale key cache or fail-open key state. |
| `N12` | Tenant B key used under tenant A client ID | Never grants principal A. | Cross-tenant lookup/mapping bug. |
| `N13` | Verify-only key inside permitted transition window | Accepted per policy; rejected post-expiry. | Rotation outage or overly long grace period. |
| `N14` | Valid MAC, lacking `orders:write` authority | 403; zero side effects. | Authentication conflated with authorization. |
| `N15` | Nonce store timeout/unavailable | Fail closed; never reaches handler; infra error. | Replay skipped during dependency failure. |
| `N16` | Proxy alters signed path/header/body without contract update | Fails verification or verifies pre-rewrite. | Gateway silently corrupts canonical input. |
| `N17` | Client injects `X-Authenticated-Client`/`X-Original-URI` | Never bypasses HMAC/trust boundary. | Trusting forged client headers. |
| `N18` | Unsupported version/algorithm or downgrade attempt | Rejected per allowlist; no arbitrary fallback. | Verifier silently downgrades to weaker scheme. |
| `N19` | Oversized body or excessive header/query length | 413/4xx per contract, no OOM. | Input-limit regression. |
| `N20` | Valid HMAC, malformed JSON body | Authentication passes; codec/validation returns 400. | All errors collapsed into invalid signature. |

**Avoiding false greens:** 404/405 on method/path mutations **does not prove the MAC caught the change**. Pick endpoints/routes where the request reaches the verifier, or assert internal metrics/traces proving the verifier ran and recorded the reason. Never assert simply "not 200".

### Error codes reflecting the exact layer

A policy may specify `401 Unauthorized` for missing/malformed signatures, wrong MACs, timestamps/nonces, or invalid keys; `403 Forbidden` for **authenticated** requests lacking permission; `413` for oversized bodies; `429` for rate limits; and `503` for replay store outages when failing closed. JSON syntax errors may return 400 after authentication.

These are illustrative semantics; the API must specify which errors return 400 vs. 401 and follow appropriate HTTP challenge semantics on 401. Tests must lock down **published decisions**, not apply a single status code blindly to every error.

## 9. Isolating each cause to avoid off-target tests

### 9.1. Expired timestamp tests

Wrong:

1. Build a valid request with `timestamp=03:00:00Z` and MAC `T`.
2. Change the header to `02:00:00Z` while keeping `T`.
3. Observe 401 and conclude "expiration check works".

In reality, the request has an **invalid MAC**, so the test still passes even if the verifier completely ignores timestamps.

Right:

1. Inject `Clock.fixed(03:00:00Z)` in the verifier.
2. Have the **independent signer fixture** sign `timestamp=02:54:59Z` for a 5-minute past window.
3. Send that exact timestamp, signature, and a fresh nonce.
4. Assert internal `TIMESTAMP_EXPIRED`, authentication failure response, and zero handler execution.
5. Check boundaries: `02:55:00Z` accepted (if contract is inclusive) and `03:00:31Z` rejected when `maxFuture=30` seconds.

### 9.2. Body tampering tests

Wrong: both signer and HTTP client send body B and sign body B, treating it as "body changed yet HMAC stayed valid".

Right: signer signs body A bytes, HTTP client sends **body B bytes** while keeping A's tag. Assert MAC mismatch and zero side effects. Alongside it, run a positive vector validly signing body B to prove route and credentials work.

### 9.3. Key rotation tests

Wrong: use a revoked key to produce a malformed signature, get 401, and conclude revocation checks work.

Right: signer uses the **actual revoked secret**, computes a protocol-valid MAC with an in-window timestamp and fresh nonce. The request must still fail authentication **due to key state**, not wrong MAC or timestamp.

### 9.4. Replay tests

Wrong: send the same request twice while a rate limiter blocks the second call before the verifier; conclude the nonce store works.

Right: verify both requests reach the replay guard along an isolated test path, with the second rejected due to the already-reserved nonce; for concurrency, assert at most one side effect and atomicity.

## 10. Testing Spring Security without bypassing HMAC

A regression suite testing canonical bytes alone cannot detect altered filter ordering, consumed request bodies, principals set before verification, or mis-mapped exceptions.

### 10.1. Spring MVC/Servlet

In Spring MVC, HMAC verification may live in a `OncePerRequestFilter` or an authentication component inside `FilterChainProxy`. In integration tests, enable the real `SecurityFilterChain`. Avoid:

- Using `@WithMockUser`/`mockUser` in tests meant to prove HMAC: synthetic identities mask filters that never verified requests.
- Using `MockMvcBuilders.standaloneSetup(controller)` without the security chain while concluding authentication works.
- Registering the same custom filter as both a **Servlet container filter** and a **Spring Security filter**, causing double verification/replay.
- Assuming `ContentCachingRequestWrapper` automatically replays the stream after the verifier consumes it. Use a contract-compliant replayable wrapper with bounded body limits.

Skeleton example (application-provided fixtures/services, not built-in APIs):

```java
@SpringBootTest
@AutoConfigureMockMvc
class HmacContractRegressionMvcTest {

    @Autowired MockMvc mvc;
    @Autowired IndependentTestSigner signer;

    @Test
    void tamperedBodyCannotReachBusinessHandler() throws Exception {
        byte[] signedBody =
            "{\"sku\":\"P100\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] sentBody =
            "{\"sku\":\"P100\",\"quantity\":999}"
                .getBytes(StandardCharsets.UTF_8);

        SignedHeaders headers = signer.sign(
            "POST",
            "/api/v1/orders?source=partner",
            signedBody,
            "nonce-regression-body-001"
        );

        mvc.perform(post("/api/v1/orders?source=partner")
                .header("Host", "api.example.test")
                .headers(headers.asHttpHeaders())
                .contentType(MediaType.APPLICATION_JSON)
                .content(sentBody))
            .andExpect(status().isUnauthorized());

        // In full test: verify(orderService, never()).create(...);
        // or assert DB records / side effects remain unchanged.
    }
}
```

`IndependentTestSigner` and `SignedHeaders` are custom contract fixtures, **not included in Spring**. Tests must inject an appropriate `Clock` and an isolated replay store; the nonce here must match real grammar rules (e.g., use a UUID fixture if the API requires UUIDs). This code illustrates **preserving body A's signature while sending body B** and asserting HTTP status; production suites must also assert zero service/database invocations.

In Servlet security chains, if a custom filter throws `AuthenticationException` directly, its position relative to `ExceptionTranslationFilter` governs mapping to 401. Regression tests must verify filter ordering or failure handlers rather than placing a filter before `AuthorizationFilter` and assuming every exception is caught cleanly.

### 10.2. Spring WebFlux

In WebFlux, use `WebTestClient` over an application context with `SecurityWebFilterChain` or a real HTTP server:

```java
byte[] payload =
    "{\"sku\":\"P100\",\"quantity\":2}"
        .getBytes(StandardCharsets.UTF_8);

HttpHeaders signed = testSigner.sign(
    "POST", "/api/v1/orders?source=partner", payload);

webTestClient.post()
    .uri("/api/v1/orders?source=partner")
    .headers(h -> h.addAll(signed))
    .bodyValue(payload)
    .exchange()
    .expectStatus().isCreated();
```

This is a skeleton; `testSigner`, credentials, endpoint, trusted authority, and clock fixture are test-provided. `WebTestClient.bindToController(...)` alone **does not guarantee** the HMAC `SecurityWebFilterChain` runs. `bindToApplicationContext(...).apply(springSecurity())` or `@SpringBootTest` with an appropriately configured client tests the full chain in the matching environment.

A reactive verifier may read `Flux<DataBuffer>` to hash the body; it must pass the exact bytes downstream and manage pooled buffers. Regression tests must check:

- Handler reads the identical payload after authentication succeeds.
- Zero double subscriptions, body truncation, or buffer leaks on errors/cancellations.
- Authentication flows via Reactor Context rather than ThreadLocal `SecurityContextHolder` as the reactive identity source.
- Retries/resubscriptions do not reserve nonces twice against policy or execute handlers before verification.

**Never substitute in-memory `WebTestClient` for gateway testing** when regressions involve TLS, HTTP targets, or proxy rewrites.

## 11. Replay regressions: concurrency, TTL, and distribution

A system can PASS all golden vectors yet still accept the same request twice if the nonce store was replaced by a local cache or a racy check-then-set operation.

### Invariants

When a request has MAC-protected key/client/timestamp/nonce within the window:

- **At most one** request is accepted per nonce namespace for as long as the timestamp can remain valid.
- Reservation must be atomic and shared across **all nodes authorized to verify**.
- Claim nonces only after key, freshness, and MAC are verified; forged requests must not pollute the replay store.
- When the store is unavailable, endpoints requiring anti-replay must **fail closed**.
- TTL must be long enough that nonces are not evicted while the same timestamp remains acceptable.

Redis can use a primitive like:

```text
SET replay:<scope>:<keyId>:<nonce> 1 NX PX <ttlMillis>
```

`NX` and TTL must execute in **one atomic operation**; never separate `EXISTS` and `SET`. With `maxPast=300s` and `maxFuture=30s`, a fixed 300-second TTL from reservation time can be insufficient. Account for the future window plus clock skew margins across verifiers.

### Replay regression matrix

| Case | Setup | Assertions required |
| --- | --- | --- |
| Sequential replay on same node | Resend exact signed request. | First reaches handler at most once; subsequent rejected. |
| Concurrent replay across nodes | Barrier dispatches two identical-nonce requests to nodes A/B. | At most one reservation succeeds; side effects never duplicate. |
| Verifier restart | Reserve nonce, restart one instance, resend. | Replay still blocked via shared store. |
| TTL boundary | Use `Clock.fixed` and past/future windows. | Nonce never evicted while timestamp remains valid. |
| Store timeout | Inject timeout after valid MAC. | Fail closed; no principal or side effects. |
| Redis failover | Test topology and failover semantics. | Never lose anti-replay within architecture guarantees; if unguaranteed, reject. |
| Key rotation | Same client with transitioning key ID. | Namespace/TTL preserves semantics; never open replay paths via key aliases. |
| Gateway retry | Gateway retries after upstream timeout. | Zero duplicate business execution; backed by separate idempotency policy. |

**A nonce is not an idempotency key.** Two requests with distinct nonces can both authenticate validly and perform the same business mutation. For order/payment creation, tests must cover business idempotency keys or equivalent mechanisms whenever retries are part of the contract.

## 12. Regressions after key rotation and credential lifecycle changes

Key rotation can cause clients with valid HMACs to receive 401s. A regression suite should verify both correctness and staggered deployment compatibility.

### Example key states

| State | Sample meaning | Regression behavior |
| --- | --- | --- |
| `ACTIVE` | Key used both to sign new requests and verify. | New signers use current key; server accepts. |
| `VERIFY_ONLY` | Old key temporarily accepted for verification during transition. | Legacy clients continue working within window; never extend indefinitely. |
| `REVOKED` | Key revoked or compromised. | Reject **even when** MAC is exact and timestamp is valid. |
| `EXPIRED` | Key past validity period. | Reject new requests even if tag matches. |
| `UNKNOWN` | Key ID absent from declared client/tenant scope. | Never enumerate or scan all tenants trying secrets. |

Rollout order typically goes: update verifiers to recognize the new key → confirm verification across all nodes → switch signers to the new key → monitor remaining old-key traffic → end transition and revoke old key. Every step must be tested serving clients and servers **concurrently running two versions**.

### Easily missed regressions

- One node's credential cache still holds a revoked key's secret and keeps accepting it.
- One backend deployed with the new key while an older backend knows only the old key, causing intermittent 401s behind a load balancer.
- Client ID is unsigned or the verifier looks up key IDs across all tenants, causing cross-tenant bugs.
- `X-Key-Id` stripped or unexpectedly normalized by a proxy.
- Changing the **signature protocol version** at the same time as **key rotation**, obscuring failure diagnosis.
- Enabling a "try every known key" fallback to avoid 401s, breaking credential scoping, adding overhead, and creating oracle risks.

**Note:** rotating keys **does not necessarily** require changing `HMAC-V1`. Canonical protocol versions and credential key IDs/versions are two independent axes; test matrices must manage them separately.

## 13. Regressions after changes to gateways, TLS termination, and URI handling

HMAC can break after modifying a gateway/NGINX/Ingress even when direct verifier tests still PASS. Gateways terminate TLS and forward HTTP requests upstream while potentially altering URIs, hosts, queries, headers, bodies, or framing.

### Critical scenarios

| Change | Risk | Regression test |
| --- | --- | --- |
| `/public/api/orders` → `/api/orders` | Backend sees a different path than client signed. | Sign public target, traverse real gateway; verify at designated point. |
| Query reorder or `%2F` decode | Raw target alters bytes or meaning. | Golden query vectors; assert reject/accept per raw-target policy. |
| `Host`/`:authority` changes post-TLS termination | Public authority and internal host differ. | Test authenticated headers/authority; never trust client `X-Forwarded-Host`. |
| TLS termination then HTTP upstream | Backend sees `http` while client sent `https`. | Explicit scheme/authority contract; verify hop security policies. |
| `Content-Type` gains `charset=UTF-8` | Signed header value changes. | Compare exact bytes per grammar; never silently relax headers. |
| Proxy compresses/decompresses body | Body SHA-256 bytes differ. | Contract defines signed bytes; test `Content-Encoding`. |
| HTTP/2 → HTTP/1.1 | `:authority` becomes `Host`; header casing/framing changes. | Contract focuses on clearly normalized fields; test both protocols. |
| Duplicate headers / forged `Forwarded` | Gateway and backend parsers diverge. | Test spoofed headers, reject ambiguity, and direct-backend bypasses. |
| Upstream retry | Request with identical nonce may be resent. | Anti-replay and idempotency regressions. |
| Changed TLS certificate/CA/mTLS | Upstream/client handshake fails or bypasses verification. | Test trusted/untrusted certs, fail closed, never fall back to plaintext. |

**Never use a client-supplied `X-Original-URI` header to reconstruct an externally signed path.** Gateways must strip/overwrite untrusted forwarding headers, and backends must trust only authenticated proxy sources. If verification runs at the gateway **before rewriting**, the backend must receive verified identities over a trusted channel like mTLS paired with scoped, independently verified assertions; the backend still enforces business authorization.

### Testing where HMAC is actually verified

- **Backend verification:** verify public path/authority is preserved or passed as authenticated metadata to the backend.
- **Gateway verification:** verify the gateway uses pre-rewrite public bytes, edge verifiers share the nonce store, and backends reject forged identity headers crossing trust boundaries.
- **TLS passthrough:** the backend terminates TLS directly; do not model HTTP reverse-proxy rewrites in tests if traffic does not terminate there.

A "direct backend PASS" coupled with a "gateway FAIL" is diagnostic evidence, **not** proof of an HMAC algorithm bug. Reproduce with golden vectors over the real topology; never turn on production logs containing raw canonical strings, signatures, secrets, or sensitive bodies.

## 14. Compatibility matrix across client and backend versions

After releasing a new client SDK or upgrading backend frameworks, you must know **which version pairs remain supported**.

| Client SDK | Contract | Old backend | New backend | Expectation |
| --- | --- | --- | --- | --- |
| SDK 1.x | HMAC-V1 | PASS | PASS | Backward compatible while V1 stays supported. |
| SDK 2.x | HMAC-V1 | PASS | PASS | Client refactor preserves signed bytes. |
| SDK 3.x | HMAC-V2 | May REJECT | PASS | Only when V2 is intentional and old backend has not rolled out yet. |
| SDK 1.x | HMAC-V1 with revoked key | REJECT | REJECT | Security policy overrides backward compatibility. |
| SDK 2.x | HMAC-V1, unusual query encoding | Per contract | Per contract | Never guess alternative formats just to "accept more clients". |

Values are illustrative. A real matrix records **exact versions**, key states, support deadlines, gateway paths, and contract expectations. Never promise V1 clients eternal support; once a deprecation date is set, tests must switch to asserting **proper rejection** outside the support window.

### Rolling deployments

A cluster may temporarily host both version N and N+1 backends. If one version alters canonicalization without bumping the contract version, identical requests behave differently depending on which node handles them. Regression tests must:

1. Run both N and N+1 verifiers against the same golden vectors.
2. Send fresh sets of **distinct-nonce requests** to each node when testing positive compatibility, avoiding false failures from the shared replay store.
3. Separately test concurrent replay with the same nonce to confirm atomicity.
4. Confirm key caches, timestamp policies, and error semantics align.
5. Verify rollback: reverting to N keeps supported clients working within policy.

Never reuse the exact same signed request across nodes during **positive compatibility** checks when sharing a replay store; the second request will properly fail as a replay rather than indicating incompatibility.

## 15. Java/JUnit: designing vector-driven regression tests

JUnit parameterized tests help maintain broad vector coverage without copy-pasting boilerplate.

### 15.1. Result records and classification

```java
enum ContractResult {
    ACCEPTED,
    SIGNATURE_INVALID,
    TIMESTAMP_INVALID,
    NONCE_REPLAY,
    KEY_NOT_ACCEPTED,
    ACCESS_DENIED,
    INFRASTRUCTURE_ERROR
}

record ContractCase(
    String id,
    byte[] rawBody,
    String method,
    String target,
    String timestamp,
    String nonce,
    String keyId,
    ContractResult expected
) {}
```

`ContractResult` is a test enum, not a built-in Spring class. A complete suite must distinguish malformed headers, oversized bodies, authorized successes, and all contract errors. This structure illustrates clearly **identifying cases and expected outcomes**.

### 15.2. Loading expected tags from a reviewed manifest

```java
@ParameterizedTest(name = "{0}")
@MethodSource("goldenVectors")
void productionSignerRemainsCompatible(GoldenVector vector)
        throws Exception {

    byte[] producedCanonical =
        productionCanonicalizer.canonicalize(vector.request());

    assertArrayEquals(
        vector.expectedCanonicalBytes(), producedCanonical);

    byte[] producedMac =
        productionSigner.sign(vector.testKey(), vector.request());

    assertArrayEquals(
        vector.expectedMacBytes(), producedMac);
}
```

`GoldenVector`, `productionSigner`, and `productionCanonicalizer` are **project-built** fixtures/implementations, not part of JUnit. `expectedCanonicalBytes()` and `expectedMacBytes()` must load from a reviewed manifest, **never** computed inline via `productionSigner`. Simultaneously test verification (receiver side) using an independent implementation.

When reviewers approve an official transition from V1 to V2, add V2 vectors and update the compatibility matrix; **never** overwrite V1 vectors and erase backward-compatibility evidence.

### 15.3. Mutation tests with a side-effect oracle

A sound mutation test requires two independent assertions:

```java
// Pseudocode: request signed for body A, HTTP sends body B.
SignedRequest fixture = referenceSigner.sign(
    "POST", "/api/v1/orders", bodyA, newNonce());

HttpResponse response = httpClient.send(
    fixture.withBodyBytes(bodyB) // preserve signature of A
);

assertEquals(401, response.statusCode());
assertEquals(0, orderRepository.countFor(fixture.orderId()));
```

This is **application-style pseudocode**, not default Java HTTP client methods. In real systems, replace `countFor` with a repository/service spy or reliable side-effect assertion. For retry/idempotency workflows, also verify external transaction/notification counts where the test environment supports it.

## 16. A 401 result is not enough: assert cause and execution path

A rejected request could fail for any number of reasons:

- Truly wrong signature.
- Client sent a malformed tag.
- Expired timestamp.
- Reused nonce.
- Wrong or revoked Key ID.
- Gateway/WAF blocked before backend.
- Body exceeded limit.
- Filter never ran yet a controller/route returned 401 under another policy.

If you assert only `status().isUnauthorized()`, tests can stay green even when the HMAC verifier was never invoked.

The right approach exposes **internal reason codes** or a probe/test spy on the HMAC component in test environments, while keeping public responses safely generic. Use:

- A verifier spy confirming MAC comparison ran and yielded `SIGNATURE_INVALID`.
- Metric `hmac.signature.verifications{result="mismatch"}` incrementing **once**, whereas malformed signatures never increment compare.
- Safe audit events carrying enum `SIGNATURE_INVALID` with zero signature/body/secret details.
- Assertions that controllers/services never ran and zero transactions occurred.
- Dedicated gateway tests confirming whether requests reached the backend or were blocked early.

Never rely on client-supplied reason codes or raw exception messages echoing external inputs as evidence. Keep internal instrumentation strictly scoped to test/ops environments when distinguishing failure layers.

## 17. CI/CD: designing a reproducible regression gate

A sample pipeline:

```mermaid
flowchart TD
    A["Pull request"] --> B["Diff / contract change classification"]
    B --> C["Lint spec + frozen golden vectors"]
    C --> D["JDK unit/cross-language vector tests"]
    D --> E["Security integration + negative mutation"]
    E --> F{"Change touches gateway/replay/key?"}
    F -->|Yes| G["Relevant gateway and multi-node contract tests"]
    F -->|No| H["Core merge gate"]
    G --> H
    H --> I{"All required assertions PASS?"}
    I -->|No| X["Block merge; investigate"]
    I -->|Yes| J["Approve merge, schedule release tests"]
    J --> K["Staged deployment and observability"]
```

### What CI must enforce

1. **Deterministic clock:** inject `Clock.fixed` in pure/integration tests; never depend on real calendar dates or CI host timezones.
2. **Unique nonce per positive scenario:** isolated replay store namespaces per suite/test so random test ordering causes zero false failures.
3. **Independent oracle:** reviewed golden vectors; test signer and verifier do not share all logic.
4. **Isolation:** Redis/containers/services in tests never touch production keys, nonce stores, or data.
5. **Version matrix:** specify supported JDK/Spring/HTTP client/gateway versions rather than testing one pair only.
6. **Informative fail-fast:** canonical byte mismatches, bad key states, wrong HTTP statuses, gateway rewrites, or failed nonce atomicity must report clear case names.
7. **No secret leakage:** never print test secrets into CI logs, test artifacts, screenshots, or HTTP debug traces; use test secrets.
8. **Never auto-update snapshots on red builds:** any intentional golden vector update requires contract version and threat-model review.
9. **Never silently skip flaky cases:** make concurrency tests deterministic, run sufficient iterations, or mark them as blockers if untrusted.
10. **Separate performance gates from security gates:** lowering latency helps, yet security assertions must PASS strictly before evaluating performance.

Depending on scale, run pure vectors and Spring integration on every PR, and gateway/TLS/multi-node regressions before release or on changes to relevant components. For edits directly touching the canonicalizer, credential lifecycle, or replay store, make the corresponding tests **merge blockers**, not merely nightly reports.

### When tests intentionally alter the contract

A PR migrating V1 to V2 requires at minimum:

- Updated V2 specification and signed field scope.
- Added V2 vectors alongside retained V1 vectors while V1 stays supported.
- Passing cross-SDK compatibility and version-allowlist verifier checks.
- Defined signer cutover dates, V1 retirement date, key rotation policy, and rollback plan.
- Mutation tests for newly signed fields proving they are actually enforced, not just documented.
- Tracking request counts by **bounded** version labels and 401 reasons post-rollout.

Never let the verifier sequentially try multiple canonical formats or keys across tenants until a MAC matches; uncontrolled fallbacks open downgrade and request confusion vulnerabilities.

## 18. Reproducing regressions tied to JDK, Spring, and the HTTP stack

Library upgrades rarely announce "signature contract changed", yet can alter how HTTP frameworks deliver data to the verifier.

### 18.1. Java and JCA

- The HMAC-SHA256 primitive must continue matching known-answer vectors.
- Secrets must be passed as byte arrays, not strings relying on default charsets.
- `Mac` is stateful; never share an unsynchronized instance across threads.
- Tags must decode under strict Base64/hex grammars with fixed length; never accept truncated tags silently.
- HMAC comparison must use a timing-leak-resistant primitive (e.g., `MessageDigest.isEqual` over exact tag bytes).
- Key rotation must not leave stale keys cached indefinitely in `ThreadLocal<Mac>` or memory caches.

### 18.2. Spring MVC/Servlet

- Servlet APIs may expose different encoded/decoded paths via `getRequestURI()`, `getServletPath()`, or wrappers. Test raw-target contracts on real requests.
- Filters reading bodies and passing improper wrappers can leave `@RequestBody` empty post-authentication.
- `SecurityFilterChain` ordering and failure handlers can shift across Spring Security upgrades.
- Auto-registering a custom filter in the Servlet container while also adding it to the security chain causes double verification/replay.
- Test exception mapping through `ExceptionTranslationFilter`/`AuthenticationEntryPoint` on the real execution path.

### 18.3. Spring WebFlux

- `WebFilter` must perform bounded caching/replaying of `Flux<DataBuffer>`, releasing pooled buffers on success, error, and cancellation.
- Never call `block()` for key/replay lookups on event loops; performance regressions can cause timeouts impacting correctness.
- `ReactiveSecurityContextHolder`/Reactor Context differs from Servlet `ThreadLocal`; test principal propagation to handlers.
- Retries/resubscriptions can re-run authentication logic and trigger unexpected nonce rejections.
- In-memory `WebTestClient` does not represent full upstream gateway HTTP/2/TLS behavior.

### 18.4. Gateway/proxy

- Query normalization, host/header forwarding, path rewrites, and content encoding can break signatures.
- Test trusted forwarding headers and direct-backend bypasses.
- Upstream mTLS may rotate CAs/certificates during deployments; connections must fail securely when peers are untrusted.
- Never disable TLS verification or downgrade to plaintext HTTP to "fix" compatibility errors.

## 19. Testing performance regressions while preserving contracts

Contract regressions focus on correctness first, yet timing checks complement them because valid changes can still introduce overload or DoS risks, such as:

- Turning one MAC/HMAC check into multiple "try all versions" attempts.
- Querying a remote DB for credentials on every malformed header.
- Buffering bodies multiple times after a refactor, spiking heap/GC.
- Adding an `EXISTS` round-trip before `SET` in the replay store, creating races.
- Unbounded allocations in header/query parsers on unauthenticated inputs.

Even so, **never substitute performance thresholds for security assertions**. A load test can report high throughput precisely because HMAC verification was accidentally bypassed. Every performance test must send valid requests with fresh nonces/timestamps, check accepted RPS, and maintain separate negative/security assertions.

Safe observability:

| Metric | Meaning | Notes |
| --- | --- | --- |
| `hmac.signature.verifications{result=match/mismatch}` | Actual MAC comparisons run. | Missing/malformed signatures may fail prior to comparison. |
| `hmac.authentication.requests{outcome,reason}` | Bounded-enum outcomes and reasons. | Never attach raw key IDs, signatures, or nonces. |
| `hmac.authentication.duration` | End-to-end auth latency. | Break down body digest, key lookup, and replay RTT when profiling stages. |
| `hmac.replay.store.errors` | Nonce store failures. | Monitor fail-closed behavior and 503s. |
| HTTP status distribution | 401/403/413/429/5xx. | Never assume every 401 is an HMAC mismatch. |
| Gateway/client p95/p99 | Latency across hops. | Compare against backend p95/p99 to isolate proxy cost. |

Never include **shared secrets, MAC tags, canonical requests, raw URIs/queries, body bytes, nonces, or unbounded client/key IDs** in metric labels, traces, or logs. To diagnose mismatches, use synthetic fixtures and frozen golden vectors.

## 20. Playbook for investigating a contract regression

Suppose 401 rates spike after a deployment. A diagnostic workflow:

1. **Scope:** which routes, client SDK/contract versions, and gateway/backend rollouts are affected? Did key rotation or clock policy change at the same time?
2. **Classify errors:** `SIGNATURE_INVALID`, `TIMESTAMP_EXPIRED`, `NONCE_REPLAY`, `KEY_NOT_ACCEPTED`, `MALFORMED_SIGNATURE`, or infrastructure failures? Never diagnose from aggregate 401s.
3. **Run pure vector tests:** if canonical bytes/tags diverge from baseline, pinpoint differing bytes across LF, target, signed headers, body digest, and encoding.
4. **Run interoperability tests:** does the independent reference signer still emit the right tag? Do old SDKs pass against the new backend?
5. **Check Spring integration:** did the filter execute, did the handler still receive the body, and was the principal created only post-verify?
6. **Check across gateway:** if direct backend PASSES while gateway FAILS, reproduce path/query/header/body rewrites on test traffic and check trusted forwarding metadata.
7. **Check clocks, keys, and replay:** are timestamps in-window, did key states change, and is the Redis nonce store hitting timeouts or evictions?
8. **Assess blast radius:** how many requests/clients are impacted, and would rolling back weaken protection or break the migration contract?
9. **Fix and add regression coverage:** lock down the exact failure mode with a new vector/negative test rather than editing snapshots to hide the bug.
10. **Verify post-fix:** mismatch ratio, rejected keys, clock skew, replay errors, and 403s return to baseline; confirm logs leak no secrets.

**Never shrink signed fields or disable timestamps/nonces just to lower error rates.** If an error reflects intentional backward incompatibility, execute a proper version change and compatibility plan rather than adding unbounded fallbacks.

## 21. Case study: gateway change breaks V1 contract

### Scenario

Before deployment:

```text
Client signs: POST /public/api/v1/orders?source=partner
Gateway forwards unchanged to backend
Backend verifies public target
Result: accepted
```

After deployment:

```text
Client signs: POST /public/api/v1/orders?source=partner
Gateway strips /public
Backend sees: POST /api/v1/orders?source=partner
Backend verifies backend target
Result: signature mismatch (401)
```

### Which test catches it?

- Pure Java signer vectors still PASS: client algorithm and canonicalization did not change.
- Direct-backend Spring integration may PASS on the fixture's target.
- **Gateway end-to-end vectors** must FAIL after deployment, since the signed public target no longer matches the verifier's input.
- CI diffs gateway config/proxy versions to determine whether the mutation was intentional or accidental.

### Valid resolutions

1. Preserve the public target across the gateway if contract and architecture permit; or
2. Verify HMAC **before rewriting** at the gateway and pass the authenticated principal securely to the backend; or
3. Design gateway-authenticated original-target metadata trusted by the backend solely over a channel verifying the gateway's identity.

Never accept client-sent `X-Original-URI` headers as ground truth for verification, and never drop the path from the canonical request to silence errors.

**Additional regressions:** test both `/public/api` and `/api` on their respective paths, query ordering, percent-encoded paths, spoofed forwarding headers, and direct-backend bypasses. If routing rules changed intentionally, update the contract version/compatibility matrix or redefine the verification point with a secure migration path rather than silently editing expectations.

## 22. Case study: rotation causes intermittent 401s across nodes

### Scenario

Client receives a new key ID `key-2026-12`; server A has the updated cache while server B holds a stale cache. Requests with valid MACs succeed on A yet fail with `KEY_NOT_ACCEPTED` on B.

### Required regressions

- Test mixed node versions and credential caches during rolling deployments.
- Test `ACTIVE` and `VERIFY_ONLY` keys within the transition window.
- Test revocation/expiry within published staleness bounds.
- Test tenant/client scope isolation, even when two tenants share identical key ID strings.
- Test fresh timestamps and nonces for each positive request so the replay store does not reject falsely.
- Track bounded version/key-state and route metrics to spot uneven error distributions without logging shared secrets.

### Fix

Deploy support for verifying the new key before switching signers, tighten credential cache invalidation/TTL mechanisms, monitor old-key traffic share, and revoke on schedule. Never "try every secret" to get 200s—that breaks scoping and hides key-management bugs.

## 23. Contract regression acceptance checklist

- [ ] Contract specifies version, exact signed method/URI/headers/body scope, secret encoding, and signature format.
- [ ] Golden bytes/tags are independently generated or verified, reviewed, and **never** auto-updated from production output.
- [ ] Known-answer tests exist for HMAC primitives alongside golden vectors for full canonical requests.
- [ ] Tests cover empty bodies, UTF-8, JSON whitespace, query order/encoding/duplicates, header casing/duplicates, and newlines.
- [ ] Single-field mutation tests assert authentication rejection **and zero side effects**.
- [ ] Expired/future timestamp tests use **valid MACs over those exact timestamps** with `Clock.fixed`.
- [ ] Replay tests cover sequential, concurrent multi-node, TTL, Redis failover/outage, and fail-closed behavior.
- [ ] Tests verify client/key/tenant isolation, active/verify-only/revoked/expired keys, and rotation rollouts.
- [ ] Authentication 401 is tested separately from authorization 403; body/codec/gateway/replay infrastructure failures follow contract semantics.
- [ ] Spring MVC/WebFlux tests execute the real security chain, never using `mockUser` to simulate HMAC.
- [ ] Tests verify MVC body wrappers / WebFlux `DataBuffer` replay and exact handler byte delivery post-verify.
- [ ] Gateway/TLS integration covers path rewrites, Host/authority, forwarded headers, body transforms, and direct-backend bypasses.
- [ ] Supported client SDK/contract/backend compatibility matrix and old-version retirement schedule are maintained.
- [ ] CI runs fast golden/mutation tests on PRs and mandates multi-node/gateway suites pre-release or on relevant layer edits.
- [ ] Every golden baseline edit requires review/approval and classification as bug fix vs. versioned breaking change.
- [ ] Production secrets, raw signatures, canonical strings, nonces, raw bodies, and sensitive URI queries never appear in debug logs.
- [ ] Every bug fix adds a new regression test catching that exact failure mode rather than just another happy path.
- [ ] Alerts and runbooks distinguish signature mismatch, key rotation, clock skew, replay store, and authorization errors.

## 24. Self-assessment questions

1. How does contract regression testing differ from standard API status-code testing?
2. Why can test client and server sharing the same canonicalizer turn **false green**?
3. Which bytes and metadata must a golden vector lock down to prove canonicalization stability?
4. Why can a single trailing LF cause client and server HMACs to diverge?
5. Why can two semantically identical JSON payloads produce different body digests?
6. When signing raw request-targets, are query parameter order and percent-encoding always equivalent?
7. Does altering a timestamp after signing test MAC integrity or freshness?
8. How do you write an expired-timestamp test guaranteeing it is not failing merely from a bad signature?
9. When testing multi-node replay, why must you assert side effects rather than HTTP status alone?
10. What must nonce TTL account for when a contract allows timestamps 30 seconds into the future?
11. Why must a Redis timeout never map to "invalid signature" or allow the request to proceed?
12. How do you test a revoked key using a validly computed MAC so the failure cause stays unambiguous?
13. During rolling deployments, why must positive compatibility checks across nodes use distinct nonces?
14. When should V1 golden vectors be retained and when may V1 support be retired?
15. What failure can stripping `/public` at a gateway cause if the backend verifies against the raw target?
16. Why must you never trust an arbitrary client-sent `X-Original-URI` header?
17. Can `MockMvc` or `WebTestClient.bindToController` alone prove the gateway contract holds?
18. If HMAC passes yet the principal lacks permissions, is `403` a signature regression?
19. Does a PR switching from `SHA256(body)` to signing the raw body directly require contract versioning?
20. Why is auto-updating golden snapshots on a red CI build dangerous?
21. Which metrics help separate signer/canonicalization errors from key, timestamp, or replay errors?
22. When a performance regression slows down the verifier, what must never be sacrificed?
23. Why must backward compatibility verify both **accepted** and **forbidden** outcomes?
24. Which tiers should a trustworthy regression suite organize prior to release?

**Remember:** **Contract regression** safeguards the **byte-level, security-state, and interoperability** commitments of HMAC authentication. It locks down independent golden vectors, verifies invariants rejecting tampered/replayed requests, exercises real Spring Security chains, multi-node nonces/key rotation, and proxies/gateways. Regressions must never be "fixed" by blindly updating expectations, dropping signed fields, trying all secrets, or failing open. When a contract change is intentional, **version it, test migration/rollback, and monitor every rollout stage**.
