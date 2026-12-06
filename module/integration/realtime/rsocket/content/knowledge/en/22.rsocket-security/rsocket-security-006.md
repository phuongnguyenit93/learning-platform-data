# JWT Authentication with ReactiveJwtDecoder

RSocket can carry bearer tokens in the metadata of the `SETUP` frame or in the metadata of individual requests. Spring Security provides JWT integration for RSocket: the security layer reads bearer authentication metadata, invokes the authentication manager, and uses **`ReactiveJwtDecoder`** to verify the token. After successful authentication, the application can use the `Principal` and authorities mapped from claims to enforce route-level authorization.

`ReactiveJwtDecoder` is the component that decodes and verifies JWTs reactively. It verifies the signature with a trusted key, checks time and issuer claims according to configured validators, and returns a `Mono` containing the verified `Jwt`. Spring Security connects this decoder to RSocket through the `RSocketSecurity` configuration and JWT authentication setup.

This lesson covers configuring a decoder from an issuer or JWK Set URI, sending bearer tokens from `RSocketRequester`, protecting `SETUP` and requests, authorizing by scope, adding audience validation, and testing valid and invalid token scenarios.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of `ReactiveJwtDecoder` in JWT authentication for RSocket.
- Distinguish token decoding from signature verification and identity authentication.
- Create a `ReactiveJwtDecoder` from an issuer URI or JWK Set URI.
- Configure Spring Security RSocket with JWT authentication.
- Send bearer tokens in `SETUP` metadata or per-request metadata.
- Authorize by route and authorities mapped from scopes.
- Add audience checks and restrict signature algorithms.
- Handle expired tokens, invalid issuers, invalid signatures, and invalid credentials.
- Test the decoder and RSocket security reactively.

## 1. JWT in RSocket

A JWT (JSON Web Token) is a structured token consisting of a header, payload, and signature. The header describes the token type and signing algorithm; the payload contains claims such as issuer, subject, audience, expiration, and scopes; the signature lets the receiver verify the token was issued using a trusted key.

JWTs are commonly transmitted in compact serialization:

~~~text
base64url(header).base64url(payload).base64url(signature)
~~~

The JWT payload is readable if the token is only signed via JWS. The signature protects integrity and origin; it does not encrypt the contents. Never place passwords, secrets, or unnecessary private data inside claims.

RSocket uses a metadata extension to carry bearer tokens. This metadata can appear in:

- **SETUP frame**: authenticates the connection immediately upon session creation.
- **Request payload**: authenticates per interaction.

Spring Security supports both approaches. The receiving side uses JWT authentication to verify the token and build an `Authentication`. Authorization rules then determine whether the request is permitted to execute.

### 1.1. Participating Components

| Component | Responsibility |
|---|---|
| Authorization Server / Identity Provider | Issues JWTs and publishes public keys via JWK Set |
| RSocketRequester | Sends bearer tokens in metadata |
| Bearer authentication metadata | Wraps the token per the RSocket authentication extension |
| RSocketSecurity | Configures authentication and authorization for RSocket |
| ReactiveJwtDecoder | Verifies tokens and converts them into `Jwt` |
| ReactiveAuthenticationManager | Creates `Authentication` from verified credentials |
| PayloadSocketAcceptorInterceptor | Connects Spring Security to the RSocket protocol |
| Authorization rules | Checks authorities, scopes, and routes |

~~~mermaid
sequenceDiagram
    participant C as RSocket client
    participant S as RSocket server
    participant I as Spring Security
    participant D as ReactiveJwtDecoder
    participant A as Authorization Server
    C->>S: SETUP or REQUEST + bearer metadata
    S->>I: AuthenticationPayloadInterceptor
    I->>D: decode(token)
    D->>A: Fetch JWK if matching key is not cached
    A-->>D: JWK Set / public key
    D-->>I: Verified Mono<Jwt>
    I->>I: Create Authentication and check permissions
    I-->>S: Allow or reject payload
    S-->>C: Process interaction or return error
~~~

## 2. What Does ReactiveJwtDecoder Do?

`ReactiveJwtDecoder` accepts a JWT string and returns a publisher emitting a `Jwt`:

~~~java
Mono<Jwt> decoded = jwtDecoder.decode(compactToken);
~~~

Decoding does more than split the three parts of the token string. The decoder also verifies the signature and runs configured validators. A syntactically valid token with an invalid signature, expired timestamp, or wrong issuer must still be rejected.

Typical steps include:

1. Parse the header and determine the signing algorithm.
2. Locate the matching key in the JWK Set or configured keys.
3. Verify the signature.
4. Check time-based claims such as `exp` and `nbf`.
5. Check issuer (`iss`) via the validator.
6. Run custom validators, such as audience (`aud`).
7. Return the verified `Jwt` or emit an authentication error.

`ReactiveJwtDecoder` returns a `Mono`, allowing it to participate in reactive pipelines without blocking threads via `block()`. Spring Security RSocket invokes the decoder through the authentication manager; applications normally do not need to call `decode()` manually in handlers.

### 2.1. ReactiveJwtDecoder vs. JwtDecoder

| API | Result | Usage |
|---|---|---|
| `JwtDecoder` | Direct `Jwt` or synchronous exception | Synchronous applications |
| `ReactiveJwtDecoder` | `Mono<Jwt>` | Reactive applications such as WebFlux and RSocket |

The RSocket server in this lesson uses a reactive pipeline. Using `ReactiveJwtDecoder` lets key fetching, token verification, and error handling compose with Reactor without making blocking calls on the event loop.

### 2.2. The Decoder Does Not Grant Business Permissions

The decoder returns verified claims. It does not decide which device a user can read or which route they can invoke. Spring Security maps the JWT into an `Authentication` and authorities; authorization rules or business services enforce specific access checks.

For example:

- A valid JWT has subject `user-42`.
- The token carries scope `devices:read`.
- The user authenticates successfully.
- A request to `devices.status` is allowed if the route requires `SCOPE_devices:read`.
- The user still must be checked for access to the specific device by tenant or ownership in the service.

## 3. Preparing Dependencies

With Gradle and Spring Boot dependency management:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-rsocket")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-security-oauth2-resource-server")
    implementation("org.springframework.security:spring-security-rsocket")
}
~~~

Role of each dependency:

| Dependency | Role |
|---|---|
| `spring-boot-starter-rsocket` | RSocket server/client and Spring Messaging integration |
| `spring-boot-starter-security` | Spring Security infrastructure |
| `spring-boot-starter-security-oauth2-resource-server` | JWT resource-server support and JOSE decoder in Spring Boot 4 |
| `spring-security-rsocket` | Authentication and authorization for RSocket payloads |

Use the Spring Boot BOM or dependency management to align Spring Security, Spring Framework, Reactor, and RSocket versions. Never pin a different Spring Security version than what Spring Boot manages without verifying compatibility.

In Spring Boot 3, the starter is named `spring-boot-starter-oauth2-resource-server`. Starting with Spring Boot 4, use the new name `spring-boot-starter-security-oauth2-resource-server`; the old starter is kept during the transition period but is deprecated.

## 4. Configuring ReactiveJwtDecoder from Issuer

The Authorization Server publishes its issuer URI in the token's `iss` claim and exposes a metadata discovery endpoint so clients can locate the JWK Set URI. Spring Security can build a decoder from the issuer:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoders;

@Configuration
public class JwtDecoderConfiguration {

    @Bean
    ReactiveJwtDecoder jwtDecoder() {
        return ReactiveJwtDecoders.fromIssuerLocation(
                "https://idp.example.com/issuer");
    }
}
~~~

`ReactiveJwtDecoders.fromIssuerLocation` performs discovery to locate the JWK Set URI and creates a decoder with default issuer validation. During verification, Spring Security also validates time claims such as `exp` and `nbf`.

The issuer URI must match the `iss` claim issued by the Authorization Server. The discovery URL must be supported by the identity provider. If the issuer is incorrect or the metadata endpoint is unreachable, key retrieval and token verification will fail.

### 4.1. Configuring via application.yaml

Spring Boot can auto-configure `ReactiveJwtDecoder` from an issuer URI:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.com/issuer
~~~

When the appropriate dependencies are present and no custom decoder bean is declared, Spring Boot creates a default `ReactiveJwtDecoder`. Declare an explicit bean when customizing validators, JWK lookups, or trusted algorithms.

### 4.2. Configuring with a JWK Set URI

If the Authorization Server does not provide a discovery endpoint or the application needs to point directly to a JWK Set URI, build the decoder with `NimbusReactiveJwtDecoder`:

~~~java
@Bean
ReactiveJwtDecoder jwtDecoder() {
    String issuer = "https://idp.example.com/issuer";
    String jwkSetUri =
            "https://idp.example.com/.well-known/jwks.json";

    NimbusReactiveJwtDecoder decoder =
            NimbusReactiveJwtDecoder
                    .withJwkSetUri(jwkSetUri)
                    .build();

    decoder.setJwtValidator(
            JwtValidators.createDefaultWithIssuer(issuer));

    return decoder;
}
~~~

The JWK Set URI tells the decoder where to fetch public keys. When constructing a decoder this way, still attach a validator to verify the issuer and timestamp claims. Knowing where to fetch public keys alone does not guarantee the token was issued by the exact issuer the application trusts.

## 5. Adding Audience Validation

The `aud` claim identifies the resource server or resource group for which the token was issued. A token with a valid signature and correct issuer might still not be intended for the current RSocket service.

Spring Security does not require a specific audience by default for all applications. If the architecture must restrict tokens to this API, add an `OAuth2TokenValidator`:

~~~java
public final class AudienceValidator
        implements OAuth2TokenValidator<Jwt> {

    private final String requiredAudience;
    private final OAuth2Error error = new OAuth2Error(
            "invalid_token",
            "Token lacks the audience for the RSocket API",
            null);

    public AudienceValidator(String requiredAudience) {
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        if (jwt.getAudience().contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(error);
    }
}
~~~

Combine the audience validator with the default validator:

~~~java
@Bean
ReactiveJwtDecoder jwtDecoder() {
    String issuer = "https://idp.example.com/issuer";

    NimbusReactiveJwtDecoder decoder =
            NimbusReactiveJwtDecoder
                    .withIssuerLocation(issuer)
                    .build();

    OAuth2TokenValidator<Jwt> validator =
            new DelegatingOAuth2TokenValidator<>(
                    JwtValidators.createDefaultWithIssuer(issuer),
                    new AudienceValidator("rsocket-api"));

    decoder.setJwtValidator(validator);
    return decoder;
}
~~~

In this example, a token must pass both default checks and the audience validator. If the issuer emits tokens with multiple audiences, only one value in the list needs to match the service's required audience.

This replaces the simpler `jwtDecoder` bean from the previous section. Within one application, register only one `ReactiveJwtDecoder` bean; do not declare multiple conflicting beans or conflicting verification policies simultaneously.

## 6. Configuring RSocket Security with JWT

RSocket Security uses `PayloadSocketAcceptorInterceptor` to hook security interceptors into the RSocket protocol. In Spring Security, enable RSocket security and configure JWT authentication:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.rsocket.EnableRSocketSecurity;
import org.springframework.security.rsocket.core.PayloadSocketAcceptorInterceptor;
import org.springframework.security.config.annotation.rsocket.RSocketSecurity;

@Configuration
@EnableRSocketSecurity
public class RSocketSecurityConfiguration {

    @Bean
    PayloadSocketAcceptorInterceptor rsocketInterceptor(
            RSocketSecurity rsocket) {

        rsocket
            .authorizePayload(authorize -> authorize
                .setup().authenticated()
                .route("devices.status")
                    .hasAuthority("SCOPE_devices:read")
                .route("devices.events")
                    .hasAuthority("SCOPE_devices:read")
                .route("devices.command")
                    .hasAuthority("SCOPE_devices:write")
                .anyRequest().authenticated()
                .anyExchange().permitAll()
            )
            .jwt(Customizer.withDefaults());

        return rsocket.build();
    }
}
~~~

`jwt(Customizer.withDefaults())` configures JWT authentication for RSocket using the registered `ReactiveJwtDecoder` bean. When bearer authentication metadata arrives, Spring Security decodes the token, validates it, and builds an `Authentication`.

Authorization rules are evaluated in order:

- `setup().authenticated()` requires authentication when establishing the connection.
- `route("devices.status")` requires the device-read authority.
- `route("devices.events")` also requires the device-read authority.
- `route("devices.command")` requires the device-write authority.
- `anyRequest().authenticated()` requires authentication for requests carrying metadata not matched by earlier rules.
- `anyExchange().permitAll()` applies to subsequent payloads without metadata under RSocket's authorization model.

If you do not want to allow metadata-less exchanges, pick rules aligned with your application's protocol and interactions. Do not copy `anyExchange().permitAll()` without understanding which payload types it matches.

### 6.1. When Authenticating Only Per Request

If a connection is shared and clients only send tokens per request, `setup` does not have to be authenticated with a user's JWT. You can omit `setup().authenticated()` and enforce authentication on routes:

~~~java
rsocket
    .authorizePayload(authorize -> authorize
        .route("devices.status")
            .hasAuthority("SCOPE_devices:read")
        .route("devices.command")
            .hasAuthority("SCOPE_devices:write")
        .anyRequest().authenticated()
        .anyExchange().permitAll()
    )
    .jwt(Customizer.withDefaults());
~~~

In that case, business requests must carry bearer authentication metadata. If you want to authenticate both the application at `SETUP` and the end user on each request, keep `setup().authenticated()`, send application credentials in `SETUP`, and send the user's JWT in requests. Two layers of credentials represent two distinct identities.

### 6.2. Spring Boot Auto-Registers the Security Interceptor

When using Spring Boot with the proper RSocket Security dependencies, auto-configuration registers `SecuritySocketAcceptorInterceptor` with the RSocket server. Thus, the `PayloadSocketAcceptorInterceptor` bean built via `RSocketSecurity` is wired into the RSocket infrastructure.

If building `RSocketServer` manually outside Spring Boot auto-configuration, attach `SecuritySocketAcceptorInterceptor` to the server via the `RSocketServer` interceptor registry. Never create a security bean and assume a raw `RSocketServer` uses it automatically.

### 6.3. Distinguishing RSocket Security and WebFlux HTTP Security

`SecurityWebFilterChain` protects WebFlux HTTP exchanges. It does not automatically substitute for `PayloadSocketAcceptorInterceptor` in protecting RSocket payloads. An application exposing both REST APIs and RSocket endpoints may need both configurations:

| Layer | Mechanism |
|---|---|
| HTTP/REST | `SecurityWebFilterChain` and `ServerHttpSecurity` |
| RSocket | `RSocketSecurity` and `PayloadSocketAcceptorInterceptor` |

They can share the same issuer, JWK Set, and `ReactiveJwtDecoder` if endpoints share token verification policies, while HTTP and RSocket authorization rules remain configured at their respective layers.

## 7. Sending a Bearer Token from RSocketRequester

RSocket defines the Bearer Token Authentication Metadata Extension. Spring Security uses the authentication metadata extension MIME type to receive tokens.

Example sending a token in `SETUP`:

~~~java
import io.rsocket.metadata.WellKnownMimeType;
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.security.rsocket.metadata.BearerTokenMetadata;
import org.springframework.util.MimeType;
import org.springframework.util.MimeTypeUtils;

MimeType authenticationMimeType =
        MimeTypeUtils.parseMimeType(
                WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION
                        .getString());

BearerTokenMetadata token =
        new BearerTokenMetadata(accessToken);

Mono<RSocketRequester> requester =
        RSocketRequester.builder()
                .setupMetadata(token, authenticationMimeType)
                .connectTcp("localhost", 7000);
~~~

The token is sent in `SETUP` metadata. Once the connection is authenticated, requests on that connection can use the session-bound `Authentication` per security policy.

Do not use the legacy `BEARER_AUTHENTICATION_MIME_TYPE` constant on `BearerTokenMetadata` if it is deprecated in your version. Use the standard `MESSAGE_RSOCKET_AUTHENTICATION` MIME type and `BearerTokenMetadata` per Spring Security guidance.

### 7.1. Sending Tokens Per Request

If a connection is shared among multiple users, authentication at `SETUP` may establish only the application or gateway identity. End-user tokens can be sent on each request:

~~~java
public Mono<DeviceStatus> getStatus(
        RSocketRequester requester,
        String deviceId,
        String accessToken) {

    MimeType authenticationMimeType =
            MimeTypeUtils.parseMimeType(
                    WellKnownMimeType.MESSAGE_RSOCKET_AUTHENTICATION
                            .getString());

    BearerTokenMetadata token =
            new BearerTokenMetadata(accessToken);

    return requester.route("devices.status")
            .metadata(token, authenticationMimeType)
            .data(new DeviceQuery(deviceId))
            .retrieveMono(DeviceStatus.class);
}
~~~

Spring Security validates the request's token and applies authorization based on that `Authentication`. This pattern fits when an intermediary service owns the connection while requests represent multiple users.

### 7.2. Choosing SETUP vs. Request-Time Authentication

| Scenario | Suitable Approach |
|---|---|
| A single user owns a dedicated connection | Token at `SETUP` is usually suitable |
| A gateway shares one connection for many users | Token per request |
| Need to authenticate both app at `SETUP` and user at request | Combine both |
| Tokens change frequently | Consider request-time auth or connection recreation |

A token sent at `SETUP` is not automatically replaced when the client refreshes its access token. If a connection outlives the token, design connection lifetimes, reconnects, or per-request authentication accordingly.

## 8. Scopes and Authorities in JWT

JWTs from an OAuth 2.0 Authorization Server typically contain a `scope` or `scp` claim. Spring Security maps scopes to `GrantedAuthority` instances prefixed with `SCOPE_`.

Example JWT payload:

~~~json
{
  "iss": "https://idp.example.com/issuer",
  "sub": "user-42",
  "aud": ["rsocket-api"],
  "scope": "devices:read devices:write",
  "iat": 1790000000,
  "exp": 1790003600
}
~~~

Corresponding authorities:

~~~text
SCOPE_devices:read
SCOPE_devices:write
~~~

Accordingly, the rule:

~~~java
.route("devices.status")
    .hasAuthority("SCOPE_devices:read")
~~~

requires the token to contain scope `devices:read`. If the Authorization Server uses custom `roles` or `permissions` claims, configure a converter to map those claims into `GrantedAuthority`; do not assume arbitrary claims become authorities automatically.

### 8.1. Authentication Does Not Replace Data Permission Checks

Route authorization decides whether a user can invoke an operation. It does not necessarily prove the user has rights to every resource ID.

For example, scope `devices:read` permits calling the device-read route, yet the service must still verify whether the device belongs to the tenant or scope granted to the `Principal`:

~~~java
@MessageMapping("devices.status")
public Mono<DeviceStatus> status(
        DeviceQuery query,
        Principal principal) {

    return deviceService.findVisibleTo(
            principal.getName(),
            query.deviceId());
}
~~~

Do not rely solely on a client-supplied tenant ID in the payload to filter data queries. Use the authenticated `Principal` and service-level authorization policies.

## 9. JWT Verification Steps

A valid JWT must satisfy the conditions dictated by the resource server's policy:

| Component | Verification |
|---|---|
| Signature | Signature matches a trusted public key |
| Algorithm | Belongs to the allowlisted algorithms |
| Issuer (`iss`) | Matches the configured Authorization Server |
| Expiration (`exp`) | Token has not expired |
| Not Before (`nbf`) | Token has reached its valid-from time |
| Audience (`aud`) | Token was issued for the RSocket API if required by policy |
| Claims | Required claims have valid types and values |

`ReactiveJwtDecoders.fromIssuerLocation` builds a decoder with default issuer and timestamp validators. If audience or custom rules are needed, add an `OAuth2TokenValidator`. Never simply Base64-decode the payload and trust claims without verifying the signature.

### 9.1. Signing Algorithms

`NimbusReactiveJwtDecoder` trusts `RS256` by default. If the Identity Provider uses another algorithm, explicitly configure permitted algorithms:

~~~java
NimbusReactiveJwtDecoder decoder =
        NimbusReactiveJwtDecoder
                .withIssuerLocation(issuer)
                .jwsAlgorithm(SignatureAlgorithm.RS512)
                .build();

decoder.setJwtValidator(
        JwtValidators.createDefaultWithIssuer(issuer));
~~~

Only add algorithms agreed upon with the Authorization Server. Never select an algorithm from untrusted token header values without an allowlist.

### 9.2. Clock Skew

Machines can experience minor clock drift. Timestamp validators can be configured with clock skew suited to the infrastructure. When replacing the default validator, re-combine the timestamp validator with the issuer validator:

~~~java
OAuth2TokenValidator<Jwt> validator =
        new DelegatingOAuth2TokenValidator<>(
                new JwtTimestampValidator(Duration.ofSeconds(60)),
                new JwtIssuerValidator(issuer));

decoder.setJwtValidator(validator);
~~~

This snippet assumes the decoder is a `NimbusReactiveJwtDecoder` and `issuer` is configured. Do not accidentally drop `exp`, `nbf`, or `iss` checks when attaching custom validators.

## 10. Handling Authentication Errors

Common errors:

| Error | Common Cause | Outcome |
|---|---|---|
| Invalid signature | Token signed with an untrusted key or tampered with | Authentication fails |
| Expired token | `exp` is in the past | Token rejected |
| Not yet valid | `nbf` is in the future | Token rejected |
| Invalid issuer | `iss` does not match configuration | Token rejected |
| Invalid audience | `aud` lacks the required resource server | Token rejected if validator is present |
| Unsupported algorithm | Algorithm not in allowlist | Token rejected |
| JWK unavailable | Unable to fetch keys from JWK endpoint | Verification may fail |
| Missing bearer metadata | Request requires auth without credentials | Authorization fails |

If authentication at `SETUP` fails, the new connection may be rejected before the application sends business requests. If per-request authentication fails, that interaction is rejected; whether the connection continues or closes depends on the error type and server policy.

Do not return tokens, signatures, or internal decoder details to the client. Log safe error codes, routes, and correlation IDs; never log full bearer metadata.

## 11. JWK Management and Token Lifecycle

A JWK Set often contains multiple public keys with `kid` (key IDs) to support key rotation. The decoder selects the key matching the JWT header and can refresh the JWK Set when the Authorization Server rotates keys.

Operational practices:

- Use HTTPS for issuer metadata and JWK Set URIs.
- Keep the issuer URI accurate and stable.
- Support key rotation via JWK mechanisms.
- Monitor JWK endpoint fetch failures.
- Do not cache JWKs indefinitely if the library provides configurable cache policies.
- Configure timeouts and network egress so the decoder can reach the identity provider.

JWTs are typically self-contained tokens. If a token is revoked before `exp`, the resource server will not necessarily know immediately without a revocation/introspection mechanism or additional state. Consider short token lifetimes, per-request re-authentication, or closing connections authenticated with revoked tokens.

## 12. Protecting Transport and Credentials

Bearer tokens are bearer credentials: any party holding the token can attempt to use it within its permitted scope. Therefore:

1. Use TLS for RSocket TCP or WSS for WebSocket on untrusted networks.
2. Never place tokens in URLs, routes, or logs.
3. Never transmit tokens over plaintext connections.
4. Scope audiences and permissions per service.
5. Set appropriate token lifetimes and refresh policies.
6. Never store access tokens in logs, metric labels, or exception messages.
7. Restrict privileges of service accounts and machine-to-machine tokens.

TLS protects tokens in transit. JWT signatures protect integrity and issuer authenticity. Both mechanisms address different layers of risk and should be used together.

## 13. Testing ReactiveJwtDecoder

The decoder can be tested standalone using `StepVerifier`:

~~~java
StepVerifier.create(jwtDecoder.decode(validToken))
        .assertNext(jwt -> {
            assertThat(jwt.getSubject()).isEqualTo("user-42");
            assertThat(jwt.getAudience()).contains("rsocket-api");
        })
        .verifyComplete();
~~~

With an invalid token:

~~~java
StepVerifier.create(jwtDecoder.decode(expiredToken))
        .expectError()
        .verify();
~~~

In unit tests, use test keys and a mock JWK endpoint or a decoder configured with a test public key. Do not depend on a production Authorization Server on every test run.

### 13.1. End-to-End RSocket Security Testing

An integration test should:

1. Start the RSocket server with `RSocketSecurityConfiguration`.
2. Configure `ReactiveJwtDecoder` using test keys.
3. Build an `RSocketRequester` sending bearer metadata in `SETUP`.
4. Call a permitted route with the matching scope.
5. Call a route requiring a different scope and verify denial.
6. Send an expired token or invalid signature and verify authentication fails.
7. Test request-time authentication if the server supports shared connections.
8. Verify tokens never appear in logs.

Client setup example:

~~~java
Mono<RSocketRequester> requester =
        RSocketRequester.builder()
                .setupMetadata(
                        new BearerTokenMetadata(validToken),
                        authenticationMimeType)
                .connectTcp("localhost", 7000);
~~~

After connecting, send a request:

~~~java
requester.flatMap(req ->
        req.route("devices.status")
                .data(new DeviceQuery("sensor-17"))
                .retrieveMono(DeviceStatus.class));
~~~

If the token was sent in `SETUP`, subsequent requests use the connection's `Authentication` per configuration. If tokens are sent per request, attach authentication metadata to the corresponding request builder.

## 14. Common Mistakes

### Parsing JWT Without Verifying Signature

Base64-decoding the payload does not prove the token is trustworthy. Use `ReactiveJwtDecoder` and the configured JWK/public key.

### Using Synchronous JwtDecoder in a Reactive Flow

Blocking to verify tokens can stall the event loop. Use `ReactiveJwtDecoder` and let Spring Security manage the pipeline.

### Configuring an Issuer Not Matching the `iss` Claim

The issuer URI must match the token claim and Authorization Server metadata. A mismatched issuer causes every token to be rejected.

### Configuring Only JWK Set URI Without an Issuer Validator

The JWK Set URI provides keys. When building a decoder manually, still configure issuer and timestamp validators.

### Skipping Audience Validation

A token may be valid yet issued for a different API. Add an audience validator if the service requires `aud` binding.

### Using Wrong Scope Prefixes

Spring maps scopes to `SCOPE_`-prefixed authorities. Rules must use the exact authority name, e.g., `SCOPE_devices:read`.

### Configuring Only SecurityWebFilterChain

HTTP security does not automatically protect RSocket payloads. Enable RSocket Security and attach `PayloadSocketAcceptorInterceptor`.

### Sending a Token in SETUP Expecting Automatic Refresh

`SETUP` is sent only when the session starts. When tokens change, reconnect or use per-request authentication depending on the architecture.

### Trusting Claims to Access Every Resource

JWTs verify identity and claims. Services must still check ownership, tenant, and permissions on specific resources.

## 15. Implementation Checklist

Before deploying JWT authentication to RSocket production, confirm:

1. Compatible RSocket, Spring Security, and OAuth2 Resource Server/JOSE dependencies are present.
2. `ReactiveJwtDecoder` is created from a trusted issuer or JWK Set URI.
3. Issuer validator and timestamp validator remain intact.
4. Audience is validated if required by the service.
5. Allowed signing algorithms are explicitly restricted.
6. `RSocketSecurity` enables JWT authentication via `.jwt(...)`.
7. `PayloadSocketAcceptorInterceptor` is attached to the RSocket server.
8. `SETUP` or request metadata sends bearer tokens per the chosen model.
9. Authorization rules enforce scopes/authorities per route.
10. Services check access rights on specific resources and tenants.
11. Tokens are protected with TLS/WSS and never appear in logs.
12. Policies exist for token expiry, refresh, revocation, and JWK rotation.
13. Tests cover valid, expired, wrong-issuer, wrong-signature, and wrong-audience tokens.
14. Both `SETUP` and request-time authentication are tested if the application supports both.

## 16. Summary

`ReactiveJwtDecoder` is the reactive component used to verify JWTs and convert tokens into validated `Jwt` instances. In RSocket, Spring Security connects the decoder with bearer authentication metadata through `RSocketSecurity` and `PayloadSocketAcceptorInterceptor`. Tokens can be sent in `SETUP` to authenticate the connection or per request when a connection is shared among multiple users.

A reliable configuration verifies signatures with matching JWK keys, checks issuer and expiration, adds an audience validator when needed, restricts signing algorithms, and maps scopes to authorities. Following authentication, authorization rules protect routes while services enforce permissions on individual resources. Combining a reactive decoder, bearer metadata, TLS, and end-to-end tests allows RSocket to authenticate JWTs while preserving an asynchronous pipeline.

## References

- [Spring Security — RSocket Security](https://docs.spring.io/spring-security/reference/reactive/integrations/rsocket.html)
- [Spring Security — Reactive OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [ReactiveJwtDecoder API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/jwt/ReactiveJwtDecoder.html)
- [NimbusReactiveJwtDecoder API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/jwt/NimbusReactiveJwtDecoder.html)