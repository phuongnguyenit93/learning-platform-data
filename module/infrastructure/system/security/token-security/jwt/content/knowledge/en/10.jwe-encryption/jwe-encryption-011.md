# Returning Safe Decryption Errors Without Leaking Processing Details

> **Chapter:** JWE Encryption  
> **Scope:** Security – JSON Web Token (JWT), belonging to module SECURITY_TOKEN_SECURITY_JWT. The content focuses on error handling when verifying and decrypting JSON Web Encryption (JWE), applicable to JOSE systems generally, independent of programming language and framework.

## 1. Why Must JWE Error Responses Be Designed Carefully?

When a system receives a JWE, processing can fail at many stages:

- Compact Serialization string is malformed or Base64url is invalid.
- Protected Header contains a disallowed algorithm.
- `kid` does not map to a configured recipient key.
- Unable to recover or establish the Content Encryption Key (CEK).
- Decryption fails or authentication tag/AAD is invalid.
- Plaintext does not match the content type required by the endpoint.
- Inner nested JWT is invalid.
- Claims are expired, have the wrong issuer/audience, or lack sufficient permissions.

If the API returns a distinct message for each case, a caller can infer information about token structure, keys, algorithms, or internal validation state. A system whose responses differ across error types can become an **oracle**: an attacker sends tailored inputs and observes responses to gather information.

Exploitable signals are not limited to message text:

- HTTP status codes.
- Response body, error codes, response lengths, and headers.
- Response timing.
- Retry counts or differences across retries.
- Connection closures, timeouts, or how the server handles malformed data.
- Behavioral differences across endpoints sharing the same token type.

**Goal:** the caller receives only enough information to know authentication failed; internal systems still record the concrete cause for monitoring and investigation.

## 2. Understanding the Stages Where Errors Can Occur

A JWE validator typically proceeds through the following steps:

~~~mermaid
flowchart TD
    A["Receive request and JWE"] --> B["Check structure and size"]
    B --> C["Check header and alg/enc policy"]
    C --> D["Look up recipient key"]
    D --> E["Recover CEK and decrypt"]
    E --> F["Verify tag and AAD"]
    F --> G["Validate plaintext type"]
    G --> H["Verify inner JWT if present"]
    H --> I["Validate claims and authorization"]
~~~

Each step can fail for different reasons. These reasons are useful for operations, yet do not necessarily need to be disclosed in detail to clients.

| Stage | Internal Error Examples | Information That Must Not Be Disclosed Externally |
|---|---|---|
| Structure | Wrong Compact part count, invalid Base64url, invalid header JSON, duplicate parameters. | Which token part failed, at which byte the parser stopped. |
| Policy | `alg` or `enc` not in allowlist, missing mandatory parameter. | Internal algorithm allowlist or active security configuration. |
| Key | `kid` not found, incompatible key, revoked key. | Which keys exist, which keys are active, or keystore aliases. |
| Key management | RSA-OAEP failure, ECDH-ES failed to establish CEK, KMS/HSM error. | Unwrap details, key information, or internal KMS/HSM errors. |
| Decryption/auth | Invalid tag, AAD mismatch, modified ciphertext. | Distinguishing invalid tag, wrong key, or altered ciphertext. |
| Content | Plaintext is not JWT/JSON per profile. | Plaintext contents, claim structure, or offending byte. |
| Inner JWT | Invalid signature, untrusted issuer, invalid nesting. | Which layer failed and unverified signer identity. |
| Claims/authorization | Expired token, wrong audience, missing scope. | Details of claims or permissions of an unauthenticated principal. |

Internal classification remains necessary. The principle is **distinguish errors within observability systems, while unifying external responses for token validation failures**.

## 3. How Do JWE Decryption Oracles Form?

An oracle arises when a sender can observe responses and distinguish processing states that ought to remain hidden.

### 3.1. Error-message-based oracles

For example, an API returns:

| Input | Information-Leaking Response |
|---|---|
| Non-existent `kid` | `Unknown recipient key` |
| `kid` exists yet unwrap fails | `Key decryption failed` |
| CEK recovered yet tag fails | `Authentication tag mismatch` |
| Tag valid yet plaintext malformed | `Invalid inner JWT` |

An attacker can use those differences to enumerate valid key identifiers, map out the validation pipeline, or determine whether a ciphertext passed certain processing steps.

**How to handle:** JWE and inner-content validation errors should map to a uniform authentication error response, such as `invalid_token`. Never place cryptographic causes into the response body, headers, or URL.

### 3.2. Oracles based on HTTP status and response shape

If an endpoint returns 400 for bad format, 401 for bad tag, 404 for missing `kid`, and 422 for bad plaintext, an attacker can classify inputs stage by stage.

Not every request error must use the exact same status. For example, a request completely missing an Authorization header can be a request error; a token that was received yet failed validation should follow the invalid-token contract. However, **different internal causes within the same token validation group** should not produce responses that distinguish key or cryptographic state.

Beyond status codes, keep consistent:

- Response body structure and field names.
- Number of custom headers.
- Response size within a reasonable range.
- Connection closing behavior and timeout handling.
- Response behavior across endpoints using the same token profile.

### 3.3. Timing-based oracles

Some execution branches may take different amounts of time:

- Key lookup fails quickly, whereas unwrapping via KMS takes significant time.
- Invalid tag stops immediately, whereas valid tag proceeds to parse plaintext.
- One error type triggers retries or tries another key.
- One endpoint performs more steps than another.

An attacker can send many samples and perform statistical timing analysis to detect meaningful differences.

Not every code path can or needs to execute in strictly identical time. However, never intentionally create easily observable differences that leak secret state. Use trusted cryptographic libraries, library-provided constant-time tag comparisons, bounded retries, and avoid branches that expose key existence.

## 4. How Should External Responses Look?

### 4.1. Use a uniform token validation error

For endpoints accepting bearer tokens, an OAuth Bearer Token-compatible contract can be used:

- HTTP `401 Unauthorized`.
- Header `WWW-Authenticate: Bearer error="invalid_token"`.
- Generic response body containing no details about JWE, keys, or algorithms.

Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_token",
  "message": "Invalid authentication credentials."
}
~~~

[RFC 6750 §3.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-3.1) defines `invalid_token` for invalid bearer tokens. If the API does not use OAuth Bearer Tokens, apply an equivalent error contract per the system's protocol.

Avoid returning messages such as:

- "Key ID not found."
- "Key exists but wrong private key."
- "RSA-OAEP unwrap failed."
- "GCM tag invalid."
- "Plaintext decrypted but inner JWT signature failed."
- "Issuer is in trust store but audience did not match."

Such details can be recorded in internal logs with controlled access.

### 4.2. Do not put details into error_description

For bearer tokens, RFC 6750 includes an optional `error_description` field. Do not use this field to return detailed cryptographic errors.

Example to avoid:

~~~http
WWW-Authenticate: Bearer error="invalid_token",
  error_description="kid billing-recipient-enc-04 exists but authentication tag is invalid"
~~~

Simply return:

~~~http
WWW-Authenticate: Bearer error="invalid_token"
~~~

### 4.3. Distinguish invalid tokens from service errors

Do not turn every error into `invalid_token`. Some errors are infrastructure failures, not proof of an invalid token:

| Scenario | Appropriate Classification |
|---|---|
| Malformed serialization, disallowed algorithm, invalid key ID, invalid tag. | Token validation error; return generic token error. |
| Token authenticated yet lacks permissions. | Authorization error per API contract, typically 403 or insufficient scope error. |
| KMS/HSM down, network timeout to keystore, trust service unavailable. | Transient service failure; return appropriate 5xx, typically 503 if a dependency is unavailable. |
| Programming bug or internal misconfiguration. | Server error; do not return stack traces or configuration details. |

If the KMS/HSM is temporarily down, returning `invalid_token` may mislead the client into thinking its token is bad and skipping retries. Conversely, returning 503 along with key names or KMS error text can leak internal architecture. Distinguish operational failures internally while keeping public responses generic.

## 5. Do Not Create Differences via Retries and Fallbacks

When JWE decryption fails, do not attempt a sequence of different methods until one succeeds.

Do not:

- Try every key in the store merely because `kid` did not match.
- Try multiple `alg` or `enc` algorithms outside the allowlist.
- Attempt to reinterpret Compact JWE as another format.
- Skip checking the authentication tag.
- Fall back to parsing plaintext as plain JSON if the profile requires a JWT.
- Accept an unsigned JWE when the endpoint requires an inner signature.
- Automatically fetch keys from a URL supplied by the token.

Such fallbacks both increase processing cost and create timing/behavioral differences while weakening the security contract.

### 5.1. Controlled key rotation

Key rotation may require supporting multiple keys for a period of time. That does not mean trying every key arbitrarily.

- Use `kid` to select a key within the preconfigured set of recipient keys.
- Bind each key to its algorithm, purpose, and validity period.
- Allow only the active key set and old keys still within the transition window.
- If `kid` is invalid or absent, stop with the same token error contract.
- Never reveal to the client which `kid` was found.

### 5.2. Infrastructure error retries differ from cryptographic retries

If the KMS/HSM experiences a transient failure, the system may perform bounded internal retries with deadlines and backoff per operational policy. That handles a service dependency failure, not trying alternative keys/algorithms to decrypt a token.

Never retry indefinitely or extend response times in ways that reveal key state. If the deadline expires, return a generic service error and record an internal incident.

## 6. Keep Response Timing and Processing Behavior Stable

### 6.1. Use trusted JOSE and cryptographic libraries

- Use a maintained JOSE library with security testing.
- Never implement RSA-OAEP, ECDH-ES, AES-GCM, AES-CBC-HMAC, or authentication tag verification yourself.
- Never compare tags with ordinary string comparison if the library provides constant-time comparison.
- Enforce authentication-before-plaintext-exposure rules strictly.
- Bound input sizes and processing times before expensive cryptographic operations.

### 6.2. Avoid easily distinguishable response timing

- Do not fail fast with distinct error messages for "missing key" versus "bad tag."
- Do not perform multiple key lookups or decryption fallbacks.
- Use controlled key caching, while avoiding turning cache state into a public signal about a `kid`.
- Rate-limit attempts by client, source, or tenant.
- Monitor latency distributions to detect anomalous timing differences.
- Use consistent deadlines for the validation pipeline.

There is no need to mechanically inject a fixed delay on every request. Artificial delays can increase resource exhaustion risks. Prefer eliminating unnecessary branches, using constant-time crypto where appropriate, and enforcing request rate limits.

### 6.3. Never use unauthenticated plaintext or data as a side-channel signal

Before the authentication tag succeeds, never:

- Parse the Claims Set.
- Check `iss`, `aud`, or `scope` to produce distinct messages.
- Write plaintext to logs.
- Invoke business services based on that content.
- Return differing errors based on unauthenticated fields.

If the JWE contains a nested JWT, parse and verify that JWT only after the outer JWE has been fully authenticated.

## 7. Internal Logging Without Leaking Secrets

Public responses should remain generic, yet internal logs still need sufficient detail for investigation and operations.

### 7.1. Recommended log fields

| Field | Example | Purpose |
|---|---|---|
| `event` | `jwe_validation_failed` | Event grouping. |
| `reason_code` | `JWE_AUTH_TAG_INVALID` | Internal error classification. |
| `correlation_id` | Random request ID | Correlate logs across components. |
| `endpoint` | `/api/invoices` | Identify where the error occurred. |
| `layer_type` | `JWE_OUTER` | Layer being processed. |
| `algorithm_profile` | Configured profile name | Analyze configuration without exposing key details. |
| `duration_ms` | Processing time | Detect anomalous latency. |
| `dependency_status` | `KMS_TIMEOUT` | Distinguish token errors from infrastructure errors. |
| `decision` | `REJECTED` | Final outcome. |

Controlled internal key identifiers can be used for investigation, yet evaluate whether those logs could be exposed externally. Never use client-supplied data as unbounded-cardinality metric labels.

### 7.2. Never log the following data

- Complete raw JWEs or intact bearer tokens.
- Decrypted plaintext.
- CEKs, private keys, shared secrets, or sensitive KMS/HSM output.
- Claims Sets containing personal or business data.
- Authentication tags, ciphertexts, or encrypted keys when unnecessary for investigation and capable of leaking related data.
- Stack traces or internal info in client responses.

If multiple events tied to the same token must be correlated, consider an HMAC fingerprint using a separate protected logging key. Never use the fingerprint as proof of token validity and never store the HMAC key alongside the logs.

### 7.3. Log access control and retention

- Restrict who can view detailed reason codes.
- Separate security logs from routine access logs when needed.
- Apply retention limits and deletion policies.
- Audit access to logs containing sensitive data.
- Never display `kid`, unverified issuers, or detailed decryption causes on public dashboards or metrics.

## 8. Mapping Table: Internal Errors to Public Responses

A clear mapping preserves operational visibility without turning responses into oracles.

| Internal Reason Code | Internal Handling | Client Token Response |
|---|---|---|
| `JWE_MALFORMED` | Record invalid serialization. | `invalid_token` |
| `JWE_ALGORITHM_REJECTED` | Record profile/allowlist mismatch. | `invalid_token` |
| `JWE_KID_NOT_FOUND` | Record recipient key not found. | `invalid_token` |
| `JWE_KEY_UNWRAP_FAILED` | Record CEK recovery failure. | `invalid_token` |
| `JWE_AUTH_TAG_INVALID` | Record invalid tag/AAD. | `invalid_token` |
| `JWE_INNER_CONTENT_INVALID` | Record plaintext content-type mismatch. | `invalid_token` |
| `JWE_INNER_JWT_INVALID` | Record invalid inner JWT. | `invalid_token` |
| `JWE_CLAIMS_INVALID` | Record issuer/audience/time failure. | `invalid_token` |
| `JWE_KMS_UNAVAILABLE` | Record infrastructure dependency failure. | Generic service error, e.g., 503. |
| `AUTHORIZATION_DENIED` | Token authenticated yet lacks permissions. | Authorization error per contract, e.g., 403. |

Never return internal reason codes to the client. Public codes should only describe the state needed for client handling.

## 9. Pseudocode: Generic Response, Detailed Internal Logs

The following pseudocode illustrates internal error classification and response mapping. This is a conceptual workflow, not a specific library API.

~~~text
function handle_jwe_request(request, policy):
    correlation_id = create_random_correlation_id()
    start_time = monotonic_time()

    try:
        token = extract_token_from_expected_location(request)
        claims = validate_jwe_and_all_required_layers(token, policy)

        if not authorize(claims, request.operation):
            audit_event(
                event = "authorization_denied",
                correlation_id = correlation_id,
                reason_code = "AUTHORIZATION_DENIED"
            )
            return generic_authorization_response()

        return continue_request(claims)

    catch InvalidJweFormat:
        record_safe_failure(correlation_id, "JWE_MALFORMED")
        return generic_invalid_token_response()

    catch UnsupportedJweAlgorithm:
        record_safe_failure(correlation_id, "JWE_ALGORITHM_REJECTED")
        return generic_invalid_token_response()

    catch RecipientKeyNotFound:
        record_safe_failure(correlation_id, "JWE_KID_NOT_FOUND")
        return generic_invalid_token_response()

    catch JweAuthenticationFailed:
        record_safe_failure(correlation_id, "JWE_AUTH_TAG_INVALID")
        return generic_invalid_token_response()

    catch InvalidInnerJwt:
        record_safe_failure(correlation_id, "JWE_INNER_JWT_INVALID")
        return generic_invalid_token_response()

    catch InvalidClaims:
        record_safe_failure(correlation_id, "JWE_CLAIMS_INVALID")
        return generic_invalid_token_response()

    catch KeyServiceUnavailable:
        record_safe_failure(correlation_id, "JWE_KMS_UNAVAILABLE")
        return generic_service_unavailable_response()

    finally:
        record_duration_metric(monotonic_time() - start_time)
~~~

In real implementations:

- `generic_invalid_token_response()` must use the exact same response contract across token validation failures.
- `record_safe_failure()` logs only sanitized data; it never receives raw tokens or plaintext.
- Never allow exception messages, stack traces, or key names to leak automatically into responses.
- Ensure library exceptions map to the right groups; programming bugs must not be disguised indefinitely as invalid tokens.
- Response timing still needs monitoring for side-channels; sharing a response body alone does not eliminate timing oracles.

## 10. Error and Anti-Oracle Testing Matrix

| Test Case | Expected Public Response | Internal Observation |
|---|---|---|
| Malformed Compact JWE. | Same invalid-token error. | `JWE_MALFORMED`. |
| Non-existent `kid`. | Same invalid-token error. | `JWE_KID_NOT_FOUND`. |
| `kid` exists yet unwrap fails. | Same invalid-token error. | `JWE_KEY_UNWRAP_FAILED`. |
| Invalid authentication tag. | Same invalid-token error. | `JWE_AUTH_TAG_INVALID`. |
| AAD mismatch. | Same invalid-token error. | `JWE_AUTH_TAG_INVALID` or matching detail code. |
| Plaintext wrong content type. | Same invalid-token error. | `JWE_INNER_CONTENT_INVALID`. |
| Inner JWT has bad signature. | Same invalid-token error. | `JWE_INNER_JWT_INVALID`. |
| Expired token or wrong audience. | Same invalid-token error. | `JWE_CLAIMS_INVALID`. |
| KMS/HSM temporarily unavailable. | Generic service error, no key/service names leaked. | `JWE_KMS_UNAVAILABLE`. |
| Valid token yet missing scope. | Authorization error per contract. | `AUTHORIZATION_DENIED`. |
| Header contains algorithm outside allowlist. | Same invalid-token error. | `JWE_ALGORITHM_REJECTED`. |
| Client repeatedly sends bad tokens. | Response contract leaks no extra state; rate limit applies. | Metric/rate-limit event recorded. |

Beyond status codes and bodies, compare:

- Headers and response length.
- Response timing across multiple trials.
- Differences between existing and non-existing `kid`.
- Differences between invalid encrypted key, invalid tag, and invalid AAD.
- Number of KMS/HSM calls and retries.
- Whether a client can trigger excessive log or metric volume.

The goal is not proving every request takes identically equal time, but eliminating unnecessary differences that can reveal secret state.

## 11. Design and Operations Checklist

- [ ] JWE validation errors map to a uniform response contract.
- [ ] Responses never disclose `kid`, key names, internal algorithms, or tag state.
- [ ] Never return exception messages, stack traces, or plaintext to clients.
- [ ] Never use plaintext before authentication tag/AAD has been verified.
- [ ] Never try fallback keys, algorithms, or formats outside the contract.
- [ ] Key rotation uses a preconfigured, bounded key set.
- [ ] KMS/HSM retries use deadlines and backoff; cryptographic errors are not retried.
- [ ] Token errors are distinguished from infrastructure service errors.
- [ ] Internal logs include reason codes, correlation IDs, and processing times.
- [ ] Logs never contain raw tokens, CEKs, private keys, or sensitive plaintext.
- [ ] Rate limiting and latency monitoring are in place to detect oracles.
- [ ] Status, body, headers, response length, and timing are tested across differing failure modes.

## 12. Self-Check Questions

1. Why can returning distinct errors for wrong `kid`, wrong CEK, and wrong authentication tag create an oracle?
2. Why is sharing the same response body insufficient if response timings differ markedly?
3. When should `invalid_token` be returned versus a 503 service error?
4. Why should `error_description` not contain key names or decryption causes?
5. How can internal logs remain useful when public responses use a single generic error?
6. Why should you not try all keys or algorithms when decryption fails?
7. Why can an authorization failure after token authentication be handled differently from a decryption error?
8. Which signals beyond HTTP status and response body need testing?
9. Why must plaintext never be parsed or logged before the authentication tag validates?
10. How can an HMAC fingerprint aid token investigation, and why does it not replace token verification?

## 13. References

- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516.html): JWE format, decryption, content authentication, and header/AAD handling.
- [RFC 7518 – JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518.html): key management algorithms, content encryption, and cryptographic parameter requirements.
- [RFC 6750 – The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token error responses, including `invalid_token` (§3.1).
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): risks of decrypting encrypted JWTs without verifying required signatures (§2.3), verifying all cryptographic operations (§3.3), and avoiding pre-encryption compression (§3.6).
