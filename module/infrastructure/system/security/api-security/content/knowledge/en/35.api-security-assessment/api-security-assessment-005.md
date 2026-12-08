# Testing Authentication, Tokens, and Key Rotation

Authentication, tokens, and key rotation form an interconnected chain of controls governing how an API identifies callers, bounds permissions, and revokes credentials when needed. An endpoint may validate JWTs properly under normal conditions yet still accept tokens with the wrong audience, expired tokens due to clock skew, ID tokens in place of access tokens, or tokens signed with a revoked key. Similarly, key rotation can break authentication for legitimate users if the new public key has not propagated, or continue accepting forged tokens if an old public key is retained too long after a private key compromise.

Testing must cover the entire lifecycle: credential issuance, verification, usage, refresh, expiration, revocation, key rotation, and incident response. The goal is to prove the system accepts only credentials from the right source, for the intended purpose, within validity bounds, and within scope—while also rotating keys without introducing windows of incorrect validation or breaking revocation.

Within API security, testing must examine both authentication at the gateway/resource server and authorization at the endpoint, object, and workflow layers. A valid token only establishes a caller or client identity according to an issuer; it does not by itself prove the caller is authorized to read every object, call every function, or perform every business state transition.

## 1. Objectives and Testing Scope

A test plan should answer the following questions:

- Does the API reject requests with missing, malformed, or invalid credentials?
- Are tokens verified against the configured issuer, audience, algorithms, and keys?
- Are expired, not-yet-valid, revoked, or wrong-type tokens rejected?
- Are scopes, roles, tenants, and object authorizations enforced on the right endpoints?
- Do refresh tokens implement rotation, replay resistance, and session revocation?
- Are API keys stored, scoped, and revoked safely?
- Are certificates/mTLS verified for chain, identity, and validity status?
- Does key rotation maintain proper overlap, refresh caches, and remove old keys on schedule?
- When a key or secret is compromised, can the system block old credentials rapidly and verifiably?
- Do logs, traces, error responses, and test artifacts avoid leaking tokens or keys?

### 1.1. Distinguishing Key Concepts

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is the caller or workload? | Verifying JWT, API key, session, or client certificate |
| Authorization | What may the caller do on which resource? | Scopes, roles, tenant/object policies |
| Token validation | Does the credential have valid structure, signature, issuer, audience, and lifetime? | Validating a JWT access token |
| Token lifecycle | How are credentials issued, refreshed, revoked, and expired? | Refresh token rotation |
| Key management | How are keys generated, stored, distributed, rotated, and revoked? | JWKS and signing key versions |

A test suite that verifies only token signatures is insufficient. It can miss authorization flaws, token replay, refresh-token reuse, stale key caches, or credentials still accepted after revocation.

## 2. Building an Authentication Inventory Before Testing

Catalog each endpoint category and its applicable authentication mechanism. Never assume the entire API uses a single token type.

| Endpoint Category | Common Mechanism | What to Check |
|---|---|---|
| Public/read-only | Anonymous or scoped API key | Rate limits, public data only, no unintended write access |
| User API | OAuth 2.0 access token/JWT or opaque token | Issuer, audience, expiry, scope, user/tenant context |
| Admin API | User token with privileged role/scope, step-up/MFA | Privilege boundaries, session age, auditing |
| Service-to-service | Client credentials, workload identity, or mTLS | Client identity, audience, scope, certificate binding |
| Webhook ingress | HMAC/asymmetric signature, timestamp | Raw body, signature, replay protection, and key rotation |
| Legacy integration | API key or Basic authentication over TLS | Key storage, expiry, restrictions, and migration |

For each group, document issuer/provider, audience/resource server, algorithms or credential types, lifetimes, revocation mechanisms, key sources, cache policies, and owners. The inventory should also identify which endpoints permit anonymous access, which require user identities, and which accept only workload identities.

### 2.1. Creating Test Principals

Prepare representative test identities:

- Anonymous caller.
- Authenticated user lacking permissions.
- User with read permission but no write permission.
- User in tenant A and user in tenant B.
- Tenant administrator and system administrator.
- API client holding read-only scope.
- Workload identities for service A and service B.
- Expired, revoked, or cross-environment credentials.

Never use real production accounts or production tokens in automated tests. Provision dedicated identities and keys for the test environment that can be recreated and revoked after each test run.

## 3. Testing Authentication at the HTTP Boundary

Verify baseline request handling before testing claims or signatures in depth.

| Scenario | Expected Result |
|---|---|
| Missing `Authorization` header on protected endpoint | Rejected per contract, typically `401` |
| Header missing scheme or missing credential | Rejected; do not guess token type |
| Unsupported authentication scheme | Rejected |
| Empty or whitespace-only Bearer token | Rejected |
| Duplicate headers or conflicting credentials | Rejected per explicit parser rules |
| Truncated token, extra characters, or bad encoding | Rejected |
| Credential sent in query string | Rejected unless explicitly permitted by contract; avoid tokens in URLs |
| Token in cookie on Bearer-only endpoint | Do not automatically treat cookies as valid credentials |
| Oversized header | Rejected within bounds; no uncontrolled resource consumption |

Do not let parsers silently pick the first or last credential when multiple `Authorization` headers are present. Proxies and applications must handle duplicate headers, whitespace, commas, and header normalization consistently.

### 3.1. Verifying Authentication Failures Cause No Side Effects

For every unauthenticated request:

- Do not create, modify, or delete domain objects.
- Do not enqueue business jobs.
- Do not call providers using server-side credentials.
- Do not record the operation as successful.
- Do not return private data in responses.
- Log audit/security events as required without storing raw tokens.

Test both paths through the gateway and direct calls to the application if the architecture could expose the origin. If the gateway authenticates and forwards identity headers, the application must verify the gateway origin and never trust client-supplied identity headers.

## 4. Testing JWT Access Tokens

JWTs typically consist of a header, payload, and signature. Successfully decoding the payload does not mean the token is valid. Resource servers must verify signatures and required claims per contract.

### 4.1. Verifying Signatures and Algorithms

Create test cases for:

- Token with a valid signature using a trusted key.
- Token with one byte modified in the header, payload, or signature.
- Token signed by a key not belonging to the configured issuer.
- Token using an algorithm outside the allowlist.
- Token using algorithm `none` or missing a signature when the API requires signatures.
- Token suffering from symmetric/asymmetric algorithm confusion.
- Token carrying a nonexistent `kid`.
- Token carrying a valid `kid` belonging to another issuer's key.
- Token containing `jku` or `x5u` headers pointing to an attacker-controlled URL.
- Token with malformed JSON header/payload, duplicate claims, or oversized structure.

Resource servers must pin accepted algorithms via trusted configuration. Never choose the verification algorithm solely because the JWT header requests it. `kid` must only look up keys within the configured issuer's JWKS/keystore; never use it to construct arbitrary file paths, secret paths, or URLs.

Never fetch keys from `jku`/`x5u` headers inside incoming tokens unless the protocol and trust model are explicitly designed for it with strict allowlists and SSRF controls. In standard OAuth/OIDC, JWKS URIs must come from trusted issuer configuration or verified metadata.

### 4.2. Verifying Required Claims

| Claim | Negative Test | Expected Result |
|---|---|---|
| `iss` | Wrong or missing issuer when required | Rejected |
| `aud` | Audience omits the current API | Rejected |
| `exp` | Expired token | Rejected beyond allowed clock skew |
| `nbf` | Token not yet valid | Rejected |
| `iat` | Issued-at unreasonably far in the future | Rejected per policy |
| `sub` | Missing or wrong-type subject when required | Rejected |
| `scope`/`scp` | Missing or malformed scope | Authentication may succeed; authorization must deny actions requiring the scope |
| `client_id`/`azp` | Disallowed client | Rejected per policy |
| `jti` | Replayed token ID when replay protection is required | Rejected or duplicate detected |
| `typ`/token-use | ID token used instead of access token | Rejected |

Not every claim is mandatory in every JWT profile. Tests must align with the issuer's contract and token type. For instance, `scope` typically governs authorization; a token may pass authentication yet be denied on endpoints requiring that scope.

### 4.3. Token Confusion

A system may issue multiple JWT types: access tokens, ID tokens, password reset tokens, email verification tokens, or service tokens. Never allow one token type to substitute for another merely because the same issuer signed both.

Check:

- ID tokens cannot be used as API access tokens.
- Password reset tokens cannot invoke business endpoints.
- Tokens intended for API A cannot call API B when audiences differ.
- User tokens cannot act as workload identities.
- Test/staging tokens are rejected in production.
- Tokens with wrong `token_use` or `typ` claims are rejected.

Separate issuers, audiences, key sets, or token profiles as needed. Never rely solely on client-supplied claim names; claims must reside inside verified tokens and be interpreted against a trusted profile.

### 4.4. Valid Scope Does Not Imply Access to Every Object

Once a token is valid, test authorization independently:

- Read-scoped tokens cannot call write endpoints.
- Tenant-admin tokens can act only on objects within their tenant.
- User A's token cannot read User B's objects unless policy allows.
- Tenant claims must not be honored if membership was revoked under consistency requirements.
- Swapping object IDs in URLs/bodies does not bypass object-level authorization.

## 5. Testing Opaque Tokens and Token Introspection

Opaque tokens contain no self-verifiable claims like JWTs; resource servers typically call an authorization server/introspection endpoint or use a stateful validating gateway.

Check:

- Valid active tokens are accepted.
- Inactive, expired, or revoked tokens are rejected.
- Introspection responses missing required fields or having wrong types are handled safely.
- Introspection timeouts/5xx responses follow the configured fallback policy.
- Clients cannot spoof introspection responses.
- Introspection caches enforce appropriate TTLs and invalidate upon revocation.
- Tokens from other issuers/clients are rejected.
- Scopes/audiences/resources are enforced per endpoint.

If the introspection service is unavailable, never default to treating tokens as active. Approved cached results within validity bounds may be used for low-risk actions; sensitive actions should fail closed or require step-up per policy. Document maximum staleness because long caches delay revocation.

## 6. Testing Access Token and Refresh Token Lifecycles

Access tokens typically have short lifetimes to bound exposure upon compromise. Refresh tokens live longer and carry authority to mint new access tokens, so they require stricter protection.

### 6.1. Access Tokens

Check:

- TTL matches profile and environment.
- `exp`, `nbf`, and `iat` are handled accurately.
- Tokens are rejected before `nbf` or past `exp` outside clock skew.
- Revoked tokens or outdated session versions are rejected per policy.
- Logout/account disablement takes effect within the published revocation SLA.
- Tokens with a different audience cannot access the current API.
- Tokens omit unnecessary sensitive data.
- Tokens copied to clients or logs are never exposed in responses/debug output.

Because JWT access tokens can be verified offline, immediate revocation is difficult without denylists, session versions, introspection, or short lifetimes. Verify actual behavior rather than assuming logout automatically invalidates all issued JWTs.

### 6.2. Refresh Token Rotation

With refresh token rotation, each valid use issues a new refresh token and invalidates the previous one. This limits replay risk from stolen tokens.

Test:

1. A current refresh token exchanges for a new access token and a new refresh token.
2. The old refresh token is rejected after use.
3. Resubmitting the old refresh token triggers reuse detection per policy.
4. Reuse revokes the entire associated token family/session.
5. Two concurrent refresh requests do not spawn two valid token branches unintentionally.
6. Expired or revoked refresh tokens cannot mint new access tokens.
7. Logout/session revocation invalidates refresh tokens.
8. Clients losing responses after server rotation recover safely without reopening old tokens indefinitely.

### 6.3. Refresh Token Reuse Detection

If an old token is reused after rotation, the token may have been stolen. The server should emit a security event and enforce appropriate revocation policies—not merely return an error while keeping the active token family alive.

Also test legitimate network retries: the client sends a refresh request, the server rotates successfully, yet the response drops. The design must specify whether a grace window, idempotency, or client recovery flow is supported. Any grace window must be narrow, bound to the client/session, and prevent arbitrary attacker replay.

### 6.4. Storing Refresh Tokens

When storing refresh tokens server-side, store hashes or appropriate verifiers instead of plaintext tokens whenever architecture permits. Associate tokens with family/session, client, issuance time, expiry, revocation status, and reuse-detection metadata. Never log tokens in audits or exceptions.

## 7. Testing API Keys

API keys typically represent applications/clients or integrations rather than end users. Even a valid API key requires appropriate scopes, quotas, tenant mappings, and object policies.

Tests:

- Valid keys are accepted in their designated environment.
- Wrong, missing, expired, or revoked keys are rejected.
- Tenant A's key cannot access Tenant B's data.
- Read-only keys cannot execute write operations.
- Keys respect IP/network or endpoint restrictions when required by policy.
- Old keys become invalid after rotation.
- Keys never appear in URLs, logs, traces, or error responses.
- Keys are never returned again after initial creation when one-time reveal is required.
- Swapping prefixes/key IDs does not cause the system to misread another credential.

### 7.1. Storing API Keys

API keys carry high entropy and can be stored as hashes/HMACs for request verification; plaintext storage for re-display is unnecessary. A common design uses:

- A public identifier/prefix for record lookup.
- A secret portion with sufficient entropy.
- A hash or HMAC using a separately managed server-side pepper.
- Metadata for owner, scope, tenant, `created-at`, expiry, and `last-used`.
- Active/revoked status and version.

If using an HMAC pepper, protect the pepper inside a KMS/secret manager with a rotation plan. Compare verifiers appropriately; never store plaintext keys in databases purely for display convenience.

### 7.2. API Key Rotation

Allow issuing a new key, updating clients, verifying traffic on the new key, and revoking the old key. A short overlap window where both keys remain valid may be supported. Track `last-used` per key to confirm clients have migrated off the old key before revocation.

Never retain old keys indefinitely because a single client has not upgraded. If a long overlap is unavoidable, assign an owner, deadline, and explicit alerts.

## 8. Testing mTLS and Certificate-Based Authentication

mTLS authenticates clients at the TLS layer using certificates. For service-to-service APIs, verify both the certificate chain and the identity represented by the certificate.

Test:

- Valid certificates chaining to a trusted CA with matching SAN/identity are accepted.
- Self-signed certificates or untrusted CAs are rejected.
- Expired or not-yet-valid certificates are rejected.
- SAN mismatches against service identity are rejected.
- Certificates with inappropriate EKU/key usage are rejected.
- Revoked certificates are handled per CRL/OCSP or the deployed revocation mechanism.
- Staging certificates cannot authenticate against production.
- Proxies cannot spoof identity headers without valid mTLS/workload identity.

### 8.1. Certificate Rotation

A typical rotation workflow includes:

1. Issuing a new certificate with the proper identity/SAN.
2. Updating trust bundles or allowlists if the CA/issuer changes.
3. Deploying the new certificate to workloads.
4. Verifying handshakes and identities across all instances/regions.
5. Monitoring handshake errors and traffic using the old certificate.
6. Revoking or distrusting the old certificate after the overlap window.

If root/intermediate CAs change, distribute the new trust anchor before switching client certificates. Never disable peer verification to work around rotation failures.

## 9. Key Rotation for JWT/JWKS

Key rotation replaces signing or encryption keys on schedule, near end-of-life, or upon signs of compromise. With asymmetric JWT signing, the issuer holds the private key to sign; resource servers typically need only the public key to verify.

### 9.1. Planned Phased Rotation

Reference workflow:

1. Generate a new key pair in KMS/HSM or key management system.
2. Publish the new public key in JWKS with a new `kid`.
3. Wait for resource servers to refresh JWKS and confirm the new key is loaded.
4. Begin signing new tokens with the new private key.
5. Retain the old public key in JWKS during the overlap period.
6. Wait for tokens signed with the old key to expire, accounting for maximum token lifetime, clock skew, JWKS cache TTL, and propagation margin.
7. Remove the old public key from JWKS.
8. Verify new tokens remain valid and expired old tokens are rejected.
9. Record audit logs for key version, actor, timestamp, and outcome.

Never delete the old public key immediately upon signing with the new key, as valid in-flight tokens will be rejected prematurely. Conversely, do not retain the old key longer than necessary, as it prolongs acceptance of tokens signed by the old private key.

### 9.2. Calculating the Overlap Window

Overlap must cover valid tokens issued right before cutover. Measure from the last moment the issuer signs with the old key:

`overlap >= maximum access-token lifetime + accepted clock skew + JWKS cache/propagation margin`

This is an estimate for routine rotation, not a universal formula for every system. Account for rollout duration, CDN/proxy caches, slow network regions, and special token rules. If access token TTLs vary by client, use the highest permitted bound.

### 9.3. Testing the JWKS Cache

Resource servers typically cache JWKS to avoid calling the issuer on every request. Check:

- Cache refreshes per `Cache-Control`/TTL or defined policy.
- New keys are picked up within rollout timeframes.
- Upon encountering an unknown `kid`, verifiers perform rate-limited JWKS refreshes.
- Unknown `kid` values do not trigger request storms against the issuer.
- Caches do not retain revoked public keys beyond allowed limits.
- Multiple instances/regions update consistently.
- JWKS endpoint timeouts/5xx responses fail safely.
- Malformed JWKS responses or duplicate `kid` entries are handled safely.

Never let every token with a random `kid` trigger an unbounded fetch. Throttle refreshes, short-term negative-cache unknown keys, and bound concurrency. Negative caches also need short TTLs so newly published keys are not rejected for too long.

### 9.4. Verifying Key Selection

- `kid` must be looked up inside the configured issuer's JWKS.
- Keys must match policy on `kty`, `use`, `key_ops`, and algorithm.
- Reject encryption keys on endpoints performing signature verification.
- Never select keys from token-supplied URLs or filesystem paths.
- Reject ambiguous duplicate `kid` keys.
- Never infer algorithms from keys or token headers.

## 10. Emergency Rotation Upon Signing Key Compromise

Routine rotation prioritizes overlap to avoid disruption. When a private signing key leaks, the priority flips: block forged tokens as quickly as possible. Never keep a compromised key trusted merely to wait out TTLs.

An emergency runbook must:

1. Identify the affected key ID/version and issuer scope.
2. Halt signing with the compromised key.
3. Revoke or mark the key untrusted in resource servers.
4. Issue a new key pair and publish the new public key.
5. Invalidate JWKS caches or activate an emergency deny list by `kid`.
6. Revoke at-risk sessions/refresh tokens or token families.
7. Audit tokens issued during the compromise window.
8. Monitor and reject requests presenting the old key ID.
9. Verify every instance/region received the emergency policy.
10. Investigate the leak source and preserve audit/incident evidence.

If attackers possess the private key, they can forge JWTs with arbitrary claims. Simply deleting the key from JWKS is insufficient while resource servers hold stale caches. You need rapid emergency propagation and verification of actual cache/instance states.

### 10.1. Key Revocation and Token Revocation Are Distinct

Revoking a signing key invalidates all tokens signed by that key, including legitimate ones. Revoking a specific session/token requires separate mechanisms such as token denylists, session versions, introspection, or refresh-token family revocation.

Choose controls matching incident scope:

| Incident | Control |
|---|---|
| One stolen refresh token | Revoke token/family and detect reuse |
| One locked user | Revoke user sessions/tokens or check account state |
| Leaked API key | Revoke the specific key and issue a new one |
| Compromised signing private key | Emergency key revocation, cache invalidation, and audit of signed tokens |
| Compromised KMS/HSM or issuer | Broad incident response, key rotation, and verification of issuer trust and sessions/tokens |

## 11. Clock Skew, Caches, and Distributed State

Token validation depends on time. If nodes experience clock drift, the same token may be valid in one region and expired in another.

Test:

- Clocks ahead/behind within allowed skew bounds.
- `exp` just past the current timestamp.
- `nbf` just crossed by the current timestamp.
- Tokens with future `iat`.
- Loss of NTP/time synchronization.
- Nodes/regions with differing clock drift.
- Delayed JWKS cache refreshes.
- Delayed revocation event propagation across regions.

Allow only small, clearly defined, monitored clock skew. Never widen skew broadly to mask time-sync bugs. Sensitive actions requiring up-to-date revocation state should check a central store or fail closed when data is overly stale.

### 11.1. Revocation Caching

If resource servers cache token/session state, define:

- Maximum TTL.
- Invalidation on logout/account disablement.
- Inter-region propagation lag.
- Behavior when the revocation store fails.
- Verification that caches received key/session revocations.

Test immediately after token revocation, after cache refresh, across different instances, and across failover regions. Document the maximum duration a token remains accepted post-revocation; this is a security SLO requiring agreement.

## 12. Testing Authorization After Authentication

A valid token does not imply every request is allowed. For each endpoint, test separately:

- Principal lacking function permission.
- Read-only scope calling a write endpoint.
- Tenant A user swapping an ID to Tenant B's object.
- User whose membership was revoked while an old token remains unexpired.
- Role changes while an existing access token remains valid.
- API client calling a user-only endpoint or vice versa.
- Token carrying a tenant claim no longer matching current membership.
- Workflow state disallowing the action despite caller role.

If roles/permissions reside inside JWTs, decide whether staleness up to TTL expiry is acceptable or whether session versions/introspection are required. Never assume claims in a token always reflect current state.

## 13. Testing in Spring Security

Spring Security provides test support for verifying authentication contexts and authorization rules. Understand which layer each test actually exercises.

### 13.1. Mock JWT for Authorization Tests

Example using MockMvc:

~~~java
mockMvc.perform(get("/api/invoices")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_invoice:read"))))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/invoices")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_invoice:read"))))
    .andExpect(status().isForbidden());
~~~

This test is useful for verifying endpoint mappings and authority-based authorization. However, the `jwt()` request post-processor injects a test authentication directly; it does not test real JWT signatures, JWKS, issuers, or key rotation. Never treat it as proof that cryptographic validation works.

### 13.2. Testing Real JWT Signatures

For decoder/resource server integration tests:

- Generate dedicated RSA/EC test key pairs inside the test.
- Sign JWTs using the test private key.
- Configure the decoder to trust only the test public key/test JWKS.
- Send tokens via real HTTP `Authorization` headers.
- Tamper with the payload post-signing and verify rejection.
- Sign tokens with a different key and verify rejection.
- Alter issuer/audience/expiry and verify the validator rejects them.
- Update the test JWKS endpoint to simulate rotation and cache refresh.

Never use production private keys or query production JWKS in CI. Use an internal mock JWKS server or deterministic test fixtures.

### 13.3. Testing AuthenticationEntryPoint and Error Responses

Verify:

- Missing/invalid/expired tokens return statuses per contract.
- Bearer challenges are preserved through gateways.
- Responses omit raw tokens or detailed exceptions.
- Authentication failures are not mistakenly converted into `403`.
- Authorization denials return appropriate statuses without leaking cross-tenant objects.

### 13.4. Testing API Keys and mTLS

MockMvc alone does not verify TLS handshakes. For mTLS, run integration tests against a real server/proxy or test harness with client certificates to verify trust chains, SANs, expiry, and revocation. API keys must be tested through the actual filter against hashed keys in a test store, including rotation and revocation.

## 14. Comprehensive Test Matrix

| Category | Test Case | Expected Result |
|---|---|---|
| HTTP authentication | Missing/malformed/duplicate credentials | Explicitly rejected |
| JWT signature | Modified payload/signature | Rejected |
| Algorithm | `none`, disallowed algorithm, key-type confusion | Rejected |
| Issuer/audience | Wrong issuer/audience | Rejected |
| Time claims | Expired, future `nbf`/`iat` | Rejected per skew policy |
| Token type | ID token or reset token calling API | Rejected |
| Scope | Valid token lacking scope | Authentication succeeds, authorization denies |
| Opaque token | Inactive/revoked/introspection timeout | Does not default to active |
| Refresh | Refresh token reuse/concurrent refresh | Replay detected, no multiple valid families created |
| API key | Wrong/expired/revoked/cross-tenant | Rejected |
| mTLS | Wrong CA/SAN/expired/revoked certificate | Handshake or authentication rejected |
| JWKS rotation | New key published, old key overlap, old key removed | New tokens valid, old tokens valid only within window |
| JWKS failure | Timeout, malformed response, unknown `kid` flood | Does not fail open; bounded refreshes |
| Emergency revoke | Compromised `kid` and stale cache | Tokens signed by key blocked within SLA |
| Clock | Drift across instances/regions | Consistent decisions per skew policy |
| Authorization | BOLA, role/scope, stale membership | No unauthorized access |
| Logging | Tokens/keys in exceptions/traces | No plaintext credentials |

## 15. Testing Performance and Fault Tolerance

Authentication and key management sit on the request path, so verify both latency and resilience:

- JWKS refreshes do not occur on every request.
- Unknown `kid` values do not trigger request storms.
- Introspection caches reduce latency without exceeding maximum staleness.
- Secret manager/KMS outages do not cause resource servers to accept tokens unconditionally.
- Rotating multiple keys does not cause verifiers to load unbounded keys.
- Oversized tokens are bounded before expensive parsing.
- Deep or malformed certificate chains do not cause CPU exhaustion.
- Concurrent refreshes do not create race conditions.
- Revocation events propagate within target timeframes.

Configure timeouts, connection pools, retry budgets, and circuit breakers for JWKS/introspection/KMS dependencies. Never retry infinitely or fall back to skipping signature verification when dependencies fail.

## 16. Auditing, Logging, and Monitoring

Monitor:

- Authentication successes/failures by issuer, client, and endpoint template.
- Token validation reason codes without disclosing sensitive data.
- Unknown `kid`, JWKS fetches, cache age, and refresh failures.
- Expired token and issuer/audience mismatches.
- Refresh token reuse and family revocations.
- API key creation/rotation/revocation and `last-used`.
- Certificate expiries, handshake failures, and trust bundle versions.
- Signing key versions, rotation events, and propagation lag.
- Emergency denylist/cache invalidation status.
- Authorization denials and cross-tenant access attempts.

Never log access tokens, refresh tokens, API keys, private keys, or full `Authorization` headers. When correlation is needed, log pseudonymized token IDs/`jti` or safe policy-compliant fingerprints rather than raw credentials. Key management audits must record actor, key ID/version, timestamp, approval/change reference, and outcome.

### 16.1. Required Alerts

- Tokens signed with an untrusted `kid`.
- Unusual spikes in unknown `kid` values.
- JWKS cache exceeding maximum staleness.
- Resource servers failing to pick up a new key version.
- Refresh token reuse exceeding baseline.
- Old API keys still used past rotation deadlines.
- Certificates nearing expiry or revoked yet still sending traffic.
- Sudden surge in audience mismatches from an issuer.
- Emergency revocations failing to reach all instances/regions.
- Authentication failures spiking after deployments or config changes.

## 17. Key Rotation Testing Procedures

### 17.1. Routine Rotation

1. Use a test issuer and new key pair.
2. Publish the new public key to JWKS.
3. Confirm all verifiers load the new key.
4. Mint new tokens using the new key.
5. Confirm new tokens validate across all instances/regions.
6. Confirm old tokens remain valid during overlap.
7. Wait for old tokens to expire plus skew/cache margins.
8. Remove the old key from JWKS.
9. Confirm old tokens are rejected after caches refresh.
10. Confirm new tokens stay valid and audit logs are complete.

### 17.2. Compromise Rotation

1. Mark the old key compromised in the test environment.
2. Stop signing with the old key.
3. Activate emergency deny by `kid`.
4. Invalidate JWKS caches on verifiers.
5. Publish the new key and switch the issuer.
6. Call the API across all instances/regions using tokens signed by the old key.
7. Confirm old tokens are rejected within SLA.
8. Confirm new tokens are accepted.
9. Revoke related sessions/refresh tokens per incident policy.
10. Verify logs/audits contain no private keys or plaintext tokens.

Do not use normal overlap periods in compromise tests if doing so keeps a leaked key trusted.

## 18. Common Mistakes

- **Decoding JWTs only:** payload reads fine while signatures/claims go unverified.
- **Trusting the algorithm in the header:** attackers can exploit algorithm confusion.
- **Trusting `kid` or URLs in tokens:** can trigger out-of-boundary key lookups or SSRF.
- **Skipping audience checks:** tokens issued for another service get accepted.
- **Using ID tokens as access tokens:** protocol token confusion.
- **Skipping expiry/`nbf`/clock skew checks:** expired or future tokens are accepted.
- **Relying purely on offline JWTs:** logout/account disablement does not revoke tokens immediately.
- **Not rotating refresh tokens:** stolen refresh tokens can be replayed long-term.
- **Not detecting refresh-token reuse:** misses signs of replay.
- **Storing API keys in plaintext:** database/log leaks expose credentials directly.
- **Sharing keys across environments:** staging tokens may be accepted in production.
- **Deleting public keys too early:** valid in-flight tokens fail.
- **Keeping compromised public keys too long:** forged tokens remain accepted.
- **Unbounded JWKS caches:** old keys remain trusted indefinitely.
- **Unknown `kid` causing unbounded fetches:** attackers overload the issuer.
- **Testing only with mock JWTs:** leaves signatures, JWKS, and rotation untested.
- **Not testing every region:** some instances retain stale keys or revocation state.
- **Logging `Authorization` headers:** tokens leak into observability platforms.

## 19. Pre-Release Checklist

- [ ] Endpoint and authentication mechanism inventory is complete.
- [ ] Missing, malformed, duplicate, and invalid credentials are tested.
- [ ] JWT signatures are verified against an algorithm allowlist.
- [ ] Issuer, audience, expiry, not-before, and token type are enforced.
- [ ] `kid` lookups are restricted to the trusted issuer's key set without arbitrary token URLs.
- [ ] ID token/access token confusion and cross-environment tokens are tested.
- [ ] Scope/function/object/tenant authorizations are tested separately.
- [ ] Opaque token introspection defines clear timeouts, cache TTLs, and fail-safe behavior.
- [ ] Refresh token rotation, reuse detection, concurrent refreshes, and logout are tested.
- [ ] API keys store verifiers/hashes with scopes, owners, expiries, rotation, and revocation.
- [ ] mTLS verifies chain, SAN, EKU, expiry, and revocation.
- [ ] New JWKS keys are published before signing new tokens.
- [ ] Overlap accounts for token TTL, clock skew, JWKS cache, and propagation.
- [ ] Old keys are removed after the valid window; compromises follow emergency revocation.
- [ ] JWKS unknown `kid`, cache invalidation, and multi-region propagation are tested.
- [ ] Clock skew and revocation propagation are bounded and monitored.
- [ ] Real tests run through decoders/gateways; mock authorization tests are distinct from crypto integration tests.
- [ ] Production keys/tokens are excluded from CI and test fixtures.
- [ ] Logs/traces/errors exclude tokens, API keys, and private keys.
- [ ] Audits and alerts cover key rotation, refresh reuse, key compromise, and stale caches.
- [ ] Routine and emergency runbooks exist, including verifying policy rollout across all instances.

Testing authentication, tokens, and key rotation must prove both sides: legitimate credentials continue working within defined bounds, while invalid, expired, revoked, or untrusted-key credentials are rejected. When tests cover HTTP boundaries, token profiles, refresh/replay, API keys, mTLS, JWKS caches, routine rotation, and emergency revocation, the API achieves stronger assurance that identities and trust keys remain secure across their entire lifecycle.
