# Testing Through a Proxy: Verifying HMAC Across Gateways to Services

## 1. Why Must You Test Through a Proxy?

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, clients sign HTTP requests using HMAC with a **shared secret** and a contract-defined **canonical request**: method, URI, selected headers, and/or body. The server must verify the signature, validate timestamp/nonce against replays, manage key rotation, and distinguish **authentication** from **authorization**.

In the **Gateways and Proxies** chapter, the **Testing Through a Proxy** lesson addresses an integration failure that often surfaces only after deployment: HMAC signatures pass when a client calls the service directly, yet are rejected or misinterpreted when routed through a gateway, reverse proxy, ingress, or service mesh.

The cause usually lies in how proxies handle HTTP requests: rewriting URLs, altering `Host`/scheme, normalizing queries or paths, adding headers, decompressing bodies, translating HTTP/2 to HTTP/1.1, or routing requests to another replica. Tests that invoke only the controller or a mocked verifier cannot observe those transformations.

Objectives upon completing this lesson:

1. Build end-to-end tests spanning **client → proxy/gateway → service → business logic** using the same signing contract as production.
2. Observe the request signed by the client versus the request reaching the service, determining which components may change.
3. Prove **authentication cannot be bypassed** when signatures are invalid, timestamps are out of window, nonces are replayed, or proxy metadata is forged.
4. Test key rotation, a shared nonce store across multiple replicas, and post-authentication access controls.
5. Build a repeatable CI/CD test suite verifying both HTTP responses and business side effects.

> The signing contract below is a **testing example**, not a universal HTTP HMAC standard for every API. Signed fields, encoding, canonicalization, skew, nonce TTL, key policies, and error codes must match your actual contract.

## 2. Architecture and Trust Boundaries to Observe

~~~mermaid
flowchart LR
    A[HMAC-signing test client] -->|HTTPS; public URL| G[Ingress / API gateway]
    G -->|route rewrite + forwarded metadata| P[Reverse proxy / mesh]
    P -->|trusted channel| S[HMAC-verifying service]
    S --> R[(Key store + nonce store)]
    S -->|authenticated principal| Z[Authorization]
    Z -->|authorized| B[Handler + side effects]
    S -->|401 / 413 / 503| X[Rejection response]
    Z -->|403| X
~~~

A test environment must send **at least one real request through a proxy**. You can start with a reverse proxy in Testcontainers/Docker and the backend on an internal port, then extend to real ingress/gateway/service mesh layers in staging.

During testing, distinguish two vantage points:

| Observation point | What to capture for comparison |
|---|---|
| Client, **before signing** | Method, public raw path/query, signed header set, body bytes, key ID, timestamp, nonce, HMAC version |
| Gateway, **before and after rewrite** | Received public request target, internal route mapping, whether body/headers were transformed, next-hop identity |
| Service, **before verification** | Actual internal route, authenticated public-target metadata, actual body bytes, valid header set |
| Service, **after verification** | Authentication outcome, verified client/tenant/authorities, nonce claim result, categorized failure reason |
| Business backend | Whether handler was called, whether records/events/payments were created, whether duplicate calls occurred |

Never log shared secrets, full signatures, payment payloads, or canonical strings holding secrets. To compare body bytes, tests can log SHA-256 digests of **non-sensitive** fixtures alongside request IDs; production should minimize diagnostic logging and restrict log access.

### 2.1. Invariants That Must Hold

1. **Signed-content invariant:** bytes and canonical fields verified by the service must represent the exact request signed by the client per the published contract.
2. **Route invariant:** the signed public route must map strictly to the internal route executing the handler; a signature for operation A must never invoke operation B.
3. **Metadata provenance invariant:** if the service uses a gateway-forwarded original target, that data is trusted only after verifying the issuing hop and blocking client spoofing.
4. **Replay invariant:** across the entire cluster, a valid nonce for a given client/key scope may be claimed per policy only once within the window.
5. **Side-effect invariant:** requests rejected at any security step must never write business records, emit events, or invoke side-effecting dependencies.

If even one invariant fails, a "happy path" HTTP 200 does not prove the integration is secure.

## 3. Preparing the Signing Contract and Shared Test Vectors

Suppose a client sends:

~~~http
POST /public/v1/payments?source=partner&mode=fast HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-a-key-v2
X-Timestamp: 2026-11-28T03:20:00Z
X-Nonce: b30f3ed5-45f2-4626-8370-d35e079472ae
X-Signature: <base64-HMAC-SHA256>

{"amount":125000,"currency":"VND"}
~~~

Assume contract `HMAC-V1` signs **public raw path**, **raw query**, method, key ID, timestamp, nonce, and SHA-256 of the **exact body bytes**. Sample canonical string:

~~~text
HMAC-V1
POST
/public/v1/payments
source=partner&mode=fast
merchant-a-key-v2
2026-11-28T03:20:00Z
b30f3ed5-45f2-4626-8370-d35e079472ae
<lowercase-hex-sha256-of-original-body-bytes>
~~~

Process:

~~~text
bodyHash  = lowercaseHex(SHA256(bodyBytes))
canonical = joinWithLF(
    "HMAC-V1", method, publicRawPath, publicRawQuery,
    keyId, timestamp, nonce, bodyHash
)
signature = Base64(HMAC-SHA256(secretBytes, UTF8(canonical)))
~~~

In test fixtures, pin field order, UTF-8 encoding, percent-encoding rules, duplicate-query handling, control character restrictions, and field lengths. If the contract adds `Content-Type`, `Host`, or other headers, **add them to both client signer and verifier**; tests must confirm the proxy preserves the exact signed representations. In production, version the canonical format so it can evolve without misinterpretation.

**Keep two vector types in the suite:** positive vectors with mock keys/secrets and independently computed expected signatures; negative vectors mutating one signed component at a time **without updating the signature**. Independent computation avoids having the same bug in both client signer and server verifier leave tests green.

### 3.1. Scenario When the URI Is Rewritten

Suppose the gateway performs:

~~~text
CLIENT:
  POST https://api.example.test/public/v1/payments?source=partner&mode=fast

GATEWAY:
  public target = /public/v1/payments?source=partner&mode=fast
  route id      = payments.create.v1
  rewrite path  = /payments

SERVICE:
  actual route  = POST /payments
  signed target = /public/v1/payments?source=partner&mode=fast
~~~

The service must use the **protected signed public target** when verifying HMAC, then bind it to `POST /payments` via a trusted mapping. If the service hashes `/payments` instead, valid requests are rejected. If the service trusts an `X-Original-URI` settable by Internet clients, requests can be misrouted.

## 4. A Test Environment Matching the Real Path

A test harness can include:

- **Test client**: Java `HttpClient`, RestAssured, or another library capable of controlling exact request target/headers/body.
- **Reverse proxy/gateway**: Nginx, Envoy, or the actual API gateway being deployed, running with production-like rewrite and header-forwarding rules.
- **Real service**: Spring MVC or Spring WebFlux application with production HMAC filter and authorization, exposing the backend only on a private test network.
- **Key store**: test keys per client/tenant with active/rotating/revoked states and validity windows.
- **Shared nonce store**: Redis or equivalent atomic backend, plus at least two service replicas to test concurrent replays.
- **Controllable clock**: inject `Clock` into the verifier to generate test timestamps or freeze test time; never use `sleep` to wait for nonce expiration in unit tests.
- **Business spy**: count persisted records, commands, or events and check idempotency keys rather than asserting HTTP status alone.

The Nginx snippet below **illustrates a single test route only**:

~~~nginx
# Test-server snippet only; omits TLS/mTLS/network policy.
location = /public/v1/payments {
    # Original request-target before rewrite.
    proxy_set_header X-Internal-Public-Target $request_uri;
    proxy_set_header X-Internal-Route-Id "payments.create.v1";

    # Change route seen by service to /payments.
    rewrite ^ /payments break;
    proxy_pass http://payment-service:8080;
}
~~~

`$request_uri` in this illustration carries the pre-rewrite public request target; tests must confirm the forwarded value matches the contract. Every gateway has different rewrite, normalization, and forwarding semantics.

**Important:** use `X-Internal-Public-Target` only after ingress strips/overwrites all client-supplied values, subsequent hops are authenticated/protected, and the service cannot be called directly from untrusted networks. A `proxy_set_header` on one route does not replace evaluating all hops, duplicate headers, network policies, and mTLS. Also test direct calls to the backend and forged internal headers. Metadata may require its own gateway signature/assertion if the internal network is not fully trusted.

### 4.1. Three Testing Levels

| Level | Purpose | Limitations |
|---|---|---|
| Unit tests for canonicalizer and HMAC verifier | Verify exact signed bytes, parser errors, signature comparison, clock, and nonce | Do not reflect real proxy behavior |
| Integration tests through a containerized proxy | Catch rewrites, forwarded headers, body transforms, error handling, replica routing | Reflect only the test proxy configuration |
| Production-like staging end-to-end | Verify TLS termination, WAF/ingress, HTTP/2, service mesh, multi-hop, and network policies | Requires controlling test data, mock secrets, and test side effects |

CI should run levels 1 and 2 on every significant change; level 3 runs whenever gateway, mesh, signing contract, or traffic-path configurations change, and prior to release.

## 5. Minimum Test Matrix

The HTTP codes below assume the API uses **401** for HMAC authentication failures, **403** for authenticated principals lacking permission, **413** for oversized payloads, and **503** when verification fails due to key/nonce store outages. **400** may be used for malformed HTTP syntax per contract; do not force every error into 401.

| Category | Case sent through proxy | Expected observation |
|---|---|---|
| Happy path | Sign public path/query properly; gateway rewrites to internal service | Succeeds per API; principal and mapping accurate; business logic runs once |
| Path tampering | Modify signed path while keeping signature | 401, zero side effects |
| Path normalization | Try `//`, `.`, `..`, `%2F`, trailing slash, mixed case | Accepted only when contract and router agree; no route smuggling |
| Query tampering | Modify a query value, reorder keys when signing raw query | 401 if differing from signed raw query |
| Duplicate query | `role=user&role=admin`, empty vs. non-empty query, repeated keys | Parser, canonicalizer, and handler share one meaning; no parameter pollution |
| Host/scheme | Proxy changes public HTTPS/Host to HTTP/internal Host | Signature stays valid if contract omits them; if signed, uses trusted public authority source |
| HTTP version | HTTP/2 externally, HTTP/1.1 internally | Signature valid per published canonical semantics |
| Headers added/removed | Gateway adds `Via`, `X-Forwarded-*`, request ID, drops hop-by-hop headers | Unsigned headers do not break signature; signed headers remain unaltered |
| Duplicate signed headers | Send two `X-Key-Id`/`X-Signature` headers with differing casing | Rejected per contract; never picks arbitrarily by hop |
| Header spoofing | Client sends fake `X-Internal-Public-Target`/route ID | Ingress strips/overwrites; service ignores client value |
| Direct bypass | Call backend port directly with forged forwarded metadata | Blocked by network/mTLS or rejected before business logic |
| Body byte tampering | Change whitespace, JSON field order, newlines, or 1 byte after signing | 401 when signing raw body hash |
| Compression | Gzip/decompress at gateway, convert `Content-Encoding` | Matches contract signing compressed or decompressed bytes; wrong representation rejected |
| Streaming/chunked | Chunked upload with HTTP framing changes across proxy | Independent of chunk sizes if contract signs entity body bytes |
| Oversized request | Body exceeds service limit even if gateway passes it | 413; bounded memory, handler does not run |
| Invalid credential | Unknown key ID, invalid Base64 signature, wrong secret, revoked key | 401; response leaks no internals |
| Timestamp | Expired, too far in future, malformed, clock skew | 401 outside window; accepted at defined boundaries |
| Replay | Same signature/nonce replayed to same or different replica | At most one request passes nonce claim; replay gets 401 |
| Store failure | Key store/nonce store timeout or unreachable | Fail closed, 503 (per API), business logic does not run |
| Rotation | New key active, old key in overlap, old key revoked | Only currently permitted keys succeed |
| Authorization | Valid signature, principal lacks `payments:write` or wrong tenant | 403; zero side effects |
| Retry | Retry write after network error with new nonce and old idempotency key | HMAC valid, yet business effect not duplicated |

For every row, record evidence: HTTP status/headers/body, trace ID, nonce state, and **an assertion that the handler was not called** on all rejection paths. Never "fix" the system by dropping path, body, or nonce checks just to turn tests green.

## 6. Java Example: Generating Signed Requests to Send Through a Proxy

Java 17+ example signing contract `HMAC-V1` from Section 3 with HMAC-SHA256. For this test to pass, fixtures must use the same public raw path/query; signatures must be recomputed only when a test explicitly models a client **intentionally re-signing**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacV1TestSigner {
    private HmacV1TestSigner() {}

    public static String sign(
            byte[] secret,
            String method, String publicRawPath, String publicRawQuery,
            String keyId, String timestamp, String nonce, byte[] body)
            throws GeneralSecurityException {

        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                "HMAC-V1", method, publicRawPath, publicRawQuery,
                keyId, timestamp, nonce, bodyHash);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] signature = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(signature);
    }
}
~~~

JUnit 5 snippet illustrating **sending requests to the proxy's public port**, never directly to the backend port:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class HmacThroughProxyIT {
    // In a real suite, values are supplied by the test harness/containers.
    private final URI proxyBaseUrl = URI.create("http://127.0.0.1:18080");
    private final HttpClient client = HttpClient.newHttpClient();
    private final Clock clock = Clock.systemUTC();
    private final String keyId = "merchant-a-key-v2";
    private final byte[] testSecret =
            "test-secret-is-not-for-production".getBytes(StandardCharsets.UTF_8);

    @Test
    void validSignatureSurvivesProxyRewrite() throws Exception {
        String path = "/public/v1/payments";
        String query = "source=partner&mode=fast";
        String timestamp = Instant.now(clock).toString();
        String nonce = UUID.randomUUID().toString();
        byte[] body = "{\"amount\":125000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);
        String signature = HmacV1TestSigner.sign(
                testSecret, "POST", path, query, keyId, timestamp, nonce, body);

        HttpRequest request = HttpRequest.newBuilder(
                        proxyBaseUrl.resolve(path + "?" + query))
                .header("Content-Type", "application/json")
                .header("X-Key-Id", keyId)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());
        assertEquals(201, response.statusCode());
        // A real suite also asserts 1 payment record and correct route/tenant.
    }
}
~~~

`201` applies only if the test endpoint returns `201 Created`. In a real test suite, read the proxy port dynamically from the test runtime (e.g., Testcontainers mapped port), synchronize or fix the clock with the verifier, seed test keys in the key store, and isolate nonce stores between independent tests.

**Note on wire bytes:** `URI.resolve(...)` and HTTP libraries may auto-normalize certain characters; for edge cases like `%2F`, duplicate queries, `..`, or unusual URLs, use a client/test driver that controls the exact wire request-target and inspect what the proxy receives. Never draw conclusions about canonical paths solely from URL strings before the HTTP library sends them.

### 6.1. Tampering Body While Keeping Signature

After signing body A, send body B to the same endpoint:

~~~java
byte[] bodyA = "{\"amount\":125000}".getBytes(StandardCharsets.UTF_8);
byte[] bodyB = "{\"amount\":125001}".getBytes(StandardCharsets.UTF_8);

String signature = HmacV1TestSigner.sign(
        testSecret, "POST", "/public/v1/payments", "",
        keyId, timestamp, nonce, bodyA);

HttpRequest tampered = HttpRequest.newBuilder(
                proxyBaseUrl.resolve("/public/v1/payments"))
        .header("Content-Type", "application/json")
        .header("X-Key-Id", keyId)
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .POST(HttpRequest.BodyPublishers.ofByteArray(bodyB))
        .build();

HttpResponse<String> response =
        client.send(tampered, HttpResponse.BodyHandlers.ofString());
assertEquals(401, response.statusCode());
// Also assert paymentRepository.count() did not increase.
~~~

This snippet reuses variables and fixtures from the example above. Signing body A and sending body B must fail whenever body hashes are part of the canonical request. Run the same test when the proxy parses/re-serializes JSON or applies gzip; if a modified body is accepted outside the contract, that is a critical bug.

### 6.2. Replaying Across Two Replicas

Sequential tests miss race conditions; fire **two concurrent requests** sharing the same `keyId`, `nonce`, `timestamp`, `signature`, and body bytes at a gateway load-balancing across at least two service replicas:

~~~text
Prepare signed request R with new nonce N.
Send R concurrently via proxy, synchronized by barrier.
Require: exactly one nonce claim succeeds across replicas.
Require: at most one business execution occurs.
Require: all other copies are rejected as replay (401 per contract).
Require: retrying R later inside the validity window is rejected.
~~~

The shared nonce store must provide **atomic insert-if-absent + expiry**, such as Redis `SET key value NX PX ttl`. Checking and then writing in two separate commands fails under concurrency. Similarly, separate in-memory caches on two replicas cannot prevent cross-instance replays.

TTL must span the full duration an accepted request remains eligible. If timestamps are accepted within `now ± W`, a request signed near `now + W` remains valid until `now + 2W`. Never hardcode a TTL of `W` blindly. On store failures, **block the request**; write tests simulating timeouts/unavailability and assert the service returns an appropriate server error.

## 7. Testing Proxy Metadata and Bypass Paths

### 7.1. Externally Forged Headers

Client attempts to send:

~~~http
POST /public/v1/payments HTTP/1.1
X-Internal-Public-Target: /admin/refunds
X-Internal-Route-Id: refunds.create.v1
X-Forwarded-Host: attacker.example
X-Forwarded-Proto: https
~~~

These headers **must not** dictate the canonical target or route when the client is outside the trust domain authorized to supply metadata. Ingress must strip/overwrite internal-only metadata; the service must authenticate hops and validate mappings between public routes, internal routes, and actual handlers.

Tests should cover variants:

- Duplicate headers with differing casing (`X-Internal-Public-Target` and `x-internal-public-target`).
- Multi-valued headers or hops appending/overlaying `Forwarded` and `X-Forwarded-*`.
- Direct calls to backend internal IP/port reachable from untrusted workloads.
- Each proxy hop routing, adding/stripping headers per its own config, and translating HTTP/2 ↔ HTTP/1.1.
- A valid gateway sending a route ID that mismatches the invoked method/path.

If direct backend access bypasses gateway identity checks or injects a client-supplied public target past verification, the test must fail. **An internal IP does not prove a trusted origin**; prefer network policies, mTLS with workload identity, and metadata controls.

### 7.2. Path Normalization and Semantic Request Smuggling

Do not test only "well-formed" URLs. Proxies and backends may interpret the following differently:

~~~text
/public/v1/payments
/public/v1//payments
/public/v1/./payments
/public/v1/a/../payments
/public/v1/%70ayments
/public/v1%2Fpayments
~~~

Tests must verify **on the wire** which request-target reaches the proxy, which representation is signed, which route is selected, and which field the service verifies. If the proxy treats two paths as equivalent while the service does not, enforce a shared normalization contract or reject ambiguous representations. Especially prevent an HMAC valid for route A from being executed by the proxy or controller as route B.

For queries, test duplicate keys, empty queries, `+`/`%20`, Unicode characters, and encoded delimiters. Never parse a query into a map that drops duplicate values before signing while the handler still consumes the remaining value.

## 8. Testing Timestamps, Nonces, Key Rotation, and Permissions

**Timestamp:** inject a `Clock` into the verifier to test exact boundary points `now - W - ε`, `now - W`, `now`, `now + W`, and `now + W + ε` per your contract's boundary definition. Some verifiers use `abs(now - ts) <= W`, others strict inequality; document it upfront and test it. Never rely on wall-clock time in CI when asserting boundary cases.

**Nonce:** test missing, malformed, oversized nonces, same-request replays, cross-replica replays, and recording nonces only after signature validation. A request with a forged signature must never consume a legitimate client's valid nonce. Test nonce scoping by configured client/key so tenant A's nonce does not block tenant B if scoped separately.

**Key rotation:** provision old key `K1` and new key `K2` in fixtures. During overlap, both valid key IDs are accepted per policy; once `K1` is revoked, every request signed with `K1` must fail across **all replicas**, including replicas with caches. Never iterate through an unbounded list of secrets looking for a match.

**Authorization:** create a principal with a valid HMAC lacking `payments:write` or resource ownership. The outcome must be **403** at the authorization layer with zero side effects. A principal with a valid HMAC must never gain privileges merely from self-declared `role=admin`/`tenant-id` headers.

**Retry/idempotency:** if a payment-creation request succeeds but the response drops on the network, the client must generate a fresh timestamp/nonce/signature to retry while keeping a separate idempotency key to prevent duplicate transactions. HMAC nonces provide authentication-layer replay protection, **not** business idempotency.

## 9. Diagnosing Test Failures

When a valid request traverses the proxy and returns 401, compare in order:

1. **Method and public target:** did the client sign `POST /public/v1/payments?…` or `POST /payments`? Did the service read the public target from a verified source? Did the gateway map the route accurately?
2. **Raw query:** were parameter order, encoding, duplicate keys, `?`/empty query preserved per contract?
3. **Headers:** did the gateway alter, merge, re-space, or strip a signed header? Were duplicate headers or unexpected `Forwarded` headers introduced at a hop?
4. **Body:** does the client fixture's hash match the hash of bytes received by the verifier? Did a proxy decompress or re-encode the payload?
5. **Keys/algorithm:** is the key ID active and bound to the right tenant? Do secret, HMAC algorithm, signature encoding, and version match the contract?
6. **Time/replay:** are clock skew, timestamp format, nonce store, and TTL compliant with policy? Did the client accidentally reuse a nonce from an earlier test?
7. **Authorization:** if the signature is valid and the status is 403, inspect authorities and resource ownership rather than modifying HMAC.

In an isolated test environment, log **digests and lengths** of canonical parts alongside fixture IDs for comparison. Never enable logging of canonical strings carrying credentials, bodies, or secrets in production. Propagate the same correlation ID through proxy and service, recording route ID, failure category, verification latency, and nonce-store health; never return secrets, expected MACs, or key-existence details to clients.

### Common Symptoms and Causes

| Symptom | Primary suspect | How to verify |
|---|---|---|
| Direct service 2xx, via gateway 401 | Path/query rewrite or body change | Compare signed public target and actual bytes checked by service |
| Fails only on URLs with `%` or `+` | Percent-decoding/normalization | Test raw URI with a wire-controlling HTTP driver |
| HTTP/1.1 succeeds, HTTP/2 fails | Host/pseudo-header, header folding, or wire-dependent canonicalizer | Compare canonical fields across protocol versions |
| Valid JSON request fails HMAC | Proxy re-serialized body | Compare body byte digests before and after proxy |
| Replay blocked on replica A but passes on B | Local nonce store or non-atomic claim | Run concurrent test across 2 replicas; inspect claim outcome |
| Returns 2xx while Redis is down | Fallback branch bypassing nonce check | Fault injection; assert zero side effects |
| Unexpected 401/403 behavior | Filter ordering, entry point, access-denied handler | Test unauthenticated vs. authenticated under-privileged principals |
| Newly revoked key still works | Uninvalidated key cache or overly long TTL | Test immediate revocation across all replicas |

## 10. Acceptance Criteria in CI and Staging

A "Testing Through a Proxy" suite provides sufficient technical acceptance evidence when:

- [ ] Independent HMAC test vectors exist, including valid signatures and invalid signatures produced by altering each signed field.
- [ ] At least one test runs through a **real running proxy**, using a public route rewritten to an internal route.
- [ ] Evidence confirms preservation or trusted verification of the public target and its mapping to the actual handler.
- [ ] Client-supplied internal headers cannot steer verification; the backend cannot be called directly from untrusted sources.
- [ ] Tricky raw paths/queries, duplicate headers, and HTTP/1.1 ↔ HTTP/2 differences are tested if supported.
- [ ] Signed bodies are not silently altered across the gateway; compression, chunked framing, and size limits are tested per contract.
- [ ] Timestamps, nonces, concurrent cross-replica replays, and nonce/key store outages are tested; store failures fail closed.
- [ ] Key rotation/revocation is tested cluster-wide, rejecting revoked keys.
- [ ] Tests verify valid HMAC lacking authority yields 403, while missing/invalid HMAC yields 401.
- [ ] Every rejection branch asserts **zero side effects** and no secret leakage in responses.
- [ ] Gateway/mesh configurations in tests derive from the same versioned source as production or check for configuration drift.
- [ ] Test logs/metrics pinpoint failures without exposing secrets, signatures, or sensitive bodies.

**Key takeaway:** testing HMAC through a proxy validates both **consistency of the signed request** and **trust boundaries between hops**. A request succeeding directly against a service does not prove security once production rewrites URIs, adds headers, or load-balances across replicas. A rigorous test suite verifies exact canonical bytes per contract, blocks replays and forged metadata, and proves zero business execution whenever authentication or authorization fails.
