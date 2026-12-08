# Spring Security Filter Chain for Authentication

## 1. Why Understanding the Filter Chain Matters

In a Java Servlet application, Spring Security protects requests using a chain of servlet filters. Each filter handles a specific step, such as loading the security context, handling CORS/CSRF, authenticating credentials, managing sessions, translating authentication/authorization exceptions, or checking access permissions.

If you only look at controllers and `@PreAuthorize` annotations, you can miss where a request is actually authenticated. A controller might never be invoked because the request was already rejected at a gateway, servlet filter, or authentication filter. Conversely, a route could accidentally bypass the intended security chain if matchers are misconfigured.

Common mistakes include:

- Having multiple `SecurityFilterChain` beans with incorrect order or matchers.
- An API route matching no chain and falling outside the intended rules.
- Thinking `requestMatchers` selects the chain, when chain selection belongs to `securityMatcher`.
- Adding a custom filter in the wrong position so authentication exceptions are not handled properly.
- Registering the same filter in both the Servlet container and Spring Security, causing the filter to run twice.
- Creating an `Authentication` and marking it as authenticated without verifying credentials.
- Storing `SecurityContext` in a `ThreadLocal` without understanding saving/clearing mechanics or async propagation.
- Disabling CSRF for the entire application even when some endpoints still rely on session cookies.
- Using `permitAll()` and assuming every filter before authorization will be skipped.
- Confusing `oauth2Login()` with `oauth2ResourceServer().jwt()`.

Within **SECURITY_API_SECURITY**, the Spring Security filter chain is the bridge between authentication, authorization, endpoints, and business flows. The goal is to know which chain a request enters, where credentials are verified, how the principal is stored, and how errors are translated into responses.

After this lesson, you will be able to:

1. Explain `DelegatingFilterProxy`, `FilterChainProxy`, and `SecurityFilterChain`.
2. Select the right chain with `securityMatcher` and order multiple chains.
3. Understand the `AuthenticationManager`, `AuthenticationProvider`, and `SecurityContext` flow.
4. Configure session-based login and stateless bearer-token APIs.
5. Place a custom authentication filter in the right position and handle errors properly.
6. Distinguish authentication from authorization, CSRF, and CORS.
7. Test chain matching, authentication, and authorization with Spring Security Test.

## 2. High-Level Architecture of the Filter Chain

In a Spring MVC/Spring Boot application running on the Servlet stack, a request passes through the servlet container before reaching `DispatcherServlet`. Spring Security integrates into this pipeline via a servlet filter proxy.

General flow:

```mermaid
flowchart TD
    A["HTTP Request"] --> B["Servlet Container"]
    B --> C["DelegatingFilterProxy"]
    C --> D["FilterChainProxy: springSecurityFilterChain"]
    D --> E{"First matching SecurityFilterChain"}
    E --> F["Security filters"]
    F --> G["DispatcherServlet"]
    G --> H["Controller / Service"]
    F --> I["Authentication / Authorization response"]
```

### 2.1. DelegatingFilterProxy

`DelegatingFilterProxy` is the servlet filter bridge. The servlet container invokes the proxy, which looks up the corresponding Spring bean (typically named `springSecurityFilterChain`) and delegates the request to that bean.

The benefit is that the filter chain is configured and managed within the Spring `ApplicationContext` while still participating properly in the Servlet filter lifecycle.

In Spring Boot, this infrastructure registration is usually auto-configured. A typical application only needs to declare `SecurityFilterChain` beans rather than creating `DelegatingFilterProxy` manually.

### 2.2. FilterChainProxy

`FilterChainProxy` is the main entry point of Spring Security in the Servlet stack. It holds the list of `SecurityFilterChain` instances, selects the matching chain for a request, and invokes the filters in that chain.

It also performs infrastructure tasks such as `HttpFirewall` integration and clearing `SecurityContextHolder` when the request completes. Do not invoke `FilterChainProxy` directly from a controller or build a parallel security pipeline yourself.

### 2.3. SecurityFilterChain

A `SecurityFilterChain` consists of:

- A request matcher determining which requests belong to the chain.
- The list of security filters configured for the chain.
- Configuration for authentication, authorization, session, CSRF, CORS, headers, and exception handling.

Each request is routed to the first matching chain. Subsequent chains do not run for the same request. Therefore, chain ordering is part of your security policy.

### 2.4. What If No Chain Matches?

If no `SecurityFilterChain` matches, Spring Security does not apply the filters from the declared chains to that request. This is why you should have a fallback chain for the rest of the application, unless out-of-scope routes are explicitly intentional.

Do not assume every request automatically goes to the "closest" chain. Matchers must match according to the actual configuration.

## 3. Distinguishing securityMatcher and requestMatchers

These are two matcher types that are frequently confused.

- `securityMatcher(...)` selects which entire `SecurityFilterChain` will handle the request.
- `requestMatchers(...)` inside `authorizeHttpRequests` determines the authorization rules for the request after the chain has been selected.

Example:

```java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        );

    return http.build();
}
```

Here `/api/**` decides whether the request belongs to the API chain. The `requestMatchers` decide the authorization rules inside that chain.

If `securityMatcher` is omitted, the chain may apply to all requests depending on configuration, preventing other chains from being selected as expected.

### 3.1. Chain Order: First Match Wins

Spring Security evaluates chains in order. A chain with `@Order(1)` is evaluated before one with `@Order(2)`. Once a chain matches, Spring Security uses that chain.

Place specific matchers before broad matchers:

1. Machine-to-machine APIs.
2. Admin or management routes.
3. Browser applications.
4. Fallback for everything else.

Do not place a catch-all chain at the beginning if specialized chains follow it.

### 3.2. permitAll() Does Not Bypass the Filter Chain

`permitAll()` only permits the authorization decision for the matching request. Other filters in the chain can still execute.

For example, a public endpoint can still be processed by CORS, security headers, request validation, or a custom authentication filter. If a custom filter rejects every request missing an API key, `permitAll()` at the authorization layer will not automatically make that filter skip the endpoint.

If a filter applies only to a subset of routes, use a chain matcher or an explicit filter condition.

### 3.3. web.ignoring() Differs from permitAll()

`web.ignoring()` excludes requests from the Spring Security filter chain. When used, filters such as security headers, security context, and other protections do not run.

For public static resources, consider `permitAll()` so general protection layers remain active. Only use `web.ignoring()` when you understand the consequences and genuinely want to skip all of Spring Security for that resource.

## 4. Example Configuration with Multiple SecurityFilterChain Beans

An application may have bearer-token APIs, a session-based browser UI, and separately controlled health endpoints. Splitting chains gives each group an appropriate authentication and session policy.

Spring Security 6 / Spring Boot 3 example:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            );

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/login").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

This example illustrates two trust boundary groups. The API chain accepts bearer tokens and does not rely on HTTP sessions to store authentication; the web chain uses form login and default session behavior suitable for a browser application.

### 4.1. Fallback Chain

If the application has routes outside `/api/**`, the `webChain` in the example above acts as the fallback because it has no restrictive `securityMatcher`. When adding a new chain, verify that it does not accidentally capture requests intended for another chain.

If every chain has a narrow matcher, add a final chain to handle the remainder or explicitly verify which layer protects unmatched requests.

### 4.2. Separating Actuator/Management Endpoints

Management endpoints may require a separate port, network, or authentication policy. Do not rely solely on the `/actuator/**` path if endpoints are exposed on a different management port or gateway route. Verify network exposure, chain selection, and roles together.

### 4.3. Do Not Create Chains Just to Split Configuration Files

Each chain is a security boundary with distinct behavior. Split chains when authentication mechanisms, session policies, CSRF/CORS, or trust levels differ. Too many chains with overlapping matchers become hard to review and easily create policy gaps.

## 5. Steps in the Filter Chain Request Processing

The exact list of filters depends on configuration and Spring Security version. Do not treat a fixed filter list as an immutable order across every application. However, the pipeline can be understood in stages:

1. Normalize and validate the request at the infrastructure layer.
2. Load or create the `SecurityContext`.
3. Apply security headers, CORS, and CSRF according to policy.
4. Handle logout or authentication mechanisms.
5. Create a principal from credentials if valid.
6. Manage anonymous authentication and sessions.
7. Translate authentication/authorization exceptions into HTTP responses.
8. Evaluate authorization for the request.
9. Proceed to the servlet/application if permitted.

Commonly encountered filters:

| Filter | General Role |
|---|---|
| `SecurityContextHolderFilter` | Loads context into `SecurityContextHolder` and manages lifecycle |
| `HeaderWriterFilter` | Writes security response headers |
| `CorsFilter` | Processes CORS according to configuration |
| `CsrfFilter` | Checks CSRF tokens on protected requests |
| `LogoutFilter` | Handles logout |
| `UsernamePasswordAuthenticationFilter` | Handles username/password form login |
| `BearerTokenAuthenticationFilter` | Handles bearer tokens |
| `BasicAuthenticationFilter` | Handles HTTP Basic authentication |
| `AnonymousAuthenticationFilter` | Supplies an anonymous `Authentication` when appropriate |
| `ExceptionTranslationFilter` | Translates authentication/access-denied exceptions into responses |
| `AuthorizationFilter` | Enforces request authorization |

The table above describes roles, not a guarantee that every filter is present in every chain or always appears in the exact table order.

### 5.1. Why Does Order Matter?

Authentication must occur before authorization checks that require a principal. CORS preflight must be processed before authentication middleware demands business credentials. `ExceptionTranslationFilter` must be positioned where it can catch exceptions from downstream filters such as authorization.

When adding a custom filter, know which filters it runs before or after, and whether exceptions thrown at that position will be properly handled.

## 6. Authentication Flow with AuthenticationManager

Authentication in Spring Security follows a provider-based design. A filter collects credentials, creates an unauthenticated `Authentication` object, and hands it to `AuthenticationManager`.

General flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant F as Authentication Filter
    participant M as AuthenticationManager
    participant P as AuthenticationProvider
    participant S as UserDetailsService / Decoder
    participant H as SecurityContextHolder
    C->>F: Request + credential
    F->>M: authenticate(unauthenticated token)
    M->>P: Select supporting provider
    P->>S: Verify credential / load identity
    S-->>P: Verified identity or failure
    P-->>M: Authenticated Authentication
    M-->>F: Authentication result
    F->>H: Set SecurityContext
    F-->>C: Continue filter chain
```

### 6.1. The Authentication Object

`Authentication` typically carries:

- Principal: verified identity or caller details.
- Credentials: credential used for authentication; should be erased/masked after verification.
- Authorities: assigned permissions or scopes.
- Details: request metadata if needed.

An initial authentication request typically has `isAuthenticated() == false`. Only a trusted `AuthenticationManager`/provider should produce an authenticated result.

Do not call `setAuthenticated(true)` yourself on an object controlled by client input. Doing so turns unverified data into a trusted identity.

### 6.2. AuthenticationManager

`AuthenticationManager` is an abstraction with the `authenticate(Authentication)` method. Filters do not need to know whether credentials are verified against a database, LDAP, JWT decoder, certificate, or external service; they simply submit an authentication request and receive the result.

### 6.3. ProviderManager and AuthenticationProvider

`ProviderManager` is the standard implementation. It iterates through `AuthenticationProvider` instances and checks which provider `supports()` the current token type. The matching provider verifies the credentials.

Multiple providers can be configured for multiple mechanisms. Check ordering, parent managers, and failure semantics so a provider does not inadvertently accept a token type it does not manage.

### 6.4. AuthenticationProvider

A provider is responsible for a specific authentication type. For example:

- `DaoAuthenticationProvider`: username/password backed by `UserDetailsService` and `PasswordEncoder`.
- `JwtAuthenticationProvider`: verifies JWTs via a `JwtDecoder`.
- Custom provider: API key, certificate mapping, or a custom identity mechanism.

Separating providers keeps database queries, secret comparisons, and authority assignment out of the filter.

## 7. Username/Password and DaoAuthenticationProvider

For form login, Spring Security typically uses `UsernamePasswordAuthenticationFilter` to read the username/password and submit an unauthenticated `UsernamePasswordAuthenticationToken` to `AuthenticationManager`.

`DaoAuthenticationProvider` coordinates with `UserDetailsService` to load user details and `PasswordEncoder` to verify the password hash.

Example:

```java
@Bean
UserDetailsService userDetailsService(UserRepository users) {
    return username -> users.findByUsername(username)
        .map(user -> User.withUsername(user.getUsername())
            .password(user.getPasswordHash())
            .authorities(user.getAuthorities().toArray(String[]::new))
            .disabled(!user.isEnabled())
            .build())
        .orElseThrow(() -> new UsernameNotFoundException("User not found"));
}

@Bean
PasswordEncoder passwordEncoder() {
    return PasswordEncoderFactories.createDelegatingPasswordEncoder();
}
```

In production:

- The database stores only password hashes produced by an appropriate password hashing algorithm.
- Do not log passwords or authentication request objects.
- Use external error messages that do not reveal whether an account exists.
- Apply rate limiting, lockout/risk controls, and monitoring for login.
- Load authorities from a trusted source, never from a request parameter.

### 7.1. Do Not Build Custom Password Comparison

Do not use `String.equals()` with plaintext passwords stored in the database. `PasswordEncoder` manages hashing algorithms, salts, and hash upgrades when needed.

### 7.2. Authentication Success Does Not Imply Access to Every Object

After authentication, the user still requires authorization by action, tenant, object, and property. Having `ROLE_USER` does not prove a user may read every order whose ID a client submits.

## 8. Bearer Tokens and OAuth2 Resource Server

For APIs receiving access tokens in `Authorization: Bearer ...`, use Spring Security OAuth2 Resource Server instead of writing a custom JWT parser/filter.

Example:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
        )
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults())
        );

    return http.build();
}
```

Spring Security installs `BearerTokenAuthenticationFilter` to read the bearer token, create an authentication request, and forward it to the appropriate authentication manager/provider.

### 8.1. What Must JWT Validation Check?

A valid signature is not enough. A resource server must check at least:

- Signature against trusted keys/algorithms.
- Correct issuer (`iss`).
- Valid expiration (`exp`) and not-before (`nbf`).
- Audience (`aud`) containing the expected API/resource server.
- Token type and profile matching an access token.
- Properly mapped scopes/authorities.
- Clock skew within intentional limits.

Do not accept a JWT merely because its payload decodes. Decoding is not signature verification.

### 8.2. Issuer and Audience

Issuer configuration identifies trusted identity providers. For APIs requiring a specific audience, add an appropriate audience validator; do not assume every JWT issued by the issuer is meant for this API.

With multiple issuers/tenants, consider `AuthenticationManagerResolver` or explicit configuration based on verified request context. Never select an arbitrary issuer solely from an untrusted header.

### 8.3. Scope and Authority Mapping

An OAuth scope such as `orders.read` is typically mapped to the `SCOPE_orders.read` authority. A role such as `ROLE_ADMIN` follows a different convention. Write authorization rules matching the actual authorities produced by your converter.

Do not confuse `roles`, `groups`, or `scope` claims across different IdPs. Test mappings using representative token fixtures.

### 8.4. Do Not Write a Custom JWT Filter When Resource Server Suffices

Manually parsing JWTs with a JSON library or checking claims without verifying signatures easily introduces bypasses. Use Spring Security's `JwtDecoder`, validators, and converters. Only customize when there is a concrete requirement, and preserve all required validations.

## 9. OAuth2 Login vs. OAuth2 Resource Server

These two features serve different roles:

| Feature | Purpose | Common Flow |
|---|---|---|
| `oauth2Login()` | Web application logging users in via an authorization server/identity provider | Authorization Code and browser redirects |
| `oauth2ResourceServer()` | API receiving and verifying access tokens | Bearer token sent in requests |

A web application can use `oauth2Login()` to establish a browser session. A standalone API can use a resource server to verify bearer tokens. If the same application uses both, separate chains by route and session policy to avoid mixing behaviors.

Do not use an ID token as an API access token unless the protocol and audience are explicitly designed for it. An ID token describes an authentication event for the client; an access token grants access to resources.

## 10. HTTP Basic and Other Mechanisms

HTTP Basic can fit certain simple integrations or controlled environments, but credentials are sent on every request and must be protected by TLS. Never use Basic over unencrypted HTTP.

Other mechanisms include:

- X.509/mTLS: certificates identify the workload/client; requires mapping subject/SAN/fingerprint to a principal and checking trust/revocation.
- Pre-authenticated identity: trust identity headers only if a trusted gateway strips client-supplied headers and injects its own over a protected connection.
- API key: suitable for client/integration identification and quotas; not automatically equivalent to user authentication or fine-grained authorization.
- Session cookie: suitable for browser apps; requires CSRF protection and proper session lifecycle management.

Every mechanism must clearly define its credential source, verifier, principal mapping, expiry, revocation, and audit trail.

## 11. SecurityContextHolder and SecurityContext

After authentication succeeds, Spring Security stores the result in `SecurityContext`, typically accessed through `SecurityContextHolder`.

Example of reading the principal:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication != null && authentication.isAuthenticated()) {
    Object principal = authentication.getPrincipal();
}
```

In a standard Servlet application, `SecurityContextHolder` defaults to a `ThreadLocal` strategy. This lets code on the same request thread access the principal without passing it through every method parameter.

### 11.1. Do Not Store SecurityContext in Singleton Fields

Controllers and services are typically singletons. Never store `Authentication` or the current user in a bean field, because concurrent requests will overwrite each other's identity.

Read the context within request scope or pass the principal explicitly to services when appropriate.

### 11.2. Context Must Be Cleared

Spring Security manages the lifecycle and clears the context when the request finishes. Custom code must not leak context to other requests. When managing threads manually or spawning async tasks, use proper context propagation mechanisms and avoid retaining the context longer than necessary.

### 11.3. Async and Thread Pools

`ThreadLocal` does not automatically propagate safely across every thread pool. For async execution, use supported mechanisms such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor`, or explicitly pass principal/authorization context.

Do not copy `SecurityContext` into a shared thread pool without understanding its lifecycle and the risk of leaking identities between tasks.

### 11.4. Servlet Stack and Reactive Stack Differ

This lesson focuses on Servlet/Spring MVC. Spring WebFlux uses `SecurityWebFilterChain` and Reactor Context rather than the Servlet `FilterChainProxy` pipeline. Do not apply `OncePerRequestFilter` examples directly to WebFlux.

## 12. SecurityContextRepository and Session Persistence

`SecurityContextHolder` holds the context while the current request is being processed. `SecurityContextRepository` determines how the context is loaded and saved across requests.

Options include:

- `HttpSessionSecurityContextRepository`: persists the context via the HTTP session.
- `RequestAttributeSecurityContextRepository`: retains the context in request attributes for relevant dispatches.
- `NullSecurityContextRepository`: does not persist the context across requests.
- Custom repository: use only when clearly required and reviewed.

### 12.1. Stateful Sessions

Browser form login typically needs a session to preserve authentication across requests. Upon successful login, the context is saved via the session repository and the browser sends a session cookie on subsequent requests.

Manage session fixation protection, cookie flags, expiry, logout, concurrent session policies, and CSRF.

### 12.2. Spring Security 6 and Explicit Save

In modern Spring Security, `SecurityContextHolderFilter` uses explicit save by default in standard configurations. When a custom authentication flow needs the context to persist to subsequent requests, understand `SecurityContextRepository` and save the context properly; calling `SecurityContextHolder.setContext(...)` alone may only take effect for the current request.

Do not copy context-saving code from older Spring Security versions without checking the behavior of the version in use.

### 12.3. Stateless APIs

For bearer-token APIs, each request carries its credential and the resource server re-verifies the token. Configuration typically uses `SessionCreationPolicy.STATELESS` so Spring Security does not use an HTTP session to store the security context.

Stateless does not mean the rest of the application cannot create a session. Another component could still call `request.getSession()`; inspect the whole application if strict sessionlessness is required.

## 13. SessionCreationPolicy: Choosing the Right Semantics

| Policy | General Meaning |
|---|---|
| `ALWAYS` | Always creates a session |
| `IF_REQUIRED` | Creates a session when needed |
| `NEVER` | Never creates a session itself, but may use an existing one |
| `STATELESS` | Does not use a session to retrieve or store `SecurityContext` |

For browser session login, `IF_REQUIRED` is usually the natural choice. For stateless bearer-token APIs, use `STATELESS` when there is no session authentication.

Do not pick `STATELESS` just to save a little state if the endpoint actually authenticates via session cookies. Doing so can break the authentication flow or invalidate CSRF assumptions.

## 14. Custom API Key Authentication Filter

API keys do not always fit OAuth2 Resource Server. If you need a custom API key mechanism, separate key extraction from key verification.

Recommended architecture:

1. The filter only reads the header per contract, e.g., `X-API-Key`.
2. Creates an unauthenticated authentication request.
3. Calls `AuthenticationManager`.
4. `AuthenticationProvider` looks up the key record and verifies the secret/hash, status, expiry, and scope.
5. The provider returns an authenticated principal/client with appropriate authorities.
6. The filter sets the context and continues the chain.
7. Credential errors are routed through the appropriate `AuthenticationEntryPoint`.

Never store raw API keys in the database or logs. Typically store only a key identifier alongside a hash/secret verifier; support rotation, revocation, expiry, owner, scope, and quota.

### 14.1. Filter Placement

A custom authentication filter must run before `AuthorizationFilter`, though its exact position depends on existing filters and exception handling. If the filter runs before `ExceptionTranslationFilter`, exceptions thrown inside it will not be caught by the downstream filter. In that case, the filter must handle errors itself via an `AuthenticationEntryPoint`/failure handler or be placed at an appropriate position.

Do not blindly place filters "before `UsernamePasswordAuthenticationFilter`" without checking the actual chain pipeline.

### 14.2. Example Filter Configuration

The example below only illustrates registration placement. `ApiKeyAuthenticationFilter` must be implemented to call `AuthenticationManager`, handle errors, and never mark credentials valid on its own:

```java
@Bean
@Order(1)
SecurityFilterChain apiKeyChain(
        HttpSecurity http,
        ApiKeyAuthenticationFilter apiKeyFilter
) throws Exception {
    http
        .securityMatcher("/partner-api/**")
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
        )
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated()
        )
        .addFilterBefore(
            apiKeyFilter,
            UsernamePasswordAuthenticationFilter.class
        );

    return http.build();
}
```

If a filter is added to a Spring Security chain and is also a Spring bean, prevent Spring Boot from registering it a second time as a servlet container filter. Use `FilterRegistrationBean` with `setEnabled(false)` for servlet registration when needed, and verify the filter runs only in the intended chain.

### 14.3. Do Not Write a Superficial AuthenticationProvider

The provider must verify the key ID, secret verifier, enabled/revoked status, expiry, client ownership, allowed audience/routes, and scope. Do not merely check "header is non-empty" and construct a principal.

If a key is invalid or expired, return a uniform authentication failure; do not leak whether a key ID exists in public responses.

### 14.4. API Keys Are Not Object-Level Authorization

An API key identifies a client/integration. You must still determine which tenants, objects, and actions that client is allowed to operate on. Never grant an integration key access to read all data simply because it authenticated successfully.

## 15. ExceptionTranslationFilter: From Exceptions to HTTP Responses

`ExceptionTranslationFilter` bridges security exceptions in downstream filters to HTTP responses. It typically handles:

- `AuthenticationException`: delegates to `AuthenticationEntryPoint`.
- `AccessDeniedException`: if the caller is not properly authenticated, initiates authentication; if already authenticated, invokes `AccessDeniedHandler`.

High-level flow:

```mermaid
flowchart TD
    A["Downstream filter / Authorization"] --> B{"Security exception?"}
    B -->|No| C["Continue to application"]
    B -->|Yes| D{"Authenticated principal?"}
    D -->|No| E["AuthenticationEntryPoint"]
    D -->|Yes| F["AccessDeniedHandler"]
    E --> G["401 / challenge response"]
    F --> H["403 response"]
```

### 15.1. AuthenticationEntryPoint

`AuthenticationEntryPoint` commences or requests authentication. For bearer tokens, Spring Security provides an entry point that returns a `WWW-Authenticate` challenge. For browser form login, the entry point may redirect to the login page.

Do not redirect to a login page for a JSON API when the client expects a `401` JSON response.

### 15.2. AccessDeniedHandler

`AccessDeniedHandler` handles an authenticated principal lacking permissions. It can return a consistent JSON error contract, request ID, and safe client details.

Do not return internal roles, policy expressions, object owners, or cross-tenant data in `403` responses.

### 15.3. Filter Exceptions Are Not Always Translated

`ExceptionTranslationFilter` only catches exceptions thrown downstream of it. A custom filter placed before it that throws `AuthenticationException` can bypass this mechanism.

This is one reason to understand filter ordering before adding custom filters. Inspect logs and traces to see which filter actually produces the response.

## 16. Authorization Happens After Authentication

Authentication answers "who is the caller?". Authorization answers "is the caller allowed to perform this action on this resource?".

In request authorization:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/public/**").permitAll()
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders.read")
    .requestMatchers(HttpMethod.POST, "/api/orders/**")
        .hasAuthority("SCOPE_orders.write")
    .anyRequest().authenticated()
);
```

These rules only check permissions at the route/method level. For object-level authorization, services must still verify resource ownership, tenant, relationships, and state.

### 16.1. Method Security

You can use `@EnableMethodSecurity` and annotations such as `@PreAuthorize` to protect methods/services. For example:

```java
@PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
public Order getOrder(UUID orderId) {
    return orderRepository.findById(orderId)
        .orElseThrow(OrderNotFoundException::new);
}
```

Method security adds a control layer at the business/service tier. It does not replace route checks, and you must avoid performing object lookups prior to authorization in ways that leak data or trigger side effects.

### 16.2. Do Not Use Roles Instead of Object Permissions

`hasRole("USER")` does not prove the caller owns an object. Every read, update, delete, export, or share operation must verify the exact object and tenant scope.

## 17. CSRF and CORS in the Filter Chain

CSRF and CORS solve two different problems.

### 17.1. CSRF

CSRF protects endpoints that rely on credentials automatically attached by the browser, typically session cookies. For browser session applications, keep CSRF protection enabled for state-changing methods and provide tokens to clients as designed.

Only consider disabling CSRF on an API chain when authentication does not rely on ambient browser credentials (e.g., bearer tokens sent explicitly in the `Authorization` header) and your threat model confirms it. If a bearer token is stored in a cookie, CSRF must still be evaluated.

### 17.2. CORS

CORS determines whether a browser allows JavaScript from another origin to read responses. CORS preflight requests usually lack business session credentials; therefore, CORS must be handled before authentication steps that require credentials.

Configure it via `http.cors(Customizer.withDefaults())` with a `CorsConfigurationSource`. Allowlists for origins, methods, headers, and credentials must be specific.

### 17.3. Do Not Use CORS Instead of Authorization

CORS does not block all cross-site requests and does not protect the server from curl, mobile apps, or backend clients. Every endpoint still needs proper authentication, authorization, validation, and CSRF protection.

## 18. Placing Custom Filters Correctly

Spring Security provides methods such as:

- `addFilterBefore(filter, KnownFilter.class)`
- `addFilterAfter(filter, KnownFilter.class)`
- `addFilterAt(filter, KnownFilter.class)`

Choose the anchor filter based on the responsibility being implemented.

Examples:

| Purpose | Position to Consider |
|---|---|
| Correlation/request context | Before filters that read metadata, without altering identity |
| API key authentication | Before authorization; explicit failure/entry point handling |
| Custom authorization | Use `AuthorizationManager`/method security if suitable; if using a filter, place after context and before controller |
| Audit decision | After principal/decision is available; avoid logging secrets |
| Response headers | Use built-in Spring Security header configuration when available |

### 18.1. Do Not Use Filters for Every Business Rule

Filters suit cross-cutting HTTP concerns. Business authorization over orders, invoices, or tenants generally belongs in the service/policy layer where domain context is available and easier to test.

### 18.2. OncePerRequestFilter

`OncePerRequestFilter` helps prevent a filter from running repeatedly across certain dispatches of the same request according to its semantics. It is not an absolute guarantee of "exactly once" across all async/error dispatches or every forward/include pattern.

If the application uses async servlets or error dispatches, check `shouldNotFilterAsyncDispatch`, `shouldNotFilterErrorDispatch`, and container behavior.

### 18.3. Avoid Double Filter Registration

A `Filter` bean can be auto-registered by Spring Boot with the Servlet container. If you also add it to a Spring Security chain, requests can pass through the filter twice at different points.

When a filter belongs only to Spring Security, disable servlet auto-registration appropriately and test the execution count. Do not rely on logs that "look like it ran only once."

## 19. HttpFirewall and Request Paths

`FilterChainProxy` uses `HttpFirewall` to inspect/normalize requests before matchers and filters run. The goal is to reduce ambiguity among components when interpreting paths, separators, encoded characters, and request targets.

Do not disable the firewall or relax its rules just to make an unusual URL work without understanding the risks. If the gateway, servlet container, and Spring Security normalize paths differently, attackers may find ways to make routing and authorization layers interpret the same request differently.

Check edge cases including:

- Encoded slashes or backslashes.
- Duplicate slashes.
- Path parameters or semicolons.
- Dot segments and path traversal encodings.
- Unusual HTTP methods.
- Conflicting headers or malformed requests.

Use canonical route mappings and test across the full proxy/container/security chain.

## 20. Authentication Failures, Logout, and Credential Lifecycle

Authentication is not just a one-time credential check. Systems must handle expiry, revocation, rotation, logout, and compromise.

### 20.1. Expired or Revoked Tokens

Self-contained JWTs are typically verified by signature and claims; a token may remain valid until expiry if the resource server does not check revocation state. When fast revocation is required, consider short token TTLs, introspection, denylists, or appropriate key/session revocation designs.

### 20.2. Logout

With session login, logout must invalidate the session and clear the security context/cookies as configured. With stateless bearer tokens, client-side logout only deletes the token on the client; issued tokens may remain valid until expiry or until a revocation mechanism takes effect.

Do not claim stateless logout revokes tokens if the server has no revocation mechanism.

### 20.3. Credential Rotation

When rotating API keys or signing keys:

- Provide a controlled overlap period if needed.
- Verify consumers have switched to the new key.
- Revoke the old key by a deadline.
- Monitor requests still using the old key.
- Never log secrets during migration.

## 21. Testing the Filter Chain with Spring Security Test

Security configurations should be tested with requests flowing through the Spring Security filter chain, not just by calling controller methods directly.

### 21.1. Verifying Required Authentication

MockMvc example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ApiSecurityTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void requestWithoutAuthenticationIsRejected() throws Exception {
        mockMvc.perform(get("/api/orders"))
            .andExpect(status().isUnauthorized());
    }
}
```

The exact status depends on your entry point and API contract. What matters is proving that an uncredentialed request never reaches the business handler.

### 21.2. Testing Authorization with JWT Test Principals

```java
@Test
void readScopeCanReadOrders() throws Exception {
    mockMvc.perform(get("/api/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")
            )))
        .andExpect(status().isOk());
}

@Test
void missingWriteScopeIsForbidden() throws Exception {
    mockMvc.perform(post("/api/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")
            )))
        .andExpect(status().isForbidden());
}
```

`jwt()` creates a mock authentication for authorization tests. It does not verify real JWT signatures, issuers, audiences, or JWKS. Use these tests to verify authorization rules; write separate tests for decoders/validators or integration tests against a test issuer/JWKS.

### 21.3. Limitations of @WithMockUser

`@WithMockUser` creates a mock security context with the specified user/authorities. It is useful for method security or authorization tests, but it bypasses filters that extract and verify real credentials.

Do not use a `@WithMockUser` test to conclude that a login/password filter or bearer-token filter works properly.

### 21.4. Testing Chain Selection

Verify differing behavior across `/api/**`, `/admin/**`, and web routes:

- APIs require bearer tokens and create no session.
- Web routes use session/form login.
- Public routes only `permitAll` within their intended scope.
- Unknown routes are still protected by a fallback chain.
- Request path variants do not bypass chains.

Use real requests through MockMvc and, when needed, integration tests through an embedded server/proxy.

### 21.5. Testing CSRF and CORS

For session-based form flows, verify that POST/PUT/DELETE without a CSRF token are rejected and requests with a valid token succeed. Test `OPTIONS` preflight requests from valid and invalid origins; confirm response headers are accurate and preflight is not blocked by authentication middleware.

## 22. Observing and Debugging the Filter Chain

When a request is rejected, you need to know which filter made the decision. You can enable Spring Security logging in development/test environments:

```yaml
logging:
  level:
    org.springframework.security: TRACE
```

Do not enable broad `TRACE` logging in production without evaluating volume and sensitive data exposure. Logs may contain request details or information that should not be retained long-term.

Observe:

- Selected chain.
- Authentication mechanism/filter.
- Principal type and pseudonymized client reference.
- Authentication success/failure reason.
- Authorization decision and policy.
- HTTP status and response origin.
- Request ID/trace ID.
- Session creation or reuse when relevant.

Never log passwords, bearer tokens, API keys, cookies, or private keys. Avoid logging raw JWTs for "quick debugging."

### 22.1. Debugging Chain Matchers

When a request enters the wrong chain, check:

1. Actual URL/method after proxy rewrites.
2. Each chain's `securityMatcher`.
3. `@Order` and which chain matches first.
4. Context path/servlet path.
5. Request dispatcher type.
6. Path normalization and firewall behavior.

### 22.2. Debugging 401 and 403

- 401: inspect credential extraction, token validation, issuer/audience, and entry point.
- 403: inspect principal, authorities, matchers, authorization manager, CSRF, and access denied handler.
- Unexpected redirect: inspect form login entry point or request cache.
- Filter running twice: inspect servlet registration and security-chain registration.

## 23. Common Design Mistakes

1. **Ignoring first-match-wins.** A broad chain at the top shadows specialized chains.
2. **Confusing `securityMatcher` with `requestMatchers`.** Selects the wrong chain or applies incorrect authorization.
3. **Missing a fallback chain.** Some routes are not processed by Spring Security.
4. **Overbroad `web.ignoring()`.** Skips all security filters.
5. **Assuming `permitAll()` skips authentication filters.** Custom filters can still block the request.
6. **Manually building a trusted Authentication.** Grants a principal without verifying credentials.
7. **Parsing JWTs manually.** Misses signature, issuer, audience, or expiry validation.
8. **Confusing OAuth2 Login with Resource Server.** Uses the wrong flow and token type.
9. **Disabling CSRF globally.** Leaves session-cookie endpoints exposed to CSRF.
10. **Using CORS instead of authorization.** Non-browser clients can still call the API.
11. **Placing a custom filter before ExceptionTranslationFilter and throwing exceptions.** Authentication failures are not translated properly.
12. **Registering a filter twice.** Runs in both the Servlet container and the Spring Security chain.
13. **Misusing ThreadLocal context in async code.** Principal is lost or leaked between tasks.
14. **Calling only SecurityContextHolder.setContext while expecting session persistence.** Context is not persisted under explicit-save defaults.
15. **Using `STATELESS` in a session-cookie application.** Breaks authentication behavior.
16. **Testing only with `@WithMockUser`.** Fails to test real filter authentication.
17. **Not testing routes behind proxy rewrites.** Chain matchers see different paths than expected.
18. **Logging raw tokens or passwords.** Telemetry becomes a credential leak source.
19. **Folding object-level authorization into generic roles.** Users with the role can still access another tenant's objects.
20. **Neglecting logout/revocation semantics.** Client deletes the token while the token remains valid.

## 24. Spring Security Filter Chain Design Checklist

Before shipping a security configuration, verify:

- [ ] The application uses the proper Servlet stack or WebFlux stack.
- [ ] The roles of `DelegatingFilterProxy` and `FilterChainProxy` are understood.
- [ ] Every `SecurityFilterChain` has a clear matcher and purpose.
- [ ] Specific chains are ordered before broad chains; first-match-wins is tested.
- [ ] A fallback chain exists or unmatched requests are intentionally handled.
- [ ] `securityMatcher` is properly distinguished from `requestMatchers`.
- [ ] Public endpoints use `permitAll` when general security filters are still needed.
- [ ] Authentication filters invoke the appropriate `AuthenticationManager`/`Provider`.
- [ ] Unverified `Authentication` objects are never marked authenticated.
- [ ] JWT validation checks signature, issuer, audience, expiry, token type, and authority mapping.
- [ ] OAuth2 Login and Resource Server are configured for their intended roles.
- [ ] `SessionCreationPolicy` matches cookie/session vs. bearer-token API behavior.
- [ ] `SecurityContextRepository` and explicit save semantics are clearly understood.
- [ ] Async/thread pools do not leak `SecurityContext`.
- [ ] Custom filters have explicit placement and proper exception handling.
- [ ] Filters are not double-registered in both the Servlet container and Security chain.
- [ ] CSRF is disabled only on chains whose threat model justifies it.
- [ ] CORS preflight is handled before authentication when needed.
- [ ] `AuthenticationEntryPoint` and `AccessDeniedHandler` conform to the API contract.
- [ ] Object/tenant authorization is still enforced at the service/policy layer.
- [ ] `HttpFirewall` is not arbitrarily relaxed.
- [ ] Tests cover authentication, authorization, chain selection, CSRF, CORS, and fallback.
- [ ] Tests use mock principals appropriately and include integration tests for real credentials.
- [ ] Logging/metrics contain no secrets and include request correlation.
- [ ] Logout, expiry, revocation, and credential rotation have clear semantics.

## 25. Conclusion

The Spring Security filter chain is the enforcement pipeline for security policies on Servlet requests. `DelegatingFilterProxy` forwards requests to `FilterChainProxy`; the proxy picks the first matching `SecurityFilterChain`; filters within that chain load context, verify credentials, apply CSRF/CORS, translate exceptions, and enforce authorization before the request reaches the controller.

Secure design begins with clear chain matchers, non-overlapping unintended order, and a controlled fallback. Authentication should flow through `AuthenticationManager` and `AuthenticationProvider`; verified principals are stored in `SecurityContext`; and session persistence or stateless behavior must match how clients transmit credentials.

Add custom filters only when necessary, in a well-understood position, and with proper error handling. Use Resource Server for bearer JWTs, preserve CSRF for session-based browser flows, never use CORS as a substitute for authorization, and test requests through the real filter chain. Once this pipeline is well understood, engineering teams can pinpoint exactly where a request is blocked, why a principal is trusted, and which policy allows or denies an operation.
