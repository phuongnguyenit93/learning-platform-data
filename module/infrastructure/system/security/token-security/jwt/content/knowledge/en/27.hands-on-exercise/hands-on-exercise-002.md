# Designing a JWT Contract for a Single-Issuer API

## 1. Exercise Objectives

In this lesson, you will design a JSON Web Token (JWT) contract for a protected API that trusts only a single token issuer. The contract specifies exactly how the issuer issues tokens, how the API verifies tokens, which claims are permitted, how permissions are represented, and the rules both sides must follow for rotation, expiration, revocation, and authentication errors.

Running scenario:

- The Identity service is the sole issuer, identified by a fixed URL.
- The Orders API is the sole resource server within the scope of this exercise.
- A web client or another application obtains an access token from the Identity service.
- The client sends the access token to the Orders API via the HTTP Authorization header.
- The Orders API verifies the token before building a principal and checking permissions.

The final deliverable is a contract that can be handed to the token-issuing team, API implementation team, operations team, and QA team for shared execution. Every team shares the same definition of a valid token.

After this exercise, you should be able to:

1. Select an appropriate token profile for an API.
2. Define trust boundaries between issuer, client, and resource server.
3. Lock down issuer, audience, algorithm, key source, and token type.
4. Design required claims, optional claims, and custom claims.
5. Define lifetimes, clock skew, key rotation, and revocation.
6. Write a language-independent verification/validation and authorization flow.
7. Build positive tests, negative tests, and acceptance criteria.
8. Roll out the contract in an upgradable way without creating a window that accepts invalid tokens.

## 2. Distinguishing Components in the Contract

Before designing, agree on the role of each component:

| Component | Role | Responsibility |
| --- | --- | --- |
| Issuer | Token-issuing party | Authenticates principals, decides granted permissions, signs tokens, and manages keys |
| Client | Application requesting and using tokens | Obtains tokens via permitted flows, protects tokens, and sends them to the right API |
| Resource server | API receiving access tokens | Verifies tokens, validates claims/profile, and enforces authorization |
| Subject | Identity represented by the token | Identified by a stable identifier within the issuer's scope |
| Audience | Intended token recipient | Identifies the API or resource server allowed to accept the token |
| JWKS endpoint | Public key publishing source | Lets verifiers retrieve the public key matching a key ID |
| Authorization policy | Permission decision rules | Maps scopes/claims to actions and checks permissions on resources |

In this exercise, there is only one trusted issuer. That simplifies trust configuration selection, but does not mean the issuer uses only a single signing key. One issuer may have multiple keys coexisting during rotation.

## 3. Defining Requirements and Trust Boundaries

Write business requirements before selecting claims. Suppose the Orders API exposes:

| Endpoint | Action | Illustrative Minimum Permission |
| --- | --- | --- |
| GET /orders | Read the subject's list of orders | orders:read |
| GET /orders/{id} | Read a single order | orders:read |
| POST /orders | Create an order | orders:write |
| POST /orders/{id}/cancel | Cancel an order | orders:cancel |

The issuer can grant one or more scopes based on client, subject, and policy. The API must still verify whether the subject has access to the specific order; the `orders:read` scope does not automatically permit reading every order in the system.

### 3.1. What the Resource Server Trusts

The Orders API trusts only:

- The preconfigured Issuer URL.
- Public keys fetched from the JWKS endpoint bound to that issuer.
- Algorithms in the allowlist configured by the API.
- Claims only after the signature and full token profile have been verified.
- Business permissions derived from server-side policy.

The Orders API does not trust:

- Headers or payloads before verification.
- A JWKS URL self-declared by the token.
- Roles or scopes merely because they appear in JSON.
- `kid` as proof of the issuer.
- A validly signed token whose audience belongs to a different API.
- An ID Token simply because it is also a JWT.

### 3.2. Minimum Threat Model

The contract must defend against:

- An attacker forging a token with `sub` set to administrator.
- An attacker modifying scope or audience in the payload.
- A token for another API being sent to the Orders API.
- An expired token or a token not yet valid.
- An attacker sending a token using a disallowed algorithm.
- A token signed with a key not belonging to the issuer.
- A rotated or compromised key.
- A token leaked through URLs, logs, browser history, or traces.
- A client sending an ID Token instead of an access token.

No contract eliminates all risks through signatures alone. Tokens must be protected in transit, storage, observability, and usage.

## 4. Choosing the Token Profile

The API needs an access token to call the resource server. Do not use an OpenID Connect ID Token as an access token.

A clear choice is the JWT Profile for OAuth 2.0 Access Tokens per RFC 9068. This profile standardizes the claims and headers related to JWT access tokens, helping the issuer and resource server avoid inventing a custom format without consistent rules.

In the illustrative contract:

- Serialization: JWS Compact Serialization.
- Token purpose: OAuth 2.0 access token.
- JOSE `typ`: `at+jwt` per the chosen profile.
- Signing algorithm: `RS256` in the example; this is an illustrative choice, not a universal requirement for every system.
- Encryption: JWE is not used in the baseline contract.

If the system needs to hide the payload from bearer token holders, a separate JWE profile and recipient trust model must be designed. A JWS signature does not encrypt the payload; Base64URL is only an encoding.

### 4.1. Distinguishing Access Tokens from Other JWT Types

| Token Type | Purpose | Does Orders API Accept It? |
| --- | --- | --- |
| Access token | Accessing resource servers | Yes, if it matches the contract |
| ID Token | Informing an OIDC client of authentication outcome | No |
| Client assertion | Authenticating a client to the authorization server | No |
| Password reset token | Completing a password reset flow | No |
| Email verification token | Verifying an email address | No |
| DPoP proof JWT | Proving possession and binding HTTP requests | Does not replace an access token; processed only if the API explicitly supports DPoP |

Separating token types prevents cross-JWT confusion: a JWT valid for one purpose must not be automatically accepted for another purpose.

## 5. Locking Down Issuer and Audience

### 5.1. Issuer

Illustrative contract:

~~~text
Expected issuer:
https://identity.example.com
~~~

The `iss` value in the token must match the configured issuer exactly. Do not accept an issuer merely because the URL shares a domain suffix, hostname, or looks similar.

The Issuer URL is an identifier in the contract. Changing the scheme, host, port, path, or trailing slash changes the identifier value. When changing an issuer, a planned migration is required and verifiers should accept the new value only after the trust configuration is explicitly updated.

### 5.2. Audience

Illustrative contract:

~~~text
Expected audience:
https://api.orders.example.com
~~~

`aud` identifies the resource server the token was issued for. In this exercise, to reduce ambiguity, the contract requires `aud` to be a single string matching the Orders API exactly.

Standard JWT allows `aud` to be represented as a single string or an array of strings. If a system chooses to support arrays, it must explicitly specify that the Orders API accepts the token only when its own audience appears as an exact-matching element; do not use substrings or loose wildcards.

Do not issue a broad-audience token shared across multiple APIs if those APIs have different trust boundaries or permissions. If a client needs to call multiple resource servers, the issuer should grant tokens scoped to each audience according to the authorization flow.

## 6. Choosing Algorithms and Key Sources

### 6.1. Algorithm Allowlist

The example contract uses `RS256`:

~~~text
Allowed JWS algorithms:
- RS256

Rejected:
- none
- HS256
- Any algorithm not explicitly listed
~~~

`RS256` is RSA signature with SHA-256. The verifier must configure the allowlist independently of the token header. Do not let the token dictate which algorithm the server attempts.

If selecting `ES256` or another algorithm, update the profile, key type, key size/curve, libraries, and test vectors in sync. Never fall back to another algorithm when verification fails.

### 6.2. Why Does the Example Use Asymmetric Signatures?

With asymmetric signatures, the issuer holds the private signing key, while the Orders API needs only the public verification key. Having the public key does not allow the resource server to forge tokens.

With HMAC, every verifier holding the shared secret can also generate valid MACs. When multiple APIs share a secret, one compromised API can expose the ability to forge tokens for the others. Evaluate the blast radius before choosing a symmetric algorithm.

### 6.3. Key Source and `kid`

Illustrative contract:

~~~text
Trusted issuer:
https://identity.example.com

JWKS URI:
https://identity.example.com/.well-known/jwks.json

Key selection:
- kid is required by this contract
- kid is unique within this issuer's active key set
- key type and algorithm must match the configured profile
~~~

The JWKS URI must come from trust configuration or verified/pinned issuer metadata. Do not load keys from `jku`, `x5u`, or arbitrary URLs provided by the token.

`kid` is only a hint to select a key within the trusted key set. It is not proof that the token came from the issuer. After verification, the API must still validate `iss` exactly.

A public JWKS must contain only public keys. Never publish private parameters, private JWKs, or shared secrets.

## 7. Designing the Header Contract

Illustrative header:

~~~json
{
  "alg": "RS256",
  "kid": "rsa-2026-01",
  "typ": "at+jwt"
}
~~~

Meaning:

| Header Parameter | Rule |
| --- | --- |
| alg | Required and must be `RS256` in the illustrative contract |
| kid | Required; selects a key from the trusted JWKS |
| typ | Required; identifies the access-token profile |
| crit | Reject unsupported critical parameters |
| jku/x5u | Do not fetch key sources from URLs provided by the token |
| jwk | Do not use a self-contained public key in the header as a trust anchor for this access token |

An unverified header is untrusted data. Read only the fields necessary to parse and look up keys in trusted configuration; never use header fields to grant permissions.

## 8. Designing the Claims Contract

### 8.1. Required Claims

For an access token profile per RFC 9068, the contract defines the required claims as follows:

| Claim | Data Type | Meaning and Rule |
| --- | --- | --- |
| iss | String | Must match the configured issuer exactly |
| sub | String | Stable subject identifier within the issuer's scope |
| aud | String per exercise contract | Must match the Orders API exactly |
| exp | NumericDate | Expiration time, in seconds since Unix epoch |
| iat | NumericDate | Issuance time |
| jti | String | Unique token identifier within the issuer's scope |
| client_id | String | OAuth client identifier authenticated by the issuer |
| scope | String per API contract | Space-delimited list of scopes; API requires appropriate scope per endpoint |

RFC 9068 defines the required claims for a JWT access token; the API contract may impose additional specific conditions, such as requiring `scope` on every token allowed to call the Orders API.

### 8.2. Optional Claims

Add claims only if consumers have a real need:

| Claim | When Needed |
| --- | --- |
| nbf | Token has a not-before time different from issuance time |
| tenant_id | API needs to identify the tenant and policy permits putting this identifier in the token |
| auth_time | Resource server genuinely needs to know when user authentication occurred |
| acr/amr | Policy requires a specific authentication level or method |
| cnf | Token is bound to a certificate or public key under a sender-constrained profile |

Do not dump all available data from the user database into the token. Email, phone number, address, date of birth, password hashes, and secrets are not default claims.

### 8.3. Custom Claims Must Have Namespaces and Contracts

If custom claims are needed, define:

- Name and namespace to avoid collisions.
- Data type.
- Authoritative issuing party.
- Which consumers are permitted to read them.
- Semantics when a claim is missing or null.
- Versioning and deprecation plan.
- Sensitivity level and lifetime.

Do not use custom roles or permissions as the sole source of truth if the API needs to check permissions against current resource state. A token can still be unexpired after business state changes.

## 9. Example Access Token Matching the Contract

Protected header:

~~~json
{
  "alg": "RS256",
  "kid": "rsa-2026-01",
  "typ": "at+jwt"
}
~~~

Illustrative payload:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-12345",
  "aud": "https://api.orders.example.com",
  "exp": 1893456600,
  "iat": 1893456000,
  "jti": "6b9f5c6a-9f9b-4c83-a72c-4b1c73f1a821",
  "client_id": "web-storefront",
  "scope": "orders:read orders:write"
}
~~~

The timestamps and identifiers in this example are illustrative only. Actual tokens must be generated by the issuer using the current clock and active policy.

Notes:

- A JWS payload is readable by anyone holding the token; signatures do not encrypt claims.
- `sub` is a subject identifier, not necessarily a display email or username.
- `client_id` identifies the client authenticated by the issuer; it does not replace `sub`.
- `aud` binds the token to the Orders API.
- `scope` represents granted permissions, but the API still checks permissions per resource.
- `jti` is a token identifier; having `jti` alone does not create replay prevention or revocation.

## 10. Locking Down Lifetimes and Clock Skew

Example contract:

~~~text
Maximum access-token lifetime: 10 minutes
Allowed clock skew: 60 seconds
exp: required
iat: required
nbf: optional
Maximum accepted token age: 10 minutes + configured skew
~~~

These values are sample configuration for the exercise, not universal rules for all systems. In production, evaluate risk, refresh load, and time synchronization capability.

### 10.1. Time Rules

- `exp` must be greater than current time under the clock policy.
- `nbf`, if present, must not be in the future beyond allowed clock skew.
- `iat` must not be in the future beyond the defined skew threshold.
- Tokens older than maximum token age must be rejected if the contract sets that limit.
- Clock skew must be bounded; do not increase it indefinitely to mask clock issues.

### 10.2. Time Synchronization

The issuer and resource server must synchronize clocks using reliable time infrastructure. Monitor clock drift and alert when skew exceeds thresholds.

Do not extend `exp` or increase clock skew just to hide time synchronization errors. Doing so widens the usable window of a compromised token.

## 11. Token Issuance Flow at the Issuer

The issuer must:

1. Authenticate the user or client using an approved flow.
2. Determine `sub` and `client_id`.
3. Verify the client is permitted to request the Orders API audience.
4. Compute permitted scopes based on subject, client, and policy.
5. Construct claims according to the published schema/profile.
6. Set `exp`, `iat`, and `jti`.
7. Select the active signing key per the key-management policy.
8. Create the JWS using the configured algorithm.
9. Return the access token per the OAuth protocol in use.
10. Never include refresh tokens or raw credentials in the access token payload.

The issuer must never accept an arbitrary claims object from a client and sign it as-is. Claims must be built from authoritative data and issuer-side policy.

## 12. Verification Flow at the Orders API

The resource server must verify tokens in a controlled order:

1. Extract the bearer token from the `Authorization` header.
2. Enforce size limits and parse JWS Compact Serialization.
3. Read the unverified header to obtain `alg`/`kid`/`typ` per the contract.
4. Reject `alg` not in the allowlist or `typ` not matching the profile.
5. Select the public key from the JWKS cache bound to the configured issuer.
6. Verify the signature over the exact JWS Signing Input.
7. Validate `iss` and `aud`.
8. Validate `exp`, `iat`, `nbf`, and maximum token age.
9. Validate required claims, data types, and token profile.
10. Build an authenticated principal only after all verification steps succeed.
11. Enforce authorization for the specific endpoint and resource.

If any required step fails, reject the request. Never fall back to decode-only or use claims read prior to verification.

### 12.1. Language-Independent Pseudocode

~~~text
function authenticateOrdersRequest(request):
    rawToken = extractBearerToken(request.authorizationHeader)
    require rawToken exists
    enforceMaximumTokenSize(rawToken)

    parsed = parseCompactJws(rawToken)
    header = parsed.untrustedHeader

    require header.alg == "RS256"
    require header.typ == "at+jwt"
    require header.kid exists

    key = trustedIssuerKeySet.find(header.kid)
    if key is missing:
        refreshTrustedIssuerJwksOnceWithSingleFlightAndRateLimit()
        key = trustedIssuerKeySet.find(header.kid)
    require key exists
    require key.type == "RSA"
    require key.modulusBits >= 2048
    if key.use is present:
        require key.use == "sig"
    if key.key_ops is present:
        require key.key_ops contains "verify"
    if key.alg is present:
        require key.alg == "RS256"

    verified = verifyJws(
        rawToken,
        key,
        allowedAlgorithms = ["RS256"]
    )
    require verified

    claims = verified.claims
    require claims.iss == "https://identity.example.com"
    require claims.aud == "https://api.orders.example.com"
    require claims.sub is a non-empty string
    require claims.client_id is a non-empty string
    require claims.jti is a non-empty string
    require claims.iat and claims.exp are valid NumericDate values
    now = trustedClock.currentUnixTime()
    require claims.exp > claims.iat
    require now < claims.exp + allowedClockSkew
    require claims.iat <= now + allowedClockSkew
    require claims.exp - claims.iat <= maximumTokenLifetime
    require now - claims.iat <= maximumTokenAge + allowedClockSkew
    if claims.nbf is present:
        require claims.nbf is a valid NumericDate value
        require now + allowedClockSkew >= claims.nbf
    require claims.scope is a valid space-delimited scope string

    return TrustedPrincipal.fromVerifiedClaims(claims)
~~~

This is pseudocode describing the contract, not the API of a specific library. Key lookup may occur prior to verification, but only within the trusted key set of the fixed issuer. Unverified headers and claims must never be used to grant permissions.

### 12.2. Endpoint Authorization Check

~~~text
function authorize(request, principal):
    requiredScope = policy.requiredScopeFor(
        request.method,
        request.route
    )

    require principal.scopes contains requiredScope

    resource = loadResourceFromTrustedRouteContext(request)
    require policy.subjectCanAccess(
        principal.subject,
        resource
    )

    allow
~~~

Scopes check permissions at the action/API level. Checking whether the subject can access a specific resource is a separate step. Do not trust a resource ID or tenant ID merely because the client supplied it in the request.

## 13. Authorization Rules

The contract must specify how scopes map to endpoints:

| Scope | Action |
| --- | --- |
| orders:read | Read orders |
| orders:write | Create or update orders per policy |
| orders:cancel | Cancel orders per policy |

Principles:

- Missing or invalid scopes result in denying the action requiring that scope.
- Scopes do not automatically grant access to every record.
- Never use roles sent by the client in the request.
- Do not allow scopes broader than the permissions the issuer granted to the client/subject.
- Sensitive permissions may require re-authorization or checking current policy.
- If a token is granted multiple scopes, the API uses only the scope needed for the current request.

Do not turn scopes into an unversioned permission representation. When renaming or changing scope semantics, perform a migration and update the issuer, API, and consumers in coordination.

## 14. Key Rotation and JWKS Lifecycle

Even a single issuer can rotate through multiple signing keys. The contract must define the key lifecycle:

### 14.1. Planned Rotation

1. Generate a new key pair in KMS/HSM or a protected key store.
2. Publish the new public key in JWKS with a new `kid`.
3. Wait for verifiers to pick up the new key according to cache/refresh policy.
4. Switch the issuer to signing tokens with the new key.
5. Keep the old public key in JWKS long enough to verify unexpired old tokens.
6. After old tokens expire and the clock skew/overlap window ends, remove the old key from JWKS.

Never reuse a `kid` for different key material within the same issuer if doing so could cause cache confusion. Never remove the old public key immediately when starting to sign with the new key while valid old tokens remain in circulation.

### 14.2. Emergency Key Compromise

If a private signing key is leaked:

- Stop using the affected key for signing.
- Mark the compromised key/`kid` in the emergency trust policy.
- Distribute invalidation to verifiers.
- Ensure the emergency denylist is checked even if the key remains in cache.
- Assess and revoke tokens signed with the compromised key per incident policy.
- Track the time from command issuance until all verifiers reject the key.

JWKS TTL is not the sole mechanism for emergency revocation. A verifier using stale keys must never ignore emergency revocation data.

## 15. Revocation and Token State

A valid JWS proves the token was signed with the corresponding key and has not been tampered with. It does not indicate whether the session or permissions were revoked after issuance.

The contract must choose a model:

| Model | Advantages | Limitations |
| --- | --- | --- |
| Short-lived access token, local verification | Few dependencies, low latency | Issued tokens remain usable until `exp` without state checks |
| `jti` denylist | Can block specific tokens | Requires state lookup and proper retention periods |
| Introspection | Centralized state | Adds network dependency and authorization server load |
| Session/version check | Can revoke by session or subject | Requires defined version/state and cache freshness |

The baseline example contract uses short-lived access tokens with local verification. If business requirements demand immediate revocation, add introspection or a denylist with a clear freshness SLA.

`jti` is only an identifier. It does not create a denylist, make a token one-time-use, or guarantee revocation on its own.

## 16. Token Transport and Data Protection

Contract stipulations:

- Transmit bearer tokens only over TLS.
- Send tokens in the `Authorization` header using the `Bearer` scheme.
- Do not pass access tokens in URL query strings.
- Do not log raw tokens or `Authorization` headers.
- Redact tokens in tracing, APM, error reports, and support tickets.
- Restrict access to caches, queues, and token storage.
- Do not send tokens over email/chat or in operational documentation.
- Clients store tokens strictly according to the platform's threat model.

An access token is a bearer credential: whoever holds it can use it within its granted scope. Therefore, limiting audience, scope, and lifetime is part of the contract.

Never place passwords, client secrets, API keys, private signing keys, HMAC secrets, OTP seeds, or refresh tokens inside an access token. JWS does not encrypt payloads; nor does JWE turn a token into a secret manager.

## 17. Error Handling and HTTP Semantics

The resource server must distinguish authentication errors from authorization errors:

| Situation | Reference HTTP Response | Meaning |
| --- | --- | --- |
| Missing bearer token on an authenticated endpoint | 401 Unauthorized | No valid credential provided |
| Token with invalid signature, issuer, audience, or expired | 401 Unauthorized | Invalid bearer token |
| Malformed authorization request, e.g., multiple token transport methods | 400 Bad Request with `invalid_request` | Invalid credential request |
| Invalid or expired token | 401 Unauthorized with `invalid_token` | Invalid bearer token |
| Valid token but missing scope | 403 Forbidden with `insufficient_scope` | Authenticated but insufficient permissions |
| Valid token but subject lacks permission on resource | 403 or policy-defined resource response | Authorization failed |

Per RFC 6750, the resource server may use `WWW-Authenticate` with the appropriate Bearer error, such as `invalid_token` or `insufficient_scope`. Do not return internal details such as key material, stack traces, or key selection reasons to the client.

Never turn JWKS/introspection failures into authenticated success. When a required dependency is unavailable, behavior must follow fail-closed or an explicitly defined stale policy.

## 18. Deliverable Sample Contract

Here is a complete illustrative contract for the issuing team and API team to review:

~~~yaml
contract:
  name: orders-api-access-token-v1
  purpose: OAuth 2.0 access token for Orders API
  serialization: JWS Compact
  issuer: https://identity.example.com
  audience: https://api.orders.example.com
  token_type: at+jwt

signing:
  allowed_algorithms:
    - RS256
  key_source: https://identity.example.com/.well-known/jwks.json
  key_selection: kid
  key_type: RSA
  minimum_rsa_modulus_bits: 2048
  reject_unlisted_algorithms: true
  reject_none: true

required_claims:
  - iss
  - sub
  - aud
  - exp
  - iat
  - jti
  - client_id
  - scope

claims:
  audience_format: single-string
  subject_format: stable-opaque-identifier
  scope_format: space-delimited-string
  jti_uniqueness: per-issuer
  custom_claims: deny-by-default

time:
  maximum_lifetime_seconds: 600
  maximum_token_age_seconds: 600
  allowed_clock_skew_seconds: 60
  require_exp: true
  require_iat: true
  nbf: optional

transport:
  scheme: Bearer
  location: Authorization-header
  require_tls: true
  forbid_query_parameter: true

validation:
  exact_issuer_match: true
  exact_audience_match: true
  verify_signature_before_trusting_claims: true
  validate_token_type: true
  fail_closed_on_invalid_signature: true
  fail_closed_on_unknown_key: true

authorization:
  scopes:
    - orders:read
    - orders:write
    - orders:cancel
  resource_level_check: required

revocation:
  baseline: short-lived-local-validation
  immediate_revocation: requires-separate-state-mechanism

operations:
  jwks_cache: enabled-with-bounded-ttl
  unknown_kid_refresh: single-flight-and-rate-limited
  emergency_key_denylist: required
  raw_token_logging: forbidden
~~~

The lifetime, skew, algorithm, audience, and JWKS URI values in the sample contract must be replaced with the agreed values of the actual system. Never deploy the illustrative URLs or keys directly in production.

## 19. Testing the Contract

A contract is useful only if it can be tested automatically. Generate test tokens using dedicated test keys and verify them with a verifier configuration closely matching production.

### 19.1. Positive Tests

| Test | Expectation |
| --- | --- |
| Valid signature, valid issuer, valid audience, unexpired token | Accepted |
| `kid` exists in issuer's JWKS and key matches `RS256` | Accepted |
| Token has all required claims with correct types | Accepted |
| Token with `orders:read` scope calls `GET /orders` | Passes scope check |
| Token with `orders:write` scope calls `POST /orders` | Passes scope check if resource policy allows |
| JWKS cache contains valid public key | Verifies successfully without fetching on every request |

### 19.2. Negative Tests

| Test | Expectation |
| --- | --- |
| Modified payload keeping old signature | Rejected |
| Self-forged token with `sub=admin` | Signature rejected |
| `alg=none` | Rejected |
| `alg` not in allowlist | Rejected |
| Key not belonging to issuer | Rejected |
| Non-existent `kid` after rate-limited refresh | Rejected |
| Wrong `iss` even with valid signature | Rejected |
| `aud` of another API | Rejected |
| `exp` in the past | Rejected |
| `nbf` in the future beyond skew | Rejected |
| `iat` in the future beyond skew | Rejected |
| Token missing `sub`/`client_id`/`jti` or required claim | Rejected |
| `typ` not matching access-token profile | Rejected |
| ID Token sent to Orders API | Rejected |
| Missing scope for endpoint | 403 |
| Valid token but subject does not own resource | Rejected per resource policy |
| JWKS outage with no valid cached key | Do not fall back to decode-only |
| Token in query string | Rejected per transport contract |

### 19.3. Key Rotation Tests

- New public key appears in JWKS before the issuer uses the new key.
- Tokens signed with the new key are accepted after the verifier refreshes the key set.
- Unexpired old tokens still verify within the overlap policy.
- Old key is removed after old tokens expire and clock skew elapses.
- Unknown `kid` does not trigger a refresh storm.
- Emergency denylist blocks a compromised key even while it remains in cache.

### 19.4. Contract Compatibility Tests

The issuer and API should share a test vector suite or contract tests:

- Issuer creates tokens matching the header and claim schema.
- API verifies tokens created by the issuer.
- API rejects tokens violating each condition.
- Claim or scope changes are detected as contract changes.
- Issuer, audience, algorithm, or token type changes require versioning/review.

## 20. Versioning and Contract Changes

Not all claim changes are backward compatible. Before changing the contract, classify them:

| Change | Compatibility Risk | How to Handle |
| --- | --- | --- |
| Adding an optional claim no consumer depends on | Usually low | Check whether parsers accept unknown claims |
| Adding a required claim | High | Older verifiers may reject tokens |
| Changing claim data type | High | Version the schema/profile or perform a controlled rollout |
| Changing issuer | Very high | Update trust configuration and migration plan |
| Changing audience | High | Issue tokens for the right resource and update verifiers |
| Changing algorithm/curve | High | Update keys, libraries, allowlists, and tests before rollout |
| Changing scope semantics | High | Create a new scope or perform a clear migration |
| Changing token type | High | Separate profiles and verifiers |

If v1 and v2 must be supported simultaneously, the verifier must have explicit rules for each profile. Do not relax validation just so old and new tokens are unconditionally accepted.

## 21. Deployment and Operations Process

A safe rollout can proceed in this order:

1. Both teams finalize the contract and record owners for issuer, JWKS, verifier, and authorization policy.
2. Configure issuer, audience, algorithm, and required claims in the test environment.
3. Publish test public keys and generate test tokens.
4. Integrate the verifier and run all positive/negative tests.
5. Test key rotation, JWKS caching, unknown `kid`, and outages.
6. Deploy the contract-supporting verifier before the issuer issues production tokens.
7. Begin issuing tokens according to the locked profile.
8. Monitor verification errors by issuer, `kid`, `alg`, audience, and reason code.
9. Retire legacy handling paths after the migration window ends.

The runbook must specify:

- Who has permission to create, activate, and revoke signing keys.
- Who manages JWKS and metadata.
- How key compromise is detected.
- How the emergency denylist is distributed.
- Cache TTL and controlled manual refresh procedures.
- Behavior when issuer/JWKS/introspection is unavailable.
- How to investigate invalid tokens without logging raw tokens.
- Contract rollback procedures and rollout halt criteria.

## 22. Exercise Completion Checklist

Before considering the contract complete, verify:

- [ ] Exactly one trusted issuer is configured.
- [ ] Issuer and audience are exact values, without wildcards.
- [ ] The token is clearly identified as an access token.
- [ ] Header `typ`, `alg`, and `kid` have clear rules.
- [ ] Algorithm allowlist is independent of token headers.
- [ ] Key source is a trusted JWKS/configuration.
- [ ] Required claims and data types are defined.
- [ ] Scopes map to specific actions.
- [ ] Resource-level authorization checks are present.
- [ ] `exp`, `iat`, `nbf`, and clock skew have explicit rules.
- [ ] Key rotation and emergency revocation have defined procedures.
- [ ] Token revocation model is explicitly stated.
- [ ] Tokens are transmitted only over TLS in the `Authorization` header.
- [ ] Raw tokens are excluded from logs and traces.
- [ ] Positive, negative, rotation, and outage tests exist.
- [ ] Versioning, rollout, and rollback plans are included.
- [ ] No content depends on a specific framework or language.

## 23. Self-Check Scenario

The Identity service issues a JWT with a valid RS256 signature, correct issuer, and unexpired lifetime. The token has audience `https://api.billing.example.com`, but the client sends it to the Orders API. The payload contains the `orders:read` scope.

**Question 1:** Should the Orders API accept the token?

**Answer:** No. The audience does not match the Orders API. An apparently matching scope cannot compensate for the wrong audience.

**Question 2:** What happens if the audience is changed to Orders API in the payload without re-signing?

**Answer:** The signature will no longer be valid because the audience is inside the signed payload. The verifier must reject it.

**Question 3:** What if the signature is valid and the audience matches, but the token lacks the `orders:read` scope?

**Answer:** The token might pass authentication if the profile allows a missing scope at the token level, but the `GET /orders` request must be denied authorization. The sample contract requires a valid `scope` claim and the endpoint requires the corresponding scope.

**Question 4:** What if an old public key is compromised while still present in the JWKS cache?

**Answer:** An emergency denylist or trust invalidation must block that key even while the cache holds the public key. Do not rely solely on TTL to handle compromise.

**Question 5:** Can a single issuer have two `kid` values in its JWKS?

**Answer:** Yes. During rotation, old and new keys may be published together during overlap. The issuer remains one; `kid` selects the specific key in the issuer's key set.

## 24. Key Takeaways

A JWT contract is a technical agreement between issuer, client, and resource server. It must specify the token profile, issuer, audience, algorithm, key source, headers, claims, lifetimes, authorization, revocation, transport, errors, and operational procedures.

With a single issuer and a single API, the verifier can use a fixed trust configuration, the issuer's key set, and an API-specific audience. A valid signature is only one step: the API must also validate token type, issuer, audience, timestamps, required claims, and endpoint/resource permissions.

Key rotation still requires supporting multiple keys per issuer; revocation requires a dedicated model; tokens must be protected as bearer credentials. Any change that may affect producers/consumers requires versioning, contract tests, and controlled rollouts.

**A JWT is accepted only when it satisfies the entire contract configured as trusted by the resource server, not merely because it is well-formed or has a valid signature.**

## References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS Compact Serialization and signing input.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms and key requirements.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token transport and HTTP error semantics.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): Metadata endpoints and issuer information.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): Security practices when issuing and verifying JWTs.
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): Current OAuth 2.0 security best practices.
