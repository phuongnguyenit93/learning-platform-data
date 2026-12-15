# Client fixture in contract testing for HMAC HTTP request authentication

## 1. What is a client fixture and what problem does it solve?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client signs HTTP requests using HMAC with a **shared secret**. Both sides must agree on the **canonical request**, comprising HTTP method, URI/path/query, selected headers, and/or body hash per the signing contract. The server verifies the signature, timestamp/nonce anti-replay, and key rotation before creating a principal for the authorization step.

Across multiple services or programming languages, bugs often lie outside the HMAC-SHA256 algorithm itself: Java may sign a decoded path while a JavaScript client signs the raw path; an HTTP client may re-serialize JSON; a gateway may alter host/path; or timestamps/nonces may be formatted differently. Both client and server may look "correct per their own code" yet fail to interoperate on the wire.

A **client fixture** is a dataset and test utility acting as an **independent client**, capable of building valid requests per contract, signing with test credentials, dispatching real requests, and generating failure variants in a controlled manner.

Fixtures typically include:

- **Protocol specification:** rules for canonicalization, signed headers, encoding, key ID, timestamp, nonce, and signature.
- **Test credentials:** key ID/version and shared secret *for test environments only*.
- **Deterministic signer:** generates deterministic canonical bytes and signatures from given inputs.
- **Clock/nonce provider:** freezes time for unit tests and generates fresh nonces for integration tests.
- **Golden vectors:** independently verified inputs and expected bytes/signatures.
- **Request builder and sender:** sends the exact method, raw URI, headers, and **the exact signed body bytes**.
- **Mutation helpers:** alter path, query, body, or headers **after signing** to produce negative cases.
- **Assertion layer:** verifies HTTP responses and confirms the server produces zero side effects upon rejection.

This lesson aims to design a fixture that reliably answers: "Do the client and service actually implement the **same HMAC signing contract**?", rather than merely proving two classes in the same repo call the same function.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish client fixtures, verifier unit tests, and end-to-end contract tests.
2. Build independent HMAC requests in Java 17 controlling URIs and exact raw body bytes.
3. Use deterministic test vectors to prevent client and server from sharing a canonicalization bug.
4. Design test matrices for happy paths, signature mismatches, replay, clock skew, key rotation, and 401/403 responses.
5. Verify contracts when requests traverse gateways/proxies performing rewrites and forwarded headers.
6. Organize maintainable fixtures that protect test secrets, avoid flaky tests, and prevent production side effects.

## 2. How does a client fixture differ from unit tests and mock servers?

These three approaches complement one another:

| Approach | Real components | What it proves | Limitations |
| --- | --- | --- | --- |
| Canonicalizer unit test | Canonical-byte builder | Identical inputs yield exact canonical representation | Does not prove the HTTP client transmits those exact bytes |
| HMAC primitive unit test | `Mac`/SHA-256 and known-answer vectors | Algorithm/encoding implemented accurately | Does not prove URI/header/body contract |
| Client fixture + service integration | Independent client signer, HTTP codec, server filter/verifier | Both sides interoperate at the HTTP boundary | May exclude gateway behavior when calling localhost |
| Client fixture + gateway E2E | Signer, HTTP client, proxy/edge, Spring Security, handler | Signing contract still holds across forwarding transforms | Harder to control time/network; needs dedicated fixtures |
| Mock/fake server | Real client, fake server simulating contract | Client sends required headers/body and signs per oracle | Fake copying client logic will miss shared bugs |

**Independence principle:** never invoke production `HmacVerifier` or production `CanonicalRequestBuilder` from the client fixture just to compute expected signatures. If both sides share buggy code, tests will always stay green.

You may reuse the **public specification** of the contract version, but you need at least one independent oracle: reviewed golden vectors, a reference signer in another language, or test vectors verified by another implementation.

A practical client fixture typically follows two test paths:

```mermaid
flowchart TD
    A["Contract document and golden vectors"] --> B["Independent client signer"]
    A --> C["Independent expected bytes/signatures"]
    B --> D["Signed HTTP request"]
    C --> E["Unit assertions for fixture"]
    D --> F["Gateway or local test server"]
    F --> G["Spring Security HMAC verification"]
    G --> H{"Authentication"}
    H -->|Invalid| I["401, does not enter handler"]
    H -->|Valid| J["Authorization"]
    J -->|Insufficient permission| K["403"]
    J -->|Authorized| L["Controller / test-only handler"]
```

## 3. Write the protocol contract before writing fixture code

HMAC-SHA256 only specifies how to compute a MAC over a byte array and a secret. It **does not define** how an HTTP request is serialized into those bytes.

A specification can use a decision table:

| Component | Sample contract in this lesson | Additional details to specify |
| --- | --- | --- |
| Contract version | `HMAC-v1` at the top of the canonical string | Which header selects the version, and is it part of the signed data? |
| Method | ASCII uppercase, e.g., `POST` | Unknown methods, method-override headers |
| Request target | `raw path` + `?raw query` if present | Percent-encoding, query ordering, duplicate keys |
| Content-Type | Exact transmitted header value; lowercase field name `content-type` | Whitespace, charset parameters, duplicate headers |
| Body | SHA-256 of **exact HTTP entity bytes** | Empty body, `Content-Encoding`, chunked transfer |
| Timestamp | Unix epoch seconds in decimal digits | Clock skew, timezone, length, overflow |
| Nonce | Unique string within allowed validity window | Length, entropy, key/client scope, atomic reservation |
| Key ID | `X-Key-Id` header selecting key/version | Case sensitivity, duplicates, revocation/rotation |
| Signature | HMAC-SHA256, standard Base64 with padding | Base64url, casing, malformed inputs |
| Header names | `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature` | Signed vs. unsigned header list, canonical whitespace |
| Response | `401` on authn failure; `403` when authn passes without permission | `WWW-Authenticate` scheme, error body, and correlation ID |

**This is an illustrative contract, not a universal HMAC standard.** If your application uses `Authorization: HMAC ...`, JSON canonicalization, or a standardized signing protocol, the fixture must follow the **exact actual version** without mixing rules across styles.

### 3.1. Line-by-line canonical request example

Choose a UTF-8 string with LF separators between lines:

```text
HMAC-v1
POST
/v1/orders?item=7
content-type:application/json
BASE64(SHA256(EXACT_BODY_BYTES))
1795834800
nonce-vector-001
```

In the example above, `BASE64(SHA256(EXACT_BODY_BYTES))` explains how to compute the value, not a literal string. When signing, the fixture must substitute the Base64 encoding of the real digest.

Suppose the client sends the body:

```json
{"quantity":2,"currency":"VND"}
```

This body and variants with extra whitespace or reordered fields may carry identical business meaning yet **different raw bytes**. If the contract signs raw bytes, SHA-256 differs as well. The client fixture must never "pretty-print" JSON after computing the signature.

### 3.2. URI matching the contract, not route templates

`/v1/orders/42` and `/v1/orders/43` must yield different canonical bytes when the path is signed. Never substitute the route pattern `/v1/orders/{id}`, `@PathVariable`, or a proxy-rewritten URI assuming equivalence to the public target.

If the contract signs queries, define how to handle `a=1&b=2`, `b=2&a=1`, duplicate keys, `+` vs. `%20`, `%2F`, fragments, and empty queries. HTTP fragments (everything after `#`) **are never** transmitted to the server in the HTTP request target and must not be treated as server-verifiable signed data.

### 3.3. Headers are part of the wire contract

HTTP header names are case-insensitive, yet values may require normalization per contract. Specifically:

- `Content-Type: application/json` differs from `application/json;charset=UTF-8` if the contract signs raw values.
- A gateway may add `X-Forwarded-Proto` or rewrite `Host`; never include headers added **post-signing** in the signed header list.
- Duplicate `X-Signature` or `X-Key-Id` headers must be rejected or canonicalized per published rules; never arbitrarily pick the first value.
- HTTP/2 uses `:authority` and `:path` on the wire; the fixture must check whether the HTTP client alters request target and authority.

## 4. Structuring a maintainable fixture suite

Suggested separation of responsibilities across components (not necessarily separate files for each):

| Component | Responsibility |
| --- | --- |
| `ContractSpec` | Declares version, algorithm, signed fields, and validation rules |
| `FixtureCredential` | Holds versioned key ID and test secret; never logs values |
| `FixtureSigner` | Builds canonical bytes per contract and computes HMAC |
| `FixtureRequest` | Stores URI, method, headers, and a copy of signed body bytes |
| `Clock` | Freezes timestamps for test vectors; uses real time for E2E |
| `NonceSource` | Controllable/observable nonces, preventing cross-case collisions |
| `VectorCatalog` | Golden inputs and expected canonical/signature outputs |
| `FixtureTransport` | Dispatches requests via `HttpClient`, `WebTestClient`, or another language's client |
| `MutationFactory` | Alters path/header/body post-signing **without re-signing** |
| `ContractAssertions` | Asserts status, test-internal reason, side effects, and metrics |

Desired data flow:

```text
FixtureCredential + Clock + NonceSource
                  |
                  v
          FixtureSigner
                  |
                  v
      SignedFixtureRequest
             |          |
             |          +--> Mutation (preserve old signature)
             v
          HTTP transport
                  |
                  v
    Test server / gateway / verifier
                  |
                  v
      Assertions: 2xx, 401, 403, 5xx
```

Fixtures construct requests and test data; they **must never** directly manipulate Spring's security context to "help" requests authenticate.

## 5. Java 17: client fixture signing and sending exact body bytes

The snippet below is an **independent test fixture** using JDK `HttpClient`, `MessageDigest`, and `Mac`. It implements the **illustrative contract from Section 3**: uppercase method, raw path/query, single signed header `content-type`, SHA-256 of raw body, epoch seconds, and nonce.

To stay focused on the contract, the example assumes all paths are properly encoded and requires no extra query canonicalization; if your production contract defines different rules, adjust both the fixture and independent test vectors accordingly.

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Supplier;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacClientFixture {

    private final String keyId;
    private final byte[] testSecret;
    private final Clock clock;
    private final Supplier<String> nonceSource;

    public HmacClientFixture(
            String keyId,
            byte[] testSecret,
            Clock clock,
            Supplier<String> nonceSource) {
        this.keyId = Objects.requireNonNull(keyId);
        this.testSecret = Objects.requireNonNull(testSecret).clone();
        this.clock = Objects.requireNonNull(clock);
        this.nonceSource = Objects.requireNonNull(nonceSource);
    }

    public SignedRequest sign(
            String method,
            URI uri,
            String contentType,
            byte[] rawBody) throws GeneralSecurityException {

        Objects.requireNonNull(uri);
        byte[] body = Objects.requireNonNull(rawBody).clone();
        String normalizedMethod = Objects.requireNonNull(method)
                .toUpperCase(Locale.ROOT);
        String headerValue = contentType == null ? "" : contentType;
        String path = uri.getRawPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String rawTarget = path + (uri.getRawQuery() == null
                ? ""
                : "?" + uri.getRawQuery());

        String timestamp =
                Long.toString(clock.instant().getEpochSecond());
        String nonce = Objects.requireNonNull(nonceSource.get());

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(body);
        String bodyHash = Base64.getEncoder().encodeToString(digest);

        String canonical = String.join("\n",
                "HMAC-v1",
                normalizedMethod,
                rawTarget,
                "content-type:" + headerValue,
                bodyHash,
                timestamp,
                nonce);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
        byte[] signatureBytes = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));

        return new SignedRequest(
                uri,
                normalizedMethod,
                headerValue,
                body,
                keyId,
                timestamp,
                nonce,
                Base64.getEncoder().encodeToString(signatureBytes));
    }

    public record SignedRequest(
            URI uri,
            String method,
            String contentType,
            byte[] body,
            String keyId,
            String timestamp,
            String nonce,
            String signature) {

        public SignedRequest {
            body = Objects.requireNonNull(body).clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }

        public HttpRequest toHttpRequest() {
            return requestWithUri(uri);
        }

        // For negative tests only: alter URI AFTER signing.
        // Method, content type, body, and HMAC headers stay unchanged.
        public HttpRequest tamperUriForTest(URI differentUri) {
            return requestWithUri(differentUri);
        }

        private HttpRequest requestWithUri(URI targetUri) {
            HttpRequest.Builder builder =
                    HttpRequest.newBuilder(targetUri)
                            .method(method,
                                    HttpRequest.BodyPublishers
                                            .ofByteArray(body.clone()));

            if (!contentType.isEmpty()) {
                builder.header("Content-Type", contentType);
            }

            return builder
                    .header("X-Key-Id", keyId)
                    .header("X-Timestamp", timestamp)
                    .header("X-Nonce", nonce)
                    .header("X-Signature", signature)
                    .build();
        }

        @Override
        public String toString() {
            return "SignedRequest[redacted]";
        }
    }
}
```

**Limitations of this example:**

- This is a test fixture, not a production client library. The secret must be a **test-only credential** provisioned securely, never a hardcoded production secret.
- The `testSecret` array is cloned on construction. That prevents external mutation, yet **does not guarantee wiping every secret copy from JVM memory**.
- `SignedRequest` overrides `toString()` to redact fields, yet you must still never log `signature()`, `body()`, raw credentials, or secrets elsewhere.
- Java `URI` and `HttpClient` apply their own URI/HTTP version semantics. For paths with special encodings, tests must inspect the **actual raw request target arriving at the server**; never assume the Java transport sends the application string verbatim.
- Writing `Content-Type` using `headerValue` verbatim assumes the contract signs that untransformed value. Never automatically `trim()`/`lowercase` content unless the contract requires it.
- The fixture defaults to epoch seconds rather than ISO-8601. Time formatting and header names must match the server's version.
- `tamperUriForTest()` intentionally preserves the old signature and **must never appear in real clients**.
- For JSON bodies, the fixture signs a **byte array created once**, rather than regenerating JSON when building `HttpRequest.BodyPublisher`.

## 6. Generating deterministic test data with Clock and nonces

To compare a signature against a golden vector, inputs must be completely fixed, including time and nonce. For example:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-11-28T03:00:00Z"),
        ZoneOffset.UTC);

HmacClientFixture fixture = new HmacClientFixture(
        "contract-client-v1",
        testSecretBytes,
        fixed,
        () -> "nonce-vector-001");

byte[] rawBody =
        "{\"quantity\":2,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);

var signed = fixture.sign(
        "POST",
        URI.create("https://api.example.test/v1/orders?item=7"),
        "application/json",
        rawBody);
```

This style targets **golden-vector/unit tests**, where identical inputs must produce identical signatures. Never repeatedly send a fixed nonce to a server with anti-replay enabled expecting every call to succeed.

In integration tests against a real server, use near-current time and a fresh nonce per request:

```java
HmacClientFixture onlineFixture = new HmacClientFixture(
        "contract-client-v1",
        testSecretBytes,
        Clock.systemUTC(),
        () -> "it-" + UUID.randomUUID());
```

`UUID.randomUUID()` helps avoid collisions in test environments; production systems must define nonce entropy/length requirements, scoping by client/key, and atomic reservation. If the contract requires fixed-length Base64url or a specific entropy source, the fixture must follow that exact rule.

### 6.1. Preventing flaky time-sensitive tests

Common pitfalls:

- Client fixture freezes `Clock` at an old date while sending to a server using wall-clock time: server returns `401` for an expired timestamp.
- CI runs in another timezone and code uses zoneless `LocalDateTime`: timestamps drift.
- Tests call `Thread.sleep()` waiting for nonce TTL: slow and unstable.
- Parallel tests reuse the same nonce and credential: one test unexpectedly triggers replay rejection.

Solutions:

1. Unit tests use `Clock.fixed(...)` and a fake server clock.
2. Integration tests use current time or controllable clocks on both sides.
3. Each test case uses a distinct nonce; only **intentional replay** cases reuse a nonce.
4. Use an atomic in-memory/fake nonce store for unit tests and a real store or Testcontainers in integration tests.
5. Set explicit timeouts for network, Redis, and key store calls; never mask outages as "invalid signature".

## 7. Golden vectors: the independent oracle of the contract

A client fixture is not trustworthy simply because it validates signatures it computed itself. You need **golden vectors** built/verified from an independent implementation and reviewed.

A vector should record:

| Field | Example content |
| --- | --- |
| `vector_id` | `hmac-v1-post-json-001` |
| `contract_version` | `HMAC-v1` |
| `method` | `POST` |
| `raw_target` | `/v1/orders?item=7` |
| `content_type` | `application/json` |
| `body_bytes_utf8` | `{"quantity":2,"currency":"VND"}` |
| `timestamp` | `1795834800` |
| `nonce` | `nonce-vector-001` |
| `test_key_id` | `contract-client-v1` |
| `test_secret` | Test-only secret managed in fixture store |
| `expected_body_sha256_base64` | Digest computed independently by reference signer |
| `expected_canonical_utf8` | Byte-exact, including LF and encoding |
| `expected_signature_base64` | Reviewed reference-signer signature |
| `expected_http_result` | Authentication accepted on test server |

Expected digest/signature values **must actually be computed**; never commit placeholders and treat the golden vector as passing. Non-sensitive fixture data can live in source control, while test secrets need dedicated handling; if a test key is intentionally public as a known-answer vector, ensure it is **never used in any real environment**.

### 7.1. Known-answer test for the HMAC primitive

Alongside full HTTP request vectors, use published HMAC-SHA256 test vectors—such as those in RFC 4231—to prove the algorithm invocation and byte handling are accurate. That alone does not prove HTTP canonicalization.

For an empty body, Base64 SHA-256 has a fixed value:

```text
SHA256(empty_bytes) in Base64:
47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=
```

If two implementations disagree even on the empty-body digest, check Base64 alphabets, padding, and whether one side accidentally hashed the string `"null"` or `"{}"` instead of an empty byte array.

### 7.2. Line endings and encoding

Golden vectors should include cases for:

- LF (`0A`) versus CRLF (`0D 0A`) in canonical strings.
- UTF-8 with Vietnamese diacritics/emojis in raw bodies.
- Percent-encoded paths and queries.
- Headers with whitespace, differing casing, and multiplicity per policy.
- Empty bodies, JSON with whitespace, and binary bodies.
- Standard Base64 versus Base64url (if supported by contract).

Never rely on `System.lineSeparator()` because running on Windows can emit CRLF when the contract demands LF. Use `"\n"` or byte `0x0A` explicitly per contract.

## 8. Sending requests through a real HTTP client and test server

Client fixtures are most valuable when sending requests over the exact transport used in production. With JDK `HttpClient`:

```java
HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

var signed = onlineFixture.sign(
        "POST",
        URI.create("http://127.0.0.1:" + testPort
                + "/api/orders?item=7"),
        "application/json",
        "{\"quantity\":2}".getBytes(StandardCharsets.UTF_8));

HttpResponse<String> response = http.send(
        signed.toHttpRequest(),
        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(201, response.statusCode());
```

`testPort` comes from the random port of a Spring Boot integration test; the test server must hold the matching key provisioned from the test registry. This example **assumes** the order-creation route returns `201` and uses test data, not a production API.

For contracts signing a public URI behind a proxy, you cannot swap `https://api.example.test/...` for `http://127.0.0.1/...` and assume canonical host/scheme stay unchanged if host or scheme is signed. Separate within the fixture:

- **Public signing target:** the fields the contract requires signing.
- **Transport destination:** the socket/host address the test client connects to.
- **Trusted proxy mapping:** rules forwarding path, host, and scheme from ingress to service.

If the contract signs only raw path/query as in this lesson's example, localhost tests are simpler. If it signs host/scheme, model them explicitly and test HTTP/2 `:authority`, `Host`, or traversal through a real edge.

### 8.1. Tests must not disable security filters

In Spring MVC, `@AutoConfigureMockMvc(addFilters = false)` causes requests to bypass Spring Security; that is not an HMAC contract test. With `WebTestClient`, wire through the security chain or real server rather than invoking a controller directly through a minimal mock.

An end-to-end test must establish evidence that:

- Requests pass through the authentication filter/manager.
- HMAC is verified using the test key from the registry.
- Nonces are reserved per policy.
- Authorization is enforced.
- Controllers never execute when requests are rejected.

## 9. Contract matrix: positive and negative cases

A useful fixture must support valid requests as well as mutations along **exactly one dimension** post-signing.

| Case | Fixture setup | Expectation on protected route |
| --- | --- | --- |
| Happy path | Matching method/path/headers/body and signature, fresh nonce | Authentication accepted; HTTP per endpoint |
| Missing credential | Omit signature or mandatory header | `401` per contract |
| Wrong signature | Alter one byte in signature or canonical signed field | `401`, handler does not run |
| Changed method | Sign `POST`, send `PUT` without re-signing | `401` if method is signed and route is valid |
| Changed path | Sign `/orders/42`, send `/orders/43` without re-signing | `401` if path is signed |
| Changed query | Sign `view=short`, send `view=full` without re-signing | `401` if query is signed |
| Changed Content-Type | Alter signed header value after signing | `401` if header is signed |
| Changed body | Sign body A, send body B with same method/path | `401` if raw body is signed |
| Header name casing | Change `Content-Type` to `content-type` | Accepted if HTTP/contract treats them equivalently |
| Duplicate auth header | Two `X-Signature` or `X-Key-Id` headers | Ambiguity rejected per contract |
| Malformed Base64 | Signature cannot be decoded | `401`/`400` per contract, never `500` |
| Expired timestamp | Time outside window | Rejected prior to business logic |
| Future timestamp | Exceeds allowed clock skew | Rejected per policy |
| Replay | Resend identical signed request with old nonce | Duplicate rejected |
| Concurrent replay | Two requests with same nonce hitting two replicas | At most one request accepted |
| Active/overlap key | Valid key version and state | Authentication succeeds |
| Revoked key | Validly signed with a disallowed key | Rejected |
| Valid HMAC, missing authority | Valid credential lacking policy permission | `403`, never labeled signature mismatch |
| Valid HMAC, sufficient authority | Credential holds required scope | Business response succeeds |
| Key/nonce store outage | Dependency cannot verify | Fail closed, appropriate `5xx`; never bypass |
| Proxy rewrite | Signed public target through gateway | Outcome matches canonical contract; never try multiple targets |

Do not assert that **every** negative HTTP request must return `401`. A raw URI rejected by a firewall may return `400` before the verifier; an oversized body may return `413`. To prove signatures bind path/method, pick **two valid routes within the same HMAC-protected scope** and inspect the rejection reason.

## 10. Changed path/body tests: mutate after signing, never re-sign

A common fixture mistake is editing the path and calling `fixture.sign(...)` again. The client then signs the edited path so the server accepts it, meaning the test **does not test** tamper detection.

Correct sequence:

```text
1. Prepare input A.
2. Create SignedRequest A: signature = HMAC(canonical(A)).
3. Alter only one component to B on the outgoing HTTP request.
4. Keep A's timestamp, nonce, key ID, and signature.
5. Ensure A's nonce was never used in another test.
6. Send B, assert authentication rejection before controller.
7. Using a fresh nonce, validly sign B and send B as a positive control.
```

Java example using the dedicated `SignedRequest` helper:

```java
var original = fixture.sign(
        "POST",
        URI.create("http://localhost:" + testPort + "/api/orders/42"),
        "application/json",
        "{\"quantity\":2}".getBytes(StandardCharsets.UTF_8));

HttpRequest changedPath =
        original.tamperUriForTest(
                URI.create("http://localhost:" + testPort
                        + "/api/orders/43"));

// Signature and nonce still belong to /42, while actual request goes to /43.
var response = http.send(
        changedPath,
        HttpResponse.BodyHandlers.discarding());

assertEquals(401, response.statusCode());
```

**Important:** never send the original request first and then send the mutated request with the **same nonce**. Once the nonce is consumed, the server returns `401` for replay, causing the "changed path" test to pass falsely. Keep each case independent or start with a fresh nonce.

For changed bodies, the fixture must permit swapping `byte[]` after signing without recomputing the signature. To verify body binding, keep method/URI/headers/timestamp/nonce intact, replace only the body, and assert mismatch.

### 10.1. Positive control to rule out routing errors

After a changed-path negative test, sign the **new path itself** with a fresh nonce:

```java
var positive = fixture.sign(
        "POST",
        URI.create("http://localhost:" + testPort + "/api/orders/43"),
        "application/json",
        "{\"quantity\":2}".getBytes(StandardCharsets.UTF_8));

var accepted = http.send(
        positive.toHttpRequest(),
        HttpResponse.BodyHandlers.discarding());
```

Assert the expected result per endpoint/test policy. The positive control proves path B exists, uses the same HMAC security chain, and permits this client. If path B returns `404` because no handler exists, a `401`/`404` negative test does not adequately prove path signing.

## 11. Replay, timestamps, and Clock in contract tests

A valid HMAC signature alone cannot stop verbatim request replay. A thorough contract test proves both freshness and nonce semantics.

### 11.1. Sequential replay test

```text
Given:
  - active test key
  - timestamp within window
  - never-used nonce N
  - request R with valid signature

When:
  1. Send R the first time -> accepted
  2. Resend exact same R -> rejected as replay

Then:
  - Only the first reaches the business handler
  - The second produces zero side effects
  - Do not misclassify the second failure as signature mismatch
```

For write APIs, use a no-op endpoint or business fixture with isolated idempotency/database state. Replay nonces and idempotency keys are distinct mechanisms: reusing the same business action with a fresh nonce **does not automatically** prevent duplicate transactions.

### 11.2. Concurrent replay test

Two requests sharing the same credential and nonce arrive nearly simultaneously at separate instances. The replay store must execute an **atomic** operation (e.g., Redis `SET ... NX EX` or an appropriate unique constraint). Tests assert at most one request is accepted; never use racy `exists()` then `set()`.

Carefully distinguish client-side timeouts from server-processed requests: if the connection drops after the nonce was reserved, the client must not blindly reuse that nonce on retry. Fixtures should track observed outcomes rather than assuming a timeout means the nonce is unclaimed.

### 11.3. Timestamp boundaries

With a controllable server clock, test instants near boundaries:

- Just inside the allowed window.
- Just outside the allowed window.
- Future timestamps exceeding clock-skew tolerance.
- Malformed strings, overflows, or missing fields.
- Timezone/UTC edge cases.

In integration tests without server clock control, use near-current timestamps and sensible skew bounds. Never write tests that `Thread.sleep()` for minutes; use an injected `Clock` in unit/integration fixtures whenever possible.

## 12. Key rotation and versioned credential testing

The HMAC client fixture should support multiple **test-only** credentials:

```text
test-client-A:
  key-v1: previous_allowed during overlap
  key-v2: current
  key-v0: revoked

test-client-B:
  key-v1: active with read-only authority
```

This is a hypothetical catalog for exercises. Key lifecycles must be enforced by the **server-side credential registry**, never merely declared by the client fixture.

Rotation matrix:

| Key state | Valid signature | Expectation |
| --- | --- | --- |
| Current active | Valid over canonical request | Authentication accepted |
| Previous within overlap | Valid within active window | Accepted if policy permits |
| Revoked | Valid under old secret | Authentication rejected |
| Unknown key ID | Even with client-computed signature | Rejected without leaking key existence |
| Mismatched key/version | Signed with secret B while claiming key ID A | Rejected |
| Switching from v1 to v2 | Re-signed with matching key ID/version | Accepted per new policy |
| V1 after overlap ends | Even though previously accepted | Rejected |

**Never cache "valid key" results indefinitely in tests/servers**: that hides revocation bugs. When testing key rotation, isolate fixtures per version and reset state between runs. Public responses should keep uniform semantics across unknown/revoked/invalid signatures; internal audits may classify more specifically under access control.

### 12.1. Key ID is not identity

A request sending `X-Key-Id: partner-A-v2` does not prove it came from partner A. Only after looking up the key record, verifying the HMAC, and checking freshness/replay may the server assign the principal and authorities. In tests, never call `SecurityContextHolder.setAuthentication(...)` or inject mock authentications as a substitute for real client signing.

## 13. Separating authentication contracts from authorization

Fixtures must allow constructing two requests that **both carry valid HMACs** yet yield different authorization outcomes.

For example, `POST /api/orders` requires authority `orders:create`:

| Post-auth test principal | Credentials and HMAC | Authorization | HTTP |
| --- | --- | --- | --- |
| Writer client | Valid | Has `orders:create` | `201` if business logic succeeds |
| Reader client | Valid | Only `orders:read` | `403` |
| Unknown client | No trusted key | Never reaches authz as valid principal | `401` |
| Writer client, tampered body | Invalid HMAC | Never reaches authz under that credential | `401` |

When testing `403`, **never use an invalid signature**. If credentials fail verification, returning `401` is right and the test never exercises authorization. Fixtures should hold test keys mapped to explicit server authorities, ensuring tests use genuinely signed requests without bypassing the security chain.

For tenant/ownership rules, broad authorities like `orders:read` do not allow reading arbitrary orders. Authorization tests must also span resources across multiple tenants and verify service/resource-layer policies.

## 14. Spring Boot contract tests: fixture layout and assertions

Two primary approaches exist:

### 14.1. Testing the application over real HTTP

Spring Boot integration test on a random port:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HmacClientContractIT {

    @LocalServerPort
    int port;

    @Test
    void validSignedRequestIsAccepted() throws Exception {
        HmacClientFixture fixture = testFixtureWithFreshNonce();

        byte[] body = "{\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        var request = fixture.sign(
                "POST",
                URI.create("http://127.0.0.1:" + port
                        + "/api/orders"),
                "application/json",
                body);

        HttpResponse<Void> response = HttpClient.newHttpClient()
                .send(request.toHttpRequest(),
                        HttpResponse.BodyHandlers.discarding());

        assertEquals(201, response.statusCode());
    }
}
```

`testFixtureWithFreshNonce()` is a test helper loading a test secret from the fixture environment, `Clock.systemUTC()`, and a unique nonce source. The test server must contain the matching test key and an endpoint returning `201`. Never target production write endpoints or unisolated shared test databases.

This tests the **HTTP boundary** and security chain without calling `HmacVerifier` directly. To test invalid signatures, mutate requests via the client fixture and verify services/repositories are never invoked.

### 14.2. MockMvc and WebTestClient

`MockMvc` or `WebTestClient` enables faster Spring Security tests when no gateway is involved. The fixture still supplies signed headers and body:

```java
// Idea: fixture.sign(...) creates SignedRequest.
// Test adapter passes exact body bytes and signed headers into MockMvc.
var signed = fixture.sign("POST", testUri,
        "application/json", exactBody);

mockMvc.perform(post("/api/orders")
        .contentType("application/json")
        .content(exactBody)
        .header("X-Key-Id", signed.keyId())
        .header("X-Timestamp", signed.timestamp())
        .header("X-Nonce", signed.nonce())
        .header("X-Signature", signed.signature()))
        .andExpect(status().isCreated());
```

If the contract signs hostname/scheme, `testUri` must match the origin `MockMvc` populates on the servlet request; otherwise the test may fail because the fixture signed a different URI than the servlet observed. In `WebTestClient`, similarly verify URI normalization and identical body bytes. **Never disable security filters** "to speed up tests".

Include at least one real HTTP test group for raw URIs, content encodings, and proxy/gateway behavior; mock transports do not always faithfully reproduce HTTP/1.1 vs. HTTP/2 or real client encodings.

### 14.3. Assertions on side effects and reason codes

An invalid-signature test should prove:

```text
HTTP status             = 401
authenticated principal = absent
business handler calls  = 0
database side effects   = 0
security reason internal= invalid_signature
```

Reason codes may come from a test audit sink or verifier spy **in test environments only**. Public responses need not announce "unknown key" or "signature mismatch"; avoid turning HTTP authentication into an oracle that helps attackers probe keys.

## 15. Gateway/proxy contract: does the client sign the public or upstream request?

When a gateway rewrites requests, values may change:

```text
Client signed target:   https://api.example.test/v1/orders?item=7
Gateway upstream URL:   http://orders-svc:8080/internal/orders?item=7
```

If the contract signs the **public URI**, the backend verifier behind the gateway must receive sufficient trusted metadata to reconstruct the public target, or verification must happen **at the edge before rewriting**.

RFC 7239's `Forwarded` header can carry `for`, `by`, `proto`, and `host`, yet **has no standard original path/query field**. Headers like `X-Forwarded-Prefix` and `X-Original-URI` are gateway-specific; trust them only if ingress **strips client-supplied values** and the service accepts traffic exclusively from trusted proxies.

The client fixture needs **two test groups**:

1. **Positive proxy contract:** sign public target A, send through gateway, upstream rewrites per permitted configuration, and server verifies successfully.
2. **Negative proxy contract:** sign A, alter public path or signed header to B **after signing**, gateway forwards to B, and server rejects before handler.

Add security tests deliberately sending forged `X-Original-URI` or `X-Forwarded-Host` headers to verify ingress prevents clients from dictating canonical targets. Never alter the verifier to "try public then internal path until a signature matches": a single signature could unintentionally apply to multiple logical targets.

### 15.1. Fixtures must not treat raw proxy headers as authentication proof

A test fixture may deliberately send:

```http
X-Forwarded-Host: trusted.example.test
X-Original-URI: /v1/orders?item=7
```

That is **untrusted request input** when coming directly from a client. Only metadata produced by a controlled proxy may be used per policy. A valid HMAC signature on one request target also never grants permissions on another tenant/resource after gateway routing changes.

### 15.2. Inspecting raw path/query and signed headers in tests

To avoid false positives:

- Capture the actual target arriving at the server via a controlled test-only request capture, **without printing signatures or secrets**.
- Compare the client test's canonical request target against what ingress preserves per contract.
- Test `%2F`, `+`, `%20`, duplicate query keys, and prefix rewrites.
- Test cases where the gateway adds/strips `Content-Type` or `Content-Encoding` if headers/body are signed.
- Across HTTP/2 and HTTP/1.1 conversions, verify host/authority semantics per contract.

A unit test calling the service directly with a manually attached `X-Original-URI` does not prove the gateway trust boundary; run E2E tests through a real gateway or an environment with equivalent sanitization policy.

## 16. Cross-language testing and contract versioning

The long-term goal of fixtures is ensuring Java, JavaScript, Go, Python, or mobile clients produce identical canonical bytes for the same version.

### 16.1. Golden vectors are language-neutral

Every implementation should have a test:

```text
given contract version V and exact input bytes X
when client implementation builds canonical request
then canonical bytes == independently reviewed expected bytes
and HMAC(signature) == independently reviewed expected signature
```

Comparing only "client A generates the same signature as client B" risks both sharing the same buggy library. Always use third-party oracles/golden vectors and test encoding edge cases.

### 16.2. Changing the contract is not changing the key version

You may have:

- `HMAC-v1` signing method/path/headers/body hash.
- `HMAC-v2` adding signed host or changing query rules.
- `key-v3` as a new secret from rotation.

**Contract version and key version are two independent axes.** Tests must verify combinations allowed by server policy, never assuming "key v2 implies canonical HMAC-v2".

During migration:

1. Publish version markers/negotiation rules.
2. Provide golden vectors per version.
3. Run CI contract tests for both old and new clients.
4. Define old-version retirement dates and rotation overlap windows.
5. Never fall back across unbounded canonical formats for an unclear request version.

### 16.3. Binary compatibility does not guarantee wire compatibility

Two SDKs exposing the same `sign(HttpRequest)` method can still produce different signatures if one swaps its JSON serializer or URL encoder. Contract tests must therefore assert against **actual bytes transmitted**, not merely public SDK APIs.

## 17. Protecting test credentials, logs, and fixture data

Client fixtures inevitably hold test secrets and signatures; that is no excuse to leak them into logs or CI artifacts.

Guidelines:

- **Never use production shared secrets** in test vectors, CI, or local developer machines without strict controls.
- Use dedicated test-environment credentials with minimal scope, rotatable/revocable, holding zero access to real data.
- Never log `Authorization`, `X-Signature`, secrets, expected HMACs, PII-bearing raw bodies, or sensitive canonical strings.
- Never place raw key IDs, nonces, request IDs, or paths containing resource IDs into metric labels; use route templates and allowlisted reason codes.
- On test failure, print `vector_id`, differing field name, and status; redact sensitive payloads before emitting CI reports.
- Never commit test config files holding real credentials. If a golden vector intentionally uses a public key, clearly mark it **public test vector only** and ensure it is absent from every real service.
- When testing through a gateway, disable logging full authentication headers/bodies in proxy access logs.
- Reset nonce stores/test databases and isolate credentials across parallel CI jobs; never share nonce namespaces across test runs.

If there is evidence a real secret entered logs or artifacts, follow security incident procedures: restrict access, investigate scope, and **rotate/revoke** the credential. Deleting a log line alone does not guarantee no copy was captured.

## 18. Avoiding pitfalls that make contract tests "false green"

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Client fixture calls the server canonicalizer | Both sides share the same bug | Maintain independent reference/golden vectors |
| Signing a JSON object then serializing again when sending | Raw body bytes diverge | Produce one `byte[]` and use it for both signing and sending |
| Using a fixed nonce across all integration tests | Later requests fail as replays | Distinct nonces; fixed only for vector unit checks |
| Reusing a nonce in changed-path negative test | `401` may stem from replay | Use a fresh isolated nonce and a positive control |
| Editing path then automatically re-signing | No longer a negative test | Mutate requests **after** signing |
| Sending requests to a non-existent route | `404` masks signature validation | Test valid protected routes |
| Asserting only `status != 200` | Fails to distinguish `401`/`403`/`500` | Assert exact stage and zero side effects |
| Testing `403` using an invalid signature | Never reaches authorization | Use valid HMAC credentials lacking permission |
| Mocking security context instead of sending HMAC | Bypasses authentication contract | Send genuinely signed requests through the filter chain |
| Skipping percent-encoding/host/gateway checks | Passes locally, fails in production | Test raw URIs and proxy E2E |
| Using an old wall-clock vector in integration tests | Timestamp expired | Fixed clock on both sides or fresh timestamps |
| Testing on a single local in-memory nonce store | Misses multi-node replay | Shared atomic store, concurrency tests |
| Catching infrastructure errors into generic `401` | Masks key/nonce store outages | Fail closed and return appropriate `5xx` |
| Using a revoked key in positive fixtures | All requests get rejected | Keep active keys for positives, revoked for negatives |
| Printing secrets/headers in failure output | Leaks credentials via CI | Audit and redact via allowlist |
| Letting gateways alter signed request targets arbitrarily | Signature mismatch or route confusion | Define clear canonical targets and trust boundaries |

## 19. Practical exercise: building a client fixture and contract suite for a signed orders API

Consider a Spring Boot service protecting `POST /api/orders` with HMAC-SHA256. The signing contract includes uppercase method, raw path/query, `Content-Type`, SHA-256 of the raw JSON body, Unix epoch seconds, and a nonce. The client sends key ID, timestamp, nonce, and signature in separate headers. The server maintains a key registry with rotation, an atomic Redis nonce store, Spring Security authentication, and `orders:create` authorization. The gateway rewrites the public `/v1` prefix to upstream `/internal` under a trust policy.

### Implementation steps

1. **Write the HMAC-v1 specification:** define every canonical byte line, encoding, LF, query rules, header normalization, body bytes, timestamp/nonce, and Base64 signature.
2. **Create at least five golden vectors:** empty body, Vietnamese JSON, percent-encoded query, header case/whitespace, and binary body. Verify expected values using an independent implementation.
3. **Build `HmacClientFixture`:** inject `Clock`, nonce provider, and test credentials; return immutable signed requests or defensive copies; never log secrets.
4. **Verify the fixture:** compare canonical bytes and signatures against golden vectors; confirm JDK HTTP client sends exact body/path/query.
5. **Build the happy-path suite:** valid HMAC and `orders:create` authority yield the expected business status, with the server receiving exact bytes.
6. **Build the mutation suite:** alter method, path, query, signed header, or body **after signing**, keeping the old signature, and assert authentication rejection with zero handler execution.
7. **Build the freshness suite:** expired/future timestamps, sequential and multi-instance concurrent nonce replays using an atomic nonce store.
8. **Build the credential suite:** current key, overlap key, revoked key, unknown key, mismatched key/version; responses reveal no secret state.
9. **Build the authorization suite:** valid HMAC from a client holding only `orders:read` must return `403` on `POST /api/orders`.
10. **Build the gateway suite:** sign public target and traverse rewrites; test path/host/header spoofing and verify trust boundaries.
11. **Integrate into CI:** run golden vector unit tests frequently, HMAC integration in pipelines, and proxy E2E in suitable environments; isolate nonces/keys/test data per job.
12. **Report clearly:** vector ID, contract version, request/expected status, stage-specific failures, zero server side effects; omit secrets/signatures from reports.

### Completion criteria

The client fixture meets requirements when it:

- Is independent of the production verifier and matches independently verified golden vectors.
- Computes signatures from the **exact HTTP method, URI, signed headers, and transmitted body bytes**.
- Controls `Clock` and nonces for reproducible tests without accidentally triggering replays across cases.
- Proves signature mismatches, timestamp/replay checks, key rotation, and 401/403 separation work accurately.
- Validates gateway rewrites and forwarded metadata under trust boundaries, never accepting one signature for multiple off-contract logical targets.
- Ensures all negative cases produce zero business side effects and leak no shared secrets or sensitive credentials into logs or CI artifacts.

**Conclusion:** A client fixture is an **enforcer of the signing contract from the partner/client side**, not a clone of the server verifier. When validated with independent test vectors and real HTTP traffic, it catches subtle byte-level discrepancies in canonicalization, URIs, headers, bodies, and time, while providing a reliable foundation to test anti-replay, rotation, gateways, and authorization without compromising HMAC security.
