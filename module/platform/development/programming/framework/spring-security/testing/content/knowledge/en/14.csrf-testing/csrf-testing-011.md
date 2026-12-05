# Deferred or Masked CSRF Tokens by Version and Configuration

When testing CSRF, the token value visible in HTML, JSON, or cookies is not always identical to the value stored by the repository. Modern versions of Spring Security can **defer loading/creating the token** until a component actually needs it, while also **XOR-masking the token** when rendered into response bodies to mitigate BREACH attacks. Consequently, a test that simply reads the token from the session and sends it back may fail to accurately simulate a real client.

This lesson explains three concepts that must be kept distinct:

- **Deferred token:** the token is represented by a supplier and only loaded/generated when needed.
- **XOR/BREACH masking:** the value placed in the request attribute or rendered to the client may be masked differently from the raw token in the repository.
- **Request handler:** the component determining how the token is exposed to views and how the value submitted by the client is resolved.

We will examine the impact of versions and configuration, how to test with MockMvc and real HTTP, and the case where an SPA reads a raw token from a cookie and sends it in a header. This content belongs to **Spring Security Testing**: the goal is to test the token flow properly on Servlet applications while recognizing the boundary with WebFlux.

## 1. Distinguishing raw token, rendered token, and client-submitted token

A CSRF token can pass through multiple representations:

| Form | Meaning |
| --- | --- |
| **Raw token (repository token)** | The value that `CsrfTokenRepository` stores or loads, for example in the HTTP session or a cookie. |
| **Token exposed to the request/view** | The `CsrfToken` value that the request handler places on the request attribute for controllers/templates to access. This value may be XOR-masked. |
| **Client-submitted token** | The parameter or header the browser sends in a state-changing request. The request handler resolves this value before comparing it with the raw token. |

With the default XOR-based handler, the rendered token can change across responses even while the raw token in the repository remains constant. This is intentional behavior, not necessarily token rotation or a new session.

Do not compare a token string in HTML against a value read directly from the session/cookie and expect them to be identical. Test the token the exact way the client receives and returns it.

## 2. Deferred tokens: loading or creating only when needed

Under the deferred mechanism, the CSRF filter can work with a `CsrfToken` supplier instead of forcing the repository to load/create a token as soon as the request begins. When no component needs the token, the application can avoid creating unnecessary sessions or CSRF cookies.

General flow:

1. The request enters the security filter chain.
2. `CsrfFilter` receives a deferred object representing the token.
3. The request handler is invoked with the token supplier.
4. If the request requires CSRF validation, the filter needs the token for comparison.
5. If a controller/view accesses the token to render or return to the client, the supplier is invoked and the token is loaded/created.

This matters for read-only endpoints: a `GET` request that does not render a token may not trigger token/session creation. Conversely, a form page or bootstrap endpoint that accesses the token causes the repository to provide it.

Example bootstrap endpoint that explicitly materializes the token:

~~~java
@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfToken> csrf(CsrfToken csrfToken) {
        // Access token to materialize the deferred value.
        csrfToken.getToken();
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(csrfToken);
    }
}
~~~

This snippet illustrates Servlet MVC. When the response serializes `CsrfToken`, the client can receive `token`, `parameterName`, and `headerName`. With a session repository, the token is stored in the session; with a cookie repository, accessing the token can cause the response to emit the CSRF cookie.

There is no need to create a bootstrap endpoint if a server-rendered form already renders the token directly. Either way, responses containing tokens should avoid shared caching across users/sessions.

## 3. XOR masking and BREACH protection

BREACH is a class of HTTP compression side-channel attacks: an attacker can infer parts of a secret based on compressed response length changes when secret data and attacker-controlled data appear together. If a static CSRF token is repeatedly rendered inside compressed responses, the token can become an inference target.

XOR masking causes the rendered token value to vary using a random mask. Conceptually:

- The repository retains the raw token.
- The request handler generates a random mask and combines it with the token via XOR.
- The masked value is placed into the request attribute/view.
- When the client sends that value back, the handler uses the embedded mask in the value to recover the raw token before comparison.

This is **value masking upon rendering**, not encrypting the token as a standalone secret, nor does it replace HTTPS or protect against XSS. The client does not need to perform XOR itself; it simply sends back the exact value rendered by the server.

Illustrative HTML form example:

~~~html
<form method="post" action="/profile">
  <input type="text" name="displayName" value="Lan">
  <input type="hidden" name="_csrf" value="masked-token-rendered-by-server">
  <button type="submit">Save</button>
</form>
~~~

If the page is loaded twice, the hidden input value can differ due to a new mask, even though the raw token in the session stays the same. Both properly rendered values can be resolved and accepted by the handler within their respective contexts.

## 4. How versions and configuration affect behavior

Default behavior depends on the Spring Security version and configured components:

| Context | What to note |
| --- | --- |
| Older versions prior to default deferred/XOR | Tokens were typically loaded earlier and default rendering might not apply XOR masking. |
| Spring Security 5.8 | Newer APIs/behaviors were introduced to prepare for migration; check the exact config and migration guide for your patch version. |
| Spring Security 6.x | Deferred tokens and XOR-based request handling are key defaults to account for when upgrading. |
| Custom `CsrfTokenRequestHandler` | How tokens are exposed and headers/parameters are resolved may differ from defaults. |
| Custom `CsrfTokenRepository` | Where tokens are stored, when they are issued, and what data clients must keep can change. |

When upgrading Spring Security, do not check only that tests compile. Verify:

1. Is the current repository still the one used by the chain?
2. Which request handler is configured?
3. Is the token rendered for forms masked?
4. Does the SPA send a raw cookie token or a rendered token?
5. Do older tests that read tokens directly from the session/cookie still accurately simulate client requests?

Do not assume all 5.x versions share one identical behavior or that 6.x applications cannot be customized. Inspect actual dependency versions and the configuration of the chain under test.

## 5. MockMvc: testing the rendered token instead of injecting one

`.with(csrf())` generates a token for the test request, which works well for testing filter acceptance/rejection. However, when you want to test XOR masking and deferred tokens, fetch the token value from the actual bootstrap response or HTML and submit it back.

Suppose the application has these endpoints:

~~~java
@RestController
class CsrfController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfToken> csrf(CsrfToken token) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(token);
    }
}

@RestController
class ProfileController {

    @PostMapping("/profile")
    ResponseEntity<Void> update() {
        return ResponseEntity.noContent().build();
    }
}
~~~

With a chain using `HttpSessionCsrfTokenRepository` and the default XOR request handler, a test can do:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class XorCsrfTokenTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    @WithMockUser(username = "lan")
    void renderedTokenCanBeSentBack() throws Exception {
        MvcResult bootstrap = mockMvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) bootstrap.getRequest().getSession(false);
        JsonNode json = objectMapper.readTree(
            bootstrap.getResponse().getContentAsString());

        String token = json.get("token").asText();
        String parameterName = json.get("parameterName").asText();

        assertNotNull(session);
        assertFalse(token.isBlank());

        mockMvc.perform(post("/profile")
                .session(session)
                .param(parameterName, token))
            .andExpect(status().isNoContent());
    }
}
~~~

This test checks that the token exposed by the endpoint can be sent back in the same session. Do not use `csrf()` on the POST request because the goal is to test the value provided by the server.

### Two responses can have different rendered tokens

With XOR masking, the same raw token can be rendered into different masked values across two responses. A test can fetch the token twice in the same session and verify each rendered value is accepted:

~~~java
@Test
@WithMockUser(username = "lan")
void eachRenderedMaskedValueCanBeResolved() throws Exception {
    MvcResult first = mockMvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) first.getRequest().getSession(false);
    String firstToken = objectMapper.readTree(
        first.getResponse().getContentAsString())
        .get("token").asText();

    MvcResult second = mockMvc.perform(get("/csrf").session(session))
        .andExpect(status().isOk())
        .andReturn();
    String secondToken = objectMapper.readTree(
        second.getResponse().getContentAsString())
        .get("token").asText();

    assertNotEquals(firstToken, secondToken);

    mockMvc.perform(post("/profile")
            .session(session)
            .param("_csrf", firstToken))
        .andExpect(status().isNoContent());

    mockMvc.perform(post("/profile")
            .session(session)
            .param("_csrf", secondToken))
        .andExpect(status().isNoContent());
}
~~~

Comparing the two strings for inequality is only expected when the test actually uses an XOR handler that generates a fresh mask on each token exposure. If the application uses a non-masking handler, a different repository, or a custom request handler, do not apply that assertion. What must be ensured is that the token obtained from the response is resubmitted in the exact way the handler resolves.

## 6. Cookie repository and SPA: raw token differs from rendered token

An SPA commonly reads a CSRF cookie and sends the token in a header. With `CookieCsrfTokenRepository`, the default cookie is usually `XSRF-TOKEN` and the header is usually `X-XSRF-TOKEN`. However, when an XOR handler renders tokens, the raw cookie value can differ from the token rendered into the request attribute.

If the SPA sends the raw cookie value while the server tries to decode the header as an XOR-masked value, the request can be rejected. SPA configurations typically need a request handler that distinguishes:

- **Header:** accepts the raw token read by JavaScript from the cookie.
- **Parameter/form:** processes masked values via the XOR handler to protect rendered content.

An illustrative handler for Servlet:

~~~java
final class SpaCsrfTokenRequestHandler
        extends CsrfTokenRequestAttributeHandler {

    private final XorCsrfTokenRequestAttributeHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        this.xor.handle(request, response, csrfToken);
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String header = request.getHeader(csrfToken.getHeaderName());
        if (StringUtils.hasText(header)) {
            return super.resolveCsrfTokenValue(request, csrfToken);
        }
        return this.xor.resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

This handler forces token materialization during response handling and uses the XOR delegate for rendering. During resolution, a non-empty header is treated as a raw token; parameters fall back to the XOR delegate. Register it alongside the cookie repository:

~~~java
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()));
~~~

This is a pattern for SPAs, not a mandatory configuration for every application. Check the Spring Security guide for your exact version and how the client actually retrieves the token. If the client sends a masked value from HTML, it must not be treated as a raw cookie header.

### Testing raw cookie/header over real HTTP

With the cookie repository and SPA handler above, the test flow is:

1. Call the bootstrap endpoint using a cookie jar.
2. Read the `XSRF-TOKEN` cookie from the response.
3. Keep the same cookie jar and send the cookie value in the `X-XSRF-TOKEN` header.
4. Confirm the request is accepted.
5. Keep the cookie but send a wrong header or omit the header; confirm the request is rejected.

Do not check only that the cookie appears. Tests must verify that the cookie/header pair is properly resolved by the server, and that other signatures/business logic continue working.

## 7. Deferred tokens and when sessions/cookies are created

Another difference worth testing is whether safe requests create a session/token. In a deferred configuration, a `GET` request that does not access the token may not need to materialize a token. However, if a view renders a hidden input or a controller calls `getToken()`, the token will be loaded/created.

Comparison of endpoints:

| Request | Accesses CSRF token? | Expectation with deferred token |
| --- | --- | --- |
| `GET /health` returning plain text | No | Should not unnecessarily create a token/session solely because the CSRF filter ran. |
| `GET /csrf` returning `CsrfToken` | Yes | Token is materialized and returned to the client. |
| `GET /profile/edit` rendering a form with hidden token | Yes | Token is materialized for the view to render. |
| `POST /profile` matched by CSRF matcher | Yes, to validate the request | Repository is asked to supply the token for comparison. |

Do not make "GET creates no session" a blanket assertion for all applications: security context persistence, request caches, login mechanisms, or other application code may create sessions for their own reasons. When testing lazy creation, isolate the configuration and verify the exact cause of session creation.

## 8. Common mistakes when testing deferred/XOR tokens

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| Reading token from session and sending in form parameter gives 403 | Request handler expects the XOR-masked value rendered to the client | Retrieve the token from the HTML/JSON request attribute and resend it verbatim. |
| Tokens in two responses differ | XOR generated a new mask; raw token did not necessarily change | Verify each rendered token is accepted; do not compare against the raw repository token. |
| SPA sends raw cookie in header but gets 403 | Default handler tries to resolve header as a masked token or mismatches SPA convention | Configure a compatible SPA request handler and test raw headers explicitly. |
| GET bootstrap does not emit cookie | Deferred token was never accessed/materialized | Call `csrfToken.getToken()` or render the token as the application requires. |
| Tests with `.with(csrf())` pass but browser fails | Helper does not verify token/cookie issuance or how the client sends it | Add HTTP integration/browser tests with a cookie jar. |
| Old token fails after login | Authentication strategy clears token and/or rotates session | Fetch a new token after login and retain the new cookie/session. |
| Framework upgrade breaks old tests | Default handler/deferred behavior changed | Check version, repository, request handler, and how tests obtain tokens. |

When seeing `403`, do not immediately disable the XOR handler. First determine whether the client is sending a raw token or masked token, header or parameter, and which handler is configured.

## 9. Testing HTML forms and JavaScript with the right representation

For server-rendered forms, read the hidden input from real HTML and submit it verbatim:

~~~text
GET /profile/edit
  -> cookie/session is retained
  -> HTML contains hidden input name="_csrf", value="<masked-token>"

POST /profile
  Cookie: <session-cookie>
  Body: displayName=Lan&_csrf=<masked-token-from-HTML>
  -> request handler resolves token
~~~

For SPAs using a cookie repository and a raw-header-compatible handler:

~~~text
GET /csrf
  -> Set-Cookie: XSRF-TOKEN=<raw-token>

POST /profile
  Cookie: XSRF-TOKEN=<raw-token>; <session-cookie-if-any>
  X-XSRF-TOKEN: <raw-token>
  -> request handler reads raw header and repository compares
~~~

These two flows must not be mixed. The masked token rendered in a form and the raw cookie value can be two distinct representations. Clients must send the exact representation expected by the server's request handler.

## 10. Comparison with WebFlux

Reactive has analogous abstractions, though the APIs differ from Servlet:

- `ServerCsrfTokenRepository` manages tokens for WebFlux.
- `ServerCsrfTokenRequestHandler` handles exposing/resolving tokens.
- Reactive XOR handlers can apply similar masking, depending on version.
- `WebTestClient` uses the `csrf()` mutator to test filters, whereas HTTP integration tests must fetch tokens/cookies from real responses.

Never use Servlet's `CsrfTokenRequestHandler` or `MockMvc RequestPostProcessor` in Reactive applications. When testing deferred/XOR on WebFlux, check the implementations and APIs present in the exact Spring Security Reactive version your application uses.

## 11. Checklist when upgrading or customizing CSRF

- [ ] Record the application's actual Spring Security version.
- [ ] Identify the active `CsrfTokenRepository`.
- [ ] Identify whether the request handler is default or custom.
- [ ] Know which token is the raw repository token and which is rendered/masked.
- [ ] Does the bootstrap endpoint materialize the token when the client needs it?
- [ ] Does the token response have `Cache-Control: no-store`?
- [ ] Does the form submit the exact rendered token value?
- [ ] Does the SPA send the matching raw/masked representation via header/parameter?
- [ ] Are cookies/sessions preserved across requests?
- [ ] Are missing token, invalid token, and valid token cases all covered?
- [ ] Are post-login/logout/session-rotation tests present?
- [ ] Avoid relying on `.with(csrf())` as sole proof for real browser flows.
- [ ] With WebFlux, use the proper Reactive repository and request handler.

## Practice exercise

A Servlet application upgrades from Spring Security 5.7 to 6.x. It uses a session repository and Thymeleaf forms, plus an SPA using a cookie repository on a separate chain.

Design tests to prove:

1. The bootstrap endpoint returns a token and preserves the session.
2. Two form renders can yield different XOR values yet each can be submitted back successfully.
3. Form submission uses the masked token extracted from HTML.
4. The SPA receives the raw token from the cookie and sends it in a header according to the configured request handler.
5. Wrong or missing headers are rejected.
6. After login/session rotation, the client obtains a fresh token if the old one was cleared.

Explain why a test using `.with(csrf())` can pass without proving that browsers actually send the right representation.

## Key Takeaways

Deferred tokens determine **when** the repository is asked to load/generate a token; XOR/BREACH handlers determine **what value** is exposed and how client-submitted values are resolved. Repository tokens, masked form tokens, and raw cookie tokens are not necessarily identical. Test against your exact version, repository, and request handler by fetching the token from a real response and sending it back with the same session/cookie. The `csrf()` helper verifies filters, while real HTTP tests prove token lifecycle and representation.
