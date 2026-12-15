# Build an Authorization Server That Issues Access Tokens

> **Chapter:** Hands-on Project  
> **Scope:** Build an OAuth 2.0/OIDC Authorization Server to authenticate users/clients, issue access tokens with restricted audience and scopes, manage refresh tokens, publish verification keys, and integrate with a Resource Server.

## Project Objectives

In this project, you will build an Authorization Server for the Orders API. Upon completion, the system can:

1. Register and manage OAuth clients with explicit redirect URIs, grant types, scopes, and authentication methods.
2. Issue access tokens via the Authorization Code Flow with PKCE for public clients.
3. Issue access tokens via the Client Credentials Flow for service-to-service communication.
4. Sign JWT access tokens with a private key, publish public keys via JWKS, and enable the Resource Server to verify tokens.
5. Restrict tokens by issuer, audience, lifetime, and scope; never include passwords or secrets in the payload.
6. Manage authorizations, consent, and refresh tokens using appropriate persistence; configure rotation and reuse detection.
7. Test valid cases, wrong issuer/audience, missing scopes, expired tokens, refresh token reuse, and unauthorized clients.

The project uses Java, Spring Boot, and Spring Authorization Server as an example. Code snippets show the core structure; choose compatible Spring Boot/Spring Authorization Server versions according to your project's dependency management. Configuration API names may change between versions, so check the exact version documentation before integrating into your application.

## 1. Architecture and Responsibility Boundaries

The Authorization Server (AS) is responsible for authenticating subjects/clients, enforcing token issuance policies, and issuing tokens. The Resource Server (RS) receives access tokens, verifies them, and decides whether to allow requests to access resources.

~~~mermaid
flowchart LR
    U["User / Browser"] --> C["Orders Web Client"]
    C -->|"Authorization Code + PKCE"| AS["Authorization Server"]
    AS --> ID["User Authentication"]
    AS --> RC["Registered Clients / Consent"]
    AS --> K["Signing Key / JWKS"]
    AS -->|"Access token"| C
    C -->|"Bearer access token"| API["Orders Resource Server"]
    API -->|"issuer, signature, aud, exp, scope"| V["Token validation"]
    V -->|Valid| P["Authorization policy"]
    P --> DB[("Orders database")]
    V -->|Invalid| X["401 Unauthorized"]
    P -->|Forbidden| F["403 Forbidden"]
    S["Worker service"] -->|"Client Credentials"| AS
    AS -->|"Service access token"| S
    S -->|"aud=orders-api / allowed scope"| API
~~~

| Component | Responsibility |
| --- | --- |
| Authorization Server | Authenticates users/clients, issues authorization codes/tokens, enforces refresh, consent, and policies |
| Registered Client | Declares client ID, grant types, redirect URIs, authentication method, and allowed scopes |
| Signing key/JWKS | Signs tokens and provides public keys for Resource Server verification |
| Resource Server | Validates signature, issuer, audience, lifetime, and scopes; protects APIs |
| User store | Stores password verifiers and account status; never stores plaintext passwords |
| Authorization store | Stores authorizations, token state, consent, and data for revocation/refresh |
| Secret Manager/KMS | Protects client secrets, private signing keys, or references to managed keys |
| Audit/observability | Logs redacted security events; never logs bearer tokens or secrets |

**Do not confuse roles:** The Authorization Server issues tokens; the Resource Server verifies them and enforces permissions. Clients do not sign tokens for themselves. APIs do not need to know user passwords or client secrets to verify access tokens.

### Flows in Project Scope

| Flow | Target | Purpose |
| --- | --- | --- |
| Authorization Code + PKCE | SPA/mobile/native app or public client | User logs in, client exchanges code for tokens |
| Authorization Code (confidential client) | Web backend capable of holding credentials | User logs in through an authenticated backend client |
| Client Credentials | Service/workload | Service obtains tokens with the service's own permissions |
| Refresh Token | Client that has been issued a refresh token | Requests a new access token per session/policy |

Do not build a new Resource Owner Password Credentials grant for modern applications. Clients must not collect passwords and pass them across services to exchange for tokens. Passwords are handled during user authentication at the Authorization Server/IdP.

## 2. Define Requirements and Token Contract

Before writing code, finalize the token contract between the Authorization Server and the Orders API.

### Issuer, Audience, and Scope

| Attribute | Example Value | Rule |
| --- | --- | --- |
| Issuer (`iss`) | `https://id.example.test` | Resource Server configures the exact trusted issuer |
| Audience (`aud`) | `orders-api` | Token is intended only for the designated API |
| Read scope | `orders.read` | Read orders only |
| Write scope | `orders.write` | Create/update orders per policy |
| Subject (`sub`) | Pairwise/user identifier | Issued only when the API needs to identify the subject |
| Expiry (`exp`) | 10 minutes | Initial example; tune based on threat model |
| Tenant claim | `tenant_id` if needed | Issued only from verified membership |
| Algorithm | RS256 in lab | Configure an allow-list; do not trust the algorithm chosen by the token itself |

Minimal access token payload example:

~~~json
{
  "iss": "https://id.example.test",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iat": 1900000000,
  "exp": 1900000600,
  "scope": "orders.read"
}
~~~

The illustrative payload contains no passwords, client secrets, API keys, private keys, refresh tokens, or database credentials. JWS JWTs are signed, but payloads are not encrypted; do not put sensitive data in custom claims.

### Distinguish User Tokens and Service Tokens

A user token represents an authenticated user; a service token represents a client/workload under Client Credentials. Do not arbitrarily assign a user `sub` to a service token or impersonate a user when there is no user context.

With Client Credentials, scopes must be bound to a registered and authorized client/service. If the API needs to know the tenant, a service token may only receive tenant context when there is an explicit policy and a trusted verification source; do not take an arbitrary tenant ID from the client's request and copy it into the token.

## 3. Initialize Project and Dependencies

Create a Spring Boot application with the required dependencies:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-authorization-server")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    runtimeOnly("com.h2database:h2")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

The starter dependency for Authorization Server depends on the Spring Boot version. If the version in use does not provide this starter, add the compatible Spring Authorization Server dependency managed by your project's BOM.

Minimal local configuration:

~~~yaml
server:
  port: 9000

app:
  security:
    issuer: https://id.example.test

spring:
  datasource:
    url: jdbc:h2:mem:authorization;DB_CLOSE_DELAY=-1
    username: sa
    password:
  h2:
    console:
      enabled: false
~~~

Local issuers can use a dedicated test host. In production, the issuer must be a stable HTTPS URL, published in metadata, and match the Resource Server configuration exactly. Do not use a `localhost` issuer in production tokens.

In-memory H2 is only suitable for short-lived labs. Client, authorization, consent, and refresh token data will be lost when the process stops; production requires a durable database, managed migrations/schemas, and appropriate backups.

## 4. Configure the Authorization Server

Spring Authorization Server provides protocol endpoints, filters, and underlying services. In the lab, configure one filter chain for authorization endpoints and one filter chain for the login screen.

### 4.1. Security Filter Chains

~~~java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain authorizationServerChain(HttpSecurity http)
            throws Exception {
        OAuth2AuthorizationServerConfiguration.applyDefaultSecurity(http);

        http.getConfigurer(OAuth2AuthorizationServerConfigurer.class)
                .oidc(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
~~~

This is a starter configuration for the lab. OIDC is enabled to support discovery/UserInfo per provider configuration; only enable endpoints and claims that are genuinely needed. For production, you need appropriate login/MFA, session/cookie, CSRF, CORS, rate limiting, account lockout, and recovery procedures. Do not expose authorization endpoints or management pages for anonymous access beyond what the protocol requires.

### 4.2. Issuer and Signing Key

The Authorization Server signs JWTs with a private key. The Resource Server fetches public keys via the JWKS endpoint and verifies signatures. Example generating an in-memory RSA key:

~~~java
@Bean
JWKSource<SecurityContext> jwkSource() throws JOSEException {
    RSAKey rsaKey = new RSAKeyGenerator(2048)
            .keyID(UUID.randomUUID().toString())
            .generate();

    JWKSet jwkSet = new JWKSet(rsaKey);
    return new ImmutableJWKSet<>(jwkSet);
}

@Bean
AuthorizationServerSettings authorizationServerSettings(
        @Value("${app.security.issuer}") String issuer) {
    return AuthorizationServerSettings.builder()
            .issuer(issuer)
            .build();
}

@Bean
JwtDecoder jwtDecoder(JWKSource<SecurityContext> jwkSource) {
    return OAuth2AuthorizationServerConfiguration.jwtDecoder(jwkSource);
}
~~~

Randomly generated in-memory keys are for lab use only. A restart generates a new key, making previously issued tokens unverifiable. Production must retrieve private keys from KMS/HSM or a protected keystore, with backup/rotation processes, signing access controls, and timely public key publication. Never commit private keys to repositories, container images, or plaintext configuration.

When rotating keys, publish the new public key before starting to sign with the new key; keep the old public key in JWKS long enough to verify still-valid tokens and give Resource Server caches time to update. Use unique `kid` values, monitor cache/JWKS refresh, and have a key compromise response plan.

### 4.3. Register OAuth Clients

Each client must explicitly declare its client authentication method, grant types, redirect URIs, scopes, and token settings. Example using an in-memory repository for the lab:

~~~java
@Bean
RegisteredClientRepository registeredClientRepository(
        PasswordEncoder passwordEncoder,
        SecretProvider secretProvider) {

    RegisteredClient ordersWeb = RegisteredClient
            .withId(UUID.randomUUID().toString())
            .clientId("orders-web")
            .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
            .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
            .authorizationGrantType(AuthorizationGrantType.REFRESH_TOKEN)
            .redirectUri("http://127.0.0.1:8080/login/oauth2/code/orders-web")
            .scope("orders.read")
            .scope("orders.write")
            .clientSettings(ClientSettings.builder()
                    .requireProofKey(true)
                    .requireAuthorizationConsent(true)
                    .build())
            .tokenSettings(TokenSettings.builder()
                    .accessTokenTimeToLive(Duration.ofMinutes(10))
                    .refreshTokenTimeToLive(Duration.ofDays(7))
                    .reuseRefreshTokens(false)
                    .build())
            .build();

    RegisteredClient workerService = RegisteredClient
            .withId(UUID.randomUUID().toString())
            .clientId("orders-worker")
            .clientSecret(passwordEncoder.encode(
                    secretProvider.require("orders-worker-client-secret")))
            .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(
                    AuthorizationGrantType.CLIENT_CREDENTIALS)
            .scope("orders.read")
            .tokenSettings(TokenSettings.builder()
                    .accessTokenTimeToLive(Duration.ofMinutes(5))
                    .build())
            .build();

    return new InMemoryRegisteredClientRepository(
            ordersWeb, workerService);
}
~~~

`secretProvider` in the example is an abstraction that reads secrets from a secret store; never create a literal client secret and commit it. Public clients use `ClientAuthenticationMethod.NONE` and require PKCE; they cannot keep a client secret secure. Redirect URIs must be registered with exact matching, without wildcards or loose prefix checks.

`SecretProvider` is an application-defined interface implemented via an adapter to a Secret Manager/KMS; it is not a built-in class in Spring Authorization Server.

Confidential clients can use `client_secret_basic` as in the example. For production, consider stronger methods such as `private_key_jwt` or mTLS where supported by the ecosystem; store secrets/private keys in Secret Manager/KMS and rotate per policy. Only grant the grant types and scopes the client actually needs.

An in-memory repository is unsuitable for production: registered clients are lost on restart and changes are hard to govern. Use `JdbcRegisteredClientRepository` or a durable implementation with provisioning, review, audit, and client revocation processes.

### 4.4. Restrict Audience and Custom Claims

The Resource Server must know which API a token was issued for. A token customizer can be used to set the audience on the access token:

~~~java
@Bean
OAuth2TokenCustomizer<JwtEncodingContext> accessTokenCustomizer() {
    return context -> {
        if (OAuth2TokenType.ACCESS_TOKEN.equals(context.getTokenType())) {
            context.getClaims().audience(List.of("orders-api"));
        }
    };
}
~~~

Ensure this customizer applies specifically to the Orders API token profile. If the Authorization Server serves multiple resource servers, the audience must be determined from verified resource indicators/authorization grants and an allow-list; do not assign a shared audience to every token.

Only add tenant claims or roles if the API needs them and the data source has been verified. For example, tenant context must come from a membership/policy service after the user selects a tenant and the server checks permissions. Never copy `tenant_id`, `role`, or scopes from client query parameters, headers, or request bodies into a JWT.

For Client Credentials tokens, the principal is the client/service. Do not fabricate claims pretending there is an interactive user. The Resource Server needs to distinguish user-representing tokens from workload-representing tokens if API policies differ.

## 5. User Authentication and Consent

The Authorization Server needs a mechanism to authenticate users before issuing an authorization code. The lab can integrate `UserDetailsService` or an existing identity provider. Password data must be stored as password verifiers using a dedicated algorithm, salt, and appropriate parameters; never store plaintext, never log passwords, and never put passwords into tokens.

If using a user store within the same application, at a minimum you need:

- Active/locked account status and password change/reset workflows.
- MFA or step-up authentication for sensitive operations based on the threat model.
- Rate limiting and brute-force/credential-stuffing detection.
- Proper session management and Secure/HttpOnly/SameSite cookies.
- Auditing of logins, failures, consent, and security changes.
- Procedures to revoke sessions and refresh tokens when an account is locked or permissions are revoked.

Consent allows users to see which scopes a client is requesting and decide whether to approve per policy. Do not display or request broader scopes than needed. Consent records must be stored per client/user and be revocable.

For systems that already have an IdP, it is usually better to let the IdP handle passwords/MFA and use the Authorization Server in a federation or appropriate integration model, rather than creating an unnecessary additional password store.

## 6. Protocol Endpoints and Token Issuance Flows

The Authorization Server exposes endpoints according to configuration. Common default paths in Spring Authorization Server include:

| Endpoint | Purpose |
| --- | --- |
| `/oauth2/authorize` | Initiates an authorization request |
| `/oauth2/token` | Exchanges an authorization code or valid grant for tokens |
| `/.well-known/openid-configuration` | OIDC discovery metadata |
| `/oauth2/jwks` | Publishes public keys |
| `/userinfo` | Returns authorized user claims via OIDC UserInfo |
| `/oauth2/introspect` | Checks opaque/reference token status when configured |
| `/oauth2/revoke` | Revokes tokens as supported by the server |

Actual paths can be changed via `AuthorizationServerSettings` and OIDC configuration. Only expose required endpoints; protect management endpoints and the database from public access.

### 6.1. Authorization Code + PKCE

This is the primary flow for public clients such as SPAs, mobile apps, or native apps:

1. The client generates a random, unpredictable `code_verifier`, retains it for the transaction session, and computes `code_challenge = BASE64URL(SHA256(code_verifier))`.
2. The client redirects the browser to the authorization endpoint with `response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge`, and `code_challenge_method=S256`.
3. The Authorization Server authenticates the user, requests consent if required by policy, and returns an authorization code via the registered redirect URI.
4. The client sends the code, redirect URI, and `code_verifier` to the token endpoint.
5. The Authorization Server validates the code, client, redirect URI, expiry, single-use state, and PKCE verifier.
6. If valid, the server issues an access token and a refresh token if permitted by client/policy.

Example authorization request (illustrative values only):

~~~text
GET /oauth2/authorize?
  response_type=code
  &client_id=orders-web
  &redirect_uri=http%3A%2F%2F127.0.0.1%3A8080%2Flogin%2Foauth2%2Fcode%2Forders-web
  &scope=orders.read
  &state=<random-state>
  &nonce=<random-nonce>
  &code_challenge=<BASE64URL-SHA256-CHALLENGE>
  &code_challenge_method=S256
~~~

`state` protects against CSRF/correlation attacks in the authorization response and must be verified by the client. With OIDC, use `nonce` to bind the ID token to the authentication request and validate `nonce` when receiving the ID token. PKCE protects the authorization code from being exchanged by a party without the verifier.

Do not use `plain` if `S256` is supported. Redirect URIs must match registered URIs exactly; never allow redirects to arbitrary user-supplied domains.

Token request after the client receives the code:

~~~http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=orders-web&
code=<authorization-code>&
redirect_uri=http%3A%2F%2F127.0.0.1%3A8080%2Flogin%2Foauth2%2Fcode%2Forders-web&
code_verifier=<original-code-verifier>
~~~

Public clients do not send a client secret because they cannot keep a secret secure. The Authorization Server must verify PKCE and all client/redirect URI constraints before issuing tokens.

### 6.2. Client Credentials for Worker Service

A service-to-service flow has no interactive user. The client authenticates with the Authorization Server and requests granted scopes:

~~~bash
curl --user "$ORDERS_WORKER_CLIENT_ID" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "scope=orders.read" \
  https://id.example.test/oauth2/token
~~~

The `curl` command above prompts interactively for the password after sending the username. For CI or automated environments, use an HTTP client that reads credentials from a secret store or secure credential injection; avoid putting secrets directly on the command line, in shell history, or in CI logs. In production, prefer workload identity, `private_key_jwt`, or mTLS when supported by the provider. The service should only receive minimal scopes, an exact audience, and a short TTL.

A Client Credentials token represents the client/workload. Do not use this token to impersonate a user's actions. If on-behalf-of delegation is needed, use an appropriate flow/token exchange and keep actor/subject semantics explicit.

### 6.3. Refresh Token

A refresh token is used at the token endpoint to request a new access token. Only issue it when allowed by client, grant, and policy; not every client needs a refresh token. For public clients, protect refresh tokens in client storage and consider sender constraints/rotation depending on support.

The `reuseRefreshTokens(false)` setting in the example requires issuing a new refresh token upon a successful refresh. When an old token is reused, the server must reject the invalidated token. If revoking the entire token family/session upon reuse detection is required, a family-tracking mechanism and corresponding policy are needed; do not assume enabling rotation alone automatically resolves all reuse scenarios.

## 7. Persisting Authorizations, Clients, and Consent

The Authorization Server must retain sufficient state to validate authorization codes, refresh tokens, consent, revocation, and auditing. Stored data may include:

- Registered client: client ID, client authentication method, grant types, redirect URIs, scopes, and token settings.
- Authorization: principal/client, grant, authorized scopes, access/refresh token metadata, and status.
- Consent: user, client, and approved scopes.
- Signing key metadata: key ID, algorithm, active/retiring status, and published public key.
- Session/account state: authentication status and required policies, depending on the application's storage model.

With Spring Authorization Server, you can use `JdbcRegisteredClientRepository`, `JdbcOAuth2AuthorizationService`, and `JdbcOAuth2AuthorizationConsentService`. Use the schema/migrations matching the exact library version; control database read access, encrypt backups, and do not expose authorization tables via business APIs.

### Storage Rules

1. Never store plaintext passwords. Use dedicated password hashing or an external IdP.
2. Never log access tokens, refresh tokens, authorization codes, client secrets, or private keys.
3. Restrict read access to authorization/consent tables; this data may contain tokens or sensitive metadata.
4. Set retention and cleanup policies for expired authorization codes/token state.
5. Audit client registration/modification, redirect URI changes, permission grants, consent, and revocations.
6. Use a durable database, encrypted backups, tested restores, and reviewed migrations.
7. Separate dev/test data from production; never copy real tokens/credentials into lab environments.

### Revocation and JWT Access Tokens

Self-contained JWTs can be verified offline by Resource Servers. Deleting an authorization record at the Authorization Server does not automatically stop all Resource Servers from accepting already-issued JWTs. To shorten validity after revocation, combine short access token TTLs with introspection/reference tokens, denylists, session/policy versioning, or state-checking mechanisms appropriate to the risk level.

Do not confuse a revocation endpoint with a guarantee that every JWT is immediately invalidated everywhere. You must clearly define the maximum time a revoked token may still be accepted and how each Resource Server receives revocation status.

## 8. Integrating the Orders Resource Server

The Orders API must verify access tokens independently. It must not trust a token simply because the request passed through an API Gateway or because the client previously logged in successfully.

### 8.1. Resource Server Configuration

Example issuer and audience configuration:

~~~java
@Bean
JwtDecoder ordersJwtDecoder(
        @Value("${app.security.issuer}") String issuer) {

    NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> audienceValidator = jwt -> {
        if (jwt.getAudience().contains("orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }

        OAuth2Error error = new OAuth2Error(
                "invalid_token",
                "Required audience is missing",
                null
        );
        return OAuth2TokenValidatorResult.failure(error);
    };

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                    JwtValidators.createDefaultWithIssuer(issuer),
                    audienceValidator
            )
    );

    return decoder;
}
~~~

Filter chain configuration for the API:

~~~java
@Configuration
@EnableMethodSecurity
@EnableWebSecurity
class OrdersResourceServerSecurity {

    @Bean
    SecurityFilterChain ordersApiChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

If the application uses Spring Boot auto-configured properties, you can set `issuer-uri` and add the audience validator in the decoder bean. Avoid declaring two competing decoders in the same application context. Production requires HTTPS, appropriate timeouts/retries/caching for discovery/JWKS, outbound network controls, and key provider health monitoring.

### 8.2. Scope Checks at Endpoints

~~~java
@RestController
@RequestMapping("/api/orders")
class OrdersController {

    @GetMapping
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    List<OrderDto> listOrders() {
        return orderService.listForCurrentTenant();
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    OrderDto createOrder(@RequestBody CreateOrderRequest request) {
        return orderService.createForCurrentTenant(request);
    }
}
~~~

This simplified example assumes the service resolves tenant context from the verified authentication and applies tenant filtering in the repository. Scopes only determine the action type; they do not replace per-resource permission checks or tenant boundaries.

Commonly expected HTTP results:

- `401 Unauthorized` when the token is missing, signature is invalid, issuer/audience is wrong, or token is expired.
- `403 Forbidden` when the token is valid but lacks the required scope/permission or access to the resource.
- `404 Not Found` may be used consistently for resources belonging to another tenant to minimize leaking data existence.

## 9. Testing the Authorization Server and Resource Server

Test both the token issuance flows and API behavior. Do not merely test a JWT creation helper; prove that the filter chains, decoder, client policies, and persistence work together.

### 9.1. Testing Client Credentials

Integration test example using MockMvc; the test configuration must include a registered client and a test-managed secret fixture:

~~~java
@Test
void clientCredentialsIssuesOrdersReadToken() throws Exception {
    mockMvc.perform(post("/oauth2/token")
            .with(httpBasic("orders-worker", testClientSecret))
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("grant_type", "client_credentials")
            .param("scope", "orders.read"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.access_token").isNotEmpty())
        .andExpect(jsonPath("$.token_type").value("Bearer"))
        .andExpect(jsonPath("$.expires_in").isNumber())
        .andExpect(jsonPath("$.scope").value("orders.read"));
}
~~~

This test verifies that the token endpoint accepts the authenticated client and issues the correct scope. After receiving the access token, decode it with a test decoder to verify issuer, audience, timestamps, and the absence of secret claims.

### 9.2. Testing Token Validation

| Case | Token/Request | Expected Result |
| --- | --- | --- |
| AS-01 | Valid client requests granted scope | Token is issued |
| AS-02 | Wrong client secret | Token endpoint returns appropriate OAuth error |
| AS-03 | Client requests ungranted scope | Token endpoint returns `invalid_scope` per OAuth policy |
| AS-04 | Authorization Code missing PKCE verifier or wrong verifier | Token is not issued |
| AS-05 | Redirect URI does not match registered URI | Authorization request is rejected |
| AS-06 | Authorization code already used or expired | Cannot be exchanged for a token |
| RS-01 | JWT with valid signature, right issuer/audience | API accepts if scope/permissions suffice |
| RS-02 | JWT signed with untrusted key | 401 |
| RS-03 | Issuer mismatch | 401 |
| RS-04 | Audience does not include `orders-api` | 401 |
| RS-05 | Token expired or before `nbf` | 401 |
| RS-06 | Valid token but missing `orders.read` | 403 |
| RS-07 | Has read scope but calls write endpoint | 403 |
| RT-01 | Valid refresh token, matching client | Issues new access token per policy |
| RT-02 | Old refresh token reused after rotation | Rejected; handles token family/session per policy |
| RT-03 | Revoked refresh token or locked session | Does not issue new token |

### 9.3. Testing Authorization Code + PKCE

Testing this flow via browser/MockMvc or a test harness can:

1. Generate a random verifier/challenge according to PKCE S256.
2. Send an authorization request with client ID, redirect URI, scope, state, and challenge.
3. Authenticate the user with a test user store and approve consent if required.
4. Retrieve the authorization code from the redirect response in the test environment.
5. Send the token request with the code and original verifier.
6. Verify the token has the right issuer/audience/scope.
7. Repeat with a wrong verifier, wrong redirect URI, and already-used code; all must be rejected.

Do not use Spring Security test helpers that pre-populate an `Authentication` to claim you tested token decoding. When testing the Resource Server, send a real signed compact JWT via the Bearer header so the decoder and filter chain actually execute.

### 9.4. Verifying No Secrets Are Issued

~~~java
@Test
void accessTokenContainsNoCredentialClaims() {
    Jwt jwt = testJwtDecoder.decode(issueTestAccessToken());

    assertThat(jwt.getClaims()).doesNotContainKeys(
            "password",
            "client_secret",
            "api_key",
            "private_key",
            "database_password",
            "refresh_token"
    );
}
~~~

The list above is illustrative. Add any internal aliases/claims that could potentially hold credentials to your test policy. Also review logs/traces/APM to confirm that Authorization headers and tokens are not logged.

## 10. Milestone-by-Milestone Practice Workflow

Break the project into milestones so outputs can be verified after each step:

| Milestone | Tasks | Output to Prove |
| --- | --- | --- |
| M1 — Contract | Finalize issuer, audience, scopes, client types, TTL, and flows | Token contract documented |
| M2 — Bootstrap | Create Spring Boot app, security chains, issuer settings, JWK source | Discovery and JWKS endpoints work |
| M3 — Clients | Register PKCE public client and confidential worker client | Client policy/redirect URI/scopes are accurate |
| M4 — User auth | Integrate user store/IdP, login, and consent | User only receives code after auth/consent |
| M5 — Token issuance | Configure JWT claims, audience, TTL, signing key | Access token matches profile, no secrets |
| M6 — Resource Server | Configure decoder, issuer/audience validators, and scopes | Orders API accepts only valid tokens |
| M7 — Persistence | Persist registered clients, authorizations, consent | Restarts do not lose required state |
| M8 — Lifecycle | Refresh rotation, revoke, key rotation, and session handling | Stale/reused/revoked tokens handled per policy |
| M9 — Security tests | Run positive/negative/integration tests | Test matrix passes |
| M10 — Operations | TLS, KMS/HSM, rate limits, audit, alerts, and backups | Operational checklist reviewed |

Do not mark a milestone complete simply because an endpoint returns HTTP 200. Verify claims, scopes, audience, token state, and actual Resource Server access control.

## 11. Pre-Production Security Checklist

- [ ] HTTPS only; public issuer matches metadata and Resource Server configuration.
- [ ] Authorization Code + PKCE S256 for public clients; no password grant.
- [ ] Exact redirect URIs, no wildcards; validate `state` and OIDC `nonce`.
- [ ] Client authentication method matches client type; no secrets embedded in SPAs/mobile apps.
- [ ] Minimal scopes, specific audience; enforce resource/tenant authorization in the API.
- [ ] Private signing keys protected by KMS/HSM/keystore; rotation and compromise plan in place.
- [ ] JWKS publish/refresh and key overlap tested.
- [ ] Appropriate access token TTL; refresh token rotation/reuse detection/revocation policy defined.
- [ ] Durable persistence for clients, authorizations, and consent; database/backups protected.
- [ ] Login has MFA/abuse protection aligned with risk; session/cookie/CSRF/CORS configured.
- [ ] Rate limit token and login endpoints; monitor brute-force attempts and validation errors.
- [ ] Never log access tokens, refresh tokens, authorization codes, passwords, client secrets, or private keys.
- [ ] Auditing in place for client registration, redirect URI changes, consent, token issuance/revocation, and key rotation.
- [ ] Incident response, backup/restore, patching, and periodic configuration review procedures established.

## 12. Common Project Pitfalls

**Using a random signing key on every restart:** currently valid tokens immediately become unverifiable. Use durable keys and a rotation process with overlap.

**Omitting audience:** tokens issued for one API can be replayed against another API if APIs only verify signature/issuer. Set audience and validate it at every Resource Server.

**Granting broad scopes to all clients:** a compromised client gains excessive permissions. Register scopes per client, grant, and use case.

**Letting public clients hold client secrets:** secrets in JavaScript/mobile packages can be extracted. Use PKCE and proper public-client registration.

**Using refresh tokens without rotation:** stolen tokens can be used indefinitely. Configure rotation, reuse detection, and token family/session revocation.

**Trusting client-supplied claims:** clients set tenant/role/scope themselves in the request. The Authorization Server must only issue claims from verified data and policies.

**Testing controllers only with mock JWTs:** bypasses decoder, signature, issuer, and audience checks. Use real signed tokens through the filter chain in integration tests.

**Assuming JWT revocation takes effect immediately everywhere:** Resource Servers may verify JWTs offline until expiration. Explicitly define the revocation mechanism and maximum revocation window.

## 13. Capstone Exercise

**Scenario:** You need to build an Authorization Server for the Orders API with two clients: Orders Web (SPA) and Orders Worker (backend). Orders Web needs to read orders of the logged-in user; Orders Worker runs scheduled sync jobs and only needs to read data under service permissions.

1. Choose the grant type and client authentication method for each client.
2. State how PKCE protects the authorization code and why an SPA must not hold a client secret.
3. Propose distinct audiences, scopes, and TTLs for the two token types.
4. Explain why the Worker token should not fabricate a user `sub`.
5. Describe how to protect signing keys, publish JWKS, and rotate keys.
6. Design refresh token rotation/reuse handling for Orders Web.
7. State how the Orders API validates issuer, audience, scopes, and tenant/resource boundaries.
8. List at least five negative tests before release.

**Answer Key:**

- Orders Web: Authorization Code + PKCE S256, public client, fixed redirect URI, minimal user-facing scopes.
- Orders Worker: Client Credentials, confidential client authentication via secret store or workload identity/`private_key_jwt`/mTLS where supported.
- Both tokens must have an audience scoped to the Orders API; scopes and TTLs are restricted per client/use case. The Worker token represents a service principal.
- Signing keys reside in KMS/HSM/keystore, JWKS publishes public keys, and key rotation includes overlap and cache monitoring.
- Web refresh tokens are protected, rotated on use, detect reuse, and revoke the session/token family per policy.
- The Orders API verifies signature, issuer, audience, lifetime, scopes, and resource/tenant permissions; never trusts client-supplied tenant values.
- Negative tests include wrong client secret, wrong redirect URI, wrong PKCE verifier, code reuse, wrong issuer/audience, invalid signature, expired token, missing scope, refresh token reuse, and revoked token.

## Key Takeaways

- The Authorization Server authenticates and issues tokens; the Resource Server verifies tokens and enforces permissions.
- Use Authorization Code + PKCE for public clients and Client Credentials for service principals.
- Tokens must have the right issuer, audience, expiry, and scopes; never contain passwords or secrets.
- Signing keys must be protected, JWKS publishes public keys, and rotation must include overlap.
- Persist registered clients, authorizations, consent, and refresh state durably; explicitly define revocation and reuse detection.
- Test protocol flows, decoders, HTTP filter chains, audience/scopes, and tenant/resource authorization.
- Completing the lab does not mean the Authorization Server is production-ready; security review, operations, and change control are required.

### References

- [Spring Authorization Server — Reference](https://docs.spring.io/spring-authorization-server/reference/)
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
