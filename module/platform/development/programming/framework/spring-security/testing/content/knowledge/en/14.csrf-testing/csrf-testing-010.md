# Fetching Tokens via Real Requests to Test Issuance and Resubmission Lifecycle

The `csrf()` and `csrf().useInvalidToken()` helpers are very useful when testing the CSRF filter in isolation with MockMvc. However, they generate tokens directly inside the test, so they do not prove whether the application issues tokens properly, whether the browser preserves cookies/sessions, or whether the client sends back the token received from the server.

To verify the **actual token lifecycle**, you must execute at least two linked requests: the first request obtains the token and cookie/session; the subsequent request sends that exact token back within the same context. This lesson shows how to do this with session repositories and cookie repositories, using an HTTP client with a cookie jar, testing valid as well as missing/invalid token branches, and verifying stale tokens after login/logout or session switches.

## 1. The CSRF lifecycle to verify

A real CSRF flow typically follows these steps:

1. The client accesses a page or bootstrap endpoint so the server generates/loads the CSRF token.
2. The server returns the token in HTML, JSON, or a cookie, while potentially issuing a session cookie.
3. The client stores the cookie and token within the proper session/origin scope.
4. The client sends a state-changing request along with the cookie/session and the token via a form parameter or header.
5. The server loads the expected token from the repository, resolves the request value via the request handler, and compares them.
6. The test verifies that valid requests are processed, and missing/invalid token requests are rejected without side effects.

The critical point is that **the token-fetching request and the token-submitting request must share the same cookie jar/session**. Fetching a token in session A and sending it with session B's cookie no longer tests the valid flow.

| Aspect to verify | Question |
| --- | --- |
| Token bootstrap | Does the server actually generate and return the token? |
| Repository | Is the token stored in the session or in a cookie? |
| Cookie | Does the browser/client receive and send back the right cookie? |
| Request handler | Is the token sent via parameter/header in an accepted format? |
| Session lifecycle | Does the token remain valid after login, logout, session rotation, or expiration? |
| Business outcome | Do rejected requests avoid side effects? |

## 2. Creating a bootstrap endpoint for a session repository

With `HttpSessionCsrfTokenRepository`, the token is stored in the HTTP session. A bootstrap endpoint can return the token to the client as JSON:

~~~java
@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfToken> csrf(CsrfToken csrfToken) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(csrfToken);
    }
}
~~~

This endpoint returns `CsrfToken` properties such as `token`, `parameterName`, and `headerName`. When the response is serialized and token properties are accessed, the deferred token can be materialized and persisted in the session. The client must retain the session cookie emitted by the response.

Notes when providing tokens:

- Only create a bootstrap endpoint if the client architecture needs a dedicated endpoint; server-rendered forms can render the token directly.
- Never cache token responses: use `Cache-Control: no-store` to prevent proxies/browsers from mistakenly caching tokens across sessions.
- Keep the endpoint on the same origin as the application when possible; if cross-origin, configure CORS and credentials explicitly.
- A CSRF token is not an access token or password, yet you should still avoid writing tokens into logs, analytics, or shared caches.
- A bootstrap endpoint does not authenticate the user by itself. If the page requires login, the client must still perform login via the application's mechanism.

Example HTML form rendering the token:

~~~html
<form method="post" action="/profile">
  <input type="text" name="displayName" value="Lan">
  <input type="hidden" name="_csrf" value="token-rendered-by-server">
  <button type="submit">Save</button>
</form>
~~~

With template engines integrated with Spring Security, the token may be added automatically when using appropriate form actions. Inspect the rendered HTML to avoid adding duplicate hidden CSRF fields.

## 3. Browser client fetching and resending the token

With a same-origin JavaScript client, the browser manages cookies according to response cookie policies. A JSON bootstrap flow can look like:

~~~javascript
async function loadCsrfToken() {
  const response = await fetch('/csrf', {
    method: 'GET',
    credentials: 'same-origin',
    cache: 'no-store'
  });
  if (!response.ok) {
    throw new Error('Failed to fetch CSRF token: ' + response.status);
  }
  return await response.json();
}

async function updateProfile() {
  const csrf = await loadCsrfToken();
  const headers = {
    'Content-Type': 'application/json',
    [csrf.headerName]: csrf.token
  };

  const response = await fetch('/profile', {
    method: 'POST',
    credentials: 'same-origin',
    headers: headers,
    body: JSON.stringify({ displayName: 'Lan' })
  });

  if (!response.ok) {
    throw new Error('Failed to update profile: ' + response.status);
  }
}
~~~

This snippet assumes the endpoint returns JSON with `headerName` and `token` properties, the same-origin application uses session cookies, and the request handler accepts the rendered token. The browser retains the session cookie from the GET and sends it back on POST thanks to `credentials: 'same-origin'`.

If the application uses HTML forms, the browser sends the hidden parameter along with the session cookie on submit. If using an SPA with `CookieCsrfTokenRepository`, the client typically reads the CSRF cookie and sends its value in a header; follow the configured request handler, especially when XOR/BREACH protection is enabled.

## 4. Real HTTP testing with RestAssured and a cookie jar

MockMvc runs through servlet filters but does not fully test browser/container cookie behaviors like domain, Path, SameSite, Secure, CORS, or TLS. To test HTTP requests against a running server, use Spring Boot's random port together with RestAssured.

Common test dependencies:

~~~groovy
testImplementation 'io.rest-assured:rest-assured'
testImplementation 'org.springframework.boot:spring-boot-starter-test'
~~~

The following example assumes:

- The Servlet application runs with `HttpSessionCsrfTokenRepository`.
- `GET /csrf` returns JSON containing `token` and `parameterName`.
- `POST /profile` requires HTTP Basic login, CSRF, and returns `204` on successful update.
- The test environment has user `lan` with a test password and matching permissions.

~~~java
import io.restassured.filter.cookie.CookieFilter;
import io.restassured.response.Response;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static io.restassured.RestAssured.given;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CsrfRealHttpLifecycleTest {

    @LocalServerPort
    int port;

    @Test
    void obtainsTokenAndReusesItWithSameSession() {
        CookieFilter cookieJar = new CookieFilter();

        Response bootstrap = given()
            .baseUri("http://localhost")
            .port(port)
            .filter(cookieJar)
            .auth().preemptive().basic("lan", "test-password")
            .get("/csrf");

        bootstrap.then().statusCode(200);
        String token = bootstrap.jsonPath().getString("token");
        String parameterName =
            bootstrap.jsonPath().getString("parameterName");

        // Same cookie jar: retains the session cookie received from GET /csrf.
        given()
            .baseUri("http://localhost")
            .port(port)
            .filter(cookieJar)
            .auth().preemptive().basic("lan", "test-password")
            .contentType("application/x-www-form-urlencoded")
            .formParam("displayName", "Lan")
            .formParam(parameterName, token)
            .post("/profile")
            .then()
            .statusCode(204);
    }
}
~~~

`CookieFilter` acts as a cookie jar: it captures cookies from the bootstrap response and sends them back on subsequent requests. With a session repository, the cookie jar preserves the session ID so the server loads the stored token. HTTP Basic is sent on both requests because Basic authentication does not automatically persist login state in the session.

In real projects, never hardcode real user passwords in tests. Create a dedicated test user, load credentials from safe test configuration, or use the application's login flow. If using form login, the login POST request itself may require a CSRF token; bootstrap a token before logging in and fetch a new token after login if the authentication strategy clears the old token.

## 5. Testing missing, invalid, and valid tokens in the same cookie jar

After obtaining the token from `GET /csrf`, you can test all three branches on the same session:

The snippet below continues inside the same `obtainsTokenAndReusesItWithSameSession()` test method from the previous section; `port`, `cookieJar`, `parameterName`, and `token` have already been initialized from the bootstrap response.

~~~java
// Missing token: rejected.
given()
    .baseUri("http://localhost")
    .port(port)
    .filter(cookieJar)
    .auth().preemptive().basic("lan", "test-password")
    .contentType("application/x-www-form-urlencoded")
    .formParam("displayName", "Lan")
    .post("/profile")
    .then()
    .statusCode(403);

// Parameter present but wrong token: rejected.
given()
    .baseUri("http://localhost")
    .port(port)
    .filter(cookieJar)
    .auth().preemptive().basic("lan", "test-password")
    .contentType("application/x-www-form-urlencoded")
    .formParam("displayName", "Lan")
    .formParam(parameterName, "not-the-issued-token")
    .post("/profile")
    .then()
    .statusCode(403);

// Token just retrieved from server: accepted.
given()
    .baseUri("http://localhost")
    .port(port)
    .filter(cookieJar)
    .auth().preemptive().basic("lan", "test-password")
    .contentType("application/x-www-form-urlencoded")
    .formParam("displayName", "Lan")
    .formParam(parameterName, token)
    .post("/profile")
    .then()
    .statusCode(204);
~~~

All three requests use the exact same URL, method, user, body, and cookie jar; only the token varies. Status `403` is expected under the example configuration, though an application may customize `AccessDeniedHandler`. You should also verify that profile data stays unchanged after the two rejected requests and updates only after the valid request.

If the endpoint returns `302`, `401`, or `400`, do not immediately change the expected status to success. Check whether the cookie jar kept the session, whether authentication is valid, whether the parameter name matches, whether the token is serialized/masked per the handler, and whether the body is valid.

## 6. Cookie repository: receiving the CSRF cookie and sending a header

For an SPA, the application may use `CookieCsrfTokenRepository`. A bootstrap endpoint may simply force token generation so the repository issues the cookie:

~~~java
@RestController
class CsrfCookieBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<Void> csrf(CsrfToken csrfToken) {
        csrfToken.getToken(); // Materialize the deferred token and issue the cookie.
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

This assumes a cookie-based repository. The browser receives `Set-Cookie: XSRF-TOKEN=...`; JavaScript reads the cookie (if `HttpOnly=false`) and sends the value in the configured header, typically `X-XSRF-TOKEN`.

Example HTTP test with RestAssured:

~~~java
@Test
void cookieTokenIsReusedInHeader() {
    CookieFilter cookieJar = new CookieFilter();

    Response bootstrap = given()
        .baseUri("http://localhost")
        .port(port)
        .filter(cookieJar)
        .auth().preemptive().basic("lan", "test-password")
        .get("/csrf");

    bootstrap.then().statusCode(204);
    String csrfCookie = bootstrap.getCookie("XSRF-TOKEN");
    assertNotNull(csrfCookie);

    given()
        .baseUri("http://localhost")
        .port(port)
        .filter(cookieJar)
        .auth().preemptive().basic("lan", "test-password")
        .header("X-XSRF-TOKEN", csrfCookie)
        .contentType("application/json")
        .body("{\"displayName\":\"Lan\"}")
        .post("/profile")
        .then()
        .statusCode(204);
}
~~~

This example assumes the application has configured an SPA request handler to accept the raw token from the cookie in the header. With the default XOR handler, the raw cookie value may differ from the masked value exposed on the request attribute; do not assume copying the cookie into the header is always valid. Use the exact handler and Spring Security version of your application.

Add negative cases:

| CSRF Cookie | Header | Expectation |
| --- | --- | --- |
| Present | Missing | Rejected if handler requires header/parameter. |
| Present | Wrong | Rejected. |
| Missing | Has token | Rejected if repository has no expected token to match. |
| Present | Matches token per handler | Passes CSRF and continues processing. |

When testing with a cookie jar, verify the cookie has the right Path/Domain and is sent back. If the cookie has the `Secure` flag, clients must use HTTPS to send it; an HTTP localhost test may not reproduce production cookie policies.

## 7. Testing different sessions and stale tokens

Tokens must stay bound to the right repository context. With a session repository, tests should create two separate cookie jars:

1. Jar A calls bootstrap, receiving session A and token A.
2. Jar B calls bootstrap, receiving session B and token B.
3. Jar B sends token A: expect rejection.
4. Jar B sends token B: expect acceptance.

With a cookie repository, do the same using two separate cookie jars and verify the header/cookie of each jar. Never mix cookies from jar A with tokens from jar B.

### After login

Spring Security may rotate the session ID to prevent session fixation and clear the old CSRF token upon successful authentication. Therefore:

- If bootstrapping a token before login, do not assume that token remains usable after login.
- Keep the cookie jar across the login response to receive the new session cookie.
- Re-call the bootstrap endpoint after login to get a fresh token.
- Send the new token with the current session.

If form login requires CSRF, the initial login request itself also needs a valid token. The test flow can be: GET form/bootstrap, POST login with the initial token and cookies, then GET bootstrap again and send the new token for business operations.

### After logout

Logout handling typically clears the current token. After logout, the client must not continue using the old token/session. Tests should verify:

- The logout request is sent with a CSRF token if the logout endpoint requires it.
- The logout response clears/updates cookies as configured.
- Requests after logout are no longer authenticated.
- When logging back in, the client fetches a new token and does not reuse the old token.

Login/logout status codes depend on entry point and success handler configurations; the goal is to verify the cookie/token lifecycle, not force every application to return the same status code.

## 8. Checking real HTML forms instead of only JSON bootstrap

If the application uses server-rendered forms, fetch the edit page over real HTTP and inspect the rendered hidden field:

~~~java
Response page = given()
    .baseUri("http://localhost")
    .port(port)
    .filter(cookieJar)
    .auth().preemptive().basic("lan", "test-password")
    .get("/profile/edit");

page.then().statusCode(200);
String html = page.getBody().asString();
assertTrue(html.contains("name=\"_csrf\""));
~~~

String assertions are only suitable when the parameter name and template are known. For UI tests, use an HTML parser or browser automation to read the hidden input value rather than brittle regexes. Then submit the form using the cookie jar and the token value extracted from that exact fetched page.

Never put a static token in HTML fixtures. Tokens change per session and may be masked; static fixtures fail to simulate real token lifecycles.

## 9. What MockMvc cannot prove

| What MockMvc can verify | Requires a real HTTP server/browser to verify |
| --- | --- |
| `CsrfFilter` accepts/rejects requests | Cookies are stored and sent by browsers per Domain/Path |
| Request parameter/header matches repository/handler | `Secure`, `SameSite`, `HttpOnly` flags in browsers |
| Using `MockHttpSession` across test requests | Real session cookies and session fixation across container |
| Whether controller/service executes | CORS preflight, credential mode, and origin |
| Response status/body in MVC tests | HTTPS/TLS, reverse proxies, and external cookie behavior |

MockMvc remains very effective for fast, precise tests at the filter/controller layer. Use real HTTP tests for requirements involving cookie jars, browsers, CORS, TLS, or container-backed login/logout flows.

## 10. Comparison with WebFlux and WebTestClient

Reactive uses `ServerWebExchange`, `ServerCsrfTokenRepository`, and `WebTestClient`. WebTestClient's `csrf()` mutator works for testing filters; to verify tokens issued and resent over real HTTP, preserve cookies/sessions across exchanges just like Servlet.

Conceptual test flow:

1. Connect `WebTestClient` to a running server and call GET bootstrap.
2. Read the JSON token or cookie from the response.
3. Save the `SESSION` cookie / CSRF cookie per WebFlux configuration.
4. Send POST with the matching cookies and header/parameter token.
5. Re-send requests with missing/invalid tokens and verify rejection.

The session cookie name can vary by configuration. Do not assume WebFlux uses `JSESSIONID` or Servlet repositories; inspect `WebSessionServerCsrfTokenRepository`, Reactive cookie repositories, and the application's request handler.

## 11. Token lifecycle testing checklist

- [ ] Bootstrap request actually hits the server and receives a token or CSRF cookie.
- [ ] Bootstrap response includes `Cache-Control: no-store`.
- [ ] Cookie jar retains session/CSRF cookies from the initial response.
- [ ] Subsequent request sends the token from that exact response.
- [ ] Valid token is accepted and business operation occurs properly.
- [ ] Missing-token request is rejected.
- [ ] Invalid-token request is rejected.
- [ ] Two sessions/cookie jars cannot cross-use tokens.
- [ ] After login/session rotation, client fetches a new token if the old one was cleared.
- [ ] After logout, old cookies/sessions/tokens are no longer usable.
- [ ] With an SPA cookie repository, raw/masked tokens and request handler align.
- [ ] Verify cookie attributes and CORS in a browser when required by deployment.

## Practice exercise

An application uses `HttpSessionCsrfTokenRepository`, HTTP Basic, and endpoint `POST /profile`. Write real HTTP tests:

1. Call GET `/csrf`, store the token and session cookie using a cookie jar.
2. Send POST `/profile` missing a token: rejected.
3. Send POST `/profile` with an invalid token: rejected.
4. Send POST `/profile` with the token received from bootstrap and the same cookie jar: succeeds.
5. Create a second cookie jar and use the first jar's token: rejected.

Then switch to `CookieCsrfTokenRepository` for an SPA: call bootstrap to receive the `XSRF-TOKEN` cookie, read the token, send the `X-XSRF-TOKEN` header, and test missing/wrong headers. Explain why the test needs a matching request handler when the application enables XOR/BREACH protection.

## Key Takeaways

To verify a real CSRF lifecycle, **fetch the token through a real request and send it back using the exact cookie jar/session that received the token**. Session repositories tie tokens to server-side sessions; cookie repositories issue tokens via cookies and typically require clients to resend them in headers. Test valid, missing, invalid, cross-session, login/logout, and cookie attribute behaviors. `csrf()` in MockMvc/WebTestClient remains useful for filter testing, but does not replace HTTP/browser tests of token issuance, storage, and resubmission.
