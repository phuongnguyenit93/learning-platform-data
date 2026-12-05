# Configuring Spring Security for Spring MVC or Spring WebFlux

A service broker exposes HTTP endpoints per the Open Service Broker API (OSB API), such as `GET /v2/catalog`, provisioning a service instance, updating, binding, unbinding, and deprovisioning. These endpoints are called by the platform using the machine-to-machine authentication mechanism configured when registering the broker. Spring Security needs to authenticate the platform, verify API access permissions, and protect administrative endpoints while preserving the HTTP contract required by the OSB API.

With `SPRING_CLOUD_SERVICE_BROKER`, there are two common web deployment models: Spring MVC running on the Servlet stack and Spring WebFlux running on the reactive stack. Both use Spring Security, but their filter chain configuration and authentication types differ. An application must choose the configuration that matches the active web stack; do not register both configurations simultaneously as if they were interchangeable. This lesson presents two separate approaches for protecting the OSB API, broker credentials, Actuator, and internal endpoints.

## 1. Defining the Broker's Security Boundaries

Before writing configuration, identify the endpoint groups and callers:

| Endpoint Group | Expected Caller | Policy |
|---|---|---|
| `/v2/**` | Cloud platform or registered OSB client | Authenticate the broker client; allow only operations within the OSB API contract. |
| `/actuator/health` | Load balancer/orchestrator or monitoring system | Expose only minimal health status if needed. |
| Remaining Actuator endpoints | Authorized operator or monitoring system | Restrict by role, management network, or dedicated management port. |
| `/admin/**` or internal APIs | Operator/internal service | Separate authentication, explicit authorization, and auditing. |
| Static/UI endpoints (if any) | Operator via browser | May use sessions, form login, and CSRF according to application needs. |

Do not assume the entire application consists only of the OSB API. If there is an admin UI, actuator, or internal API, separate the security rules so that OSB configuration does not accidentally leave the remaining endpoints open.

## 2. The OSB API and Authentication Mechanisms

The OSB API defines the protocol and broker operations, while how the platform authenticates to the broker depends on integration configuration. One common model is HTTP Basic Authentication over TLS; some environments may place a reverse proxy, mTLS, or another authentication mechanism depending on platform and broker capabilities.

Principles to maintain:

- Accept requests only from registered and authenticated platforms/clients.
- Transmit credentials over HTTPS/TLS; never send Basic credentials over plain HTTP.
- Each platform or environment should have separate credentials so they can be revoked/rotated independently.
- Store credentials in a secret manager or the deployment environment's secret store; never hardcode them in source code or commit them to YAML.
- Never log `Authorization`, cookies, tokens, or sensitive request headers.
- Broker client authentication does not replace authorization checks at the service instance, tenant, or binding level.

Example request using Basic Authentication:

```http
GET /v2/catalog HTTP/1.1
Host: broker.example.internal
X-Broker-API-Version: 2.14
Authorization: Basic <base64-credentials>
Accept: application/json
```

Base64 is only encoding, not encryption. TLS protects data in transit; Spring Security verifies authentication credentials on the server side.

## 3. Choosing the Right Web Stack: MVC or WebFlux

Spring MVC runs on the Servlet API and uses `SecurityFilterChain` with `HttpSecurity`. Spring WebFlux uses the reactive runtime and is configured with `SecurityWebFilterChain` and `ServerHttpSecurity`.

| Component | Spring MVC | Spring WebFlux |
|---|---|---|
| Runtime | Servlet container | Reactive server (e.g., Reactor Netty) |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Configurer | `HttpSecurity` | `ServerHttpSecurity` |
| Authorization DSL | `authorizeHttpRequests` | `authorizeExchange` |
| User details | `UserDetailsService` | `ReactiveUserDetailsService` |
| Authentication manager | `AuthenticationManager` | `ReactiveAuthenticationManager` |
| HTTP testing | MockMvc | WebTestClient |

The dependency types and auto-configuration determine which stack the web application actually runs on. Never mix `HttpSecurity` with `ServerHttpSecurity`, never use Servlet filters for WebFlux, and never use reactive security chains for a pure MVC application. If a project pulls in both starters transitively via dependencies, inspect the type of application context that Spring Boot initializes.

## 4. Configuring Spring Security for Spring MVC

With Spring MVC, create a `SecurityFilterChain` protecting the entire OSB API. The following example uses HTTP Basic for illustration; actual credentials must come from secure configuration sources and an appropriate user store.

```java
@Configuration
@EnableWebSecurity
public class OsbMvcSecurityConfiguration {

    @Bean
    SecurityFilterChain osbApiSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/v2/**")
                .authorizeHttpRequests(authorize -> authorize
                        .anyRequest().authenticated()
                )
                .httpBasic(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
                )
                .csrf(AbstractHttpConfigurer::disable)
                .build();
    }
}
```

What this configuration does:

- `securityMatcher("/v2/**")` restricts this chain to OSB API endpoints.
- `anyRequest().authenticated()` requires every request in this chain to be authenticated.
- `httpBasic(...)` enables Basic Authentication for the platform if that is the configured mechanism.
- `STATELESS` avoids creating HTTP sessions to store login state.
- CSRF is disabled in this machine-to-machine API chain; only do this when endpoints do not rely on cookies/sessions or browser ambient credentials. If the API could be called with credentials automatically sent by a browser, re-evaluate CSRF or apply appropriate protections.

If the application has an admin UI, create a separate chain for the UI and keep CSRF enabled as required for session-based browser flows. Never disable CSRF globally across the entire application just because the OSB API is machine-to-machine.

### Configuring Users and Password Encoder

Never store plaintext passwords or use hardcoded passwords. Spring Security should compare passwords encoded with `PasswordEncoder` against values retrieved from a secret store or protected credential store.

Structural example for a broker client:

```java
@Configuration
public class BrokerClientAuthenticationConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService brokerUsers(BrokerCredentialRepository repository) {
        return username -> repository.findActiveByUsername(username)
                .map(credential -> User.withUsername(credential.username())
                        .password(credential.passwordHash())
                        .roles("BROKER_PLATFORM")
                        .disabled(!credential.active())
                        .build())
                .orElseThrow(() -> new UsernameNotFoundException("Invalid broker credentials"));
    }
}
```

`BrokerCredentialRepository` is an application-defined domain component. Records should store only password hashes or references to a secret store, active status, expiration timestamp, and rotation metadata. Never store raw passwords for convenient comparison.

If multiple platform credentials are needed, each credential should have its own username/client ID and appropriately granted permissions. During rotation, a short transition period may allow two valid credentials, after which the old credential is revoked.

## 5. Configuring Separate Chains for UI and Actuator in MVC

If the same application hosts management endpoints, ensure no fallback chain accidentally permits anonymous access. You can define a higher-priority chain for OSB, a chain for actuator, and a final chain for remaining endpoints.

```java
@Configuration
@EnableWebSecurity
public class ApplicationSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain osbChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/v2/**")
                .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
                .httpBasic(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .csrf(AbstractHttpConfigurer::disable)
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain actuatorChain(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/actuator/**")
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/actuator/health").permitAll()
                        .anyRequest().hasRole("OPS"))
                .httpBasic(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .csrf(AbstractHttpConfigurer::disable)
                .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth.anyRequest().denyAll())
                .build();
    }
}
```

This is an illustrative example. Chains share an authentication provider/user store appropriate for the application's configuration. If actuator runs on a separate management port or management context, actual configuration may need to be placed in that context. Never expose the entire actuator just because `/actuator/health` needs to be reached by a load balancer.

## 6. Configuring Spring Security for Spring WebFlux

With WebFlux, use `SecurityWebFilterChain` and `ServerHttpSecurity`. Never declare a Servlet `SecurityFilterChain` for reactive endpoints.

```java
@Configuration
@EnableWebFluxSecurity
public class OsbWebFluxSecurityConfiguration {

    @Bean
    SecurityWebFilterChain osbApiSecurity(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                        .pathMatchers("/v2/**").authenticated()
                        .anyExchange().denyAll()
                )
                .httpBasic(Customizer.withDefaults())
                .securityContextRepository(
                        NoOpServerSecurityContextRepository.getInstance()
                )
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .build();
    }
}
```

In this example:

- `authorizeExchange` applies authorization per reactive exchange.
- `pathMatchers("/v2/**").authenticated()` protects OSB endpoints.
- `anyExchange().denyAll()` denies routes not declared in this chain.
- `NoOpServerSecurityContextRepository` avoids storing the security context in a server-side session.
- CSRF is disabled only when the chain serves a machine-to-machine API that does not use cookie/session authentication; if there is a browser flow, configure CSRF separately.

If a WebFlux application has multiple endpoint groups, create security chains with explicit matchers/ordering or declare specific path authorizations. Never apply a broad `permitAll()` rule to `/v2/**` to work around integration errors.

### Reactive User Details

WebFlux uses `ReactiveUserDetailsService` and a reactive authentication provider. Example:

```java
@Configuration
public class ReactiveBrokerAuthenticationConfiguration {

    @Bean
    MapReactiveUserDetailsService brokerUsers(PasswordEncoder passwordEncoder) {
        UserDetails platform = User.withUsername("platform-client")
                .password(passwordEncoder.encode("<load-from-secret-store>"))
                .roles("BROKER_PLATFORM")
                .build();

        return new MapReactiveUserDetailsService(platform);
    }
}
```

This is only a structural example for development environments. Never leave placeholders or literal passwords in source code when deploying. For production, use a reactive repository/identity store or an appropriate authentication manager; never use an in-memory user store as a production credential store.

If the repository uses blocking JDBC, never call it directly on the event loop. Choose R2DBC or isolate blocking operations on an appropriate scheduler. A reactive API does not automatically make password lookups or provider calls non-blocking.

## 7. Authorization: Authentication Is Not Enough

Authentication answers "who is the caller?". Authorization answers "what is the caller allowed to do?". After the platform authenticates successfully, the broker must still verify permissions on each service instance and binding.

Example verification layers:

- The broker client is authorized to call the OSB API.
- The request references the exact provisioned service ID and plan ID.
- The instance belongs to the authenticated organization/space or tenant context.
- The binding ID belongs to the right instance and consumer.
- The instance is in a state that allows update, bind, or deprovision.
- Administrative operations are restricted to the appropriate role.

Never use `hasRole("BROKER_PLATFORM")` as proof that the caller can access every instance. If there are multiple platforms or tenants, store the principal/client ID and scope in the security context, then verify resource ownership in the service layer.

Method security can be enabled for business services:

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

Example method authorization for an internal management API:

```java
@PreAuthorize("hasRole('OPS')")
public Mono<BrokerOperation> retryFailedOperation(String operationId) {
    return operationService.retry(operationId);
}
```

Method security is an additional defense layer. The service must still verify that the operation falls within the operator's allowed management scope and record an audit event when executing a retry.

## 8. CSRF and CORS for the OSB API

CSRF and CORS solve two different problems:

- **CSRF** protects an application from forged requests sent by a browser along with automatic credentials, typically involving cookies/sessions or ambient authentication mechanisms.
- **CORS** is a browser policy controlling whether JavaScript from another origin may read responses or send certain types of requests. CORS is not a caller authentication mechanism.

The OSB API is normally called server-to-server by the platform, not by JavaScript running in a browser. Therefore, a dedicated chain for OSB may not need CSRF tokens if it uses machine-to-machine credentials, does not rely on cookies/sessions, and does not open browser login flows. If the same host serves an admin UI or Basic credentials could be sent automatically by a browser, evaluate CSRF according to the actual threat model; never disable CSRF application-wide out of habit.

CORS can usually stay disabled for the OSB API if no valid browser client needs to call it directly. If it must be enabled, allowlist only the origins, methods, and headers genuinely required. Never use a wildcard origin together with credentials. Never allow all origins just to clear a browser console error.

## 9. Protecting OSB Endpoints and Handling HTTP Errors

Security filters run before controllers/services. If the caller is unauthenticated, Spring Security typically returns `401 Unauthorized`; if the caller is authenticated but lacks permission, it returns `403 Forbidden`. Status codes and bodies must remain compatible with the contract and how the platform integrates with the broker.

Principles:

- Never convert authentication errors into `200 OK` with an error body.
- Never return stack traces, password hashes, username enumeration cues, or identity store details in responses.
- Never let a global exception handler overwrite Spring Security's `401/403` responses or OSB error mapping.
- If the platform requires a custom JSON error body format, configure `AuthenticationEntryPoint` and `AccessDeniedHandler` carefully, then test against real endpoints.
- Never assume every OSB client handles Basic challenges or error bodies identically; verify target platform behavior.

Example MVC handler returning a minimal body:

```java
@Component
public class OsbAuthenticationEntryPoint implements AuthenticationEntryPoint {
    @Override
    public void commence(HttpServletRequest request,
                         HttpServletResponse response,
                         AuthenticationException exception) throws IOException {
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.getWriter().write(
                "{\"description\":\"Broker authentication is required.\"}"
        );
    }
}
```

This is an example for the Servlet stack; register the entry point in the right chain and ensure JSON literals are safely escaped/serialized. When using the Spring Cloud Open Service Broker error model, verify actual responses so you do not break the framework's error contract. With WebFlux, use `ServerAuthenticationEntryPoint` and `ServerAccessDeniedHandler`, not the Servlet interfaces.

## 10. Protecting Credentials and Environment Configuration

Broker credentials and credentials used to call providers are two different secret types:

| Secret | Used For | Storage Location |
|---|---|---|
| Broker client credential | Platform authenticating to the broker | Broker's protected secret store/configuration. |
| Provider API credential | Broker calling cloud/database provider | Secret manager or workload identity; least-privilege scope. |
| Binding credential | Consumer application connecting to service | Secret store or credential store with encryption and dedicated lifecycle. |
| Signing/encryption key | Signing tokens or encrypting data | Key management service/HSM or dedicated secret store. |

Never share the same password between the broker API and provider admin. Never put secrets in a committed `application.yml`, Docker image, command-line arguments, or startup logs. When using environment variables, protect process/environment read permissions and prefer platform-native secret manager integration.

Credentials require a rotation workflow:

1. Create a new credential and update the platform/secret store per plan.
2. Provide a transition window if the platform supports two credentials.
3. Monitor successful authentication with the new credential.
4. Revoke the old credential.
5. Record an audit event without including the secret value.

## 11. TLS, Reverse Proxy, and Management Networks

Spring Security authenticates requests at the application level, but TLS may be terminated at an ingress, load balancer, or reverse proxy. Ensure:

- Connections from the platform to the edge use TLS with valid certificates.
- If TLS terminates at the proxy, the proxy-to-broker connection is also protected according to the threat model.
- The broker trusts forwarded headers only from trusted proxies; never accept `X-Forwarded-Proto` or client IP headers sent directly by Internet clients.
- Do not expose the management port or actuator on public networks unnecessarily.
- Network policies/firewalls allow only the platform and required operational components to reach the broker.
- Never allow internal provider endpoints or database admin interfaces to be reached unintentionally through the OSB API.

If the application needs to know the original request was HTTPS behind a proxy, configure a forwarded-header strategy matching the architecture. Never use arbitrary client-supplied headers to decide to bypass TLS or authorization.

## 12. Actuator and Management Endpoints

Actuator can expose health, metrics, env, beans, mappings, loggers, and other sensitive details depending on exposed endpoints. Expose only the endpoints genuinely needed.

Example configuration restricting exposure:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: when_authorized
```

Available properties and endpoints depend on the Spring Boot version/dependencies. Even after limiting exposure, an appropriate security chain or management network/port is still required. Never expose `env`, `configprops`, `heapdump`, `loggers`, or runtime-mutating endpoints to public networks without strict necessity and tight controls.

`/actuator/health` may be accessed by a load balancer if the response contains only minimal status. Health details and provider/database information should require an administrative role or be accessible only on the management network.

## 13. Testing Spring MVC with MockMvc

With MVC, use `@SpringBootTest` combined with `@AutoConfigureMockMvc` or an appropriate test slice to exercise the actual security filters.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OsbMvcSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void catalogRequiresAuthentication() throws Exception {
        mockMvc.perform(get("/v2/catalog"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedPlatformCanReadCatalog() throws Exception {
        mockMvc.perform(get("/v2/catalog")
                        .with(httpBasic("platform-client", "test-password")))
                .andExpect(status().isOk());
    }
}
```

This is a test example; usernames/passwords must come from dedicated test configuration and the catalog endpoint must have valid test fixtures. Never use production credentials in tests. If the configuration does not use Basic auth, replace the request post-processor with the actual auth mechanism.

## 14. Testing Spring WebFlux with WebTestClient

With WebFlux, use `WebTestClient` and its corresponding security test support:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OsbWebFluxSecurityTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void catalogRequiresAuthentication() {
        webTestClient.get()
                .uri("/v2/catalog")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedPlatformCanReadCatalog() {
        webTestClient.get()
                .uri("/v2/catalog")
                .headers(headers -> headers.setBasicAuth(
                        "platform-client", "test-password"))
                .exchange()
                .expectStatus().isOk();
    }
}
```

This example illustrates testing a reactive server. If using `@WebFluxTest`, import the security configuration and mock service/controller dependencies. Never run a MockMvc test as proof for a WebFlux chain or vice versa.

## 15. Security Testing Matrix

Beyond the happy path, verify:

| Case | Expected Result |
|---|---|
| Sending no credentials to `/v2/catalog` | `401` or challenge per the configured auth scheme. |
| Incorrect credentials | Rejected without calling business services. |
| Valid credentials | Request passes authorization and reaches the OSB handler. |
| Caller lacking admin role calling `/admin/**` | `403` or denied per policy. |
| Request referencing another tenant's instance | Denied by service-level authorization. |
| Calling sensitive actuator endpoints from public network | Inaccessible. |
| CSRF request to UI/session endpoint | CSRF enforced per UI policy. |
| OSB machine-to-machine request without cookies | No CSRF token required if the chain is properly designed as stateless. |
| CORS from non-allowlisted origin | Browser policy blocks that origin. |
| `Authorization` header appearing in logs | Test must detect and fail. |
| Rotated/revoked credential | Old credential no longer authenticates after the transition window. |

Tests should verify both HTTP status and side effects: unauthenticated requests must not call providers, create operations, or modify the database.

## 16. Common Configuration Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `SecurityFilterChain` for WebFlux | Security does not protect reactive routes as expected | Use `SecurityWebFilterChain`. |
| Using `SecurityWebFilterChain` for MVC | Servlet endpoints are not configured properly | Use `SecurityFilterChain`. |
| Setting `permitAll()` on `/v2/**` so the platform can call it | OSB API left open to unauthenticated callers | Configure auth properly and verify platform-side credentials. |
| Checking only the platform role | Other tenants/instances can be accessed | Check ownership in the service layer. |
| Disabling CSRF application-wide | UI/session endpoints become vulnerable to CSRF | Separate API chains and UI chains. |
| Allowing CORS `*` | Expands browser attack surface | Disable if unnecessary or allowlist specific origins. |
| Exposing all Actuator endpoints | Leaks configuration, environment, and operational data | Restrict exposure, auth, and management network. |
| Hardcoding passwords in YAML/source | Secrets leaked via repo/image | Use a secret manager and rotation. |
| Uncontrolled reverse proxy headers | Possible scheme/IP spoofing or policy bypass | Trust only designated proxies and configure forwarded headers properly. |
| Exception handler overriding 401/403 | Platform receives responses violating the contract | Test security entry points and OSB error mapping. |

## 17. Implementation Checklist

- Determine whether the application runs Spring MVC or Spring WebFlux.
- Use the right security chain for the active web stack.
- Protect all of `/v2/**` with the agreed platform/broker mechanism.
- Use TLS and manage broker credentials outside source code.
- Configure stateless handling for the OSB machine-to-machine API where appropriate.
- Disable CSRF only in chains not using cookies/sessions; keep CSRF for UIs requiring protection.
- Keep CORS disabled if cross-origin browser access is unneeded; if enabled, use explicit allowlists.
- Keep authentication and authorization distinct; enforce tenant/instance ownership checks.
- Apply dedicated role/network policies for management endpoints and Actuator.
- Trust reverse proxies only when inside the trust boundary.
- Ensure 401/403 and error responses match the platform/OSB contract.
- Provide integration tests for MVC or WebFlux matching the runtime.
- Verify unauthenticated requests cause no side effects and secrets never appear in logs.

Spring Security protects the service broker at the HTTP layer, but complete security also depends on authorization in the service layer, secret management, TLS, deployment networking, and operational procedures. By cleanly separating MVC and WebFlux configurations, protecting all OSB endpoints, restricting Actuator, and enforcing permissions on each instance/binding, the broker can accept platform requests while maintaining the boundary between public APIs and internal administrative functions.
