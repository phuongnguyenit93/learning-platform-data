# Changed header test: testing header modification in HMAC authentication

## 1. Problem statement and objectives

In the **HMAC request authentication** model, the client and server share a secret. The client computes an HMAC signature from a normalized representation (*canonical request*) of the HTTP request; the server rebuilds the same representation, computes the HMAC, and compares signatures. Depending on the signing contract, the system may bind the HTTP method, URI, a set of headers, and the body into the signature.

The **Changed header test** verifies a vital property: **if a header included in the canonical request is modified after the client signs, the old signature must no longer be valid**. Conversely, modifying a header excluded from the signing contract does not automatically cause HMAC to fail. The test suite must also distinguish real value changes from syntactic transformations permitted by contract normalization.

After this lesson, learners can:

1. Identify which headers must be signed versus headers used purely for transport or observability.
2. Construct a validly signed request, preserve the signature, and alter **a single** header to verify integrity.
3. Test scenarios where headers are missing, duplicated, changed in name casing, altered in whitespace, or rewritten by a gateway/proxy.
4. Pinpoint the failure cause as a **signature mismatch** rather than an expired timestamp, consumed nonce, missing credential, or insufficient permissions.
5. Write integration tests for HMAC authentication flows in Java/Spring Security applications.

The scope is integrity and **HTTP request authentication**; HMAC confirms the request was created by a party holding the secret and that the signed portions have not been altered, yet **does not by itself decide whether the client is authorized to perform the operation**.

## 2. Lock down the canonical request contract before writing tests

There is no universal header canonicalization scheme shared across all HMAC systems. Client and server must use **the exact same contract version**. The examples below use an illustrative `v1` contract; in real implementations, substitute the contract of the API under test.

| Component | Rules of illustrative `v1` contract |
|---|---|
| HTTP method | Uppercase, e.g., `POST`. |
| Request target | Use path and agreed raw query order, e.g., `/v1/payments?currency=VND&orderId=42`. Do not decode/re-encode the URI or sort query parameters unless specified by contract. |
| Signed headers | `Content-Type`, `X-Client-Id`, `X-Nonce`, `X-Timestamp`; all mandatory and present exactly once. |
| Header names | Lowercase and sorted by name: `content-type`, `x-client-id`, `x-nonce`, `x-timestamp`. HTTP header names are case-insensitive. |
| Header values | Trim **leading and trailing** whitespace/tabs (OWS); preserve characters and **internal** whitespace. Never change value casing. Reject CR/LF in values. |
| Duplicate headers | Reject if a mandatory signed header appears multiple times, unless the contract explicitly defines merging rules. Never silently pick the first or last value. |
| Body | SHA-256 over **actual transmitted body bytes**, output as lowercase hex. An empty body still has a well-defined SHA-256 value. |
| Canonical encoding | UTF-8, lines separated by `\n` (LF), no trailing blank line. |
| HMAC | `HMAC-SHA256(secret, UTF8(canonicalRequest))`, signature output in lowercase hex. |
| Signature header | `X-Signature: v1=<hex>`; `X-Signature` itself is excluded from the canonical request. Version `v1` is bound by the first line of the canonical request. |

Original request example:

```http
POST /v1/payments?currency=VND&orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-a
X-Nonce: 6af3d8f5-32af-4fd4-87eb-723e8597a649
X-Timestamp: 1795800000
X-Request-Id: req-1001
X-Signature: v1=<client-computed-hex-signature>

{"orderId":42,"amount":100000}
```

The corresponding canonical request is the **string below, with no trailing blank line**:

```text
v1
POST
/v1/payments?currency=VND&orderId=42
content-type:application/json
x-client-id:client-a
x-nonce:6af3d8f5-32af-4fd4-87eb-723e8597a649
x-timestamp:1795800000
body-sha256:<sha256-hex-of-body-bytes>
```

Here `<sha256-hex-of-body-bytes>` and `<client-computed-hex-signature>` are explanatory placeholders; real implementations replace them with computed hex values without `<...>` delimiters in the signed data. `Host` and `X-Request-Id` are unsigned in this **illustrative contract**. If an application relies on host, tenant, access rights, key ID, or a business-routing header to make security decisions, consider including that field in the signing contract and testing it accordingly.

With secret `K` and canonical request `C`, the signature is:

\[
S = \operatorname{HMAC}_{\mathrm{SHA256}}(K,\operatorname{UTF8}(C))
\]

If an intermediary changes `X-Timestamp: 1795800000` to `X-Timestamp: 1795800001` while keeping `S`, the server constructs a different canonical request and computes a different HMAC. Even if the new timestamp still sits within the valid time window, the request **must still be rejected due to signature mismatch**. Likewise, changing `Content-Type` from `application/json` to `application/json; charset=UTF-8` alters the canonical request under `v1` above, even though the application may treat both equivalently as media types.

## 3. Designing a valuable changed header test

### 3.1. Preparing a valid fixture

A reliable changed header test starts from a validly signed request that **the endpoint accepts** in the test environment:

1. Use a test client and test-environment secret registered on the server.
2. Select method, URI, body, and all required headers; generate `X-Timestamp` near the server's verification time and a fresh `X-Nonce` per request.
3. Compute body SHA-256, independently construct the canonical request per contract, compute HMAC-SHA256, and send the original request.
4. Verify the original request passes HMAC authentication. The endpoint or test identity must hold proper permissions so the outcome is not obscured by `403 Forbidden`.
5. Build a mutated test request from the same signing data; **modify only the header under investigation without re-signing** and leave the signature unchanged.

The key principle is that **the signature reflects data *before* the modification**, while the request on the wire carries data *after* the modification. If test code re-signs the request after modifying the header, it tests a new valid request rather than a changed header test.

Do not send the original request and then reuse the exact same `X-Nonce` in the mutated request: anti-replay may reject the second request before signature verification is observed. Use an independent fixture with a fresh nonce per test case; compute the signature from the original value and mutate the header value **before that case's single transmission**.

### 3.2. Test matrix

In this table, assume the server returns `401 Unauthorized` for invalid HMAC and `400 Bad Request` for malformed header formats. That is an illustrative test convention; if the API specifies other error codes, follow the API contract while upholding the rule of **denying access before business processing**.

| Test case | Transformation after signing | Expected outcome |
|---|---|---|
| Control | No header modified, valid signature, unused nonce | Passes HMAC authentication; endpoint may return `2xx` if fixture is authorized. |
| Changed `Content-Type` | `application/json` → `application/json; charset=UTF-8` | Rejected due to signature mismatch under `v1` contract. |
| Changed `X-Client-Id` | `client-a` → `client-b` | Rejected; must not mistakenly authenticate as another identity/key. |
| Changed `X-Timestamp` | Increment by one second, still within allowed window | Rejected due to signature mismatch, never misattributed to expired timestamp. |
| Changed `X-Nonce` | Swap to a fresh, well-formed nonce | Rejected due to signature mismatch, never misattributed to duplicate nonce. |
| Missing signed header | Drop `X-Nonce` or `Content-Type` | Rejected for missing required signed field; never substitute empty string and accept. |
| Duplicate signed header | Send two differing `X-Client-Id` headers | Reject ambiguous format; avoid parsing discrepancies between gateway and app. |
| Changed unsigned header | Modify only `X-Request-Id`, keep old signature | HMAC stays valid under `v1` provided that header does not influence security decisions. |
| Changed header-name case | `X-Nonce` → `x-nonce`, keep value | HMAC stays valid because header names normalize to lowercase. |
| Changed outer OWS | Add leading/trailing spaces around signed value | HMAC stays valid **if** the HTTP stack preserves data and both sides trim OWS per contract. |
| Changed inner whitespace | Alter internal spaces inside a header value containing spaces | Rejected if canonical value actually changes under `v1`. |
| Changed body | Alter one byte of JSON after signing, keep signature | Rejected because body hash in canonical request changes. |
| Changed method/URI | Change path, raw query, or method after signing | Rejected whenever canonical representation differs. |
| Changed signature | Alter one hex character of signature or unsupported version | Rejected; malformed format may map to a distinct error code. |

**Positive** cases (control, unsigned header, header-name casing, OWS trimming) matter just as much as **negative** cases: they catch overly strict canonicalization or contract-handling bugs. Conversely, an unsigned header that controls tenant, scope, routing target, or secret selection indicates a design flaw requiring review; never conclude the system is secure solely because HMAC passes.

## 4. Java, JUnit 5, and Spring MockMvc integration test example

The code below demonstrates **signing original data and then sending a modified header with the old signature**. It assumes a Spring Boot app configured with an HMAC authentication filter on `POST /v1/payments`, implementing the `v1` contract from section 2, with client `client-a` holding a test key and permission to call the endpoint. Adapt URI, key fixture, body, and HTTP expectations to your application. The test signer intentionally avoids reusing the server's production canonicalizer so a shared bug cannot pass both sides silently.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ChangedHeaderHmacIT {
    private static final String CLIENT_ID = "client-a";
    // Test fixture secret only, matching test configuration on the server.
    private static final byte[] TEST_KEY =
            "integration-test-secret-only".getBytes(StandardCharsets.UTF_8);
    private static final String TARGET =
            "/v1/payments?currency=VND&orderId=42";
    private static final byte[] BODY =
            "{\"orderId\":42,\"amount\":100000}"
                    .getBytes(StandardCharsets.UTF_8);

    @Autowired MockMvc mockMvc;

    // Test signer intentionally avoids reusing server canonical implementation.
    private static String sign(String contentType, String timestamp, String nonce)
            throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(BODY);
        String bodyHash = HexFormat.of().formatHex(digest);

        String canonical = String.join("\n",
                "v1",
                "POST",
                TARGET,
                "content-type:" + contentType.trim(),
                "x-client-id:" + CLIENT_ID,
                "x-nonce:" + nonce,
                "x-timestamp:" + timestamp,
                "body-sha256:" + bodyHash);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(TEST_KEY, "HmacSHA256"));
        return HexFormat.of().formatHex(
                mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));
    }

    private ResultActions send(String contentType, String timestamp,
                               String nonce, String signature, String requestId)
            throws Exception {
        return mockMvc.perform(post("/v1/payments")
                .queryParam("currency", "VND")
                .queryParam("orderId", "42")
                .contentType(contentType)
                .header("X-Client-Id", CLIENT_ID)
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Signature", "v1=" + signature)
                .header("X-Request-Id", requestId)
                .content(BODY));
    }

    @Test
    void unchangedSignedHeadersAreAccepted() throws Exception {
        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = UUID.randomUUID().toString();
        String signature = sign("application/json", timestamp, nonce);

        send("application/json", timestamp, nonce, signature, "req-control")
                .andExpect(status().is2xxSuccessful());
    }

    @Test
    void changingSignedContentTypeWithoutResigningIsRejected() throws Exception {
        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = UUID.randomUUID().toString();
        String signature = sign("application/json", timestamp, nonce);

        // Alter only Content-Type on the wire; signature still covers the old value.
        send("application/json; charset=UTF-8", timestamp, nonce,
                signature, "req-mutated-content-type")
                .andExpect(status().isUnauthorized());
    }

    @Test
    void changingUnsignedRequestIdDoesNotInvalidateHmac() throws Exception {
        String timestamp = Long.toString(Instant.now().getEpochSecond());
        String nonce = UUID.randomUUID().toString();
        String signature = sign("application/json", timestamp, nonce);

        // X-Request-Id is excluded from the v1 signing contract.
        send("application/json", timestamp, nonce, signature, "req-modified")
                .andExpect(status().is2xxSuccessful());
    }

    @Test
    void changingSignedTimestampWithinAllowedWindowIsRejected() throws Exception {
        long now = Instant.now().getEpochSecond();
        String originalTimestamp = Long.toString(now);
        String changedTimestamp = Long.toString(now + 1);
        String nonce = UUID.randomUUID().toString();
        String signature = sign("application/json", originalTimestamp, nonce);

        send("application/json", changedTimestamp, nonce,
                signature, "req-mutated-timestamp")
                .andExpect(status().isUnauthorized());
    }
}
```

**How to interpret results:** `changingSignedContentTypeWithoutResigningIsRejected` is only trustworthy if the HMAC filter genuinely runs before the controller and reports **signature mismatch**. If the app returns `401` because the client wasn't found, `415` due to unsupported media type, or `403` due to missing authority, fix the fixture or observation point before drawing conclusions. Check sanitized internal error codes, metrics, or a verifier spy to verify the exact rejection branch. For endpoints requiring specific authorities, grant them to the `client-a` fixture.

In **Spring WebFlux** applications, the exact same principles apply using `WebTestClient` and `WebFilter` instead of `MockMvc` and servlet filters. What matters remains the header values seen by the verifier and the canonical request the server actually constructs.

## 5. Common mistakes that invalidate tests

### 5.1. Changing a header and then re-signing

```text
WRONG GOAL: sign(new_headers) -> send(new_headers, new_signature)
RIGHT GOAL: sign(orig_headers) -> send(modified_headers, orig_signature)
```

The first checks signing capability for a new request. Only the second proves HMAC detects header tampering after signing. Keep all other fields in the canonical request unchanged except the exact mutation under test.

### 5.2. Inconsistent canonicalization rules

- **Header-name casing:** `X-Client-Id` and `x-client-id` must be treated as the same name. If the client lowercases names while the server preserves uppercase, valid requests will fail.
- **Value casing:** `client-a` and `CLIENT-A` are distinct values under `v1`; never lowercase values unless specified by contract.
- **Whitespace:** trimming leading/trailing OWS differs from collapsing internal whitespace. Both sides must apply the exact same rule.
- **Duplicate headers:** some HTTP stacks join values with commas, while others pick the first or last element. Define explicit duplicate rules, preferring rejection of ambiguous requests before verification.
- **Missing mandatory header:** never treat an absent header as equivalent to an empty header unless specified; fail closed.
- **Body bytes and URI:** never parse JSON and re-serialize to hash, and never reorder query parameters when the contract signs the raw request target. Both sides might receive identical business data yet produce different canonical strings.

If the contract supports `X-Signed-Headers` or dynamic header selection, verify that the header list itself is bound into the signature or constrained by server policy. Clients must never be allowed to omit a security-relevant header from the signed set to evade tamper detection.

### 5.3. Proxy/gateway modifying headers

With a reverse proxy, API gateway, ingress, or service mesh, the flow may be:

```text
Client --(signs request)--> Gateway --(adds/modifies header)--> HMAC verifier --> Controller
```

Gateways may inject `X-Forwarded-*`, normalize `Host`, modify `Content-Type`, merge duplicate headers, or rewrite the request target. If a signed field changes before reaching the verifier, a signature mismatch is the **contract-compliant** result. Decide the signing/verification boundary cleanly: preserve signed bytes and headers across the gateway, or normalize at a trusted point and document that exact rule in the contract; never loosen the verifier to accept arbitrary changes.

Integration tests should send the same fixture along a **production-like path**, capturing (in a safe environment) the signed header names, canonical version, and verifier failure reason code. When signing `Host` or `X-Forwarded-*`, specify which values are trusted and which gateways may supply them; never trust client-supplied forwarded headers as truth.

### 5.4. Conflating HMAC, replay protection, and authorization

In a complete system, the verifier typically checks clock-skew timestamp bounds, nonce uniqueness, signature validity, and whether the client is disabled. Only after identity is authenticated are resource access permissions evaluated. Tests must identify the exact failing layer:

| Check | Example | Meaning |
|---|---|---|
| HMAC integrity | Signed header altered while signature kept | Signature mismatch; reject authentication. |
| Freshness | `X-Timestamp` expired, even though validly signed | Reject stale request per time policy. |
| Replay | Same nonce already accepted earlier, signature still valid | Reject repeated request; nonce must be recorded atomically with matching TTL. |
| Key lifecycle | Client uses a revoked key or expired key version | Reject per credential/rotation state. |
| Authorization | Valid HMAC, yet client lacks permission to create payment | Return `403` (or API equivalent); do not conclude HMAC failed. |

Never reuse the same nonce across sequential positive tests. For invalid-HMAC requests, nonce-recording rules must also be explicit so forged requests cannot occupy legitimate nonces; test recording and race protection in a dedicated suite. During key rotation, ensure key ID/client ID bindings and secret lookups follow server policy, and test changed headers against both active and overlap-retiring keys.

## 6. Acceptance criteria and failure diagnosis

A changed header test is satisfactory when backed by the following evidence:

1. **Baseline passes:** a request with a valid canonical request and signature is accepted by the verifier; the fixture is authorized to call the endpoint.
2. **Signed header fails:** altering a single signed header while keeping the original signature and remaining inputs causes the verifier to reject explicitly due to HMAC mismatch.
3. **Unsigned header behaves as specified:** altering an unsigned header keeps HMAC valid, while any header affecting security must be validated or added to the signing contract.
4. **Normalization passes:** variations strictly within published normalization rules (such as header-name casing) do not break signatures.
5. **Ambiguity fails closed:** missing, duplicated, or dangerously formatted signed headers are rejected consistently across the HTTP stack, gateway, and verifier.
6. **Side effects absent:** failed-HMAC requests never enter business logic and create no payments, transaction records, or state mutations.
7. **Observability safe:** logs/metrics capture error category and correlation ID for diagnostics without recording shared secrets, keys, sensitive canonical requests, full signatures, or personal body data.

When a test fails unexpectedly, check in order: what headers actually arrived at the verifier; whether headers were duplicated/merged; whether canonical requests match in version, ordering, LF, encoding, and body hash; whether timestamp and nonce are valid; whether the request traversed the right security filter chain; and finally HTTP status mapping. Above all, **never use HTTP 401 alone as proof of signature mismatch** when multiple causes map to the same status code.

## 7. Practice exercise

Keep the `v1` contract unchanged and build an automated test table with at least six scenarios: valid request, changing `Content-Type` after signing, changing `X-Timestamp` within the valid window, changing `X-Nonce` to an unused value, changing unsigned `X-Request-Id`, and changing the casing of `X-Client-Id`. For each scenario, record the **signed value**, **actually sent value**, **whether the signature was preserved**, **why the verifier accepted/rejected**, and **whether any business side effects occurred**.

Then add one case where a gateway modifies `Content-Type` before the verifier and one case sending duplicate `X-Client-Id` headers. Explain why ignoring modified headers or arbitrarily picking one of two values breaks identity binding. The expected result of this exercise is a test suite capable of cleanly distinguishing canonicalization bugs, signature integrity errors, anti-replay errors, and authorization errors.
