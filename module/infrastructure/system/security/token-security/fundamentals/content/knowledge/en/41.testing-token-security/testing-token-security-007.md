# Testing Wrong Token Type

An API can receive a token that is cryptographically valid yet intended for a completely different purpose. Examples include an ID token validly signed by the Identity Provider, a still-active refresh token, or an access token meant for another API. If the Resource Server only checks the signature or merely verifies that a JWT decodes, the system can mistake one token type for another and grant improper access.

This lesson belongs to the **Testing token security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The goal is to design and execute tests proving each endpoint accepts only the exact token type defined by the OAuth 2.0/OIDC contract: access tokens for Resource Servers, refresh tokens for the Token Endpoint during a refresh grant, and ID tokens for OIDC clients verifying login outcomes.

## 1. What Is the Wrong Token Type Vulnerability?

**Wrong token type** occurs when a component receives a token valid in one context and accepts it in a different context. This is a form of token confusion or token substitution. The risk increases when the same issuer emits multiple JWT types sharing signing keys, claim structures, or verification libraries.

Consider a system with three endpoints:

| Endpoint | Valid Credential | Wrong Credentials to Reject |
| --- | --- | --- |
| `GET /api/orders` | Access token issued for `orders-api` | ID token, refresh token, access token for another API |
| `POST /oauth/token` with `grant_type=refresh_token` | Valid refresh token bound to the right client/grant | ID token, access token, revoked or replayed refresh token |
| OIDC client callback | Valid ID token for the right `client_id`, issuer, and flow | Access token or refresh token submitted instead of an ID token |

A JWT having three parts and decoding into JSON does not make it an access token. A valid signature only proves the token was signed by the corresponding key and has not been altered since signing. It does not by itself prove the token was issued for the current endpoint.

## 2. Distinguish Token Types Before Writing Tests

### 2.1. Access Token

An access token is the credential a client sends to a Resource Server to access resources. It may be a JWT or an opaque token. The API must verify the token against the issuer's and API's own contract, including issuer, audience/resource, lifetime, active state, token type, and required scopes/permissions.

Example JWT access token following the RFC 9068 profile:

~~~json
{
  "typ": "at+jwt",
  "alg": "RS256",
  "kid": "test-key-1"
}
~~~

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-123",
  "aud": ["orders-api"],
  "client_id": "web-client",
  "iat": 1795400000,
  "exp": 1795400900,
  "jti": "access-001",
  "scope": "orders:read"
}
~~~

This is an illustrative payload for a test environment; timestamps must be replaced to match the test clock. When applying RFC 9068, JWT access tokens must be signed and the Resource Server must verify that the `typ` header is `at+jwt` or `application/at+jwt`. The `application/` prefix is recommended to be omitted. The profile also mandates checking other claims and properties; do not rely solely on `typ`.

### 2.2. ID Token

ID tokens belong to OpenID Connect. They communicate authentication results to an OIDC client (Relying Party), with `aud` identifying the client or clients permitted to receive the token. The client uses the ID token to verify issuer, subject, audience, timestamps, and flow bindings such as `nonce` when required.

Example:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-123",
  "aud": "web-client",
  "iat": 1795400000,
  "exp": 1795400900,
  "nonce": "login-nonce-abc"
}
~~~

An ID token may have a valid signature and the exact same `sub` as an access token. However, `aud=web-client` is not `aud=orders-api`. Sending an ID token to the API must be rejected, even when the API and OIDC client trust the same issuer or share verification keys.

### 2.3. Refresh Token

A refresh token is sent to the Authorization Server at the Token Endpoint to obtain new access tokens under the granted authorization and policy. Clients must never send refresh tokens as Bearer credentials to a Resource Server.

Refresh tokens are commonly opaque strings, though representation depends on the system. Thus, you cannot determine token type simply by counting dots or looking at whether a string resembles a JWT. The Authorization Server must manage state, client binding, rotation, and revocation by design.

### 2.4. Opaque Access Token

Opaque access tokens do not allow the Resource Server to decode a payload locally. The Resource Server can verify them via token introspection over a protected channel. The response usually includes `active`, `aud`, `scope`, `iss`, or related metadata depending on the issuer and configuration.

Do not interpret `active=true` as meaning the token fits every API. An active token may still be intended for another resource or another purpose. Validate audience, scope, client/resource context, and metadata distinguishing access tokens per the Authorization Server's contract. `token_type_hint` in an introspection request is only a processing hint, not proof confirming the token type.

## 3. Token Type Verification Contract

Before writing tests, determine the system's exact rules. No single custom claim is used uniformly by every OAuth/OIDC provider.

| Attribute | Verification Meaning | Testing Notes |
| --- | --- | --- |
| `typ` in JWT header | Declares JWT media/profile type | Meaningful only when required by profile; under RFC 9068, verify `at+jwt` or `application/at+jwt` |
| `iss` | Issuer that minted the token | Must belong to a configured trusted issuer |
| `aud` | Resource or client intended to receive the token | Access token must target the current API; ID token targets the OIDC client |
| `exp`, `nbf`, `iat` | Validity window and issuance timestamp | Check against configured clock and clock skew |
| `scope` | Granted access permissions | Never use the mere presence of `scope` to infer a token is an access token |
| `token_use` or `token_type` | Provider-specific claim distinguishing token class | Use only if explicitly specified by the issuer; typically vendor-specific, not a universal standard |
| `client_id`, `sub`, `jti` | Client, subject, and token identifier per profile | Check per contract; does not replace issuer/audience/type validation |

If the Authorization Server implements JWT access tokens per RFC 9068, the Resource Server must verify `typ` and that profile's requirements. If the issuer uses a custom profile, the Resource Server must verify the exact header/claim set defined by that issuer. Never assume on your own that every access token carries `token_use=access`.

RFC 8725 recommends explicit typing for new JWTs and requires different JWT types from the same issuer to have mutually exclusive validation rules. Multiple signals may be combined: `typ`, required claim sets, distinct `aud` values, separate issuers, or separate keys. A single signal should not be treated as the entire policy.

## 4. Designing the Test Matrix

For Resource Server `orders-api`, prepare at least the following cases:

| Code | Token Sent to API | Condition | Expected Result |
| --- | --- | --- | --- |
| WT-01 | Valid access token | Correct issuer, type, audience, timestamps, and scope | Passes authentication; endpoint returns result per permissions |
| WT-02 | Valid ID token | Valid signature, but `aud=web-client` or violates access token profile | `401 invalid_token` |
| WT-03 | Active refresh token | Token issued for refreshing at the Token Endpoint | `401 invalid_token` |
| WT-04 | Access token for `billing-api` | Wrong audience | `401 invalid_token` |
| WT-05 | JWT with wrong or missing `typ` | API enforces RFC 9068 | `401 invalid_token` |
| WT-06 | JWT with `token_use=id` | Issuer specifies this claim for ID tokens | `401 invalid_token` |
| WT-07 | Wrong-issuer token | Issuer not in trusted configuration | `401 invalid_token` |
| WT-08 | Expired or not-yet-valid token (`nbf`) | Outside validity window | `401 invalid_token` |
| WT-09 | Invalid signature or disallowed algorithm | Fails verification policy | `401 invalid_token` |
| WT-10 | Valid opaque access token | Introspection active, valid audience, sufficient scope | Passes authentication; endpoint returns result per permissions |
| WT-11 | Active opaque token with wrong audience or purpose | Metadata unsuitable for this API | `401 invalid_token` |
| WT-12 | Access token of right type lacking scope | Valid identity/token, insufficient permissions | `403 insufficient_scope` |

At the Token Endpoint, add separate tests for the refresh grant:

| Code | Request | Expected Result |
| --- | --- | --- |
| RT-01 | `grant_type=refresh_token` with valid, client-matching, unrevoked refresh token | Mints a new access token per policy |
| RT-02 | Sending an access token in `refresh_token` parameter | Reject grant, typically `invalid_grant` |
| RT-03 | Sending an ID token in `refresh_token` parameter | Reject grant, typically `invalid_grant` |
| RT-04 | Expired, revoked, or wrong-client refresh token | Reject grant |
| RT-05 | Reusing an old refresh token after rotation | Detect replay and apply revocation/token-family policy |

Exact error codes at the Token Endpoint must follow the Authorization Server's OAuth contract. Do not mechanically apply Resource Server error codes to the Token Endpoint.

## 5. Testing JWT Type Validation in Spring Security

Suppose an API uses Spring Security OAuth 2.0 Resource Server and the issuer issues JWT access tokens per RFC 9068. Beyond verifying issuer and timestamps, the Resource Server must verify audience and JWT type. The validator below illustrates checking the `typ` header:

~~~java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class AccessTokenTypeValidator
        implements OAuth2TokenValidator<Jwt> {

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        Object typ = jwt.getHeaders().get("typ");

        boolean isAccessToken =
                "at+jwt".equals(typ)
                || "application/at+jwt".equals(typ);

        if (isAccessToken) {
            return OAuth2TokenValidatorResult.success();
        }

        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                        "invalid_token",
                        "JWT is not an access token for this profile",
                        null
                )
        );
    }
}
~~~

Compose the token-type validator with issuer, timestamp, and audience validators:

~~~java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://identity.example.test/";
    NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
        if (jwt.getAudience().contains("orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Wrong audience", null)
        );
    };

    OAuth2TokenValidator<Jwt> requiredClaimsValidator = jwt -> {
        boolean complete = jwt.getSubject() != null
                && !jwt.getSubject().isBlank()
                && jwt.getClaimAsString("client_id") != null
                && !jwt.getClaimAsString("client_id").isBlank()
                && jwt.getIssuedAt() != null
                && jwt.getId() != null
                && !jwt.getId().isBlank();
        if (complete) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
                new OAuth2Error("invalid_token", "Missing required access token claim", null)
        );
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    JwtValidators.createDefaultWithIssuer(issuer),
                    audienceValidator,
                    requiredClaimsValidator,
                    new AccessTokenTypeValidator()
            )
    );
    return decoder;
}
~~~

This example targets an RFC 9068-compliant issuer. In addition to issuer, timestamps, audience, and `typ`, the example checks the presence of required claims `sub`, `client_id`, `iat`, and `jti`; an actual validator should cover the full issuer profile and policy. Import the corresponding Spring Security classes and configure accepted signing algorithms per system policy. If the issuer does not implement RFC 9068, replace the validator with the token-type rules in the real contract; do not arbitrarily turn on `at+jwt` checks for every JWT.

The validator must run inside the Resource Server's real verification flow. Merely decoding a JWT with a library or checking `typ` before verifying the signature is not enough.

## 6. Writing Integration Tests Through the HTTP Filter Chain

A common testing mistake is using a helper that builds a `JwtAuthenticationToken` directly and assuming signature and token-type verification have been tested. For instance, `SecurityMockMvcRequestPostProcessors.jwt()` is great for testing authorization/controllers with a pre-built principal, yet it bypasses real JWT decoding and verification. Therefore, include integration tests sending bearer tokens signed with test keys through the real filter chain.

Example test structure:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class WrongTokenTypeIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void acceptsAccessTokenForOrdersApi() throws Exception {
        String token = signedTestJwt(
                "at+jwt",
                "orders-api",
                "access"
        );

        mockMvc.perform(get("/api/orders")
                        .header(
                                HttpHeaders.AUTHORIZATION,
                                "Bearer " + token
                        ))
                .andExpect(status().isOk());
    }

    @Test
    void rejectsIdTokenEvenWhenSignatureIsValid() throws Exception {
        String token = signedTestJwt(
                "JWT",
                "web-client",
                "id"
        );

        mockMvc.perform(get("/api/orders")
                        .header(
                                HttpHeaders.AUTHORIZATION,
                                "Bearer " + token
                        ))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void rejectsAccessTokenForAnotherAudience() throws Exception {
        String token = signedTestJwt(
                "at+jwt",
                "billing-api",
                "access"
        );

        mockMvc.perform(get("/api/orders")
                        .header(
                                HttpHeaders.AUTHORIZATION,
                                "Bearer " + token
                        ))
                .andExpect(status().isUnauthorized());
    }
}
~~~

`signedTestJwt` is a test fixture helper you implement using a test-only private key, producing matching claims and headers for each scenario. In this example, the fixture must produce a JWT validly signed against the public key trusted by the test decoder. For the ID token, use the same test key to prove that **even with a valid signature, the token is still the wrong type**. Never use production private keys or real user tokens in tests.

If using `token_use` in test fixtures, keep it consistent with the configured validator. The RFC 9068 validator in the previous section distinguishes tokens via `typ`; a `token_use` claim in the fixture only matters if the application has a dedicated validator for it. Do not let test fixtures and validators describe two different contracts.

Separate tests into three layers:

1. **Validator unit tests:** test every header/claim combination, including valid, wrong, and missing `typ`, valid/wrong audience, and invalid issuer.
2. **Resource Server integration tests:** send signed JWTs through the HTTP filter chain and inspect decoder, validator, and real responses.
3. **Authorization tests:** once the token is authenticated, verify scopes/roles and endpoint permissions. Principal-building helpers are fine here when token verification is not the test target.

## 7. Testing Opaque Tokens and Introspection

For opaque access tokens, the Resource Server calls the introspection endpoint using its own client credentials. Tests must stub introspection responses and verify the API accepts only tokens with matching state, audience, and permissions.

| Introspection Response | Result at `orders-api` |
| --- | --- |
| `active=false` | Reject |
| `active=true`, `aud=orders-api`, sufficient scope | Pass authentication and proceed to authorization |
| `active=true`, `aud=billing-api` | Reject |
| `active=true` but missing metadata required by contract | Reject safely |
| `active=true` but issuer identifies the token as a refresh token | Reject |
| Introspection endpoint timeout or auth failure | Never treat errors as valid tokens; apply fail-closed verification policy |

If the Authorization Server returns an additional field identifying token class, the Resource Server must verify that field per contract. `active` only indicates active status as defined by the Authorization Server; it does not replace verifying whether the token is meant for the called resource. Protect introspection connections with TLS and never log raw tokens.

A mock introspection server should cover valid responses, inactive responses, missing fields, wrong audiences, HTTP errors, and timeouts. Never stub only `active=true` across all tests, as that leaves rejection paths untested.

## 8. Checking Responses and Separating Auth Errors from Permission Errors

For Bearer tokens sent to a Resource Server:

- Missing credentials: typically returns `401 Unauthorized` with an appropriate Bearer challenge.
- Expired, revoked, bad-signature, wrong-type, or wrong-audience token: returns `401 Unauthorized` with `invalid_token` per RFC 6750.
- Right-type, valid access token lacking required scope: returns `403 Forbidden` with `insufficient_scope`.

Example response for an invalid token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
~~~

Example response for insufficient permission:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
~~~

Never include raw tokens, signatures, keys, sensitive claims, or internal validator details in client responses. Internal logs may capture normalized reason codes, request/correlation IDs, and endpoints; tokens and sensitive data must be masked.

## 9. Common Testing and Implementation Mistakes

### Checking Only the Signature

ID tokens and access tokens may be signed by the same issuer. If an API only verifies signatures, an ID token risks being accepted. Tests must submit a validly signed ID token to prove the validator checks both token type and audience.

### Checking Only Whether Payload Has `scope`

The presence of `scope` is not independent proof that a token is an access token. Validate token profile, issuer, audience, and other constraints. Scope checking is an authorization step performed after the token passes authentication.

### Checking `typ` While Skipping the Signature

The JWT header can be read prior to verification, yet an attacker can forge `typ=at+jwt`. Only use header values after the entire JWT is verified with a trusted key and algorithm; the type validator is part of the verification pipeline.

### Accepting Any Audience from the Same Issuer

One issuer can mint tokens for many APIs and clients. If `orders-api` accepts a token intended for `billing-api`, the system suffers from token redirect/substitution. Wrong-audience tests must run against the same decoder configuration as production.

### Confusing `token_type` in OAuth Responses with JWT Type

`token_type=Bearer` in a token response describes how the client presents the access token in the Authorization header. It does not replace the JWT `typ` header, nor does it prove a given JWT string is an access token.

### Trusting `token_type_hint` in Introspection

This is merely a hint to the Authorization Server about the type of token being introspected. The server may ignore the hint or locate the token differently. The Resource Server must still verify the actual response and audience/context.

### Using Test Helpers That Bypass Verification

If every test builds a pre-authenticated principal, decoder misconfigurations can go undetected. Maintain at least one integration test suite sending signed tokens through the filter chain and one contract-level introspection test suite.

## 10. Checklist Before Finalizing the Test Suite

- [ ] Listed endpoints and the exact token type each endpoint accepts.
- [ ] Tested a valid access token intended for the target API.
- [ ] Tested a validly signed ID token whose purpose/audience does not target the API.
- [ ] Tested a refresh token submitted to the Resource Server.
- [ ] Tested an access token submitted to the refresh grant at the Token Endpoint.
- [ ] Tested wrong/missing `typ` when implementing RFC 9068.
- [ ] Tested wrong issuer, audience, timestamps, signature, and algorithms.
- [ ] Tested opaque tokens with active, audience, scope, and invalid states.
- [ ] Tested a right-type token lacking scope to distinguish `403` from `401`.
- [ ] Integration tests run through the application's real decoder/introspection and security filter chain.
- [ ] Tests use keys and token fixtures dedicated to the test environment.
- [ ] Logs and responses do not leak bearer tokens or authentication credentials.

## 11. Synthesis Scenario

`orders-api` and OIDC client `web-client` both trust issuer `https://identity.example.test/`. A user logs in successfully. The client receives a validly signed ID token with `aud=web-client`, `sub=user-123`, along with an access token with `typ=at+jwt` and `aud=orders-api`. Because both share the same issuer and subject, a developer sends the ID token to `GET /api/orders` and sees signature verification succeed.

**Correct result:** the API must reject the ID token with `401 invalid_token` because it does not match the access-token profile and its audience does not target `orders-api`. When sending the valid access token, the API proceeds to check scope `orders:read` and resource permissions. If the access token is valid yet lacks scope, the API returns `403 insufficient_scope`. The refresh token may only be sent to the Token Endpoint to obtain new access tokens; it must never substitute for an access token when calling the API.

Write tests so that these three outcomes are verified across the real pipeline. A test proving only "the JWT has a valid signature" does not prove the system checks "the right token type for the right endpoint".

## 12. Reference Standards

- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): defines the JWT access token profile, `typ` header, and Resource Server validation requirements.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): explicit typing, audience validation, and mutually exclusive validation rules against JWT confusion.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): sending Bearer access tokens and `invalid_token`/`insufficient_scope` responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): verifying opaque token status and metadata.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): structure and validation of ID tokens at OIDC clients.
