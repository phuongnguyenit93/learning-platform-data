# Valid-Signature Token with Wrong Audience or Wrong Type

A JSON Web Token (JWT) with a valid signature only proves that the token was signed with the corresponding key and its contents have not been altered since signing. It **does not prove the token is permitted for the current API**. The resource server must still check the issuer, audience, token type, expiration, scopes, and profile constraints before processing the request.

Two critical testing failure modes are:

- **Wrong audience:** a token was issued for a different API/client but is sent to the current resource server. The signature is still valid, yet the token is not intended for this resource.
- **Wrong token type:** a token with a valid signature is used for the wrong purpose—for example, an ID token sent to an API as an access token, or an access token used where an ID token is required.

If a system validates only the signature and accepts the token, an attacker can reuse a token that is valid in one context to access an API in another, causing token substitution or confused-deputy behavior. Tests must intentionally generate tokens with a valid signature but the wrong audience or token profile, then prove the resource server rejects them.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson focuses on testing resource servers and OIDC clients: distinguishing token authenticity from token applicability, verifying audience and token type against the contract, and building controlled negative test cases. The content applies generally to OAuth 2.0/OIDC and does not depend on Java, Spring, or Spring Security.

## A Valid Signature Does Not Mean a Token Is Valid Everywhere

A JWT can be signed with JWS. The resource server verifies the signature using a trusted public key corresponding to the issuer. If the signature is valid, the server knows the payload was not modified after signing and was signed by the party holding the corresponding private key. However, the token must also fit the usage context.

For example, suppose an authorization server issues three tokens:

| Token | Issuer | Audience | Purpose |
| --- | --- | --- | --- |
| Access token A | https://id.example.com/ | https://api.orders.example.com | Call Orders API |
| Access token B | https://id.example.com/ | https://api.billing.example.com | Call Billing API |
| ID token | https://id.example.com/ | web-portal | Client verifies user authentication result |

All three tokens may be signed by the same issuer key. All three signatures are valid. Yet the Orders API should accept only access tokens issued for the Orders API under a supported profile. It must reject tokens intended for the Billing API and ID tokens intended for web-portal.

~~~mermaid
flowchart TD
    T[Received token] --> S{Valid signature per trusted issuer?}
    S -- No --> X[Reject]
    S -- Yes --> I{Correct issuer?}
    I -- No --> X
    I -- Yes --> A{Audience for current API?}
    A -- No --> X
    A -- Yes --> K{Correct token type/profile?}
    K -- No --> X
    K -- Yes --> E{Unexpired and valid claims?}
    E -- No --> X
    E -- Yes --> P{Scopes and policy allow?}
    P -- No --> F[401 or 403 per error]
    P -- Yes --> OK[Accept request]
~~~

The steps above are a general validation model. Exact order and details must follow the token profile in use. The key point is never to stop after verifying the signature.

## What Is Audience?

The `aud` claim identifies the intended recipient of the token. For an access token, the audience is typically the resource server or resource identifier for which the token was granted. The resource server must check that the token carries an audience matching that API itself.

Example:

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "scope": "orders.read",
  "exp": 1796385180
}
~~~

This token is intended for the Orders API. The Billing API must not accept it simply because the token shares the same issuer and has a valid signature. If the Billing API accepts tokens based solely on issuer/signature, an Orders token can be used across resources.

### Single Audience or Multiple Audiences?

Per JWT, `aud` may be a string or an array of strings. Accepting multiple audiences depends on the resource server's profile and policy. Do not automatically accept every token whose audience contains a similar value or shared prefix.

For example:

~~~json
"aud": "https://api.orders.example.com"
~~~

and:

~~~json
"aud": [
  "https://api.orders.example.com",
  "https://api.billing.example.com"
]
~~~

The resource server must have an explicit policy on whether multi-audience tokens are accepted. If the system requires tokens scoped to a single API, tests must reject arrays containing disallowed extra audiences. If the profile permits multiple resource recipients, tests must verify the exact set of accepted audiences and prevent expansion beyond policy.

Never use substring checks such as `aud contains "orders"` or hostname prefix comparisons. Audience must be matched against exact configured identifiers.

### Audience Is Not Always Client ID Across All Token Types

In an OIDC ID token, `aud` typically contains the relying party's client ID. In an OAuth access token, `aud` targets the resource server. The same claim name `aud` carries different semantics depending on the token type/profile.

Therefore, do not use a web app's client ID to validate an access token for an API if the API has its own resource identifier. Conversely, an OIDC client must check that an ID token's audience contains its own client ID.

## Distinguishing Access Tokens and ID Tokens

Access tokens and ID tokens can both be JWTs from the same issuer and key set, yet they serve different recipients and purposes.

| Characteristic | Access token | ID token |
| --- | --- | --- |
| Protocol / purpose | OAuth 2.0 authorization credential | OIDC authentication assertion |
| Primary recipient | Resource server/API | OIDC client/relying party |
| Audience | Resource server or resource identifier | Client ID of the OIDC client |
| Used to | Access APIs within the granted scope | Verify authentication result and subject info |
| Scope/permission | May carry scopes/permissions for APIs | Does not substitute for API access permissions |
| Primary verifier | Resource server per access-token profile | OIDC client per OIDC Core |
| Where sent | Authorization header or API-supported mechanism | Token response to OIDC client; never sent as bearer token to call APIs |

A common mistake is a client receiving an ID token after login and sending it to an API because "it is also a validly signed JWT." The API must reject it because ID tokens are not issued for APIs. Likewise, an OIDC client must not treat an access token as an ID token merely because the access token contains a `sub` claim.

### Example of an ID Token Sent to an API by Mistake

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "web-portal",
  "nonce": "n-abc123",
  "exp": 1796385180
}
~~~

The token signature may be completely valid. Yet the Orders API expects audience `https://api.orders.example.com`, not `web-portal`, and expects the access token profile. The API must reject it.

### Example of an Access Token Used as an ID Token

An access token may contain:

~~~json
{
  "iss": "https://id.example.com/",
  "sub": "user-42",
  "aud": "https://api.orders.example.com",
  "scope": "orders.read",
  "exp": 1796385180
}
~~~

An OIDC client must not use this token in place of an ID token to create a login session. The audience is the Orders API, not the `web-portal` client ID; the token also fails ID token claim and validation requirements, such as `nonce` when sent in the authentication request.

## Token Type and Profile Validation

Not all JWTs share the same semantics. The resource server must know the token profile issued by the authorization server and validate against that profile.

For JWT access tokens per RFC 9068, the access token uses the `typ` header `at+jwt` and includes profile-mandated claims. The resource server must enforce the profile's validation rules, including issuer, audience, signature, timestamps, and related claims.

Illustrative JOSE header example:

~~~json
{
  "alg": "RS256",
  "kid": "key-2026-01",
  "typ": "at+jwt"
}
~~~

Do not assume every provider issues RFC 9068 JWT access tokens. Some providers use opaque access tokens; legacy or custom profiles use a different `typ`. Therefore:

- Determine the token profile from the issuer/resource server contract and trusted provider metadata/documentation.
- If implementing RFC 9068, check `typ` and the corresponding profile rules.
- Do not rely on `typ` alone to determine all semantics if the provider does not commit to the profile.
- Do not accept an ID token at an API merely because the header has `typ: JWT`.
- Do not accept an arbitrary JWT as an access token merely because its signature verifies under an issuer key.

`typ` is a content-type hint per JOSE/profile, but validation must combine audience, issuer, claim set, and endpoint context. An explicit contract between issuer, client, and resource server is essential.

## Why Test Token Substitution?

Token substitution occurs when a token valid in one context is used in another context. It can be an ID token sent to an API, an access token for API A sent to API B, or a token from one client/flow substituted for another client/flow.

Common scenarios:

- A user logs in via OIDC, the browser receives an ID token, and the application mistakenly sends that token to an API.
- An Orders API access token is stolen from logs/cache and replayed against the Billing API.
- A token has a valid signature but was issued by another issuer in a staging environment.
- A JWT has an audience array containing a resource not permitted by the current API.
- An API accepts a token solely because `sub` and `iss` match, ignoring `aud`.
- A client uses an access token as proof of login without verifying an ID token.

Negative tests must preserve a valid signature in wrong-audience/wrong-type cases. If a test uses an invalidly signed token, it only proves signature validation works—it does not prove audience/type validation works.

## Designing Test Fixtures with Valid Signatures

To test properly, the test environment needs a mock issuer or signing fixture with its own private key. The test resource server is configured to trust the corresponding public key. Tests generate multiple tokens, all validly signed with the trusted key, but each differing in audience, type, or claim profile.

Fixture examples:

| Fixture | Signature | Issuer | Audience | Type / profile | Outcome at Orders API |
| --- | --- | --- | --- | --- | --- |
| orders-access-valid | Valid | Test issuer | Orders API | Access token profile | Accept if scope/policy valid |
| billing-access-valid | Valid | Test issuer | Billing API | Access token profile | Reject audience |
| id-token-valid | Valid | Test issuer | web-portal | OIDC ID token | Reject audience and token type |
| wrong-issuer-valid-signature | Valid under Issuer B's key separately trusted in fixture | Issuer B | Orders API | Access token profile | Reject issuer |
| orders-access-wrong-type | Valid | Test issuer | Orders API | JWT profile not accepted by API | Reject token type/profile |
| orders-access-expired | Valid | Test issuer | Orders API | Access token profile | Reject expired |
| orders-access-no-scope | Valid | Test issuer | Orders API | Access token profile | Token validation passes; authorization denies |

For wrong-audience tests, change only the `aud` claim and re-sign with the test key. That keeps the signature valid and isolates audience validation. For wrong-type tests, create a token with claims/headers matching a different type or an unsupported profile while still signing with the trusted key.

Do not edit the payload after signing to create a wrong-audience fixture; doing so invalidates the signature and stops the test from exercising the intended check. Create a new token and re-sign it with the test key.

### Never Use Production Private Keys in Tests

Private keys used to generate test tokens must be isolated from production. Generate an ephemeral key pair in the test suite or use a test-only fixture key. Configure the test public key explicitly on the test verifier.

Never load keys from a URL supplied inside a token. Never use production JWKS solely to generate test tokens. If a test needs to simulate key rotation, create a separate test key set and control the JWKS fixture.

## Audience Test Matrix

The following tests focus on tokens with valid signatures but unsuitable audiences.

| ID | Token fixture | Target API | Invalid condition | Expected result |
| --- | --- | --- | --- | --- |
| AUD-01 | Access token audience Orders | Orders API | None | Accept if other checks pass |
| AUD-02 | Access token audience Billing | Orders API | Different audience | Reject invalid_token |
| AUD-03 | Access token audience Orders | Billing API | Different audience | Reject invalid_token |
| AUD-04 | ID token audience web-portal | Orders API | Client audience instead of API | Reject invalid_token |
| AUD-05 | Access token with aud array disallowed by policy | Orders API | Extra/invalid audience | Reject |
| AUD-06 | Access token without aud | Orders API | Missing required audience | Reject |
| AUD-07 | Access token audience is close prefix | Orders API | Identifier does not match exactly | Reject |
| AUD-08 | Access token audience is staging URL | Production Orders API | Different environment/resource | Reject |
| AUD-09 | Access token audience Orders, valid signature, missing scope | Orders API | Insufficient authorization | Token validation passes; request denied by scope/policy |
| AUD-10 | Access token audience Orders but issuer untrusted by API | Orders API | Issuer mismatch | Reject issuer |

Tests AUD-02 through AUD-08 must use validly signed tokens to prove the API does more than check signatures. AUD-09 helps distinguish authentication/token validation from authorization: a matching audience does not imply sufficient scope.

## Token Type Test Matrix

| ID | Token sent | Recipient | Discrepancy | Expected result |
| --- | --- | --- | --- | --- |
| TYP-01 | Valid JWT access token profile | Orders API | None | Proceed to scope/policy checks |
| TYP-02 | Valid OIDC ID token | Orders API | Wrong type used | Reject |
| TYP-03 | Valid access token | OIDC client at ID-token validation | Not an ID token | Reject |
| TYP-04 | JWT with typ mismatched from API-required profile | Orders API | Type/profile mismatch | Reject |
| TYP-05 | JWT header typ=JWT with audience set to client ID | Orders API | Not an API token | Reject |
| TYP-06 | Valid opaque access token | API using introspection | None if provider supports opaque profile | Accept when introspection and policy pass |
| TYP-07 | ID token from another issuer whose signature is trusted by test harness | OIDC client | Wrong issuer for transaction | Reject |
| TYP-08 | Token with sub claim but missing required profile claims | Corresponding resource/client | Incomplete profile | Reject |

Tests must specify the exact token profile being implemented. Do not impose `typ=at+jwt` on providers that do not declare RFC 9068; instead verify against the actual contract and ensure ID tokens cannot be mistaken for access tokens.

## Checking Audience Per Resource Server

Each API should have its own expected audience rather than sharing one global audience across the entire system if APIs have independent permission boundaries.

Configuration example:

~~~text
Orders API:
  trusted_issuer = https://id.example.com/
  expected_audience = https://api.orders.example.com
  accepted_token_profile = jwt-access-token

Billing API:
  trusted_issuer = https://id.example.com/
  expected_audience = https://api.billing.example.com
  accepted_token_profile = jwt-access-token

Files API:
  trusted_issuer = https://id.example.com/
  expected_audience = https://api.files.example.com
  accepted_token_profile = opaque-or-jwt-access-token
~~~

If a gateway receives tokens for multiple APIs, the gateway must know each route's target resource and verify the corresponding audience. Do not validate once at the gateway and let backends blindly trust every request if backends can be reached directly or via another network path.

A token with a valid audience for the Orders API must not automatically be accepted at the Billing route simply because both routes pass through the same gateway.

## Opaque Access Tokens and Introspection

Not every access token is a JWT. Opaque tokens are typically strings without claims decodable by the client or resource server. The resource server calls an introspection endpoint or a status mechanism published by the authorization server to determine whether the token is active and obtain metadata such as audience, scope, subject, client, and expiration.

For opaque tokens, equivalent tests must verify:

- The introspection response confirms the token is active.
- Audience/resource matches the current API per the provider contract.
- Token type/usage matches the resource server.
- Scopes are sufficient for the action.
- Issuer and authorization server are trusted sources.
- Inactive tokens, wrong-resource tokens, or insufficient-permission tokens are rejected.

Do not apply JWT `typ` header rules to opaque tokens. Validate according to the introspection contract and token profile.

## Distinguishing 401 and 403 in Test Results

When testing wrong-audience or wrong-type tokens, the resource server typically treats the credential as invalid for the API and returns 401 Unauthorized with an appropriate `WWW-Authenticate` challenge, often carrying `error="invalid_token"` per bearer token usage. When a token is valid but lacks sufficient scopes/permissions, the API typically returns 403 Forbidden with `insufficient_scope` or an equivalent authorization error.

| Case | Failure layer | Typical HTTP response |
| --- | --- | --- |
| Invalid signature | Token authentication | 401 |
| Wrong issuer | Token authentication | 401 |
| Wrong audience | Token authentication | 401 |
| ID token sent to API | Token/profile validation | 401 |
| Expired token | Token authentication | 401 |
| Valid token, missing scope | Authorization | 403 |
| Valid token, subject lacks object permission | Business authorization | 403 or 404 per anti-enumeration policy |

Exact error codes depend on the API contract, yet tests must distinguish invalid credentials from insufficient permissions. Never expose internal details such as expected audience, signing keys, or sensitive claims in public responses.

## Access Token Validation Pseudocode

The following pseudocode illustrates profile-based validation. It is not a specific library API:

~~~text
function authorize_api_request(raw_token, api_policy):
    token = parse_token_strictly(raw_token)

    require(token.signature_valid(
        trusted_keys_for(api_policy.issuer)
    ))

    require(token.issuer == api_policy.issuer)

    require(token.audience_matches_exactly(
        api_policy.expected_audience
    ))

    require(token.matches_access_token_profile(
        api_policy.accepted_token_profile
    ))

    require(not token.expired())
    require(token.not_before_is_valid())

    require(token.has_required_scope_for_request())

    require(subject_and_tenant_policy_allows(token, request))

    return ACCEPT
~~~

Some profiles require additional checks on `iat`, `jti`, `client_id`, `cnf`, `azp`, or other claims. Validate claims per the chosen profile and system policy; neither skip mandatory claims nor infer custom claims arbitrarily.

For OIDC ID tokens, use a dedicated validator per OIDC Core. The validator must verify issuer, client audience, signature, expiration, nonce when applicable, and other ID token rules. Never use a single generic "JWT valid" function as the acceptance gate for both API access tokens and OIDC login.

## Negative Test Example: Valid Signature, Wrong Audience

Test pseudocode:

~~~text
test "valid signature but wrong audience is rejected":
    token = sign_with_trusted_test_key({
        iss: "https://id.example.com/",
        sub: "user-42",
        aud: "https://api.billing.example.com",
        scope: "payment.read",
        exp: future_time()
    })

    response = call_orders_api(
        authorization = "Bearer " + token
    )

    assert response.status == 401
    assert response.error == "invalid_token"
    assert request_was_not_processed()
~~~

The test fixture signs the token with the test private key matching the public key trusted by the Orders API. Therefore, if the request is rejected, the cause is not an invalid signature. Assertions must confirm the request was blocked before the business handler executed.

## Negative Test Example: ID Token Sent to API

~~~text
test "OIDC ID token is not accepted as API access token":
    id_token = sign_with_trusted_test_key({
        iss: "https://id.example.com/",
        sub: "user-42",
        aud: "web-portal",
        nonce: "login-transaction-nonce",
        exp: future_time()
    })

    response = call_orders_api(
        authorization = "Bearer " + id_token
    )

    assert response.status == 401
    assert response.error == "invalid_token"
    assert orders_database_was_not_changed()
~~~

In this test, the ID token has a valid signature and trusted issuer, yet its audience is the OIDC client. The Orders API must not interpret `sub` or `nonce` as permission to call the API.

## Test Example: Access Token Misused at OIDC Client

~~~text
test "access token cannot replace ID token":
    access_token = sign_with_trusted_test_key({
        iss: "https://id.example.com/",
        sub: "user-42",
        aud: "https://api.orders.example.com",
        scope: "orders.read",
        exp: future_time()
    })

    result = oidc_client.validate_id_token(access_token)

    assert result == REJECTED
    assert no_login_session_created()
~~~

The OIDC client must use the ID token received from the OIDC token response and verify it against client ID, nonce, and issuer. An access token does not replace an authentication assertion even if it carries a `sub` claim.

## Tests Must Not Accidentally Test the Wrong Condition

A "wrong audience" test has no value if the token also has a bad signature or wrong issuer, because the resource server may reject it at an earlier step without ever reaching audience validation.

To isolate each control:

- For audience tests, keep signature, issuer, timestamps, and token profile valid; alter only the audience.
- For token type tests, keep signature and issuer valid; create a mismatched token profile with otherwise plausible values.
- For issuer tests, keep a valid signature from a key trusted by the test harness for that key's issuer, while making the issuer claim differ from the API's configured issuer.
- For scope tests, keep signature, issuer, audience, type, and expiration valid; omit only the required scope.
- For expiration tests, keep all other claims valid and set only `exp` in the past.
- For key rotation tests, use valid keys from the issuer's JWKS and verify per-issuer cache/refresh behavior.

Each test should assert the HTTP outcome, error category, business side effects, and audit events. Checking only the status code can be insufficient if middleware allowed the request into the business handler before returning an error.

## Request-Path Integration Test Suite

Unit-level validator tests can verify individual claims, but integration tests are needed to ensure every route actually invokes the right validator.

Reference plan:

1. Configure the test issuer and test JWKS.
2. Configure Orders API with expected audience Orders.
3. Configure Billing API with expected audience Billing.
4. Issue validly signed fixture tokens for each audience and type.
5. Send tokens through the gateway, middleware, and router matching the production path.
6. Confirm wrong-audience/wrong-type tokens are rejected before reaching business handlers.
7. Send a token with the right audience but missing scope to confirm 403/authorization failure.
8. Send a valid token with sufficient scope to confirm the request succeeds.
9. Verify logs contain no raw tokens and include correlation IDs.
10. Re-run during JWKS key rotation and cache refresh.

~~~mermaid
flowchart TD
    A[Test runner] --> B[Signing fixture with test key]
    B --> C[Resource server with trusted JWKS]
    C --> D{Signature / issuer}
    D -- Fail --> X[401 invalid_token]
    D -- Pass --> E{Audience and token profile}
    E -- Fail --> X
    E -- Pass --> F{Expiry and required claims}
    F -- Fail --> X
    F -- Pass --> G{Scope / object policy}
    G -- Fail --> Y[403 authorization denied]
    G -- Pass --> H[Business handler]
    H --> I[Assert side effects and audit]
~~~

## Contract Tests Across Multiple Resource Servers

If an authorization server issues tokens for multiple APIs, contract tests are needed between the issuer and each resource server. The contract must specify:

- Issuer identifier and verification rules.
- Token format: JWT or opaque.
- JWT access-token profile if applicable.
- Exact audience/resource identifiers.
- Scope names and semantics.
- Lifetimes, clock skew, and required claims.
- Key rotation and unknown `kid` handling.
- Sender constraints such as mTLS/DPoP if used.
- Error responses for wrong audience, type, issuer, or scope.
- Revocation/introspection mechanisms if needed.

Never use a single "universal" test token across all APIs if production policy requires distinct audiences. Each API should have fixtures dedicated to its own audience alongside validly signed negative fixtures for other audiences.

## Common Testing Mistakes

- **Using an invalidly signed token to test audience.** Re-sign fixtures with the test key so the signature stays valid.
- **Checking only issuer and signature.** Add expected audience per resource server.
- **Accepting ID tokens at APIs.** Use a dedicated access-token validator/profile for APIs.
- **Using access tokens as ID tokens.** OIDC clients need an ID-token validator per OIDC Core.
- **Validating audience by substring.** Match exact identifiers per policy.
- **Ignoring audience arrays.** Define explicitly whether multi-audience is allowed and test extra entries.
- **Sharing one validator across all JWT types.** Distinguish token profiles and intended usage.
- **Forcing `typ=at+jwt` on providers that do not support RFC 9068.** Test against the agreed profile; do not infer from a single header alone.
- **Testing only unit validators.** Add integration tests through gateways, middleware, and real routes.
- **Failing to assert side effects.** Ensure business handlers/databases do not execute rejected requests.
- **Confusing 401 and 403.** Wrong audience/type credentials are typically 401; valid tokens lacking permissions are typically 403.
- **Logging tokens for debugging.** Use fixture IDs, correlation IDs, and redacted claims.

## Testing Checklist

| Group | Question to Confirm |
| --- | --- |
| Fixtures | Do wrong-audience/wrong-type tokens carry valid signatures from a trusted test key? |
| Signature | Do tests keep signatures valid to isolate audience/type checks? |
| Issuer | Does the API check the exact issuer and use the issuer's corresponding key set? |
| Audience | Does each resource server have its own expected audience and match it exactly? |
| Multi-audience | Does policy explicitly define whether audience arrays are accepted? |
| Token type | Does the API accept only its configured access-token profile? |
| ID token | Does the API reject ID tokens; does the OIDC client have its own validator? |
| Expiration | Are `exp`, `nbf`, and clock skew tested? |
| Scope | Do tests distinguish invalid tokens from valid tokens missing scopes? |
| Side effects | Are rejected requests blocked before business handlers/databases? |
| Integration | Do tests traverse gateways, middleware, and real routes? |
| Opaque tokens | Are introspection responses checked for active status, audience/resource, and scope? |
| Key rotation | Are JWKS refreshes and unknown `kid` handling isolated per issuer? |
| Logging | Are logs free of raw tokens, authorization headers, and secrets? |
| Contract | Do the issuer and resource servers agree on token profile, audience, and error semantics? |

A token with a valid signature can still carry the wrong audience or wrong type. Resource servers must confirm the token was issued for that specific API and conforms to its access-token profile; OIDC clients must verify ID tokens against client ID and OIDC Core. Valuable tests must use out-of-context tokens that still have valid signatures while confirming requests are blocked prior to business side effects. Only then does a test suite prove the system distinguishes **token authenticity** from **token applicability** rather than merely proving digital signatures work.
