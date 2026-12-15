# Server fixture: building a test server for HMAC authentication contract testing

## 1. What is a server fixture and why is it needed?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, HTTP requests are authenticated with HMAC based on a **shared secret** and a **canonical request** defined by a signing contract. Depending on the API, the contract may bind the method, URI, selected headers, and/or body digest. The server must also verify timestamps/nonces against replay, key lifecycle during rotation, how gateways/proxies forward requests, and **authorization** after authentication.

In the **Contract testing** chapter, the **Server fixture** lesson focuses on a server environment with **controlled data, time, and dependencies** to prove that client and server share the same understanding of the HMAC contract. This fixture is not merely a mock returning hardcoded 200/401 responses: it must execute through the **real verifier and security chain**, while volatile components are replaced by reliable test data.

For example, consider a payment application with endpoint `POST /public/v1/payments?mode=preview&account=A123`. If tests only call `HmacSigner.sign(...)` directly and compare against `HmacSigner.sign(...)`, a bug that drops the query from canonicalization can still leave tests green. A solid server fixture generates requests independently, sends them through the HTTP/security adapter, verifies the principal, and ensures no business side effects occur when requests are rejected.

**Learning objectives:**

1. Design a reproducible server fixture: key store, clock, nonce store, route mapping, HTTP stack, and authorization.
2. Create **golden vectors** with fixed digests and signatures to catch byte/canonicalization discrepancies between SDK and server.
3. Test **401/403/413/503** status responses per contract without leaking secrets or key metadata.
4. Cover concurrent replay, key rotation, proxy rewriting, raw query/body handling, and fail-closed behavior.
5. Know when in-memory fakes suffice and when real Redis, gateway, and databases are needed in integration tests.

> **Distinction:** a *fixture* is the controlled data and infrastructure used to run tests; a *contract* is the HTTP/cryptographic behavior that must remain stable. A fixture that is easy to run yet bypasses the HMAC filter fails to verify the authentication contract.

## 2. Boundaries of a trustworthy server fixture

~~~mermaid
flowchart LR
    C[Test client + golden vectors] -->|Real HTTP request| G[Test gateway if needed]
    G --> S[Real Spring application]
    S --> F[HMAC authentication filter]
    F --> K[Fixture key repository]
    F --> T[Fixture Clock]
    F --> N[Fixture nonce store]
    F --> A[Real authorization policy]
    A --> B[Business handler + spy side effects]
    S --> R[HTTP response + audit events]
~~~

Components that **should remain real** in server contract tests:

- The application's HTTP method/path/query/header/body parser, or an equivalent HTTP adapter within the test scope.
- Canonicalizer, HMAC-SHA256 verifier, header validation, and signature comparison.
- Spring Security filter chain, `Authentication` creation, 401 entry point, and 403 access-denied handler.
- Authorization policies under test (scopes, tenants, route ownership), using key data supplied by the fixture.
- Error-handling mechanisms ensuring filters halt before the business handler when unauthenticated.

Components that **may be replaced by test fixtures** when determinism is required:

| Dependency | Suitable fixture | Limitations to remember |
|---|---|---|
| `Clock` | `Clock.fixed(...)` or controllable clock | All verification code must use the same injected clock |
| Key repository | In-memory map containing key ID, synthetic secret, validity/tenant/authorities | Does not prove latency, invalidation, or consistency of the real secret store |
| Nonce store | Atomic fake, resettable between tests | Does not prove TTL/multi-replica atomicity on real Redis |
| Gateway | Test proxy configured with rewrite/forwarded metadata | Mocked routes do not replace real proxy testing |
| Business service | Spy/fake counting side effects | Does not prove real transactions when a database/message broker is involved |
| Audit/metrics | In-memory sink | Does not prove production log exporter/tracing configuration |

**Principle:** replace *data sources and dependencies*, not the *security decisions under test*. If the test goal is to verify Redis `SET NX PX` nonces or multi-replica key invalidation, you must use the real backend or an equivalent component supporting those semantics.

## 3. Freezing the HMAC contract before writing fixture code

There is no single default canonical HMAC HTTP format across all systems. Examples throughout this lesson assume an `HMAC-V1` version with the following fields:

~~~text
HMAC-V1
<METHOD_UPPERCASE>
<PUBLIC_RAW_PATH>
<PUBLIC_RAW_QUERY_OR_EMPTY>
<KEY_ID>
<TIMESTAMP_UTC>
<NONCE>
<LOWERCASE_HEX_SHA256_OF_EXACT_BODY_BYTES>
~~~

Lines are joined with **LF (0x0A)**, with no trailing LF. The canonical string is UTF-8 encoded before computing HMAC:

~~~text
digest    = lowercaseHex(SHA256(bodyBytes))
canonical = UTF8(joinWithLF(
    "HMAC-V1", method, publicRawPath, publicRawQuery,
    keyId, timestamp, nonce, digest
))
signature = Base64(HMAC-SHA256(secretBytes, canonical))
~~~

In this contract:

- `method` is the actual HTTP method invoked; casing must be consistent.
- `publicRawPath`/`publicRawQuery` represent the public URL **before rewrite**, obtained from a trusted source when requests traverse a gateway.
- Query has **no `?` prefix** in canonical form; an absent query is represented as an empty string in this example.
- `bodyBytes` are the body bytes signed by the client, **not parsed and re-serialized JSON**.
- `keyId`, `timestamp`, and `nonce` are single-valued per header with bounded format and length; disallow newlines/control characters to avoid ambiguity across lines.
- Key states (active/overlap/revoked) and validity periods are determined by the **server**.

If your system additionally signs `Content-Type`, `Host`, body digest headers, or uses sorted canonical queries, you must **update both fixtures and expected vectors** to match your actual contract. Do not treat this lesson as an assertion that every system should sign raw queries.

## 4. A concrete server fixture dataset

Assume the test freezes time at `2026-11-28T10:00:00Z`, with a ±300-second timestamp window, inclusive at both boundaries. One test key is active and one is revoked:

| Key ID | Secret in fixture | State at test time | Principal/authorities |
|---|---|---|---|
| `partner-a-v2` | `test-hmac-secret-for-contract-v1` | Active | `partner-a`, `payments:write` |
| `partner-a-v1` | Another test secret | Revoked | No authorities granted because authentication fails |
| `partner-b-readonly` | Another test secret | Active | `partner-b`, `payments:read` |
| `missing-key` | None | Not found | No principal |

The secrets above are **for testing only**, never to be used in production. When storing fixtures in source control, secrets must be synthetic—never mix in any real partner secrets. Never use an unauthenticated key ID to infer tenant/authorities prior to MAC verification.

**Golden vector values:**

~~~yaml
contract_version: HMAC-V1
method: POST
public_raw_path: /public/v1/payments
public_raw_query: mode=preview&account=A123
key_id: partner-a-v2
timestamp: "2026-11-28T10:00:00Z"
nonce: nonce-001
body_utf8_no_trailing_newline: '{"amount":125000,"currency":"VND"}'
secret_utf8: test-hmac-secret-for-contract-v1
body_sha256_lowerhex: ed6cd11906e5c888e772cfd89895fcf7d069d3cd6f47711466b021ad263f76b1
canonical_utf8_length_bytes: 167
expected_signature_base64: "+Vpc0JjB64J/k+pWdRi7qZgI+P42SqYfMUF4Yn+amJM="
~~~

The digest and MAC values are computed from fixed fixtures; **do not turn them into an out-of-scope external file** in this workflow. Use them as expected values in tests rather than letting server code compute expected values and compare against itself.

### 4.1. Canonical string of the golden vector

~~~text
HMAC-V1
POST
/public/v1/payments
mode=preview&account=A123
partner-a-v2
2026-11-28T10:00:00Z
nonce-001
ed6cd11906e5c888e772cfd89895fcf7d069d3cd6f47711466b021ad263f76b1
~~~

**Note:** the Markdown code fence display includes a newline after the last line on the page; the actual canonical bytes used to compute the expected MAC **contain no trailing newline**. When signing in tests, do not copy the entire fenced block and accidentally introduce CRLF or a trailing LF into the message.

## 5. Fixtures for Clock, keys, and nonces

### 5.1. Clock: freezing time at the server source

Java 17:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock contractClock = Clock.fixed(
        Instant.parse("2026-11-28T10:00:00Z"),
        ZoneOffset.UTC);
~~~

**You must inject `contractClock` into the timestamp verifier itself**, not only into the test request builder. If the HMAC filter continues calling `Instant.now()` or `System.currentTimeMillis()` directly, fixed-time tests become flaky or always return 401 once the golden timestamp leaves the window.

Each boundary test needs a controllable clock without relying on `Thread.sleep`:

~~~text
now = 10:00:00Z; W = 300 seconds
09:55:00Z -> accepted at boundary
09:54:59Z -> expired
10:05:00Z -> accepted at boundary
10:05:01Z -> future
~~~

Do not silently convert timezones, guess formats, or truncate fractional seconds to make a test pass. Timestamp formatting is part of the canonical request, so parser and signer must agree.

### 5.2. Key repository: fixed data with mutable state

A fake key repository can hold immutable records:

~~~java
import java.time.Instant;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public record ContractKey(
        String keyId,
        byte[] secret,
        String principalId,
        Set<String> authorities,
        Instant notBefore,
        Instant notAfter,
        boolean revoked) {
    // Test fixture: in real code avoid exposing mutable secret byte[].
}

public final class FakeContractKeyStore {
    private final Map<String, ContractKey> keys = new ConcurrentHashMap<>();
    private volatile boolean unavailable;

    public void put(ContractKey key) {
        keys.put(key.keyId(), key);
    }

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    public ContractKey findById(String keyId) {
        if (unavailable) {
            throw new IllegalStateException("KEY_STORE_UNAVAILABLE");
        }
        return keys.get(keyId); // null = lookup succeeded but key does not exist
    }

    public void clear() {
        keys.clear();
        unavailable = false;
    }
}
~~~

In the real adapter, `null`/not-found leads to credential rejection (typically 401), whereas `KEY_STORE_UNAVAILABLE` leads to a **fail-closed** 503 branch; never translate the exception into "unknown key" and negatively cache it. Revoked or expired keys must be rejected **even if the secret yields a mathematically valid MAC**.

When using a reactive key repository, the fixture should preserve three distinct states: `Mono.just(key)` = found, `Mono.empty()` = not found, and `Mono.error(...)` = unavailable. Never write stubs returning `null` inside a publisher. To test rotation, update records per version and reset state between tests.

### 5.3. Nonce store: atomic fake for single-process tests only

Regular tests can use `ConcurrentHashMap.newKeySet()` to prevent replay within a single JVM:

~~~java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeNonceStore {
    private final Set<String> used = ConcurrentHashMap.newKeySet();
    private volatile boolean unavailable;

    public boolean claimOnce(String verifiedScope, String nonce) {
        if (unavailable) {
            throw new IllegalStateException("NONCE_STORE_UNAVAILABLE");
        }
        // put-if-absent semantics via thread-safe Set.add.
        return used.add(verifiedScope + ":" + nonce);
    }

    public void setUnavailable(boolean value) {
        unavailable = value;
    }

    public void reset() {
        used.clear();
        unavailable = false;
    }
}
~~~

This fake proves that **one process** rejects duplicate nonces during concurrent requests; it **has no TTL** and **does not prove atomicity across replicas**. Tests against real Redis need operations equivalent to `SET key value NX PX ttlMs` and must verify TTL against the timestamp window. For instance, with window `now ± W`, a claimed nonce may need retention for nearly `2W` from the earliest accepted request; a TTL equal to only `W` can be insufficient.

**Mandatory rule:** a nonce is claimed **only after the HMAC signature is valid**. Forged requests carrying another client's `X-Nonce` must not be allowed to burn nonces before authentication succeeds. If the nonce store errors, the server returns an infrastructure error per contract rather than skipping anti-replay.

### 5.4. Business spy: verifying no side effects

A simple counter is a minimal example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class PaymentSpy {
    private final AtomicInteger createCalls = new AtomicInteger();

    public void recordCreatePayment() {
        createCalls.incrementAndGet();
    }

    public int createCallCount() {
        return createCalls.get();
    }

    public void reset() {
        createCalls.set(0);
    }
}
~~~

In integration tests, the spy must be invoked **at the exact point where the handler performs business logic**, not merely exist as an unused context bean. For workflows involving a database, message broker, or downstream API, also assert that no records are written, no events are published, and no payment commands are dispatched when authn/authz fails.

## 6. Java golden-vector test independent of the HTTP server

Golden vectors should be tested on **both producer and server-side verifier**. The Java example below builds canonical/HMAC per the illustrative contract and compares against fixed literal expectations in the fixture. It helps detect regressions in LF handling, raw queries, body encoding, and Base64:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacV1GoldenVectorTest {
    @Test
    void signsFixedCanonicalBytes() throws Exception {
        byte[] body = "{\"amount\":125000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] secret = "test-hmac-secret-for-contract-v1"
                .getBytes(StandardCharsets.UTF_8);

        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        assertEquals(
                "ed6cd11906e5c888e772cfd89895fcf7d069d3cd6f47711466b021ad263f76b1",
                digest);

        String canonical = String.join("\n",
                "HMAC-V1", "POST", "/public/v1/payments",
                "mode=preview&account=A123",
                "partner-a-v2", "2026-11-28T10:00:00Z",
                "nonce-001", digest);

        assertEquals(167,
                canonical.getBytes(StandardCharsets.UTF_8).length);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String actualBase64 = Base64.getEncoder().encodeToString(
                mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));

        assertEquals(
                "+Vpc0JjB64J/k+pWdRi7qZgI+P42SqYfMUF4Yn+amJM=",
                actualBase64);
    }
}
~~~

This is a **computational vector test**; it does not yet verify whether requests pass through the application's HMAC filter. To prevent the same bug from hiding in both test signer and verifier, store vectors computed by an independent implementation and also run server-side conformance checks. The contract across Java clients, other-language SDKs, and the server must agree from **canonical bytes** through MAC output.

### 6.1. How should negative vectors be constructed?

Each negative test must keep all other conditions valid:

~~~text
Golden request R is signed with active secret/key and fresh nonce.

T1: change query, keep signature R            -> 401
T2: change method, keep signature R           -> 401
T3: change path, keep signature R             -> 401
T4: change one body byte, keep signature R    -> 401
T5: change signed header, keep signature R    -> 401
T6: malformed Base64 signature                -> 401 per API
T7: valid signature but nonce already claimed -> 401 replay
~~~

For **T1–T5**, generate the signature for the original request using an **unused nonce**, then mutate **exactly one field** when sending. Do not run a successful original request with the same nonce right before the negative test: otherwise the negative test can fail due to replay instead of catching a signed-field mismatch.

## 7. Injecting fixtures into Spring Security without bypassing the verifier

A Spring test configuration can inject `Clock` and test adapters (the code below is an **integration skeleton**; use your project's actual interfaces/beans):

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
public class HmacServerFixtureConfiguration {
    @Bean
    @Primary
    Clock hmacTestClock() {
        return Clock.fixed(
                Instant.parse("2026-11-28T10:00:00Z"),
                ZoneOffset.UTC);
    }

    @Bean
    FakeContractKeyStore fakeContractKeyStore() {
        return new FakeContractKeyStore();
    }

    @Bean
    FakeNonceStore fakeNonceStore() {
        return new FakeNonceStore();
    }

    @Bean
    PaymentSpy paymentSpy() {
        return new PaymentSpy();
    }
}
~~~

**Important:** merely defining `FakeContractKeyStore` and `FakeNonceStore` does not automatically wire them into the HMAC filter. In a real application, you must provide adapter/`@Primary` beans implementing the **exact repository and nonce store interfaces invoked by the production verifier**, or configure a test profile mapping to those fakes. On test startup, assert that the verifier received the fixture beans, not production stores.

Fixtures must never pre-populate `Authentication` in tests for HMAC requests; annotations like `@WithMockUser` defeat the purpose when testing secret-based authentication. They may be useful for **separate** authorization tests, not HMAC server contract tests.

### 7.1. Setup/teardown lifecycle of a test

~~~text
Before each test:
  set clock = fixed T0
  clear fake key store and nonce store
  seed synthetic keys K1/K2 with policy status
  reset payment spy, audit sink and metrics
  choose fresh test nonce

Execute:
  build request bytes + headers independently
  sign canonical fields per published contract
  send HTTP request through real security chain
  assert status + response headers + security outcome
  assert side effects and nonce claim behavior

After each test:
  clear fake stores and counters
  do not carry secret/nonce state into next test
~~~

If suites run in parallel within **one Spring context sharing fake stores**, resetting between tests can introduce race conditions. Use separate contexts, isolated namespaces, or disable parallelism for stateful test groups. When testing concurrent replay with multiple simultaneous requests, **share state only within that specific test**.

## 8. HTTP contract tests: observing the server like a real client

A test that only calls `HmacVerifier.verify(...)` checks crypto logic, but does not observe HTTP semantics. For a server fixture, use one of these levels:

| Level | Test approach | What it proves |
|---|---|---|
| Pure crypto/vector | JUnit + canonical bytes/synthetic secret | Algorithm, encoding, expected MAC |
| Security-slice integration | `MockMvc`/`WebTestClient` with filter chain enabled | Header parser, authentication, 401/403 responses, handler boundary |
| Real HTTP server | `@SpringBootTest(RANDOM_PORT)` + HTTP client | Container/server adapter, body stream, headers, and wiring |
| Proxy end-to-end | HTTP client → Nginx/Envoy/gateway → service | Route rewrite, forwarded metadata, normalization, and multi-hop behavior |
| Distributed backing stores | ≥2 service replicas + Redis/key store | Atomic nonce claim, revocation propagation, failover |

You do not need to run every level on every commit, but **at least one test must exercise the real filter**. Document coverage explicitly; a `MockMvc` test cannot claim to verify HTTP/2 or production proxy behavior.

### 8.1. HTTP test pattern in Java 17

This is an **integration test skeleton**. Assume the server is running on `localhost:port` with the fixture key, clock, and nonce from the previous section; `sign(...)` is an independent client signer conforming to `HMAC-V1`. Helpers `startServerWithFixture`, `sign`, and `businessSpy` represent project-provided adapters:

~~~java
// HTTP-level JUnit 5 pseudocode: using a real server injected with fixtures.
byte[] body = "{\"amount\":125000,\"currency\":\"VND\"}"
        .getBytes(StandardCharsets.UTF_8);

String path = "/public/v1/payments";
String query = "mode=preview&account=A123";
String nonce = "nonce-success-1";
String timestamp = "2026-11-28T10:00:00Z";

String signature = clientSigner.signBase64(
        "POST", path, query, "partner-a-v2",
        timestamp, nonce, body);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("http://127.0.0.1:" + port + path + "?" + query))
    .header("Content-Type", "application/json")
    .header("X-Key-Id", "partner-a-v2")
    .header("X-Timestamp", timestamp)
    .header("X-Nonce", nonce)
    .header("X-Signature", signature)
    .POST(HttpRequest.BodyPublishers.ofByteArray(body))
    .build();

HttpResponse<String> response =
        HttpClient.newHttpClient()
            .send(request, HttpResponse.BodyHandlers.ofString());
assertEquals(201, response.statusCode()); // Per example API fixture.
assertEquals(1, businessSpy.createCallCount());
~~~

This is an excerpt referencing fixture-provided variables/helpers, **not a standalone JUnit file**. If an endpoint returns 200 rather than 201 under its actual contract, assert the published status code rather than hardcoding 201 across all APIs.

### 8.2. Query tampering: preserving the old signature

~~~java
// In an independent test, nonce has not been used previously.
String nonce = "nonce-query-tamper-1";
String originalQuery = "mode=preview&account=A123";
String changedQuery  = "mode=execute&account=B999";

String signature = clientSigner.signBase64(
        "POST", "/public/v1/payments", originalQuery,
        "partner-a-v2", "2026-11-28T10:00:00Z", nonce, body);

// Actual HTTP request sends changedQuery, while KEEPING originalQuery signature.
HttpResponse<String> response = sendSignedHttp(
        changedQuery, signature, nonce, body);

assertEquals(401, response.statusCode());
assertEquals(0, businessSpy.createCallCount());
// If policy claims nonce after MAC: nonce store has no entry for this nonce.
~~~

Negative tests are only meaningful when timestamp, key, secret, body, and path are all valid, the nonce is fresh, and the endpoint hits the filter. A 401 caused by an expired timestamp or revoked key hides regressions where the query was dropped from canonicalization.

### 8.3. Distinguishing 401 and 403 rejections

Two separate test cases must exist:

**Authentication failure:** invalid body/query signature, non-existent key, nonce replay, or out-of-window timestamp → 401 per API fixture, no valid `Authentication`, no side effects.

**Authorization failure:** key `partner-b-readonly` produces a completely valid MAC but lacks `payments:write`. The server authenticates `partner-b` yet denies the POST action → **403 Forbidden**, no side effects. Never allow possessing a secret key to grant automatic access across every tenant/resource.

HTTP 401 should include `WWW-Authenticate` per contract. If the API defines a custom `HMAC` scheme, e.g., `WWW-Authenticate: HMAC realm="signed-api"`, that is a project convention, not a built-in standard header in every Spring Security setup. Never return expected HMAC, secret, or key existence in error bodies.

## 9. Mandatory contract test table

| Fixture / variant | Expected response/behavior | Component under test |
|---|---|---|
| Golden request, active key, fresh nonce | 2xx/201 per endpoint, exactly one handler call | Full authentication + authorization |
| Missing signature or key ID | 401, handler does not run | Mandatory headers |
| Invalid Base64 signature, oversized, or duplicate headers | 401/400 per contract, no side effects | Parsing, uniqueness, and bounds |
| Wrong secret, preserving method/path/query/body | 401, no key existence leak | MAC verification |
| Body modified by one byte with old MAC | 401, no side effects | Raw body digest |
| Query value modified with old MAC | 401, no side effects | Query binding |
| Query reorder, percent-encoding, duplicate keys | Per raw/canonical query contract | Canonicalization and HTTP parameter pollution |
| Path/method altered after signing | 401 or route-level rejection per contract | Route binding |
| Timestamp outside ±W | 401, no side effects | Freshness |
| Timestamp exactly on boundary | Not rejected merely due to clock | Inclusive/exclusive boundary |
| Nonce resent after accepted request | 401 replay | Anti-replay |
| Revoked/expired key | 401 even when MAC is mathematically valid | Key lifecycle |
| New key active and old key in overlap | Per key validity at test time | Rotation |
| Key store timeout/unavailable | 503, no side effects | Fail-closed, infrastructure error |
| Nonce store unavailable | 503, no side effects | Fail-closed anti-replay |
| Valid MAC with `payments:read` only | 403, no side effects | Authorization |
| Body exceeds limit | 413, no unbounded buffering | Bounded body capture |
| Schema-invalid JSON body with valid MAC | 400/422 per API, does not reach business action | Validation after authn |
| Client-supplied internal original-target header | Does not drive verifier | Proxy trust boundary |
| Gateway rewrites path while preserving signed public target | Valid baseline passes; tampered fails | Contract across proxy |

Each row should include at least one response assertion and one **business side-effect** assertion. For 401/503 cases, internal audit reasons may be inspected in tests, but detailed reasons must not become a public response oracle for clients.

## 10. Replay and concurrency: from fake to real Redis

### 10.1. Sequential replay test

~~~text
Given:
    Valid HMAC with nonce N, timestamp T, key K
When:
    first request using (K, N, T) -> accepted
    second request resending the identical request -> rejected
Then:
    final side-effect count equals exactly one
~~~

An atomic fake `Set.add(...)` suffices to verify that the verifier invokes the nonce store **in the correct order** within one process.

### 10.2. Two-replica test

In an integration environment with Redis/Testcontainers or a production-equivalent store:

~~~text
Service A ─┐
           ├─ concurrently claim same verified-scope + nonce
Service B ─┘
                    |
                    v
              Redis SET NX PX
                    |
                    v
          exactly one claim succeeds
~~~

The test uses a barrier to dispatch concurrent requests **sharing identical signed fields**. Require **at most one** request to execute business logic while the other is blocked as a replay; never use separate `GET` then `SET`. If both requests fail for an unrelated error so neither succeeds, the test must report a fixture error rather than counting "replay protection PASS".

TTL must cover the entire period during which a signature remains acceptable under timestamp policy. Test TTL expiration with a fake clock/real Redis using appropriate time-control test tools; do not write unit tests that sleep for minutes with `Thread.sleep`. A fake without TTL proves single-process logic only, **not expiry or cluster behavior**.

## 11. Key rotation, revocation, and infrastructure failures

The server fixture must control **key state** to test across points in time:

~~~text
T0: K1 = active; K2 = not yet active
T1: K1 and K2 both active during overlap
T2: K1 = revoked; K2 = active
T3: key store unavailable
~~~

Tests:

1. Sign with `K1` at T0 and verify acceptance when endpoint allows.
2. At T1, both valid key IDs per policy can authenticate (each request using a distinct nonce).
3. At T2, a MAC with secret `K1` is still **mathematically valid**, yet must be rejected per revocation policy across all replicas.
4. When the store is unreachable, return 503/fail closed. Never fall back to out-of-policy stale entries or treat timeouts as non-existent keys.

If the system uses **key caching**, updating data in the fake repository may not refresh the cache: that is precisely what must be tested. Test revocation across warm/cold caches, dropped invalidation messages, and revocation propagation latency bounds. A cache TTL alone does not guarantee immediate revocation.

When testing unknown keys, revoked keys, and bad MACs, public responses should be uniform per policy to limit enumeration; internal debug/audit logs must never print secrets, expected MACs, or canonical strings containing sensitive data.

## 12. Gateway/proxy server fixture

A service may pass direct calls yet fail behind an ingress rewrite:

~~~text
Client signed target: POST /public/v1/payments?mode=preview&account=A123
Gateway internal:     POST /payments?mode=preview&account=A123
Server handler:       POST /payments
~~~

If the contract signs the **public target**, the gateway fixture must:

- Faithfully simulate or use real route rewrites, forwarded headers, and TLS termination configs.
- Strip/overwrite **client-supplied internal headers** and secure the gateway-to-service hop (network policy, mTLS/workload identity, or equivalent).
- Convey the signed public target metadata from an authenticated source; the server verifies the mapping between public route and actual handler.
- Verify the body is not parsed and re-serialized by a WAF/proxy if the contract signs raw body bytes.

Key tests:

| Test | What to observe |
|---|---|
| Public path rewritten properly | Golden signature remains accepted |
| Gateway alters signed query | Old signature rejected, no side effects |
| Client sends forged `X-Internal-Public-Target` | Forged metadata cannot fool verifier |
| Percent-encoding, duplicate query | Server and handler share the same canonicalization rules |
| Direct backend call from untrusted network | Blocked by network/mTLS or safely rejected |
| Multiple service replicas behind load balancer | Consistent nonce claims and key revocation |

**Never use an arbitrary original-URI header to "fix" 401s.** If the gateway must transform a signed field, the canonical/delegation contract must handle that transformation explicitly. Fixtures must detect when a signature for operation A is reused on operation B.

## 13. Debugging fixtures without creating false positives

A 401 result alone **is insufficient** to conclude the verifier detected the intended mutation:

- **Old hardcoded timestamp:** verifier uses the real clock, so tests always return 401 before MAC checking.
- **Reused nonce:** negative test fails from replay rejection instead of checking changed query/body.
- **Wrong secret:** every negative test returns 401, even if the verifier dropped the path from canonicalization.
- **Security filter not running:** tests see 2xx from the controller or 403 from another filter.
- **Test signer shares a buggy canonicalizer:** both sides omit the signed query; only an independent golden vector catches it.
- **Proxy normalizes raw query:** test client sends different bytes than expected by fixture; inspect the actual request target received.
- **Testing permissions with a mock principal:** bypasses HMAC yet gets called a "contract authentication test".
- **Fake store wired incorrectly:** test hits production keys/nonces or a different bean, making fixture resets ineffective.
- **Single request with multiple side effects:** asserting HTTP status only while ignoring DB/event counts.

Diagnostic checklist:

1. Print **test vector ID, route ID, outcome category, and safe trace ID**; never log secrets/full signatures/sensitive bodies.
2. Verify which `Clock`, key repository, and nonce store beans the verifier actually uses.
3. Inspect expected canonical bytes against fixed vectors (lengths/hashes in test environments).
4. Confirm the request traversed the HMAC security chain and authn completed **before** the handler.
5. Ensure negative mutations alter **one signed field** while keeping all remaining preconditions valid.
6. When testing through a proxy, compare the signed public target against the actual internal route mapped by a trusted hop.
7. Inspect post-request state: whether the nonce was claimed, side-effect count, and audit reason.

## 14. Server fixture completion criteria

- [ ] Clear versioned canonical contract: method, public URI/query, signed headers, body bytes, encoding, timestamp/nonce.
- [ ] Fixed, independently computed golden vectors including body SHA-256, canonical byte length, and expected HMAC.
- [ ] Fixture controls the server clock; both server verifier and test client use aligned time.
- [ ] Key store seeds active, read-only, revoked, overlap, and unknown keys; no real secrets used.
- [ ] Fake nonce store provides single-process atomic semantics; separate Redis/cluster tests verify TTL and concurrent replay.
- [ ] HTTP tests pass through the **real filter and verifier**, without relying on `@WithMockUser` to fake HMAC.
- [ ] Positive and negative mutation tests cover method/path/query/header/body; mutated fields are never re-signed.
- [ ] Missing/malformed/duplicate headers and oversized bodies are rejected per contract with no side effects.
- [ ] 401 for invalid credentials, 403 for insufficient permissions, 503 for store unavailability; HTTP errors leak no secrets.
- [ ] Key rotation/revocation tested across multiple replicas and stale caches if caching exists.
- [ ] Proxy rewrites, forged metadata, duplicate queries, raw bodies, and route mappings are tested.
- [ ] Every rejected request asserts zero DB records, events, or downstream side effects created.
- [ ] Fixtures reset independently; parallel tests do not interfere with each other's nonces/keys/clocks.
- [ ] Test reports clearly classify **unit/slice/HTTP/proxy/distributed** layers and each layer's limitations.
- [ ] Test logs, metrics, and traces store no secrets, full signatures, or sensitive data.

## 15. Summary

A **server fixture** is the foundation for turning an HMAC contract into reproducible tests. Rather than merely mocking authentication outcomes, keep the **real canonicalizer, verifier, and Spring Security chain**, while controlling the clock, synthetic keys/secrets, nonce state, and business side effects. Golden vectors force client and server to agree on the **exact signed bytes**, while HTTP tests ensure that agreement holds across header parsers, filters, gateways, and authorization.

An effective server fixture not only accepts valid requests, it **rejects for the right reason** when signed data is altered, nonces are replayed, keys are revoked, permissions are lacking, or stores are unavailable. Crucially, **no unauthenticated or unauthorized request ever produces side effects**. That is the contract to defend when upgrading Java/Spring Security, changing gateways, rotating keys, or modifying anti-replay mechanisms.
