# Declaring Security Rules and the Execution Role of the Filter Chain

In **Declarative Programming**, we describe desired access conditions, while the framework decides how to evaluate them as requests flow through the application. Spring Security supports this approach by configuring rules such as "public resources", "authenticated users", "only ADMIN can access", or "only users with `invoice:read` permission can view invoices".

HTTP rules are declared using the `HttpSecurity` DSL. When a request arrives, Spring Security passes it through a chain of filters. Filters handle security tasks such as loading the `SecurityContext`, authenticating credentials, handling CSRF, translating security exceptions, and finally evaluating access permissions. `AuthorizationFilter` uses the declared rules to decide whether the request may proceed.

For example, an application can describe a policy:

- Login page and static assets are publicly accessible.
- Authenticated users can view their own profile.
- Users with role `ANALYST` or `ADMIN` can view reports.
- Only `ADMIN` can administer the system.
- All remaining requests are denied.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Servlet container]
    B --> C[DelegatingFilterProxy]
    C --> D[FilterChainProxy]
    D --> E[Select first matching SecurityFilterChain]
    E --> F[Security filters]
    F --> G[Authentication and SecurityContext]
    G --> H[ExceptionTranslationFilter]
    H --> I[AuthorizationFilter]
    I -->|Allowed| J[DispatcherServlet / Controller]
    I -->|Security exception raised| H
    H --> K[AuthenticationEntryPoint or AccessDeniedHandler]
~~~

The key insight is that **declarative rules** and **execution mechanisms** work together as two parts. Configuration states who can do what; the filter chain routes requests through security steps and enforces that policy at the right moment.

## 1. Where Does Spring Security Sit in the Request Flow?

The scope of this article is the Servlet stack. If an application uses Spring WebFlux, the corresponding model uses `SecurityWebFilterChain`, `WebFilter`, and `ServerHttpSecurity` configuration; do not use Servlet stack `SecurityFilterChain` beans for a reactive application.

In a Spring MVC application running on the Servlet stack, Spring Security integrates into the servlet filter chain. The servlet container invokes `DelegatingFilterProxy`, which delegates to a Spring bean named `springSecurityFilterChain`. That bean is typically `FilterChainProxy`.

`FilterChainProxy` manages one or more `SecurityFilterChain`s. Each chain consists of:

- A `RequestMatcher` deciding which requests belong to that chain.
- A list of security filters to run for those requests.

A typical flow:

1. Client sends an HTTP request to the servlet container.
2. The servlet container invokes `DelegatingFilterProxy`.
3. The proxy forwards the request into `FilterChainProxy`.
4. `FilterChainProxy` finds the first `SecurityFilterChain` whose matcher matches.
5. Filters in the chain run in the order arranged by the framework.
6. An authentication filter may build an `Authentication` and place it in `SecurityContext`.
7. `AuthorizationFilter` evaluates access rules for the request.
8. If allowed, the request continues to `DispatcherServlet` and the controller; otherwise, Spring Security handles the security error.

### Role of Each Component

| Component | Role |
|---|---|
| `DelegatingFilterProxy` | Bridge from the servlet container to a filter bean in the Spring `ApplicationContext` |
| `FilterChainProxy` | Coordinates security filter chains and selects the matching chain |
| `SecurityFilterChain` | Describes the matcher and filters applied to a group of requests |
| `SecurityContextHolder` | Provides the current `SecurityContext` to executing code |
| `Authentication` | Represents an authenticated identity or credentials being processed, along with authorities |
| `AuthorizationFilter` | Evaluates HTTP access permissions according to configured rules |
| `AuthorizationManager` | Makes allow or deny decisions given the provided context |

`FilterChainProxy` also applies infrastructure mechanisms such as the HTTP firewall and clearing `SecurityContext` after the request. Therefore, do not build a parallel custom filter chain and assume it has the same security behavior as a chain managed by Spring Security.

## 2. `SecurityFilterChain`: Selecting the Filter Set for Requests

Modern applications usually declare one or more `SecurityFilterChain` beans. Bean-based configuration keeps policies clear, easy to test, and independent of legacy configuration adapters.

Basic example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**", "/health")
                    .permitAll()
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/reports/**")
                    .hasAnyRole("ANALYST", "ADMIN")
                .requestMatchers(HttpMethod.POST, "/reports/**")
                    .hasRole("ADMIN")
                .requestMatchers("/profile/**")
                    .authenticated()
                .anyRequest()
                    .denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
~~~

This configuration describes permissions by URL and HTTP method. The framework creates the necessary filters to enforce the policy, such as form login handling, `SecurityContext` persistence, and request authorization filters. The example assumes the application has already configured an appropriate user source and password encoder.

### `securityMatcher` and `requestMatchers` Are Different

Two APIs with similar names have different scopes:

- `securityMatcher(...)` determines **which requests belong to this `SecurityFilterChain`**.
- `requestMatchers(...)` inside `authorizeHttpRequests` determines **which authorization rule applies to requests already inside the chain**.

Example:

~~~java
http
    .securityMatcher("/api/**")
    .authorizeHttpRequests(authorize -> authorize
        .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
        .requestMatchers("/api/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated()
    );
~~~

This chain is selected only for requests matching `/api/**`. Once inside the chain, matchers in `authorizeHttpRequests` decide the request's permissions.

If no `SecurityFilterChain` matches a request, `FilterChainProxy` does not apply another security chain as a substitute. Thus, when using multiple chains, include a fallback chain covering remaining requests unless bypassing Spring Security for a specific area was intentionally designed and reviewed.

## 3. Authorization Rules Are Evaluated in Order

Within a chain, `requestMatchers` rules are checked in declaration order. The first rule matching the request is used. Subsequent rules are not evaluated for that request.

Example:

~~~java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers(HttpMethod.POST, "/reports/**")
        .hasRole("ADMIN")
    .requestMatchers("/reports/**")
        .hasAnyRole("ANALYST", "ADMIN")
    .anyRequest().denyAll()
)
~~~

`POST` is checked first and only `ADMIN` can create reports; the broader rule afterward allows `ANALYST` or `ADMIN` to access remaining report requests. If `/reports/**` with broader permissions were placed first, an `ANALYST`'s `POST` request would match that rule and never reach the stricter `POST` rule.

`anyRequest()` should normally go last to express the policy for all unhandled requests. `denyAll()` creates deny-by-default; `authenticated()` creates login-required by default. Which default to pick depends on application design, but the intent should be explicit.

### Common Access Decisions

| Configuration | Meaning |
|---|---|
| `permitAll()` | Allows the request without requiring a logged-in user |
| `denyAll()` | Denies the request |
| `authenticated()` | Requires an authenticated identity |
| `hasRole("ADMIN")` | Requires the `ADMIN` role per role-prefix convention |
| `hasAnyRole("ADMIN", "AUDITOR")` | Requires at least one of the roles |
| `hasAuthority("invoice:read")` | Requires an authority with the exact name |
| `hasAnyAuthority("invoice:read", "invoice:export")` | Requires one of the exact authorities |

`permitAll()` only changes the authorization decision. Requests can still pass through other filters such as security headers, CORS, CSRF, or request-logging filters. It does not mean bypassing all of Spring Security.

## 4. Roles and Authorities: Distinguishing Role Names from Specific Permissions

In Spring Security, the identity being processed is represented by `Authentication`. Upon successful authentication, this object normally contains a principal and a collection of `GrantedAuthority`. Authorization managers inspect those authorities to decide whether to permit an operation.

An **authority** is a named permission, for example:

- `invoice:read`
- `invoice:approve`
- `report:export`
- `ROLE_ADMIN`

A **role** is an authority naming convention describing a broader role, typically representing a group of permissions. In default configuration, `hasRole("ADMIN")` checks for authority `ROLE_ADMIN`. The default prefix is `ROLE_`.

This prefix is a default convention that can be customized in Spring Security configuration. When an application changes the role prefix, ensure that `GrantedAuthority` creation and `hasRole` helpers use the same convention.

| Declaration | Checked Authority |
|---|---|
| `hasRole("ADMIN")` | `ROLE_ADMIN` |
| `hasAnyRole("ADMIN", "AUDITOR")` | `ROLE_ADMIN` or `ROLE_AUDITOR` |
| `hasAuthority("invoice:read")` | `invoice:read` |
| `hasAuthority("ROLE_ADMIN")` | `ROLE_ADMIN` |

When using `hasRole`, pass the role name without the prefix. `hasRole("ROLE_ADMIN")` is usually wrong because the helper prepends the role prefix itself. If you want to check the exact authority string, use `hasAuthority("ROLE_ADMIN")`.

### Assigning Roles and Authorities to Users

With Spring Security's builder:

~~~java
UserDetails analyst = User.withUsername("mai")
    .password(passwordEncoder.encode("example-password"))
    .roles("ANALYST")
    .build();

UserDetails billingUser = User.withUsername("linh")
    .password(passwordEncoder.encode("example-password"))
    .authorities("invoice:read", "invoice:approve")
    .build();
~~~

`roles("ANALYST")` creates authority `ROLE_ANALYST`. `authorities(...)` takes authorities verbatim without adding a prefix. Passwords in the example are purely illustrative; real applications must obtain credentials from a securely managed source and use an appropriate password encoder.

### When to Use Roles vs. Authorities?

- Use roles for user groups or broad responsibilities such as `ADMIN`, `SUPPORT`, `ANALYST`.
- Use authorities for specific operation permissions such as `invoice:read` or `invoice:approve`.
- Multiple authorities can be assigned to a role in the identity management layer.
- Avoid using a single overly broad role to represent every permission in a large application.

One role can encompass multiple authorities. For instance, `ADMIN` may be granted `invoice:read`, `invoice:approve`, and `report:export`. This mapping should be managed centrally in the identity source or policy layer rather than scattering permission assignment logic across controllers.

### Role Hierarchy

If business rules have a role hierarchy, Spring Security supports `RoleHierarchy` to express inclusion relationships. For example, `ADMIN` includes `EDITOR`'s permissions, and `EDITOR` includes `VIEWER`'s permissions. When configured appropriately with the authorization manager in use, a user with a higher role satisfies lower-role checks.

Hierarchies should express only intentional permission relationships. Avoid creating cycles or overly broad inheritance that makes it hard to explain why someone can access a resource.

## 5. Authentication and Authorization Are Two Distinct Steps

**Authentication** answers "who does this request represent?". **Authorization** answers "is that identity allowed to perform this action?".

| Phase | Example | Outcome |
|---|---|---|
| Authentication | Check username/password, bearer token, or session | Produces an authenticated `Authentication` |
| Authority mapping | Load roles and permissions from identity source | `Authentication` carries `GrantedAuthority`s |
| Authorization | Evaluate `hasRole`/`hasAuthority`/`permitAll` | Permits or denies the request |

A user can log in successfully and still be denied access to `/admin`. Conversely, a `permitAll()` URL can allow a request with no logged-in user.

### `SecurityContextHolder`

After successful authentication, the authentication filter places `Authentication` into `SecurityContext`, which is accessed via `SecurityContextHolder`. Business code or method security can read the current identity through this mechanism.

~~~java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

String username = authentication.getName();
Collection<? extends GrantedAuthority> authorities =
    authentication.getAuthorities();
~~~

In standard servlet configurations, Spring Security manages context lifecycle per request and clears the context after handling to prevent identity leakage between requests. When working asynchronously or switching threads, use integrated mechanisms to propagate `SecurityContext` properly; do not store `Authentication` in static variables or custom `ThreadLocal`s manually.

### Common Authentication Filters

Depending on the login mechanism, a chain may contain different filters:

- Form login uses a filter handling credentials submitted from a form.
- HTTP Basic uses a filter reading Basic `Authorization` headers.
- Resource Server uses a filter processing bearer tokens, such as JWTs.
- Session-based authentication relies on `SecurityContext` stored and restored according to session policy.

Not every application has all of these filters. Enabling `formLogin`, `httpBasic`, or `oauth2ResourceServer` affects which filters are configured in the chain.

## 6. Multiple `SecurityFilterChain`s and Chain Selection Order

An application can separate policies for its API and web UI. For example, the API uses bearer tokens while the web UI uses sessions and form login. Multiple `SecurityFilterChain` beans can be declared with an explicit order:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        // Only skip CSRF if the API solely accepts bearer tokens via the Authorization header,
        // and does not rely on cookies/sessions automatically sent by browsers.
        .csrf(csrf -> csrf.ignoringRequestMatchers("/api/**"))
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
        )
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(HttpMethod.GET, "/api/public/**").permitAll()
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(resourceServer ->
            resourceServer.jwt(Customizer.withDefaults())
        )
        .build();
}

@Bean
@Order(2)
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/assets/**", "/login").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .build();
}
~~~

In the example:

- The API chain has higher priority and matches only `/api/**`.
- The web chain acts as the fallback chain for remaining requests.
- The API uses resource server support to validate bearer tokens; verifying signatures, issuer, audience, and authority mapping must be configured to match the token issuer.
- The web UI uses form login and default session handling.

These are two different authentication models. Do not assume that merely setting `SessionCreationPolicy.STATELESS` makes the application validate JWTs; configure a resource server or proper token validator.

In the example, CSRF is ignored for `/api/**` under the assumption that the API only receives bearer tokens via the `Authorization` header and does not use cookies/sessions as credentials. If an API uses cookies or sessions, keep CSRF protection and design how clients send CSRF tokens. Do not copy a CSRF-ignoring configuration if its credential assumptions do not hold for your system.

### Only One Chain Is Selected for a Request

`FilterChainProxy` iterates chains in order and picks the first matching chain. It does not run every chain whose matcher matches the request sequentially. Therefore:

1. Place narrow/specialized chains before broad chains.
2. Set `@Order` explicitly when multiple chains exist.
3. Include a fallback chain if all remaining requests also need protection.
4. Verify that real requests match the expected chain, especially when the application has a context path, servlet path, or reverse proxy.

If the first chain uses an overly broad matcher, specialized chains behind it will never be selected for requests already captured by the first chain.

### Example Error from an Overly Broad Matcher

Suppose the first chain has `securityMatcher("/**")` and the second chain has `securityMatcher("/api/**")`. The first chain catches every request first; the API chain is never selected. The fix is to narrow the first chain's matcher or reorder them and design a sensible fallback.

## 7. How Does the Filter Chain Execute Authorization?

Spring Security orders filters at framework-defined positions. Applications should not infer filter order solely from the order of DSL method calls in configuration.

Common filters and responsibilities:

| Filter or Filter Group | Responsibility |
|---|---|
| Security context filter | Loads or initializes `SecurityContext` for the request |
| Header writer filter | Adds HTTP security headers |
| CORS filter/processing | Handles cross-origin policy when configured |
| CSRF filter | Validates CSRF tokens for protected requests |
| Authentication filters | Handles form, Basic, bearer token, or other authentication mechanisms |
| Anonymous authentication filter | Supplies an anonymous `Authentication` when no identity is present |
| Exception translation filter | Translates security exceptions into appropriate responses |
| Authorization filter | Evaluates HTTP access permissions |

This is a conceptual list; actual filters and exact order vary by version, features, and configuration. An application with form login enabled will have different filters from one using only a resource server.

### `AuthorizationFilter` and `AuthorizationManager`

In modern HTTP configuration, `AuthorizationFilter` invokes an `AuthorizationManager` to decide access permissions. With the `authorizeHttpRequests` DSL, Spring constructs managers from matchers and rules like `permitAll`, `hasRole`, `hasAuthority`, or `authenticated`.

Conceptually, the process proceeds as follows:

1. Matchers determine the first rule applying to the request.
2. The manager receives the request info and current `Authentication`.
3. The manager returns a grant or deny decision.
4. If denied, a security exception is propagated up to the handling filter.

Running authorization in the filter chain means controllers do not have to manually check roles at the top of every method. Still, resource-specific rules such as "only the invoice owner may view that invoice" may require additional checks in services or method security.

### `AuthenticationEntryPoint` and `AccessDeniedHandler`

These two components handle two distinct situations:

- **`AuthenticationEntryPoint`:** used when a request requires authentication but lacks a valid identity; e.g., redirecting to a login page or returning HTTP 401 as configured.
- **`AccessDeniedHandler`:** handles cases where an identity exists but lacks sufficient permissions; typically returns HTTP 403.

REST applications commonly customize error responses into consistent JSON. Avoid including internal details, stack traces, or sensitive information in responses.

### Filter Order and Exception Translation

In standard servlet configurations, `ExceptionTranslationFilter` sits before `AuthorizationFilter` so it can catch security exceptions thrown downstream and convert them into entry point or access denied responses. Because filters can be added, removed, or ordered based on features, inspect the actual configuration when debugging instead of memorizing one fixed list for every application.

## 8. Placing Custom Filters at the Right Position

Some applications need custom filters, such as recording correlation IDs, checking an internal header, or integrating a specialized authentication mechanism. Spring Security provides methods like `addFilterBefore`, `addFilterAfter`, and `addFilterAt` to position a filter in the security chain relative to a known filter.

Example of a filter that only records a header:

~~~java
public class ClientContextFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain)
            throws ServletException, IOException {

        String clientId = request.getHeader("X-Client-Id");
        if (clientId != null && !clientId.isBlank()) {
            request.setAttribute("clientId", clientId);
        }

        filterChain.doFilter(request, response);
    }
}
~~~

Registering it in the chain:

~~~java
http.addFilterBefore(
    new ClientContextFilter(),
    AuthorizationFilter.class
);
~~~

This example illustrates relative placement; a real filter needs proper imports, dependencies, and error handling. If the filter performs authentication, place it properly before/after relevant authentication filters, and populate `Authentication` and `SecurityContext` per Spring Security's contract. Do not write a custom authentication filter merely to read a header if a resource server or built-in authentication mechanism already meets the requirement.

### Avoiding Double Registration of the Same Filter

A filter can accidentally be registered both as a servlet container filter and as a filter inside `SecurityFilterChain`. When that happens, it can execute twice per request, producing duplicate logs, repeated response modifications, or inconsistent authentication.

If a filter is a Spring bean that the servlet container auto-registers, control registration using an appropriate configuration, such as `FilterRegistrationBean` with `enabled=false` when the filter should run only inside the security chain. Exact details depend on how the application declares beans.

### When Not to Write a Custom Filter?

- When `authorizeHttpRequests` can already express the URL/role rules.
- When Spring Security already provides an authentication filter for the mechanism in use.
- When the logic belongs only to a specific business operation; in that case a service or method security is usually easier to control.
- When a filter would need to query substantial business data to decide permissions; consider an `AuthorizationManager` or service policy to keep boundaries clear.

Filters run on many requests and usually execute before controllers. Putting heavy business logic or side effects in filters makes request flow unpredictable and hard to test.

## 9. Protecting Methods with Method Security

URL rules protect HTTP entry points. However, a service can be invoked from many places: controllers, schedulers, message listeners, or other services. If only URLs are protected, internal calls bypassing those endpoints may not undergo the same policy checks.

Spring Security provides method security to declare access conditions directly on methods:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class InvoiceService {

    @PreAuthorize("hasAuthority('invoice:approve')")
    public void approveInvoice(Long invoiceId) {
        // Execute business workflow once permitted.
    }

    @PreAuthorize("hasRole('ADMIN')")
    public void reversePayment(Long paymentId) {
        // Sensitive operation restricted to ADMIN.
    }
}
~~~

Enable method security via configuration:

~~~java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

`@PreAuthorize` uses an expression to decide before the method executes. It can inspect roles, authorities, parameters, or policy beans registered in the context. Example:

~~~java
@PreAuthorize("#ownerId == authentication.name or hasRole('ADMIN')")
public AccountDetails viewAccount(String ownerId) {
    // ...
}
~~~

This expression illustrates an owner-or-ADMIN rule. In real systems, match identity and owner ID types consistently; for complex policies, move logic into a dedicated authorization bean for easier testing.

For Spring to read parameter names such as `ownerId`, compile the application with parameter-name metadata (e.g., `-parameters`) or use supported parameter references like `#p0`. If parameter names are not retained, expressions may fail to resolve as expected.

### URL Security and Method Security Complement Each Other

| Protection Layer | Appropriate Question |
|---|---|
| HTTP request authorization | Which roles may call this endpoint? |
| Method security | Who may invoke this service operation? |
| Domain/service policy | Does the caller have permission on this specific resource and its current state? |
| Database constraint | Does the final data preserve durable invariants? |

An endpoint `/invoices/{id}` might only require an authenticated user at the URL layer. The service method then checks whether the user is allowed to view that specific invoice. This split avoids encoding every resource-level rule into URL matchers.

### `@PostAuthorize` and Limitations of Post-Checks

`@PostAuthorize` evaluates an expression after the method returns. It can be useful when the decision depends on the returned object, such as checking the owner ID of a fetched object. However, the method has already run before the check; do not use it to guard side effects like money transfers, updates, or deletions.

### Self-Invocation and Proxies

Method security relies on interceptors/proxies in standard Spring configurations. If a method inside a bean directly calls another method on the same instance (`this.otherMethod()`), the internal call may bypass the proxy and the security annotation on the target method will not trigger.

To avoid this gap:

- Invoke protected methods through an appropriate Spring bean/proxy.
- Extract operations with separate policies into another service when sensible.
- Do not assume an annotation takes effect simply because it appears on a method.
- Write integration tests calling through the real execution path.

## 10. CSRF, CORS, and Sessions: Filters Related to Access Policy

Authorization is not the only filter in the chain. A request permitted by `permitAll()` can still be rejected by the CSRF filter or other checks. Understand each mechanism independently.

### CSRF

Cross-Site Request Forgery exploits browsers automatically sending credentials, such as session cookies, when a user visits a malicious page. Spring Security enables CSRF protection for standard web configurations and validates tokens on protected requests.

Points to remember:

- `permitAll()` does not disable CSRF.
- Form `POST`s using session cookies still require a CSRF token as configured.
- An API using bearer tokens explicitly attached by the client in the `Authorization` header has a different risk model from automatically sent cookies.
- Do not disable CSRF merely because an endpoint is called REST or uses JSON.

If the application authenticates via cookies/sessions, retain CSRF protection and deliver tokens to clients in a supported way. If designing a stateless API using bearer tokens, evaluate whether browsers automatically send any credentials before altering CSRF policy.

### CORS

Cross-Origin Resource Sharing determines which browser origins are allowed to call resources from another origin, with which methods and headers. CORS is neither an authentication nor an authorization mechanism. An origin permitted by CORS must still pass Spring Security authorization.

CORS must be handled before authentication/authorization steps that could reject requests, because preflight `OPTIONS` requests normally do not carry cookies or credentials from the actual request. Enabling Spring Security's CORS integration orders CORS handling appropriately in the chain.

Example CORS configuration for an API:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration configuration = new CorsConfiguration();
    configuration.setAllowedOrigins(List.of("https://app.example.com"));
    configuration.setAllowedMethods(
        List.of("GET", "POST", "PUT", "DELETE")
    );
    configuration.setAllowedHeaders(
        List.of("Authorization", "Content-Type")
    );

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", configuration);
    return source;
}
~~~

Enable CORS integration in the chain:

~~~java
http.cors(Customizer.withDefaults());
~~~

Allow only the origins, methods, and headers genuinely needed. When using credentials/cookies, configure `allowCredentials` and an explicit origin list properly; credentialed CORS cannot be arbitrarily combined with a wildcard origin.

Preflight `OPTIONS` must be handled properly by CORS configuration. Do not open all `OPTIONS` requests with `permitAll()` as a substitute for configuring CORS.

### Sessions and Stateless Mode

For session-based web applications, Spring Security can persist `SecurityContext` across requests according to session policy. For bearer-token APIs, many systems choose `SessionCreationPolicy.STATELESS` so they do not rely on HTTP sessions for `SecurityContext`.

Stateless mode does not create authentication on its own. The application still needs filters or a resource server to validate tokens, check validity, and map authorities. CSRF must also be evaluated based on how credentials are sent, not merely on the session policy name.

## 11. Testing Rules and the Filter Chain

A security configuration must be tested like a contract. Do not only verify that valid users are granted access; test unauthorized users, anonymous requests, different HTTP methods, and requests not matching specialized matchers.

Spring Security Test provides support for `MockMvc`, `@WithMockUser`, `user()`, `jwt()`, and `csrf()`. Example:

~~~java
@Test
void adminCanOpenAdminPage() throws Exception {
    mockMvc.perform(get("/admin")
            .with(user("mai").roles("ADMIN")))
        .andExpect(status().isOk());
}

@Test
void analystCannotOpenAdminPage() throws Exception {
    mockMvc.perform(get("/admin")
            .with(user("mai").roles("ANALYST")))
        .andExpect(status().isForbidden());
}

@Test
void analystCanReadReportsButCannotCreateThem() throws Exception {
    mockMvc.perform(get("/reports")
            .with(user("mai").roles("ANALYST")))
        .andExpect(status().isOk());

    mockMvc.perform(post("/reports")
            .with(user("mai").roles("ANALYST"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void adminCanCreateReportsWithCsrfToken() throws Exception {
    mockMvc.perform(post("/reports")
            .with(user("mai").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isOk());
}
~~~

This is an illustrative example; include static imports and `MockMvc` setup matching your application. `roles("ADMIN")` automatically creates authority `ROLE_ADMIN`, whereas `authorities("invoice:approve")` attaches the authority verbatim.

### Recommended Test Matrix

| Request | Identity | Expected Outcome |
|---|---|---|
| `GET /assets/app.css` | Anonymous | Allowed |
| `GET /profile` | Anonymous | Authentication required |
| `GET /reports` | `ANALYST` | Allowed |
| `POST /reports` | `ANALYST` | Denied |
| `POST /reports` | `ADMIN` | Allowed if CSRF is valid |
| `GET /admin` | `ANALYST` | Denied |
| `GET /admin` | `ADMIN` | Allowed |
| Request without specific rule | Any | Follows configured `anyRequest` |

If the application enables CSRF, `MockMvc` tests for `POST`/`PUT`/`PATCH`/`DELETE` usually need `.with(csrf())` to simulate a valid token. A test without a CSRF token may receive 403 before authorization rules are evaluated; when reading results, check which filter rejected the request.

### Testing Multiple `SecurityFilterChain`s

With multiple chains, verify:

- `/api/**` requests enter the API chain.
- Web requests enter the fallback web chain.
- Narrow chains are selected before broad chains.
- Requests matching no chain do not accidentally pass through an unprotected area.
- Each chain's authentication setup matches its credential mechanism.

Mock users help test authorization, but do not fully test real token validation. For resource servers, include integration tests for valid JWTs, invalid signatures, invalid issuer/audience, expired tokens, and claim-to-authority mapping.

### Testing Method Security

Invoke service beans through the Spring context to verify that method interceptors genuinely run:

- Users with `invoice:approve` can call `approve`.
- Users with only `invoice:read` are denied.
- Anonymous callers are denied.
- Internal/self-invocation calls behave properly according to the actual architecture.

Unit tests calling an object constructed manually with `new` do not go through Spring proxies and therefore do not prove method security is active.

## 12. Observability and Debugging

When a request receives an unexpected 401 or 403, determine which chain the request entered and which filter made the decision.

Verbose logging can be enabled temporarily:

~~~yaml
logging:
  level:
    org.springframework.security: DEBUG
~~~

In development environments, logs show the selected chain, executed filters, and authorization decisions. Enable `TRACE` only when truly needed; avoid leaving sensitive logs enabled in production and never log tokens, passwords, or personal data.

A practical inspection workflow:

1. Confirm the request's URL, HTTP method, context path, and servlet path.
2. Confirm which chain `FilterChainProxy` selected.
3. Check which rule in `authorizeHttpRequests` matched first.
4. Check whether the current `Authentication` is anonymous.
5. Inspect the `GrantedAuthority` list and role prefix.
6. Determine whether 401/403 came from authentication, authorization, or CSRF.
7. If the URL was permitted but the service denied it, check method security and domain policy.

### Distinguishing 401 and 403

- **401 Unauthorized:** the request requires authentication, yet lacks a valid identity or credentials were rejected. With HTTP authentication, responses normally include an appropriate challenge mechanism.
- **403 Forbidden:** an identity is authenticated but lacks sufficient permissions, or another filter such as CSRF rejected the request.

HTTP status names sometimes cause confusion: 401 is about missing/failed authentication; 403 is about permission or policy denial. However, 403 does not always prove `AuthorizationFilter` rejected the request; inspect logs and the filter path.

### Questions When a Rule Does Not Run

- Is there an overly broad matcher on an earlier chain?
- Does `securityMatcher` match the path the application actually receives?
- Does a broader `requestMatchers` rule precede the specific rule?
- Does the rule check the right HTTP method?
- Is the granted authority `ROLE_ADMIN` or just `ADMIN`?
- Has the application enabled method security?
- Was the request rejected by the CSRF filter before reaching authorization?

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `securityMatcher` and `requestMatchers` are the same | One selects the chain; the other selects authorization rules inside the chain |
| Every matching `SecurityFilterChain` runs | `FilterChainProxy` selects the first matching chain |
| If no chain matches, the next chain automatically acts as a fallback | There is no automatic fallback; declare a fallback chain explicitly if needed |
| Later rules override earlier rules | The first matching rule is used |
| `hasRole("ADMIN")` checks authority `ADMIN` | By default it checks `ROLE_ADMIN` |
| `hasAuthority("ADMIN")` equals `hasRole("ADMIN")` | Authority is an exact match; role helpers prepend a prefix |
| Successful authentication means access to every URL | Authentication verifies identity; authorization decides access permissions |
| `permitAll()` skips all security filters | It only permits at the authorization step; CSRF and other filters still run |
| REST APIs can always disable CSRF | You must evaluate whether browsers automatically send credentials |
| CORS is an authorization mechanism | CORS is a browser cross-origin policy; authorization must still run |
| Stateless automatically validates JWTs | A resource server or real token verification mechanism is required |
| URL security protects every service call | Internal calls need method security or appropriate domain policies |
| Method security annotations always run when called | Self-invocation can bypass proxies/interceptors |
| 403 always means missing role | CSRF or other filters can also return 403 |

## 14. Organizing Security Policies for Maintainability

A well-structured configuration should let readers immediately tell:

- Which kinds of requests belong to each chain.
- Each chain's authentication mechanism.
- Which routes are public.
- Which roles/authorities are allowed for each group of operations.
- The default rule for undescribed requests.
- Which methods or services have additional permission checks.

Some design principles:

1. **Deny by default when appropriate:** use `anyRequest().denyAll()` if the application can enumerate all endpoints; if `authenticated()` is needed, still describe public and privileged areas clearly.
2. **Specific rules first:** avoid broad rules shadowing narrow rules.
3. **Specialized chains before general chains:** avoid `/**` matchers capturing everything too early.
4. **Use capability-based authorities:** permissions like `invoice:read` scale better than a single `ADMIN` role.
5. **Keep policy in inspectable places:** avoid scattering manual role checks across controllers.
6. **Protect resources in service/domain layers:** when permissions depend on owner, tenant, or record state.
7. **Test denied cases too:** positive-only tests miss overly broad rules.
8. **Separate configs by trust boundary:** APIs, browser UIs, actuator, and internal resources may need different chains/policies.

### URL Rules vs. Resource-Level Permissions

URL matchers work well for coarse decisions like "all `/admin/**` requests require `ADMIN`". They are insufficient for conditions such as:

- Users may only view invoices belonging to their tenant.
- Only the document creator can edit while the document is in `DRAFT` status.
- Regional managers may only approve orders belonging to their assigned region.

These rules need resource data and business state. Method security with policy beans or checks inside application/domain services can be used. Either way, write operations still need invariant protection inside transactions to prevent race conditions.

## 15. Declarative Security in the Declarative Programming Landscape

Spring Security is an example of declarative programming in application frameworks. Developers describe relationships between requests, identities, and permissions; the framework selects matchers, filters, and authorization managers to execute them.

| Model | Declarative Content | Engine/Execution Component |
|---|---|---|
| Spring Security URL rules | Path, HTTP method, roles/authorities, and access decisions | `FilterChainProxy`, `SecurityFilterChain`, `AuthorizationFilter` |
| Method Security | Method access conditions | Spring AOP/interceptors and authorization managers |
| SQL access/data constraints | Data conditions and permissions in the database | Database engine |
| Logic/rule engines | Facts, relations, and inference rules | Rule engine |
| Imperative security checks | Explicit conditional statements and branches | Application-controlled code |

Declarative policies centralize rules and make them easy to review, but do not eliminate the responsibility to understand runtime execution. You must know which chain is selected, which filter authenticates, which manager decides, and where authority data originates. A syntactically valid rule sitting inside a chain that is never selected does not protect requests as intended.

## 16. Self-Check Questions

An invoice management application has these requirements:

- `/login` and `/assets/**` are public.
- Logged-in users can view their profile page.
- `ANALYST` can read reports, but cannot create reports.
- `ADMIN` can administer users.
- The `/api/**` API uses bearer JWTs; the web UI uses sessions.
- Users may only view invoices belonging to their own tenant.

Design:

- The `SecurityFilterChain`s and their order.
- The difference between `securityMatcher` and `requestMatchers`.
- The `hasRole`, `hasAuthority`, `authenticated`, `permitAll`, and `denyAll` rules.
- How JWT claims are mapped to `GrantedAuthority`.
- How invoice viewing per tenant is protected in service or method security.
- How CSRF is retained for web sessions and CORS is configured for the API.
- A test suite covering anonymous, `ANALYST`, `ADMIN`, wrong HTTP methods, invalid JWTs, and cross-tenant user access.

Then explain:

- Why does `hasRole("ADMIN")` differ from `hasAuthority("ADMIN")`?
- If the first chain uses matcher `/**`, will a subsequent API chain be selected?
- Why can `permitAll()` still result in 403?
- Why should CSRF not be disabled simply because an API accepts JSON?
- When should URL authorization be used, and when are method security or domain policies needed?
- If a custom filter runs twice, which registration places should be inspected?

Once you understand authorization rules and request flow through the filter chain, Spring Security configuration reads like a testable declarative policy. The filter chain routes requests through authentication and security steps; authorization managers evaluate permissions; controllers and services run only when the respective protection layers permit them.
