# CSRF-Exempt Endpoints and the Limits of Exemptions

Some endpoints must receive requests from external systems or from clients that do not use browser session cookies. In those cases, an application can **exempt a clearly defined scope of requests from CSRF checks**. With Spring Security Servlet, the common configuration is **csrf.ignoringRequestMatchers(...)**. However, exempting CSRF only skips one check in the filter chain; the endpoint still needs appropriate authentication, origin verification, and business protections.

This lesson in the **Spring Security Testing** module shows how to choose endpoints to exempt, scope exemptions by path/method, distinguish **ignoringRequestMatchers**, **permitAll()**, and **csrf.disable()**, and verify them with MockMvc. The final section compares the equivalent approach in Reactive applications and the boundaries to maintain when designing webhooks/APIs.

## 1. When can an endpoint be exempted from CSRF?

CSRF is primarily a risk when a browser automatically attaches credentials, such as a session cookie, to a request that another website can trigger. A CSRF token helps the server confirm that a state-changing request carries a valid token tied to the user's context.

An endpoint may need a CSRF exemption when the integration protocol already has its own request verification mechanism and does not rely on credentials automatically sent by the browser. For example:

- **Server-to-server webhooks:** a provider sends events to an application endpoint; the application verifies an HMAC or asymmetric signature over the request payload.
- **Callbacks from trusted systems:** requests are authenticated via signatures, mTLS, or an explicitly designed server-to-server credential mechanism.
- **APIs using Bearer tokens in the Authorization header:** clients explicitly attach an access token in the header and the server does not use browser session cookies to authenticate that endpoint. You must evaluate how the token is actually stored and transmitted.

This is not an automatic exemption list. If an API uses cookies for authentication, or a browser automatically sends credentials when calling the endpoint, CSRF risk can still exist. Simply naming an endpoint /api/**, /webhook/**, or calling it "stateless" does not inherently make it safe against CSRF.

### Cases that normally should not be exempted

- Web forms updating profiles, addresses, or passwords using session cookies: keep CSRF enabled.
- Administrative or internal endpoints still accessed via session cookies: still require CSRF.
- Endpoints with **permitAll()** that receive browser requests: may still require CSRF.
- Read-only endpoints using safe HTTP methods: the default matcher already does not require a token; do not create a special exemption just to let GET pass.

In particular, never design a state-changing operation as GET on the grounds that "GET does not need CSRF." GET must remain safe according to HTTP semantics: no creating transactions, deleting data, updating state, or triggering side-effectful tasks.

## 2. Three very different configurations

| Configuration | Scope of effect | What is still checked? |
| --- | --- | --- |
| **csrf.ignoringRequestMatchers("/webhooks/**")** | Skips CSRF checks for requests matching the matcher in the configured chain | Authentication, authorization, other filters, webhook signatures, validation, and business logic still run. |
| **authorizeHttpRequests(...permitAll())** | Allows requests past authorization rules without requiring a logged-in user | CSRF is still checked if the request matches the CSRF matcher. |
| **csrf.disable()** | Disables CSRF for the entire configured chain | Other mechanisms still run, but the chain no longer provides CSRF protection for its endpoints. |

For example, these two configurations are **not equivalent**:

~~~java
// Exempt only the webhook path from CSRF.
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/**"));
~~~

~~~java
// Disable CSRF across this entire SecurityFilterChain.
http.csrf(csrf -> csrf.disable());
~~~

Only use **csrf.disable()** when you have explicitly decided the entire chain does not need CSRF protection under its authentication model. Never disable CSRF application-wide just to make one webhook work.

Another common point of confusion:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/submit").permitAll());
~~~

A POST /public/submit request still requires a token if CSRF is enabled and the CSRF matcher requires protection. **permitAll()** does not grant a CSRF exemption.

## 3. Scoping exemptions with specific matchers

Servlet example with webhooks under /webhooks/**:

~~~java
@Configuration
@EnableWebSecurity
class IntegrationSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(csrf -> csrf
                .ignoringRequestMatchers("/webhooks/**"))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/webhooks/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}
~~~

In this example, any request path matching /webhooks/** bypasses CSRF checks in this chain. Other requests continue using the default policy. The **permitAll()** rule only lets webhooks pass authorization without logging in; the endpoint must still verify the provider's signature or credentials itself.

### Exemptions by path and method

The /webhooks/** pattern exempts **every HTTP method** on matching paths from CSRF, not just POST. If you only want to exempt a specific method, use a **RequestMatcher** that expresses both method and path:

~~~java
RequestMatcher webhookPost = request ->
    "POST".equals(request.getMethod())
        && request.getServletPath().startsWith("/webhooks/");

http.csrf(csrf -> csrf
    .ignoringRequestMatchers(webhookPost));
~~~

The illustrative matcher above matches POST under servlet paths starting with /webhooks/. Adjust it according to your context path, servlet mapping, and application routing. If the webhook needs PUT or a specific exact path, declare that explicitly instead of widening the exemption to all methods.

For critical paths, create explicit matchers and test the boundaries:

| Request | Matches /webhooks/** exemption? | CSRF |
| --- | --- | --- |
| POST /webhooks/events | Yes | Skipped in the configured chain. |
| PUT /webhooks/events/42 | Yes | Skipped if matcher does not restrict method. |
| POST /profile/update | No | Still requires token per default matcher. |
| POST /webhook/events | No | Still requires token; path is not /webhooks/**. |
| POST /webhooks-admin/events | No | Does not match path segment /webhooks/. |

Do not rely on similar names or broad prefixes like /web*. An overly broad matcher can unintentionally exempt state-changing endpoints from CSRF, especially when the team later adds new endpoints under the same prefix.

## 4. Protecting webhooks after exempting CSRF

Webhooks typically need to receive requests without an application session cookie or CSRF token. However, a CSRF exemption **does not authenticate the sender**. If an endpoint has only **permitAll()** and processes any incoming payload, any client that knows the URL can forge events.

A webhook design should check at least:

1. **Signature:** verify the signature over the raw request body using the secret or public key registered with the provider.
2. **Payload integrity:** the signature must be verified over the exact received body bytes; avoid parsing and re-serializing before verification if the protocol requires raw bytes.
3. **Timestamp and replay protection:** check that timestamps fall within an allowed window; store event IDs or nonces to prevent duplicate processing.
4. **Origin and transport:** HTTPS; optionally verify mTLS or an IP allowlist as an additional layer if the provider uses stable IP ranges.
5. **Idempotency:** redelivering the same event must not cause duplicate side effects.
6. **Resource limits:** cap body size, rate, processing time, and retry counts.
7. **Observability:** log event ID, verification outcome, and correlation ID; never log secrets, sensitive signatures, or unnecessary personal data.

An IP allowlist or a secret-named header should not be the sole verification mechanism. Signatures must be verified using the exact algorithm and canonicalization specified by the provider's protocol documentation.

Example controller calling a signature verifier component:

~~~java
@RestController
class WebhookController {

    private final WebhookVerifier verifier;
    private final WebhookService webhookService;

    WebhookController(
            WebhookVerifier verifier,
            WebhookService webhookService) {
        this.verifier = verifier;
        this.webhookService = webhookService;
    }

    @PostMapping(
        path = "/webhooks/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<Void> receive(
            @RequestHeader("X-Webhook-Signature") String signature,
            @RequestBody byte[] rawBody) {

        if (!verifier.isValid(rawBody, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        webhookService.process(rawBody);
        return ResponseEntity.accepted().build();
    }
}
~~~

This illustrates responsibility boundaries; how raw bodies are read, payloads parsed, and HMAC, timestamps, and replay protection verified must follow the real webhook protocol. Do not invent signature formats or hash algorithms. A CSRF-exempt endpoint must still reject invalid signatures and avoid invoking business services.

## 5. Testing exemptions with MockMvc

Suppose the application has:

- POST /webhooks/events: CSRF-exempt, public at authorization, controller returns 202 Accepted if signature is valid.
- POST /profile/update: requires an authenticated user and CSRF.
- POST /public/submit: public via **permitAll()** but **not** CSRF-exempt.

Tests require **spring-security-test** and MockMvc configured to run the real filter chain:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CsrfExemptionTest {

    @Autowired
    MockMvc mockMvc;
}
~~~

### Webhook within exemption scope: no token needed

~~~java
@Test
void webhookWithoutCsrfToken_reachesSignatureVerification() throws Exception {
    mockMvc.perform(post("/webhooks/events")
            .contentType(MediaType.APPLICATION_JSON)
            .header("X-Webhook-Signature", "valid-test-signature")
            .content("{\"eventId\":\"evt-100\"}"))
        .andExpect(status().isAccepted());
}
~~~

The test assumes the verifier is configured to accept the test signature. It proves the request is not blocked by CsrfFilter when missing a token and proceeds to verification logic. In real systems, mock the verifier or use a valid test signature matching the implementation.

### Webhook with invalid signature is still rejected

~~~java
@Test
void webhookWithInvalidSignature_isRejected() throws Exception {
    mockMvc.perform(post("/webhooks/events")
            .contentType(MediaType.APPLICATION_JSON)
            .header("X-Webhook-Signature", "invalid-signature")
            .content("{\"eventId\":\"evt-101\"}"))
        .andExpect(status().isUnauthorized());
}
~~~

The 401 result here comes from the illustrative webhook verification logic, not CSRF. Verify that the business service is not invoked when the signature is invalid.

### Requests outside exemption scope still require a token

~~~java
@Test
@WithMockUser
void profileUpdateWithoutToken_isForbidden() throws Exception {
    mockMvc.perform(post("/profile/update"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser
void profileUpdateWithToken_isAllowedByCsrf() throws Exception {
    mockMvc.perform(post("/profile/update").with(csrf()))
        .andExpect(status().isNoContent());
}
~~~

These two control cases show that the webhook exemption does not alter CSRF on other URLs.

### permitAll does not exempt CSRF

~~~java
@Test
void publicPostWithoutToken_isForbidden() throws Exception {
    mockMvc.perform(post("/public/submit"))
        .andExpect(status().isForbidden());
}

@Test
void publicPostWithToken_passesCsrf() throws Exception {
    mockMvc.perform(post("/public/submit").with(csrf()))
        .andExpect(status().isAccepted());
}
~~~

A public endpoint does not require login yet remains subject to CSRF. **permitAll()** only removes the authentication/authorization requirement for that request; it does not change the CSRF matcher.

### Similar path that is not exempted

If a handler exists for POST /webhook/events (singular), test it without a token to confirm the /webhooks/** matcher does not accidentally cover it:

~~~java
@Test
void singularWebhookPath_isNotExempt() throws Exception {
    mockMvc.perform(post("/webhook/events"))
        .andExpect(status().isForbidden());
}
~~~

The tests above assume matching handlers and configurations exist. When an endpoint has no mapping, a 404/405 response cannot prove the CSRF matcher worked as intended; create a test handler or verify the request is blocked before MVC using an appropriate setup.

## 6. Test matrix for exemptions

| Request | Token provided? | Expected result | What is proved |
| --- | --- | --- | --- |
| POST /webhooks/events, valid signature | No | 202 | Request matches CSRF exemption and passes signature check. |
| POST /webhooks/events, invalid signature | No | 401 in example | CSRF exemption does not bypass webhook verification. |
| POST /profile/update | No | 403 | Endpoints outside exemption remain protected. |
| POST /profile/update | Valid | 204 in example | Valid token is accepted. |
| POST /public/submit with permitAll() | No | 403 | Public access does not mean CSRF-exempt. |
| POST /public/submit with permitAll() | Valid | 202 in example | Request passes CSRF and public authorization. |
| POST /webhook/events | No | 403 if handler exists and chain requires CSRF | Exemption matcher has accurate path boundaries. |

When writing tests, verify side effects as well:

- Webhook with invalid signature: verifier rejects, webhookService is not called.
- Profile request missing token: profile update controller/service is not called.
- Valid request: service is called once with expected payload.

Do not assert only status codes, because response handlers can alter status codes and bodies.

## 7. Multiple SecurityFilterChains: exemptions apply only within their own chain

Applications may declare multiple SecurityFilterChain beans, such as API and web chains with different policies:

~~~java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .csrf(csrf -> csrf.disable())
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()));

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    http
        .csrf(Customizer.withDefaults())
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .formLogin(Customizer.withDefaults());

    return http.build();
}
~~~

This example merely illustrates an API chain matching /api/** processed first and a subsequent web chain using default CSRF. The first chain whose matcher matches is selected; configurations from later chains are not merged into the selected chain.

That means:

- csrf.disable() in the API chain does not disable CSRF in the web chain.
- ignoringRequestMatchers(...) in one chain does not create an exemption in another chain.
- If the first chain's matcher is too broad, requests can hit the wrong chain and receive an unintended policy.
- Test a representative URL for each chain, with and without tokens if that chain enables CSRF.

Never infer security policy solely from URL prefixes or bean names; inspect securityMatcher, @Order, and actual requests.

## 8. Limits and risks of exemptions

| Risk | Why it is dangerous | How to mitigate |
| --- | --- | --- |
| Overly broad matcher | Unintentionally exempts multiple state-changing endpoints from CSRF | Use specific paths, restrict methods, and test similar paths. |
| Using only permitAll() | Public endpoints can still receive CSRF requests from browsers | Keep CSRF if using cookies/sessions; clarify credential model. |
| Disabling CSRF for entire chain | Other web/session pages in the chain lose protection | Disable only for chains with matching auth design and narrow URL scope. |
| Webhook without signature check | Attackers can forge events | Verify signature, timestamp, replay, and idempotency. |
| IP allowlist as sole defense | IPs can change, be shared, or be misconfigured | Use strong signatures/credentials; keep IP as an extra layer only. |
| Side effects before verification | Forged payloads can mutate data before rejection | Verify completely before calling processing services. |
| Skipping boundary path tests | Exemptions may accidentally cover newly added URLs | Test paths both inside and outside the matcher. |
| Assuming stateless APIs are always CSRF-free | Tokens may be stored in cookies or browser sends credentials automatically | Evaluate actual credential transport. |

A webhook that does not require CSRF still needs protection against spoofing, replay, and resource abuse. Exempting CSRF is not "marking an endpoint as trusted"; it only states that one specific mechanism is not applied to requests matching the matcher.

## 9. Comparison with WebFlux/Reactive

In Reactive applications, security configuration uses SecurityWebFilterChain and ServerHttpSecurity; Servlet's HttpSecurity or ignoringRequestMatchers(...) are not used. Reactive CSRF uses ServerWebExchangeMatcher to determine which requests require protection.

When exempting a webhook, design the Reactive matcher so that:

- Safe methods continue following the default CSRF policy.
- Webhook requests are excluded from the set of requests requiring CSRF.
- Remaining state-changing requests still require a token.

The matcher should compose with the default rule or preserve the exclusion of safe methods itself. Do not write a matcher saying "all requests except webhook" that accidentally forces GET requests to carry a token.

Reactive tests use WebTestClient wired with Spring Security:

~~~java
webTestClient
    .post()
    .uri("/webhooks/events")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(payload)
    .exchange()
    .expectStatus().isAccepted();
~~~

For a CSRF-exempt endpoint, the request does not need the csrf() mutator. To test Reactive endpoints that remain protected, use mutateWith(csrf()) for the valid case and no token for the negative case. Actual matcher configuration and behavior must be verified in the application's SecurityWebFilterChain.

## 10. Checklist before adding a CSRF exemption

- [ ] Determine whether the endpoint actually receives automatic browser credentials.
- [ ] Identify the alternative request authentication protocol (signature, mTLS, Bearer token, etc.).
- [ ] Restrict the matcher to necessary paths and methods.
- [ ] Do not confuse permitAll() with a CSRF exemption.
- [ ] Do not disable CSRF for the entire chain just to accommodate a single webhook.
- [ ] Verify the webhook signature before any side effects.
- [ ] Include tests without a token for requests inside the exemption scope.
- [ ] Include tests verifying requests outside the exemption scope are rejected when missing a token.
- [ ] Include tests with invalid signatures verifying the service is not invoked.
- [ ] Inspect all SecurityFilterChain beans and @Order ordering.
- [ ] With WebFlux, use the appropriate Reactive matcher and WebTestClient API.

## Practice exercise

An application receives callbacks at POST /integrations/payments/events. The team wants to exempt the callback from CSRF because the provider signs an HMAC over the raw body. Pages under /account/** use session cookies and still require CSRF.

Propose configuration and tests to prove:

1. A callback with a valid signature needs no CSRF token and is processed.
2. A callback with an invalid signature does not invoke the service.
3. POST /account/email without a token is rejected.
4. POST /account/email with a valid token proceeds if the user is authorized.
5. POST /integrations/payments-admin/events is not accidentally exempted when the matcher targets only the chosen callback path.

**Self-check:** If you add permitAll() for the callback while forgetting ignoringRequestMatchers(...), does the callback still require CSRF? Yes. If you exempt CSRF without verifying the HMAC, forged requests can trigger unauthorized event processing; therefore, the exemption must be paired with its own verification mechanism.

## Key Takeaways

Only exempt CSRF for clearly scoped requests that have an appropriate alternative authentication model. **ignoringRequestMatchers(...)** skips CSRF for a matcher within one chain; **permitAll()** affects only authorization; **csrf.disable()** disables CSRF across the entire chain. Constrain paths/methods, test exemption boundaries, and verify webhooks with signatures or suitable credentials. Other filters, authorization, and business rules must still be tested.
