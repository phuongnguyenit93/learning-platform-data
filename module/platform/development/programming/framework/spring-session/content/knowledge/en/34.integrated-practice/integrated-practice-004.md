# Logging In with Spring Security and Verifying Session ID Rotation

When a user logs in, the application transitions from an unauthenticated request to a session with an established identity and authorities. If the application continues using the same session ID that the client already knew before login, an attacker can exploit session fixation: they prepare or learn a session ID beforehand, trick the victim into logging in with that ID, and then reuse the ID to access the authenticated session.

Spring Security includes session fixation protection upon successful authentication. In a Servlet application using Spring Session, this mechanism must coordinate with the Servlet API, `SessionRepositoryFilter`, the session storage repository, and the resolver that issues session IDs via cookies or headers. This practice builds a login flow with a pre-authentication session, verifies that the session ID rotates after login, inspects the new cookie, proves the old ID no longer authenticates, and confirms session data is preserved or discarded according to the chosen strategy.

## 1. What Is Session Fixation?

Session fixation occurs when an attacker knows or controls a session ID before the victim logs in, and then exploits the application keeping the same ID after authentication.

A typical scenario:

1. The application issues session ID `OLD-ID` for an unauthenticated request.
2. The attacker learns or forces the victim to use this ID.
3. The victim logs in successfully, yet the application retains `OLD-ID`.
4. The attacker sends `OLD-ID` and restores the authenticated session.

The core countermeasure is changing the session identifier at the moment of transitioning to an authenticated state. A new session ID must be issued to the legitimate client; the old ID must no longer be accepted as a logged-in session.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant F as SessionRepositoryFilter
    participant R as Shared Session Repository

    B->>F: Pre-login request
    F->>R: Create/save session OLD-ID
    R-->>F: Session OLD-ID
    F-->>B: Set-Cookie OLD-ID
    B->>S: POST /login + OLD-ID
    S->>S: Verify credentials
    S->>F: Session fixation protection
    F->>R: Rotate ID and save new session
    R-->>F: Session NEW-ID
    F-->>B: Set-Cookie NEW-ID
    B->>F: Protected request + NEW-ID
    F->>R: Load NEW-ID
    R-->>F: Authenticated session
    F-->>B: Allow access
    Note over B,R: OLD-ID can no longer restore the authenticated session
~~~

Session fixation differs from session hijacking. Rotating the ID stops an attacker from continuing to use an ID known prior to login. If an attacker steals the new cookie after login, they can still hijack the session. Therefore, TLS, secure cookies, XSS protection, CSRF protection, device control, and session revocation are still necessary.

## 2. Roles of Spring Security and Spring Session

In a Servlet application, Spring Security manages authentication and applies `SessionAuthenticationStrategy` after authentication succeeds. Spring Session replaces the Servlet container's default `HttpSession` storage with a repository such as Redis or JDBC.

Involved components:

| Component | Role |
| --- | --- |
| Authentication | Identity and authorities after authentication |
| SecurityContext | Holds the current Authentication |
| SessionAuthenticationStrategy | Applies post-authentication session policies |
| Session fixation strategy | Rotates ID or creates a new session per policy |
| SessionRepositoryFilter | Wraps request/response to use Spring Session-managed sessions |
| SessionRepository | Creates, saves, finds, and deletes sessions in Redis/JDBC |
| HttpSessionIdResolver | Reads and issues session IDs via cookies or headers |

The typical success flow is: Spring Security verifies credentials, invokes the session strategy, saves `SecurityContext`, and completes the response. Spring Session handles persistence and synchronizes the new identifier with the session store.

Crucially, the application must use a stateful session policy. If `SessionCreationPolicy.STATELESS` is configured and `HttpSession` is not used for authentication, there is no session ID to rotate in this flow. Do not use a stateless configuration for tests aimed at verifying session fixation protection.

## 3. Session Fixation Protection Strategies

Spring Security provides different handling strategies. Choose a strategy based on Servlet container, Spring Security version, and session attribute preservation requirements.

| Strategy | Behavior | When to Consider |
| --- | --- | --- |
| changeSessionId | Changes the current session's ID using the Servlet API | Common choice on Servlet 3.1+; keeps session and attributes |
| migrateSession | Creates a new session and copies attributes from the old one | When session migration is needed instead of direct ID change |
| newSession | Creates a new session without copying old application attributes; attributes needed by Spring Security are handled per version contract | When discarding pre-authentication data is desired |
| none | Performs no session fixation protection | Unsuitable for standard session-based applications |

On Servlet 3.1+, Spring Security typically defaults to `changeSessionId`. However, do not rely on unverified defaults: configurations, containers, and versions can differ. Declare the strategy explicitly if this behavior is a security requirement under test.

### 3.1. changeSessionId

This strategy calls `HttpServletRequest.changeSessionId()` to replace the current session's ID. Attributes in the session continue to exist under the new ID. With Spring Session, the request is wrapped by `SessionRepositoryFilter`, so the ID change operation is delegated to the Spring Session abstraction and its repository.

This is suitable when you want to:

- Rotate the ID after authentication.
- Preserve valid attributes such as locale or shopping cart state.
- Avoid copying the entire session object into another session.

### 3.2. migrateSession

This strategy creates a new session and copies attributes from the previous session. It also changes the session identifier. Because attributes are carried over, the application must review which data was created before authentication and whether it remains trustworthy after login.

Do not store sensitive data or client-controlled permissions in a pre-authentication session and trust them unconditionally after migration.

### 3.3. newSession

This strategy creates a new session without copying old application attributes. Internal attributes needed by Spring Security are handled according to the rules of that Spring Security version. Use this strategy when you want to discard unnecessary pre-authentication state, while checking the impact on user experience such as carts, language settings, or in-progress workflows.

### 3.4. none

Does not rotate the session ID after authentication. Only consider this when a specialized architecture already has equivalent, evaluated anti-fixation controls. For typical cookie-based session applications, disabling this protection introduces unnecessary risk.

## 4. Configuring Spring Security with Session Fixation Protection

Example Servlet configuration with modern Spring Security:

~~~java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(authorize -> authorize
                        .requestMatchers(
                                "/login",
                                "/test/pre-auth")
                        .permitAll()
                        .anyRequest()
                        .authenticated())
                .formLogin(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation ->
                                fixation.changeSessionId()))
                .build();
    }
}
~~~

This example uses Spring Security 6.x DSL. In older versions, the DSL may differ. Confirm the exact API matching your application's dependency management.

Key points to note:

- The application uses session-based authentication.
- Session fixation protection is explicitly declared.
- Test endpoints that create a pre-login session are permitted.
- All other business endpoints require authentication.
- `SessionCreationPolicy.STATELESS` is not configured for this flow.

Spring Boot may auto-configure a filter chain if the application does not declare its own bean. Once you declare a custom `SecurityFilterChain`, ensure authorization rules and form login fit the application.

## 5. How Does Spring Session Participate in ID Rotation?

`SessionRepositoryFilter` replaces `HttpServletRequest`/`HttpSession` with wrappers backed by Spring Session. When Spring Security calls `changeSessionId`, the wrapper applies the change to the repository-managed session. When the request finishes, Spring Session persists the state and `HttpSessionIdResolver` emits the new identifier per its configuration.

With a cookie-based resolver:

1. The browser sends a cookie containing the old session ID.
2. The resolver reads the ID and the repository restores the session.
3. Spring Security authenticates the user.
4. The session fixation strategy rotates the ID.
5. The repository saves the session under the new ID and handles the old ID per implementation semantics.
6. The resolver issues a new cookie in the response.
7. Subsequent requests use the new cookie to restore `Authentication`.

With a header-based resolver, the new ID is emitted via a header instead of a cookie. Tests must check the exact resolver mechanism in use; do not always assume `Set-Cookie` is present.

Do not hard-code internal Redis key structures or JDBC table names to verify rotation. Use `SessionRepository` or HTTP behavior to confirm results. Storage implementations can change between versions.

## 6. Cookies and the Session ID Resolver

Spring Session Servlet typically uses `CookieHttpSessionIdResolver` or a custom resolver. The default cookie name may vary with application configuration; some apps rename it to `SESSION`, a domain-specific name, or use headers.

When testing cookies, know:

- The actual cookie name.
- Path and Domain.
- `HttpOnly`.
- `Secure`.
- `SameSite`.
- Cookie max-age/expiration if set.
- Whether the resolver emits a new cookie after ID rotation.

Never log session ID values. A session ID cookie is a bearer credential: anyone obtaining the cookie can attempt to use that session.

Example configuring a resolver with a custom cookie name:

~~~java
@Bean
HttpSessionIdResolver httpSessionIdResolver() {
    CookieHttpSessionIdResolver resolver =
            new CookieHttpSessionIdResolver();

    DefaultCookieSerializer serializer =
            new DefaultCookieSerializer();
    serializer.setCookieName("APPSESSION");
    serializer.setUseHttpOnlyCookie(true);
    serializer.setUseSecureCookie(true);
    serializer.setSameSite("Lax");

    resolver.setCookieSerializer(serializer);
    return resolver;
}
~~~

This is an example for a Servlet application using Spring Session. In plain HTTP tests, a `Secure` cookie will only be sent by browsers over HTTPS; `MockMvc` does not enforce full browser rules. To test real `Secure` cookie behavior, use an HTTPS embedded container or an appropriately configured test client. Do not disable `Secure` in production just to simplify HTTP tests.

## 7. Creating a Pre-Login Session to Test Rotation

A test that merely sends a login request without a pre-authentication session does not prove the session ID rotated. The application might simply create a new session after login, and the test sees a new cookie without knowing whether an existing ID was replaced.

Actively create a pre-authentication session:

~~~java
@RestController
class SessionTestController {

    @GetMapping("/test/pre-auth")
    Map<String, Object> createPreAuthenticationSession(
            HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute(
                "preAuthMarker",
                "created-before-authentication");

        return Map.of("prepared", true);
    }

    @GetMapping("/test/private")
    Map<String, Object> privateResource(
            Authentication authentication,
            HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        Object marker = session == null
                ? null
                : session.getAttribute("preAuthMarker");

        return Map.of(
                "principal", authentication.getName(),
                "preAuthMarker", marker == null ? "" : marker);
    }
}
~~~

This controller is strictly for a test profile or test sources. Do not leave arbitrary session-creation endpoints or endpoints returning test principals/attributes exposed in production.

After `/test/pre-auth`, the response must issue a session ID. The test saves that ID as `oldId`. The subsequent login request must send back the cookie containing `oldId`; otherwise, the test fails to prove ID rotation of an existing session.

## 8. Integration Testing with MockMvc

`MockMvc` is well suited for testing Spring MVC, the Spring Security filter chain, and the Spring Session filter within the application context. Ensure the test boots the real configuration and does not replace the repository with a mock.

Test skeleton example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SessionFixationIntegrationTests {

    private static final String SESSION_COOKIE = "APPSESSION";

    @Autowired
    MockMvc mockMvc;

    @Autowired
    SessionRepository<? extends Session> sessionRepository;

    @Test
    void rotatesSessionIdAfterSuccessfulLogin() throws Exception {
        MvcResult preAuth = mockMvc.perform(
                        get("/test/pre-auth"))
                .andExpect(status().isOk())
                .andReturn();

        Cookie oldCookie =
                preAuth.getResponse().getCookie(SESSION_COOKIE);
        assertThat(oldCookie).isNotNull();
        String oldId = oldCookie.getValue();
        assertThat(oldId).isNotBlank();

        MvcResult login = mockMvc.perform(
                        post("/login")
                                .cookie(oldCookie)
                                .param("username", "alice")
                                .param("password", "test-password")
                                .with(csrf()))
                .andExpect(status().is3xxRedirection())
                .andReturn();

        Cookie newCookie =
                login.getResponse().getCookie(SESSION_COOKIE);
        assertThat(newCookie).isNotNull();
        String newId = newCookie.getValue();
        assertThat(newId).isNotBlank();
        assertThat(newId).isNotEqualTo(oldId);

        mockMvc.perform(
                        get("/test/private")
                                .cookie(newCookie))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.principal").value("alice"))
                .andExpect(jsonPath("$.preAuthMarker")
                        .value("created-before-authentication"));

        assertThat(sessionRepository.findById(oldId)).isNull();
        assertThat(sessionRepository.findById(newId)).isNotNull();

        mockMvc.perform(
                        get("/test/private")
                                .cookie(oldCookie))
                .andExpect(status().is3xxRedirection());
    }
}
~~~

This example illustrates a cookie-based setup named `APPSESSION` with form login. The test requires a fixture user `alice`, a fixture password, and the test controller endpoints shown earlier. Static imports for `MockMvc`, Spring Security Test, AssertJ, and JSONPath are omitted.

If the application uses a different cookie name, replace `SESSION_COOKIE` with the actual resolver cookie name. If using a header resolver, read the ID from the response header and send it back in the request header instead of reading `Cookie`.

Key assertions:

- The pre-authentication request actually creates a session.
- The login request sends back the old cookie.
- Login succeeds.
- The response issues a new ID distinct from the old ID.
- The new ID restores the expected principal.
- Attributes are preserved per the `changeSessionId` strategy.
- The repository no longer holds a session under the old ID.
- The old cookie cannot access protected resources.

## 9. Why Verify Both Cookie and Repository?

Checking only that `Set-Cookie` has a different value is insufficient. An application might emit a new cookie while saving the session incorrectly, causing the next request to fail restoring `Authentication`.

Checking only that the repository has a new session is also insufficient. The resolver might still emit the old cookie or fail to emit a new cookie, causing the browser to keep sending an invalid identifier.

Verify both sides:

| HTTP/Client | Repository |
| --- | --- |
| Login response has new cookie/header | New session is saved |
| New ID differs from pre-login ID | New session contains SecurityContext |
| Request with new ID is authenticated | findById(newId) finds session |
| Request with old ID is unauthenticated | findById(oldId) returns no session |
| Logout expires cookie | New session is invalidated/deleted |

If the repository maintains a principal index, you can check that the new session appears under the right principal after authentication is persisted. However, the principal index is auxiliary data; it does not replace checking `SecurityContext` and protected requests.

## 10. Verifying Attribute Preservation by Strategy

Attribute outcomes depend on the strategy:

| Strategy | Expected preAuthMarker |
| --- | --- |
| changeSessionId | Preserved because the current session changes ID |
| migrateSession | Copied over to the new session |
| newSession | Not preserved as a normal application attribute |
| none | May remain on the old session; ID is unprotected |

Tests should not blindly assert that attributes are preserved without knowing the selected strategy. If preserving a cart or locale is required, choose `changeSessionId`/`migrateSession` accordingly and verify it. If discarding all pre-authentication state is desired, test with `newSession` and confirm the application recreates necessary data.

In particular, never treat markers or client-controlled pre-login data as permissions. After authentication, authorities must come from a trusted source and be enforced by Spring Security.

## 11. Verifying the Old ID Can No Longer Be Used

After the ID rotates:

- The repository should no longer return a session for the old ID.
- Protected requests sending the old ID must be treated as unauthenticated.
- The old ID must not automatically map to the new session.
- No node in the cluster may continue accepting the old ID.

Some implementations may keep auxiliary metadata or shadow keys for events/expiration. Therefore, do not query internal keys by hard-coded names to conclude the old session still exists. Use repository APIs and HTTP request behavior as evidence.

If a request with the old cookie still authenticates, check:

- Whether the test accidentally reused a cookie jar updated to the new ID.
- Whether `SessionRepositoryFilter` is truly registered before the Spring Security filter chain.
- Whether another local session store is being used.
- Whether a custom `SessionAuthenticationStrategy` is actually invoked.
- Whether a custom login filter bypasses session fixation protection.
- Whether a cache or reverse proxy is mistakenly injecting a cookie.

## 12. Verifying Logout After ID Rotation

Logout must revoke the new session. Deleting the cookie in the browser does not prove the server-side session was deleted.

Test:

1. Create a pre-auth session.
2. Log in and obtain `newId`.
3. Send a logout request with the new cookie.
4. Verify the response expires the cookie per the resolver.
5. Verify the repository no longer holds a session for `newId`.
6. Send protected requests with both the old cookie and the new cookie; neither may restore `Authentication`.

If the logout endpoint uses POST and CSRF is enabled, send the CSRF token per configuration. Do not disable CSRF in integration tests just to make the logout request easier.

If the application supports logging out all devices, test the principal index/session registry separately. Rotating the ID after login only addresses fixation for the current session; it does not automatically revoke other sessions of the same principal.

## 13. Testing Failed Logins

Session fixation protection is typically applied after successful authentication. A wrong login attempt must not create a valid `Authentication` or grant access to protected resources.

Tests should verify:

- A wrong password returns login failure per configuration.
- Subsequent requests remain unauthenticated.
- No valid `SecurityContext` is stored for the principal.
- The application does not accidentally turn the pre-auth session into an authenticated one.
- If the session ID changes due to another policy, the test still verifies the new ID carries no `Authentication`.

Do not assert that every implementation must keep the exact same ID after a failed login; custom failure handlers or session policies may create or delete sessions. What must be guaranteed is that no authenticated access is granted and no session state leaks.

## 14. Logging In via a Custom Authentication Filter

Standard Spring Security form login integrates with `SessionAuthenticationStrategy`. If an application writes a custom authentication filter or login endpoint, ensure the success flow still invokes the proper strategy.

A common mistake is:

1. A custom controller verifies username/password.
2. The controller manually builds an `Authentication`.
3. The controller manually populates `SecurityContextHolder`.
4. The controller returns success without invoking the session authentication strategy or saving the context via the proper mechanism.

As a result, `Authentication` may exist on the current thread while the session ID fails to rotate or `SecurityContext` is not persisted for the next request.

For custom authentication, integrate using the Spring Security mechanism supported by your version. Ensure:

- `SessionAuthenticationStrategy` is called after successful authentication.
- Session fixation protection is applied.
- `SecurityContext` is saved using the appropriate repository.
- The response issues a new ID.
- Subsequent requests restore the right `Authentication`.

Do not write custom ID rotation logic alongside Spring Security's strategy; two mechanisms can trigger multiple rotations, drop attributes, or emit inconsistent cookies.

## 15. Testing with Spring Session Redis or JDBC

To verify real integration, tests must use the corresponding repository:

- Redis: start a Redis test instance/container and enable the same Spring Session Redis configuration the application uses.
- JDBC: use a test database, the version-appropriate Spring Session schema, and proper transactions.
- Custom repository: use the real implementation with an isolated test store.

Do not mock `SessionRepository` in tests intended to prove the old ID is deleted and the new ID is saved. Mocks are only suitable for unit testing isolated service or filter logic.

With Redis/JDBC, verify:

- The new session can be read from the repository after login.
- The old ID is no longer readable.
- Attributes and `SecurityContext` serialize/deserialize properly.
- TTL is preserved or reset per the session lifecycle.
- The principal index is updated if the repository supports it.
- Requests from another node can use the new ID.

Do not rely on internal Redis key names or raw SQL when repository APIs already provide the evidence. If storage-level checks are needed, use the exact schema/key format of your version and isolate test data.

## 16. Testing Across Multiple Instances

In multi-node deployments, the new session ID must work on every instance sharing the repository. The old ID must not be accepted on any node.

Scenario:

1. Pre-login request hits node A and creates `oldId`.
2. Successful login via node A returns `newId`.
3. Request with `newId` hits node B.
4. Node B restores the expected principal and session attributes per strategy.
5. Request with `oldId` hits node B.
6. Node B denies authentication.
7. Logout on node B.
8. Request with `newId` to node A is rejected.

Two-node tests must use two distinct application contexts or processes pointing to the same Redis/JDBC test store. Two clients calling the same singleton bean do not prove multi-node behavior.

Even if a load balancer uses sticky sessions, cross-node testing is still required because deployments, restarts, or failovers can route requests to another instance. Sticky routing does not replace a shared session repository.

## 17. Cookie Security and Limitations of Session ID Rotation

Session ID rotation only mitigates fixation risks. It does not replace:

- HTTPS/TLS to protect cookies in transit.
- `HttpOnly` to restrict JavaScript from reading cookies.
- `Secure` so cookies are only sent over HTTPS.
- `SameSite` tailored to application flows.
- CSRF protection for state-changing operations.
- XSS prevention and an appropriate Content Security Policy.
- Timeout, logout, and session revocation policies.
- Sufficient session ID entropy.

Never place session IDs in URLs, query strings, logs, analytics, or referrers. Never transmit cookies over untrusted channels.

After privilege elevation, password changes, or re-authentication, an application may require additional rotation or session revocation depending on its threat model. Use supported session/security mechanisms and avoid manually managing session IDs by overwriting cookies by hand.

## 18. Common Configuration and Integration Mistakes

- **Using STATELESS:** leaves no session state to verify rotation.
- **Not creating a pre-login session in tests:** fails to prove the ID actually changed.
- **Login request omits the old cookie:** the test accidentally creates an independent new session.
- **Checking only Set-Cookie:** does not prove the repository saved the new session.
- **Checking only the repository:** does not prove the browser received the new ID.
- **Not testing the old ID:** the old session might still be accessible.
- **Using none:** bypasses session fixation protection.
- **Choosing newSession while expecting all attributes kept:** contradicts the strategy's semantics.
- **Custom filter skips SessionAuthenticationStrategy:** authentication succeeds without rotating the ID.
- **SessionRepositoryFilter registered in the wrong order:** Spring Security may interact with the container session instead of Spring Session.
- **Hard-coding the wrong cookie name:** tests read the wrong cookie or miss the new cookie.
- **Testing only a single node:** misses another node still accepting the old ID.
- **Logging cookies/session IDs:** leaks bearer credentials.

## 19. Recommended Test Matrix

| Scenario | Primary Assertion |
| --- | --- |
| Pre-auth session | Session ID exists before login |
| Successful login | Post-login session ID differs from pre-login ID |
| Cookie/header rotation | Resolver emits new identifier |
| Authenticated request | New ID restores correct principal |
| Old ID request | Cannot access protected resource |
| Repository lookup | Old ID has no session; new ID exists |
| Attribute migration | Result matches changeSessionId/migrateSession/newSession |
| Failed login | No valid Authentication |
| Logout | New ID is invalidated and cookie is expired |
| Custom filter | Strategy is still invoked |
| Multi-instance | Node B accepts new ID and rejects old ID |
| Redis/JDBC integration | Persistence, serialization, and TTL behave correctly |

Include at least one integration test running through the real filter chain and real repository. Unit tests on individual strategies can supplement, but do not replace end-to-end tests.

## 20. Pre-Release Checklist

- [ ] The application uses session-based authentication for the flow under test.
- [ ] Session fixation protection is enabled and the strategy is explicitly defined.
- [ ] A pre-login session ID is created in tests.
- [ ] The login request sends back the exact old cookie/header.
- [ ] The login response issues a new session ID distinct from the old ID.
- [ ] Requests with the new ID restore `Authentication` properly.
- [ ] Requests with the old ID cannot access protected resources.
- [ ] The repository no longer holds a valid session for the old ID.
- [ ] Attributes are preserved or discarded per strategy.
- [ ] Custom authentication filters invoke `SessionAuthenticationStrategy`.
- [ ] `SessionRepositoryFilter` is registered in the proper order before Spring Security.
- [ ] Logout revokes the new session in the repository.
- [ ] Cookie name and flags match the actual resolver.
- [ ] Tests use a real Redis/JDBC repository when persistence verification is required.
- [ ] Cross-node tests exist if the application runs multiple instances.
- [ ] Session IDs, cookie values, and tokens are never logged.

## 21. Knowledge Self-Check

You have mastered this lesson if you can answer:

- How does session fixation differ from session hijacking?
- Why must a pre-login session be created to test rotation?
- When is `SessionAuthenticationStrategy` invoked?
- How does `changeSessionId` differ from `migrateSession` and `newSession` regarding attribute preservation?
- How does `SessionRepositoryFilter` help Spring Security rotate IDs in Spring Session?
- Why must both the cookie/header and repository state be verified?
- How do you prove the old ID no longer grants access?
- What must a custom authentication filter do to avoid bypassing session fixation protection?
- Why test ID rotation across two instances sharing a repository?
- Which attack types does session ID rotation not protect against?

Upon successful login, an application must transition to a new session identity according to the selected session fixation strategy. With Spring Session, ID rotation flows through the request wrapper and repository so the new ID is persisted, the old ID no longer authenticates, and the resolver issues the new identifier to the client. A solid test starts with an actual pre-auth session, sends the old cookie in the login request, and verifies the new ID, `Authentication`, attributes, repository state, old-ID rejection, and logout across both the HTTP layer and shared storage.
