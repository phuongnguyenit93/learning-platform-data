# Wrong secret test: testing HMAC when the client uses the wrong shared secret

## 1. Objective of the test

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client sends an HTTP request signed with an HMAC derived from a **shared secret** and a **canonical request**. The canonical request may include the HTTP method, URI/query, signed headers, and a SHA-256 digest of the body according to the contract. On the server side, the key ID is used to look up the right secret and credential status, rebuild the canonical bytes, compare the MAC, check timestamp/nonce for replay protection, and only then establish the authenticated identity. Authorization over tenant, action, and resource is a separate step.

A **Wrong secret test** is a *negative test* designed to prove:

> When a client signs a structurally valid request using a **secret different from the one the server stores for that exact key ID**, the server must reject authentication, not invoke business logic, and not mistakenly fall back to the secret of another key or version.

This seemingly simple property is easy to test poorly. If the request simultaneously lacks a timestamp, uses an already-consumed nonce, alters the body, or provides a non-existent key ID, receiving an HTTP 401 **does not prove** the system detected a *wrong secret*. It only proves some other branch rejected the request.

This lesson belongs to the **Testing HMAC** chapter and focuses on isolating test variables, constructing reliable signed inputs, verifying Spring Security 6 (Servlet/Reactive) behavior, measuring side effects, testing proxies/gateways, key rotation, and dangerous implementation bugs such as secret fallback, authentication caching, or recording nonces before MAC verification.

### Learning outcomes

After this lesson, learners can:

1. Design a `wrong secret` test case with complete **positive controls** and **negative controls**.
2. Keep key ID, client ID, timestamp, nonce, method, URI, headers, and body identical across both comparison branches.
3. Prove HMAC fails due to the **wrong secret**, rather than malformed request signing or parsing.
4. Inspect HTTP responses, `SecurityContext`/Reactor Context, the nonce store, and verify zero business side effects.
5. Test across multiple key versions, clients/tenants, proxy rewrites, gateways, and secret managers.
6. Prevent dependency errors or security misconfigurations from producing misleading test conclusions.

## 2. Threat model: the sender knows the request but lacks the right secret

Suppose the credential registry stores:

| Field | Test value |
| --- | --- |
| `clientId` | `partner-a` |
| `keyId` | `partner-a-k4` |
| `serverSecret` | `test-secret-A-2026` (for testing only) |
| `status` | `ACTIVE` |
| `ownerTenant` | `tenant-a` |
| `allowedAction` | `CREATE_PAYMENT` |

The sender may know the API path, canonical request structure, key ID, timestamp, nonce, and body. None of those values **is the shared secret**. Using secret `test-secret-B-2026`, the sender computes a MAC that is valid **under B**, whereas the server is configured with **A** for that key ID. That MAC must be rejected.

~~~mermaid
sequenceDiagram
    participant C as Test Client
    participant A as Gateway / App
    participant R as Credential Registry
    participant N as Nonce Store
    participant B as Business Handler
    C->>C: Canonical request bytes = C1
    C->>C: Signature = HMAC(secret B, C1)
    C->>A: keyId=partner-a-k4 + signature B
    A->>R: Lookup exact partner-a-k4
    R-->>A: ACTIVE + secret A
    A->>A: expected = HMAC(secret A, C1)
    A->>A: Compare expected != signature B
    A-->>C: 401 AUTHENTICATION_FAILED
    Note over N: Do not claim nonce when MAC is invalid
    Note over B: Do not invoke business logic
~~~

This is not a brute-force test and does not need to try millions of secrets. The goal is to **confirm the system always uses the exact secret registered for the key ID** and never skips the MAC comparison step.

## 3. What must be held constant?

If multiple variables change at once, a negative result loses root-cause attribution.

| Property | Correct-secret case | Wrong-secret case | Must match? |
| --- | --- | --- | --- |
| HTTP method | `POST` | `POST` | Yes |
| Raw target | `/api/hmac/payments?currency=VND` | Identical | Yes |
| `X-Client-Id` | `partner-a` | `partner-a` | Yes |
| `X-Key-Id` | `partner-a-k4` | `partner-a-k4` | Yes |
| `X-Tenant-Id` | `tenant-a` | `tenant-a` | Yes |
| `X-Timestamp` | Valid per fixed Clock | Same timestamp | Yes |
| `X-Nonce` | Fresh value, unclaimed | Same value in an **independent fixture** | Yes |
| `Content-Type` | `application/json` | Identical | Yes |
| Raw body | Same byte array | Same byte array | Yes |
| Signing secret | Secret A | **Secret B** | **No** |
| Signature | HMAC(A, canonical) | HMAC(B, canonical) | Different |
| Server key/secret registry | Key K4 → A | Key K4 → A | Yes |
| Expected authentication | Succeeds | **Fails** | Different |

**Watch out for nonce in the positive control:** if you run the success case first against the **same replay store**, the nonce is already claimed; the subsequent wrong-secret case might be rejected due to replay even if the implementation checks steps in the wrong order. To isolate variables, **reset the replay store between the two tests**, create a fresh store per test, or run wrong-secret first with nonce N and then run the positive test with **that same N** to prove the invalid-MAC request did not consume the nonce.

Do not change `X-Key-Id` to a key absent from the registry: that is an **unknown key test**, not a wrong secret test.

## 4. Canonical request and bytes used for signing

An illustrative signing contract can use UTF-8 lines separated by `LF` with no trailing newline:

~~~text
HMAC-REQUEST-V1
POST
/api/hmac/payments?currency=VND
application/json
partner-a
partner-a-k4
tenant-a
2026-11-28T04:00:00Z
2e0fabf6-0e06-4bbc-a3bd-d3f31cb4ee5a
<sha256-hex-of-raw-body>
~~~

The final hash line is only a placeholder, not a precomputed test vector. A real contract must pin down:

- HTTP method and normalization rules.
- Raw path/query, parameter ordering or normalization rules, and percent-encoding.
- Signed headers, duplicate/case/whitespace handling.
- Whether key ID, client ID, tenant, timestamp, and nonce are included in the signature.
- Body bytes or body digest, hex/Base64 format, and charset.
- Line separator `LF`/`CRLF`, trailing newline, and version.
- Signature encoding: raw bytes, hex, or Base64/Base64url.

Any small change in canonical bytes produces a different MAC. Therefore, a test returning 401 after sending a rewritten URI or re-serialized JSON **cannot attribute the failure to a wrong secret**.

### Two complementary test layers

**Layer 1 — Verifier unit tests:** inject concrete canonical bytes and verify HMAC acceptance/rejection by secret. Reduces dependencies on HTTP/proxies.

**Layer 2 — Integration/E2E:** use an **independent** signer or fixed test vectors to sign real HTTP requests; test filter/manager, body buffering, proxy, and nonce. Never let both signer and verifier share the same canonicalization bug and mistake a passing positive test for correctness.

## 5. Conditions for a wrong-secret test to be genuinely meaningful

A credible negative test should demonstrate the following:

1. **Credential exists:** the registry returns secret A for the exact key ID K4.
2. **Credential is allowed:** K4 is ACTIVE, client is enabled, not expired.
3. **Request is fresh:** timestamp falls within the time window; Clock is fixed in unit tests.
4. **Nonce is unused:** no replay record exists for N.
5. **Canonical inputs are controlled:** method, URI, signed headers, and body match identically between both branches.
6. **Wrong-secret signature is genuinely valid under B:** the signer computes the MAC from secret B, rather than sending random bytes or invalid Base64.
7. **Wrong-secret signature differs from MAC under A:** the test asserts this independently if needed.
8. **Server rejects at authentication:** no trusted principal is created, no controller/service is invoked.
9. **Nonce is not claimed before MAC verification:** a wrong-secret request does not cause nonce poisoning.
10. **Positive control using A traverses the exact same verification path:** confirms the route is not misconfigured to "always return 401" or following a mismatched contract.
11. **No fallback:** the server does not try secret K3/K5 or a default secret when K4 mismatches.
12. **HTTP response leaks nothing:** does not expose the secret, expected MAC, key existence/state, or canonical request contents.

For tests involving a gateway, add the condition that **gateway and backend agree on the verification point**, without miscounting the backend rejecting an internal assertion as a client wrong-secret failure.

## 6. HMAC-SHA256 in Java 17: signer for tests

In Java, `javax.crypto.Mac` computes HMAC. Each invocation should instantiate its own `Mac` or manage thread-safety properly; never share a mutable instance across concurrent requests/threads without synchronization.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacTestCrypto {
    private HmacTestCrypto() {}

    static byte[] sign(byte[] secret, byte[] canonical) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(canonical);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HmacSHA256 unavailable", ex);
        }
    }

    static String signBase64(
            byte[] secret, byte[] canonical) {
        return Base64.getEncoder().encodeToString(
            sign(secret, canonical));
    }

    static boolean matches(
            byte[] expected, byte[] received) {
        // Validate length/encoding before calling this method.
        return MessageDigest.isEqual(expected, received);
    }
}
~~~

In a real API, the signature received over HTTP must be decoded using the specified encoding, bounded in length, and rejected if non-canonical. Never call `String.equals` on HMAC strings and assume timing-safe comparison.

**Test fixture note:** secrets A/B in this lesson are **dummy secrets for tests only**. Never copy production keys into source code, snapshot tests, CI output, or error logs. Even in tests, avoid printing secrets in assertions/logs; compare only boolean results or in-memory byte arrays.

## 7. Core unit test: change only the secret, keep canonical bytes fixed

Here is a **complete JUnit Jupiter example focused on cryptographic and nonce checks**. To reduce variables, it uses fixed canonical bytes. In production, the canonical builder and credential registry live in separate components.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class WrongSecretCoreTest {
    private static final byte[] A =
        "test-secret-A-2026".getBytes(StandardCharsets.UTF_8);
    private static final byte[] B =
        "test-secret-B-2026".getBytes(StandardCharsets.UTF_8);

    private static final byte[] CANONICAL = String.join("\n",
        "HMAC-REQUEST-V1",
        "POST",
        "/api/hmac/payments?currency=VND",
        "application/json",
        "partner-a",
        "partner-a-k4",
        "tenant-a",
        "2026-11-28T04:00:00Z",
        "2e0fabf6-0e06-4bbc-a3bd-d3f31cb4ee5a",
        "4c9b5e10f15d5b851780e64c4735225b87fef2ea5f4b60ab0d76f6bf9ef7b5ca"
    ).getBytes(StandardCharsets.UTF_8);

    // Fixed canonical fixture to test secret selection
    // and HMAC comparison in isolation.
    private static final String KEY_ID = "partner-a-k4";

    static final class CountingNonceStore {
        final AtomicInteger calls = new AtomicInteger();
        boolean used;

        boolean claim() {
            calls.incrementAndGet();
            if (used) return false;
            used = true;
            return true;
        }
    }

    static final class FocusedVerifier {
        private final CountingNonceStore nonceStore;

        FocusedVerifier(CountingNonceStore store) {
            this.nonceStore = store;
        }

        boolean verify(
                String keyId,
                byte[] canonicalBytes,
                byte[] clientSignature) {

            // Server registry is faked here:
            // only K4 exists and always holds SECRET A.
            if (!KEY_ID.equals(keyId)) return false;
            byte[] expected =
                HmacTestCrypto.sign(A, canonicalBytes);

            // Nonce must NOT be claimed before signature check.
            if (!MessageDigest.isEqual(
                    expected, clientSignature)) {
                return false;
            }
            return nonceStore.claim();
        }
    }

    @Test
    void wrongSecretIsRejectedWithoutConsumingNonce() {
        CountingNonceStore nonce = new CountingNonceStore();
        FocusedVerifier verifier = new FocusedVerifier(nonce);

        byte[] wrongMac = HmacTestCrypto.sign(B, CANONICAL);
        byte[] correctMac = HmacTestCrypto.sign(A, CANONICAL);

        // Same key ID, same canonical bytes, only secret differs.
        assertFalse(Arrays.equals(wrongMac, correctMac));
        assertFalse(verifier.verify(
            KEY_ID, CANONICAL, wrongMac));

        // Invalid HMAC must not touch the replay store.
        assertEquals(0, nonce.calls.get());

        // Positive control: N was not consumed by wrong-secret.
        assertTrue(verifier.verify(
            KEY_ID, CANONICAL, correctMac));
        assertEquals(1, nonce.calls.get());

        // Replaying the same valid evidence is still blocked.
        assertFalse(verifier.verify(
            KEY_ID, CANONICAL, correctMac));
        assertEquals(2, nonce.calls.get());
    }

    @Test
    void correctSecretWithFreshStoreIsAccepted() {
        CountingNonceStore nonce = new CountingNonceStore();
        assertTrue(new FocusedVerifier(nonce).verify(
            KEY_ID, CANONICAL,
            HmacTestCrypto.sign(A, CANONICAL)));
        assertEquals(1, nonce.calls.get());
    }
}
~~~

**Exact scope:** this fixture tests secret selection, MAC comparison, and nonce claim ordering with a fake store. It **does not yet** verify body SHA-256, timestamp window, ACTIVE/REVOKED credentials, Redis atomicity across nodes, Spring Security, or HTTP. The SHA-256 string in the fixture is a fixed canonical value for unit testing and should not be treated as a digest proven to match a real body. Use integration tests and reference vectors to cover the remaining layers.

No `Clock` is needed in the MAC-only test above because the timestamp is already embedded in the canonical fixture; if the real verifier validates timestamps, inject `Clock.fixed(...)` and keep the request within the window. Do not hardcode a 2026 timestamp into an integration test that later runs against the real system clock.

## 8. Negative controls: wrong secret vs. malformed signature

There are many ways to craft an invalid request, and they exercise **different code paths**:

| Input supplied | Conclusion to draw | Primary wrong-secret test? |
| --- | --- | --- |
| Valid HMAC under secret B, key ID K4 → A | Server uses A and rejects B's MAC | **Yes** |
| Random 32-byte signature | General MAC mismatch | Supplementary, not a replacement |
| Malformed Base64 signature | Parser rejects input | No |
| Missing signature | Missing credentials | No |
| Non-existent key ID | Unknown credential | No |
| Expired timestamp | Freshness failure | No |
| Already-used nonce | Replay failure | No |
| Body differs from signed body | Integrity mismatch | Separate test |
| Proxy rewrites URI outside contract | Canonicalization mismatch | Separate test |
| K4 is REVOKED | Credential state failure | Separate test |
| Secret manager timeout | Dependency unavailable | Separate test |

An identical HTTP `401` status **does not** mean these branches are equivalent. Use descriptive fixture names, such as `wrongSecretButCorrectKeyId`, `malformedBase64`, `wrongKeyId`, `signatureForDifferentBody`.

When the server returns identical public responses to prevent enumeration oracles, use a **test spy/counter or internal outcome enum** in the test environment to distinguish causes, without exposing internal codes in production responses.

## 9. Testing secret lookup: no fallback to another key

During key rotation, the system may contain:

| Credential | Secret in registry | Status |
| --- | --- | --- |
| `partner-a-k3` | Secret K3 | Temporarily ACTIVE during overlap |
| `partner-a-k4` | Secret K4 | ACTIVE |
| `partner-a-k2` | Secret K2 | REVOKED |

When a request declares `X-Key-Id: partner-a-k4`, the verifier must select **specifically K4**. If the client signs with secret K3 or K2 while still claiming K4, the request must be rejected. The verifier must never "try every secret belonging to partner-a until one matches," as doing so can inadvertently keep old or revoked secrets valid.

Dangerous code:

~~~java
// WRONG: allows a request claiming K4 to be signed with K3.
for (Credential candidate : registry.getAllForClient(clientId)) {
    if (verifyHmac(candidate.secret(), canonical, signature)) {
        return authenticated(clientId);
    }
}
~~~

Principled code:

~~~java
Credential credential = registry.findExact(keyId);
if (credential == null || !credential.isActive()) {
    throw new BadCredentialsException("authentication_failed");
}

byte[] expected = hmacSha256(
    credential.secret(), canonicalBytes);
if (!MessageDigest.isEqual(expected, signatureBytes)) {
    throw new BadCredentialsException("authentication_failed");
}

// Only then check timestamp/nonce and build the principal.
~~~

In production code, secret handling must avoid logging and never share mutable `Mac` instances across threads; credential state must be fresh enough to satisfy revocation requirements.

### Key selection test matrix

1. K4 + signature generated by K4 → succeeds with a fresh nonce.
2. K4 + signature generated by K3 → **401**, even though K3 is still ACTIVE.
3. K4 + signature generated by REVOKED K2 → **401**, no fallback.
4. K2 + signature generated by K2 → **401** because key is REVOKED.
5. K4 + signature generated by another client → **401**.
6. K4 + signature generated by K4, but client in signed header tampered → **401**.
7. K4 + secret rotated after client signed → outcome per defined overlap/expiry policy, no guessing.
8. K4 + revoked state newly committed in registry → verification across all nodes must honor freshness guarantees.

**Important:** `wrong secret` and `revoked key` tests must be independent. If K4 is REVOKED, even a signature from K3 is rejected at the state check; that test does not prove secret mismatch checking.

## 10. JUnit tests for key rotation and client isolation

A unit test can inject a fake registry returning the right secret for the key ID and spy on lookups:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.junit.jupiter.api.Test;

class WrongSecretLookupTest {

    interface CredentialRegistry {
        byte[] findSecretByExactKeyId(String keyId);
    }

    interface SignatureVerifier {
        boolean verify(
            String keyId, byte[] canonical, byte[] signature);
    }

    @Test
    void wrongSecretCannotSucceedViaAnotherKeyVersion() {
        byte[] secretK3 =
            "test-secret-K3".getBytes(StandardCharsets.UTF_8);
        byte[] secretK4 =
            "test-secret-K4".getBytes(StandardCharsets.UTF_8);
        byte[] canonical = "unit-canonical"
            .getBytes(StandardCharsets.UTF_8);
        byte[] signatureUsingK3 =
            HmacTestCrypto.sign(secretK3, canonical);

        CredentialRegistry registry =
            mock(CredentialRegistry.class);
        when(registry.findSecretByExactKeyId("partner-a-k4"))
            .thenReturn(secretK4);

        SignatureVerifier verifier = (keyId, bytes, sig) -> {
            byte[] selected =
                registry.findSecretByExactKeyId(keyId);
            if (selected == null) return false;
            return java.security.MessageDigest.isEqual(
                HmacTestCrypto.sign(selected, bytes), sig);
        };

        assertFalse(verifier.verify(
            "partner-a-k4", canonical, signatureUsingK3));
        verify(registry, times(1))
            .findSecretByExactKeyId("partner-a-k4");
        verifyNoMoreInteractions(registry);
    }
}
~~~

This test illustrates **lookup by exact key ID**, and does not replace tests for the real repository, ACTIVE/REVOKED states, or Spring Security logic. Test secrets K3/K4 are for fixtures only; never expose real secrets upon assertion failure.

Another test should place the same signature B under a different `clientId` while keeping `keyId` unchanged; if the MAC is invalid yet the server creates a principal for client B, there is a risk of **identity confusion**. Key IDs must map to known clients/tenants in the registry rather than taking the owner identity from a self-declared header.

## 11. Wrong secret test via Spring Security 6 Servlet

In Spring MVC, an integration test should execute through the **real `SecurityFilterChain`**:

~~~mermaid
flowchart TD
    A["MockMvc HTTP request with keyId=K4"] --> B["HmacAuthenticationFilter"]
    B --> C["Parser + canonical request"]
    C --> D["AuthenticationManager"]
    D --> E["HmacAuthenticationProvider"]
    E --> F["Registry K4 returns secret A"]
    F --> G{"Signature created with secret B?"}
    G -->|Mismatch| H["AuthenticationException"]
    H --> I["AuthenticationEntryPoint"]
    I --> J["401 generic problem response"]
    J --> K["No controller, no nonce claim"]
~~~

Use `@SpringBootTest` + `@AutoConfigureMockMvc` or an integration fixture with real Spring Security filter registration. Do not call controllers directly or use `MockMvcBuilders.standaloneSetup` without the security chain and then conclude the HMAC filter works.

### A MockMvc test skeleton

~~~java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HmacWrongSecretMvcIT {

    @Autowired MockMvc mvc;
    @Autowired IndependentTestSigner signer;

    @Test
    void wrongSecretReturns401() throws Exception {
        String body = "{\"paymentId\":\"pay-101\",\"amount\":250000}";
        String timestamp = "2026-11-28T04:00:00Z";
        String nonce = "nonce-mvc-wrong-secret-001";

        // signer generates signature per contract on the exact
        // request bytes, intentionally using secret B.
        String signature = signer.signWithWrongSecret(
            "POST", "/api/hmac/payments?currency=VND",
            "application/json",
            "partner-a", "partner-a-k4", "tenant-a",
            timestamp, nonce,
            body.getBytes(StandardCharsets.UTF_8));

        mvc.perform(post("/api/hmac/payments")
                .queryParam("currency", "VND")
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Client-Id", "partner-a")
                .header("X-Key-Id", "partner-a-k4")
                .header("X-Tenant-Id", "tenant-a")
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .content(body))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "Cache-Control", "no-store"))
            .andExpect(jsonPath("$.code").value(
                "AUTHENTICATION_FAILED"));
    }
}
~~~

`IndependentTestSigner` is a project-implemented fixture, not a built-in Spring class. A test using a fixed timestamp **works reliably only when `Clock.fixed` is injected into the verifier** or when the timestamp is shifted to a valid time at execution. The project must seed the registry with K4 → secret A, ACTIVE client/tenant, and a clean nonce store. If the app uses a different response format, assertions must follow the **agreed API contract**, not rigid JSON examples.

A matching positive test must use the **same test signer** with secret A and identically structured data. After the wrong-secret test, assert that the nonce store **does not contain N**, the mocked/spied `PaymentService` **was never called**, no DB writes occurred, and no authenticated principal exists.

**Do not** assert only `401`: a request may return 401 due to an expired timestamp, unconfigured filter, duplicate nonce, or a signer signing the wrong URI.

## 12. When and how to verify side effects?

An HMAC wrong secret is an **authentication** failure. It must be blocked **before** any business actions:

- Do not invoke controller handlers requiring authentication.
- Do not write to the DB, emit queue events, or send emails/payments.
- Do not open queries on protected tenant data.
- Do not populate an authenticated `SecurityContext` or reactive principal for that request.
- Do not claim the nonce when the MAC is invalid.
- Do not write the secret or expected HMAC into logs/audits.

Tests can use a service spy:

~~~java
// Mockito assertion example, in a test where a spy is injected
// over the real service or test configuration:
verify(paymentService, never()).createPayment(any());
verifyNoInteractions(paymentEventPublisher);

// For DB tests: assert row count or transaction state
// is unchanged before/after the wrong-secret request.
~~~

One nuance: the authentication filter may **query the credential registry** to retrieve the secret, so `verifyNoInteractions(registry)` is an incorrect assertion. What must not execute are the **business path and replay claim** prior to a valid MAC. If the system must read tenant policy during the authentication stage, distinguish mandatory read-only lookups from unauthorized side effects.

Do not rely solely on HTTP status codes to prove the absence of side effects; verify via mocks/spies, storage fixtures, or audit/event capture.

## 13. Nonce ordering: testing against nonce poisoning

The nonce should be claimed **after the MAC is valid**. If the server claims the nonce before signature comparison, an attacker can submit a predictable or observed nonce with an invalid signature to occupy the slot, causing the legitimate request arriving later to be rejected as a replay.

Critical test flow:

~~~text
Step 1: Replay store does not yet contain nonce N.
Step 2: Send request R with key K4, valid timestamp,
        nonce N, canonical bytes C, signature = HMAC(B,C).
Expect: authentication FAILS, replay store has NOT recorded N.
Step 3: Send request also with K4, N, C, but signature
        = HMAC(A,C) (correct server secret).
Expect: authentication PASSES, atomic claim of N succeeds.
Step 4: Resend the request that PASSED in Step 3.
Expect: authentication FAILS due to replay.
~~~

**Do not run Step 3 before Step 2 against the same replay store** and conclude the server blocked the wrong secret. If the nonce was already consumed earlier, a verifier that checks replay early can still return 401 in both cases and mask the ordering bug.

### HTTP semantics when a nonce is already used

Wrong secret and replay may both return a public `401 AUTHENTICATION_FAILED`, yet should record distinct **internal reason codes**: `SIGNATURE_MISMATCH` and `REPLAY_DETECTED`. Do not expose these codes to unauthenticated callers if doing so creates a credential enumeration oracle.

With distributed backends, mocking the replay store tests only ordering; run E2E tests against a shared atomic store to prove a nonce cannot be accepted twice across multiple gateways/instances.

## 14. Error semantics and preventing secret disclosure

An HMAC API contract may return:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="api"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-741a3"
}
~~~

This is an example of Problem Details extended with `code` and `requestId`. The `WWW-Authenticate: HMAC realm="api"` header should only be used when the system has **defined and published this HMAC scheme/challenge**; it is not a challenge provided automatically by Spring Security.

### What must never be leaked

Never return in HTTP responses or publicly accessible logs:

- Secret A/B or which secret version is ACTIVE.
- Expected MAC, calculated HMAC, or full signature.
- Full canonical request if it contains sensitive query/body data.
- "Key K4 exists, but secret mismatched" or "key revoked" if enumeration must be minimized.
- Stack traces, credential store paths, or Redis connection strings.
- Target tenant or sensitive resource identity before authorization.

Use the same public code `AUTHENTICATION_FAILED` for signature mismatch, non-existent/revoked key, and replay, while internal monitoring/auditing records a bounded `reason` enum.

### 401 is not the same as 403 or 503

| Case | Nature | Suggested HTTP status |
| --- | --- | --- |
| K4 exists ACTIVE, signed with B instead of A | Authentication failed | 401 |
| K4 does not exist | Authentication failed | Similar public 401 |
| Valid HMAC, nonce already used | Authentication failed (replay) | 401 |
| Valid HMAC, lacks permission for tenant B | Authorization denied | 403/404 per policy |
| Secret manager timeout, secret unknown | Dependency unavailable | 503 per policy, fail closed |
| Body exceeds capture limit | Authentication incomplete | 413 |
| Malformed header/base64 | Input/authentication failed | 400 or 401 per contract |

Do not turn "secret manager unavailable" into "wrong secret": the two cases require different operational responses. In particular, when the registry/vault fails, the system **must never fail open** with a default secret or bypass signature checking.

## 15. Spring WebFlux: wrong secret test through the reactive chain

In Spring WebFlux, the request body is a `Flux<DataBuffer>`; authentication uses `ReactiveAuthenticationManager`, `AuthenticationWebFilter`, or a custom `WebFilter` inside `SecurityWebFilterChain`. The principal travels via the **Reactor Context** rather than a Servlet thread-local.

When testing wrong secret:

1. Use `WebTestClient` running through the real reactive filter chain.
2. Signer computes MAC with B for key K4 whose registry entry holds A.
3. If the body is signed, capture and verify over the exact raw bytes, enforcing a byte limit.
4. Ensure the body can be replayed to the handler **only after** authentication succeeds.
5. Expect 401, no controller invocation, and **no nonce claim**.
6. Also run a positive control using A, a fresh nonce, and the same contract.

Test skeleton:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class WrongSecretWebFluxIT {
    @Autowired WebTestClient client;
    @Autowired IndependentTestSigner signer;

    @Test
    void rejectsSignatureFromWrongSecret() {
        String payload = "{\"paymentId\":\"pay-101\"}";
        String timestamp = "2026-11-28T04:00:00Z";
        String nonce = "nonce-webflux-wrong-001";

        String signature = signer.signWithWrongSecret(
            "POST", "/api/hmac/payments",
            "application/json",
            "partner-a", "partner-a-k4", "tenant-a",
            timestamp, nonce,
            payload.getBytes(java.nio.charset.StandardCharsets.UTF_8));

        client.post()
            .uri("/api/hmac/payments")
            .contentType(MediaType.APPLICATION_JSON)
            .header("X-Client-Id", "partner-a")
            .header("X-Key-Id", "partner-a-k4")
            .header("X-Tenant-Id", "tenant-a")
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Signature", signature)
            .bodyValue(payload)
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

As in the MVC example, this requires a project-built signer fixture, injected Clock/registry/nonce, and **no side effects** assertions. Never call `block()` on the request event loop. If the reactive filter catches `AuthenticationException`, classify it accurately without catching downstream controller errors and converting them into 401.

Specifically, `DataBuffer` may use pooled/direct memory; error/cancel tests must verify proper release. A large wrong-secret request must still obey **body-size/concurrency limits**; never buffer unbounded bodies just to fail verification.

## 16. Gateway and proxy: separating wrong secret from canonical mismatch

A request signed by the client on route:

~~~text
External: POST /public/v1/payments?currency=VND
Internal: POST /internal/payments?currency=VND
~~~

If the backend signs/verifies against the internal target while the signer uses the external target, the MAC fails **even when the client uses the right secret**. When testing wrong secret, this mismatch produces **false confidence**: both A and B fail, making it impossible to tell whether secrets are actually being enforced.

### Testing workflow through a proxy

1. Identify the **HMAC verification point**: gateway or backend.
2. Lock down the canonical target: external path/query or internal path/query per contract.
3. With secret A, a valid request must **succeed first through the exact same proxy path**.
4. With the same request signed by B, it must **be rejected** at the designated verifier.
5. Test duplicate signed headers, header normalization, `X-Original-URI` spoofing, and gzip/body transformation.
6. Verify the backend is not called if the gateway already rejected the request, and no direct access path bypasses the gateway.
7. Never trust plaintext `X-Authenticated-Client` or self-declared forwarded headers as proof of valid HMAC.

### Two distinct testing architectures

**Gateway verifies HMAC:** the wrong-secret response must be decided at the gateway. The backend receives identity via mTLS/signed assertion verified for issuer, audience, expiry, and method/target/body binding. Tests must verify the gateway **does not mint an assertion** when the signature uses secret B.

**Backend verifies HMAC:** the gateway forwards strictly per contract; wrong secret must be rejected by the backend. Tests must preserve signed bytes across the proxy and ensure the request is not rewritten outside the contract.

If a proxy ahead of the verifier buffers request bodies, latency measurements will change, but security conclusions must not. A client-supplied `X-Original-URI` header is untrusted unless sanitized by the gateway.

## 17. Multi-tenant: wrong secret must not create permissions

HMAC authenticates a **credential/client**. A client may sign a valid request yet still lack permission to access every tenant. Two test layers must remain independent:

**Authentication negative:** K4 belongs to `partner-a`, server holds secret A; signature is created from B. The request must fail with 401 **before** authorization, without creating a principal or querying tenant data.

**Authorization negative:** K4 with secret A and a fresh nonce, targeting tenant B without a delegated grant. HMAC may be **valid**, yet policy must deny with 403/404 and leak zero data from B.

Do not use wrong-secret tests to prove tenant isolation; they never reach policy evaluation. A system might reject invalid MACs properly while still harboring IDOR vulnerabilities for authenticated clients.

### Protecting client identity

The key ID/credential record must be mapped by the registry to a principal and owner tenant. Do not treat `X-Client-Id` or `X-Tenant-Id` from the request as authenticated identity before HMAC passes. Even if the tenant header is HMAC-signed, that only protects **claim integrity**, not tenant authorization.

In tests, wrong secret **must not** produce an `Authentication` carrying authorities like `ROLE_USER` or `CREATE_PAYMENT` on a dummy principal. Verify via a security context spy in the test harness, and never assign default permissions on failure.

## 18. Testing secret manager and infrastructure failures separately

If the secret manager, credential registry, or replay store is unavailable, the verifier cannot conclude the signature used the wrong secret. That is an **authentication infrastructure failure** or indeterminate result, not wrong-secret evidence.

| Scenario | Reasonable response | Verification |
| --- | --- | --- |
| Registry returns exact K4→A; signature under B | 401 | Wrong secret confirmed |
| Registry reports K4 does not exist | 401 | Unknown key |
| Registry times out returning key | 503 per contract | Fail closed, no fallback |
| Secret manager returns 5xx error | 503 per contract | No default secret used |
| Replay store fails **after valid MAC** | 503 per contract | Never accept without anti-replay |
| Replay store not called because MAC failed | 401 | No nonce poisoning |
| Cache shows ACTIVE but key is REVOKED | Must reject per freshness contract | Do not trust stale cache |
| K4 lookup mistakenly returns secret K3 | 401 on valid K4 MAC or positive test fails | Lookup bug caught |

Do not configure a test fixture where `registry.getSecret()` always throws an exception and then treat `401` as passing. That tests failure mapping, not secret mismatch checking.

Tests may use fault injection to make vault/Redis slow or fail; in that case assert fail closed and alerting, **never** letting the request proceed due to missing data.

## 19. Property-based and mutation testing for wrong secret

Beyond two fixed secrets A/B, multiple distinct secret pairs can be generated **in the test environment**:

- For fixed canonical bytes, `HMAC(secretA, canonical)` must verify when the registry holds A.
- For secret B different from A, B's HMAC is virtually guaranteed to differ from A's HMAC (negligible collision probability), so it must be rejected.
- Flip individual bits of secret A to derive secret B, keeping all other data fixed.
- Vary secret lengths across 16/32/64 bytes in tests; the server must not assume a hardcoded length incompatible with the contract.
- With bytes containing `0x00` or non-UTF-8 byte values, ensure secrets are handled as raw bytes, never passed through `String.trim()`.
- Test Base64url vs. standard Base64 strictly per the contract version; invalid encoding must be rejected by the parser without arbitrary fallback algorithms.

Such tests **must not** pull secrets from production environments or print raw keys to the console. `SecureRandom` can generate test data, and to reproduce failures, store the test seed in CI artifacts or use fixed **non-sensitive** vectors.

### Valuable mutation testing

If you intentionally mutate the verifier to:

~~~java
// Faulty mutation: bypass signature verification.
boolean matches = true;
~~~

the wrong-secret test must **FAIL**, because the request using B is accepted. If you mutate the order to:

~~~java
// Faulty mutation: claim nonce before MAC comparison.
replayStore.claim(keyId, nonce);
boolean matches =
    MessageDigest.isEqual(expectedMac, providedMac);
~~~

then the `wrong secret must not consume nonce` test must **FAIL**. This verifies that tests actually catch dangerous bugs rather than just asserting status codes.

Other mutations tests should catch: always picking a "default secret," trying all old keys, ignoring credential status, skipping nonce/timestamp checks, or creating an authenticated principal despite signature mismatch.

## 20. Extended Wrong secret test matrix

| Test ID | Setup | Key outcome and assertions |
| --- | --- | --- |
| WS-01 | K4 ACTIVE, signed with A | Positive: authentication passes |
| WS-02 | K4 ACTIVE, signed with B | **401; MAC mismatch; no business logic** |
| WS-03 | K4 ACTIVE, signed with B, unused N | Nonce not claimed |
| WS-04 | After WS-03, signed with A using exact same N | Passes; proves no nonce poisoning |
| WS-05 | Replay request signed with A and same N | Replay rejected |
| WS-06 | K4, signed with ACTIVE K3 secret | Fails; no old-key fallback |
| WS-07 | K4, signed with REVOKED K2 secret | Fails; no revoked fallback |
| WS-08 | K2 REVOKED, signed validly with K2 | Fails due to credential state |
| WS-09 | Wrong secret, non-existent key ID | Separate unknown-key test; generic public response |
| WS-10 | Wrong secret, timestamp outside window | Polluted test; fix fixture first |
| WS-11 | Wrong secret, signed body matches raw bytes | MAC mismatch isolated |
| WS-12 | Correct secret, body changed by one byte | Separate integrity mismatch |
| WS-13 | Correct secret, different JSON whitespace | Raw-body contract test |
| WS-14 | Correct secret, URI path rewritten | Canonicalization contract test |
| WS-15 | Wrong secret with duplicate key/signature headers | Header parser rejects ambiguity |
| WS-16 | Wrong secret and malformed Base64 signature | Parser failure, do not misclassify as MAC mismatch |
| WS-17 | Wrong secret in MVC SecurityFilterChain | 401 via entry point; controller never runs |
| WS-18 | Wrong secret in WebFlux SecurityWebFilterChain | 401; no principal, no side effect |
| WS-19 | Wrong secret through public API gateway | Gateway/backend rejects at exact verification point |
| WS-20 | Signed with A through same gateway route | Positive control traverses proxy |
| WS-21 | Gateway strips client-supplied auth assertion | Cannot bypass HMAC |
| WS-22 | Direct backend call with forged headers | Rejected per trust policy |
| WS-23 | Wrong secret during registry timeout | Distinguishes dependency unavailable, never passes mistakenly |
| WS-24 | Wrong secret after key rotation cache update | Selects exact K4 version secret |
| WS-25 | Wrong secret across 2 instances | Consistently rejected |
| WS-26 | Multiple concurrent wrong-secret requests | No nonce recorded; no principal created |
| WS-27 | Wrong secret + target tenant B | Never reaches tenant B authorization/data |
| WS-28 | Correct secret + target tenant B lacking grant | Separate 403/404; authentication passes |
| WS-29 | Wrong-secret response contains expected HMAC | Test **FAILS**, information leak |
| WS-30 | Security logs contain raw secret/signature | Test **FAILS**, information leak |
| WS-31 | Filter registered twice | Detects double authentication/nonce claim |
| WS-32 | Request body exceeds limit | 413/not evaluated, not blamed on wrong secret |
| WS-33 | HMAC filter disabled | Positive/negative probes detect bypass |
| WS-34 | Secret B equals A due to fixture misconfiguration | Precondition assert must FAIL |
| WS-35 | Every request returns 401 due to routing bug | Positive control must FAIL |
| WS-36 | Auth service returns 503 when secret store unavailable | Fail closed, secret not leaked |

This matrix separates **core wrong secret** (WS-01 through WS-04) from easily confused causes (timestamp, replay, parser), framework setups (MVC/WebFlux), gateways, and operations. Not every test needs to run the entire matrix in every unit test; distribute across unit, integration, contract, and E2E tiers.

## 21. Telemetry, auditing, and avoiding oracle-creating tests

Internal metrics can be classified as:

~~~text
hmac.authentication.attempts{result="valid",reason="none"}
hmac.authentication.attempts{result="invalid",reason="signature"}
hmac.authentication.attempts{result="invalid",reason="credential"}
hmac.authentication.attempts{result="invalid",reason="replay"}
hmac.authentication.attempts{result="unavailable",reason="dependency"}
~~~

Do not place `key_id`, `client_id`, `tenant_id`, `nonce`, raw URI, full signature, or exception messages into **metric labels**: high cardinality and data exposure risk. Restricted internal audits may log correlation ID, verifier instance, contract version, key revision, and controlled internal reason, but never shared secrets, expected MACs, or sensitive raw bodies.

### Timing is part of the information surface

Even when returning the same 401 body, processing time for `KEY_NOT_FOUND` vs. `SIGNATURE_MISMATCH` may differ due to registry lookup/crypto. Evaluate against your threat model, apply rate limiting, harmonize handling branches where appropriate, and avoid exposing granular reasons to clients. You cannot claim the entire HTTP/network/database path is "constant-time" solely because `MessageDigest.isEqual` is used.

### Do not load test with real secrets

Use least-privilege test credentials, sandbox routes, and isolated test stores. An invalid-HMAC test suite does not need to hit production payment gateways and verify against live transactions. E2E security probes must stay within authorized scope, apply appropriate rate limits, and avoid corrupting data.

## 22. Practice exercise: a test PASSES yet leaves a vulnerability

A development team wrote:

~~~java
@Test
void wrongSecretIsRejected() throws Exception {
    mockMvc.perform(post("/api/hmac/payments")
            .header("X-Key-Id", "unknown-key")
            .header("X-Signature", "not-base64")
            .content("{\"amount\":123}"))
        .andExpect(status().isUnauthorized());
}
~~~

The test PASSES, and the team concludes "the HMAC verifier rejects wrong secrets." In reality, the system may only be catching unknown keys or malformed signatures before computing HMAC. A bug that skips MAC comparison could still slip through.

Answer the following:

1. Why does the test above fail to test wrong secret?
2. What fixture should replace the key ID and credential registry?
3. How should signature B be generated so it is format-valid yet uses the wrong secret?
4. How must timestamp, nonce, URI/body, and signed headers be controlled?
5. What must the positive control do to prevent an "always-401 false positive"?
6. How do you assert that wrong-secret does not consume the nonce?
7. If the server tries K3 when K4 fails, which test should catch it?
8. Under what conditions do 401, 403, and 503 apply?
9. How should testing across Spring Security filter chains and gateways be structured?
10. What logs/responses must never be disclosed to clients?

**Hint:** Register K4 → A in the registry, use B to sign the **exact same canonical bytes** with a valid timestamp/fresh nonce, and check 401 + no business side effects + no nonce claim. Then sign validly with A using the exact same nonce N on clean state to prove secret mismatch was truly the cause. Add key-version tests, canonical proxy rewrite tests, masked errors, and 503 fail-closed checks.

## 23. Checklist before accepting a Wrong secret test

- [ ] Within `HMAC request authentication` scope; test invokes the real verifier rather than a standalone controller.
- [ ] An existing, ACTIVE key ID maps to **secret A** in the test registry.
- [ ] Wrong-secret signer uses secret B **different from A**, and the test asserts the two MACs differ.
- [ ] Key ID, client, tenant, method, URI/query, signed headers, raw body, timestamp, and nonce are controlled.
- [ ] Timestamp is inside the window; unit tests use `Clock.fixed`, integration tests use a valid clock/fixture.
- [ ] Nonce is unclaimed prior to the negative test; replay store is isolated or properly reset.
- [ ] Signature B has valid format and length; do not substitute random bytes or malformed Base64.
- [ ] Negative request is rejected at the **MAC verification step** with public status/code matching the contract.
- [ ] No authenticated principal, business side effects, or cross-tenant access occurs.
- [ ] Nonce is **not** recorded when signature fails; a positive request with A and the same N succeeds.
- [ ] Positive control using the right secret A runs through the same verifier/route to rule out always-reject bugs.
- [ ] No fallback to secrets of K3/K2 or default secrets when K4 mismatches.
- [ ] Key rotation, revoked key, and disabled client have dedicated tests so they do not pollute the core wrong-secret test.
- [ ] Unknown key, malformed header, expired timestamp, replay, and body tampering have separate tests.
- [ ] For MVC, `MockMvc` traverses `SecurityFilterChain` and entry point; verify 401 and no controller invocation.
- [ ] For WebFlux, `WebTestClient` traverses the reactive security chain; verify context and pooled-body cleanup.
- [ ] For gateways, know the verification point and canonical external/internal URI; test positive A and negative B along the same route.
- [ ] Gateway issues no internal assertion for B-signed requests; backend rejects forged headers.
- [ ] Vault/registry/replay store failures are dependency failures, never treated as wrong secret or fail-open.
- [ ] Public responses/logs never contain shared secrets, expected MACs, stack traces, or sensitive canonical bytes.
- [ ] Metric labels use a bounded allowlist; internal reasons are never exposed over HTTP.
- [ ] Independent test vectors prove canonicalization/encoding; do not rely solely on a shared helper for signer and verifier.
- [ ] Separate coverage exists for concurrency, multi-instance, key rotation/revocation, nonce poisoning, and tenant authorization.
- [ ] CI uses test credentials without reading production secrets; all tests are repeatable without polluting the nonce store.

**A good Wrong secret test requires more than a 401 response.** It must prove the server uses the **exact secret bound to the exact key ID**, rejects signatures created by another secret over the **exact same canonical bytes**, does not claim nonces before MAC validation, creates no principal or side effects, and does not silently fall back across key rotation or gateways. Combined with positive controls, independent test vectors, and full trust-boundary checks, the results provide real assurance for production HMAC systems.
