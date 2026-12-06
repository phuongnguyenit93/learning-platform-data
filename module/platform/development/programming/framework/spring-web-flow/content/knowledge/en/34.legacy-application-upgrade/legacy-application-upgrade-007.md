# Verifying Authorization APIs When Upgrading Spring Security

When upgrading a legacy Spring MVC and Spring Web Flow application, authorization configuration is frequently overlooked. The application may still start up after bumping dependencies, yet URLs previously restricted to administrators become accessible to regular users, certain requests are wrongly rejected, or service-protecting annotations stop firing as expected.

Spring Security has gradually moved away from inheritance-based configuration using `WebSecurityConfigurerAdapter`, `authorizeRequests`, and matchers like `antMatchers` toward `SecurityFilterChain` beans, the `authorizeHttpRequests` DSL, and the `AuthorizationManager` model. Method-level authorization also has a new configuration via `@EnableMethodSecurity`.

This lesson belongs to the **Legacy Application Upgrade** chapter of the **SPRING_WEB_FLOW** module. Its goal is to verify authorization APIs after upgrading—especially at the boundary between HTTP requests, `FlowExecutor`, Web Flow states/events, and business services. A request entering a flow may share a single URL across many events; therefore, you must verify both URL rules and resource-level access checks inside services.

After this lesson, you will be able to:

1. Identify legacy authorization APIs and their replacements.
2. Migrate configuration from `WebSecurityConfigurerAdapter` to `SecurityFilterChain` beans.
3. Migrate `authorizeRequests` and old matchers to `authorizeHttpRequests`, `requestMatchers`, and `securityMatcher` in their proper roles.
4. Understand matcher ordering, the difference between roles and authorities, and the impact of dispatcher types.
5. Migrate method security to `@EnableMethodSecurity` and verify annotations still execute.
6. Use `AuthorizationManager` for custom authorization policies.
7. Protect Spring Web Flow endpoints and verify business permissions at the service layer.
8. Write integration tests proving authorized users succeed and unauthorized users are denied.

## 1. Distinguish Authentication From Authorization

These two concepts are related, yet answer two different questions:

- **Authentication:** who does the request belong to? For example, the user is signed in as principal `alice`.
- **Authorization:** what is that user permitted to do on which resource? For example, whether `alice` is allowed to view order `ORD-100`.

A request can authenticate successfully and still lack permission to perform an action. For instance, a user holding `ROLE_USER` is signed in, yet lacks permission to access an admin screen or an order belonging to another account.

| Scenario | Typical Result |
| --- | --- |
| Unauthenticated, endpoint requires authentication | Redirected to login page or returns 401 depending on entry point |
| Authenticated but missing required authority | 403 Forbidden |
| Authenticated with sufficient authority | Request is allowed to proceed |
| Has general role but does not own the specific resource | Must still be rejected by resource-level access checks |

Do not treat updating configuration APIs as proof that authorization policies remain intact. After upgrading, re-verify **who may call the URL**, **who may call the service**, and **whether permissions are checked against the right resource**.

## 2. Common Authorization APIs in Legacy Applications

A legacy configuration may look like this:

```java
@EnableWebSecurity
public class LegacySecurityConfig extends WebSecurityConfigurerAdapter {

    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http
            .authorizeRequests()
                .antMatchers("/assets/**").permitAll()
                .antMatchers("/admin/**").hasRole("ADMIN")
                .antMatchers("/orders/**").hasAnyRole("USER", "ADMIN")
                .anyRequest().authenticated()
            .and()
            .formLogin();
    }
}
```

This configuration combines three parts:

- `WebSecurityConfigurerAdapter` as a base class for overriding configuration.
- `authorizeRequests` opening the legacy request authorization DSL.
- `antMatchers` declaring the paths to which rules apply.

When upgrading, do not swap API names mechanically. Identify which URLs each matcher protects, what the rule order is, and whether the app depends on Spring MVC path matching behavior.

### API Migration Table

| Legacy API | Migration Direction | What to Verify |
| --- | --- | --- |
| `WebSecurityConfigurerAdapter` | `SecurityFilterChain` bean | All legacy filters and policies are wired into the right chain |
| `configure(HttpSecurity)` | Configure directly inside the bean factory method | Login, logout, CSRF, sessions, or exception handling are not omitted |
| `authorizeRequests()` | `authorizeHttpRequests(...)` | Rules apply in the intended order |
| `antMatchers(...)` | `requestMatchers(...)` | Path semantics match the old configuration |
| `mvcMatchers(...)` | `requestMatchers(...)` or explicit `RequestMatcher` | Servlet path, context path, and MVC mapping |
| `regexMatchers(...)` | Regex-appropriate `RequestMatcher` or explicit matcher | Whether legacy regexes match too broadly |
| `@EnableGlobalMethodSecurity` | `@EnableMethodSecurity` | Pre/post, secured, and JSR-250 options are enabled properly |
| Custom `AccessDecisionManager` / voter | Evaluate `AuthorizationManager` | Grant/deny logic and evaluation order are preserved |
| `WebSecurity.ignoring()` | Prefer `permitAll()` when appropriate | Whether requests still pass through the security filter chain |

`WebSecurityConfigurerAdapter` was deprecated in Spring Security 5.7 and removed in Spring Security 6. The `antMatchers` and `mvcMatchers` methods are also absent from Spring Security 6's new DSL. Check your project's target version, as transitional releases in 5.8 still retain legacy APIs to support incremental migration.

## 3. Migrating From WebSecurityConfigurerAdapter to SecurityFilterChain

Instead of extending the adapter, declare a `SecurityFilterChain` bean:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .requestMatchers("/orders/**")
                    .hasAnyRole("USER", "ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
```

The new style makes explicit that each bean builds one filter chain. If the application has only one chain, rules can live in a single bean as shown. If the application has multiple endpoint groups with distinct configs, declare multiple beans with appropriate ordering.

### Other Configurations That Must Be Migrated Together

When removing the adapter, do not carry over only the authorization block and forget everything else. Check what else the legacy app overrode:

- Authentication provider, user details service, or authentication manager.
- Form login, logout, and success/failure handlers.
- CSRF, CORS, and session management.
- Exception handling and access-denied handlers.
- Remember-me, HTTP Basic, or resource server settings.
- Security headers and request cache.
- Whether method security is enabled in another configuration class.

Authentication configuration APIs may vary across versions. Migrate each piece using your target Spring Security version's API, then verify the actual filter chain with integration tests.

## 4. Migrating authorizeRequests to authorizeHttpRequests

New DSL example:

```java
@Bean
SecurityFilterChain applicationSecurity(HttpSecurity http)
        throws Exception {

    http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers("/assets/**").permitAll()
        .requestMatchers("/login", "/about").permitAll()
        .requestMatchers("/admin/**").hasRole("ADMIN")
        .requestMatchers("/reports/**")
            .hasAuthority("REPORT_READ")
        .requestMatchers(HttpMethod.POST, "/orders/**")
            .hasAnyAuthority("ORDER_WRITE", "ROLE_ADMIN")
        .anyRequest().authenticated()
    );

    return http.build();
}
```

`authorizeHttpRequests` uses the authorization manager model for requests. Familiar helpers such as `permitAll`, `authenticated`, `hasRole`, and `hasAuthority` still express most common policies.

### The First Matching Rule Applies

Matcher declaration order matters greatly. For example:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .requestMatchers("/admin/help").permitAll()
    .anyRequest().authenticated()
)
```

With this ordering, `/admin/help` matches `/admin/**` first, so the later `permitAll` rule is never reached. If the help page should be public, place the specific rule first:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/admin/help").permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
)
```

After migrating, review rules from most specific to most general. A catch-all rule like `anyRequest().authenticated()` helps prevent new endpoints from accidentally becoming public, provided it fits the application and other filter chains.

## 5. Distinguishing requestMatchers From securityMatcher

These two APIs look similar in name but operate at two different levels.

- `securityMatcher` selects **which entire filter chain** handles the request.
- `requestMatchers` inside `authorizeHttpRequests` selects **authorization rules** for requests that have already entered that chain.

Example where an app exposes FlowExecutor endpoints under `/flow/**` alongside regular web endpoints:

```java
@Bean
@Order(1)
SecurityFilterChain flowSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/flow/**")
        .authorizeHttpRequests(authorize -> authorize
            .anyRequest().authenticated()
        );

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain applicationSecurity(HttpSecurity http)
        throws Exception {
    http
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers("/assets/**").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated()
        );

    return http.build();
}
```

In this example, the first chain matches only `/flow/**`; the second handles everything else. Because the second chain has no `securityMatcher`, it acts as the fallback chain. `@Order` determines which chain is evaluated first.

If no chain matches a request, that request may bypass Spring Security protection. Always verify each chain's matcher and ensure a fallback chain covers protected endpoints.

### Do Not Confuse Page URLs With FlowExecutor URLs

Spring Web Flow has URLs to start flows, URLs to resume executions, and requests emitting events. Depending on configuration, multiple events may post to the same FlowExecutor endpoint. Match the actual URLs sent by browsers—do not guess them from flow definition names or view names.

A flow ID such as `checkout` does not automatically correspond to `/checkout/**`. Check the mappings of `FlowHandlerMapping`, `FlowExecutor`, and `DispatcherServlet` in the application configuration.

## 6. Verify Request Matcher Semantics

When replacing `antMatchers` or `mvcMatchers` with `requestMatchers`, never assume every path is interpreted identically.

`requestMatchers(String...)` selects an appropriate matcher based on the Spring Security/Spring MVC environment and active version. When an app uses a servlet path, multiple `DispatcherServlet`s, a context path, or path variables, verify the actual matcher behavior.

Questions to check:

- Is the pattern evaluated relative to the context path or servlet path?
- Does the app mount a `DispatcherServlet` under a custom prefix?
- Are there endpoints sharing a path with different HTTP methods?
- Do path variables or trailing slashes change matching results?
- Were old regex rules matching unintended URLs?
- Are forward/error dispatches handled according to your desired policy?

If default semantics are unclear, supply an explicit `RequestMatcher` per your target version's API. Avoid writing custom matchers using simple `startsWith` or manual string slicing that can mishandle context paths or encoded paths.

### Test Matchers Instead of Only Reading Config

Write tests for each path group: valid URLs, near-miss invalid URLs, distinct HTTP methods, context/servlet paths, and dispatcher types. Assert both allow and deny outcomes to catch rules that accidentally widen access.

## 7. Roles and Authorities Are Not Identical

`hasRole("ADMIN")` normally prepends the default `ROLE_` prefix, equivalent to checking the authority `ROLE_ADMIN`. By contrast, `hasAuthority("ORDER_READ")` matches the exact authority string passed in.

| Configuration | Authority Checked |
| --- | --- |
| `hasRole("ADMIN")` | `ROLE_ADMIN` via default prefix |
| `hasAuthority("ROLE_ADMIN")` | `ROLE_ADMIN` |
| `hasAuthority("ORDER_READ")` | `ORDER_READ` |
| `hasAnyRole("USER", "ADMIN")` | `ROLE_USER` or `ROLE_ADMIN` |
| `hasAnyAuthority("ORDER_READ", "ORDER_WRITE")` | Exact match on either authority |

A common upgrade mistake is changing `hasRole("ADMIN")` to `hasAuthority("ADMIN")`. These expressions are not equivalent if actual granted authorities carry the `ROLE_` prefix.

Applications can customize the role prefix via `GrantedAuthorityDefaults`. If configured, re-verify every `hasRole` rule and method-security expression. Never guess prefixes purely from role names in a database.

### Business Permissions Should Use Meaningful Authorities

Roles usually represent user groups such as `ADMIN` or `USER`. Authorities can describe specific actions like `ORDER_READ`, `ORDER_WRITE`, and `PAYMENT_APPROVE`. Large applications often combine roles for coarse grouping with authorities for fine-grained policy checks.

## 8. Migrating Method Security to EnableMethodSecurity

Legacy configurations often used:

```java
@Configuration
@EnableGlobalMethodSecurity(prePostEnabled = true)
public class LegacyMethodSecurityConfig {
}
```

New configuration:

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

`@EnableMethodSecurity` enables pre/post annotations by default. If the app uses `@Secured` or JSR-250 annotations like `@RolesAllowed`, enable those options explicitly:

```java
@Configuration
@EnableMethodSecurity(
    securedEnabled = true,
    jsr250Enabled = true
)
public class MethodSecurityConfig {
}
```

Before updating annotations, inventory methods using:

- `@PreAuthorize`
- `@PostAuthorize`
- `@PreFilter`
- `@PostFilter`
- `@Secured`
- `@RolesAllowed`

After upgrading, verify that the method security config is loaded into the application context and beans are invoked through Spring proxies. If annotations are inactive, URL authorization might let requests reach controllers while services quietly lose their expected authorization guard.

## 9. Enforcing Authorization at the Service Boundary

In Spring Web Flow, flow actions regularly call services to load or update data. Never rely solely on hiding buttons or transitions in the UI.

Example service:

```java
@Service
public class OrderService {

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    public Order findForReview(String orderId) {
        return orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));
    }

    @PreAuthorize("@orderAuthorization.canEdit(authentication, #orderId)")
    public void updateDeliveryNote(String orderId, String note) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.updateDeliveryNote(note);
        orderRepository.save(order);
    }
}
```

The `orderAuthorization` bean encapsulates application policy. It should verify the current principal, ownership or tenant, business state, and action permission. An `orderId` taken from flow input or a request must still be treated as untrusted input requiring verification.

### Why Not Protect Only the Flow URL?

`FlowExecutor` can receive many different events on the same URL. URL authorization can confirm a user is signed in or allowed to hit the endpoint group, but it does not necessarily know whether the invoked event is `viewOrder`, `editAddress`, or `confirmPayment`.

Therefore:

- Use HTTP authorization to protect endpoints and URL groups.
- Use method/domain authorization to check permissions on specific resources.
- Never treat hidden UI transitions as a security control.
- Never trust IDs or state kept in flow scope without re-verifying them at the service layer.

### Be Careful With PostAuthorize

`@PostAuthorize` checks after the method has already executed. It can be helpful when inspecting a returned object, but should not replace `@PreAuthorize` on methods with side effects such as placing orders, capturing payments, or deleting records. For state-changing operations, enforce authorization before execution.

## 10. Verify Method Security Actually Applies

Method security relies on Spring AOP proxies. As a result, certain call patterns bypass the proxy:

```java
@Service
public class OrderService {

    public void update(String orderId) {
        updateInternal(orderId); // self-invocation may bypass the proxy
    }

    @PreAuthorize("@orderAuthorization.canEdit(authentication, #orderId)")
    public void updateInternal(String orderId) {
        // Update data
    }
}
```

An internal call like `this.updateInternal(...)` does not go through the Spring proxy, so the method security interceptor will not run. A cleaner design is placing the protected method on a separate service bean and invoking it via dependency injection.

Also verify:

- The bean is genuinely Spring-managed.
- The method is invoked through its proxy.
- `@EnableMethodSecurity` is active in the running context.
- The annotation sits where the proxy/method security infrastructure recognizes it.
- Tests do not directly instantiate the target via `new`.
- Parameter names referenced in SpEL resolve properly; if necessary, compile with parameter-name metadata or use version-supported parameter annotations.

If a unit test calls a plain object outside a Spring context, that test does not prove method security works.

## 11. Migrating AccessDecisionManager and Custom Voters

Some legacy apps enforce custom policies through `AccessDecisionManager`, `AccessDecisionVoter`, or custom voters. The new authorization model encourages using `AuthorizationManager`.

Legacy voters typically inspect the authentication, secured object, and config attributes, returning grant, deny, or abstain. During migration, make sure you understand:

- Which voters are invoked for which URLs or methods?
- Does voter ordering affect the outcome?
- Is vote aggregation affirmative, unanimous, or consensus?
- Do any voters rely on request attributes or domain objects?
- Does deny take precedence over grant?

Do not collapse a complex voter into a simplistic lambda if doing so alters aggregation semantics.

Example request authorization manager:

```java
@Bean
AuthorizationManager<RequestAuthorizationContext> reportAccessManager(
        ReportAuthorizationPolicy policy) {

    return (authentication, context) -> {
        boolean allowed = policy.canRead(
            authentication.get(),
            context.getRequest()
        );
        return new AuthorizationDecision(allowed);
    };
}
```

Using the manager in the DSL:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/reports/**").access(reportAccessManager)
    .anyRequest().authenticated()
)
```

Using the manager inside the filter chain bean:

```java
@Bean
SecurityFilterChain reportSecurity(
        HttpSecurity http,
        AuthorizationManager<RequestAuthorizationContext> reportAccessManager)
        throws Exception {

    http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers("/reports/**").access(reportAccessManager)
        .anyRequest().authenticated()
    );

    return http.build();
}
```

`ReportAuthorizationPolicy` is an application bean responsible for the decision. In production, the policy should look up resources safely, handle not-found cases, and avoid cross-tenant data leaks.

### Do Not Use AuthorizationManager Just to Rename a Voter

Extract decision logic into an independently testable policy or service. `AuthorizationManager` should coordinate the request-level decision; domain services remain responsible for enforcing business permissions when operating on resources.

## 12. permitAll vs. WebSecurity.ignoring

These two settings are not equivalent.

`permitAll` allows requests past authorization, but the request still traverses the Spring Security filter chain so other filters continue operating.

`WebSecurity.ignoring()` bypasses the security filter chain for matching requests. Consequently, filters like security headers or other chain protections do not execute either.

For static assets, `permitAll` is usually clearer and keeps requests inside the chain:

```java
.authorizeHttpRequests(authorize -> authorize
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().authenticated()
)
```

Use `WebSecurityCustomizer`/ignoring only when there is a clear reason and its impact has been evaluated. Never add an ignore matcher for `FlowExecutor` to work around authorization or 403 errors; doing so strips away multiple protective layers.

## 13. Dispatcher Types and Forwarded Requests

Spring MVC applications can use servlet dispatch types such as `REQUEST`, `FORWARD`, `ERROR`, or `ASYNC`. With the new authorization filter, check how dispatcher types are authorized in your app.

For instance, a controller or view may forward to an internal resource. If the forward is evaluated as a fresh request without a matching rule, the app may return 403 even though the initial request was authorized.

If the architecture requires permitting forward/error dispatches, declare them explicitly:

```java
.authorizeHttpRequests(authorize -> authorize
    .dispatcherTypeMatchers(DispatcherType.FORWARD,
                            DispatcherType.ERROR).permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated()
)
```

This is only an example for applications that genuinely need those dispatches permitted. Do not open all dispatcher types mechanically; verify that controllers, view resolvers, error pages, and target paths do not create unintended access paths.

## 14. Verifying Spring Web Flow After Upgrading

With Spring Web Flow, at least two authorization layers must be verified.

**Request layer:** the URLs browsers use to launch flows and submit events must pass through the right `SecurityFilterChain`. Verify matchers cover the actual servlet path and `FlowExecutor` endpoints.

**Business layer:** actions/services invoked by events must confirm the user is authorized for the relevant order, payment, account, or resource. An authenticated user is not automatically authorized for every ID.

Example:

```xml
<view-state id="reviewOrder" view="checkout/review">
    <transition on="confirm" to="placeOrder"/>
</view-state>

<action-state id="placeOrder">
    <evaluate expression="orderService.placeOrder(order.id)"/>
    <transition on="success" to="completed"/>
</action-state>
```

Service method:

```java
@PreAuthorize("@orderAuthorization.canPlace(authentication, #orderId)")
public Order placeOrder(String orderId) {
    // Reload the order and verify state before committing.
}
```

Even if the flow loaded the order in a previous step, the service must re-verify permissions and state at write time. Permissions can change between requests, and a flow execution can outlive a single HTTP request.

### An Event Is Not a Permission

Event names such as `confirm`, `cancel`, and `edit` only describe navigation intent. They are not authorities. Never assume "if the user sees the confirm button, they are allowed to confirm." Final enforcement must live in server-side policies and services.

## 15. 401, 403, and AccessDeniedHandler

When testing authorization, distinguish responses based on your configured authentication entry point and access-denied handler.

- Unauthenticated users hitting a protected endpoint may be redirected to login or receive 401.
- Authenticated users lacking an authority typically receive 403.
- Some apps have custom entry points or exception translation that alter status codes or redirects.

Confirm your application's behavior contract rather than writing tests assuming every unauthorized case yields 403.

If the app uses AJAX, 401/403 responses must not be misinterpreted by the client as successful fragments. The client should explicitly handle expired sessions, missing permissions, and business errors.

## 16. Step-by-Step Upgrade and Verification Process

A safe workflow can be broken into small steps:

1. **Lock target versions.** Identify the Spring Framework, Spring Boot, Spring Security, and Spring Web Flow versions in use. Check JDK and `javax`/`jakarta` namespace requirements if upgrading across Boot 3.
2. **List legacy APIs.** Find `WebSecurityConfigurerAdapter`, `authorizeRequests`, `antMatchers`, `mvcMatchers`, `regexMatchers`, `@EnableGlobalMethodSecurity`, `AccessDecisionManager`, and custom voters.
3. **Document current policies.** For each URL and method, record who is allowed, who is denied, which matcher hits, and which filter chain runs.
4. **Migrate HTTP config.** Create `SecurityFilterChain` beans and move rules to `authorizeHttpRequests` and `requestMatchers`.
5. **Verify chain selection.** With multiple chains, confirm `securityMatcher`, `@Order`, and the fallback chain.
6. **Migrate method security.** Switch to `@EnableMethodSecurity`, preserving active annotations and `securedEnabled`/`jsr250Enabled` flags.
7. **Migrate custom authorization.** Review voters and `AccessDecisionManager`; move necessary logic to `AuthorizationManager` or appropriate policies/services.
8. **Verify matchers.** Test URLs, HTTP methods, servlet paths, context paths, and dispatcher types.
9. **Verify Web Flow.** Test `FlowExecutor` URLs, events across parent/child flows, and services called by flow actions.
10. **Run integration tests.** Include anonymous users, standard users, admins, resource owners, and cross-tenant users.
11. **Inspect runtime logs and behavior.** Watch for bean wiring errors, unmatched rules, inactive method security, or wrong access denials.
12. **Compare before/after behavior.** Every allow/deny case from the old config must produce the expected outcome in the new config.

## 17. Integration Tests for URL Authorization

Use `MockMvc` with Spring Security Test so requests traverse the real filter chain. Example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousUserCannotOpenProtectedOrderPage() throws Exception {
        mockMvc.perform(get("/orders/ORD-100"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void normalUserCanOpenAllowedOrderEndpoint() throws Exception {
        mockMvc.perform(get("/orders/ORD-100"))
            .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void normalUserCannotOpenAdminEndpoint() throws Exception {
        mockMvc.perform(get("/admin/users"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "root", roles = "ADMIN")
    void adminCanOpenAdminEndpoint() throws Exception {
        mockMvc.perform(get("/admin/users"))
            .andExpect(status().isOk());
    }
}
```

The statuses above assume form login and a controller/view returning 200 for valid endpoints. For REST APIs or custom entry points, adjust assertions to match configured behavior.

### Also Verify HTTP Methods

If a rule allows reading via GET but restricts updates via POST, test both:

```java
@Test
@WithMockUser(roles = "USER")
void userCannotPostToAdminEndpoint() throws Exception {
    mockMvc.perform(post("/admin/users"))
        .andExpect(status().isForbidden());
}
```

If POST endpoints are CSRF-protected, include a valid token in tests to distinguish CSRF failures from authorization failures:

```java
mockMvc.perform(post("/admin/users")
        .with(csrf()))
    .andExpect(status().isForbidden());
```

Without a token, the CSRF filter may reject the request before authorization rules are ever checked.

## 18. Integration Tests for Method Security and Flow Services

Test method security through Spring-managed beans:

```java
@SpringBootTest
class OrderServiceSecurityTest {

    @Autowired
    OrderService orderService;

    @Test
    @WithMockUser(username = "alice", authorities = "ORDER_READ")
    void userWithReadAuthorityCanRead() {
        assertThatCode(() -> orderService.findForReview("ORD-100"))
            .doesNotThrowAnyException();
    }

    @Test
    @WithMockUser(username = "alice", authorities = "ORDER_READ")
    void readOnlyUserCannotEdit() {
        assertThatThrownBy(() ->
            orderService.updateDeliveryNote("ORD-100", "Deliver in the morning")
        ).isInstanceOf(AccessDeniedException.class);
    }
}
```

This example assumes policy allows `alice` to read `ORD-100` and denies edits. In real tests, set up explicit test data and policies rather than mocking the policy to always return `true`.

For Web Flow, integration tests should launch a flow, submit events to the right execution URL, and confirm service authorization triggers. Important cases:

- User has read permission but not edit permission.
- User in tenant A tries to access an order in tenant B.
- User has read permission but not payment confirmation permission.
- Flow was opened earlier, then the user's permission is revoked before the next event.
- Event is submitted directly without clicking a UI button.
- Child subflow invokes a service with a resource ID not owned by the current user.

When denied, confirm the flow does not reach a successful end-state and the service performs no side effects.

## 19. Post-Upgrade Verification Matrix

| ID | Scenario | Outcome to Confirm |
| --- | --- | --- |
| T1 | Anonymous accesses auth-required URL | Login redirect or 401 per config |
| T2 | Normal user accesses admin URL | 403 |
| T3 | Admin accesses admin URL | Allowed |
| T4 | Public URL configured with `permitAll` | Allowed while still passing through filter chain |
| T5 | Specific matcher precedes general matcher | Specific rule applies |
| T6 | General matcher precedes specific matcher | Test catches shadowed later rule |
| T7 | GET and POST on the same path | Method-specific policy enforced |
| T8 | Request through servlet path/context path | Matcher matches accurately |
| T9 | Forward/error dispatched requests | Behavior matches dispatcher policy |
| T10 | `FlowExecutor` URL | Covered by the expected filter chain |
| T11 | Directly submitted `confirm` flow event | Service still enforces permission checks |
| T12 | User can read order but cannot edit | Method security denies update |
| T13 | User accesses another tenant's order | Policy/service denies access |
| T14 | `@PreAuthorize` on a Spring bean | Interceptor fires |
| T15 | Self-invocation calls annotated method | Test detects proxy bypass if present |
| T16 | `@Secured` or `@RolesAllowed` | Works only when the matching option is enabled |
| T17 | `ROLE_ADMIN` authority with `hasRole` | Prefix handled properly |
| T18 | `ORDER_READ` authority with `hasAuthority` | Exact match enforced |
| T19 | Custom `AuthorizationManager` | Grants/denies per policy |
| T20 | User loses permission mid-flow | Subsequent event is rejected |
| T21 | POST missing CSRF token | Rejected specifically by CSRF filter |
| T22 | POST with CSRF token but missing authority | Rejected by authorization |
| T23 | Multiple `SecurityFilterChain` beans | Requests enter the right chain by matcher and order |
| T24 | Endpoint matches no chain | Test detects protection gap |

## 20. Common Upgrade Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Fails to compile after upgrading to Security 6 | Remaining `WebSecurityConfigurerAdapter`, `antMatchers`, or `mvcMatchers` | Migrate to beans and new DSL |
| Endpoint unexpectedly public | Broad rule placed before specific rule, or no chain matches | Check matcher order and `securityMatcher` |
| User with right role still gets 403 | Confused `hasRole` and `hasAuthority`, or wrong prefix | Inspect actual `GrantedAuthority` values |
| Service stops denying access | Method security not enabled or bean bypasses proxy | Check `@EnableMethodSecurity`, Spring bean, and call path |
| `@Secured` has no effect | `securedEnabled` not enabled | Enable the corresponding option |
| Flow page opens, yet write events run unauthorized | Protected only URL or UI; missing service authorization | Protect methods/domain operations |
| Flow event denied even for authorized user | Matcher misses servlet path or chain order is wrong | Inspect actual request and selected chain |
| Internal forward gets 403 | Dispatcher type lacks a matching rule | Inspect dispatch and configure explicitly if needed |
| Static assets missing security headers | Overly broad `ignoring` used | Consider `permitAll` |
| Custom voter gives different outcomes | Lost grant/deny/abstain semantics during migration | Write contract tests and migrate logic deliberately |
| Test gets 403 instead of expected result | Missing CSRF token or missing authority | Separate CSRF tests from authorization tests |
| Annotation inactive in unit tests | Calling object directly without Spring proxy | Use Spring context and inject the bean |

## 21. Hands-On Exercise: Upgrading Checkout Authorization

Upgrade a checkout application using Spring Web Flow from legacy Spring Security configuration to the new APIs.

The application has these endpoint groups:

- `/assets/**`: public static resources.
- `/admin/**`: administrators only.
- `/orders/**`: authenticated users; specific access depends on order ownership.
- `/flow/**`: `FlowExecutor` receiving events for checkout and payment flows.

Exercise requirements:

1. Replace `WebSecurityConfigurerAdapter` with `SecurityFilterChain` beans.
2. Use `authorizeHttpRequests` and `requestMatchers` for URLs.
3. If splitting a chain for `/flow/**`, declare `securityMatcher`, `@Order`, and a fallback chain.
4. Enable method security with `@EnableMethodSecurity`.
5. Protect `OrderService` with `@PreAuthorize` invoking an ownership/tenant check policy.
6. Protect payment confirmation in the service; do not rely on the `confirm` event or UI buttons.
7. Verify role prefixes and actual user authorities.
8. Write `MockMvc` tests for anonymous, user, admin, and cross-tenant users.
9. Write method-security tests for read, update, and confirm permissions.
10. Send a flow event directly in a test to prove the service still denies unauthorized users.
11. Test CSRF separately so CSRF 403s are not confused with authorization 403s.
12. Document every replaced legacy API, matcher semantics, and post-upgrade allow/deny results.

Expected deliverables include the new security configuration, permission-checking policy/services, a legacy-to-new API mapping table, a test matrix, and an explanation of how `FlowExecutor` and domain services are protected.

## 22. Pre-Completion Upgrade Checklist

- [ ] Identified the exact target Spring Security version and APIs available in that version.
- [ ] Removed remaining dependencies on `WebSecurityConfigurerAdapter` when targeting Spring Security 6.
- [ ] Migrated request rules to `authorizeHttpRequests`.
- [ ] Migrated legacy matchers to `requestMatchers` or tested explicit matchers.
- [ ] Distinguished `securityMatcher` (filter chain selection) from `requestMatchers` (authorization rules).
- [ ] Checked `@Order` and ensured protected requests match a chain.
- [ ] Placed specific rules before general rules.
- [ ] Verified path semantics, HTTP methods, servlet paths, and dispatcher types.
- [ ] Checked `hasRole` and `hasAuthority` against actual granted authorities.
- [ ] Migrated method security to `@EnableMethodSecurity`.
- [ ] Enabled `securedEnabled`/`jsr250Enabled` if required by the app.
- [ ] Verified beans and methods are invoked through Spring proxies.
- [ ] Reviewed custom voters/`AccessDecisionManager` before moving to `AuthorizationManager`.
- [ ] Avoided broad `ignoring` rules to work around authorization errors.
- [ ] Protected both `FlowExecutor` URLs and business services.
- [ ] Treated flow events and UI visibility as non-authoritative.
- [ ] Re-verified permissions on resource IDs and tenants in services.
- [ ] Separated CSRF tests from authorization tests.
- [ ] Added integration tests for allow, deny, anonymous, method security, and multiple filter chains.
- [ ] Compared before/after behavior to guarantee no unintended privilege expansion.

**Conclusion:** upgrading Spring Security authorization APIs must preserve security policies, not merely make code compile. Migrate request configuration to `SecurityFilterChain` and `authorizeHttpRequests`, verify matchers and chain ordering, enable method security with `@EnableMethodSecurity`, and confirm services enforce permissions on real resources. For Spring Web Flow, `FlowExecutor` URLs are only the request-level guard; permission to view, edit, confirm orders, or process payments must be re-verified in services. Integration tests covering both allow and deny paths provide the strongest proof that the upgrade caused no unintended access changes.
