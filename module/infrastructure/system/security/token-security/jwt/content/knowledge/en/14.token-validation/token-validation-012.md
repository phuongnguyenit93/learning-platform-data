# Failing Closed Safely on Missing Config, Bad Keys, or Failed Checks

## 1. Fail Closed Is the Core Principle of JWT Verification

When a system uses JWTs to make access decisions, it may allow a request only after proving the token is valid against a trusted policy. If verification cannot complete due to missing configuration, inability to find a trusted key, cryptographic library errors, or failure of a mandatory check, the outcome must be **no access granted**.

This principle is commonly called **fail closed** or **default deny**: whenever a trustworthy security decision cannot be reached, the system denies the operation. Its opposite is **fail open**, continuing to allow access because a check failed or could not run. In a token verification flow, fail open can turn a configuration or infrastructure incident into an authentication bypass.

Fail closed does not mean every error must return the same HTTP status code or that every failure is a token error. Distinguish:

- Invalid token: reject the credential.
- Invalid config or key: the verifier lacks conditions to operate safely.
- Temporarily unavailable dependency: unable to verify at that moment, so still deny access and report an appropriate operational error.
- Valid token lacking permission: authentication succeeded, yet deny the action under authorization policy.

This lesson belongs to the **Token Verification** chapter of the **Security - JSON Web Token (JWT)** module. The content applies generally to issuers, verifiers, API gateways, and resource servers, independent of programming language or framework.

## 2. How Do Fail Closed and Fail Open Differ?

### 2.1. Decision Rule

A verifier may return an allow result only when all mandatory conditions pass:

1. Validation configuration is valid and active.
2. Token has a supported format and structure.
3. Algorithm is in the policy's allowlist.
4. Key is selected from a trusted source, with right type and right usage.
5. Signature is valid under that exact algorithm.
6. Required claims and time validity pass.
7. Token belongs to the right issuer, audience, and credential type.
8. Mandatory revocation, session, and authorization policies pass.

If any mandatory condition fails or cannot be evaluated, the system must not grant access.

### 2.2. Examples of Fail Open vs. Fail Closed

| Scenario | Fail open (insecure) | Fail closed (principled) |
| --- | --- | --- |
| Missing issuer config | Skip issuer check | Fail startup/readiness or reject requests |
| Empty algorithm allowlist | Accept token-declared algorithm | Treat configuration as invalid; do not verify |
| Unable to read key | Use default key or skip signature | Do not verify; deny access |
| Invalid signature | Skip verify step so request proceeds | Reject token |
| Unable to fetch JWKS | Trust header key or accept unsigned token | Use cached keys still valid per policy; otherwise reject |
| Verification library throws error | Catch error and return success | Classify error and deny access |
| Missing required claim | Fill in default value and continue | Reject token |
| Unable to check mandatory revocation status | Skip revocation check | Deny or report verification service temporarily unavailable |

### 2.3. Simple Rule

**Only an explicit verification success may proceed to authorization.** Never interpret `unknown`, `error`, `timeout`, `missing`, `malformed`, or `unsupported` states as `valid`.

A verification function should not return merely a bare boolean without distinguishing operational causes. Nevertheless, no matter how granular internal classification is, only an explicit authentication success may advance.

## 3. Missing or Invalid Verification Configuration

### 3.1. Configuration That Must Exist

Depending on token type and architecture, a verifier typically needs trusted configuration for:

- Accepted issuer or set of issuers.
- Expected audience of the current API/resource.
- Permitted JWS algorithm list.
- Trusted key source: static keys, configured JWKS endpoint, or managed key store.
- Key selection policy, including `kid` handling.
- Required claims, token lifetimes, and permitted clock skew.
- Token type and corresponding authorization policy.
- Revocation/introspection policy if required by the system.

Not every JWT requires the exact same set of claims per RFC. What matters is that the verifier explicitly defines **which claims are mandatory for the specific token type and API**. If a policy-required claim lacks policy configuration, the verifier must never synthesize a default value.

### 3.2. Missing Issuer or Audience

Without knowing which issuer is trusted, the verifier has no basis to verify origin. Without knowing the expected audience, the verifier cannot prove the token was issued for the API handling the request.

Do not:

- Accept any `iss` value in the token.
- Ignore `aud` simply because the payload carries a valid signature.
- Use issuer or audience taken from an unauthenticated request as trusted policy.
- Automatically fetch JWKS from a token-supplied URL.

In multi-issuer systems, an unauthenticated `iss` claim in the payload may serve as an **index to select a pre-registered issuer config**. After signature verification, the verifier must still confirm `iss` matches that config's issuer exactly. Values in the token must never invent a new issuer or key source.

### 3.3. Missing or Empty Algorithm Allowlist

The verifier must obtain permitted algorithms from trusted configuration. If this list is empty, unreadable, or invalid, that is a configuration error. Do not:

- Accept every algorithm declared by the token.
- Implicitly enable `none`.
- Switch from RSA to HMAC or from one algorithm to another.
- Select algorithms based on library capabilities rather than policy.
- Use an unapproved default algorithm.

A valid policy must bind algorithms to the corresponding issuer, token type, and key type.

### 3.4. Missing Configuration at Startup

If a component required for verification is missing, the safe choice is typically:

1. Do not mark the service as ready.
2. Do not accept requests needing JWT verification as if operating normally.
3. Log a configuration error with an identifier and non-sensitive diagnostic info.
4. Transition to ready only after valid configuration is loaded and fully validated.

Depending on architecture, fail startup immediately or keep the process alive with readiness marked unhealthy. The mandatory rule is never serving requests with missing validation policy.

### 3.5. Runtime Configuration Changes

If runtime config reload is supported:

- Parse and validate the entire new config before publishing.
- Check issuer, audience, allowlists, key sources, and key/algorithm constraints.
- Atomically swap the active config only with a complete, valid version.
- Never let requests observe a half-old, half-new config state.
- Do not retain old config if it has been revoked, violates policy, or contains keys marked compromised.

Retaining a **last-known-good configuration** during a transient update failure is acceptable only if the old config remains valid, unrevoked, and allowed by policy. If that cannot be proven, mark the service unready or deny verification.

## 4. Missing, Malformed, or Untrusted Keys

### 4.1. Key Not Found

For JWS using asymmetric keys, verifiers typically look up keys by `kid` in a trusted key set. If not found:

1. Check `kid` exists and has the right data type.
2. Search within the key set configured for the corresponding issuer.
3. If using remote JWKS, perform at most one refresh per policy and rate limits.
4. If the key still does not exist, reject the token.

Never use an arbitrary key simply because it happens to verify the signature. The key must belong to the right issuer and right usage.

### 4.2. Malformed or Wrong-Type Keys

Failures to reject:

- Corrupted or incompletely parsed JWK/PEM/DER.
- RSA key whose modulus fails minimum size per JWA/policy.
- EC key not on the curve required by the algorithm.
- OKP key with unsupported `crv` or mismatching algorithm.
- HMAC key that after decoding is too short or fails entropy policy.
- Key missing mandatory components or having invalid parameters.
- Public/private key pair mismatch when the issuer needs to sign.
- Metadata `kty`, `crv`, `alg`, `use`, or `key_ops` conflicting with policy.

Never auto-repair broken keys, truncate bytes, swap curves, or try a different key type just to make a token verify.

### 4.3. No Default Keys to Rescue Requests

A severe bug occurs when key lookup fails and the app falls back to:

- Default secrets such as `secret`, `change-me`, or sample strings.
- Development keys in production.
- Public keys embedded in the token or fetched from unauthenticated URLs.
- Retired or compromised old keys.
- A key from another issuer sharing the same `kid`.

These shortcuts destroy trust boundaries. If no valid key exists, the result must be unverifiable.

### 4.4. Key ID and Key Sources

`kid` is only an identifier, not proof a key is trustworthy. The verifier must look up `kid` in the key set configured for the issuer; never use it directly as a file path, query, or URL.

Headers like `jku` or `x5u` must never cause the verifier to fetch arbitrary token-specified resources. If remote key sources are needed, the endpoint must be preconfigured/pre-registered and protected by network policies, TLS, redirect controls, caching, and origin checks.

## 5. JWKS Fetch Errors and Cache Handling

### 5.1. No Connectivity to JWKS

If the JWKS endpoint is unavailable, the verifier must never assume tokens are valid. Distinguish:

- **Valid cached key exists:** continue verifying with that key while the cache stays within TTL and policy permits.
- **Expired cached key exists:** use only within an explicit policy-defined maximum stale window, provided no key revocation/compromise notice exists and the risk model allows it.
- **No matching key exists:** cannot verify; deny access.
- **Unable to fetch JWKS and unable to prove key remains trusted:** deny access and report infrastructure dependency failure.

No single stale-cache rule fits all systems. High-sensitivity systems may disallow expired keys altogether; others may allow a short stale window to tolerate network blips. Either way, bounds must be configured, measured, and documented—never extended indefinitely.

### 5.2. New `kid` While JWKS Fails

If a token carries a `kid` not yet in cache while JWKS is unreachable, the verifier has no basis to trust the new key. Reject requests until the key can be fetched and verified from the trusted source.

Do not:

- Skip signature verification.
- Use a similar-looking or arbitrary old key.
- Trust an embedded `jwk` in the header unless permitted by profile with an explicit trust mechanism.
- Fetch arbitrary header URLs.
- Accept the token because the issuer "looks right."

### 5.3. Preventing Refresh Storms and DoS

Attackers can send many tokens with random `kid`s to force continuous JWKS fetches. Controls needed:

- Rate-limit refreshes.
- Use single-flight/request coalescing so concurrent requests wait on one refresh.
- Briefly negative-cache nonexistent `kid`s with bounded capacity/TTL.
- Limit response size, JWK count, and fetch timeout.
- Fetch only from configured endpoints.
- Never let a failed refresh flip the verifier into fail open.

Rate limits and caching protect resources; they do not make an unverified key trustworthy.

### 5.4. Revoked or Compromised Keys

If a key is marked compromised, stop using it immediately even if it remains in cache or token signatures still validate mathematically. Propagate revocation status and invalidate caches on incident demand.

A last-known-good key set may only be retained while keys inside it remain policy-approved. When revocation info arrives, revocation status must take precedence over availability.

## 6. Unsupported Algorithms or Key Mismatches

### 6.1. Allowlist and Header Algorithms

Protected headers remain unauthenticated until the signature verifies. The verifier may read `alg` to match against policy, but never let that value dictate the verification mechanism.

Reject when:

- `alg` is missing or mistyped.
- `alg` is not in the allowlist.
- `alg` is `none` at an endpoint requiring signatures.
- Algorithm is unsupported by the library or profile.
- Declared algorithm mismatches the key type.
- Required parameters or critical headers are unsupported.

### 6.2. Do Not Fall Back Across Algorithm Families

For example, a verifier expects `RS256` while a token declares `HS256`. Never treat the RSA public key as an HMAC secret to "try if it works." That is an algorithm confusion vulnerability.

Likewise:

- Do not verify `RS256` using `PS256` mechanics.
- Do not use curve P-384 for `ES256`.
- Do not use an `OKP` key as an `EC` key.
- Do not silently substitute Ed25519 for Ed448.
- Do not downgrade to weaker algorithms when the library lacks support for the requested algorithm.

Each issuer/token type must have an explicit algorithm policy bound to the matching key type and parameters.

### 6.3. Reject Unrecognized Critical Headers

If the protected header contains `crit`, the verifier must support and enforce every extension marked critical. If any extension is unknown, unsupported, or cannot be properly executed, reject the token.

Never ignore `crit` and proceed with verification as if the extension weren't there.

## 7. Invalid Signatures and Token Structure

### 7.1. JWS Format Errors

Reject the token if:

- Segment count does not match the serialization accepted by the endpoint.
- Base64URL is malformed or undecodable.
- Header or payload is not valid JSON per policy.
- Signature length or format is invalid.
- Token exceeds size limits.
- Unsupported header parameters appear.
- Token uses a serialization different from what the endpoint expects.

If an endpoint accepts only JWS Compact, do not guess or fall back to JWE, nested JWTs, or another format.

### 7.2. Invalid Signatures

Missing, wrong, or unverifiable signatures must result in rejection. Causes can include:

- Tampered payload or header.
- Wrong public key or secret.
- Wrong algorithm/hash/padding/curve.
- Wrong ECDSA DER/raw signature encoding.
- Truncated, padded, or transport-corrupted signature.
- Cryptographic library error or timeout.

Never skip verification on exceptions, return `true` in a catch block, or treat an `unknown` state as valid.

### 7.3. Never Trust Claims Before Signature Verification Succeeds

Headers and payloads may be parsed earlier for routing or structural checks, yet remain **untrusted input**. Never use `sub`, `role`, `scope`, `iss`, `aud`, or any claim to grant privileges before the signature is verified.

In multi-issuer systems, an unverified `iss` claim may only select an existing issuer config. Afterward, match the issuer strictly and check audience.

## 8. Claims and Token Policy Failures

### 8.1. Missing Required Claims

If policy mandates a claim that is missing or mistyped, reject. Examples:

- Missing `iss` in token types requiring an issuer.
- Missing `aud` or audience not containing the current API.
- Missing `exp` when access-token policy requires expiration.
- Invalid data types for `exp`, `nbf`, or `iat`.
- `scope` or `roles` violating defined structure.
- Missing token-type distinguishing claims when required by profile.

Never synthesize default claims or coerce invalid types into valid values.

### 8.2. Expired or Not-Yet-Valid Tokens

The verifier must check `exp` and `nbf` per policy:

- `exp`: time when the token ceases to be accepted.
- `nbf`: time before which the token is not yet accepted.
- `iat`: issuance time; may be checked to bound token age or detect anomalous values.

NumericDate in JWT counts seconds since Unix epoch. Permit only small clock skew if defined by policy. Never arbitrarily inflate leeway when facing clock errors or rejected tokens.

If the system clock is untrustworthy and policy requires time checks, the verifier cannot make valid decisions; fix the time source or reject verification.

### 8.3. Wrong Issuer, Audience, or Token Type

A valid signature does not mean the token fits every API. Reject when:

- `iss` mismatches the configured issuer.
- `aud` omits the current resource's audience.
- Token type mismatches the credential type required by the endpoint.
- An ID token is presented instead of an access token or vice versa.
- Token scopes/roles do not meet needed permissions.

Apply separate validation rules per token type and endpoint to avoid confusion across structurally similar JWTs.

## 9. Infrastructure and Verification Dependency Failures

### 9.1. KMS/HSM or Cryptographic Service Unavailable

If the verifier relies on KMS/HSM or a remote verification service and that dependency times out, errors, or becomes unreachable:

- Do not skip verification.
- Do not switch to an unapproved local key.
- Do not try another algorithm.
- Deny access and record the dependency failure.
- Transition readiness/health per operational policy if the outage impacts all verification capability.

If the system holds a validated local public key permitted for local verification, it may use that copy per policy. Never improvise undesigned fallback mechanisms.

### 9.2. Revocation or Introspection Service Unavailable

JWTs are often verified locally, yet some systems also require checking session state, denylists, token revocation, or introspection.

If policy requires that check for access decisions, an unreachable dependency means the token cannot be proven allowed. Deny access or report the service temporarily unavailable.

Skip a dependency check only if an explicitly designed policy permits doing so with bounded risk and prior approval. Never alter policy ad hoc during an outage.

### 9.3. Timeouts and Retries

Retries help with transient network glitches, provided:

- Bounded timeouts.
- Limited retry counts.
- Backoff with jitter.
- Circuit breakers and concurrency limits where needed.
- No unbounded JWKS refreshes or KMS calls.
- Never letting a request pass once retries exhaust without explicit verification success.

Exhausting retries without verification still results in denying access.

## 10. Error Handling and HTTP Responses

### 10.1. Distinguishing Token Errors from Service Errors

Fail closed is the security decision; HTTP status codes should reflect the incident type accurately:

| Scenario | Typically appropriate response | Notes |
| --- | --- | --- |
| Missing token or invalid bearer token | `401 Unauthorized` | May include `WWW-Authenticate: Bearer` challenge |
| Valid token lacking permission/scope | `403 Forbidden` | Authentication passed, authorization failed |
| Invalid verifier config | Service unready; if requests still arrive, deny access | Operational error, not proof of bad token |
| Mandatory JWKS/KMS/introspection temporarily unavailable | May return `503 Service Unavailable` | Deny access; indicates system cannot currently verify |
| Unexpected internal error | Appropriate `5xx` per architecture | Never turn exceptions into success |

These are standard HTTP guidelines; API contracts and deployment profiles may refine specifics. Regardless of status code, operations must never be allowed before verification succeeds.

### 10.2. Do Not Disclose Verification Details to Clients

Do not return information such as:

- Secrets or private key material.
- Full internal JWKs or key store locations.
- Cryptographic library parser details or stack traces.
- Full tokens or sensitive signing inputs.
- Detailed reasons enabling attackers to distinguish internal steps in oracle-prone setups.

Clients generally need only know credentials are invalid or the service cannot process right now. Operational details belong in controlled internal logs.

### 10.3. Internal Error Classification

Maintain clear internal error categories, for example:

| Internal error code | Meaning | Decision |
| --- | --- | --- |
| `CONFIG_MISSING` | Missing mandatory policy | Not ready / deny |
| `CONFIG_INVALID` | Invalid or conflicting config | Not ready / deny |
| `TOKEN_MALFORMED` | Malformed token | Reject |
| `ALG_NOT_ALLOWED` | Algorithm outside allowlist | Reject |
| `KEY_NOT_FOUND` | No trusted key found | Reject |
| `KEY_INVALID` | Key has wrong format/type/parameters | Reject or not ready if config error |
| `KEY_SOURCE_UNAVAILABLE` | Mandatory key source unavailable | Deny / dependency unavailable |
| `SIGNATURE_INVALID` | Invalid signature | Reject |
| `CLAIM_INVALID` | Missing or invalid required claim | Reject |
| `REVOCATION_UNAVAILABLE` | Unable to check mandatory revocation status | Deny / dependency unavailable |
| `AUTHZ_DENIED` | Valid token lacking sufficient permissions | Deny |

These names are merely design examples. Exact strings are not required; what matters is distinguishing input errors, configuration errors, key errors, dependency errors, and authorization errors.

## 11. Fail-Closed Verification Pseudocode

### 11.1. General Verification Flow

~~~text
function authorizeRequest(token, verifierPolicy, keyResolver):
    if verifierPolicy is missing or invalid:
        return DENY(CONFIG_INVALID)

    if verifierPolicy.expectedIssuer is empty:
        return DENY(CONFIG_MISSING)

    if verifierPolicy.allowedAlgorithms is empty:
        return DENY(CONFIG_INVALID)

    if verifierPolicy.expectedAudience is empty:
        return DENY(CONFIG_MISSING)

    parsed = strictParseExpectedJwtFormat(token)
    if parsed failed:
        return DENY(TOKEN_MALFORMED)

    header = parsed.protectedHeader
    if header.alg is missing:
        return DENY(ALG_NOT_ALLOWED)

    if header.alg not in verifierPolicy.allowedAlgorithms:
        return DENY(ALG_NOT_ALLOWED)

    if header contains unsupported critical parameters:
        return DENY(UNSUPPORTED_HEADER)

    keyResult = keyResolver.resolveOnlyFromTrustedSources(
        configuredIssuer = verifierPolicy.expectedIssuer,
        kid = header.kid,
        algorithm = header.alg
    )

    if keyResult is unavailable:
        return DENY(KEY_SOURCE_UNAVAILABLE)

    if keyResult has no matching trusted key:
        return DENY(KEY_NOT_FOUND)

    if key does not match algorithm, issuer or key policy:
        return DENY(KEY_INVALID)

    signingInput = originalHeader64 + "." + originalPayload64
    if signature verification is not explicitly successful:
        return DENY(SIGNATURE_INVALID)

    claims = parsePayloadStrictly(parsed.payload)
    if claims parsing failed:
        return DENY(CLAIM_INVALID)

    if claims.iss != verifierPolicy.expectedIssuer:
        return DENY(CLAIM_INVALID)

    if expected audience is not present in claims.aud:
        return DENY(CLAIM_INVALID)

    if required expiry is missing or now >= claims.exp:
        return DENY(CLAIM_INVALID)

    if claims.nbf exists and now < claims.nbf:
        return DENY(CLAIM_INVALID)

    if token type or other required claims fail:
        return DENY(CLAIM_INVALID)

    if required revocation check is unavailable:
        return DENY(REVOCATION_UNAVAILABLE)

    if revocation or authorization policy denies:
        return DENY(AUTHZ_DENIED)

    return ALLOW(validatedClaims)
~~~

The pseudocode emphasizes that only the final branch allows access. In real implementations, parsers, key resolvers, and JOSE libraries must strictly follow standards; never write custom crypto primitives. If any operation throws an exception or returns an indeterminate status, the orchestration layer must map it to an appropriate deny result.

### 11.2. Token Signing Must Also Fail Closed

The same principle applies to issuers:

- No valid private key: do not issue tokens.
- Key store/KMS unavailable: do not omit the signature.
- Algorithm disallowed by policy: do not switch to another algorithm.
- Generated signature has wrong format or cannot verify with the corresponding public key: do not issue the token.
- Never produce unsigned JWTs as a substitute when the signer fails.

Pseudocode:

~~~text
function issueAccessToken(claims, signingPolicy, signer):
    if signingPolicy is missing or invalid:
        return ISSUE_FAILURE(CONFIG_INVALID)

    if signingPolicy.algorithm not in approvedAlgorithms:
        return ISSUE_FAILURE(ALG_NOT_ALLOWED)

    if signing key is missing, invalid, retired or compromised:
        return ISSUE_FAILURE(KEY_INVALID)

    result = signer.sign(claims, signingPolicy)
    if result is not explicitly successful:
        return ISSUE_FAILURE(SIGNING_FAILED)

    if output does not match expected JWS format:
        return ISSUE_FAILURE(SIGNATURE_FORMAT_INVALID)

    return result.token
~~~

Never return empty tokens, unsigned tokens, or tokens signed with sample secrets on any error branch.

## 12. Health Checks, Readiness, and Resilience

### 12.1. Distinguishing Liveness and Readiness

- **Liveness:** whether the process is still running.
- **Readiness:** whether the service is qualified to receive requests requiring verification.
- **Dependency health:** whether JWKS, KMS/HSM, time sources, revocation stores, or mandatory services are operational.

A persistent configuration error can fail readiness even while the process stays alive. This stops orchestrators from sending traffic to a verifier lacking valid policy.

Avoid letting a brief JWKS timeout trigger continuous process restarts if caches and readiness policies can absorb it. Equally, never keep readiness green indefinitely when no trustworthy keys remain.

### 12.2. Policy-Driven Readiness

A service can be considered ready when:

- Validation policy parses and validates cleanly.
- At least one valid issuer/audience/algorithm configuration exists as needed.
- Key sources can supply trusted keys or valid cached keys per policy.
- Crypto providers and key resolvers can run mandatory operations.
- Time sources are trustworthy if expiration checks are mandatory.

Exact conditions depend on architecture. Readiness must never report healthy merely because the process bound a network port.

### 12.3. Atomic Configuration Updates

When updating JWKS or policies:

1. Fetch/receive new data.
2. Parse and validate full structure.
3. Check key types, curves/moduli, metadata, and issuer.
4. Apply revocation or compromised-key notices.
5. Build a complete snapshot.
6. Publish the snapshot atomically.
7. Retire old snapshots per cache and rotation policies.

Never let the verifier read a partially updated key set. If the new version is invalid, do not publish partial data; keep the old snapshot only while it remains permitted to trust.

## 13. Logging, Monitoring, and Incident Response

### 13.1. Logging Enough for Investigation

Internal logs may record:

- Timestamp and request/correlation ID.
- Configured issuer.
- `kid` and `alg` after length/type bounding.
- Error group: malformed, key not found, signature invalid, claim invalid, dependency unavailable.
- Key source/cache version used.
- JWKS refresh status and cache age.
- Readiness/dependency health outcomes.

Never log HMAC secrets, private keys, full tokens, sensitive payloads, or reusable credentials. If a specific token must be investigated, use a safe fingerprint per approved workflow with restricted log access.

### 13.2. Metrics and Alerting

Monitor:

- Token rejection rates by error category.
- Key lookup failures or unknown `kid` counts.
- JWKS refresh error rates, cache age, and refresh counts.
- KMS/HSM errors and signing/verification latency.
- Invalid configuration or reload failure counts.
- Readiness transitions.
- Invalid signature or disallowed algorithm rates.

A sudden spike in unknown `kid`s may reflect unsynchronized rotation or a DoS attempt. A spike in SIGNATURE_INVALID may indicate tampered tokens, wrong key deployment, or format conversion bugs. Analyze by source and timing rather than automatically relaxing checks.

### 13.3. Runbook When a Verifier Rejects En Masse

1. Identify whether failures stem from config, key parsing, JWKS, KMS/HSM, signatures, or claims.
2. Check recent changes to issuers, audiences, allowlists, `kid`s, key sets, and rotations.
3. Confirm the active public key belongs to the right issuer and remains trusted.
4. Check cache age, JWKS endpoint health, and refresh limits.
5. Check clock synchronization and expiration policies.
6. Restore valid config/key sets through controlled workflows.
7. Re-enable readiness only after verification works and safety tests pass.
8. If key compromise is suspected, prioritize revocation and rotation; never roll back to keep trusting a compromised key.

Never resolve an incident by temporarily disabling signature verification or accepting all algorithms.

## 14. Testing Fail Closed

### 14.1. Configuration Tests

| Case | Expected outcome |
| --- | --- |
| Missing issuer | Startup/readiness fails or denies |
| Missing audience | Startup/readiness fails or denies |
| Empty allowlist | Config invalid, no verification |
| Unconfigured JWKS endpoint | Does not pull URLs from tokens |
| Config has conflicting issuer/algorithm | Reject loading config |
| Config reload error | Does not publish broken snapshot |
| Key marked compromised | Not used even if still in cache |

### 14.2. Key and Signature Tests

- Nonexistent key or `kid` not found.
- Malformed JWK/PEM/DER.
- Wrong `kty`, `crv`, modulus, or key usage.
- Undersized HMAC secret.
- Invalid, truncated, or byte-appended signature.
- `alg` is `none` or outside allowlist.
- Algorithm mismatches key type.
- Verification library throws error or times out.

All must result in denying access.

### 14.3. Dependency Tests

- JWKS timeout, DNS error, or TLS validation failure.
- JWKS returns invalid JSON or invalid key set.
- New `kid` appears while JWKS is unavailable.
- KMS/HSM unreachable.
- Mandatory revocation/introspection service times out.
- Untrustworthy time source.
- Stale cache past limit.

The verifier may continue using cached data only if policy explicitly allows it and the key has not been revoked. All other cases must deny.

### 14.4. Claims and Authorization Tests

- Missing `iss`, `aud`, or `exp` when required by policy.
- Wrong `iss` or mismatched audience.
- Expired token or before `nbf`.
- Wrong token type.
- Insufficient scope/role.
- Token with valid signature but revoked.

Never confuse "valid signature" with "authorized to access."

## 15. Common Misconceptions

**"If JWKS is unreachable, just skip verification to keep the service up."** False. Only cached keys still permitted by policy may be used; if no trusted key is available, deny access.

**"Missing config can fall back to defaults temporarily."** False for trusted issuers, audiences, algorithms, or keys. Unapproved defaults create unintended trust boundaries.

**"Catching exceptions and returning success prevents outages."** False. An exception in a security step is never a successful verification result.

**"A token with a valid signature needs no claims checks."** False. Signatures do not prove appropriate audience, expiration, token type, or permissions.

**"On unknown kid, try every available key."** Bad practice. Search only within the trusted key set bound to the issuer and algorithm; never try out-of-policy keys.

**"Last-known-good is always safe forever."** False. Old keys can be revoked or compromised; stale caches must be bounded and honor revocation notices.

**"Fail closed means always returning 401."** Not necessarily. Bad tokens typically return 401; insufficient permissions typically return 403; unavailable verification dependencies can return 503. The common thread is denying access.

**"Failing closed safely means halting the entire system."** Not necessarily. You can keep the process running, mark readiness unhealthy, or reject only flows dependent on broken config. Just never serve requests by skipping checks.

## 16. Self-Check Questions

1. How does fail closed differ from fail open in a JWT verification flow?
2. Why must an empty algorithm allowlist be treated as a configuration error?
3. If an unverified `iss` claim selects an issuer config, what must be re-checked after the signature validates?
4. When a JWKS endpoint is unavailable, what conditions permit using cached keys?
5. Why must default or development keys never be used when key lookup fails?
6. If the verification library throws an exception, why can't the request be treated as valid?
7. Distinguish 401, 403, and 503 in a fail-closed system.
8. Under what conditions may a last-known-good configuration be kept, and when must it be discarded?
9. If revocation/introspection is a mandatory check and that service times out, how should the system handle it?
10. What negative tests are needed to prove a verifier truly fails closed?

## 17. Standards and References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515), JWS structure and protected headers.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517), JWK/JWKS and key metadata.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518), JWS algorithms and key parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519), claims and NumericDate.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), bearer token handling and authentication error responses.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), recommendations on verifying algorithms, keys, issuers, audiences, and JWT types.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), semantics of HTTP status codes such as 401, 403, and 503.
