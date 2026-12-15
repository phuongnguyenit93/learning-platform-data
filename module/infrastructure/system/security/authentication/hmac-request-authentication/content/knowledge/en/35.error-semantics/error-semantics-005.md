# Invalid Signature in HMAC HTTP Request Authentication: Causes, Error Semantics, and Handling

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client generates an HMAC signature with a shared secret over a **canonical request** defined by the signing contract. The canonical request may include the HTTP method, URI, query, selected headers, and body content or body digest. The server reconstructs the same byte representation, computes the HMAC using the corresponding secret, and compares it against the signature sent by the client. Timestamps and nonces guard against replay; key IDs and key statuses support key rotation.

When the two signatures **do not match** (`invalid signature`), the request fails authentication. This error is especially important because the root cause could be the client using the wrong key, the two sides canonicalizing the request differently, a gateway modifying signed data, or someone intentionally tampering with the request.

This lesson belongs to the **Error semantics** chapter and covers **Invalid signature**. After completing this lesson, learners will be able to:

- Explain what constitutes an invalid HMAC signature and why the request cannot proceed with an authenticated identity.
- Distinguish signature errors, timestamp/nonce errors, missing-permission errors, and infrastructure outages; select appropriate HTTP status codes.
- Design consistent error responses that disclose minimal information while remaining helpful for client integration.
- Diagnose mismatch causes across canonical requests, byte encoding, body, headers, and proxies/gateways.
- Implement secure HMAC verification in Java/Spring Security and test failure branches, key rotation, and replay.

## 2. What Does “Invalid Signature” Mean?

With the same MAC algorithm, the same secret, and the same canonical byte sequence, client and server must produce the same result:

```text
clientSignature = HMAC-SHA256(clientSharedSecret, clientCanonicalBytes)
serverSignature = HMAC-SHA256(serverSharedSecret, serverCanonicalBytes)

Valid when:
    decode(clientSignature) == serverSignature
    and all other authentication conditions are met
```

Matching must be performed on **bytes** using a comparison mechanism appropriate for reducing timing leaks. Two different Base64 strings do not necessarily prove different HTTP data if a system permits multiple encoding representations; therefore, the contract must strictly define the format and the verifier must decode exactly once according to the accepted encoding. For full HMAC-SHA-256, the MAC output is **32 bytes** before Base64 or hex encoding.

An “invalid signature” request falls into three root-cause categories:

| Category | Example | Nature |
| --- | --- | --- |
| Signed data mismatch | Different URI/query, body, signed headers, line endings | Client and server compute HMAC over two different byte sequences |
| Key material / algorithm mismatch | Wrong secret, wrong key version selected, wrong algorithm or key encoding | Not using the same agreed-upon key/computation |
| Tampering or forgery | Body, method, or header within the signed scope modified in transit | Request integrity cannot be proven |

**Not every rejected HMAC request actually has a wrong MAC.** A signature may be computed correctly yet the request is still rejected because the timestamp is expired, the nonce was already used, the key is revoked, or the client is disabled. Externally to the client, these failures often appear together as an **authentication failure**; internally, they require separate reason codes for operations and investigation.

## 3. Where Does Invalid Signature Sit in the Processing Flow?

```mermaid
flowchart TD
    A["HTTP request + HMAC evidence"] --> B{"Required signed headers present and valid format?"}
    B -- "No" --> X["401: authentication failed"]
    B -- "Yes" --> C["Look up allowed key"]
    C --> D["Build canonical request + compute MAC"]
    D --> E{"MAC comparison matches?"}
    E -- "No" --> X
    E -- "Yes" --> F{"Timestamp and nonce accepted?"}
    F -- "No" --> X
    F -- "Yes" --> G["Create Authentication with trusted principal"]
    G --> H["Load authorities from server policy"]
    H --> I{"Authorized on endpoint/resource?"}
    I -- "No" --> Y["403 or 404 per policy"]
    I -- "Yes" --> J["Controller / service handles request"]
```

On an **HMAC-mandatory** endpoint, a wrong signature must stop the request at authentication. Never fall back to a privileged anonymous user or build an authenticated `Authentication` based solely on `X-Key-Id`.

Even after a valid HMAC, the client must still undergo **authorization**. For example, a `partner-reporting` client granted `ORDER_READ` that properly signs `POST /integrations/orders` still receives `403 Forbidden` if the endpoint requires `ORDER_CREATE`. HMAC proves the sender possesses the secret and the integrity of the **signed scope**; it does not by itself prove business authorization.

## 4. HTTP Status Decision Table

Depending on the API contract, HTTP status codes must express the right error class:

| Scenario | Typically Used Status | Reason |
| --- | --- | --- |
| Missing/unsupplied HMAC on an authenticated endpoint | `401 Unauthorized` | No valid credentials provided |
| Wrong signature, invalid Base64, wrong MAC length | `401 Unauthorized` | Invalid authentication proof |
| Unacceptable Key ID, revoked or expired key | `401 Unauthorized` | Could not authenticate with a valid key |
| Timestamp outside acceptance window | `401 Unauthorized` | Does not satisfy time-bounded auth contract |
| Reused nonce or rejected by replay policy | `401 Unauthorized` | Request proof is no longer acceptable |
| Valid HMAC, client lacks authority | `403 Forbidden` | Authenticated, not allowed to perform the action |
| Valid HMAC, resource belongs to another tenant | `403` or `404` | Per application's resource-hiding policy |
| Business JSON violates schema after valid authentication | `400 Bad Request` or corresponding validation error | Invalid business payload |
| Request body exceeds allowed limit | `413 Content Too Large` | Request size limit, not proof of wrong secret |
| Rate limit exceeded per policy | `429 Too Many Requests` | Resource protection and anti-abuse |
| Key store or nonce store unavailable | Appropriate server error, typically `503 Service Unavailable` | Unable to complete verification; must fail closed |

For an HMAC-only API, **`401` is a reasonable default for an invalid signature**. However, the application must remain consistent with its published authentication model. Under HTTP semantics, a `401` response needs a `WWW-Authenticate` header containing an appropriate challenge; if the system defines a custom `HMAC` authentication scheme, that scheme/challenge must be documented in the contract. Do not send `WWW-Authenticate: Bearer` if the endpoint does not support Bearer.

Splitting `401` vs. `400` depends on how the API defines **HTTP request syntax** errors versus **credential syntax** errors. For example, an invalid HTTP request-line may be rejected by the container with `400` before reaching the filter; an undecodable `X-Signature` on an HMAC-required endpoint should be handled consistently as an authentication failure.

**Never return `200` with a body saying “signature invalid”** while still invoking business logic. HTTP status codes must let clients and proxies know the request was rejected.

## 5. Designing a Safe Error Response

An error response should be stable enough that integrators know the request needs to be re-signed, without turning into a secret-probing or key-ID discovery channel. JSON example:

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
  "requestId": "req-8f42"
}
```

This is an **application-defined error contract sample**. `code` and `requestId` are extension fields; `HMAC` in `WWW-Authenticate` is an illustrative scheme name that must be defined in API documentation prior to implementation. With `application/problem+json`, standard Problem Details fields are used to maintain a uniform structure.

Reasons to return the same external message for multiple authentication errors:

- Prevents clients from easily distinguishing “key ID exists” from “signature is just slightly off”.
- Prevents the response from leaking secrets, canonical bytes, server-side signatures, or nonce/key policies.
- Prevents creating an oracle allowing attackers to infer internal behavior from overly detailed codes or messages.
- Maintains a single actionable error code for SDKs: **request is unauthenticated; verify signing configuration**.

Never put any of the following in JSON or response headers: the shared secret, server-computed signature, sensitive parts of the body, lists of valid key versions, or detailed verifier traces.

Internally, the system can log **internal reason codes** such as `HMAC_FORMAT_INVALID`, `HMAC_MAC_MISMATCH`, `HMAC_CLOCK_SKEW`, `HMAC_NONCE_REPLAY`, `HMAC_KEY_REVOKED`. Those codes belong strictly in security telemetry/logs with appropriate access controls and retention policies, and should not normally be sent to clients.

## 6. Common Causes of Invalid Signatures

### 6.1. Canonical Request Mismatch

For example, the client signs:

```text
POST
/public-api/orders?source=partner
x-timestamp:2026-11-28T03:15:00Z
x-nonce:n-100
sha256-body:<hex-digest>
```

But the backend constructs:

```text
POST
/integrations/orders?source=partner
x-timestamp:2026-11-28T03:15:00Z
x-nonce:n-100
sha256-body:<hex-digest>
```

A gateway rewrote the path from `/public-api/orders` to `/integrations/orders`. The two byte strings differ, so the HMAC differs even though key and body did not change. You must design the right **verification point**: verify at the gateway before the rewrite, or establish a trusted contract allowing the backend to reconstruct the external request-target.

Do not solve this by arbitrarily dropping the path from the signature or trying multiple paths until one matches; broadening the accepted representations can introduce request confusion vulnerabilities.

### 6.2. Query Parameters, Percent-Encoding, and Unicode

The following pairs may yield identical or nearly identical application behavior yet are **different byte sequences**:

```text
?a=1&b=2         vs  ?b=2&a=1
?name=hello%20x   vs  ?name=hello+x
/orders/%2F       vs  /orders//
Unicode NFC       vs  Unicode NFD
```

The signing contract must specify which form of request-target is signed; whether queries are sorted, and how duplicate parameters, `+` signs, percent-encoding, and Unicode normalization are handled. Never blindly run `URLDecoder` and reassemble without a contract; the post-gateway result may differ from the client.

### 6.3. Inconsistent Headers

Common discrepancies:

- Header name casing; HTTP header names are case-insensitive, but the canonicalizer must standardize representation.
- Leading/trailing whitespace or multiple spaces between words inside header values.
- Multiple headers with the same name; a gateway folds multiple values onto one line differently from the client.
- Signed headers modified, added, or stripped by a gateway, such as `Host`, `Forwarded`/`X-Forwarded-*`, or `Content-Type`.
- Client signs `Connection`, `Transfer-Encoding`, or hop-by-hop headers; a proxy alters framing and triggers a signature mismatch.

For HMAC APIs, use a **server-specified set of signed headers**. Required fields like key ID, timestamp, nonce, and body digest must not be optionally omitted from the signature by the client. Reject duplicate/ambiguous signed header values if the contract does not define how to handle them.

### 6.4. Altered Body Bytes

The following JSON payloads may be semantically equivalent, yet their **raw bytes differ**:

```json
{"id":"O-17","amount":125000}
```

```json
{
  "amount": 125000,
  "id": "O-17"
}
```

If the contract signs the **raw body hash**, the signer must hash the **exact bytes sent**, and the verifier must hash the **exact bytes received after decoding per contract**. Never parse JSON and re-serialize it to compute the hash, because field ordering, whitespace, escapes, or charset may change.

In Spring MVC, a filter reading `getInputStream()` to compute the hash can deprive the controller's `@RequestBody` of the body; a bounded replayable wrapper is required. In WebFlux, manage `Flux<DataBuffer>` and replay the bytes through `ServerHttpRequestDecorator` after the verifier reads them.

Proxies compressing/decompressing or altering body encoding also cause mismatches unless the contract specifies which bytes are signed. `Transfer-Encoding: chunked` is HTTP/1.1 wire framing; raw chunk sizes or transport headers should not be signed as application content.

### 6.5. Wrong Secret, Key ID, or Key Rotation

For example, the client signs with `key-2026-b` while sending `X-Key-Id: key-2026-a`. The server looks up key A's secret and the MAC mismatches. An expired/revoked old key must also not authenticate requests, even if it still produces a matching MAC with the old secret.

For proper rotation, specify key version, validity window, overlap window, key-to-client/tenant mapping, cache invalidation, and revocation policy. **Never blindly try all existing secrets** when the contract requires an explicit key ID; doing so blurs the audit trail and risks accepting keys no longer intended for use.

### 6.6. Signature Format and Encoding Differences

The client uses URL-safe Base64 while the server expects standard Base64; the client outputs uppercase hex while the server decodes Base64; the two sides use different UTF-16/UTF-8 encodings; or the client truncates the MAC outside the contract. All of these fail even when the business payload is identical.

For full HMAC-SHA-256, require decoding the signature to **exactly 32 bytes** and using the agreed algorithm. If a contract supports MAC truncation, explicitly specify the minimum length, format, and corresponding security bounds; never silently accept arbitrary lengths.

## 7. Procedure for Diagnosing a Signature Mismatch

Safe debugging workflow:

1. **Verify contract:** HMAC algorithm, key ID field name, Base64/hex format, encoding, LF vs. CRLF, trailing newline, field order.
2. **Verify key lifecycle:** whether client and server are using the same active key version, and whether stale secret caches exist.
3. **Compare each canonical component:** method, raw path/query, signed headers, timestamp, nonce, body digest. Compare lengths and component hashes in a controlled debug environment.
4. **Inspect body bytes:** encoding, JSON serialization, content compression/decompression, Content-Type, and any middleware reading/altering the body.
5. **Inspect hops:** CDN/gateway/reverse proxy rewrites of path, Host, query, headers, or content encoding; trust `Forwarded`/`X-Forwarded-*` only from trusted proxies.
6. **Check timestamp/nonce:** if the MAC matches yet `401` persists, determine whether the failure lies in timing, replay, or key/policy state.
7. **Check against independent test vectors:** use vectors with confirmed canonical bytes and MAC outputs to avoid both signer and verifier sharing the same bug.

Never log the shared secret or server-computed signature to “compare by eye”. When investigation is needed, emit only access-controlled telemetry containing request ID, masked/safely transformed key ID, failure stage code, lengths, and hashes free of sensitive data per organizational policy. Hashing a canonical request can still leak information through correlation if inputs have low entropy, so do not treat hashes as unconditionally safe.

## 8. Java Example: MAC Verification and Error Classification

The following example illustrates **signature verification** in standard Java. It assumes `SignedHmacRequest` is produced by a parser from the HTTP request with canonical bytes built per the signing contract, and `KeyRegistry` returns only usable keys.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.authentication.BadCredentialsException;

public final class HmacSignatureVerifier {
    private final KeyRegistry keys;

    public HmacSignatureVerifier(KeyRegistry keys) {
        this.keys = keys;
    }

    public VerifiedHmacClient verifySignature(SignedHmacRequest signed) {
        // KeyRegistry must enforce key status and client/tenant bindings.
        ActiveHmacKey key = keys.findUsable(signed.keyId())
                .orElseThrow(() ->
                        new BadCredentialsException("Invalid HMAC credentials"));

        byte[] receivedMac;
        try {
            receivedMac = Base64.getDecoder().decode(
                    signed.signatureBase64());
        } catch (IllegalArgumentException ex) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials", ex);
        }

        if (receivedMac.length != 32) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        byte[] expectedMac;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                    key.secretBytes(), "HmacSHA256"));
            expectedMac = mac.doFinal(signed.canonicalBytes());
        } catch (GeneralSecurityException ex) {
            // Misconfiguration/crypto provider failure is an infrastructure error.
            throw new HmacInfrastructureException(
                    "Unable to compute HMAC", ex);
        }

        if (!MessageDigest.isEqual(expectedMac, receivedMac)) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }

        return new VerifiedHmacClient(
                key.clientId(), key.tenantId());
    }
}
```

Here, the following types are **application abstractions** you must implement:

```java
public record SignedHmacRequest(
        String keyId,
        String signatureBase64,
        byte[] canonicalBytes
) {
    public SignedHmacRequest {
        canonicalBytes = canonicalBytes.clone();
    }
    @Override
    public byte[] canonicalBytes() {
        return canonicalBytes.clone();
    }
}

public record VerifiedHmacClient(String clientId, String tenantId) {}

public record ActiveHmacKey(
        String clientId,
        String tenantId,
        byte[] secretBytes
) {
    public ActiveHmacKey {
        secretBytes = secretBytes.clone();
    }
    @Override
    public byte[] secretBytes() {
        return secretBytes.clone();
    }
}

public interface KeyRegistry {
    Optional<ActiveHmacKey> findUsable(String keyId);
}
```

`HmacInfrastructureException` is an application-defined runtime exception for failures to compute the MAC, not a client authentication error. Imports such as `java.util.Optional` are omitted in the type definitions to focus on the contract. The example intentionally **does not** implement the canonicalizer, timestamp/nonce checks, or key store to avoid giving the impression that a single snippet is a complete HMAC verifier.

Principles to note:

- `MessageDigest.isEqual(expectedMac, receivedMac)` compares byte arrays more safely than `String.equals` to avoid timing leaks; format and length must still be validated.
- Use `Mac.getInstance("HmacSHA256")` with the secret from the registry; do **not** hash the secret before using it unless a specific protocol dictates so.
- If a key ID does not exist, do not expose a response difference compared to a wrong MAC. When strong anti-enumeration is required, also account for timing differences in lookup and failure paths.
- Byte arrays holding secrets must have a tightly limited lifetime and must never enter logs, `toString()`, exceptions, or serialization. Defensive cloning limits unintended mutation but does not automatically scrub memory.
- If the MAC is wrong, **do not** create an authenticated `Authentication` and **do not** grant authorities.

## 9. Adding Timestamp, Nonce, and Key Policy

`verifySignature(...)` alone is not enough to block replay: an old request with a valid MAC can still be replayed. The provider flow should do:

```java
VerifiedHmacClient client = signatureVerifier
        .verifySignature(signedRequest);

// Timestamp and nonce must be fields protected by the HMAC.
Instant now = clock.instant();
Instant timestamp = signedEvidence.timestamp();

if (timestamp.isBefore(now.minus(allowedSkew))
        || timestamp.isAfter(now.plus(allowedSkew))) {
    throw new BadCredentialsException("Invalid HMAC credentials");
}

boolean firstUse = nonceStore.claimAtomically(
        client.clientId(),
        signedEvidence.nonce(),
        replayTtl);
if (!firstUse) {
    throw new BadCredentialsException("Invalid HMAC credentials");
}

// Continue checking that the client is active and loading authorities from policy server.
Authentication verified = authenticationFactory.authenticated(client);
```

`signedRequest` and `signedEvidence` in the snippet represent the **same parsed request**; the parser must validate timestamp/nonce formats and guarantee those exact values are inside the signed canonical bytes. `nonceStore.claimAtomically(...)` is an illustrative API that must be backed by a shared store supporting atomic insert-if-absent with TTL. The TTL must cover the timestamp window in practice, including permitted clock skew.

Verify the MAC **before** recording the nonce so attackers lacking the secret cannot deliberately “burn” a client's nonce using a bad signature. Once the MAC passes, nonce recording must complete before executing business logic, even if authorization subsequently returns `403`. Anti-replay and business idempotency are separate mechanisms: nonces prevent reuse of signed requests, whereas idempotency handles legitimate retries per business contract.

If the key/nonce store suffers an infrastructure error, **fail closed**: never proceed as though the MAC is valid or the nonce is unused. Do not blindly map all infrastructure exceptions to `401`, as clients may loop re-signing without resolving the system outage.

## 10. Integrating with Spring Security MVC

In Spring MVC, a custom `OncePerRequestFilter` can construct an unauthenticated token and call `AuthenticationManager`. The provider returns an authenticated token only after HMAC, timestamp, nonce, key, and policy checks all pass. When the signature is wrong, the provider throws an `AuthenticationException` such as `BadCredentialsException`.

```java
@Override
protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain) throws ServletException, IOException {

    Authentication authenticated;
    HttpServletRequest wrapped = bodyFactory.wrap(request);

    try {
        HmacSignedRequest evidence = parser.parse(wrapped);
        Authentication candidate =
                HmacAuthenticationToken.unauthenticated(evidence);
        authenticated = authenticationManager.authenticate(candidate);
        if (authenticated == null || !authenticated.isAuthenticated()) {
            throw new BadCredentialsException("Invalid HMAC credentials");
        }
    } catch (AuthenticationException ex) {
        SecurityContextHolder.clearContext();
        entryPoint.commence(request, response, ex);
        return;
    }

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(authenticated);
    SecurityContextHolder.setContext(context);
    try {
        chain.doFilter(wrapped, response);
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

This snippet is the **illustrative core** of a filter, assuming `bodyFactory`, `parser`, tokens, and providers are existing application components. Because custom filters typically run before `ExceptionTranslationFilter`, do not assume authentication exceptions thrown inside the filter will be caught automatically; wire `AuthenticationEntryPoint` or a failure handler appropriately to return `401` and terminate the chain.

Use a dedicated `SecurityFilterChain` for HMAC endpoints, such as `/integrations/**`, and enforce `hasAuthority("ORDER_READ")` or `hasAuthority("ORDER_CREATE")` in authorization. Never let a `permitAll` or anonymous fallback accidentally pass invalid-signature requests to a controller.

If the parser/filter must read the body to hash it, use a request wrapper allowing the controller to replay the exact signed bytes. The wrapper must enforce body size limits and classify `413` or I/O errors separately rather than turning everything into an invalid signature.

## 11. Integrating with Spring WebFlux

WebFlux uses `ServerWebExchange`, `WebFilter`/`AuthenticationWebFilter`, and a reactive `ReactiveAuthenticationManager`. Authentication propagates through the Reactor `Context` via `ReactiveSecurityContextHolder`; do not rely on thread-locals as in the Servlet stack.

One design approach:

```java
AuthenticationWebFilter hmacFilter =
        new AuthenticationWebFilter(reactiveAuthenticationManager);

hmacFilter.setServerAuthenticationConverter(signedRequestConverter);
hmacFilter.setSecurityContextRepository(
        NoOpServerSecurityContextRepository.getInstance());
hmacFilter.setRequiresAuthenticationMatcher(
        new PathPatternParserServerWebExchangeMatcher(
                "/integrations/**"));
```

`signedRequestConverter` must create an **unauthenticated** token; the reactive manager verifies MAC, timestamp/nonce, and key, returning `Mono<Authentication>` on success or `Mono.error(new BadCredentialsException(...))` on failure. The filter uses an appropriate failure handler to return `401`.

If reading the body is required, use a size-bounded `Flux<DataBuffer>`, manage buffer releases, and wrap with `ServerHttpRequestDecorator` to replay the body to the handler. Never call `block()` on the event loop to fetch secrets, policies, or check Redis nonces; use reactive drivers or isolate blocking I/O onto a bounded scheduler.

**Never call `subscribe()` manually inside a custom WebFilter** and let downstream continue immediately. The authentication flow must be composed so requests reach handlers only after the entire authentication publisher completes successfully.

## 12. Gateways/Proxies Can Break Valid Client Signatures

Example:

```text
Client signs: POST /api/v1/orders?source=partner
Gateway rewrites: POST /integrations/orders?source=partner
Backend canonicalizes internal path → signature mismatch
```

Transformations that can break verification:

- Rewriting path, query order, percent-encoding, or authority.
- Stripping or modifying signed headers during load balancing.
- Stripping `Connection` and hop-by-hop headers per HTTP rules; if a client lists `X-Signature` in `Connection`, a gateway may drop the signature header.
- Decompressing the body, changing `Content-Encoding`, normalizing JSON, or altering bytes.
- Translating HTTP/1.1 chunked encoding to HTTP/2/3 DATA frames; framing changes, so application content must be signed under a stable contract.

Define a clear **trust boundary**:

1. Verify the signature at the gateway **before rewriting**, or
2. Verify at the backend under an explicit contract specifying the request-target and headers received by the backend or passed along by the gateway over a trusted channel.

Never trust client-supplied `X-Original-URI`, `Forwarded`, or `X-Forwarded-*`. If the gateway forwards a verified identity to the backend, it must strip client-asserted identity headers from the Internet and secure the internal channel (e.g., mTLS or signed assertions). The backend must still check authorization, tenant, and ownership itself.

**Never “fix” invalid signatures by dropping the body digest, dropping the timestamp, or accepting unsigned requests.** Fix canonicalization/the signing contract and test along the actual proxy path.

## 13. Logging, Tracing, and Monitoring Signature Failures

A system may see bursts of `401` responses from misconfigured client signers, out-of-sync key rotations, or attacks. Telemetry must distinguish root causes internally:

| Internal Signal | Operational Meaning | Response Action |
| --- | --- | --- |
| `hmac.auth.failure`, reason=`mac_mismatch` | Wrong MAC/canonical bytes/secret | Return generic `401`; inspect signer and gateway |
| reason=`format_invalid` | Invalid Base64, field length, or timestamp parse | Return generic `401`; inspect SDK contract |
| reason=`timestamp_outside_window` | Clock skew or stale request | Return generic `401`; check NTP and allowed skew |
| reason=`nonce_replay` | Duplicate nonce or replayed request | Return generic `401`; investigate retries/concurrency |
| reason=`key_unusable` | Key expired/revoked or client using wrong version | Return generic `401`; check rotation |
| `hmac.auth.infrastructure_error` | Unable to reach key/nonce store | Appropriate server error; alert infrastructure |
| `hmac.authz.denied` | Valid HMAC, lacking authority | `403`; inspect client policy |

Logs should correlate via infrastructure-generated `requestId`/trace IDs and be sanitized. Never log:

- Shared secrets, decoded key bytes, or server-side MACs.
- Raw `X-Signature`/`Authorization`, sensitive bodies, or canonical requests containing personal data.
- Responses that vary to clients depending on whether a key ID exists.

Metrics should track **failure rates** by endpoint/error type, post-release spikes, key rotation usage, and blocked replays. Bound label granularity—avoid making nonces or signatures into labels, which explodes cardinality and exposes sensitive data.

When rate limiting is needed upon detecting continuous signature guessing, enforce appropriate limits at the gateway or application without starving legitimate clients; status `429` signals quota exhaustion, not a disguise for all signature errors.

## 14. Signature Error Test Matrix

| Category | Test Case | Expectation |
| --- | --- | --- |
| Success | Valid HMAC, active key, fresh nonce, sufficient permission | Request reaches service; `200/201` per endpoint |
| Mismatch | Body altered by one byte after signing | `401`, no side effects |
| Mismatch | Signed method or path altered | `401` |
| Mismatch | Signed header modified | `401` |
| Format | Signature is not valid Base64 | Generic `401` |
| Format | Decoded MAC is not 32 bytes (for full HMAC-SHA-256) | Generic `401` |
| Secret | Key ID paired with wrong secret or unusable key | `401`; does not reveal key existence |
| Clock | Timestamp too old or too far in the future | `401` |
| Replay | Resending request with already used nonce | Second request `401`, no side effects |
| Concurrency | Two concurrent requests with identical nonce | At most one request accepted |
| Rotation | Old key still within overlap window | Accepted if policy allows |
| Revocation | Old key revoked | `401` after effective timestamp |
| Authorization | Valid HMAC, client lacks `ORDER_CREATE` | `403`, operation not performed |
| Tenant | Client has `ORDER_READ` but reads another tenant's order | `403`/`404` per policy, no data leaked |
| Proxy | Gateway rewrites signed path | Mismatch detected or resolved via defined contract |
| Body integration | Filter verifies body, then controller reads `@RequestBody` | Controller receives exact verified bytes |
| Infrastructure | Nonce/key registry disconnected | Fail closed; appropriate server error, no business execution |
| Information leak | Invalid signature vs. non-existent key ID | Public responses match the same authentication error shape |

### 14.1. Spring MVC Testing Example with MockMvc

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class HmacSignatureErrorTest {
    @Autowired MockMvc mockMvc;

    @Test
    void wrongSignatureReturns401() throws Exception {
        mockMvc.perform(post("/integrations/orders")
                .header("X-Key-Id", "active-test-key")
                .header("X-Timestamp", "2026-11-28T03:15:00Z")
                .header("X-Nonce", "nonce-invalid-mac")
                .header("X-Signature", "invalid-base64-or-mac")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"orderId\":\"O-17\"}"))
            .andExpect(status().isUnauthorized());
    }
}
```

This example follows an application's header convention. Tests must configure a test key registry, appropriate `Clock`/nonce store, the real security chain, and confirm **the controller does not execute**. `@AutoConfigureMockMvc(addFilters = true)` avoids bypassing filters during testing; never use `@WithMockUser` to inject a pre-built principal in signature verification tests.

### 14.2. Byte-Accurate Verification Test Vectors

A solid test vector suite stores:

```text
method
raw path + query
canonical signed headers
raw body bytes or SHA-256 body digest
timestamp + nonce
key id + test secret (never a production secret)
canonical bytes in hex
expected HMAC bytes / Base64
```

Apply vectors to both client signer and server verifier. Include empty bodies, Unicode, query ordering, percent-encoding, duplicate/mixed-case headers, trailing newlines, and requests through a proxy. If the signer and verifier share a buggy canonicalizer function, internal end-to-end tests may stay green; independent vectors uncover this flaw.

## 15. Guided Practice Exercise

Build an API with `GET /integrations/orders/{id}` and `POST /integrations/orders`. Client `reporting-client` only holds `ORDER_READ`; `fulfillment-client` holds `ORDER_READ` and `ORDER_CREATE`. Each client has a key ID, test shared secret, tenant, and policy sourced from a server-side registry.

Steps:

1. Define the canonical request using method, raw path/query, required headers, timestamp, nonce, and body digest. Write fixed test vectors.
2. Implement the parser and HMAC verifier, decoding Base64 to bytes and checking MAC algorithm and format. Throw `BadCredentialsException` on invalid signatures.
3. Add an injectable `Clock`, an atomic TTL nonce store, and a key/rotation lifecycle registry. Never claim the nonce before verifying the MAC.
4. Wire `AuthenticationProvider` and a custom filter into the Spring Security chain. Return a generic `401` via the authentication entry point, and `403` when permissions are missing.
5. Write integration tests for altered body/path/headers, expired timestamps, nonce replay, revoked keys, policy changes, and proxied requests.
6. Verify responses never leak secrets/MACs, the service is never called after failures, and the controller still reads the body accurately on valid authentication.
7. Emit internal telemetry with reason codes and request IDs, and simulate a key rotation to confirm clients transition to the right key version.

### Self-Check Questions

**1. A client signs properly but the server returns `401`—does that guarantee the MAC is wrong?** No. An expired timestamp, already used nonce, inactive key, or missing required proof can also fail authentication.

**2. Should we return “unknown key ID” to the client?** Avoid distinguishing it publicly from “MAC mismatch”, as doing so aids key-state enumeration. Return a generic authentication error and record internal reason codes.

**3. If signatures fail because a gateway rewrites the path, should we remove the URI from the canonical request?** No. Define the exact trust boundary and signed request-target representation; fix the contract or verification point and test through the gateway.

**4. Why compare MACs as byte arrays in a timing-safe manner?** To limit signals about matching lengths or prefixes that naive string comparisons or custom loops might leak.

**5. Why can a valid HMAC still return `403`?** Because authentication succeeded, yet the client lacks the authority or permission to operate on the target resource.

**6. When the nonce store is unresponsive, should we skip replay checking to let requests through?** No. Fail closed and return an appropriate system error; skipping the check opens the door to replay attacks.

**7. When a client retries a `401` request, can it reuse the same nonce?** Identify the root cause and retry contract first. If the nonce was already consumed, the request must be rebuilt and re-signed with a fresh nonce; never blindly replay side-effecting requests without knowing whether the server processed the earlier attempt.

## 16. Summary

**Invalid signature** means the server cannot verify the integrity and signer identity under the active HMAC contract. On HMAC-mandatory endpoints, the request must halt at authentication, typically returning `401 Unauthorized` with a consistent error payload that never discloses keys, secrets, or internal MACs.

Accurate diagnosis starts with the **byte-level canonical request**, followed by key version, signed headers, body, timestamp/nonce, and gateway/proxy transformations. Even after passing the HMAC verifier, the application must still enforce **authorization** and tenant checks separately. A complete test suite must prove that bad-MAC requests produce zero side effects, nonces cannot be replayed, revoked keys stop working, and the system fails closed when authentication infrastructure is unavailable.
