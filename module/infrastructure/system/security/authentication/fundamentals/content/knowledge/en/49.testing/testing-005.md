# Token validation test

**Token validation testing** is the testing activity that verifies a system accepts tokens only from the right issuer, for the right recipient, within the right validity period, for the right purpose, and meeting cryptographic policy before using claims to establish a principal or decide permissions. A structurally valid token with a valid signature can still be unacceptable if its issuer, audience, token type, scope, revocation status, or proof-of-possession is improper.

In module **SECURITY_AUTHENTICATION_FUNDAMENTALS**, learners explore identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. A token is evidence issued within a trust relationship; validation testing must verify that entire boundary from issuer and keys to resource servers, applications, and requested actions.

Key point: **token testing must prove both that valid cases are accepted and invalid cases are rejected**. Testing a single JWT with a valid signature is insufficient. You must test invalid signatures, wrong algorithms, wrong issuers/audiences, expired tokens, untrusted keys, revoked tokens, replay, parser edge cases, and how the system behaves when verification dependencies are unavailable.

## 1. Objectives and scope of token validation testing

The goal is to verify that validators and resource servers enforce the token contract properly. Tests must answer:
- Which authority issued the token?
- Which key/trust anchor verifies the token signature or proof?
- Which resource/client is the token intended for?
- Is the token still within its validity window?
- Does the token belong to the right profile and intended purpose?
- Are claims parsed and interpreted consistently?
- Are permissions inside the token sufficient for the resource/action?
- Are revocation, session, or credential states checked per policy?
- When JWKS, introspection, or networks fail, does the system preserve proper security behavior?
- Do validation errors leak sensitive details or log tokens?

### 1.1. Validation vs. authentication and authorization

| Concept | Question | Example |
| --- | --- | --- |
| **Token validation** | Is the token trustworthy and permitted in this context? | Verify signature, issuer, audience, expiry, token type. |
| **Authentication** | Which principal does the token prove per protocol? | Identify subject from a verified access token. |
| **Authorization** | Is the principal permitted to act on this resource? | Insufficient scope or resource belongs to another tenant. |
| **Session management** | How is access state maintained and revoked? | Logout, idle timeout, refresh rotation, revocation. |

A valid token does not mean a user may access every resource. Conversely, authorization must never run on claims from an unvalidated token.

### 1.2. Token scope

This article focuses on JWS-signed JWT access tokens, opaque/reference access tokens verified via introspection, OIDC ID Tokens in login flows, sender-constrained tokens like DPoP or mTLS-bound tokens, refresh tokens and token families at the lifecycle/revocation level, claims/scopes/roles, and token validation in gateways, APIs, services, and federation.

Not all tokens are JWTs. Never apply JWT parsers or rules to opaque tokens, API keys, SAML assertions, or certificates.

## 2. Defining the token profile before writing tests

Validators must know which profile a token belongs to. The same JWT string can carry different meanings across protocols or services.

### 2.1. Access tokens vs. ID Tokens

| Attribute | Access token | OIDC ID Token |
| --- | --- | --- |
| Purpose | Grant access to resource servers. | Convey authentication outcome to an OIDC client. |
| Audience | Authorized resources/APIs. | OIDC client ID. |
| Consumer | Resource server. | OIDC relying party/client. |
| Claims | Scope, client, subject, resource context per profile. | Issuer, subject, audience, auth time, nonce, and identity claims. |
| Interchangeable? | No. | Never send an ID Token to an API in place of an access token. |

Tests must verify that APIs reject ID Tokens when endpoints require access tokens. Checking a valid signature without checking token purpose can permit token substitution.

### 2.2. JWT vs. opaque tokens

JWTs typically carry serialized, signed, or encrypted headers and claims. Opaque tokens are typically references that cannot be reliably interpreted by clients; resource servers call introspection or use an agreed mechanism.

Test suites should separate both paths:
- JWT: bounded parsing, checking profile, algorithm, key, signature, and claims.
- Opaque: introspection, active state, audience/resource, scope, expiry, and failure behavior.

Never attempt to decode opaque tokens or treat dot-separated strings as proof of a valid JWT.

### 2.3. Writing a validation contract

Before writing tests, document the issuer allowlist, audience/resource identifiers, token types/profiles, allowed signing algorithms, key sources and rotation procedures, required claims and semantics, clock skew, scope/role mappings, revocation/introspection policies, and sender constraints if applicable.

The contract is the standard for defining expected results. Never infer profiles from a single sample token.

## 3. JWT validation pipeline to test

A reference pipeline:

    Receive token
       |
       v
    Enforce size and syntax limits
       |
       v
    Parse protected header safely
       |
       v
    Select trusted issuer and key source
       |
       v
    Enforce algorithm allowlist
       |
       v
    Verify cryptographic signature
       |
       v
    Validate issuer, audience and token profile
       |
       v
    Validate time and required claims
       |
       v
    Check revocation / sender constraint if required
       |
       v
    Build principal and continue authorization

Internal ordering and structure may vary, but claims must never be used for trust decisions before signature and profile validation complete.

### 3.1. Headers are untrusted before verification

JWT headers are sender-supplied input. Before signature verification, do not trust **`alg`**, **`kid`**, **`jku`**, **`x5u`**, **`crit`**, or any value to alter trust configuration.

**`kid`** may serve as a lookup index within a trusted, preconfigured JWKS. It is not a URL, not a file path, and must never be concatenated directly into arbitrary queries.

### 3.2. Claims are untrusted before verification

Never use **`sub`**, **`role`**, **`scope`**, **`tenant`**, **`email`**, or **`is_admin`** to grant privileges prior to verifying signature and profile. Unsigned tokens or tokens with invalid signatures cannot yield trusted principals.

## 4. Testing signatures and algorithms

### 4.1. Valid signatures

Positive tests must prove:
- Tokens signed with a test private key corresponding to a public key in the trusted JWKS.
- Validator selects the right key by **`kid`** or profile.
- Signature is verified over the exact signing input.
- Token is accepted only with configured algorithms.
- Principal and claims post-validation match expected fixtures.

Use dedicated test keys, never production private keys or real user tokens.

### 4.2. Invalid signatures

Negative tests should include:
- Modifying one byte in the payload after signing.
- Modifying the header without re-signing.
- Altering the signature.
- Using a different public key.
- Using a token signed by another issuer.
- Truncated tokens or empty segments.
- Invalid signature encoding.
- Key type incompatible with the algorithm.
- Token with a non-existent **`kid`**.

Every case must be rejected and create no authenticated principal.

### 4.3. Algorithm confusion

Validators must maintain an algorithm allowlist per trust configuration. Minimum tests:
- Reject **`alg: none`**.
- Reject algorithms outside the allowlist.
- Do not accept HS256 when policy allows only RS256/ES256.
- Do not interpret an RSA public key as an HMAC secret.
- Do not allow headers to choose algorithms incompatible with key types.
- Check key rotation configs do not accidentally widen the allowlist.

Never select the algorithm solely from the token header. Headers are untrusted input; verifier configuration dictates permitted algorithms.

### 4.4. Key types and curves

For RSA, EC, or OKP, check that key type matches algorithm, RSA modulus/key size meets policy, EC curves are supported and match profile, key material is validly formatted, keys are not misused across purposes, and public keys have no duplicate/conflicting metadata causing wrong selection.

Do not test only successful algorithms; test that weak keys, malformed keys, and key type mismatches are rejected.

## 5. Issuer, audience, and token purpose

### 5.1. Issuer (`iss`)

Test:
- Exact matching configured issuer.
- Issuer differing by one character.
- Issuer with different scheme/host/path.
- Issuer not in allowlist.
- Issuer from another tenant.
- Altered issuer signed by a key not belonging to that authority.

Never normalize issuers arbitrarily such that two distinct URLs collapse into one authority. Issuer mappings must be explicit and exact per trust configuration.

### 5.2. Audience (`aud`)

Test:
- Audience matching the resource server.
- Audience intended only for another client.
- Missing audience.
- Audience of wrong data type.
- Array audience with and without the expected value.
- Multi-audience tokens per profile.
- Token meant for API A sent to API B.

Resource servers must validate their own audience. A valid signature does not permit using a token across every API.

### 5.3. Authorized party and client context

For profiles with **`azp`**, **`client_id`**, or client context, test protocol-accurate semantics:
- Client is authorized to receive tokens.
- **`azp`** matches when an ID Token has multiple audiences per OIDC rules.
- Never substitute client ID for resource audience.
- Never take client context from caller-asserted headers.
- Tenant/client mappings do not mix across environments.

### 5.4. Token type and substitution

Check:
- Access tokens are accepted at APIs matching the profile.
- ID Tokens are rejected at resource endpoints.
- Refresh tokens cannot be used as access tokens.
- Tokens meant for one protocol cannot be reused in another.
- **`typ`** or profile markers are checked when required by profile.
- Structurally valid JWTs with the wrong purpose are still rejected.

For JWT access tokens following specific profiles, verify type markers per contract, such as **`at+jwt`** when RFC 9068 applies. Do not impose this marker on JWTs not using that profile.

## 6. Testing time and required claims

### 6.1. `exp`, `nbf`, `iat`

Time tests:
- Unexpired token.
- Token just expired.
- Long-expired token.
- Future **`nbf`**.
- Future **`iat`** outside clock skew.
- Missing **`exp`** when required by profile.
- **`exp`**, **`nbf`**, **`iat`** with wrong data types.
- Negative times, integer overflows, or invalid formats.
- Tokens with lifetimes exceeding policy.
- Exact boundary at expiration timestamp.

Use a controllable clock in tests instead of waiting in real time.

### 6.2. Clock skew

A small clock skew allowance may be needed for servers with time drift. Test tokens within allowed skew, tokens beyond skew, verifier clocks skewed forward/backward, cluster nodes with unsynchronized clocks, NTP/clock source failures, and token expiry right near boundaries.

Do not set skew excessively wide to mask clock sync failures or stretch token lifetimes past policy.

### 6.3. Required claims and claim types

Check required claims per profile:
- **`iss`**, **`sub`**, **`aud`**, **`exp`**, **`iat`**.
- **`jti`** if the system uses identifiers or replay tracking.
- **`scope`**/**`scp`** per access token contract.
- **`client_id`**, **`azp`**, **`auth_time`**, **`acr`**, **`amr`**, **`nonce`** when required by protocol.
- **`cnf`** when sender-constrained.

Test missing, null, mistyped, empty, overly long, duplicate, or unusually deeply nested claims. Parsers and validators must share consistent semantics; never silently coerce types to accept invalid input.

### 6.4. Subject and identity mapping

**`sub`** has meaning only within an issuer namespace. Test:
- Identical **`sub`** from two distinct issuers must represent two distinct identities unless mapping states otherwise.
- Never merge accounts solely on matching emails.
- Missing or invalid subjects handled per profile.
- Tenant/resource mappings align with issuer and audience.
- Unverified email claims cannot serve as proof of ownership when policy requires verified emails.

Principals should be identified by issuer-subject pairs or verified stable mappings, not merely display names/emails.

## 7. Scope, role, and authorization claims

Token validation and authorization are related yet separate steps. Tests must prove the validator does not turn arbitrary claims into privileges.

### 7.1. Scope

- Sufficient scope for the endpoint.
- Missing scope.
- Read-only scope when request demands write.
- Malformed or duplicate scopes.
- Scope belonging to another resource.
- Scopes interpreted inconsistently by parsers.
- Scopes granted more broadly than policy intends.

APIs must reject unauthorized actions, typically returning appropriate authorization errors after validating the token.

### 7.2. Role and group claims

Test valid roles within the right issuer/tenant, roles from another tenant, client-injected role claims in forged tokens, wrong-case role names if contract is case-sensitive, oversized or truncated group lists, revoked roles still cached in older tokens, and changed role-to-permission mappings.

Tokens can reflect a permission snapshot at issuance time. For sensitive privileges, authorization freshness/version checks or server-side policies are needed rather than trusting stale roles indefinitely.

### 7.3. Tenant isolation

Use two tenant fixtures:
- Tenant A token accessing Resource A: allowed per policy.
- Tenant A token accessing Resource B: denied.
- Same subject across different issuers/tenants: do not confuse principals.
- Client-sent tenant headers must not override the verified tenant in the token.
- Queries/database lookups must bind tenants from the trusted principal.

## 8. JWKS and key rotation tests

### 8.1. Trusted JWKS source

Test fetching JWKS from configured issuers, active TLS/hostname validation, ignoring token-supplied **`jku`**/**`x5u`** unless explicitly permitted by profile, forbidding tokens from specifying arbitrary key-fetch URLs, looking up **`kid`** in trusted key sets, safely rejecting malformed or oversized JWKS responses, and handling duplicate **`kid`** or conflicting metadata safely.

Never fetch keys from arbitrary URLs inside tokens, as that can cause SSRF, trust substitution, or injection of attacker-controlled keys into the validator.

### 8.2. Normal rotation

Test scenario:
1. JWKS holds key K1.
2. Token signed with K1 is accepted.
3. Issuer publishes K2 with an overlap period.
4. K2 token is accepted once the verifier updates keys.
5. K1 token is handled per rotation policy during overlap.
6. K1 is retired; old K1 tokens are rejected after policy limits.
7. Cache refresh and propagation across replicas are verified.

Test both cold starts and warm caches. Do not test only a single instance.

### 8.3. Unknown `kid` and endpoint outages

- Tokens with a new **`kid`** trigger bounded refreshes.
- JWKS endpoint timeouts do not cause the verifier to accept tokens.
- Retries use backoff, avoiding request storms.
- Unknown **`kid`** after refresh remains rejected.
- Expired caches follow stale policies.
- Emergency key revocation can invalidate caches.
- Caches are not retained indefinitely due to refresh failures.

### 8.4. Key compromise

Simulate a compromised key:
- Emergency deny/revoke key is distributed.
- All verifiers receive status within target timeframes.
- Tokens signed by the revoked key are rejected.
- Stale caches do not override emergency denies.
- Incident logs/audits record actions without private keys.
- Rollover to new keys functions properly.

## 9. Opaque tokens and introspection tests

### 9.1. Positive introspection

Verify **`active`** responses, issuer/resource/audience, scope, client, subject, and expiry per contract. Resource servers build principals only from authenticated responses tied to the right token/request.

### 9.2. Negative introspection

Test:
- **`active: false`**.
- Non-existent tokens.
- Expired tokens.
- Revoked tokens.
- Responses missing required fields.
- Mistyped or malformed responses.
- Introspection endpoint returning 401/403/5xx.
- Timeouts, DNS/TLS failures.
- Responses arriving past request timeouts.
- Responses from untrusted issuers.

Never turn a timeout into **`active: true`**. Never use stale responses beyond approved stale windows.

### 9.3. Introspection caches

Test positive caching within TTL, negative caching per policy, cache expiration, revocation events invalidating caches, bounded stale-if-error, cache keys never logging raw bearer tokens, and concurrent misses not causing request storms.

For sensitive actions, cache TTLs may need to be shorter or bypassed. Tests must reflect per-resource policies.

## 10. Revocation, replay, and token lifecycle

### 10.1. Revocation

Test:
- Token/session revoked before request.
- Revocation events propagated to verifiers.
- Token families revoked after refresh token reuse.
- Logout revokes sessions per contract.
- Account disabling or authenticator compromise triggers corresponding policies.
- Offline JWT validation respects known revocation window limits.
- Revocation propagation delay is measured.

Revoking a refresh token does not necessarily invalidate already-issued access JWTs immediately. Tests must verify the actual architecture: introspection, denylists, session versions, token epochs, or expiry.

### 10.2. Replay

Bearer tokens can be replayed by anyone capturing the token while valid. Test:
- Reusing a token on another request within the same audience per bearer semantics.
- Using a token against another audience.
- Reusing a one-time token/authorization code a second time.
- Reusing a consumed **`jti`** if the system operates a replay store.
- Duplicate requests from retries.
- Replaying proof-of-possession with an old nonce.

Do not assume **`jti`** prevents replay automatically. Replay protection exists only when verifiers store and check one-time usage state or apply an equivalent mechanism.

### 10.3. DPoP and mTLS-bound tokens

If tokens have sender constraints:
- Proof signature matches the bound public key.
- **`htu`**/**`htm`** match URL/method per protocol.
- **`iat`** falls within valid windows.
- Proof **`jti`** is not replayed per replay cache.
- Nonces are verified when required.
- **`ath`** binds the right access token if required by profile.
- Key thumbprint matches the **`cnf`** claim.
- mTLS certificates satisfy binding and trust chains.

Test proofs with wrong keys, wrong URLs/methods, old proofs, wrong nonces, different certificates, and unbound tokens. Never treat sender-constrained tokens as valid if proofs are missing or invalid when policy requires them.

## 11. Token parsers and malformed input

Parsers are an attack surface. Tests must bound sizes and prevent parser differentials between gateways and backends.

### 11.1. JWT structure

Test:
- Missing or excessive segments.
- Malformed Base64url.
- Empty or oversized headers/payloads.
- Invalid JSON.
- JSON with duplicate claim names.
- Claims with unexpected data types.
- Deeply nested objects/arrays.
- Unicode edge cases.
- Invalid padding or encoding per profile.
- Signatures with wrong lengths.

### 11.2. Special headers

Test **`crit`**, **`b64`**, **`cty`**, **`typ`**, **`kid`**, and profile extensions:
- Unsupported extensions must be rejected if marked critical.
- Never ignore **`crit`** fields the validator does not understand.
- Do not automatically decompress or process nested tokens outside policy.
- Do not accept conflicting headers across parsers.
- Do not trust unconfigured key URLs or certificate URLs.

### 11.3. Parser differentials

If gateways and backends use different libraries, the same token may be interpreted differently. End-to-end tests must ensure identical issuer/audience checks, duplicate claim handling, algorithm allowlists, time semantics, and scope/role interpretation.

Prefer a standardized validation library or share contract tests across components.

## 12. Testing error handling and side effects

A rejected token must halt before causing side effects.

Verify:
- No session or principal created for invalid tokens.
- No false audit events claiming authentication succeeded.
- No database writes before validation finishes.
- No notifications or jobs dispatched with unverified subjects.
- No stack traces, internal key IDs, or parser details leaked to callers.
- Error responses do not disclose whether tokens or specific accounts exist if that poses enumeration risk.
- Logs carry safe reason codes without raw tokens/headers.
- Retries do not turn invalid tokens into accepted ones.

Separate internal errors from external responses. Detailed reasons may be logged for authorized operators while clients receive standardized errors.

### 12.1. Error taxonomy

Reference taxonomy:
- `malformed_token`
- `invalid_signature`
- `unsupported_algorithm`
- `unknown_key`
- `invalid_issuer`
- `invalid_audience`
- `expired_token`
- `not_yet_valid`
- `invalid_token_type`
- `insufficient_scope`
- `revoked_token`
- `introspection_unavailable`
- `proof_invalid`
- `replay_detected`

Reason codes should be a finite enum. Never include raw claims, tokens, or user input in labels/logs.

## 13. Test fixtures and generating tokens safely

### 13.1. Purpose-built fixtures

Create clear fixtures:
- Valid access token for API A.
- Valid ID Token for client B.
- Untrusted-issuer token.
- Wrong-audience token.
- Expired and not-yet-valid tokens.
- Wrong-key/wrong-algorithm signed tokens.
- Unknown-`kid` token.
- Revoked token.
- Insufficient-scope token.
- Sender-constrained tokens with valid/invalid proofs.
- Active/inactive opaque tokens.

Each fixture has an expected outcome and rationale. Never take one test token and manually tweak it randomly to cover every case.

### 13.2. Test keys

- Use private keys generated specifically for tests.
- Never commit production keys, secrets, or tokens.
- Ephemeral key fixtures may be generated during test setup.
- Never use test keys in production configurations.
- Set realistic key sizes/curves to exercise real libraries.
- Delete runtime-generated fixture private keys after tests.
- If using static fixtures, use strictly synthetic data and test-only repositories.

### 13.3. Token builders

A test token builder should allow configuring headers, claims, keys, algorithms, and clocks to produce both valid and intentionally invalid tokens. Builders must never appear in production paths.

Avoid signing tokens with weak keys via test builders and accidentally reusing them in integration/staging. Isolate test namespaces, configurations, and secret stores.

## 14. Unit, integration, contract, and end-to-end tests

### 14.1. Unit tests

Test validators standalone: signatures and algorithms, issuer/audience/time/profile, required claims and types, scope/role mappings, parser limits, error taxonomy, and clock skew.

Unit tests are fast and deterministic yet insufficient to prove JWKS, introspection, TLS, or gateway wiring.

### 14.2. Integration tests

Wire validators with test issuer/JWKS endpoints, test introspection endpoints, session/revocation stores, API gateways or middleware, clock providers, caches, and key refresh workers.

Simulate timeouts, 5xx responses, malformed JWKS, key rotation, and delayed revocation events.

### 14.3. Contract tests

Issuers and resource servers must agree on token profiles, required claims, audiences, algorithm/key metadata, scope semantics, expiry/skew, error responses, and rotation/revocation behaviors.

Contract tests catch issuer claim or algorithm changes that break verifiers. Never automatically loosen validation just to “fix” new tokens without reviewing the trust contract.

### 14.4. End-to-end tests

Execute real flows:
1. User/client authenticates with test IdP.
2. IdP issues tokens per profile.
3. Client sends tokens to the resource API.
4. API validates and builds the principal.
5. Authorization checks permissions.
6. Revoke or expire token/session.
7. Subsequent requests are denied per policy.

Testing login success alone is insufficient; test post-logout, revocation, account disabling, and key rotation.

## 15. Property-based, fuzz, and mutation testing

### 15.1. Property-based testing

Useful properties:
- Tokens with invalid signatures never create a principal.
- Tokens with wrong issuers/audiences are never accepted.
- Tokens expired beyond skew are never accepted.
- Modifying payloads without re-signing causes validation failure.
- Wrong token types cannot be used on endpoints expecting another profile.
- Tokens lacking scopes cannot perform actions requiring those scopes.
- Identical fixtures and clocks yield deterministic outcomes.
- Validation failures cause zero side effects.

Generate diverse claim/header variants within size bounds. Record seeds to reproduce failures.

### 15.2. Fuzzing

Fuzz parsers/headers/payloads/Base64url/JSON/JWKS and introspection responses:
- Extreme sizes.
- Deeply nested JSON.
- Unicode/invalid UTF-8.
- Duplicate fields.
- Numeric overflows.
- Arrays/objects in place of scalars.
- Truncated segments.
- Conflicting key metadata.

Goals are zero crashes, zero hangs, no unbounded resource consumption, and never accepting invalid tokens. Fuzz in isolated environments with synthetic data.

### 15.3. Mutation testing

Intentionally modify validators on a test branch:
- Remove audience checks.
- Remove expiry checks.
- Accept `alg: none`.
- Remove signature verification.
- Remove scope checks.
- Remove revocation lookups.

A strong test suite must fail when critical checks are removed. Mutation testing catches tests that execute code without genuinely protecting invariants.

## 16. Clock, concurrency, and distributed behavior

Token validation in distributed systems is affected by clock drift, caching, and races.

### 16.1. Clock control

Inject clock abstractions into validators. Test boundaries before/after `exp`, `nbf`, and skew, node clock drift, platform clock adjustments, issuer-to-verifier clock skew, and unavailable clock sources.

Do not rely on long sleeps in unit tests; use fixed/mutable clocks to control time.

### 16.2. Concurrency

Test:
- Multiple requests validating a token concurrently during JWKS refresh.
- Concurrent cache misses trigger only bounded fetches.
- Revocation occurs while a request is validating.
- Concurrent refresh token rotations from multiple clients.
- Atomic replay stores when two requests submit the same proof.
- Cache invalidations are not overwritten by stale responses.
- Stale requests do not resurrect principals/sessions after logout.

Define linearization points or consistency guarantees for revocation/one-time consumption. Never assume eventual cache invalidation is instantaneous.

### 16.3. Clusters and multi-region

Run contract/integration tests across multiple verifiers:
- All nodes enforce identical issuer/audience policies.
- Key rotations propagate.
- Emergency key revocations are not ignored by older nodes.
- Revocation states stay within latency bounds.
- Clocks and cache ages are observable.
- Failovers do not alter issuer trust or audiences.
- Region partitions do not open fail-open paths.

## 17. Performance, reliability, and dependency failure tests

### 17.1. Performance

Measure signature verification throughput, JWT parse/validation latency, JWKS cache hit/miss rates, introspection latency and concurrency, revocation lookup cost, memory allocation/GC pressure, token size impact, and p50/p95/p99.

Use token sizes and key types close to production profiles yet with synthetic fixtures. Verify oversized inputs are rejected before causing CPU/memory exhaustion.

### 17.2. Dependency failures

Test JWKS timeouts/5xx, introspection timeouts/5xx, DNS failures, invalid TLS certificates, unavailable cache backends, unavailable revocation stores, unhealthy clock sources, and network partitions between verifiers and issuers.

Outcomes must follow policy: never convert dependency failures into authentication success. Valid cached entries may continue for permitted resources; if evidence is insufficient, fail closed.

### 17.3. Resource exhaustion

Test huge tokens, deeply nested JSON, bursts of unknown `kid` requests, bursts of invalid tokens, introspection storms, JWKS refresh storms, and abnormal replay cache growth.

Cap sizes, concurrency, rates, and memory. Alert via bounded reason codes without logging payloads.

## 18. Token validation testing matrix

| Group | Test case | Expected result |
| --- | --- | --- |
| Signature | Valid signature against trusted key | Accept if all other policies pass. |
| Signature | Tampered payload/header/signature | Reject, create no principal. |
| Algorithm | `alg: none` or algorithm outside allowlist | Reject. |
| Key | Unknown `kid` | Bounded refresh; still unknown then reject. |
| Issuer | `iss` outside allowlist | Reject. |
| Audience | `aud` excludes current resource | Reject. |
| Purpose | ID Token sent to API access-token endpoint | Reject. |
| Time | `exp` past beyond skew | Reject. |
| Time | `nbf` in future beyond skew | Reject. |
| Claims | Missing required claim/wrong type | Reject per profile. |
| Scope | Missing scope for action | Token may be valid yet action denied. |
| Tenant | Tenant A token accessing tenant B | Deny. |
| JWKS | Endpoint timeout, valid cache | Continue only per stale/freshness policy. |
| JWKS | Emergency-revoked key | Reject across all verifiers per propagation target. |
| Introspection | `active: false` | Reject. |
| Introspection | Timeout without valid cache | Fail closed. |
| Replay | One-time code/proof reused | Reject duplicate. |
| DPoP/mTLS | Proof/certificate mismatches binding | Reject. |
| Revocation | Revoked session/token | Reject per enforcement contract. |
| Parser | Malformed segment/JSON/Base64url | Reject safely, no crash. |
| Logging | Validation error | No raw tokens or secrets written. |
| Side effect | Invalid token | No session, job, or write created. |
| Concurrency | Concurrent revocation and request | Result matches defined consistency guarantee. |
| Performance | Burst of invalid/unknown-`kid` tokens | Bounded, no exhaustion. |

## 19. Practical scenario: valid JWT signature yet wrong audience

**Context:** An organization runs two APIs: Billing API and Profile API. The authorization server issues a JWT access token meant for the Billing API. A client sends that token to the Profile API. The token signature is valid, the issuer is on the shared allowlist, and the token is unexpired. Profile API checks only signature and expiry, so it accepts the request.

**Analysis:**

1. A valid signature proves the token was signed by the corresponding key, not that it is meant for the Profile API.
2. A valid issuer does not make every resource server a valid audience.
3. If Profile API uses claims from that token, the token can be abused beyond its intended resource.
4. This is an audience validation flaw and can become token substitution/confused deputy.

**How to test and fix:**

- Create a token fixture whose `aud` contains only Billing API.
- Send the token to Billing API: accept if other conditions hold.
- Send the same token to Profile API: reject.
- Create a token whose `aud` includes Profile API per contract and verify acceptance.
- Test multi-audience behavior per profile; never use substring matching.
- Verify middleware checks audience before creating the principal.
- Add integration tests at both gateway and backend so neither layer misses it.
- Log reason `invalid_audience`, without writing raw tokens.
- Add regression tests preventing config changes from dropping audience checks.

**Question:** If two APIs trust the same issuer, can audience checks be skipped? No. Trusting an issuer only confirms the origin; audience binds the token to its intended resource.

## 20. Checklist for building a token validation test suite

- [ ] Write validation contracts per issuer, audience, token type, and resource.
- [ ] Distinguish access tokens, ID Tokens, refresh tokens, and opaque tokens.
- [ ] Test positive paths with dedicated test keys and fixtures.
- [ ] Test invalid signatures, malformed tokens, and key mismatches.
- [ ] Enforce algorithm allowlists; reject `none` and algorithm confusion.
- [ ] Verify exact issuers and resource server audiences.
- [ ] Verify token purpose/type and forbid ID Tokens in place of access tokens.
- [ ] Verify `exp`, `nbf`, `iat`, clock skew, and lifetimes.
- [ ] Verify required claims, types, duplicate fields, and claim sizes.
- [ ] Verify issuer-scoped subject mapping and tenant isolation.
- [ ] Verify scopes/roles in a separate authorization step.
- [ ] Test trusted JWKS sources, unknown `kid`, caches, rotations, and emergency revocations.
- [ ] Test introspection active/inactive, timeouts, malformed responses, and caches.
- [ ] Verify revocation, logout, account disabling, and token family behavior.
- [ ] Test replay and DPoP/mTLS sender constraints if used.
- [ ] Fuzz parsers, headers, payloads, JSON, Base64url, and JWKS.
- [ ] Verify zero side effects on invalid tokens.
- [ ] Check error responses/logs do not leak tokens, keys, or identities.
- [ ] Use controllable clocks and test concurrency/cache invalidation.
- [ ] Run contract/integration tests across gateways, APIs, and multiple verifiers.
- [ ] Verify dependency failures do not cause fail-open behavior.
- [ ] Measure latency, throughput, allocations, and resistance to resource exhaustion.
- [ ] Use synthetic tokens/accounts; never commit or log production credentials.
- [ ] Use mutation testing to confirm the suite catches removed signature/audience/expiry/scope checks.
- [ ] Tie tests to CI and review all issuer/profile/key policy changes.

## 21. Self-check questions

**1. What does token validation testing aim to verify?**  
It verifies that tokens come from the right source, key, audience, purpose, lifetime, claims, and status per trust policy before creating a principal.

**2. Is a valid JWT signature enough to accept a token?**  
No. Issuer, audience, token type, timestamps, required claims, revocation, and sender constraints (if any) must also be checked.

**3. Why must APIs check audience?**  
So a token intended for resource A cannot be used at resource B simply because both trust the same issuer.

**4. Can an ID Token be used as an access token?**  
No. ID Tokens are for OIDC clients; access tokens are for resource servers and must be validated against their respective profiles.

**5. Can `kid` or `jku` from the header be trusted?**  
No. Headers are unverified input. `kid` may only look up keys within a configured issuer's key set; arbitrary URLs risk SSRF and trust substitution.

**6. When the JWKS endpoint fails, may an unknown `kid` be accepted?**  
No. Without a trusted public key to verify the signature, the token must be rejected.

**7. Does an introspection timeout mean the token is active?**  
No. A timeout means no verification result; only valid cached responses permitted by policy may be used.

**8. Does `jti` automatically prevent replay?**  
No. Validators must store/check one-time usage state or use an equivalent replay-protection mechanism.

**9. Does revoking a refresh token invalidate old JWT access tokens immediately?**  
Not necessarily. Introspection, denylists, version/epoch checks, or short expiries are needed to bound the window.

**10. Why are negative tests and mutation tests needed?**  
Negative tests prove invalid inputs are rejected; mutation tests prove the suite fails if an essential security check is removed.

**Key takeaways:** Token validation is the trust boundary between issuers and resource servers. Test suites must verify signatures alongside issuer, audience, token type, timestamps, claims, scopes, key lifecycles, revocation, and replay. Use test fixtures/keys, controllable clocks, negative tests, fuzzing, and integration tests; prevent invalid tokens from creating principals or side effects, and never let dependency outages become fail-open.
