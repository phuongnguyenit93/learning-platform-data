# Never Accept a Token Merely Because Its Signature Is Valid

A valid signature only proves that the token data has not been modified since it was signed with the corresponding key. It does not prove that the token was issued by the exact authorization server trusted by the API, issued for the current API, still within its validity period, of the right token type, or carrying the permissions required for the invoked operation. A resource server (RS) must validate tokens against the exact issuer, audience, token profile, and authorization policies agreed upon with the authorization server (AS).

A JWT can have a completely valid signature yet still require rejection: the token was issued for a different API, the token is an ID token intended for a client, the token is expired, the token was revoked, the token has insufficient scope, or the token was stolen and replayed from another device. Therefore, cryptographic verification is just one step in a validation chain. Only after every condition is satisfied may the RS use the token to construct a principal and make access decisions.

## 1. What Does a Signature Prove and What Does It Not Prove?

With a JWS-formatted JWT, the signature is computed over the encoded header and payload. When the RS verifies the signature using a trusted public key, the RS can conclude that the signed content has not been tampered with and that the signature corresponds to that key pair's private key. When the trust anchor is properly configured, this supports verifying tokens issued by the corresponding issuer.

A signature does not by itself prove:

- That the token was issued for the exact API receiving the request.
- That the token is still within its validity period or has not been revoked.
- That the token is an access token rather than an ID token or another JWT.
- That the current request caller is the party bound to the token.
- That the token contains the required scope or that the user has permissions on the specific resource.
- That the account, tenant, or grant remains permitted under current policies.

For example, a validly signed ID token from an OP may contain `sub`, `iss`, `aud`, and `exp`. Yet its `aud` is typically the login application's client ID. If an API accepts that ID token as a bearer access token merely because its signature is valid, the API has confused the token's purpose and audience.

Therefore, the rule is: **verify the signature first, then check whether the token has the right issuer, right resource, right type, right lifetime, and right permissions for the request**. None of these steps can substitute for another.

## 2. Trusting the Right Issuer and Right Verification Key

A signature is meaningful only if the public key used for verification comes from a trusted source and is bound to the expected issuer. If the RS fetches a key from a source specified by an unverified token, an attacker can trick the RS into verifying the token with a key under the attacker's control.

For asymmetrically signed JWT access tokens, the RS should:

1. Obtain the expected issuer from pre-onboarded, trusted configuration or metadata.
2. Fetch `jwks_uri` from that exact issuer's metadata over HTTPS.
3. Read `kid` from the JOSE header as untrusted data to select a candidate from that JWKS.
4. Check key type, usage, algorithm, and matching token profile.
5. Accept only algorithms on the RS's allowlist; never let the `alg` header dictate policy.
6. Verify the signature using a proven JOSE/JWT library.

Never use `jku`, `x5u`, or embedded keys in a token header as trust anchors unless specified within a trusted profile. Never turn `kid` into an unchecked URL, filename, or query. Upon encountering an unknown `kid`, the RS may perform a rate-limited single JWKS refresh from the trusted `jwks_uri` to handle key rotation; if no matching key exists afterward, reject the token.

### Algorithm and Key-Type Allowlists

The RS must configure permitted signing algorithms per issuer and token profile. For example, if the contract allows only `RS256` and `ES256`, a token declaring `HS256`, `none`, or another algorithm must be rejected. The algorithm must be compatible with the key type; never use an RSA public key as an HMAC secret or vice versa.

Never automatically downgrade to another algorithm when verification fails. Never use a general-purpose library in an "accept any algorithm" mode for access tokens. Choose a library whose API lets you explicitly specify issuer, audience, key set, and algorithm allowlist.

## 3. `iss` and `aud` Must Match the Resource Server

After the signature validates, the RS must verify `iss` and `aud` per the token contract.

- `iss` (issuer) must match the configured issuer exactly. Do not match merely similar hostnames, ignore scheme/path, or normalize values in ways that alter the issuer identifier.
- `aud` (audience) must identify the exact API/resource protected by the RS. A token issued for `billing-api` must not be accepted at `orders-api` unless audience policy allows it.

Example of a validly signed token:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": ["billing-api"],
  "exp": 1796400000,
  "scope": "billing.read"
}
```

If a request arrives at `orders-api`, the token must be rejected because the audience does not include `orders-api`, even though the signature is valid and the issuer is right. If the request arrives at `billing-api`, the RS still must check lifetime, scope, principal, and resource permissions before allowing access.

One AS can issue tokens for multiple resource servers. An RS must accept only audiences intended for itself or conforming to audience rules defined in the contract. Never accept a token solely because it came from the same issuer.

## 4. Determining the Right Token Type and Profile

One issuer can sign multiple types of JWTs: ID tokens, access tokens, logout tokens, internal exchange tokens, or assertions for other purposes. If an RS only verifies the signature without checking token type, *cross-JWT confusion* can occur: a token valid for one purpose is accepted in a different context.

### Never Use an ID Token as an Access Token

An ID token proves an authentication result to an OIDC client. An access token represents authorization to access a resource server. They have different audiences, purposes, and processing rules. An RS must never accept an ID token as a bearer access token merely because the token has a valid signature, contains `sub`, or happens to carry a `scope`-like claim.

### Checking Token Type per Profile

If the AS and RS agree to use the JWT Access Token Profile under RFC 9068, the RS must enforce that full profile, including verifying the JOSE header `typ` is `at+jwt` alongside required profile claims. Do not enforce `typ=at+jwt` on all JWT access tokens if the system does not use the RFC 9068 profile; instead, maintain an explicit token contract and corresponding type-discrimination rules.

For tokens with a different `typ` or header profile, the RS must verify the exact agreed value. If the token type is missing or mismatched under a profile that requires it, reject the token. Never infer token type merely from string shape or the presence of `sub` in the payload.

| Token Type | Purpose | Primary Consumer | Does RS Accept as Access Token? |
|---|---|---|---|
| OIDC ID token | Authentication evidence for a client. | OIDC client. | No. |
| OAuth access token | Access resources per audience and permissions. | Resource server. | Yes, if all contract checks pass. |
| Client assertion JWT | Client authentication at the token endpoint. | Authorization server. | No. |
| OIDC logout token | Logout event notification via back-channel logout. | OIDC relying party. | No. |

## 5. Checking Expiration and Token Status

A valid signature does not make a token valid forever. The RS must validate time claims per profile:

- `exp`: expiration timestamp. Reject the token once current time exceeds `exp`, optionally applying a small, explicitly configured clock skew.
- `nbf`: if present, the token must not be used prior to this timestamp.
- `iat`: issuance timestamp. Verify the value is plausible, not in the future beyond clock skew, and within the system's maximum token age limits.

Never rely on client-supplied timestamps or browser clocks. Server clocks must be synchronized. Clock skew exists only to absorb minor drift between systems; never set large values that keep expired tokens accepted for extended periods.

### Expiration and Revocation Are Distinct States

A locally verified JWT can still pass signature checks until `exp` even if the AS has revoked the grant, unless the RS has a supplementary status mechanism. If the contract requires early revocation detection, the RS can use introspection, a denylist keyed by token identifier, revocation events, or centralized policy state.

With opaque tokens, the RS typically uses introspection per RFC 7662 and requires `active=true`. When the introspection endpoint fails or times out, the RS must not assume the token is active. Whether to fail closed or use a short cache must be driven by risk; for sensitive operations, if verification cannot be completed, do not grant access.

Token status caches must use TTLs not exceeding token lifetime and balanced against revocation requirements. Caching `active=true` for too long widens the window during which the RS continues accepting a token after its grant was revoked.

## 6. Checking Scope, Principal, and Business Permissions

Once the token has the right issuer, audience, type, and lifetime, the RS evaluates permissions. These steps remain independent:

1. Determine whether the token represents a user or workload/client per grant and contract.
2. Read scope/permissions from the verified token or trusted introspection response.
3. Match scopes strictly against endpoint and method requirements.
4. Check permissions on the specific resource: tenant, ownership, record status, user relationships, and business conditions.

Example access token:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": ["orders-api"],
  "exp": 1796400000,
  "scope": "orders.read"
}
```

This token may allow calling the read-orders API under audience `orders-api`, yet must not allow modifying or canceling orders if those operations require other scopes. Even with `orders.read`, a user may read only orders belonging to their permitted tenant or data scope.

Parse scopes into distinct tokens per OAuth conventions; never use substring checks such as `scope.contains("read")`. Substring checks can confuse `orders.read.all` with `orders.read` or match similarly named scopes. Scopes are case-sensitive strings; perform exact matching per the contract.

Never assume `sub` is always an end user. With client credentials, a token can represent a client/workload. `client_id`, `sub`, `act`, or custom claims are meaningful only when explicitly defined by the profile and AS. Never infer administrative privileges from email, username, or unverified group names outside the contract.

## 7. Sender Constraints and Replay Protection

Bearer tokens can be used by anyone holding the token. If a token is stolen, an attacker can replay it from another device until it expires or is revoked. For high-risk systems, consider sender-constrained tokens.

### DPoP

DPoP binds a token to a client's public key. Requests include a proof JWT signed with the corresponding private key. The RS must verify the proof signature, HTTP method, target URI, timestamp, `jti`, nonce if required by profile, and the binding between the proof key and token (e.g., `cnf.jkt`). Seeing a `DPoP` header is not enough; the proof must be validated and replay-protected.

### Mutual TLS

With certificate-bound access tokens, the token may carry a client certificate thumbprint in `cnf.x5t#S256`. The RS verifies that the TLS connection's certificate matches the thumbprint in the token. If TLS terminates at a reverse proxy, ensure the proxy verifies the certificate and the backend trusts forwarded information only from the trusted proxy; external clients must never be able to spoof certificate-forwarding headers.

Sender constraints do not replace issuer, audience, expiration, scope, or business authorization. If an attacker steals both the token and the corresponding private key/certificate, the binding can no longer protect as intended.

## 8. Cases Where the Signature Is Valid Yet the Token Must Be Rejected

| Situation | Why Is the Signature Still Valid? | Condition Causing RS Rejection |
|---|---|---|
| Token issued by another issuer | That issuer's key can verify the signature. | `iss` does not match the trusted issuer. |
| Token intended for another API | The AS validly signed a token for a different resource. | `aud` does not include the current API. |
| ID token sent to an API | The ID token was properly signed by the OP. | Token type/profile and audience are not an access token for the RS. |
| Expired token | A signature does not invalidate itself as time passes. | `exp` has passed. |
| Not-yet-valid token | Valid signature, but `nbf` is in the future. | Current time has not reached `nbf`. |
| Token missing scope | The AS properly signed a token with fewer privileges. | Scope does not satisfy the endpoint/action. |
| Grant was revoked | A JWT can still pass local signature checks until `exp`. | Introspection/denylist/policy state reports inactive. |
| Token replayed from another sender | Signature remains intact because the token is unmodified. | DPoP/mTLS binding mismatches or proof is replayed. |
| User lacks permission on the record | Token may be valid and carry a read scope. | Tenant/ownership/resource policy denies access. |

These scenarios demonstrate that the RS must evaluate usage context, not merely the cryptographic integrity of the token.

## 9. Ordered Token Validation Flow

A general validation workflow can be represented as follows:

```text
handle_api_request(request):
    token = extract_expected_credential(request)
    if token is missing:
        reject_401()

    profile = configured_token_profile_for_this_api()
    header = parse_header_as_untrusted_data(token)

    require header.alg in profile.allowed_algorithms
    key = select_key_from_trusted_issuer_jwks(header.kid, profile.issuer)
    claims = verify_signature_with_trusted_library(token, key, profile)

    require claims.iss == profile.expected_issuer
    require profile.resource_audience in claims.aud
    require token_type_matches_profile(header, claims, profile)
    require claims.exp is valid
    require claims.nbf is valid when present
    require claims.iat is plausible

    if profile.requires_online_status:
        require token_is_active_or_not_revoked(token, claims)

    verify_sender_constraint_if_required(request, token, claims)
    principal = build_principal_from_verified_claims(claims, profile)
    require requested_scope_is_present_exactly(principal, request)
    require business_policy_allows(principal, request.resource, request.action)

    allow_request()
```

This is conceptual pseudocode; specific libraries and profiles govern implementation details. Never write custom parsers or signature algorithms. In practice, middleware or gateways can perform shared token verification, yet the service must still verify resource-level permissions and never trust principal headers sent directly by external clients.

### Error Responses

| Rejection Reason | Common HTTP Status | Meaning |
|---|---|---|
| Missing token, bad signature, wrong issuer/audience/type, expired, or inactive | `401 Unauthorized` | Credential is not accepted for the request. |
| Valid token but missing scope or business permissions | `403 Forbidden` | Request is authenticated but not permitted to execute. |
| Cannot verify token status under a fail-closed policy | Potentially `503 Service Unavailable` | Verification service unavailable; do not assume the token is valid. |

Do not return tokens, secrets, sensitive claims, or internal details in error bodies. Logs should record only safe reason codes and request IDs—never raw bearer tokens or proof JWTs.

## 10. Implementation Checklist

Before deploying a resource server to production, verify:

1. Signature verification is only one step; the RS also checks issuer, audience, token type/profile, lifetime, scope, and policies.
2. Issuer and JWKS are configured from trusted sources; keys are never fetched from URLs provided in unverified token headers.
3. Algorithms are allowlisted; key types are compatible; `none`, disallowed algorithms, and mismatched keys are rejected.
4. `iss` matches strictly and `aud` targets the current resource server.
5. ID tokens, client assertions, logout tokens, and other JWTs are never accepted as access tokens.
6. If using RFC 9068, the RS enforces the complete profile, including `typ=at+jwt` and mandatory claims; otherwise, use the agreed profile.
7. `exp`, `nbf`, and `iat` are verified with small clock skew and synchronized server clocks.
8. Scopes are parsed and matched strictly; business authorization checks tenant, ownership, and specific resources.
9. An appropriate revocation strategy is in place: introspection, denylist, events, or short access token lifetimes; caches use proper TTLs.
10. If tokens are bound via DPoP/mTLS, proofs/certificates are verified without downgrading to bearer tokens.
11. When tokens cannot be verified per policy, the RS does not fail open and responds appropriately with 401/403/503.
12. Tests cover validly signed tokens with wrong issuer, wrong audience, wrong type, expiration, missing scope, revocation, replay, and missing resource permissions.

A resource server must never accept a token merely because its signature is valid. A signature confirms integrity under a key; the token contract governs issuer, resource, token type, lifetime, and permitted privileges. Even after checking those conditions, the RS still must apply authorization policies per action. This prevents valid tokens from being used out of context or beyond their granted authority.
