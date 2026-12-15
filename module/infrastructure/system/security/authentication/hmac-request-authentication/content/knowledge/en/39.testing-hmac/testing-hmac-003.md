# Wrong key ID test in HMAC HTTP request authentication

## 1. Why test a wrong key ID?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client generates an **HMAC** signature from a shared secret and a **canonical request**. The signing contract may include the method, URI/query, selected headers, and the body or body digest. The server looks up the key by identifier (key ID), recomputes the HMAC, checks timestamp/nonce for replay protection, identifies the client/tenant, and then enforces authorization policies.

The key ID is commonly sent in a header such as `X-Key-Id`. It is **not a secret**, yet it is caller-supplied data. A request carrying `X-Key-Id: partner-a-v2` does not prove the sender possesses that key's secret. If the system assigns identity from the key ID before verifying the signature, or tries other keys when the declared ID is wrong, an attacker can trigger wrong-identity attribution, improper access, or undermine key revocation.

The **Testing HMAC** chapter requires a **Wrong key ID test**: verifying how the server responds when the key-lookup field is wrong, non-existent, modified after signing, or no longer permitted for use.

After this lesson, you will be able to:

- Distinguish a **non-existent key ID** from an **existing key ID whose signature was signed with another key's secret**.
- Create controlled negative test cases: method, URI, body, timestamp, and nonce are all valid; only the key ID is wrong.
- Verify the binding between key ID, secret, client ID, and tenant ID after authentication.
- Assert fail-closed behavior: return an authentication error, issue no `Authentication`, execute no business logic, and try no keys outside the contract.
- Write unit tests with JUnit, integration tests with Spring MVC (`MockMvc`), WebFlux (`WebTestClient`), and E2E tests through a gateway/proxy.
- Test key rotation, revocation, duplicate key IDs, retries, and key enumeration risks.

## 2. What role does Key ID play in the signing protocol?

Example registration of three keys:

| Key ID | Registered client | Tenant | Status | Secret (symbolic) |
| --- | --- | --- | --- | --- |
| `reporting-v1` | `partner-reporting` | `tenant-a` | retiring, possibly still valid during overlap | `K_A1` |
| `reporting-v2` | `partner-reporting` | `tenant-a` | active | `K_A2` |
| `fulfillment-v1` | `partner-fulfillment` | `tenant-b` | active | `K_B1` |

The values `K_A1`, `K_A2`, and `K_B1` in the table are symbolic notation only, **not real secrets**.

Normal flow:

```mermaid
flowchart TD
    A["Request + X-Key-Id + X-Signature"] --> B["Validate header and key ID syntax"]
    B --> C["Registry looks up exact key ID\nand key status"]
    C --> D["Canonicalize method, URI,\nheaders/body per contract"]
    D --> E["HMAC using looked-up key's secret"]
    E --> F{"Signature matches?"}
    F -- "No" --> X["Authentication failure\ntypically 401"]
    F -- "Yes" --> G["Timestamp and nonce\nanti-replay"]
    G --> H{"Still valid?"}
    H -- "No" --> X
    H -- "Yes" --> I["Build principal from registry\nclientId, tenantId"]
    I --> J["Authorization: authority,\ntenant/ownership"]
    J --> K["Controller if permitted"]
```

**There is no "if it fails, try other key IDs until one matches" step.** Under a contract requiring an explicit key ID, each request must be verified strictly using the key version matching the supplied ID and allowed by registry policy. If the server tries every stored secret, key ID loses audit meaning, old keys risk remaining accepted outside policy, and client mapping becomes ambiguous.

Key ID is also **distinct from client ID**. During rotation, `reporting-v1` and `reporting-v2` may both belong to `partner-reporting`. Once HMAC passes, identity must come from the **trusted registry**, never from the `X-Client-Id` header or by parsing substrings of the key ID.

## 3. The canonical request contract must bind the key ID

For tests to be meaningful, client and server must share a **byte-level** signing contract, not merely "both use HMAC-SHA-256."

Suppose the API defines a canonical request consisting of exactly six UTF-8 lines, separated by LF (byte `0A`), with no trailing LF:

```text
UPPERCASE_METHOD
RAW_PATH_AND_QUERY
KEY_ID
TIMESTAMP
NONCE
LOWERCASE_HEX_SHA256_RAW_BODY
```

Example signed request:

```http
POST /integrations/orders?source=partner HTTP/1.1
Host: api.example.test
X-Key-Id: reporting-v2
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: test-nonce-001
X-Signature: <base64-hmac>
Content-Type: application/json

{"orderId":"O-17"}
```

In this illustrative contract, key ID is placed on the **third line** of the canonical bytes. `X-Signature` carries the output MAC and is **not** included in the signed string itself. If the application also needs to protect `Content-Type`, `Host`/authority, or business headers, they must be added via a **versioned signing contract**; never allow clients to arbitrarily omit mandatory signed headers.

When the client signs with key `reporting-v2`, the valid computation is:

```text
sigA = Base64(HMAC-SHA256(K_A2, UTF8(canonical(keyId="reporting-v2"))))
```

Next, an attacker or test modifies **only the header** to `X-Key-Id: fulfillment-v1` while keeping `sigA`. The backend must look up `K_B1`, canonicalize with `fulfillment-v1`, and compute:

```text
expectedB = HMAC-SHA256(K_B1, UTF8(canonical(keyId="fulfillment-v1")))
```

The two MACs must mismatch under normal conditions, so the request **must not authenticate**. Also, because key ID is in the canonical bytes, modifying key ID without re-signing is detected even if two key versions were misconfigured with identical secrets — though sharing secrets across clients/tenants should never occur.

**Note:** some other HMAC protocols bind key ID inside a credential scope or separate signing structure rather than line three. Tests must adhere to the **real contract**, while always verifying which key the request is bound to.

## 4. Classifying "wrong key ID" cases

Do not lump every negative test into an arbitrary header string. Different cases exercise different failure paths and goals:

| Test case | Scenario | Primary expectation |
| --- | --- | --- |
| Non-existent ID | `X-Key-Id: unknown-123` | Select no secret; return generic authentication error |
| Valid ID, wrong secret | Header points to B, signature created with secret A | Signature mismatch; grant neither A nor B principal |
| ID altered after signing | Signed under A, then key ID changed to B keeping MAC | Rejected; key ID is bound by contract |
| Missing ID | `X-Key-Id` absent | No fallback to a default key |
| Blank/malformed ID | Blank, oversized, forbidden characters | Reject per policy before deep lookup |
| Duplicate header | Two `X-Key-Id` headers with different values | Reject ambiguous request |
| Revoked key | ID exists in registry but `revoked` | Never use revoked secret to authenticate |
| Not-yet-valid or expired key | Correct ID but outside validity window | Reject per lifecycle policy |
| Valid key belonging to another client | Valid signature under B requesting tenant A resource | Authenticate as B then run authorization for A; never impersonate A |
| Key registry unavailable | Cannot confirm key is active | **Fail closed** with infrastructure error, no fallback |
| Gateway drops/alters ID | Proxy stripping/rewriting signed header | Reject or verify per defined trust boundary |

A valuable test must know **why** it failed. If a request simultaneously uses an expired timestamp, a reused nonce, and a bad signature, a `401` status does not prove the system checks key IDs properly.

## 5. Distinguishing HTTP 401, 403, 400, and 503

| Processing outcome | Common HTTP status | Error scope |
| --- | --- | --- |
| Unknown key ID, wrong version, bad MAC, revoked key | `401 Unauthorized` | Cannot authenticate with valid credentials |
| Missing key ID or signature on an HMAC-protected endpoint | `401 Unauthorized` | Missing authentication proof |
| Invalid HMAC credential/header format | Typically `401` per HMAC auth contract | Credential error, never infer business error |
| Malformed HTTP message syntax | `400 Bad Request` by parser/container | Lower-layer HTTP syntax error |
| Valid HMAC with key B, but client B lacks authority | `403 Forbidden` | Authenticated, lacking permission |
| Valid HMAC accessing another tenant's resource | `403` or `404` per policy | Authorization or resource hiding |
| Key registry or nonce store unreachable | Appropriate server error, typically `503 Service Unavailable` | Unable to complete authentication; fail closed |
| Exceeds request body size limit | `413 Content Too Large` | Resource/size limit, not synonymous with wrong key ID |

For HTTP `401`, the server must respect authentication challenge semantics: `WWW-Authenticate` should match the published scheme. If the API uses a custom HMAC scheme, its challenge syntax must be documented; do not send a `Bearer` challenge on an HMAC-only endpoint.

Never return `200` with `"wrong key"` in the body, never fall back to anonymous with business permissions, and never turn a key-store outage into an unknown-key error if that hides outages from operations.

Public responses should remain consistent, for example:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="integrations"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "INVALID_REQUEST_AUTHENTICATION",
  "requestId": "req-test-42"
}
```

`HMAC` is an illustrative application scheme name that must be documented. Do not return distinct public messages like "`key ID exists`" or "`valid key, bad MAC`". Detailed reason codes belong in **internal audit logs** with restricted access.

## 6. Test fixtures: isolate one variable to avoid false positives

Define two **test-only** clients and keys:

```text
Clock.fixed = 2026-11-28T03:15:00Z

Client A:
  clientId = partner-reporting
  tenantId = tenant-a
  keyId    = reporting-v2
  secret   = A-TEST-SECRET-DO-NOT-USE-IN-PRODUCTION
  status   = ACTIVE
  roles    = [ORDER_READ]

Client B:
  clientId = partner-fulfillment
  tenantId = tenant-b
  keyId    = fulfillment-v1
  secret   = B-TEST-SECRET-DO-NOT-USE-IN-PRODUCTION
  status   = ACTIVE
  roles    = [ORDER_READ, ORDER_CREATE]
```

Conditions for a `wrong key ID` test:

1. **Positive control:** a request signed with A, header A, valid timestamp, fresh nonce, and exact body must authenticate as **client A**.
2. **Negative case:** construct an identical request with key ID header B, **keeping the signature signed by A**. Only one variable differs from the positive control.
3. **Fixed clock:** injecting `Clock` prevents tests from failing accidentally as real wall-clock time advances.
4. **Independent nonces between tests:** reset the store or use a fresh nonce per case. If you send positive first and negative second with the same nonce to the same store, the negative case may be blocked by replay instead of wrong key.
5. **Registry contains both A and B:** confirms the test checks wrong key selection rather than failing simply because B is missing from the registry.
6. **Verify full evidence:** assert `401`, no principal set, controller not invoked, and zero business mutations.

For tests mutating the same request object to "tamper the header," capture the initial signature first and **do not invoke the signer again** after swapping key ID. If the signer is re-invoked with key B, the request may become valid and cease to test tampering.

## 7. Request-signing helper independent of Spring Security

A small JDK-based test signer generates both the positive control and intentional tampering cases. The code below implements the exact six-line contract from section 3, computing SHA-256 over body bytes and Base64 HMAC-SHA-256:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTestSigner {
    private HmacTestSigner() {}

    public static String sign(
            byte[] secret,
            String method,
            String rawPathAndQuery,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) throws GeneralSecurityException {

        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(body);
        String bodyHashHex = HexFormat.of().formatHex(bodyDigest);

        String canonical = String.join("\n",
                method.toUpperCase(java.util.Locale.ROOT),
                rawPathAndQuery,
                keyId,
                timestamp,
                nonce,
                bodyHashHex);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] signature = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(signature);
    }
}
```

The `secret` values in the example are test-only bytes, not production shared secrets. `String.join` appends no trailing LF. For bodyless tests, pass `new byte[0]` instead of `null`, since SHA-256 of an empty body has a well-defined digest.

**Important limitation:** signer and verifier should not rely solely on sharing a single unverified canonicalizer. If both share a URI normalization bug, integration tests can still pass. Add **independent test vectors** with confirmed canonical bytes/expected HMAC to expose such defects.

When an API includes additional signed headers, extend the signer, test vectors, and verifier per the real contract rather than copying this six-line signer and assuming every field is protected.

## 8. Sample verifier: look up exact key, no fallback

To illustrate unit-level testing, assume the registry exposes an API returning keys **currently permitted for use**:

```java
import java.util.Optional;

public interface HmacKeyRegistry {
    // Must check active/retiring allowed/revoked status,
    // client/tenant mapping, and version per policy.
    Optional<UsableHmacKey> findUsable(String keyId);
}

public record UsableHmacKey(
        String clientId, String tenantId, byte[] secret) {
    public UsableHmacKey {
        secret = secret.clone();
    }
    @Override
    public byte[] secret() {
        return secret.clone();
    }
}

public record VerifiedHmacClient(String clientId, String tenantId) {}
```

A simple verifier focused **strictly on key lookup and MAC**, leaving timestamp/nonce to a downstream authentication provider layer:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.regex.Pattern;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacKeyIdVerifier {
    private static final Pattern KEY_ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private final HmacKeyRegistry registry;

    public HmacKeyIdVerifier(HmacKeyRegistry registry) {
        this.registry = registry;
    }

    public VerifiedHmacClient verify(
            String keyId, String signatureBase64,
            String method, String rawPathAndQuery,
            String timestamp, String nonce, byte[] body) {

        if (keyId == null || !KEY_ID.matcher(keyId).matches()
                || signatureBase64 == null) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        // Exactly one lookup using the request's key ID.
        UsableHmacKey key = registry.findUsable(keyId)
                .orElseThrow(() -> new BadCredentialsException(
                        "Invalid HMAC credentials"));

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }
        if (received.length != 32) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        try {
            // HmacTestSigner merely represents how canonical bytes are built;
            // production must use an independent canonicalizer/verifier.
            String expectedBase64 = HmacTestSigner.sign(
                    key.secret(), method, rawPathAndQuery,
                    keyId, timestamp, nonce, body);
            byte[] expected = Base64.getDecoder().decode(expectedBase64);

            if (!MessageDigest.isEqual(expected, received)) {
                throw new BadCredentialsException(
                        "Invalid HMAC credentials");
            }
        } catch (GeneralSecurityException ex) {
            // Crypto provider errors differ from invalid credentials.
            throw new IllegalStateException(
                    "Unable to compute HMAC", ex);
        }
        return new VerifiedHmacClient(
                key.clientId(), key.tenantId());
    }
}
```

**This verifier is for test illustration, not a complete production implementation.** It does not parse multi-value HTTP headers, block replay, check timeouts, or handle infrastructure exceptions per policy, and it calls `HmacTestSigner` to avoid duplicating code. A real implementation must use an independently specified canonicalizer so test code sharing does not mask bugs.

Observe that the verifier only queries `registry.findUsable(keyId)`, computes the MAC with the returned record's secret, and extracts `clientId/tenantId` from that record **after the signature matches**. If no record is found or the MAC fails, no code path "tries all keys."

`MessageDigest.isEqual` is preferred over manual MAC string comparison because it limits content-dependent timing leaks. However, timing differences between an existing-key lookup and a missing-key lookup can still create a request-level oracle; section 12 covers mitigations.

## 9. Unit test: right ID succeeds, wrong ID is rejected

An in-memory `Map` suffices for pure verifier tests. This test fixture assumes Java 17+, JUnit 5, and AssertJ:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;

class WrongKeyIdUnitTest {
    static final String A_ID = "reporting-v2";
    static final String B_ID = "fulfillment-v1";
    static final byte[] A_SECRET =
            "A-TEST-SECRET-DO-NOT-USE-IN-PRODUCTION"
                    .getBytes(StandardCharsets.UTF_8);
    static final byte[] B_SECRET =
            "B-TEST-SECRET-DO-NOT-USE-IN-PRODUCTION"
                    .getBytes(StandardCharsets.UTF_8);

    final HmacKeyRegistry registry = keyId -> Optional.ofNullable(
            Map.of(
                    A_ID, new UsableHmacKey(
                            "partner-reporting", "tenant-a", A_SECRET),
                    B_ID, new UsableHmacKey(
                            "partner-fulfillment", "tenant-b", B_SECRET))
                    .get(keyId));
    final HmacKeyIdVerifier verifier = new HmacKeyIdVerifier(registry);

    static final String METHOD = "POST";
    static final String TARGET = "/integrations/orders?source=partner";
    static final String TIMESTAMP = "2026-11-28T03:15:00Z";
    static final byte[] BODY =
            "{\"orderId\":\"O-17\"}".getBytes(StandardCharsets.UTF_8);

    @Test
    void correctKeyIdAuthenticatesExpectedClient() throws Exception {
        String nonce = "nonce-positive";
        String signature = HmacTestSigner.sign(
                A_SECRET, METHOD, TARGET, A_ID, TIMESTAMP, nonce, BODY);

        VerifiedHmacClient principal = verifier.verify(
                A_ID, signature, METHOD, TARGET, TIMESTAMP, nonce, BODY);

        assertThat(principal.clientId()).isEqualTo("partner-reporting");
        assertThat(principal.tenantId()).isEqualTo("tenant-a");
    }

    @Test
    void wrongButExistingKeyIdCannotAuthenticateAsEitherClient()
            throws Exception {
        String nonce = "nonce-wrong-existing-id";
        String signatureSignedByA = HmacTestSigner.sign(
                A_SECRET, METHOD, TARGET, A_ID, TIMESTAMP, nonce, BODY);

        // Alter only X-Key-Id: A -> B; DO NOT recompute signature.
        assertThrows(BadCredentialsException.class, () -> verifier.verify(
                B_ID, signatureSignedByA,
                METHOD, TARGET, TIMESTAMP, nonce, BODY));
    }

    @Test
    void unknownKeyIdFailsInsteadOfFallingBackToKnownKey()
            throws Exception {
        String nonce = "nonce-unknown-id";
        String signatureSignedByA = HmacTestSigner.sign(
                A_SECRET, METHOD, TARGET, A_ID, TIMESTAMP, nonce, BODY);

        assertThrows(BadCredentialsException.class, () -> verifier.verify(
                "not-registered", signatureSignedByA,
                METHOD, TARGET, TIMESTAMP, nonce, BODY));
    }
}
```

This test only checks MAC and key → client mapping in the sample verifier; timestamp and nonce are treated as canonical inputs and **not yet checked for freshness**. They must be tested further in provider/integration tests. The trio of tests separates the positive control, wrong ID present in the registry, and unknown ID not in the registry.

### 9.1. A test asserting no key fallback

With a mock/spy `HmacKeyRegistry`, the test should assert **a lookup for exactly one key**:

```java
// Mockito pseudocode: registry holds both key A and B.
verify(registrySpy, times(1)).findUsable("fulfillment-v1");
verify(registrySpy, never()).findUsable("reporting-v2");
verifyNoMoreInteractions(registrySpy);
```

This extends `wrongButExistingKeyId...` when replacing the in-memory registry with a Mockito spy. Do not run this assertion on a plain `registry` instance unless it has been wrapped as a spy. Depending on cache design, count lookups at the key-resolver layer with accurate semantics; tests must ensure no fallback path exists even on MAC mismatch.

## 10. Spring MVC integration test with MockMvc

Unit tests do not prove that `X-Key-Id` is parsed properly by the HTTP filter, that the real Spring Security chain executes, that the controller is not called, or that errors return the expected HTTP status. In Spring MVC, use:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class WrongKeyIdMvcTest {
    @Autowired MockMvc mockMvc;

    // Fixture: inject Clock.fixed(...) into HMAC verifier;
    // registry contains two ACTIVE test keys A/B;
    // nonce store is reset or namespaced per test;
    // orderCommandService is a spy to verify zero side effects.

    @Test
    void changingKeyIdAfterSigningReturns401AndDoesNotCreateOrder()
            throws Exception {
        byte[] body = "{\"orderId\":\"O-17\"}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "2026-11-28T03:15:00Z";
        String nonce = "mvc-wrong-key-001";
        String target = "/integrations/orders";

        String signature = HmacTestSigner.sign(
                A_SECRET, "POST", target, A_ID, timestamp, nonce, body);

        mockMvc.perform(post(target)
                .header("X-Key-Id", B_ID) // key ID altered after signing
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isUnauthorized());

        verify(orderCommandService, never()).createOrder(any());
    }
}
```

This is an **illustrative test fixture** example: `A_ID`, `B_ID`, `A_SECRET`, and `orderCommandService` must be declared in the actual test class; `createOrder(...)` represents an application service API, not a Spring API. The spy can be replaced with database/test-event-queue checks confirming no side effects. To ensure the test actually traverses the HMAC verifier, do not set `addFilters = false` and do not pre-populate authentication with `@WithMockUser`.

**Mandatory condition:** if the server's real clock differs from `2026-11-28T03:15:00Z`, the test may return `401` solely from expiry. Inject `Clock.fixed(Instant.parse("2026-11-28T03:15:00Z"), ZoneOffset.UTC)` or generate a timestamp matching the injected clock. The nonce must be fresh and the store in a controlled state.

### 10.1. Add a positive control in the same integration class

To prove the negative case's `401` is not due to a misconfigured security chain, add a **header A + signature A** test with a different nonce, expecting the appropriate authorization outcome. For instance, if `partner-reporting` only holds `ORDER_READ`, use a `GET` endpoint requiring `ORDER_READ` for the positive control, **not** a `POST` requiring `ORDER_CREATE` while expecting `201`.

A negative wrong-key-ID-B test on `POST` might return `401` properly even if client A lacks POST permission; however, a positive control is only meaningful if the endpoint and authorities permit a valid request to succeed.

## 11. WebFlux: testing with WebTestClient

Spring WebFlux uses `WebFilter`/`AuthenticationWebFilter`, `ReactiveAuthenticationManager`, and Reactor `Context` instead of a Servlet `OncePerRequestFilter`. Tests should use `WebTestClient` and ensure the real security chain executes.

Example:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class WrongKeyIdWebFluxTest {
    @Autowired WebTestClient webTestClient;

    @Test
    void wrongExistingKeyIdIsRejected() throws Exception {
        byte[] body = "{\"orderId\":\"O-17\"}"
                .getBytes(StandardCharsets.UTF_8);
        String timestamp = "2026-11-28T03:15:00Z";
        String nonce = "webflux-wrong-key-001";
        String signature = HmacTestSigner.sign(
                A_SECRET, "POST", "/integrations/orders",
                A_ID, timestamp, nonce, body);

        webTestClient.post()
                .uri("/integrations/orders")
                .header("X-Key-Id", B_ID)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", signature)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(body)
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

As with MVC, the snippet relies on test constants/fixtures declared in the class, and `Clock` must be fixed to match the timestamp. If the HTTP stack or test client body semantics transform bytes differently from how the signer computed the digest, the test may fail from body mismatch; confirm the actual transmitted body is the **exact same byte array** that was signed, untransformed.

In a reactive verifier, the key registry and nonce store should expose non-blocking APIs or be isolated off the event loop if a blocking library is unavoidable. Never call `Mono.block()` or manual `subscribe()` inside a `WebFilter`. A wrong key ID must still terminate the publisher with an authentication failure; never allow downstream execution while verification is incomplete.

With sliced `@WebFluxTest`, import/configure `SecurityWebFilterChain`, the converter/manager, and a suitable test registry; a test without the HMAC chain attached does not test the required logic.

## 12. Key enumeration and error timing differences

If the response for a non-existent key ID differs from that for a bad signature, an attacker can enumerate active key IDs. Therefore, return the **same public error message** across invalid-credential scenarios:

```json
{
  "code": "INVALID_REQUEST_AUTHENTICATION",
  "requestId": "req-61b"
}
```

However, identical response bodies **are not enough** to eliminate all side channels:

- Looking up a non-existent ID may return immediately, whereas an existing ID proceeds to HMAC computation; response latencies may differ.
- One branch might emit extra headers or cookies, or use another status code, creating observable differences.
- Key-lookup errors logged verbatim into responses can inadvertently leak key state.
- Rate limits might apply differently to real vs. non-existent key IDs.

Mitigations depend on the threat model: edge rate limiting, attempt throttling, uniform `401` responses and headers, error sanitization, and latency discrepancy monitoring. High-assurance systems against enumeration may consider performing dummy cryptographic work with an unbound dummy key when an ID does not exist to reduce obvious differences, though **never** authenticate with a dummy key and note that perfectly uniform network timing cannot be guaranteed.

Tests should compare response **status, JSON structure, public code, and sensitive headers** between `unknown key ID` and `known key ID + bad MAC`. Timing tests require multiple samples and statistical analysis; avoid brittle assertions like "difference under 1 ms" on shared CI runners subject to jitter.

## 13. Key rotation, revocation, and wrong key ID tests

Two key versions belonging to the same client can both be valid during an overlap window:

```text
reporting-v1 -> partner-reporting / tenant-a / RETIRING (allowed)
reporting-v2 -> partner-reporting / tenant-a / ACTIVE
```

The rotation matrix should cover:

| Request | While overlap allows v1 | After v1 is revoked |
| --- | --- | --- |
| ID v1, signature computed with secret v1 | May authenticate if policy permits | `401` |
| ID v2, signature computed with secret v2 | Authenticates normally | Authenticates normally |
| ID v1, signature with secret v2 | `401` | `401` |
| ID v2, signature with secret v1 | `401` | `401` |
| Non-existent ID, signature with any secret | `401` | `401` |

When a key is revoked, the verifier must check current state per policy and cache invalidation rules. A previously initialized `Mac` object or cached secret **must not bypass** revocation checks. In tests, freeze time and mutate registry state to confirm the exact effective transition point.

If v1 and v2 map to the same client, valid requests must produce the same `clientId` and current authorities; do not synthesize a separate client just because the key ID changed. Never return which key versions exist in external error responses, as that leaks rotation structure.

### 13.1. Race between lookup and revocation

In distributed systems, a request may begin before revocation and finish afterward. Specify the **effective cutoff time** and cache consistency bounds: which in-flight requests may complete, how quickly revocation must propagate, and what happens if the registry temporarily fails.

Concurrency tests should not assume global linearizability unless the contract/registry guarantees it. They must prove, however, that once revocation takes effect per design, new requests cannot authenticate with the old key; and when the registry is unavailable, fail closed rather than using a key indefinitely.

## 14. Parser and duplicate `X-Key-Id`

HTTP header names are matched case-insensitively, whereas the **key ID value** should be an opaque identifier with explicitly specified canonicalization; typically match **the exact value**, without arbitrary lowercasing, trimming, or re-decoding.

Cases to test:

| Client-sent header | Expectation under strict policy |
| --- | --- |
| Missing `X-Key-Id` | `401` |
| Empty `X-Key-Id:` | `401` |
| `X-Key-Id: reporting-v2` | Look up exact `reporting-v2` |
| `x-key-id: reporting-v2` | Same HTTP header name, look up exact value |
| `X-Key-Id: REPORTING-V2` | Differs from `reporting-v2` if ID is case-sensitive |
| Two `X-Key-Id` headers with different values | Reject, never pick first or last arbitrarily |
| Merged header `reporting-v2, fulfillment-v1` | Reject if contract allows only a single ID |
| Oversized ID / disallowed charset | Reject before registry lookup |
| ID containing Unicode disallowed by contract | Reject, do not normalize silently |
| ID containing CR/LF or control characters | HTTP parser/validator must reject; never log verbatim |

In Servlets, `request.getHeader("X-Key-Id")` may return only a single value; when the contract demands **exactly one** value, use `getHeaders(...)` and validate count and format. WebFlux can inspect the list via `exchange.getRequest().getHeaders().get("X-Key-Id")`. Both must account for how gateways merge or split headers before reaching the backend.

Do not assume application code will see every malformed HTTP header, because a gateway or servlet container may reject the request before the filter executes. Test parser/edge behavior over a real network path.

## 15. Testing gateways/proxies and signed key IDs

Suppose the client signs:

```text
POST /public-api/orders?source=partner
X-Key-Id: reporting-v2
```

The gateway rewrites to:

```text
POST /integrations/orders?source=partner
X-Key-Id: reporting-v2
```

Even with the right key ID, the signature can fail if the client signs the **external request-target** while the backend canonicalizes the **internal request-target**. Thus, a wrong key ID test needs a **positive control through the same gateway** to prove the end-to-end canonical contract is aligned.

Variants to test:

- Gateway preserves `X-Key-Id` while rewriting path/Host: HMAC must verify against the defined signing contract, without silently trying multiple canonical variants.
- Gateway strips `X-Key-Id` due to HTTP/1.1 `Connection: X-Key-Id`: backend rejects the request missing evidence, no fallback.
- Gateway merges duplicate headers or changes header-name casing: parser handles name semantics properly and rejects ambiguous values.
- HTTP/1.1 ↔ HTTP/2/HTTP/3: hop-by-hop headers change, yet application-evidence key ID must remain consistent or the request is rejected.
- If the gateway **verifies HMAC itself** and forwards internal identity: the backend must trust only a gateway-protected assertion, never a client-populated `X-Verified-Client`.

**Never log** shared secrets, raw signatures, sensitive bodies, or full canonical requests for debugging. Use request ID/trace ID, route key, contract version, and controlled internal reason codes.

## 16. Testing against authentication/authorization bypass

A wrong-key-ID test that only asserts `401` is necessary but **insufficient**. Confirm that:

1. The HMAC verifier actually ran, rather than the request failing on a route mismatch or a different authentication scheme.
2. No authenticated `Authentication` was constructed and neither A nor B's principal was placed into `SecurityContext`.
3. Business services, repositories, and message publishers produced zero side effects.
4. The nonce was not claimed when the MAC mismatched, if the pipeline verifies MAC before reserving the nonce by design.
5. The registry did not search or try keys other than the declared key ID.
6. Audit events record `auth.failure` with `client_ref=unknown`, never treating an unverified key ID as identity.
7. Responses leak no secrets, expected MACs, valid key lists, or granular failure details.
8. A request **validly signed** under key B still authenticates as B; if B lacks permission on tenant A, return `403` or `404` per authorization policy without "promoting" B to A.

### 16.1. Avoid letting nonce replay mask a wrong-key test

If a test sends a valid request and then alters the key ID while reusing the **same nonce**, depending on nonce scoping, the second request may be rejected for replay before proving key-selection behavior. Use a **fresh nonce** for the negative test, or separately assert step ordering: a MAC mismatch must not record the nonce.

The nonce store must support an **atomic insert-if-absent** operation with a TTL covering the timestamp window, especially with multiple server instances. A concurrency test sending the same nonce with a valid signature must confirm at most one request succeeds; that is an anti-replay test, **distinct** from a wrong key ID test.

### 16.2. Separating authentication from authorization

Two scenarios:

```text
Case A:
  Header key ID = fulfillment-v1
  Signature     = computed with reporting-v2
  Outcome       = 401 (unauthenticated)

Case B:
  Header key ID = fulfillment-v1
  Signature     = validly computed with fulfillment-v1
  Principal     = partner-fulfillment / tenant-b
  Request       = read tenant-a order
  Outcome       = 403 or 404 (authenticated, unauthorized)
```

If a test for Case B expects `401`, it conflates authentication with authorization and may hide a bug: a validly signed client performing cross-tenant access is not a wrong key ID failure.

## 17. Comprehensive test matrix and completion criteria

| # | Case | Expectation | Additional assertions |
| --- | --- | --- | --- |
| 1 | Correct key ID, valid MAC | Auth success | Accurate principal; nonce claimed |
| 2 | Existing ID B, MAC signed by A | `401` | Neither A/B principal, no side effects |
| 3 | Non-existent ID, MAC signed by A | `401` | No fallback, no key list leak |
| 4 | Missing/blank key ID | `401` | No default key selected |
| 5 | Oversized/malformed ID | `401` per contract | No expensive registry query |
| 6 | Duplicate/conflicting `X-Key-Id` headers | Reject | Never pick one arbitrarily |
| 7 | Key A revoked | `401` | Never use stale cached secret |
| 8 | Key in overlap window | Succeeds if policy permits | Correct current clientId/tenantId |
| 9 | ID v1, MAC signed with v2 | `401` | No fallback to another version |
| 10 | Registry unavailable | Server error / fail closed | Request never accepted, infra alert emitted |
| 11 | Invalid signature, header claims client A | `401` | Audit does not attribute A as verified client |
| 12 | B validly signed, calling tenant A resource | `403/404` | No tenant A data leaked |
| 13 | Bad MAC, valid timestamp and nonce | `401` | Hits MAC/key branch, not masked by freshness error |
| 14 | Repeated nonce with valid MAC | `401` | Atomic anti-replay, no second side effect |
| 15 | Key ID across gateway/proxy | Follows contract or rejects | Never trusts client-sent internal headers |
| 16 | Response for unknown ID vs. known ID/bad MAC | Identical public error | No easy key enumeration |

**Definition of done** for Wrong key ID testing: includes a positive control; covers both existing and non-existent wrong IDs; controls timestamp/nonce/body; verifies the real security chain; guarantees no principal and no side effects; enforces zero key fallback; tests rotation and revocation; and includes E2E proxy tests if deployed behind a gateway.

## 18. Practice exercise

Suppose the API includes:

- `GET /integrations/orders/{id}` requiring `ORDER_READ`.
- `POST /integrations/orders` requiring `ORDER_CREATE`.
- `partner-reporting` in `tenant-a`, with `ORDER_READ`, key `reporting-v2`.
- `partner-fulfillment` in `tenant-b`, with `ORDER_READ` and `ORDER_CREATE`, key `fulfillment-v1`.

Complete the following:

1. Define the canonical contract and test vectors with key ID, timestamp, nonce, and body digest.
2. Implement an independent test signer following the contract, creating a positive control with `reporting-v2` and a GET endpoint with matching permissions.
3. Sign with A yet send `X-Key-Id: fulfillment-v1`, keeping all other signed fields identical and using a fresh nonce. Assert `401`.
4. Test `X-Key-Id: unknown` with A's signature. Assert no default/fallback key.
5. Write cases for missing, duplicate, malformed, uppercase value, expired/revoked, and rotation overlap.
6. With `MockMvc`/`WebTestClient`, ensure the real filter chain is attached; assert zero side effects and that audits never attach a verified client on an invalid MAC.
7. Add a case where `fulfillment-v1` signs validly yet accesses a `tenant-a` order, asserting authorization denial independent of HMAC.
8. Send positive/negative cases through a real gateway to distinguish key ID errors from canonical mismatches caused by URI/header rewrites.
9. Verify public errors do not distinguish existing vs. non-existent IDs, while internal logs carry request ID and an appropriate reason code for investigation.

### Self-check questions

**1. Why can `X-Key-Id` not be treated as an authenticated client identity?** Because it is client-supplied and can be spoofed. Only after the MAC, key policy, and freshness checks pass should the registry establish the principal.

**2. If you sign with key A, change the header to key B, and recompute the signature with key B, is that still a wrong-key-ID test?** No. That can be a completely valid request from B; to test tampering, you must **keep the MAC signed by A**.

**3. Why is a positive control needed before a negative test?** To confirm the contract, test clock, nonce fixture, security chain, and endpoint are configured properly. If all requests return `401`, wrong-key tests produce false greens.

**4. Should the server try every key when a request sends the wrong key ID?** No, if the contract requires an explicit key ID. It must use only the looked-up, valid key; never fall back or accept revoked keys.

**5. Why should responses for unknown ID and known ID/bad signature be identical?** To limit attackers from probing the API to enumerate existing key IDs. Internal telemetry still records controlled reason codes.

**6. Why does key registry unavailable differ from key ID not found?** Inability to verify secret status is an infrastructure failure; the system must fail closed and return an appropriate server error rather than guessing a default key.

**7. Does a valid HMAC under key B accessing tenant A return `401` or `403`?** Normally it authenticates as B and then receives `403` or `404` per resource policy; it is not a wrong key ID error.

**8. Does an expired timestamp make a wrong-key-ID test reliable?** No. A `401` could come from the timestamp even if key lookup/MAC has a bug; a fixed clock and valid timestamp are required.

## 19. Takeaways

A **Wrong key ID test** must prove that key IDs and secrets **cannot be swapped** to fabricate an authenticated client. Test non-existent IDs, existing IDs signed with another secret, IDs altered after signing, and keys no longer allowed for use. Under a contract requiring key ID, the server must look up the **exact key version** and never fall back to other secrets.

A strong test goes beyond checking `401`: it controls timestamp/nonce, includes a positive control, proves no principal is issued and zero side effects occur, tests key lifecycle, separates `401` from `403`, avoids leaking key inventories, and tests across gateways/proxies. Correct HMAC authentication establishes a trusted identity; **authorization** and tenant binding remain separate checks downstream.
