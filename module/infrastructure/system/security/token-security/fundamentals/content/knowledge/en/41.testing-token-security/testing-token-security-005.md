# Testing Signature Mismatch: Verifying Invalid Token Signatures

## 1. Context and Objectives

A resource server must only accept an access token after verifying that it was issued by a trusted issuer and its contents have not been altered. For JWTs signed under JSON Web Signature (JWS), signature verification protects both the header and the payload. If even a single byte of the signed data is modified, or the verifier uses the wrong key or algorithm, verification must fail.

**Signature mismatch** is the condition where the received signature is invalid for the signing input and the selected verification key. This is a token authentication error. The API must reject the request before invoking business logic or reading protected data.

In the **Security Token Security Fundamentals** module, this testing sits within the token lifecycle controls: issuance, transport, verification, claims validation, authorization, revocation, and monitoring. A token with a valid signature still needs checks for issuer, audience, lifetime, token type, scope, and tenant context. Conversely, a token with plausible-looking claims but an invalid signature must be discarded before those claims are trusted.

After this lesson, learners will be able to:

- Explain which data is protected by a JWS signature and why changing a single byte invalidates the signature.
- Distinguish invalid signatures from malformed tokens, unsupported algorithms, missing keys, and invalid claims.
- Create positive and negative tests for tampered payloads, tampered signatures, wrong keys, wrong algorithms, and key lifecycles.
- Verify that the resource server actually runs cryptographic verification rather than merely mocking an authenticated user.
- Ensure requests with invalid tokens are rejected before business logic runs and do not leak tokens in logs or responses.

## 2. How Is a JWS Signature Verified?

JWT is a claim-carrying format. A JWT can be represented using JWS to protect integrity and authenticate the issuing source, or using JWE to encrypt its contents. A JWS Compact Serialization JWT typically consists of three Base64URL parts separated by dots:

```text
BASE64URL(protected-header)
.
BASE64URL(payload)
.
BASE64URL(signature)
```

Illustrative structural example, not a usable token:

```text
eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0yMDI2In0
.
eyJpc3MiOiJodHRwczovL2lkcC5leGFtcGxlIiwic3ViIjoiYWxpY2UifQ
.
<signature>
```

Under JWS Compact Serialization, the input to the signature algorithm is the two encoded parts joined by a dot:

```text
ASCII(
  BASE64URL(UTF8(protected-header))
  + "."
  + BASE64URL(payload)
)
```

The verifier reads `alg` from the protected header but only uses algorithms permitted by the application. It then selects the verification key from a trusted source, computes or verifies the signature over the exact signing input, and cryptographically compares the result with the received signature segment. For asymmetric algorithms such as RS256, the issuer signs with a private key and the resource server verifies with the corresponding public key. For HS256, both parties share the same secret.

Crucially, the signature is bound to the **signed bytes**, not merely the parsed JSON meaning. Any of the following changes alters the signing input:

- Modifying a claim, such as `sub`, `scope`, `aud`, or `tenant_id`.
- Modifying the protected header, such as `alg` or `kid`.
- Changing whitespace, JSON property order, or value representation and re-encoding the header/payload.
- Truncating the token, miscombining parts, or corrupting characters in transit.

Even when two parsed payloads have identical meaning, re-serializing JSON often produces a different Base64URL string. Never parse a token, edit or re-serialize it, and expect the original signature to remain valid.

### 2.1. Common Causes

| Cause | What Happens | How to Construct the Test |
| --- | --- | --- |
| Modified payload | Claims after signing no longer match the original payload. | Change `sub` or `scope`, keep original signature. |
| Modified signature | One or more signature bytes are no longer the signer's output. | Flip one bit in the signature bytes and re-encode as Base64URL. |
| Wrong key used | Token was signed with a different private key/secret than the verifier's key. | Sign with key pair A, verify with public key B. |
| Wrong `kid` selected | Verifier picks the wrong JWK or cannot find the matching key. | Use a nonexistent `kid` or map a wrong key in the JWKS fixture. |
| Wrong algorithm | Signer and verifier do not use the same algorithm or policy disallows it. | Create token using an algorithm outside the allowlist. |
| Incompatible key type/curve | For example, RSA configured while token uses EC, or wrong ECDSA curve. | Use a fixture with a different key type or curve. |
| Transport corruption | Token is truncated, escaped, mis-decoded/encoded, or concatenated wrongly. | Truncate segments or alter characters in the token. |

For ECDSA, note that JWS uses fixed-length `R || S` signature representation per JOSE profiles. Some Java cryptographic APIs represent ECDSA signatures in ASN.1 DER format. The JOSE library must convert formats properly; never place DER bytes directly into the signature segment. For RSA, RS256 and PS256 are also distinct algorithms: RS256 uses RSASSA-PKCS1-v1_5 with SHA-256, while PS256 uses RSASSA-PSS with SHA-256.

### 2.2. Distinguishing from Other Verification Errors

Not every error when receiving a JWT is a signature mismatch. Proper classification helps tests pinpoint which layer has an issue:

| Error | Example | Expected Outcome |
| --- | --- | --- |
| Malformed format | Token missing segments, invalid empty segments, or invalid Base64URL. | Parser rejects; business logic does not run. |
| Disallowed algorithm | Header declares `alg=none` or an algorithm outside the allowlist. | Reject before establishing an identity. |
| Key not found | `kid` is absent from the trusted JWKS set. | Do not fall back arbitrarily to another key; reject if no valid key can be identified. |
| Invalid signature | Payload/signature modified or signed with a different key. | Cryptographic verification fails. |
| Invalid claims | Signature is valid, but `iss`, `aud`, `exp`, or `nbf` violates policy. | Reject at claims validation step. |
| Insufficient permissions | Valid token, but missing scope or resource/tenant access. | Typically returns 403 per API policy. |

Library messages may group several causes into a single token-verification exception. Therefore, tests should verify observable security behavior at the API boundary while using internal reason codes or test fixtures to confirm the cause. Avoid coupling tests to exception message strings of a specific library version.

## 3. Safety Rules Before Writing Tests

**Verify only with trusted, configured keys and algorithms.** The JWT header is sender-controlled data until the signature is verified. `alg`, `kid`, `jku`, or `x5u` inside a token must never establish new trust on their own. The application must restrict algorithms, select keys from onboarded issuers/JWKS, and check that the issuer matches that key.

Rules to preserve:

1. Never accept `alg=none` for access tokens requiring a signature.
2. Never share a flexible verification flow between RSA and HMAC in a way that allows key-type confusion. Never use an RSA public key as an HMAC secret.
3. Never fetch keys from arbitrary URLs provided inside a token. Configure JWKS URIs from trusted sources or controlled discovery mechanisms.
4. `kid` is only a key-selection hint within a trusted key set; it does not prove the token is trustworthy.
5. Never parse claims and grant permissions prior to signature verification. A library may support unverified decoding for technical purposes; that output must never serve as an identity or authorization decision.
6. Never try every algorithm or key type sequentially until one succeeds. Such fallbacks can introduce algorithm confusion or downgrade vulnerabilities.
7. Never log bearer tokens, refresh tokens, private keys, or HMAC secrets into logs, test reports, or error messages.

Tests should use key pairs and secrets generated exclusively for the test environment. Do not copy production tokens, production private keys, or real identity data into fixtures. For RSA, use key sizes compliant with current policy; for HMAC, secrets must have sufficient entropy and not be predictable strings.

## 4. Designing the Signature Mismatch Test Suite

A solid test suite includes **positive tests** to prove the configuration verifies valid tokens and **negative tests** to prove tampered variants are rejected. With only negative tests, a decoder that rejects all tokens would still pass. With only positive tests, bugs that accept forged tokens go undetected.

### 4.1. Preparing Fixtures

Create isolated, reproducible fixtures:

- Generate an RSA or EC key pair inside the test suite; keep the private key only on the signer fixture side and pass the public key to the decoder.
- Explicitly configure allowed algorithms, issuer, and audience for the test API.
- Issue a sample access token with `iss`, `sub`, `aud`, `iat`, `exp`, and required claims.
- Keep valid tokens in in-memory test fixture variables; never commit tokens capable of accessing real systems.
- Create token variants by modifying one component after signing. Each test should change only one condition so results are easy to diagnose.

For HMAC testing, create a token with a test secret and verify with a different secret of the same length to isolate key mismatch. For RSA/EC testing, sign with private key A and configure the decoder with public key B. Do not reuse the exact same key across every test, as that makes key-mapping bugs harder to spot.

### 4.2. Test Valid Tokens First

```java
@Test
void acceptsTokenSignedByTrustedKey() {
    String token = tokenSignedByFixturePrivateKey();

    Jwt jwt = decoder.decode(token);

    assertEquals("https://issuer.test", jwt.getIssuer().toString());
    assertEquals("alice", jwt.getSubject());
    assertTrue(jwt.getAudience().contains("documents-api"));
}
```

This tests the happy path. The `decoder` must be configured with the public key matching the fixture private key, allowed algorithms, and the test API's claims validators. Fixture helper functions are omitted from the example because implementation depends on the project's JOSE library.

### 4.3. Tamper Only the Signature

Given a valid JWS, flip one bit in the signature bytes and Base64URL-encode again. Header and payload stay intact, focusing the test on signature verification:

```java
private static String flipSignatureBit(String compactJws) {
    String[] parts = compactJws.split("\\.", -1);
    if (parts.length != 3 || parts[2].isEmpty()) {
        throw new IllegalArgumentException("Expected a signed compact JWS");
    }

    byte[] signature = Base64.getUrlDecoder().decode(parts[2]);
    if (signature.length == 0) {
        throw new IllegalArgumentException("Signature is empty");
    }

    signature[0] ^= 0x01;
    String changedSignature = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(signature);

    return parts[0] + "." + parts[1] + "." + changedSignature;
}

@Test
void rejectsChangedSignature() {
    String validToken = tokenSignedByFixturePrivateKey();
    String tamperedToken = flipSignatureBit(validToken);

    assertThrows(JwtException.class, () -> decoder.decode(tamperedToken));
}
```

This test requires a genuinely signed JWS token. Do not mock the signature-checking method, as the goal is to verify the cryptographic library actually rejects a tampered signature. `JwtException` is a general exception type illustrating Spring Security; adjust the exception type to match your decoder.

### 4.4. Tamper the Payload While Keeping the Old Signature

Create a fixture payload with an easily identifiable claim, such as `"sub":"alice"`. After signing, decode just the payload segment, replace the value with `mallory`, re-encode as Base64URL, and retain the original header and signature. The decoder must reject it because the signing input changed.

```java
private static String replaceSubjectWithoutResigning(String compactJws) {
    String[] parts = compactJws.split("\\.", -1);
    if (parts.length != 3) {
        throw new IllegalArgumentException("Expected a compact JWS");
    }

    byte[] payloadBytes = Base64.getUrlDecoder().decode(parts[1]);
    String payload = new String(payloadBytes, StandardCharsets.UTF_8);
    String changedPayload = payload.replace("\"sub\":\"alice\"", "\"sub\":\"mallory\"");
    if (changedPayload.equals(payload)) {
        throw new IllegalArgumentException("Fixture subject was not found");
    }

    String encodedPayload = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(changedPayload.getBytes(StandardCharsets.UTF_8));

    return parts[0] + "." + encodedPayload + "." + parts[2];
}

@Test
void rejectsChangedPayloadWithOriginalSignature() {
    String validToken = tokenSignedByFixturePrivateKey();
    String tamperedToken = replaceSubjectWithoutResigning(validToken);

    assertThrows(JwtException.class, () -> decoder.decode(tamperedToken));
}
```

The replacement helper above assumes the JSON fixture contains the exact string `"sub":"alice"`. If the serializer adds whitespace or changes formatting, build a deterministic payload fixture or use a JSON parser to update the claim and re-serialize. Either way, do not re-sign the modified payload: the point is keeping the old signature to prove the verifier detects modified data.

### 4.5. Verifying with the Wrong Key

Sign a token with private key A while configuring the decoder only with public key B. The test must reject the token. Distinguish two variants:

- `kid` points to an existing key, yet that key does not match the signer: typically leads to signature verification failure.
- `kid` does not exist in the JWKS: the error may be classified as key-not-found rather than signature mismatch.

Both cases must be rejected, and separate tests help catch bugs in JWKS loading, caching, and key mapping.

### 4.6. Verifying Algorithms and Key Types

Write tests for these scenarios:

- Token uses `alg=none` when the API requires a signature.
- Token declares an algorithm not on the allowlist.
- Token uses HS256 when the API only permits RS256.
- Token uses RS256, yet the decoder is configured with an EC key or a non-matching RSA key.
- Token uses the `kid` of a key removed from the trusted set.

The expectation is rejection. Do not assert that all of these cases return the exact same internal error message: unsupported algorithm, key not found, and invalid signature are distinct branches. What must remain consistent is that none produces an authenticated identity.

## 5. Testing at the Resource Server

Decoder unit tests prove the cryptographic layer works. Integration tests must prove the entire HTTP chain also rejects invalid-signature tokens and does not execute business logic.

A typical scenario:

1. Start the test resource server with a decoder configured with the fixture public key.
2. Call a protected endpoint with a valid access token; confirm a successful response.
3. Resend the request using a token with a modified signature or payload.
4. Confirm the API returns 401 and the response contains no business data.
5. Confirm services/repositories are not invoked.

Example check with Spring MockMvc (assuming OAuth2 Resource Server and `/api/documents` endpoint are configured):

```java
mockMvc.perform(get("/api/documents")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + tamperedToken))
    .andExpect(status().isUnauthorized());

verifyNoInteractions(documentService);
```

This snippet is the assertion part of an integration test; the test fixture must supply `tamperedToken` derived from a validly signed token. You can also assert the `WWW-Authenticate` header per API contract, typically carrying bearer error `invalid_token`. Avoid relying on framework-specific error body details unless the application commits to that format.

**Important note on simulated test helpers:** `@WithMockUser`, the `jwt()` request post-processor, or mocking `JwtDecoder` generally pre-populate an authenticated identity. They are useful for testing authorization rules, scopes, and controllers, yet they do not run real signature verification. Therefore, they do not replace integration tests sending real bearer tokens through the filter chain and configured decoder.

## 6. Testing JWKS and Key Lifecycle

In multi-instance environments, resource servers often fetch public keys from the issuer's JWKS endpoint. Valid tokens can be rejected if key caches are wrong or stale; conversely, configurations retaining retired keys too long can keep accepting disallowed tokens.

Design tests for these scenarios:

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Current key | JWKS contains public key with matching `kid`. | Token signed by corresponding private key verifies. |
| Nonexistent `kid` | JWKS does not have the requested key. | Reject; do not fetch keys from untrusted header URLs. |
| Key rotation | JWKS publishes a new key while older tokens remain unexpired. | Acceptance/rejection follows the designed overlap period. |
| Old key past overlap window | JWKS removes the old key and cache refreshes. | Tokens using the old key are rejected per policy. |
| JWKS temporarily unreachable | Simulate timeout or HTTP error. | Do not skip verification; apply configured cache/fail-closed policy. |
| Malformed JWKS data | JSON/JWK missing fields, wrong key type, or ambiguous duplicate `kid`. | Do not pick unsafe keys; raise controlled verification error. |
| Concurrent caching | Multiple requests encounter a new `kid` simultaneously. | Avoid unbounded JWKS fetch storms or race conditions choosing the wrong key. |

Do not assume every unknown `kid` should trigger unrestricted JWKS calls. If a library refreshes on missing keys, rate-limit refreshes and test that behavior to prevent resource exhaustion. Caching must strictly follow trust policy; when the cache errors or expires, the application must never fall back to accepting unverified tokens.

## 7. Combining Signatures with Claims Validation and Authorization

Processing order at a resource server should make boundaries clear:

```text
HTTP Authorization: Bearer <token>
             |
             v
      Parse token format
             |
             v
  Select trusted issuer/key/algorithm
             |
             v
     Verify JWS signature
       |             |
      FAIL          PASS
       |             |
   401 invalid       v
                 Validate iss/aud/exp/nbf/typ
                       |
                       v
                Check scope/roles
                       |
                       v
             Check tenant/resource policy
                       |
                       v
                Run application logic
```

If the signature is invalid, do not continue checking claims as if they were trustworthy data. After a valid signature, still validate:

- `iss` matches an issuer trusted by the API.
- `aud` includes the current resource server's audience.
- `exp` is unexpired and `nbf` is effective; apply bounded clock skew.
- Token is an access token matching the profile/contract accepted by the API; do not accept ID tokens or refresh tokens in its place.
- Scope/roles suffice for the action.
- Tenant context and resource permissions are verified against server-side data.

Signature tests should be separated from claims tests for accurate diagnosis. For example, a token with a valid signature but wrong `aud` must fail for audience; a token with both an invalid signature and wrong `aud` must be rejected right at signature verification. Do not combine both faults into one negative test if the goal is identifying which layer detects which failure.

Opaque access tokens lack a JWS signature for the resource server to verify locally. For these tokens, the API typically calls the authorization server via introspection and validates `active`, audience, scope, and related metadata. Do not apply signature-segment tampering tests to opaque tokens; write introspection tests returning inactive tokens or mismatched metadata instead.

JWE also requires separate testing. JWE Compact Serialization has five parts and uses content encryption plus an authentication tag. A JWE authentication tag or decryption failure is not synonymous with a JWS signature error. If the system uses nested JWTs (e.g., JWS inside JWE), verify the exact order of decryption and verification per the chosen profile.

## 8. Recommended Test Matrix

| ID | Fixture/Request | Layer Tested | Expected Result |
| --- | --- | --- | --- |
| SIG-01 | Token signed with trusted private key, valid claims. | Decoder happy path. | Accept and return verified claims. |
| SIG-02 | Flip one bit in signature. | JWS signature verification. | Reject. |
| SIG-03 | Modify `sub` in payload, keep old signature. | Payload integrity. | Reject. |
| SIG-04 | Modify protected header after signing. | Header integrity. | Reject or block via algorithm/header validation. |
| SIG-05 | Token signed with key A, decoder uses public key B. | Key selection/verification. | Reject. |
| SIG-06 | `kid` missing from JWKS. | JWKS lookup. | Reject, no arbitrary fallback. |
| SIG-07 | `alg=none`. | Algorithm allowlist. | Reject. |
| SIG-08 | Algorithm outside allowlist or incompatible key type. | Algorithm configuration. | Reject. |
| SIG-09 | Valid token after JWKS publishes new key. | Key rotation. | Accept per overlap policy. |
| SIG-10 | Token using old key after key retirement and cache update. | Key retirement. | Reject per policy. |
| SIG-11 | JWKS timeout/HTTP 5xx. | Dependency failure. | Do not skip verification; controlled authentication failure response. |
| SIG-12 | Valid-signature token with wrong issuer or audience. | Claims validation. | Reject at claims step. |
| SIG-13 | Valid-signature token that is expired. | Token lifetime. | Reject. |
| SIG-14 | Invalid-signature token calling protected endpoint. | Filter chain/integration. | 401; service/repository not called. |
| SIG-15 | Valid-signature token lacking scope. | Authorization. | 403 per policy. |
| SIG-16 | Using `jwt()` or mocked decoder for signature tests. | Test quality. | Flag as non-cryptographic test; add real bearer token test. |

For every negative test, check both outcomes: the token does not yield a valid authentication, and no business side effects occur. For positive tests, verify valid tokens still work so overly restrictive decoder settings are caught.

## 9. HTTP Outcomes, Logging, and Operations

With OAuth 2.0 Bearer Tokens, an invalid token is commonly represented by **401 Unauthorized** and a `WWW-Authenticate` challenge with `invalid_token`. When a token is authenticated yet the user lacks permission for the action, the API typically returns **403 Forbidden**. Maintain consistent conventions across the entire API.

Clients only need enough information to handle re-authentication or requesting a new token. Never return stack traces, decoded JWT contents, internal public keys, secrets, algorithm details, or information that aids key enumeration. Server-side, you can record reason codes such as `TOKEN_SIGNATURE_INVALID`, `TOKEN_KEY_NOT_FOUND`, `TOKEN_ALGORITHM_REJECTED`, or `JWKS_UNAVAILABLE`.

Logs and metrics should aid investigation without storing tokens:

- Correlation/request ID, service name, and endpoint.
- Configured issuer, allowed algorithm, and sanitized `kid` if needed for diagnostics.
- Verification reason code, allow/deny decision, and processing duration.
- JWKS refresh count, cache hits/misses, timeouts, and key-fetch errors.
- Never log raw bearer tokens, refresh tokens, private keys, HMAC secrets, or full payloads containing personal data.

If signature mismatch rates spike suddenly, causes may include tampered tokens, clients sending tokens to the wrong API, out-of-sync key rotation, faulty JWKS caching, or inconsistent issuer/algorithm configurations. Correlate deployment timestamps, `kid`, JWKS status, and sanitized issuance logs. Never disable signature verification to restore service.

## 10. Common Testing Mistakes

**Checking only that the token parses.** Successful parsing does not prove a valid signature. Tests must invoke a decoder/validator with cryptographic verification enabled.

**Mocking the decoder in signature tests.** When a mock returns a valid `Jwt`, tests completely bypass keys, algorithms, and signing inputs. Reserve mocks for authorization tests; use a real decoder with key fixtures for signature tests.

**Modifying the payload and re-signing.** The resulting token has a valid signature, so the test no longer tests signature mismatch. Keep the original signature after editing the payload.

**Testing only invalid tokens without valid ones.** A decoder rejecting all tokens will pass negative tests. Always include positive tests using matching key fixtures.

**Using production tokens as fixtures.** Tokens can be live, contain real data, or accidentally end up in logs. Generate dedicated keys and tokens inside tests.

**Confusing wrong `kid` with wrong signature.** Key-not-found and verification with a wrong key are distinct branches. Write separate tests to confirm both fail closed.

**Ignoring JWKS errors.** Being unable to reach keys does not mean a token is valid. Test timeouts, HTTP errors, malformed JWK data, and stale caches.

**Asserting only status codes.** An endpoint could return 401 after partially executing business logic. Verify services/repositories are not called and no side effects occur.

## 11. Completion Checklist

- [ ] Positive tests exist for tokens signed with trusted fixture keys.
- [ ] Negative tests exist for tampering the signature and for tampering the payload while preserving the old signature.
- [ ] Tests cover wrong keys, nonexistent `kid`, disallowed algorithms, and incompatible key types.
- [ ] Tests distinguish signature errors from formatting, issuer, audience, expiration, and scope errors.
- [ ] Tests cover JWKS rotation, caching, timeouts, and malformed key payloads.
- [ ] Integration tests send real bearer tokens through the resource server filter chain.
- [ ] Requests with invalid signatures receive authentication failure responses and invoke no business logic.
- [ ] Positive tests continue passing after configuring allowlists and key selection.
- [ ] No production tokens or secrets appear in fixtures, logs, responses, or reports.
- [ ] Opaque tokens and JWEs are tested via their respective mechanisms without confusing them with JWS signature mismatch.

**Key Takeaway:** A JWS signature verifies the integrity of the exact signed header and payload. Signature mismatch tests must prove that any post-signing modification, wrong key, or incompatible algorithm configuration cannot yield a valid authentication, while valid-signature tokens must still pass separate claims and permission checks.

## Reference Materials

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS structure, signing input, and signature representations.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): signing algorithms, key types, and JOSE signature formats.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): defenses against algorithm, issuer, audience, and token type confusion.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile for OAuth 2.0.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token usage and `invalid_token` error representation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection mechanism for opaque tokens and resource servers.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring JWT decoders and resource servers in Spring Security.
