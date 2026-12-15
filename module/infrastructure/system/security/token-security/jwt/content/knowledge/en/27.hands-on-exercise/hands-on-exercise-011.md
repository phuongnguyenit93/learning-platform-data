# Auditing a JWT Configuration Using Contracts, Threat Models, and Test Suites

## 1. Exercise Objectives

This hands-on exercise simulates a pre-production security review of an API using JWTs. Learners receive a verifier configuration deliberately seeded with multiple flaws, a system context, and business requirements. The mission is to establish the token contract, build a threat model, identify configuration findings, propose a target configuration, and construct a test suite proving the security decisions.

The exercise belongs to the **Security - JSON Web Token (JWT)** module and applies knowledge of JWT, JOSE, OAuth 2.0, issuers, audiences, signing keys, claims, token profiles, key rotation, and authorization. Steps are described independently of programming languages or frameworks.

Upon completion, learners will be able to:

- Translate business requirements into an explicit token validation contract.
- Identify assets, trust boundaries, actors, and attack paths related to JWTs.
- Detect configuration flaws involving algorithms, issuers, audiences, lifetimes, token types, and key sources.
- Distinguish cryptographic verification from authorization.
- Propose verifier configurations built on allowlists and trust configuration.
- Design a test matrix covering positive, negative, boundary, rotation, and dependency-failure cases.
- Produce a verifiable rollout, observability, and rollback plan.

**Suggested duration:** 90–150 minutes. Can be split into a group analysis session and a test-implementation session.

## 2. System Context

Example Shop has an Authorization Server issuing JWT access tokens for its APIs. The Orders API handles requests to read and update orders. An API Gateway forwards requests to the Orders API, yet the Orders API must still verify tokens independently according to its own trust configuration.

Components:

- **Authorization Server (AS):** authenticates clients/users, issues access tokens, and publishes public signing keys via JWKS.
- **API Gateway:** routes requests and may apply rate limits; not the sole enforcement point for token verification.
- **Orders API:** verifies access tokens, constructs principals, and enforces authorization by tenant, scope, and order ownership.
- **JWKS endpoint:** serves the configured trusted issuer's public JWK set.
- **Monitoring platform:** receives metrics, logs, and alerts from verifiers.

### Expected Request Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Orders API
    participant J as Trusted JWKS
    C->>G: Request + Bearer access token
    G->>O: Forward request
    O->>O: Parse token under fixed profile
    O->>J: Resolve key from configured issuer JWKS
    J-->>O: Public JWK set
    O->>O: Verify signature and claims
    O->>O: Build verified principal
    O->>O: Authorize action and resource
    O-->>C: Business response or protocol error
~~~

### Business Requirements

| Action | Required Scope | Additional Constraints |
| --- | --- | --- |
| View order | `orders:read` | Subject belongs to owning tenant or holds explicitly granted support permission |
| Update order | `orders:update` | Update permitted fields only; verify tenant and ownership |
| Cancel order | `orders:cancel` | Must hold matching scope and order must be in a cancellable state |

Tokens may be used only for the Orders API. Tokens intended for the Payments API or client login tokens must not be accepted at this endpoint.

### Approved Trust Configuration

The exercise uses the following target contract as its evaluation baseline:

| Attribute | Target Value |
| --- | --- |
| Issuer | `https://identity.example` |
| Audience | `orders-api` |
| Token profile | OAuth 2.0 JWT access token per chosen profile |
| Serialization | Compact JWS signed access token; reject JWE/nested JWT at this endpoint |
| Signing algorithm | `RS256` in exercise environment; fixed allowlist |
| Key source | Preconfigured JWKS URI: `https://identity.example/.well-known/jwks.json` |
| Key selection | `kid` selects a key in this issuer's trusted JWKS |
| Token type | Explicit access-token type per profile, e.g., `at+jwt` when applying RFC 9068 |
| Required claims | Conform to chosen profile; exercise assumes `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, and `client_id` |
| Lifetime | Maximum 10 minutes per internal policy |
| Clock skew | Maximum 60 seconds per internal policy |
| Authorization | Based on verified claims, scopes, and server-side tenant/resource data |
| Logging | Do not record raw tokens, `Authorization` headers, or full claims |

Algorithm, lifetime, skew, and endpoint values are illustrative policy for the exercise, not mandatory settings for every JWT deployment. If an organization selects RFC 9068, verify exact normative requirements of the profile rather than relying solely on this summary table.

## 3. Problem Statement: Current Configuration Under Review

The operations team received the mock configuration below. It is written in platform-neutral pseudoconfiguration; field names express intent rather than a specific library's syntax.

~~~yaml
jwt_verifier:
  enabled: true

  accepted_algorithms:
    - RS256
    - HS256
    - none

  issuer:
    source: token.payload.iss
    validation: optional

  audience:
    validation: disabled

  signature:
    validation: enabled
    key_source:
      priority:
        - token.header.jku
        - token.header.x5u
        - local_key_cache
      allow_unknown_kid: true

  claims:
    exp:
      required: false
      validation: disabled
    nbf:
      validation: disabled
    iat:
      validation: disabled
    typ:
      validation: ignored

  parsing:
    accept_jws: true
    accept_jwe: true
    accept_nested_jwt: true
    ignore_unknown_critical_headers: true
    duplicate_json_members: last_value_wins

  authorization:
    roles_source: decoded_payload_before_signature_validation
    missing_scope: allow

  jwks:
    refresh_on_unknown_kid: always
    timeout_ms: 30000
    cache_stale_forever: true

  errors:
    all_failures_http_status: 401
    include_exception_message: true

  logging:
    include_authorization_header: true
    include_decoded_claims: true
~~~

**Exercise rule:** treat the configuration above as input to evaluate. Never run it in production and never use real tokens, private keys, or credentials in tests.

## 4. W1 — Define the Token Contract Before Editing Configuration

Do not start by tweaking individual configuration lines. First write the token contract to specify exactly what the verifier must accept.

### Task 1: Draft the Contract

Fill in the table below using values from the context. If a condition is unspecified, write down the question to ask the system owner rather than guessing.

| Item | Decision to Record |
| --- | --- |
| Issuer trust | Which exact issuer is trusted? Are multiple issuers supported? |
| Audience | Which resources/APIs are permitted to receive the token? |
| Token type/profile | Access token, ID Token, assertion, or proof JWT? |
| Serialization | JWS, JWE, or nested JWT? Which types does the endpoint support? |
| Algorithm | Which algorithms are on the allowlist? |
| Key source | Which JWKS/key store is configured as trusted? |
| Key selection | How is `kid` used and how are unknown `kid` values handled? |
| Required claims | Which claims are mandatory and with what data types? |
| Time policy | How are `exp`, `nbf`, `iat`, and clock skew checked? |
| Authorization | How are scopes/permissions and tenant/resources evaluated? |
| Replay/revocation | Does the profile require checking `jti`, revocation, or sender constraints? |
| Error mapping | How are invalid tokens, insufficient permissions, and dependency outages represented? |
| Observability | Which metadata may be logged/counted? |

### Task 2: Determine Processing Order

Arrange the flow in a safe order:

1. Receive credentials and check request size/syntax.
2. Parse token structure per configured serialization.
3. Validate JOSE header and profile.
4. Select key from trusted source.
5. Verify signature.
6. Validate issuer, audience, timestamps, and required claims.
7. Build principal from verified claims.
8. Check scopes, tenant, ownership, and business policy.
9. Execute business logic.
10. Record safe telemetry.

Explain why principal creation and authorization must not happen before signature and claim validation complete.

## 5. W2 — Threat Modeling

Threat modeling focuses on how attackers can trick the verifier into trusting bad tokens, fetching keys from untrusted sources, escalating privileges, or causing denial of service.

### Assets to Protect

- Authorization Server's private signing keys.
- Public key trust configuration and JWKS cache.
- Access tokens and refresh tokens.
- Subject, client, and tenant identities.
- Order data and update/cancel permissions.
- Revocation/replay state if required by profile.
- Audit logs, telemetry, and internal configuration details.

### Trust Boundaries

~~~mermaid
flowchart LR
    A["Untrusted client"] -->|"Bearer token"| B["Gateway"]
    B -->|"Request"| C["Orders API verifier"]
    C -->|"Configured HTTPS only"| D["Trusted JWKS endpoint"]
    C --> E["Verified principal"]
    E --> F["Authorization policy"]
    F --> G["Orders data"]
    C --> H["Restricted telemetry"]
    X["Untrusted token header/payload"] -. "Must not control trust" .-> C
~~~

### Task 3: Build a Threat Register

For each threat, record asset, attack path, exploitation conditions, impact, likelihood, severity, control, and proving test.

| Threat ID | Scenario to Analyze | Guiding Question |
| --- | --- | --- |
| T-01 | Algorithm confusion or disallowed algorithm | Can an attacker alter `alg` or trick the verifier into using the wrong key type? |
| T-02 | Unsigned token / `alg` `none` | Will the verifier accept a token with no signature? |
| T-03 | Issuer spoofing | Can a token-declared issuer become a trusted issuer? |
| T-04 | Audience substitution | Can a valid token for another API access the Orders API? |
| T-05 | Key source injection / SSRF | Can `jku` or `x5u` headers cause the server to fetch an attacker-controlled host? |
| T-06 | Unknown `kid` abuse | Can many random `kid` values force the verifier to fetch JWKS continuously? |
| T-07 | Expired/future token | Can an expired or not-yet-valid token be accepted? |
| T-08 | Token type confusion | Can ID Tokens, access tokens, and proof JWTs be substituted for one another? |
| T-09 | Claims trusted before signature | Are roles/scopes from an unverified payload used to grant access? |
| T-10 | Dependency outage | Does a JWKS outage cause the verifier to fail open or cascade failures? |
| T-11 | Sensitive logging | Can tokens/headers/claims leak into logs or traces? |
| T-12 | Parser ambiguity | Are duplicate JSON members or unsupported critical headers handled consistently? |

### Risk Scoring

Use a consistent internal scale, for example:

- Likelihood: 1 (unlikely) to 5 (highly likely).
- Impact: 1 (low) to 5 (critical).
- Risk score = Likelihood × Impact.

Risk scores prioritize work; they do not replace engineering judgment. A flaw may be rated Critical by policy even with a moderate score if it allows bypassing signature verification or trusting arbitrary key sources.

## 6. W3 — Analyze Flaws in the Current Configuration

Inspect each configuration group and write findings. Each finding should include: location, description, impact, severity, recommendation, and test case.

### Task 4: Review by Group

| Group | Indicator in Configuration | What to Verify |
| --- | --- | --- |
| Algorithm | Includes `RS256`, `HS256`, and `none` | Can an attacker force the wrong algorithm or key type? |
| Issuer | Reads issuer from payload and validation is optional | Can the trust anchor be controlled by the token? |
| Audience | Validation disabled | Are tokens meant for other resources accepted? |
| Key source | Prioritizes `jku`/`x5u` from token | Does it trust arbitrary URLs or create SSRF? |
| `kid` | `allow_unknown_kid` | Are unknown keys accepted or causing unbounded lookups? |
| Time claims | `exp` not required, `exp`/`nbf`/`iat` validation disabled | Are expired, future, or overly old tokens accepted? |
| Token type | `typ` ignored | Can access tokens be confused with ID Tokens/proof JWTs? |
| Serialization | Accepts JWS/JWE/nested indiscriminately | Does the endpoint accept structures outside profile? |
| Critical headers | Ignores unknown critical headers | Does the consumer skip extensions without understanding semantics? |
| JSON parser | Last duplicate value wins without documenting parser semantics | Does it consistently select the lexically last member or reject duplicates across all components? |
| Authorization | Reads roles before verification; `missing_scope: allow` | Can forged tokens grant themselves privileges? |
| JWKS operations | Refresh always, 30s timeout, cache stale forever | Risk of refresh storms, high latency, or trusting stale keys indefinitely? |
| Error handling | All errors return 401, exception messages exposed | Are dependency outages conflated with token rejections? |
| Logging | Logs `Authorization` header and decoded claims | Are bearer credentials/PII leaked? |

### Severity Classification

Use consistent severities:

- **Critical:** allows accepting unverified tokens, bypassing trust anchors, or broad unauthorized access.
- **High:** allows bypassing audience/issuer/profile, using untrusted keys, or severe credential leaks.
- **Medium:** can cause outages, improper time behavior, parser disagreements, or weakened detection.
- **Low:** missing telemetry or documentation, hindering investigation without directly corrupting verification decisions.

Do not assign severity from field names alone. Describe the attack path and impact in the Orders API context.

## 7. W4 — Propose the Target Verifier Configuration

After completing the threat register, write the target configuration. The configuration below is illustrative pseudoconfiguration; it is not the syntax of a specific library.

~~~yaml
jwt_verifier:
  enabled: true

  profile:
    name: orders-api-access-token
    accepted_serialization:
      - compact_jws
    token_type:
      required: true
      accepted:
        - at+jwt

  trust:
    issuer: https://identity.example
    audience:
      required: true
      required_member: orders-api

  algorithms:
    allowlist:
      - RS256
    reject_unlisted: true

  keys:
    source:
      type: configured_jwks
      uri: https://identity.example/.well-known/jwks.json
      issuer_binding: https://identity.example
    selection:
      kid_required: true
      match_key_type: RSA
      match_use: sig_when_present
      match_algorithm: RS256
      reject_ambiguous_match: true
    unknown_kid:
      refresh_once_per_coalesced_window: true
      negative_cache: bounded_short_ttl
      reject_if_still_unknown: true

  claims:
    require:
      - iss
      - sub
      - aud
      - exp
      - iat
      - jti
      - client_id
    validate_issuer: exact
    require_audience_member: orders-api
    validate_exp: true
    validate_nbf_when_present: true
    validate_iat: true
    maximum_future_iat_skew_seconds: 60
    maximum_lifetime_seconds: 600
    clock_skew_seconds: 60

  parsing:
    reject_unknown_critical_headers: true
    reject_duplicate_json_members: true
    reject_unconfigured_serialization: true
    never_trust_unverified_claims: true

  authorization:
    require_verified_principal: true
    missing_scope: deny
    enforce_tenant_boundary: true
    enforce_resource_ownership: true

  jwks:
    connect_timeout_ms: 1000
    request_timeout_ms: 3000
    bounded_retry: true
    cache_max_age_seconds: configured_policy
    never_use_expired_cache_without_explicit_policy: true

  errors:
    invalid_credential: 401
    insufficient_permission: 403
    dependency_unavailable: 503
    internal_failure: 500
    expose_internal_exception: false

  logging:
    include_raw_token: false
    include_authorization_header: false
    include_full_claims: false
    include_reason_code: true
    include_request_id: true
~~~

### Task 5: Explain Each Decision

Do not merely copy the configuration. For each section, explain:

- Which threat in the threat register does it mitigate?
- Which requirement comes from the token profile/RFC?
- Which requirement is Example Shop's local policy?
- If a dependency is unavailable, what outcome is returned?
- What must be tested to prove the configuration works?

### Areas Requiring Careful Evaluation

**Algorithm allowlist:** `RS256` is the exercise's assumed choice. In another system, an organization may pick another approved algorithm. The principle is that the verifier enforces a fixed allowlist per issuer/profile, verifies compatible key types, and never accepts unconstrained algorithm decisions from the token.

**Issuer and audience:** issuer must match configured trust settings. Claim `aud` must contain the exact audience identifier `orders-api` per the profile's string/array rules; never use substring or loose matching. If the profile permits multiple audiences, enforce defined policies on additional recipients. With multiple issuers, each issuer requires an explicitly bound profile and key source.

**`kid` and JWKS:** `kid` selects a key solely within the trusted issuer's JWKS. Never use `jku`/`x5u` from a token to dictate where keys are fetched. Unknown `kid` values must be rejected after a controlled refresh; never create JWKS fetch loops.

**Time validation:** `exp` must be present and validated. `nbf` if present must be validated. `iat` must be checked per profile and local policy: not too far in the future, `exp` after `iat`, and `exp - iat` not exceeding maximum lifetime. Do not assume every profile mandates identical age limits.

**Token type:** if using RFC 9068, verify the profile's exact `typ` requirement. For instance, `at+jwt` in the configuration is the access token type under that profile. Never use the same validator for ID Tokens, DPoP proofs, or JWT assertions with different semantics.

**Authorization:** only principals built after full verification may be used. Scope does not replace tenant/ownership checks. Missing scopes must deny access.

**JWKS outage:** fail closed on verification decisions. If no suitable key exists in a policy-valid cache and JWKS cannot be fetched, return dependency unavailable; never accept a token based on decoded payloads.

## 8. W5 — Build the Security Test Suite

The test suite must prove both acceptance and rejection cases. Use dedicated test keys, synthetic token fixtures, and a controllable clock. Never use production tokens or private keys.

### Test Matrix: Positive and Negative Cases

| ID | Input/Mutation | Expected Outcome |
| --- | --- | --- |
| V-01 | Valid JWS with right issuer/audience/type/algorithm/claims | Accept |
| V-02 | Token signed with active public key in trusted JWKS | Accept |
| N-01 | Tampered signature | Reject: invalid signature |
| N-02 | `alg` is `none` | Reject |
| N-03 | Algorithm outside allowlist | Reject |
| N-04 | Attempt `HS256` with RSA public key or wrong key type | Reject |
| N-05 | Issuer not in trust configuration | Reject |
| N-06 | `iss` claim differs from configured issuer | Reject |
| N-07 | Audience contains `payments-api` only | Reject |
| N-08 | Token missing `exp` | Reject |
| N-09 | Token expired beyond clock skew | Reject |
| N-10 | Token before `nbf` beyond clock skew | Reject |
| N-11 | Token lifetime exceeds maximum policy | Reject |
| N-12 | Token type is ID Token or proof JWT | Reject |
| N-13 | Unknown `kid` after successful refresh | Reject |
| N-14 | `jku` header pointing to attacker host | Do not fetch that URL; Reject if profile forbids header |
| N-15 | `x5u` header pointing to internal address | Do not fetch that URL |
| N-16 | Unknown critical JOSE header | Reject |
| N-17 | Duplicate JSON member names | Reject per parser policy |
| N-18 | JWE/nested JWT at compact-JWS-only endpoint | Reject |
| N-19 | Missing scope | Authentication Valid; authorization Denied |
| N-20 | Valid scope but different tenant | Deny |
| N-21 | Valid scope but subject does not own order | Deny |
| N-22 | Payload contains admin role but invalid signature | Reject; role ignored |

### Test Matrix: Rotation, Caching, and Dependencies

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| K-01 | New key published before issuer starts signing | Tokens with new `kid` verify after refresh/cache update |
| K-02 | Issuer cuts over to new `kid` when key is already cached in JWKS | Accept |
| K-03 | Old and new keys coexist during overlap | Both handled per rotation policy |
| K-04 | Old key retired after overlap | Tokens signed with retired key rejected per policy |
| K-05 | Unknown `kid`, JWKS refresh succeeds yet key still missing | Reject, no continuous refreshing |
| K-06 | JWKS times out with no valid cache | Unavailable/503; never fail open |
| K-07 | JWKS times out while policy-valid cached key exists | Handle per published cache policy |
| K-08 | Multiple concurrent requests with unknown `kid` | Refresh coalesced/rate-limited |
| K-09 | JWKS returns malformed JSON/key or incompatible key type | Reject key set or Internal/Dependency failure per classification |
| K-10 | One region has stale cache, another has new key | Alert propagation; behave per max cache age and rollout policy |
| K-11 | Emergency revoke of a `kid` | Every verifier applies revoked state before continuing to trust key |
| K-12 | Verifier clock skewed | Boundary tests verify clock skew and alerts |

### Task 6: Define Assertions for Each Test

Every test must assert more than an HTTP status code. For example, for a wrong-audience token:

- Verifier returns reason code `AUDIENCE_MISMATCH`.
- No authenticated principal is created.
- Business handler does not execute.
- No side effects occur on Orders data.
- Logs contain no raw token.
- Metric increments under the exact reason code.

For a JWKS timeout:

- Outcome is dependency unavailable when no valid cache exists.
- Does not record `SIGNATURE_INVALID`.
- Does not trigger infinite refreshes.
- Does not use unverified claims.
- Includes a request/correlation ID for tracing.

## 9. W6 — Post-Verification Authorization Testing

A valid token may still lack permission for an operation. Use the verified principal and synthetic order data:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "client_id": "shop-web",
  "scope": "orders:read orders:update",
  "tenant_id": "tenant-17",
  "exp": 1893459600
}
~~~

Test data:

| Order | Tenant | Owner |
| --- | --- | --- |
| O-100 | `tenant-17` | `user-123` |
| O-101 | `tenant-17` | `user-456` |
| O-200 | `tenant-99` | `user-123` |

### Task 7: Permission Decisions

| Request | Required Decision | Reason |
| --- | --- | --- |
| `user-123` reads O-100 | Allow | Has read scope, matching tenant and owner |
| `user-123` updates O-100 | Allow if updated fields are permitted | Has update scope, matching tenant/owner |
| `user-123` cancels O-100 | Deny | Missing cancel scope |
| `user-123` reads O-101 | Deny per ownership policy | Same tenant, different owner |
| `user-123` reads O-200 | Deny | Different tenant |
| Token with only `orders:read` updates O-100 | Deny | Missing update scope |
| Token with full scopes but wrong issuer | Reject authentication | Token outside trust profile |

Explain why invalid signature and insufficient scope must not return the same reason code. State how each maps cleanly to HTTP responses per protocol and API contract.

## 10. W7 — Error Classification and Response Contract

Define the response contract for outcomes:

| Internal Outcome | Suggested Response | Public Information |
| --- | --- | --- |
| Missing credential or invalid token | 401 | Appropriate Bearer challenge, generic message |
| Malformed credential request | 400 or response per protocol contract | `invalid_request` if applying RFC 6750 |
| Valid token but missing scope | 403 | `insufficient_scope` when appropriate |
| Valid token violating ownership/tenant policy | 403 or 404 per anti-enumeration policy | Do not reveal resources outside scope |
| JWKS unavailable with no valid cache | 503 | `temporarily_unavailable` or generic service error |
| Misconfigured verifier/crypto runtime failure | 500/503 per classification | Never expose internal exceptions |

Public responses do not need to reveal `kid` details, issuer mismatch, or bad signatures. Detailed reason codes belong in internal metrics/logs; public errors should follow protocol standards and minimize token-probing feedback.

### Task 8: Write Response Examples

Write at least three illustrative responses:

1. Invalid access token.
2. Insufficient scope.
3. JWKS dependency unavailable.

Each response must include a request ID, proper cache policy, and contain no tokens, decoded claims, or stack traces. When using Bearer tokens, reference RFC 6750 error semantics.

## 11. W8 — Deployment and Operations Plan

Even a sound configuration can fail if rolled out out-of-sync or without telemetry.

### Rollout Plan

1. Freeze the token contract and identify owners for issuer/profile.
2. Create test keys, test JWKS, and test token fixtures.
3. Deploy the new verifier in test/staging environments.
4. Run the full positive/negative/rotation/dependency test matrix.
5. Run a canary with test traffic or shadow validation producing no side effects.
6. Compare reason codes and authorization decisions between old and new verifiers.
7. Roll out gradually by service/region.
8. Monitor errors, latency, JWKS cache age, and unknown `kid` counts.
9. Complete cutover while maintaining a bounded rollback window.
10. Remove weak configurations and legacy validation paths once confirmed no consumers depend on them.

Shadow validation must never grant access or trigger side effects; shadow results serve comparison and observation only.

### Minimum Metrics

- Total verification attempts by issuer alias, profile, service, and region.
- Rates of `VALID`, `REJECTED`, `UNAVAILABLE`, `INTERNAL_FAILURE`.
- Reason codes such as `SIGNATURE_INVALID`, `ISSUER_MISMATCH`, `AUDIENCE_MISMATCH`, `KEY_NOT_FOUND`, `TOKEN_EXPIRED`.
- JWKS refresh count, success/failure, latency, and cache age.
- Unknown `kid` count and unique `kid` count per window.
- Verification latency p50/p95/p99.
- Authorization denials by scope, tenant, and ownership policy across bounded dimensions.

Never use raw JWTs, subjects, token IDs, or arbitrary `kid`/issuer values as high-cardinality metric labels.

### Minimum Runbook

- When signature failures rise: verify signing keys, `kid`, issuer rollout, and key set version.
- When unknown `kid` rises: inspect rotation timeline, JWKS cache, propagation, and potential probing; never broaden trust automatically.
- When JWKS is unavailable: check DNS/TLS/network/endpoint, cache age, and dependency health; fail closed when no valid key exists.
- When issuer mismatches rise: check client/environment routing and trust profile; never add unverified issuers.
- When authorization denials rise: check scope mappings, tenant context, ownership data, and policy changes; never weaken validation to lower error counts.
- When tokens appear in logs: trigger incident handling, restrict log access, determine credential exposure, and revoke/rotate within the appropriate scope.

## 12. W9 — Submission Deliverables and Evaluation Criteria

### Required Deliverables

Learners complete the exercise with a reviewable artifact package:

1. **Token contract:** issuer, audience, profile/type, serialization, algorithm, key source, required claims, time policy, and error mapping.
2. **Threat register:** minimum 8 threats with attack paths, impacts, severities, and controls.
3. **Configuration findings:** minimum 10 findings, each with location, evidence, severity, and recommendation.
4. **Target verifier configuration:** remediated pseudoconfiguration with explanations for each policy.
5. **Test matrix:** minimum 20 test cases covering positive, negative, authorization, rotation, and dependency failures.
6. **Rollout plan:** readiness gates, canary, monitoring, rollback, and legacy retirement criteria.
7. **Review summary:** Go/No-Go decision and open conditions.

### Grading Rubric

| Category | Points |
| --- | ---: |
| Complete, non-contradictory token contract | 15 |
| Threat model accurately identifying trust boundaries and attack paths | 15 |
| Identifying and prioritizing configuration flaws | 20 |
| Target configuration enforcing trust and algorithm controls | 15 |
| Test matrix with assertions verifying side effects | 20 |
| Rollout, observability, and rollback | 10 |
| Clear report with requirement traceability | 5 |
| **Total** | **100** |

### Automatic Fail Conditions Regardless of Total Score

Submissions fail if any of these critical flaws remain:

- Accepting `alg` `none` or algorithms outside the allowlist.
- Failing to verify issuer or audience.
- Allowing token headers to dictate arbitrary key sources.
- Using unverified claims to construct principals or authorization.
- Failing open when signature/key verification cannot be performed.
- Ignoring expiration or token types required by the profile.
- Using scopes without checking business tenant/resource boundaries.

## 13. Reference Answers and Expected Findings

This section helps learners self-check after completion. Final severity ratings must reflect the specific threat model and environment.

| Finding | Suggested Severity | Why It Is Dangerous | Remediation |
| --- | --- | --- | --- |
| Allowing `alg` `none` | Critical | May accept unsigned tokens if verifier mishandles | Remove; enforce algorithm allowlist |
| Mixing `HS256` and `RS256` without key separation | Critical | Risks algorithm/key confusion if resolver picks wrong key material | Single clear algorithm policy; verify key type and `use` |
| Issuer taken from unverified payload and optional | Critical | Token can self-declare issuer to pick trust context | Exact issuer allowlist/configuration |
| No audience validation | High | Tokens for other APIs can be used at Orders API | Mandatory audience with exact profile matching |
| `jku`/`x5u` from token dictates key source | Critical | SSRF and trusting arbitrary key sources | Use configured JWKS URI only; never fetch token-controlled URLs |
| Allowing unknown `kid` | High | No assurance token uses a trusted key; enables lookup abuse | Controlled refresh, then reject if not found |
| Skipping `exp` check | High | Expired tokens remain usable | Require and validate `exp` |
| Ignoring `nbf`/`iat` | Medium–High | Future or overly stale tokens may be accepted | Validate per profile and policy |
| Ignoring `typ` | High | Token type confusion across access tokens, ID Tokens, or proof JWTs | Explicit token profile/type validation |
| Accepting all serializations | High | Consumers may accept structures outside the contract | Accept configured serializations only |
| Ignoring unknown critical headers | High | Skips extension semantics required by sender | Reject unsupported critical parameters |
| Unclear or inconsistent duplicate member semantics | Medium–High | Components may interpret the same token differently; standard lexically-last rule may be misimplemented | Reject duplicate members as stricter local policy, or enforce consistent standard-compliant parser rules across all components |
| Using roles before verification | Critical | Forged tokens can self-assert permissions | Build principal only after full verification |
| `missing_scope: allow` | Critical/High | Permits actions without evidence of permission | Deny by default |
| Refreshing JWKS on every unknown `kid` | Medium–High | Causes request storms/dependency DoS | Single-flight, rate limiting, bounded-TTL negative cache |
| 30-second timeout | Medium | Increases latency and holds resources when dependencies stall | Short timeouts budgeted against SLO |
| Cache stale forever | High | Continues trusting retired/revoked keys | Maximum stale age and emergency invalidation |
| Returning 401 for all failures | Medium | Masks dependency outages, triggers improper retries/refreshes | Distinguish rejected, unavailable, and internal failures |
| Public exception messages | High | Can leak internals, key paths, or parser details | Generic responses; details in protected logs only |
| Logging `Authorization` header/claims | Critical/High | Bearer tokens and PII leak into telemetry | Redact; log reason code and request ID |

### Target Decision Examples

Under the target configuration:

- Token with valid signature and valid issuer/audience/type/claims: builds verified principal.
- Valid token lacking required scope: verification succeeds, authorization denied.
- Token with invalid signature: rejected, no principal created.
- `kid` missing after controlled refresh: rejected.
- JWKS unavailable and no valid cache: unavailable, token not accepted.
- Token with unfamiliar issuer: rejected without calling URLs supplied by the token.
- Token with `role: admin` in payload but invalid signature: role completely ignored.

## 14. Post-Exercise Review Questions

1. Why might a JWT with a valid signature still be rejected by the Orders API?
2. Why is `kid` not proof of the issuer's identity?
3. What is the difference between `KEY_NOT_FOUND` and `JWKS_UNAVAILABLE`?
4. If a new issuer is configured before consumers are updated, where should rollout stop?
5. When may a cached JWKS be used during an endpoint timeout? Who decides the maximum stale age?
6. Why cannot `exp` and `iat` replace each other?
7. Why is a valid scope still insufficient to authorize access to an order?
8. If shadow validation yields different results from the production verifier, what evidence must be gathered before cutover?
9. Why might HTTP 503 be more accurate than 401 during a dependency outage?
10. When should introspection or supplemental revocation state be used instead of relying solely on self-contained JWTs?

## 15. Lesson Completion Checklist

Before concluding the configuration is ready:

- Token contract explicitly binds issuer, audience, profile, serialization, and algorithm.
- Key source is configured outside the token; `kid` selects only within trusted key sets.
- Signature, issuer, audience, type, and time claims are validated per profile.
- Claims are used only after full token verification.
- Authorization denies by default and checks scope, tenant, and ownership.
- Unknown `kid`, JWKS outages, stale caches, and key rotations have explicit semantics.
- Parsers handle critical headers and duplicate members consistently.
- Public errors do not expose internal details; logs contain no credentials.
- Test matrix covers positive, negative, boundary, rotation, dependency, and authorization cases.
- Rollout includes canaries, readiness gates, telemetry, and rollback.
- Zero unresolved Critical/High findings remain without explicit owner-approved exceptions.

**Expected outcome:** learners do not merely assert a configuration "looks secure"—they can prove why tokens are accepted or rejected, which threats are controlled, which tests confirm behavior, and what evidence justifies promoting the configuration to production.

### References

- **RFC 7515 — JSON Web Signature (JWS):** structure and signature verification.
- **RFC 7517 — JSON Web Key (JWK):** key representation and JWKS.
- **RFC 7518 — JSON Web Algorithms (JWA):** JOSE algorithms.
- **RFC 7519 — JSON Web Token (JWT):** claims and JWT structure.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer token transport and error responses.
- **RFC 8725 — JSON Web Token Best Current Practices:** JWT security requirements and recommendations.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** access token profile.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current OAuth security guidance.
