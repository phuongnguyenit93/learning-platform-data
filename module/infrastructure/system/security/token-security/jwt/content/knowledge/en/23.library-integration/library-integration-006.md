# Standardizing Verification Results and Error Types in Applications

## 1. Why Standardize Results from JWT Libraries?

JOSE/JWT libraries have different APIs and error representations. One library may return a boolean; another returns a claims object; another throws exceptions when a token is malformed, a key is missing, JWKS times out, or verifier configuration is invalid.

If the application depends directly on each library's exceptions, the same scenario may be handled inconsistently across services. Operational outages can be misreported as invalid tokens, insufficient permissions can be conflated with signature failures, and technical exceptions can accidentally leak tokens or internal configuration.

**Standardizing verification results** establishes a stable internal contract. An adapter translates library-specific results and exceptions into that contract; the application layer works exclusively with the normalized outcomes.

Separate three layers:

1. **JOSE/JWT library:** parsing, cryptographic verification, decryption, and claim checking.
2. **Verification adapter:** mapping library results/exceptions to standardized result types.
3. **Application/API layer:** creating principals, evaluating business permissions, returning responses, and logging safely.

This design is universal across languages and platforms, independent of any specific library's classes or exceptions.

## 2. Distinguishing Verification Outcomes from Authorization Decisions

Do not collapse every case into a single `valid`/`invalid` boolean. At minimum, distinguish the following outcomes:

| Outcome | Meaning | Behavior |
| --- | --- | --- |
| **Valid** | Credential has been verified and satisfies the token profile | Create security context and proceed to authorization |
| **Rejected** | Credential or credential presentation failed requirements | Reject the credential |
| **Unavailable** | Verification could not complete because a required dependency is temporarily unavailable | Do not accept the credential; report appropriate service error |
| **InternalFailure** | Configuration, runtime, or unexpected error inside the verifier | Do not accept the credential; trigger operational alert |

Once `Valid` is obtained, the application layer may still produce **Allowed** or **Forbidden**. `Forbidden` is an authorization outcome: the token is valid, yet the principal lacks permission for the specific action or resource. It is not a JWT verification error.

~~~mermaid
flowchart TD
    A["Receive credential"] --> B["Parse and verify JWT"]
    B --> C{"Verification outcome"}
    C -->|"Valid"| D["Create principal/security context"]
    C -->|"Rejected"| E["Reject credential"]
    C -->|"Unavailable"| F["Temporary service error"]
    C -->|"InternalFailure"| G["Internal error and alert"]
    D --> H["Authorization by action/resource"]
    H --> I{"Allowed?"}
    I -->|"Yes"| J["Continue processing"]
    I -->|"No"| K["Forbidden"]
~~~

Example: a token has a valid signature, correct issuer/audience, and is unexpired, yet carries only the `orders:read` scope. A request to delete an order must be denied for insufficient permissions. It must not be recorded as a signature error or invalid token.

## 3. Standardized Result Contract at the Adapter Boundary

A language-neutral model can use a tagged union or discriminated result:

~~~text
VerificationResult =
    Valid {
        principal,
        issuer,
        audiences,
        tokenType,
        issuedAt,
        notBefore,
        expiresAt,
        scopes,
        keyId,
        validationProfile
    }
  | Rejected {
        reasonCode
    }
  | Unavailable {
        reasonCode,
        dependency,
        retryable
    }
  | InternalFailure {
        reasonCode,
        incidentId
    }
~~~

Field names can vary, but their semantics must remain stable.

### Valid

Construct `Valid` only after all mandatory profile steps succeed: parsing, JOSE header validation, signature/MAC verification or authenticated JWE decryption, issuer, audience, lifetime, and profile-specific claim checks.

The principal/security context contains only verified data or trusted data linked after verification. Retain only claims needed for downstream decisions; never pass the entire sensitive payload through every layer by default.

### Rejected

This outcome indicates the credential or credential presentation is unacceptable. Internal reason codes may include:

- `CREDENTIAL_MISSING`
- `CREDENTIAL_MALFORMED`
- `TOKEN_MALFORMED`
- `TOKEN_PROFILE_UNSUPPORTED`
- `ALGORITHM_NOT_ALLOWED`
- `KEY_NOT_FOUND`
- `SIGNATURE_INVALID`
- `ISSUER_MISMATCH`
- `AUDIENCE_MISMATCH`
- `TOKEN_EXPIRED`
- `TOKEN_NOT_YET_VALID`
- `CLAIM_VALIDATION_FAILED`
- `TOKEN_REVOKED`

These are internal application codes; they do not have to match library exception names or public protocol error codes.

### Unavailable

Used when a decision cannot be reached because a required dependency or state source is temporarily unreachable:

- `JWKS_ENDPOINT_UNAVAILABLE`
- `KEY_STORE_UNAVAILABLE`
- `INTROSPECTION_UNAVAILABLE`
- `REVOCATION_STORE_UNAVAILABLE`
- `REPLAY_STORE_UNAVAILABLE`
- `DEPENDENCY_TIMEOUT`

Never treat a JWKS timeout as an invalid signature. If keys cannot be fetched and no sufficiently trusted cache exists, the verifier lacks evidence to conclude whether the signature is valid or invalid.

The `retryable` flag must reflect whether retrying is safe. For example, a single-use assertion might have recorded its `jti` before the request timed out; resending the exact assertion could be rejected as a replay. Never retry all errors under the same rule.

### InternalFailure

Used for configuration, runtime, or unexpected errors preventing the verifier from fulfilling its contract:

- `VERIFIER_MISCONFIGURED`
- `TRUST_CONFIGURATION_INVALID`
- `CRYPTO_PROVIDER_FAILURE`
- `UNEXPECTED_VERIFIER_ERROR`

Never place raw tokens, secrets, private key paths, or stack traces into result objects that cross layers. Attach an incident/correlation ID to look up specifics in access-controlled internal logs.

## 4. Standardizing Errors by Verification Stage

The adapter should categorize errors by stage, because failures at different stages carry distinct meanings and handling requirements.

~~~mermaid
flowchart TD
    A["Extract credential"] --> B["Parse compact token"]
    B --> C["Check JOSE header/profile"]
    C --> D["Resolve trusted key"]
    D --> E["Verify signature / decrypt JWE"]
    E --> F["Validate claims"]
    F --> G["Build Valid result"]
    B -. "Malformed" .-> R["Rejected"]
    C -. "Disallowed" .-> R
    D -. "Key source unavailable" .-> U["Unavailable"]
    D -. "No matching trusted key" .-> R
    E -. "Signature/tag mismatch" .-> R
    E -. "Provider failure" .-> I["InternalFailure"]
    F -. "Claim violation" .-> R
~~~

### Stage 1 — Credential Extraction

This is protocol handling before invoking the library:

- Missing credential: `CREDENTIAL_MISSING`.
- Malformed Bearer syntax or conflicting credential sources: `CREDENTIAL_MALFORMED` or request error per API contract.
- Token exceeds size limit: reject request before parsing.
- Endpoint receives credential via unsupported mechanism: reject request.

Distinguish HTTP Authorization syntax errors from JWT structural errors. Never log credential values during diagnostics.

### Stage 2 — Parse Compact Serialization

Invalid Base64url, wrong segment count, invalid JSON, or broken JOSE structure maps to `TOKEN_MALFORMED`.

Never perform partial parsing and use claims before verification completes. Never fall back to another format outside the defined profile.

### Stage 3 — Check JOSE Header and Profile

Out-of-allowlist algorithms, `alg: none`, unsupported `crit`, wrong token type, or disallowed JWE structure maps to:

- `ALGORITHM_NOT_ALLOWED`
- `TOKEN_PROFILE_UNSUPPORTED`
- `JOSE_HEADER_INVALID`

Token-supplied `alg`, `kid`, `typ`, `jku`, and `x5u` values must be processed per trust configuration. Never let the token pick algorithms or key sources arbitrarily.

### Stage 4 — Trusted Key Resolution

Distinguish:

- No matching key found after a successful refresh from a trusted source: `KEY_NOT_FOUND` or `UNKNOWN_KEY_ID`.
- Unable to reach JWKS/key store and no usable cache to verify: `JWKS_ENDPOINT_UNAVAILABLE` or `KEY_STORE_UNAVAILABLE`.
- Malformed JWKS or trust configuration violation: `TRUST_CONFIGURATION_INVALID` or appropriate dependency error.

Never treat "unable to load key" as "invalid signature."

### Stage 5 — Cryptographic Verification

- Signature mismatch against signing input and trusted key: `SIGNATURE_INVALID`.
- MAC mismatch: `SIGNATURE_INVALID` or a dedicated code `MAC_INVALID`.
- Invalid JWE authentication tag: `DECRYPTION_AUTHENTICATION_FAILED`.
- Runtime/configuration error in crypto provider: `CRYPTO_PROVIDER_FAILURE`.

Never expose specifics of these failures to untrusted callers. APIs may consolidate credential failures into generic responses to reduce configuration-probing surface.

### Stage 6 — Validate Claims and Token Profile

After cryptographic verification, check:

- `iss`: is the issuer in trust configuration?
- `aud`: is the token intended for the current resource/service?
- `exp` and `nbf`: is the token within its validity window?
- `iat`: is it within maximum token age if imposed by the profile?
- `sub`: is subject properly typed and present when required by profile?
- `jti`: is it revoked or already used if the token requires one-time use?
- `typ` and profile claims: is the token the expected access token/assertion/ID token?
- Do tenant, client, or delegation claims satisfy policy?

A missing or mistyped claim is a profile/claim failure, not a signature failure.

## 5. Standardized Error Mapping Table

The table below suggests an internal contract. Applications may define finer-grained codes, but consistency must hold across adapters and services.

| Stage | Condition | Standard Result | Retryable? |
| --- | --- | --- | --- |
| Credential extraction | Missing token | `CREDENTIAL_MISSING` | No; client must send credential |
| Credential extraction | Malformed Bearer syntax | `CREDENTIAL_MALFORMED` | No; fix request |
| Parse | Malformed compact token | `TOKEN_MALFORMED` | No |
| JOSE header | Disallowed algorithm | `ALGORITHM_NOT_ALLOWED` | No |
| JOSE header | Unsupported token profile | `TOKEN_PROFILE_UNSUPPORTED` | No |
| Key resolution | KID not found after successful refresh | `KEY_NOT_FOUND` | Usually no; check rollout/configuration |
| Key resolution | JWKS/key store timeout | `JWKS_ENDPOINT_UNAVAILABLE` | Conditionally, per retry policy |
| Signature | Invalid signature | `SIGNATURE_INVALID` | No |
| JWE | Invalid authentication tag/decryption | `DECRYPTION_AUTHENTICATION_FAILED` | No |
| Claims | Wrong issuer | `ISSUER_MISMATCH` | No |
| Claims | Wrong audience | `AUDIENCE_MISMATCH` | No |
| Claims | Token expired | `TOKEN_EXPIRED` | No; requires new credential |
| Claims | Token not yet valid | `TOKEN_NOT_YET_VALID` | Wait until valid time, do not spin-retry |
| Claims | Token revoked | `TOKEN_REVOKED` | No; requires new credential/session |
| Revocation | Revocation store unavailable | `REVOCATION_STORE_UNAVAILABLE` | Conditionally; never skip check |
| Replay | Replay store unavailable | `REPLAY_STORE_UNAVAILABLE` | Never accept one-time assertion unchecked |
| Crypto runtime | Provider/crypto config failure | `CRYPTO_PROVIDER_FAILURE` | Fix operational issue first |
| Authorization | Missing scope/permission | `INSUFFICIENT_PERMISSION` | No, unless permissions are granted |
| Authorization | Not resource owner | `RESOURCE_ACCESS_DENIED` | No |

Some failures belong to the request or authorization layer rather than the verifier. Preserving this boundary ensures telemetry and response mapping reflect root causes accurately.

## 6. Separating Verification from Authorization

Once the verifier returns `Valid`, the application holds a trustworthy security context for checking permissions.

Example token:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893459600
}
~~~

A request to read an order may be allowed. A request to delete an order must be denied if policy requires `orders:delete`.

Never turn `INSUFFICIENT_PERMISSION` into `SIGNATURE_INVALID` or `TOKEN_INVALID`. Doing so skews verification metrics, tricks clients into refreshing tokens when permissions were never granted, and destroys audit clarity.

~~~text
verification = verifyCredential(request.credential)

if verification is not Valid:
    return mapVerificationFailure(verification)

decision = authorize(
    principal = verification.principal,
    action = request.action,
    resource = request.resource
)

if decision is Denied:
    return Forbidden(decision.reason)

return executeBusinessOperation()
~~~

The `Valid` result should not carry an application-inferred `isAdmin` flag without policy evaluation. Permissions must be evaluated from verified claims and current resource data.

## 7. Mapping Internal Results to HTTP Responses

Internal results must not be returned verbatim to clients. The API layer maps them according to the protocol and public contract.

For protected resources using Bearer tokens, RFC 6750 defines error codes `invalid_request`, `invalid_token`, and `insufficient_scope`. Common mappings:

| Internal Result | Common HTTP Status | Public Response |
| --- | ---: | --- |
| Missing credential on protected endpoint | 401 | `WWW-Authenticate: Bearer` |
| Malformed credential syntax | 400 or 401 per error type/contract | `invalid_request` if request is malformed |
| Invalid, expired, wrong-issuer/audience, or bad-signature token | 401 | `invalid_token` |
| Valid token lacking scope | 403 | `insufficient_scope` |
| Valid token unauthorized for resource | 403 | Generic authorization message |
| JWKS/introspection/revocation dependency unavailable | 503 or appropriate 5xx | Temporary service error |
| Misconfigured verifier or crypto provider failure | 500/503 per operational classification | Generic server error |

Do not return `401` for every error. If the system cannot verify because a dependency failed, `503` usually reflects service state more accurately. Specific status codes must follow the API contract and protocol semantics.

Example invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{
  "error": "invalid_token",
  "request_id": "req-8d21"
}
~~~

Example missing scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope"
Cache-Control: no-store
Content-Type: application/json

{
  "error": "forbidden",
  "request_id": "req-8d22"
}
~~~

Example dependency unavailable:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Cache-Control: no-store
Content-Type: application/json

{
  "error": "temporarily_unavailable",
  "request_id": "req-8d23"
}
~~~

Never return internal KIDs, JWKS URIs, stack traces, exception classes, raw tokens, decoded claims, or key store names to untrusted callers.

## 8. Adapter Handling of Library Exceptions

The adapter should be the only component aware of library-specific exceptions. Business layers must not depend directly on vendor exception names.

~~~mermaid
flowchart LR
    A["JWT / JOSE Library"] --> B["Library-specific result or exception"]
    B --> C["Verification Adapter"]
    C --> D["Normalized VerificationResult"]
    D --> E["Application Security Layer"]
    E --> F["HTTP / Message / Job Response"]
~~~

Implementation rules:

- Catch known error types and map them intentionally.
- Preserve technical root causes in access-controlled internal logs without leaking exceptions outward.
- Never use catch-all blocks to turn every exception into `TOKEN_INVALID`.
- Unrecognized exceptions must become `InternalFailure` and trigger alerts.
- When the library provides structured error codes, prefer them over parsing error messages.
- Do not depend on exception message text, which may vary across versions, locales, or providers.
- Prevent exceptions carrying raw tokens from reaching default loggers.

Language-neutral pseudocode example:

~~~text
function verifyWithAdapter(rawToken, profile):
    try:
        libraryResult = jwtLibrary.verify(rawToken, profile.trustConfig)

        if libraryResult.isValid:
            return Valid(mapVerifiedClaims(libraryResult, profile))

        return mapStructuredLibraryFailure(libraryResult.error)

    catch KnownMalformedTokenError:
        return Rejected("TOKEN_MALFORMED")

    catch KnownSignatureMismatchError:
        return Rejected("SIGNATURE_INVALID")

    catch KnownKeyStoreUnavailableError:
        return Unavailable(
            reasonCode = "KEY_STORE_UNAVAILABLE",
            retryable = true
        )

    catch KnownVerifierConfigurationError:
        return InternalFailure("VERIFIER_MISCONFIGURED")

    catch unexpected:
        logSanitizedFailure(unexpected)
        return InternalFailure("UNEXPECTED_VERIFIER_ERROR")
~~~

This pseudocode illustrates architectural boundaries, not a specific library API. Actual adapters must rely on the exception/result taxonomy exposed by the chosen library.

## 9. Retries, Timeouts, and Fail-Closed Behavior

Not every error is retryable. Improper retries can amplify load, cause request storms, or alter the semantics of single-use tokens.

| Error | Suggested Retry Policy |
| --- | --- |
| Malformed token / invalid signature | Do not retry; credential is unchanged |
| Issuer/audience mismatch | Do not retry; requires a token matching profile |
| Unknown KID after successful refresh | Do not continuously retry; check issuer/JWKS rollout |
| JWKS timeout | Bounded retry with backoff and jitter |
| Introspection timeout | Bounded retry; never accept token without a decision |
| Replay store unavailable | Never skip replay checks for one-time tokens |
| Crypto provider misconfigured | Fix configuration/runtime, do not keep retrying requests |
| Token expired | Requires new credential or protocol refresh |

Fail-closed means never allowing a request to proceed without sufficiently trustworthy verification evidence. It does not mean every error must return `401`:

- Invalid credential: `401`.
- Valid credential lacking permission: `403`.
- Verification dependency unavailable: `503`/5xx.
- Internal configuration error: `500`/`503` and operational alert.

Never fall back to decode-only, skip audience checks, accept `alg: none`, trust unverified claims, or bypass revocation because JWKS/authorization services are down.

When the verifier depends on JWKS, introspection, or a revocation store:

- Configure explicit timeouts for each dependency.
- Use bounded retries, backoff, and jitter.
- Coalesce JWKS refresh requests when concurrent requests hit an unknown KID.
- Use circuit breakers to avoid overloading failing dependencies.
- Use caches strictly within configured freshness bounds.
- Never allow an open circuit breaker to accept unverified tokens.

When a circuit breaker is open, the outcome should be `Unavailable` or a service error unless a pre-designed and approved cache/offline policy applies.

## 10. Use Claims Only After Complete Verification

A critical flaw is parsing the payload, extracting `sub`, `role`, or `tenant`, and using them for authorization before the signature is verified.

Safe flow:

1. Parse token structure to determine processing, without trusting claims.
2. Select profile and keys from trust configuration.
3. Verify signature/MAC or perform authenticated JWE decryption.
4. Check issuer, audience, lifetime, and profile claims.
5. Only then build the principal/security context.
6. Perform authorization by action/resource.

Never log or record unverified claims into audit trails as authenticated identities. If logging KID or issuer for pre-verification diagnostics is necessary, explicitly mark it as untrusted data and limit what is recorded.

## 11. Observability: Log Reason Codes, Not Credentials

Standardizing outcomes enables consistent metrics and auditing without exposing tokens.

Structured log example:

~~~json
{
  "event": "jwt_verification",
  "request_id": "req-8d21",
  "service": "orders-api",
  "profile": "access_token",
  "outcome": "REJECTED",
  "reason_code": "AUDIENCE_MISMATCH",
  "issuer_alias": "primary-identity",
  "key_id": "signing-k2",
  "region": "region-a",
  "duration_ms": 4
}
~~~

Issuer aliases, KIDs, subject pseudonyms, or tenants should be logged only when permitted by data policy. Never log raw JWTs, Authorization headers, Cookies, refresh tokens, client assertions, private keys, or full payloads.

Metrics to track:

- Rates of `Valid`, `Rejected`, `Unavailable`, and `InternalFailure`.
- Error rates by reason code, issuer alias, token profile, and service.
- Rates of `KEY_NOT_FOUND`, signature failures, and audience mismatches.
- JWKS refresh latency, timeouts, and cache age.
- Introspection/revocation dependency availability.
- Verification latency p50/p95/p99.
- Authorization denial rates due to missing scopes or resource policy.
- Unexpected adapter errors following library upgrades.

Never use `sub`, token IDs, or credential values as high-cardinality metric labels. Use bounded labels or pseudonymous correlation if needed.

## 12. Standard Contract Testing

When switching JWT libraries or upgrading versions, verify that the adapter still maps identical scenarios to the same normalized results.

| Test Case | Expected Normalized Result |
| --- | --- |
| Valid JWT matching issuer/audience/profile | `Valid` |
| Missing credential | `CREDENTIAL_MISSING` |
| Invalid compact serialization | `TOKEN_MALFORMED` |
| Algorithm outside allowlist | `ALGORITHM_NOT_ALLOWED` |
| Invalid signature | `SIGNATURE_INVALID` |
| KID not found after successful refresh | `KEY_NOT_FOUND` |
| JWKS endpoint timeout | `Unavailable(JWKS_ENDPOINT_UNAVAILABLE)` |
| Wrong issuer | `ISSUER_MISMATCH` |
| Wrong audience | `AUDIENCE_MISMATCH` |
| Expired token | `TOKEN_EXPIRED` |
| Token before `nbf` | `TOKEN_NOT_YET_VALID` |
| Revoked token | `TOKEN_REVOKED` |
| Replay store failure for one-time assertion | `Unavailable(REPLAY_STORE_UNAVAILABLE)` |
| Valid token missing scope | `Valid` then authorization `Forbidden` |
| Valid token lacking resource ownership | `Valid` then `RESOURCE_ACCESS_DENIED` |
| Misconfigured crypto provider | `InternalFailure(CRYPTO_PROVIDER_FAILURE)` |
| Unrecognized exception | `InternalFailure(UNEXPECTED_VERIFIER_ERROR)` |

### Cross-Adapter Contract Tests

If the application supports multiple libraries or runtimes, run the same test vectors and assert:

- Every adapter returns the same outcome for the same input.
- Internal reason codes do not depend on vendor exception names.
- No adapter accepts tokens forbidden by the profile.
- No adapter consumes claims before verification finishes.
- Dependency outages are distinguished from credential rejections.
- Public responses never leak raw tokens or internal details.
- Library upgrades do not silently alter error semantics.

Test concurrency failures, timeouts, key rotation, unknown KIDs, and stale caches; these cases commonly expose differences across libraries or environments.

## 13. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning only a valid/invalid boolean | Loses distinction between invalid tokens and dependency outages | Use a result type with outcome and reason code |
| Catching all exceptions and returning `401` | JWKS/configuration outages misreported as bad tokens | Classify `Rejected`, `Unavailable`, and `InternalFailure` |
| Using exception messages as API responses | Leaks tokens, claims, key paths, or configuration | Map to stable public error codes |
| Using library exception classes directly in business logic | Tightly couples the application to one library | Normalize at the adapter |
| Parsing claims and authorizing before verification | Forged tokens can self-assert subjects/roles | Create principals only after verification completes |
| Conflating missing scope with invalid token | Corrupts metrics and client behavior | Separate verification from authorization |
| Treating JWKS timeout as `signature invalid` | Misdiagnosis and unnecessary credential refreshes | Use `Unavailable` |
| Retrying every exception | Request storms and replay side effects | Conditional retries with bounded backoff |
| Returning internal reason codes publicly | Creates an oracle probing tokens/keys/policies | Use generic protocol-compliant responses |
| Logging full tokens for debugging | Bearer credentials stored across multiple systems | Log minimal metadata, redact before writing |
| Caching verification results indefinitely | Expired/revoked tokens or keys remain trusted | Bound TTL by `exp`, key state, and policy |
| Skipping contract tests when changing libraries | Error semantics change silently | Run shared adapter test vectors |

## 14. Standardization Implementation Checklist

**Contract Design**

- Explicitly define `Valid`, `Rejected`, `Unavailable`, and `InternalFailure`.
- Separate verification result from authorization decision.
- Standardize internal reason codes independent of vendor exceptions.
- Specify which fields populate the principal/security context.
- Construct the context only after all token profile validation passes.

**Library Adapter**

- Catch and map known errors per stage.
- Use structured error codes when supported by the library.
- Avoid parsing exception messages for logic when better options exist.
- Never catch-all to `invalid token`.
- Redact raw tokens and claims from default exceptions/logs.
- Test the adapter with shared test vectors.

**API and Operations**

- Map invalid credentials, insufficient permissions, and dependency failures to appropriate responses.
- Use `401` for invalid credentials, `403` for insufficient permissions, and `503`/5xx for dependency/service failures per contract.
- Never expose stack traces, JWKS URIs, key paths, or tokens.
- Apply timeouts, bounded retries, backoff, jitter, and circuit breakers.
- Fail closed when unable to verify; never bypass checks.
- Log reason codes and correlation IDs, never credentials.
- Monitor outcome rates, reason codes, and dependency latency.
- Re-verify error semantics after every library upgrade or replacement.

**Key takeaway:** Standardizing results helps applications separate valid credentials, rejected credentials, insufficient permissions, and operational outages. The adapter translates library-specific exceptions/results into a stable internal contract; the application layer uses principals only after verification completes. Never turn every exception into `401`, never use unverified claims, and never return internal details to clients. Failing closed means refusing to accept when verification cannot be established; responses must still distinguish invalid tokens from unavailable verification services.

### Reference Standards

- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `invalid_request`, `invalid_token`, `insufficient_scope` error responses and related HTTP statuses.
- **RFC 7515 — JSON Web Signature (JWS):** signature verification and protected header handling.
- **RFC 7516 — JSON Web Encryption (JWE):** JWE content decryption and authentication.
- **RFC 7519 — JSON Web Token (JWT):** registered claims and token interpretation.
- **RFC 8725 — JSON Web Token Best Current Practices:** issuer, audience, and algorithm validation, and distinguishing token profiles.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** validation requirements for JWT access tokens.
- **RFC 9110 — HTTP Semantics:** semantics of HTTP status codes and responses.
