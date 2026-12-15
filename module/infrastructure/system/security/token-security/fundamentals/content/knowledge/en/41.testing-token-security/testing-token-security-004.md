# Testing Audience Mismatch

## Objectives

An access token with a valid signature can still be misused at the wrong service if the resource server does not validate audience. This lesson guides you through building tests to prove an API only accepts tokens issued specifically for that API.

After this lesson, you will be able to:

- Explain why checking signature and issuer is insufficient without checking `aud`.
- Build test cases for valid, wrong, missing, multi-valued, and malformed audiences.
- Distinguish audience errors from signature, issuer, expiration, token type, and scope errors.
- Test both JWT access tokens and opaque access tokens via introspection.
- Verify tokens with the wrong audience are rejected before controllers, services, or databases perform work.
- Verify the actual audience configuration of each resource server in deployed environments.

## 1. Why Test Audience Mismatch?

The `aud` (audience) claim identifies the recipients that the token was issued for. Under OAuth 2.0, a resource server must verify that an access token sent to it was intended for that resource according to the token issuance contract.

Consider a system with two APIs:

| Resource Server | Accepted Audience |
| --- | --- |
| `orders-api` | `orders-api` |
| `billing-api` | `billing-api` |

The authorization server issues two access tokens under the same issuer:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "billing-api",
  "scope": "billing:read",
  "exp": 1893459600
}
~~~

This token may be validly signed, unexpired, and issued by a trusted issuer. However, when sent to `orders-api`, it must be rejected because `billing-api` is not an audience accepted by this API.

If `orders-api` checks only signature and `iss`, a token meant for another service can be misused here. This is a form of **token substitution** and can lead to a **confused deputy**: the API uses its own authority to process a token never meant for it.

Audience testing must therefore prove two things simultaneously:

1. A token that is cryptographically valid and from a trusted issuer is still rejected when its audience is wrong.
2. Rejection happens before the API performs business actions or accesses data.

### Signature, Issuer, Audience, and Scope Answer Different Questions

| Check | Question | On Failure |
| --- | --- | --- |
| Signature | Was the token signed with a trusted key of the issuer? | Invalid token |
| `iss` | Did the token come from the expected issuer? | Invalid token |
| `aud` | Was the token issued for the current resource server? | Invalid token at this API |
| `exp` / `nbf` | Is the token within its validity time window? | Invalid token |
| Token type/profile | Is this a token type accepted by the API? | Invalid token |
| `scope` / role | Does the principal have permission for this operation? | Authenticated, but insufficient permissions |

Do not use scope tests as a substitute for audience tests. A token carrying `orders:read` whose audience is `billing-api` must still be rejected at `orders-api`.

## 2. Define the Audience Contract Before Writing Tests

Tests are meaningful only when the expected audience comes from the resource server's configuration contract. For example:

~~~text
RESOURCE_SERVER = orders-api
TRUSTED_ISSUER = https://identity.example.test
ACCEPTED_AUDIENCES = ["orders-api"]
REQUIRED_TOKEN_PROFILE = OAuth 2.0 access token
~~~

Principles to lock down:

- **Expected audience belongs to server configuration.** Never take the expected value from an `X-Audience` header, query parameter, arbitrary hostname, or request-supplied claim.
- **Exact matching.** Never use substring, prefix, case-insensitive comparison, or ad-hoc URI normalization unless specified by the contract.
- **Handle both standard JWT forms:** `aud` can be a single string or an array of strings. When an API accepts multiple audiences, match against the set of values.
- **Do not assume every audience is a tenant.** Audience typically identifies the resource server; tenant is a separate policy decision.
- **Specify multi-audience policy clearly.** Under JWT semantics, a token can have multiple recipients. If an API accepts tokens when `aud` contains `orders-api`, one matching element in the array suffices. Only reject arrays with additional audiences if the system explicitly requires a single exclusive audience.
- **Distinguish APIs from OAuth clients.** `client_id` or `azp` does not automatically replace the resource server's `aud`.

In the OAuth 2.0 JWT Access Token Profile (RFC 9068), the `aud` claim is required. For other profiles or providers, check mandatory presence and format against the specific token contract. The resource server must still enforce an explicit audience policy.

## 3. Audience Test Matrix

Assume the API under test is `orders-api`. Negative tests should use a token with a valid signature, valid issuer, valid lifetime, and valid token profile; **change only the audience** to isolate the cause of failure.

| ID | `aud` Value in Token | Result at orders-api | Purpose |
| --- | --- | --- | --- |
| A01 | `"orders-api"` | Passes audience check | Valid string form |
| A02 | `["orders-api"]` | Passes audience check | Single-element array |
| A03 | `["profile-api", "orders-api"]` | Accept if policy allows multiple audiences | API present in array |
| A04 | `"billing-api"` | 401 | Audience belongs to another API |
| A05 | `["billing-api", "profile-api"]` | 401 | Array does not contain current API |
| A06 | Missing `aud` | 401 if audience is required | Missing claim |
| A07 | `[]` or empty value | 401 | No valid recipient |
| A08 | `"Orders-API"` | 401 if contract is case-sensitive | Character casing mismatch |
| A09 | `"orders-api.example"` | 401 | Similar string that does not match |
| A10 | `"api"` when expected is `"orders-api"` | 401 | Substring matching must not pass |
| A11 | `"https://api.example.test/orders"` | Matches exact configured identifier | Do not strip slashes or alter URL |
| A12 | `["orders-api", "billing-api"]` | Follows declared multi-audience policy | Verify explicit behavior, avoid accidental changes |
| A13 | Audience is a web app's client ID | 401 at API if not an API audience | Prevent confusing ID tokens/client tokens |
| A14 | Valid audience, expired token | 401 | Test expiration independently |
| A15 | Valid audience, invalid signature | 401 | Test signature independently |

For A03 and A12, do not write expectations based on element order. Semantically, `aud` is a set of recipients; the API must look up an accepted audience per policy rather than only reading the first element.

### Separating Audience Tests from Other Authentication Errors

For test A04 to genuinely prove the audience validator works:

- Use an issuer on the allowlist.
- Sign the token with the private key corresponding to the public key trusted by the test resource server.
- Set `iat`, `nbf` (if used), and `exp` validly relative to the test clock.
- Use the token type/profile required by the API.
- Grant sufficient scope to rule out unrelated authorization errors.
- Change only `aud` from `orders-api` to `billing-api`.

If a token simultaneously has a bad signature and a wrong audience, the test only proves the token was rejected; it does not prove the audience check ran.

## 4. Unit Testing the Audience Validator

At the unit layer, test claim matching logic without network calls or generating real keys. The example below uses Spring Security Resource Server. The validator runs after the decoder has verified the JWT; it is solely responsible for checking audience.

### Validator

~~~java
import java.util.List;

import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

final class AudienceValidator implements OAuth2TokenValidator<Jwt> {

    private final String expectedAudience;

    AudienceValidator(String expectedAudience) {
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Expected audience is required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        List<String> audiences = jwt.getAudience();

        if (audiences != null && audiences.contains(expectedAudience)) {
            return OAuth2TokenValidatorResult.success();
        }

        OAuth2Error error = new OAuth2Error(
            OAuth2ErrorCodes.INVALID_TOKEN,
            "Required audience is missing",
            null
        );
        return OAuth2TokenValidatorResult.failure(error);
    }
}
~~~

This validator uses exact string matching via `contains`. It does not verify signatures here because that is `JwtDecoder`'s responsibility. It does not include token values in error messages.

### Unit Tests

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

class AudienceValidatorTest {

    private final AudienceValidator validator =
        new AudienceValidator("orders-api");

    private Jwt tokenWithAudience(List<String> audiences) {
        Instant now = Instant.parse("2026-01-01T00:00:00Z");

        return Jwt.withTokenValue("test-token")
            .header("alg", "RS256")
            .issuer("https://identity.example.test")
            .subject("user-42")
            .audience(audiences)
            .issuedAt(now.minusSeconds(30))
            .expiresAt(now.plusSeconds(300))
            .claim("scope", "orders:read")
            .build();
    }

    @Test
    void acceptsExpectedAudience() {
        var result = validator.validate(
            tokenWithAudience(List.of("orders-api"))
        );

        assertThat(result.hasErrors()).isFalse();
    }

    @Test
    void acceptsExpectedAudienceInArray() {
        var result = validator.validate(
            tokenWithAudience(List.of("profile-api", "orders-api"))
        );

        assertThat(result.hasErrors()).isFalse();
    }

    @Test
    void rejectsDifferentAudience() {
        var result = validator.validate(
            tokenWithAudience(List.of("billing-api"))
        );

        assertThat(result.hasErrors()).isTrue();
    }

    @Test
    void rejectsAudienceWithSimilarButDifferentText() {
        var result = validator.validate(
            tokenWithAudience(List.of("orders-api.example"))
        );

        assertThat(result.hasErrors()).isTrue();
    }

    @Test
    void rejectsEmptyAudience() {
        var result = validator.validate(tokenWithAudience(List.of()));

        assertThat(result.hasErrors()).isTrue();
    }
}
~~~

These tests exercise the validator against a pre-constructed `Jwt` object. They do **not** prove signature, issuer, timestamp, or decoder configuration works. Those require separate integration tests.

### Composing the Validator with the Decoder

Example Spring Security configuration:

~~~java
@Bean
JwtDecoder jwtDecoder() {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withJwkSetUri(jwkSetUri).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(trustedIssuer);

    OAuth2TokenValidator<Jwt> audience =
        new AudienceValidator("orders-api");

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerAndTime,
            audience
        )
    );

    return decoder;
}
~~~

Real configuration must obtain `trustedIssuer`, JWKS URI, and audience from managed configuration. Never read these values from the request or token. If the system already has custom validators for the access token profile, keep them in the validator chain and ensure the audience validator is also invoked.

## 5. Integration Tests: Proving the Resource Server Rejects Wrong Audience

Unit tests alone do not prove the running API actually invokes the audience validator. Integration tests must go through the real authentication flow:

~~~mermaid
flowchart TD
    A["Test creates signed access token"] --> B["Send Bearer request to API"]
    B --> C["JwtDecoder verifies signature and issuer"]
    C --> D["Check timestamps and token profile"]
    D --> E["Audience validator"]
    E --> F{"aud contains orders-api?"}
    F -- "No" --> G["401 invalid_token"]
    F -- "Yes" --> H["Create Authentication"]
    H --> I["Check scope/role"]
    I --> J["Controller and service"]
~~~

Tests should use an authentication configuration as close to production as possible:

1. Generate a dedicated test key pair; sign JWTs with the private key and provide the public key via a test JWKS endpoint or test decoder configuration.
2. Keep issuer, lifetime, token type, and signature identical between the two tokens.
3. Create a first token with `aud=orders-api` and a second token with `aud=billing-api`.
4. Send both tokens to the same `orders-api` endpoint.
5. Verify the matching-audience token passes authentication; the wrong-audience token receives 401.
6. Verify the controller/service does not execute on the wrong-audience token.

Example endpoint test (JWT creation is abstracted into a fixture):

~~~java
@Test
void rejectsTokenIssuedForBillingApi() throws Exception {
    String token = tokenFixture.validAccessToken()
        .withAudience("billing-api")
        .signWithTrustedTestKey();

    mockMvc.perform(get("/api/orders")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isUnauthorized());

    verify(orderService, never()).listOrders(any());
}

@Test
void acceptsTokenIssuedForOrdersApi() throws Exception {
    String token = tokenFixture.validAccessToken()
        .withAudience("orders-api")
        .withScope("orders:read")
        .signWithTrustedTestKey();

    mockMvc.perform(get("/api/orders")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isOk());

    verify(orderService).listOrders(any());
}
~~~

The `tokenFixture` methods here are hypothetical test suite helpers; implement them using your JWT library and test keys. Do not put production private keys or real access tokens in test fixtures.

### Checking Responses and Side Effects

For invalid bearer tokens, the API usually returns 401 and may emit `WWW-Authenticate: Bearer error="invalid_token"` per RFC 6750. Do not rely on detailed library-generated error messages; the response body should avoid exposing issuer, key ID, or token details.

Beyond status codes, check:

- The controller is not invoked.
- Business services are not invoked.
- No records are created, updated, or deleted.
- No business events or messages are published.
- Raw tokens are not logged.
- No cache entries or sessions are created under the identity of the rejected token.

An API that returns 401 after already writing data is still a security bug. Tests must therefore observe side effects rather than only comparing HTTP status codes.

## 6. Distinguishing 401 Audience Mismatch from 403 Insufficient Permission

The following scenarios must have distinct expectations:

| Token | Audience | Scope | Result |
| --- | --- | --- | --- |
| Token A | `billing-api` | `orders:read` | 401: token not intended for orders-api |
| Token B | `orders-api` | `orders:read` | May allow reading |
| Token C | `orders-api` | Only `orders:read`, calling write operation | 403: missing write permission |
| Token D | `orders-api` | Sufficient scope, but expired | 401: token lifetime expired |

Authorization tests only make sense after the token has passed authentication. Do not turn wrong audience into 403 just to hide information; follow the API's bearer token contract. A 404 response can be used for certain resources to avoid disclosing existence, but that is a post-authentication resource access policy.

## 7. Testing Audience for Opaque Access Tokens

Opaque tokens lack a JWT payload for the resource server to read directly. The API typically calls the authorization server's configured introspection endpoint and receives JSON describing the token.

Example introspection response:

~~~json
{
  "active": true,
  "iss": "https://identity.example.test",
  "aud": ["billing-api"],
  "sub": "user-42",
  "scope": "orders:read"
}
~~~

Even though `active=true` and scope appears adequate, this token must still be rejected at `orders-api` because its audience does not match. `active` only indicates the token is active according to the authorization server; it does not prove the token is meant for the current API.

Opaque token testing requires stubbing the introspection server and covering:

| Introspection Response | Expected Result |
| --- | --- |
| `active=true`, `aud` contains `orders-api` | Passes audience check; proceed to scope check |
| `active=true`, `aud=["billing-api"]` | 401 |
| `active=false` | 401 |
| `active=true` but missing `aud` when policy requires it | 401 |
| `active=true`, valid audience, missing scope | 403 |
| Introspection timeout or server error | Fail closed per policy; do not accept token when verification fails |

RFC 7662 defines the `aud` field as optional in introspection responses. Therefore, the resource server must have an explicit agreement with the authorization server on how audience is provided. If the response lacks the required field, do not infer audience from `client_id` or scope.

Tests must ensure the API calls only the configured introspection endpoint, authenticates connections as required, and never sends tokens to request-specified URLs. If introspection fails, never fall back to skipping audience validation.

## 8. Testing ID Token and Access Token Confusion

OIDC ID tokens confirm login information for a client; access tokens grant access to a resource server. Both can be JWTs containing `iss`, `sub`, and `aud`, yet their semantics and intended recipients differ.

Construct a valid ID token containing:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-42",
  "aud": "web-client",
  "exp": 1893459600
}
~~~

When this token is sent to `orders-api`, the API must reject it because the audience is the client application and the token does not match the access token profile required by the resource server. Checking only signature and issuer is insufficient to tell them apart.

Recommended tests:

- Valid ID token for the web client sent to the API → 401.
- Valid access token for `orders-api` → passes authentication.
- Valid access token for `billing-api` → 401 at `orders-api`.
- Token with header/claim type not matching configured profile → 401.
- Token with matching `azp` or `client_id` claim but wrong `aud` → still 401.

Do not infer token type solely from an optional claim if the profile does not specify that claim. Perform checks according to the access token profile agreed upon by the authorization server and resource server.

## 9. Audience in Multi-API and Multi-Tenant Systems

In architectures with a gateway and multiple microservices, each resource server must enforce its own audience. For example:

~~~text
Browser → API Gateway → Orders API → Inventory API
             gateway-api   orders-api   inventory-api
~~~

A token with audience `gateway-api` is not automatically suitable for `orders-api` or `inventory-api`. If downstream services need user identity, the system should use a delegation/token-exchange mechanism or tokens issued for the target resource server per the chosen OAuth architecture. Do not forward a bearer token to every service simply because the gateway authenticated it successfully.

For multi-tenancy, test additional issuer/audience pairs:

| Authenticated Issuer | Audience | Tenant Policy | Result |
| --- | --- | --- | --- |
| Issuer Acme | `orders-api` | Maps Acme + orders-api | Accept if permissions are valid |
| Issuer Acme | `billing-api` | Calling orders-api | 401 |
| Issuer Beta | `orders-api` | Maps Beta + orders-api | Continue checking tenant and permissions |
| Issuer Acme | `orders-api-beta` | No valid pairing | 401 |
| Shared issuer | `orders-api` | No claim/relationship distinguishing tenant | Must not pick a tenant automatically |

Audience tests and tenant tests must stay layered while working together in the integration suite. Audience confirms the resource server is permitted to accept the token; tenant policy determines the data partition and subject's rights. Never use a passing audience check to skip tenant membership or resource authorization.

## 10. Configuration and Operational Testing

Many audience bugs stem from environment configuration:

- Production configures `orders-api` while staging accidentally uses `billing-api`.
- Gateway forwards a token to a service different from its original audience.
- Authorization server changes audience when updating client/resource registrations.
- A service accepts an overly broad default audience like `api`.
- An empty audience environment variable causes the validator to be skipped or fall back unsafely.

Add these checks to pipelines and deployments:

1. **Fail fast on missing config:** Application startup must fail if the expected audience is empty, missing, or invalid.
2. **Per-environment config verification:** Confirm each deployment configures the audience matching its corresponding resource server.
3. **Contract tests with the issuer:** Use test tokens issued under integration configuration to verify actual `aud` values.
4. **Re-test after IdP changes:** Whenever changing clients, resource indicators, API identifiers, or scopes, re-run the audience matrix.
5. **JWKS rotation checks:** Verify tokens signed with new keys still pass signature and audience checks; wrong-audience tokens are still rejected. Never relax audience checks to work around key issues.
6. **Cache checks:** If caching introspection or authentication results, ensure cache keys and TTLs prevent valid results for one API from being reused for another API.
7. **Log/metric checks:** Record rejection reasons like `invalid_audience` with service name and correlation ID; never log raw tokens or sensitive claims.

You do not need to log the token's full audience value if doing so leaks internal information. You can log the expected resource identifier and a normalized error code.

## 11. Test Suite Completion Checklist

- [ ] Expected audience is fixed from resource server configuration.
- [ ] Tests cover valid audience in both string and array forms.
- [ ] Tests cover wrong, missing, empty, and similar-looking audiences.
- [ ] Tests cover multiple audiences according to declared policy.
- [ ] Negative tests use valid signature, issuer, timestamps, and token profile, varying only audience.
- [ ] Integration tests run through the real decoder/validator.
- [ ] Tests cover tokens meant for other APIs and ID tokens sent to the API.
- [ ] Tests cover opaque tokens via introspection if supported by the system.
- [ ] Wrong-audience tokens receive proper rejection responses and produce no side effects.
- [ ] Tokens with valid audience but insufficient scope are classified as authorization errors.
- [ ] Each microservice validates its own audience.
- [ ] Missing or invalid audience config fails deployments/tests clearly.
- [ ] Logs contain no verbatim bearer tokens or refresh tokens.

## Key Takeaways

- A valid signature and trusted issuer **do not replace** audience validation.
- Audience mismatch is a token error at the current resource server; it typically returns 401 with bearer error `invalid_token`.
- Unit tests verify validator logic; integration tests prove the decoder and endpoints actually enforce the validator.
- Wrong-audience tokens must be blocked before controllers, services, databases, and side effects.
- For opaque tokens, validate audience from the introspection response per configured contract; `active=true` is not enough.
- Every API and tenant policy needs explicit audience binding to prevent token substitution and unintended resource access.

### Reference Standards

- **RFC 7519 — JSON Web Token:** defines the `aud` claim and audience representation forms.
- **RFC 8725 — JSON Web Token Best Current Practices:** measures to prevent token, issuer, and audience confusion.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** how resource servers respond to bearer token errors, including `invalid_token`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection responses and the `aud` field.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token profile and audience requirements.
- **OpenID Connect Core:** role of ID tokens and client audience.
