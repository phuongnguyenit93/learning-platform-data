# Do Not Disable CSRF Just to Make a Test Pass

When an HTTP test receives `403 Forbidden` due to a missing CSRF token, the right fix is usually to **supply the token in the test request** or fix an inaccurate test precondition. Disabling CSRF so the assertion turns into `200`/`204` can make the test pass, but at the cost of removing the exact protection layer the test ought to verify.

In the **Spring Security Testing** module, `MockMvc`, `WebTestClient`, `@WithMockUser`, and CSRF helpers let you simulate permitted or rejected requests. This lesson teaches how to diagnose test failures, preserve security policies, separate positive from negative tests, and configure exemptions only when the authentication architecture genuinely demands them.

## 1. Why shouldn't you disable CSRF to fix a test?

CSRF protects state-changing endpoints against forged requests when browsers automatically send credentials, typically session cookies. When a chain enables CSRF, protected requests require a valid token. If a test sends `POST` without a token, `CsrfFilter` rejects the request before the controller executes.

Example initial test:

~~~java
mockMvc.perform(post("/profile"))
    .andExpect(status().isNoContent());
~~~

If `POST /profile` requires CSRF, the request above lacks a token and typically receives `403`. Disabling CSRF in configuration so the test gets `204` alters the application's security policy. The test no longer proves the endpoint is protected; it only proves the controller runs when the CSRF filter is absent.

Fixes that can mask bugs:

- Calling `csrf.disable()` in shared configuration just to make tests pass.
- Adding a test configuration that replaces `SecurityFilterChain` with a chain lacking CSRF.
- Using `@AutoConfigureMockMvc(addFilters = false)` to skip all servlet filters.
- Building `MockMvc` via `standaloneSetup(controller)` without integrating Spring Security.
- Deleting the `403` assertion or changing the expected status without understanding where the request was rejected.

Each of these shortcuts can strip the test of its ability to verify real security. Determine what the test is meant to prove before modifying requests or configuration.

## 2. Classify the test before adding a CSRF token

Not every request should carry a token. Identify the test type first:

| Test type | Should send token? | What to prove |
| --- | --- | --- |
| Valid request to a CSRF-protected endpoint | Yes, valid token | Request passes CSRF and continues to authentication, authorization, and business logic. |
| Missing-token request | No | Server rejects the protected request. |
| Invalid-token request | Yes, invalid token | Server rejects mismatched values. |
| Intentionally CSRF-exempt endpoint | No | Request passes CSRF yet still passes its dedicated protection mechanism. |
| Safe HTTP method under default matcher | Usually no | Not blocked by CSRF; handler must still have read-only semantics. |

A positive test for a state-changing operation should send a valid token. A negative test checking CSRF must intentionally omit the token or send an invalid token. Never add tokens mechanically to every request, as doing so erases negative test cases.

## 3. Fix MockMvc tests with `csrf()` for the right purpose

For Servlet, Spring Security Test provides `csrf()` as a `RequestPostProcessor`. Attach it to a request via `.with(csrf())`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ProfileSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "lan", roles = "USER")
    void updateProfile_withValidCsrfToken_succeeds() throws Exception {
        mockMvc.perform(post("/profile")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }
}
~~~

`@WithMockUser` configures identity and authorities in `SecurityContext`; it **does not automatically add a CSRF token**. `csrf()` handles the token part; the two tools address two independent requirements.

If the application expects the token in a header, use:

~~~java
mockMvc.perform(post("/profile")
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
~~~

If testing an invalid token:

~~~java
mockMvc.perform(post("/profile")
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());
~~~

Do not add `.with(csrf())` to a missing-token or invalid-token test case. Every test must preserve its true intent.

## 4. Keep all three control cases: missing, valid, and invalid

A small yet meaningful test suite should verify all three cases on the same endpoint:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ProfileCsrfTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "lan", roles = "USER")
    void missingToken_isForbidden() throws Exception {
        mockMvc.perform(post("/profile"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "lan", roles = "USER")
    void validToken_allowsRequest() throws Exception {
        mockMvc.perform(post("/profile").with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(username = "lan", roles = "USER")
    void invalidToken_isForbidden() throws Exception {
        mockMvc.perform(post("/profile")
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }
}
~~~

All three cases use the same user, method, and path; only the token state changes. If the valid-token case still returns `403`, inspect permissions, matchers, the filter chain, and the controller before blaming CSRF.

For data-writing operations, also verify the service is not invoked or data stays unchanged in the two negative cases. A `403` status alone does not prove the request caused no side effects at another layer.

## 5. If the test still returns 403 after adding `csrf()`

A request with a valid token can still be rejected by authentication, authorization, validation, or another filter. Check in order:

1. **Right filter chain:** does the URL match `securityMatcher` and `@Order` as expected?
2. **CSRF matcher:** does the request actually need a token? Are there custom matchers or repository/request handlers?
3. **Filters running:** is MockMvc configured with Spring Security?
4. **Identity:** did `@WithMockUser` or `user()` set the right user?
5. **Permissions:** `hasRole("EDITOR")` requires `ROLE_EDITOR`; `hasAuthority("reports:write")` requires the exact `reports:write` authority.
6. **Request:** are path, method, content type, body, and validation valid?
7. **Response handler:** does a custom `AccessDeniedHandler`, `AuthenticationEntryPoint`, or exception handler customize status/body?

Example test for a user lacking a role:

~~~java
@Test
@WithMockUser(username = "viewer", roles = "VIEWER")
void viewerWithValidToken_isForbiddenByAuthorization() throws Exception {
    mockMvc.perform(post("/reports").with(csrf()))
        .andExpect(status().isForbidden());
}
~~~

Here the token is valid, but the user lacks the role. Adding or changing the token cannot grant the `EDITOR` role to the user. Adjust the test user if aiming for a permitted case, or keep this test if aiming to verify authorization.

## 6. Ensure MockMvc actually runs Spring Security

With Spring Boot, the standard approach is:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityIntegrationTest {
    @Autowired
    MockMvc mockMvc;
}
~~~

If building MockMvc manually from the application context:

~~~java
MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(context)
    .apply(springSecurity())
    .build();
~~~

Import `SecurityMockMvcConfigurers.springSecurity`. This setup wires the Spring Security filter chain into MockMvc.

Watch out for configurations that accidentally omit filters:

- `@AutoConfigureMockMvc(addFilters = false)` disables filter registration for MockMvc.
- `standaloneSetup(controller)` does not automatically load the application's full filter chain.
- `@WebMvcTest` loads only part of the context; you may need to import the real security configuration into the slice test.
- A `@TestConfiguration` declaring a new `SecurityFilterChain` can override the policy the test relies on.

If a test is meant to prove production configuration, load the corresponding chain and verify request matchers. Do not create a weaker chain just to let tests pass.

## 7. Do not use a test profile to silently disable CSRF

A configuration like the following makes tests easy to pass:

~~~java
@Profile("test")
@Bean
SecurityFilterChain testSecurity(HttpSecurity http) throws Exception {
    http.csrf(csrf -> csrf.disable());
    http.authorizeHttpRequests(auth -> auth.anyRequest().permitAll());
    return http.build();
}
~~~

However, if tests are used to verify security policies, this configuration renders assertions unrepresentative of the chain under test. A test running under the `test` profile with CSRF disabled does not prove the application running under its real configuration will reject requests missing tokens.

Distinguish the two goals:

- **Pure controller logic tests:** can use unit tests invoking the service/controller directly without claiming to test Spring Security.
- **Security integration tests:** must load the filter chain configuration being verified, including CSRF and authorization.

Never use a weaker test configuration and name tests as if they had verified CSRF.

## 8. When may CSRF be exempted or disabled?

There are cases where the architecture allows exempting a scope of requests from CSRF, such as signature-verified server-to-server webhooks or Bearer-token APIs that do not use browser-sent credentials. In those cases, the decision must rest on the actual authentication model, not on a test encountering `403`.

Distinguish:

| Configuration | Effect |
| --- | --- |
| `csrf.ignoringRequestMatchers("/webhooks/**")` | Exempts requests matching the matcher from CSRF in the current chain. |
| `permitAll()` | Removes authorization/login requirements for that request; CSRF may still be enforced. |
| `csrf.disable()` | Disables CSRF across the entire configured chain. |

If only webhooks need an exemption, constrain the matcher by required path and method. Then test:

- Webhooks without a token but with a valid signature are processed.
- Webhooks with an invalid signature are rejected and do not invoke the service.
- Web endpoints using session cookies outside the exemption still require a token.
- Similar paths outside the exemption remain protected by CSRF.

Do not disable CSRF for the entire web chain just because one integration endpoint needs to accept tokenless requests. If a separate API chain is designed without cookies/session credentials and uses Bearer tokens in the `Authorization` header, it may have its own CSRF policy; tests must verify that specific chain and confirm tokens are not automatically sent by browsers.

## 9. With WebTestClient, add tokens using the Reactive API

WebFlux applications use `SecurityWebFilterChain` and `WebTestClient`. Here `csrf()` is a `WebTestClient` mutator, not MockMvc's `RequestPostProcessor`:

~~~java
webTestClient
    .mutateWith(mockUser("lan"))
    .mutateWith(csrf())
    .post()
    .uri("/profile")
    .exchange()
    .expectStatus().isNoContent();
~~~

Negative test missing a token:

~~~java
webTestClient
    .mutateWith(mockUser("lan"))
    .post()
    .uri("/profile")
    .exchange()
    .expectStatus().isForbidden();
~~~

Ensure the client is configured with Spring Security integration. If the test connects to a live server, verify tokens/cookies issued and sent back according to `ServerCsrfTokenRepository` and the Reactive request handler. Do not use `csrf().useInvalidToken()` or `asHeader()` from the Servlet API on `WebTestClient`.

## 10. A practical diagnostic workflow

When a test unexpectedly receives `403`, follow this workflow:

1. Read the test to determine whether it is a positive or negative request.
2. Identify whether the endpoint matches the CSRF matcher and which chain is selected.
3. If it is a positive request, add a valid token using the helper matching your application type.
4. Keeping the user and request unchanged, run control tests with missing/invalid tokens to confirm CSRF actually works.
5. If a valid token is still rejected, check authentication and authorities.
6. Check service invocations or data state to see whether the request reached business logic.
7. Only modify CSRF configuration when the endpoint's security policy genuinely needs to change; add tests covering both exempted and protected scopes.

Do not fix a test by deleting assertions or broadening user permissions before knowing what the test is meant to prove. If the test checks an unauthorized user, keep the user unauthorized and supply a valid token; if the test checks CSRF, use an authorized user to isolate the CSRF layer.

## 11. Fix selection table by root cause

| Root cause | Appropriate fix |
| --- | --- |
| Valid request missing token in MockMvc | Add `.with(csrf())`. |
| Client sends token in a header | Use `.with(csrf().asHeader())` in MockMvc. |
| Test intentionally checks missing token | Keep request without a token and assert rejection. |
| Test intentionally checks invalid token | Use `.with(csrf().useInvalidToken())` in MockMvc. |
| User lacks permissions | Grant the right role/authority for positive cases; keep insufficient permissions for negative authorization cases. |
| User is unauthenticated | Configure valid authentication if the test does not target authentication; otherwise assert the corresponding entry point. |
| Filters not running in MockMvc | Apply `springSecurity()` or use `@AutoConfigureMockMvc` with filters enabled. |
| Endpoint truly CSRF-exempt | Configure a narrow matcher and test endpoints inside and outside the exemption. |
| HTTP integration test | Fetch token from a real response, retain cookie/session, and resend the token. |

## Practice exercise

A `POST /orders` test receives `403`, even though the goal is to verify that a `CUSTOMER` user can place an order. Complete the following:

1. Keep the security configuration intact and confirm the endpoint requires CSRF.
2. Add `@WithMockUser(roles = "CUSTOMER")` and `.with(csrf())` to the valid request.
3. Write a second test with the same user but no token; expect rejection.
4. Write a third test with an invalid token via `csrf().useInvalidToken()`; expect rejection.
5. Write a test where the user has only `VIEWER` with a valid token; expect rejection due to authorization.
6. Verify the order service is not called in the negative cases.

**Self-check:** If you only added `csrf.disable()` so the first test passes, which of the three negative CSRF-related tests would still prove CSRF works? None; the filter was removed from the policy under test.

## Key Takeaways

Do not disable CSRF just to make a test pass. For valid requests, send tokens using the helper matching your application type; for negative requests, keep tokens missing or invalid to verify the rejection branch. When a valid token still receives `403`, check permissions, authentication, matchers, and the filter chain. Only exempt or disable CSRF when the endpoint's authentication model truly requires it, constrain the scope clearly, and maintain regression tests for both exempted and protected requests.
