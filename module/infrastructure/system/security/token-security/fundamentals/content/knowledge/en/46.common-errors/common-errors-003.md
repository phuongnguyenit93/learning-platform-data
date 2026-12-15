# Ignoring Issuer or Audience

> **Chapter:** Common Errors  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Trust models and secure token lifecycles; distinguishing JWTs, opaque tokens, access tokens, refresh tokens, and OAuth 2.0/OIDC; validating claims, scopes, audiences, storage, revocation, and preventing token theft or replay.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of **issuer (`iss`)** and **audience (`aud`)** in identifying the issuing origin and intended recipient of a token.
2. Analyze the risks when an API checks only the signature or expiration while ignoring issuer/audience.
3. Distinguish an access token's audience from an OIDC ID token's audience and a client ID.
4. Implement issuer/audience validation for JWTs and opaque tokens based on trusted configuration.
5. Design a trust allowlist when a resource server accepts tokens from multiple Authorization Servers.
6. Test tokens with wrong issuer, wrong audience, multiple audiences, token exchange, key rotation, and misconfigurations in API gateways/Spring Security.

## 1. Why Must Issuer or Audience Never Be Ignored?

In OAuth 2.0/OIDC, a token is proof issued within a **trust boundary** and for a **specific usage context**. Two crucial claims help a resource server define that boundary:

- **Issuer (`iss`):** who issued the token.
- **Audience (`aud`):** which resource server or recipient the token is intended for.

An API can successfully verify a JWT signature yet still mistakenly accept a token issued by another issuer or a token originally intended for a different API. When issuer or audience is ignored, a valid signature is no longer sufficient to prove that the token fits the API handling the request.

Example:

- The Orders API trusts tokens issued by the enterprise Authorization Server and only accepts tokens with audience `orders-api`.
- The Inventory API is also on the same internal network, but has its own audience `inventory-api`.
- A valid token intended for the Inventory API is sent to the Orders API.
- If the Orders API only checks the signature and `exp`, it may accept a token that was never issued for it.

~~~mermaid
flowchart TD
    T["JWT with valid signature"] --> I{"Is issuer in trust allowlist?"}
    I -->|No| D1["Reject"]
    I -->|Yes| A{"Does audience contain current API?"}
    A -->|No| D2["Reject"]
    A -->|Yes| X["Check exp, nbf, scope,<br/>token profile, and authorization"]
    X -->|Valid| P["Allow to proceed"]
    X -->|Invalid| D3["Reject"]
~~~

**A valid signature only proves the token was signed with a corresponding key.** The resource server must still verify the issuer and audience to confirm that the key belongs to the right trusted source and the token was issued for the right API.

## 2. Issuer (`iss`) Identifies the Trusted Source

The issuer is the identifier of the party that issued the token, usually an Authorization Server or OpenID Provider. Example:

~~~json
{
  "iss": "https://identity.example.com/realms/workforce"
}
~~~

The resource server needs to know exactly which issuers are allowed to issue tokens for it. Issuer configuration is typically tied to discovery metadata or Authorization Server configuration, JWKS URI, introspection endpoint, claim mapping rules, and token policies.

### Exact Issuer Comparison

The issuer value is an identifier with exact semantics per the token profile. Do not arbitrarily transform the string before comparing. For example, the following values must be treated as distinct if the issuer configuration does not confirm they are equivalent:

- `https://identity.example.com`
- `https://identity.example.com/`
- `https://identity.example.com/realms/workforce`
- `https://identity.example.com/realms/partners`

Do not strip trailing slashes, change case, strip paths, or normalize URLs arbitrarily. JWT StringOrURI values are compared with case-sensitive semantics; use the exact configured issuer identifier.

### Do Not Trust an Unverified Issuer to Fetch Arbitrary Keys

A dangerous mistake is reading the `iss` claim from an unverified JWT and automatically downloading discovery metadata or JWKS from that URL. An attacker can craft a forged token with `iss` pointing to a server they control, and then supply keys to sign the forged token.

Security rules:

1. Maintain a list of allowed issuers from trusted configuration.
2. Map each configured issuer to its corresponding metadata/JWKS or introspection endpoint.
3. Only use the token's `iss` as a value to match against the selected configured issuer.
4. Do not follow `jku`, `x5u`, or URLs self-declared by the token to fetch keys unless an explicit trust policy exists.
5. If multiple issuers are supported, each issuer must have its own trust configuration and validation policy.

An issuer is not a display name. It is part of the security boundary.

## 3. Audience (`aud`) Identifies Where the Token Is Allowed to Be Accepted

Audience indicates which resource server or recipient the token is intended for. Example access token for the Orders API:

~~~json
{
  "iss": "https://identity.example.com/realms/workforce",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

The Orders API must verify that the audience contains the identifier configured for itself. The Inventory API must not accept this token just because it trusts the same issuer.

### Audience Can Be a String or an Array

According to JWT, `aud` can be a single StringOrURI or an array of StringOrURI values. Example:

~~~json
{
  "aud": "orders-api"
}
~~~

Or:

~~~json
{
  "aud": ["orders-api", "reporting-api"]
}
~~~

The resource server needs to check whether its own identifier is within the allowed audience set. If a token has multiple audiences, acceptance must align with policy and token profile; never infer that every API in the system is allowed to receive that token.

### Audience Is Not Equivalent to `client_id`

- **`client_id`** identifies the OAuth client requesting the token or already authenticated.
- **`aud`** identifies the resource server or recipient the token is directed to.
- **`sub`** identifies the subject the token represents.
- **`azp`** in some OIDC ID tokens represents the authorized party.

For example, a token requested by `orders-service` might have `client_id` equal to `orders-service` while its audience is `inventory-api`. The target API must check its own audience, rather than mechanically comparing `aud` with `client_id`.

## 4. Consequences of Ignoring the Issuer

If an API does not check the issuer, the following situations can occur:

1. **Tokens from outside the trust boundary:** the API accepts tokens issued by an Authorization Server not trusted by the organization.
2. **Issuer confusion:** two systems have similar claim structures but grant permissions under different policies.
3. **Subject collision:** the same `sub` string across two issuers can represent two different identities; omitting `iss` causes the system to confuse two principals.
4. **Key confusion:** the verifier selects the wrong key or an issuer configuration that does not match the token.
5. **Tenant/realm confusion:** a token from another realm or identity tenant is accepted as a token of the current realm.
6. **Federation bypass:** tokens from an unapproved identity provider can enter the API simply because the signature is valid.

### Subject Collision Example

Issuer A and issuer B both issue tokens with `sub=alice`. However, Alice in issuer A is an internal employee, while Alice in issuer B is a partner user. If the system only uses `sub` to look up accounts, the two identities can be conflated.

A subject identifier should generally be interpreted within the context of its issuer. When storing identity links or audit records, use the `(issuer, subject)` pair or a safely mapped internal principal ID.

## 5. Consequences of Ignoring the Audience

If an API does not check the audience, a token intended for one resource can be used at another resource:

- A token intended for the Inventory API is sent to the Orders API.
- A token intended for a staging API is sent to a production API if issuers/keys are shared and the verifier does not distinguish audiences.
- A token with broad scopes on one API is used as a bearer token at an API outside its intended recipients.
- A token issued for a frontend client or OIDC client is mistaken for an access token intended for a backend API.

This enables **cross-service token replay**, confused deputy attacks, and expanded blast radius when a bearer token is stolen.

### Scope Does Not Replace Audience

Scope describes granted permissions, whereas audience specifies where the token is intended to be used. A token with scope `orders.read` still should not be accepted at an API not in its audience, even if the scope name looks relevant.

Similarly, a matching audience does not prove the caller has sufficient permissions. After checking issuer and audience, the API must still check scope, role, subject, actor, tenant, and resource permissions.

~~~mermaid
flowchart LR
    A["Valid issuer"] --> B["Valid audience"]
    B --> C["Token still valid in time"]
    C --> D["Sufficient scope/authority"]
    D --> E["Object-level authorization"]
    E --> F["Execute operation"]
~~~

These steps complement each other. Never skip one step just because another succeeded.

## 6. Distinguishing Access Tokens and OIDC ID Tokens

A common error is sending an **ID token** to an API as if it were an access token.

An ID token is issued by OpenID Connect to an OIDC client to provide login authentication details. The audience of an ID token is typically the `client_id` of the logging-in application. An access token is issued for calling a resource server; its audience should match the target API per the token profile.

Example:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "alice",
  "aud": "web-portal-client",
  "nonce": "login-nonce",
  "exp": 1893456000
}
~~~

If the Orders API receives an ID token with `aud=web-portal-client`, the API must reject it because the token was not issued for `orders-api`. Having a valid signature and a valid `sub` does not turn an ID token into an access token.

### Checking Token Type/Profile

- The API accepts only access tokens conforming to the configured profile.
- Do not accept an ID token just because JWT decoding succeeds.
- If using the JWT access token profile, adhere to that profile, including mandatory claims/headers and validation rules.
- For opaque access tokens, verify via introspection within the resource server context.
- Do not rely solely on the `typ` header if the token profile requires additional checks.

RFC 9068 defines the JWT Profile for OAuth 2.0 Access Tokens. OpenID Connect Core defines ID tokens. The two token types serve different purposes and cannot be substituted arbitrarily.

## 7. Checks Required for a JWT Access Token

A resource server should perform at least the following steps, per token profile and organizational policy:

1. Extract the token from a valid protocol location, typically `Authorization: Bearer`.
2. Determine the issuer from a trusted configuration set; do not load keys from arbitrary sources.
3. Verify the signature using a public key belonging to the selected issuer.
4. Only allow configured signing algorithms.
5. Match `iss` against the expected issuer.
6. Verify `aud` contains the resource identifier of the current API.
7. Check `exp`, `nbf`, and other time requirements.
8. Verify the token matches the access token type/profile.
9. Check scope/authority, tenant, actor, and claims required for authorization.
10. Enforce permissions on the specific resource and record a safe audit event.

### JWT Validation Is Not Just Decoding

A JWT typically has the form `header.payload.signature`. Base64URL-decoding the header/payload only reads the data; it does not verify integrity or origin. Do not use a decode-only library to make authorization decisions.

### Checking Algorithm and Key ID

Do not accept an algorithm chosen by the token if it is not in the allowlist. Algorithm configuration must match the key type and token issuer. Never allow fallback to `none` or weak algorithms just to avoid token validation failures.

`kid` helps select a key from the issuer's trusted JWKS. `kid` does not prove the issuer, does not prove the audience, and does not permit the verifier to fetch keys from arbitrary URLs. If `kid` is not found, JWKS can be refreshed using a safe mechanism, then reject if no matching key exists.

## 8. Multi-Issuer JWTs: Selecting the Right Trust Configuration

A resource server may accept tokens from multiple Authorization Servers—for example, an internal identity provider, a partner identity provider, a dedicated workload authorization server, or separate realms for different user groups.

Do not create a single overly broad validator that accepts every issuer with the same claim set. Each issuer can have a different JWKS URI, key rotation schedule, audience/resource, subject mapping, scope naming, token profile, and revocation process.

### Safe Multi-Issuer Flow

~~~mermaid
flowchart TD
    T["Incoming token"] --> R["Resolve candidate issuer<br/>from configured allowlist"]
    R --> A{"Is issuer registered?"}
    A -->|No| D["Reject"]
    A -->|Yes| K["Load only that issuer's<br/>trusted metadata and keys"]
    K --> V["Verify signature + exact iss"]
    V --> U["Validate audience and token profile"]
    U --> P["Apply issuer-specific<br/>scope and authorization policy"]
~~~

In a multi-issuer implementation, issuer resolution may need to read the `iss` claim before verification to select a candidate configuration. That value must only be used to look up in a **static allowlist or trusted registry**; the verifier must then verify the signature and ensure `iss` matches the selected configuration's issuer exactly. Never use an untrusted `iss` to establish new trust or load metadata from an arbitrary host.

If two issuers both issue `sub=12345`, do not treat them as the same principal unless intentional identity mapping exists. The identifying key can be `issuer + subject` or a verified internal user ID.

## 9. Checking Issuer and Audience With Spring Security Resource Server

When configuring Spring Security with `issuer-uri`, the framework can discover metadata and set up a JWT decoder. However, **do not assume configuring `issuer-uri` automatically checks the API's audience**. The resource server needs to add a validator for the expected audience.

Configuration example:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com/realms/workforce
~~~

This configures a known issuer in advance. In production, the issuer URI must come from managed, trusted configuration, not from query/header parameters or an unverified JWT URL.

### Audience Validator

~~~java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class RequiredAudienceValidator
        implements OAuth2TokenValidator<Jwt> {

    private final String requiredAudience;

    public RequiredAudienceValidator(String requiredAudience) {
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        if (jwt.getAudience().contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }

        OAuth2Error error = new OAuth2Error(
            "invalid_token",
            "Required audience is missing",
            null
        );
        return OAuth2TokenValidatorResult.failure(error);
    }
}
~~~

The validator above checks the exact configured audience. It does not verify the signature or issuer itself; those tasks are handled by the decoder and other validators.

### Combining Issuer, Time, and Audience

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
public class JwtSecurityConfiguration {

    private static final String ISSUER =
        "https://identity.example.com/realms/workforce";
    private static final String AUDIENCE = "orders-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(ISSUER).build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
            JwtValidators.createDefaultWithIssuer(ISSUER);

        OAuth2TokenValidator<Jwt> audience =
            new RequiredAudienceValidator(AUDIENCE);

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuerAndTime,
                audience
            )
        );

        return decoder;
    }
}
~~~

This example uses a fixed configured issuer and combines the default validator with an audience validator. Depending on your Spring Security version, decoder initialization and validators may differ; verify the API for the version in use.

### Points to Verify in Real Configuration

- Exact issuer, including path and trailing slash per registered metadata.
- JWKS URI points to a source belonging to the trusted issuer.
- Audience is the identifier of the current resource server.
- Decoder does not bypass default time validators.
- Algorithms are restricted per policy.
- Resource server does not accept ID tokens.
- Tests confirm tokens with wrong issuer and wrong audience are both rejected.

## 10. Checking Issuer/Audience With Opaque Access Tokens

Opaque tokens cannot be decoded locally to read claims. Resource servers typically use an **introspection endpoint** per RFC 7662 to query the Authorization Server for status and metadata.

An introspection response may contain fields such as:

~~~json
{
  "active": true,
  "iss": "https://identity.example.com/realms/workforce",
  "sub": "alice",
  "client_id": "orders-service",
  "aud": ["orders-api"],
  "scope": "orders.read",
  "exp": 1893456000
}
~~~

The specific claims returned depend on the Authorization Server and deployment profile. The resource server must ensure the introspection endpoint returns enough metadata to verify issuer/audience as required. If the profile does not return issuer or audience, an equivalent constraint must be verified in configuration/resource registration; never guess.

### Introspection Flow

1. The resource server sends the token to the introspection endpoint over TLS.
2. The resource server authenticates with the endpoint using its registered client authentication.
3. The Authorization Server returns metadata.
4. The resource server requires `active=true`.
5. The resource server verifies issuer and audience per contract.
6. The resource server checks scope, subject, client, and authorization policy.
7. The resource server applies caching with an appropriate TTL and handles revocation propagation.

If `active=false`, introspection times out, or required metadata cannot be verified, the API must reject per policy. Never fall back to accepting a token merely because it was previously valid.

### Spring Opaque Tokens

Basic configuration can be declared as:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://identity.example.com/oauth2/introspect
          client-id: orders-api-introspector
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

The client secret must be injected from a secret manager or secure mechanism. Never commit secrets to a repository or write them to logs. If additional issuer/audience checks are needed, wrap `OpaqueTokenIntrospector` to verify attributes returned by the Authorization Server; fail closed if mandatory attributes are missing.

## 11. Audience in Token Exchange and Service-to-Service Calls

In a microservice chain, a token issued for service A is not automatically usable at service B.

~~~mermaid
sequenceDiagram
    participant O as Orders Service
    participant AS as Authorization Server
    participant I as Inventory API

    O->>AS: Token exchange<br/>subject token + audience=inventory-api<br/>scope=inventory.read
    AS->>AS: Validate issuer, subject, actor<br/>and exchange policy
    AS-->>O: New token aud=inventory-api
    O->>I: Request + exchanged access token
    I->>I: Verify iss + aud + exp + scope
    I-->>O: Inventory response
~~~

Orders Service should not forward a token with audience `orders-api` as-is to Inventory API. When user context needs to be preserved, OAuth 2.0 Token Exchange (RFC 8693) can be used to obtain a new token with the appropriate audience/resource and scope.

Token exchange does not bypass downstream validation:

- The Authorization Server must verify the subject token and client/actor.
- The new token must be restricted in resource/audience and scope.
- Inventory API must still check issuer, audience, timestamps, token type, and authorization.
- Do not trust `X-User-Id` or `X-Tenant-Id` headers self-declared by the caller instead of a verified token.
- Token exchange caches must distinguish subject, actor, audience, scope, and tenant context.

## 12. Gateways Must Not Replace API Issuer/Audience Checks

An API gateway can verify tokens before forwarding requests to the backend. However, if the backend can be called directly, the backend still needs to verify the token or trust only an identity assertion protected by a trusted connection boundary.

Common mistakes:

- The gateway verifies only the signature without checking `iss`/`aud`.
- The gateway checks its own audience, then forwards the original token to a backend that has a different audience.
- The backend skips validation assuming every request goes through the gateway.
- Client-supplied identity headers are not stripped before the gateway writes internal headers.
- Network paths bypassing the gateway can still reach the backend.

If the gateway terminates token validation and passes an identity assertion, the gateway-to-backend hop must be protected, the gateway must be authenticated, forged inbound headers must be stripped, and the backend must restrict itself to accepting assertions only from trusted sources. The contract between gateway and backend must clearly specify audience/service identity.

## 13. Common Misconfigurations

| Error | Why it is dangerous | How to fix |
|---|---|---|
| Verifying only JWT signature | Token could come from another issuer | Check `iss` against an issuer allowlist |
| Not checking `aud` | Token for API A gets used at API B | Verify the current resource server's audience |
| Comparing `aud` with `client_id` | The two identifiers serve different purposes | Configure a separate resource identifier |
| Trusting unverified `iss` to load JWKS | Enables SSRF/key injection or trust injection | Look up issuers only in an allowlist |
| Accepting any issuer sharing a key | Fails to preserve boundaries between issuers | Separate trust config and validators per issuer |
| Ignoring issuer trailing slash/path | Can merge or confuse issuers | Match exact configured identifier |
| Accepting ID tokens at an API | Token is meant for the OIDC client, not the API | Accept only access tokens matching the profile |
| Checking only scope | Scope does not identify the resource recipient | Check audience as well |
| Checking only audience | Token may still be expired or lack permissions | Check `exp`/`nbf`, scope, and authorization |
| Trusting introspection `active=true` without checking resource | Token is active but not intended for this API | Verify audience/resource metadata |
| Gateway validates, backend skips all trust boundaries | Gateway can be bypassed or headers forged | Protect the hop and maintain backend validation |
| Caching validation results too long | Revocation/key/metadata changes leave cache stale | Use appropriate TTL and invalidation |

## 14. Testing Issuer and Audience

Negative tests are required for each condition independently. If only valid tokens are tested, a missing validator can still let tests pass.

### Basic Test Matrix

| Issuer | Audience | Token still valid? | Expected Result |
|---|---|---|---|
| Trusted issuer | `orders-api` | Yes | Proceed to scope/authorization checks |
| Untrusted issuer | `orders-api` | Yes | Reject |
| Trusted issuer | `inventory-api` | Yes | Reject at Orders API |
| Trusted issuer | No `aud` | Yes | Reject if profile/API requires `aud` |
| Trusted issuer | `orders-api` + `reporting-api` | Yes | Accept if policy allows multiple audiences |
| Trusted issuer | `orders-api` | Expired | Reject |
| Trusted issuer | `orders-api` | Before `nbf` | Reject |
| Wrong issuer path/realm | `orders-api` | Yes | Reject |
| Trusted issuer | Web client's audience | Yes | Reject at resource API |
| Untrusted issuer | API's audience | Expired | Reject |

### Advanced Tests

- JWT with a valid signature from issuer A sent to an API that only trusts issuer B.
- Two issuers using the same `sub` to confirm principals are not conflated.
- Token with multiple audiences when policy allows only certain combinations.
- Token with malformed `aud` type or empty value.
- `kid` valid in issuer A's JWKS while the token declares issuer B.
- JWT header containing `jku`/`x5u` pointing to an untrusted host.
- ID token with `aud` set to `client_id` sent to the API.
- Token exchange producing a token with the wrong audience.
- Opaque token with `active=true` but mismatched introspection audience.
- Opaque introspection missing mandatory metadata.
- Introspection timeout or returning `active=false`.
- JWKS rotation where a new key has not yet been distributed.
- Gateway strips validation while the backend remains directly reachable.

## 15. Testing Validators in Java

You can test `RequiredAudienceValidator` directly with a unit test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import java.net.URI;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

class RequiredAudienceValidatorTest {

    private final RequiredAudienceValidator validator =
        new RequiredAudienceValidator("orders-api");

    private Jwt tokenWithAudience(List<String> audiences) {
        Instant now = Instant.now();

        return Jwt.withTokenValue("test-token")
            .header("alg", "RS256")
            .issuer(URI.create(
                "https://identity.example.com/realms/workforce"
            ))
            .subject("alice")
            .audience(audiences)
            .issuedAt(now)
            .expiresAt(now.plusSeconds(300))
            .build();
    }

    @Test
    void acceptsExpectedAudience() {
        var result = validator.validate(
            tokenWithAudience(List.of("orders-api"))
        );

        assertTrue(result.getErrors().isEmpty());
    }

    @Test
    void rejectsDifferentAudience() {
        var result = validator.validate(
            tokenWithAudience(List.of("inventory-api"))
        );

        assertEquals(
            "invalid_token",
            result.getErrors().iterator().next().getErrorCode()
        );
    }

    @Test
    void acceptsExpectedAudienceInArrayWhenPolicyAllows() {
        var result = validator.validate(
            tokenWithAudience(
                List.of("orders-api", "reporting-api")
            )
        );

        assertTrue(result.getErrors().isEmpty());
    }
}
~~~

This unit test only tests the audience validator. It does not prove that the signature, issuer, algorithm, or token profile are verified. Separate tests are required for the issuer/time validator, as well as integration tests passing through the decoder/filter chain.

### Testing the Issuer Validator

You can use the validator provided by Spring Security:

~~~java
OAuth2TokenValidator<Jwt> issuerValidator =
    JwtValidators.createDefaultWithIssuer(
        "https://identity.example.com/realms/workforce"
    );
~~~

Then test tokens with the right issuer, wrong issuer, expired tokens, and tokens not yet at `nbf`. In integration tests, use a JWT signed with a test key and a decoder configured with matching JWKS/issuer; do not use a mock `Authentication` postprocessor to conclude that signatures are being checked.

## 16. Testing via MockMvc: Understanding the Scope

Spring Security Test has a `jwt()` request postprocessor to synthesize a mock JWT `Authentication` for a request. It is useful for testing authorization/controller/method security, but it generally bypasses the decoder's signature verification and issuer/audience validators.

Example:

~~~java
mvc.perform(get("/api/orders")
        .with(jwt()
            .jwt(token -> token
                .issuer(URI.create(
                    "https://identity.example.com/realms/workforce"
                ))
                .audience(List.of("orders-api"))
                .subject("alice"))))
    .andExpect(status().isOk());
~~~

This is an authorization test using a pre-constructed JWT `Authentication`. To test actual issuer/audience validation, send a real signed token through the filter chain using a real `JwtDecoder` or test the decoder separately.

Do not write tests using only `jwt()` and conclude that the API verifies signatures and issuers. Explicitly note which layer each test exercises.

## 17. Error Handling and HTTP Responses

When a bearer token is invalid, a resource server typically returns `401 Unauthorized` and may use an RFC 6750 challenge with error `invalid_token`. If the token is valid but lacks scope/permissions, the API typically returns `403 Forbidden`.

Distinction:

- **401:** missing token, invalid signature, untrusted issuer, wrong audience, expired, or wrong token profile.
- **403:** token is authenticated and fits the resource, but the caller lacks the scope/role/business permission.
- **404:** some APIs may use this to avoid disclosing resource existence; this is an object-level policy choice, not a substitute for token validation.

Do not return sensitive details such as internal issuer lists, JWKS URIs, other users' subjects, or realm configurations in public error bodies. Internal logs can record standardized reason codes such as `untrusted_issuer`, `audience_mismatch`, `expired`, or `insufficient_scope`, without recording raw tokens.

## 18. Observability and Auditing for Invalid Issuer/Audience

Useful events:

- Token validation failures by reason code.
- Configured issuer alias and receiving service.
- Expected audience alias of the resource server.
- Token format and validation stage.
- Verified client alias if present.
- Trace ID and request ID.
- Unusual spikes in `unknown_issuer`, `audience_mismatch`, or `invalid_signature`.

Do not log raw JWTs, Authorization headers, refresh tokens, or full claims. For unverified issuers, do not log them as trusted issuers. If unknown sources need analysis, store a bounded/escaped value in a separate security event per policy.

Metrics should use low-cardinality labels such as allowlisted issuer alias, service, token format, outcome, and reason code. Never put subject, raw client ID, or token ID into metric labels.

### Suggested Alerts

- Sudden spike in `audience_mismatch` on an API.
- Repeated tokens from an untrusted issuer.
- A client repeatedly sending tokens belonging to another resource.
- Increase in unknown `kid` after key rotation.
- Token validation failure rate changing immediately after an issuer/JWKS config update.
- Backend receiving direct requests bypassing the gateway by design.

## 19. Real-World Scenarios and Remediation

### Scenario A — Token From Another Realm Accepted

A company has two realms: `workforce` and `partners`. The Orders API is intended only for `workforce`, but the decoder does not check the issuer. A `partners` token has the same `scope` and `sub` claims and is accepted.

**Analysis:** Configure the `workforce` issuer accurately, verify the signature with its corresponding key, and match `iss`. If both realms must be supported, define separate policies per issuer and allow only issuers appropriate to the API/client.

### Scenario B — Inventory Token Sent to Orders

The Inventory API uses tokens with audience `inventory-api`. A service sends that token to the Orders API. The Orders API only checks signature and `exp`, so the request proceeds.

**Analysis:** Add an audience validator requiring `orders-api`. Check both JWT and opaque token paths; ensure the gateway and backend agree on the resource identifier.

### Scenario C — ID Token Used Instead of Access Token

The frontend sends an ID token with `aud=web-portal-client` to the Orders API. The API only verifies the issuer and signature, then reads `sub`.

**Analysis:** The API is missing audience and token type/profile validation. Reject ID tokens; the frontend must send an access token issued for the Orders API.

### Scenario D — Multi-Issuer Discovery Exploited

The resource server reads an unverified `iss` and fetches metadata from the URL in the token. An attacker crafts an issuer pointing to their own host and serves a JWKS to sign forged tokens.

**Analysis:** Use a pre-configured issuer allowlist. Look up metadata/keys only for registered issuers; never turn an untrusted claim into a new source of trust.

### Scenario E — Token Has Valid Issuer/Audience but Lacks Permissions

A token has issuer `workforce` and audience `orders-api`, but only scope `profile.read`. The Orders API returns `403` when an order-reading operation is called.

**Analysis:** This is the correct behavior. Issuer/audience only confirm source and recipient; scope/authorization must still be checked independently.

## 20. Pre-Production Checklist

- Is the issuer configured accurately and present in the trust allowlist?
- Are token signatures verified using keys belonging to a trusted issuer?
- Is unverified `iss` prevented from loading metadata/JWKS from arbitrary URLs?
- Is audience checked against the exact resource identifier of the API?
- Are `client_id`, `sub`, `azp`, and `aud` properly distinguished?
- Are ID tokens rejected when the API expects an access token?
- Are `exp`, `nbf`, allowed algorithms, and token profile checked?
- Does multi-issuer support isolate validators, key sets, and policies per issuer?
- Does opaque token introspection verify `active` and issuer/audience metadata or equivalent constraints?
- Does token exchange preserve appropriate audience/resource and scope?
- Do gateway/backend layers have clear trust boundaries that cannot be bypassed?
- Are there tests for wrong issuer, wrong audience, multiple audiences, missing `aud`, ID tokens, and opaque tokens?
- Do metrics/logs include reason codes without storing raw tokens?
- Do changes to issuer/JWKS/audience configuration undergo review and regression testing?

## 21. Summary

Ignoring **issuer** or **audience** is a severe validation flaw. The issuer identifies the Authorization Server trusted by the resource server; the audience specifies which API or resource the token is intended for. A valid signature does not replace these two checks.

For JWTs, the resource server must verify the signature, exact issuer, audience, timestamps, token profile, and required permissions. For opaque tokens, it must use introspection or a trusted state mechanism and verify metadata matching the resource server. When accepting multiple issuers, use an allowlist and separate configurations; never fetch keys from unverified issuers. Never confuse ID tokens with access tokens or `client_id` with `aud`.

Even after issuer and audience are valid, the API must still verify scope, tenant, actor, and resource-level permissions. **A token should only be accepted when it comes from a trusted source, was issued for the right API, is still valid in time, and satisfies the authorization policy of the current request.**
