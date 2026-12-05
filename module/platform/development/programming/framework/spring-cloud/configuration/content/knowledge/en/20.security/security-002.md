# Authenticating Access to Config Server with Spring Security

Spring Cloud Config Server can return configuration for multiple Spring Boot applications. These responses sometimes contain internal URLs, connection details, feature flags, and sensitive data. Therefore, you should not allow every client on the network to call configuration endpoints. You must authenticate the caller's identity and authorize by operation type, such as reading configuration, encrypting/decrypting values, or accessing Actuator.

**Authentication** answers the question "who is the caller?". **Authorization** answers "what is that identity allowed to do?". Spring Security provides mechanisms to protect Config Server's HTTP endpoints with these two layers. Endpoint protection must be paired with TLS, credential management, and network restrictions; merely enabling Basic Auth without controlling the remaining layers is insufficient.

## 1. Access Paths That Need Protection

Config Server typically exposes several groups of endpoints:

| Endpoint Group | Example | Permissions to Consider |
| --- | --- | --- |
| Read configuration | `GET /billing-api/prod/main` | Client of the application allowed to read the corresponding configuration |
| Read YAML/properties configuration | `GET /billing-api-prod.yml` | Configuration read permission equivalent to the JSON endpoint |
| Encryption/decryption | `POST /encrypt`, `POST /decrypt` | Dedicated cryptographic admin permission; especially restrict `/decrypt` |
| Health | `GET /actuator/health` | May allow internal probes to read minimal status |
| Diagnostics | `/actuator/env`, `/actuator/configprops`, `/actuator/conditions` | Restricted operational permission; may expose configuration details |
| Refresh | `POST /actuator/refresh`, `/actuator/busrefresh` | Only authorized pipelines/operators may trigger |

A client that only needs to read configuration should not implicitly have permission to call `/decrypt`, inspect all Actuator endpoints, or emit refresh events. Purpose-based authorization reduces impact if a client credential is exposed.

## 2. Adding Spring Security to Config Server

The Config Server application requires the `spring-boot-starter-security` dependency. Manage versions through the project's Spring Boot dependency management/BOM; do not pick an incompatible Spring Security version independently.

Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
```

Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-security")
}
```

When the starter is added, Spring Boot auto-configures protection for HTTP endpoints using default settings. If no custom user mechanism is declared, the application typically creates a default user and prints a generated password in the startup log. This is only a development convenience; never use that auto-generated password as a long-term production identity.

In production, explicitly declare a user store or integrate an identity provider, choose an authentication method, set permissions per endpoint, and verify the configuration after startup.

## 3. Configuring HTTP Basic for Internal Environments

HTTP Basic is a straightforward option for service-to-service clients on an internal network. Clients send a username/password in the HTTP `Authorization` header. Because credentials are only Base64-encoded at the HTTP layer, **only use Basic Auth over HTTPS/TLS**.

The example below creates two illustrative identities: a read-only configuration client and an operator with additional permission to use the encryption/decryption endpoints. Passwords are read from environment variables, not hard-coded in source code:

```java
@Configuration
public class ConfigServerSecurity {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(
            PasswordEncoder encoder,
            @Value("${CONFIG_READER_PASSWORD}") String readerPassword,
            @Value("${CONFIG_CRYPTO_ADMIN_PASSWORD}") String adminPassword) {

        UserDetails reader = User.withUsername("billing-client")
                .password(encoder.encode(readerPassword))
                .roles("CONFIG_READER")
                .build();

        UserDetails cryptoAdmin = User.withUsername("config-operator")
                .password(encoder.encode(adminPassword))
                .roles("CONFIG_READER", "CONFIG_CRYPTO_ADMIN")
                .build();

        return new InMemoryUserDetailsManager(reader, cryptoAdmin);
    }

    @Bean
    SecurityFilterChain configServerFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers("/actuator/health").permitAll()
                        .requestMatchers("/encrypt", "/encrypt/**", "/decrypt", "/decrypt/**")
                            .hasRole("CONFIG_CRYPTO_ADMIN")
                        .requestMatchers(HttpMethod.GET, "/**")
                            .hasRole("CONFIG_READER")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

Required Java imports include `Configuration`, `Bean`, `Value`, `HttpMethod`, `PasswordEncoder`, `BCryptPasswordEncoder`, `User`, `UserDetails`, `UserDetailsService`, `InMemoryUserDetailsManager`, `SecurityFilterChain`, `HttpSecurity`, and `Customizer`.

The example uses `InMemoryUserDetailsManager` to illustrate the authorization flow, not as a production identity store for multi-instance systems. In real environments, source users/service accounts from LDAP, an identity provider, or a centralized identity management mechanism; store passwords in a secret manager and rotate them periodically.

In the example, GET endpoints require the `CONFIG_READER` role; `/encrypt` and `/decrypt` require `CONFIG_CRYPTO_ADMIN`; other endpoints are denied by default. `anyRequest().denyAll()` ensures newly added endpoints do not automatically become public. When enabling additional Actuator or administrative endpoints, declare their permissions explicitly.

Spring Security enables CSRF protection by default. The example above keeps CSRF intact; GET requests reading configuration do not require a CSRF token. POST requests such as `/encrypt` or `/decrypt` will require a token under the active CSRF policy. If building an API strictly for machine-to-machine clients using bearer tokens in the `Authorization` header, you can design a scoped CSRF policy for the specific endpoints that do not use cookies/sessions; do not disable CSRF globally just to make a curl command work.

## 4. Configuring Config Client to Send Credentials

Config Client can declare username/password in externalized configuration:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "configserver:https://config-server.internal:8443"
  cloud:
    config:
      username: ${CONFIG_SERVER_USERNAME}
      password: ${CONFIG_SERVER_PASSWORD}
```

At startup, Config Client uses the credentials to authenticate with Config Server. The `CONFIG_SERVER_USERNAME` and `CONFIG_SERVER_PASSWORD` variables must be provisioned through a secret manager, Kubernetes Secret, or equivalent secure mechanism.

Do not embed credentials in a URL such as `https://user:password@host`, because URLs can appear in logs, process metadata, traces, or diagnostic tools. Also do not commit real passwords in `application.yml` or the configuration Git repository.

If serving multiple applications, issue separate service accounts per client or client group. Do not share a single username/password across all microservices; if one service is compromised, the shared credential could allow reading the configuration of all other services.

## 5. How Does Authentication Differ from Authorization?

A client can authenticate successfully yet still not be allowed to read an endpoint. For example:

| Identity | Authenticated? | Permissions | Expected Result |
| --- | --- | --- | --- |
| `billing-client` | Yes | `CONFIG_READER` | Reads protected configuration endpoints |
| `billing-client` | Yes | Lacks `CONFIG_CRYPTO_ADMIN` | Denied `/decrypt` |
| `config-operator` | Yes | `CONFIG_READER`, `CONFIG_CRYPTO_ADMIN` | Reads configuration and performs crypto operations per policy |
| Client without credentials | No | None | HTTP 401 or blocked at gateway layer |
| Valid user lacking role | Yes | Insufficient permissions | HTTP 403 |

Typically:

- **401 Unauthorized**: the request did not provide a valid identity or the credentials are invalid.
- **403 Forbidden**: the identity is authenticated but lacks permission to perform the operation.

Distinguishing 401 from 403 helps operations tell whether the failure lies in credentials or authorization policies.

## 6. Restricting Read Access by Application

In multi-application systems, a stronger security requirement is that the `billing-api` client can only read `billing-api`'s configuration, while `inventory-api` can only read its own.

Authorization can be designed around application paths, such as routes of the form:

```text
/billing-api/{profile}/{label}
/inventory-api/{profile}/{label}
```

With Spring Security, you can use separate request matchers for each route group:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers(HttpMethod.GET, "/billing-api/**")
        .hasRole("BILLING_CONFIG_READER")
    .requestMatchers(HttpMethod.GET, "/inventory-api/**")
        .hasRole("INVENTORY_CONFIG_READER")
    .requestMatchers(HttpMethod.GET, "/**")
        .hasRole("CONFIG_READER")
    .anyRequest().denyAll())
```

This example illustrates JSON endpoints in application/profile/label format. Config Server also exposes alternative representations such as YAML/properties, routes with the profile in the filename, or additional endpoints. If implementing per-application authorization, you must cover **all representations of the same data**, avoiding cases where a client is blocked on the JSON endpoint but can read via the equivalent `.yml` endpoint.

For complex policies, use a custom `RequestMatcher` or `AuthorizationManager` to parse the application name according to your Config Server version's exact routes. Test valid paths, variant paths, multi-value profiles, and labels containing `/`. Do not treat simple URL path matchers as a complete security boundary without thorough verification.

## 7. Using OAuth2/JWT for Multi-Service Systems

In systems with an identity provider, OAuth2 Resource Server enables Config Server to validate JWT access tokens. Tokens can carry scopes or authorities to separate configuration read access from administrative permissions.

Dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
```

Issuer configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com/realms/platform
```

The security chain can check scopes:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/actuator/health").permitAll()
                    .requestMatchers(HttpMethod.GET, "/**")
                        .hasAuthority("SCOPE_config.read")
                    .requestMatchers(HttpMethod.POST, "/encrypt", "/decrypt")
                        .hasAuthority("SCOPE_config.crypto")
                    .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
}
```

This code snippet is an alternative to the Basic Auth chain above; do not register both chains matching all requests simultaneously. JWT scopes are typically mapped to authorities prefixed with `SCOPE_`. The identity provider must issue the proper scopes per service account; Config Server must validate issuer, audience, and required claims according to organizational policy.

If using bearer tokens without cookie/session authentication for these API endpoints, you can configure CSRF within a narrow scope suited to the machine-to-machine model. Evaluate CSRF risks and browser mechanisms before bypassing protection; do not disable CSRF globally by reflex.

Config Client must acquire an access token from the identity provider via the client credentials flow or an appropriate service identity mechanism. Token acquisition, caching, refresh, and expiration handling should be delegated to an OAuth2 client library or deployment platform—do not write custom plaintext token-storage logic.

## 8. mTLS and Network-Layer Authentication

Mutual TLS requires both client and server to authenticate each other's certificates. mTLS is useful in a service mesh or environments with an internal PKI, establishing workload identity at the connection layer.

However, mTLS does not automatically replace application-layer authorization. If every valid certificate is allowed to call every endpoint, a service holding a certificate can still read data outside its scope. You can combine mTLS with Spring Security to map the certificate/identity to specific read permissions.

Similarly, an API gateway can validate tokens and enforce policies before requests reach Config Server, yet Config Server should still enforce appropriate protection to prevent bypassing the gateway. Do not expose configuration endpoints directly to public networks if the architecture requires internal-only access.

## 9. Protecting Actuator and Administrative Endpoints

Actuator is commonly enabled for health checks, refresh, or diagnostics. Do not expose all endpoints just because you need a health endpoint.

Example exposing only required endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
```

If `refresh`, `busrefresh`, `env`, or `configprops` are needed, add them deliberately and define dedicated policies. `env` and `configprops` can disclose configuration structure or values; `refresh` and `busrefresh` can alter the behavior of multiple applications. Grant access only to authorized operators or pipelines.

You can separate the management port/interface from the main API port, restrict the bind address to the management network, and apply firewalls/network policies. `management.server.port` and `management.server.address` are properties available depending on the Spring Boot version; verify your actual deployment configuration.

## 10. Distinguishing Config Client Credentials from Config Server Credentials to Git

There are two independent connections:

1. **Client → Config Server:** the client authenticates to read configuration over HTTP(S), using Basic Auth, OAuth2/JWT, mTLS, or an organization-supported mechanism.
2. **Config Server → Git/Vault:** the server uses its own credentials to read the repository or secret store.

Client credentials are not Git access credentials. Do not distribute a Git deploy key to every microservice just so they can call Config Server. The server holds backend read permissions; clients receive only the property sources permitted by server authorization.

Example Git credentials on the Config Server side:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
```

The Git token needs minimal read permissions. Do not reuse this token as an HTTP Basic password for Config Clients.

## 11. Testing Authentication and Authorization

Before deployment, verify these scenarios:

| Test Case | Request | Expected Result |
| --- | --- | --- |
| Missing credentials | GET Config API | 401 or rejected by gateway |
| Wrong password | GET Config API | 401 |
| Valid credential, read role | GET Config API | 200 and scoped `Environment` |
| Read-only credential | POST `/decrypt` | 403 |
| Operator credential | POST `/decrypt` | Allowed if CSRF and crypto policies pass |
| User without refresh role | POST `/actuator/refresh` | 403 |
| Billing client accesses inventory | GET inventory route | 403 if per-application isolation policy is enabled |
| Untrusted certificate | HTTPS/mTLS request | TLS handshake rejected |

You can test the configuration read endpoint with curl:

```bash
curl -i \
  -u "${CONFIG_SERVER_USERNAME}:${CONFIG_SERVER_PASSWORD}" \
  "https://config-server.internal:8443/billing-api/prod/main"
```

Do not enable `--insecure` in production to skip certificate verification. Do not pass passwords directly on the command line if terminal history or process listings might capture them; the example above only illustrates syntax—in practice use secure secret injection or a token flow.

Test both JSON and YAML/properties endpoints, Actuator, encrypt/decrypt, multi-value profiles, and labels. Ensure policies do not inadvertently expose endpoints due to overly broad matchers or a higher-priority filter chain.

## 12. Monitoring, Auditing, and Credential Rotation

An authentication system requires continuous operations:

- Audit the identity calling endpoints, timestamp, application/profile/label, and HTTP outcome.
- Never log Authorization headers, passwords, access tokens, or responses containing secrets.
- Monitor unusual spikes in 401/403 responses, expired tokens, TLS errors, and requests to sensitive endpoints.
- Use dedicated service accounts, least privilege, and appropriate credential lifetimes.
- Rotate passwords, client secrets, certificates, and token signing keys per identity provider policy.
- Immediately revoke credentials of any compromised service; never merely create a new password while leaving the old credential active.
- Periodically review permissions and remove unused service accounts.

If using OAuth2/JWT, verify JWKS/key rotation procedures, issuer/audience checks, and token lifetimes. If using Basic Auth, store strong password hashes in the user store and transmit secrets over encrypted channels. With mTLS, manage certificate issuance, renewal, revocation, and truststores.

## 13. Common Errors

| Symptom | Causes to Check |
| --- | --- |
| Client receives 401 | Missing username/password, invalid/expired token, wrong issuer, or unprovisioned credential |
| Client receives 403 | Authenticated but missing role/scope, or route matcher denies access |
| GET works but POST encrypt/decrypt fails | CSRF token or POST policy not properly configured |
| Valid Basic Auth sent but still rejected | User store, password encoder, `ROLE_` prefix, or `SecurityFilterChain` matcher |
| Actuator health works but refresh is blocked | Policy permits health but has not granted refresh permissions |
| Client reads another application's config | Overly broad path policy, alternative endpoint formats unprotected, or shared credentials |
| TLS handshake fails | Truststore, certificate chain, hostname/SAN, or certificate expiration |

When debugging, determine whether the request fails at the TLS, authentication, or authorization layer. Do not enable verbose logging that could print credentials or tokens in production. Use correlation IDs, principal names, and status codes for tracing without logging secrets.

## 14. Production Deployment Checklist

- [ ] Add `spring-boot-starter-security` and configure an explicit `SecurityFilterChain`.
- [ ] Do not use auto-generated default passwords or shared users in production.
- [ ] Choose Basic Auth over TLS, OAuth2/JWT, or mTLS matching your identity system.
- [ ] Separate configuration read permissions, crypto permissions, and Actuator/refresh permissions.
- [ ] Provision dedicated service accounts with least privilege for each client.
- [ ] If authorizing by application, protect every endpoint representation returning the same data.
- [ ] Do not place credentials in URLs, Git, images, or logs.
- [ ] Protect `/encrypt`, `/decrypt`, `env`, `configprops`, `refresh`, and `busrefresh`.
- [ ] Keep CSRF protection or adjust it strictly for an evaluated machine-to-machine API model.
- [ ] Use TLS/mTLS and verify certificates; never disable hostname verification.
- [ ] Separate Client→Server credentials from Server→Git/Vault credentials.
- [ ] Test 401, 403, cross-application access, Actuator, and crypto endpoints.
- [ ] Have auditing, alerting, credential rotation, and access revocation procedures in place.

Spring Security helps Config Server authenticate clients and restrict permissions per endpoint. When combining per-service identities, TLS, per-application authorization, Actuator protection, and lifecycle-managed credentials, the system can distribute configuration centrally without expanding read access beyond each component's needs.
