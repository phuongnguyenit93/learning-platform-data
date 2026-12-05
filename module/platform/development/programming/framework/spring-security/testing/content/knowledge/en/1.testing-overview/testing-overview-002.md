# Distinguishing Authentication Testing, Authorization Testing, and Protection Mechanisms

## Learning Objectives

In an application using Spring Security, the same `403 Forbidden` response can result from missing permissions, a missing CSRF token, or another policy. If you only look at the HTTP status code, a test can easily be marked as "passing" even though the mechanism you intended to verify never ran.

After this lesson, you will be able to:

- Distinguish three target categories: **authentication**, **authorization**, and **HTTP protection mechanisms**.
- Choose an appropriate testing approach for Servlet applications with `MockMvc` and Reactive applications with `WebTestClient`.
- Identify when `@WithMockUser`, a principal in `SecurityContext`, `jwt()`, `oauth2Login()`, or `oidcLogin()` only simulates the **result** of authentication.
- Design tests with both allowed and denied cases, and detect bugs caused by confusing `401`, `403`, CSRF, CORS, cookies, and security headers.
- Explain what evidence each test provides and which parts still require real integration testing.

This lesson belongs to the overview section of **SPRING_SECURITY_TESTING**: verifying authentication, authorization, and HTTP protections using `spring-security-test` in both Servlet and Reactive applications, including mock JWT/OAuth2/OIDC identities.

## 1. Three Different Questions in a Single Request

Suppose a sales application has the following operations:

- `GET /api/me`: view details of the currently logged-in account.
- `GET /api/admin/reports`: view administrative reports.
- `POST /api/orders`: create an order.
- `GET /api/orders/{id}`: view a specific order.

For each request, Spring Security may need to answer three questions:

| Testing Category | Question to Answer | Example Requirement |
| --- | --- | --- |
| **Authentication** | "How is the request sender identified, and is the identity proof valid?" | A wrong password or an expired JWT must be rejected. |
| **Authorization** | "Is the authenticated identity allowed to perform this action on this resource?" | `ROLE_USER` cannot view admin reports; an order owner cannot view someone else's order. |
| **HTTP Protection Mechanisms** | "Do the request and response comply with additional protection rules?" | `POST` requires a CSRF token if CSRF is enabled; CORS only allows valid origins; responses include configured security headers. |

A security policy can span all three categories. For example, a `POST /api/orders` request from an authenticated user without a CSRF token may be blocked **before** the application checks order access permissions. Therefore, each test should clearly state what it is verifying.

### 1.1. A Processing Flow with Multiple Checkpoints

~~~mermaid
flowchart TD
    R["HTTP request"] --> F["Security Filter Chain / WebFilter Chain"]
    F --> P{"HTTP protection valid?"}
    P -->|No| PX["Reject or respond per policy"]
    P -->|Yes| A{"Credentials valid?"}
    A -->|No| AX["Authentication entry point / auth error"]
    A -->|Yes| Z{"Authorized for URL and resource?"}
    Z -->|No| ZX["Access denied"]
    Z -->|Yes| H["Controller / Handler"]
    H --> M["Method-level authorization check (if any)"]
    M --> O["Response and security headers"]
~~~

The diagram above illustrates **verification responsibilities**, not a fixed order of every filter. The actual order depends on your Spring Security configuration and application type. For instance, `CsrfFilter` can block a request even when you have attached a mock user to the context.

### 1.2. Reading HTTP Status Codes in Context

| Common Result | Interpretation | Do Not Infer |
| --- | --- | --- |
| `200 OK`, `201 Created`, `204 No Content` | Request was processed successfully per the API contract. | Does not by itself prove the policy blocked unauthorized users. |
| `401 Unauthorized` | Request lacks valid authentication, often accompanied by an authentication challenge. | Does not mean "logged in but lacking permission." |
| `403 Forbidden` | Server refused to fulfill the request; may be due to authorization, CSRF, or another security condition. | Does not by itself prove a role/authority check ran. |
| `302 Found` | May be a redirect to the login page in a form-login application. | Not every unauthenticated request must return `401`. |
| `404 Not Found` | Resource does not exist or the application intentionally hides its existence. | Cannot automatically assume the cause is missing permission. |

Consequently, **the same endpoint** may require multiple tests, and expected status codes must be chosen based on the actual configuration rather than mechanically applying a "401/403" table to every application.

## 2. Authentication Testing: Proving Identity Proof Is Checked

Authentication is the process of turning **credentials or proof** (password, session, bearer token, authorization code, etc.) into a trusted `Authentication`. An authentication test must exercise the path the server uses to accept or reject that proof.

### 2.1. Distinguishing "Sending Real Credentials" from "Pre-Attaching an Authenticated User"

In Spring Security Test, these two operations have different meanings:

~~~java
// Send HTTP Basic credentials; the server must process username/password.
mvc.perform(get("/api/me")
        .with(httpBasic("linh", "test-password")))
    .andExpect(status().isOk());

// Directly attach a mock Authentication to the test context.
mvc.perform(get("/api/me")
        .with(user("linh").roles("USER")))
    .andExpect(status().isOk());
~~~

Provided the test context uses `httpBasic()` and has a matching `linh` account, the first request tests the flow that receives and verifies the password. The second request is useful when you only need an **authenticated input** to test authorization; it does not verify the password.

Similarly, `@WithMockUser` prepares `SecurityContext` for the test. It does not call the login endpoint, fetch tokens from an OAuth2 provider, or verify a JWT signature.

| Utility / Request Approach | Goes through real credential verification? | Best suited for the question |
| --- | --- | --- |
| `@WithMockUser` | No; creates a mock authentication. | Can someone with this role/authority access the resource? |
| `user("linh")` with MockMvc | No; mocks authentication for the request. | Authorization when the principal is `linh`. |
| `httpBasic("linh", "wrong")` | Yes, if the real filter/provider is configured in the context. | Is a wrong password rejected? |
| Form login via POST | Yes, if the test actually runs the login filter. | Do username/password, login success/failure, and session work properly? |
| `jwt()` / `mockJwt()` | No; creates an already-accepted token authentication in tests. | Which authorization decisions do post-auth claims/scopes produce? |
| HTTP `Authorization: Bearer ...` | Potentially yes, if the resource server and decoder actually run. | Is an invalid/expired/malformed token rejected? |
| `oauth2Login()` / `oidcLogin()` | Does not run the full exchange with the identity provider. | How does the application handle an OAuth2/OIDC principal after login? |

### 2.2. Real HTTP Basic Authentication Example with MockMvc

To test both valid and invalid password cases, let us create a test Servlet application with defined users. The configuration below is illustrative and can be placed in a small Spring MVC application.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DemoSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .authenticated()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
            // CSRF remains enabled by the default configuration.
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("linh")
                .password(encoder.encode("test-password"))
                .roles("USER")
                .build(),
            User.withUsername("mai")
                .password(encoder.encode("admin-password"))
                .roles("ADMIN")
                .build()
        );
    }
}
~~~

Demo controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
class DemoController {

    @GetMapping("/api/public/status")
    String status() {
        return "up";
    }

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/admin/reports")
    String adminReports() {
        return "sensitive-report";
    }

    @PostMapping("/api/orders")
    ResponseEntity<String> createOrder() {
        return ResponseEntity.ok("created");
    }
}
~~~

With `@SpringBootTest` and `@AutoConfigureMockMvc`, Spring Boot creates a `MockMvc` integrated with the application's filters. The tests below run in a context containing `DemoSecurityConfig` and `DemoController`.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class AuthenticationMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadOwnProfile() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("linh", "wrong-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void validPasswordCanReadOwnProfile() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("linh", "test-password")))
            .andExpect(status().isOk())
            .andExpect(content().string("linh"));
    }

    @Test
    void publicStatusDoesNotNeedAuthentication() throws Exception {
        mvc.perform(get("/api/public/status"))
            .andExpect(status().isOk())
            .andExpect(content().string("up"));
    }
}
~~~

This pair of valid/invalid password tests provides evidence about the **HTTP Basic authentication branch** in this context. It is not enough to claim that account locking, password management, form login, multi-factor authentication, or OAuth2/OIDC are all correct; those have different execution paths and require separate tests.

### 2.3. JWT/OAuth2/OIDC: Avoid Confusing a "Fake Principal" with a "Verified Token"

A resource server API typically needs to validate tokens across multiple dimensions: format, signature (for JWT), expiration, issuer, audience, and application-defined conditions. After authentication, `Authentication` holds the principal along with `GrantedAuthority` instances used in authorization.

In Servlet apps, `.with(jwt())` or `.with(opaqueToken())` creates an authenticated state for the request. `oauth2Login()` and `oidcLogin()` likewise simulate a user who has completed OAuth2/OIDC login. These utilities are particularly well suited for isolating tests of **permission policies and post-login logic**.

For example, the snippet below describes a JWT principal with scope `orders.read`:

~~~java
mvc.perform(get("/api/orders/123")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
~~~

A `200` expectation is only meaningful when the application actually has the `/api/orders/123` endpoint and its policy permits that authority; the snippet illustrates how to **establish an identity**, not an assertion about an endpoint in the demo configuration above.

To test that **a JWT with an invalid signature or expired timestamp is rejected**, you must send a bearer token through the resource server's actual authentication pipeline and configure a `JwtDecoder`/verification mechanism accordingly. If you replace the decoder with a mock that simply throws errors on cue, the test verifies how the application **handles decoder errors**, while cryptographic signature verification must be tested with a real working key/decoder.

For OIDC, `oidcLogin()` is useful for testing logic that depends on the ID token or user attributes, but it does not automatically cover the authorization code flow, `state`/`nonce` validation, callbacks, or identity provider behavior. If those steps are within the application's scope, add integration or end-to-end tests.

## 3. Authorization Testing: Assuming a Valid Identity and Asking "What Can It Do?"

Authorization starts **after** the identity is known. It can be tested at three complementary levels:

1. **URL and HTTP method permissions**: for example, `GET /api/admin/reports` is restricted to administrators.
2. **Java method permissions**: for example, `@PreAuthorize("hasRole('ADMIN')")` protects a service even when invoked outside a controller.
3. **Object/relationship permissions**: for example, a user can only view orders they own.

### 3.1. Testing Both Allowed and Denied Cases at the HTTP Layer

In the Servlet configuration above, `/api/admin/**` requires `ROLE_ADMIN`. An authorization test should verify both sides:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class AuthorizationMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void regularUserCannotReadAdminReports() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("linh").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAdminReports() throws Exception {
        mvc.perform(get("/api/admin/reports")
                .with(user("mai").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("sensitive-report"));
    }
}
~~~

Here, `user()` intentionally skips password verification to test the exact authorization question: how an authenticated user with that role is treated. Crucially, the test checks that **regular users are denied**; if the `hasRole("ADMIN")` rule were removed, this test must fail.

### 3.2. Role, Authority, and Scope Are Not Synonyms

Spring Security generally represents permissions as `GrantedAuthority` strings:

| Configuration / Mock | Authority Set or Required |
| --- | --- |
| `@WithMockUser(roles = "ADMIN")` | `ROLE_ADMIN` |
| `user("mai").roles("ADMIN")` | `ROLE_ADMIN` |
| `@WithMockUser(authorities = "orders:read")` | `orders:read` |
| `hasRole("ADMIN")` | Normally checks `ROLE_ADMIN` |
| `hasAuthority("SCOPE_orders.read")` | Checks the exact string `SCOPE_orders.read` |
| `jwt().authorities(...)` | Authorities are passed directly; not necessarily mapped automatically from token claims. |

When an API is protected with `hasAuthority("SCOPE_orders.read")`, the two test requests below yield different outcomes:

~~~java
mvc.perform(get("/api/orders/123")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());

mvc.perform(get("/api/orders/123")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read"))))
    .andExpect(status().isForbidden());
~~~

A prerequisite for this example is that the corresponding endpoint and `SecurityFilterChain` are declared. Both requests have a mock JWT principal; the **only** difference is the authority. When using real tokens, you must also test how the converter maps claims such as `scope`, `scp`, or custom claims to authorities.

### 3.3. Method Security and Object-Level Permissions

Consider a service that must check whether the caller owns an order:

~~~java
@Service
class OrderService {

    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize("@orderAccess.canRead(authentication, #orderId)")
    public OrderDetail viewOrder(long orderId) {
        return orders.findDetail(orderId);
    }
}
~~~

This is a sketch: the project needs types `OrderRepository`, `OrderDetail`, and a bean `orderAccess` with a `canRead(...)` method. Enable the appropriate method security, such as `@EnableMethodSecurity` for Servlet applications.

A meaningful test must invoke **the Spring-managed bean** and set up at least two records: `linh`'s order and someone else's order. The test must show that `linh` can view her own order but is denied when calling the same method with an ID she does not own. Instantiating `new OrderService(...)` bypasses the method-security proxy/interceptor and prevents the test from exercising the mechanism properly.

**Key takeaway:** a user with `ROLE_USER` may be allowed by URL rules to call `GET /api/orders/{id}` and still not be allowed to view **every** order. A role/authority is a necessary condition in many designs; checking resource ownership can be an additional requirement.

## 4. Testing HTTP Protection Mechanisms

HTTP protection is not just about asking who is logged in and what roles they hold. It also governs how requests reach the application and how responses are handled by the browser.

### 4.1. CSRF: Valid Users Can Still Be Blocked on State Changes

**Cross-Site Request Forgery** targets scenarios where a browser automatically sends a user's credentials (such as a session cookie) on a request triggered by another site. When Spring Security enables CSRF, state-changing methods typically must carry a valid CSRF token.

Use `MockMvc` to test three scenarios with the same authenticated user:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Test
void authenticatedPostWithoutCsrfIsDenied() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("linh").roles("USER")))
        .andExpect(status().isForbidden());
}

@Test
void authenticatedPostWithInvalidCsrfIsDenied() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("linh").roles("USER"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void authenticatedPostWithValidCsrfIsAllowed() throws Exception {
    mvc.perform(post("/api/orders")
            .with(user("linh").roles("USER"))
            .with(csrf()))
        .andExpect(status().isOk());
}
~~~

This is a **CSRF test**, not a test of "whether the user is allowed to create an order." If you want to test roles/authorities on `POST /api/orders`, supply a valid CSRF token on every request in the authorization test group so CSRF errors do not mask authorization bugs.

CSRF must be evaluated against the actual authentication model. An API that uses only bearer tokens in headers and does not rely on automatic browser-attached credentials may be configured to ignore CSRF after risk analysis. When CSRF is intentionally disabled, tests should verify **the active policy**, rather than keeping a `403` expectation for every POST.

### 4.2. CORS: Policy for Browsers Accessing Cross-Origin Resources

**Cross-Origin Resource Sharing (CORS)** specifies which origins browsers are allowed to read cross-origin responses from. For requests requiring preflight, the browser sends `OPTIONS` with `Origin` and `Access-Control-Request-Method`.

CORS does not replace authentication or authorization: an allowed origin must still send credentials and satisfy endpoint permissions. Likewise, a non-browser client can send arbitrary HTTP requests directly, so CORS is not a barrier against all unauthorized external calls.

Suppose the application configures CORS to allow `https://app.example.test` to access `/api/**` with `POST`. You can test preflight as follows:

~~~java
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@Test
void allowedOriginReceivesCorsApproval() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://app.example.test")
            .header("Access-Control-Request-Method", "POST"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin", "https://app.example.test"));
}
~~~

For disallowed origins, a test can assert the **absence** of the corresponding `Access-Control-Allow-Origin` header; the exact HTTP status depends on the CORS configuration and active filters. If a Servlet app configures `MockMvc` manually, make sure the application's CORS filter and security filter chain are included in the test context. Otherwise, the test is exercising a different configuration.

Notably, preflight requests typically **do not carry session cookies**. When configuring CORS in Spring Security, CORS integration must handle preflight appropriately before authentication requires a session that the request does not have.

### 4.3. Security Headers: Verifying Response Properties

Some protections come from headers instructing browsers to handle content more safely. Common examples:

| Header | Typical Meaning | What to Verify |
| --- | --- | --- |
| `X-Content-Type-Options: nosniff` | Prevents browsers from MIME-sniffing content types. | Header is present on responses within policy scope. |
| `X-Frame-Options` | Controls whether a page may be embedded in a frame in supporting browsers. | Value reflects policy, e.g. `DENY` or `SAMEORIGIN`. |
| `Content-Security-Policy` | Restricts content/script sources according to CSP directives. | Matches the configured policy; do not assume Spring enables CSP by default. |
| `Strict-Transport-Security` | Instructs browsers to prefer HTTPS after receiving a valid header. | Test on HTTPS responses; HSTS is usually not added over HTTP. |
| `Cache-Control` | Controls caching to limit storing sensitive content per policy. | Cache headers reflect the contract for sensitive APIs/pages. |

Example for the default Spring Security Servlet configuration with the corresponding headers added:

~~~java
@Test
void responseContainsConfiguredProtectionHeaders() throws Exception {
    mvc.perform(get("/api/public/status"))
        .andExpect(status().isOk())
        .andExpect(header().string("X-Content-Type-Options", "nosniff"))
        .andExpect(header().string("X-Frame-Options", "DENY"));
}
~~~

If the application customizes headers, update expectations accordingly. For instance, CSP usually needs to be explicitly declared in configuration before a test expects `Content-Security-Policy`.

When testing HSTS with `MockMvc`, create a secure request such as `get(...).secure(true)`. If running behind a reverse proxy, also verify how the application determines the HTTPS scheme based on the real environment's trusted forwarding headers configuration.

### 4.4. Sessions, Cookies, Login, and Logout

For applications with login sessions, a separate set of tests should verify:

- A session is created and stores the security context properly upon successful login.
- Logout invalidates the previous authentication state according to policy.
- Session fixation protection changes the session ID or executes the configured protection strategy on login.
- Cookies have `Secure`, `HttpOnly`, and `SameSite` attributes matching how the system uses HTTPS and cross-site requests.
- Private resources are not accidentally cached or leaked to unauthorized users.

To test the login/logout lifecycle, run a **real form login** flow or real authentication flow in the test context, preserve the session across requests, and assert before/after state. Using `@WithMockUser` alone does not prove sessions are created, persisted, rotated, or invalidated properly.

`SameSite` is also related to CSRF, though it cannot replace CSRF token checks in all cases. Conversely, some systems need `SameSite=None; Secure` cookies for multi-origin login flows; verify against the application's architecture rather than hardcoding one value for every project.

## 5. Servlet vs. Reactive: Same Goal, Different Way of Carrying SecurityContext

In **Servlet** applications, Spring Security integrates into the Servlet filter chain and authentication info is typically accessed via `SecurityContextHolder` for the request's execution context. In **Reactive/WebFlux** applications, authentication info is propagated through the Reactor context via `ReactiveSecurityContextHolder` and the WebFilter chain.

Therefore, the same requirement—"regular users cannot view admin reports"—is written differently.

### 5.1. Servlet: MockMvc and Annotations

~~~java
@Test
@WithMockUser(username = "linh", roles = "USER")
void servletUserIsDenied() throws Exception {
    mvc.perform(get("/api/admin/reports"))
        .andExpect(status().isForbidden());
}
~~~

Import `@WithMockUser` from `org.springframework.security.test.context.support.WithMockUser`. When using `@SpringBootTest` + `@AutoConfigureMockMvc`, tests generally pick up the security configuration from the application context. If building the client manually via `MockMvcBuilders.webAppContextSetup(...)`, integrate `springSecurity()` and the filter chain properly.

### 5.2. Reactive: WebTestClient and mockUser

For a **separate WebFlux application** with a `SecurityWebFilterChain` protecting `/api/admin/**` via `hasRole("ADMIN")`, you can bind `WebTestClient` to the application context:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.*;

@SpringBootTest
class ReactiveSecurityContractTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void userCannotReadAdminReports() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get().uri("/api/admin/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminCanReadAdminReports() {
        client.mutateWith(mockUser("mai").roles("ADMIN"))
            .get().uri("/api/admin/reports")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void postRequiresCsrfToken() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .post().uri("/api/orders")
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(mockUser("linh").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/api/orders")
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

These Reactive code snippets assume the application context has handlers for both paths, allows authenticated users to create orders, and has CSRF enabled. If you use a WebFlux OAuth2 resource server, `mockJwt()` provides a mock JWT principal; sending a real bearer token tests the server's authentication path.

**Important limitation:** `mutateWith(mockUser(...))` and `mockJwt()` are for a `WebTestClient` bound to the test's context/mock server. When the client calls a real server over HTTP, mock state in the test JVM cannot "log in on behalf of" the request on the server; real credentials or tokens must be sent over the network.

### 5.3. Don't Overlook Reactive Method Security Testing

When a Reactive method needs protection with `@PreAuthorize`, use a mechanism like `@EnableReactiveMethodSecurity` and invoke the Spring bean properly. A test for `Mono`/`Flux` needs to **subscribe** through a verification step (such as `StepVerifier`), because Reactive logic typically executes only when subscribed. Creating a `Mono` without executing it can cause the test to miss the security check completely.

## 6. Test Matrix: Matching the Goal to the Test Case

The following table uses the HTTP Basic + default CSRF configuration in the illustrative Servlet application; the last two rows describe additional JWT/OAuth2 policies when the system actually exposes those endpoints.

| Goal | Input | Expected | Evidence to Collect |
| --- | --- | --- | --- |
| Authentication | `GET /api/me` without credentials | `401` | Private endpoint does not expose data. |
| Authentication | HTTP Basic with wrong password | `401` | Provider rejects invalid credentials. |
| Authentication | HTTP Basic with valid password | `200` | Post-auth principal matches the account. |
| Authorization | `ROLE_USER` calls `GET /api/admin/reports` | `403` | User is authenticated but lacks the role. |
| Authorization | `ROLE_ADMIN` calls the same API | `200` | Has proper role and receives expected data. |
| CSRF | Valid user `POST /api/orders` without token | `403` | Blocked due to missing/invalid CSRF token. |
| CSRF | Valid user, valid token | `200` | Same action succeeds when CSRF requirements are met. |
| CORS | Preflight from allowed origin | Per config, includes CORS allow headers | Browser receives the intended policy. |
| CORS | Preflight from disallowed origin | Does not grant CORS access | Does not return header allowing unauthorized origin. |
| Security headers | Call public endpoint | Per security headers config | Response contains required headers. |
| Resource authorization | `linh` views another user's order | `403` or `404` per design | Does not leak content or alter data. |
| JWT authorization | Mock JWT missing `SCOPE_orders.read` | `403` | Authority policy is enforced. |
| JWT authentication | Real expired/bad-signature bearer token | `401` per entry point | Real decoder/validator rejects the token. |

Status codes must be checked against the specific configuration. If an application uses only form login, an anonymous request may result in `302`; if CSRF is intentionally disabled, POST outcomes differ; if a resource-hiding policy returns `404`, that must be explicitly stated in the security contract.

### 6.1. Designing Tests to Pinpoint Exactly What Caused a Failure

Suppose you want to prove that `ROLE_USER` is blocked on a `POST /api/admin/reports` endpoint. Without a CSRF token, the request could receive `403` even if you **deleted** the `hasRole("ADMIN")` rule entirely.

How to build an authorization test group:

1. Prepare **the exact same valid payload** and valid CSRF token for both requests.
2. Keep all other conditions identical, changing only the role/authority from unauthorized to authorized.
3. Verify `403` for the unauthorized caller and a success response for the authorized caller.
4. Check business side effects when appropriate: a denied caller must not modify data.
5. Temporarily relax a rule in a test environment to verify that the denial test fails (checking test sensitivity).

For CSRF tests, invert the manipulation: keep the user and permissions fixed, changing only the token from missing/invalid to valid. For authentication tests, keep the endpoint and required permissions fixed, changing only the credentials.

This is **cause isolation**, ensuring a denied response provides clear evidence rather than coincidentally matching a status code.

## 7. Choosing a Testing Layer Based on the Risk to Detect

| Testing Layer | Typical Tools | Good for Proving | Not Enough to Prove |
| --- | --- | --- | --- |
| Business-rule unit test | JUnit, Mockito, assertions | Ownership, state, and business logic rules. | That Spring's filter chain or security proxies ran. |
| Method security test | Spring context + `@WithMockUser`, real bean | Annotation/interceptor checks, method-level authorization. | Login and real bearer token validation. |
| MVC slice test | `@WebMvcTest` + appropriate security config | Web routes loaded inside the slice. | Full production config if the slice lacks beans/filters. |
| Servlet HTTP test | `@SpringBootTest` + `@AutoConfigureMockMvc` | Filter chain, request auth, URL authorization, CSRF, and headers. | All real deployment behaviors, proxies/cookies/browsers. |
| Reactive HTTP test | `WebTestClient` bound to context + `springSecurity()` | SecurityWebFilterChain, reactive authz, CSRF, and handlers. | Systems receiving external bearer tokens if using mock principals. |
| Integration/E2E | HTTP client, real server, test identity provider/browser when needed | Credentials, decoders, redirects/callbacks, cookies, reverse proxies, browsers. | All role and resource combinations automatically. |

No single layer completely replaces the others. The goal is to place each test at **the lowest layer where the mechanism under verification can still be observed**, then supplement with real integration test paths for critical risks.

## 8. Confusions That Produce "False Green" Tests

### 8.1. Seeing 403 and Concluding the Role Is Protected

**Possible cause:** POST request lacked a CSRF token; another exception was mapped to `403`; the role check never executed. **Fix:** provide a valid CSRF token and test both authorized and unauthorized roles on the same endpoint.

### 8.2. Using @WithMockUser to Verify Passwords or JWT Signatures

**Cause:** the annotation pre-populates `Authentication`; it performs no credential verification. **Fix:** send real credentials or bearer tokens over HTTP, and reserve mock principals for authorization tests.

### 8.3. Using WebTestClient Mock Principals Against a Real Server Port

**Cause:** mock state applies only to the in-process mock server during tests. **Fix:** when testing `RANDOM_PORT`, send real authentication info over HTTP and configure an appropriate authenticator/decoder.

### 8.4. Using @WebMvcTest and Assuming Production Security Is Running

**Cause:** the slice may not load all expected beans or the intended `SecurityFilterChain`. **Fix:** explicitly specify the security config in the test context; when full configuration coverage is needed, use `@SpringBootTest`.

### 8.5. Assuming CORS Blocks Arbitrary Clients

**Cause:** CORS is largely a mechanism enforced by browsers. **Fix:** verify CORS separately and still enforce authentication/authorization on sensitive APIs.

### 8.6. Assuming Testing Only 200 Is Enough

**Cause:** an endpoint may be publicly exposed while the admin test still receives `200`. **Fix:** every critical rule needs both an **allowed** case and a **denied** case.

### 8.7. Calling a Manually Instantiated Service to Test @PreAuthorize

**Cause:** manually constructed objects bypass Spring method security proxies or interceptors. **Fix:** invoke the Spring-managed bean protected with the appropriate annotations, with method security enabled in the test context.

### 8.8. Failing to Verify Data State After a Rejected Request

**Cause:** returning `403` does not always prove system state is safe if side-effecting code ran before the exception occurred. **Fix:** for sensitive write operations, also assert that data remained unchanged, sensitive logs were not exposed, and the response did not leak private details.

## 9. Comprehensive Hands-On Exercise

You can practice with the illustrative MVC application from section 2, then extend to WebFlux:

1. **Authentication:** write cases for missing credentials, HTTP Basic with a wrong password, and HTTP Basic with the right password. Explain why `@WithMockUser` cannot replace these three cases.
2. **URL Authorization:** write tests where `ROLE_USER` is denied and `ROLE_ADMIN` can view `/api/admin/reports`. Temporarily remove the role rule in the test environment and observe which test catches the regression.
3. **CSRF:** on `POST /api/orders`, keep the same user while varying a missing token, invalid token, and valid token. Identify the cause of each response.
4. **CORS and security headers:** configure one allowed origin, one blocked origin, and add at least two response header assertions.
5. **Object-level authorization:** add `GET /api/orders/{id}`; set up two users with the same role but different ownership. Verify that the non-owner cannot see the order.
6. **JWT/OAuth2/OIDC:** build one branch using a mock principal to test permissions, then design another test going through the real token path to verify invalid tokens are rejected.
7. **Reactive:** reproduce two allowed/denied cases using `WebTestClient` in WebFlux. If calling a server over the network, replace the mock principal with real credential submission.

To self-evaluate, name tests using the three-part **condition – action – outcome** format. For example, `wrongPasswordCannotReadProfile` is clearly distinct from `regularUserCannotReadAdminReport` and `postWithoutCsrfIsRejected`. When a test fails, the name and setup will help identify whether the issue lies in authentication, authorization, or HTTP protection mechanisms.

## 10. Conclusion

**Authentication testing** proves the server accepts or rejects identity proof properly. **Authorization testing** proves an authenticated identity can only perform actions and access resources permitted by policy. **HTTP protection testing** proves requests and responses obey constraints such as CSRF, CORS, sessions/cookies, and security headers.

`spring-security-test` provides strong tools for establishing identities and testing policies in both Servlet/`MockMvc` and Reactive/`WebTestClient`. A test's value lies in exercising **the exact mechanism under verification**, pairing allowed and denied cases appropriately, and never confusing mock authentication state with real credential or token verification.
