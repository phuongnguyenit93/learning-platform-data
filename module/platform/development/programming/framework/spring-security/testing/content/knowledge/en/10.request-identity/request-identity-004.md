# `anonymous()` to Represent an Unauthenticated Request via the Anonymous Mechanism

In HTTP security testing, an important question is not only **what permissions a user has**, but also **what happens when a request has no logged-in user**. For Servlet applications, `SecurityMockMvcRequestPostProcessors.anonymous()` from `spring-security-test` lets you send a `MockMvc` request under an **anonymous** identity. This tool is especially useful when an entire test class or client has a default user assigned, yet a test case must confirm that an endpoint denies or permits unauthenticated visitors.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module, where learners verify authentication, authorization, and HTTP protection using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mocked JWT/OAuth2/OIDC identities. The scope of this lesson is the **anonymous authentication** mechanism in Servlet Spring Security, how to use `anonymous()` at the request level, the difference between an anonymous visitor and an authenticated user, and allowed/denied test cases. For Reactive applications, the final section presents the `WebTestClient` approach.

## 1. What Does an Anonymous Request Mean in Spring Security?

In business terms, an *anonymous request* comes from an **unauthenticated** visitor. It might need to access a public page, view product info, or be blocked when calling a private API. Spring Security uses *anonymous authentication* to represent this type of request consistently within the security processing flow.

On the Servlet stack, when a request has no `Authentication` from another authentication mechanism, `AnonymousAuthenticationFilter` typically places an `AnonymousAuthenticationToken` into the `SecurityContext`. By default, this token usually carries the principal `anonymousUser` and the authority `ROLE_ANONYMOUS`. Those values are an **internal representation of an unauthenticated visitor**, not evidence that a user has verified an identity.

A common point of confusion: `AnonymousAuthenticationToken.isAuthenticated()` can return `true` because the token is technically initialized as authenticated. However, the `authenticated()`, `fullyAuthenticated()`, and `anonymous()` rules use Spring Security's anonymous detection, so **an anonymous token still does not satisfy the authenticated user condition**.

| Concept | Meaning |
| --- | --- |
| No login | Request carries no accepted user identity |
| `AnonymousAuthenticationFilter` | Populates an anonymous representation in `SecurityContext` when appropriate |
| `AnonymousAuthenticationToken` | Internal token representing an anonymous visitor, typically carrying `ROLE_ANONYMOUS` |
| `authenticated()` | Requires a genuinely authenticated identity; anonymous does not qualify |
| `anonymous()` in access rules | Allows only visitors identified as anonymous |
| `anonymous()` in `MockMvc.with(...)` | Prepares a **test request** in an anonymous state |

Distinguish two APIs sharing the name `anonymous()`: `authorizeHttpRequests(...).requestMatchers(...).anonymous()` is an **authorization rule**, whereas `SecurityMockMvcRequestPostProcessors.anonymous()` is a **way to construct a request to test that rule**.

## 2. Syntax of `SecurityMockMvcRequestPostProcessors.anonymous()`

The API resides in package `org.springframework.security.test.web.servlet.request`:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Assumes /api/public is a publicly accessible endpoint.
mockMvc.perform(get("/api/public").with(anonymous()))
       .andExpect(status().isOk());
```

`anonymous()` is a `RequestPostProcessor` applied with `.with(...)` when building a `MockMvc` request. It ensures the request is processed **without the authenticated user** from default test configurations. In a flow running the Spring Security filter chain, the system can create an `AnonymousAuthenticationToken` for that request using the active anonymous mechanism.

Key points about scope of impact:

- `.with(anonymous())` affects **only the request built for that `perform(...)` call**; it does not log out a real user, delete an account, or write to a production session.
- It is useful when `MockMvc` has `defaultRequest(...with(user(...)))` or a test has `@WithMockUser` but one request should intentionally be anonymous.
- If a request has no pre-assigned identity and no previously stored session/context, omitting `.with(user(...))` may already test anonymous access. Writing `.with(anonymous())` makes the intent explicit and avoids implicit dependence on test fixtures.
- It **does not** call a logout endpoint and does not verify cookie, session, or token invalidation after logout; those behaviors require separate test cases.

Typical processing flow:

```mermaid
flowchart LR
    A["GET /api/private with .with(anonymous())"] --> B["MockMvc builds anonymous request"]
    B --> C["Spring Security filter chain"]
    C --> D["AnonymousAuthenticationFilter if enabled"]
    D --> E{"Access rule"}
    E -->|permitAll or anonymous| F["Proceeds to controller"]
    E -->|authenticated or required role| G["AuthenticationEntryPoint / Denied"]
```

This illustrates the model for a properly configured application, not a guarantee that every project produces the exact same HTTP status code or identical filter chain.

## 3. Difference Between Anonymous and a User Named `anonymousUser`

Do not use `user("anonymousUser")` to simulate an unauthenticated visitor:

```java
// CORRECT: anonymous request according to Spring Security Test.
mockMvc.perform(get("/api/private").with(anonymous()));

// WRONG if the goal is an unauthenticated visitor:
// creates an authenticated identity whose username merely happens to be "anonymousUser".
mockMvc.perform(get("/api/private").with(user("anonymousUser")));
```

`user("anonymousUser")` in Spring Security Test normally creates an authenticated `UsernamePasswordAuthenticationToken` (with the default `ROLE_USER` authority). It is **the authentication type and Spring Security's anonymous recognition**, not the username string, that determines whether a request is treated as an anonymous visitor.

Likewise, an authenticated user who holds an authority named `ROLE_ANONYMOUS` does not automatically become anonymous. Prefer the `anonymous()` rule instead of relying on an authority string or principal name to express a "guests only" policy.

In practice, at certain checkpoints `SecurityContextHolder.getContext().getAuthentication()` for an anonymous request is **not necessarily `null`**. Therefore, checking `authentication != null` in business code is insufficient to conclude a user is logged in. Use Spring Security's authorization policies or `AuthenticationTrustResolver` when distinguishing anonymous access from real authentication.

## 4. Access Policies to Verify

When designing a test matrix, distinguish the following cases:

| Rule | Anonymous visitor | Logged-in user | Typical purpose |
| --- | --- | --- | --- |
| `permitAll()` | Allowed | Allowed | Public pages, documentation |
| `authenticated()` | Challenged for authentication | Allowed if no other restriction | Personal profile |
| `hasRole("ADMIN")` | Challenged for authentication | Allowed only with `ROLE_ADMIN` | Administration |
| `anonymous()` | Allowed | Denied | Pages intended exclusively for unauthenticated visitors |
| `denyAll()` | Denied | Denied | Unexposed routes |

The *allowed/denied* outcomes are policy conclusions; they **do not by themselves determine the HTTP status code**. With HTTP Basic, an anonymous call to an endpoint requiring login typically receives `401 Unauthorized`; with form login, it often receives a `302 Redirect` to the login page. An authenticated user lacking permission typically receives `403 Forbidden`. The application's `AuthenticationEntryPoint` and `AccessDeniedHandler` determine the exact response.

A page restricted to anonymous access is not the same as a public page: `permitAll()` permits both guests and logged-in users; `anonymous()` actively denies authenticated users.

## 5. Sample Application: Public, Profile, Admin, and Guest-Only Endpoints

Suppose a Servlet Spring Boot application has four endpoints:

- `GET /api/public`: everyone can view.
- `GET /api/guest-only`: only unauthenticated visitors can view.
- `GET /api/me`: requires authentication.
- `GET /api/admin`: only users with role `ADMIN` can view.

A Spring Security 6 configuration can be written as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class AnonymousDemoSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/guest-only").anonymous()
                .requestMatchers(HttpMethod.GET, "/api/me").authenticated()
                .requestMatchers(HttpMethod.GET, "/api/admin").hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Simple controllers to observe the results:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AnonymousDemoController {

    @GetMapping("/api/public")
    String publicPage() {
        return "public";
    }

    @GetMapping("/api/guest-only")
    String guestPage() {
        return "guest";
    }

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/admin")
    String adminPage() {
        return "admin";
    }
}
```

In this example, we intentionally enable HTTP Basic so anonymous requests to private endpoints are expected to receive `401`. The `me(...)` controller only runs if the filter chain accepts the request; reading `Authentication.getName()` there is not a way of checking passwords.

Writing the tests requires the `spring-security-test` dependency in test scope:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

## 6. Testing with `MockMvc`: Results for Anonymous and Authenticated Users

With Spring Boot and the configuration/controller registered in the application context, use `@SpringBootTest` and `@AutoConfigureMockMvc` to obtain a `MockMvc` wired with the Spring Security filter chain.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class AnonymousRequestSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void anonymousCanReadPublicEndpoint() throws Exception {
        mockMvc.perform(get("/api/public").with(anonymous()))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }

    @Test
    void anonymousCanReadGuestOnlyEndpoint() throws Exception {
        mockMvc.perform(get("/api/guest-only").with(anonymous()))
            .andExpect(status().isOk())
            .andExpect(content().string("guest"));
    }

    @Test
    void anonymousCannotReadAuthenticatedEndpoint() throws Exception {
        mockMvc.perform(get("/api/me").with(anonymous()))
            .andExpect(status().isUnauthorized()); // HTTP Basic: 401
    }

    @Test
    void anonymousCannotReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin").with(anonymous()))
            .andExpect(status().isUnauthorized()); // Authentication required first
    }

    @Test
    void loggedInUserCannotReadGuestOnlyEndpoint() throws Exception {
        mockMvc.perform(get("/api/guest-only")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void loggedInUserCanReadOwnUsername() throws Exception {
        mockMvc.perform(get("/api/me")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void ordinaryUserCannotReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAdminEndpoint() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(user("root").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin"));
    }
}
```

Expected result matrix **for this exact HTTP Basic configuration above**:

| Request | Test identity | Result | Why? |
| --- | --- | --- | --- |
| `GET /api/public` | `anonymous()` | `200` | `permitAll()` |
| `GET /api/guest-only` | `anonymous()` | `200` | Matches `anonymous()` policy |
| `GET /api/me` | `anonymous()` | `401` | Authentication required |
| `GET /api/admin` | `anonymous()` | `401` | Authentication required before role evaluation |
| `GET /api/guest-only` | `user("alice")` | `403` | Only anonymous visitors are permitted |
| `GET /api/me` | `user("alice").roles("USER")` | `200` | Authenticated |
| `GET /api/admin` | `user("alice").roles("USER")` | `403` | Missing `ROLE_ADMIN` |
| `GET /api/admin` | `user("root").roles("ADMIN")` | `200` | Holds `ROLE_ADMIN` |

Notice how to analyze the cause: an anonymous request to the admin page receives `401` under HTTP Basic because it is **unauthenticated**, whereas an authenticated user missing the role receives `403` because of **insufficient authority**. This distinction is central to testing allowed and denied cases.

If form login or a custom `AuthenticationEntryPoint` is added, update assertions to match the actual response instead of assuming every anonymous request returns `401`.

## 7. Why Must the Security Filter Chain Be Integrated with `MockMvc`?

A key condition of the test is that requests pass through the intended security configuration. `@AutoConfigureMockMvc` in Spring Boot normally enables the application's filters, but if constructing `MockMvc` manually you must attach Spring Security explicitly:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

If you only use `MockMvcBuilders.standaloneSetup(controller)` without attaching the security filter chain, a `200` on a private endpoint may simply show that the controller ran without verifying HTTP security. Similarly, `@AutoConfigureMockMvc(addFilters = false)` is unsuitable for confirming that `authenticated()` or `hasRole(...)` rules are active.

`anonymous()` prepares the request state; **the filter chain and authorization rules decide whether to allow or deny**. When you need to verify the full anonymous mechanism in the application, keep the filter chain configuration aligned with production, including exception handling and the entry point.

## 8. Using `anonymous()` to Override a Pre-Configured Identity in Tests

This is one of the most practical reasons to call `.with(anonymous())`. Suppose most tests for a controller use a default user, yet you still need a test confirming that an unauthenticated visitor cannot call a private API.

### Overriding the default user in the `MockMvc` builder

```java
MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .defaultRequest(get("/").with(user("default-user").roles("USER")))
    .apply(springSecurity())
    .build();

// Uses the default assigned user.
mockMvc.perform(get("/api/me"))
       .andExpect(status().isOk());

// This specific request is explicitly unauthenticated.
mockMvc.perform(get("/api/me").with(anonymous()))
       .andExpect(status().isUnauthorized());
```

Here `defaultRequest(...)` is only a `MockMvc` test fixture; it does not prove a browser login session exists. `.with(anonymous())` lets you test the response when the request does not carry the identity from that fixture.

### Overriding `@WithMockUser` on a test method

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "alice", roles = "USER")
void testBothAuthenticatedAndAnonymousRequests() throws Exception {

    // Request uses the SecurityContext set up by @WithMockUser.
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk());

    // Next request is explicitly in an anonymous state.
    mockMvc.perform(get("/api/me").with(anonymous()))
           .andExpect(status().isUnauthorized());
}
```

`@WithMockUser` prepares the `SecurityContext` at **test method/class level** through Spring Security Test, whereas `.with(anonymous())` expresses intent at **request level**. This allows a single method to verify both permitted and denied outcomes. `MockMvc` and Spring Security must be integrated properly so the mocked context is applied to each request.

There is also `@WithAnonymousUser` for setting the anonymous state at **test method/class level** instead of per `perform(...)` call:

```java
import org.springframework.security.test.context.support.WithAnonymousUser;

@Test
@WithAnonymousUser
void guestCannotReadProfile() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isUnauthorized());
}
```

`@WithAnonymousUser` and `.with(anonymous())` serve closely related purposes but differ in **configuration scope**. Choose whichever expresses the scenario being verified most clearly.

## 9. Common Misconceptions About Anonymous Authentication

### Misconception 1: "Having an `AnonymousAuthenticationToken` means the user is logged in"

An anonymous token is a technical representation so Spring Security components can process requests uniformly. You cannot rely on `Authentication.isAuthenticated() == true` as the sole check for login if the token can be anonymous. The `authenticated()` and `anonymous()` rules already handle this distinction using the framework's anonymous detection.

### Misconception 2: "Omitting `with(user(...))` is always guaranteed to be anonymous"

If a test has `@WithMockUser`, `@WithUserDetails`, `defaultRequest(...)`, a session, or configuration restoring a `SecurityContext`, a request without `.with(user(...))` can still pick up a pre-configured identity. Calling `.with(anonymous())` on the request under test shows clear intent and reduces accidental dependence on fixtures.

### Misconception 3: "`user("anonymousUser")` is equivalent to `anonymous()`"

False. `user("anonymousUser")` assigns an authenticated principal whose username literally equals that string. For an anonymous request, use `.with(anonymous())` or an appropriate anonymous test configuration.

### Misconception 4: "An anonymous `403` guarantees the authorization rule is working"

A `403` can also come from **CSRF** on state-changing HTTP methods like `POST`, `PUT`, `PATCH`, and `DELETE`. When testing role/authority rules, supply a valid CSRF token if required by the configuration—for example `.with(anonymous()).with(csrf())`—and clearly distinguish the cause of denial. Even a public endpoint configured with `permitAll()` is **not automatically exempt from CSRF checks**.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;

// Illustration: applies only when the POST endpoint is configured in the app.
// Separate access policy testing from CSRF testing.
mockMvc.perform(post("/api/feedback")
        .with(anonymous())
        .with(csrf()));
```

If the application disables CSRF or excludes that endpoint from protection, adding or omitting a token may not change the outcome. Always interpret results against the actual configuration.

### Misconception 5: "`anonymous()` verifies logout functionality"

`anonymous()` sets the input state for a single request. It does not check whether a logout endpoint invalidates a session, clears cookies, removes the `SecurityContext` from a repository, or revokes tokens. For logout behavior, simulate logging in, invoke logout, and then verify that a subsequent request can no longer use the prior authenticated state.

### Misconception 6: "The HTTP status code is always the same across all applications"

The response code depends on the security configuration: HTTP Basic usually returns `401` to unauthenticated visitors, form login usually redirects with `302`, and an API with a custom entry point may return a JSON error. For an authenticated request blocked by an authorization rule, `403` is typical. Some endpoints use custom error handling policies; tests must verify the system's real contract.

## 10. How Does Anonymous Differ Between Servlet and Reactive?

`SecurityMockMvcRequestPostProcessors.anonymous()` targets `MockHttpServletRequest` in `MockMvc`. For WebFlux applications, `WebTestClient` uses a different test support suite, such as `SecurityMockServerConfigurers.springSecurity()`, `mockUser()`, and `mockJwt()` via `mutateWith(...)`.

Example mainly to contrast the APIs:

```java
// Servlet / MockMvc:
mockMvc.perform(get("/api/me").with(anonymous()));

// Reactive / WebTestClient: configure Spring Security on the client;
// perform a request without mockUser()/mockJwt() to simulate an anonymous visitor.
WebTestClient securedClient = WebTestClient
    .bindToApplicationContext(context)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();

securedClient.get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isUnauthorized(); // Depends on entry point mechanism
```

In WebFlux, make sure the client does not carry a default mocked identity or authenticated context from prior setup, then send the request through the WebFlux security chain. Note that the actual security configuration and response handling also determine whether the status is `401`/`403` or a redirect.

JWT/OAuth2/OIDC tests share a similar distinction: Servlet `jwt()`, `oauth2Login()`, and `oidcLogin()` simulate **authenticated users** with specialized principal types. They do not replace an anonymous case for proving that an endpoint is protected against requests **with no identity**.

## 11. Practice Exercise: Anonymous and Role Matrix

Given a system with four endpoints `GET /catalog` (`permitAll`), `GET /welcome/guest` (`anonymous`), `GET /orders` (`authenticated`), and `GET /admin/orders` (`hasRole("ADMIN")`), design tests with three request types: `anonymous()`, `user("customer").roles("USER")`, and `user("admin").roles("ADMIN")`.

1. Write the allow/deny matrix for all **12 combinations** of endpoint and identity, then note the expected HTTP status codes under an HTTP Basic configuration.
2. Write assertions verifying that an anonymous visitor can view the catalog and guest page, but must authenticate before viewing orders.
3. Verify that an authenticated `USER` cannot view the guest-only endpoint and cannot open admin orders.
4. Configure `defaultRequest(...with(user("customer")))`, then use `with(anonymous())` to prove the anonymous test case is still rejected at `/orders`.
5. Replace HTTP Basic with form login; update the expected anonymous response on private endpoints and explain the role of `AuthenticationEntryPoint`.
6. If adding `POST /orders`, separate missing-CSRF cases from missing-role/authority cases so you know the exact reason for a `403`.

When evaluating results, clearly identify **whether the request is anonymous or authenticated**, **which rule is applied**, and **which filter/entry point produces the response**. `anonymous()` is a simple yet essential tool for verifying this boundary; it ensures tests reflect unauthenticated visitors even when the test environment has prepared a default principal.
