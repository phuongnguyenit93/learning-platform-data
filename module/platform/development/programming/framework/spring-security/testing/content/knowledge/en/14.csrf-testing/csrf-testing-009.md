# Token Repositories, Cookies, and Sessions to Verify with Real Mechanisms

When testing CSRF with Spring Security, MockMvc's `csrf()` helper is very convenient for verifying whether the filter accepts or rejects tokens. However, a live application also has a token lifecycle: the server generates a token, stores it in a session or cookie, the browser receives and retains the cookie, the client sends the token back via form/header, and the server reads the token according to the configured repository and request handler. Relying solely on helpers leaves **cookies, sessions, and client token retrieval/transmission** unverified.

This lesson focuses on two common Servlet mechanisms: `HttpSessionCsrfTokenRepository` and `CookieCsrfTokenRepository`. We examine where tokens are created and stored, why the exact cookie/session must be preserved across requests, how to test after login/logout, and key differences to note with deferred tokens and XOR handlers. The end of the lesson covers the corresponding approach for WebFlux.

## 1. The repository determines where the token is stored

`CsrfTokenRepository` is the component responsible for generating, loading, and saving CSRF tokens. The CSRF filter uses the repository to retrieve the expected token, and the request handler resolves the token value submitted by the client.

| Repository | Where token is stored | What the client typically holds/sends |
| --- | --- | --- |
| `HttpSessionCsrfTokenRepository` | Attribute inside the server-side HTTP session | Browser holds the session cookie; token is rendered in a form or sent via header/parameter. |
| `CookieCsrfTokenRepository` | Client-side CSRF cookie, usually named `XSRF-TOKEN` | Browser sends the cookie back; JavaScript typically reads the cookie and sends the corresponding value via header `X-XSRF-TOKEN`. |

In default Servlet configurations, Spring Security typically uses the session-based repository. To configure it explicitly:

~~~java
http.csrf(csrf -> csrf
    .csrfTokenRepository(new HttpSessionCsrfTokenRepository()));
~~~

For an SPA where JavaScript needs to read the CSRF cookie:

~~~java
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse()));
~~~

Do not choose a repository based solely on the UI framework. Determine how authentication credentials are sent by the browser:

- If the application uses session cookies, binding the token to the session is a common choice.
- If an SPA uses cookies for authentication and needs to read the token from a cookie to send in a header, a cookie repository can fit, provided a compatible request handler is used.
- If an API only accepts Bearer tokens explicitly attached by the client in the Authorization header and does not rely on browser-sent credentials, the CSRF model may differ. Confirm the security chain policy and how tokens are actually stored.

## 2. Token flow with HttpSessionCsrfTokenRepository

With a session repository, the token is stored in the server-side session. The browser must continue sending the session cookie so the server can locate the right session and token. Typically:

1. The browser visits a page/form requiring CSRF.
2. Spring Security generates or loads a token and saves it in the session when accessed.
3. The page renders the token in a hidden input or meta tag.
4. The browser sends the session cookie alongside the state-changing request and passes the token via parameter/header.
5. The server loads the token from the session, resolves the submitted value, and compares them.

Example HTML form:

~~~html
<form method="post" action="/profile">
  <input type="text" name="displayName" value="Lan">
  <input type="hidden" name="_csrf" value="token-rendered-by-server">
  <button type="submit">Save</button>
</form>
~~~

The default parameter name is usually `_csrf`, while the session cookie may be `JSESSIONID` or a container-configured name. The session cookie is **not the CSRF token**; it lets the server look up the session containing the token.

### What happens when the session changes?

- If the client drops the session cookie or uses a different session, the server cannot find the matching token.
- A token obtained from session A must not work for a request belonging to session B.
- After a successful login, Spring Security may apply session fixation protection to change the session ID; the CSRF authentication strategy also clears the old token to require a new one.
- After logout, the old token is cleared by logout handling. When the user logs back in or starts a new session, the client must fetch a fresh token.

Therefore, tests for session mechanisms must keep cookies/sessions in the right context, while also testing stale tokens after login/logout or across different sessions.

## 3. Deferred tokens and XOR/BREACH: why the visible token can differ from the stored token

Modern Spring Security versions can load/generate CSRF tokens **lazily (deferred)**: a token is not necessarily created at the start of every request. Only when a view, controller, or request handler accesses the token is the repository asked to generate and persist it.

Additionally, the default request handler may apply XOR masking to mitigate BREACH attacks when tokens are embedded in response bodies. Consequently, distinguish between:

- The raw token stored by the repository.
- The token exposed to the request attribute / rendered for the client.
- The token value the client sends back and how the request handler resolves that value.

Never assume the string shown in HTML/JSON is always byte-for-byte identical to the token stored in the session or cookie. Retrieve the token from the application's actual response and send it back using the configured header/parameter. Reading a session attribute directly and stuffing it into the request can bypass masking/unmasking and fail to simulate a real client.

An endpoint returning a token to an SPA might use:

~~~java
@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    CsrfToken csrf(CsrfToken csrfToken) {
        return csrfToken;
    }
}
~~~

This is an example of a same-origin endpoint supplying a token to the client; implement it only if your UI architecture needs such an endpoint and ensure it is served under the same security policy. Server-rendered pages can render the token directly inside forms instead of creating a dedicated endpoint.

## 4. Testing the session repository with MockMvc using the same session

To test the real repository, do not use `.with(csrf())` in the token-fetching and submission flow. Retrieve the token from the application's response, preserve the obtained session, and send that value back.

Example controllers:

~~~java
@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    CsrfToken csrf(CsrfToken csrfToken) {
        return csrfToken;
    }
}

@RestController
class ProfileController {

    @PostMapping("/profile")
    ResponseEntity<Void> updateProfile() {
        return ResponseEntity.noContent().build();
    }
}
~~~

Test with `HttpSessionCsrfTokenRepository`:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SessionCsrfRepositoryTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    @WithMockUser(username = "lan", roles = "USER")
    void tokenFromSameSession_isAccepted() throws Exception {
        MvcResult bootstrap = mockMvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode tokenJson = objectMapper.readTree(
            bootstrap.getResponse().getContentAsString());
        String parameterName = tokenJson.get("parameterName").asText();
        String token = tokenJson.get("token").asText();
        MockHttpSession session =
            (MockHttpSession) bootstrap.getRequest().getSession(false);

        assertNotNull(session);
        assertFalse(token.isBlank());

        mockMvc.perform(post("/profile")
                .session(session)
                .param(parameterName, token))
            .andExpect(status().isNoContent());
    }
}
~~~

This test assumes the security chain uses a session repository and `/profile` requires an authenticated user. When the JSON response is serialized, the token properties are accessed and the deferred token is materialized; the session holding the token can be extracted from the first request and reused in the next request.

### Three cases to test within the same session

After bootstrapping the token and capturing `session` and `parameterName` as above, send three requests:

~~~java
// 1. Same session but missing CSRF parameter.
mockMvc.perform(post("/profile").session(session))
    .andExpect(status().isForbidden());

// 2. Same session but parameter has an invalid value.
mockMvc.perform(post("/profile")
        .session(session)
        .param(parameterName, "not-the-session-token"))
    .andExpect(status().isForbidden());

// 3. Same session and the token retrieved from the response.
mockMvc.perform(post("/profile")
        .session(session)
        .param(parameterName, token))
    .andExpect(status().isNoContent());
~~~

All three requests must share the same method, path, user, and payload. Do not add `csrf()` to them, as the goal is to test tokens issued and stored by the real repository.

### Testing a token from a different session

Obtain token and session A from a first bootstrap call, then bootstrap session B. Send token A with session B: the request must be rejected in a session repository model. Send token B with session B: the request is accepted. This is a valuable test for catching clients that store tokens in global state and accidentally mix them across accounts, tabs, or sessions.

When running in MockMvc, keep two separate `MockHttpSession` instances. When testing over real HTTP, use two separate cookie jars so session cookies do not mix.

## 5. CookieCsrfTokenRepository and double-submit cookies

`CookieCsrfTokenRepository` stores the token in a cookie. Common configuration:

~~~java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

http.csrf(csrf -> csrf
    .csrfTokenRepository(repository));
~~~

Common default names:

| Component | Name |
| --- | --- |
| Cookie storing the token | `XSRF-TOKEN` |
| Header sent back by client | `X-XSRF-TOKEN` |
| Request parameter | `_csrf` |

`withHttpOnlyFalse()` allows JavaScript to read the CSRF cookie. Only enable this option when the client genuinely needs to read the cookie; the cookie should still be scoped with proper domain/path, `Secure` over HTTPS, and `SameSite` matching your deployment architecture. Never enable JavaScript access for login session cookies.

The double-submit pattern generally works as follows:

1. The server issues the CSRF cookie to the browser.
2. JavaScript reads the CSRF cookie value.
3. JavaScript sends that same value in the header expected by the server.
4. The server compares the request value with the token in the cookie.

The CSRF cookie and session cookie serve different roles. The CSRF cookie is not a session cookie; with a cookie-based repository, the token is not stored in the HTTP session as a session repository does. If the application uses a session cookie for authentication, the browser still must send the session cookie along with the request.

### Raw cookies vs. XOR-rendered tokens

In modern Spring Security, the default handler may put an XOR-masked token into the request attribute for rendering. The cookie written by the repository typically holds the raw token, whereas the token exposed in HTML/JSON is the masked value. If an SPA reads the raw cookie and sends that raw value in a header, the default request handler may not resolve it the way the SPA expects.

For SPAs, configure a request handler that supports raw header values from cookies while still using the XOR handler for tokens rendered in forms. A pattern documented by Spring Security looks like:

~~~java
final class SpaCsrfTokenRequestHandler
        extends CsrfTokenRequestAttributeHandler {

    private final CsrfTokenRequestHandler xor =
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
        String headerValue = request.getHeader(csrfToken.getHeaderName());
        if (StringUtils.hasText(headerValue)) {
            return super.resolveCsrfTokenValue(request, csrfToken);
        }
        return this.xor.resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

Key imports for the example:

~~~java
import java.util.function.Supplier;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;
~~~

Register it together with the cookie repository:

~~~java
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()));
~~~

The illustrative handler prioritizes the raw header value per SPA convention and delegates to XOR for other cases such as form parameters. Verify against your Spring Security version and corresponding SPA guide; do not copy a custom handler if your application does not use raw cookie headers or already has its own request handler.

## 6. Testing the cookie repository with MockMvc

To test the actual cookie emitted by the repository, call the bootstrap endpoint, read the cookie from the response, and send both the cookie and header on the next request. This example assumes `CookieCsrfTokenRepository` and the SPA request handler from the previous section are configured:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CookieCsrfRepositoryTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "lan", roles = "USER")
    void cookieAndMatchingHeader_areAccepted() throws Exception {
        MvcResult bootstrap = mockMvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        Cookie csrfCookie = bootstrap.getResponse().getCookie("XSRF-TOKEN");
        assertNotNull(csrfCookie);
        assertFalse(csrfCookie.getValue().isBlank());

        mockMvc.perform(post("/profile")
                .cookie(csrfCookie)
                .header("X-XSRF-TOKEN", csrfCookie.getValue()))
            .andExpect(status().isNoContent());
    }
}
~~~

With a cookie repository, tests focus on the client sending back both the cookie and the matching header value. If the endpoint authenticates via a session cookie, also keep the session cookie in the same cookie jar; `@WithMockUser` mocks identity in the test and thus does not verify real login session lifecycles.

### Testing missing cookie, missing header, and mismatched values

Cases to cover:

| CSRF Cookie | CSRF Header | Outcome when endpoint requires CSRF |
| --- | --- | --- |
| Missing | Missing | Rejected. |
| Present | Missing | Rejected if request handler expects header/parameter. |
| Missing | Present | Rejected because the repository has no expected token to compare against. |
| Present | Present, different value | Rejected. |
| Present | Present, matching value | Passes CSRF and continues to authentication/authorization. |

Example request with a cookie but mismatched header:

~~~java
mockMvc.perform(post("/profile")
        .cookie(csrfCookie)
        .header("X-XSRF-TOKEN", "different-value"))
    .andExpect(status().isForbidden());
~~~

Do not check only that the cookie appears and conclude CSRF works. You must prove the server rejects missing/invalid headers and accepts valid cookie/header pairs.

## 7. Cookies and sessions in real HTTP tests

MockMvc keeps requests inside the test process and lets you attach `MockHttpSession` or cookies directly. To verify that a real browser/client stores and sends cookies properly, use an HTTP client or browser automation with a cookie jar.

A real HTTP test flow for a session repository:

1. Log in using the real mechanism (form login or login endpoint).
2. Save the session cookie from the response.
3. Access the form or token-issuing endpoint using the same cookie jar.
4. Extract the token from the HTML/JSON returned by the server.
5. Send the state-changing request with the session cookie and token.
6. Re-send the request missing a token or with an invalid token in the same session; verify rejection.
7. Log out and log back in, obtain a new token, and verify the old token no longer works.

For a cookie repository:

1. Call the token-issuing endpoint/page and save the `XSRF-TOKEN` cookie.
2. Keep required authentication cookies in the same cookie jar.
3. Send the CSRF cookie value in the header matching the repository/request handler.
4. Test missing header, wrong header, and missing cookie.
5. Inspect cookie attributes such as Path, Secure, HttpOnly, and SameSite against deployment configuration.

Illustrative HTTP commands:

~~~bash
# Fetch form/token and preserve session cookie.
curl -i -c cookies.txt -b cookies.txt https://app.example/profile/edit

# Submit form with token from the received page.
curl -i -c cookies.txt -b cookies.txt --data-urlencode "displayName=Lan" --data-urlencode "_csrf=<token-from-same-session>" https://app.example/profile

# With SPA cookie repository, header must match actual config.
curl -i -c cookies.txt -b cookies.txt -H "X-XSRF-TOKEN: <token-from-XSRF-TOKEN-cookie>" -H "Content-Type: application/json" -d '{"displayName":"Lan"}' https://app.example/profile
~~~

These are template commands; URLs, cookies, tokens, and headers must be replaced for your application. Do not copy tokens across sessions or persist real tokens in logs or long-lived fixtures.

## 8. Login, logout, and session fixation

A common bug is keeping an old token across authentication changes:

- **Successful login:** Spring Security may rotate the session ID to prevent session fixation and clear the old CSRF token. Clients should fetch a fresh token after logging in.
- **Logout:** CSRF logout handling clears the current token; do not keep using the old token after logout.
- **Re-login:** the new session or new token must be bootstrapped before sending state-changing requests.
- **Multiple tabs/accounts:** if using separate cookie jars/sessions, never share tokens or session state between them.

An integration test can follow this sequence:

~~~text
GET /csrf before login -> token A
POST /login succeeds -> session/authentication changes
POST /profile with token A -> must be rejected if old token was cleared
GET /csrf after login -> token B
POST /profile with token B and new session -> processed
POST /logout with valid token -> logout succeeds
POST /profile with old cookie/token -> no longer authenticated
~~~

Exact status codes for login/logout depend on form login, entry point, and logout success handler configuration. The test goal is to verify the **token and session lifecycle**, not to force every application to return identical status codes.

## 9. CORS, SameSite, and HttpOnly do not replace one another

| Mechanism | Role | Does not replace |
| --- | --- | --- |
| CSRF token | Proves the request carries a matching token | Authentication, authorization, XSS defense |
| SameSite cookie | Restricts certain cross-site cookie transmissions by browsers | CSRF tokens in every configuration |
| HttpOnly | Prevents JavaScript from reading cookies marked HttpOnly | Preventing the browser from sending cookies automatically |
| CORS | Controls whether JavaScript from another origin can read/exchange responses per policy | Request authentication and CSRF |
| Secure | Sends cookies only over HTTPS | Verifying request origin |

For session cookies, keeping HttpOnly enabled is usually appropriate because JavaScript does not need to read the session ID. For CSRF cookies, `HttpOnly=false` may be needed for an SPA to read the token, though it increases impact if the site suffers from XSS; maintain XSS defenses and restrict cookie scope. SameSite is an additional defense layer, not a reason to automatically disable CSRF.

If frontend and backend sit on different origins, check the CORS allowlist, credential mode, and cookie Domain/SameSite/Secure attributes. Never enable `Access-Control-Allow-Origin: *` alongside credentials; nor assume a passing preflight means requests bypass CSRF.

## 10. Minimum test cases by repository

| Repository | Required case | Proof |
| --- | --- | --- |
| HttpSession | Fetch token and session from bootstrap response | Token is created/stored in the right session. |
| HttpSession | Send token with same session | Request is accepted. |
| HttpSession | Missing/invalid token | Request is rejected. |
| HttpSession | Token A used with session B | Token is not accepted across sessions. |
| HttpSession | After login/logout | Client must fetch a new token when the old one is cleared. |
| Cookie | Response issues CSRF cookie | Repository creates cookie per config. |
| Cookie | Matching cookie and header | Request is accepted. |
| Cookie | Missing cookie/header or mismatched value | Request is rejected. |
| Cookie | Cookie attributes | Browser can store/read per deployment requirements. |
| Both | Valid token but user lacks permissions | CSRF passes, authorization still rejects. |

For rejected cases, verify the controller/service produces no side effects. For successful cases, verify data is updated accurately. An isolated `403` status does not prove the error came from CSRF; keep an authorized user constant and use a valid-token control case.

## 11. Reactive: repositories and exchange context

WebFlux applications use `ServerWebExchange` and `ServerCsrfTokenRepository`, not Servlet's `HttpSessionCsrfTokenRepository` or `CookieCsrfTokenRepository`. Reactive equivalents provide repositories for WebSession and cookies; specific configuration depends on the Spring Security version in use.

When testing with `WebTestClient`, the `csrf()` mutator supplies tokens for filter tests. To verify real repositories/cookies, call the token-issuing endpoint, read cookies/sessions from the response, preserve them across exchanges, and resend the token value per the Reactive request handler. Do not use MockMvc post-processors with `WebTestClient`.

The verification questions remain identical:

- Is the token created and stored in the right WebSession/cookie?
- Is the cookie sent back on the next exchange?
- Does the header/parameter match how the request handler reads the token?
- Are missing/invalid tokens rejected?
- After authentication/logout, are old tokens/sessions invalidated?

## Practice exercise

An application uses session login and `HttpSessionCsrfTokenRepository`. Write integration tests for the flow:

1. Call GET `/csrf` to receive token A and session A.
2. POST `/profile` with session A but missing token: rejected.
3. POST `/profile` with session A and token A: succeeds.
4. Use token A with session B: rejected.
5. Log out and log back in, obtain a new token, and verify the old token no longer works.

Then switch the application to `CookieCsrfTokenRepository` for an SPA. Add tests confirming the `XSRF-TOKEN` cookie is issued, matching `X-XSRF-TOKEN` headers pass CSRF, and missing or mismatched headers are rejected. Inspect the request handler separately if the application uses XOR/BREACH protection.

## Key Takeaways

When testing real CSRF mechanics, test **repository + request handler + cookie/session + client token delivery** as an end-to-end flow. `HttpSessionCsrfTokenRepository` binds tokens to server-side sessions; `CookieCsrfTokenRepository` stores tokens in cookies and commonly uses headers for SPAs. Preserve the exact cookie jar across requests, fetch new tokens after login/logout when needed, and never assume raw and XOR-rendered tokens are identical. `csrf()` remains useful for filter tests, but does not replace testing real token and cookie lifecycles.
