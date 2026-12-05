# Sending CSRF Tokens via Parameter or Header

In **Spring Security Testing**, CSRF testing does not stop at confirming that a `POST` request without a token is rejected. The application must also **accept the token through the exact channel the client uses**: an HTML form parameter or an HTTP header from JavaScript/API calls. This lesson explains how the token travels in a **Servlet** application and how to use `spring-security-test` with `MockMvc` to verify each transmission method, while also highlighting the differences to watch out for when using **WebTestClient** in Reactive applications.

The core principle: **a CSRF token is data tied to the server's protection context; where the token is sent must match the configured `CsrfTokenRepository` and `CsrfTokenRequestHandler`.** Sending a string named `_csrf` or `X-CSRF-TOKEN` is not enough to guarantee acceptance. The request must also pass through a chain that requires CSRF, carry a valid token, and independently satisfy authentication and authorization.

## 1. When does a request need to send a CSRF token?

CSRF (Cross-Site Request Forgery) happens when the browser automatically sends credentials—typically a login session cookie—to a website in a request triggered from an external source. A CSRF token is one measure that helps the server distinguish legitimate application requests from requests lacking valid CSRF proof.

With a Servlet `SecurityFilterChain` having default CSRF enabled, `GET`, `HEAD`, `TRACE`, and `OPTIONS` generally **do not require** a token; other methods such as `POST`, `PUT`, `PATCH`, and `DELETE` **do require** a token. However, `csrf.disable()`, `ignoringRequestMatchers(...)`, `requireCsrfProtectionMatcher(...)`, or having multiple chains can alter that conclusion. Identify the actual chain and matcher before expecting `403`.

| Scenario | CSRF under default config | Typical token delivery |
| --- | --- | --- |
| Loading page `GET /demo/profile` | Not required | No token needed. |
| Submitting form `POST /demo/profile/form` | Required | Hidden form field, usually `_csrf`. |
| Sending JSON `POST /demo/profile/json` via `fetch` | Required | HTTP header, usually `X-CSRF-TOKEN`. |
| Sending `DELETE` via JavaScript | Required | HTTP header with a valid token. |
| `POST` to an explicitly CSRF-exempt endpoint | Not required under that exception | No token needed to pass the CSRF filter; still subject to other protections. |

`permitAll()` affects only **authorization**, not CSRF exemption. Conversely, `@WithMockUser` creates a mock user in the test, without automatically adding a CSRF token. JWT, OAuth2, and OIDC do not automatically determine whether CSRF is enabled or disabled either: the threat model depends on how the client sends credentials, while test expectations depend on the configured chain.

## 2. Where does the server read the token?

In Spring Security Servlet, `CsrfFilter` uses `CsrfTokenRepository` to load or generate the expected token; `CsrfTokenRequestHandler` handles exposing the token to the request and resolving the token value submitted by the client. When protection is required, the filter compares the request value against the expected token. A missing or invalid token is rejected, typically with `403 Forbidden` by default.

Involved components:

- **`CsrfTokenRepository`:** stores/loads the expected token, such as `HttpSessionCsrfTokenRepository` (stored in the HTTP session) or `CookieCsrfTokenRepository` (stored in a cookie as configured by the repository).
- **`CsrfToken`:** holds `token`, `parameterName`, and `headerName`. Clients should use the details provided by the application instead of guessing fixed names.
- **`CsrfTokenRequestHandler`:** determines how the token is exposed on the request and how the submitted value is read back. BREACH protection configuration may cause the rendered value to differ from the raw stored value.
- **`CsrfFilter`:** applies the matcher to decide whether a request needs CSRF, then validates the token.

With the default session-based repository in Servlet applications, the common names are:

| Field | Common value | Role |
| --- | --- | --- |
| Form/request parameter | `_csrf` | Token value accepted by the server when submitting a form or query/request parameter. |
| HTTP header | `X-CSRF-TOKEN` | Token value sent from JavaScript or an HTTP client. |
| HTTP session | E.g., `JSESSIONID` is the session identifier cookie, not the CSRF token | Helps the server locate the expected token in the session. |

Do not confuse the **login session cookie** with the **CSRF token**. The browser sends the session cookie automatically, whereas the form or script must explicitly supply the CSRF request value properly. If the session changes, a token obtained from the old session may no longer be valid.

```mermaid
flowchart TD
    A[Client obtains token from app] --> B{Request delivery method}
    B -->|HTML form| C[Parameter _csrf]
    B -->|fetch or API client| D[CSRF header]
    C --> E[CsrfFilter and request handler]
    D --> E
    E --> F[Read expected token from repository]
    F --> G{Request token valid?}
    G -->|Yes| H[Check authentication, authorization, and business logic]
    G -->|No| I[CSRF rejection, typically 403]
```

## 3. Servlet example: configuration and endpoints to test

To clearly demonstrate both delivery methods, the example uses **two POST endpoints** with different body types: URL-encoded form and JSON. Both are handled by a chain with CSRF enabled and require an authenticated user.

```java
@Configuration
@EnableWebSecurity
class DemoSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/demo/form").authenticated()
                .requestMatchers(HttpMethod.POST, "/demo/profile/**").authenticated()
                .anyRequest().denyAll())
            .formLogin(Customizer.withDefaults());

        return http.build();
    }
}

@RestController
class DemoProfileController {

    @PostMapping(
        path = "/demo/profile/form",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    ResponseEntity<Void> updateViaForm(@RequestParam String displayName) {
        // In a real application: validate and save displayName.
        return ResponseEntity.noContent().build();
    }

    record ProfileInput(String displayName) {}

    @PostMapping(
        path = "/demo/profile/json",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<Void> updateViaJson(@RequestBody ProfileInput input) {
        // In a real application: validate and save input.displayName().
        return ResponseEntity.noContent().build();
    }
}

@Controller
class DemoFormController {

    @GetMapping("/demo/form")
    String formPage() {
        return "profile-form"; // profile-form.html template, e.g., Thymeleaf
    }
}
```

These are illustrative beans in a Spring Boot Servlet application with Spring MVC, Spring Security, and the corresponding template; `import` statements are omitted. `204` is simply the result of the example controller, not a default status produced by CSRF. If a real project has validation or other policies, replace assertions with actual behavior.

## 4. Method A: sending the token via a form parameter

### 4.1 Server embeds the token in the form

An HTML page with a profile update form can use Thymeleaf to render the token from the `_csrf` request attribute:

```html
<!doctype html>
<html xmlns:th="http://www.thymeleaf.org">
<body>
  <form action="/demo/profile/form" method="post">
    <label for="displayName">Display name</label>
    <input id="displayName" name="displayName" value="Lan">

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">

    <button type="submit">Save</button>
  </form>
</body>
</html>
```

The example above uses a plain HTML `action` to demonstrate **manually inserting** the hidden input. In a Thymeleaf project integrated with Spring MVC/Spring Security, using `th:action` typically lets the framework automatically add the hidden CSRF field via form processing; in that case **do not insert it manually a second time** if the template already supplies the token field. Inspect the rendered HTML to ensure only the proper field is present.

When rendered by the server, the hidden input may become:

```html
<input type="hidden"
       name="_csrf"
       value="token-rendered-by-server-for-this-request">
```

This value is an illustrative placeholder. In versions/configurations using XOR/BREACH protection, the rendered value may be masked/encoded and change across renders even though the raw token stored in the session has not changed. **Always use the value rendered for the current request**; do not guess or reuse a string stored elsewhere.

When the user clicks Save, the browser sends a request similar to:

```http
POST /demo/profile/form HTTP/1.1
Host: app.example
Cookie: JSESSIONID=<logged-in-session>
Content-Type: application/x-www-form-urlencoded

displayName=Lan&_csrf=<url-encoded-csrf-token>
```

In a standard form, the browser encodes special characters according to `application/x-www-form-urlencoded` rules. When using a manual HTTP client, URL-encode the token if it contains special characters to avoid transmitting a corrupted value.

### 4.2 Testing the form with MockMvc

Spring Security Test provides `csrf()` as a `RequestPostProcessor`. By default, `.with(csrf())` sends the token as a **request parameter**, matching the form flow:

```java
@Test
@WithMockUser(username = "lan")
void formParameter_validToken_returns204() throws Exception {
    mockMvc.perform(post("/demo/profile/form")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("displayName", "Lan")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

The `displayName` parameter is business data, while the request parameter containing the token is generated by `csrf()`. With a valid token, the request passes CSRF and reaches the controller. This test does **not** verify that the template properly renders the hidden input; add view/HTML or end-to-end tests if you need to guarantee that.

### 4.3 Missing or invalid parameter cases

```java
@Test
@WithMockUser(username = "lan")
void formParameter_missingToken_returns403() throws Exception {
    mockMvc.perform(post("/demo/profile/form")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("displayName", "Lan"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "lan")
void formParameter_invalidToken_returns403() throws Exception {
    mockMvc.perform(post("/demo/profile/form")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("displayName", "Lan")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

The two negative cases must keep the exact same account, URL, method, and business payload as the valid-token case. If the endpoint lacks permissions or does not exist, `403` might come from authorization instead of CSRF; a passing valid-token case serves as the control that catches that mistake.

## 5. Method B: sending the token via an HTTP header

Headers are appropriate when JavaScript sends JSON or `PUT`/`PATCH`/`DELETE` requests without using an HTML form. Do not expect adding a `"_csrf"` field inside a **JSON body** to be read by Spring Security as a request parameter: `CsrfFilter` normally does not parse JSON payloads to look for tokens. The client must send the appropriate header or use the delivery mechanism configured by the request handler.

### 5.1 Rendering the token for JavaScript from a same-origin page

An application can render `CsrfToken` metadata into meta tags of a Thymeleaf page:

```html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">
```

The script on the page uses the exact header name supplied by the server:

```javascript
const token = document.querySelector('meta[name="_csrf"]').content;
const headerName = document.querySelector('meta[name="_csrf_header"]').content;

async function updateProfile() {
  const response = await fetch('/demo/profile/json', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      [headerName]: token
    },
    body: JSON.stringify({ displayName: 'Lan' })
  });

  if (!response.ok) {
    throw new Error('Failed to update profile: ' + response.status);
  }
}
```

`credentials: 'same-origin'` allows the browser to send credentials such as cookies on same-origin requests when appropriate; the login credentials only establish user context, while the **header carrying the token** provides the required CSRF proof. The script assumes the page is rendered by the protected application itself, includes both meta tags above, and returns `204` on success.

Do not embed a static CSRF token inside a JavaScript bundle or public app configuration. The token must come from the expected server source for the current user/session and be refreshed when the application rotates tokens, especially after login or logout.

### 5.2 Testing the header with MockMvc

Switch `csrf()` to send a header using `.asHeader()`:

```java
@Test
@WithMockUser(username = "lan")
void jsonHeader_validToken_returns204() throws Exception {
    mockMvc.perform(post("/demo/profile/json")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Lan\"}")
            .with(csrf().asHeader()))
        .andExpect(status().isNoContent());
}
```

To test an invalid token via header:

```java
@Test
@WithMockUser(username = "lan")
void jsonHeader_invalidToken_returns403() throws Exception {
    mockMvc.perform(post("/demo/profile/json")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Lan\"}")
            .with(csrf().asHeader().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

A missing header/token case is also needed:

```java
@Test
@WithMockUser(username = "lan")
void jsonHeader_missingToken_returns403() throws Exception {
    mockMvc.perform(post("/demo/profile/json")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Lan\"}"))
        .andExpect(status().isForbidden());
}
```

`csrf().asHeader()` adds the header according to the token repository/request processor details. It tests that the **server accepts the token via header**, not that browser JavaScript actually read the right token. To prove the client flow, add a real HTTP test with cookies/sessions and a server-issued token.

## 6. A test class covering both parameter and header

The combined example below uses the two endpoints defined in section 3. It requires `spring-security-test` (`test` scope) and Spring Boot test support for MockMvc:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "lan")
class CsrfParameterAndHeaderTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void formWithParameter_isAccepted() throws Exception {
        mockMvc.perform(post("/demo/profile/form")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("displayName", "Lan")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void formWithoutToken_isRejected() throws Exception {
        mockMvc.perform(post("/demo/profile/form")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("displayName", "Lan"))
            .andExpect(status().isForbidden());
    }

    @Test
    void jsonWithHeader_isAccepted() throws Exception {
        mockMvc.perform(post("/demo/profile/json")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Lan\"}")
                .with(csrf().asHeader()))
            .andExpect(status().isNoContent());
    }

    @Test
    void jsonWithInvalidHeader_isRejected() throws Exception {
        mockMvc.perform(post("/demo/profile/json")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"displayName\":\"Lan\"}")
                .with(csrf().asHeader().useInvalidToken()))
            .andExpect(status().isForbidden());
    }
}
```

If building MockMvc manually, make sure the Spring Security filter is properly registered, e.g. `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()`. Avoid drawing conclusions about CSRF from `standaloneSetup` without security filters, and remember `@AutoConfigureMockMvc(addFilters = false)` disables filters in tests.

## 7. How to handle `CookieCsrfTokenRepository`

A common configuration for apps with JavaScript clients is `CookieCsrfTokenRepository`. This repository commonly uses the cookie name `XSRF-TOKEN`, header name `X-XSRF-TOKEN`, and parameter `_csrf`. Enabling `CookieCsrfTokenRepository.withHttpOnlyFalse()` allows JavaScript to read the token cookie. **This does not mean every application works by simply copying the raw cookie value into the header.**

Example repository configuration:

```java
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse()));
```

The configuration above only specifies **where the token is stored and whether JavaScript can read the cookie**. In Spring Security versions that enable XOR/BREACH handling by default, the token exposed via request attributes may be masked, whereas the value read from the cookie is typically the raw token. For JavaScript to send the raw token value via a header, the application may need a **`CsrfTokenRequestHandler` compatible with the SPA flow**; Spring Security documentation describes the SPA handler pattern. Do not copy the repository configuration above into a production system and assume an SPA works out of the box.

When evaluating the design:

- **Server-rendered HTML:** usually reads the token rendered in forms or meta tags; a session-based repository is a common choice.
- **SPA reading token from cookie:** inspect `CookieCsrfTokenRepository`, `HttpOnly`, how the client reads the token, the request handler, and the strategy for reloading the token after login/logout.
- **SPA fetching token via a dedicated endpoint:** the token endpoint must have appropriate access and CORS policies; ensure the token belongs to the same session/context used for state-changing requests.

CSRF tokens protect against CSRF, **not XSS**. If the application allows JavaScript to read the token, you must continue protecting against malicious scripts through input/output sanitization, CSP, and appropriate controls. Never open CORS arbitrarily to untrusted origins just to make fetching/sending CSRF tokens easier.

## 8. Comparing with a real HTTP request

`MockMvc` post-processors are well-suited for testing the server-side filter. With a real HTTP client such as `curl`, RestAssured, or browser automation, you need **two synchronized pieces**: the user's cookie/session and the token issued by the server for that context.

The illustrative example below assumes the client is already logged in, saved cookies into `cookies.txt`, and extracted the matching token from the server's form for the same session:

```bash
# Form submission: token is a URL-encoded request parameter.
curl -i -b cookies.txt -c cookies.txt \
  --data-urlencode "displayName=Lan" \
  --data-urlencode "_csrf=<token-from-form-same-session>" \
  https://app.example/demo/profile/form

# JSON submission: token is an HTTP header.
curl -i -b cookies.txt -c cookies.txt \
  -H "Content-Type: application/json" \
  -H "X-CSRF-TOKEN: <token-from-server-same-session>" \
  -d '{"displayName":"Lan"}' \
  https://app.example/demo/profile/json
```

These are **command templates**, not copy-pasteable requests: the URL `app.example`, cookies, token, and header name must match your application. With `CookieCsrfTokenRepository`, the header may be `X-XSRF-TOKEN` and the token sent as supported by the client/repository/request handler.

When testing the real flow, run two identical requests differing only in the token: one **omitting the token**, and one **altering part of the token**. Expect endpoints with CSRF enabled to reject them, typically with `403`, while the request with a valid token is processed. Also check data state to confirm the two rejected requests caused no side effects.

### Common questions about header names and sessions

**Can both a parameter and a header be sent?** Do not rely on behavior when two values conflict. Precedence rules for reading headers vs. parameters depend on the request handler. Each client flow should send one clear token source and test that exact flow.

**Sending the exact `_csrf` name yet getting `403`?** Check whether the token is right and still valid for the session, properly URL-encoded, whether a custom repository/request handler changed the name or token processing, and whether another chain/filter rejected the request.

**Is the `X-CSRF-TOKEN` header always valid?** No. The header name comes from `CsrfToken.headerName` or the repository configuration. Cookie-based repositories often use a different name.

**Does a CORS preflight `OPTIONS` need CSRF?** Not under the default matcher; however, preflight can still fail due to CORS policy or another filter's configuration. CORS and CSRF solve different problems.

## 9. Reactive: WebTestClient uses a different token attachment API

In Spring WebFlux applications, security configuration uses `SecurityWebFilterChain` and `ServerHttpSecurity`. Spring Security Test provides `SecurityMockServerConfigurers.csrf()` to attach a valid token to test requests with a `WebTestClient` integrated with Spring Security:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

webTestClient
    .mutateWith(mockUser("lan"))
    .mutateWith(csrf())
    .post()
    .uri("/demo/profile/json")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(new ProfileInput("Lan"))
    .exchange()
    .expectStatus().isNoContent();
```

This snippet assumes WebFlux has a matching JSON handler, the user is authorized, CSRF is enabled, and the test client has called `apply(springSecurity())`. Here `csrf()` is a **`WebTestClient` mutator**, distinct from MockMvc's `RequestPostProcessor`; do not mix Servlet's `.with(csrf().asHeader())` into Reactive tests.

For **real HTTP** tests against WebFlux, the rule remains to fetch the token from the server and send it via a header/parameter compatible with the application's `ServerCsrfTokenRepository` and request handler, while keeping the relevant session/cookie. Seeing `403` alone is not enough to blame CSRF if the request could also be blocked by authentication or authorization.

## 10. Checklist for testing parameters and headers

| Test case | Conditions held constant | Outcome to prove |
| --- | --- | --- |
| Form missing token | Authenticated user, authorized, `POST` to exact URL and body | Rejected by CSRF; data unchanged. |
| Form with valid token | Same context as above, plus CSRF parameter | Proceeds to controller and succeeds. |
| Form with invalid token | Same context, parameter has wrong value | Rejected by CSRF. |
| JSON missing header | Same user, URL, method, and JSON body | Rejected by CSRF. |
| JSON with valid header | Header added using server-provided name | Proceeds to controller. |
| JSON with invalid header | Same header with altered value | Rejected by CSRF. |
| Mismatched session/token | Use token from session A with session B | Rejected in configurations binding tokens to sessions. |
| Safe `GET` method | No token sent | Not blocked by CSRF under default matcher. |

If a test unexpectedly receives `302`, `401`, or `403`, check in order: whether the filter chain is registered on the test client; whether the endpoint requires CSRF; whether method/path matches an exception; whether the token repository/handler matches the delivery method; whether the session is preserved; and finally permissions and business logic. In apps with multiple security chains, each URL may follow a different CSRF policy.

## Key Takeaways

To send a CSRF token as a **parameter**, place the server-issued token in a form's hidden input or use `MockMvc` with `.with(csrf())`. To send it via a **header**, have JavaScript read the token and header name provided by the server and attach them to the request; in `MockMvc` use `.with(csrf().asHeader())`. In both cases, pair **missing token → rejected**, **valid token → proceeds**, and **invalid token → rejected** with the same identity, session, method, and business payload. Your `CsrfTokenRepository`, `CsrfTokenRequestHandler`, and security chain configuration determine the exact values accepted.
