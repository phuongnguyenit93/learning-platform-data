# Building the Authorization Server

> **Chapter:** Hands-On Project  
> **Lesson:** Building the Authorization Server  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Project Goal:** Build an OAuth 2.0 Authorization Server using Spring Authorization Server, issue opaque/reference access tokens, verify on the Resource Server via introspection, manage Client credentials, scopes, audiences, lifetimes, and token revocation; store authorization state durably, test failure cases, and prepare for operations.

This project builds a service-to-service flow with complete trust boundaries:

- **Authorization Server (AS):** authenticates OAuth Clients, issues opaque access tokens, stores authorization state, and provides introspection/revocation endpoints.
- **OAuth Client:** obtains tokens using the Client Credentials grant and calls the Resource API.
- **Resource Server (RS):** verifies tokens via AS introspection, checks audience/scope, and enforces business authorization.
- **Database:** stores Registered Clients and OAuth authorizations.
- **Operations:** protects credentials, TLS, cache/revocation semantics, observability, and incident response.

We use Spring Boot, Spring Security, and Spring Authorization Server. Choose compatible versions according to the official BOM and compatibility matrix at implementation time; do not arbitrarily mix Boot, Security, and Authorization Server versions. Code samples are learning skeletons and must be built and have integration tests run with the exact dependency versions before production.

## 1. Architecture and complete flow

### 1.1. Component diagram

~~~mermaid
flowchart LR
    C["OAuth Client<br/>batch-worker"] -->|"1. Client Credentials"| AS["Authorization Server"]
    AS --> DB[("Authorization DB")]
    AS -->|"2. Opaque access token"| C
    C -->|"3. Bearer token"| RS["Resource Server<br/>orders-api"]
    RS -->|"4. Introspection + RS authentication"| AS
    AS --> DB
    RS -->|"5. active + aud + exp + scope"| P["Authorization policy"]
    P -->|"6. Allow / deny"| API["Orders API"]
~~~

### 1.2. Sequence diagram

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Authorization DB
    participant RS as Orders Resource Server

    C->>AS: POST /oauth2/token (client authentication)
    AS->>DB: Load RegisteredClient and grant policy
    AS->>DB: Persist authorization
    AS-->>C: access_token (opaque), token_type, expires_in
    C->>RS: GET /api/orders with Bearer token
    RS->>AS: POST /oauth2/introspect (RS client authentication)
    AS->>DB: Resolve token and current authorization state
    DB-->>AS: Token metadata / revoked state
    AS-->>RS: active, scope, aud, exp, sub, client_id
    RS->>RS: Validate profile, audience, expiry and scope
    RS-->>C: 200 or 401/403
~~~

### 1.3. Trust flow

1. The OAuth Client authenticates with the AS using a confidential-client credential.
2. The AS checks Client registration, grant type, allowed scopes, and token settings.
3. The AS issues a reference access token and persists the authorization state.
4. The Client sends the token as a Bearer credential to the RS over TLS.
5. The RS authenticates itself with the AS at the introspection endpoint.
6. The AS returns the active state and metadata according to the profile.
7. The RS checks audience, expiration, scope, and domain authorization before processing the request.

RS caller authentication and the access token presented by the Client are two different credentials. Do not use a shared secret across all Resource Servers.

### 1.4. Scope of the hands-on project

The baseline version focuses on the **Client Credentials grant** for service-to-service communication. It does not implement user login, consent UI, federation, multi-tenant administration, or OIDC. The Authorization Code + PKCE extension is outlined at the end of the lesson; do not enable unnecessary grants just to have more endpoints.

## 2. Deliverables and acceptance criteria

Upon completion, the project must demonstrate:

- The AS starts up with clearly configured issuer and OAuth endpoints.
- A valid Client obtains a reference/opaque access token.
- The token is not a JWT that Clients/RS can decode on their own.
- The RS calls introspection using its own credential.
- An active token with the right audience and scope is allowed to call the API.
- Inactive, expired, or wrong-audience tokens are rejected.
- A valid token lacking the required scope receives 403 per the API contract.
- Revocation renders the token inactive according to the AS consistency/freshness guarantees.
- Client secrets are not stored in source control or logs.
- Registered Clients and authorization state are persisted via JDBC in environments requiring persistence.
- Integration tests verify the raw Bearer header, introspection requests, and no-side-effect behavior.

### 2.1. Definition of Done

| Item | Evidence |
|---|---|
| AS startup | Health/readiness and issuer configuration |
| Client registration | RegisteredClient in the database |
| Opaque issuance | Token response and opaque validation path |
| Introspection | HTTP integration test returning active=true |
| Authorization | Audience/scope positive and negative tests |
| Revocation | Token active=false after revoke |
| Persistence | Restart does not lose Registered Clients/authorizations |
| Secret hygiene | Scan of repo/logs/test artifacts |
| Resilience | AS timeout/TLS/5xx fail-closed tests |
| Documentation | Runbook and config profiles |

### 2.2. What must not be treated as acceptance

- A token that merely "looks random".
- HTTP 200 from introspection without checking active.
- active=true without checking audience or scope.
- Unit tests mocking the principal without testing the HTTP Bearer flow.
- Hardcoded secrets because the repository is private.
- An in-memory H2 demo called production persistence.
- A long cache TTL while claiming immediate revocation.

## 3. Technologies and dependencies

### 3.1. Recommended stack

| Component | Technology |
|---|---|
| Language/runtime | Java LTS supported by the organization |
| Framework | Spring Boot |
| Security | Spring Security |
| Authorization Server | Spring Authorization Server |
| Persistence | PostgreSQL or JDBC-compatible database |
| Migration | Flyway or Liquibase |
| Resource Server | Spring Security OAuth2 Resource Server |
| Tests | JUnit, Spring Security Test, MockMvc/WebTestClient, Testcontainers |
| Telemetry | Micrometer/OTel per platform |

### 3.2. Dependencies for the Authorization Server

Illustrative Maven dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-oauth2-authorization-server</artifactId>
        <version>VERSION_COMPATIBLE_WITH_BOOT_BOM</version>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The version placeholder must be replaced with a verified compatible version. Do not leave literal placeholders in builds used for release.

### 3.3. Dependencies for the Resource Server

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

There is no need to add the Authorization Server dependency to the RS just to introspect. The Resource Server uses OAuth2 Resource Server support and a configured introspection endpoint.

### 3.4. Why choose REFERENCE tokens?

Spring Authorization Server supports the REFERENCE access token format. The AS holds the authorization state and the RS looks up the state via introspection. If SELF_CONTAINED is chosen, the AS typically issues a JWT access token and the RS can verify it locally using keys/claims. This project intentionally uses REFERENCE for access tokens.

### 3.5. Is a JWK signing key needed?

The service-to-service baseline only issues opaque access tokens, does not enable OIDC, and does not issue JWT access tokens, so there is no need to generate a signing key just to make tokens opaque. If OIDC ID Tokens or JWT access tokens are enabled later, a JWK lifecycle, key rotation, JWKS endpoint, and separate tests must be added. Do not confuse a Client secret with a signing key.

## 4. Project structure

You can use a multi-module repository or two independent applications. Illustrative structure:

~~~text
opaque-auth-lab/
  authorization-server/
    src/main/java/com/example/auth/
      AuthorizationServerApplication.java
      SecurityConfiguration.java
      AuthorizationPersistenceConfiguration.java
      ClientRegistrationConfiguration.java
      TokenConfiguration.java
    src/main/resources/
      application.yml
      db/migration/
        V1__authorization_server_schema.sql
  orders-api/
    src/main/java/com/example/orders/
      OrdersApiApplication.java
      ResourceServerConfiguration.java
      OrdersController.java
      OrderAuthorizationService.java
    src/main/resources/
      application.yml
  integration-tests/
    src/test/java/com/example/security/
      TokenIssuanceIntegrationTest.java
      IntrospectionIntegrationTest.java
      RevocationIntegrationTest.java
      AuthorizationPolicyIntegrationTest.java
  README.md
~~~

### 4.1. Package responsibilities

- SecurityConfiguration: endpoint filter chains and Authorization Server settings.
- AuthorizationPersistenceConfiguration: JDBC repositories.
- ClientRegistrationConfiguration: Client registration/seed workflow.
- TokenConfiguration: access-token generator and custom claims.
- ResourceServerConfiguration: introspector, audience validator, and HTTP authorization rules.
- OrdersController: demo API; does not parse tokens itself.
- integration-tests: verifies the wire contract between Client, AS, and RS.

### 4.2. Do not merge AS and RS for demo convenience

Both applications can run in the same repository, but keep two process/configuration boundaries. If the AS and RS share a process in production, there must be an architectural reason and Client credentials, endpoints, policies, and operational ownership must still be separated.

## 5. Initializing the Authorization Server application

### 5.1. Main class

~~~java
package com.example.auth;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class AuthorizationServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(AuthorizationServerApplication.class, args);
    }
}
~~~

### 5.2. Basic configuration

~~~yaml
server:
  port: 9000
  forward-headers-strategy: framework

spring:
  application:
    name: authorization-server
  datasource:
    url: jdbc:postgresql://localhost:5432/oauth_auth
    username: oauth_auth
    password: LOCAL_DEV_PASSWORD_ONLY
  flyway:
    enabled: true

logging:
  level:
    org.springframework.security: INFO
~~~

LOCAL_DEV_PASSWORD_ONLY is an illustrative local value only; do not use this literal in production. Production injects the database credential from a secret manager. If running behind a reverse proxy, only trust forwarded headers from explicitly configured proxies; do not trust headers sent directly by Internet Clients.

### 5.3. Issuer must be stable

The issuer is the identity of the Authorization Server and must match the URL trusted by Clients/RS. Local environments can use http://localhost:9000; production uses a canonical HTTPS URL. Do not allow the issuer to change based on an untrusted Host header.

### 5.4. Authorization Server settings

~~~java
@Bean
AuthorizationServerSettings authorizationServerSettings() {
    return AuthorizationServerSettings.builder()
        .issuer("http://localhost:9000")
        .build();
}
~~~

Spring Authorization Server provides default endpoints such as token, introspection, and revocation. Only override endpoint paths when explicitly required, and update discovery/configuration/tests synchronously.

## 6. Configuring security filter chains for the Authorization Server

Authorization Server endpoints require a separate chain, placed before the regular application chain. The second chain handles routes outside OAuth endpoints.

### 6.1. Authorization Server chain

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.authorization.config.annotation.web.configurers.OAuth2AuthorizationServerConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain authorizationServerSecurityFilterChain(
            HttpSecurity http) throws Exception {

        OAuth2AuthorizationServerConfigurer authorizationServer =
            OAuth2AuthorizationServerConfigurer.authorizationServer();

        http
            .securityMatcher(authorizationServer.getEndpointsMatcher())
            .with(authorizationServer, Customizer.withDefaults())
            .authorizeHttpRequests(authorize ->
                authorize.anyRequest().authenticated());

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurityFilterChain(
            HttpSecurity http) throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health", "/actuator/info").permitAll()
                .anyRequest().denyAll());

        return http.build();
    }
}
~~~

This is the API style of modern Spring Authorization Server releases; verify packages/builders against the pinned BOM version. If the project uses a different API or multiple chains, verify matcher order and endpoint matchers with integration tests.

### 6.2. Why are two chains needed?

- OAuth endpoints use protocol-specific filters/providers.
- The Client Credentials baseline does not need form login/user store; the second chain denies routes not belonging to OAuth endpoints. When extending to Authorization Code + PKCE, intentionally add a user authentication chain and form login.
- Order 1 ensures the OAuth endpoint matcher is evaluated first.
- The second chain must not open the entire application with permitAll.
- Health endpoints are only public if deployment policy permits; production may expose them via an internal management port.

### 6.3. Do not use form login instead of Client authentication

Client Credentials requests use Client authentication such as client_secret_basic or private_key_jwt/mTLS per profile. Form login authenticates users. Do not send user username/password to the token endpoint using the password grant; the Resource Owner Password Credentials grant is no longer recommended for new designs.

## 7. Persisting Registered Clients and authorization state with JDBC

An in-memory repository is convenient for demos but loses state on restart. The project uses JDBC repositories for Registered Clients and authorization records.

### 7.1. Data access beans

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.server.authorization.JdbcOAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.OAuth2AuthorizationService;
import org.springframework.security.oauth2.server.authorization.client.JdbcRegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;

@Configuration
public class AuthorizationPersistenceConfiguration {

    @Bean
    RegisteredClientRepository registeredClientRepository(
            JdbcTemplate jdbcTemplate) {
        return new JdbcRegisteredClientRepository(jdbcTemplate);
    }

    @Bean
    OAuth2AuthorizationService authorizationService(
            JdbcTemplate jdbcTemplate,
            RegisteredClientRepository clients) {
        return new JdbcOAuth2AuthorizationService(
            jdbcTemplate, clients);
    }
}
~~~

### 7.2. Database schema

Spring Authorization Server distributes SQL schemas for its JDBC repositories. Use the exact schema bundled with the pinned dependency version; place the corresponding contents into the application's Flyway/Liquibase migrations. Tables typically include:
- oauth2_registered_client
- oauth2_authorization
- oauth2_authorization_consent if the consent flow is enabled

Do not rewrite the schema from memory or copy a schema from another version. Migrations must be reviewed, versioned, and tested for upgrades from older databases.

### 7.3. Data retention

Authorization records may store access tokens, refresh tokens, authorization code metadata, or token attributes depending on the grant. Define retention, cleanup, encryption-at-rest, backup access, and deletion policies. Do not export raw token values in database dumps/logs.

### 7.4. Transactions and consistency

Token issuance, authorization persistence, and revocation must have consistent semantics. If the AS returns a token successfully but the state is not saved, introspection may not find the token. Integration tests must verify transaction/error behavior against a real database or Testcontainers.

## 8. Registering an OAuth Client and configuring the REFERENCE token format

### 8.1. RegisteredClient for Client Credentials

~~~java
package com.example.auth;

import java.time.Duration;
import java.util.UUID;

import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;
import org.springframework.security.oauth2.server.authorization.settings.OAuth2TokenFormat;
import org.springframework.security.oauth2.server.authorization.settings.TokenSettings;

@Configuration
public class ClientRegistrationConfiguration {

    @Bean
    CommandLineRunner seedDemoClient(
            RegisteredClientRepository clients,
            PasswordEncoder passwordEncoder) {

        return args -> {
            if (clients.findByClientId("batch-worker") == null) {
                String secret = requireEnvironment("BATCH_WORKER_CLIENT_SECRET");
                RegisteredClient client = RegisteredClient
                    .withId(UUID.randomUUID().toString())
                    .clientId("batch-worker")
                    .clientSecret(passwordEncoder.encode(secret))
                    .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
                    .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
                    .scope("orders.read")
                    .scope("orders.write")
                    .tokenSettings(TokenSettings.builder()
                        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
                        .accessTokenTimeToLive(Duration.ofMinutes(5))
                        .build())
                    .clientSettings(ClientSettings.builder()
                        .requireAuthorizationConsent(false)
                        .build())
                    .build();

                clients.save(client);
            }
        };
    }

    private static String requireEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(name + " must be provided");
        }
        return value;
    }
}
~~~

This snippet illustrates seeding a Client for a local lab. In production, manage registrations through a protected administrative workflow rather than seeding secret Clients from the environment using a runner on every deployment. The runner only inserts if the client does not already exist and does not update rotated secrets.

### 8.2. PasswordEncoder

~~~java
@Bean
PasswordEncoder passwordEncoder() {
    return new BCryptPasswordEncoder();
}
~~~

Use a Spring-supported password encoder that complies with organizational policy. If using DelegatingPasswordEncoder, ensure hashes stored in the database carry the appropriate encoding prefix. Client secrets must have sufficient entropy, be rotated, and never logged.

### 8.3. Token settings

- REFERENCE: requests an opaque/reference access token.
- accessTokenTimeToLive: lifetime of the access token.
- refreshTokenTimeToLive: configure only if the grant/client requires refresh tokens.
- Reuse/rotation settings: configure according to grant and version support.

The Client Credentials grant does not issue refresh tokens under standard flow; the Client requests a new token when the access token expires. Do not enable refresh tokens for machine clients without a specific reason and policy.

### 8.4. Do not use one Client for every role

In production, separate:
- OAuth Clients requesting tokens (e.g., batch-worker).
- Resource Server clients calling introspection (e.g., orders-api-rs).
- Administrative clients managing registrations/revocation if needed.

Each credential has its own least privilege, owner, rotation, and audit trail. The base demo can use a single registration for simplicity, but production architecture should separate identities.

## 9. Registering a separate Resource Server client for introspection

The RS acts as a confidential client when calling introspection. Create a separate registration rather than using the machine client credential that calls the Orders API.

### 9.1. Seed the Resource Server caller

Add this block into the same CommandLineRunner after registering batch-worker. Check existence independently so that an already-existing Client does not prevent the remaining registration from being created:

~~~java
if (clients.findByClientId("orders-api-rs") == null) {
    RegisteredClient resourceServerClient = RegisteredClient
        .withId(UUID.randomUUID().toString())
        .clientId("orders-api-rs")
        .clientSecret(passwordEncoder.encode(
            requireEnvironment("ORDERS_API_RS_CLIENT_SECRET")))
        .clientAuthenticationMethod(ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
        .authorizationGrantType(AuthorizationGrantType.CLIENT_CREDENTIALS)
        .scope("introspection.call")
        .tokenSettings(TokenSettings.builder()
            .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
            .accessTokenTimeToLive(Duration.ofMinutes(2))
            .build())
        .clientSettings(ClientSettings.builder()
            .requireAuthorizationConsent(false)
            .build())
        .build();

    clients.save(resourceServerClient);
}
~~~

The requireEnvironment function is an application helper you must write to verify the environment variable is non-blank. The introspection.call scope in the example is illustrative registration metadata; do not assume Spring automatically interprets that scope as permission to introspect.

### 9.2. Authorization of the introspection caller

OAuth 2.0 Token Introspection requires the endpoint to be protected and the AS to authenticate the caller. In production, explicitly define which RS is allowed to introspect which tokens. You can use custom endpoint authorization/providers, per-client/resource AS policies, caller mTLS, or separate AS trust domains. Do not grant every registered OAuth Client permission to look up token state for all resources unless that is the intended policy.

### 9.3. Secret rotation

The RS caller secret has an owner, version, creation/expiry date, and rotation runbook. If overlap is supported:
1. AS accepts the new credential.
2. RS rolls out the new credential.
3. Verify introspection succeeds from all replicas.
4. Revoke the old credential.
5. Verify logs/metrics show no remaining calls from the old caller.

Do not log the Basic Authorization header or secret.

## 10. Configuring PasswordEncoder and token generator

### 10.1. PasswordEncoder bean

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

@Configuration
public class PasswordConfiguration {
    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
~~~

Choose strength and encoder according to organizational policy/security baseline. If upgrading the encoder, use DelegatingPasswordEncoder or a migration strategy so old hashes remain verifiable during the transition period. Do not use plaintext comparison.

### 10.2. Access token customizer

We want the introspection response to carry an audience dedicated to the Orders API. The customizer adds the claim to the token metadata persisted by the AS alongside the authorization.

~~~java
package com.example.auth;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.authorization.OAuth2TokenType;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenClaimsContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;

@Configuration
public class TokenConfiguration {

    @Bean
    OAuth2TokenCustomizer<OAuth2TokenClaimsContext> accessTokenCustomizer() {
        return context -> {
            if (OAuth2TokenType.ACCESS_TOKEN.equals(context.getTokenType())) {
                context.getClaims().claim("aud", List.of("orders-api"));
            }
        };
    }
}
~~~

The audience must come from a trusted resource/client grant policy, not arbitrarily taken from a request header. The example fixes a single audience to keep the lab simple; a multi-resource AS needs mapping based on client/resource indicators and must not grant a broad default audience.

### 10.3. Reference access token generator

~~~java
package com.example.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.authorization.token.DelegatingOAuth2TokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2AccessTokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2RefreshTokenGenerator;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenClaimsContext;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenCustomizer;
import org.springframework.security.oauth2.server.authorization.token.OAuth2TokenGenerator;

@Configuration
public class OpaqueTokenGeneratorConfiguration {

    @Bean
    OAuth2TokenGenerator<?> tokenGenerator(
            OAuth2TokenCustomizer<OAuth2TokenClaimsContext> accessTokenCustomizer) {

        OAuth2AccessTokenGenerator accessTokenGenerator =
            new OAuth2AccessTokenGenerator();
        accessTokenGenerator.setAccessTokenCustomizer(accessTokenCustomizer);

        return new DelegatingOAuth2TokenGenerator(
            accessTokenGenerator,
            new OAuth2RefreshTokenGenerator());
    }
}
~~~

The generator classes reside in the Spring Authorization Server token package. The actual configuration must match the pinned API version. With Client Credentials, refresh tokens are typically not issued; the refresh generator serves other grants if enabled.

### 10.4. Attaching the generator to the Authorization Server configurer

In the Authorization Server filter chain, inject the generator and attach it to the configurer:

~~~java
@Bean
@Order(1)
SecurityFilterChain authorizationServerSecurityFilterChain(
        HttpSecurity http,
        OAuth2TokenGenerator<?> tokenGenerator) throws Exception {

    OAuth2AuthorizationServerConfigurer authorizationServer =
        OAuth2AuthorizationServerConfigurer.authorizationServer();

    http
        .securityMatcher(authorizationServer.getEndpointsMatcher())
        .with(authorizationServer, server ->
            server.tokenGenerator(tokenGenerator))
        .authorizeHttpRequests(authorize ->
            authorize.anyRequest().authenticated());

    return http.build();
}
~~~

Replace the bean declaration in section 6.1 with this version and keep the second chain in section 6.1. Do not declare two beans with the same role. The fluent API may vary across versions.

### 10.5. Claims in the introspection response

Verify in practice that the AS returns the audience in the introspection response after the customizer runs. Do not infer this merely from the customizer not throwing an exception. If the claim is not persisted/returned per profile, adjust the customizer/provider or AS contract and keep tests to detect regressions.

## 11. Configuring Authorization Server endpoints

### 11.1. Default endpoint paths

Typical endpoints:

| Endpoint | Role |
|---|---|
| POST /oauth2/token | Token issuance |
| POST /oauth2/introspect | Introspection |
| POST /oauth2/revoke | Token revocation |
| GET /.well-known/oauth-authorization-server | Metadata/discovery if enabled |
| GET /oauth2/jwks | JWK Set if key source and endpoint are configured as needed |

With opaque-only access tokens, a JWK Set is not needed to verify access tokens. JWKs may still be needed if OIDC or other JWTs are enabled; do not enable unused endpoints.

### 11.2. Verifying actual endpoints after startup

Metadata/discovery and endpoint paths depend on Authorization Server settings/configuration. Use the discovery document or integration tests to confirm actual URLs; do not guess from default paths if overridden.

### 11.3. Introspection is not a public API

The introspection endpoint must require RS client authentication and policy authorization. Do not open permitAll, do not allow Browser/end-user Clients to call it directly, and do not let Clients choose the introspection URL.

### 11.4. Revocation endpoint

Token revocation is called via the AS per RFC 7009. Client authentication and revocation permission depend on token/client association and AS policy. HTTP success from the revocation endpoint does not prove all RS instances have cleared their caches; propagation/freshness must be measured.

## 12. Running the Authorization Server locally

### 12.1. Preparing the database

Create a local database and dedicated user:

~~~sql
CREATE DATABASE oauth_auth;
CREATE USER oauth_auth WITH ENCRYPTED PASSWORD 'replace-local-password';
GRANT ALL PRIVILEGES ON DATABASE oauth_auth TO oauth_auth;
~~~

These commands are for a local lab only. PostgreSQL schema/database privileges may need to be granted separately depending on version and migration user. Production separates the migration role and runtime role with least privilege.

### 12.2. Applying the schema

Obtain the SQL schema from the exact pinned Spring Authorization Server version and place it into a versioned Flyway migration. Verify the schema by testing migration from an empty database and upgrading from the previous version. Do not paste an old incompatible schema.

### 12.3. Providing local Client secrets

Set the environment variables BATCH_WORKER_CLIENT_SECRET and ORDERS_API_RS_CLIENT_SECRET in your local terminal/session. Use distinct random values; do not pass secrets via shell history, command-line args, or committed files.

### 12.4. Starting the AS

~~~bash
./mvnw -pl authorization-server spring-boot:run
~~~

If using multi-module Maven, check parent/module configuration and profiles. When startup fails, read the bean/schema/version errors; do not disable security or drop JDBC to make the app run.

### 12.5. Smoke checks

- Application port is open.
- Issuer metadata reflects the canonical issuer.
- Token endpoint is reachable over TLS in configured environments.
- Database tables are migrated.
- Registered Clients exist.
- Introspection and revocation endpoints are protected.

## 13. Requesting an opaque access token using Client Credentials

### 13.1. Token request

~~~bash
curl --request POST \
  --user "batch-worker:CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "scope=orders.read" \
  http://localhost:9000/oauth2/token
~~~

This is a local example over HTTP. Only use HTTP on loopback/dev networks; production must always use HTTPS. Replace placeholders with secrets through a secure mechanism, never in committed scripts.

### 13.2. Expected token response

~~~json
{
  "access_token": "opaque-reference-value",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

The actual token value is generated by the AS. Do not depend on exact length/character set; the Client treats the access token as a secret opaque string. Do not decode, log, or put the token in a URL.

### 13.3. Checking token format

Reference tokens typically do not have a JWT claims contract; however, do not write tests relying solely on the token lacking two dots. Verify by contract: the token is stored by the AS, introspection finds active state, and the RS does not parse the token itself.

### 13.4. Scope granted

The AS may return a granted scope different from the requested scope per policy. The Client must use the metadata response; the RS still checks the actual scope in the introspection response. Do not assume the requested scope is automatically granted.

### 13.5. Client credentials are not a user identity

With Client Credentials, the subject may represent the Client/service depending on the AS implementation. Do not treat batch-worker as an end-user. If the API needs an acting-user context, use an appropriate grant/delegation/token exchange and model subject/actor clearly.

## 14. Manual introspection to verify a token

### 14.1. Request

~~~bash
curl --request POST \
  --user "orders-api-rs:RS_CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=OPAQUE_ACCESS_TOKEN" \
  --data-urlencode "token_type_hint=access_token" \
  http://localhost:9000/oauth2/introspect
~~~

Use the Resource Server caller's credential, not an end-user secret or sending a refresh token. The command above illustrates local usage; production uses HTTPS.

### 14.2. Active response

~~~json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "batch-worker",
  "sub": "batch-worker",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

This is an illustrative response shape according to the AS profile. Claim fields and data types must be confirmed by integration tests; not every AS returns all fields by default.

### 14.3. Inactive response

~~~json
{
  "active": false
}
~~~

The AS may return less metadata when a token is inactive. The RS must treat active=false as an invalid credential and not create a principal.

### 14.4. Do not expose tokens in terminal history

In the lab, placeholder tokens are used for demonstration. When running in practice, avoid pasting live bearer tokens into shell history, CI logs, shared terminal recordings, or screenshots. Use test fixtures/synthetic tokens for diagnostics.

## 15. Building the Orders API Resource Server

### 15.1. Main class

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApiApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApiApplication.class, args);
    }
}
~~~

### 15.2. Resource Server configuration properties

~~~yaml
server:
  port: 8081

spring:
  application:
    name: orders-api
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.internal.example.vn/oauth2/introspect
          client-id: orders-api-rs
          client-secret: INJECT_FROM_SECRET_MANAGER
~~~

In a local lab, the introspection URI can point to the localhost AS. Production must use a canonical HTTPS endpoint and inject the secret via a secret manager/environment binding; the literal INJECT_FROM_SECRET_MANAGER is not a valid secret.

### 15.3. Configuring a custom audience validator

By default, the opaque introspector verifies token state from the AS response. Resource-specific audience is an application policy if the AS profile provides this claim. Wrap the introspector to check the audience before returning the principal:

~~~java
package com.example.orders;

import java.util.Collection;

import org.springframework.core.env.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2ErrorCodes;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
public class ResourceServerTokenConfiguration {

    @Bean
    OpaqueTokenIntrospector audienceCheckingIntrospector(
            Environment environment) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                environment.getRequiredProperty(
                    "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri"),
                environment.getRequiredProperty(
                    "spring.security.oauth2.resourceserver.opaquetoken.client-id"),
                environment.getRequiredProperty(
                    "spring.security.oauth2.resourceserver.opaquetoken.client-secret"));

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            Object rawAudience = principal.getAttribute("aud");
            if (!(rawAudience instanceof Collection<?> audiences)
                    || !audiences.contains("orders-api")) {
                throw new OAuth2AuthenticationException(
                    new OAuth2Error(
                        OAuth2ErrorCodes.INVALID_TOKEN,
                        "Token audience is not accepted by orders-api",
                        null));
            }

            return principal;
        };
    }
}
~~~

This is illustrative code following the Spring Security API; verify constructors, packages, and claim conversion against the pinned BOM. If the AS returns aud as a String instead of a Collection, update the AS profile or parser per the agreed contract; do not blindly accept arbitrary ambiguous types. Do not return the raw token in exceptions.

### 15.4. Timeouts and HTTP client

The minimal example above does not yet show connect/read/response timeouts, connection pooling, TLS trust, retry budgets, or circuit breakers. In production, configure the HTTP client/RestOperations used by the introspector according to the exact Spring version; ensure total timeout stays within the API deadline. Do not retry active=false and do not fall back to JWT when the AS is unavailable.

### 15.5. Scope conversion

Spring Security opaque-token support typically converts scopes in the principal into SCOPE_* authorities. Verify actual authority mapping in tests against the pinned version. Do not write custom prefix matching or union authorities from stale principals.

## 16. Protecting Orders API with scopes

### 16.1. SecurityFilterChain

~~~java
package com.example.orders;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ResourceServerConfiguration {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    org.springframework.security.config.http.SessionCreationPolicy.STATELESS))
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

CSRF is disabled in this example only because the API accepts Bearer tokens solely via the Authorization header and does not use cookie/session authentication. If a browser automatically sends credentials via cookies, design CSRF protection rather than copying this configuration. Default deny applies to undeclared routes. If a custom OpaqueTokenIntrospector bean is declared, Spring Boot/Resource Server wiring must use that exact bean. Integration tests must confirm the audience validator is actually invoked through the filter chain.

### 16.2. GET endpoint

~~~java
package com.example.orders;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrdersController {

    @GetMapping
    public List<String> listOrders() {
        return List.of("order-1001", "order-1002");
    }
}
~~~

This is only a demo response. Production does not return data lists based on scope alone; the domain layer must still filter by tenant, owner, and object-level permissions.

### 16.3. Scope is one authorization layer

- Audience identifies the API/resource the token was issued for.
- Scope identifies the type of operation granted.
- Tenant/ownership identifies the data objects the caller is allowed to access.
- Business policy determines whether the business state allows the operation.

### 16.4. Do not use authenticated() instead of scope

If a route requires orders.write, an active token with only orders.read must be rejected. Do not relax the policy to authenticated() just to make a demo request return 200.

## 17. Revoking an opaque access token

### 17.1. Calling the revocation endpoint

The Client owning the token uses its own credential to request revocation:

~~~bash
curl --request POST \
  --user "batch-worker:CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=OPAQUE_ACCESS_TOKEN" \
  --data-urlencode "token_type_hint=access_token" \
  http://localhost:9000/oauth2/revoke
~~~

This is a local lab command. Production uses HTTPS, secret injection, and does not store tokens in shell history.

### 17.2. Verifying after revocation

Call introspection again using the Resource Server caller:

~~~bash
curl --request POST \
  --user "orders-api-rs:RS_CLIENT_SECRET_FROM_SECRET_MANAGER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=OPAQUE_ACCESS_TOKEN" \
  http://localhost:9000/oauth2/introspect
~~~

The expected result is active=false. If the AS uses persistence/caches/replicas, tests must determine the actual propagation time and consistency.

### 17.3. HTTP 200 does not prove the token was revoked

RFC 7009 is designed to prevent token probing; the endpoint may return success even when a token is invalid or already inactive. Therefore, revocation tests must verify state via introspection or RS behavior, not merely assert the HTTP status of the revoke request.

### 17.4. Who is allowed to revoke a token?

In the base lab, the machine Client requests revocation for a token issued to itself. Do not grant every Client permission to revoke another Client's tokens. Administrative revocation is a separate workflow with appropriate authorization, audit, and approval.

### 17.5. Revocation and caching

If the RS caches active=true, the token may continue to be accepted for the remaining hard TTL. The base lab may omit caching for simplicity. Production must define a revoke-lag budget, invalidation strategy, and tests; do not claim immediate revocation if positive caching is active.

## 18. Testing the Authorization Server with MockMvc

### 18.1. Test dependencies

Use Spring Boot test, Spring Security Test, and MockMvc for the Servlet stack. If running the AS on WebFlux, use WebTestClient accordingly; do not mix both stacks.

### 18.2. Testing token issuance

Tests must send real requests through the token endpoint with Client authentication:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class TokenIssuanceIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void clientCredentialsReturnsReferenceAccessToken() throws Exception {
        mockMvc.perform(post("/oauth2/token")
                .with(httpBasic("batch-worker", "test-client-secret"))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("grant_type", "client_credentials")
                .param("scope", "orders.read"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.access_token").isNotEmpty())
            .andExpect(jsonPath("$.token_type").value("Bearer"))
            .andExpect(jsonPath("$.expires_in").isNumber());
    }
}
~~~

Test secrets must be dedicated fixtures injected into the test context and hashed like real registrations. Never use production secrets.

### 18.3. Testing invalid clients

- Unknown client ID.
- Wrong client secret.
- Unsupported client authentication method.
- Missing client authentication.
- Disabled/revoked client registration.

The expected result is an appropriate OAuth error response; do not leak Client secrets or internal database details.

### 18.4. Testing grant/scope policy

- Client Credentials is allowed for batch-worker.
- Other Clients cannot use the grant if registration does not allow it.
- Scopes are not granted if the Client is not registered for them.
- Empty/unknown scopes follow AS policy.
- Requested scopes must not automatically escalate to all scopes.

### 18.5. Testing persistence

After issuing a token, verify the authorization record is stored. Restart the application or create a new context against the same database and introspect again. Do not use an in-memory DB if the goal is to test JDBC persistence.

## 19. Testing the introspection and revocation contract

### 19.1. Introspection positive test

Use a token just issued by the AS and call HTTP introspection with Resource Server caller credentials. Assert:
- HTTP response is valid.
- active is boolean true.
- audience contains orders-api.
- scope contains orders.read.
- exp is valid relative to the clock.
- client_id/sub follow Client Credentials semantics.
- no sensitive fields outside the required profile.

### 19.2. Introspection negative tests

| Case | Result |
|---|---|
| Non-existent random token | active=false |
| Revoked token | active=false |
| Expired token | active=false or rejected by profile validator |
| Wrong RS caller secret | 401/unauthorized client per AS |
| RS caller not allowed to introspect resource | Deny per AS policy |
| Missing token parameter | OAuth protocol error |
| Wrong content type | Reject per endpoint contract |
| AS database unavailable | Server/dependency failure, do not default to active=true |

### 19.3. Audience customizer test

Do not rely solely on customizer unit tests. Issue a token, introspect it over real HTTP, and assert aud. If audience does not appear, check token generator wiring, customizer invocation, and response claim conversion.

### 19.4. Revocation integration test

1. Obtain a token.
2. Introspect, assert active=true.
3. Call the revocation endpoint using the owning Client credential.
4. Introspect again using the RS caller.
5. Assert active=false.
6. Send the token to the Orders API and assert 401.
7. Assert the controller/domain service is not invoked.

### 19.5. Clock and expiration

Use short lifetimes in tests or inject a Clock if the version/framework permits. Avoid long Thread.sleep calls, flaky boundary tests, and reliance on CI wall clocks. Verify exp before, at, and after expiration with the defined leeway.

## 20. Testing the Resource Server via raw Bearer header

### 20.1. Happy path

Using an opaque token issued by the AS, call the Orders API:

~~~bash
curl --request GET \
  --header "Authorization: Bearer OPAQUE_ACCESS_TOKEN" \
  http://localhost:8081/api/orders
~~~

Expect 200 only when the token is active, has the right audience, is unexpired, and has orders.read.

### 20.2. Insufficient scope

Request a token with only orders.read, then call a POST route requiring orders.write. Expect 403; do not create an order, do not publish an event, and do not call downstream mutations.

### 20.3. Invalid/inactive token

Use a random or revoked token. Expect 401 per the error contract; the controller is not invoked.

### 20.4. Wrong audience

Create a test token with audience payments-api and send it to orders-api. Expect 401 invalid_token or authentication failure per mapping. It must not pass merely because active=true.

### 20.5. Testing with MockMvc

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersApiSecurityIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void missingBearerTokenIsRejected() throws Exception {
        mockMvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void readScopeCanReadOrders() throws Exception {
        mockMvc.perform(get("/api/orders")
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-valid-opaque-token"))
            .andExpect(status().isOk());
    }
}
~~~

The second test requires an AS test server/stub returning active=true with the right audience and scope. Do not mock SecurityContext directly if the goal is to test introspection/filter-chain integration.

### 20.6. Assert no side effects

For POST/PUT/DELETE, assert database state, event publisher, and downstream calls remain unchanged when the token is invalid, lacks scope, has the wrong audience, or has the wrong tenant. HTTP 401/403 alone is not enough.

## 21. Running Client and API end-to-end

### 21.1. Verification flow

1. Start the database.
2. Start the AS and wait for readiness.
3. Confirm Registered Clients have been created.
4. Start Orders API with introspection URI and RS caller secret.
5. Request an access token using batch-worker.
6. Call GET Orders with the token.
7. Call POST Orders with a read-only scope token and observe 403.
8. Revoke the token.
9. Call GET again and observe 401.

### 21.2. Expected behavior

| Request | Expected |
|---|---|
| Valid token + orders.read + correct aud → GET | 200 |
| Valid token + orders.read → POST write | 403 |
| Valid token + wrong aud → GET | 401 |
| Random token → GET | 401 |
| Revoked token → GET | 401 |
| Expired token → GET | 401 |
| AS unavailable, no fresh cache | Fail closed; dependency error mapping |
| RS caller secret wrong | Introspection integration error |

### 21.3. Do not validate by token string shape

Reference tokens may vary in length/charset depending on generator/version. Test behavior via the AS authorization record, introspection, and RS validation. Do not hardcode internal token formats.

## 22. Database migration and persistence operations

### 22.1. Schema versioning

- Use schema scripts distributed with the exact Spring Authorization Server dependency version.
- Copy them into versioned Flyway/Liquibase migrations.
- Review indexes, column types, LOB fields, and database compatibility.
- Test fresh installs and upgrades.
- Do not allow the application to automatically run production schema DDL with overly broad privileges.

### 22.2. Database roles

Separate:
- Migration role: allowed to create/alter schema during the deployment window.
- Runtime role: read/write privileges only on required tables.
- Reporting/audit role: read-only access to approved data.

Do not use a superuser for Authorization Server runtime.

### 22.3. Backup/restore

Authorization state directly affects whether introspection returns active/inactive. Backup encryption, restore points, replication lag, and DR recovery must be tested. Restoring an old snapshot can make revoked tokens appear active again if state is not reconciled.

### 22.4. Retention and cleanup

Set retention for expired/revoked authorization records according to audit/legal needs. Cleanup jobs must avoid deleting still-active tokens or records needed for revocation checks. Test cleanup concurrency alongside token issuance/introspection.

### 22.5. Encryption at rest

Use database encryption, volume encryption, and key management per platform standards. Restrict database operators from reading raw token state. Encryption at rest does not replace access control, backup protection, or secret redaction.

## 23. Hardening the Authorization Server before production

### 23.1. Client registration

- Stable Client ID containing no PII.
- High-entropy Client secret, hashed with PasswordEncoder.
- Each Client has its own grant/scope/audience allowlist.
- Disable old Clients when no longer used.
- Maintain owner, purpose, and expiry/rotation metadata.
- Do not use wildcard scopes or default all-resource audiences.

### 23.2. Endpoint security

- HTTPS required.
- Strong Client authentication; consider private_key_jwt or mTLS for sensitive workloads.
- Introspection only for approved RS callers.
- Revocation only for permitted owner/admin policies.
- Rate limit token/introspection/revocation endpoints.
- Limit request/body sizes.
- Do not redirect credential-bearing POSTs to untrusted hosts.

### 23.3. Issuer and metadata

The issuer must be canonical, stable, and explicitly configured. Discovery metadata must publish endpoint URIs matching the external/internal topology. Do not derive the issuer from untrusted Host/X-Forwarded-Host headers.

### 23.4. Token profile

- Risk-appropriate access token lifetime.
- Exact audience/resource.
- Minimal scope.
- Clear token class.
- Clear subject/client semantics.
- Expiration always enforced.
- Sender constraint (DPoP/mTLS) if required by the threat model.
- No default principal when metadata is missing.

### 23.5. Secrets and keys

Opaque access tokens do not require a JWT signing key to be introspected, but the AS still holds DB credentials, Client secrets, TLS private keys, and possibly signing keys if OIDC/JWT features are enabled. Separate the lifecycle and access permissions for each type.

### 23.6. Logging

Do not log:
- Authorization Bearer headers.
- Token request bodies containing client secrets.
- Introspection request bodies containing tokens.
- Refresh tokens/authorization codes.
- Full introspection responses if they contain PII.
- Database rows containing raw token values.
Log only request ID, approved client registration ID, endpoint, status class, latency, and safe error codes.

## 24. Resilience, caching, and revocation budget

### 24.1. No caching in the lab, explicit policy in production

To demonstrate revocation, the lab version can call the AS directly on every request. Production may add a positive cache, but must enforce a hard TTL aligned with the revoke-lag budget.

### 24.2. TTL calculation

~~~text
positiveTTL = min(
  configuredHardMaxTTL,
  tokenExpiration - now - safetyMargin,
  approvedRevocationLagBudget
)
~~~

Cache hits must not reset the hard freshness deadline. Do not cache active state past exp. If an AS response omits expiration in a profile requiring exp, reject or do not create a positive cache entry.

### 24.3. Cache key

Cache by an HMAC fingerprint of the token combined with AS identity, RS caller, resource audience, and policy version. Do not cache by subject or Client ID; do not log the fingerprint.

### 24.4. AS unavailable

- Cache entries still within the freshness budget may be used per approved policy.
- Cache miss/expired when the AS is unavailable: fail closed.
- Do not treat timeouts as active=false.
- Do not create a default principal.
- Do not fall back to a JWT validator.
- Return a dependency error per the API contract, avoiding Client refresh storms.

### 24.5. Timeouts/retries

Connect/response/total deadlines must fit within the API request budget. Retries must be bounded, jittered, and limited to transient errors. Do not retry active=false, wrong audience, or insufficient scope. Use circuit breakers/bulkheads to protect the AS.

### 24.6. Revocation events

If the AS emits events to purge caches, design event authenticity, ordering, replay protection, delivery guarantees, and multi-region consistency. Event bus unavailability must not allow positive cache entries to live indefinitely.

## 25. Observability and operations

### 25.1. Metrics

| Metric | Meaning |
|---|---|
| oauth_token_requests_total | Token issuance requests |
| oauth_token_issuance_failures_total | Invalid client/grant/scope errors |
| introspection_requests_total | AS introspection volume |
| introspection_duration | Latency distribution |
| introspection_active_total | Active/inactive outcomes |
| introspection_client_auth_failures_total | RS caller credential issues |
| revocation_requests_total | Revocation requests |
| authorization_denials_total | Scope/audience/domain denials |
| introspection_cache_hit_ratio | Cache efficiency if enabled |
| validation_unavailable_total | AS/network/database unavailable |

Metric labels must only use approved low-cardinality enums/service/client IDs. Do not label raw tokens, subjects, emails, or token fingerprints.

### 25.2. Safe trace attributes

~~~text
oauth.grant_type = client_credentials
token.validation.path = opaque_introspection
token.validation.outcome = active | inactive | unavailable
oauth.client.registration = batch-worker
resource.audience = orders-api
authorization.reason = missing_scope | wrong_audience | tenant_denied
~~~

Do not put tokens, client secrets, full introspection bodies, or sensitive claims into spans.

### 25.3. Alerts

- Spike in AS token endpoint 5xx/latency.
- Introspection p95/p99 exceeding budget.
- Increase in RS caller authentication failures.
- Database connection pool exhausted.
- Unusual cohort of active=false results.
- Revocation propagation exceeding budget.
- Token issuance bursts or unknown-client sprays.
- Secret rotation nearing due date.
- Authorization denials spiking after a policy rollout.

### 25.4. Health checks

Liveness checks the process; do not restart AS/RS repeatedly over temporary dependency issues. Readiness checks local config/database prerequisites per policy. Dependency health and service health should have separate signals.

### 25.5. Audit

Record who created/modified/disabled Clients, changed scopes/audiences, rotated secrets, and revoked administrative grants. Audit logs must have retention/access controls; do not record bearer tokens or secrets.

## 26. Troubleshooting

### 26.1. Token endpoint returns invalid_client

Check:
- Client ID is correct.
- Secret is injected properly and hash/encoder are compatible.
- Client authentication method is correct (e.g., Basic).
- Client registration is active.
- Request did not have its Authorization header stripped by a proxy.
- Clock/secret rotation state if applicable.

Do not debug by logging secrets.

### 26.2. Token endpoint returns unauthorized_client/unsupported_grant_type

Check that the grant type is present in RegisteredClient, AS configurer, and request form encoding. Do not enable broader grants to mask registration errors.

### 26.3. Introspection returns active=false immediately after issuance

Check:
- Token value is sent intact, not trimmed/truncated.
- Authorization record persistence succeeded.
- Token was issued by the same issuer/database.
- Token is not expired/revoked.
- RS sent the access token, not a refresh token.
- Multi-instance database/cache consistency.

### 26.4. Introspection caller 401/403

This is an RS-to-AS authentication/authorization issue, not an end-user lacking scope. Check RS client registration, authentication method, secret rotation, mTLS certificate, and AS introspection policy.

### 26.5. Missing audience claim

Check that the access-token customizer is attached to the right token generator, the token generator is injected into the Authorization Server configurer, and the introspection response actually contains aud. Do not remove the audience validator just to let requests pass.

### 26.6. Token is active but API returns 403

Check scope mapping, authority prefix, HTTP method matcher, required scope, and domain rules. An active token does not mean sufficient permissions. Do not turn 403 into 200 using authenticated().

### 26.7. AS outage

Check DNS/TLS/network, database, connection pool, circuit breaker, and dependency budget. Requests without fresh verified state must fail closed per policy. Do not fall back to another token format.

## 27. Safe Client token usage

### 27.1. Token lifecycle on the Client

A Client Credentials Client should:
1. Request a token before calling the API or when the cached token is nearing expiration.
2. Store the token in memory/secure process cache keyed by Client + audience + scopes.
3. Calculate refresh timing earlier than exp with a safety margin.
4. Coalesce concurrent refresh requests to avoid a token endpoint storm.
5. Retry only transient network/5xx errors within budget; do not retry invalid_client/invalid_scope infinitely.
6. Do not log tokens or place them in URLs/queries.
7. Clear tokens from memory cache on logout/credential rotation/shutdown as appropriate.

### 27.2. Token cache pseudocode

~~~java
record CachedAccessToken(
    String value,
    Instant expiresAt,
    Set<String> scopes,
    String audience
) {}

boolean usable(CachedAccessToken token, Instant now) {
    return token != null
        && token.expiresAt().isAfter(now.plusSeconds(30))
        && token.audience().equals("orders-api")
        && token.scopes().contains("orders.read");
}
~~~

This is an illustrative model, not a token parser. expiresAt must be derived from token response metadata such as expires_in or the defined response contract; do not decode opaque access tokens.

### 27.3. Client-side cache key

The cache key should distinguish Client registration, audience/resource, granted scopes, and environment/issuer. Do not share tokens across production/staging, across service identities, or across resources.

### 27.4. Do not store tokens in databases/logs unnecessarily

If a persistent token cache is needed, encrypt it and restrict access, retention, backups, and rotation. For machine clients, an in-memory cache may suffice. Do not write tokens into exceptions, metrics, traces, or support logs.

## 28. Extending Authorization Code + PKCE for users

The base project uses Client Credentials. If user login is needed, add the Authorization Code grant with PKCE instead of the password grant.

### 28.1. Components to add

- UserDetailsService/identity store and password policy.
- Login page/session security.
- Registered Client with the Authorization Code grant.
- Exact redirect URI allowlist.
- Mandatory PKCE S256 for public clients.
- Consent UX if scopes require consent.
- Refresh token rotation/reuse detection if issuing refresh tokens.
- OIDC/JWT signing key if issuing ID Tokens.
- CSRF/session cookie policy and logout.

### 28.2. Additional Registered Client

~~~java
RegisteredClient webClient = RegisteredClient
    .withId(UUID.randomUUID().toString())
    .clientId("orders-web")
    .clientAuthenticationMethod(ClientAuthenticationMethod.NONE)
    .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
    .authorizationGrantType(AuthorizationGrantType.REFRESH_TOKEN)
    .redirectUri("https://app.example.vn/login/oauth2/code/orders")
    .scope("openid")
    .scope("orders.read")
    .clientSettings(ClientSettings.builder()
        .requireProofKey(true)
        .requireAuthorizationConsent(true)
        .build())
    .tokenSettings(TokenSettings.builder()
        .accessTokenFormat(OAuth2TokenFormat.REFERENCE)
        .accessTokenTimeToLive(Duration.ofMinutes(5))
        .build())
    .build();
~~~

This is an illustrative public Client configuration; verify PKCE, redirect URI, and client authentication support for your AS version. Do not put a Client secret in a SPA/mobile app as if it could remain confidential.

### 28.3. Access tokens and ID Tokens are different

An opaque access token is used to call a Resource Server. An OIDC ID Token is an authentication assertion for the Client and is typically a signed JWT. Using opaque access tokens does not mean the ID Token is also opaque. If OIDC is enabled, signing keys/JWKS, nonce, issuer/audience/expiry checks, and key rotation are required.

When enabling Authorization Code + OIDC, add consent persistence using JdbcOAuth2AuthorizationConsentService, configure OIDC endpoints in the Authorization Server configurer, and add JwtGenerator to DelegatingOAuth2TokenGenerator to generate ID Tokens. Signing keys must be persistent/managed via KMS/HSM or a protected key store; do not generate a new random RSA key on every restart and treat that as a production key lifecycle.

### 28.4. Do not expand grants without tests

Authorization Code + PKCE involves more security controls than Client Credentials. Do not enable OIDC, refresh tokens, or implicit/password grants just to "try everything"; enable each feature only when there is a use case and a regression suite.

## 29. Local deployment with PostgreSQL

Docker Compose can be used to spin up the local database:

~~~yaml
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: oauth_auth
      POSTGRES_USER: oauth_auth
      POSTGRES_PASSWORD: local-only-change-me
    ports:
      - "5432:5432"
    volumes:
      - oauth-auth-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U oauth_auth -d oauth_auth"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  oauth-auth-data:
~~~

Pin the image version/digest per platform policy. The password here is for local use only; production uses a secret manager, private networking, encrypted volumes, and backup policies.

### 29.1. Startup order

1. PostgreSQL healthy.
2. Flyway migrations completed.
3. Authorization Server starts.
4. Registered Clients are provisioned.
5. Orders API starts with introspection config.
6. Smoke/integration tests pass.

Do not use startup order as a substitute for retry/readiness design. The RS must not accept protected traffic before required local configuration and trust material are ready.

### 29.2. Port exposure

Only expose PostgreSQL on developer loopback in the lab. Production databases and the introspection endpoint must only be reachable from approved networks/workloads. Firewalls/NetworkPolicies do not replace client authentication.

## 30. Production deployment checklist

### 30.1. AS configuration

- [ ] Canonical HTTPS issuer, not derived from untrusted Host.
- [ ] OAuth endpoints have exact paths/discovery metadata.
- [ ] Introspection/revocation require client authentication.
- [ ] Approved RS callers are allowlisted/policy-authorized.
- [ ] REFERENCE token and TTL chosen according to risk.
- [ ] Clear audience/resource mapping.
- [ ] Least-privilege Client grants/scopes.
- [ ] Durable JDBC authorization state.
- [ ] Versioned, reviewed database migrations.
- [ ] AS HA, backup/restore, and DR rehearsed.

### 30.2. Credentials

- [ ] High-entropy Client secrets hashed with PasswordEncoder.
- [ ] RS caller credential separated from OAuth Client secrets.
- [ ] Secrets not committed, logged, or placed in images or ConfigMaps.
- [ ] Rotation supports overlap/rollback if supported.
- [ ] Administrative clients have minimal scope/role.
- [ ] TLS certificates/keys have owners and expiry alerts.

### 30.3. RS policy

- [ ] Introspection URI is trusted and HTTPS.
- [ ] RS caller auth uses the right method.
- [ ] active=true is mandatory.
- [ ] Strict audience/expiration/token class per profile.
- [ ] Exact scope matching.
- [ ] Tenant/object authorization in the domain layer.
- [ ] Unknown/malformed metadata fails closed.
- [ ] AS unavailable is distinct from inactive token.
- [ ] Cache hard TTL does not exceed the revoke budget.

### 30.4. Reliability/observability

- [ ] Connect/read/total timeouts.
- [ ] Bounded pools/retries/circuit breakers/bulkheads.
- [ ] Introspection QPS/capacity load-tested.
- [ ] Low-cardinality path/outcome metrics.
- [ ] No tokens/secrets in logs/traces.
- [ ] Alerts for AS/DB/caller auth/revocation lag.
- [ ] Runbooks and on-call owners.
- [ ] Multi-region consistency and restore tests.

## 31. Acceptance test matrix

| Test | Setup | Expected |
|---|---|---|
| AS starts | Valid config + migrated DB | Ready |
| Unknown Client | Invalid client ID | Token endpoint rejects |
| Wrong secret | Client secret mismatch | invalid_client |
| Wrong grant | Unregistered grant | unauthorized_client/unsupported_grant_type per protocol |
| Scope not allowed | Request unauthorized scope | Reject or return only granted scopes per policy |
| Issue opaque token | Client Credentials allowed | Bearer token + expires_in |
| Token persistence | JDBC authorization service | Record stored |
| Active introspection | Correct RS caller | active=true |
| Wrong RS secret | Invalid caller credential | 401/unauthorized client |
| Unknown token | Random synthetic value | active=false |
| Wrong audience | Token for payments-api | Orders RS rejects |
| Missing scope | Read token calls write route | 403 |
| Correct scope | Read token calls GET | 200 |
| Expired token | Clock beyond exp | Reject |
| Revoked token | Revoke then introspect | active=false |
| AS timeout | Introspection unavailable | Fail closed; no default principal |
| Database outage | AS cannot resolve authorization | Dependency failure |
| RS caller rotation | New secret deployed | Introspection works, old secret revoked |
| Restart AS | Same JDBC database | Registered Client and state retained |
| Telemetry canary | Synthetic token marker | No token/secret appears |
| Unknown route | No explicit rule | Deny |
| No side effects | Invalid/insufficient token | No DB write/event |

### 31.1. Testing the exact HTTP boundary

Use MockMvc or WebTestClient to send Authorization: Bearer through the real filter chain. Assert introspector call, audience/scope decision, HTTP status, and controller/domain invocation. Unit tests calling services directly do not prove the security chain works.

### 31.2. Testing revocation across multiple replicas

With multiple RS replicas/regions, revoke a token and measure request denial across all replicas within the revoke-lag budget. Local cache, event delivery, and replication lag must all be accounted for.

### 31.3. Testing AS caller isolation

Use RS client A to attempt introspecting a token belonging to resource/client B. Expect denial if policy requires isolation. This is an authorization test at the introspection endpoint, not just testing successful authentication.

## 32. Operations and troubleshooting runbook

### 32.1. Token issuance failure

1. Check AS health/database migrations.
2. Check client ID/auth method.
3. Check secret version and PasswordEncoder compatibility.
4. Check grant/scope registration.
5. Check token generator/authorization persistence errors.
6. Do not log request bodies/secrets to debug.

### 32.2. Introspection caller unauthorized

1. Identify the RS registration ID from safe logs.
2. Check client auth method and secret/certificate version.
3. Check AS policy allowing the RS to introspect the resource.
4. Check secret rotation overlap.
5. Do not map this error to end-user insufficient_scope.

### 32.3. Unexpectedly inactive token

1. Check token issuance success and authorization persistence.
2. Check issuer/database/instance consistency.
3. Check whether the token was revoked/expired.
4. Check that the token was not truncated/mis-encoded.
5. Check clock and profile.
6. Use a synthetic token to reproduce; never paste live tokens into tickets.

### 32.4. AS unavailable

- Check DNS, TLS, routing, database, connection pool, and AS saturation.
- Bounded retries/circuit breaker.
- Cache entries used only within the hard freshness budget.
- Cache miss/expired: fail closed.
- Do not fall back to JWT or create a default principal.
- Recover the AS and verify active/revoke state before reopening traffic.

### 32.5. Credential compromise

- Disable/rotate the affected Client credential.
- Identify affected tokens/grants/sessions.
- Revoke tokens or authorizations per incident scope.
- Check positive cache/revocation lag.
- Review AS/RS logs and audit trails without storing additional token values.
- Verify all replicas have received the new credential/policy.

## 33. Project extensions

After the base project passes, it can be extended per use case:

1. **Authorization Code + PKCE:** user login, consent, refresh rotation, and OIDC ID Token.
2. **Multi-resource audience:** tokens for orders-api/payments-api with separate scopes.
3. **Multi-tenant:** tenant grants, tenant-bound claims, and domain authorization.
4. **mTLS/DPoP:** sender-constrained tokens and proof validation.
5. **Custom introspection policy:** restrict caller/resource combinations.
6. **Revocation events:** purge caches with event authenticity/ordering/replay controls.
7. **Admin console:** provision/disable Clients with audit and approval.
8. **Multi-region AS:** database replication, consistency, failover, and issuer strategy.
9. **Rate limiting/risk engine:** adaptive token lifetimes and grant decisions.
10. **Token exchange:** internal service identity with audience-specific short-lived tokens.

Each extension requires an ADR, threat model, tests, and an owner. Do not implement multiple features simultaneously, making it impossible to identify which feature caused a security/availability regression.

## 34. Practical exercises

### 34.1. Exercise 1 — Build the AS and issue opaque tokens

Complete both applications, the JDBC schema, and Client registrations. Request a token using Client Credentials, check expires_in, and introspect. Submit the sequence diagram alongside the integration test report.

### 34.2. Exercise 2 — Audience and scope

Create a token with audience payments-api and a token with audience orders-api. Verify the Orders RS only accepts the right audience. Verify orders.read cannot call the POST write route.

### 34.3. Exercise 3 — Revocation

Obtain a token, call the API successfully, revoke using the owning Client, introspect again, and prove the API returns 401. Enable experimental caching and measure revoke lag.

### 34.4. Exercise 4 — Caller isolation

Create separate RS callers for Orders and Payments. Write a policy preventing Orders RS from introspecting tokens outside its permitted resource scope. Add negative tests.

### 34.5. Exercise 5 — Database restart

Issue a token, restart the AS, and introspect the token. Simulate a database restore from snapshot and analyze the risk of revoked tokens becoming active again.

### 34.6. Exercise 6 — AS outage

Inject timeouts, TLS failures, 429, and 5xx. Prove the RS fails closed, does not map all errors to active=false, and does not fall back to JWT.

### 34.7. Exercise 7 — Production review

Write an ADR covering token lifetime, audience, scopes, caller authentication, cache TTL, revocation lag, HA, DB persistence, telemetry, and rollback. Every decision must have evidence/tests or a risk owner.

## 35. Project deliverables

A complete submission should include:

- Authorization Server and Resource Server source code.
- Verified dependency/BOM version pins.
- Flyway/Liquibase migrations matching the exact library version.
- Registered Client provisioning procedure.
- Secret injection/rotation instructions.
- Token issuance, introspection, and revocation integration tests.
- Audience/scope/domain authorization tests.
- AS outage/cache/revocation tests.
- Local compose/run instructions.
- Production deployment checklist and runbooks.
- ADR documenting the rationale for choosing opaque reference tokens over JWT/hybrid.
- Known limitations and STEP 6 QA findings when performed.

## 36. Conclusion and references

This project modeled an OAuth 2.0 Authorization Server issuing **opaque/reference access tokens** and a Resource Server verifying tokens via **introspection**. The core challenge does not lie in generating hard-to-read token strings; it lies in managing Client registration, grants/scopes, audiences, expiration, authorization persistence, caller authentication, active state, revocation, and failure semantics.

A secure AS must protect the token endpoint and introspection endpoint, store authorization state reliably, limit each Client's privileges, and return profile-compliant metadata. A secure RS must authenticate itself when introspecting, verify active/audience/expiry/scope and domain authorization, fail closed when no fresh verified state is available, and keep tokens/secrets out of telemetry. When adding caching, measure revoke lag; when adding OIDC/JWT, manage signing keys separately.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants, scopes and token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer transport and error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active state and introspection metadata.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE extension.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS caller authentication and sender-constrained tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource targeting/audience restriction.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations.
- [Spring Authorization Server Reference](https://docs.spring.io/spring-authorization-server/reference/): Authorization Server configuration, token generation and endpoints.
- [Spring Security — OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque token introspection.
- [Spring Security — OAuth2 Resource Server Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request authorization.
- [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html): password encoders.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and deny by default.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret storage and rotation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe logging and sensitive data minimization.

**Version and scope note:** The sample code demonstrates modern Servlet/Spring Authorization Server architecture; packages, fluent APIs, JDBC schemas, introspection claim conversion, and HTTP client configuration must be verified against the pinned BOM. Some snippets are fragments to be integrated into corresponding classes/configurations rather than a pre-built repository in this lesson. Client Credentials is the baseline flow; Authorization Code + PKCE/OIDC is the extension. TTL, timeout, cache, and capacity values must be determined from the SLO/threat model of the real environment. This lesson was written in **STEP 4**; domain-expert Content QA/refactoring belonging to STEP 6 has not yet been performed.
