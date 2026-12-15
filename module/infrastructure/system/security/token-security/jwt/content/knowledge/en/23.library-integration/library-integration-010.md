# Language-Neutral Integration Example Using Flows and Pseudocode

## 1. Purpose of the Example

This document illustrates how to integrate a JWT/JOSE library into a system comprising an authorization server and a resource API. The example uses language-neutral pseudocode and processing flows, independent of any programming language or framework.

The system assumes:

- **Authorization Server (AS):** authenticates clients/grants, determines granted scopes, and issues JWT access tokens.
- **Client:** receives access tokens and presents them to APIs per protocol.
- **Resource Server (RS):** verifies tokens per contract, then evaluates permissions on each operation/resource.
- **Key provider:** supplies signing or verification keys from a trusted source.
- **Policy/data provider:** supplies business permissions and current resource state.

This example uses asymmetric signatures so private keys remain exclusively at the AS; the RS needs only public keys to verify. This suits architectures where multiple resource servers must verify tokens without holding issuance privileges. Systems using HMAC can apply the same processing boundaries, though every verifier holding the HMAC secret is also capable of signing tokens.

The goal is not to build a new JWT library. The goal is to clarify **where library functions are invoked, what data may enter, where trusted configuration comes from, and how verification outcomes are used**.

## 2. End-to-End Scenario

A shopping application with client `shopping-client` calls an orders API. User `account-42` is granted permission to read orders. The AS issues a JWT access token scoped specifically for `orders-api`.

| Component | Illustrative Value |
| --- | --- |
| Issuer | `https://authorization.example.org` |
| Client ID | `shopping-client` |
| Subject | `account-42` |
| Audience | `https://api.example.org/orders` |
| Scope | `orders:read` |
| Signing algorithm | `RS256` |
| Key ID | `as-signing-2026-01` |
| Access token lifetime | 10 minutes |
| Resource | Orders belonging to the authorized account/tenant |

Overall flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant K as Key Provider
    participant RS as Resource Server
    participant P as Policy/Data Provider
    C->>AS: Request access token via OAuth grant
    AS->>AS: Verify client, subject, grant, and consent
    AS->>AS: Compute audience, scope, and granted claims
    AS->>K: Fetch configured signing key
    K-->>AS: Private signing key + key ID
    AS->>AS: JOSE library signs JWT access token
    AS-->>C: access_token + token_type + expires_in
    C->>RS: GET /orders/987 + Bearer token
    RS->>K: Fetch public key of trusted issuer
    K-->>RS: JWKS/public key
    RS->>RS: JOSE library verifies token and claims
    RS->>RS: Build verified principal
    RS->>P: Check permission to read order 987
    P-->>RS: Policy decision
    RS-->>C: 200 data or 401/403
~~~

## 3. Defining the Token Contract Before Integration

Before calling any library, participating parties must agree on a token contract. This contract governs how tokens are created, verified, and interpreted.

### 3.1. Issuer and Resource Server Configuration

Conceptual configuration example:

~~~yaml
issuer:
  identifier: https://authorization.example.org
  jwks_uri: https://authorization.example.org/.well-known/jwks.json
  signing_algorithm: RS256
  key_id: as-signing-2026-01

resource_server:
  identifier: https://api.example.org/orders
  accepted_token_profile: oauth-jwt-access-token
  allowed_algorithms:
    - RS256
  required_claims:
    - iss
    - sub
    - aud
    - exp
    - iat
    - client_id
    - jti
  accepted_clock_skew_seconds: 30
~~~

This is an illustrative configuration, not mandatory syntax for any specific library. Issuer, JWKS URI, audience, and algorithm allowlists must come from governed, trusted configuration, never from the token being verified.

### 3.2. Token Contract

Under the RFC 9068 JWT Access Token Profile, core claims include:

| Claim | Value Source | Rule |
| --- | --- | --- |
| `iss` | Issuer config | Must match the RS's trusted issuer |
| `sub` | Verified identity | Subject represented by the token |
| `aud` | Granted resource | Must include the current RS identifier |
| `exp` | Lifetime policy | Token expires at or after this timestamp |
| `iat` | Issuance time | `NumericDate` |
| `jti` | Unique ID generator | Token identifier |
| `client_id` | Authenticated client | OAuth client granted the token |
| `scope` | Grant/policy outcome | Contains only actually granted scopes |

Illustrative header:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "as-signing-2026-01"
}
~~~

Illustrative Claims Set:

~~~json
{
  "iss": "https://authorization.example.org",
  "sub": "account-42",
  "aud": "https://api.example.org/orders",
  "client_id": "shopping-client",
  "iat": 1893456000,
  "exp": 1893456600,
  "jti": "at-8c31f7",
  "scope": "orders:read"
}
~~~

These are an illustrative header and payload, not a signed compact JWT. Timestamps are `NumericDate` values in seconds since the Unix epoch. Real contracts must adhere to the chosen profile and system claim rules.

### 3.3. Distinguishing Configuration from Request Data

| Value | Trusted Source |
| --- | --- |
| Expected issuer | Verified RS configuration/metadata |
| Expected audience | Current API configuration |
| Allowed algorithms | Deployment policy |
| Trusted JWKS URI | Trusted issuer configuration/metadata |
| Subject | Identity or grant verification outcome |
| Client ID | Client authentication/registration |
| Approved scope | Policy/consent/grant evaluator |
| Resource ownership | Current business data |

Never use `iss`, `aud`, `alg`, `jku`, `x5u`, `scope`, or roles from requests/tokens to widen trust configurations or granted permissions.

## 4. Organizing Integration Functions

A manageable integration can be divided into logical functions:

| Function | Responsibility | Must Avoid |
| --- | --- | --- |
| `GrantEvaluator` | Validate grants and decide granted scopes/resources | Signing JWTs itself |
| `ClaimsFactory` | Construct claims from trusted outcomes | Accepting client roles/scopes verbatim |
| `SigningKeyProvider` | Supply configured private keys and key IDs | Fetching keys from request-supplied URLs |
| `JwtIssuer` | Invoke JOSE library to create signatures | Deciding user permissions itself |
| `VerificationKeyProvider` | Fetch/cache public keys of trusted issuers | Trusting JWKS URIs from tokens |
| `JwtVerifier` | Invoke library to verify signatures and claims | Decoding and treating payload as trusted |
| `PrincipalFactory` | Build principals from verified claims | Accepting unverified claims |
| `AuthorizationPolicy` | Evaluate action/resource/context | Needing signing keys or parsing JWTs directly |

These logical functions can reside in a single process or across multiple services. The key is keeping responsibility boundaries and key access privileges explicit.

## 5. Issuing JWT Access Tokens

### 5.1. Accepting Token Requests

The client requests a token under a valid OAuth grant. The AS runs the corresponding protocol steps to authenticate the client, grant, subject, and consent. Grant details cannot be bypassed by having the client submit a self-asserted payload.

Logical flow:

~~~text
function issue_access_token(token_request):
    client = authenticate_client(token_request.client_credentials)
    if client is invalid:
        return oauth_error("invalid_client")

    grant = validate_authorization_grant(
        client = client,
        grant_data = token_request.grant,
        requested_resource = token_request.resource,
        requested_scope = token_request.scope
    )

    if grant is denied:
        return oauth_error("invalid_grant")

    approved = evaluate_grant_policy(client, grant)
    if approved is denied:
        return oauth_error("invalid_scope")

    return create_and_sign_access_token(client, approved)
~~~

This pseudocode illustrates responsibilities. Actual function names and error types depend on the OAuth flow and implementation protocol.

### 5.2. Constructing Claims from Grant Outcomes

Only after the grant is approved does the system build the Claims Set:

~~~text
function build_access_token_claims(client, approved_grant):
    now = current_unix_time()

    return {
        "iss": TRUSTED_ISSUER,
        "sub": approved_grant.subject_id,
        "aud": approved_grant.resource_identifier,
        "client_id": client.registered_client_id,
        "iat": now,
        "exp": now + ACCESS_TOKEN_LIFETIME,
        "jti": secure_unique_identifier(),
        "scope": join_with_spaces(approved_grant.scopes)
    }
~~~

Notes:

- Subject must come from the verified identity/grant.
- Audience must be a resource approved by the AS.
- Scope must reflect policy output, not client-requested lists accepted verbatim.
- `jti` must be fresh for every token.
- Lifetime must follow policy; never take arbitrary `exp` from clients.
- Add extension claims only when backed by a contract and genuine need.

### 5.3. Signing JWTs via the JOSE Library

Pseudocode:

~~~text
function sign_access_token(claims):
    signing_config = trusted_issuer_config()
    key = signing_key_provider.get_active_key(
        issuer = signing_config.issuer,
        algorithm = signing_config.algorithm,
        purpose = "access-token-signing"
    )

    protected_header = {
        "typ": "at+jwt",
        "alg": signing_config.algorithm,
        "kid": key.key_id
    }

    token = jose_library.create_jws(
        protected_header = protected_header,
        payload = claims,
        signing_key = key.private_key
    )

    return token
~~~

Control points:

1. Algorithm comes from issuer configuration, never from the request.
2. Private keys are retrieved from a key provider or appropriate HSM/secret manager.
3. `kid` identifies the key version so verifiers can select the right public key.
4. The library must support the agreed algorithm and profile.
5. Never log private keys or raw JWTs.
6. If signing fails, never return a partial or unverified token.

### 5.4. Returning the OAuth Token Response

Response example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<signed-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

The client treats the access token as a credential. The client does not need to verify its signature to determine API access rights; the resource server verifies the token upon receiving requests. When using OIDC, the ID token is a separate credential meant for the OIDC client and must be validated per OIDC Core.

## 6. Verifying JWTs at the Resource Server

### 6.1. Receiving Bearer Tokens

The client sends the access token in the `Authorization` header:

~~~http
GET /orders/987 HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
Accept: application/json
~~~

The API must extract exactly one credential following supported syntax. Do not accept tokens arbitrarily from query strings if the API contract specifies the `Authorization` header. Enforce header/token size bounds to avoid unbounded resource consumption.

### 6.2. Establishing Trust Configuration Before Verification

The resource server must know in advance:

- Issuers authorized to mint tokens.
- The current API's audience.
- Accepted token profile/type.
- Allowed algorithm list.
- Trusted verification key source.
- Mandatory claims and time policies.

Never pull expected issuer, JWKS URI, or algorithms from an untrusted JWT. The `kid` header is used strictly to pick a key inside the configured issuer's JWKS/key store.

### 6.3. Fetching Public Keys from JWKS

Pseudocode:

~~~text
function get_verification_key(configured_issuer, token_header):
    assert configured_issuer is trusted
    assert token_header.alg is in configured_issuer.allowed_algorithms

    jwks = jwks_cache.get(configured_issuer.jwks_uri)
    if jwks is expired:
        jwks = refresh_from_trusted_uri(configured_issuer.jwks_uri)

    key = jwks.find_by_kid(token_header.kid)
    if key is not found:
        jwks = refresh_from_trusted_uri(configured_issuer.jwks_uri)
        key = jwks.find_by_kid(token_header.kid)

    if key is not found:
        reject_unknown_signing_key()

    validate_key_type_use_and_algorithm(key, token_header.alg)
    return key
~~~

Production implementations require timeouts, JWKS size bounds, TLS verification, caching policies, and network error handling. Never refresh JWKS unconditionally for every unknown `kid`, as attackers can exploit that to cause load. Apply refresh cooldowns, short-lived negative caches, and refresh rate limits.

### 6.4. Verifying via the JOSE Library

Pseudocode:

~~~text
function verify_access_token(compact_token):
    token = jose_library.parse_compact_jws(compact_token)

    header = token.protected_header
    if header.typ != "at+jwt":
        reject_invalid_token("wrong_token_type")

    if header.alg not in TRUSTED_ALLOWED_ALGORITHMS:
        reject_invalid_token("disallowed_algorithm")

    key = get_verification_key(TRUSTED_ISSUER, header)

    verified_jws = jose_library.verify_jws(
        compact_token,
        verification_key = key,
        allowed_algorithms = TRUSTED_ALLOWED_ALGORITHMS
    )

    claims = verified_jws.claims
    validate_required_claims(claims)
    validate_issuer(claims.iss, EXPECTED_ISSUER)
    validate_audience(claims.aud, EXPECTED_AUDIENCE)
    validate_time_claims(claims, allowed_clock_skew)
    validate_access_token_profile(claims)

    return claims
~~~

Function names are pseudocode only. Library APIs may combine parsing, signature verification, and claim validation into one call. Regardless of the API shape, never consume the payload before signature and claim verification completes.

### 6.5. Validating Claims and Profile

For this RFC 9068 example:

- `typ` must identify a JWT access token per profile, typically `at+jwt`.
- `iss` must match the trusted issuer.
- `aud` must include the current API's resource identifier.
- `exp` must be unexpired; `nbf`, if present, must meet time constraints.
- `iat`, `sub`, `client_id`, `jti`, and other required claims must be present, properly typed, and compliant with the profile.
- `scope` must be interpreted according to the API's OAuth contract.

Audience validation is a strict boundary: a token meant for `payments-api` must not be accepted at `orders-api` merely because they share the same issuer and valid signature.

### 6.6. Creating the Verified Principal

Once the token passes all checks, construct a logical object carrying data required for policy:

~~~text
verified_principal = {
    issuer: verified_claims.iss,
    subject: verified_claims.sub,
    client_id: verified_claims.client_id,
    audience: verified_claims.aud,
    scopes: parse_scopes(verified_claims.scope),
    token_id: verified_claims.jti,
    expires_at: verified_claims.exp
}
~~~

This principal is created strictly from verified claims. Never keep the raw payload as a second source of truth, and never let business layers re-decode the JWT themselves.

## 7. Authorization Decisions on Resources

### 7.1. Scope Is Only Part of the Policy

A token carrying `orders:read` indicates read permission granted under the contract. The API must still verify whether the caller is authorized to read the exact requested order.

Pseudocode:

~~~text
function get_order(request, principal):
    if "orders:read" not in principal.scopes:
        return forbidden("insufficient_scope")

    order = order_repository.find(request.order_id)
    if order is not found:
        return not_found()

    decision = authorization_policy.evaluate(
        subject = principal.subject,
        client = principal.client_id,
        action = "orders:read",
        resource = order,
        context = current_security_context()
    )

    if decision is denied:
        return forbidden()

    return success(order)
~~~

For example, policy may require the subject to own the order or belong to an authorized tenant. Scopes do not automatically authorize reading every record.

### 7.2. Checking Current Authority

Some state changes faster than token lifetimes:

- Account locked.
- Member removed from tenant.
- Admin privileges revoked.
- Order transitioned to a restricted state.
- Consent or grant revoked.

When business rules require changes to take immediate effect, the API must consult current state sources, introspection, denylists, or an appropriate revocation mechanism. Never assume claims inside a JWT always reflect the latest state.

### 7.3. Default Deny When Policy Is Indeterminate

If the policy provider fails to return a decision or permission data cannot be verified, sensitive endpoints must not default to allow. Define explicit behavior for dependency failures:

- For sensitive operations, fail closed or temporarily refuse processing.
- Distinguish infrastructure errors from policy denials in logs and metrics.
- Never return sensitive internal details in responses.
- Use bounded retries if the operation is safe to retry.

## 8. Responses and Error Handling

### 8.1. Successful Request

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "987",
  "owner": "account-42",
  "status": "processing"
}
~~~

### 8.2. Invalid Token

Missing tokens, invalid signatures, expired tokens, wrong issuers/audiences, or wrong token profiles typically return `401`:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/json

{
  "error": "invalid_token",
  "request_id": "req-91c2"
}
~~~

Never return details like secrets, internal public keys, JWKS locations, stack traces, or sensitive claims.

### 8.3. Valid Token Lacking Permission

If the token verifies cleanly yet lacks the required scope, the API may return `403`:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{
  "error": "insufficient_scope",
  "request_id": "req-91c3"
}
~~~

For resource-level authorization, the API may return `403` or `404` per policies designed to avoid disclosing resource existence. This choice belongs to the API contract.

### 8.4. Library Errors vs. Dependency Errors

Distinguish at least:

| Error | Classification | Behavior |
| --- | --- | --- |
| Malformed token / invalid signature | Credential invalid | `401` |
| Wrong issuer/audience/profile | Credential invalid | `401` |
| Missing scope or resource permission | Authorization denied | `403`/`404` per policy |
| JWKS endpoint temporarily unreachable with no valid cached key | Dependency failure | Never skip verification; return appropriate service error |
| Policy provider unavailable | Dependency failure | Never default to allow |
| Code bug / key misconfiguration | Internal failure | Report internal error without exposing details to clients |

Never mechanically convert every library exception into `401`. An invalid token differs from a system unable to verify because JWKS or the key provider is down.

## 9. Key Management and Key Rotation

### 9.1. Issuer Responsibilities

The issuer must:

- Generate private keys via sound cryptographic mechanisms or HSM/key management services.
- Protect private keys and restrict usage permissions.
- Assign unique `kid` values per key version.
- Publish corresponding public keys via authenticated JWKS.
- Track key activation and retirement windows.
- Maintain periodic rotation and key-compromise response procedures.

Never publish HMAC secrets in a public JWKS. With asymmetric signatures, public keys can be distributed to verifiers; private keys must never appear in public JWKS.

### 9.2. Normal Rotation

A zero-downtime key rotation sequence:

1. Generate a new key pair.
2. Publish the new public key in JWKS before signing with the new private key.
3. Allow verifiers time to refresh JWKS/caches.
4. Begin signing new tokens with the new private key and new `kid`.
5. Keep the old public key in JWKS at least until old tokens are no longer accepted, plus clock skew and cache propagation time.
6. Remove the old public key once no valid old tokens remain to verify.

### 9.3. Handling Missing `kid`

When a verifier receives an uncached `kid`:

1. Refresh JWKS from the trusted URI with rate limiting.
2. Look up the key again by `kid`.
3. Validate key type, usage, and algorithm.
4. If still missing, reject the token.

Never skip signature verification, try all keys indiscriminately regardless of purpose, or fetch keys from token-specified URLs.

### 9.4. Key Compromise

If a private key is exposed, an attacker can mint forged JWTs with valid signatures matching the corresponding public key. Immediately stop trusting the compromised key at verifiers, rotate the issuer to a new key, assess impacted tokens/sessions, and revoke credentials within system capabilities. During an incident, never leave the old key active just to wait out expiration if doing so enables ongoing forgery.

## 10. Caching, Performance, and Availability

### 10.1. Caching JWKS Properly

Fetching JWKS on every request introduces unnecessary latency and network dependency. Cache public keys scoped by issuer and `kid`, respecting cache headers/metadata and operational policies.

Caching must balance:

- **Availability:** still verifying valid tokens when the JWKS endpoint briefly fails, provided trusted cached keys remain valid.
- **Freshness:** picking up new keys during issuer rotation.
- **Revocation:** not trusting revoked keys too long during an incident.
- **Abuse prevention:** preventing refresh storms triggered by tokens carrying random `kid` values.

### 10.2. Never Cache Decisions Past Their Lifetime

If caching verified principals or authorization decisions, cache lifetimes must align with `exp`, permission changes, and resource state. Never allow caches to grant access longer than the token or policy permits.

Authorization decision caching must account for:

- Tokens can be revoked prior to `exp`.
- Tenant memberships or permissions can change.
- Resource ownership/state can change.
- Cache keys must include subject, client, action, resource, and necessary context.

### 10.3. Handling Dependency Failures

Never turn key provider/JWKS failures into "skip signature checks." Never turn policy provider failures into "default allow." For sensitive operations, if credentials or permissions cannot be verified, deny or defer per safety policy.

## 11. Integration Testing

Tests must prove all three stages operate independently and connect in the proper order. Do not merely test that the library can sign and then re-verify tokens it created itself.

### 11.1. Issuance Tests

| Case | Expected Result |
| --- | --- |
| Valid client/grant and approved scopes | Produces token with accurate issuer, subject, audience, client, scope, and timestamps |
| Invalid client | Does not issue token |
| Invalid grant | Rejects per OAuth error |
| Client requests scopes beyond authorization | Grants only policy-approved scopes or rejects |
| Disallowed audience | Does not issue token for that resource |
| Signing key unavailable | Does not issue token |
| Token lacks profile-required claim | Test fails; token never released for use |

### 11.2. Verification Tests

| Token/Test Input | Expected Result |
| --- | --- |
| Valid signature, right issuer and audience | Verification succeeds |
| Modified payload | Reject signature |
| Wrong issuer | Reject |
| Wrong audience | Reject |
| Expired or before `nbf` | Reject |
| Algorithm outside allowlist | Reject |
| `typ` not matching supported access token profile | Reject |
| `kid` missing after JWKS refresh | Reject |
| Missing required claim or wrong type | Reject |
| JWKS unreachable with no trusted cached key | Never skip verification; report dependency failure |

### 11.3. Authorization Tests

| Principal/Token | Resource/Action | Expected Result |
| --- | --- | --- |
| Scope `orders:read`, is owner | Read order | Allow |
| Scope `orders:read`, lacks access to record | Read another subject's order | Deny |
| Only `orders:read` | Delete order | Deny |
| Different audience token | Any orders operation | Rejected at verification step |
| Recently revoked permission | Sensitive operation | Deny per current state/policy |
| Policy provider error | Sensitive operation | Never default to allow |

### 11.4. Key Rotation Tests

- New public key published before new tokens are signed.
- Verifier accepts tokens with new `kid` after refreshing JWKS.
- Old tokens still verify during the valid overlap window.
- After removing the old key, tokens signed with the old key are rejected.
- Unknown `kid` does not trigger unbounded refreshes or arbitrary URL fetches.

## 12. Observability and Auditing Without Leaking Tokens

Record sufficient operational telemetry:

- Request ID/correlation ID.
- Configured issuer.
- Selected key ID.
- Signature/claim validation outcome.
- Generic error code and failure stage.
- Authorization policy outcome.
- Processing latency for JWKS, verification, and policy evaluation.

Never log:

- Raw JWT access tokens, ID tokens, or refresh tokens.
- Private keys, HMAC secrets, or decryption material.
- Session cookies or `Authorization` headers.
- Full payloads containing personal/sensitive claims.

To correlate events, use request IDs or fingerprints derived with a dedicated logging key under a retention policy. Never use raw tokens as correlation identifiers.

## 13. Principles for Choosing a Library

This example does not prescribe a specific library. When evaluating a JOSE/JWT library, check:

1. Does it support the required JOSE standards such as JWS, JWK/JWKS, and JWE if needed by the application?
2. Does it support explicit algorithm allowlist configuration?
3. Does it support validating issuer, audience, expiration, not-before, and required claims?
4. Does it handle key selection by `kid` without trusting arbitrary URLs in tokens?
5. Does it support key rotation/JWKS refresh or offer hooks for safe integration?
6. Does it distinguish parse/decode from verify/validate?
7. Does it offer explicit APIs for token type/profile and custom validation?
8. Does error handling distinguish invalid tokens from key provider/dependency failures?
9. Does it have a track record of maintenance, security updates, and trustworthy documentation?
10. Does it provide test vectors and interoperability with other libraries/issuers?

Do not select a library just because its API is short or easy to invoke. A simple `decode` API is not equivalent to full validation. Inspect default algorithms, behavior on missing claims, and key-handling mechanics.

## 14. End-to-End Pseudocode Summary

The resource server flow can be expressed concisely:

~~~text
function handle_order_request(http_request):
    raw_token = extract_bearer_token(http_request)
    if raw_token is missing:
        return unauthorized()

    verification_config = load_trusted_resource_server_config()

    try:
        verified_claims = jwt_verifier.verify(
            token = raw_token,
            issuer = verification_config.issuer,
            audience = verification_config.audience,
            allowed_algorithms = verification_config.algorithms,
            token_profile = verification_config.profile,
            trusted_key_provider = verification_config.key_provider
        )
    catch InvalidToken:
        return unauthorized()
    catch VerificationDependencyUnavailable:
        return service_unavailable()

    principal = principal_factory.from_verified_claims(verified_claims)

    order = order_repository.find(http_request.order_id)
    if order is not found:
        return not_found()

    decision = authorization_policy.evaluate(
        principal = principal,
        action = "orders:read",
        resource = order,
        context = current_security_context()
    )

    if decision is denied:
        return forbidden()

    return ok(order)
~~~

The issuer runs an independent flow:

~~~text
function handle_token_request(token_request):
    client = client_authenticator.authenticate(token_request)
    grant = grant_service.validate(token_request, client)
    approved = grant_policy.evaluate(client, grant)

    if approved is denied:
        return oauth_error()

    claims = claims_factory.create(approved)
    signing_key = signing_key_provider.active_key()
    token = jose_library.sign(
        claims = claims,
        algorithm = configured_algorithm,
        key = signing_key.private_key,
        key_id = signing_key.kid,
        type = "at+jwt"
    )

    return oauth_token_response(token, approved)
~~~

The two flows are independent yet share the same token contract. The issuer emits the expected audience/claims/profile; the resource server verifies against the exact contract before evaluating permissions.

## 15. Implementation Checklist

### Contract and Configuration

- [ ] Issuer, audience, token profile, and claims are defined upfront.
- [ ] Algorithm allowlist is configured independently of tokens.
- [ ] JWKS URI/key source originates from trusted issuer metadata/configuration.
- [ ] Clock skew and lifetime are agreed upon.
- [ ] Custom claims have clear data types and semantics.

### Issuance

- [ ] Client/grant verified before constructing claims.
- [ ] Scopes/resources computed from authoritative policy.
- [ ] Claims generated from verified data.
- [ ] Unique `jti` and appropriate lifetime set.
- [ ] Private keys protected; `kid` bound to key version.
- [ ] Token responses include `Cache-Control: no-store` and avoid logging tokens.

### Verification

- [ ] Claims never used prior to verification.
- [ ] Token type, algorithm, signature, issuer, and audience checked.
- [ ] Required claims and timestamps validated.
- [ ] JWKS cache/refresh enforces timeouts and rate limits.
- [ ] Unknown `kid` handled safely.
- [ ] Verification never skipped when key provider fails.

### Authorization

- [ ] Principal built solely from verified claims.
- [ ] Scope and resource permissions checked.
- [ ] Tenant/ownership/current state cross-checked when needed.
- [ ] Never default to allow when policy provider fails.
- [ ] Invalid token errors separated from insufficient permissions.

### Operations and Testing

- [ ] Tests cover valid tokens and invalid signature/issuer/audience/time/type cases.
- [ ] Tests cover missing scope, wrong resource ownership, and revoked permissions.
- [ ] Tests cover key rotation and JWKS outages.
- [ ] Auditing/metrics operate without logging tokens or secrets.
- [ ] Key compromise and credential revocation procedures established.

## 16. Conclusion

A clear JWT integration starts with a token contract and separates three stages. The authorization server verifies the grant, computes granted permissions, constructs claims, and signs the token using a trusted key. The resource server fetches keys from a trusted source and verifies signature, issuer, audience, token profile, and timestamps before creating a principal. Only then does the policy evaluator decide whether the principal may perform the action on the resource within the current context.

The JOSE/JWT library handles formatting and cryptographic operations per configuration; the application supplies trusted data, key policies, claim contracts, and business decisions. Never use parse/decode in place of verify, never treat a valid token as authorization, and never skip verification when dependencies fail.

**The secure flow is: grant approved → token issued per contract → token verified in proper context → permissions evaluated on the actual resource.**

## Further Reading on Standards

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signature creation and verification.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and JWKS.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): JOSE algorithms.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): contextual JWT verification.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): issuing and using access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): presenting bearer tokens.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer metadata and JWKS URI.
- [NIST SP 800-162 — Guide to Attribute Based Access Control (ABAC)](https://csrc.nist.gov/pubs/sp/800/162/upd2/final): evaluating permissions by subject, resource, action, and environment.
