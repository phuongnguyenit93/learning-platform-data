# Verifying That a Request Actually Traverses the Expected Security Chain

## Lesson Objectives

In the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson focuses on **Spring MVC with MockMvc**: verifying that `FilterChainProxy` routes a request into the exact `SecurityFilterChain` the application intends.

After this lesson, you will be able to:

1. Explain how `FilterChainProxy` selects the first security chain matching a request.
2. Distinguish `securityMatcher(...)` from `authorizeHttpRequests().requestMatchers(...)`.
3. Design tests with multiple `SecurityFilterChain`s having distinct policies to detect misrouted chains.
4. Verify allowed requests, denied requests, and requests matching no chain.
5. Use response markers or `FilterChainProxy` logs to diagnose which chain was chosen.
6. Avoid drawing wrong conclusions solely from a `SecurityFilterChain` bean existing or a request returning 200.

## 1. A Request Only Traverses the First Matching Chain

A Servlet application may declare multiple `SecurityFilterChain` beans, such as one chain for admin APIs, one for regular APIs, and one fallback chain. `FilterChainProxy` receives a request and checks each chain in priority order. It selects **the first chain whose matcher matches** and runs the filters in that chain.

~~~mermaid
flowchart TD
    A["MockMvc request"] --> B["FilterChainProxy"]
    B --> C{"Does adminChain match?"}
    C -->|Yes| D["Run adminChain"]
    C -->|No| E{"Does apiChain match?"}
    E -->|Yes| F["Run apiChain"]
    E -->|No| G{"Does fallbackChain match?"}
    G -->|Yes| H["Run fallbackChain"]
    G -->|No| I["No SecurityFilterChain<br/>is applied"]
    D --> J["Authentication / Authorization / CSRF"]
    F --> J
    H --> J
~~~

Two matcher concepts to distinguish:

| API | Scope | Question answered |
| --- | --- | --- |
| `http.securityMatcher(...)` | Selects the entire `SecurityFilterChain` | Does the request belong to this chain? |
| `authorizeHttpRequests(...).requestMatchers(...)` | Selects authorization rules inside the chosen chain | Who is allowed for this request? |

Example:

~~~java
http
    .securityMatcher("/api/admin/**")
    .authorizeHttpRequests(auth -> auth
        .anyRequest().hasRole("ADMIN")
    );
~~~

This chain applies only to `/api/admin/**` paths. Within that scope, every request must have role `ADMIN`. A `/api/public` request is not evaluated by this chain; `FilterChainProxy` continues checking the next chain.

If no chain matches, the request can proceed without passing through the security filters of any `SecurityFilterChain`. Therefore, applications usually need a **fallback chain** to define policy for remaining URLs.

## 2. Example Application with Three SecurityFilterChains

We partition requests into three zones:

- `/api/admin/**`: `ADMIN` role only.
- `/api/**`: public endpoint allows anonymous access; other endpoints require login.
- Remaining URLs: denied by default.

### 2.1. Security Configuration

File `src/main/java/example/SecurityConfiguration.java`:

~~~java
package example;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfiguration {
    @Bean
    @Order(1)
    SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/admin/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("ADMIN")
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public").permitAll()
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

Chains are checked according to `@Order`. `adminChain` must precede `apiChain` because admin paths also fall under `/api/**`. If the order were reversed, admin requests would match `apiChain` first, and `adminChain` would never be selected for those requests.

`fallbackChain` declares no `securityMatcher`, making it the catch-all chain for remaining requests. The `denyAll()` rule prevents URLs outside the two API zones from accidentally being accessible. In the example, `httpBasic` illustrates responses with/without authentication; the fallback still denies even authenticated users.

### 2.2. Sample Controller

File `src/main/java/example/ApiController.java`:

~~~java
package example;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ApiController {
    @GetMapping("/api/public")
    String publicInfo() {
        return "public";
    }

    @GetMapping("/api/profile")
    String profile() {
        return "profile";
    }

    @GetMapping("/api/admin/reports")
    String adminReports() {
        return "admin reports";
    }

    @GetMapping("/ops/health")
    String health() {
        return "health";
    }
}
~~~

The controller does not check roles itself. URL rules reside in the security chains so tests can clearly observe differences among chains.

## 3. Using Distinct Behaviors to Detect Selecting the Wrong Chain

The chains in the example above have sufficiently distinct policies to tell them apart:

| Request | Expected chain | Identity | Result |
| --- | --- | --- | --- |
| `GET /api/public` | `apiChain` | Anonymous | 200 |
| `GET /api/profile` | `apiChain` | Anonymous | 401 |
| `GET /api/profile` | `apiChain` | USER | 200 |
| `GET /api/admin/reports` | `adminChain` | Anonymous | 401 |
| `GET /api/admin/reports` | `adminChain` | VIEWER | 403 |
| `GET /api/admin/reports` | `adminChain` | ADMIN | 200 |
| `GET /ops/health` | `fallbackChain` | USER | 403 |

The key discriminator is `/api/admin/reports` with `VIEWER`:

- If `adminChain` is selected, the VIEWER user gets 403 for lacking `ROLE_ADMIN`.
- If `apiChain` is selected, an authenticated VIEWER is allowed by `anyRequest().authenticated()` and may receive 200.

Thus, the VIEWER case catches `apiChain` sitting ahead of `adminChain`. Checking only that ADMIN gets 200 would miss the ordering bug, because both chains would let ADMIN through.

## 4. MockMvc Test Suite for the Chains

File `src/test/java/example/SecurityChainSelectionTest.java`:

~~~java
package example;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class SecurityChainSelectionTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void publicEndpointUsesApiPolicyAndAllowsAnonymous() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }

    @Test
    void profileEndpointRejectsAnonymous() throws Exception {
        mockMvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "USER")
    void authenticatedUserCanReadProfile() throws Exception {
        mockMvc.perform(get("/api/profile"))
            .andExpect(status().isOk());
    }

    @Test
    void adminEndpointRejectsAnonymous() throws Exception {
        mockMvc.perform(get("/api/admin/reports"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "VIEWER")
    void viewerIsForbiddenByAdminChain() throws Exception {
        mockMvc.perform(get("/api/admin/reports"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanReadReports() throws Exception {
        mockMvc.perform(get("/api/admin/reports"))
            .andExpect(status().isOk())
            .andExpect(content().string("admin reports"));
    }

    @Test
    @WithMockUser(roles = "USER")
    void fallbackChainDeniesUnmatchedApplicationPath() throws Exception {
        mockMvc.perform(get("/ops/health"))
            .andExpect(status().isForbidden());
    }
}
~~~

`@AutoConfigureMockMvc` keeps context-registered filters enabled by default. `@WithMockUser` creates mocked authentication for authorization tests; it does not check passwords or the login workflow.

The 401/403 statuses in the table are based on HTTP Basic and default anonymous authentication. If the application uses form login or a custom entry point, anonymous requests may receive 302 or another status. Preserve the application's actual contract when writing assertions.

## 5. Why Looking Only at Status Codes Is Sometimes Not Enough

A status test can prove that a differing policy took effect, yet does not always pinpoint the exact chain name:

- Two chains might coincidentally declare the same policy, making the same request return the same status.
- An endpoint might be blocked by method security or controller/service logic before results reflect the URL policy you intended to test.
- A request might enter `FilterChainProxy` yet match no `SecurityFilterChain`.
- A custom filter might reject the request before reaching `AuthorizationFilter`.

When clearer evidence is required, combine three approaches:

1. Design each chain's policy to be distinct enough that a role test differentiates chains.
2. Enable `FilterChainProxy` logging to observe matchers and selected chains.
3. In the test environment, add a dedicated response marker per chain to assert directly on the selected chain.

### 5.1. Using FilterChainProxy Logs

In test configuration:

~~~properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
~~~

Logs help observe `FilterChainProxy` receiving the request, which `SecurityFilterChain`s are evaluated, and which filters participate in handling. Exact log text may change across Spring Security versions; use it for diagnosis rather than asserting verbatim log output in tests.

If `FilterChainProxy` is not seen receiving requests, inspect MockMvc setup and filter registration. If the proxy receives requests yet picks no chain, check `securityMatcher` and fallbacks. If the right chain is chosen yet the status is wrong, check authorization rules, authentication, and CSRF.

### 5.2. Adding a Response Marker per Chain in the Test Environment

When you need direct confirmation of which chain executed, you can add a diagnostic filter to each chain in **test profile** configuration. The filter sets a response header before downstream filters run:

~~~java
package example;

import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

class ChainMarkerFilter extends OncePerRequestFilter {
    private final String chainName;

    ChainMarkerFilter(String chainName) {
        this.chainName = chainName;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {
        response.setHeader("X-Test-Security-Chain", chainName);
        filterChain.doFilter(request, response);
    }
}
~~~

Attach the marker to each chain before `SecurityContextHolderFilter`:

The configuration snippet requires importing `org.springframework.security.web.context.SecurityContextHolderFilter`.

~~~java
return http
    .securityMatcher("/api/admin/**")
    .addFilterBefore(
        new ChainMarkerFilter("admin"),
        SecurityContextHolderFilter.class
    )
    .authorizeHttpRequests(auth -> auth.anyRequest().hasRole("ADMIN"))
    .httpBasic(Customizer.withDefaults())
    .build();
~~~

Similarly, `apiChain` uses marker `"api"` and `fallbackChain` uses marker `"fallback"`. Keep the `securityMatcher` and authorization rules under test unchanged. Only enable the marker in a test profile or diagnostic setup; do not expose this internal header in production without reason.

Tests can then assert both the chain and the outcome:

~~~java
mockMvc.perform(get("/api/admin/reports"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string("X-Test-Security-Chain", "admin"));

mockMvc.perform(get("/api/profile"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string("X-Test-Security-Chain", "api"));

mockMvc.perform(get("/ops/health")
        .with(user("operator").roles("USER")))
    .andExpect(status().isForbidden())
    .andExpect(header().string("X-Test-Security-Chain", "fallback"));
~~~

This example requires static imports `get`, `status`, `header`, and the `user` request post-processor. The marker is placed ahead of the security context filter so the header is written before authorization can deny the request; this identifies which chain was entered even when the final response is 401/403.

This is test instrumentation, not a security component. If creating a test-only copy of security configuration, keep in mind that the test proves the copy's matchers/rules. To test the real application configuration, integrate the marker via a test profile into the exact chains used by the application, or rely on logs and policy-discriminating tests.

## 6. Checking Matchers and Order with Multiple Chains

A frequent mistake is declaring a general chain before a specialized chain:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/admin/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().hasRole("ADMIN"))
        .httpBasic(Customizer.withDefaults())
        .build();
}
~~~

With this order, `/api/admin/reports` matches `apiChain` first; `adminChain` is never evaluated. An authenticated VIEWER user can be permitted by `anyRequest().authenticated()`, even though the intent was ADMIN-only access.

Fix it by placing `@Order(1)` on `@Bean adminChain(...)` and `@Order(2)` on `@Bean apiChain(...)`. Put the annotation on each chain's own method, never two annotations on the same method.

### Checklist for Each Request

1. What are the request's URL and HTTP method?
2. Which `SecurityFilterChain`s have matching `securityMatcher`s?
3. Which chain has the highest priority `@Order` (lowest number) among matching chains?
4. Is there a fallback chain for URLs outside matcher regions?
5. Which roles/authorities do `requestMatchers` rules inside the chosen chain permit?
6. Does the test include both an insufficient-role identity and an authorized identity?
7. If status codes cannot distinguish chains, which log or marker confirms the actual chain?

## 7. Requests Matching No Chain

`FilterChainProxy` can be invoked yet find no `SecurityFilterChain` matching the request. When that happens, the proxy does not run any security chain's filter list for that request. That is why a fallback chain is important.

Example:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
~~~

If only this chain exists, `GET /ops/health` falls outside `/api/**`. Do not assume `anyRequest().authenticated()` inside that chain protects the whole application; it only applies to requests that already matched the chain's `securityMatcher`.

Add a fallback:

~~~java
@Bean
@Order(2)
SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth.anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
~~~

The fallback makes policy outside the API explicit. If the application has dedicated web pages, health endpoints, or static resources requiring different policies, define appropriate chains/rules instead of letting them fall into an unintentionally unprotected zone.

## 8. Common Mistakes

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| VIEWER accesses admin successfully | General chain matched before admin chain | Order `@Order` so specialized chains come first |
| Admin gets 401 despite `@WithMockUser` | MockMvc lacks Spring Security integration or test uses wrong instance | Use Boot auto-config with filters or `.apply(springSecurity())` |
| Requests outside `/api/**` are unblocked | No fallback chain | Add a fallback chain or explicit policy for that zone |
| Two chains both return 200 for ADMIN tests | Policies are not distinct enough to identify the chain | Add VIEWER tests or markers/logs |
| Proxy runs yet no security filters appear | No chain matches the request | Check `securityMatcher` |
| Right chain yet 403 | Wrong role/authority, CSRF, or rule inside chain denies | Check authorities, method, and CSRF |
| Test marker header missing on 401 | Marker placed after the filter that rejected the request, or request never entered that chain | Place marker earlier in the chain and inspect TRACE logs |
| Test profile behaves differently from production | Test-only chain differs from real config | Use the same chains/configuration and add instrumentation only |

## 9. Practice Exercises

**Exercise 1 — Catch wrong ordering.** Move `apiChain` ahead of `adminChain`. Run the test with VIEWER for `GET /api/admin/reports` and observe why the request can receive 200. Restore the order and confirm 403.

**Exercise 2 — Test the fallback.** Remove `fallbackChain` and send a request to `/ops/health`. Then add a `denyAll()` fallback and write a test confirming the request is denied.

**Exercise 3 — Distinguish matchers.** Replace `securityMatcher("/api/**")` with a narrower matcher. Identify which requests no longer belong to the chain and why inner `requestMatchers(...)` rules do not protect out-of-scope URLs.

**Exercise 4 — Confirm chains with markers.** Add `ChainMarkerFilter` in a test profile to the admin, api, and fallback chains. Assert headers for 401, 403, and 200 requests.

**Exercise 5 — Full policy testing.** Write anonymous, VIEWER, USER, and ADMIN suites across every URL zone. Cross-reference status codes with TRACE logs to confirm the selected chain.

## 10. Key Takeaways

`FilterChainProxy` selects **the first chain matching a request**. `securityMatcher(...)` decides which chain a request belongs to; `requestMatchers(...)` inside the chosen chain decides access permissions. A general chain placed ahead of a specialized chain can shadow the intended policy, and a request matching no chain can go unprotected by Spring Security filters.

To verify a request traverses the right chain, order matchers clearly, define a fallback, design sufficiently discriminating role tests, and check both allowed and denied requests. When status codes are insufficient proof, use TRACE logs or test-only response markers. Never conclude from an existing bean or a single 200 response that the right security chain ran.
